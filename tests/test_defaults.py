#!/usr/bin/env python3
"""The defaults of a build are something a stranger can use: the weather of the place the TV is set to, asked from Open-Meteo.

A build that asked a made-up host would show the "no data" colour on the device, which looks like a broken theme.
Checked here, for both themes:
  D1 the data host of the default build is api.open-meteo.com, plain http, and each data URL is at most 200 bytes (the
     firmware refuses longer ones); with the place filled in for the worst case it is still at most 200 bytes. The firmware
     fills in 2 decimals (-90.00 and -180.00: 6 and 7 bytes, so 195 and 145 bytes), and the generator counts the same; the
     addresses of the default build still fit with 4 decimals (8 and 9 bytes), which is not what the firmware sends
  D2 the default build takes the place from the TV: both URLs have latitude={lat}&longitude={lon} and both data sources
     have "location": true; London (51.5 and -0.1, one decimal, nothing more precise anywhere) is the example place of
     a build with --lat and --lon, and a build with a place of its own has no placeholder and no "location" key at all
  D3 the sun value of the manifest and the URL agree: the default build asks for terrestrial_radiation and not for
     shortwave_radiation (a ground-light build asks for the second and not for the first); every `current=` value of
     the URL has a field and every field has a value in the URL
  D4 another place is one option away: `--lat` and `--lon`; a bad place (or a half placeholder) is refused with a message
     and writes nothing; `--urls-from` copies the two URLs of a finished theme.json
  D5 TECHNICAL.md shows the URL of the default build as it is, the URL of a fixed place, and names the same sun value; the short
     README.md shows no URL at all
  D6 the version of both themes is 1.2.0
  D7 the weather is fetched every 600 s (10 minutes), the daily values every 3600 s; the stale wipe (30 minutes) is three fetches

Usage: python3 tests/test_defaults.py        (needs Pillow)
"""
import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'generator'))

import make_assets  # noqa: E402
import theme_json  # noqa: E402

LONDON = 'latitude=51.5&longitude=-0.1'
DEVICE = 'latitude={lat}&longitude={lon}'
_TEMP = tempfile.TemporaryDirectory()
_BUILDS = {}


def built(variant):
    """The manifest of a default build (made once per run)."""
    if variant not in _BUILDS:
        out = Path(_TEMP.name) / variant
        make_assets.make(variant, out)
        _BUILDS[variant] = json.loads((out / 'theme.json').read_text(encoding='utf-8'))
    return _BUILDS[variant]


def sources(manifest):
    return {source['id']: source for source in manifest['data']}


def run_cli(*arguments):
    """(exit code, standard output, standard error) of make_assets.main(arguments)."""
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            make_assets.main(list(arguments))
        except SystemExit as stop:
            code = stop.code if isinstance(stop.code, int) else 1
    return code, out.getvalue(), err.getvalue()


