#!/usr/bin/env python3
"""Makes the fonts of the time in the 12-hour packages from Arvo Bold, one per size of AM/PM:
  generator/fonts/SkyClock-Bold.ttf     AM/PM 14 px (the default)
  generator/fonts/SkyClock11-Bold.ttf   AM/PM 11 px (--small 11), drawn while the day's high is -10 or lower, so that it
                                        does not touch the high/low line

Only needed by who makes the fonts again: the files are in the repository, and neither the build nor the tests need this
script. It needs fontTools (pip install fonttools; the files in the repository were made with fontTools 4.69.1). Making one
twice gives the same bytes.

AM/PM is part of the time's text, so the font does the work:
  - A, M and P are scaled to 14/45 (11/45) and lifted by 22 px of the 45 px size, so their baseline is row 209 on the
    screen, the baseline of the high/low line (the time's baseline is row 231)
  - the space is 3 px wide at 45 px
  - every other character, with the digits, ':' and '-', looks as in Arvo Bold
  - hinting, kerning and signatures no longer fit the changed glyphs: their tables are dropped

"Arvo" is a Reserved Font Name of the SIL Open Font License 1.1, so a changed copy must not carry it: the files and the
names in them say "Sky Clock" ("Sky Clock 11"). They stay under the OFL 1.1 with Arvo's copyright line
(generator/fonts/OFL-arvo.txt).

Usage: python3 generator/make_clock_font.py [--small PX] [--source FILE.ttf] [--out FILE.ttf]
"""
import argparse
from pathlib import Path

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

here = Path(__file__).resolve().parent
SOURCE = here / 'fonts' / 'Arvo-Bold.ttf'

BIG, SMALL = 45, 14     # px (pixels per em): the time, AM/PM (the usual size)
LIFT = 22               # px of the 45 px size that AM/PM stands above the time's baseline (231 - 209)
SPACE = 3               # px of the 45 px size
LETTERS = 'APM'
DROPPED = ('cvt ', 'fpgm', 'prep', 'kern', 'GPOS', 'GSUB', 'DSIG', 'gasp', 'hdmx', 'LTSH', 'VDMX')
DESCRIPTION = ('A changed copy of Arvo Bold for a 12-hour clock: A, M and P are scaled to {small}/45 and lifted by 22/45 of the em, '
               'the space is 3 px wide at 45 px, hinting and kerning are removed. Every other character looks as in Arvo Bold.')
LICENCE = ('This Font Software is licensed under the SIL Open Font License, Version 1.1. The licence text goes with this '
           'font in a file of its own.')


def names_of(small):
    """(family name, PostScript name, which is the file name too) of the font with AM/PM at `small` px."""
    size = '' if small == SMALL else str(small)
    return ('Sky Clock ' + size).strip(), f'SkyClock{size}-Bold'


def target_of(small=SMALL):
    return here / 'fonts' / f'{names_of(small)[1]}.ttf'


def set_names(font, small):
    """New name records. Only Arvo's copyright line is kept from the old ones."""
    table = font['name']
    copyright_line = table.getName(0, 3, 1, 0x409).toUnicode()
    table.names = []
    family, postscript = names_of(small)
    for name_id, text in ((0, copyright_line), (1, family), (2, 'Bold'), (3, f'{family} Bold 1.000'), (4, f'{family} Bold'),
                          (5, 'Version 1.000'), (6, postscript), (10, DESCRIPTION.format(small=small)), (13, LICENCE)):
        table.setName(text, name_id, 3, 1, 0x409)


def make(source=SOURCE, target=None, small=SMALL):
    """Writes the clock font with AM/PM at `small` px made from `source` into `target` (default: its file next to this
    script)."""
    target = target or target_of(small)
    font = TTFont(source, recalcTimestamp=False)     # (a new timestamp would give other bytes every time)
    units, cmap, glyf = font['head'].unitsPerEm, font.getBestCmap(), font['glyf']
    letters = [cmap[ord(c)] for c in LETTERS]
    changed = letters + [cmap[ord(' ')]]

    # A glyph built from one of the changed ones (the accented A) keeps the full-size letter: give it its own outline first.
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.isComposite() and any(part.glyphName in changed for part in glyph.components):
            outline = DecomposingRecordingPen(font.getGlyphSet())
            font.getGlyphSet()[name].draw(outline)
            pen = TTGlyphPen(None)
            outline.replay(pen)
            glyf[name] = pen.glyph()

    ratio, lift = small / BIG, round(LIFT * units / BIG)
    made = {}
    for name in letters:
        pen = TTGlyphPen(None)
        font.getGlyphSet()[name].draw(TransformPen(pen, (ratio, 0, 0, ratio, 0, lift)))
        made[name] = pen.glyph()
    for name, glyph in made.items():
        glyph.recalcBounds(glyf)
        glyf[name] = glyph
        font['hmtx'][name] = (round(font['hmtx'][name][0] * ratio), glyph.xMin)
    font['hmtx'][cmap[ord(' ')]] = (round(SPACE * units / BIG), 0)

    for name in font.getGlyphOrder():
        glyf[name].removeHinting()
    for tag in DROPPED:
        if tag in font:
            del font[tag]
    maxp = font['maxp']
    maxp.maxZones = 1
    maxp.maxTwilightPoints = maxp.maxStorage = maxp.maxFunctionDefs = maxp.maxInstructionDefs = 0
    maxp.maxStackElements = maxp.maxSizeOfInstructions = 0
    set_names(font, small)
    font.save(target)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source', default=str(SOURCE), help='Arvo Bold (default: the one next to this script)')
    parser.add_argument('--small', type=int, default=SMALL, help='the size of AM/PM in px (default: 14; the other file has 11)')
    parser.add_argument('--out', help='the file to write (default: generator/fonts/SkyClock-Bold.ttf, or SkyClock11-Bold.ttf)')
    args = parser.parse_args(argv)
    out = Path(args.out) if args.out else target_of(args.small)
    make(args.source, out, args.small)
    print(f'{out}: {out.stat().st_size} bytes')


if __name__ == '__main__':
    main()
