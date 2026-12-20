"""Reads compiled STF fonts and places text the way the firmware does, for the tests of the sky themes. Pure Python.

STF layout (tools/theme_font.py of smalltv-mod): "STF1", line height, ascent, first code,
record count, fallback, 3 spare bytes; then 8-byte records
(bitmap offset u16, advance, left, top, width, height, spare); then the
bitmaps: 4 bits per pixel, a row is ceil(width / 2) bytes.

SMALLTV_MOD names a checkout of smalltv-mod (the firmware repository, with the theme packer in tools/). Without it, a
folder smalltv-mod next to this repository is used.
"""
import os
import sys
from pathlib import Path

SMALLTV_MOD = Path(os.environ.get('SMALLTV_MOD') or Path(__file__).resolve().parents[2] / 'smalltv-mod')


def engine_tool(name):
    """A module of the tools/ folder of smalltv-mod (theme_font, theme_pack)."""
    tools = str(SMALLTV_MOD / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    return __import__(name)


class Font:
    def __init__(self, data):
        if data[:4] != b'STF1':
            raise ValueError('not an STF font')
        self.data = data
        self.height, self.ascent, self.first, count, self.fallback = data[4], data[5], data[6], data[7], data[8]
        self.glyphs = {}
        for i in range(count):
            o = 12 + 8 * i
            offset = data[o] | data[o + 1] << 8
            advance, left, top, width, height = data[o + 2:o + 7]
            self.glyphs[chr(self.first + i)] = (offset, advance, left, top, width, height)
        self.bitmaps = 12 + 8 * count

    def has(self, char):
        glyph = self.glyphs.get(char)
        return bool(glyph and glyph[1])

    def glyph(self, char):
        """The glyph drawn for `char`: itself, or the fallback."""
        return self.glyphs[char if self.has(char) else chr(self.fallback)]

    def levels(self, char):
        """The ink of a glyph: rows of coverage 0-15."""
        offset, _, _, _, width, height = self.glyph(char)
        stride = (width + 1) // 2
        rows = []
        for y in range(height):
            row = []
            for byte in self.data[self.bitmaps + offset + y * stride:self.bitmaps + offset + (y + 1) * stride]:
                row += [byte >> 4, byte & 15]
            rows.append(row[:width])
        return rows

    def advance(self, text):
        return sum(self.glyph(c)[1] for c in text)

    def ink(self, text):
        """(advance, x0, x1, y0, y1): the ink box relative to the pen start and
        the line top. A glyph without ink adds nothing; no ink at all gives
        x0 > x1."""
        pen, x0, x1, y0, y1 = 0, 10 ** 9, -10 ** 9, 10 ** 9, -10 ** 9
        for c in text:
            _, advance, left, top, width, height = self.glyph(c)
            if width and height:
                x0, x1 = min(x0, pen + left), max(x1, pen + left + width - 1)
                y0, y1 = min(y0, top), max(y1, top + height - 1)
            pen += advance
        return pen, x0, x1, y0, y1

    def place(self, text, anchor, x, y):
        """(x0, x1, y0, y1): the ink on the screen for a text layer at x, y."""
        advance, x0, x1, y0, y1 = self.ink(text)
        left = {'top-left': x, 'top-center': x - advance // 2, 'top-right': x - advance}[anchor]
        return left + x0, left + x1, y + y0, y + y1
