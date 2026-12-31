#!/usr/bin/env python3
"""tests/run.sh and the tests of the website: what is missing is said with a SKIPPED line, never passed over, and in CI a
skip is a failure. tests/run.sh is copied next to small stand-ins for the command and the three tests, so this is quick and
runs none of them for real.
  T1 without SMALLTV_MOD: a SKIPPED line naming all three; in CI an error
  T2 without Node: the folder and its Python test run, the two others are named as SKIPPED; in CI an error
  T3 without Playwright's browser: the page test is named as SKIPPED; in CI an error
  T4 with everything: all three run; a folder is made, or the one of SKY_SITE is tested; a failing test fails run.sh
  T5 the mode "all" has the website tests
  T6 the memory check gets all four packages: the 12-hour ones are built for it in a temporary folder

Usage: python3 tests/test_run_sh.py     (T3 and T4 need node and Playwright; without them they are skipped, in CI they fail)
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CI = os.environ.get('CI') == 'true'
NODE = shutil.which('node')


def has_browser():
    if not NODE:
        return False
    launch = "require('playwright').chromium.launch().then((b) => b.close()).catch(() => process.exit(1))"
    return subprocess.run([NODE, '-e', launch], cwd=HERE / 'web', capture_output=True).returncode == 0


BROWSER = has_browser()

PY_STAND_IN = """import os, sys
print('ran %s' % os.path.basename(__file__), 'SKY_SITE=' + os.environ.get('SKY_SITE', ''))
"""
WEBSITE_STAND_IN = """import os, sys
os.makedirs(sys.argv[sys.argv.index('--out') + 1])
print('ran website.py')
"""
BUILD_STAND_IN = """import pathlib, sys
assert sys.argv[1:3] == ['--clock', '12'], sys.argv
packages = pathlib.Path(sys.argv[sys.argv.index('--out') + 1]) / 'packages'
packages.mkdir(parents=True)
for theme in ('sky-hills', 'sky-city'):
    (packages / ('%s-12h.stheme' % theme)).write_text('x')
