#!/usr/bin/env python3
"""No precise place anywhere in the repository.

The example place is London with ONE decimal (51.5 and -0.1). A latitude or a longitude with two or more decimals names
a street, so no text file may hold one after `latitude=`, `longitude=`, `"latitude":`, `--lat` or `--lon`. Binary files and the
two licence texts are not searched.

Usage: python3 tests/test_privacy.py
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NUMBER = r'-?[0-9]+\.[0-9]{2,}'
PATTERN = re.compile(r'(?:\b(?:latitude|longitude)["\']?\s*[=:]\s*["\']?|--(?:lat|lon)(?:\s+|=|["\']\s*,\s*["\']))' + NUMBER)
BINARY = {'.png', '.gif', '.ttf', '.stheme', '.pyc'}
NOT_SEARCHED = {'LICENSE', 'OFL-arvo.txt'}
SKIPPED_FOLDERS = {'.git', '__pycache__', '.pio', 'node_modules'}


def find(root=ROOT):
    out = []
    for path in sorted(Path(root).rglob('*')):
        relative = path.relative_to(root)
        if not path.is_file() or set(relative.parts) & SKIPPED_FOLDERS or path.suffix in BINARY or path.name in NOT_SEARCHED:
            continue
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if PATTERN.search(line):
                out.append(f'{relative.as_posix()}:{number}: {line.strip()[:140]}')
    return out


class Privacy(unittest.TestCase):
    def test_no_precise_place_in_the_repository(self):
        found = find()
        self.assertEqual(found, [], f'{len(found)} precise place(s):\n' + '\n'.join(found))

    def test_no_coordinates_of_real_cities_with_four_decimals(self):
        """Tests that need numbers with four decimals (the builds with a place of your own test the longest ones) use made-up ones:
        none of them is the well-known coordinate of a real city. The numbers below are written from parts, so this file is clean itself."""
        real = [a + '.' + b for a, b in (('51', '5074'), ('0', '1278'), ('48', '8566'), ('2', '3522'), ('33', '8688'), ('151', '2093'),
                                          ('40', '7128'), ('74', '0060'), ('35', '6762'), ('139', '6503'), ('52', '5200'), ('13', '4050'))]
        found = []
        for path in sorted(ROOT.rglob('*')):
            relative = path.relative_to(ROOT)
            if not path.is_file() or set(relative.parts) & SKIPPED_FOLDERS or path.suffix in BINARY or path.name in NOT_SEARCHED:
                continue
            for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                for text in real:
                    if re.search(r'(?<![0-9.])' + re.escape(text) + r'(?![0-9])', line):
                        found.append(f'{relative.as_posix()}:{number}: {text}')
        self.assertEqual(found, [], f'{len(found)} coordinate(s) of real cities:\n' + '\n'.join(found))

    def test_the_pattern_finds_what_it_should(self):
        # the samples are written from parts, so this file is clean itself
        number = '48' + '.' + '8566'
        for text in (f'http://x/?latitude={number}&longitude=1', f'"longitude": {number}', f'--lat {number}', f'--lon={number}',
                     f"run('--lat', '{number}')", f'latitude = {number}'):
            self.assertTrue(PATTERN.search(text), text)

    def test_the_pattern_leaves_the_example_alone(self):
        for text in ('latitude=51.5&longitude=-0.1', '--lat 48.9 --lon 2.4', 'latitude=0&longitude=0', 'version 1.0.0', 'DEFAULT_LATITUDE = "51.5"',
                     'rounded to 4 decimals', 'a latitude from -90 to 90'):
            self.assertIsNone(PATTERN.search(text), text)

    def test_the_two_texts_may_name_two_decimals_but_not_a_place(self):
        """TECHNICAL.md says what the TV sends (2 decimals: -90.00 and -180.00) without a place after latitude= or longitude=; a
        precise place in README.md or TECHNICAL.md would be found."""
        for name in ('README.md', 'TECHNICAL.md'):
            text = (ROOT / name).read_text(encoding='utf-8')
            self.assertIsNone(PATTERN.search(text), name)
        self.assertIn('-90.00', (ROOT / 'TECHNICAL.md').read_text(encoding='utf-8'))
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'README.md').write_text('latitude=%s.%s\n' % (12, 34), encoding='utf-8')
            (Path(folder) / 'TECHNICAL.md').write_text('--lat %s.%s\n' % (12, 3456), encoding='utf-8')
            self.assertEqual(sorted(line.split(':')[0] for line in find(folder)), ['README.md', 'TECHNICAL.md'])

    def test_the_packages_of_npm_are_not_searched(self):
        """`npm ci` in tests/web puts other people's files there (.gitignore keeps them out of the repository)."""
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'tests' / 'web' / 'node_modules').mkdir(parents=True)
            (Path(folder) / 'tests' / 'web' / 'node_modules' / 'a.js').write_text('latitude=%s.%s\n' % (12, 3456), encoding='utf-8')
            self.assertEqual(find(folder), [])

    def test_it_finds_a_hit_in_a_folder(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'a.md').write_text('x\nlatitude=%s.%s\n' % (12, 3456), encoding='utf-8')
            (Path(folder) / 'b.md').write_text('latitude=12.3\n', encoding='utf-8')
            self.assertEqual(find(folder), ['a.md:2: latitude=%s.%s' % (12, 3456)])


if __name__ == '__main__':
    unittest.main(verbosity=2)
