#!/usr/bin/env python3
"""The top-light switch (layout.TOP_LIGHT, on by default): w.sun reads current.terrestrial_radiation (light at the top of the
atmosphere) instead of current.shortwave_radiation (light at the ground, which fog and cloud lower). Manifest level, no engine.

Usage: python3 tests/test_toplight.py
The numbers are a CHOICE: the light at the top that belongs, roughly, to a ground value under a CLEAR sky (CLEAR_SKY below, W/m2).
Fog and cloud lower the ground value only, so foggy hours say nothing about the steps.
The sky colour is a STEP function of w.sun (the engine's colour stops do not blend: the colour of the last stop at or below the
value), the sun's height is a straight line.
  L1 switch off (top_light=False): the manifest is the ground-light one, with the ground-light stops
  L1b the default is top light; a folder written by make_assets.make() follows the switch
  L2 switch on: the field `sun` reads terrestrial_radiation; sky stops, sun-height input and the grey ramp are the top-light ones
  L3 the URL stays <= 200 bytes (a made-up URL of 173 B becomes 191 B); the ground name is replaced, nothing else changes
  L4 a CLEAR day looks the same in both builds: every ground value from 1 to 400 W, with its top value on the CLEAR_SKY line, gives
     the same sky colour, and the sun's place is within 5 px
  L4b fog over a clear sky: top light shows the light blue that belongs to the sun's height, the dimmed ground light stays pink
  L5 night (0) is the same, and nothing else in the manifest changes (layers, show rules, other binds)
Prints 'sky top-light tests passed'; the first failure stops with a message.
"""
import copy
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / 'generator'))

import make_assets  # noqa: E402
import strip_art  # noqa: E402
import theme_json  # noqa: E402
import wind_art  # noqa: E402

GROUND_SKY = [(0, '#10192f'), (1, '#d9825b'), (60, '#d99aa6'), (150, '#7fb2e0'), (300, '#5a9fe6')]
TOP_SKY = [(0, '#10192f'), (1, '#d9825b'), (120, '#d99aa6'), (270, '#7fb2e0'), (465, '#5a9fe6')]
TOP_GREY = [(0, '#262626'), (47, '#6c7684')]
# Ground value -> top value under a clear sky: the steps of the two builds belong to each other, with straight lines between them.
# These are round, chosen numbers, not a measurement.
CLEAR_SKY = [(1, 10), (20, 47), (60, 120), (150, 270), (300, 465)]


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def make(top):
    return theme_json.manifest('hills', strip_art.strip_y('hills'), wind_art.boxes('hills'), top_light=top)


def by_id(theme):
    return {l['id']: l for l in theme['layers']}


def rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def colour(stops, x):
    """The engine's colour stops are steps: the value of the last stop at or below x (the first stop below the first)."""
    stops = [(s['at'], s['value']) for s in stops]
    hit = stops[0][1]
    for at, value in stops:
        if x >= at:
            hit = value
    return rgb(hit)


def top_of(g):
    """Top light for a ground value under a CLEAR sky: straight lines between the pairs (the first and last segment go on)."""
    pts = CLEAR_SKY
    for (g0, t0), (g1, t1) in zip(pts, pts[1:]):
        if g <= g1:
            return t0 + (t1 - t0) * (g - g0) / (g1 - g0)
    (g0, t0), (g1, t1) = pts[-2], pts[-1]
    return t0 + (t1 - t0) * (g - g0) / (g1 - g0)


def ramp(bind, x):
    lo, hi = bind['input']
    o0, o1 = bind['output']
    x = min(max(x, lo), hi)
    return o0 + (o1 - o0) * (x - lo) / (hi - lo)


def sun_field(theme):
    w = next(d for d in theme['data'] if d['id'] == 'w')
    return w, next(f for f in w['fields'] if f['id'] == 'sun')


def test_off_is_ground():
    theme = make(False)
    w, f = sun_field(theme)
    check(f['path'] == 'current.shortwave_radiation', f'switch off: path {f["path"]}')
    check('terrestrial_radiation' not in w['url'] and 'shortwave_radiation' in w['url'], 'switch off: the URL asks for the ground light')
    L = by_id(theme)
    check([(s['at'], s['value']) for s in L['sky']['bind']['fill']['stops']] == GROUND_SKY, 'switch off: sky stops')
    check(L['sun']['bind']['x']['input'] == [1, 60] and L['sun']['bind']['y']['input'] == [1, 60], 'switch off: sun input 1..60')
    check(len(w['url'].encode()) <= 200, 'URL <= 200')


