#!/usr/bin/env python3
"""Static checks on the manifest (theme.json) of the sky themes and their folders. No engine needed.

Usage: python3 tests/test_theme.py [folder ...]   (default: sky-hills and sky-city in the top folder)
It describes the design of the themes:
  1 limits of the firmware: at most 40 layers, at most 4 package fonts, no grain, only the manifest features the firmware
    has (show, show-time, {WW}, {YY}, decimals, lookups, frame-by-value with group, pause)
  2 the layers, their order and their boxes
  3 the texts (place, font, colour, show rules)
  4 the sky pictures: the show rules, the frame bindings, the groups, the fps
  5 the data: fields, decimals, the host
  6 every source exists, with the right number of pictures
Prints 'sky theme tests passed' at the end; the first failure stops with a message.
"""
import json
import re
import sys
from pathlib import Path

from PIL import Image

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'generator'))
import layout  # noqa: E402

# The light the sky follows: the build's default is layout.TOP_LIGHT (top light), so the numbers a built folder must have
# follow it. Both sets are written out here (not read from layout), so a wrong number in layout fails the test;
# test_toplight.py pins the same numbers and how they were fitted.
if layout.TOP_LIGHT:
    SKY_AT, GREY_AT, SUN_IN = [0, 1, 120, 270, 465], 47, [10, 120]
else:
    SKY_AT, GREY_AT, SUN_IN = [0, 1, 60, 150, 300], 20, [1, 60]
folders = [Path(a) for a in sys.argv[1:]] or [here.parent / 'sky-hills', here.parent / 'sky-city']

MAX_LAYERS, MAX_FONTS = 40, 4      # 34 layers with the fog rule, 35 with the peek layer: the firmware's THEME_MAX_LAYERS is 40
ASCENT_BIG = 35                    # ascent of the big font (45 px)
TOP = 148
# Manifest keys a layer may use (the features of the firmware).
LAYER_KEYS = {'id', 'type', 'x', 'y', 'width', 'height', 'anchor', 'value', 'font', 'color', 'fill', 'shape',
              'source', 'frames', 'fps', 'loop', 'pause', 'show', 'bind'}
RULE_KEYS = {'source', 'in', 'every', 'missing'}
BIND_KEYS = {'fill', 'x', 'y', 'frame'}
FIELD_KEYS = {'id', 'path', 'decimals'}

ORDER = ['sky', 'sky-grey', 'stars', 'sky-grey-showers', 'moon', 'sun', 'sky-grey-fog', 'cloud-small', 'cloud-small-p', 'cloud-second', 'cloud-big',
         'cloud-big-fog', 'rain-a', 'rain-b', 'snow-a', 'snow-b', 'showers-a', 'showers-b',
         'snow-showers-a', 'snow-showers-b', 'thunder', 'streaks-a', 'streaks-b', 'strip', 'sway', 'flag',
         'fog-a', 'fog-b', 'time', 'date-day', 'date-week', 'temp', 'hilo', 'rain-mm', 'stale-wipe']

CLEAR = [[0, 2], [80, 82], [85, 86]]
FOG = [[45, 48]]                      # fog: drawn over the sky above it (sun, moon and stars show through, see test_fog.py)
NOT_FOG = [[3, 44], [49, None]]       # the codes from 3 up that are not fog: the big cloud
SHOWERS = [[80, 82], [85, 86]]        # the shower codes: in the middle-cloud rule: blue sky with low mid
NOT_GREY = [[3, 44], [49, 79], [83, 84], [87, None]]     # grey sky: from code 3 up except fog and showers (their grey is sky-grey-fog)
PRECIP_ART = {'rain': ('animations/rain', 15, 6), 'snow': ('animations/snow', 20, 4),
              'showers': ('animations/showers', 8, 4), 'snow-showers': ('animations/snow-showers', 8, 3)}


def rule(source, ranges, **more):
    out = {'source': source, 'in': ranges}
    out.update(more)
    return out


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def load(folder):
    theme = json.load(open(folder / 'theme.json'))
    return theme, {layer['id']: layer for layer in theme['layers']}


