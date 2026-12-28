#!/usr/bin/env python3
"""The fonts of the 12-hour clock, two changed copies of Arvo Bold in generator/fonts: SkyClock-Bold.ttf (AM/PM 14 px) and
SkyClock11-Bold.ttf (AM/PM 11 px, for a day whose high is -10 or lower).

The files are read with the packer's own reader (tools/theme_font.py of smalltv-mod; SMALLTV_MOD names the checkout), so the
checks need no fontTools. Checks, for both:
  C1 digits, ':' and '-' are Arvo Bold's: the same outlines, advances and pixels at 45 px
  C2 the line box of sky-big is the same with the glyphs space, A, M, P added (height and ascent)
  C3 every other character except space, A, M and P has Arvo's outline and advance (the accented A too)
  C4 A, M and P are Arvo's, scaled to 14/45 (11/45) and lifted by 22 px of the 45 px size; they end at the baseline of the
     high/low line (row 209 on the screen)
  C5 the space is 3 px wide and has no ink
  C6 no name says "Arvo" except the copyright and the description; the family is "Sky Clock" ("Sky Clock 11"); Arvo's
     copyright line stays; the OFL 1.1 notice is in the file and the licence text is next to it
  C7 the tables that no longer fit the glyphs are gone (hinting, kerning, signatures), and no glyph has instructions
  C8 (only with fontTools) generator/make_clock_font.py makes the committed file, and the same bytes twice

Usage: python3 tests/test_clock_font.py
"""
import struct
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'generator'))

import stf_tools  # noqa: E402

tf = stf_tools.engine_tool('theme_font')

ARVO = ROOT / 'generator' / 'fonts' / 'Arvo-Bold.ttf'
CLOCK = ROOT / 'generator' / 'fonts' / 'SkyClock-Bold.ttf'
CLOCK_11 = ROOT / 'generator' / 'fonts' / 'SkyClock11-Bold.ttf'

SIZE, LIFT, SPACE = 45, 22, 3                 # px: the time, how far AM/PM is lifted, the space
TIME_BASELINE, HILO_BASELINE = 231, 209       # screen rows
OLD_GLYPHS = '-0123456789:'
NEW_GLYPHS = ' -0123456789:AMP'
DROPPED = ('cvt ', 'fpgm', 'prep', 'kern', 'GPOS', 'GSUB', 'DSIG', 'gasp', 'hdmx', 'LTSH', 'VDMX')


def names(font):
    """[(platform, language, name id, text)] of the name table."""
    table = font.tables['name']
    _, count, strings = struct.unpack_from('>HHH', table, 0)
    out = []
    for i in range(count):
        platform, _, language, name_id, length, offset = struct.unpack_from('>HHHHHH', table, 6 + 12 * i)
        raw = table[strings + offset:strings + offset + length]
        out.append((platform, language, name_id, raw.decode('mac-roman' if platform == 1 else 'utf-16-be')))
    return out


def advance(font, code):
    return font.advances[font.cmap(code)]


def instruction_bytes(font, index):
    """The number of hinting instruction bytes of a simple glyph (0 for an empty one); None for a composite with any."""
    glyf = font.tables['glyf'][font.loca[index]:font.loca[index + 1]]
    if not glyf:
        return 0
    count = struct.unpack_from('>h', glyf, 0)[0]
    if count >= 0:
        return struct.unpack_from('>H', glyf, 10 + 2 * count)[0]
    at = 10
    while True:
        flags = struct.unpack_from('>H', glyf, at)[0]
        at += 4 + (4 if flags & 1 else 2)
        at += 2 if flags & 8 else 4 if flags & 0x40 else 8 if flags & 0x80 else 0
        if not flags & 0x20:
            return None if flags & 0x100 else 0      # WE_HAVE_INSTRUCTIONS