def test_default_is_top_light():
    """Top light is the default: a build without a switch is the top-light build; layout.TOP_LIGHT is the switch."""
    import layout
    check(layout.TOP_LIGHT is True, 'layout.TOP_LIGHT is True')
    default = theme_json.manifest('hills', strip_art.strip_y('hills'), wind_art.boxes('hills'))
    check(default == make(True), 'a build without a switch equals the top-light build')
    check(default != make(False), 'and differs from the ground-light build')
    f = sun_field(default)[1]
    check(f['path'] == 'current.terrestrial_radiation', f'default field sun: {f}')


def test_written_folder():
    """make_assets.make(): no switch gives top light, top_light=True gives top light, top_light=False gives the ground-light
    version (field, URL, stops). Scratch folders in the temp directory."""
    import json
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        for name, switch, top in (('default', None, True), ('on', True, True), ('off', False, False)):
            out = Path(tmp) / name
            make_assets.make('hills', out, top_light=switch)
            theme = json.load(open(out / 'theme.json'))
            w, f = sun_field(theme)
            want = 'current.terrestrial_radiation' if top else 'current.shortwave_radiation'
            check(f['path'] == want, f'make_assets {name}: field sun {f["path"]}, expected {want}')
            check(('terrestrial_radiation' in w['url']) == top and ('shortwave_radiation' in w['url']) != top, f'make_assets {name}: URL')
            stops = [(s['at'], s['value']) for s in by_id(theme)['sky']['bind']['fill']['stops']]
            check(stops == (TOP_SKY if top else GROUND_SKY), f'make_assets {name}: sky stops {stops}')


def test_on_reads_top_light():
    theme = make(True)
    w, f = sun_field(theme)
    check(f == {'id': 'sun', 'path': 'current.terrestrial_radiation'}, f'field sun: {f}')
    L = by_id(theme)
    check([(s['at'], s['value']) for s in L['sky']['bind']['fill']['stops']] == TOP_SKY, f'sky stops {L["sky"]["bind"]}')
    for name in ('sky-grey', 'sky-grey-fog', 'sky-grey-showers'):
        got = [(s['at'], s['value']) for s in L[name]['bind']['fill']['stops']]
        check(got == TOP_GREY, f'{name} ramp {got}')
    check(L['sun']['bind']['x'] == {'source': 'w.sun', 'input': [10, 120], 'output': [20, 150]}, f'sun x {L["sun"]["bind"]["x"]}')
    check(L['sun']['bind']['y'] == {'source': 'w.sun', 'input': [10, 120], 'output': [92, 20]}, f'sun y {L["sun"]["bind"]["y"]}')


def test_url():
    base = 'http://api.test/v1/forecast?latitude=0&longitude=0&current=temperature_2m,weather_code,is_day,wind_speed_10m,precipitation,shortwave_radiation&timezone=auto'
    base = base.replace('api.test', 'api.test' + 'x' * (173 - len(base)))
    check(len(base) == 173, f'base {len(base)}')
    new = theme_json.with_top_light(theme_json.with_mid(base))
    check(len(new.encode()) == 191, f'URL {len(new.encode())} B, expected 191 (173 + 16 + 2)')
    check(new.count('terrestrial_radiation') == 1 and 'shortwave_radiation' not in new, 'ground light replaced by top light')
    check(new.replace('terrestrial_radiation', 'shortwave_radiation').replace(',cloud_cover_mid', '') == base, 'nothing else changed')
    check(theme_json.with_top_light(new) == new, 'idempotent')
    check(theme_json.with_top_light('http://x/f?current=a&b=1') == 'http://x/f?current=a&b=1', 'a URL without shortwave_radiation is left alone')
    # the manifest with the switch on and a URL that has ground light and no cloud value: both edits are applied
    theme = theme_json.manifest('hills', strip_art.strip_y('hills'), wind_art.boxes('hills'), base, top_light=True)
    url = next(d for d in theme['data'] if d['id'] == 'w')['url']
    check(url == new, 'manifest applies both')