def test_limits(folder, theme, layers):
    check(theme.get('spec') == 2, 'spec must be 2')
    n = len(theme['layers'])
    check(n <= MAX_LAYERS, f'{n} layers, the firmware allows {MAX_LAYERS}')
    check(len(layers) == n, 'a layer id is used twice')
    fonts = sorted((folder / 'fonts').glob('*.json'))
    check(len(fonts) <= MAX_FONTS, f'{len(fonts)} package fonts, the firmware allows {MAX_FONTS}')
    used = {layer['font'] for layer in theme['layers'] if 'font' in layer}
    check(used == {f.stem for f in fonts}, f'fonts used {sorted(used)} differ from fonts/*.json {[f.stem for f in fonts]}')
    for f in fonts:
        spec = json.load(open(f))
        check('grain' not in spec, f'{f.name}: no grain (the firmware has none)')
        check(set(spec) <= {'file', 'size', 'glyphs'}, f'{f.name}: keys {sorted(spec)}')
        check((folder / 'fonts' / spec['file']).exists(), f'{f.name}: font file {spec["file"]} missing')
    for layer in theme['layers']:
        extra = set(layer) - LAYER_KEYS
        check(not extra, f'{layer["id"]}: keys {sorted(extra)} are not in the allowed set')
        for r in layer.get('show', []):
            check(set(r) <= RULE_KEYS, f'{layer["id"]}: show rule keys {sorted(set(r) - RULE_KEYS)}')
        check(set(layer.get('bind', {})) <= BIND_KEYS, f'{layer["id"]}: bind keys')
        if 'pause' in layer:
            check('frame' not in layer.get('bind', {}), f'{layer["id"]}: pause and a frame binding together')
    for d in theme['data']:
        for field in d['fields']:
            check(set(field) <= FIELD_KEYS, f'field {field["id"]}: keys {sorted(set(field) - FIELD_KEYS)}')


def test_order_and_ids(folder, theme, layers):
    ids = [layer['id'] for layer in theme['layers']]
    # The city has one more layer than the hills: the lit windows, right after the strip (test_lights.py looks at them closely).
    city = theme['theme']['id'] == 'sky-city'
    cut = ORDER.index('strip') + 1
    want = ORDER[:cut] + (['windows'] if city else []) + ORDER[cut:]
    check(ids == want, f'layer order is {ids}')
    check(len(ids) == (36 if city else 35),
          f'{len(ids)} layers, the design (base theme + the fog rule + the peek layer{" + the lit windows" if city else ""}) has {36 if city else 35}, the firmware limit is 40')
    # Rain, snow and the streaks come before the strip: the hills cover their lower edge. The sway and the flag sit
    # on the strip, the fog over the strip's top, and all of it before the text.
    check(ids.index('strip') > ids.index('streaks-b'), 'the strip is drawn over the sky pictures')
    check(ids.index('strip') < ids.index('sway') < ids.index('flag') < ids.index('fog-a') < ids.index('time'), 'sway, flag and fog sit between the strip and the text')
    # Every text is drawn after the strip, and the stale wipe is last (it covers the strip and the texts).
    for t in ('time', 'date-day', 'date-week', 'temp', 'hilo', 'rain-mm'):
        check(ids.index(t) > ids.index('strip'), f'{t} is drawn after the strip')
    check(ids[-1] == 'stale-wipe', 'the stale wipe is the last layer')


