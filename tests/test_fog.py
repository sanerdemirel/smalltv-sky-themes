#!/usr/bin/env python3
"""Fog (codes 45-48) over the sky the weather model says is above it. Manifest level, no engine, no pictures.

Usage: python3 tests/test_fog.py [theme.json]   (default: a manifest made by the generator for the hills theme, in memory)
The weather source `w` has the value `mid` = current.cloud_cover_mid (percent). Fog with LOW middle cloud (mid < 50) is drawn
over the normal sky (blue by w.sun in the day, the night sky with moon and stars at night; the sun shows through the fog):
no grey sky, no big cloud. Fog with HIGH middle cloud (mid >= 50) or no mid value is drawn with the grey sky, the big cloud
and the fog bands, as for overcast.
  F1 which layers are drawn for code 45 and 48, mid low / high / missing, day and night
  F2 the draw order: the grey fog sky is over sun, moon and stars and under the clouds; the blue sky is never covered
  F3 the data: the field `mid`, the URL stays <= 200 bytes (for a long URL of 173 B the cloud value makes it 189 B)
  F4 the layer count (34 without the peek layer) and the show-rule count (<= 48)
  F5 the rule that picks the fog codes is ONE list of codes; the shower codes are more ranges in the same list
  F6 the peek layer (layout.SHOWERS_SUN_PEEK, on by default: the 35th layer), sky-grey-showers; only showers under high
     middle cloud draw differently, and make_assets.make(peek=False) leaves it out
Prints 'sky fog tests passed'; the first failure stops with a message.
"""
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(here.parent / 'generator'))

import layout  # noqa: E402
import make_assets  # noqa: E402
import strip_art  # noqa: E402
import theme_json  # noqa: E402
import wind_art  # noqa: E402

INF = float('inf')
FOG = (45, 46, 47, 48)           # [45, 48] is what the fog bands show for; 45 and 48 are the real codes
LOW_MID, HIGH_MID = (0, 20, 49), (50, 75, 100)


def check(ok, message):
    if not ok:
        raise AssertionError(message)


SHOWERS = (80, 81, 82, 85, 86)


def manifest(showers=False):
    if len(sys.argv) > 1:
        return json.load(open(sys.argv[1]))
    return theme_json.manifest('hills', strip_art.strip_y('hills'), wind_art.boxes('hills'), showers=showers)


def drawn(theme, values):
    """The ids of the layers that are drawn for these values, in draw order. Mirrors the engine's show rules: every rule
    must match (AND); a rule's ranges are OR; a value that is missing (None) matches only a rule with missing true."""
    out = []
    for layer in theme['layers']:
        ok = True
        for rule in layer.get('show', []):
            v = values.get(rule['source'])
            if v is None:
                ok = ok and rule.get('missing', False)
            else:
                ok = ok and any((INF * -1 if lo is None else lo) <= v <= (INF if hi is None else hi) for lo, hi in rule['in'])
        if ok:
            out.append(layer['id'])
    return out


def vals(code, day=1, mid=None, sun=100, wind=0, age=0):
    return {'w.code': code, 'w.day': day, 'w.mid': mid, 'w.sun': sun, 'w.wind': wind, 'w.age': age, 'w.temp': 10}


def test_low_mid(theme):
    for code in FOG:
        for mid in LOW_MID:
            day = drawn(theme, vals(code, 1, mid))
            check('sky' in day, f'code {code} mid {mid} day: the normal sky is drawn')
            for gone in ('sky-grey', 'sky-grey-fog', 'cloud-big', 'cloud-big-fog'):
                check(gone not in day, f'code {code} mid {mid} day: {gone} must not be drawn (clear sky above the fog): {day}')
            check('sun' in day, f'code {code} mid {mid} day: the sun shows through the fog: {day}')
            check('fog-a' in day and 'fog-b' in day, f'code {code} mid {mid} day: fog bands: {day}')
            check('moon' not in day and 'stars' not in day, f'code {code} mid {mid} day: no moon or stars by day: {day}')
            night = drawn(theme, vals(code, 0, mid, sun=0))
            check('sky' in night and 'fog-a' in night, f'code {code} mid {mid} night: sky and fog bands: {night}')
            for gone in ('sky-grey', 'sky-grey-fog', 'cloud-big', 'cloud-big-fog', 'sun'):
                check(gone not in night, f'code {code} mid {mid} night: {gone} must not be drawn: {night}')
            check('moon' in night and 'stars' in night, f'code {code} mid {mid} night: moon and stars show through the fog: {night}')


