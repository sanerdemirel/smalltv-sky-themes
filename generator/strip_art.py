"""The strip: the dark silhouette under the sky that carries the text. Two versions of the theme:
hills (smooth, two ridges) and a city skyline (buildings with stepped roofs and lit windows). Both end in one flat
colour from the strip line down, so the text always sits on a plain background. A faint haze over the horizon is part
of the picture's alpha (it costs no layer).

The strip picture is the BASE only. The things that move in the wind are separate animation layers (wind_art.py):
the pines (hills) or the antennas (city) and the windsock (hills) or the flag (city). This module knows where they
stand: `pines()`, `antennas()`, `tallest_roof()`.

`make(variant)` returns {'images/strip.png': image}; the image is 240 wide, cropped to its first visible row, and
the manifest places it so that it ends at row 240. For the city it also returns 'images/windows.png': the lit windows of the
skyline at night, a picture of its own (cropped to the lit windows; `windows_box()` says where it goes) that a layer
shows over the strip while w.day is 0. The strip is the same by day and by night.
"""
import math
import random

from PIL import Image, ImageDraw

import layout

STRIP = layout.STRIP_COLOR + (255,)
BACK = layout.BACK_COLOR + (255,)
TOP = layout.TOP


def _haze(img, base_y):
    """A soft light band above the horizon, alpha only (it works with any sky colour)."""
    d = ImageDraw.Draw(img)
    for i in range(26):
        a = int(46 * (1 - i / 26) ** 1.5)
        d.line((0, base_y - i, 239, base_y - i), fill=(255, 255, 255, a))


def far_y(x):
    """The far ridge's top row at column x."""
    return int(TOP - 22 + 10 * math.sin(x / 34 + 1) + 5 * math.sin(x / 13))


def near_y(x):
    """The near ridge's top row (the one that carries the text)."""
    return int(TOP - 6 + 7 * math.sin(x / 46 + 3.3) + 3 * math.sin(x / 17 + 1))


def pines():
    """[(x, base row, height)] of the pines on the far ridge (drawn by the sway layer)."""
    rnd = random.Random(3)
    out = []
    for tx in range(6, 240, 11):
        if rnd.random() < 0.55:
            out.append((tx, far_y(tx), rnd.randint(9, 15)))
    return out


def hills():
    img = Image.new('RGBA', (240, 240), (0, 0, 0, 0))
    _haze(img, TOP - 22)
    d = ImageDraw.Draw(img)
    for x in range(240):
        d.line((x, far_y(x), x, 239), fill=BACK)
    for x in range(240):
        d.line((x, near_y(x), x, 239), fill=STRIP)
    return img


def _city_all():
    """The skyline's buildings, in a fixed random order (seed 7): (image, [antennas], [roofs], [window places (x, y)])."""
    img = Image.new('RGBA', (240, 240), (0, 0, 0, 0))
    _haze(img, TOP - 18)
    d = ImageDraw.Draw(img)
    rnd = random.Random(7)
    x = 0
    antennas, roofs, windows = [], [], []
    while x < 240:
        w = rnd.choice([14, 18, 22, 26, 16])
        h = rnd.choice([18, 26, 34, 14, 40, 22])
        col = BACK if rnd.random() < 0.45 else STRIP
        y0 = TOP - h
        d.rectangle((x, y0, x + w - 1, 239), fill=col)
        roofs.append((x, w, y0, col))
        if rnd.random() < 0.3:      # an antenna (the sway layer draws it)
            antennas.append((x + w // 2, y0, col))
        if rnd.random() < 0.3:      # a stepped roof
            d.rectangle((x + 3, y0 - 4, x + w - 4, y0), fill=col)
        for wy in range(y0 + 4, TOP - 2, 6):
            for wx in range(x + 3, x + w - 3, 5):
                if rnd.random() < 0.5:
                    d.rectangle((wx, wy, wx + 1, wy + 2), fill=layout.WINDOW_COLOR + (255,))
                    if wx + 1 < 240:        # one place lies beyond the right edge: it cannot light up
                        windows.append((wx, wy))
        x += w
    d.rectangle((0, TOP, 239, 239), fill=STRIP)
    return img, antennas, roofs, windows


def _city_parts():
    """The skyline's buildings, in a fixed random order (seed 7): (image, [antennas], [roofs])."""
    return _city_all()[:3]


def lit_places():
    """The window places that may light up at night, in the fixed random order in which they do. The order comes from a
    generator of its own, so the random order of the buildings above is not touched. Only places that end at row
    layout.LIT_BOTTOM or higher are used."""
    places = [p for p in _city_all()[3] if p[1] + 2 <= layout.LIT_BOTTOM]
    random.Random(layout.LIT_SEED).shuffle(places)
    return places


def lit_colour(i):
    """The colour of the i-th lit place: every layout.LIT_COOL_EVERY-th one (counted from the fourth) is cool white, the others
    take the three warm tones in turn."""
    if i % layout.LIT_COOL_EVERY == 3:
        return layout.LIT_COOL
    return layout.LIT_TONES[i % len(layout.LIT_TONES)]


def night_windows():
    """The picture of the lit windows: the whole 240 x 240 canvas, transparent except the lit windows."""
    img = Image.new('RGBA', (240, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (wx, wy) in enumerate(lit_places()[:layout.LIT_COUNT]):
        d.rectangle((wx, wy, wx + 1, wy + 2), fill=lit_colour(i) + (255,))
    return img


def windows_box():
    """(left, top) of the cropped picture of the lit windows: the x and y of the layer."""
    box = night_windows().getbbox()
    return box[0], box[1]


def city():
    return _city_parts()[0]


def antennas():
    """[(x, roof row, colour)] of the antennas on the roofs."""
    return _city_parts()[1]


def tallest_roof():
    """(x, width, roof row, colour) of the tallest building: the flag stands on it."""
    return min(_city_parts()[2], key=lambda r: r[2])


def crop_to_ink(img):
    """(image, y) of the picture without its empty rows above, and where it starts."""
    box = img.getchannel('A').getbbox()
    y0 = box[1]
    return img.crop((0, y0, 240, 240)), y0


def make(variant):
    draw = {'hills': hills, 'city': city}[variant]
    image, _ = crop_to_ink(draw())
    files = {'images/strip.png': image}
    if variant == 'city':
        lit = night_windows()
        files['images/windows.png'] = lit.crop(lit.getbbox())
    return files


def strip_y(variant):
    draw = {'hills': hills, 'city': city}[variant]
    return crop_to_ink(draw())[1]