def test_display(folder, theme, layers):
    d = theme['display']
    check((d['width'], d['height']) == (240, 240), 'display must be 240 x 240')
    check(d['background'].lower() == '#0e121c', f'background is the strip colour #0e121c, it is {d["background"]}')
    sky, strip = layers['sky'], layers['strip']
    check((sky['x'], sky['y'], sky['width'], sky['height']) == (0, 0, 240, TOP + 2), f'sky box is {sky}')
    check(sky['type'] == 'shape' and sky['shape'] == 'rectangle', 'sky is a rectangle shape')
    stops = sky['bind']['fill']
    check(stops['source'] == 'w.sun', 'the sky colour follows w.sun')
    check([s['at'] for s in stops['stops']] == SKY_AT, f'sky stops (layout.TOP_LIGHT is {layout.TOP_LIGHT}) at {stops["stops"]}')
    check([s['value'] for s in stops['stops']] == ['#10192f', '#d9825b', '#d99aa6', '#7fb2e0', '#5a9fe6'], 'sky colours')
    check(sky['fill'].lower() == '#f2d21e', 'with no data the sky is yellow #f2d21e')
    grey = layers['sky-grey']
    check((grey['x'], grey['y'], grey['width'], grey['height']) == (0, 0, 240, TOP + 2), 'sky-grey box')
    check(grey['show'] == [rule('w.code', NOT_GREY)], f'sky-grey show {grey["show"]}')
    check(grey['bind']['fill']['stops'] == [{'at': 0, 'value': '#262626'}, {'at': GREY_AT, 'value': '#6c7684'}], 'sky-grey ramp')
    check(strip['type'] == 'image' and strip['source'] == 'images/strip.png', 'the strip is images/strip.png')
    check(strip['x'] == 0 and 90 <= strip['y'] <= 130, f'strip y {strip["y"]}')
    check(not strip.get('show') and not strip.get('bind'), 'the strip is always drawn')
    im = Image.open(folder / 'images' / 'strip.png')
    check(im.width == 240 and strip['y'] + im.height == 240, f'the strip picture {im.size} at y {strip["y"]} must end at row 240')


def test_texts(folder, theme, layers):
    want = {
        # Left column: date line 1, date line 2, the time; right column: the temperature, the high/low and the rain, all in
        # the strip. y is the top of the line box (baseline minus the font's ascent: big 35 (45 px), small 16). All ink ends
        # by row 231 (the glass edge): baselines 166, 189, 231 on the left, 185, 209, 231 on the right.
        # The left column's x is 10 (accepting 4 clear columns between the time and the rain text from "100.0mm" up; x 8
        # would give 6 but is not wanted); test_fit.py pins that gap of 4.
        'time': dict(x=10, y=231 - ASCENT_BIG, anchor='top-left', value='{HH}:{MM}', font='sky-big', color='#faf7ec'),
        'date-day': dict(x=10, y=150, anchor='top-left', value='{DD} {MON} {YY}', font='sky-small', color='#c8ceda'),
        'date-week': dict(x=10, y=173, anchor='top-left', value='{WD} - W{WW}', font='sky-small', color='#c8ceda'),
        'temp': dict(x=232, y=150, anchor='top-right', value='{w.temp}', font='sky-big', color='#ffd678'),
        'hilo': dict(x=232, y=193, anchor='top-right', value='{d.hi}/{d.lo}', font='sky-small', color='#c8ceda'),
        'rain-mm': dict(x=232, y=215, anchor='top-right', value='{w.rain}mm', font='sky-small', color='#c8ceda'),
    }
    for id_, w in want.items():
        layer = layers[id_]
        check(layer['type'] == 'text', f'{id_} must be a text layer')
        for key, value in w.items():
            check(layer[key].lower() == value.lower() if isinstance(value, str) else layer[key] == value, f'{id_}.{key} is {layer[key]!r}, expected {value!r}')
        # every text is always shown: the high/low and the rain are two lines
        check('show' not in layer, f'{id_} is always shown')


def fps_of(layer):
    return layer['fps']


