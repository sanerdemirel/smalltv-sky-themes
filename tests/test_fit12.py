#!/usr/bin/env python3
"""Does the text of the 12-hour packages fit? The real package fonts (compiled with the packer of smalltv-mod; SMALLTV_MOD
names the checkout), placed the way the firmware does. The 12-hour theme folders are made in a temporary folder.

There are two time layers: "time" (14 px AM/PM) and "time-cold" (11 px AM/PM), which takes over while the high/low line
prints a high of -10 or lower. Which of them is drawn is worked out here from their `show` rules; that the firmware does
the same, and what the time layers print ('{hh}:{MM} {AMPM}'), is checked on its engine in test_time12.cpp.

  G0 for every tenth of the day's high from -60.0 to 60.0, and with no high, exactly one of the two layers is drawn:
     "time-cold" exactly when the high is printed as -10 or lower; the two differ in the font and the rule only
  G1 every character the time can print has a glyph in both; the baseline is 231; all 1440 minutes and "--:-- --" are on
     the screen with 4 clear columns at the edges
  G2 AM/PM never touches the time's digits, and the digits are the same pixels in both layers
  G3 the digits keep their clear columns: 6 to the high/low and to the rain below 100 mm, 4 to the rain from 100.0 mm
  G4 AM/PM never touches the rain (0.0 to 199.9 mm) or the two date lines
  G5 the AM/PM that is DRAWN never touches the high/low line of a real place (high and low from -40 to 50, the low not
     above the high), nor "--/--"; and the 14 px one is clear for every high of -9 or more (low down to -40)
  G6 from -60/-60 to 120/120 (Fahrenheit may come later): printed, not required
  G7 before the clock is set, "--:-- --" touches nothing

"Touches" means: the ink boxes leave no clear row and no clear column between them. The smallest gap of each pair is
printed with the texts that give it (0: side by side; -6: the boxes overlap by 6 columns or rows).

Usage: python3 tests/test_fit12.py          (needs Pillow)
"""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'generator'))

import json  # noqa: E402

import make_assets  # noqa: E402
import test_fit  # noqa: E402  (the fonts, the calendar and the edges of the 24-hour fit test)

TIMES = [f'{h % 12 or 12:02d}:{m:02d} {"AM" if h < 12 else "PM"}' for h in range(24) for m in range(60)]
NO_CLOCK = '--:-- --'
DIGITS, SUFFIX = (0, 5), (6, 8)        # the characters of the time's digits and of AM/PM


def high_low(low, high):
    return [f'{hi}/{lo}' for hi in range(low, high + 1) for lo in range(low, hi + 1)]


TIME_LAYERS = ('time', 'time-cold')     # 14 px and 11 px AM/PM
COLD_FROM = -10                         # the printed high from which "time-cold" takes over, and below
REAL = high_low(-40, 50)
ALL = high_low(-60, 120)
RAIN_BELOW = [f'{r // 10}.{r % 10}mm' for r in range(0, 1000)] + ['--mm']
RAIN_OVER = [f'{r // 10}.{r % 10}mm' for r in range(1000, 2000)]


def as_float(value):
    """The value as the firmware compares it in a `show` rule (a C float)."""
    return struct.unpack('f', struct.pack('f', value))[0]


def printed(tenth):
    """What the high/low line prints (decimals 0, half away from zero) for a high of `tenth` / 10."""
    whole = (abs(tenth) + 5) // 10
    return -whole if tenth < 0 else whole


