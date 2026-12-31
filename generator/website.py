#!/usr/bin/env python3
"""Makes the website folder: the page on which a visitor picks a theme, a clock and the units, sees a picture of that choice
and downloads the finished .stheme file.

The 16 finished files are not in the folder. It holds the two standard packages (24-hour clock, °C, mm) and, for the other
14, only the few files that differ from the standard package of their theme (theme.json and the fonts of the time). The
page puts the chosen file together in the visitor's browser (web/assemble.mjs) and checks its size and SHA-256 against the
list (list.json) before it offers it.

Every file but index.html has a hash of its content in its path: f/<hash>/<name>, and c/<hash>/ for the page's own code.
So a page from a browser's cache never gets the files of another version: after an update the old paths are gone, and the
page says that it must be loaded again.

Usage:
  SMALLTV_MOD=/path/to/smalltv-mod python3 generator/website.py --out DIR

  --out DIR   the website folder to make; it must be empty or not exist
  --mod DIR   the checkout of smalltv-mod (default: the environment variable SMALLTV_MOD)
It needs what build.py needs. The same input gives the same bytes. It ends with the line "sky website done".
To try the folder: python3 -m http.server -d DIR, then open localhost, port 8000, in a browser (TECHNICAL.md).
"""
import argparse
import contextlib
import hashlib
import html
import io
import json
import os
import struct
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
sys.path.insert(0, str(here))

import build  # noqa: E402
import theme_json  # noqa: E402

WEB = root / 'web'
CODE_FILES = ('app.js', 'assemble.mjs', 'icon.svg', 'style.css')     # the page's own files, in one folder with one hash
THEME_NAMES = {name: shown for name, shown in theme_json.NAMES.values()}

# The one weather of the 16 preview pictures: rain showers by day (weather code 81, little middle cloud, so a blue sky).
# Temperatures in °C and rain in mm; °F and inch are computed from these.
PICTURE_TIME = '2026-11-24T10:08:00'       # a made-up day
TEMPERATURE, HIGH, LOW, RAIN = 22, 24, 14, 2.5
WIND, SUNLIGHT, MIDDLE_CLOUD, CODE = 8, 600, 30, 81


def read_package(data):
    """The entries of a package that the packer of smalltv-mod has just written, as [(path, bytes)]."""
    count = struct.unpack_from('<H', data, 4)[0]
    entries, at = [], 8
    for _ in range(count):
        path_size, size = struct.unpack_from('<HI', data, at)
        at += 6
        path = data[at:at + path_size].decode('ascii')
        entries.append((path, data[at + path_size:at + path_size + size]))
        at += path_size + size
    return entries


def write_package(entries):
    out = bytearray(b'STH1' + struct.pack('<HH', len(entries), 0))
    for path, data in entries:
        out += struct.pack('<HI', len(path), len(data)) + path.encode('ascii') + data
    return bytes(out)


def parts_of(base, whole):
    """What differs between a package and its base: [(path, bytes, before)]; `before` is the entry of the base in front of
    which a new file goes (None for a file that the base has). Raises ValueError when the base plus these parts would not be
    the package, byte for byte."""
    have = dict(base)
    parts = []
    for index, (path, data) in enumerate(whole):
        if have.get(path) == data:
            continue
        before = None
        if path not in have:
            before = next((later for later, _ in whole[index + 1:] if later in have), None)
        parts.append((path, data, before))
    # Put together as the page does it, to be sure that the facts this rests on still hold (no file of the base is missing
    # in a kind, and the order of the others is the same).
    again = list(base)
    for path, data, before in parts:
        paths = [name for name, _ in again]
        if path in paths:
            again[paths.index(path)] = (path, data)
        else:
            again.insert(paths.index(before), (path, data))
    if write_package(again) != write_package(whole):
        raise ValueError('a kind cannot be put together from the standard package of its theme and its own files')
    return parts


def converted(temperature, rain):
    """The values of the picture in these units, as the weather service would send them."""
    if temperature == 'fahrenheit':
        temperatures = [round(value * 9 / 5 + 32, 1) for value in (TEMPERATURE, HIGH, LOW)]
    else:
        temperatures = [TEMPERATURE, HIGH, LOW]
    water = f'{RAIN / 25.4:.3f}' if rain == 'inch' else f'{RAIN:.1f}'
    return temperatures, water


