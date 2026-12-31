#!/usr/bin/env python3
"""The .gitignore of this repository: it hides what a person who builds or tests here produces, and nothing that belongs to the repository.

What a person makes: Python's caches, a virtual environment (.venv or venv), the folder of `generator/build.py --out DIR` (out, build or
dist), a package with a place of your own (any .stheme outside packages/, also one in a folder of packages/), the folders of a PlatformIO or an
editor. The two packages in packages/, the theme folders, the pictures and the sources must stay visible to git.

Usage: python3 tests/test_gitignore.py     (needs git)
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

HIDDEN = ['generator/__pycache__/make_assets.cpython-312.pyc', 'tests/__pycache__/x.pyc', 'tools/other.pyc', '.venv/bin/python', 'venv/bin/python',
          'out/packages/sky-hills.stheme', 'out/sky-city/theme.json', 'build/sky-city/theme.json', 'dist/sky-hills.stheme',
          'my-sky-hills.stheme', 'tools/my-sky-city.stheme', 'sky-hills-paris.stheme', 'packages/mine/sky-hills.stheme',
          '.pio/libdeps/x', '.DS_Store', '.idea/workspace.xml',
          '.vscode/settings.json', 'sky_themes.egg-info/PKG-INFO', 'tests/web/node_modules/playwright/index.js']
VISIBLE = ['packages/sky-hills.stheme', 'packages/sky-city.stheme',
           'sky-hills/theme.json', 'sky-city/images/windows.png', 'sky-city/images/strip.png',
           'generator/build.py', 'generator/art/moon/000.png', 'pictures/sky-city/clear-night.gif', 'README.md', 'TECHNICAL.md', 'LICENSE', 'requirements.txt',
           'tests/run.sh', 'tests/reference/files.json', 'generator/make_assets.py', '.github/workflows/tests.yml', '.gitignore',
           'generator/website.py', 'web/index.html', 'web/app.js', 'web/assemble.mjs', 'web/style.css', 'web/icon.svg',
           'tests/web/package.json', 'tests/web/package-lock.json', 'tests/web/test_page.cjs', 'tests/web/test_assemble.mjs']


class Ignore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        shutil.copyfile(ROOT / '.gitignore', Path(cls.temp.name) / '.gitignore')
        subprocess.run(['git', 'init', '-q'], cwd=cls.temp.name, check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def ignored(self, path):
        done = subprocess.run(['git', 'check-ignore', '-q', '--no-index', path], cwd=self.temp.name)
        return done.returncode == 0

    def test_what_a_builder_makes_is_hidden(self):
        for path in HIDDEN:
            with self.subTest(path):
                self.assertTrue(self.ignored(path), f'{path} should be ignored')

    def test_what_belongs_to_the_repository_stays_visible(self):
        for path in VISIBLE:
            with self.subTest(path):
                self.assertFalse(self.ignored(path), f'{path} must not be ignored')

    def test_the_ignore_file_is_in_the_repository_itself(self):
        self.assertTrue((ROOT / '.gitignore').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
