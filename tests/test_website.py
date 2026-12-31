#!/usr/bin/env python3
"""Does generator/website.py make the website folder that the page needs, and nothing else?

Needs SMALLTV_MOD (a checkout of smalltv-mod that allows 40 layers), Pillow and a C++ compiler. Builds into temporary folders.
With SKY_SITE (a website folder made before, as CI does) that folder is the one checked, and it is not written to.
  W1 the command runs to its end; a second run gives the same files with the same bytes (also as SKY_SITE, when given)
  W2 every file the page names is in the folder, no file is there that nothing names, and every name is relative
  W3 every file but index.html has a hash of its content in its path, so a page never gets the parts of another version
  W4 the list: the 16 kinds of build.py --all-kinds with their names, sizes and SHA-256, and what each is made from
  W5 the two ready-made packages are those of packages/; no other package is there; no kind is stored whole but these two
  W6 no private path and no place
  W7 the 16 preview pictures: each is its own kind, drawn by the firmware's renderer with one weather (the values are typed
     here, apart from the command's); the text alternative says what is in it
  W8 the page: the content security policy, the choices, the sentence and the two files without JavaScript, the install
     steps with the controls that README.md names, the note about °F and inch in one place, the licences
  W9 a wrong call stops with a message and writes nothing
The page itself is tested in a browser by tests/web/test_page.cjs, the assembly by tests/web/test_assemble.mjs.

Usage: python3 tests/test_website.py
"""
import hashlib
import io
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import package_lib  # noqa: E402
import test_build  # noqa: E402  (its run() builds once per name into a temporary folder)
import test_privacy  # noqa: E402

COMMAND = ROOT / 'generator' / 'website.py'
MOD = test_build.MOD
GIVEN = os.environ.get('SKY_SITE')
THEMES = {'sky-hills': 'Sky Hills', 'sky-city': 'Sky City'}
KINDS = list(itertools.product(THEMES, (24, 12), ('celsius', 'fahrenheit'), ('mm', 'inch')))

_TEMP = tempfile.TemporaryDirectory()
_RUNS = {}


def stem(theme, clock, temperature, rain):
    return theme + ('-12h' if clock == 12 else '') + ('-fahrenheit' if temperature == 'fahrenheit' else '') + (
        '-inch' if rain == 'inch' else '')


def website(name, *arguments, mod=MOD):
    """Runs website.py (once per name): (exit code, output, folder, seconds)."""
    if name not in _RUNS:
        out = Path(_TEMP.name) / name
        env = {k: v for k, v in os.environ.items() if k != 'SMALLTV_MOD'}
        if mod:
            env['SMALLTV_MOD'] = mod
        start = time.monotonic()
        done = subprocess.run([sys.executable, '-W', 'ignore', str(COMMAND), '--out', str(out), *arguments],
                              capture_output=True, text=True, env=env)
        _RUNS[name] = (done.returncode, done.stdout + done.stderr, out, time.monotonic() - start)
    return _RUNS[name]


def tree(folder):
    """{relative path: bytes} of every file in a folder."""
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in sorted(Path(folder).rglob('*')) if path.is_file()}


