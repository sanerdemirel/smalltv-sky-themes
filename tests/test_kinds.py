#!/usr/bin/env python3
"""Does generator/build.py make any kind of a theme: a 24 or 12 hour clock (--clock), °C or °F (--temperature), mm or inch
(--rain), or all of them (--all-kinds)?

Needs SMALLTV_MOD (a checkout of smalltv-mod that allows 40 layers), Pillow and a C++ compiler. Builds into temporary folders.
  K1 --all-kinds writes the 16 packages and nothing else; each is validated, and a line says its size, layers and show rules
  K2 the packer of smalltv-mod accepts all 16; the names in the TV's list, the IDs
  K3 the same input gives the same bytes; the four kinds with °C and mm are those of version 1.2.0 (test_units.py pins their
     SHA-256), and the two with a 24-hour clock are the packages of this repository, byte for byte
  K4 --clock, --temperature and --rain give that kind of both themes (what is not given is the standard), the same bytes as in
     --all-kinds; also with a place written in, and as folders (--folders-only)
  K5 a wrong call stops with a message and writes nothing: a kind without --out, --all-kinds with a kind, a unit that does
     not exist, --urls-from with °F or inch
  K6 between the eight kinds of a theme only theme.json differs, and the fonts of the time between the two clocks
     (what a page that puts a package together from shared parts needs); the sizes are printed

Usage: python3 tests/test_kinds.py
"""
import hashlib
import itertools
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
sys.path.insert(0, str(HERE))

import package_lib  # noqa: E402
import test_build  # noqa: E402  (its run() builds once per name into a temporary folder)
import test_units  # noqa: E402  (the pinned SHA-256 of the four packages of version 1.2.0)

THEMES = {'sky-hills': 'Sky Hills', 'sky-city': 'Sky City'}


def stem(theme, clock, temperature, rain):
    return theme + ('-12h' if clock == 12 else '') + ('-fahrenheit' if temperature == 'fahrenheit' else '') + (
        '-inch' if rain == 'inch' else '')


def display_name(theme, clock, temperature, rain):
    return THEMES[theme] + (' 12h' if clock == 12 else '') + (' F' if temperature == 'fahrenheit' else '') + (
        ' in' if rain == 'inch' else '')


KINDS = list(itertools.product((24, 12), ('celsius', 'fahrenheit'), ('mm', 'inch')))
STEMS = sorted(stem(theme, *kind) for theme in THEMES for kind in KINDS)


def entries_of(package):
    return dict(package_lib.read_package(Path(package).read_bytes()))


def manifest_of(package):
    return json.loads(entries_of(package)['theme.json'])