def test_sky_pictures(folder, theme, layers):
    sun = layers['sun']
    check(sun['type'] == 'image' and sun['source'] == 'images/sun.png', 'sun is images/sun.png')
    check(sun['show'] == [rule('w.code', CLEAR + FOG), rule('w.day', [[1, 1]], missing=True)], f'sun show {sun["show"]}')
    check(sun['bind']['x'] == {'source': 'w.sun', 'input': SUN_IN, 'output': [20, 150]}, f'sun x bind {sun["bind"]["x"]}')
    check(sun['bind']['y'] == {'source': 'w.sun', 'input': SUN_IN, 'output': [92, 20]}, f'sun y bind {sun["bind"]["y"]}')
    moon = layers['moon']
    check(moon['type'] == 'animation' and moon['source'] == 'animations/moon' and moon['frames'] == 8, 'moon: 8 pictures')
    check((moon['x'], moon['y'], moon['width'], moon['height']) == (142, 12, 72, 72), 'moon box')
    check(moon['show'] == [rule('w.day', [[0, 0]], missing=True), rule('w.code', CLEAR + FOG, missing=True)], f'moon show {moon["show"]}')
    check(moon['bind']['frame'] == {'source': 'time.moon', 'stops': [
        {'at': 0, 'frame': 0}, {'at': 2, 'frame': 1}, {'at': 6, 'frame': 2}, {'at': 10, 'frame': 3}, {'at': 13, 'frame': 4},
        {'at': 17, 'frame': 5}, {'at': 21, 'frame': 6}, {'at': 24, 'frame': 7}, {'at': 28, 'frame': 0}]}, 'moon phases by time.moon')
    stars = layers['stars']
    check(stars['source'] == 'animations/stars' and stars['frames'] == 4 and stars['fps'] == 2 and stars['loop'] is True, 'stars twinkle: 4 pictures at 2 fps')
    check(stars['show'] == [rule('w.day', [[0, 0]]), rule('w.code', [[0, 2]] + FOG + SHOWERS)], f'stars show {stars["show"]}')
    check((stars['x'], stars['y']) == (0, 0) and stars['width'] == 240 and stars['height'] <= TOP, 'stars box')
    # Clouds, drawn at their size (not scaled): the big one is 210 x 80 (its box).
    # cloud-small is the few-clouds cloud (code 1); cloud-small-p (same pictures) is the partly cloudy one that just touches
    # the sun, together with cloud-second (partly cloudy: at 144, 72).
    # The wind comes from the RIGHT (the rain's slant and the other art read right to left too), so the
    # fair-weather clouds drift right to left with the clock. The pictures only bob (12 pictures at 1 fps, no
    # sideways move); the layer's x is bound to time.second: one linear ramp per minute (the engine allows two points only)
    # from off the RIGHT edge (second 0) to off the LEFT edge (second 59), so a cloud leaves on the left at the end of the
    # minute and comes in on the right at the start, with no visible jump. Each cloud stands at its place (the partly cloudy
    # composition: touching the sun) at its own second, `at`.
    # name: (picture folder, y, layer height, ink width, place x, second at the place, x at second 0, x at second 59)
    CLOUD = {'cloud-small': ('cloud-small', 44, 54, 96, 14, 39, 240, -102),
             'cloud-small-p': ('cloud-small', 48, 54, 96, 64, 30, 240, -107),
             'cloud-second': ('cloud-second', 72, 42, 80, 144, 30, 376, -81)}
    # Only the fair-weather clouds drift: few clouds (code 1) and partly cloudy (code 2). The clouds of rain, snow, thunder,
    # fog, showers and overcast stand still (otherwise the rain would fall from nothing).
    SHOW = {'cloud-small': [[1, 1]], 'cloud-small-p': [[2, 2]], 'cloud-second': [[2, 2]]}
    for id_, (src, y, h, w, x0, at, xs, xe) in CLOUD.items():
        c = layers[id_]
        check((c['source'], c['frames'], c['fps']) == (f'animations/{src}', 12, 1) and c['loop'] is True, f'{id_}: 12 pictures at 1 fps')
        check((c['x'], c['y'], c['width'], c['height']) == (x0, y, w, h), f'{id_} box {(c["x"], c["y"], c["width"], c["height"])}')
        check(c['show'] == [rule('w.code', SHOW[id_])], f'{id_} show {c["show"]}')
        want = {'x': {'source': 'time.second', 'input': [0, 59], 'output': [xs, xe]}}
        check(c['bind'] == want, f'{id_} bind {c["bind"]}')
        check(xs >= 240 and xe <= -w and xs > xe, f'{id_}: must start wholly off the right edge ({xs} >= 240) and end wholly off the left ({xe} <= {-w}), moving left')
        speed = (xs - xe) / 59
        check(4 <= speed <= 9, f'{id_}: {speed:.1f} px a second, expected about one lap a minute (4..9)')
        placed = xs + at * (xe - xs) / 59
        check(abs(placed - x0) <= 1, f'{id_}: at second {at} it stands at x {placed:.1f}, its place is x {x0}')
    check(layers['cloud-small']['source'] == layers['cloud-small-p']['source'], 'cloud-small and cloud-small-p share their pictures')
    # cloud-big shows for every code from 3 up except the fog (cloud-big-fog) and has NO x bind (and no y bind): it stands still. Its two picture groups
    # of 12 (frame bind by w.code): group 0 the overcast clouds (all but the showers), group 1 two separate
    # clouds over the showers (80-82 and snow showers 85-86); both in one 210 x 80 box at (14, 14).
    cb = layers['cloud-big']
    check((cb['source'], cb['frames'], cb['fps']) == ('animations/cloud-big', 24, 1) and cb['loop'] is True, 'cloud-big: 24 pictures at 1 fps')
    check((cb['x'], cb['y'], cb['width'], cb['height']) == (14, 14, 210, 80), f'cloud-big box {(cb["x"], cb["y"], cb["width"], cb["height"])}')
    check(cb['show'] == [rule('w.code', NOT_FOG)], f'cloud-big show {cb["show"]}')
    check(cb['bind'] == {'frame': {'source': 'w.code', 'group': 12, 'stops': [
        {'at': 0, 'frame': 0}, {'at': 80, 'frame': 1}, {'at': 83, 'frame': 0}, {'at': 85, 'frame': 1}, {'at': 87, 'frame': 0}]}}, f'cloud-big bind {cb["bind"]}')
    for l in theme['layers']:
        covers_rain = any(r['source'] == 'w.code' and any(hi is None or hi >= 3 for lo, hi in r['in']) for r in l.get('show', []))
        if l['id'].startswith('cloud') and covers_rain:
            check('x' not in l.get('bind', {}) and 'y' not in l.get('bind', {}), f'{l["id"]} shows in weather from code 3 up and must not move')
    check(layers['showers-a']['y'] == 70 and layers['snow-showers-a']['y'] == 70, 'showers hang under the showers picture of cloud-big (y 70)')
    # "just touching the sun" in partly cloudy at second 30 (sun at full light: 150..222 x 20..92; the small cloud's ink is
    # 96 wide at x 64, the second's 80 wide at x 144, top row y 72); it drifts away and comes back once a minute.
    # Few clouds (x 14 at second 20, 96 wide) stay clear of the sun.
    sun_x0, sun_y1 = 150, 92
    check(CLOUD['cloud-small-p'][5] == CLOUD['cloud-second'][5] == 30, 'the partly cloudy pair stands in place at the same second')
    check(6 <= 64 + 96 - sun_x0 <= 30, 'partly cloudy: the small cloud must pass the sun by 6..30 px')
    check(6 <= sun_y1 - 72 <= 30 and 144 <= 222 and 144 + 80 >= sun_x0, 'partly cloudy: the second cloud must touch the sun from below')
    check(14 + 96 <= sun_x0 - 10, 'few clouds: the cloud stays clear of the sun')
    # two tiles for each wide effect: the same pictures at two places side by side. Rain and snow start
    # at the lower edge of the big cloud (y 82, its underside is at 94); showers start at the two small clouds (y 70).
    # The fog (in the foreground, over the strip, not over the text) is 120 wide, so two tiles cover the screen.
    tiles = [('fog', 'animations/fog', 8, 3, [[45, 48]], 64, 96, 120, (0, 120)),
             ('rain', *PRECIP_ART['rain'], [[51, 57], [61, 67], [95, None]], 50, 82, 98, (22, 120)),
             ('snow', *PRECIP_ART['snow'], [[71, 73], [75, 75], [77, 77]], 50, 82, 98, (22, 120)),
             ('showers', *PRECIP_ART['showers'], [[80, 82]], 50, 70, 98, (22, 120)),
             ('snow-showers', *PRECIP_ART['snow-showers'], [[85, 86]], 50, 70, 98, (22, 120))]
    for name, source, frames, fps, rng, height, y, width, xs in tiles:
        a, b = layers[name + '-a'], layers[name + '-b']
        for t, x in ((a, xs[0]), (b, xs[1])):
            check(t['type'] == 'animation' and t['source'] == source and t['frames'] == frames and t['fps'] == fps and t['loop'] is True,
                  f'{t["id"]}: {source}, {frames} pictures, {fps} fps')
            check((t['x'], t['y'], t['width'], t['height']) == (x, y, width, height), f'{t["id"]} box {(t["x"], t["y"], t["width"], t["height"])}')
            check(t['show'] == [rule('w.code', rng)], f'{t["id"]} show {t["show"]}')
        check({k: v for k, v in a.items() if k not in ('id', 'x')} == {k: v for k, v in b.items() if k not in ('id', 'x')}, f'{name}: both tiles must be alike except id and x')
    for name in ('showers', 'snow-showers'):
        check(layers[name + '-a']['pause'] == 3000 and layers[name + '-b']['pause'] == 3000, f'{name} keeps its 3 s pause')
    check(layers['rain-a']['bind']['frame'] == {'source': 'w.code', 'group': 5, 'stops': [
        {'at': 51, 'frame': 0}, {'at': 61, 'frame': 1}, {'at': 65, 'frame': 2}, {'at': 66, 'frame': 1}, {'at': 67, 'frame': 2}]}, 'rain groups')
    check(layers['snow-a']['bind']['frame'] == {'source': 'w.code', 'group': 10, 'stops': [
        {'at': 0, 'frame': 0}, {'at': 75, 'frame': 1}, {'at': 76, 'frame': 0}]}, 'snow groups')
    th = layers['thunder']
    check(th['source'] == 'animations/thunder' and th['frames'] == 6 and th['fps'] == 8 and th['pause'] == 1500, 'thunder: 6 pictures, 8 fps, 1.5 s pause')
    check(th['show'] == [rule('w.code', [[95, None]])], 'thunder show')
    check((th['x'], th['y'], th['width'], th['height']) == (71, 62, 98, 76), 'thunder box (the bolt starts at the cloud)')
    # The wind: streaks over the sky (two tiles, 24 pictures for light and 24 for strong wind,
    # picked by w.wind, shown from 19.5 km/h), pines or antennas that sway and a windsock or a flag
    # (3 groups: calm, light, strong; always shown). Three speeds: calm below 19.5, light up to 39, strong from 39.
    # Two ways of drawing the wind layers (wind_art.PLANS): the full loop, or the halved one (every second
    # picture at half the fps: the same loop length, so the same speeds). (pictures per group, fps) of streaks / sway / flag.
    halved = layers['streaks-a']['frames'] == 24
    wind = {False: {'streaks': (24, 12), 'sway': (12, 6), 'flag': (24, 12)},
            True: {'streaks': (12, 6), 'sway': (6, 3), 'flag': (12, 6)}}[halved]
    for id_, x in (('streaks-a', 0), ('streaks-b', 120)):
        s = layers[id_]
        n, f = wind['streaks']
        check(s['type'] == 'animation' and s['source'] == 'animations/streaks-' + id_[-1] and s['frames'] == 2 * n and s['fps'] == f and s['loop'] is True, f'{id_}: {2 * n} pictures at {f} fps')
        check((s['x'], s['y'], s['width'], s['height']) == (x, 0, 120, 136), f'{id_} box')
        check(s['show'] == [rule('w.wind', [[19.5, None]])], f'{id_} show {s["show"]}')
        check(s['bind'] == {'frame': {'source': 'w.wind', 'group': n, 'stops': [{'at': 19.5, 'frame': 0}, {'at': 39, 'frame': 1}]}}, f'{id_} groups {s["bind"]}')
    for id_ in ('sway', 'flag'):
        w = layers[id_]
        check(w['type'] == 'animation' and w['loop'] is True and 'show' not in w, f'{id_} is always shown')
        check(w['source'] == f'animations/{id_}', f'{id_} source')
        check(w['x'] >= 0 and w['x'] + w['width'] <= 240 and w['y'] >= 60 and w['y'] + w['height'] <= TOP + 12, f'{id_} box {(w["x"], w["y"], w["width"], w["height"])}')
    for id_ in ('sway', 'flag'):
        n, f = wind[id_]
        check((layers[id_]['frames'], layers[id_]['fps']) == (3 * n, f), f'{id_}: {3 * n} pictures (3 groups of {n}) at {f} fps, it has {(layers[id_]["frames"], layers[id_]["fps"])}')
        check(layers[id_]['bind'] == {'frame': {'source': 'w.wind', 'group': n, 'stops': [{'at': 0, 'frame': 0}, {'at': 19.5, 'frame': 1}, {'at': 39, 'frame': 2}]}}, f'{id_} groups')
    wipe = layers['stale-wipe']
    check(wipe['type'] == 'animation' and wipe['frames'] == 6 and wipe['fps'] == 1 and wipe['source'] == 'animations/stale-wipe', 'stale wipe: 6 pictures at 1 fps (the slow sweep)')
    check((wipe['x'], wipe['y'], wipe['width'], wipe['height']) == (0, TOP, 240, 240 - TOP), 'stale wipe covers the strip')
    check(wipe['show'] == [rule('w.age', [[30, None]], missing=True)], f'stale wipe show {wipe["show"]}')
    check('bind' not in wipe, 'stale wipe has no binding')