class Page(HTMLParser):
    """The tags of a page, and every address in an href, src or data-list attribute."""

    def __init__(self, text):
        super().__init__()
        self.tags, self.addresses, self.text, self.noscript, self._inside = [], [], [], [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == 'noscript':
            self._inside.append(tag)
        if self._inside:
            self.noscript.append((tag, attrs))
        for name in ('href', 'src', 'data-list', 'poster', 'srcset', 'action'):
            if name in attrs:
                self.addresses.append((tag, name, attrs[name]))

    def handle_endtag(self, tag):
        if tag == 'noscript':
            self._inside.pop()

    def handle_data(self, data):
        self.text.append(data)


@unittest.skipUnless(MOD, 'needs SMALLTV_MOD (a checkout of smalltv-mod)')
class Website(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if GIVEN:
            cls.site = Path(GIVEN)
        else:
            code, output, cls.site, seconds = website('first')
            assert code == 0, output[-2000:]
            print(f'\nwebsite.py took {seconds:.0f} s', flush=True)
        cls.files = tree(cls.site)
        cls.index = cls.files.get('index.html', b'').decode('utf-8')
        cls.page = Page(cls.index)

    def the_list(self):
        names = [name for name in self.files if name.endswith('/list.json')]
        self.assertEqual(len(names), 1, names)
        return json.loads(self.files[names[0]])

    def kinds(self):
        return {entry['name']: entry for entry in self.the_list()['kinds']}

    def every_kind(self):
        code, output, out = test_build.run('website-all-kinds', '--all-kinds')
        self.assertEqual(code, 0, output[-1500:])
        return out / 'packages'

    def test_w1_the_same_files_twice(self):
        code, output, two, _ = website('second')
        self.assertEqual(code, 0, output[-2000:])
        self.assertEqual(output.strip().splitlines()[-1], 'sky website done')
        again = tree(two)
        self.assertEqual(sorted(again), sorted(self.files))
        self.assertEqual([name for name in self.files if self.files[name] != again[name]], [])

    def named(self):
        """Every address that the page, its script and its list name: [(where, address)]."""
        out = [('index.html', address) for tag, name, address in self.page.addresses]
        for path, data in self.files.items():
            if path.endswith(('.js', '.mjs')):
                folder = path.rsplit('/', 1)[0]
                for address in re.findall(r'^import\s[^\'"]*[\'"]([^\'"]+)[\'"]', data.decode('utf-8'), re.M):
                    out.append((path, f'{folder}/{address[2:]}' if address.startswith('./') else address))
            if path.endswith('.css'):
                text = data.decode('utf-8')
                out += [(path, address) for address in re.findall(r'url\(\s*[\'"]?([^\'")]+)', text)]
                self.assertNotIn('@import', text, path)
        for entry in self.the_list()['kinds']:
            out.append(('list.json', entry['base']))
            out.append(('list.json', entry['picture']))
            out += [('list.json', part['url']) for part in entry['parts']]
        return out

    def test_w2_every_named_file_and_no_other(self):
        present = set(self.files)
        named = set()
        for where, address in self.named():
            if where == 'index.html' and (address.startswith('#') or address.startswith('https://')):
                continue
            self.assertFalse(address.startswith(('/', '.')) or ':' in address or '?' in address, f'{where}: {address}')
            self.assertIn(address, present, f'{where} names a file that is not in the folder')
            named.add(address)
        self.assertEqual(sorted(present - named - {'index.html'}), [], 'files that nothing names')

    def test_w2_outside_addresses_are_links_only(self):
        for tag, name, address in self.page.addresses:
            if '//' in address:
                self.assertEqual((tag, name), ('a', 'href'), address)
                self.assertTrue(address.startswith('https://'), address)

    def test_w3_a_hash_of_the_content_in_every_path(self):
        code_folders = set()
        for path, data in self.files.items():
            if path == 'index.html':
                continue
            parts = path.split('/')
            self.assertEqual(len(parts), 3, path)
            if parts[0] == 'f':
                self.assertEqual(parts[1], hashlib.sha256(data).hexdigest()[:12], path)
            else:
                self.assertEqual(parts[0], 'c', path)
                code_folders.add(parts[1])
        self.assertEqual(len(code_folders), 1)
        together = hashlib.sha256()
        for path in sorted(path for path in self.files if path.startswith('c/')):
            name, data = path.rsplit('/', 1)[1], self.files[path]
            together.update(f'{name}\0{len(data)}\0'.encode() + data)
        self.assertEqual(code_folders, {together.hexdigest()[:12]})
        for source in (ROOT / 'web').iterdir():
            if source.suffix in ('.js', '.mjs', '.css'):
                self.assertIn(source.read_bytes(), [data for path, data in self.files.items() if path.endswith('/' + source.name)],
                              f'{source.name} in the folder is web/{source.name}, unchanged')

    def test_w4_the_list(self):
        packages = self.every_kind()
        entries = self.the_list()['kinds']
        self.assertEqual(len(entries), 16)
        self.assertEqual([entry['name'] for entry in entries], [f'{stem(*kind)}.stheme' for kind in KINDS])
        for kind, entry in zip(KINDS, entries):
            self.assertEqual((entry['theme'], entry['clock'], entry['temperature'], entry['rain']), kind)
            data = (packages / entry['name']).read_bytes()
            self.assertEqual((entry['size'], entry['sha256']), (len(data), hashlib.sha256(data).hexdigest()), entry['name'])
            self.assertEqual(entry['base'].rsplit('/', 1)[1], f'{kind[0]}.stheme')
            # the parts are the files of this kind that differ from its base, and nothing more
            base = dict(package_lib.read_package(self.files[entry['base']]))
            whole = dict(package_lib.read_package(data))
            differs = sorted(path for path in whole if whole[path] != base.get(path))
            self.assertEqual(sorted(part['path'] for part in entry['parts']), differs, entry['name'])
            for part in entry['parts']:
                self.assertEqual(self.files[part['url']], whole[part['path']], f'{entry["name"]}: {part["path"]}')

    def test_w4_the_standard_kinds_are_the_base_itself(self):
        for theme in THEMES:
            self.assertEqual(self.kinds()[f'{theme}.stheme']['parts'], [])

    def test_w5_only_the_two_standard_packages(self):
        packages = {path: data for path, data in self.files.items() if data[:4] == b'STH1'}
        self.assertEqual(sorted(path.rsplit('/', 1)[1] for path in packages), ['sky-city.stheme', 'sky-hills.stheme'])
        for path, data in packages.items():
            self.assertEqual(data, (ROOT / 'packages' / path.rsplit('/', 1)[1]).read_bytes(), path)

    def test_w6_no_private_path_and_no_place(self):
        private = [str(ROOT), str(Path.home()) + '/', tempfile.gettempdir() + '/', '/home/', 'file://', str(Path(MOD).resolve())]
        place = re.compile(rb'(?:latitude|longitude)=-?[0-9]')
        for path, data in self.files.items():
            for text in private:
                self.assertNotIn(text.encode(), data, path)
            self.assertIsNone(place.search(data), path)
            self.assertIsNone(test_privacy.PATTERN.search(data.decode('utf-8', errors='replace')), path)

    def test_w7_the_pictures(self):
        from PIL import Image, ImageChops
        import render_lib
        packages = self.every_kind()
        seen = {}
        for kind in KINDS:
            theme, clock, temperature, rain = kind
            entry = self.kinds()[f'{stem(*kind)}.stheme']
            picture = Image.open(io.BytesIO(self.files[entry['picture']])).convert('RGB')
            self.assertEqual(picture.size, (240, 240))
            # One weather: rain showers by day. 22 °C is 71.6 °F, 24/14 °C is 75.2/57.2 °F, 2.5 mm is 0.098 inch.
            temp, hi, lo = (22, 24, 14) if temperature == 'celsius' else (71.6, 75.2, 57.2)
            values = render_lib.weather(81, True, temp=temp, hi=hi, lo=lo, sun=600, mid=30)
            values['w.rain'] = '2.5' if rain == 'mm' else '0.098'
            if (temperature, rain) != ('celsius', 'mm'):
                values['d.temp'] = values.pop('w.temp')
                values['d.age'] = '3'
            want = render_lib.shoot(packages / f'{stem(*kind)}.stheme', '2026-11-24T10:08:00', values)
            self.assertIsNone(ImageChops.difference(picture, want).getbbox(), f'{entry["name"]}: the picture')
            seen.setdefault(picture.tobytes(), []).append(entry['name'])
        self.assertEqual([names for names in seen.values() if len(names) > 1], [], 'kinds with the same picture')

    def test_w7_the_text_alternative(self):
        for kind in KINDS:
            theme, clock, temperature, rain = kind
            alt = self.kinds()[f'{stem(*kind)}.stheme']['alt']
            wanted = [THEMES[theme], 'rain showers', '10:08 AM' if clock == 12 else '10:08',
                      '72 °F' if temperature == 'fahrenheit' else '22 °C',
                      'high 75, low 57' if temperature == 'fahrenheit' else 'high 24, low 14',
                      '0.10 inch' if rain == 'inch' else '2.5 mm']
            for text in wanted:
                self.assertIn(text, alt)
            if clock == 24:
                self.assertNotIn('AM', alt)

    def tag(self, element, /, **attributes):
        return [attrs for tag, attrs in self.page.tags
                if tag == element and all(attrs.get(k.replace('_', '-')) == v for k, v in attributes.items())]

    def test_w8_the_content_security_policy(self):
        policies = self.tag('meta', http_equiv='Content-Security-Policy')
        self.assertEqual(len(policies), 1)
        rules = dict(rule.strip().split(' ', 1) for rule in policies[0]['content'].split(';') if rule.strip())
        self.assertEqual(rules, {'default-src': "'none'", 'script-src': "'self'", 'style-src': "'self'", 'img-src': "'self'",
                                 'connect-src': "'self'", 'base-uri': "'none'", 'form-action': "'none'"})
        # the policy stands before anything it has to guard
        first_load = min(self.index.index(mark) for mark in ('<link', '<script', '<img') if mark in self.index)
        self.assertLess(self.index.index('Content-Security-Policy'), first_load)
        self.assertNotRegex(self.index, r'\son[a-z]+=|\sstyle=|<style')
        for attrs in self.tag('script'):
            self.assertIn('src', attrs)

    def test_w8_the_choices(self):
        radios = self.tag('input', type='radio')
        self.assertEqual(sorted((attrs['name'], attrs['value'], 'checked' in attrs) for attrs in radios), sorted([
            ('theme', 'sky-hills', True), ('theme', 'sky-city', False), ('clock', '24', True), ('clock', '12', False),
            ('temperature', 'celsius', True), ('temperature', 'fahrenheit', False), ('rain', 'mm', True), ('rain', 'inch', False)]))
        self.assertEqual(len(self.tag('fieldset')), 4)
        self.assertEqual(len(self.tag('legend')), 4)

    def test_w8_without_javascript(self):
        links = {attrs['href'].rsplit('/', 1)[1]: attrs for tag, attrs in self.page.noscript if tag == 'a' and attrs['href'].endswith('.stheme')}
        self.assertEqual(sorted(links), ['sky-city.stheme', 'sky-hills.stheme'])
        for name, attrs in links.items():
            self.assertIn('download', attrs)
            self.assertEqual(attrs['href'], self.kinds()[name]['base'])

    def test_w8_the_install_steps_say_what_the_readme_says(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        install = readme.split('\n## Install\n')[1].split('\n## ')[0]
        controls = set(re.findall(r'\*\*([^*]+)\*\*', install)) - {'one'}
        self.assertLessEqual({'Display', 'Install .stheme', 'Use theme', 'Device location', 'Timezone'}, controls)
        page = ' '.join(''.join(self.page.text).split())
        for control in sorted(controls):
            if control.endswith('?') or control in ('mm',):
                continue
            self.assertIn(control, page, control)
        for fact in ('3.19.0 or newer', '"lean"', 'room for one', 'Remove', 'tick'):
            self.assertIn(fact, page)
        self.assertTrue(any(attrs['href'].startswith('https://github.com/sanerdemirel/smalltv-sky-themes') for attrs in self.tag('a')))

    def test_w8_the_note_about_the_untested_units_is_in_one_place(self):
        self.assertEqual(self.index.count('id="untested"'), 1)
        self.assertEqual(len(re.findall(r'real TV', self.index)), 1)
        note = [attrs for tag, attrs in self.page.tags if attrs.get('id') == 'untested']
        self.assertIn('hidden', note[0])

    def test_w8_the_page_has_no_long_dash_and_names_its_language(self):
        self.assertNotIn('\u2014', self.index)
        self.assertNotIn('\u2013', self.index)
        self.assertEqual(self.tag('html')[0].get('lang'), 'en')
        self.assertTrue(self.tag('meta', name='viewport'))

    def test_w8_the_credits_and_the_licences(self):
        page = ' '.join(''.join(self.page.text).split())
        for text in ('Open-Meteo', 'Arvo Bold', 'Anton Koovit', 'SIL Open Font License', 'CC BY-NC 4.0', 'CC BY 4.0', 'Sky Clock'):
            self.assertIn(text, page)
        for name, source in (('OFL-arvo.txt', ROOT / 'generator' / 'fonts' / 'OFL-arvo.txt'), ('LICENSE.txt', ROOT / 'LICENSE')):
            links = [attrs['href'] for attrs in self.tag('a') if attrs['href'].endswith('/' + name)]
            self.assertEqual(len(links), 1, name)
            self.assertEqual(self.files[links[0]], source.read_bytes())


class WrongCalls(unittest.TestCase):
    def stops(self, name, needle, mod):
        code, output, out, _ = website(name, mod=mod)
        self.assertNotEqual(code, 0, output[-800:])
        self.assertIn(needle, output)
        self.assertFalse(out.exists(), 'something was written')

    def test_w9_no_checkout(self):
        self.stops('no-mod', 'SMALLTV_MOD', '')

    def test_w9_a_wrong_checkout(self):
        self.stops('wrong-mod', 'smalltv_theme.py', _TEMP.name)

    def test_w9_a_folder_that_is_not_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'old.txt').write_text('from another version\n', encoding='utf-8')
            done = subprocess.run([sys.executable, str(COMMAND), '--out', folder], capture_output=True, text=True,
                                  env=dict(os.environ, SMALLTV_MOD=MOD or str(ROOT)))
            self.assertNotEqual(done.returncode, 0)
            self.assertIn('not empty', done.stderr)
            self.assertEqual([path.name for path in Path(folder).iterdir()], ['old.txt'])

    def test_w9_without_out(self):
        done = subprocess.run([sys.executable, str(COMMAND)], capture_output=True, text=True)
        self.assertNotEqual(done.returncode, 0)
        self.assertIn('--out', done.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
