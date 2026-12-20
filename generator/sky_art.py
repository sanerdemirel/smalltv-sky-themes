"""Sun, moon and stars.

- The sun (plain, no rays: a disc lighter towards the middle and a soft glow of three rings) at 2x.
- The moon: eight phase pictures (art/moon: new moon first, waxing lit on the right), at 2x. The layer picks one by the
  moon's age (time.moon).
- The stars: they twinkle (4 pictures, 2 fps).
"""
import random
from pathlib import Path

from PIL import Image, ImageDraw

import layout

ART = Path(__file__).parent / 'art'


def _double(image):
    return image.resize((image.width * 2, image.height * 2), Image.NEAREST)


def sun_image():
    sun = Image.new('RGBA', (36, 36))
    d = ImageDraw.Draw(sun)
    for r, alpha in ((17, 35), (15, 65), (13, 110)):
        d.ellipse((17.5 - r, 17.5 - r, 17.5 + r, 17.5 + r), fill=(255, 214, 120, alpha))
    for r, color in ((10, '#ffcf5c'), (8, '#ffdd85'), (5, '#fff0bd')):
        d.ellipse((17.5 - r, 17.5 - r, 17.5 + r, 17.5 + r), fill=color)
    return _double(sun)


def moon_frames():
    return [_double(Image.open(ART / 'moon' / f'{n:03d}.png').convert('RGBA')) for n in range(8)]


def star_frames():
    """46 stars at fixed places above the hills. Each one has a phase: in its bright picture it grows a small
    cross, two pictures later it is dim, in between it is a single point."""
    rnd = random.Random(5)
    stars = []
    for _ in range(46):
        x, y = rnd.randrange(240), rnd.randrange(layout.STARS_H)
        col = rnd.choice([(255, 255, 255, 255), (232, 217, 168, 255), (190, 200, 230, 255)])
        stars.append((x, y, col, rnd.randrange(4)))
    out = []
    for i in range(4):
        im = Image.new('RGBA', (240, layout.STARS_H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for x, y, col, phase in stars:
            d.point((x, y), fill=col)
            if (i + phase) % 4 == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if 0 <= y + dy < layout.STARS_H and 0 <= x + dx < 240:
                        d.point((x + dx, y + dy), fill=col[:3] + (150,))
            elif (i + phase) % 4 == 2:
                d.point((x, y), fill=col[:3] + (90,))
        out.append(im)
    return out


def make():
    files = {'images/sun.png': sun_image()}
    for n, image in enumerate(moon_frames()):
        files[f'animations/moon/{n:03d}.png'] = image
    for n, image in enumerate(star_frames()):
        files[f'animations/stars/{n:03d}.png'] = image
    return files
