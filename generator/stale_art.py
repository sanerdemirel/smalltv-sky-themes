"""The stale-data wipe over the strip: a slow sweep. Soft light bars (26 px every 60) on a dark veil, slanting up to the right
and gliding 10 px a second to the right. Six pictures at 1 fps, 240 x 92 (the strip from the strip line down).

The edge of each bar is snapped to 3 levels. The device stores a picture as runs of equal pixels, so every extra distinct
(colour, alpha) value on a bar's edge costs bytes: with 3 levels the six pictures take 30,870 B in the device format, a
continuous edge would take about four times as much for almost the same look.
"""
from PIL import Image, ImageChops, ImageDraw

import layout

PICTURES = 6
SCALE = 4        # bars are drawn at 4x and shrunk, so their edges are soft instead of stair-stepped
SLANT = 100      # a bar rises 100 px to the right over the strip's height
PITCH = 60       # the distance between two bars
LEVELS = 3       # the number of alpha values of a bar's edge
BARS = [(26, 95), (12, 45)]     # (width, alpha) of the two nested bars: a wide soft one and a bright core
VEIL = (10, 12, 20, 120)
BAR_COLOR = (225, 232, 248, 0)


def _bar_mask(w, h, pitch, width, shift):
    big = Image.new('L', (w * SCALE, h * SCALE), 0)
    d = ImageDraw.Draw(big)
    for k in range(-SLANT - pitch, w + pitch, pitch):
        x = (k + shift) * SCALE
        d.polygon([(x, h * SCALE), (x + width * SCALE, h * SCALE), (x + (width + SLANT) * SCALE, 0), (x + SLANT * SCALE, 0)], fill=255)
    return big.resize((w, h), Image.LANCZOS)


def _levels(n):
    step = 255 / (n - 1)
    return lambda v: round(round(v / step) * step)


def frames():
    """Six pictures. The bars of BARS are nested around the same centre (13 px in), drawn over the veil; each bar's
    anti-aliased edge is snapped to LEVELS values."""
    q = _levels(LEVELS)
    w, h = layout.STALE_BOX[2:]
    out = []
    for n in range(PICTURES):
        total = None
        for width, alpha in BARS:
            mask = _bar_mask(w, h, PITCH, width, 10 * n + 13 - width // 2).point(lambda v, a=alpha: q(v) * a // 255)
            total = mask if total is None else ImageChops.add(total, mask)
        image = Image.new('RGBA', (w, h), VEIL)
        bars = Image.new('RGBA', (w, h), BAR_COLOR)
        bars.putalpha(total)
        image.alpha_composite(bars)
        out.append(image)
    return out


def make():
    return {f'animations/stale-wipe/{n:03d}.png': image for n, image in enumerate(frames())}
