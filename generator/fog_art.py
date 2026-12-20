"""Fog in the foreground: drawn after the strip and before the text, in the rows above the temperature, so
the hills and the skyline stand in it and the text stays crisp.

Soft mist, denser low down and fading upwards (its strongest band is at the bottom, about 30 % opacity, just above the
temperature digits), in two banks that drift sideways at different speeds. 8 pictures. The banks repeat every 40 px
(near, 5 px a picture) and 20 px (far, 2.5 px a picture), and the tile is 120 px wide (3 x 40), so two tiles side by side
join without a seam and the loop joins without a jump.
"""
import math

from PIL import Image, ImageFilter

import layout

PAD = 8     # computed wider and cropped, so the blur does not break the seamless loop
NEAR, FAR = 40, 20


def mist(x, y, period, phase):
    wave = math.sin(2 * math.pi * (x / period + phase))
    band = 0.5 + 0.5 * math.sin(2 * math.pi * y / 30 + 0.7 * wave)
    return band * (0.8 + 0.2 * math.sin(2 * math.pi * (x / period + phase + 0.25)))


def frames():
    w, h = layout.FOG_W, layout.FOG_H
    out = []
    for frame in range(8):
        image = Image.new('RGBA', (w + 2 * PAD, h))
        px = image.load()
        for y in range(h):
            fade = (y / (h - 1)) ** 1.6
            for x in range(w + 2 * PAD):
                far = mist(x - PAD + frame * FAR / 8, y, FAR, 0.0) * (0.25 + 0.75 * fade)
                near = mist(x - PAD + frame * NEAR / 8, y, NEAR, 0.5) * fade
                alpha = int(min(1.0, 0.45 * far + 0.75 * near) * 175)
                px[x, y] = (214, 220, 228, alpha)
        out.append(image.filter(ImageFilter.GaussianBlur(2)).crop((PAD, 0, PAD + w, h)))
    return out


def make():
    return {f'animations/fog/{n:03d}.png': image for n, image in enumerate(frames())}
