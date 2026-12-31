#!/usr/bin/env python3
"""The CI file (.github/workflows/tests.yml) and the website: what is tested is what goes live, and only the publish job
may write. The file is read as text (no YAML library is needed here), job by job.
  C1 the whole file is read-only; the tests job asks for nothing more
  C2 the website folder is made once, the tests run on that folder, and that folder is what is uploaded
  C3 a second job publishes it: only for a push to main, only after the tests, with the write permissions on that job alone,
     and it runs no code of the repository
  C4 the tests job installs Node and the pinned Playwright with its Chromium, so the browser test runs; every action is
     pinned to a major version, as the file does it

Usage: python3 tests/test_workflow.py
"""
import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEXT = (HERE.parent / '.github' / 'workflows' / 'tests.yml').read_text(encoding='utf-8')
CODE = '\n'.join(line for line in TEXT.splitlines() if not line.lstrip().startswith('#'))
ONLY_MAIN = "if: github.event_name == 'push' && github.ref == 'refs/heads/main'"
FOLDER = '${{ runner.temp }}/website'


def jobs():
    body = CODE.split('\njobs:\n', 1)[1]
    parts = re.split(r'^  ([a-z][a-z0-9-]*):\n', body, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def steps(job):
    return re.split(r'^      - ', job.split('\n    steps:\n', 1)[1], flags=re.M)[1:]


class Workflow(unittest.TestCase):
    def test_c1_read_only(self):
        top = CODE.split('\njobs:\n', 1)[0]
        self.assertIn('\npermissions:\n  contents: read\n', top + '\n')
        self.assertEqual(CODE.count('permissions:'), 2)
        self.assertNotIn('permissions:', jobs()['tests'])
        self.assertNotIn(': write', top + jobs()['tests'])
        self.assertNotIn('secrets.', CODE)
        self.assertNotIn('pull_request_target', CODE)
        self.assertIn('so the job gets no token that can write, and it uses no secret', TEXT)

    def test_c2_made_once_tested_and_uploaded(self):
        all_steps = steps(jobs()['tests'])
        made = [i for i, step in enumerate(all_steps) if 'generator/website.py' in step]
        tested = [i for i, step in enumerate(all_steps) if 'sh tests/run.sh all' in step]
        uploaded = [i for i, step in enumerate(all_steps) if 'actions/upload-pages-artifact@' in step]
        self.assertEqual((len(made), len(tested), len(uploaded)), (1, 1, 1))
        self.assertLess(made[0], tested[0])
        self.assertLess(tested[0], uploaded[0])
        self.assertIn('--out "$RUNNER_TEMP/website"', all_steps[made[0]])
        self.assertIn(f'SKY_SITE: {FOLDER}\n', all_steps[tested[0]])
        self.assertIn(f'path: {FOLDER}\n', all_steps[uploaded[0]])
        self.assertIn(ONLY_MAIN, all_steps[uploaded[0]])
        self.assertNotIn('continue-on-error', CODE)
        self.assertNotIn('always()', CODE)

    def test_c3_the_publish_job(self):
        self.assertEqual(sorted(jobs()), ['publish', 'tests'])
        publish = jobs()['publish']
        self.assertIn('\n    needs: tests\n', '\n' + publish)
        self.assertIn(f'\n    {ONLY_MAIN}\n', '\n' + publish)
        granted = re.search(r'^    permissions:\n((?:      .*\n)+)', publish, re.M).group(1).split('\n')
        self.assertEqual(sorted(line.strip() for line in granted if line.strip()), ['id-token: write', 'pages: write'])
        self.assertIn('name: github-pages', publish)
        self.assertEqual(len(steps(publish)), 1)
        self.assertIn('uses: actions/deploy-pages@', steps(publish)[0])
        self.assertNotIn('run:', publish)
        self.assertNotIn('checkout', publish)

    def test_c4_node_playwright_and_the_pins(self):
        tests = jobs()['tests']
        self.assertIn('actions/setup-node@', tests)
        self.assertIn('npm ci\n', tests)
        self.assertIn('npx playwright install --with-deps chromium', tests)
        self.assertIn('working-directory: smalltv-sky-themes/tests/web', tests)
        package = json.loads((HERE / 'web' / 'package.json').read_text(encoding='utf-8'))
        self.assertRegex(package['devDependencies']['playwright'], r'^\d+\.\d+\.\d+$')
        lock = json.loads((HERE / 'web' / 'package-lock.json').read_text(encoding='utf-8'))
        self.assertEqual(lock['packages']['node_modules/playwright']['version'], package['devDependencies']['playwright'])
        used = re.findall(r'uses: (\S+)', CODE)
        self.assertTrue(used)
        for action in used:
            self.assertRegex(action, r'^actions/[a-z-]+@v\d+$')


if __name__ == '__main__':
    unittest.main(verbosity=2)
