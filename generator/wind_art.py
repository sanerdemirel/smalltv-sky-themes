"""The wind: streaks, swaying pines or antennas, and a windsock or a flag.
Three speeds: calm (below 19.5 km/h), light (to 39), strong. The layers pick the speed from w.wind.

The wind comes from the RIGHT and blows right to left (the rain's slant and the other art read that way too); every cue
here points left.
- streaks: thin pale curved lines gliding right to left over the sky. A 240 x 136 picture cut into two 120 px tiles
  (so a streak crosses the seam). 24 pictures for light wind, then 24 for strong wind, 12 pictures a second (a 2 s
  loop). Light: 3 lanes x 2 copies, 60 px/s (a copy moves 120 px, the spacing, in one loop). Strong: 12 lanes,
  120 px/s (240 px in one loop). Shown only from light wind.
- sway: the pines of the far ridge (hills) or the antennas (city) as one overlay layer on the strip, 3 groups of 12
  pictures at 6 fps (calm: upright and still; light and strong: lean and swing). The strip picture has none of them.
- flag: the windsock on the hill top (orange and white) or a flag on the tallest roof, 3 groups of 24 pictures at
  12 fps: limp, flapping, stiff. The city flag is a plain one-colour pennant (no stripes, no emblem): amber by
  default, light grey as the alternative (layout.FLAG_COLORS).
Every loop is a whole number of swings, so it joins without a jump.
"""
import functools
import math
import random

from PIL import Image, ImageDraw

import layout
import strip_art

STREAK_W, STREAK_H = 240, layout.STREAK_BOX_H

# Picture counts: (pictures per wind group, fps) for each layer and each way of drawing it. Three groups (calm, light, strong)
# per layer, two for the streaks. 'full' is the complete look; it has too many pictures to pack. The two halved ways (a package
# may hold only 256 entries):
#   skip   every second picture of the full loop, half the fps: the same loop length, so every motion keeps its speed in time
#          and the loop still closes; the steps get coarser.
#   short  half the pictures at the full fps: the loop is half as long, so every swing or flap must fit a whole number of
#          times into it (see whole()); calm and light motions speed up.
# The streaks have no 'short' way: at the same speed a 1 s loop moves a light streak 60 px, but the copies are 120 px apart,
# so the last picture does not flow into the first; a spacing of 60 px would be shorter than the streaks themselves
# (34-64 px).
LOOPS = {
    'streaks': {'full': (24, 12), 'skip': (12, 6)},
    'sway': {'full': (12, 6), 'skip': (6, 3), 'short': (6, 6)},
    'flag': {'full': (24, 12), 'skip': (12, 6), 'short': (12, 12)},
}
FULL_PLAN = {'streaks': 'full', 'sway': 'full', 'flag': 'full'}
# The plans. 'halved' is the one the themes use: every second picture everywhere; it keeps every speed and tempo, only the
# steps get coarser. 'halved-sway-short' is an alternative for the sway alone (6 pictures at the full 6 fps: finer, but the
# light wind swings as fast as the strong). tests/test_halved.py checks the plans against the full art.
PLANS = {
    'full': FULL_PLAN,
    'halved': {'streaks': 'skip', 'sway': 'skip', 'flag': 'skip'},
    'halved-sway-short': {'streaks': 'skip', 'sway': 'short', 'flag': 'skip'},
}
DEFAULT_PLAN = PLANS['halved']      # the full art has 338 entries, a package holds 256


def swing(t, f, phase=0.0):
    return math.sin(2 * math.pi * f * t + phase)


def loop_seconds(layer, mode):
    frames, fps = LOOPS[layer][mode]
    return frames / fps


def whole(f, loop_s):
    """A frequency (swings per second) snapped to a whole number of swings in a loop of loop_s seconds, at least one;
    0 stays 0. In the full loop (2 s) every frequency of this art is already whole, so nothing changes there."""
    return f if f == 0 else max(1, int(f * loop_s + 0.5)) / loop_s


# ---------------------------------------------------------------- streaks
STREAK_GROUPS = ((60, 120, 3, 22), (120, 240, 12, 23))   # px/s, spacing, lanes, seed: light, strong
# The light wind's three lanes run through the MIDDLE of the sky, not along the top: the sky above the
# strip is rows 0..103 (hills) / 0..107 (city), the lanes' curves add about +-8 px. Strong wind keeps its 12 random lanes.
LIGHT_ROWS = (36, 52, 68)


