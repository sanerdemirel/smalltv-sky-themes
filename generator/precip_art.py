"""Rain, snow and the two kinds of showers. To change one, replace this module, or its placement in layout.py, and keep the
folder names.

Each effect is one 98 x 50 picture set; the theme shows it twice, side by side (two layers, the same pictures).
The pictures are drawn with fixed random seeds, so every build gives the same pictures:
- rain: 15 pictures in 3 groups of 5 (drizzle, rain, heavy rain), one speed; 5 pictures of 10 px make the 50 px
  height, so the loop joins without a jump.
- snow: 20 pictures in 2 groups of 10 (light, heavy); soft round flakes with depth: far flakes small and faint, near ones
  big and bright; each flake keeps its own sway.
- showers and snow showers: 4 full pictures, then 4 that thin out; the layer's pause keeps the sky dry for 3 s.
"""
import math
import random

from PIL import Image, ImageDraw

W, H = 98, 50


def _sprite():
    image = Image.new('RGBA', (W, H))
    return image, ImageDraw.Draw(image)


def _rain_group(step, length, color, seed):
    rng = random.Random(seed)
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    drops = [(x + rng.randrange(-2, 3), rng.randrange(H), rng.randrange(3) == 0) for x in range(3, W, step)]
    drops += [(rng.randrange(3, 95), rng.randrange(H), True) for _ in range(W // step // 2)]
    out = []
    for frame in range(5):
        image, d = _sprite()
        for x, y0, far in drops:
            y = (y0 + frame * 10) % H
            size = max(2, length // 2) if far else length
            for dy in (0, -H):      # a drop on the seam shows on both edges, so the fall wraps without a gap
                d.line((x, y + dy, x - size // 3, y + dy + size), fill=(r, g, b, 110 if far else 235), width=1)
        out.append(image)
    return out


def rain_frames():
    return _rain_group(16, 3, '#a9c8ef', 3) + _rain_group(9, 7, '#7fb6ff', 13) + _rain_group(5, 11, '#6aa6ff', 17)


SNOW_DEPTH = {'far': (0.9, 150, 0.6), 'mid': (1.5, 215, 1.3), 'near': (2.4, 255, 2.2)}   # radius, peak alpha, sway px
FLOAT_FRAMES = 10


def _flake_count(apart, sizes, seed):
    """How many flakes a simple random placement finds room for when two flakes must be `apart` px away from each other in x
    or in y. It sets how many flakes a snow group gets, so the density follows the spacing."""
    rng = random.Random(seed)
    placed = []
    for _ in range(4000):
        x, y = rng.randrange(2, 94), rng.randrange(0, H)
        if all(abs(x - px) >= apart or min(abs(y - py), H - abs(y - py)) >= apart for px, py, _, _ in placed):
            placed.append((x, y, rng.randrange(10), rng.choice(sizes)))
    return len(placed)


def _flakes(count, weights, seed):
    rng = random.Random(seed)
    placed = []
    for _ in range(20000):
        if len(placed) >= count:
            break
        kind = rng.choices(list(weights), list(weights.values()))[0]
        r, _, amp = SNOW_DEPTH[kind]
        x, y = rng.uniform(amp + r + 1, W - amp - r - 1), rng.uniform(0, H)
        ok = True
        for px, py, pk, _, _ in placed:
            pr, _, pamp = SNOW_DEPTH[pk]
            need = r + pr + 1
            dy = abs(y - py)
            if min(dy, H - dy) < need and abs(x - px) < need + amp + pamp:
                ok = False
                break
        if ok:
            placed.append((x, y, kind, rng.choice((1, 2)), rng.random()))
    return placed


def _blob(image, cx, cy, r, peak):
    px = image.load()
    for yy in range(int(cy - r - 1), int(cy + r + 2)):
        for xx in range(int(cx - r - 1), int(cx + r + 2)):
            if 0 <= xx < W and 0 <= yy < H:
                dist = math.hypot(xx + 0.5 - cx, yy + 0.5 - cy)
                k = max(0.0, 1 - dist / (r + 0.5))
                a = int(peak * min(1.0, k * 1.6) ** 0.8) if k > 0 else 0
                if a > px[xx, yy][3]:
                    px[xx, yy] = (255, 255, 255, a)


def _draw_flakes(image, flakes, frame, keep=1.0):
    for n, (x, y, kind, swings, phase) in enumerate(flakes):
        if n % 6 >= keep * 6:
            continue
        r, peak, amp = SNOW_DEPTH[kind]
        fx = x + amp * math.sin(2 * math.pi * (swings * frame / 10 + phase))
        fy = (y + frame * 5) % H
        for dy in (0, -H):      # a flake on the seam shows on both edges
            _blob(image, fx, fy + dy, r, peak)


def _floating_snow(count, weights, seed):
    flakes = _flakes(count, weights, seed)
    out = []
    for frame in range(FLOAT_FRAMES):
        image, _ = _sprite()
        _draw_flakes(image, flakes, frame)
        out.append(image)
    return out


def snow_frames():
    return (_floating_snow(_flake_count(9, (1, 2), 11), {'far': 6, 'mid': 3, 'near': 1}, 11)
            + _floating_snow(_flake_count(7, (2, 3), 29), {'far': 4, 'mid': 4, 'near': 3}, 29))


KEEP = [6, 6, 6, 6, 4, 3, 2, 1]     # of every 6 drops


def shower_frames(snow):
    falling = _flakes(_flake_count(9, (1, 2), 23), {'far': 6, 'mid': 3, 'near': 1}, 23) if snow else None
    out = []
    for frame in range(8):
        image, d = _sprite()
        if snow:
            _draw_flakes(image, falling, frame, KEEP[frame] / 6)
        else:
            for i, x in enumerate(range(3, W, 8)):
                if i % 6 >= KEEP[frame]:
                    continue
                y = (i * 13 + frame * 12) % H
                d.line((x, y, x - 2, y + 7), fill='#7fb6ff', width=1)
        out.append(image)
    return out


def make():
    files = {}
    for name, frames in (('rain', rain_frames()), ('snow', snow_frames()),
                         ('showers', shower_frames(False)), ('snow-showers', shower_frames(True))):
        for n, image in enumerate(frames):
            files[f'animations/{name}/{n:03d}.png'] = image
    return files