def picture(mod, package, temperature, rain):
    """The PNG of one package with the weather above, drawn by the firmware's own renderer."""
    from PIL import Image
    tools = str(Path(mod) / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    from theme_native import run

    (now, high, low), water = converted(temperature, rain)
    values = {'w.code': CODE, 'w.day': 1, 'w.temp': now, 'w.wind': WIND, 'w.rain': water, 'w.sun': SUNLIGHT,
              'w.mid': MIDDLE_CLOUD, 'w.age': 3, 'd.hi': high, 'd.lo': low}
    if theme_json.is_split(temperature, rain):      # the temperature comes with the values of the day
        values['d.temp'] = values.pop('w.temp')
        values['d.age'] = 3
    epoch = int(datetime.fromisoformat(PICTURE_TIME).replace(tzinfo=timezone.utc).timestamp())
    with tempfile.TemporaryDirectory() as scratch:
        raw = Path(scratch) / 'frame.rgb'
        run('preview', package, raw, epoch, 12, 1, *(f'{key}={value}' for key, value in values.items()))
        data = raw.read_bytes()
    if data[:12] != b'STP1' + struct.pack('<HHHH', 240, 240, 12, 1) or len(data) != 12 + 240 * 240 * 3:
        raise ValueError('the renderer of smalltv-mod gave an unexpected picture')
    out = io.BytesIO()
    Image.frombytes('RGB', (240, 240), data[12:]).save(out, 'PNG', optimize=True)
    return out.getvalue()


def description(theme, clock, temperature, rain):
    """The text alternative of a picture."""
    (now, high, low), water = converted(temperature, rain)
    scenery = 'hills' if theme == 'sky-hills' else 'a city'
    degrees = '°F' if temperature == 'fahrenheit' else '°C'
    amount = f'{float(water):.2f} inch' if rain == 'inch' else f'{water} mm'
    time = '10:08 AM' if clock == 12 else '10:08'
    return (f'{THEME_NAMES[theme]} with a {clock}-hour clock: a blue sky with sun, clouds and rain showers above {scenery}. '
            f'It reads {time}, {round(now)} {degrees}, high {round(high)}, low {round(low)}, rain {amount}.')


def make(mod):
    """The website as {path in the folder: bytes}."""
    files = {}

    def put(name, data):
        path = f'f/{hashlib.sha256(data).hexdigest()[:12]}/{name}'
        files[path] = data
        return path

    with tempfile.TemporaryDirectory() as scratch:
        with contextlib.redirect_stdout(io.StringIO()):
            build.main(['--all-kinds', '--out', scratch, '--mod', str(mod)])
        packages = Path(scratch) / 'packages'
        kinds, standard = [], {}
        for variant in build.THEMES:
            theme = theme_json.file_stem(variant)
            data = (packages / f'{theme}.stheme').read_bytes()
            standard[theme] = (read_package(data), put(f'{theme}.stheme', data), put(f'{theme}.png', picture(
                mod, packages / f'{theme}.stheme', 'celsius', 'mm')))
            for clock, temperature, rain in theme_json.kinds():
                stem = theme_json.file_stem(variant, clock, temperature, rain)
                base, base_path, _ = standard[theme]
                package = packages / f'{stem}.stheme'
                data = package.read_bytes()
                parts = []
                for path, content, before in parts_of(base, read_package(data)):
                    part = {'path': path, 'url': put(path.rsplit('/', 1)[-1], content)}
                    if before:
                        part['before'] = before
                    parts.append(part)
                kinds.append({
                    'name': f'{stem}.stheme', 'theme': theme, 'clock': clock, 'temperature': temperature, 'rain': rain,
                    'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'base': base_path, 'parts': parts,
                    'picture': put(f'{stem}.png', picture(mod, package, temperature, rain)),
                    'alt': description(theme, clock, temperature, rain),
                })
    listed = put('list.json', (json.dumps({'kinds': kinds}, indent=1, ensure_ascii=False) + '\n').encode('utf-8'))

    code = {name: (WEB / name).read_bytes() for name in CODE_FILES}
    together = hashlib.sha256()
    for name in sorted(code):
        together.update(f'{name}\0{len(code[name])}\0'.encode() + code[name])
    folder = f'c/{together.hexdigest()[:12]}'
    for name, data in code.items():
        files[f'{folder}/{name}'] = data

    first = kinds[0]
    page = (WEB / 'index.html').read_text(encoding='utf-8')
    for mark, value in (
            ('CODE', folder), ('LIST', listed), ('HILLS', standard['sky-hills'][1]), ('CITY', standard['sky-city'][1]),
            ('PICTURE', first['picture']), ('ALT', html.escape(first['alt'])),
            ('LICENSE', put('LICENSE.txt', (root / 'LICENSE').read_bytes())),
            ('OFL', put('OFL-arvo.txt', (here / 'fonts' / 'OFL-arvo.txt').read_bytes()))):
        if '{{%s}}' % mark not in page:
            raise ValueError(f'web/index.html has no place for {mark}')
        page = page.replace('{{%s}}' % mark, value)
    files['index.html'] = page.encode('utf-8')
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', required=True, help='the website folder to make (empty or not there)')
    parser.add_argument('--mod', default=os.environ.get('SMALLTV_MOD'), help='the checkout of smalltv-mod (default: $SMALLTV_MOD)')
    args = parser.parse_args(argv)
    out = Path(args.out)
    if not args.mod:
        parser.error('the packer is in smalltv-mod: set SMALLTV_MOD (or give --mod)')
    if not build.packer_of(args.mod).exists():
        parser.error(f'{build.packer_of(args.mod)} not found: SMALLTV_MOD (or --mod) must name a checkout of smalltv-mod')
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        parser.error(f'--out {args.out} is not empty: give an empty folder or one that does not exist')
    files = make(args.mod)      # everything is made before the first file is written
    for path, data in sorted(files.items()):
        target = out / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f'{len(files)} files, {sum(map(len, files.values()))} bytes, written to {args.out}', flush=True)
    print('sky website done', flush=True)


if __name__ == '__main__':
    main()
