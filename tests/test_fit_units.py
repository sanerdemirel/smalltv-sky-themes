#!/usr/bin/env python3
"""Does the text of every kind fit? The real package fonts (compiled with the packer of smalltv-mod; SMALLTV_MOD names the
checkout), placed the way the firmware does, for all kinds of both themes: a 24 or 12 hour clock, °C or °F, mm or inch. The
margins are those of test_fit.py and test_fit12.py. The real values: the temperature, the high and the low (not above the high)
from -40 to 122 in °F and from -40 to 50 in °C; the rain from 0.00 to 9.99 inch and from 0.0 to 199.9 mm.

  U1 every character a text can print has a glyph in its font (the "i" and "n" of the inch too); the lines keep their baselines
  U2 nothing is cut off at the screen's edges; all ink ends above the glass edge (row 231)
  U3 the date lines and the temperature keep 6 columns (three digits too); the lines keep their clear rows
  U4 the time's digits keep their clear columns to the high/low line and to the rain
  U5 24 hours: the time never touches the high/low or the rain
  U6 12 hours: which of the two time layers is drawn for a high: the small AM/PM from -10 down and, in °F, from 100 up
  U7 12 hours: the AM/PM that is DRAWN never touches the high/low line of any real pair, a line with a value missing, the rain
     or the date lines; before the clock is set "--:-- --" touches nothing
  U8 the right column (temperature, high/low, rain) has one right edge in every kind; only the 12-hour kinds in °F move it

"Touches" means: no clear row and no clear column between the ink boxes. The smallest gap of each pair is printed with the
texts that give it.

Usage: python3 tests/test_fit_units.py          (needs Pillow)
"""
import itertools
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'generator'))

import make_assets  # noqa: E402
import test_fit  # noqa: E402
import test_fit12  # noqa: E402

smallest, gap, printed = test_fit12.smallest, test_fit12.gap, test_fit12.printed
VARIANTS = ('hills', 'city')
REAL = {'celsius': (-40, 50), 'fahrenheit': (-40, 122)}
TIMES_24 = [f'{h:02d}:{m:02d}' for h in range(24) for m in range(60)]
RAIN = {'mm': [f'{r // 10}.{r % 10}mm' for r in range(0, 2000)] + ['--mm'],
        'inch': [f'{r // 100}.{r % 100:02d}in' for r in range(0, 1000)] + ['--in']}
# Beyond the real values the text only has to stay on the screen.
RAIN_ON_SCREEN = {'mm': [f'{r // 10}.{r % 10}mm' for r in (2000, 9999)], 'inch': [f'{r // 100}.{r % 100:02d}in' for r in (1000, 9999)]}
RIGHT = ('temp', 'hilo', 'rain-mm')


def temperatures(temperature):
    low, high = REAL[temperature]
    return [str(t) for t in range(low, high + 1)] + ['--']


def high_low(temperature):
    low, high = REAL[temperature]
    return [f'{hi}/{lo}' for hi in range(low, high + 1) for lo in range(low, hi + 1)]


def lines_with_a_value_missing(temperature):
    low, high = REAL[temperature]
    return [f'{hi}/--' for hi in range(low, high + 1)] + [f'--/{lo}' for lo in range(low, high + 1)] + ['--/--']


class Kind(test_fit12.Screen):
    def __init__(self, folder, variant, clock, temperature, rain):
        super().__init__(folder)
        self.variant, self.clock, self.temperature, self.rain = variant, clock, temperature, rain
        self.name = f'{variant} {clock}h {temperature} {rain}'
        self.time_layers = ['time', 'time-cold'] if clock == 12 else ['time']
        self._cache = {}

    def highs_drawn_with(self, lid, highs):
        """As in test_fit12.py, with fetched highs up to 130.0 (that one stops at 120.4)."""
        wanted = set(highs)
        return sorted({printed(t) for t in range(-605, 1301) if printed(t) in wanted and lid in self.shown(t / 10)})

    def cached(self, lid, key, texts, part=None):
        if (lid, key, part) not in self._cache:
            self._cache[lid, key, part] = self.boxes(lid, texts, part)
        return self._cache[lid, key, part]


