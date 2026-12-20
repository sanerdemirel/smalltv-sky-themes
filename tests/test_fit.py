#!/usr/bin/env python3
"""Does the text of the sky themes fit? Compiles the package fonts from fonts/*.json with the packer of smalltv-mod
(tools/theme_font.py; SMALLTV_MOD names the checkout) and places every text the way the firmware does.

Usage: python3 tests/test_fit.py [folder ...]   (default: sky-hills and sky-city in the top folder)
SMALLTV_MOD: the checkout of smalltv-mod (default: a folder smalltv-mod next to this repository).

F1 every character a text layer can print has a glyph in its font (also "--" for missing data)
F2 the baselines are where the design puts them (date lines 166 and 189, temperature 185, hi/lo 209, time and rain 231)
F3 nothing is cut off at the screen's edges
F4 the two columns keep apart: the date lines and the temperature (they share rows), the time and the
   hi/lo and rain lines; and the rows between the lines are clear (2 between the date lines, 7 between the
   date and the time, 6 between the temperature and the hi/lo line), all inside the strip and above the
   glass edge (ink y 150..231). The time keeps 6 columns to the hi/lo line and to rain below 100 mm; rain from 100.0 mm up
   keeps exactly 4 (the left column stays at x 10): the test pins that number on purpose
F5 the two fonts: Arvo Bold, one big size for the time and the temperature, one small size for the four
   small lines, the glyph sets of the design, no grain
Prints 'sky fit tests passed' at the end.
"""
import datetime
import itertools
import json
import sys
from pathlib import Path

import stf_tools

here = Path(__file__).resolve().parent
folders = [Path(a) for a in sys.argv[1:]] or [here.parent / 'sky-hills', here.parent / 'sky-city']
tf = stf_tools.engine_tool('theme_font')

DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
TOKENS = {
    'HH': ['%02d' % h for h in range(24)] + ['--'], 'MM': ['%02d' % m for m in range(60)] + ['--'],
    'WD': DAYS + ['--'], 'MON': MONTHS + ['--'], 'DD': ['%02d' % d for d in range(1, 32)] + ['--'],
    'WW': ['%02d' % w for w in range(1, 54)] + ['--'],
    'YY': ['%02d' % y for y in range(100)] + ['--'],
    'w.temp': [str(t) for t in range(-99, 200)] + ['--'],
    # decimals 1 prints one digit after the point: "100.0" is the widest text the rain line can really print. Up to 999.9 must
    # stay on the screen (F3); RAIN_MAX_TENTHS below is how far the clear columns to the time are required.
    'w.rain': [str(r) for r in range(0, 101)] + ['--'] + ['%d.%d' % (r, t) for r in range(0, 1000) for t in range(10)],
    'd.hi': [str(t) for t in range(-60, 61)] + ['--'], 'd.lo': [str(t) for t in range(-60, 61)] + ['--'],
}
# Weather that really happens (the fit has a margin there); beyond it (-60 .. 60 C, 100 mm) the text must still print
# and stay on the screen (F3), but it may touch the date.
TEMP_NORMAL = [str(t) for t in range(-40, 51)]
# The glass-edge fix: the two big fonts are 45 px and the gap between the date and the time is 7 rows (see layout.py).
BIG_SIZE = 45
EXPECTED_FONTS = {
    'sky-big': ('Arvo-Bold.ttf', BIG_SIZE, '-0123456789:'),
    'sky-small': ('Arvo-Bold.ttf', 20, ' -0123456789ADFJMNOSTWabcdeghilnoprtuvy./m'),
}
BASELINE = {'date-day': 166, 'date-week': 189, 'time': 231, 'temp': 185, 'hilo': 209, 'rain-mm': 231}
MARGIN = 4              # clear columns at the screen's edges
GAP_DATE_TEMP = 6       # columns between the date lines and the temperature, for temperatures from -40 to 50
GAP_TIME_SMALL = 6      # columns between the time and the hi/lo line, and the rain line below 100 mm, over every value they can print
# The rain line with THREE digits before the point (100.0mm up to 199.9mm, the top of the range the layout is made for)
# is wider, and with the left column at x 10 it has only 4 clear columns to the time (the column stays at x 10 and the 4
# columns are accepted; moving the column to x 8 would give 6). This is a pinned fact, not a wish: the test demands exactly
# GAP_RAIN_OVER_100, so a layout change that moves it (better or worse) must be looked at and this number changed on purpose.
# It must still be at least MARGIN columns, so the text never touches the time.
GAP_RAIN_OVER_100 = 4
RAIN_OVER_100_TENTHS = 1000     # 100.0 mm
# The rain line is checked up to this many tenths of a millimetre: 199.9 mm. Beyond it (200.0 up to 999.9; the value is the
# rain of 15 minutes) the text only has to stay on the screen (F3): at 200.0mm it is 4 px wider than at 199.9mm.
RAIN_MAX_TENTHS = 1999
ROWS_DATE_LINES = 2     # clear rows between date line 1 (with its descenders) and line 2
# clear rows between the date (line 2) and the time: the left column has only rows 150..231 = 82 rows, and
# 21 + 2 + 17 + gap + 35 rows of big digits (45 px) leave 7.
ROWS_DATE_TIME = 7
ROWS_TEMP_HILO = 6      # clear rows between the temperature and the hi/lo line
ROWS_HILO_RAIN = 2      # clear rows between the hi/lo line and the rain line
# everything is inside the strip (it starts at y 148) with 2 clear rows at its top. The bottom is the glass edge: from a
# photo of the real screen the glass ends at screen y ~232.8 (row r spans [r, r+1)), level across the width,
# uncertainty ~1 row; rows 233..239 are hidden. So all ink must end by row 231.
INK_TOP, INK_BOTTOM = 150, 231
_fonts = {}


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def font(folder, name):
    key = (folder, name)
    if key not in _fonts:
        s = json.load(open(folder / 'fonts' / f'{name}.json'))
        data = (folder / 'fonts' / s['file']).read_bytes()
        _fonts[key] = stf_tools.Font(tf.compile_font(data, s['size'], s['glyphs'], s.get('fallback'), None))
    return _fonts[key]


def expansions(value):
    parts, rest = [], value
    while '{' in rest:
        before, _, rest = rest.partition('{')
        token, _, rest = rest.partition('}')
        check(token in TOKENS, f'unknown token {{{token}}} in "{value}"')
        parts += [[before], TOKENS[token]]
    parts.append([rest])
    return (''.join(p) for p in itertools.product(*parts))


def widest(f, layer, values=None):
    """(text, advance) with the largest advance among what the layer can print (exact: widths just add up)."""
    best = ('', -1)
    # the parts of a value are independent, so take each token's widest value, not the product
    out, rest = '', layer['value']
    while '{' in rest:
        before, _, rest = rest.partition('{')
        token, _, rest = rest.partition('}')
        pool = values.get(token, TOKENS[token]) if values else TOKENS[token]
        out += before + max(pool, key=f.advance)
    out += rest
    return out, f.advance(out)


def test_glyphs(folder, layers):
    for lid in BASELINE:
        layer = layers[lid]
        f = font(folder, layer['font'])
        seen = set()
        for token in {t for t in TOKENS if '{' + t + '}' in layer['value']}:
            for v in TOKENS[token]:
                seen |= set(v)
        literal = ''
        rest = layer['value']
        while '{' in rest:
            before, _, rest = rest.partition('{')
            _, _, rest = rest.partition('}')
            literal += before
        seen |= set(literal + rest)
        missing = sorted(c for c in seen if not f.has(c))
        check(not missing, f'{lid} ({layer["font"]}) can print {missing!r}, which the font has no glyph for')