def test_data(folder, theme, layers):
    data = {d['id']: d for d in theme['data']}
    check(set(data) == {'w', 'd'}, f'data sources {sorted(data)}')
    w = {f['id']: f for f in data['w']['fields']}
    check(set(w) == {'temp', 'code', 'day', 'wind', 'rain', 'sun', 'mid'}, f'w fields {sorted(w)}')
    check(w['temp'].get('decimals') == 0 and w['wind'].get('decimals') == 0, 'temp and wind print whole numbers')
    check(w['rain'].get('decimals') == 1, 'rain has one decimal (6.8 mm)')
    # The weather is fetched every 10 minutes (600 s), the day's high and low every hour. The stale-data wipe (tested in test_sources)
    # shows from 30 minutes without a working fetch: three missed fetches of the weather.
    check(data['w']['interval'] == 600, f'the weather source is fetched every 600 s (found {data["w"]["interval"]})')
    check(data['d']['interval'] == 3600, f'the daily source is fetched every 3600 s (found {data["d"]["interval"]})')
    d = {f['id']: f for f in data['d']['fields']}
    check(set(d) == {'hi', 'lo'} and all(f.get('decimals') == 0 for f in d.values()), 'd fields hi, lo, whole numbers')
    check(d['hi']['path'].endswith('.0') and d['lo']['path'].endswith('.0'), 'hi and lo read the first day of the list (lookup index 0)')
    for src in data.values():
        url = src['url']
        check(url.startswith('http://api.open-meteo.com/'), f'data URLs are plain http to api.open-meteo.com: {url}')
        check(len(url.encode()) <= 200, f'data URL is {len(url.encode())} bytes, the limit is 200')
        # A URL with {lat} and {lon} (the place comes from the TV) needs "location": true and must fit with the worst place filled in;
        # a URL with a place written in has no "location" key. The firmware fills in 2 decimals, so the worst place is -90.00 and
        # -180.00 (6 and 7 bytes); the check also holds with 4 decimals (-89.9999 and -179.9999), which is stricter than the firmware.
        takes_place = '{lat}' in url or '{lon}' in url
        check(takes_place == bool(src.get('location')), f'{src["id"]}: "location": true and {{lat}}/{{lon}} go together (location={src.get("location")!r}, url={url})')
        if takes_place:
            for lat, lon in (('-90.00', '-180.00'), ('-89.9999', '-179.9999')):
                filled = url.replace('{lat}', lat).replace('{lon}', lon)
                check(len(filled.encode()) <= 200 and '{' not in filled, f'{src["id"]}: the URL with the place {lat}, {lon} is {len(filled.encode())} bytes, the limit is 200')
    # every value a layer reads is declared
    declared = {f'{s["id"]}.{f["id"]}' for s in theme['data'] for f in s['fields']}
    builtin = {'time.second', 'time.moon', 'w.age', 'd.age'}
    for layer in theme['layers']:
        names = [r['source'] for r in layer.get('show', [])] + [b['source'] for b in layer.get('bind', {}).values()]
        names += re.findall(r'\{([a-z]+\.[a-z]+)\}', layer.get('value', ''))
        for n in names:
            check(n in declared or n in builtin, f'{layer["id"]} reads {n}, which no data field declares')