def test_clear_day_looks_the_same():
    ground, top = by_id(make(False)), by_id(make(True))
    sky_g, sky_t = ground['sky']['bind']['fill']['stops'], top['sky']['bind']['fill']['stops']
    for g in range(1, 401):
        t = top_of(g)
        check(colour(sky_g, g) == colour(sky_t, t), f'ground {g} / top {t:.0f}: sky with ground light {colour(sky_g, g)}, with top light {colour(sky_t, t)}')
        for axis in 'xy':
            pa, pb = ramp(ground['sun']['bind'][axis], g), ramp(top['sun']['bind'][axis], t)
            check(abs(pa - pb) <= 5, f'ground {g} / top {t:.0f}: sun {axis} with ground light {pa:.0f}, with top light {pb:.0f} (limit 5 px)')
    check(colour(sky_g, 0) == colour(sky_t, 0), 'night sky equal')
    # grey: the ramp's step moves with the light (ground 20 W is about 47 W at the top)
    grey_g, grey_t = ground['sky-grey']['bind']['fill']['stops'], top['sky-grey']['bind']['fill']['stops']
    check(colour(grey_g, 0) == colour(grey_t, 0), 'grey night equal')
    check(colour(grey_g, 500) == colour(grey_t, 500), 'grey day equal')
    check(colour(grey_g, 19) == colour(grey_t, top_of(19)) and colour(grey_g, 21) == colour(grey_t, top_of(21)), 'grey steps at the same light')


def test_fog_over_a_clear_sky():
    """Made-up values: a sun that gives ground 200 under a clear sky, and fog that lets half of it through (ground 100). Top light does
    not see the fog and shows the light blue of the sky above it; ground light stays pink. Then a low sun and the night."""
    ground, top = by_id(make(False)), by_id(make(True))
    sky_g, sky_t = ground['sky']['bind']['fill']['stops'], top['sky']['bind']['fill']['stops']
    check(colour(sky_g, 200) == rgb('#7fb2e0'), f'ground 200 is the light blue, it is {colour(sky_g, 200)}')
    check(colour(sky_g, 100) == rgb('#d99aa6'), f'ground 100 (in the fog) is pink, it is {colour(sky_g, 100)}')
    check(colour(sky_t, top_of(200)) == rgb('#7fb2e0'), f'top {top_of(200):.0f} is the light blue, it is {colour(sky_t, top_of(200))}')
    check(colour(sky_t, 130) == rgb('#d99aa6'), 'top 130 is pink: the sun is low')
    check(colour(sky_t, 5) == colour(sky_t, 40) == rgb('#d9825b'), 'top 5 and 40 (the sun is just up) are dawn orange')
    check(colour(sky_t, 0) == rgb('#10192f'), 'top 0 (night) is the night sky')


def test_nothing_else_changes():
    a, b = copy.deepcopy(make(False)), copy.deepcopy(make(True))
    ids = lambda t: [l['id'] for l in t['layers']]
    check(ids(a) == ids(b), 'same layers in the same order')
    changed = set()
    for la, lb in zip(a['layers'], b['layers']):
        if la != lb:
            changed.add(la['id'])
    # (the default build has the peek layer, sky-grey-showers: a third grey sky that follows the light, as sky-grey-fog does)
    check(changed == {'sky', 'sky-grey', 'sky-grey-fog', 'sky-grey-showers', 'sun'}, f'layers that differ: {sorted(changed)}')
    for la, lb in zip(a['layers'], b['layers']):
        if la['id'] in changed:
            check(la.get('show') == lb.get('show'), f'{la["id"]}: the show rules stay')
    check(a['data'][1] == b['data'][1], 'the daily source is untouched')


def main():
    for t in (test_off_is_ground, test_default_is_top_light, test_written_folder, test_on_reads_top_light, test_url, test_clear_day_looks_the_same, test_fog_over_a_clear_sky, test_nothing_else_changes):
        t()
        print(t.__name__, 'ok')
    print('sky top-light tests passed')


if __name__ == '__main__':
    main()
