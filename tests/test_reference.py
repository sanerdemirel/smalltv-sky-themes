#!/usr/bin/env python3
"""A fresh build must look exactly like the recorded reference (tests/reference/), so that a change of the generator is seen.

The reference is a recording with another name, version and made-up URLs on purpose: only the look is compared.

Two things are checked for each theme (hills and city):
  1. Every picture of a fresh build is equal to the reference, pixel by pixel (the PNG files themselves may differ).
     The font files and the licence text next to them are equal byte by byte. No file is missing and none is new.
  2. The manifest (theme.json) is equal to the reference, layer by layer and rule by rule, except for the paths in
     reference_lib.ALLOWED_MANIFEST_DIFFERENCES: name, author, version, the two data URLs and the "location" key of the two
     data sources (the default build takes its place from the TV). A build with a place written in (--lat and --lon)
     is compared too, and for it the "location" key is not allowed.
The second half of this file proves that the check can fail: it damages a copy of a fresh build in one place (one pixel, one
moved layer, one changed show rule, ...) and expects the check to report exactly that.

Usage: python3 tests/test_reference.py          (needs Pillow)
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'generator'))

import reference_lib  # noqa: E402
import make_assets  # noqa: E402

REFERENCE = HERE / 'reference'
VARIANTS = ('hills', 'city')
_BUILDS = {}
_TEMP = tempfile.TemporaryDirectory()


def fresh_build(variant):
    """The folder of a fresh default build (made once per run)."""
    if variant not in _BUILDS:
        out = Path(_TEMP.name) / variant
        make_assets.make(variant, out)
        _BUILDS[variant] = out
    return _BUILDS[variant]


def fixed_place_build(variant):
    """The folder of a build with London written in (made once per run): what a build with --lat and --lon is made of."""
    key = 'fixed-' + variant
    if key not in _BUILDS:
        out = Path(_TEMP.name) / key
        make_assets.make(variant, out, place=('51.5', '-0.1'))
        _BUILDS[key] = out
    return _BUILDS[key]


def problems_of(variant, folder=None, manifest=None, allowed=reference_lib.ALLOWED_MANIFEST_DIFFERENCES):
    """All differences between a build folder (default: the fresh build) and the reference."""
    folder = folder or fresh_build(variant)
    reference_manifest, reference_files = reference_lib.load_reference(REFERENCE, variant)
    manifest = manifest or json.loads((Path(folder) / 'theme.json').read_text(encoding='utf-8'))
    return (reference_lib.compare_files(reference_lib.snapshot(folder), reference_files)
            + reference_lib.compare_manifests(manifest, reference_manifest, allowed))


class FreshBuildEqualsReference(unittest.TestCase):
    def test_hills(self):
        self.assertEqual(problems_of('hills'), [])

    def test_city(self):
        self.assertEqual(problems_of('city'), [])

    def test_a_build_with_a_place_equals_the_reference_without_the_location_key(self):
        for variant in VARIANTS:
            self.assertEqual(problems_of(variant, fixed_place_build(variant), allowed=reference_lib.ALLOWED_FIXED_PLACE_DIFFERENCES), [], variant)

    def test_the_default_build_differs_from_the_reference_in_the_allowed_paths_and_in_nothing_else(self):
        """With no path allowed, the differences are exactly the allowed ones: the name, the author and the version of the theme,
        the two data URLs and the "location" key of the two data sources."""
        for variant in VARIANTS:
            manifest = json.loads((fresh_build(variant) / 'theme.json').read_text(encoding='utf-8'))
            found = problems_of(variant, manifest=manifest, allowed=())
            self.assertEqual(sorted(line.split(' ')[1] for line in found), sorted(reference_lib.ALLOWED_MANIFEST_DIFFERENCES), found)

    def test_the_reference_has_the_pictures(self):
        for variant in VARIANTS:
            files = reference_lib.load_reference(REFERENCE, variant)[1]
            pictures = [name for name, print_ in files.items() if not print_.startswith('file ')]
            self.assertEqual(len(pictures), 236 if variant == 'city' else 235, variant)     # the city has the picture of the lit windows too
            self.assertEqual('images/windows.png' in files, variant == 'city')
            self.assertEqual(sorted(name for name in files if name.startswith('fonts/')),
                             ['fonts/Arvo-Bold.ttf', 'fonts/OFL-arvo.txt', 'fonts/sky-big.json', 'fonts/sky-small.json'])


class TheCheckCanFail(unittest.TestCase):
    """Every damage below must be found. `damaged()` gives a private copy of a fresh build to damage."""

    def damaged(self, variant='hills'):
        folder = Path(tempfile.mkdtemp(dir=_TEMP.name))
        shutil.copytree(fresh_build(variant), folder / 'theme')
        return folder / 'theme'

    def manifest_of(self, folder):
        return json.loads((folder / 'theme.json').read_text(encoding='utf-8'))

    def layer(self, manifest, layer_id):
        return next(layer for layer in manifest['layers'] if layer['id'] == layer_id)

    def test_one_changed_pixel(self):
        from PIL import Image
        for variant in VARIANTS:
            folder = self.damaged(variant)
            path = folder / 'animations' / 'rain' / '000.png'
            with Image.open(path) as image:
                image = image.convert('RGBA')
            r, g, b, a = image.getpixel((10, 10))
            image.putpixel((10, 10), (r, g, b, a ^ 1))     # one value of one pixel, one step
            image.save(path)
            found = problems_of(variant, folder)
            self.assertEqual(len(found), 1, found)
            self.assertIn('animations/rain/000.png differs', found[0])

    def test_the_same_pixels_in_another_png_file_are_equal(self):
        from PIL import Image
        folder = self.damaged()
        path = folder / 'images' / 'sun.png'
        with Image.open(path) as image:
            image = image.convert('RGBA')
        image.save(path, optimize=True, compress_level=9)
        self.assertEqual(problems_of('hills', folder), [])

    def test_one_moved_layer(self):
        for variant in VARIANTS:
            folder = self.damaged(variant)
            manifest = self.manifest_of(folder)
            self.layer(manifest, 'time')['x'] += 1
            found = problems_of(variant, folder, manifest)
            self.assertEqual(found, ['manifest: layers[time].x is 11, the reference has 10'])

    def test_one_changed_show_rule(self):
        for variant in VARIANTS:
            folder = self.damaged(variant)
            manifest = self.manifest_of(folder)
            rule = self.layer(manifest, 'rain-a')['show'][0]
            self.assertEqual(rule['in'][0], [51, 57])
            rule['in'][0] = [51, 58]
            found = problems_of(variant, folder, manifest)
            self.assertEqual(found, ['manifest: layers[rain-a].show[0].in[0][1] is 58, the reference has 57'])

    def test_one_changed_binding(self):
        folder = self.damaged()
        manifest = self.manifest_of(folder)
        self.layer(manifest, 'sun')['bind']['x']['input'] = [10, 121]
        found = problems_of('hills', folder, manifest)
        self.assertEqual(len(found), 1, found)

    def test_two_layers_swapped(self):
        folder = self.damaged()
        manifest = self.manifest_of(folder)
        layers = manifest['layers']
        first, second = [i for i, layer in enumerate(layers) if layer['id'] in ('sun', 'sky-grey-fog')]
        layers[first], layers[second] = layers[second], layers[first]
        found = problems_of('hills', folder, manifest)
        self.assertTrue(any('another order' in line for line in found), found)

    def test_a_layer_less(self):
        folder = self.damaged()
        manifest = self.manifest_of(folder)
        manifest['layers'] = [layer for layer in manifest['layers'] if layer['id'] != 'stale-wipe']
        found = problems_of('hills', folder, manifest)
        self.assertTrue(any('stale-wipe' in line for line in found), found)

    def test_a_missing_and_a_new_file(self):
        folder = self.damaged()
        (folder / 'animations' / 'fog' / '003.png').unlink()
        shutil.copyfile(folder / 'images' / 'sun.png', folder / 'images' / 'moon.png')
        found = problems_of('hills', folder)
        self.assertEqual(sorted(found), ['file animations/fog/003.png is missing', 'file images/moon.png is new'])

    def test_a_changed_font_file(self):
        folder = self.damaged()
        path = folder / 'fonts' / 'sky-small.json'
        path.write_text(path.read_text(encoding='utf-8').replace('"size": 20', '"size": 21'), encoding='utf-8')
        found = problems_of('hills', folder)
        self.assertEqual(len(found), 1, found)
        self.assertIn('fonts/sky-small.json differs', found[0])

    def test_the_allowed_differences_are_allowed(self):
        for variant in VARIANTS:
            folder = self.damaged(variant)
            manifest = self.manifest_of(folder)
            manifest['theme'].update(name='Another name', author='another author', version='9.9.9')
            for source in manifest['data']:
                source['url'] = 'http://api.open-meteo.com/v1/forecast?latitude=1&longitude=2'
                source['location'] = True
            self.assertEqual(problems_of(variant, folder, manifest), [])

    def test_only_the_listed_paths_are_allowed(self):
        self.assertEqual(sorted(reference_lib.ALLOWED_MANIFEST_DIFFERENCES),
                         ['data[d].location', 'data[d].url', 'data[w].location', 'data[w].url', 'theme.author', 'theme.name', 'theme.version'])
        self.assertEqual(sorted(reference_lib.ALLOWED_FIXED_PLACE_DIFFERENCES),
                         ['data[d].url', 'data[w].url', 'theme.author', 'theme.name', 'theme.version'])

    def test_a_location_key_is_found_in_a_build_with_a_place(self):
        folder = fixed_place_build('hills')
        manifest = self.manifest_of(folder)
        manifest['data'][0]['location'] = True
        found = problems_of('hills', folder, manifest, allowed=reference_lib.ALLOWED_FIXED_PLACE_DIFFERENCES)
        self.assertEqual(found, ['manifest: data[w].location is new (value True)'])

    def test_another_key_of_a_data_source_is_found_next_to_the_allowed_one(self):
        folder = self.damaged()
        manifest = self.manifest_of(folder)
        manifest['data'][0]['insecureTls'] = True       # not on the list: found even next to the allowed "location"
        found = problems_of('hills', folder, manifest)
        self.assertEqual(found, ['manifest: data[w].insecureTls is new (value True)'])

    def test_the_other_theme_keys_count(self):
        folder = self.damaged()
        manifest = self.manifest_of(folder)
        manifest['theme']['id'] = 'sky-other'
        manifest['data'][0]['interval'] = 900
        manifest['display']['background'] = '#000000'
        found = problems_of('hills', folder, manifest)
        self.assertEqual(len(found), 3, found)

    def test_the_two_variants_are_not_the_same_reference(self):
        folder = self.damaged('hills')
        manifest = self.manifest_of(folder)
        self.assertNotEqual(problems_of('city', folder, manifest), [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