def test_high_and_missing_mid(theme):
    for code in FOG:
        for mid in HIGH_MID + (None,):
            for day_flag in (1, 0):
                got = drawn(theme, vals(code, day_flag, mid, sun=100 if day_flag else 0))
                what = f'code {code} mid {mid} day {day_flag}'
                check('sky' in got and 'sky-grey-fog' in got and 'cloud-big-fog' in got, f'{what}: grey sky, big cloud: {got}')
                check('sky-grey' not in got and 'cloud-big' not in got, f'{what}: the layers for other weather are replaced by the fog ones: {got}')
                check('fog-a' in got and 'fog-b' in got, f'{what}: fog bands: {got}')
                # sun, moon and stars may be drawn (their rule is widened) but only UNDER the grey fog sky
                for under in ('stars', 'moon', 'sun'):
                    if under in got:
                        check(got.index(under) < got.index('sky-grey-fog'), f'{what}: {under} must be under sky-grey-fog: {got}')
    # a missing day value: the sun is shown
    check('sun' in drawn(theme, vals(45, None, 0)), 'code 45, mid 0, day missing: the sun is shown')
    # the threshold: 49 is low, 50 is high (a choice: half the sky covered by the middle layer)
    check('sky-grey-fog' not in drawn(theme, vals(45, 1, 49)) and 'sky-grey-fog' in drawn(theme, vals(45, 1, 50)), 'threshold: 49 low, 50 high')
    check(layout.FOG_MID_HIGH == 50, 'layout.FOG_MID_HIGH is 50')


def test_order(theme):
    ids = [l['id'] for l in theme['layers']]
    i = ids.index
    check(i('sky') < i('sky-grey') < i('stars') < i('moon') < i('sun') < i('sky-grey-fog'), 'order: sky, sky-grey, stars, moon, sun, sky-grey-fog')
    check(i('sky-grey-fog') < i('cloud-small') < i('cloud-big') < i('cloud-big-fog') < i('rain-a'), 'the grey fog sky is under all clouds; cloud-big-fog follows cloud-big')
    a, b = ({k: v for k, v in l.items() if k not in ('id', 'show')} for l in (next(l for l in theme['layers'] if l['id'] == n) for n in ('sky-grey', 'sky-grey-fog')))
    check(a == b, 'sky-grey-fog looks like sky-grey (same box and fill ramp)')
    a, b = ({k: v for k, v in l.items() if k not in ('id', 'show')} for l in (next(l for l in theme['layers'] if l['id'] == n) for n in ('cloud-big', 'cloud-big-fog')))
    check(a == b, 'cloud-big-fog looks like cloud-big (same box, pictures and groups)')


def test_data(theme):
    w = next(d for d in theme['data'] if d['id'] == 'w')
    mid = [f for f in w['fields'] if f['id'] == 'mid']
    check(mid == [{'id': 'mid', 'path': 'current.cloud_cover_mid'}], f'w.mid: {mid}')
    check(w['url'].count('cloud_cover_mid') == 1, 'the URL asks for cloud_cover_mid once')
    check(len(w['url'].encode()) <= 200, f'URL {len(w["url"].encode())} B, limit 200')
    # a long URL: a made-up one of 173 B gets +16 B
    base = 'http://api.test/v1/forecast?latitude=0&longitude=0&current=temperature_2m,weather_code,is_day,wind_speed_10m,precipitation,shortwave_radiation&timezone=auto'
    base = base.replace('api.test', 'api.test' + 'x' * (173 - len(base)))
    check(len(base) == 173, f'test URL is {len(base)} B')
    new = theme_json.with_mid(base)
    check(len(new) == 189 and new.count(',cloud_cover_mid') == 1, f'with_mid: {len(new)} B')
    check(theme_json.with_mid(new) == new, 'with_mid is idempotent (a URL that has it keeps one)')
    check(new.replace(',cloud_cover_mid', '') == base, 'with_mid changes nothing else')
    check(theme_json.with_mid('http://x/f?latitude=0&current=temperature_2m&timezone=auto') == 'http://x/f?latitude=0&current=temperature_2m,cloud_cover_mid&timezone=auto', 'inserted at the end of the current= list')
    check(theme_json.with_mid('http://x/f?current=a') == 'http://x/f?current=a,cloud_cover_mid', 'current= last in the URL')