def _lanes(count, seed, rows=None):
    rnd = random.Random(seed)
    ys = list(rows) if rows else rnd.sample(range(8, 120, 8), count)
    return [dict(x=rnd.randrange(240), y=y, L=rnd.randint(34, 64), A=rnd.uniform(3, 8), a=rnd.randint(170, 235), k=rnd.choice([-1, 1])) for y in ys]


def streak_tiles(mode='full'):
    """([tile a pictures], [tile b pictures]): 48 each in the full loop, 24 each halved ('skip': every second picture)."""
    a, b = [], []
    per_group = LOOPS['streaks'][mode][0]
    step = 24 // per_group
    for speed, spacing, count, seed in STREAK_GROUPS:
        lanes = _lanes(count, seed, LIGHT_ROWS if speed == STREAK_GROUPS[0][0] else None)
        for frame in range(per_group):
            shift = speed * (frame * step) // 12
            img = Image.new('RGBA', (STREAK_W, STREAK_H))
            px = img.load()
            for lane in lanes:
                for copy in range(240 // spacing):
                    x = (lane['x'] + copy * spacing - shift) % 240       # the wind comes from the right: they glide left
                    for u in range(lane['L']):
                        fade = math.sin(math.pi * u / lane['L'])
                        yy = int(lane['y'] + lane['k'] * lane['A'] * math.sin(u / lane['L'] * math.pi * 1.5))
                        px[(x + u) % 240, yy] = (240, 246, 252, int(lane['a'] * fade))
            a.append(img.crop((0, 0, 120, STREAK_H)))
            b.append(img.crop((120, 0, 240, STREAK_H)))
    return a, b


# ---------------------------------------------------------------- sway
def _near_mask():
    """Everything at or under the near ridge: a tree must never be painted over it."""
    mask = Image.new('L', (240, 240), 0)
    d = ImageDraw.Draw(mask)
    for x in range(240):
        d.line((x, strip_art.near_y(x), x, 239), fill=255)
    return mask


def _sway_canvas(variant, level, t, loop_s=2.0):
    img = Image.new('RGBA', (240, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lean, amp, f = (0, 1.4, 3.0)[level], (0, 1.0, 2.2)[level], whole((0, 0.5, 1.0)[level], loop_s)
    if variant == 'hills':
        for tx, ty, h in strip_art.pines():
            dx = -(lean + amp * swing(t, f, tx * 0.15)) * h / 12      # the wind comes from the right: they lean left
            d.polygon([(tx + dx, ty - h), (tx - 4, ty + 1), (tx + 4, ty + 1)], fill=strip_art.BACK)
            d.polygon([(tx + dx * 0.55, ty - h * 0.55), (tx - 5, ty + 1), (tx + 5, ty + 1)], fill=strip_art.BACK)
        img.paste((0, 0, 0, 0), mask=_near_mask())
    else:
        for ax, ay, col in strip_art.antennas():
            dx = -(lean * 1.3 + amp * 1.3 * swing(t, f, ax * 0.2))
            d.line((ax, ay, ax + dx * 0.4, ay - 5), fill=col)
            d.line((ax + dx * 0.4, ay - 5, ax + dx, ay - 10), fill=col)
    return img


# ---------------------------------------------------------------- windsock and flag
def _windsock(level, t, loop_s=2.0):
    img = Image.new('RGBA', (240, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bx = 204
    by = strip_art.far_y(bx)
    top = by - 24
    d.line((bx, by, bx, top), fill=strip_art.BACK, width=1)
    orange, white = (240, 120, 40, 255), (245, 240, 230, 255)
    a = (82, 38, 4)[level] + (3, 7, 3)[level] * swing(t, whole((0.5, 0.5, 2.0)[level], loop_s))
    droop = (0, 0.18, 0.0)[level]
    px, py = bx - 1, top + 3            # the cloth flies downwind, to the left: the pole is on its right
    for i in range(5):
        a_i = a + droop * i * 40 + (0, 2, 3)[level] * swing(t, whole((0.5, 0.5, 2.5)[level], loop_s), -i * 0.7)
        dx, dy = -math.cos(math.radians(a_i)), math.sin(math.radians(a_i))     # mirrored: to the left of the pole
        nx, ny = -dy, dx
        h0, h1 = 3.4 - 0.45 * i, 3.4 - 0.45 * (i + 1)
        qx, qy = px + dx * 4.2, py + dy * 4.2
        d.polygon([(px + nx * h0, py + ny * h0), (qx + nx * h1, qy + ny * h1), (qx - nx * h1, qy - ny * h1),
                   (px - nx * h0, py - ny * h0)], fill=orange if i % 2 == 0 else white)
        px, py = qx, qy
    return img


def _pennant(level, t, color, loop_s=2.0):
    """A plain one-colour pennant on a pole, tapering to a point: no stripes, no emblem."""
    img = Image.new('RGBA', (240, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0, w, y0, col = strip_art.tallest_roof()
    bx, by = x0 + 3, y0
    top = by - 22
    d.line((bx, by, bx, top), fill=col, width=1)
    ang = (84, 30, 2)[level]
    wave = (4, 9, 7)[level]
    phase = 2 * math.pi * whole((0.5, 1.0, 2.5)[level], loop_s) * t
    seg, n = (1.1 if level == 0 else 1.2), 14
    px, py = bx - 1, top + 4            # the pennant flies downwind, to the left: the pole is on its right
    for i in range(n):
        a_i = ang + wave * math.sin(phase - i * 0.55)
        dx, dy = -math.cos(math.radians(a_i)), math.sin(math.radians(a_i))     # mirrored: to the left of the pole
        nx, ny = -dy, dx
        h0, h1 = 4.2 * (1 - i / n), 4.2 * (1 - (i + 1) / n)
        qx, qy = px + dx * seg, py + dy * seg
        d.polygon([(px + nx * h0, py + ny * h0), (qx + nx * h1, qy + ny * h1), (qx - nx * h1, qy - ny * h1),
                   (px - nx * h0, py - ny * h0)], fill=color + (255,))
        px, py = qx, qy
    return img


def _crop_all(canvases):
    """The pictures cropped to the union of their ink: ([pictures], (x, y, w, h))."""
    boxes = [c.getchannel('A').getbbox() for c in canvases]
    boxes = [b for b in boxes if b]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    return [c.crop((x0, y0, x1, y1)) for c in canvases], (x0, y0, x1 - x0, y1 - y0)


@functools.lru_cache(maxsize=None)
def sway_frames(variant, mode='full'):
    frames, fps = LOOPS['sway'][mode]
    loop_s = frames / fps
    canvases = [_sway_canvas(variant, level, f / fps, loop_s) for level in range(3) for f in range(frames)]
    return _crop_all(canvases)


@functools.lru_cache(maxsize=None)
def _flag(variant, color_name, mode='full'):
    color = layout.FLAG_COLORS[color_name]
    frames, fps = LOOPS['flag'][mode]
    loop_s = frames / fps
    draw = (lambda lv, t: _windsock(lv, t, loop_s)) if variant == 'hills' else (lambda lv, t: _pennant(lv, t, color, loop_s))
    return _crop_all([draw(level, f / fps) for level in range(3) for f in range(frames)])


def flag_frames(variant, color_name=layout.FLAG_DEFAULT, mode='full'):
    return _flag(variant, color_name, mode)[0]


def boxes(variant, flag=layout.FLAG_DEFAULT, plan=DEFAULT_PLAN):
    """{'sway': (x, y, w, h), 'flag': (x, y, w, h)} on the screen."""
    return {'sway': sway_frames(variant, plan['sway'])[1], 'flag': _flag(variant, flag, plan['flag'])[1]}


def make(variant, flag=layout.FLAG_DEFAULT, plan=DEFAULT_PLAN):
    files = {}
    a, b = streak_tiles(plan['streaks'])
    for side, frames in (('a', a), ('b', b)):
        for n, image in enumerate(frames):
            files[f'animations/streaks-{side}/{n:03d}.png'] = image
    for n, image in enumerate(sway_frames(variant, plan['sway'])[0]):
        files[f'animations/sway/{n:03d}.png'] = image
    for n, image in enumerate(flag_frames(variant, flag, plan['flag'])):
        files[f'animations/flag/{n:03d}.png'] = image
    return files