def test_generator_names_one_host():
    """The generator names one host, the public weather API, and no coordinates inside a URL (the place is in theme_json.py
    as DEFAULT_LATITUDE and DEFAULT_LONGITUDE, and nowhere else)."""
    generator = here.parent / 'generator'
    text = ''.join(path.read_text(encoding='utf-8') for path in sorted(generator.glob('*.py')))
    urls = re.findall(r'https?://[^\s\'"]+', text)
    check(urls, 'the generator has a URL')
    for url in urls:
        check(url.startswith('http://api.open-meteo.com/'), f'a URL in the generator that is not the public weather API: {url}')
        check(not re.findall(r'(?:latitude|longitude)=-?[0-9]', url), f'a coordinate written inside a URL of the generator: {url}')


def test_sources(folder, theme, layers):
    for layer in theme['layers']:
        src = layer.get('source')
        if layer['type'] == 'image':
            p = folder / src
            check(p.exists(), f'{layer["id"]}: {src} missing')
            im = Image.open(p)
            if layer['id'] != 'strip':
                check(im.size[0] <= 240 and im.size[1] <= 240, f'{layer["id"]}: picture {im.size}')
        elif layer['type'] == 'animation':
            pics = sorted((folder / src).glob('*.png'))
            check(len(pics) == layer['frames'], f'{layer["id"]}: {len(pics)} pictures in {src}, the layer says {layer["frames"]}')
            check([p.name for p in pics] == [f'{i:03d}.png' for i in range(len(pics))], f'{src}: picture names are not 000.png, 001.png ...')
            for p in pics:
                size = Image.open(p).size
                check(size == (layer['width'], layer['height']), f'{layer["id"]}: {p.name} is {size}, the layer is {layer["width"]} x {layer["height"]}')
        if layer['type'] in ('image', 'animation'):
            check(layer['x'] >= 0 and layer['x'] + layer.get('width', 0) <= 240 and layer['y'] >= 0, f'{layer["id"]} sits partly off the screen')


