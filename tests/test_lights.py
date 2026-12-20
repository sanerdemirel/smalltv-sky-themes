#!/usr/bin/env python3
"""The lit windows of Sky City at night.

Sky City has a picture layer `windows` right after `strip`. It shows 38 lit windows (three warm tones and a few cool white ones)
and is shown only while w.day is 0: by day, and while no weather has arrived, the city looks as it does without the layer.
Sky Hills has no such layer.

Checks:
  L1 layers and rules: the city has 36 layers and 32 show rules, the hills 35 and 31 (no `windows` layer)
  L2 the layer sits right after `strip`, before the antennas, the flag, the fog and the texts; it is a picture with a place of its own
  L3 its rule is `w.day` in [0, 0] and nothing else (no `missing`: with no data the windows stay dark)
  L4 38 windows, each a 2 x 3 block; three warm tones and five cool white ones; they are exactly the ones recorded in
     reference/city-lit-windows.json
  L5 every lit window lies on a window place of the strip picture; the strip itself and the order of the buildings are unchanged
  L6 no lit window near the text; the lit windows are spread over the skyline
  L7 the colours are calmer than the amber of the temperature and brighter than the dark windows of the strip
  L8 (needs SMALLTV_MOD and a C++ compiler) drawn by the firmware's renderer: with the layer removed the city looks the same by day
     in the 14 weather states and with no data (0 pixels differ); at night only the lit windows differ, and they have their colours
Usage: python3 tests/test_lights.py     (needs Pillow)
"""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'generator'))

import layout  # noqa: E402
import make_assets  # noqa: E402
import strip_art  # noqa: E402

MOD = os.environ.get('SMALLTV_MOD')
LIT = json.loads((HERE / 'reference' / 'city-lit-windows.json').read_text(encoding='utf-8'))
AMBER = (255, 214, 120)         # the temperature text
DARK_WINDOW = (44, 54, 74)      # the windows the strip draws
TEXT_TOP = 150                  # the first text row
WARM = {(180, 134, 66), (152, 110, 56), (192, 150, 90)}
COOL = (146, 160, 184)
CITY_SKYLINE_SHA1 = '939c703dfb69c1d4e9612d75f77bb72f1fde6d8d'     # of the strip picture's drawing; the lit windows do not change it

_TEMP = tempfile.TemporaryDirectory()
_BUILDS = {}


def build(variant):
    """(manifest, folder) of a fresh build of a theme (made once per run)."""
    if variant not in _BUILDS:
        out = Path(_TEMP.name) / variant
        manifest = make_assets.make(variant, out)
        _BUILDS[variant] = (manifest, out)
    return _BUILDS[variant]


def layer(manifest, id_):
    return next(item for item in manifest['layers'] if item['id'] == id_)


def ids(manifest):
    return [item['id'] for item in manifest['layers']]


def rules(manifest):
    return sum(len(item.get('show', [])) for item in manifest['layers'])


def luminance(rgb):
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def blocks(image, ox=0, oy=0, only=None):
    """{(x, y): colour} of the 2 x 3 blocks of opaque pixels of an image (x and y of the top-left pixel plus ox, oy). A block that is
    not a whole 2 x 3 rectangle of one colour is an error. With `only` (a colour), only blocks of that colour are looked at."""
    image = image.convert('RGBA')
    px = image.load()
    seen, found = set(), {}
    for y in range(image.height):
        for x in range(image.width):
            if (x, y) in seen or px[x, y][3] != 255:
                continue
            rgb = px[x, y][:3]
            if only is not None and rgb != only:
                continue
            cells = {(x + dx, y + dy) for dx in (0, 1) for dy in (0, 1, 2)}
            for cx, cy in cells:
                if cx >= image.width or cy >= image.height or px[cx, cy] != rgb + (255,):
                    raise AssertionError(f'not a 2 x 3 block of one colour at {(x, y)}')
            seen |= cells
            found[(x + ox, y + oy)] = rgb
    return found


def lit_windows():
    """{(x, y): colour} of the lit windows of a fresh city build, in screen coordinates."""
    manifest, folder = build('city')
    item = layer(manifest, 'windows')
    return blocks(Image.open(folder / item['source']), item['x'], item['y'])


def window_places():
    """{(x, y): colour} of the dark windows of the strip picture, in screen coordinates."""
    manifest, folder = build('city')
    strip = layer(manifest, 'strip')
    return blocks(Image.open(folder / strip['source']), strip['x'], strip['y'], only=DARK_WINDOW)


