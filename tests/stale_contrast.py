"""How well can the stale-data marker be seen, and does it leave the text readable? In numbers.

The wipe is a picture drawn over the strip and its text. Every pixel of it gives two colours:
what the bare strip looks like with the wipe on it, and what a text pixel looks like with the wipe on it.
From that:

  seen        share of the picture's pixels that differ from the bare strip by a contrast ratio of at least 2
  bar_gap     contrast between the brightest and the darkest pixel of the picture on the strip: how clearly the
              bars stand out from the veil between them
  readable    share of the picture's pixels where a text pixel keeps a contrast of at least 3 to the strip next to it
  text_worst  the lowest contrast between a text pixel and the strip pixel next to it, with the wipe on top, over
              the whole picture, for the three text colours. The text stays readable if this stays high enough.

Pure Python plus Pillow; used by test_art.py.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'generator'))

import layout  # noqa: E402

STRIP = layout.STRIP_COLOR
TEXTS = {'white': (250, 247, 236), 'amber': (255, 214, 120), 'dim': (200, 206, 218)}
SEEN_RATIO = 2.0
READABLE = 3.0         # WCAG's floor for large text; the time and the temperature are large


def luminance(c):
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def over(rgba, base):
    """The picture's pixel laid over an opaque base colour."""
    a = rgba[3] / 255
    return tuple(rgba[i] * a + base[i] * (1 - a) for i in range(3))


def measure(frame):
    """Numbers for one wipe picture (an RGBA image)."""
    pixels = list(frame.convert('RGBA').get_flattened_data()) if hasattr(frame, 'get_flattened_data') \
        else list(frame.convert('RGBA').getdata())
    seen = 0
    lows, highs = [], []
    worst = {name: 99.0 for name in TEXTS}
    readable = {name: 0 for name in TEXTS}
    cache = {}
    for p in pixels:
        if p not in cache:
            on_strip = over(p, STRIP)
            texts = {name: contrast(over(p, tc), on_strip) for name, tc in TEXTS.items()}
            cache[p] = (on_strip, contrast(on_strip, STRIP), texts)
        on_strip, vs_strip, texts = cache[p]
        if vs_strip >= SEEN_RATIO:
            seen += 1
        lows.append(luminance(on_strip))
        for name, value in texts.items():
            worst[name] = min(worst[name], value)
            if value >= READABLE:
                readable[name] += 1
    lo, hi = min(lows), max(lows)
    return {'seen': seen / len(pixels), 'bar_gap': (hi + 0.05) / (lo + 0.05), 'text_worst': worst,
            'readable': {n: c / len(pixels) for n, c in readable.items()}}


def worst_of(frames):
    """The weakest numbers over all pictures of an animation."""
    ms = [measure(f) for f in frames]
    return {'seen': min(m['seen'] for m in ms), 'bar_gap': min(m['bar_gap'] for m in ms),
            'text_worst': {n: min(m['text_worst'][n] for m in ms) for n in TEXTS},
            'readable': {n: min(m['readable'][n] for m in ms) for n in TEXTS}}