MAX_ENTRIES = 256       # tools/theme_pack.py and the firmware's ThemePackage.h (MaxEntries): theme.json + every picture once


def package_entries(theme):
    """The entries the packer puts in the package: theme.json and each picture file once (the same folder used by two
    layers counts once). Mirrors tools/theme_pack.py build(): image layers add their source, animation layers add
    source/000.png ... source/<frames-1>.png; text and shape layers add nothing; fonts are not entries."""
    entries = {'theme.json'}
    for layer in theme['layers']:
        if layer['type'] == 'image':
            entries.add(layer['source'])
        elif layer['type'] == 'animation':
            entries.update(f'{layer["source"]}/{i:03d}.png' for i in range(layer['frames']))
    return entries


def test_entries(folder, theme, layers):
    n = len(package_entries(theme))
    print(f'  {folder.name}: {n} package entries of {MAX_ENTRIES}, margin {MAX_ENTRIES - n}')
    check(n <= MAX_ENTRIES, f'{n} package entries, the packer and the firmware allow {MAX_ENTRIES} (over by {n - MAX_ENTRIES})')


def test_licences(folder, theme, layers):
    check((folder / 'fonts' / 'OFL-arvo.txt').exists(), 'the font licence OFL-arvo.txt must ship in fonts/')
    check((folder / 'fonts' / 'Arvo-Bold.ttf').exists(), 'Arvo-Bold.ttf missing')


TESTS = [test_limits, test_order_and_ids, test_display, test_texts, test_sky_pictures, test_data, test_sources, test_entries, test_licences]


def main():
    test_generator_names_one_host()
    for folder in folders:
        theme, layers = load(folder)
        for t in TESTS:
            t(folder, theme, layers)
        print(f'{folder.name}: {len(TESTS)} groups ok, {len(theme["layers"])} layers')
    print('sky theme tests passed')


if __name__ == '__main__':
    main()
