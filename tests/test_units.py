#!/usr/bin/env python3
"""The kinds of a theme: the temperature in °C or °F and the rain in mm or inch, each on its own, with a 24 or 12 hour clock.

A kind with °F or inch is "split": the temperature comes from the source `d` of the day's values (it is the only one asked in
°F), the weather source `w` loses `temperature_2m` and `timezone=auto`, and both are fetched every 10 minutes. The kind with
°C and mm is what it was.

  A1 the addresses of the four pairs of units, letter by letter
  A2 their lengths with the longest place the firmware sends ({lat} 6 bytes, {lon} 7)
  A3 the same addresses with a place written in (London)
  A4 a written place of 4 decimals fits every kind; a longer one is refused with a message that says how long the address is
     and what fits
  A5 a unit that does not exist is refused
  M1 the data of every kind of both themes: which field comes from which source, the decimals, the intervals
  M2 the texts, the name, the ID
  M3 °C with mm is the theme of today; the two packages in packages/ are today's, byte for byte, and so are all four of a
     build into a temporary folder (the 12-hour ones are not kept in the repository; this part needs SMALLTV_MOD)
  M4 the URLs of a split theme are not copied into another theme (--urls-from)

What the engine draws from these manifests is in test_units.cpp, whether the text fits in test_fit_units.py, the build in
test_kinds.py.

Usage: python3 tests/test_units.py          (needs Pillow)
"""
import contextlib
import hashlib
import io
import itertools
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'generator'))
sys.path.insert(0, str(HERE))

import make_assets  # noqa: E402
import test_build  # noqa: E402  (its run() builds once per name into a temporary folder)
import theme_json  # noqa: E402

TEMPERATURES = ('celsius', 'fahrenheit')
RAINS = ('mm', 'inch')
CLOCKS = (24, 12)
VARIANTS = ('hills', 'city')

HOST = 'http://api.open-meteo.com/v1/forecast?'
PLACE = 'latitude={lat}&longitude={lon}'
LONDON = 'latitude=51.5&longitude=-0.1'
TODAY_W = ('current=temperature_2m,weather_code,is_day,wind_speed_10m,precipitation,terrestrial_radiation,cloud_cover_mid'
           '&timezone=auto')
TODAY_D = 'daily=temperature_2m_max,temperature_2m_min&forecast_days=1&timezone=auto'
SPLIT_W = 'current=weather_code,is_day,wind_speed_10m,precipitation,terrestrial_radiation,cloud_cover_mid'
SPLIT_D = TODAY_D + '&current=temperature_2m'
INCH = '&precipitation_unit=inch'
FAHRENHEIT = '&temperature_unit=fahrenheit'
# (temperature, rain): (the weather address after the place, the address of the day's values after the place)
QUERIES = {
    ('celsius', 'mm'): (TODAY_W, TODAY_D),
    ('celsius', 'inch'): (SPLIT_W + INCH, SPLIT_D),
    ('fahrenheit', 'mm'): (SPLIT_W, SPLIT_D + FAHRENHEIT),
    ('fahrenheit', 'inch'): (SPLIT_W + INCH, SPLIT_D + FAHRENHEIT),
}
# The bytes of the two addresses with the longest place the firmware sends (-90.00 and -180.00).
LENGTHS = {('celsius', 'mm'): (195, 145), ('celsius', 'inch'): (190, 168), ('fahrenheit', 'mm'): (166, 196),
           ('fahrenheit', 'inch'): (190, 196)}

TODAY_PACKAGES = {      # SHA-256 of the four packages of version 1.2.0; a change of them on purpose changes these lines
    'sky-hills': '20ce9f3c63346720fd0bf4840b2d0e1fc1e880901cccd76b9a0673dbadc614de',
    'sky-city': '4d4fbec2f9316bd3457281cca52cf91c98572d1b4a829eb841f6bd8bc6ae2138',
    'sky-hills-12h': '7208ca6d749fa074d6e40d9cbdfa3d45a9c0e8688fd1a4526d2ebf9352a3ac41',
    'sky-city-12h': '2d9eecab784cb5f0d8c5f2874876a3f74b39aac74fb800c69bb575485a3a9293',
}

_TEMP = tempfile.TemporaryDirectory()
_BUILDS = {}


def is_split(temperature, rain):
    return (temperature, rain) != ('celsius', 'mm')


def built(variant, clock, temperature, rain, place=None):
    """The manifest of a theme folder (made once per run)."""
    key = (variant, clock, temperature, rain, place)
    if key not in _BUILDS:
        out = Path(_TEMP.name) / f'{len(_BUILDS)}'
        make_assets.make(variant, out, clock=clock, temperature=temperature, rain=rain, place=place)
        _BUILDS[key] = json.loads((out / 'theme.json').read_text(encoding='utf-8'))
    return _BUILDS[key]


def sources(manifest):
    return {source['id']: source for source in manifest['data']}


def layer(manifest, layer_id):
    return next(item for item in manifest['layers'] if item['id'] == layer_id)