"""
JS_STAND_IN = """const { test } = require('node:test');
test('stand-in', () => { if (process.env.STAND_IN_FAILS === '%s') throw new Error('it fails'); });
console.log('ran %s', 'SKY_SITE=' + process.env.SKY_SITE, 'SKY_KINDS=' + Boolean(process.env.SKY_KINDS));
"""


class RunSh(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.top = Path(temp.name) / 'sky'
        (self.top / 'tests' / 'web').mkdir(parents=True)
        (self.top / 'generator').mkdir()
        shutil.copyfile(HERE / 'run.sh', self.top / 'tests' / 'run.sh')
        (self.top / 'generator' / 'website.py').write_text(WEBSITE_STAND_IN)
        (self.top / 'generator' / 'build.py').write_text("print('ran build.py')\n")
        (self.top / 'tests' / 'test_website.py').write_text(PY_STAND_IN)
        for name in ('test_assemble.mjs', 'test_page.cjs'):
            text = JS_STAND_IN % (name, name)
            if name.endswith('.mjs'):
                text = text.replace("const { test } = require('node:test');", "import { test } from 'node:test';")
            (self.top / 'tests' / 'web' / name).write_text(text)
        # Playwright as this repository finds it, so that the stand-in tree finds the same one
        modules = HERE / 'web' / 'node_modules'
        if modules.is_dir():
            (self.top / 'tests' / 'web' / 'node_modules').symlink_to(modules)

    def run_sh(self, mode='web', node=True, ci=False, mod=True, **more):
        env = {k: v for k, v in os.environ.items() if k not in ('CI', 'SMALLTV_MOD', 'SKY_SITE', 'SKY_NODE', 'NODE_TEST_CONTEXT')}
        if not node:
            env['SKY_NODE'] = 'no-such-node'
        if mod:
            env['SMALLTV_MOD'] = str(self.top.parent)
        if ci:
            env['CI'] = 'true'
        env.update(more)
        done = subprocess.run(['sh', str(self.top / 'tests' / 'run.sh'), mode], capture_output=True, text=True, env=env)
        return done.returncode, done.stdout + done.stderr

    def test_t1_without_the_firmware(self):
        code, output = self.run_sh(mod=False)
        self.assertEqual(code, 0, output)
        self.assertIn('SKIPPED test_website, test_assemble and test_page: they need SMALLTV_MOD', output)
        self.assertNotIn('ran ', output)

    def test_t1_without_the_firmware_in_ci(self):
        code, output = self.run_sh(mod=False, ci=True)
        self.assertNotEqual(code, 0, output)
        self.assertIn('SKIPPED test_website', output)
        self.assertNotIn('sky tests done', output)

    def test_t2_without_node(self):
        code, output = self.run_sh(node=False)
        self.assertEqual(code, 0, output)
        self.assertIn('ran website.py', output)
        self.assertIn('ran test_website.py', output)
        self.assertIn('SKIPPED test_assemble and test_page: they need Node', output)

    def test_t2_without_node_in_ci(self):
        code, output = self.run_sh(node=False, ci=True)
        self.assertNotEqual(code, 0, output)
        self.assertIn('SKIPPED test_assemble and test_page', output)
        self.assertNotIn('sky tests done', output)

    def need(self, what, there):
        if not there:
            self.assertFalse(CI, f'in CI {what} must be there')
            self.skipTest(f'needs {what}')

    def test_t3_without_a_browser(self):
        self.need('Node', NODE)
        code, output = self.run_sh(PLAYWRIGHT_BROWSERS_PATH=str(self.top / 'no-browsers'))
        self.assertEqual(code, 0, output)
        self.assertIn('ran test_assemble.mjs', output)
        self.assertIn('SKIPPED test_page: it needs Playwright', output)
        self.assertNotIn('ran test_page.cjs', output)

    def test_t3_without_a_browser_in_ci(self):
        self.need('Node', NODE)
        code, output = self.run_sh(ci=True, PLAYWRIGHT_BROWSERS_PATH=str(self.top / 'no-browsers'))
        self.assertNotEqual(code, 0, output)
        self.assertIn('SKIPPED test_page', output)
        self.assertNotIn('sky tests done', output)

    def test_t4_everything_with_a_folder_of_its_own(self):
        self.need("Playwright's Chromium", BROWSER)
        code, output = self.run_sh(ci=True)
        self.assertEqual(code, 0, output)
        for name in ('website.py', 'test_website.py', 'test_assemble.mjs', 'test_page.cjs'):     # (build.py's lines are not shown)
            self.assertIn(f'ran {name}', output)
        self.assertNotIn('SKIPPED', output)
        self.assertIn('SKY_KINDS=true', output)
        self.assertEqual(output.strip().splitlines()[-1], 'sky tests done (web)')

    def test_t4_the_folder_that_is_given(self):
        self.need("Playwright's Chromium", BROWSER)
        given = self.top.parent / 'given'
        given.mkdir()
        code, output = self.run_sh(SKY_SITE=str(given))
        self.assertEqual(code, 0, output)
        self.assertNotIn('ran website.py', output)
        self.assertEqual(output.count(f'SKY_SITE={given.resolve()}'), 3, output)

    def test_t4_a_failing_test_fails(self):
        self.need("Playwright's Chromium", BROWSER)
        for name in ('test_assemble.mjs', 'test_page.cjs'):
            code, output = self.run_sh(STAND_IN_FAILS=name)
            self.assertNotEqual(code, 0, f'{name}: {output}')
            self.assertNotIn('sky tests done', output)

    def test_t6_the_memory_check_has_all_four(self):
        """The two standard packages from packages/, and the two 12-hour ones, which are built for it in a temporary folder."""
        (self.top / 'generator' / 'build.py').write_text(BUILD_STAND_IN)
        (self.top / 'tests' / 'check_memory.sh').write_text('for p in "$@"; do test -f "$p" && echo "checked $p"; done\n')
        (self.top / 'packages').mkdir()
        for name in ('sky-hills', 'sky-city'):
            (self.top / 'packages' / f'{name}.stheme').write_text('x')
        code, output = self.run_sh('memory')
        self.assertEqual(code, 0, output)
        checked = [line.split()[1] for line in output.splitlines() if line.startswith('checked ')]
        self.assertEqual([name.rsplit('/', 1)[1] for name in checked],
                         ['sky-hills.stheme', 'sky-city.stheme', 'sky-hills-12h.stheme', 'sky-city-12h.stheme'], output)
        self.assertEqual(checked[:2], ['packages/sky-hills.stheme', 'packages/sky-city.stheme'])
        self.assertNotIn(str(self.top), ' '.join(checked[2:]), 'the 12-hour ones are not written into the repository')

    def test_t5_all_has_the_website(self):
        text = (HERE / 'run.sh').read_text(encoding='utf-8')
        self.assertIn('[ "$mode" = web ] || [ "$mode" = all ]', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
