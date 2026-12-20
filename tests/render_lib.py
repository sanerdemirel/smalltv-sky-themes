"""Draws a theme with the firmware's own renderer (tools/theme_native.py of smalltv-mod), for tests that compare two
packages picture by picture. Needs SMALLTV_MOD (a checkout of smalltv-mod with the 40-layer limit), a C++ compiler and
Pillow. All weather values are made up. The place is not a value of the theme (it is part of the data URLs).
"""
import os
import struct
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageChops

DAY = '2026-11-24T10:05:30'       # a made-up local time; the clock on the screen shows it
NIGHT = '2026-11-24T22:40:30'

# The 14 weather states of the big grid: (label, weather code) and what each is drawn with.
GRID_STATES = [('clear', 0), ('mainly clear', 1), ('partly cloudy', 2), ('overcast', 3), ('fog', 45), ('drizzle', 53),
               ('rain', 63), ('heavy rain', 65), ('snow', 73), ('heavy snow', 75), ('showers', 81), ('snow showers', 85),
               ('thunderstorm', 95), ('thunder, hail', 99)]
STATE_VALUES = {
    0: dict(mid=5), 1: dict(mid=15), 2: dict(mid=25), 3: dict(mid=90), 45: dict(mid=20),
    53: dict(rain=0.3, mid=95), 63: dict(rain=2.0, mid=95), 65: dict(rain=7.5, mid=100),
    73: dict(rain=0.6, mid=95, temp=-1, hi=1, lo=-4), 75: dict(rain=2.0, mid=100, temp=-2, hi=0, lo=-5),
    81: dict(rain=3.0, mid=30), 85: dict(rain=1.0, mid=30, temp=0, hi=2, lo=-2),
    95: dict(rain=5.0, mid=100, temp=12, hi=14, lo=9), 99: dict(rain=8.0, mid=100, temp=11, hi=13, lo=8),
}


def weather(code, day, temp=8, wind=8, rain=0.0, sun=None, mid=30, hi=10, lo=4):
    """The values a preview takes (the keys of the theme's data fields), as strings. The data is fresh (age 3)."""
    if sun is None:
        sun = 300 if day else 0
    return {'w.code': str(code), 'w.day': '1' if day else '0', 'w.temp': str(temp), 'w.wind': str(wind),
            'w.rain': '%.1f' % rain, 'w.sun': str(sun), 'w.mid': str(mid), 'w.age': '3', 'd.hi': str(hi), 'd.lo': str(lo)}


def state_values(code, day):
    return weather(code, day, **STATE_VALUES[code])


def no_data_values():
    """The weather has not arrived yet: no w.day, no w.code and so on. Only the text values stay."""
    values = weather(0, False)
    return {k: v for k, v in values.items() if k not in ('w.day', 'w.code', 'w.sun', 'w.mid', 'w.wind', 'w.rain', 'w.age')}


def tools_folder():
    mod = os.environ.get('SMALLTV_MOD')
    if not mod:
        raise RuntimeError('SMALLTV_MOD is not set')
    return Path(mod) / 'tools'


def pack(folder, package):
    """Packs a theme folder with the engine's packer (40 layers)."""
    env = dict(os.environ, SMALLTV_THEME_MAX_LAYERS='40')
    subprocess.run([sys.executable, str(tools_folder() / 'smalltv_theme.py'), 'build', str(folder), str(package)],
                   check=True, capture_output=True, env=env)
    return Path(package)


def shoot(package, when, values):
    """One picture (240 x 240) of a package at local time `when` with these values, drawn by the firmware's renderer."""
    sys.path.insert(0, str(tools_folder()))
    os.environ.setdefault('SMALLTV_THEME_MAX_LAYERS', '40')
    from theme_native import run
    epoch = int(datetime.fromisoformat(when).replace(tzinfo=timezone.utc).timestamp())
    with tempfile.TemporaryDirectory() as scratch:
        raw = Path(scratch) / 'frames.rgb'
        run('preview', package, raw, epoch, 12, 1, *(f'{k}={v}' for k, v in values.items()))
        data = raw.read_bytes()
    assert data[:12] == b'STP1' + struct.pack('<HHHH', 240, 240, 12, 1), 'unexpected preview header'
    assert len(data) == 12 + 172800, 'unexpected preview length'
    return Image.frombytes('RGB', (240, 240), data[12:])


def differing_pixels(a, b):
    """[(x, y)] of the pixels in which two pictures of one size differ."""
    difference = ImageChops.difference(a.convert('RGB'), b.convert('RGB'))
    px = difference.load()
    return [(x, y) for y in range(difference.height) for x in range(difference.width) if px[x, y] != (0, 0, 0)]