class Layers(unittest.TestCase):
    def test_l1_the_city_has_36_layers_and_32_rules_the_hills_35_and_31(self):
        city, hills = build('city')[0], build('hills')[0]
        self.assertEqual((len(city['layers']), rules(city)), (36, 32))
        self.assertEqual((len(hills['layers']), rules(hills)), (35, 31))
        self.assertNotIn('windows', ids(hills))
        self.assertFalse((build('hills')[1] / 'images' / 'windows.png').exists())

    def test_l1_only_the_windows_layer_is_new(self):
        city, hills = build('city')[0], build('hills')[0]
        self.assertEqual(sorted(ids(city)), sorted(ids(hills) + ['windows']))

    def test_l2_the_layer_sits_after_the_strip_and_before_the_rest(self):
        order = ids(build('city')[0])
        i = order.index('windows')
        self.assertEqual(order[i - 1], 'strip')
        self.assertEqual(order[i + 1], 'sway')
        for later in ('flag', 'fog-a', 'fog-b', 'time', 'temp', 'stale-wipe'):
            self.assertLess(i, order.index(later), later)

    def test_l2_it_is_a_picture_with_a_place_of_its_own(self):
        manifest, folder = build('city')
        item = layer(manifest, 'windows')
        self.assertEqual(item['type'], 'image')
        self.assertEqual(item['source'], 'images/windows.png')
        self.assertEqual((item['x'], item['y']), (LIT['layer']['x'], LIT['layer']['y']))
        self.assertEqual(list(Image.open(folder / 'images' / 'windows.png').size), LIT['picture_size'])
        self.assertEqual(set(item), {'id', 'type', 'x', 'y', 'source', 'show'})

    def test_l3_it_is_shown_at_night_only_and_not_without_data(self):
        item = layer(build('city')[0], 'windows')
        self.assertEqual(item['show'], [{'source': 'w.day', 'in': [[0, 0]]}])
        self.assertEqual(item['show'], LIT['layer']['show'])