def test_fonts(folder):
    got = {}
    for p in sorted((folder / 'fonts').glob('*.json')):
        s = json.load(open(p))
        got[p.stem] = (s['file'], s['size'], s['glyphs'])
    check(got == EXPECTED_FONTS, f'fonts are {got}')


def ink_of(folder, layers, lid, text):
    layer = layers[lid]
    f = font(folder, layer['font'])
    x0, x1, y0, y1 = f.place(text, layer['anchor'], layer['x'], layer['y'])
    return x0, x1, y0, y1


def test_baselines(folder, layers):
    for lid, base in BASELINE.items():
        layer = layers[lid]
        f = font(folder, layer['font'])
        check(layer['y'] + f.ascent == base, f'{lid}: baseline is {layer["y"] + f.ascent}, the design says {base}')


def test_edges(folder, layers):
    for lid in BASELINE:
        layer = layers[lid]
        f = font(folder, layer['font'])
        for text in expansions(layer['value']) if lid != 'date-day' else [widest(f, layer)[0]]:
            x0, x1, y0, y1 = f.place(text, layer['anchor'], layer['x'], layer['y'])
            check(x1 >= x0, f'{lid}: "{text}" has no ink')
            check(x0 >= MARGIN and x1 <= 239 - MARGIN, f'{lid}: "{text}" ink is x {x0}..{x1}, needs {MARGIN}..{239 - MARGIN}')
            check(y0 >= 0 and y1 <= 239, f'{lid}: "{text}" ink is y {y0}..{y1}, off the screen')


def calendar():
    day = datetime.date(2026, 1, 1)
    for i in range(3653):
        yield day + datetime.timedelta(i)


def date_day_of(d):
    """Date line 1: {DD} {MON} {YY}."""
    return f'{d.day:02d} {MONTHS[d.month - 1]} {d.year % 100:02d}'


def date_week_of(d):
    """Date line 2: {WD} - W{WW}."""
    return f'{DAYS[(d.weekday() + 1) % 7]} - W{d.isocalendar()[1]:02d}'


def union(f, layer, texts):
    """(x0, x1, y0, y1): the ink of all `texts` on the screen for this layer (the outer limits)."""
    boxes = [f.place(t, layer['anchor'], layer['x'], layer['y']) for t in set(texts)]
    return min(b[0] for b in boxes), max(b[1] for b in boxes), min(b[2] for b in boxes), max(b[3] for b in boxes)


