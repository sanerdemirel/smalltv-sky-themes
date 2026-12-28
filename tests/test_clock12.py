#!/usr/bin/env python3
"""The 12-hour packages (sky-hills-12h.stheme, sky-city-12h.stheme) against the 24-hour ones.

Needs SMALLTV_MOD (a checkout of smalltv-mod that allows 40 layers), Pillow and a C++ compiler. Builds into temporary folders.
  H1 the two 24-hour packages in packages/ are those of version 1.1.0, byte for byte, except for the version number
  H2 a build writes the four packages and no source folder for the 12-hour ones
  H3 a 12-hour manifest differs from its 24-hour one only in the name, the time layer (its text and its one show rule) and
     the added layer "time-cold" right after it (the same text, place and colour, the font sky-cold, the opposite rule);
     the ID is the same
  H4 inside a 12-hour package only theme.json and the big font differ and one font is added: the big font is
     SkyClock-Bold.ttf and the added one SkyClock11-Bold.ttf, both at 45 px with the digits, space, A, M and P
  H5 the same holds with a place written in (--lat and --lon) and with the URLs of another theme.json (--urls-from)

Usage: python3 tests/test_clock12.py
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import package_lib  # noqa: E402
import reference_lib  # noqa: E402
import stf_tools  # noqa: E402
import test_build  # noqa: E402  (its run() builds once per name into a temporary folder)

THEMES = ('sky-hills', 'sky-city')
VERSION = '1.2.0'
# SHA-256 of the two packages of version 1.1.0. A change of the 24-hour packages on purpose changes these two lines.
BEFORE = {'sky-hills': '91f88ca3f8d474124e40757cd28b2b681c5cf475385cd0559817c78c4e4d37b7',
          'sky-city': '8365074d1504ea6b0e5dcab8596aae3983c843c5b51632149bf647cf8abb6180'}
NAMES = {'sky-hills': 'Sky Hills', 'sky-city': 'Sky City'}


def entries_of(package):
    return dict(package_lib.read_package(Path(package).read_bytes()))


@unittest.skipUnless(test_build.MOD, 'needs SMALLTV_MOD (a checkout of smalltv-mod)')
class TwelveHours(unittest.TestCase):
    def built(self, name, *arguments):
        code, output, out = test_build.run(name, *arguments)
        self.assertEqual(code, 0, output[-800:])
        return output, out

    def check_pair(self, out, theme):
        """H3 for one theme of a build: the manifest of the 12-hour package against the 24-hour one."""
        packages = out / 'packages'
        day = json.loads(entries_of(packages / f'{theme}.stheme')['theme.json'])
        half = json.loads(entries_of(packages / f'{theme}-12h.stheme')['theme.json'])
        self.assertEqual((day['theme']['id'], half['theme']['id']), (theme, theme))
        self.assertEqual((day['theme']['name'], half['theme']['name']), (NAMES[theme], NAMES[theme] + ' 12h'))
        self.assertEqual((day['theme']['version'], half['theme']['version']), (VERSION, VERSION))
        at = [layer['id'] for layer in day['layers']].index('time')
        time = day['layers'][at]
        self.assertEqual(time['value'], '{HH}:{MM}')
        self.assertNotIn('show', time)
        big = dict(time, value='{hh}:{MM} {AMPM}', show=[{'source': 'd.hi', 'in': [[-9.499999, None]], 'missing': True}])
        cold = dict(time, id='time-cold', value='{hh}:{MM} {AMPM}', font='sky-cold', show=[{'source': 'd.hi', 'in': [[None, -9.5]]}])
        # The 24-hour manifest with these changes IS the 12-hour one: nothing else differs.
        expected = dict(day, theme=dict(day['theme'], name=NAMES[theme] + ' 12h'),
                        layers=day['layers'][:at] + [big, cold] + day['layers'][at + 1:])
        self.assertEqual(reference_lib.compare_manifests(half, expected, allowed=()), [])
        return day, half

    def test_h1_the_24_hour_packages_changed_in_the_version_only(self):
        for theme in THEMES:
            data = (ROOT / 'packages' / f'{theme}.stheme').read_bytes()
            new, old = b'"version":"%s"' % VERSION.encode(), b'"version":"1.1.0"'
            self.assertEqual(data.count(new), 1, theme)
            self.assertEqual(hashlib.sha256(data.replace(new, old)).hexdigest(), BEFORE[theme], theme)

    def test_h2_four_packages_and_no_new_folder(self):
        output, out = self.built('first')
        self.assertEqual(sorted(path.name for path in out.iterdir()), ['packages', 'sky-city', 'sky-hills'])
        self.assertEqual(sorted(path.name for path in (out / 'packages').iterdir()),
                         ['sky-city-12h.stheme', 'sky-city.stheme', 'sky-hills-12h.stheme', 'sky-hills.stheme'])
        for theme in THEMES:
            size = (out / 'packages' / f'{theme}-12h.stheme').stat().st_size
            self.assertIn(f'{theme}-12h.stheme: {size} bytes, ', output)

    def test_h3_the_manifests(self):
        _, out = self.built('first')
        for theme in THEMES:
            self.check_pair(out, theme)

    def test_h4_only_the_manifest_the_big_font_and_one_added_font_differ(self):
        _, out = self.built('first')
        tf = stf_tools.engine_tool('theme_font')
        clock = (ROOT / 'generator' / 'fonts' / 'SkyClock-Bold.ttf').read_bytes()
        small = (ROOT / 'generator' / 'fonts' / 'SkyClock11-Bold.ttf').read_bytes()
        for theme in THEMES:
            day = entries_of(out / 'packages' / f'{theme}.stheme')
            half = entries_of(out / 'packages' / f'{theme}-12h.stheme')
            self.assertEqual([name for name in half if name not in day], ['fonts/sky-cold.stf'], theme)
            self.assertEqual([name for name in half if name in day], list(day), theme)
            self.assertEqual([name for name in day if day[name] != half[name]], ['theme.json', 'fonts/sky-big.stf'], theme)
            self.assertEqual(half['fonts/sky-big.stf'], tf.compile_font(clock, 45, ' -0123456789:AMP'), theme)
            self.assertEqual(half['fonts/sky-cold.stf'], tf.compile_font(small, 45, ' -0123456789:AMP'), theme)

    def test_h5_with_a_place_of_your_own(self):
        _, out = self.built('place', '--lat', '48.9', '--lon', '2.4')
        for theme in THEMES:
            for manifest in self.check_pair(out, theme):
                for source in manifest['data']:
                    self.assertIn('latitude=48.9&longitude=2.4&', source['url'])
                    self.assertNotIn('location', source)

    def test_h5_with_the_urls_of_another_theme(self):
        _, placed = self.built('place', '--lat', '48.9', '--lon', '2.4')
        _, out = self.built('urls', '--urls-from', str(placed / 'sky-hills' / 'theme.json'))
        for theme in THEMES:
            for manifest in self.check_pair(out, theme):
                for source in manifest['data']:
                    self.assertIn('latitude=48.9&longitude=2.4&', source['url'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
