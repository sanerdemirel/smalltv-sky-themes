#!/usr/bin/env python3
"""Checks on the drawn art of the sky themes (not the logic): run after make_assets.py.

Usage: python3 tests/test_art.py [folder ...]   (default: sky-hills and sky-city in the top folder)
Needs Pillow only (and SMALLTV_MOD, the checkout of smalltv-mod, for the size of the stale-data marker in the device format).
Prints 'sky art tests passed' at the end; the first failure stops with a message.

The art (clouds, rain, fog, wind and so on) is checked by what it must do, not by how it looks, so a new picture passes
if it does the job.
"""
import json
import sys
from pathlib import Path

from PIL import Image

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(here.parent / 'generator'))
folders = [Path(a) for a in sys.argv[1:]] or [here.parent / 'sky-hills', here.parent / 'sky-city']

STRIP = (14, 18, 28)
TOP = 148
TEXT_TOP = 156          # from this row down the strip is one flat colour (the temperature's ink starts at row 159)


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def pic(folder, name, n=None):
    p = folder / name if n is None else folder / name / f'{n:03d}.png'
    return Image.open(p).convert('RGBA')


def frames(folder, name):
    n = len(list((folder / name).glob('*.png')))
    return [pic(folder, name, i) for i in range(n)]


def alpha_sum(im):
    return sum(im.getchannel('A').getdata())


def opaque_count(im, at=1):
    return sum(1 for a in im.getchannel('A').getdata() if a >= at)


