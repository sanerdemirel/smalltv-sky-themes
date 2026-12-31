#!/usr/bin/env python3
"""Builds the two themes: draws the pictures and the manifests into sky-hills/ and sky-city/, then packs each folder into
a package with the packer of smalltv-mod. With --out each theme gets a second package with a 12-hour clock and AM/PM
(sky-hills-12h.stheme, sky-city-12h.stheme); its folder is made in a temporary folder and not kept. packages/ of this
repository holds the two standard packages (24-hour clock) only, so a build without --out makes no 12-hour ones.

Without a place (the default) the themes take their place from the TV (those packages need the firmware release that has
the device location in a data URL).
With --lat and --lon the same packages are built with that place written in (any firmware from 3.17.0 on).

Each theme also comes in other KINDS: the temperature in °F, the rain in inch, each with either clock (8 kinds of a theme).
Those are not kept in this repository: ask for them with --clock, --temperature and --rain (one kind of both themes) or
--all-kinds, and give --out a folder of its own. The file name says what differs from the standard, for example
sky-city-12h-fahrenheit-inch.stheme.

Usage:
  SMALLTV_MOD=/path/to/smalltv-mod python3 generator/build.py [--lat LAT --lon LON | --urls-from theme.json] [--out DIR]
  python3 generator/build.py --folders-only        (draw the folders only: no checkout of smalltv-mod is needed)
  SMALLTV_MOD=... python3 generator/build.py --temperature fahrenheit --rain inch --out DIR      (one kind of both themes)
  SMALLTV_MOD=... python3 generator/build.py --all-kinds --out DIR                               (all 16 packages)

  --lat, --lon     a fixed place the weather is asked for, as plain decimals (for example 51.5 and -0.1); they go together
  --urls-from FILE copy the two data URLs from another theme.json instead
  --out DIR        write sky-hills, sky-city and packages into DIR (default: the top folder of this repository)
  --mod DIR        the checkout of smalltv-mod (default: the environment variable SMALLTV_MOD)
  --folders-only   do not pack (draws sky-hills and sky-city only; with a kind, a folder for each kind asked for)
  --clock 12|24, --temperature celsius|fahrenheit, --rain mm|inch
                   one kind of both themes: DIR/packages/<name>.stheme; what is not given is 24, celsius, mm
  --all-kinds      all 8 kinds of both themes

smalltv-mod must be a release or a branch that allows 40 layers (Sky Hills has 35, Sky City 36; the 12-hour packages one more
each) and, for the packages that take the place from the TV, has the device location. The packer needs Pillow and a C++ compiler (it validates the package with the firmware's
own parser, see tools/theme_native.py there).
It prints the size, the layers and the show rules of each package and ends with the line "sky build done".
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))

import make_assets  # noqa: E402
import theme_json  # noqa: E402

THEMES = ('hills', 'city')
LAYER_LIMIT = '40'


def packer_of(mod):
    return Path(mod) / 'tools' / 'smalltv_theme.py'


def pack(mod, folder, package):
    """Packs a theme folder with the packer of smalltv-mod; it validates the package too."""
    packer = packer_of(mod)
    env = dict(os.environ)
    env.setdefault('SMALLTV_THEME_MAX_LAYERS', LAYER_LIMIT)
    package.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(packer), 'build', str(folder), str(package)], check=True, env=env)


def describe(package, manifest):
    """A line for a package."""
    rules = sum(len(layer.get('show', [])) for layer in manifest['layers'])
    return f'{package.name}: {package.stat().st_size} bytes, {len(manifest["layers"])} layers, {rules} show rules'


def build_kinds(args, out, kinds, place):
    """These kinds of both themes: a package each in out/packages (their folders are made in a temporary folder), or with
    --folders-only a theme folder each in `out`."""
    for variant in THEMES:
        for clock, temperature, rain in kinds:
            stem = theme_json.file_stem(variant, clock, temperature, rain)
            with tempfile.TemporaryDirectory() as scratch:
                folder = (out if args.folders_only else Path(scratch)) / stem
                manifest = make_assets.make(variant, folder, args.urls_from, place=place, clock=clock, temperature=temperature, rain=rain)
                if args.folders_only:
                    print(f'{stem}: {len(manifest["layers"])} layers, written to {folder}', flush=True)
                    continue
                package = out / 'packages' / f'{stem}.stheme'
                pack(args.mod, folder, package)
                print(describe(package, manifest), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--lat', help='latitude of the place, for example 51.5')
    parser.add_argument('--lon', help='longitude of the place, for example -0.1')
    parser.add_argument('--urls-from', help='copy the two data URLs from this theme.json')
    parser.add_argument('--out', help='the folder that gets sky-hills, sky-city and packages (default: the top folder of this repository)')
    parser.add_argument('--mod', default=os.environ.get('SMALLTV_MOD'), help='the checkout of smalltv-mod (default: $SMALLTV_MOD)')
    parser.add_argument('--folders-only', action='store_true', help='draw the folders, do not pack them')
    parser.add_argument('--clock', type=int, choices=list(theme_json.CLOCKS), help='one kind: the clock (default with a kind: 24)')
    parser.add_argument('--temperature', choices=list(theme_json.TEMPERATURES), help='one kind: the temperature (default: celsius)')
    parser.add_argument('--rain', choices=list(theme_json.RAINS), help='one kind: the rain (default: mm)')
    parser.add_argument('--all-kinds', action='store_true', help='all eight kinds of both themes')
    args = parser.parse_args(argv)
    one_kind = (args.clock, args.temperature, args.rain) != (None, None, None)
    if one_kind and args.all_kinds:
        parser.error('--all-kinds cannot be used with --clock, --temperature or --rain')
    if (one_kind or args.all_kinds) and not args.out:
        parser.error('--clock, --temperature, --rain and --all-kinds need a folder of their own: give --out')
    kinds = []      # none: the build of this repository (the two folders and the four packages)
    if args.all_kinds:
        kinds = theme_json.kinds()
    elif one_kind:
        kinds = [(args.clock or 24, args.temperature or 'celsius', args.rain or 'mm')]
    if (args.lat is None) != (args.lon is None):
        parser.error('--lat and --lon go together: give both or neither')
    if args.urls_from and args.lat is not None:
        parser.error('--urls-from cannot be used with --lat and --lon')
    place = None
    if args.lat is not None:
        place = (args.lat, args.lon)
    # Everything that can be wrong with the URLs is found before anything is written.
    try:
        for clock, temperature, rain in kinds or theme_json.kinds()[:1]:
            if args.urls_from and theme_json.is_split(temperature, rain):
                parser.error('--urls-from cannot be used with °F or inch: the URLs of another theme.json ask for °C and mm')
            if place:
                theme_json.weather_urls(*place, temperature=temperature, rain=rain)
        if args.urls_from:
            make_assets.urls_of(args.urls_from)
    except ValueError as error:
        parser.error(str(error))
    if not args.folders_only and not args.mod:
        parser.error('the packer is in smalltv-mod: set SMALLTV_MOD (or give --mod), or use --folders-only')
    if not args.folders_only and not packer_of(args.mod).exists():
        parser.error(f'{packer_of(args.mod)} not found: SMALLTV_MOD (or --mod) must name a checkout of smalltv-mod')
    out = Path(args.out) if args.out else here.parent
    # packages/ of the repository keeps the two standard packages only; a folder of one's own gets the 12-hour ones too.
    own_repository = out.resolve() == here.parent
    if kinds:
        build_kinds(args, out, kinds, place)
        print('sky build done', flush=True)
        return
    for variant in THEMES:
        folder = out / f'sky-{variant}'
        manifest = make_assets.make(variant, folder, args.urls_from, place=place)
        print(f'sky-{variant}: {len(manifest["layers"])} layers, written to {folder}', flush=True)
        if not args.folders_only:
            package = out / 'packages' / f'sky-{variant}.stheme'
            pack(args.mod, folder, package)
            print(describe(package, json.loads((folder / 'theme.json').read_text(encoding='utf-8'))), flush=True)
            if own_repository:
                continue
            # The 12-hour package: the same theme with another clock. No source folder is kept for it.
            with tempfile.TemporaryDirectory() as scratch:
                folder = Path(scratch) / f'sky-{variant}-12h'
                manifest = make_assets.make(variant, folder, args.urls_from, place=place, clock=12)
                package = out / 'packages' / f'sky-{variant}-12h.stheme'
                pack(args.mod, folder, package)
                print(describe(package, manifest), flush=True)
    print('sky build done', flush=True)


if __name__ == '__main__':
    main()