@unittest.skipUnless(test_build.MOD, 'needs SMALLTV_MOD (a checkout of smalltv-mod)')
class Kinds(unittest.TestCase):
    def built(self, name, *arguments):
        code, output, out = test_build.run(name, *arguments)
        self.assertEqual(code, 0, output[-1500:])
        return output, out

    def all_kinds(self):
        return self.built('all-kinds', '--all-kinds')

    def test_k1_sixteen_packages_and_nothing_else(self):
        output, out = self.all_kinds()
        self.assertEqual(sorted(path.name for path in out.iterdir()), ['packages'])
        self.assertEqual(sorted(path.name for path in (out / 'packages').iterdir()), sorted(f'{s}.stheme' for s in STEMS))
        self.assertEqual(len(STEMS), 16)
        self.assertEqual(output.count(' bytes (validated)'), 16, output[-1500:])
        self.assertEqual(output.strip().splitlines()[-1], 'sky build done')
        for name in STEMS:
            package = out / 'packages' / f'{name}.stheme'
            manifest = manifest_of(package)
            rules = sum(len(item.get('show', [])) for item in manifest['layers'])
            line = f'{name}.stheme: {package.stat().st_size} bytes, {len(manifest["layers"])} layers, {rules} show rules'
            self.assertIn(line, output)
            self.assertTrue(len(manifest['layers']) <= 40 and rules <= 36, line)
            print('  ' + line)

    def test_k2_the_packer_accepts_all_names_and_ids(self):
        _, out = self.all_kinds()
        env = dict(os.environ, SMALLTV_THEME_MAX_LAYERS='40')
        for theme, kind in itertools.product(THEMES, KINDS):
            package = out / 'packages' / f'{stem(theme, *kind)}.stheme'
            done = subprocess.run([sys.executable, str(Path(test_build.MOD) / 'tools' / 'smalltv_theme.py'), 'validate', str(package)],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(done.returncode, 0, f'{package.name}: {done.stdout}{done.stderr}')
            manifest = manifest_of(package)
            self.assertEqual((manifest['theme']['id'], manifest['theme']['name']), (theme, display_name(theme, *kind)))

    def test_k3_the_same_bytes_twice_and_todays_packages(self):
        _, one = self.all_kinds()
        _, two = self.built('all-kinds-again', '--all-kinds')
        for name in STEMS:
            self.assertEqual((one / 'packages' / f'{name}.stheme').read_bytes(), (two / 'packages' / f'{name}.stheme').read_bytes(), name)
        for theme, clock in itertools.product(THEMES, (24, 12)):
            name = stem(theme, clock, 'celsius', 'mm')
            data = (one / 'packages' / f'{name}.stheme').read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), test_units.TODAY_PACKAGES[name], name)
            if clock == 24:         # the two that the repository keeps
                self.assertEqual(data, (ROOT / 'packages' / f'{name}.stheme').read_bytes(), name)

    def check_kind(self, name, kind, *arguments):
        """A build of one kind: its two packages and nothing else, the bytes of --all-kinds."""
        output, out = self.built(name, *arguments)
        _, every = self.all_kinds()
        want = sorted(f'{stem(theme, *kind)}.stheme' for theme in THEMES)
        self.assertEqual(sorted(path.name for path in out.iterdir()), ['packages'], arguments)
        self.assertEqual(sorted(path.name for path in (out / 'packages').iterdir()), want, arguments)
        self.assertEqual(output.count(' bytes (validated)'), 2)
        for package in want:
            self.assertEqual((out / 'packages' / package).read_bytes(), (every / 'packages' / package).read_bytes(), package)

    def test_k4_one_kind(self):
        self.check_kind('one-all', (12, 'fahrenheit', 'inch'), '--clock', '12', '--temperature', 'fahrenheit', '--rain', 'inch')
        self.check_kind('one-rain', (24, 'celsius', 'inch'), '--rain', 'inch')
        self.check_kind('one-temperature', (24, 'fahrenheit', 'mm'), '--temperature', 'fahrenheit')
        self.check_kind('one-clock', (12, 'celsius', 'mm'), '--clock', '12')
        self.check_kind('one-standard', (24, 'celsius', 'mm'), '--clock', '24', '--temperature', 'celsius', '--rain', 'mm')

    def test_k4_one_kind_with_a_place_written_in(self):
        _, out = self.built('kind-place', '--temperature', 'fahrenheit', '--lat', '51.5', '--lon', '-0.1')
        for theme in THEMES:
            data = manifest_of(out / 'packages' / f'{theme}-fahrenheit.stheme')['data']
            for source in data:
                self.assertIn('latitude=51.5&longitude=-0.1&', source['url'])
                self.assertNotIn('location', source)
            self.assertIn('temperature_unit=fahrenheit', data[1]['url'])

    def test_k4_folders_only(self):
        code, output, out = test_build.run('kind-folders', '--folders-only', '--clock', '12', '--rain', 'inch', mod='')
        self.assertEqual(code, 0, output[-800:])
        self.assertEqual(sorted(path.name for path in out.iterdir()), ['sky-city-12h-inch', 'sky-hills-12h-inch'])
        manifest = json.loads((out / 'sky-city-12h-inch' / 'theme.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['theme']['name'], 'Sky City 12h in')

    def stops(self, name, needle, *arguments):
        code, output, out = test_build.run(name, *arguments, mod=test_build.MOD)
        self.assertNotEqual(code, 0, output[-800:])
        self.assertIn(needle, output, arguments)
        self.assertFalse(out.exists(), f'{arguments}: something was written')

    def test_k5_wrong_calls(self):
        self.stops('bad-both', '--all-kinds', '--all-kinds', '--rain', 'inch')
        self.stops('bad-temperature', '--temperature', '--temperature', 'kelvin')
        self.stops('bad-rain', '--rain', '--rain', 'cm')
        self.stops('bad-clock', '--clock', '--clock', '13')
        urls = str(ROOT / 'sky-hills' / 'theme.json')
        self.stops('bad-urls', '°F or inch', '--urls-from', urls, '--temperature', 'fahrenheit')
        self.stops('bad-urls-all', '°F or inch', '--urls-from', urls, '--all-kinds')

    def test_k5_urls_from_a_split_theme(self):
        code, output, out = test_build.run('split-source', '--folders-only', '--temperature', 'fahrenheit', mod='')
        self.assertEqual(code, 0, output[-800:])
        self.stops('bad-split', '°F or inch', '--urls-from', str(out / 'sky-hills-fahrenheit' / 'theme.json'))

    def test_k5_a_kind_needs_a_folder(self):
        # Without --out the build writes into the folder of the repository; this runs a COPY of the generator, so that a
        # build that does write there changes nothing here.
        with tempfile.TemporaryDirectory() as scratch:
            shutil.copytree(ROOT / 'generator', Path(scratch) / 'generator', ignore=shutil.ignore_patterns('__pycache__'))
            for arguments in (['--all-kinds'], ['--rain', 'inch'], ['--clock', '24']):
                done = subprocess.run([sys.executable, '-W', 'ignore', str(Path(scratch) / 'generator' / 'build.py'), '--folders-only',
                                       *arguments], capture_output=True, text=True)
                self.assertNotEqual(done.returncode, 0, arguments)
                self.assertIn('need a folder of their own: give --out', done.stderr, arguments)
                self.assertEqual([path.name for path in Path(scratch).iterdir()], ['generator'], arguments)

    @unittest.skipUnless(test_build.OLD_MOD, 'needs SMALLTV_MOD_NO_LOCATION (a checkout from before the device location)')
    def test_k7_a_firmware_without_the_device_location_takes_a_kind_with_a_place_written_in(self):
        # The second wipe of a split kind binds to the ages of the sources: an engine from before the location feature reads that too.
        _, placed = self.built('all-kinds-place', '--all-kinds', '--lat', '51.5', '--lon', '-0.1')
        _, device = self.all_kinds()
        env = dict(os.environ, SMALLTV_THEME_MAX_LAYERS='40')
        for name in STEMS:
            for out, accepted in ((placed, True), (device, False)):
                done = subprocess.run([sys.executable, str(Path(test_build.OLD_MOD) / 'tools' / 'smalltv_theme.py'), 'validate',
                                       str(out / 'packages' / f'{name}.stheme')], capture_output=True, text=True, env=env)
                self.assertEqual(done.returncode == 0, accepted, f'{name}: {done.stdout}{done.stderr}')

    def test_k6_what_the_kinds_of_a_theme_share(self):
        _, out = self.all_kinds()
        for theme in THEMES:
            every = {kind: entries_of(out / 'packages' / f'{stem(theme, *kind)}.stheme') for kind in KINDS}
            names = sorted({name for entries in every.values() for name in entries})
            same_everywhere, differs = [], {}
            for name in names:
                in_kinds = [kind for kind in KINDS if name in every[kind]]
                values = {every[kind][name] for kind in in_kinds}
                if len(in_kinds) == 8 and len(values) == 1:
                    same_everywhere.append(name)
                else:
                    differs[name] = (in_kinds, values)
            self.assertEqual(sorted(differs), ['fonts/sky-big.stf', 'fonts/sky-cold.stf', 'theme.json'], theme)
            big = differs['fonts/sky-big.stf']
            self.assertEqual(len(big[1]), 2, theme)                     # one per clock
            for clock in (24, 12):
                self.assertEqual(len({every[kind]['fonts/sky-big.stf'] for kind in KINDS if kind[0] == clock}), 1, theme)
            cold = differs['fonts/sky-cold.stf']
            self.assertEqual(([kind[0] for kind in cold[0]], len(cold[1])), ([12] * 4, 1), theme)
            self.assertEqual(len(differs['theme.json'][1]), 8, theme)
            # the order of the entries is one order: the 24-hour one is the 12-hour one without the added font
            orders = {kind: list(every[kind]) for kind in KINDS}
            for kind in KINDS:
                self.assertEqual(orders[kind], [n for n in orders[12, 'celsius', 'mm'] if n in every[kind]], (theme, kind))
            shared = sum(len(every[24, 'celsius', 'mm'][name]) for name in same_everywhere)
            print(f'\n  {theme}: {len(same_everywhere)} files, {shared} bytes, are the same in all 8 kinds: '
                  f'{sum(n.startswith("animations/") for n in same_everywhere)} animation pictures, '
                  f'{sum(n.startswith("images/") for n in same_everywhere)} images, '
                  f'{", ".join(n for n in same_everywhere if n.startswith("fonts/"))}')
            for kind in KINDS:
                sizes = {name: len(every[kind][name]) for name in every[kind] if name in differs}
                print(f'  {stem(theme, *kind)}: ' + ', '.join(f'{name} {size}' for name, size in sizes.items()))


if __name__ == '__main__':
    unittest.main(verbosity=2)