class TheWindows(unittest.TestCase):
    def test_l4_there_are_38_in_three_warm_tones_and_five_cool_white(self):
        lit = lit_windows()
        self.assertEqual(len(lit), 38)
        colours = list(lit.values())
        self.assertEqual({c for c in colours if c != COOL}, WARM)
        self.assertEqual(sum(1 for c in colours if c == COOL), 5)
        for tone in WARM:
            self.assertGreaterEqual(colours.count(tone), 5, tone)

    def test_l4_they_are_the_recorded_ones(self):
        recorded = {(x, y): tuple(rgb) for x, y, rgb in LIT['windows']}
        self.assertEqual(len(recorded), 38)
        self.assertEqual(lit_windows(), recorded)

    def test_l5_every_lit_window_is_on_a_window_place_of_the_strip(self):
        places = window_places()
        self.assertEqual(len(places), 75)
        self.assertTrue(set(lit_windows()) <= set(places))

    def test_l5_the_skyline_is_unchanged(self):
        image, antennas, roofs = strip_art._city_parts()
        self.assertEqual(hashlib.sha1(image.tobytes()).hexdigest(), CITY_SKYLINE_SHA1)
        self.assertEqual((len(antennas), len(roofs), strip_art.tallest_roof()), (4, 13, (74, 16, 108, (14, 18, 28, 255))))
        manifest, folder = build('city')
        strip = layer(manifest, 'strip')
        self.assertEqual(strip['y'], strip_art.strip_y('city'))
        self.assertEqual(Image.open(folder / 'images' / 'strip.png').size, (240, 240 - strip['y']))

    def test_l5_the_strip_picture_has_no_lit_window_in_it(self):
        _, folder = build('city')
        strip = Image.open(folder / 'images' / 'strip.png').convert('RGBA')
        colours = {strip.getpixel((x, y))[:3] for y in range(strip.height) for x in range(strip.width) if strip.getpixel((x, y))[3] == 255}
        for rgb in WARM | {COOL}:
            self.assertNotIn(rgb, colours)

    def test_l6_no_lit_window_is_near_the_text(self):
        manifest = build('city')[0]
        first_text_row = min(item['y'] for item in manifest['layers'] if item['id'] in ('date-day', 'temp'))
        self.assertEqual(first_text_row, TEXT_TOP)
        for (x, y) in lit_windows():
            self.assertLessEqual(y + 2, 144, f'window at {(x, y)}')
            self.assertGreaterEqual(TEXT_TOP - (y + 2), 6)

    def test_l6_the_windows_are_spread_over_the_skyline(self):
        sections = {x // 40 for x, _ in lit_windows()}
        self.assertEqual(len(sections), 6, sorted(sections))        # all six sections of 40 columns

    def test_l7_the_colours_are_calmer_than_amber_and_brighter_than_the_dark_windows(self):
        limit = 0.75 * luminance(AMBER)
        for rgb in set(lit_windows().values()):
            self.assertLessEqual(luminance(rgb), limit, rgb)
            self.assertGreater(luminance(rgb), luminance(DARK_WINDOW), rgb)
        self.assertEqual(layout.AMBER.lower(), '#ffd678')

    def test_the_generator_makes_the_picture_for_the_city_only(self):
        self.assertIn('images/windows.png', make_assets.art_files('city'))
        self.assertNotIn('images/windows.png', make_assets.art_files('hills'))
        self.assertEqual(sorted(strip_art.make('hills')), ['images/strip.png'])
        self.assertEqual(sorted(strip_art.make('city')), ['images/strip.png', 'images/windows.png'])


@unittest.skipUnless(MOD, 'needs SMALLTV_MOD (a checkout of smalltv-mod with the 40-layer limit)')
class DrawnByTheEngine(unittest.TestCase):
    """L8: the city with and without the layer, drawn by the firmware's renderer."""
    @classmethod
    def setUpClass(cls):
        import render_lib
        cls.r = render_lib
        manifest, folder = build('city')
        before = Path(_TEMP.name) / 'city-before'
        shutil.copytree(folder, before)
        (before / 'images' / 'windows.png').unlink()
        old = json.loads((before / 'theme.json').read_text(encoding='utf-8'))
        old['layers'] = [item for item in old['layers'] if item['id'] != 'windows']
        (before / 'theme.json').write_text(json.dumps(old), encoding='utf-8')
        cls.after = cls.r.pack(folder, Path(_TEMP.name) / 'after.stheme')
        cls.before = cls.r.pack(before, Path(_TEMP.name) / 'before.stheme')

    def test_l8_by_day_and_with_no_data_not_one_pixel_differs(self):
        states = [(f'{label} ({code}), day', self.r.state_values(code, True)) for label, code in self.r.GRID_STATES]
        states.append(('no data', self.r.no_data_values()))
        self.assertEqual(len(states), 15)
        for label, values in states:
            with self.subTest(label):
                a = self.r.shoot(self.before, self.r.DAY, values)
                b = self.r.shoot(self.after, self.r.DAY, values)
                self.assertEqual(self.r.differing_pixels(a, b), [])

    def test_l8_at_night_only_the_lit_windows_differ(self):
        recorded = {(x, y): tuple(rgb) for x, y, rgb in LIT['windows']}
        covered = {(x + dx, y + dy) for (x, y) in recorded for dx in (0, 1) for dy in (0, 1, 2)}
        clear = self.r.state_values(0, False)
        a = self.r.shoot(self.before, self.r.NIGHT, clear)
        b = self.r.shoot(self.after, self.r.NIGHT, clear)
        differing = self.r.differing_pixels(a, b)
        self.assertEqual(len(differing), 38 * 6)
        self.assertEqual(set(differing), covered)
        for (x, y), rgb in recorded.items():
            # the renderer works in the screen's 16-bit colour: a channel may be off by up to 7 (5 bits for red and blue)
            for dx in (0, 1):
                for dy in (0, 1, 2):
                    got = b.getpixel((x + dx, y + dy))
                    self.assertTrue(all(abs(g - c) <= 7 for g, c in zip(got, rgb)), ((x, y), got, rgb))

    def test_l8_at_night_in_every_weather_the_difference_stays_inside_the_lit_windows(self):
        recorded = {(x, y) for x, y, _ in LIT['windows']}
        covered = {(x + dx, y + dy) for (x, y) in recorded for dx in (0, 1) for dy in (0, 1, 2)}
        for label, code in self.r.GRID_STATES:
            with self.subTest(label):
                values = self.r.state_values(code, False)
                a = self.r.shoot(self.before, self.r.NIGHT, values)
                b = self.r.shoot(self.after, self.r.NIGHT, values)
                self.assertTrue(set(self.r.differing_pixels(a, b)) <= covered)


if __name__ == '__main__':
    unittest.main(verbosity=2)