def test_counts(theme):
    n = len(theme['layers'])
    check(n == 34, f'{n} layers, expected 34 (sky-grey-fog and cloud-big-fog included; the firmware allows 40)')
    rules = sum(len(l.get('show', [])) for l in theme['layers'])
    check(rules <= 48, f'{rules} show rules, at most 48 are allowed')
    print(f'  {n} layers, {rules} show rules')


def test_defaults():
    """The package built without a switch has the showers rule ON and top light ON."""
    default = theme_json.manifest('hills', strip_art.strip_y('hills'), wind_art.boxes('hills'))
    check(default['layers'] == manifest(True)['layers'], 'the default build has the showers rule ON (layout.SHOWERS_BY_MID)')
    check(default['layers'] != manifest(False)['layers'], 'the showers rule changes the layers')
    check(layout.SHOWERS_BY_MID is True and layout.TOP_LIGHT is True, 'layout.SHOWERS_BY_MID is True, TOP_LIGHT is True')


def test_showers_switch():
    """layout.SHOWERS_BY_MID (a switch, on by default): with it on, showers with LOW middle cloud get the blue sky. The change is
    the one list of codes in layout; no layer is added. The big cloud of the showers is drawn in every case."""
    # without the peek layer (it is on by default and adds its own layer): this test is about the showers rule alone
    args = ('hills', strip_art.strip_y('hills'), wind_art.boxes('hills'))
    on, off = theme_json.manifest(*args, showers=True, peek=False), theme_json.manifest(*args, showers=False, peek=False)
    check(len(on['layers']) == len(off['layers']) == 34, 'the showers switch adds no layer')
    check(sum(len(l.get('show', [])) for l in on['layers']) == sum(len(l.get('show', [])) for l in off['layers']), 'the showers switch adds no rule')
    for code in SHOWERS:
        # switch off: showers have the grey sky (the sun over it by day) whatever w.mid is
        for mid in (0, 100, None):
            a = drawn(off, vals(code, 1, mid))
            check('sky-grey' in a and 'sky-grey-fog' not in a and 'cloud-big' in a and 'sun' in a, f'off: code {code} mid {mid}: {a}')
        for mid in LOW_MID:
            day = drawn(on, vals(code, 1, mid))
            check('sky' in day and 'sky-grey' not in day and 'sky-grey-fog' not in day, f'on: code {code} mid {mid} day: blue sky, no grey: {day}')
            check('cloud-big' in day and 'cloud-big-fog' not in day and 'sun' in day, f'on: code {code} mid {mid} day: the showers clouds and the sun: {day}')
            check(any(i.startswith('showers-a') or i.startswith('snow-showers-a') for i in day), f'on: code {code} mid {mid} day: the showers fall: {day}')
            night = drawn(on, vals(code, 0, mid, sun=0))
            check('moon' in night and 'stars' in night and 'sky-grey' not in night and 'sky-grey-fog' not in night, f'on: code {code} mid {mid} night: moon, stars, night sky: {night}')
        for mid in HIGH_MID + (None,):
            got = drawn(on, vals(code, 1, mid))
            check('sky-grey-fog' in got and 'sky-grey' not in got and 'cloud-big' in got and 'cloud-big-fog' not in got, f'on: code {code} mid {mid}: grey sky, the showers clouds: {got}')
    # the shower code that is NOT a showers code keeps its rule: rain 61 is grey either way
    check('sky-grey' in drawn(on, vals(61, 1, 0)), 'on: rain stays grey')


def peek_manifests():
    args = ('hills', strip_art.strip_y('hills'), wind_art.boxes('hills'))
    return (theme_json.manifest(*args, showers=True, peek=False), theme_json.manifest(*args, showers=True, peek=True),
            theme_json.manifest(*args, showers=False, peek=True), theme_json.manifest(*args, showers=False, peek=False))


