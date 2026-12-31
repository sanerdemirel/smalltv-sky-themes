#!/usr/bin/env python3
"""Does generator/build.py run to its end on smalltv-mod, and does it give the same bytes twice?

Needs SMALLTV_MOD (a checkout of smalltv-mod that allows 40 layers), Pillow and a C++ compiler. Builds into temporary folders;
the folders and packages of this repository are not touched. Checks:
  B1 build.py exits 0 and its last line is "sky build done"; with --out the packer says "validated" for each of the four packages
     (24-hour and 12-hour clock; they take the place from the TV), and the build writes no folder in packages/
  B2 the hills have 35 layers and 31 show rules, the city 36 and 32 (the lit windows); the 12-hour packages have one layer,
     two show rules and one font more (the second time layer); the size is printed
  B3 the data URLs inside the packages: host api.open-meteo.com, at most 200 bytes, terrestrial_radiation, the place is {lat} and
     {lon} with "location": true, the weather is fetched every 600 s and the daily values every 3600 s
  B4 a second build gives the same bytes
  B5 the two packages in packages/ are what a fresh build gives (so a change of the generator needs a new build)
  B6 --lat and --lon give another place (a package with a place written in, no "location" key); a bad place or a missing SMALLTV_MOD
     stops with a message and writes nothing
  B7 an engine WITHOUT the location feature (SMALLTV_MOD_NO_LOCATION, optional) refuses a package that takes its place from the TV
     with a clear text and accepts the package of a build with a place written in
  B8 packages/ holds the two standard packages (24-hour clock) and nothing else
  B9 a build into the repository's own folders writes these two only, so no 12-hour package appears there; the same with
     --out naming that folder (this runs a copy of the generator, so nothing here changes)
(What differs between the 12-hour and the 24-hour packages is in test_clock12.py.)
Prints 'sky build test passed'.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD = ROOT / 'generator' / 'build.py'
sys.path.insert(0, str(HERE))
import package_lib  # noqa: E402

MOD = os.environ.get('SMALLTV_MOD')
FOLDERS = ('sky-hills', 'sky-city')                                            # the theme source folders
PACKAGES = ('sky-hills', 'sky-city', 'sky-hills-12h', 'sky-city-12h')           # the packages
FILES = sorted(f'{name}.stheme' for name in PACKAGES)
STANDARD = sorted(f'{name}.stheme' for name in FOLDERS)                        # what packages/ of the repository holds
_TEMP = tempfile.TemporaryDirectory()
_RUNS = {}


def run(name, *arguments, mod=MOD):
    """Runs build.py into the folder `name` of the temporary directory (once per name): (exit code, output, folder)."""
    if name not in _RUNS:
        out = Path(_TEMP.name) / name
        env = {k: v for k, v in os.environ.items() if k != 'SMALLTV_MOD'}
        if mod:
            env['SMALLTV_MOD'] = mod
        done = subprocess.run([sys.executable, '-W', 'ignore', str(BUILD), '--out', str(out), *arguments], capture_output=True, text=True, env=env)
        _RUNS[name] = (done.returncode, done.stdout + done.stderr, out)
    return _RUNS[name]


def manifest_of(package):
    entries = dict(package_lib.read_package(Path(package).read_bytes()))
    return json.loads(entries['theme.json'])


@unittest.skipUnless(MOD, 'needs SMALLTV_MOD (a checkout of smalltv-mod)')
class Build(unittest.TestCase):
    def test_b1_runs_to_its_end(self):
        code, output, out = run('first')
        self.assertEqual(code, 0, output[-800:])
        self.assertEqual(output.strip().splitlines()[-1], 'sky build done')
        self.assertEqual(output.count(' bytes (validated)'), 4, output)
        self.assertEqual(sorted(path.name for path in (out / 'packages').iterdir()), FILES,
                         'the default build writes the four packages and no folder')

    def test_b2_layers_and_sizes(self):
        _, output, out = run('first')
        for name in PACKAGES:
            package = out / 'packages' / f'{name}.stheme'
            manifest = manifest_of(package)
            rules = sum(len(layer.get('show', [])) for layer in manifest['layers'])
            city, half = name.startswith('sky-city'), name.endswith('-12h')
            layers = (36 if city else 35) + half       # the city has the lit windows; a 12-hour package has a second time layer
            self.assertEqual(len(manifest['layers']), layers, name)
            self.assertEqual(rules, (32 if city else 31) + 2 * half, name)   # one rule on each of the two time layers
            self.assertTrue(layers <= 40 and rules <= 36, f'{name}: {layers} layers, {rules} show rules')
            fonts = sorted({layer['font'] for layer in manifest['layers'] if 'font' in layer})
            self.assertEqual(fonts, ['sky-big', 'sky-cold', 'sky-small'] if half else ['sky-big', 'sky-small'], name)
            self.assertIn(f'{name}.stheme: {package.stat().st_size} bytes, {layers} layers, {rules} show rules', output)
            self.assertLess(package.stat().st_size, 3 * 1024 * 1024)

    def test_b3_the_data_inside_the_packages(self):
        _, _, out = run('first')
        for name in PACKAGES:
            for source in manifest_of(out / 'packages' / f'{name}.stheme')['data']:
                url = source['url']
                self.assertTrue(url.startswith('http://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&'), url)
                self.assertLessEqual(len(url.encode()), 200 - 13 + 10)       # the firmware counts {lat} as 6 bytes and {lon} as 7 (2 decimals)
                self.assertIs(source['location'], True)
            weather = manifest_of(out / 'packages' / f'{name}.stheme')['data'][0]['url']
            self.assertIn('terrestrial_radiation', weather)

    def test_b3_the_intervals_inside_the_packages(self):
        # The weather is fetched every 600 s (10 minutes) and the daily values every 3600 s, in all packages.
        _, _, out = run('first')
        for name in PACKAGES:
            data = {s['id']: s['interval'] for s in manifest_of(out / 'packages' / f'{name}.stheme')['data']}
            self.assertEqual(data, {'w': 600, 'd': 3600}, name)

    def test_b3_a_build_with_a_place_differs_in_the_place_and_nothing_else(self):
        _, _, out = run('first')
        _, _, placed = run('place-london', '--lat', '51.5', '--lon', '-0.1')
        for name in PACKAGES:
            device = manifest_of(out / 'packages' / f'{name}.stheme')
            fixed = manifest_of(placed / 'packages' / f'{name}.stheme')
            for source in device['data']:
                source.pop('location')
                source['url'] = source['url'].replace('{lat}', '51.5').replace('{lon}', '-0.1')
            self.assertEqual(device, fixed, name)

    def test_b4_the_same_bytes_twice(self):
        _, _, one = run('first')
        code, output, two = run('second')
        self.assertEqual(code, 0, output[-800:])
        for name in PACKAGES:
            self.assertEqual((one / 'packages' / f'{name}.stheme').read_bytes(), (two / 'packages' / f'{name}.stheme').read_bytes(), name)

    def test_b9_a_build_of_the_repository_writes_the_two_standard_packages(self):
        with tempfile.TemporaryDirectory() as scratch:
            shutil.copytree(ROOT / 'generator', Path(scratch) / 'generator', ignore=shutil.ignore_patterns('__pycache__'))
            for arguments in ([], ['--out', scratch]):
                done = subprocess.run([sys.executable, '-W', 'ignore', str(Path(scratch) / 'generator' / 'build.py'), *arguments],
                                      capture_output=True, text=True, env=dict(os.environ, SMALLTV_MOD=MOD))
                self.assertEqual(done.returncode, 0, done.stdout[-800:] + done.stderr[-800:])
                self.assertEqual(done.stdout.count(' bytes (validated)'), 2, arguments)
                self.assertEqual(sorted(path.name for path in (Path(scratch) / 'packages').iterdir()), STANDARD, arguments)
                for name in STANDARD:
                    self.assertEqual((Path(scratch) / 'packages' / name).read_bytes(), (ROOT / 'packages' / name).read_bytes(), name)

    def test_b5_the_packages_in_the_repository_are_fresh(self):
        _, _, out = run('first')
        for name in FOLDERS:
            self.assertEqual((ROOT / 'packages' / f'{name}.stheme').read_bytes(), (out / 'packages' / f'{name}.stheme').read_bytes(), name)
        for name in FOLDERS:
            self.assertEqual((ROOT / name / 'theme.json').read_bytes(), (out / name / 'theme.json').read_bytes(), name)
            for path in sorted((out / name).rglob('*.png')):
                self.assertEqual(path.read_bytes(), (ROOT / name / path.relative_to(out / name)).read_bytes(), path)

    def test_b5_the_folder_of_the_repository_takes_its_place_from_the_tv(self):
        for name in ('sky-hills', 'sky-city'):
            for source in json.loads((ROOT / name / 'theme.json').read_text(encoding='utf-8'))['data']:
                self.assertIn('latitude={lat}&longitude={lon}', source['url'])
                self.assertIs(source['location'], True)

    def test_b6_another_place(self):
        code, output, out = run('place', '--lat', '48.9', '--lon', '2.4')
        self.assertEqual(code, 0, output[-800:])
        for name in PACKAGES:
            for source in manifest_of(out / 'packages' / f'{name}.stheme')['data']:
                self.assertIn('latitude=48.9&longitude=2.4&', source['url'])
                self.assertNotIn('location', source)
        self.assertEqual(sorted(path.name for path in (out / 'packages').iterdir()), FILES,
                         'a place of your own builds the four packages and no folder')
        self.assertEqual(output.count(' bytes (validated)'), 4, output)


OLD_MOD = os.environ.get('SMALLTV_MOD_NO_LOCATION')


@unittest.skipUnless(MOD and OLD_MOD, 'needs SMALLTV_MOD and SMALLTV_MOD_NO_LOCATION (a checkout of smalltv-mod from before the location feature)')
class EngineWithoutTheFeature(unittest.TestCase):
    """B7. A firmware from before the feature refuses a package that takes its place from the TV, and says why; it accepts the
    package with the place written in. (The engine at SMALLTV_MOD_NO_LOCATION is the tag v3.18.0, the last release before the feature.)"""

    def validate(self, mod, package):
        env = dict(os.environ, SMALLTV_THEME_MAX_LAYERS='40')
        done = subprocess.run([sys.executable, str(Path(mod) / 'tools' / 'smalltv_theme.py'), 'validate', str(package)],
                              capture_output=True, text=True, env=env)
        return done.returncode, done.stdout + done.stderr

    def test_b7_the_old_engine_refuses_the_package_that_takes_its_place_from_the_tv(self):
        _, _, out = run('first')
        for name in PACKAGES:
            code, text = self.validate(OLD_MOD, out / 'packages' / f'{name}.stheme')
            self.assertNotEqual(code, 0, text)
            self.assertIn('data[0].location: unknown field', text)       # the text TECHNICAL.md quotes

    def test_b7_the_old_engine_accepts_a_package_with_a_place_written_in(self):
        _, _, out = run('place', '--lat', '48.9', '--lon', '2.4')
        for name in PACKAGES:
            code, text = self.validate(OLD_MOD, out / 'packages' / f'{name}.stheme')
            self.assertEqual(code, 0, text)

    def test_b7_the_engine_with_the_feature_accepts_both_kinds(self):
        _, _, out = run('first')
        _, _, placed = run('place', '--lat', '48.9', '--lon', '2.4')
        for name in PACKAGES:
            for folder in (out, placed):
                code, text = self.validate(MOD, folder / 'packages' / f'{name}.stheme')
                self.assertEqual(code, 0, text)


class BuildWithoutTheChecks(unittest.TestCase):
    def test_b8_the_two_standard_packages_and_nothing_else(self):
        self.assertEqual(sorted(path.name for path in (ROOT / 'packages').iterdir()), STANDARD)

    def test_b6_a_bad_place_stops(self):
        code, output, out = run('bad', '--folders-only', '--lat', '95', '--lon', '0', mod='')
        self.assertNotEqual(code, 0)
        self.assertIn('latitude', output)
        self.assertFalse(out.exists())

    def test_b6_one_value_of_the_place_stops(self):
        code, output, out = run('one', '--folders-only', '--lat', '1', mod='')
        self.assertNotEqual(code, 0)
        self.assertIn('--lat and --lon', output)
        self.assertFalse(out.exists())

    def test_b6_urls_from_and_a_place_stop(self):
        code, output, out = run('both', '--folders-only', '--lat', '1', '--lon', '2', '--urls-from', 'x.json', mod='')
        self.assertNotEqual(code, 0)
        self.assertIn('--urls-from cannot be used with --lat and --lon', output)
        self.assertFalse(out.exists())

    def test_b6_no_checkout_stops(self):
        code, output, out = run('nomod', mod='')
        self.assertNotEqual(code, 0)
        self.assertIn('SMALLTV_MOD', output)
        self.assertFalse(out.exists())

    def test_b6_a_wrong_checkout_stops(self):
        code, output, out = run('wrongmod', mod=_TEMP.name)
        self.assertNotEqual(code, 0)
        self.assertIn('smalltv_theme.py', output)
        self.assertFalse(out.exists(), 'nothing is drawn before the packer is found')

    def test_folders_only_writes_the_folders(self):
        code, output, out = run('folders', '--folders-only', mod='')
        self.assertEqual(code, 0, output[-800:])
        self.assertTrue((out / 'sky-hills' / 'theme.json').exists() and (out / 'sky-city' / 'theme.json').exists())
        self.assertFalse((out / 'packages').exists())


if __name__ == '__main__':
    result = unittest.main(exit=False, verbosity=2).result
    if result.wasSuccessful():
        print('sky build test passed')
    sys.exit(0 if result.wasSuccessful() else 1)