class DefaultUrls(unittest.TestCase):
    def test_d1_host_scheme_and_length(self):
        for variant in ('hills', 'city'):
            for source in built(variant)['data']:
                url = source['url']
                self.assertTrue(url.startswith('http://api.open-meteo.com/v1/forecast?'), (variant, url))
                self.assertLessEqual(len(url.encode('utf-8')), 200, (variant, source['id'], len(url)))
                self.assertNotIn('example', url)

    def test_d1_the_worst_place_filled_in_is_at_most_200_bytes(self):
        # What the firmware does at each fetch: {lat} and {lon} become the device location with 2 decimals (at most 6 and 7 bytes:
        # -90.00 and -180.00). The saved location is not rounded; only the text of the URL is.
        expected = {'w': 195, 'd': 145}
        for variant in ('hills', 'city'):
            for source in built(variant)['data']:
                filled = source['url'].replace('{lat}', '-90.00').replace('{lon}', '-180.00')
                self.assertNotIn('{', filled)
                self.assertLessEqual(len(filled.encode('utf-8')), 200, (variant, source['id'], len(filled)))
                self.assertEqual(len(filled.encode('utf-8')), expected[source['id']], (variant, source['id']))
                self.assertLessEqual(len(source['url'].encode('utf-8')), 200 - (6 + 7) + 10, (variant, source['id']))

    def test_d1_the_default_addresses_also_fit_with_four_decimals(self):
        # A stricter margin than the firmware needs (8 and 9 bytes instead of 6 and 7): it also holds for an engine that counts so.
        for variant in ('hills', 'city'):
            for source in built(variant)['data']:
                filled = source['url'].replace('{lat}', '-89.9999').replace('{lon}', '-179.9999')
                self.assertLessEqual(len(filled.encode('utf-8')), 200, (variant, source['id'], len(filled)))
                self.assertLessEqual(len(source['url'].encode('utf-8')), 200 - 17 + 10, (variant, source['id']))

    def test_d2_the_default_build_takes_the_place_from_the_tv(self):
        for variant in ('hills', 'city'):
            for source in built(variant)['data']:
                self.assertIn(DEVICE, source['url'])
                self.assertEqual(source['url'].count('{lat}'), 1)
                self.assertEqual(source['url'].count('{lon}'), 1)
                self.assertIs(source.get('location'), True, (variant, source['id']))
                self.assertIn('timezone=auto', source['url'])
                self.assertNotRegex(source['url'], r'latitude=-?[0-9]')

    def test_d2_london_with_one_decimal_is_the_fixed_place(self):
        self.assertEqual((theme_json.DEFAULT_LATITUDE, theme_json.DEFAULT_LONGITUDE), ('51.5', '-0.1'))
        for url in theme_json.weather_urls(theme_json.DEFAULT_LATITUDE, theme_json.DEFAULT_LONGITUDE):
            self.assertIn(LONDON, url)
            self.assertIn('timezone=auto', url)
            self.assertNotIn('{', url)

    def test_d2_a_build_with_a_place_has_no_location_key(self):
        for variant in ('hills', 'city'):
            out = Path(_TEMP.name) / f'fixed-{variant}'
            make_assets.make(variant, out, place=('51.5', '-0.1'))
            manifest = json.loads((out / 'theme.json').read_text(encoding='utf-8'))
            for source in manifest['data']:
                self.assertNotIn('location', source, (variant, source['id']))
                self.assertIn(LONDON, source['url'])
                self.assertNotIn('{', source['url'])

    def test_d7_the_weather_is_fetched_every_10_minutes_and_the_daily_values_every_hour(self):
        for variant in ('hills', 'city'):
            data = sources(built(variant))
            self.assertEqual(data['w']['interval'], 600, variant)
            self.assertEqual(data['d']['interval'], 3600, variant)
        # A build with a place of its own has the same intervals.
        for variant in ('hills', 'city'):
            out = Path(_TEMP.name) / f'interval-fixed-{variant}'
            make_assets.make(variant, out, place=('51.5', '-0.1'))
            data = sources(json.loads((out / 'theme.json').read_text(encoding='utf-8')))
            self.assertEqual((data['w']['interval'], data['d']['interval']), (600, 3600), variant)

    def test_d7_the_stale_wipe_comes_after_three_missed_fetches_of_the_weather(self):
        # The wipe shows from 30 minutes without a working fetch (the rule reads w.age, in minutes): weather that is 30 minutes
        # old is old enough to be wrong. With a fetch every 10 minutes that is three fetches in a row that did not work.
        for variant in ('hills', 'city'):
            manifest = built(variant)
            wipe = next(layer for layer in manifest['layers'] if layer['id'] == 'stale-wipe')
            self.assertEqual(wipe['show'], [{'source': 'w.age', 'in': [[30, None]], 'missing': True}], variant)
            self.assertEqual(30 * 60 // sources(manifest)['w']['interval'], 3, variant)

    def test_d6_the_version_is_1_2_0(self):
        self.assertEqual(theme_json.VERSION, '1.2.0')
        for variant in ('hills', 'city'):
            self.assertEqual(built(variant)['theme']['version'], '1.2.0')

    def test_d3_the_sun_value(self):
        for variant in ('hills', 'city'):
            weather = sources(built(variant))['w']
            self.assertIn('terrestrial_radiation', weather['url'])
            self.assertNotIn('shortwave_radiation', weather['url'])
            self.assertEqual({f['id']: f['path'] for f in weather['fields']}['sun'], 'current.terrestrial_radiation')

    def test_d3_a_ground_light_build_asks_for_the_ground_value(self):
        manifest = theme_json.manifest('hills', 100, {'sway': (0, 0, 1, 1), 'flag': (0, 0, 1, 1)}, top_light=False)
        weather = sources(manifest)['w']
        self.assertIn('shortwave_radiation', weather['url'])
        self.assertNotIn('terrestrial_radiation', weather['url'])
        self.assertEqual({f['id']: f['path'] for f in weather['fields']}['sun'], 'current.shortwave_radiation')

    def test_d3_url_and_fields_agree(self):
        for variant in ('hills', 'city'):
            for source in built(variant)['data']:
                url = source['url']
                for kind in ('current', 'daily'):
                    match = re.search(rf'[?&]{kind}=([^&]*)', url)
                    in_url = set(match.group(1).split(',')) if match else set()
                    in_fields = {f['path'].split('.')[1] for f in source['fields'] if f['path'].startswith(kind + '.')}
                    self.assertEqual(in_url, in_fields, (variant, source['id'], kind))

    def test_d4_weather_urls(self):
        weather, daily = theme_json.weather_urls('48.9', '2.4')
        self.assertIn('latitude=48.9&longitude=2.4', weather)
        self.assertIn('latitude=48.9&longitude=2.4', daily)
        self.assertEqual(theme_json.weather_urls(), (theme_json.DEFAULT_URL_W, theme_json.DEFAULT_URL_D))
        self.assertEqual(theme_json.weather_urls(), theme_json.weather_urls('{lat}', '{lon}'))
        self.assertIn(DEVICE, theme_json.DEFAULT_URL_W)
        self.assertIn(DEVICE, theme_json.DEFAULT_URL_D)

    def test_d4_a_half_placeholder_is_refused(self):
        for lat, lon in (('{lat}', '2.4'), ('48.9', '{lon}'), ('{lon}', '{lat}'), ('{lat}', '{lat}'), ('{lat}', ''), ('{lat', '{lon}'),
                         ('{lat}&x=1', '{lon}')):
            with self.assertRaises(ValueError, msg=(lat, lon)):
                theme_json.weather_urls(lat, lon)

    def test_d4_the_worst_place_still_fits(self):
        lat, lon = '-89' + '.9999', '-179' + '.9999'      # the longest numbers the tool accepts (4 decimals)
        for url in theme_json.weather_urls(lat, lon):
            self.assertLessEqual(len(url), 200, url)
        manifest = theme_json.manifest('hills', 100, {'sway': (0, 0, 1, 1), 'flag': (0, 0, 1, 1)}, *theme_json.weather_urls(lat, lon))
        self.assertLessEqual(len(sources(manifest)['w']['url']), 200)

    def test_d4_bad_places_are_refused(self):
        for lat, lon in (('91', '0'), ('-90.1', '0'), ('0', '180.5'), ('abc', '0'), ('1;2', '0'), ('1&x=2', '0'), ('', '0'),
                         ('1.23456', '0'), ('0', '1e2'), ('nan', '0'), ('0', '--1')):
            with self.assertRaises(ValueError, msg=(lat, lon)):
                theme_json.weather_urls(lat, lon)

    def test_d4_command_line_place(self):
        out = Path(_TEMP.name) / 'cli-place'
        code, text, error = run_cli('hills', '--out', str(out), '--lat', '48.9', '--lon', '2.4')
        self.assertEqual((code, error), (0, ''), text)
        data = json.loads((out / 'theme.json').read_text(encoding='utf-8'))['data']
        urls = [s['url'] for s in data]
        self.assertTrue(all('latitude=48.9&longitude=2.4' in url for url in urls), urls)
        self.assertFalse(any('location' in s or '{' in s['url'] for s in data), 'a build with a place has no placeholder and no location key')

    def test_d4_command_line_without_a_place_takes_it_from_the_tv(self):
        out = Path(_TEMP.name) / 'cli-device'
        code, text, error = run_cli('city', '--out', str(out))
        self.assertEqual((code, error), (0, ''), text)
        data = json.loads((out / 'theme.json').read_text(encoding='utf-8'))['data']
        self.assertTrue(all(DEVICE in s['url'] and s['location'] is True for s in data), data)

    def test_d4_command_line_needs_both_or_none(self):
        for arguments in (['--lat', '48.9'], ['--lon', '2.4']):
            out = Path(_TEMP.name) / 'cli-one'
            code, _, error = run_cli('hills', '--out', str(out), *arguments)
            self.assertNotEqual(code, 0, arguments)
            self.assertIn('--lat and --lon', error)
            self.assertFalse(out.exists(), 'nothing is written')

    def test_d4_command_line_bad_place(self):
        out = Path(_TEMP.name) / 'cli-bad'
        code, _, error = run_cli('hills', '--out', str(out), '--lat', '95', '--lon', '2.4')
        self.assertNotEqual(code, 0)
        self.assertIn('latitude', error)
        self.assertFalse(out.exists(), 'nothing is written')

    def test_d4_place_and_urls_from_exclude_each_other(self):
        code, _, error = run_cli('hills', '--out', str(Path(_TEMP.name) / 'cli-both'), '--lat', '1', '--lon', '2', '--urls-from', 'x.json')
        self.assertNotEqual(code, 0)
        self.assertIn('--urls-from', error)

    def test_d4_urls_from_a_finished_theme(self):
        source = Path(_TEMP.name) / 'source.json'
        # A theme.json with ground light and no cloud_cover_mid. The build adds the cloud value and swaps the sun value.
        source.write_text(json.dumps({'data': [
            {'id': 'w', 'url': 'http://api.open-meteo.com/v1/forecast?latitude=1.5&longitude=2.5&current=temperature_2m,weather_code,'
                               'is_day,wind_speed_10m,precipitation,shortwave_radiation&timezone=auto'},
            {'id': 'd', 'url': 'http://api.open-meteo.com/v1/forecast?latitude=1.5&longitude=2.5&daily=temperature_2m_max,'
                               'temperature_2m_min&forecast_days=1&timezone=auto'}]}), encoding='utf-8')
        out = Path(_TEMP.name) / 'cli-urls'
        code, text, error = run_cli('city', '--out', str(out), '--urls-from', str(source))
        self.assertEqual((code, error), (0, ''), text)
        manifest = json.loads((out / 'theme.json').read_text(encoding='utf-8'))
        urls = {s['id']: s['url'] for s in manifest['data']}
        self.assertIn('latitude=1.5&longitude=2.5', urls['w'])
        self.assertIn('terrestrial_radiation', urls['w'])
        self.assertTrue(urls['w'].split('&current=')[1].split('&')[0].endswith(',cloud_cover_mid'))
        self.assertIn('latitude=1.5&longitude=2.5', urls['d'])
        self.assertNotIn('location', [k for s in manifest['data'] for k in s], 'a fixed place copied from a theme stays fixed')

    def test_d4_urls_from_a_theme_that_takes_its_place_from_the_tv(self):
        source = Path(_TEMP.name) / 'device-source.json'
        source.write_text(json.dumps({'data': [{'id': 'w', 'url': theme_json.DEFAULT_URL_W}, {'id': 'd', 'url': theme_json.DEFAULT_URL_D}]}), encoding='utf-8')
        out = Path(_TEMP.name) / 'cli-urls-device'
        code, text, error = run_cli('hills', '--out', str(out), '--urls-from', str(source))
        self.assertEqual((code, error), (0, ''), text)
        data = json.loads((out / 'theme.json').read_text(encoding='utf-8'))['data']
        self.assertTrue(all(DEVICE in s['url'] and s['location'] is True for s in data), data)


class ReadmeAgrees(unittest.TestCase):
    """The URLs and the sun value are in TECHNICAL.md (the technical part); README.md is for daily use and has none."""

    def setUp(self):
        self.technical = (ROOT / 'TECHNICAL.md').read_text(encoding='utf-8')
        self.readme = (ROOT / 'README.md').read_text(encoding='utf-8')

    def test_d5_the_default_url_is_in_the_technical_part(self):
        self.assertIn(theme_json.DEFAULT_URL_W, self.technical)
        self.assertIn(theme_json.DEFAULT_URL_D, self.technical)

    def test_d5_the_url_of_a_fixed_place_is_in_the_technical_part(self):
        weather, daily = theme_json.weather_urls(theme_json.DEFAULT_LATITUDE, theme_json.DEFAULT_LONGITUDE)
        self.assertIn(weather, self.technical)
        self.assertIn(daily, self.technical)

    def test_d5_the_sun_value(self):
        self.assertIn('terrestrial_radiation', self.technical)
        self.assertNotIn('shortwave_radiation', self.technical)
        self.assertNotIn('shortwave_radiation', self.readme)

    def test_d5_the_short_readme_shows_no_url(self):
        self.assertNotIn('latitude=', self.readme)
        self.assertNotIn('forecast?', self.readme)


if __name__ == '__main__':
    unittest.main(verbosity=2)