class Properties(unittest.TestCase):
    """The properties of the font at FONT."""
    FONT = CLOCK
    SMALL = 14                  # px: the size of AM/PM
    FAMILY = 'Sky Clock'
    POSTSCRIPT = 'SkyClock-Bold'
    HEIGHTS = (10, 11)          # rows of A, M and P: cap height 1516/2048 of 14 px = 10.4

    @classmethod
    def setUpClass(cls):
        cls.arvo = tf.TrueType(ARVO.read_bytes())
        cls.clock_bytes = cls.FONT.read_bytes()
        cls.clock = tf.TrueType(cls.clock_bytes)
        cls.old = stf_tools.Font(tf.compile_font(ARVO.read_bytes(), SIZE, OLD_GLYPHS))
        cls.new = stf_tools.Font(tf.compile_font(cls.clock_bytes, SIZE, NEW_GLYPHS))

    def test_c1_digits_colon_and_dash_are_arvos(self):
        self.assertEqual(self.clock.units, self.arvo.units)
        for char in OLD_GLYPHS:
            code = ord(char)
            self.assertEqual(self.clock.contours(self.clock.cmap(code)), self.arvo.contours(self.arvo.cmap(code)), f'outline of {char!r}')
            self.assertEqual(advance(self.clock, code), advance(self.arvo, code), f'advance of {char!r}')
            self.assertEqual(self.new.glyphs[char][1:], self.old.glyphs[char][1:], f'compiled size and place of {char!r}')
            self.assertEqual(self.new.levels(char), self.old.levels(char), f'pixels of {char!r}')

    def test_c2_the_line_box_is_the_same(self):
        self.assertEqual((self.new.height, self.new.ascent), (self.old.height, self.old.ascent))

    def test_c3_every_other_character_is_arvos(self):
        changed, checked = [], 0
        for code in range(33, 0xfffe):
            if chr(code) in 'AMP' or not self.arvo.cmap(code):
                continue
            checked += 1
            if (self.clock.contours(self.clock.cmap(code)) != self.arvo.contours(self.arvo.cmap(code))
                    or advance(self.clock, code) != advance(self.arvo, code)):
                changed.append(chr(code))
        self.assertGreater(checked, 200)
        self.assertEqual(changed, [])

    def test_c4_am_and_pm_are_scaled_and_lifted(self):
        ratio, lift = self.SMALL / SIZE, LIFT * self.arvo.units / SIZE
        for char in 'AMP':
            old = self.arvo.contours(self.arvo.cmap(ord(char)))
            new = self.clock.contours(self.clock.cmap(ord(char)))
            self.assertEqual([len(c) for c in new], [len(c) for c in old], char)
            for before, after in zip(old, new):
                for (x0, y0, on0), (x1, y1, on1) in zip(before, after):
                    self.assertEqual(on1, on0, char)
                    self.assertLessEqual(abs(x1 - x0 * ratio), 1, f'{char}: x {x1} for {x0}')
                    self.assertLessEqual(abs(y1 - (y0 * ratio + lift)), 1, f'{char}: y {y1} for {y0}')
            self.assertLessEqual(abs(advance(self.clock, ord(char)) - advance(self.arvo, ord(char)) * ratio), 0.5, f'advance of {char}')

    def test_c4_their_pixels_end_at_the_baseline_of_the_high_low_line(self):
        top_of_line = TIME_BASELINE - self.new.ascent
        for char in 'AMP':
            _, _, _, top, _, height = self.new.glyphs[char]
            last = top_of_line + top + height - 1            # the lowest row with ink, on the screen
            self.assertEqual(last, HILO_BASELINE - 1, f'{char} ends at row {last}')
            self.assertIn(height, self.HEIGHTS, f'{char} is {height} rows tall')

    def test_c5_the_space(self):
        _, width, _, _, ink_width, ink_height = self.new.glyphs[' ']
        self.assertEqual((width, ink_width, ink_height), (SPACE, 0, 0))

    def test_c6_names_and_licence(self):
        records = names(self.clock)
        self.assertTrue(records)
        by_id = {}
        for _, _, name_id, text in records:
            by_id.setdefault(name_id, set()).add(text)
            if name_id not in (0, 10):
                self.assertNotIn('arvo', text.lower(), f'name record {name_id}: {text!r}')
        self.assertEqual(by_id[1], {self.FAMILY})
        self.assertEqual(by_id[2], {'Bold'})
        self.assertEqual(by_id[4], {self.FAMILY + ' Bold'})
        self.assertEqual(by_id[6], {self.POSTSCRIPT})
        for name_id in (16, 18, 21):
            self.assertLessEqual(by_id.get(name_id, set()), {self.FAMILY, self.FAMILY + ' Bold'})
        self.assertTrue(all(self.FAMILY + ' Bold' in text for text in by_id[3]), by_id[3])
        arvo_copyright = {text for _, _, name_id, text in names(self.arvo) if name_id == 0}
        self.assertEqual(by_id[0], arvo_copyright)
        self.assertIn('Anton Koovit', ' '.join(by_id[0]))
        notice = ' '.join(by_id[13])
        self.assertIn('SIL Open Font License, Version 1.1', notice)
        changed = ' '.join(by_id[10])
        for text in ('Arvo Bold', f'{self.SMALL}/45', 'A, M and P', 'space'):
            self.assertIn(text, changed)

    def test_c6_the_licence_text_is_next_to_the_font(self):
        text = (CLOCK.parent / 'OFL-arvo.txt').read_text(encoding='utf-8')     # (the folder of both committed fonts)
        self.assertIn('SIL OPEN FONT LICENSE Version 1.1', text)
        self.assertIn('Anton Koovit', text.splitlines()[0])

    def test_c7_no_hinting_no_kerning_no_signature(self):
        self.assertEqual([tag for tag in DROPPED if tag in self.clock.tables], [])
        with_instructions = [i for i in range(len(self.clock.advances)) if instruction_bytes(self.clock, i) != 0]
        self.assertEqual(with_instructions, [])


