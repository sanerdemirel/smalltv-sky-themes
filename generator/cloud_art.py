"""The clouds' pictures. The clouds never move against the wind: the wind blows from the right, so they drift to the left.

A realistic cloud: five puffs over a flatter base, shaded inside one
silhouette: a light top edge, the base colour, and below a thin soft shadow. It is drawn 4 times larger and shrunk,
so the rim gets in-between colours and transparency instead of a hard staircase. Drawn at its size, not scaled up.

The pictures only BOB: 12 pictures at 1 fps, the cloud 0 to 2 px up and down, never sideways. The sideways drift is
not in the pictures: each cloud layer's x is bound to time.second (theme_json.py, layout.cloud_ramp), a straight
line once a minute from off the right edge to off the left edge. (The engine's `scroll` works on text
only, not on pictures, and wide pictures with a drift in them make the package much bigger.)
Only the fair-weather clouds drift (cloud-small and cloud-second, for few clouds and partly cloudy). cloud-big, the cloud
of overcast, fog, rain, snow, thunder and showers, stands still, so the rain never falls from nothing: its 24 pictures are
two groups of 12 that only bob (overcast: three clouds, the back one darker; showers: two separate clouds).
"""
import math

from PIL import Image, ImageDraw

import layout

AA = 4
FRAMES = 12


def bob(frame):
    """0, 1 or 2 px: a gentle up and down, one swing in the 12 pictures."""
    return int(math.floor(1 + math.sin(2 * math.pi * frame / FRAMES) + 0.5))


def cloud_real(width, height, light, base, shade):
    mid = '#%02x%02x%02x' % tuple((int(base[i:i + 2], 16) + int(shade[i:i + 2], 16)) // 2 for i in (1, 3, 5))
    puffs = [(0.00, 0.45, 0.36, 1.00), (0.16, 0.18, 0.56, 1.00), (0.38, 0.00, 0.80, 0.90),
             (0.62, 0.28, 1.00, 1.00), (0.08, 0.60, 0.92, 1.00)]
    up = (height - 1.5) / (height - 1)     # the puffs end half a pixel above the last row
    box = [(x0 * (width - 1), y0 * (height - 1) * up, x1 * (width - 1), y1 * (height - 1) * up) for x0, y0, x1, y1 in puffs]

    def ellipse(draw, x0, y0, x1, y1, fill):
        draw.ellipse((x0 * AA, y0 * AA, (x1 + 1) * AA - 1, (y1 + 1) * AA - 1), fill=fill)

    big = (width * AA, height * AA)
    mask = Image.new('L', big, 0)
    m = ImageDraw.Draw(mask)
    for b in box:
        ellipse(m, *b, 255)
    m.rectangle((0.08 * width * AA, 0.62 * height * AA, (0.92 * width) * AA, (height - 0.5) * AA - 1), fill=255)
    tones = Image.new('RGB', big, shade)
    t = ImageDraw.Draw(tones)
    for x0, y0, x1, y1 in box:
        ellipse(t, x0, y0 - 1, x1, y1 - 1, mid)
    for x0, y0, x1, y1 in box:
        ellipse(t, x0, y0 - 2, x1, y1 - 2, base)
    for x0, y0, x1, y1 in box:
        ellipse(t, x0 + 2, y0 - 1, x1 - 4, max(y0 + 1, y1 - height * 0.45), light)
    image = tones.resize((width, height), Image.BOX).convert('RGBA')
    image.putalpha(mask.resize((width, height), Image.BOX))
    return image


# The overcast sky: three clouds (x, y, width, height, tones), the back one darker, drawn at twice this size.
OVERCAST = ((42, 0, 52, 28, ('#b4bcc8', '#9aa3b0', '#7d8796')),
            (2, 10, 50, 27, ('#d3d9e2', '#b8c0cc', '#949eac')),
            (36, 14, 46, 25, ('#e0e5ec', '#c6cdd7', '#a2acba')))


def _trim(image):
    return image.crop(image.getchannel('A').getbbox())


def small_body():
    return _trim(cloud_real(96, 52, '#ffffff', '#e6ebf2', '#b7c1cf'))


def second_body():
    return _trim(cloud_real(80, 40, '#f7f9fc', '#dce2ea', '#aeb8c6'))


def big_body():
    width = max((x + w) * 2 for x, _, w, _, _ in OVERCAST)
    height = max((y + h) * 2 for _, y, _, h, _ in OVERCAST)
    image = Image.new('RGBA', (width, height))
    for x, y, w, h, tones in OVERCAST:
        image.alpha_composite(cloud_real(w * 2, h * 2, *tones), (x * 2, y * 2))
    return _trim(image)


BODIES = {'cloud-small': small_body, 'cloud-second': second_body}


def big_frames():
    """cloud-big stands still: 24 pictures in a 210 x 80 box, 2 groups of 12 that only bob. Group 0: the overcast
    clouds (the three of OVERCAST, at twice the size). Group 1: two separate clouds for the showers (the small one and the second
    one, with a gap between them where the sun shows through)."""
    _, _, w, h = layout.CLOUD_BIG
    overcast = big_body()
    small, second = small_body(), second_body()
    out = []
    for group in (0, 1):
        for f in range(FRAMES):
            image = Image.new('RGBA', (w, h))
            if group == 0:
                image.alpha_composite(overcast, (layout.BIG_OVERCAST_X, bob(f)))
            else:
                for body, (x, y) in zip((small, second), layout.BIG_SHOWERS):
                    image.alpha_composite(body, (x, y + bob(f)))
            out.append(image)
    return out


def bob_frames(name):
    """12 pictures: the cloud, `bob` px lower in each (the picture is 2 px taller than the cloud)."""
    body = BODIES[name]()
    out = []
    for f in range(FRAMES):
        image = Image.new('RGBA', (body.width, body.height + 2))
        image.alpha_composite(body, (0, bob(f)))
        out.append(image)
    return out


def make():
    files = {}
    for name in BODIES:
        for n, image in enumerate(bob_frames(name)):
            files[f'animations/{name}/{n:03d}.png'] = image
    for n, image in enumerate(big_frames()):
        files[f'animations/cloud-big/{n:03d}.png'] = image
    return files
