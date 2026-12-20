#!/usr/bin/env python3
"""The place a sky theme takes from the TV, checked with the firmware's own code.

The default build writes {lat} and {lon} in both data URLs and "location": true in both data sources. At each fetch the firmware
fills them in (fillLocationUrl in src/features/theme/ThemeData.h of smalltv-mod) with the location of the TV, 2 decimals (about
1 km; the saved setting is not rounded, only the text of the URL).
This test builds tests/test_location_url.cpp with the engine, runs it on the two theme folders and then
  P1 the program passes: the engine accepts both manifests, every source has "location": true, one {lat} and one {lon}, the host
     shown to the owner is api.open-meteo.com, and for 8 made-up places the filled URL has no brace left and is at most 200 bytes
  P2 the worst place (-89.9999 and -179.9999 are sent as -90.00 and -180.00) gives a URL of 195 bytes for the weather source and
     145 for the daily one, as TECHNICAL.md says: both at most 200
  P3 every URL the firmware makes is the URL a build with that place written in would have (generator/theme_json.weather_urls)
  P4 the program can fail: a manifest without "location": true, with a third placeholder or with only one of the two is refused
Needs SMALLTV_MOD (a checkout of smalltv-mod with the location feature) and a C++ compiler; ArduinoJson comes from
SMALLTV_ARDUINOJSON_INCLUDE or from the .pio/libdeps of smalltv-mod. Without SMALLTV_MOD the tests are skipped.

Usage: SMALLTV_MOD=/path/to/smalltv-mod python3 tests/test_device_place.py
       SKY_FOLDERS=/some/build SMALLTV_MOD=... python3 tests/test_device_place.py     (the folders sky-hills and sky-city of another build)
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'generator'))

import theme_json  # noqa: E402

MOD = os.environ.get('SMALLTV_MOD')
# The folder that holds sky-hills/ and sky-city/ (default: the folders of this repository). SKY_FOLDERS names the folders of another
# build, for example one made by a changed generator, so that a change of the generator is seen by this test too.
FOLDERS = Path(os.environ.get('SKY_FOLDERS') or ROOT)
SOURCE_INDEX = {'w': 0, 'd': 1}
THEMES = ('sky-hills', 'sky-city')


def program():
    """Builds test_location_url.cpp once per run; returns the path of the program."""
    if not hasattr(program, 'path'):
        json_include = os.environ.get('SMALLTV_ARDUINOJSON_INCLUDE') or str(Path(MOD) / '.pio/libdeps/smalltv_esp32_8mb/ArduinoJson/src')
        scratch = tempfile.TemporaryDirectory()
        program.scratch = scratch
        out = Path(scratch.name) / 'location-url'
        flags = ['-DTHEME_MAX_LAYERS=40', '-std=c++11', '-Wall', '-Wextra', '-Werror', '-Wno-missing-field-initializers',
                 '-I' + str(Path(MOD) / 'src/features/theme'), '-I' + json_include]
        done = subprocess.run(['c++', *flags, str(HERE / 'test_location_url.cpp'), str(Path(MOD) / 'src/features/theme/ThemeEngine.cpp'),
                               '-o', str(out)], capture_output=True, text=True)
        if done.returncode != 0:
            raise RuntimeError('test_location_url.cpp does not build:\n' + done.stderr[-1500:])
        program.path = out
    return program.path


def run(manifest_path):
    done = subprocess.run([str(program()), str(manifest_path)], capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


def url_lines(output):
    """[(source id, latitude text, longitude text, filled URL)] from the 'URL ...' lines of the program."""
    return [tuple(line.split(' ', 4)[1:]) for line in output.splitlines() if line.startswith('URL ')]


@unittest.skipUnless(MOD, 'needs SMALLTV_MOD (a checkout of smalltv-mod with the location feature)')
class FilledInAsTheFirmwareDoesIt(unittest.TestCase):
    def test_p1_the_program_passes_for_both_themes(self):
        for theme in THEMES:
            code, output = run(FOLDERS / theme / 'theme.json')
            self.assertEqual(code, 0, output[-800:])
            self.assertRegex(output, r'PASS: sky location URLs, \d+ checks, 0 failures')
            self.assertEqual(len(url_lines(output)), 16, f'2 sources, 8 places ({theme})')

    def test_p2_the_worst_place_fits(self):
        for theme in THEMES:
            _, output = run(FOLDERS / theme / 'theme.json')
            worst = {source: url for source, lat, lon, url in url_lines(output) if (lat, lon) == ('-90.00', '-180.00')}
            self.assertEqual(set(worst), {'w', 'd'}, theme)
            self.assertEqual(len(worst['w']), 195, theme)
            self.assertEqual(len(worst['d']), 145, theme)
            self.assertLessEqual(len(worst['d']), 200, theme)

    def test_p3_the_urls_are_those_of_a_build_with_the_place_written_in(self):
        for theme in THEMES:
            _, output = run(FOLDERS / theme / 'theme.json')
            for source, lat, lon, url in url_lines(output):
                self.assertEqual(url, theme_json.weather_urls(lat, lon)[SOURCE_INDEX[source]], (theme, source, lat, lon))

    def test_p3_the_places_have_two_decimals_and_a_minus_sign_for_south_and_west(self):
        _, output = run(FOLDERS / 'sky-hills' / 'theme.json')
        places = {(lat, lon) for _, lat, lon, _ in url_lines(output)}
        self.assertIn(('51.50', '-0.10'), places)
        self.assertIn(('-33.75', '-70.67'), places)         # -70.6667 is rounded, half away from zero
        self.assertIn(('0.00', '12.35'), places)            # 12.3456 is rounded up
        self.assertIn(('0.00', '0.00'), places)             # 0.0001 and 0.0001: close to zero, but a place: never "-0.00"
        for lat, lon in places:
            self.assertRegex(lat, r'^-?\d+\.\d\d$')
            self.assertRegex(lon, r'^-?\d+\.\d\d$')


@unittest.skipUnless(MOD, 'needs SMALLTV_MOD (a checkout of smalltv-mod with the location feature)')
class TheProgramCanFail(unittest.TestCase):
    def damaged(self, change):
        manifest = json.loads((FOLDERS / 'sky-hills' / 'theme.json').read_text(encoding='utf-8'))
        change(manifest)
        path = Path(tempfile.mkdtemp(dir=self.scratch.name)) / 'theme.json'
        path.write_text(json.dumps(manifest), encoding='utf-8')
        return run(path)

    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.scratch.cleanup()

    def test_p4_a_source_without_location_true(self):
        code, output = self.damaged(lambda m: m['data'][0].pop('location'))
        self.assertNotEqual(code, 0, output)
        self.assertIn('FAIL', output)

    def test_p4_a_source_with_location_false(self):
        code, output = self.damaged(lambda m: m['data'][1].update(location=False))
        self.assertNotEqual(code, 0, output)

    def test_p4_a_third_placeholder_is_refused_by_the_engine(self):
        code, output = self.damaged(lambda m: m['data'][0].update(url=m['data'][0]['url'] + '&tz={tz}'))
        self.assertNotEqual(code, 0, output)
        self.assertIn('FAIL L1', output)

    def test_p4_only_one_of_the_two_placeholders(self):
        code, output = self.damaged(lambda m: m['data'][0].update(url=m['data'][0]['url'].replace('{lon}', '-0.1')))
        self.assertNotEqual(code, 0, output)
        self.assertIn('FAIL', output)

    def test_p4_a_url_too_long_for_the_worst_place(self):
        # 8 bytes shorter than the limit with the placeholders counted as the package check does, but 7 bytes more with the worst place
        code, output = self.damaged(lambda m: m['data'][0].update(url=m['data'][0]['url'] + '&x=' + 'a' * 5))
        self.assertNotEqual(code, 0, output)

    def test_p4_another_host_is_found(self):
        code, output = self.damaged(lambda m: m['data'][0].update(url=m['data'][0]['url'].replace('api.open-meteo.com', 'api.example.test')))
        self.assertNotEqual(code, 0, output)
        self.assertIn('L2', output)

    def test_p4_a_fixed_place_manifest_does_not_pass(self):
        def fixed(m):
            for source in m['data']:
                source.pop('location')
                source['url'] = source['url'].replace('{lat}', '51.5').replace('{lon}', '-0.1')
        code, output = self.damaged(fixed)
        self.assertNotEqual(code, 0, output)


if __name__ == '__main__':
    unittest.main(verbosity=2)