def test_gaps(folder, layers):
    rows = {}
    # The real dates of ten years (mixing the widest word of each token gives a date no calendar has), every time of
    # the day, and the weather that really happens: temperatures from -40 to 50, highs and lows from -45 to 50 (the
    # low never above the high), rain from 0.0 up to 199.9 mm (RAIN_MAX_TENTHS; decimals 1 prints "100.0mm" at 100).
    def ink(lid, texts):
        return union(font(folder, layers[lid]['font']), layers[lid], texts)

    d1 = ink('date-day', [date_day_of(d) for d in calendar()])
    d2 = ink('date-week', [date_week_of(d) for d in calendar()])
    tm = ink('time', [f'{h:02d}:{m:02d}' for h in range(24) for m in range(60)])
    tp = ink('temp', TEMP_NORMAL)
    hl = ink('hilo', [f'{hi}/{lo}' for hi in range(-45, 51) for lo in range(-45, hi + 1)])
    # rain below 100 mm (0.0 .. 99.9) and rain from 100.0 mm up (the three-digit texts, "100mm" included): two groups, two gaps
    rain_below = [f'{r // 10}.{r % 10}mm' for r in range(0, RAIN_OVER_100_TENTHS)]
    rain_over = [f'{r // 10}.{r % 10}mm' for r in range(RAIN_OVER_100_TENTHS, RAIN_MAX_TENTHS + 1)] + ['100mm']
    check('99.9mm' in rain_below and '100.0mm' in rain_over and '199.9mm' in rain_over, 'the rain groups hold 99.9mm, 100.0mm and 199.9mm')
    rn_below, rn_over = ink('rain-mm', rain_below), ink('rain-mm', rain_over)
    rn = ink('rain-mm', rain_below + rain_over)

    def shared(a, b):
        return a[2] <= b[3] and b[2] <= a[3]

    # columns: the date lines share rows with the temperature; the time shares rows with the hi/lo and rain lines
    for name, d in (('date-day', d1), ('date-week', d2)):
        check(shared(d, tp), f'{name} and the temperature must share rows (the gap test below matters)')
        g = tp[0] - d[1] - 1
        rows[f'{name} vs temp (-40..50)'] = ('', g)
        check(g >= GAP_DATE_TEMP, f'{name} ends at x {d[1]}, the widest normal temperature starts at x {tp[0]}: gap {g}, needs {GAP_DATE_TEMP}')
    for name, s in (('hilo', hl), ('rain-mm below 100 mm', rn_below)):
        check(shared(tm, s), f'the time and {name} must share rows (the gap test below matters)')
        g = s[0] - tm[1] - 1
        rows[f'time vs {name}'] = ('', g)
        check(g >= GAP_TIME_SMALL, f'the time ends at x {tm[1]}, {name} starts at x {s[0]}: gap {g}, needs {GAP_TIME_SMALL}')
    # the three-digit rain texts: exactly the accepted gap (see GAP_RAIN_OVER_100), not "at least 6"
    check(shared(tm, rn_over), 'the time and rain-mm from 100 mm must share rows (the gap test below matters)')
    g = rn_over[0] - tm[1] - 1
    rows['time vs rain-mm from 100 mm'] = ('', g)
    check(g == GAP_RAIN_OVER_100,
          f'the time ends at x {tm[1]}, rain-mm from 100.0 mm starts at x {rn_over[0]}: gap {g}, the accepted gap is {GAP_RAIN_OVER_100} '
          f'(below GAP_TIME_SMALL {GAP_TIME_SMALL} on purpose; if the layout changed, change GAP_RAIN_OVER_100 knowingly)')
    check(g >= MARGIN, f'the rain text from 100 mm has {g} columns to the time, at least {MARGIN} are needed')
    # rows
    for name, upper, lower, need in (('date lines', d1, d2, ROWS_DATE_LINES), ('date and time', d2, tm, ROWS_DATE_TIME),
                                     ('temperature and hi/lo', tp, hl, ROWS_TEMP_HILO), ('hi/lo and rain', hl, rn, ROWS_HILO_RAIN)):
        clear = lower[2] - upper[3] - 1
        rows[f'rows {name}'] = ('', clear)
        check(clear >= need, f'{name}: the upper text ends at y {upper[3]}, the lower starts at y {lower[2]}: {clear} clear rows, needs {need}')
    top, bottom = min(b[2] for b in (d1, tp)), max(b[3] for b in (tm, rn))
    check(top >= INK_TOP, f'the top ink is at y {top}, the strip text starts at y {INK_TOP}')
    check(bottom <= INK_BOTTOM, f'the bottom ink is at y {bottom}, it must end by y {INK_BOTTOM}')
    return rows


def main():
    for folder in folders:
        theme = json.load(open(folder / 'theme.json'))
        layers = {l['id']: l for l in theme['layers']}
        # TOKENS['w.rain'] lists what decimals 1 prints ("100.0"): the widths below mean that only if the manifest asks for it.
        rain = [f for source in theme['data'] for f in source['fields'] if f['id'] == 'rain']
        check(len(rain) == 1 and rain[0].get('decimals') == 1, f'the rain field must print one decimal (the fit tests assume it): {rain}')
        test_fonts(folder)
        test_glyphs(folder, layers)
        test_baselines(folder, layers)
        test_edges(folder, layers)
        rows = test_gaps(folder, layers)
        print(f'{folder.name}: fit ok; ' + '; '.join(f'{k}: {v[1]}' for k, v in rows.items()))
    print('sky fit tests passed')


if __name__ == '__main__':
    main()