try:
    import fontTools  # noqa: F401  (only needed by who makes the font again)
    HAVE_FONTTOOLS = True
except ImportError:
    HAVE_FONTTOOLS = False

SKIP = 'fontTools is not installed (only needed to make the font again)'
_TEMP = tempfile.TemporaryDirectory()


def fresh(name, small=14):
    import make_clock_font
    path = Path(_TEMP.name) / name
    if not path.exists():
        make_clock_font.make(ARVO, path, small=small)
    return path


@unittest.skipUnless(HAVE_FONTTOOLS, SKIP)
class FreshFont(Properties):
    """The same properties for a font made now, so a change of generator/make_clock_font.py is seen."""

    @classmethod
    def setUpClass(cls):
        cls.FONT = fresh('first.ttf')
        super().setUpClass()


class SmallProperties(Properties):
    """The same for the font with the 11 px AM/PM."""
    FONT = CLOCK_11
    SMALL = 11
    FAMILY = 'Sky Clock 11'
    POSTSCRIPT = 'SkyClock11-Bold'
    HEIGHTS = (8, 9)            # cap height 1516/2048 of 11 px = 8.1


@unittest.skipUnless(HAVE_FONTTOOLS, SKIP)
class FreshSmallFont(SmallProperties):
    @classmethod
    def setUpClass(cls):
        cls.FONT = fresh('first-11.ttf', small=11)
        super().setUpClass()


@unittest.skipUnless(HAVE_FONTTOOLS, SKIP)
class Maker(unittest.TestCase):
    def test_c8_the_same_bytes_twice(self):
        self.assertEqual(fresh('first.ttf').read_bytes(), fresh('second.ttf').read_bytes())
        self.assertEqual(fresh('first-11.ttf', small=11).read_bytes(), fresh('second-11.ttf', small=11).read_bytes())

    def test_c8_the_committed_fonts_are_what_the_maker_makes(self):
        self.assertEqual(fresh('first.ttf').read_bytes(), CLOCK.read_bytes())
        self.assertEqual(fresh('first-11.ttf', small=11).read_bytes(), CLOCK_11.read_bytes())


if __name__ == '__main__':
    unittest.main(verbosity=2)