def test_showers_peek():
    """layout.SHOWERS_SUN_PEEK (a switch, on by default, 35 layers): ONE more layer, sky-grey-showers. It is the
    grey sky of showers under HIGH middle cloud, drawn under the moon and the sun (they peek over it),
    so sky-grey-fog is left with the fog codes. Nothing else changes."""
    check(layout.SHOWERS_SUN_PEEK is True, 'layout.SHOWERS_SUN_PEEK is on by default')
    default = theme_json.manifest('hills', strip_art.strip_y('hills'), wind_art.boxes('hills'))
    plain, peek, peek_no_showers, plain_no_showers = peek_manifests()
    check(default['layers'] == peek['layers'] != plain['layers'], 'the default build is the peek one (35 layers)')
    check(len(default['layers']) == 35, f'the default build has {len(default["layers"])} layers, expected 35')
    check(len(plain['layers']) == 34 and len(peek['layers']) == 35, f'layers: plain {len(plain["layers"])}, peek {len(peek["layers"])}')
    check(peek_no_showers['layers'] == plain_no_showers['layers'], 'peek without the showers rule adds nothing (the sun already peeks over the grey sky of sky-grey)')
    rules = lambda t: sum(len(l.get('show', [])) for l in t['layers'])
    check(rules(peek) == rules(plain) + 2 and rules(peek) <= 48, f'show rules: plain {rules(plain)}, peek {rules(peek)}: the new layer has 2')
    P, K = {l['id']: l for l in plain['layers']}, {l['id']: l for l in peek['layers']}
    check(set(K) - set(P) == {'sky-grey-showers'} and set(P) <= set(K), f'new layers: {sorted(set(K) - set(P))}')
    for i in P:
        if i != 'sky-grey-fog':
            check(P[i] == K[i], f'{i} must not change')
    check({k: v for k, v in P['sky-grey-fog'].items() if k != 'show'} == {k: v for k, v in K['sky-grey-fog'].items() if k != 'show'}, 'sky-grey-fog changes its show rule only')
    code_rule = lambda l: [r for r in l['show'] if r['source'] == 'w.code'][0]['in']
    check(code_rule(K['sky-grey-fog']) == [[45, 48]], 'with peek sky-grey-fog is for the fog codes only')
    check(code_rule(K['sky-grey-showers']) == [[80, 82], [85, 86]], 'sky-grey-showers is for the shower codes')
    mid_rule = lambda l: [r for r in l['show'] if r['source'] == 'w.mid']
    check(mid_rule(K['sky-grey-showers']) == mid_rule(K['sky-grey-fog']) == [{'source': 'w.mid', 'in': [[50, None]], 'missing': True}], 'both grey skies need high or missing middle cloud')
    check(len(K['sky-grey-showers']['show']) == 2, 'sky-grey-showers has two rules (code, middle cloud)')
    check({k: v for k, v in K['sky-grey-showers'].items() if k not in ('id', 'show')} == {k: v for k, v in K['sky-grey'].items() if k not in ('id', 'show')},
          'sky-grey-showers looks like sky-grey (same box and fill ramp)')
    ids = [l['id'] for l in peek['layers']]
    i = ids.index
    check(i('sky') < i('sky-grey') < i('stars') < i('sky-grey-showers') < i('moon') < i('sun') < i('sky-grey-fog'),
          'order: sky, sky-grey, stars, sky-grey-showers, moon, sun, sky-grey-fog (over the stars, under the moon and the sun)')
    for code in SHOWERS:
        for mid in HIGH_MID + (None,):
            day = drawn(peek, vals(code, 1, mid))
            check('sky-grey-showers' in day and 'sun' in day and 'sky-grey-fog' not in day and 'sky-grey' not in day, f'peek: code {code} mid {mid} day: {day}')
            check(day.index('sky-grey-showers') < day.index('sun'), f'peek: code {code} mid {mid} day: the sun is over the grey sky: {day}')
            night = drawn(peek, vals(code, 0, mid, sun=0))
            check('sky-grey-showers' in night and 'moon' in night and night.index('stars') < night.index('sky-grey-showers') < night.index('moon'),
                  f'peek: code {code} mid {mid} night: the grey sky covers the stars, the moon is over it: {night}')
        for mid in LOW_MID:
            check('sky-grey-showers' not in drawn(peek, vals(code, 1, mid)) and 'sky-grey-showers' not in drawn(peek, vals(code, 0, mid, sun=0)), f'peek: code {code} mid {mid}: blue sky, no grey')
    # everything but the showers with high or no middle cloud is drawn exactly as in the plain build
    count = 0
    for code in [None] + list(range(0, 100)):
        for day_flag in (None, 0, 1):
            for mid in (None, 0, 49, 50, 100):
                for sun in (None, 0, 30, 300):
                    v = vals(code, day_flag, mid, sun)
                    if code in SHOWERS and (mid is None or mid >= 50):
                        continue
                    check(drawn(plain, v) == drawn(peek, v), f'code {code} day {day_flag} mid {mid} sun {sun}: plain {drawn(plain, v)}, peek {drawn(peek, v)}')
                    count += 1
    print(f'  {count} cases: only showers with high middle cloud differ')