def longest(url):
    """The URL as the firmware counts it: the longest place it can send."""
    return url.replace('{lat}', '-90.00').replace('{lon}', '-180.00')


class Addresses(unittest.TestCase):
    def test_a1_the_addresses_letter_by_letter(self):
        for (temperature, rain), (w, d) in QUERIES.items():
            self.assertEqual(theme_json.weather_urls(temperature=temperature, rain=rain),
                             (f'{HOST}{PLACE}&{w}', f'{HOST}{PLACE}&{d}'), (temperature, rain))
        self.assertEqual(theme_json.weather_urls(), theme_json.weather_urls(temperature='celsius', rain='mm'))

    def test_a2_the_lengths_with_the_longest_place(self):
        for (temperature, rain), lengths in LENGTHS.items():
            urls = theme_json.weather_urls(temperature=temperature, rain=rain)
            self.assertEqual(tuple(len(longest(url).encode()) for url in urls), lengths, (temperature, rain))
            self.assertEqual(tuple(theme_json.url_size(url) for url in urls), lengths, (temperature, rain))
            self.assertTrue(max(lengths) <= 200, (temperature, rain))

    def test_a2_the_generator_counts_the_place_from_the_tv_as_the_firmware_does(self):
        url = f'{HOST}{PLACE}&x='
        fill = 200 - len(longest(url))
        self.assertEqual(theme_json.url_size(url + 'a' * fill), 200)
        theme_json.check_url(url + 'a' * fill)                                  # 200 bytes: accepted
        with self.assertRaises(ValueError) as refused:
            theme_json.check_url(url + 'a' * (fill + 1))
        self.assertIn('201 bytes', str(refused.exception))

    def test_a3_a_place_written_in(self):
        for (temperature, rain), (w, d) in QUERIES.items():
            self.assertEqual(theme_json.weather_urls('51.5', '-0.1', temperature, rain),
                             (f'{HOST}{LONDON}&{w}', f'{HOST}{LONDON}&{d}'), (temperature, rain))

    def test_a4_four_decimals_fit_every_kind(self):
        lat, lon = '-89' + '.9999', '-179' + '.9999'
        sizes = {}
        for temperature, rain in QUERIES:
            sizes[temperature, rain] = tuple(len(url) for url in theme_json.weather_urls(lat, lon, temperature, rain))
            self.assertLessEqual(max(sizes[temperature, rain]), 200, (temperature, rain))
        self.assertEqual(sizes['fahrenheit', 'mm'], (170, 200))      # the longest address: no byte to spare

    def test_a4_a_place_that_does_not_fit_is_refused_and_told_what_fits(self):
        # (leading zeros make a number long that is a place all the same)
        lat = '0' * 20 + '51.5'
        for (temperature, rain), lengths in LENGTHS.items():
            with self.assertRaises(ValueError, msg=(temperature, rain)) as refused:
                theme_json.weather_urls(lat, '-0.1', temperature, rain)
            message = str(refused.exception)
            longest_one = max(len(url) for url in theme_json.weather_urls('51.5', '-0.1', temperature, rain)) + 20
            self.assertIn(f'{longest_one} bytes', message)
            self.assertIn('200 at most', message)
            # what fits: the number of characters the two numbers may have together
            room = 200 - (longest_one - len(lat) - len('-0.1'))
            self.assertIn(f'at most {room} characters together', message)

    def test_a4_the_command_line_refuses_it_and_writes_nothing(self):
        out = Path(_TEMP.name) / 'too-long'
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            make_assets.main(['hills', '--out', str(out), '--lat', '0' * 20 + '51.5', '--lon', '-0.1'])
        self.assertIn('characters together', err.getvalue())
        self.assertFalse(out.exists())

    def test_a5_units_that_do_not_exist(self):
        for temperature, rain in (('kelvin', 'mm'), ('celsius', 'cm'), ('F', 'mm'), ('celsius', 'in')):
            with self.assertRaises(ValueError, msg=(temperature, rain)):
                theme_json.weather_urls(temperature=temperature, rain=rain)


def all_kinds():
    return itertools.product(VARIANTS, CLOCKS, TEMPERATURES, RAINS)