class Screen:
    """The layers of one 12-hour theme folder."""

    def __init__(self, folder):
        self.folder = folder
        self.layers = {layer['id']: layer for layer in json.loads((folder / 'theme.json').read_text(encoding='utf-8'))['layers']}

    def shown(self, high):
        """The time layers that are drawn when the fetched high of the day is `high` (None: no value)."""
        out = []
        for lid in (lid for lid in TIME_LAYERS if lid in self.layers):     # (G0 fails when one of the two is missing)
            rules = self.layers[lid].get('show', [])
            holds = True
            for rule in rules:
                if rule['source'] != 'd.hi':
                    raise AssertionError(f'{lid}: a rule on {rule["source"]}')
                if high is None:
                    holds = holds and rule.get('missing', False)
                else:
                    value = as_float(high)
                    holds = holds and any((low is None or value >= as_float(low)) and (top is None or value <= as_float(top))
                                          for low, top in rule['in'])
            if holds:
                out.append(lid)
        return out

    def highs_drawn_with(self, lid, highs):
        """The printed highs of `highs` for which some fetched high (a tenth) that prints so draws the layer `lid`."""
        wanted = set(highs)
        found = {printed(t) for t in range(-605, 1205) if printed(t) in wanted and lid in self.shown(t / 10)}
        return sorted(found)

    def font(self, lid):
        return test_fit.font(self.folder, self.layers[lid]['font'])

    def pixels(self, lid, text, part=None):
        """The inked screen pixels of `text` in this layer, or of its characters part[0] to part[1] - 1."""
        layer, f = self.layers[lid], self.font(lid)
        pen = layer['x'] - {'top-left': 0, 'top-right': f.advance(text)}[layer['anchor']]
        first, end = part or (0, len(text))
        out = set()
        for index, char in enumerate(text):
            _, advance, left, top, width, height = f.glyph(char)
            if first <= index < end and width and height:
                for row, levels in enumerate(f.levels(char)):
                    out.update((pen + left + column, layer['y'] + top + row) for column, level in enumerate(levels) if level)
            pen += advance
        return out

    def boxes(self, lid, texts, part=None):
        """{ink box (x0, x1, y0, y1): a text that has it} for all `texts`."""
        layer, f = self.layers[lid], self.font(lid)
        glyphs = {char: f.glyph(char) for text in texts for char in text}
        out = {}
        for text in texts:
            pen = layer['x'] - {'top-left': 0, 'top-right': sum(glyphs[c][1] for c in text)}[layer['anchor']]
            first, end = part or (0, len(text))
            x0 = y0 = 10 ** 6
            x1 = y1 = -1
            for index, char in enumerate(text):
                _, advance, left, top, width, height = glyphs[char]
                if first <= index < end and width and height:
                    x0, x1 = min(x0, pen + left), max(x1, pen + left + width - 1)
                    y0, y1 = min(y0, layer['y'] + top), max(y1, layer['y'] + top + height - 1)
                pen += advance
            out.setdefault((x0, x1, y0, y1), text)
        return out


def gap(a, b):
    """Clear columns or clear rows between two ink boxes, whichever is more. Below 1: they touch or overlap."""
    return max(max(b[0] - a[1], a[0] - b[1]) - 1, max(b[2] - a[3], a[2] - b[3]) - 1)


def smallest(a, b):
    """(gap, text of a, text of b) of the closest pair of the boxes of a and b."""
    return min((gap(box_a, box_b), text_a, text_b) for box_a, text_a in a.items() for box_b, text_b in b.items())


def date_texts():
    days = list(test_fit.calendar())
    return [test_fit.date_day_of(d) for d in days] + ['-- -- --'], [test_fit.date_week_of(d) for d in days] + ['-- - W--']