def test_peek_written_folder():
    """make_assets.make() writes the 35-layer folder by default (and with peek=True); with peek=False or with showers=False it
    adds nothing (34; the art is drawn each time, so this runs five builds)."""
    import tempfile
    for switches, want in (({}, 35), ({'peek': True}, 35), ({'peek': False}, 34), ({'showers': False}, 34),
                           ({'peek': True, 'showers': False}, 34)):
        with tempfile.TemporaryDirectory() as scratch:
            out = Path(scratch) / 'hills'
            make_assets.make('hills', out, **switches)
            got = json.load(open(out / 'theme.json'))['layers']
            check(len(got) == want, f'make_assets.make({switches}): {len(got)} layers, expected {want}')
            check(('sky-grey-showers' in [l['id'] for l in got]) == (want == 35), f'make_assets.make({switches}): sky-grey-showers')


def test_one_list_of_codes(theme):
    """The fog codes appear as ONE list in each of the four rules; the others are its complement."""
    L = {l['id']: l for l in theme['layers']}
    fog_rule = lambda i: [r for r in L[i]['show'] if r['source'] == 'w.code'][0]['in']
    check(fog_rule('sky-grey-fog') == [[45, 48]] and fog_rule('cloud-big-fog') == [[45, 48]], 'the fog layers show for [[45, 48]]')
    check(fog_rule('sky-grey') == [[3, 44], [49, None]] == fog_rule('cloud-big'), 'sky-grey and cloud-big show for 3 up WITHOUT the fog codes')
    shower_layers = theme_json.layers(strip_art.strip_y('hills'), wind_art.boxes('hills'), showers=True, peek=False)
    S = {l['id']: l for l in shower_layers}
    rng = lambda i: [r for r in S[i]['show'] if r['source'] == 'w.code'][0]['in']
    check(rng('sky-grey-fog') == [[45, 48], [80, 82], [85, 86]], 'showers on: one more range in sky-grey-fog')
    check(rng('sky-grey') == [[3, 44], [49, 79], [83, 84], [87, None]], 'showers on: the complement in sky-grey')
    check(rng('cloud-big') == [[3, 44], [49, None]] and rng('cloud-big-fog') == [[45, 48]], 'showers on: the big cloud keeps following the fog codes only')
    check(layout.FOG_CODES == [[45, 48]], 'layout.FOG_CODES')
    check(layout.not_in(layout.FOG_CODES, 3) == [[3, 44], [49, None]], 'layout.not_in builds the complement')
    check(layout.not_in([[3, 10]], 3) == [[11, None]], 'not_in: a range that starts at `first` leaves no empty gap before it')
    check(layout.not_in([[45, 48], [49, 50]], 3) == [[3, 44], [51, None]], 'not_in: touching ranges leave no gap between them')
    check(layout.not_in([[45, 48], [80, 82], [85, 86]], 3) == [[3, 44], [49, 79], [83, 84], [87, None]], 'the complement with the shower codes added')
    for i in ('sun', 'moon', 'stars'):
        ranges = [r for r in L[i]['show'] if r['source'] == 'w.code'][0]['in']
        check([45, 48] in ranges, f'{i}: the code rule includes the fog codes')


def main():
    theme = manifest()
    for t in (test_low_mid, test_high_and_missing_mid, test_order, test_data, test_counts, test_one_list_of_codes):
        t(theme)
        print(t.__name__, 'ok')
    test_defaults()
    print('test_defaults ok')
    test_showers_switch()
    print('test_showers_switch ok')
    test_showers_peek()
    print('test_showers_peek ok')
    test_peek_written_folder()
    print('test_peek_written_folder ok')
    print('sky fog tests passed')


if __name__ == '__main__':
    main()