class Manifests(unittest.TestCase):
    def test_m1_the_sources(self):
        for variant, clock, temperature, rain in all_kinds():
            what = (variant, clock, temperature, rain)
            data = sources(built(*what))
            split = is_split(temperature, rain)
            w, d = QUERIES[temperature, rain]
            self.assertEqual([source['id'] for source in built(*what)['data']], ['w', 'd'], what)     # no third request
            self.assertEqual((data['w']['url'], data['d']['url']), (f'{HOST}{PLACE}&{w}', f'{HOST}{PLACE}&{d}'), what)
            self.assertEqual((data['w']['location'], data['d']['location']), (True, True), what)
            self.assertEqual((data['w']['interval'], data['d']['interval']), (600, 600 if split else 3600), what)
            fields = {key: {f['id']: (f['path'], f.get('decimals')) for f in source['fields']} for key, source in data.items()}
            weather = {'code': ('current.weather_code', None), 'day': ('current.is_day', None),
                       'wind': ('current.wind_speed_10m', 0), 'rain': ('current.precipitation', 2 if rain == 'inch' else 1),
                       'sun': ('current.terrestrial_radiation', None), 'mid': ('current.cloud_cover_mid', None)}
            day = {'hi': ('daily.temperature_2m_max.0', 0), 'lo': ('daily.temperature_2m_min.0', 0)}
            (day if split else weather)['temp'] = ('current.temperature_2m', 0)
            self.assertEqual(fields['w'], weather, what)
            self.assertEqual(fields['d'], day, what)

    def test_m2_the_texts_the_name_and_the_id(self):
        for variant, clock, temperature, rain in all_kinds():
            what = (variant, clock, temperature, rain)
            manifest = built(*what)
            split = is_split(temperature, rain)
            self.assertEqual(layer(manifest, 'temp')['value'], '{d.temp}' if split else '{w.temp}', what)
            self.assertEqual(layer(manifest, 'hilo')['value'], '{d.hi}/{d.lo}', what)
            self.assertEqual(layer(manifest, 'rain-mm')['value'], '{w.rain}in' if rain == 'inch' else '{w.rain}mm', what)
            name = {'hills': 'Sky Hills', 'city': 'Sky City'}[variant]
            name += (' 12h' if clock == 12 else '') + (' F' if temperature == 'fahrenheit' else '') + (' in' if rain == 'inch' else '')
            self.assertEqual(manifest['theme']['name'], name, what)
            self.assertEqual(manifest['theme']['id'], f'sky-{variant}', what)
            self.assertEqual(manifest['theme']['version'], '1.2.0', what)

    def test_m1_one_url_given_is_kept_and_the_other_is_the_default(self):
        boxes = {'sway': (0, 0, 1, 1), 'flag': (0, 0, 1, 1)}
        own = f'{HOST}{LONDON}&current=weather_code,cloud_cover_mid'
        for temperature, rain in QUERIES:
            default_w, default_d = theme_json.weather_urls(temperature=temperature, rain=rain)
            for given, want in (({'url_w': own}, (own, default_d)), ({'url_d': own}, (default_w, own))):
                manifest = theme_json.manifest('hills', 100, boxes, temperature=temperature, rain=rain, **given)
                self.assertEqual(tuple(source['url'] for source in manifest['data']), want, (temperature, rain, list(given)))

    def test_m2_the_inch_mark_is_in_one_place(self):
        # " in" in the name and "-inch" in the file name: one line of theme_json.py holds both.
        text = (ROOT / 'generator' / 'theme_json.py').read_text(encoding='utf-8')
        self.assertEqual(text.count("' in'"), 1)
        self.assertEqual(text.count("'-inch'"), 1)

    def test_m3_celsius_and_mm_are_todays_theme(self):
        for variant in VARIANTS:
            self.assertEqual(built(variant, 24, 'celsius', 'mm'),
                             json.loads((ROOT / f'sky-{variant}' / 'theme.json').read_text(encoding='utf-8')), variant)

    def test_m3_the_two_packages_of_the_repository_are_unchanged(self):
        for name in ('sky-hills', 'sky-city'):
            data = (ROOT / 'packages' / f'{name}.stheme').read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), TODAY_PACKAGES[name], name)

    @unittest.skipUnless(test_build.MOD, 'needs SMALLTV_MOD (a checkout of smalltv-mod)')
    def test_m3_the_four_packages_of_today_are_unchanged(self):
        code, output, out = test_build.run('units-four')
        self.assertEqual(code, 0, output[-800:])
        for name, want in TODAY_PACKAGES.items():
            data = (out / 'packages' / f'{name}.stheme').read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), want, name)

    def test_m1_a_place_written_in(self):
        for variant, clock in itertools.product(VARIANTS, CLOCKS):
            manifest = built(variant, clock, 'fahrenheit', 'inch', place=('51.5', '-0.1'))
            w, d = QUERIES['fahrenheit', 'inch']
            self.assertEqual([s['url'] for s in manifest['data']], [f'{HOST}{LONDON}&{w}', f'{HOST}{LONDON}&{d}'])
            self.assertFalse(any('location' in s for s in manifest['data']))

    def test_m4_the_urls_of_a_split_theme_are_not_copied(self):
        source = Path(_TEMP.name) / 'split.json'
        source.write_text(json.dumps(built('hills', 24, 'fahrenheit', 'mm')), encoding='utf-8')
        out = Path(_TEMP.name) / 'from-split'
        with self.assertRaises(ValueError) as refused:
            make_assets.make('hills', out, urls_from=str(source))
        self.assertIn('°F or inch', str(refused.exception))
        self.assertFalse(out.exists())

    def test_m4_urls_of_another_theme_with_other_units_are_refused(self):
        out = Path(_TEMP.name) / 'urls-and-units'
        with self.assertRaises(ValueError):
            make_assets.make('hills', out, urls_from=str(ROOT / 'sky-hills' / 'theme.json'), temperature='fahrenheit')
        self.assertFalse(out.exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