class Fit12(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.screens = {}
        for variant in ('hills', 'city'):
            folder = Path(cls.temp.name) / f'sky-{variant}-12h'
            make_assets.make(variant, folder, clock=12)
            cls.screens[folder.name] = Screen(folder)
        date_day, date_week = date_texts()
        for name, s in cls.screens.items():
            for lid in (lid for lid in TIME_LAYERS if lid in s.layers):
                ampm = s.boxes(lid, TIMES, SUFFIX)
                others = {'rain 0.0..199.9': s.boxes('rain-mm', RAIN_BELOW + RAIN_OVER),
                          'date line 1': s.boxes('date-day', date_day), 'date line 2': s.boxes('date-week', date_week)}
                for label, low, high in (('high/low -40..50 as drawn', -40, 50), ('high/low -60..120 as drawn', -60, 120)):
                    highs = s.highs_drawn_with(lid, range(low, high + 1))
                    texts = [f'{hi}/{lo}' for hi in highs for lo in range(low, hi + 1)] + (['--/--'] if lid in s.shown(None) else [])
                    if texts:
                        label += f' (highs {highs[0]}..{highs[-1]})' if highs else ' (no high)'
                        others[label] = s.boxes('hilo', texts)
                digits = min((gap(a, b), t) for t in TIMES for a in s.boxes(lid, [t], DIGITS) for b in s.boxes(lid, [t], SUFFIX))
                print(f'{name} {lid}: smallest gap of AM/PM to the digits: {digits[0]} ({digits[1]})')
                for label, boxes in others.items():
                    g, time, other = smallest(ampm, boxes)
                    print(f'{name} {lid}: smallest gap of AM/PM to {label}: {g} ({time} with {other})')
                whole = s.boxes(lid, [NO_CLOCK])
                for label, boxes in others.items():
                    g, _, other = smallest(whole, boxes)
                    print(f'{name} {lid}: smallest gap of "{NO_CLOCK}" to {label}: {g} (with {other})')
        sys.stdout.flush()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_g0_exactly_one_time_layer_is_drawn(self):
        for name, s in self.screens.items():
            for tenth in range(-600, 601):
                want = ['time-cold'] if printed(tenth) <= COLD_FROM else ['time']
                self.assertEqual(s.shown(tenth / 10), want, f'{name}: high {tenth / 10}, printed {printed(tenth)}')
            self.assertEqual(s.shown(None), ['time'], f'{name}: no high')
            normal, cold = dict(s.layers['time']), dict(s.layers['time-cold'])
            for key in ('id', 'font', 'show'):
                normal.pop(key), cold.pop(key)
            self.assertEqual(cold, normal, name)
            order = list(s.layers)
            self.assertEqual(order.index('time-cold'), order.index('time') + 1, name)

    def test_g1_glyphs_baseline_and_edges(self):
        for name, s in self.screens.items():
            for lid in TIME_LAYERS:
                f = s.font(lid)
                self.assertEqual(s.layers[lid]['value'], '{hh}:{MM} {AMPM}', name)
                self.assertEqual([c for c in sorted(set(''.join(TIMES) + NO_CLOCK)) if not f.has(c)], [], f'{name} {lid}')
                self.assertEqual(s.layers[lid]['y'] + f.ascent, 231, f'{name} {lid}')
                for (x0, x1, y0, y1), text in s.boxes(lid, TIMES + [NO_CLOCK]).items():
                    self.assertTrue(x0 >= test_fit.MARGIN and x1 <= 239 - test_fit.MARGIN and y0 >= 0 and y1 <= test_fit.INK_BOTTOM,
                                    f'{name} {lid}: "{text}" ink is x {x0}..{x1}, y {y0}..{y1}')

    def test_g2_am_pm_and_the_digits(self):
        for name, s in self.screens.items():
            for lid in TIME_LAYERS:
                for time in TIMES:
                    for a in s.boxes(lid, [time], DIGITS):
                        for b in s.boxes(lid, [time], SUFFIX):
                            self.assertGreaterEqual(gap(a, b), 1, f'{name} {lid}: {time}')
            for time in TIMES + [NO_CLOCK]:
                self.assertEqual(s.pixels('time-cold', time, DIGITS), s.pixels('time', time, DIGITS), f'{name}: digits of {time}')

    def test_g3_the_digits_and_the_right_column(self):
        for name, s in self.screens.items():
            for tid in TIME_LAYERS:
                digits = s.boxes(tid, TIMES, DIGITS)
                for label, lid, texts, need in (('high/low', 'hilo', ALL, test_fit.GAP_TIME_SMALL),
                                                ('rain below 100 mm', 'rain-mm', RAIN_BELOW, test_fit.GAP_TIME_SMALL),
                                                ('rain from 100 mm', 'rain-mm', RAIN_OVER, test_fit.GAP_RAIN_OVER_100)):
                    found = smallest(digits, s.boxes(lid, texts))
                    self.assertGreaterEqual(found[0], need, f'{name} {tid}: digits and {label}: {found}')

    def apart(self, s, tid, part, texts, lid, others, label):
        found = smallest(s.boxes(tid, texts, part), s.boxes(lid, others))
        self.assertGreaterEqual(found[0], 1, f'{s.folder.name} {tid}: AM/PM touches {label}: gap {found[0]} at {found[1]} with {found[2]}')

    def check_apart(self, part, texts, lid, others, label):
        for s in self.screens.values():
            for tid in TIME_LAYERS:
                self.apart(s, tid, part, texts, lid, others, label)

    def test_g4_am_pm_and_the_rain(self):
        self.check_apart(SUFFIX, TIMES, 'rain-mm', RAIN_BELOW + RAIN_OVER, 'the rain')

    def test_g4_am_pm_and_the_date_lines(self):
        date_day, date_week = date_texts()
        self.check_apart(SUFFIX, TIMES, 'date-day', date_day, 'date line 1')
        self.check_apart(SUFFIX, TIMES, 'date-week', date_week, 'date line 2')

    def test_g5_the_drawn_am_pm_and_the_high_and_low_of_a_real_place(self):
        for name, s in self.screens.items():
            covered = set()
            for tid in TIME_LAYERS:
                highs = s.highs_drawn_with(tid, range(-40, 51))
                covered.update(highs)
                texts = [f'{hi}/{lo}' for hi in highs for lo in range(-40, hi + 1)] + (['--/--'] if tid in s.shown(None) else [])
                self.assertTrue(texts, f'{name}: {tid} is never drawn')
                self.apart(s, tid, SUFFIX, TIMES, 'hilo', texts, 'the high/low line')
            self.assertEqual(sorted(covered), list(range(-40, 51)), name)

    def test_g5_the_14_px_am_pm_is_clear_from_a_high_of_minus_9(self):
        for s in self.screens.values():
            texts = [f'{hi}/{lo}' for hi in range(-9, 51) for lo in range(-40, hi + 1)]
            self.apart(s, 'time', SUFFIX, TIMES, 'hilo', texts, 'the high/low line')

    def test_g6_every_high_and_low(self):
        """Printed, not required: which pairs from -60 to 120 touch the layer that is drawn for them, and the lines with
        one of the two values missing."""
        for name, s in self.screens.items():
            ampm = {tid: s.boxes(tid, TIMES, SUFFIX) for tid in TIME_LAYERS}
            drawn = {hi: [tid for tid in TIME_LAYERS if hi in s.highs_drawn_with(tid, [hi])] for hi in range(-60, 121)}

            def gap_of(tid, text):
                return smallest(ampm[tid], s.boxes('hilo', [text]))[0]

            touching = {}
            for hi in range(-60, 121):
                lows = [lo for lo in range(-60, hi + 1) if any(gap_of(tid, f'{hi}/{lo}') < 1 for tid in drawn[hi])]
                if lows:
                    touching[hi] = lows
            print(f'\n{name}: {sum(map(len, touching.values()))} high/low pairs from -60 to 120 touch the drawn AM/PM')
            for hi, lows in touching.items():
                print(f'{name}:   high {hi}: lows {" ".join(map(str, lows))}')
            for label, lines in (('a high with no low (-40..50)', {f'{hi}/--': drawn[hi] for hi in range(-40, 51)}),
                                 ('a low with no high (-40..50)', {f'--/{lo}': s.shown(None) for lo in range(-40, 51)})):
                worst = min((gap_of(tid, text), text) for text, tids in lines.items() for tid in tids)
                print(f'{name}: smallest gap, {label}: {worst[0]} ({worst[1]})')
        sys.stdout.flush()

    def test_g7_before_the_clock_is_set(self):
        date_day, date_week = date_texts()
        self.check_apart(None, [NO_CLOCK], 'hilo', ALL + ['--/--'], 'the high/low line')
        self.check_apart(None, [NO_CLOCK], 'rain-mm', RAIN_BELOW + RAIN_OVER, 'the rain')
        self.check_apart(None, [NO_CLOCK], 'date-day', date_day, 'date line 1')
        self.check_apart(None, [NO_CLOCK], 'date-week', date_week, 'date line 2')


if __name__ == '__main__':
    result = unittest.main(exit=False, verbosity=2).result
    if result.wasSuccessful():
        print('sky 12-hour fit tests passed')
    sys.exit(0 if result.wasSuccessful() else 1)