class FitUnits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_folder = tempfile.TemporaryDirectory()
        cls.kinds = []
        for variant, clock, temperature, rain in itertools.product(VARIANTS, (24, 12), ('celsius', 'fahrenheit'), ('mm', 'inch')):
            folder = Path(cls.temp_folder.name) / f'{variant}-{clock}-{temperature}-{rain}'
            make_assets.make(variant, folder, clock=clock, temperature=temperature, rain=rain)
            cls.kinds.append(Kind(folder, variant, clock, temperature, rain))
        cls.report = {}
        date_day, date_week = test_fit12.date_texts()
        cls.date_day, cls.date_week = date_day, date_week

    @classmethod
    def tearDownClass(cls):
        print('\nsmallest gaps (clear columns or rows) over both themes, with the texts that give them:')
        for key in sorted(cls.report):
            g, first, second = cls.report[key]
            print(f'  {key}: {g} ({first} with {second})')
        cls.temp_folder.cleanup()

    def note(self, key, found):
        if key not in self.report or found[0] < self.report[key][0]:
            self.report[key] = found

    def need(self, kind, label, a, b, least):
        found = smallest(a, b)
        key = f'{kind.clock}h {kind.temperature} {kind.rain}: {label}'
        self.note(key, found)
        self.assertGreaterEqual(found[0], least, f'{kind.name}: {label}: gap {found[0]} at {found[1]} with {found[2]}, needs {least}')

    def texts_of(self, kind, lid):
        if lid == 'temp':
            return temperatures(kind.temperature)
        if lid == 'hilo':
            return high_low(kind.temperature) + lines_with_a_value_missing(kind.temperature)
        if lid == 'rain-mm':
            return RAIN[kind.rain]
        if lid == 'date-day':
            return self.date_day
        if lid == 'date-week':
            return self.date_week
        return TIMES_24 if kind.clock == 24 else test_fit12.TIMES + [test_fit12.NO_CLOCK]

    def box(self, kind, lid, key=None, part=None):
        return kind.cached(lid, key or lid, self.texts_of(kind, lid), part)

    def test_u1_glyphs_and_baselines(self):
        for kind in self.kinds:
            for lid in list(test_fit.BASELINE) + (['time-cold'] if kind.clock == 12 else []):
                f = kind.font(lid)
                characters = set(''.join(self.texts_of(kind, lid)))
                self.assertEqual(sorted(c for c in characters if not f.has(c)), [], f'{kind.name} {lid}')
                self.assertEqual(kind.layers[lid]['y'] + f.ascent, test_fit.BASELINE.get(lid, 231), f'{kind.name} {lid}')
            if kind.rain == 'inch':
                self.assertEqual(kind.layers['rain-mm']['font'], 'sky-small', kind.name)
                self.assertTrue(kind.font('rain-mm').has('i') and kind.font('rain-mm').has('n'), kind.name)

    def test_u2_nothing_is_cut_off(self):
        for kind in self.kinds:
            extra = {'temp': ['-99', '199'], 'hilo': ['199/199', '-99/-99'], 'rain-mm': RAIN_ON_SCREEN[kind.rain]}
            for lid in list(test_fit.BASELINE) + (['time-cold'] if kind.clock == 12 else []):
                for (x0, x1, y0, y1), text in itertools.chain(self.box(kind, lid).items(), kind.boxes(lid, extra.get(lid, [])).items()):
                    self.assertTrue(x0 >= test_fit.MARGIN and x1 <= 239 - test_fit.MARGIN and y0 >= 0 and y1 <= test_fit.INK_BOTTOM,
                                    f'{kind.name} {lid}: "{text}" ink is x {x0}..{x1}, y {y0}..{y1}')

    def test_u3_the_date_lines_the_temperature_and_the_rows(self):
        for kind in self.kinds:
            temp = self.box(kind, 'temp')
            for lid in ('date-day', 'date-week'):
                date = self.box(kind, lid)
                columns = min((b[0] - a[1] - 1, ta, tb) for a, ta in date.items() for b, tb in temp.items())
                self.note(f'{kind.clock}h {kind.temperature} {kind.rain}: columns, {lid} and the temperature', columns)
                self.assertGreaterEqual(columns[0], test_fit.GAP_DATE_TEMP, f'{kind.name} {lid}: {columns}')

            def union(lid):
                boxes = self.box(kind, lid)
                return min(b[2] for b in boxes), max(b[3] for b in boxes)

            times = [union(lid) for lid in kind.time_layers]
            time = min(t[0] for t in times), max(t[1] for t in times)
            for label, upper, lower, need in (('date lines', union('date-day'), union('date-week'), test_fit.ROWS_DATE_LINES),
                                              ('date and time', union('date-week'), time, test_fit.ROWS_DATE_TIME),
                                              ('temperature and hi/lo', union('temp'), union('hilo'), test_fit.ROWS_TEMP_HILO),
                                              ('hi/lo and rain', union('hilo'), union('rain-mm'), test_fit.ROWS_HILO_RAIN)):
                clear = lower[0] - upper[1] - 1
                self.assertGreaterEqual(clear, need, f'{kind.name} {label}: {clear} clear rows')

    def test_u4_the_digits_and_the_right_column(self):
        for kind in self.kinds:
            for tid in kind.time_layers:
                part = test_fit12.DIGITS if kind.clock == 12 else None
                digits = kind.cached(tid, 'digits', test_fit12.TIMES if kind.clock == 12 else TIMES_24, part)
                self.need(kind, f'{tid} digits and high/low', digits, self.box(kind, 'hilo'), test_fit.GAP_TIME_SMALL)
                if kind.rain == 'mm':
                    below = kind.cached('rain-mm', 'below', RAIN['mm'][:1000])
                    over = kind.cached('rain-mm', 'over', RAIN['mm'][1000:2000])
                    self.need(kind, f'{tid} digits and rain below 100 mm', digits, below, test_fit.GAP_TIME_SMALL)
                    self.need(kind, f'{tid} digits and rain from 100 mm', digits, over, test_fit.GAP_RAIN_OVER_100)
                else:
                    self.need(kind, f'{tid} digits and rain', digits, self.box(kind, 'rain-mm'), test_fit.GAP_TIME_SMALL)

    def test_u5_the_24_hour_time(self):
        for kind in (k for k in self.kinds if k.clock == 24):
            for lid in ('hilo', 'rain-mm'):
                self.need(kind, f'time and {lid}', self.box(kind, 'time'), self.box(kind, lid), 1)

    def test_u6_which_time_layer_is_drawn(self):
        for kind in (k for k in self.kinds if k.clock == 12):
            hot = kind.temperature == 'fahrenheit'
            for tenth in range(-600, 1301):
                small = printed(tenth) <= -10 or (hot and printed(tenth) >= 100)
                self.assertEqual(kind.shown(tenth / 10), ['time-cold' if small else 'time'], f'{kind.name}: high {tenth / 10}')
            self.assertEqual(kind.shown(None), ['time'], kind.name)

    def test_u7_the_drawn_am_pm(self):
        for kind in (k for k in self.kinds if k.clock == 12):
            low, high = REAL[kind.temperature]
            covered = set()
            for tid in kind.time_layers:
                am_pm = kind.cached(tid, 'ampm', test_fit12.TIMES, test_fit12.SUFFIX)
                highs = kind.highs_drawn_with(tid, range(low, high + 1))
                covered.update(highs)
                real = [f'{hi}/{lo}' for hi in highs for lo in range(low, hi + 1)] + [f'{hi}/--' for hi in highs]
                if tid in kind.shown(None):
                    real += [f'--/{lo}' for lo in range(low, high + 1)] + ['--/--']
                self.need(kind, f'{tid} AM/PM and the high/low line', am_pm, kind.boxes('hilo', real), 1)
                for lid in ('rain-mm', 'date-day', 'date-week'):
                    self.need(kind, f'{tid} AM/PM and {lid}', am_pm, self.box(kind, lid), 1)
                no_clock = kind.boxes(tid, [test_fit12.NO_CLOCK])
                for lid in ('hilo', 'rain-mm', 'date-day', 'date-week'):
                    self.need(kind, f'{tid} "{test_fit12.NO_CLOCK}" and {lid}', no_clock, self.box(kind, lid), 1)
                for time in test_fit12.TIMES:                   # the AM/PM keeps clear of its own digits
                    for a in kind.boxes(tid, [time], test_fit12.DIGITS):
                        for b in kind.boxes(tid, [time], test_fit12.SUFFIX):
                            self.assertGreaterEqual(gap(a, b), 1, f'{kind.name} {tid}: {time}')
            self.assertEqual(sorted(covered), list(range(low, high + 1)), kind.name)

    def test_u8_one_right_edge(self):
        for kind in self.kinds:
            edges = {(kind.layers[lid]['x'], kind.layers[lid]['anchor']) for lid in RIGHT}
            want = 234 if (kind.clock, kind.temperature) == (12, 'fahrenheit') else 232
            self.assertEqual(edges, {(want, 'top-right')}, kind.name)


if __name__ == '__main__':
    result = unittest.main(exit=False, verbosity=2).result
    if result.wasSuccessful():
        print('sky units fit tests passed')
    sys.exit(0 if result.wasSuccessful() else 1)
