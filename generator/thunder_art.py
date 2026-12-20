"""The lightning: a bolt alone (no opaque flash box around it: the sky shows through).

A jagged bolt with thin branches, a white core and a faint blue-white glow. 6 pictures at 8 fps, then the layer's
pause keeps it dark: it strikes (0), goes out (1), strikes again (2), then fades (3-5). The bolt stays in the
middle of the 98 x 76 box.
"""
import random

from PIL import Image, ImageDraw

import layout

GLOW, CORE = (200, 215, 255, 110), (255, 255, 250, 255)
BRIGHT = ['full', None, 'full', 'faint', 'faint', 'trace']


def bolt_path(rng, x, y, bottom, step, wander, lo, hi):
    path = [(x, y)]
    while y < bottom:
        y = min(bottom, y + rng.randrange(step - 2, step + 3))
        x = max(lo, min(hi, x + rng.randrange(-wander, wander + 1)))
        path.append((x, y))
    return path


def frames():
    w, h = layout.THUNDER_BOX[2:]
    rng = random.Random(5)
    trunk = bolt_path(rng, w // 2, 0, h - 1, 6, 4, w // 2 - 18, w // 2 + 18)
    branches = []
    for start in (2, 4, 6):
        bx, by = trunk[start]
        side = -1 if start % 4 else 1
        branch = [(bx, by)]
        for _ in range(4):
            bx, by = max(2, min(w - 3, bx + side * rng.randrange(3, 7))), by + rng.randrange(3, 7)
            branch.append((bx, by))
        branches.append(branch)
    out = []
    for kind in BRIGHT:
        image = Image.new('RGBA', (w, h))
        d = ImageDraw.Draw(image)
        if kind:
            core = CORE if kind == 'full' else (230, 235, 255, 170 if kind == 'faint' else 90)
            if kind == 'full':
                d.line(trunk, fill=GLOW, width=4)
                for branch in branches:
                    d.line(branch, fill=GLOW, width=3)
            d.line(trunk, fill=core, width=2 if kind == 'full' else 1)
            for branch in branches:
                d.line(branch, fill=core, width=1)
        out.append(image)
    return out


def make():
    return {f'animations/thunder/{n:03d}.png': image for n, image in enumerate(frames())}
