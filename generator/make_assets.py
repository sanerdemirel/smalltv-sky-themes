#!/usr/bin/env python3
"""Draws the Sky Hills and Sky City themes: the pictures, the fonts and the manifest, as a theme source folder.

Usage: python3 make_assets.py [hills|city|both] [--out DIR] [--lat LAT --lon LON | --urls-from theme.json]
  default: both, into sky-hills and sky-city in the top folder of this repository.
  --out DIR        write one theme into DIR (it needs hills or city, not both)
  --lat, --lon     a fixed place the weather is asked for, as plain decimals with at most 4 decimals (for example 51.5 and
                   -0.1); they go together. Without them the place comes from the TV ({lat} and {lon} in the URLs and
                   "location": true in the data sources; the firmware needs the release that has the device location)
  --urls-from FILE copy the two data URLs from another theme.json. The cloud value
                   and the sun value the theme needs are added or changed in them. It cannot be used with --lat and --lon.
Requires Pillow. The art lives in small modules, so a part can be swapped without touching the rest:
  strip_art (hills, city)  sky_art (sun, moon, stars)  cloud_art  precip_art (rain, snow, showers)
  fog_art  thunder_art  wind_art (streaks, sway, windsock/flag)  stale_art       the numbers are in layout.py
`build.py` calls this and packs the folders into packages.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))

import cloud_art  # noqa: E402
import fog_art  # noqa: E402
import layout  # noqa: E402
import precip_art  # noqa: E402
import sky_art  # noqa: E402
import stale_art  # noqa: E402
import strip_art  # noqa: E402
import theme_json  # noqa: E402
import thunder_art  # noqa: E402
import wind_art  # noqa: E402

SHARED_ART = (sky_art, cloud_art, precip_art, fog_art, thunder_art, stale_art)


def art_files(variant, flag=layout.FLAG_DEFAULT, plan=wind_art.DEFAULT_PLAN):
    """{relative path: PIL image} for one theme (the wind art depends on the strip and, for the city, on the flag colour;
    `plan` says how many pictures the wind layers get: wind_art.PLANS)."""
    files = strip_art.make(variant)
    for module in SHARED_ART:
        files.update(module.make())
    files.update(wind_art.make(variant, flag, plan))
    return files


def write_fonts(out, clock=24):
    """The fonts of a theme folder: the font files, the licence text and one .json for each package font. The licence of
    Arvo Bold goes with the two SkyClock fonts too (they are changed copies under the same licence)."""
    fonts = out / 'fonts'
    fonts.mkdir(parents=True, exist_ok=True)
    package_fonts = {name: (layout.FONT_FILE, size, glyphs) for name, (size, glyphs) in layout.FONTS.items()}
    if clock == 12:
        package_fonts.update(layout.CLOCK_FONTS)
    used = set()
    for name, (file, size, glyphs) in package_fonts.items():
        used.add(file)
        (fonts / f'{name}.json').write_text(json.dumps({'file': file, 'size': size, 'glyphs': glyphs}) + '\n', encoding='utf-8', newline='\n')
    for file in sorted(used | {'OFL-arvo.txt'}):
        shutil.copyfile(here / 'fonts' / file, fonts / file)


def urls_of(path):
    """The two URLs of another theme.json, for a theme with °C and mm. Raises ValueError for a theme with °F or inch: its
    temperature comes from the day's source, so its URLs do not fit."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    urls = {d['id']: d['url'] for d in data['data']}
    if 'current=' in urls['d']:
        raise ValueError(f'{path} is a theme with °F or inch: its URLs cannot be copied (use --lat and --lon)')
    return urls['w'], urls['d']


def make(variant, out, urls_from=None, flag=layout.FLAG_DEFAULT, plan=wind_art.DEFAULT_PLAN, showers=None, top_light=None, peek=None,
         place=None, clock=24, temperature='celsius', rain='mm'):
    """Writes one theme into the folder `out` and returns its manifest.
    `clock`: 24 or 12; `temperature`: 'celsius' or 'fahrenheit'; `rain`: 'mm' or 'inch' (build.py keeps a folder of the kind
    with 24, celsius and mm only).
    The data URLs come from the theme.json named by `urls_from`, else from `place` (latitude, longitude as text), else they take
    the place from the TV (the default). A manifest gets "location": true exactly when its URLs have {lat} and {lon}."""
    if urls_from and theme_json.is_split(temperature, rain):
        raise ValueError('the URLs of another theme.json cannot be used with °F or inch: they ask for °C and mm')
    url_w, url_d = urls_of(urls_from) if urls_from else theme_json.weather_urls(*(place or ()), temperature=temperature, rain=rain)
    lights = strip_art.windows_box() if variant == 'city' else None     # only the city has lit windows
    manifest = theme_json.manifest(variant, strip_art.strip_y(variant), wind_art.boxes(variant, flag, plan), url_w, url_d, plan, showers, top_light, peek, lights,
                                   clock, temperature, rain)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, image in art_files(variant, flag, plan).items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path)
    write_fonts(out, clock)
    (out / 'theme.json').write_text(theme_json.dumps(manifest), encoding='utf-8', newline='\n')    # (the same bytes on Windows too)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('variant', nargs='?', default='both', choices=['hills', 'city', 'both'])
    parser.add_argument('--out')
    parser.add_argument('--lat', help='latitude of the place, for example 51.5')
    parser.add_argument('--lon', help='longitude of the place, for example -0.1')
    parser.add_argument('--urls-from', help='copy the two data URLs from this theme.json')
    args = parser.parse_args(argv)
    if args.out and args.variant == 'both':
        parser.error('--out needs one theme: hills or city')
    if (args.lat is None) != (args.lon is None):
        parser.error('--lat and --lon go together: give both or neither')
    if args.urls_from and args.lat is not None:
        parser.error('--urls-from cannot be used with --lat and --lon')
    place = None
    if args.lat is not None:
        place = (args.lat, args.lon)
        try:
            theme_json.weather_urls(*place)
        except ValueError as error:
            parser.error(str(error))
    for variant in ('hills', 'city') if args.variant == 'both' else (args.variant,):
        out = Path(args.out) if args.out else here.parent / f'sky-{variant}'
        manifest = make(variant, out, args.urls_from, place=place)
        print(f'sky-{variant}: {len(manifest["layers"])} layers, written to {out.name}')


if __name__ == '__main__':
    main()