def luminance(c):
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hexc(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def top_edge(im):
    """For each column, the first row with alpha >= 128 (240 when none)."""
    a = im.getchannel('A')
    out = []
    for x in range(im.width):
        out.append(next((y for y in range(im.height) if a.getpixel((x, y)) >= 128), im.height))
    return out


# ------------------------------------------------------------------------------------------ the strip
def test_strip(folder, theme):
    layer = next(l for l in theme['layers'] if l['id'] == 'strip')
    im = pic(folder, 'images/strip.png')
    check(im.width == 240 and layer['y'] + im.height == 240, 'the strip picture must be 240 wide and end at row 240')
    y0 = layer['y']
    # the text zone is one flat opaque colour: the writing never sits on a texture
    for y in range(TEXT_TOP - y0, im.height):
        for x in range(240):
            check(im.getpixel((x, y)) == STRIP + (255,), f'strip pixel ({x}, {y + y0}) is {im.getpixel((x, y))}, the text zone must be {STRIP}')
    # above it there is a silhouette: several colours, and a see-through top (haze fades into the sky)
    check(len(set(im.crop((0, 0, 240, TEXT_TOP - y0)).getdata())) >= 4, 'no silhouette above the text zone')
    first = list(im.getchannel('A').crop((0, 0, 240, 1)).getdata())
    check(sum(1 for a in first if a <= 60) >= 0.8 * 240, 'the top row of the strip must be nearly clear in most columns (the haze starts faint; an antenna or a pine may poke through)')
    # the sky shows above the horizon: the picture may not cover a column completely before row TOP - 40
    edge = top_edge(im)
    check(all(e + y0 >= TOP - 60 for e in edge), 'a silhouette column reaches higher than 60 px above the strip line')
    check(all(e + y0 <= TOP + 6 for e in edge), 'a silhouette column starts below the text zone')


def test_strip_kinds(hills, city):
    """Hills are smooth, the skyline has steps: tell them apart by the jumps between neighbouring columns."""
    def jumps(folder):
        e = top_edge(pic(folder, 'images/strip.png'))
        return sum(1 for a, b in zip(e, e[1:]) if abs(a - b) >= 6)
    h, c = jumps(hills), jumps(city)
    check(h <= 3, f'hills have {h} steep jumps between columns, expected at most 3 (smooth hills)')
    check(c >= 10, f'skyline has {c} steep jumps between columns, expected at least 10 (buildings)')
    ih, ic = pic(hills, 'images/strip.png'), pic(city, 'images/strip.png')
    check(ih.tobytes() != ic.tobytes(), 'hills and skyline are the same picture')


def test_city_windows(city):
    im = pic(city, 'images/strip.png')
    layer_y = json.load(open(city / 'theme.json'))['layers']
    y0 = next(l for l in layer_y if l['id'] == 'strip')['y']
    lit = sum(1 for p in im.crop((0, 0, 240, TEXT_TOP - y0)).getdata() if p[3] == 255 and p[:3] == (44, 54, 74))
    check(lit >= 60, f'the skyline has {lit} window pixels, expected at least 60')


def test_contrast(folder, theme):
    for layer in theme['layers']:
        if layer['type'] == 'text':
            c = contrast(hexc(layer['color']), STRIP)
            check(c >= 7, f'{layer["id"]}: contrast {c:.1f} against the strip, the design says at least 7')


# ------------------------------------------------------------------------------------------ the sky
def test_sun_moon(folder):
    sun = pic(folder, 'images/sun.png')
    check(sun.size == (72, 72), f'sun is {sun.size}, expected 72 x 72 (2x)')
    r, g, b, a = sun.getpixel((36, 36))
    check(r >= 240 and g >= 230 and b >= 170 and a == 255, f'the sun disc is bright in the middle, it is {(r, g, b, a)}')
    check(sun.getpixel((0, 0))[3] == 0, 'the sun picture corner is clear')
    ring = sun.getpixel((36, 1))[3]
    check(0 < ring < 120 or sun.getpixel((36, 4))[3] < 120, 'the sun has a soft glow')
    moon = frames(folder, 'animations/moon')
    check(len(moon) == 8 and all(m.size == (72, 72) for m in moon), 'moon: 8 pictures of 72 x 72')
    light = [sum(sum(p[:3]) * (p[3] > 0) for p in m.getdata()) for m in moon]
    check(light[4] == max(light), f'frame 4 (full moon) must be the brightest: {light}')
    check(light[0] == min(light), f'frame 0 (new moon) must be the dimmest: {light}')

    def side(m):
        lt = sum(sum(m.getpixel((x, y))[:3]) for x in range(0, 36) for y in range(72) if m.getpixel((x, y))[3])
        rt = sum(sum(m.getpixel((x, y))[:3]) for x in range(36, 72) for y in range(72) if m.getpixel((x, y))[3])
        return lt, rt
    for n in (1, 2, 3):
        lt, rt = side(moon[n])
        check(rt > lt, f'moon {n} (waxing) must be lit on the right')
    for n in (5, 6, 7):
        lt, rt = side(moon[n])
        check(lt > rt, f'moon {n} (waning) must be lit on the left')


def test_stars(folder):
    st = frames(folder, 'animations/stars')
    check(len(st) == 4, 'stars: 4 pictures (twinkle)')
    check(all(s.width == 240 and s.height <= TOP for s in st), 'stars are 240 wide and above the strip line')
    for s in st:
        check(opaque_count(s) >= 40, 'a star picture needs at least 40 lit pixels')
    check(len({s.tobytes() for s in st}) == 4, 'the four star pictures must all differ (twinkling)')
    # a star stays where it is: the pixel with full alpha in picture 0 is lit (alpha > 0) in at least 3 of the 4 pictures
    keep = [(x, y) for x in range(240) for y in range(st[0].height) if st[0].getpixel((x, y))[3] == 255]
    stay = sum(1 for x, y in keep if sum(1 for s in st if s.getpixel((x, y))[3] > 0) >= 3)
    check(stay >= 0.9 * len(keep), f'stars move: only {stay} of {len(keep)} stay lit in 3 of 4 pictures')


def left_edge(im):
    a = im.getchannel('A')
    for x in range(im.width):
        if any(a.getpixel((x, y)) >= 128 for y in range(im.height)):
            return x
    raise AssertionError('empty picture')


def centroid(im):
    """Alpha-weighted mean column of the ink, or None for an empty picture."""
    a = im.getchannel('A')
    cols = [sum(a.getpixel((x, y)) for y in range(a.height)) for x in range(a.width)]
    total = sum(cols)
    return None if not total else sum(x * c for x, c in enumerate(cols)) / total


CLOUD_BOXES = {'cloud-small': (96, 54), 'cloud-second': (80, 42)}   # the drifting clouds' folders (small-p shares small)


def test_cloud_big(folder, theme):
    """cloud-big stands still (it is the cloud of overcast, rain, snow, thunder, fog and of the showers). 24 pictures in
    two groups of 12 that only bob: 0-11 the overcast clouds (ink x 8..192), 12-23 two separate clouds for the showers
    (a 96 px one at x 0 and an 80 px one at x 130, ink x 0..210), in one 210 x 80 box."""
    fr = frames(folder, 'animations/cloud-big')
    check(len(fr) == 24 and all(f.size == (210, 80) for f in fr), 'cloud-big: 24 pictures of 210 x 80')
    for g, (x0, x1) in ((0, (8, 192)), (1, (0, 210))):
        group = fr[g * 12:(g + 1) * 12]
        boxes = {f.getchannel('A').getbbox()[0::2] for f in group}
        check(boxes == {(x0, x1)}, f'cloud-big group {g}: ink x range {boxes}, expected {(x0, x1)} in every picture (it only bobs)')
        check(len({f.tobytes() for f in group}) > 1, f'cloud-big group {g}: the pictures should bob a little')
        tops = {f.getchannel('A').getbbox()[1] for f in group}
        check(max(tops) - min(tops) <= 2, f'cloud-big group {g}: the bob is at most 2 px')
    # the showers picture is two clouds with a gap between them (the sun shows through it), not one cloud
    b = fr[12].getchannel('A')
    gap = [x for x in range(100, 126) if not any(b.getpixel((x, y)) for y in range(80))]
    check(len(gap) >= 10, f'the two showers clouds must be apart: only {len(gap)} empty columns between them')
    # showers and snow showers hang under the clouds: both tiles of each start (y 70) where the clouds reach down
    layers = {l['id']: l for l in theme['layers']}
    box_y = layers['cloud-big']['y']
    for name in ('showers', 'snow-showers'):
        for side in 'ab':
            tile = layers[f'{name}-{side}']
            x0, x1, y0 = tile['x'] - layers['cloud-big']['x'], tile['x'] + tile['width'] - layers['cloud-big']['x'], tile['y'] - box_y
            under = 0
            for x in range(x0, x1):
                rows = [y for y in range(80) if b.getpixel((x, y))]
                under += bool(rows) and max(rows) >= y0 - 2 and min(rows) < y0
            check(under >= 0.6 * (x1 - x0), f'{name}-{side}: only {under} of {x1 - x0} columns have a showers cloud over the start of the rain')
    # overcast: the clouds reach down to where the rain starts (y 82) across the tiles
    a = fr[0].getchannel('A')
    for name in ('rain', 'snow'):
        for side in 'ab':
            tile = layers[f'{name}-{side}']
            x0, x1, y0 = tile['x'] - 14, tile['x'] + tile['width'] - 14, tile['y'] - box_y
            under = sum(1 for x in range(x0, x1) if any(a.getpixel((x, y)) for y in range(y0 - 6, y0)))
            check(under >= 0.6 * (x1 - x0), f'{name}-{side}: only {under} of {x1 - x0} columns have overcast cloud at the start of the rain')


def test_clouds(folder):
    """The clouds never move against the wind: the wind comes from the right, it blows right to left. The pictures only bob
    (12 pictures, 1 fps): the cloud stays at the same x in all of them, so the pictures never move it left. The sideways
    drift, right to left once a minute, is the layer's x bound to the clock (test_theme.py, test_logic_sky.cpp).
    Drawn at their size, not scaled up."""
    for name, size in CLOUD_BOXES.items():
        fr = frames(folder, f'animations/{name}')
        check(len(fr) == 12 and all(f.size == size for f in fr), f'{name}: 12 pictures of {size}')
        # no sideways move at all: the ink's left edge and width are the same in every picture, so the centre of the ink
        # never moves right (nor left) from one picture to the next, the loop's last to first included
        boxes = {f.getchannel('A').getbbox()[0::2] for f in fr}
        check(len(boxes) == 1 and next(iter(boxes)) == (0, size[0]), f'{name}: the pictures move sideways: {boxes}')
        cs = [centroid(f) for f in fr]
        seq = cs + [cs[0]]
        for a, b in zip(seq, seq[1:]):
            check(b - a <= 0.01, f'{name}: the cloud moves right by {b - a:.1f} px between two pictures (the wind comes from the right)')
        check(len({f.tobytes() for f in fr}) > 1, f'{name}: the pictures should bob a little')
        # the bob is gentle: 2 px up and down at most
        tops = {f.getchannel('A').getbbox()[1] for f in fr}
        check(max(tops) - min(tops) <= 2, f'{name}: the bob is {max(tops) - min(tops)} px, at most 2')
        a = fr[0].getchannel('A')
        soft = total = 0
        for x in range(a.width):
            ys = [y for y in range(a.height) if a.getpixel((x, y)) > 0]
            if ys:
                total += 1
                soft += a.getpixel((x, ys[-1])) < 200
        check(soft >= 0.9 * total, f'{name}: only {soft} of {total} columns end in a soft pixel')


def test_fog(folder):
    fog = frames(folder, 'animations/fog')
    check(len(fog) == 8 and all(f.size == (120, 64) for f in fog), 'fog: 8 pictures of 120 x 64')
    # two tiles side by side join without a seam: the picture's left and right columns are neighbours in the pattern
    for f in fog:
        seam = sum(abs(f.getpixel((119, y))[3] - f.getpixel((0, y))[3]) for y in range(64)) / 64
        inner = sum(abs(f.getpixel((x + 1, y))[3] - f.getpixel((x, y))[3]) for y in range(64) for x in range(40, 50)) / 640
        check(seam <= inner * 2 + 1, f'fog tiles do not join: the step at the seam is {seam:.1f}, inside the tile it is {inner:.1f}')
    for f in fog:
        check(max(f.getchannel('A').getdata()) <= 200, 'fog is see-through (alpha at most 200)')
        top = alpha_sum(f.crop((0, 0, 98, 32)))
        low = alpha_sum(f.crop((0, 32, 98, 64)))
        check(low > top, 'fog is denser at the bottom')
        # a real mist: the bottom rows reach an alpha of 136 to 160 (measured), the top rows stay under 25
        rows = f.getchannel('A')
        check(max(rows.crop((0, 58, 120, 64)).getdata()) >= 100, 'fog: the bottom rows must be a visible mist (alpha 100 or more)')
        check(max(rows.crop((0, 0, 120, 6)).getdata()) <= 40, 'fog: the top rows must fade out (alpha 40 at most)')
    check(len({f.tobytes() for f in fog}) == 8, 'fog drifts: 8 different pictures')


def shifted_same(a, b, dy, share=0.9):
    """b is a moved down by dy rows (cyclic) in at least `share` of the lit pixels."""
    w, h = a.size
    lit = good = 0
    for y in range(h):
        for x in range(w):
            p = a.getpixel((x, y))
            if p[3]:
                lit += 1
                good += b.getpixel((x, (y + dy) % h)) == p
    return lit and good >= share * lit


def test_rain(folder):
    rain = frames(folder, 'animations/rain')
    check(len(rain) == 15 and all(f.size == (98, 50) for f in rain), 'rain: 15 pictures of 98 x 50')
    ink = [sum(alpha_sum(rain[g * 5 + k]) for k in range(5)) for g in range(3)]
    check(ink[0] < ink[1] < ink[2], f'rain gets denser from drizzle to heavy: {ink}')
    for g in range(3):
        for k in range(5):
            check(shifted_same(rain[g * 5 + k], rain[g * 5 + (k + 1) % 5], 10), f'rain group {g}: picture {k + 1} is not picture {k} moved 10 px down (a seamless fall)')
    # rain is blue-ish and see-through: not a white box
    check(all(p[2] >= p[0] for f in rain for p in f.getdata() if p[3]), 'rain drops are blue-ish')


def test_snow(folder):
    snow = frames(folder, 'animations/snow')
    check(len(snow) == 20 and all(f.size == (98, 50) for f in snow), 'snow: 20 pictures of 98 x 50')
    light = sum(alpha_sum(f) for f in snow[:10])
    heavy = sum(alpha_sum(f) for f in snow[10:])
    check(heavy > light * 1.2, f'heavy snow must carry clearly more flakes than light snow: {light} vs {heavy}')
    check(any(0 < p[3] < 255 for p in snow[0].getdata()), 'flakes are soft (partly transparent edges)')
    check(len({f.tobytes() for f in snow[:10]}) == 10, 'light snow: 10 different pictures')


def test_showers(folder):
    for name, n in (('showers', 8), ('snow-showers', 8)):
        sh = frames(folder, f'animations/{name}')
        check(len(sh) == n and all(f.size == (98, 50) for f in sh), f'{name}: {n} pictures of 98 x 50')
        a = [alpha_sum(f) for f in sh]
        check(a[7] < a[0] / 3, f'{name} thins out: {a}')
        check(a[0] == max(a[:4]) or a[0] >= 0.9 * max(a), f'{name} starts full: {a}')


def test_weather_blows_right_to_left(folder):
    """The wind comes from the RIGHT. The rain and the showers fall slanting to the left, and the fog drifts to the left
    (measured: rain 52 down-left links against 3 down-right, showers 24 against 0, fog moves 3 px left a picture).
    Snow sways both ways and the bolt zig-zags, so they have no direction to check."""
    def slant(im):
        a = im.getchannel('A')
        left = right = 0
        for y in range(a.height - 1):
            for x in range(1, a.width - 1):
                if a.getpixel((x, y)) > 60 and a.getpixel((x, y + 1)) <= 60:
                    left += a.getpixel((x - 1, y + 1)) > 60
                    right += a.getpixel((x + 1, y + 1)) > 60
        return left, right
    for name, indices in (('rain', (7, 12)), ('showers', (0, 2))):
        fr = frames(folder, f'animations/{name}')
        for i in indices:
            left, right = slant(fr[i])
            check(left >= 5 * max(right, 1), f'{name} picture {i}: drops must fall to the left (down-left links {left}, down-right {right})')
    fog = frames(folder, 'animations/fog')

    def profile(f):
        a = f.getchannel('A')
        return [sum(a.getpixel((x, y)) for y in range(a.height)) for x in range(a.width)]
    p0, p1 = profile(fog[0]), profile(fog[1])
    width = len(p0)
    best = min(range(-8, 9), key=lambda s: sum(abs(p1[(x + s) % width] - p0[x]) for x in range(width)))
    check(best < 0, f'fog must drift left: a feature of picture 0 is at x + {best} in picture 1')


def test_thunder(folder):
    th = frames(folder, 'animations/thunder')
    check(len(th) == 6 and all(f.size == (98, 76) for f in th), 'thunder: 6 pictures of 98 x 76')
    counts = [opaque_count(f) for f in th]
    check(counts[1] == 0, 'thunder picture 1 is dark (between the two strikes)')
    check(counts[0] >= 60 and counts[2] >= 60, f'strikes 0 and 2 must carry a bolt: {counts}')
    check(max(counts) <= 0.12 * 98 * 76, f'thunder is a bolt alone, not a flash box: {counts}')
    check(counts[5] < counts[0], 'the bolt fades at the end')
    check(all(p[0] > 180 and p[1] > 180 and p[2] > 200 for f in th for p in f.getdata() if p[3] >= 128), 'the bolt is white-ish')


def diff(a, b):
    """How many pixels differ between two same-size pictures."""
    return sum(1 for p, q in zip(a.getdata(), b.getdata()) if p != q)


def test_streaks(folder):
    """Wind streaks: two 120 px tiles cut from one 240 px picture, 24 pictures for light wind, then 24 for
    strong wind. They glide right to left (the wind comes from the right). Light moves 5 px a picture, strong 10, so each
    group loops without a jump."""
    a, b = frames(folder, 'animations/streaks-a'), frames(folder, 'animations/streaks-b')
    # Full loop: 24 pictures a group at 12 fps; halved (the default): 12 at 6 fps, every picture moves twice as far.
    n = len(a) // 2
    check(n in (24, 12) and len(a) == len(b) == 2 * n and all(f.size == (120, 136) for f in a + b), f'streaks: 2 x {2 * n} pictures of 120 x 136 (24 or 12 a group)')
    whole = []
    for fa, fb in zip(a, b):
        w = Image.new('RGBA', (240, 136))
        w.paste(fa, (0, 0))
        w.paste(fb, (120, 0))
        whole.append(w)
    for group, shift in ((0, 5 * 24 // n), (1, 10 * 24 // n)):
        g = whole[group * n:(group + 1) * n]
        for k in range(n):
            nxt = g[(k + 1) % n]
            moved = Image.new('RGBA', (240, 136))
            moved.paste(g[k].crop((shift, 0, 240, 136)), (0, 0))               # the wind comes from the right: LEFT
            moved.paste(g[k].crop((0, 0, shift, 136)), (240 - shift, 0))
            lit = opaque_count(g[k])
            same = sum(1 for p, q in zip(moved.getdata(), nxt.getdata()) if p[3] and p == q)
            check(lit and same >= 0.97 * lit, f'streaks group {group}: picture {(k + 1) % n} is not picture {k} moved {shift} px left ({same} of {lit})')
    light, strong = sum(opaque_count(f) for f in whole[:n]), sum(opaque_count(f) for f in whole[n:])
    check(strong > light * 1.5, f'strong wind has clearly more streaks than light wind: {light} vs {strong}')
    check(max(p[3] for f in whole for p in f.getdata()) <= 236, 'streaks stay faint (alpha at most about 90 %)')
    cross = sum(1 for f in whole[n:] if f.getpixel((119, 0))[3] or any(f.getpixel((119, y))[3] and f.getpixel((120, y))[3] for y in range(136)))
    check(cross >= n // 6, f'a streak must cross the seam between the tiles in some pictures ({cross} of {n})')


def test_sway(folder, theme):
    """Pines (hills) or antennas (city) that sway: group 0 calm (upright, all 12 pictures alike), 1 light, 2 strong."""
    layer = next(l for l in theme['layers'] if l['id'] == 'sway')
    fr = frames(folder, 'animations/sway')
    n = len(fr) // 3        # 12 a group in the full loop, 6 in the halved one (the default)
    check(n in (12, 6) and len(fr) == 3 * n and all(f.size == (layer['width'], layer['height']) for f in fr), f'sway: {3 * n} pictures of the layer size (12 or 6 a group)')
    check(len({f.tobytes() for f in fr[:n]}) == 1, f'calm: the {n} pictures are alike (the trees stand still)')
    check(opaque_count(fr[0]) > 0, 'calm sway layer is empty')
    light, strong = len({f.tobytes() for f in fr[n:2 * n]}), len({f.tobytes() for f in fr[2 * n:]})
    check(light >= n // 3 and strong >= n // 3, f'light and strong sway must move: {light} and {strong} different pictures')
    # the wind comes from the RIGHT: the trees lean to the LEFT. The mean centre of the ink of a windy group is left of the
    # calm one, and the strong group leans further than the light one.
    def tops(f):
        """Mean column of the ink in the top fifth of the picture: the tips of the pines or antennas."""
        a = f.getchannel('A')
        pts = [x for y in range(max(1, f.height // 5)) for x in range(f.width) if a.getpixel((x, y))]
        return sum(pts) / len(pts)

    def lean(group):
        return sum(tops(f) for f in group) / len(group)
    calm_x, light_x, strong_x = lean(fr[:n]), lean(fr[n:2 * n]), lean(fr[2 * n:])
    check(light_x < calm_x - 0.3 and strong_x < light_x - 0.3, f'trees must lean left in the wind (mean column of the tips: calm {calm_x:.2f}, light {light_x:.2f}, strong {strong_x:.2f})')
    check(diff(fr[0], fr[2 * n]) > diff(fr[0], fr[n]), 'strong wind bends more than light wind')
    check(diff(fr[0], fr[n + n // 4]) > 0, 'light wind differs from calm')
    # the picture sits on the strip: it never paints over a different colour of the strip's own picture
    strip = pic(folder, 'images/strip.png')
    sy = next(l for l in theme['layers'] if l['id'] == 'strip')['y']
    bad = 0
    for f in fr:
        for y in range(f.height):
            for x in range(f.width):
                p = f.getpixel((x, y))
                if p[3] == 255:
                    yy = layer['y'] + y - sy
                    q = strip.getpixel((layer['x'] + x, yy)) if 0 <= yy < strip.height else (0, 0, 0, 0)
                    if q[3] == 255 and q[:3] != p[:3]:
                        bad += 1
    check(bad == 0, f'sway pictures paint {bad} pixels over a different colour of the strip (a tree on the near hill)')


def test_flag(folder, theme):
    """The windsock on the hill (orange and white) or a plain one-colour pennant on the tallest roof
    (amber, no stripes, no emblem: a neutral flag)."""
    layer = next(l for l in theme['layers'] if l['id'] == 'flag')
    fr = frames(folder, 'animations/flag')
    n = len(fr) // 3        # 24 a group in the full loop, 12 in the halved one (the default)
    check(n in (24, 12) and len(fr) == 3 * n and all(f.size == (layer['width'], layer['height']) for f in fr), f'flag: {3 * n} pictures of the layer size (24 or 12 a group)')
    check(len({f.tobytes() for f in fr[n:2 * n]}) >= n // 4 and len({f.tobytes() for f in fr[2 * n:]}) >= n // 4, 'light and strong wind move the flag')

    def motion(group):
        return max(diff(group[0], g) for g in group)
    calm, light, strong = motion(fr[:n]), motion(fr[n:2 * n]), motion(fr[2 * n:])
    check(calm < light and calm < strong, f'calm hangs nearly still, light and strong flap more: {calm}, {light}, {strong}')
    colours = {p[:3] for f in fr for p in f.getdata() if p[3] == 255}
    if 'sky-city' in folder.name:
        flag = hexc('#ffd678')
        cloth = colours - {STRIP, (26, 32, 46)}
        check(cloth == {flag}, f'the city flag must be one plain colour {flag}, the pictures hold {sorted(cloth)}')
        check(not any(r > 200 and g < 110 for r, g, b in colours), 'no red in the flag')
    else:
        check((240, 120, 40) in colours and (245, 240, 230) in colours, 'the windsock is orange and white')
    # the strong wind holds the cloth out stiffer: its ink reaches further sideways than the calm one
    def width(f):
        box = f.getchannel('A').getbbox()
        return box[2] - box[0]
    check(max(width(f) for f in fr[2 * n:]) > width(fr[0]), 'strong wind holds the flag out wider than calm')
    # the wind comes from the RIGHT: the windsock and the pennant fly to the LEFT of their pole. The cloth's pixels (not the
    # pole's) lie left of the pole in the windy groups, on average further left in strong wind than in light wind.
    import strip_art
    if 'sky-city' in folder.name:
        pole_x = strip_art.tallest_roof()[0] + 3
        cloth = {hexc('#ffd678')}
    else:
        pole_x = 204
        cloth = {(240, 120, 40), (245, 240, 230)}

    def mean_cloth_x(group):
        xs = [layer['x'] + x for f in group for y in range(f.height) for x in range(f.width)
              if f.getpixel((x, y))[3] == 255 and f.getpixel((x, y))[:3] in cloth]
        return sum(xs) / len(xs)
    light_c, strong_c = mean_cloth_x(fr[n:2 * n]), mean_cloth_x(fr[2 * n:])
    check(light_c < pole_x - 3 and strong_c < light_c, f'the flag must fly left of its pole (x {pole_x}): light {light_c:.1f}, strong {strong_c:.1f}')


def test_flag_grey(tmp):
    """The light-grey alternative of the city flag (layout.FLAG_COLORS): the same pictures in #c8ceda."""
    import wind_art
    fr = wind_art.flag_frames('city', 'grey')
    cloth = {p[:3] for f in fr for p in f.getdata() if p[3] == 255} - {STRIP, (26, 32, 46)}
    check(cloth == {hexc('#c8ceda')}, f'the grey flag must be one plain colour #c8ceda, it holds {sorted(cloth)}')


def test_stale_wipe(folder):
    wipe = frames(folder, 'animations/stale-wipe')
    check(len(wipe) == 6 and all(f.size == (240, 240 - TOP) for f in wipe), f'stale wipe: 6 pictures of 240 x 92 (found {len(wipe)})')
    check(len({f.tobytes() for f in wipe}) == 6, 'the six wipe pictures must all differ (the bars move)')
    for f in wipe:
        a = list(f.getchannel('A').getdata())
        check(min(a) >= 80, 'the wipe covers every pixel of the strip (alpha >= 80)')
        check(max(a) <= 200, 'the wipe lets the strip show through (alpha <= 200)')


def test_stale_visible(folder):
    """The marker must be seen and must leave the time readable.
    Numbers from stale_contrast.py, worst picture of the animation. A marker that is hard to see has seen 0.00 and bar/gap 1.67."""
    stale_floor(frames(folder, 'animations/stale-wipe'))


def stale_floor(wipe, name='stale wipe'):
    import stale_contrast
    r = stale_contrast.worst_of(wipe)
    check(r['seen'] >= 0.25, f'{name}: at least a quarter of it must stand out from the strip (contrast >= 2), it is {r["seen"]:.2f}')
    check(r['bar_gap'] >= 3.0, f'{name}: bars must stand out from the veil between them (contrast >= 3), it is {r["bar_gap"]:.2f}')
    check(r['readable']['white'] >= 0.5, f'{name}: the time must stay readable (contrast >= 3) on half of it, it is {r["readable"]["white"]:.2f}')
    check(r['readable']['amber'] >= 0.5, f'{name}: the temperature must stay readable on half of it, it is {r["readable"]["amber"]:.2f}')


STALE_DEVICE_LIMIT = 45000
# The limit, in bytes of the device format for all six pictures: a sweep with a continuous edge costs about four times as much
# as the generated one (~70 distinct colours on its edge defeat the run-length coding); the generated one with a 3-level edge
# measures 30,870 B. 45,000 leaves room for a redraw and refuses the soft ramp.


def device_bytes(images):
    """Size of the pictures as the device stores them (STI1/STI2, whichever is smallest), from the packer."""
    import stf_tools
    tools = stf_tools.SMALLTV_MOD / 'tools'
    if not (tools / 'theme_pack.py').exists():
        raise AssertionError(f'device size check: {tools}/theme_pack.py not found (set SMALLTV_MOD to the checkout of smalltv-mod)')
    sys.path.insert(0, str(tools))
    import theme_pack
    return sum(len(theme_pack.encode_image(im, sti2=True)) for im in images)


def test_stale_size(folder):
    size = device_bytes(frames(folder, 'animations/stale-wipe'))
    check(size <= STALE_DEVICE_LIMIT, f'stale wipe: {size} B in the device format, the limit is {STALE_DEVICE_LIMIT} B')


def test_stale_motion(folder):
    """The generated marker: the bars slant up to the right and every picture is the last one moved 10 px right,
    the sixth wrapping to the first (60 px pitch)."""
    from PIL import ImageChops
    wipe = frames(folder, 'animations/stale-wipe')
    al = [f.getchannel('A') for f in wipe]

    def diff(a, b, shift):
        return sum(ImageChops.difference(ImageChops.offset(a, shift, 0).crop((70, 0, 170, 92)), b.crop((70, 0, 170, 92))).getdata())
    for i in range(6):
        a, b = al[i], al[(i + 1) % 6]
        check(diff(a, b, 10) < diff(a, b, -10), f'stale wipe: picture {i} to {(i + 1) % 6} must move the bars 10 px right')
    veil = min(al[0].getdata())
    a = max(al, key=lambda im: max(im.getpixel((x, 91)) for x in range(100, 140)))
    x0 = max(range(100, 140), key=lambda x: a.getpixel((x, 91)))
    check(a.getpixel((x0, 91)) > veil + 40, 'stale wipe: no bar found on the bottom row')

    def along(sign):
        return sum(a.getpixel((x0 + sign * round(100 * (91 - y) / 91), y)) - veil for y in range(0, 92, 7)) / 14
    check(along(1) > 2 * along(-1), f'stale wipe: the bars must slant up to the right ({along(1):.0f} vs {along(-1):.0f})')
    # the bars keep their weight: the strip's mean alpha stays near that of the generated one
    mean = sum(sum(f.getdata()) for f in al) / (6 * 240 * 92)
    check(130 <= mean <= 165, f'stale wipe: mean alpha {mean:.0f} outside 130-165 (the generated marker measures 147: the veil and the bars keep their weight)')


def test_stale_generated_marker():
    """The marker the generator draws (stale_art) meets the floor, has six pictures of 240 x 92, shows the strip through it and
    stays in the size limit of the device format."""
    import stale_art
    wipe = stale_art.frames()
    stale_floor(wipe, 'generated stale wipe')
    check(len(wipe) == 6 and all(f.size == (240, 240 - TOP) for f in wipe), 'generated stale wipe: 6 pictures of 240 x 92')
    check(max(max(f.getchannel('A').getdata()) for f in wipe) <= 200, 'generated stale wipe: the strip must show through')
    size = device_bytes(wipe)
    check(size <= STALE_DEVICE_LIMIT, f'generated stale wipe: {size} B in the device format, the limit is {STALE_DEVICE_LIMIT} B')


def test_stale_floor_can_fail():
    """A wipe that hides the time (opaque everywhere) fails the floor: the floor can fail as well as pass."""
    solid = Image.new('RGBA', (240, 240 - TOP), (10, 12, 20, 200))
    solid_bars = solid.copy()
    for x in range(0, 240, 20):
        for y in range(92):
            solid_bars.putpixel((x, y), (255, 255, 255, 200))
    try:
        stale_floor([solid_bars], 'opaque test wipe')
        check(False, 'a wipe of near-opaque veil with thin lines passed the floor')
    except AssertionError as e:
        check('opaque test wipe' in str(e), f'the floor must refuse the near-opaque wipe, got: {e}')


def main():
    themes = {}
    for folder in folders:
        theme = json.load(open(folder / 'theme.json'))
        themes[folder.name] = theme
        test_strip(folder, theme)
        test_contrast(folder, theme)
        test_sun_moon(folder)
        test_stars(folder)
        test_clouds(folder)
        test_cloud_big(folder, theme)
        test_fog(folder)
        test_rain(folder)
        test_snow(folder)
        test_showers(folder)
        test_weather_blows_right_to_left(folder)
        test_thunder(folder)
        test_streaks(folder)
        test_sway(folder, theme)
        test_flag(folder, theme)
        test_stale_wipe(folder)
        test_stale_visible(folder)
        test_stale_size(folder)
        test_stale_motion(folder)
        print(f'{folder.name}: art ok')
    byname = {f.name: f for f in folders}
    if 'sky-hills' in byname and 'sky-city' in byname:
        test_strip_kinds(byname['sky-hills'], byname['sky-city'])
        test_city_windows(byname['sky-city'])
        test_flag_grey(None)
    test_stale_generated_marker()
    test_stale_floor_can_fail()
    print('sky art tests passed')


if __name__ == '__main__':
    main()
