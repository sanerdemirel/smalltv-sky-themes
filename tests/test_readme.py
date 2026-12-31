#!/usr/bin/env python3
"""Every claim of README.md and TECHNICAL.md that a file or the code can check is checked here.

README.md is the short text for people who only want to use the themes. TECHNICAL.md holds everything else. The short text is
checked against the manifests (sky-hills/theme.json, sky-city/theme.json) and not against exact phrases where a number or a
rule can be read from them, so a small rewording does not break a test, and a change of a manifest number does.

README.md
  S1 the shape: short, links to TECHNICAL.md, every relative link and anchor (also into TECHNICAL.md) is real, the pictures exist,
     no FILL_IN, no e-mail address
  S2 the wind: "about 20" and "about 39 km/h" are the numbers of the manifests (19.5 and 39), and wind has nothing to do with the code
  S3 the weather codes: which codes share a picture (drizzle 51-57; rain 61, 63, 66; heavy rain 65, 67 and thunder 95 and up; snow 71,
     73, 77 against 75; showers 80-82; snow showers 85-86), the clouds of the codes 0 to 3, evaluated on the manifests with the
     engine's show rules
  S4 fog and showers: the sky is grey from half of the sky covered by the middle cloud (FOG_MID_HIGH, 50) and blue below it
  S5 the numbers: 10 minutes and one hour (the intervals), the rain of the last 15 minutes (Open-Meteo's step), the stale bar from 30 minutes (or none yet)
  S6 the text on the screen, the colour of the sky, the yellow sky with no data, the lit windows (only the city), the moon phase
  S7 the install steps: the controls they name are on the web page of smalltv-mod (with SMALLTV_MOD), the packages exist
  S8 the privacy lines: plain http, only after the box, about 1 km (2 decimals) as in the firmware
  S9 the update of a theme: switch to another clock, Remove, install the new file, tick the box again (in this order)
  S10 the weather "within a few minutes" may not come while the web page is open: close it; then it comes within about 10 minutes
  S11 the two clocks: all four files are named, the 12-hour one of each theme exists, and the change from one clock to the
     other is switch to another clock, Remove, install the other file, tick the box again (in this order); nothing about the
     size of AM/PM
  S12 the download page is the first way to a file (the first link of the row at the top, above the pictures, and in step 1
     before the Releases page), and °F and inch are named where °C and mm are (the list of what you see, the big number, the
     rain)

TECHNICAL.md
  R1 the URLs (the two that take the place from the TV and the two of a place written in by a build), the byte counts, the 200-byte
     limit; the firmware sends the location with 2 decimals ({lat} counts 6 bytes, {lon} 7); a place written in may have 4 decimals
     (199 bytes at most)
  R2 the layer count, the show rules, the refresh intervals and the requests a day, the wind speeds and the stale-data
     time, read from the built manifests and from generator/layout.py
  R3 the table of fields: every field of the manifests is in it, with its path; w.rain is the sum of the last 15 minutes
  R4 the sizes of the four packages with °C and mm (the text gives them in bytes and in KiB); the 12-hour ones are not in
     packages/: their sizes are recorded here and compared with a build
  R5 every relative link and picture exists
  R6 there is no FILL_IN mark in TECHNICAL.md (a mark would wait for a fact nobody has yet)
  R7 with SMALLTV_MOD: the firmware facts (2 decimals, 6 and 7 bytes, a new look every 5 seconds, the memory numbers) are the ones
     smalltv-mod gives; what the screen shows before the first data is what the engine draws
  R8 the release: 40 layers by default from 3.17.0, which is enough for a package with a place written in; the packages
     that take the place from the TV need the release that has the device location; the clone command and the CI file name the
     same tag
  R16 the place: "Set your place" is short; a place of your own is in a section for older firmware; the privacy sentence says what is
      sent, to whom, how and when; what the screen shows before the box is ticked
  R17 how fast the weather comes after the box is ticked (about 5 seconds, not 10 minutes), and that 1, 2, 4 and 8 minutes are the
      steps after a fetch that really failed
  R9 the layers: Sky Hills 35, Sky City 36; the lit windows are described, with their number, and only for the city
  R10 the memory of a device: the heap and the loop stack measured with Sky City on 3.19.0, and that Sky Hills was not measured
  R11 the storage: each package fits in the 819 KB that are free, both together do not, and the text says to remove one first
  R12 Open-Meteo's limits and licence as read on 10 December 2026; the 168 requests a day are far below them (with OPEN_METEO_ONLINE=1
      the test also reads the two pages of open-meteo.com again)
  R13 commercial use: the one sentence about how to ask, in LICENSE and (in short) in README.md; no e-mail address
  R14 the repository: its name and its owner, and the CI file (.github/workflows/tests.yml) runs the same tests at the same tag, and
      checks out the release before the device location for test_build's B7
  R18 the update of a theme: the same ID, remove first (the two refusals of the TV), the tick is off after every install
  R19 the moon of time.moon: up to 0.75 days early or 0.4 days late, a picture of eight
  R20 the web page open: a refused fetch is a failed fetch, the waits, the floor of 3.19.0 (expected)
  R21 no history: the text says how things are now, not how earlier releases or test builds were; its only date is the day the
      Open-Meteo pages were read
  R22 the chapters: their names and order; each fact is in the chapter whose title says so; the requirements hold no measurement, and what
      is not known, not measured or not tested is only in "Known limits and open questions"
  R23 the 12-hour packages: the files, one layer more (from the built packages), the one sentence about the smaller AM/PM with
      the high of layout.COLD_HIGH as the screen prints it, the two clock fonts and their maker, the change of the fonts in the
      credits, and that they were not measured on a device
  R25 packages/ holds the two standard packages: no text names a file there that is not there
  R24 the download page: its address, how it puts a file together and what it checks, how to try it, how it is published, and
      what its tests need; the command and the files it names exist
The damage classes break a copy of a text in one place at a time and expect the checks above to find it.

Usage: python3 tests/test_readme.py          (R7 and S7 also need SMALLTV_MOD and a compiler that builds 32-bit programs)
"""
import collections
import html
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'generator'))
sys.path.insert(0, str(HERE))

import layout  # noqa: E402
import make_assets  # noqa: E402
import package_lib  # noqa: E402
import theme_json  # noqa: E402

SCENES = ('partly-cloudy-day', 'clear-night', 'rain', 'snow', 'thunder', 'fog', 'windy-day')
README_SCENES = ('partly-cloudy-day', 'clear-night', 'rain', 'snow')       # the four pictures of README.md
THEMES = ('sky-hills', 'sky-city')
# The four packages: each theme with a 24-hour and with a 12-hour clock.
PACKAGES = ('sky-hills', 'sky-city', 'sky-hills-12h', 'sky-city-12h')
# packages/ keeps the two standard ones. The sizes of the two 12-hour ones, which TECHNICAL.md gives too, are recorded here;
# AgainstSmalltvMod compares them with a build into a temporary folder.
TWELVE_SIZES = {'sky-hills-12h': 539638, 'sky-city-12h': 526713}
_TWELVE = {}
CLOCK_PICTURE = 'pictures/sky-city/12-hour-clock.png'     # the one still picture of the 12-hour clock in README.md
CLOCK_FONTS = (layout.CLOCK_FONT_FILE, layout.COLD_FONT_FILE)
# The high from which AM/PM is smaller, as the screen prints it (half away from zero): -9.5 reads -10.
COLD_PRINTED = -math.floor(-layout.COLD_HIGH + 0.5)
MOD = os.environ.get('SMALLTV_MOD')
RELEASE = '3.17.0'                                        # the first release that allows 40 layers by default
# The release of smalltv-mod that has the device location, and its tag: 3.19.0, the first release after 3.18.0.
# README.md names the release once, TECHNICAL.md twice (the firmware line and the clone command), and .github/workflows/tests.yml
# names the tag once; everything below follows these two lines.
FEATURE_RELEASE = '3.19.0'
CLONE_TAG = 'v3.19.0'
EXPECTED_FILL_INS = set()                    # no mark waits for a fact
README_FILL_INS = set()                      # the README has none
# The engine the tests run against has the device location: it is at least the release that has it.
ENGINE_FLOOR = tuple(int(part) for part in FEATURE_RELEASE.split('.'))
# The firmware before the device location (the last release without it), for the optional old-engine check of test_build.py and the
# text that names it.
BEFORE_RELEASE = '3.18.0'
FIXED_PLACE = ('51.5', '-0.1')                            # London, the example place of a build with a place written in
# What the firmware sends for the place it takes from the TV: 2 decimals, so the longest values are these two.
LONGEST = ('-90.00', '-180.00')
LONGEST_LAT, LONGEST_LON = LONGEST
READ_DATE = '10 December 2026'                            # the day the Open-Meteo pages were read
LAYERS = {'sky-hills': 35, 'sky-city': 36}
REPOSITORY = 'https://github.com/sanerdemirel/smalltv-sky-themes'
PAGE = 'https://sanerdemirel.github.io/smalltv-sky-themes/'     # the download page on GitHub Pages
CONTACT = ('Open an issue in this repository that says you would like to ask about commercial use. '
           'I will then suggest a private way to talk.')
FREE_STORAGE_KB = 819
# The two libraries that the host tools of smalltv-mod need, fetched without a firmware build (versions as in its platformio.ini).
LIBRARIES_COMMAND = 'pio pkg install --global --library "bblanchon/ArduinoJson@7.4.3" --library "moononournation/GFX Library for Arduino@1.6.9"'
EMAIL = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}')    # not a version after an @ (ArduinoJson@7.4.3)
# What the host check of smalltv-mod prints for each package (adds / leaves above the reserve / free at the check), in bytes.
HOST_MEMORY = {'sky-hills': (2440, 9448, 11888), 'sky-city': (2512, 9208, 11720),
               'sky-hills-12h': (2512, 8936, 11448), 'sky-city-12h': (2584, 8664, 11248)}
# What was measured on a SmallTV Ultra (ESP8266) with the official release 3.19.0 and Sky City, the package that takes the place from
# the TV. The heap: a run of 75,623 s with the web page closed the whole time, 10,736 B free at its end.
MEASURED_VERSION = '1.1.0'
DEVICE_HEAP = ('SmallTV Ultra (ESP8266)', 'with the web page closed', 'About 10.7 KB', 'In 21 hours', '8,120 B', '5,200 B',
               'no fetch was refused', 'the TV did not restart')
# The loop stack: another run, of 48 hours.
DEVICE_STACK = ('`contstk` in `/api/status`', '880 of 4,096 bytes', 'in 48 hours', 'without a restart')
# The chapters of TECHNICAL.md in their order (R22), each with texts that belong in it and in no other chapter.
LIMITS = 'Known limits and open questions'
CHAPTERS = {
    'What the screen shows': ('**The sun**', '**Wind.**', '**A stale-data marker.**', 'The seven scenes in the pictures are:'),
    'Requirements': ('**Firmware:**', '`data[0].location: unknown field`', '`smalltv_lean`', 'No account and no key'),
    'Install or update a theme': ('**Download raw file**', 'The theme stays after a restart', '**Update a theme.**'),
    'The download page': ('**How a file is put together.**', '**Try it on your computer.**', '**Publishing.**'),
    'Set your place': ('fill in **Device location**', 'Set the timezone there too'),
    'When the weather appears': ('Until the first fetch has worked the sky is yellow', '**Before you tick the box', '**With the web page open.**', 'really failed'),
    'Weather data and privacy': ('| `w.temp` |', 'The weather URL above is', 'Two requests: 168 a day in all', '### Privacy'),
    'Older firmware: a place of your own': ('**2. Edit and repack.**', '`America/Argentina/Buenos_Aires`'),
    'Memory and storage': ('**Storage, in numbers:**', '**Memory, on a device:**', '**Loop stack, on a device:**', '**Memory, on the host:**', 'about 819 KB'),
    LIMITS: ('0.75 days early or 0.4 days late', 'What sets this low is not known', 'Sky Hills was not measured', '`SkipRecheckMs`',
             '**The 12-hour packages** were not measured'),
    'Build it yourself': ('python3 generator/build.py\n', 'g++-multilib', '`--folders-only`'),
    'Run the tests': ('sh tests/run.sh all', '`OPEN_METEO_ONLINE=1 python3 tests/test_readme.py`', '`SMALLTV_MOD_NO_LOCATION`'),
    'What is in this repository': ('| `packages/` |',),
    'Credits and licence': ('SIL Open Font License', 'CC BY-NC 4.0'),
}
# What says that something is open: only the chapter LIMITS may. And what a requirement is not: a measurement.
OPEN_WORDS = re.compile(r'not known|not measured|not tested|did not (?:measure|test)|is expected to|\bI expect\b|to be expected')
NO_REQUIREMENT = re.compile(r'measured|\bheap\b|\bstack\b|contstk|hours|Privacy')
# Words of the past (R21): earlier runs, test builds, what older releases allowed, and plans.
HISTORY = ('earlier run', 'long run', 'earlier release', 'test build', 'not decided', '3.16.0', '3.11.0', 'was measured on a SmallTV')
DATE = re.compile(r'\b[0-9]{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) 20[0-9]{2}\b')
INF = float('inf')
MAX_README_LINES = 110


def grouped(number):
    return f'{number:,} B'


def package_size(theme, folder=''):
    if theme in TWELVE_SIZES:       # not kept in the repository
        return TWELVE_SIZES[theme]
    return (ROOT / 'packages' / folder / f'{theme}.stheme').stat().st_size


def twelve_manifest(theme):
    """The manifest of a 12-hour package, which the repository does not keep: made by the generator, in a temporary folder."""
    if theme not in _TWELVE:
        with tempfile.TemporaryDirectory() as folder:
            _TWELVE[theme] = make_assets.make(theme.split('-')[1], folder, clock=12)
    return _TWELVE[theme]


def twelve_packages(folder):
    """Builds the two 12-hour packages into `folder` (needs SMALLTV_MOD): the folder that holds them."""
    done = subprocess.run([sys.executable, '-W', 'ignore', str(ROOT / 'generator' / 'build.py'), '--clock', '12', '--out', str(folder)],
                          capture_output=True, text=True, env=dict(os.environ, SMALLTV_MOD=MOD))
    assert done.returncode == 0, done.stdout[-600:] + done.stderr[-600:]
    return Path(folder) / 'packages'


def read(name):
    return (ROOT / name).read_text(encoding='utf-8')


def section(text, heading):
    """The text of the `## heading` section (up to the next `## `), or '' when there is none."""
    match = re.search(r'^## ' + re.escape(heading) + r'\n(.*?)(?=^## |\Z)', text, re.S | re.M)
    return match.group(1) if match else ''


def manifest(theme):
    return json.loads((ROOT / theme / 'theme.json').read_text(encoding='utf-8'))


def kib(size):
    return f'{size / 1024:.0f} KiB'


# ---- links and anchors -------------------------------------------------------------------------------------------------------

def without_code(text):
    """The text without its fenced code blocks (a `# comment` in a shell block is not a heading)."""
    out, fenced = [], False
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            fenced = not fenced
            continue
        if not fenced:
            out.append(line)
    return '\n'.join(out)


def slug(heading):
    """The anchor GitHub makes of a heading: lower case, punctuation gone, each space a hyphen."""
    text = re.sub(r'[^\w\- ]', '', heading.strip().lower())
    return text.replace(' ', '-')


def anchors(text):
    return {slug(match.group(2)) for match in re.finditer(r'^(#{1,6}) +(.+?) *$', without_code(text), re.M)}


def link_targets(text):
    return re.findall(r'!?\[[^\]]*\]\(([^)\s]+)\)', without_code(text))


def link_problems(name):
    """What is wrong with the relative links and anchors of the file `name` (README.md or TECHNICAL.md)."""
    found = []
    text = read(name)
    for target in link_targets(text):
        if '://' in target or target.startswith('mailto:'):
            continue
        path, _, anchor = target.partition('#')
        if path == '':
            if anchor not in anchors(text):
                found.append(f'L1 {name}: the anchor #{anchor} is not a heading of {name}')
            continue
        if not (ROOT / path).exists():
            found.append(f'L2 {name}: the link {path} does not exist')
        elif anchor:
            if not path.endswith('.md'):
                found.append(f'L3 {name}: the anchor #{anchor} points into {path}, which is not a text file')
            elif anchor not in anchors(read(path)):
                found.append(f'L3 {name}: the anchor #{anchor} is not a heading of {path}')
    return found


def links_to(text, path):
    return any(target.partition('#')[0] == path for target in link_targets(text))


# ---- what the manifests say --------------------------------------------------------------------------------------------------

def layer_of(theme, layer_id):
    return next((layer for layer in theme['layers'] if layer['id'] == layer_id), None)


def drawn(theme, values):
    """The ids of the layers that are drawn for these values (a dict of source -> number or None), in draw order. As the engine's
    show rules: every rule must match; the ranges of one rule are OR; a missing value (None) matches only a rule with missing true."""
    out = []
    for layer in theme['layers']:
        ok = True
        for rule in layer.get('show', []):
            value = values.get(rule['source'])
            if value is None:
                ok = ok and rule.get('missing', False)
            else:
                ok = ok and any((-INF if lo is None else lo) <= value <= (INF if hi is None else hi) for lo, hi in rule['in'])
        if ok:
            out.append(layer['id'])
    return out


def frame_of(theme, layer_id, value):
    """The group a frame binding with stops picks for a value: the frame of the last stop whose `at` is not above the value."""
    stops = layer_of(theme, layer_id)['bind']['frame']['stops']
    frame = stops[0]['frame']
    for stop in stops:
        if value >= stop['at']:
            frame = stop['frame']
    return frame


def weather(code, day=1, mid=20, sun=100, wind=0, age=0):
    return {'w.code': code, 'w.day': day, 'w.mid': mid, 'w.sun': sun, 'w.wind': wind, 'w.age': age, 'w.temp': 10}


def rule_bounds(theme, layer_id, source):
    """The lower bounds of the ranges of the layer's rule on `source`."""
    rule = next(r for r in layer_of(theme, layer_id)['show'] if r['source'] == source)
    return [lo for lo, _ in rule['in']]


def function_body(source, signature):
    """The text of the function of a C++ source that starts with `signature`, up to its closing brace (the first `}` alone on a line
    with the indent of the signature's line). A signature that is not there fails the test."""
    start = source.find(signature)
    assert start >= 0, f'the source has no {signature}'
    indent = ' ' * (start - (source.rfind('\n', 0, start) + 1))
    end = source.find('\n' + indent + '}\n', start)
    assert end >= 0, f'the function {signature} has no closing brace'
    return source[start:end + len(indent) + 3]


def table_rows(text):
    """{lower case first cell: the other cells joined} of every table row of a text."""
    rows = {}
    for line in without_code(text).splitlines():
        if not line.startswith('|'):
            continue
        cells = [cell.strip() for cell in line.strip().strip('|').split('|')]
        if len(cells) >= 2 and not set(cells[0]) <= set('-: '):
            rows[cells[0].lower()] = ' '.join(cells[1:])
    return rows


def hour_words(minutes):
    return 'an hour' if minutes == 60 else f'{minutes} minutes'


def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


# ---- README.md ---------------------------------------------------------------------------------------------------------------

README_ROWS = ('clear', 'mainly clear', 'partly cloudy', 'overcast', 'fog', 'drizzle', 'light or moderate rain', 'heavy rain', 'rain showers',
               'light or moderate snow', 'heavy snow', 'snow showers')


def readme_problems(readme, technical):
    """A list of what in `readme` (the text of README.md) the manifests, the files and the code do not support."""
    found = []

    def expect(ok, text):
        if not ok:
            found.append(text)

    # S1 the shape
    lines = readme.splitlines()
    expect(len(lines) <= MAX_README_LINES, f'S1 the README is not short ({len(lines)} lines, at most {MAX_README_LINES})')
    expect(links_to(readme, 'TECHNICAL.md'), 'S1 the README does not link to TECHNICAL.md')
    expect(not EMAIL.search(readme), 'S1 an e-mail address is in the README')
    fill_ins = set(re.findall(r'FILL_IN\(([a-z-]+)\)', readme))
    expect(fill_ins == README_FILL_INS, f'S1 the FILL_IN marks of the README are {sorted(fill_ins)}, expected {sorted(README_FILL_INS)}')
    for line in lines:
        expect('FILL_IN' not in line or re.search(r'FILL_IN\([a-z-]+\)', line), f'S1 a FILL_IN without its name: {line[:60]}')
    pictures = {target for target in link_targets(readme) if target.startswith('pictures/')}
    want = {f'pictures/{theme}/{scene}.gif' for theme in THEMES for scene in README_SCENES} | {CLOCK_PICTURE}
    expect(pictures == want, f'S1 the pictures of the README differ from the expected ones: {sorted(pictures ^ want)}')
    expect(all((ROOT / picture).exists() for picture in want), 'S1 a picture of the README is missing')
    expect(re.search(r'^#+ .*\bInstall\b', readme, re.M) is not None, 'S1 there is no Install heading')

    hills, city = manifest('sky-hills'), manifest('sky-city')
    both = (hills, city)
    names = [theme['theme']['name'] for theme in both]
    expect(all(name in readme for name in names), f'S1 the README does not name the themes {names}')
    for theme in THEMES:
        expect(f'{theme}.stheme' in readme and (ROOT / 'packages' / f'{theme}.stheme').exists(), f'S1 the package {theme}.stheme is not named or not there')

    # S2 the wind: the numbers of the manifests, rounded
    for theme in both:
        light = rule_bounds(theme, 'streaks-a', 'w.wind')[0]
        stops = [stop['at'] for stop in layer_of(theme, 'sway')['bind']['frame']['stops']]
        strong = stops[-1]
        expect(stops == [0, light, strong], f'S2 the wind stops of {theme["theme"]["id"]} are {stops}')
        windy = {math.floor(light + 0.5), math.floor(strong + 0.5)}
        said = {int(number) for number in re.findall(r'about (\d+) km/h', readme)}
        expect(said == windy, f'S2 the README says about {sorted(said)} km/h, the manifest has {light} and {strong}')
        expect(all(rule['source'] == 'w.wind' for layer_id in ('streaks-a', 'streaks-b') for rule in layer_of(theme, layer_id)['show']),
               'S2 the wind streaks depend on something besides the wind')
        wind_url = next(source['url'] for source in theme['data'] if source['id'] == 'w')
        expect('wind_speed_10m' in wind_url and 'gust' not in wind_url, 'S2 the wind is the wind speed, not the gusts')
    expect('any other weather' in readme and 'gusts' in readme, 'S2 the README does not say that wind goes with any weather and gusts do not count')

    # S3 the weather codes
    rows = table_rows(readme)
    for label in README_ROWS:
        expect(label in rows, f'S3 the README has no table row for "{label}"')
    expect(any(label.startswith('thunderstorm') for label in rows), 'S3 the README has no table row for thunderstorms')
    for theme in both:
        ident = theme['theme']['id']

        def has(layer_id, code, **values):
            return layer_id in drawn(theme, weather(code, **values))

        def rain(code):
            return frame_of(theme, 'rain-a', code) if has('rain-a', code) else None

        def snow(code):
            return frame_of(theme, 'snow-a', code) if has('snow-a', code) else None

        drizzle, light_rain, heavy_rain = (51, 53, 55, 56, 57), (61, 63, 66), (65, 67)
        thunder = (95, 96, 99)
        expect({rain(c) for c in drizzle} == {rain(51)} and rain(51) is not None, f'S3 {ident}: drizzle 51-57 do not share a picture')
        expect({rain(c) for c in light_rain} == {rain(61)} and rain(61) is not None, f'S3 {ident}: rain 61, 63, 66 do not share a picture')
        expect({rain(c) for c in heavy_rain + thunder} == {rain(65)} and rain(65) is not None, f'S3 {ident}: heavy rain 65, 67 and thunder 95 and up do not share a picture')
        expect(len({rain(51), rain(61), rain(65)}) == 3, f'S3 {ident}: drizzle, rain and heavy rain are not three different pictures')
        expect(all(has('thunder', c) for c in thunder) and not any(has('thunder', c) for c in (51, 61, 65, 67, 75, 80, 85)), f'S3 {ident}: lightning is not exactly for 95 and up')
        expect({snow(c) for c in (71, 73, 77)} == {snow(71)} and snow(71) is not None and snow(75) is not None and snow(75) != snow(71),
               f'S3 {ident}: snow 71, 73, 77 share a picture and 75 has another')
        expect(all(has('showers-a', c) and not has('rain-a', c) and not has('snow-showers-a', c) for c in (80, 81, 82)), f'S3 {ident}: showers are not exactly 80-82')
        expect(all(has('snow-showers-a', c) and not has('snow-a', c) and not has('showers-a', c) for c in (85, 86)), f'S3 {ident}: snow showers are not exactly 85-86')
        expect(not any(has('showers-a', c) or has('snow-showers-a', c) for c in (0, 1, 2, 3, 45, 51, 61, 71, 95)), f'S3 {ident}: showers show for another code')
        # freezing drizzle (56, 57) and freezing rain (66, 67) have no picture of their own
        expect(rain(56) == rain(51) and rain(57) == rain(51) and rain(66) == rain(61) and rain(67) == rain(65), f'S3 {ident}: freezing rain and drizzle look different from the normal ones')
        for code in (51, 61, 65, 71, 75, 95, 80, 85):
            expect(has('cloud-big', code), f'S3 {ident}: code {code} has no big cloud')
        # showers: two separate clouds (the other picture group of the big cloud), not the one of overcast
        expect(all(frame_of(theme, 'cloud-big', c) == 1 for c in (80, 81, 82, 85, 86)) and all(frame_of(theme, 'cloud-big', c) == 0 for c in (3, 51, 61, 71, 95)),
               f'S3 {ident}: showers do not have their own clouds')
        # the sun or the moon stays visible in showers, grey or blue sky
        for code in (80, 85):
            for mid in (0, 20, 49, 50, 80, 100):
                expect(has('sun', code, day=1, mid=mid), f'S3 {ident}: code {code}, mid {mid}: the sun is gone in showers')
                expect(has('moon', code, day=0, mid=mid, sun=0), f'S3 {ident}: code {code}, mid {mid}: the moon is gone in showers')
        # the clouds of 0 to 3
        small = ('cloud-small', 'cloud-small-p', 'cloud-second')
        counts = [sum(has(layer_id, code) for layer_id in small) for code in (0, 1, 2, 3)]
        expect(counts == [0, 1, 2, 0], f'S3 {ident}: the small clouds of codes 0 to 3 are {counts}, not 0, 1, 2 and 0')
        expect(has('cloud-big', 3) and has('sky-grey', 3) and not any(has(x, 3) for x in ('sun', 'moon', 'stars')), f'S3 {ident}: overcast is not a grey sky with big clouds and no sun or moon')
        expect(has('sun', 0, day=1) and has('moon', 0, day=0, sun=0) and has('stars', 0, day=0, sun=0) and not has('cloud-big', 0), f'S3 {ident}: clear is not sun, or moon and stars')
        expect(has('sun', 1) and has('sun', 2) and has('moon', 1, day=0, sun=0) and has('moon', 2, day=0, sun=0), f'S3 {ident}: mainly clear and partly cloudy lose the sun or the moon')
        # S4 fog and showers: the sky is grey from half of the sky covered by the middle cloud, blue below
        half = layout.FOG_MID_HIGH
        expect(rule_bounds(theme, 'sky-grey-fog', 'w.mid') == [50] and rule_bounds(theme, 'sky-grey-showers', 'w.mid') == [50],
               f'S4 {ident}: the grey sky does not start at half of the sky (50 percent)')
        expect(half == 50, 'S4 layout.FOG_MID_HIGH is not half of the sky')
        for code in (45, 48, 80, 82, 85, 86):
            low, high = drawn(theme, weather(code, mid=49)), drawn(theme, weather(code, mid=50))
            grey = 'sky-grey-fog' if code in (45, 48) else 'sky-grey-showers'
            expect(grey not in low and grey in high, f'S4 {ident}: code {code}: the grey sky is not from mid 50 on')
            expect('sky-grey' not in low + high, f'S4 {ident}: code {code}: the sky of overcast is drawn')
        expect(has('sun', 45, mid=49) and not has('sky-grey-fog', 45, mid=49), f'S4 {ident}: the sun does not shine through fog with few clouds')
        expect(not has('cloud-big', 45) and has('cloud-big-fog', 45, mid=80) and not has('cloud-big-fog', 45, mid=20), f'S4 {ident}: the big cloud of fog follows the middle cloud')
    expect('half of the sky' in readme, 'S4 the README does not say half of the sky')
    for label, count_word in (('mainly clear', 'one'), ('partly cloudy', 'two')):
        expect(count_word in rows.get(label, ''), f'S3 the row "{label}" does not say {count_word} cloud')

    # S5 the numbers
    intervals = {source['id']: source['interval'] for source in hills['data']}
    expect(all({source['id']: source['interval'] for source in theme['data']} == intervals for theme in both), 'S5 the two themes have different intervals')
    expect(f'every {intervals["w"] // 60} minutes' in readme, f'S5 the weather is updated every {intervals["w"] // 60} minutes')
    expect(intervals['d'] == 3600 and 'every hour' in readme, 'S5 the high and low are updated every hour')
    # The rain is the rain of the last 15 minutes: that is Open-Meteo's own step for `current` ("interval": 900 in its reply), not
    # the time between two fetches. It stays 15 minutes when the fetch interval changes.
    expect('last 15 minutes' in readme, 'S5 the rain is the rain of the last 15 minutes (the step of Open-Meteo)')
    expect(intervals['w'] == 600 and 'every 15 minutes' not in readme, 'S5 the weather is fetched every 10 minutes, not every 15')
    for theme in both:
        wipe = layer_of(theme, 'stale-wipe')
        expect(wipe['show'] == [{'source': 'w.age', 'in': [[30, None]], 'missing': True}], 'S5 the stale-data rule is not "30 minutes or no data yet"')
        minutes = wipe['show'][0]['in'][0][0]
        expect(f'at least {hour_words(minutes)} old' in readme and 'not arrived yet' in readme, f'S5 the README does not say that the bar means at least {hour_words(minutes)} old or not arrived yet')

    # S6 the text on the screen, the sky, the lit windows, the moon
    for theme in both:
        values = {layer['id']: layer['value'] for layer in theme['layers'] if layer['type'] == 'text'}
        expect('{HH}:{MM}' in values['time'] and '{DD}' in values['date-day'] and '{WW}' in values['date-week'], 'S6 the time, the date and the week number are not on the screen')
        expect(values['temp'] == '{w.temp}' and values['hilo'] == '{d.hi}/{d.lo}' and values['rain-mm'] == '{w.rain}mm', 'S6 the temperature, the high and low and the rain are not on the screen')
        colour = rgb(layer_of(theme, 'temp')['color'])
        expect(colour[0] > 200 and colour[1] > 180 and colour[2] < 150, 'S6 the temperature is not yellow')
        stops = [rgb(stop['value']) for stop in layer_of(theme, 'sky')['bind']['fill']['stops']]
        dark, orange, pink, light_blue, blue = stops
        expect(sum(dark) < 150 and orange[0] > orange[1] > orange[2] and pink[0] > pink[2] > pink[1] and light_blue[2] > light_blue[0]
               and blue[2] > blue[0] and blue[0] < light_blue[0] and blue[1] < light_blue[1],
               f'S6 the sky colours are not dark, orange, pink, light blue and a deeper blue: {stops}')
        yellow = rgb(layer_of(theme, 'sky')['fill'])
        expect(yellow[0] > 200 and yellow[1] > 180 and yellow[2] < 80, 'S6 the sky with no data is not yellow')
        moon = layer_of(theme, 'moon')
        expect(moon['bind']['frame']['source'] == 'time.moon' and moon['frames'] == 8, 'S6 the moon does not follow time.moon')
        expect(layer_of(theme, 'stars') is not None, 'S6 there are no stars')
        has_windows = layer_of(theme, 'windows') is not None
        expect(has_windows == (theme['theme']['id'] == 'sky-city'), 'S6 the lit windows are not only in the city')
    expect('Yellow sky' in readme and '`--`' in readme, 'S6 the README does not say what yellow sky and -- mean')
    expect(re.search(r'(?i)lit windows in Sky City', readme) is not None, 'S6 the README does not say that Sky City has lit windows')
    # time.moon counts from the mean month, so the picture can be a day off: the README says "about", not "its real phase" alone
    expect(re.search(r'(?i)the moon in about its real phase', readme) is not None, 'S6 the README does not say that the moon shows about its real phase')
    expect(re.search(r'(?i)week number', readme) is not None and 'high and low' in readme, 'S6 the README does not name the week number and the high and low')

    # S8 the privacy lines
    for theme in both:
        expect(all(source['url'].startswith('http://') and source['location'] is True for source in theme['data']), 'S8 a data URL is not plain http or has no "location": true')
    place = section(readme, 'Your location')
    expect('Open-Meteo' in place and 'only after you tick the box' in place, 'S8 the README does not say to whom the location goes and when')
    expect('about 1 km' in place and 'without encryption' in place, 'S8 the README does not say how exact and how safe the location is')
    expect('2 decimals' in technical and 'about 1 km' in technical, 'S8 TECHNICAL.md does not give the 2 decimals behind "about 1 km"')

    # S7 the install steps: the packages exist; the controls are checked against the page of smalltv-mod (control_problems)
    steps = [line for line in section(readme, 'Install').splitlines() if re.match(r'\d+\. ', line)]
    expect(len(steps) == 4, f'S7 the install steps are {len(steps)}, not 4')
    expect('lean' in readme, 'S7 the README does not say that the lean firmware cannot show themes')
    expect('Releases' in readme and (REPOSITORY + '/releases') in readme, 'S7 the README does not link to the releases page')
    expect(f'smalltv-mod **{FEATURE_RELEASE}** or newer' in readme, 'S7 the README does not name the release that has the device location')
    expect('open an issue' in readme and 'commercial use' in readme, 'S7 the README does not say how to ask about commercial use')
    # S9 an update of a theme: the same ID cannot be installed twice, so it is removed first, and the box is off after every install
    update = next((line for line in section(readme, 'Install').splitlines() if line.startswith('**Update')), '')
    expect(update != '', 'S9 the README has no line that starts with "**Update" (how to update a theme)')
    for text in ('another clock', '**Remove**', 'install the new file', 'tick the box again'):
        expect(text in update, f'S9 the line about the update lacks: {text}')
    spots = [update.find(text) for text in ('**Remove**', 'install the new file', 'tick the box again')]
    expect(all(spot >= 0 for spot in spots) and spots == sorted(spots), 'S9 the update steps are not in the order remove, install, tick again')
    # S10 the first sentence is "within a few minutes" (not a number of seconds: it was never measured on a device), and it does not
    # hold when a fetch is refused for lack of memory (an open web page uses some): the README says what to do, and the time is the
    # longest wait of a failed fetch of the weather, which is its interval (10 minutes)
    waiting = next((line for line in section(readme, 'Install').splitlines() if line.startswith('The weather appears within a few minutes.')), '')
    expect(waiting != '', 'S10 the README does not say that the weather appears within a few minutes')
    expect('If it does not, close the web page of your TV' in waiting, 'S10 the README does not say what to do when the weather does not appear (close the web page)')
    expect(f'within about {intervals["w"] // 60} minutes' in waiting, f'S10 the README does not say that the weather then comes within about {intervals["w"] // 60} minutes')
    expect('the high and low can take longer' in waiting, 'S10 the README does not say that the high and low can take longer')
    expect(re.findall(r'\d+', waiting) == [str(intervals['w'] // 60)] and '#' not in waiting and 'byte' not in waiting.lower(),
           'S10 the sentence has a number besides the minutes, a number sign or bytes')
    expect('CC BY-NC 4.0' in readme and 'CC BY 4.0' in readme and 'Arvo Bold' in readme, 'S7 the credits lack a licence or the font')

    # S11 the two clocks
    for name in PACKAGES:
        expect(f'`{name}.stheme`' in readme and (name in TWELVE_SIZES or (ROOT / 'packages' / f'{name}.stheme').exists()),
               f'S11 the package {name}.stheme is not named or not there')
    first = next((line for line in steps if line.startswith('1. ')), '')
    expect('12-hour' in first and '24-hour' in first, 'S11 the download step does not say which file is for which clock')
    change = next((line for line in section(readme, 'Install').splitlines() if line.startswith('**Change between 24 and 12 hours?**')), '')
    spots = [change.find(text) for text in ('another clock', '**Remove**', 'install the other file', 'tick the box again')]
    expect(change != '' and min(spots) >= 0 and spots == sorted(spots),
           'S11 the change of the clock is not: switch to another clock, Remove, install the other file, tick the box again')
    expect('Sky Clock' in readme, 'S11 the credits do not name the changed font of the 12-hour clock')
    expect(not re.search(r'(?i)smaller|cold days', readme), 'S11 the README speaks about the size of AM/PM')

    # S12 the download page first, the Releases page second; the other units named
    row = next((line for line in readme.splitlines() if ' · ' in line), '')
    expect(row.startswith(f'[**Download**]({PAGE}) · '), 'S12 the row of links at the top does not start with the download page')
    expect(0 <= readme.find(row) < readme.find('\n| '), 'S12 the row of links is not above the pictures')
    expect(PAGE in first and '/releases' in first and first.find(PAGE) < first.find('/releases'),
           'S12 step 1 does not give the download page first and the Releases page second')
    seen = section(readme, 'What you see')
    expect('°C or °F' in seen and 'mm or inch' in seen, 'S12 "What you see" does not name °F and inch')
    numbers = section(readme, 'What the weather pictures mean')
    big = next((line for line in numbers.splitlines() if line.startswith('- **Big yellow number:**')), '')
    expect('°C' in big and '°F' in big, 'S12 the big number is not said to be in °C or °F')
    rain = next((line for line in numbers.splitlines() if line.startswith('- **mm')), '')
    expect('inch' in rain and '**in**' in rain, 'S12 the rain line does not name inch')
    return found


def install_controls(readme):
    """The names in bold in the install steps after the download (steps 2 to 4): the controls of the web page."""
    steps = [line for line in section(readme, 'Install').splitlines() if re.match(r'\d+\. ', line)]
    return [name for line in steps[1:] for name in re.findall(r'\*\*([^*]+)\*\*', line)]


def update_controls(readme):
    """The names in bold in the line about the update (**Update...): the buttons it names."""
    line = next((line for line in section(readme, 'Install').splitlines() if line.startswith('**Update')), '')
    return re.findall(r'\*\*([^*]+)\*\*', line)[1:]       # (the first bold text is the line's own heading)


def control_problems(readme, page):
    """What of the install steps the web page (webui.html of smalltv-mod) does not have."""
    found = []
    text = html.unescape(page)
    host = {source['url'].split('/')[2] for source in manifest('sky-hills')['data']}
    for name in install_controls(readme) + update_controls(readme):
        if name.startswith('Send the device location to '):
            if 'Send the device location to ' not in text or {name[len('Send the device location to '):]} != host:
                found.append(f'S7 the box "{name}" is not what the page writes ("Send the device location to <host>") or the host is not {sorted(host)}')
        elif name not in text:
            found.append(f'S7 the page has no "{name}"')
    if len(install_controls(readme)) < 6:
        found.append('S7 the install steps name fewer than 6 controls')
    return found


# ---- TECHNICAL.md ------------------------------------------------------------------------------------------------------------

def problems(technical):
    """A list of what in `technical` (the text of TECHNICAL.md) the files and the code do not support."""
    found = []

    def expect(ok, text):
        if not ok:
            found.append(text)

    # the title and the first line say what this is and link back
    title = next((line for line in technical.splitlines() if line.strip()), '')
    first = next((line for line in technical.splitlines()[technical.splitlines().index(title) + 1:] if line.strip()), '')
    expect(title.startswith('# ') and 'technical' in title.lower(), 'R0 the title does not say that this is the technical part')
    expect('technical' in first.lower() and '](README.md)' in first, 'R0 the first line does not say that this is the technical part and link back to README.md')
    expect(links_to(technical, 'README.md'), 'R0 TECHNICAL.md does not link back to README.md')

    weather, daily = theme_json.weather_urls()
    place = section(technical, 'Set your place')
    older = section(technical, 'Older firmware: a place of your own')
    sent = section(technical, 'Weather data and privacy')
    limits = section(technical, LIMITS)
    expect(weather in sent and daily in sent, 'R1 the two default URLs are not in the chapter about the weather data')
    expect(f'The weather URL above is {len(weather)} bytes as written' in sent, f'R1 the weather URL with its placeholders is {len(weather)} bytes')
    expect('latitude={lat}&longitude={lon}' in weather and 'latitude={lat}&longitude={lon}' in daily, 'R1 the default URLs have the placeholders')
    expect(f'counts `{{lat}}` as {len(LONGEST_LAT)} bytes and `{{lon}}` as {len(LONGEST_LON)}' in sent, f'R1 the firmware counts {{lat}} as {len(LONGEST_LAT)} bytes and {{lon}} as {len(LONGEST_LON)}')
    worst = weather.replace('{lat}', LONGEST_LAT).replace('{lon}', LONGEST_LON)
    worst_daily = daily.replace('{lat}', LONGEST_LAT).replace('{lon}', LONGEST_LON)
    expect(f'makes {len(worst)} bytes' in sent and len(worst) <= 200, f'R1 the worst case ({LONGEST_LAT}, {LONGEST_LON}) is {len(worst)} bytes')
    expect(f'The URL of the daily values is {len(daily)} bytes as written and {len(worst_daily)} bytes with the worst place' in sent,
           f'R1 the daily URL is {len(daily)} bytes as written and {len(worst_daily)} with the worst place')
    fixed_weather, fixed_daily = theme_json.weather_urls(*FIXED_PLACE)
    expect(fixed_weather in technical and fixed_daily in technical, 'R1 the two URLs of a build with a place written in are not in the text')
    expect(f'With that place the weather URL is {len(fixed_weather)} bytes' in older, f'R1 the weather URL of a place written in is {len(fixed_weather)} bytes')
    worst_fixed = theme_json.weather_urls('-89' + '.9999', '-179' + '.9999')[0]
    expect(f'({len(worst_fixed)} bytes at most)' in older and len(worst_fixed) <= 200, f'R1 the worst fixed place with 4 decimals is {len(worst_fixed)} bytes')
    london = fixed_weather.replace('timezone=auto', 'timezone=Europe/London')
    buenos_aires = fixed_weather.replace('timezone=auto', 'timezone=America/Argentina/Buenos_Aires')
    expect(f'`Europe/London` gives {len(london)} bytes' in technical and len(london) <= 200, f'R1 Europe/London gives {len(london)} bytes')
    expect(f'`America/Argentina/Buenos_Aires` gives {len(buenos_aires)}' in technical and len(buenos_aires) > 200,
           f'R1 America/Argentina/Buenos_Aires gives {len(buenos_aires)} bytes')

    for theme in THEMES:
        data = manifest(theme)
        layers = data['layers']
        expect(len(layers) == LAYERS[theme], f'R2 {theme} has {len(layers)} layers')
        expect(('windows' in [layer['id'] for layer in layers]) == (theme == 'sky-city'), f'R9 the layer windows is only in the city ({theme})')
        sources = {s['id']: s for s in data['data']}
        expect(sources['w']['interval'] == 600 and sources['d']['interval'] == 3600, 'R2 the refresh intervals')
        wipe = next(layer for layer in layers if layer['id'] == 'stale-wipe')
        expect(wipe['show'] == [{'source': 'w.age', 'in': [[30, None]], 'missing': True}], 'R2 the stale-data rule')
        for source in sources.values():
            for field in source['fields']:
                row = f'| `{source["id"]}.{field["id"]}` |'
                expect(row in technical or (source['id'] == 'd' and '`d.hi`, `d.lo`' in technical), f'R3 field {source["id"]}.{field["id"]} is not in the table')
                expect(f'`{field["path"]}`' in technical or field['path'].startswith('daily.'), f'R3 path {field["path"]} is not in the table')
    expect('Sky Hills has 35 layers and Sky City has 36' in technical, 'R2 the text says 35 layers for the hills and 36 for the city')
    expect(f'above {layout.WIND_LIGHT} km/h' in technical and f'from {layout.WIND_STRONG} km/h' in technical, 'R2 the wind speeds')
    expect('no weather fetch has worked for 30 minutes' in technical, 'R2 the stale-data time')
    expect(30 * 60 // 600 == 3 and '30 minutes are three fetches in a row that did not work' in technical, 'R2 the stale-data time is three fetches of the weather')
    expect('60 minutes' not in technical and 'an hour old' not in technical, 'R2 the stale-data time is 30 minutes, not an hour')
    expect('every 10 minutes' in technical and 'every hour' in technical and 'Two requests: 168 a day in all' in technical, 'R2 the refresh text')
    expect('every 15 minutes' not in technical, 'R2 the fetch interval is 10 minutes, not 15')
    expect(86400 // 600 + 86400 // 3600 == 168, 'R2 requests a day')
    expect('one every 600 s and one every 3,600 s' in technical and 'about 5,200 a month' in technical, 'R2 the requests a day and a month')
    expect(168 * 31 == 5208, 'R2 requests a month')
    expect('`d.hi`, `d.lo`' in technical, 'R3 the daily values row')
    rain_row = next((line for line in technical.splitlines() if line.startswith('| `w.rain` |')), '')
    expect('preceding 15 minutes' in rain_row and 'snow' in rain_row and 'showers' in rain_row,
           'R3 the row of w.rain does not say that it is the sum of the preceding 15 minutes with snow and showers')

    for name in PACKAGES:
        size = package_size(name)
        where = name if name in TWELVE_SIZES else f'packages/{name}'
        expect(f'`{where}.stheme` is {size:,} bytes ({kib(size)})' in technical, f'R4 the size of {name}.stheme is {size:,} bytes ({kib(size)})')

    # R25 what packages/ holds: no text names a file there that is not there
    for name in TWELVE_SIZES:
        expect(f'packages/{name}' not in technical, f'R25 the text names packages/{name}.stheme, which is not there')
    row = next((line for line in technical.splitlines() if line.startswith('| `packages/` |')), '')
    expect('The two standard packages' in row and '12h' not in row, 'R25 the table does not say that packages/ holds the two standard packages')

    # R23 the 12-hour packages
    for theme in THEMES:
        half = twelve_manifest(theme)
        expect(len(half['layers']) == LAYERS[theme] + 1, f'R23 {theme}-12h has {len(half["layers"])} layers, not one more')
        expect([layer['id'] for layer in half['layers'] if layer['id'].startswith('time')] == ['time', 'time-cold'],
               f'R23 {theme}-12h does not have the two time layers')
    screen = section(technical, 'What the screen shows')
    expect(f"While the day's high is {COLD_PRINTED} or lower, AM/PM is a little smaller" in screen,
           f'R23 the text does not say that AM/PM is smaller while the high is {COLD_PRINTED} or lower')
    expect(len(re.findall(r'(?i)smaller', technical)) == 1, 'R23 the smaller AM/PM takes more than its one sentence')
    expect('The 12-hour packages have one layer more each' in technical, 'R23 the text does not say that a 12-hour package has one layer more')
    expect('**The 12-hour packages** were not measured on a device yet' in limits, 'R23 the known limits do not say that the 12-hour packages were not measured')
    for font in CLOCK_FONTS:
        expect(f'`{font}`' in technical and (ROOT / 'generator' / 'fonts' / font).exists(), f'R23 the clock font {font} is not named or not there')
    for text in ('`generator/make_clock_font.py`', '`--small 11`', 'fontTools'):
        expect(text in section(technical, 'Build it yourself'), f'R23 "Build it yourself" lacks: {text}')
    credits = section(technical, 'Credits and licence')
    for text in ('Sky Clock', 'A, M and P', 'space', 'hinting and kerning'):
        expect(text in credits, f'R23 the credits do not say what was changed in the font: {text}')

    pictures = {target for target in link_targets(technical) if target.startswith('pictures/')}
    want = {f'pictures/{theme}/weather-grid.png' for theme in THEMES}
    expect(pictures == want, f'R5 the pictures of TECHNICAL.md differ from the expected ones: {sorted(pictures ^ want)}')
    for theme in THEMES:
        for scene in SCENES:
            expect((ROOT / 'pictures' / theme / f'{scene}.gif').exists(), f'R5 the scene picture {theme}/{scene}.gif does not exist')
    for name in re.findall(r'`([a-z-]+)`', technical.split('The seven scenes in the pictures are:')[-1].split('\n')[0]):
        expect(name in SCENES, f'R5 scene {name}')

    # R8 the release
    expect(f'git clone --branch {CLONE_TAG} https://github.com/giovi321/smalltv-mod' in technical, 'R8 the clone of smalltv-mod does not name the tag')
    firmware = next((line for line in technical.splitlines() if line.startswith('- **Firmware:**')), '')
    expect(f'smalltv-mod **{FEATURE_RELEASE}** or later' in firmware, 'R8 the firmware line does not name the release that has the device location')
    expect('`"location": true`' in firmware and '`packages/`' in firmware, 'R8 the firmware line does not say which packages need the device location')
    expect('A package with a place written in' in firmware and f'runs from **{RELEASE}** on, the first release that allows **40 layers** by default' in firmware,
           f'R8 the firmware line does not say that a package with a place written in runs from {RELEASE} on, because of the 40 layers')
    expect('refuse' in firmware, 'R8 the firmware line does not say what an older firmware does')
    expect('`data[0].location: unknown field`' in firmware, 'R8 the firmware line does not give the text an older firmware says')
    # R9 the lit windows
    lit = json.loads((HERE / 'reference' / 'city-lit-windows.json').read_text(encoding='utf-8'))['windows']
    expect(f'{len(lit)} of its 75 windows' in technical, f'R9 the text does not say that {len(lit)} of 75 windows are lit')
    expect('`windows`' in technical and 'w.day' in technical, 'R9 the text does not name the layer windows and the value w.day')
    # R10 the memory of a device
    memory = next((line for line in technical.splitlines() if line.startswith('- **Memory, on a device:**')), '')
    expect(memory != '', 'R10 there is no line "Memory, on a device"')
    # Sky City, 3.19.0, with the version that was measured (later versions of the package were not measured on a device)
    sky_city = f'Sky City {MEASURED_VERSION}'
    for text in (f'official release {FEATURE_RELEASE}', sky_city) + DEVICE_HEAP:
        expect(text in memory, f'R10 the heap on a device lacks: {text}')
    expect('Sky Hills was not measured' in limits, 'R10 the known limits do not say that Sky Hills was not measured')
    stack = next((line for line in technical.splitlines() if line.startswith('- **Loop stack, on a device:**')), '')
    for text in (f'official release {FEATURE_RELEASE}', 'Sky City') + DEVICE_STACK:
        expect(text in stack, f'R10 the loop stack on a device lacks: {text}')
    # (a number that two packages share is named for each of them)
    named = collections.Counter(grouped(number) for numbers in HOST_MEMORY.values() for number in numbers)
    for number, times in named.items():
        expect(len(re.findall(rf'(?<![0-9,]){number}', technical)) >= times, f'R10 the host number {number} is not in the text {times} times')
    # R11 the storage
    sizes = {name: package_size(name) for name in PACKAGES}
    expect(all(size < FREE_STORAGE_KB * 1000 for size in sizes.values()), 'R11 a package does not fit in the free storage')
    expect(sum(sorted(sizes.values())[:2]) > FREE_STORAGE_KB * 1024, 'R11 two packages would fit in the free storage')
    for text in (f'about {FREE_STORAGE_KB} KB', 'an area of 1 MB', 'Each package fits; both together do not', 'remove one before you install the other'):
        expect(text in technical, f'R11 the storage text lacks: {text}')
    # R12 Open-Meteo
    for text in ('fewer than 10,000 calls a day, 5,000 an hour, 600 a minute and 300,000 a month', 'https://open-meteo.com/en/terms',
                 'https://open-meteo.com/en/licence', f'read on {READ_DATE}', 'CC BY 4.0', 'non-commercial'):
        expect(text in technical, f'R12 the Open-Meteo text lacks: {text}')
    expect(168 * 31 < 300_000 and 168 < 600, 'R12 the 168 requests a day are not far below the limits')
    # R13 commercial use
    expect(CONTACT in technical, 'R13 TECHNICAL.md lacks the sentence about commercial use')
    expect(not EMAIL.search(technical), 'R13 an e-mail address is in TECHNICAL.md')
    # R15 what a person sees before the first fetch worked: a yellow sky, as the manifests say
    for theme in THEMES:
        expect(next(layer for layer in manifest(theme)['layers'] if layer['id'] == 'sky')['fill'].lower() == '#f2d21e', f'R15 the sky of {theme} is not yellow with no data')
    expect('Until the first fetch has worked the sky is yellow' in technical, 'R15 the text does not say that the sky is yellow before the first fetch')
    # R14 the repository and its CI
    expect(REPOSITORY in technical and f'git clone {REPOSITORY}' in technical, 'R14 the text does not name the repository and its clone command')
    ci = ROOT / '.github' / 'workflows' / 'tests.yml'
    expect(ci.exists(), 'R14 .github/workflows/tests.yml does not exist')
    if ci.exists():
        workflow = ci.read_text(encoding='utf-8')
        expect(f'ref: {CLONE_TAG}' in workflow and 'repository: giovi321/smalltv-mod' in workflow, f'R14 the CI file does not check out smalltv-mod at {CLONE_TAG}')
        expect(workflow.count(f'ref: {CLONE_TAG}') == 1, f'R14 the CI file has "ref: {CLONE_TAG}" {workflow.count(f"ref: {CLONE_TAG}")} times, not once')
        # the firmware before the feature, for the check that it refuses the packages that take their place from the TV (test_build B7)
        expect(workflow.count(f'ref: v{BEFORE_RELEASE}') == 1 and 'SMALLTV_MOD_NO_LOCATION' in workflow,
               f'R14 the CI file does not check out v{BEFORE_RELEASE} once and pass it as SMALLTV_MOD_NO_LOCATION')
        expect('SMALLTV_MOD_NO_LOCATION' in technical and f'v{BEFORE_RELEASE}' in technical, f'R14 TECHNICAL.md does not name SMALLTV_MOD_NO_LOCATION and v{BEFORE_RELEASE}')
        expect('sh tests/run.sh all' in workflow, 'R14 the CI file does not run tests/run.sh all')
        expect('sh tests/run.sh all' in technical, 'R14 the text does not name sh tests/run.sh all')
        # the commands that the text and the CI file share, word for word
        for command in (LIBRARIES_COMMAND, 'sudo apt-get install -y g++-multilib', 'pip install -r requirements.txt', 'pip install platformio==6.2.0',
                        'export SMALLTV_ARDUINOJSON_INCLUDE="$HOME/.platformio/lib/ArduinoJson/src"',
                        'export SMALLTV_GFX_INCLUDE="$HOME/.platformio/lib/GFX Library for Arduino/src"'):
            expect(command in workflow, f'R14 the CI file lacks: {command}')
            expect(command in technical, f'R14 TECHNICAL.md lacks: {command}')
        # what a stranger can trust of the CI file: no write permission, no secret, the actions pinned to a version
        expect('permissions:\n  contents: read' in workflow, 'R14 the CI file does not limit the token to read-only')
        expect('secrets.' not in workflow and 'pull_request_target' not in workflow, 'R14 the CI file uses a secret or pull_request_target')
        for line in workflow.splitlines():
            match = re.search(r'uses:\s*(\S+)', line)
            if match:
                expect(re.fullmatch(r'actions/[a-z-]+@v\d+', match.group(1)) is not None, f'R14 an action is not pinned to a version: {match.group(1)}')

    # R24 the download page
    download = section(technical, 'The download page')
    for text in (PAGE, 'SHA-256', '`web/assemble.mjs`', 'python3 generator/website.py --out out/site', 'python3 -m http.server -d out/site',
                 'http://localhost:8000/', '**GitHub Actions**', 'content security policy', 'no cookies', 'only the two standard packages'):
        expect(text in download, f'R24 the chapter about the download page lacks: {text}')
    for name in ('web/assemble.mjs', 'web/app.js', 'web/index.html', 'generator/website.py', 'tests/web/package.json',
                 'tests/web/test_page.cjs', 'tests/web/test_assemble.mjs', 'tests/test_website.py'):
        expect((ROOT / name).exists(), f'R24 {name} does not exist')
    tests = section(technical, 'Run the tests')
    for text in ('sh tests/run.sh web', 'npm ci', 'npx playwright install chromium', '`SKY_SITE`', '`SKIPPED`', 'Node'):
        expect(text in tests, f'R24 "Run the tests" lacks: {text}')
    for text in ('| `web/` |', 'GitHub Pages'):
        expect(text in section(technical, 'What is in this repository'), f'R24 the table of the repository lacks: {text}')

    # R16 the place
    expect(place != '', 'R16 there is no section "Set your place"')
    expect(len(place.splitlines()) <= 34 and len(place) <= 3200, f'R16 "Set your place" is not short ({len(place.splitlines())} lines, {len(place)} characters)')
    for text in ('**Device location**', '**Clock & night mode**', '**Send the device location to api.open-meteo.com**', 'tick', 'with 2 decimals',
                 'the saved setting is not rounded'):
        expect(text in place, f'R16 "Set your place" lacks: {text}')
    expect('4 decimals' not in place, 'R16 "Set your place" still says 4 decimals: the firmware sends 2')
    for text in ('--lat', 'python3', 'Python'):
        expect(text not in place, f'R16 "Set your place" is about the TV, not about a build: {text}')
    expect(older != '', 'R16 there is no section "Older firmware: a place of your own"')
    for text in ('generator/build.py --lat 48.9 --lon 2.4 --out', 'tools/smalltv_theme.py', 'take their place from the TV', f'**{RELEASE}**',
                 'Edit and repack', 'delete `"location": true`'):
        expect(text in older, f'R16 the section for older firmware lacks: {text}')
    # the firmware that this section is for: the releases from 40 layers up to the one before the device location
    expect(f'**{RELEASE}** and **{BEFORE_RELEASE}**' in older, f'R16 the section for older firmware does not name {RELEASE} and {BEFORE_RELEASE}')
    privacy = sent.partition('### Privacy\n')[2].strip()           # (the last part of the chapter)
    for text in ('sends its location', '`api.open-meteo.com`', '2 decimals', 'plain `http://`', 'only after you tick', 'is not rounded'):
        expect(text in privacy, f'R16 the privacy sentence lacks: {text}')
    expect('4 decimals' not in privacy, 'R16 the privacy sentence says 4 decimals: the firmware sends 2')
    # a package with a place written in sends that place: the weather service always needs a place. Only the source of the place differs.
    for text in ('A package with a place written in sends that place instead', "does not read the TV's location setting"):
        expect(text in privacy, f'R16 the privacy sentence lacks: {text}')
    expect('sends no location' not in technical and 'send no location' not in technical and 'sends no location' not in read('README.md'),
           'R16 a text says that a package with a place written in sends no location (it sends that place)')
    expect("(it does not read the TV's location setting)" in older, "R16 the section for older firmware does not say that a package with a place does not read the TV's location setting")
    expect(len(re.findall(r'[.!?](?:\s|$)', privacy)) <= 3, 'R16 the privacy text is longer than two or three sentences')
    before = next((line for line in technical.splitlines() if line.startswith('**Before you tick the box')), '')
    for text in ('Before you tick the box, or with no location set on the TV', 'the sky is yellow', 'the moon', '`--/--`', '`--mm`',
                 'soft bar', '`noconsent`', '`nolocation`', 'no request is made', 'the box is checked first'):
        expect(text in before, f'R16 the text about the screen before the tick lacks: {text}')
    expect('| `packages/` |' in technical and '| `tools/' not in technical, 'R16 the table of the repository lists packages/ and no tools/')

    # R17 how fast the weather comes after the tick, and the steps after a failed fetch
    install = section(technical, 'Install or update a theme')
    appears = section(technical, 'When the weather appears')
    expect('within about 5 seconds' in before and before in appears, 'R17 the text does not say that the weather comes within about 5 seconds of the tick or the location')
    for match in re.finditer(r'1, 2, 4 and 8 minutes', technical):
        paragraph = technical[:match.start()].split('\n\n')[-1] + technical[match.start():].split('\n\n')[0]
        expect('failed' in paragraph, 'R17 "1, 2, 4 and 8 minutes" is not tied to a fetch that really failed')
    expect('really failed' in appears, 'R17 the text does not say that the steps of 1, 2, 4 and 8 minutes are for a fetch that really failed')

    # R18 the update of a theme: the ID is the same, so the old package is removed first, and the box is off after the new install
    update = next((paragraph for paragraph in install.split('\n\n') if paragraph.startswith('**Update a theme.**')), '')
    expect(update != '', 'R18 the Install section has no paragraph that starts with "**Update a theme.**"')
    for text in ('`sky-hills`', '`sky-city`', 'a package with a place of your own has the same ID', 'Theme ID already installed; remove it or use a new ID',
                 'Switch away from theme mode or untick it in the carousel before removing this theme', 'do not fit together',
                 'with the same host or with other ones', 'factory reset'):
        expect(text in update, f'R18 the paragraph about the update lacks: {text}')
    # R20 the web page open: a fetch needs free heap and is refused without it; the waits of a failed fetch bring the weather back
    page = next((paragraph for paragraph in appears.split('\n\n') if paragraph.startswith('**With the web page open.**')), '')
    expect(page != '', 'R20 the chapter "When the weather appears" has no paragraph that starts with "**With the web page open.**"')
    for text in ('is refused', 'failed fetch', '1, 2, 4 and 8 minutes', 'within about 10 minutes', 'at most an hour', '4,096 B'):
        expect(text in page, f'R20 the paragraph about the open web page lacks: {text}')
    for text in ('is expected to work with the page open', 'not measured with a browser'):
        expect(text in limits, f'R20 the known limits lack: {text}')
    # R22 the chapters
    names = re.findall(r'^## (.+)$', technical, re.M)
    expect(names == list(CHAPTERS), f'R22 the chapters are {names}')
    chapters = {name: section(technical, name) for name in names}
    for name, texts in CHAPTERS.items():
        for text in texts:
            homes = [other for other in names if text in chapters[other]]
            expect(homes == [name], f'R22 "{text.strip()}" belongs only in "{name}", it is in {homes}')
    for name, text in chapters.items():
        if name != LIMITS:
            expect(not OPEN_WORDS.search(text), f'R22 an open point is outside "{LIMITS}": {name}: {OPEN_WORDS.findall(text)}')
    needs = NO_REQUIREMENT.findall(chapters.get('Requirements', ''))
    expect(not needs, f'R22 the requirements hold more than requirements: {needs}')
    # R21 no history
    for text in HISTORY:
        expect(text not in technical, f'R21 the text tells history: {text}')
    expect(set(DATE.findall(technical)) == {READ_DATE}, f'R21 the dates are {sorted(set(DATE.findall(technical)))}, expected only {READ_DATE}')
    # R19 the moon: time.moon is the mean month, so the picture can be a day off
    expect('0.75 days early or 0.4 days late' in technical and 'one of eight' in technical,
           'R19 the text does not say how far the moon of time.moon can be off (0.75 days early or 0.4 days late) and that the picture is one of eight')

    fill_ins = set(re.findall(r'FILL_IN\(([a-z-]+)\)', technical))
    expect(fill_ins == EXPECTED_FILL_INS, f'R6 the FILL_IN marks are {sorted(fill_ins)}, expected {sorted(EXPECTED_FILL_INS)}')
    for line in technical.splitlines():
        expect('FILL_IN' not in line or re.search(r'FILL_IN\([a-z-]+\)', line), f'R6 a FILL_IN without its name: {line[:60]}')
    return found


class ShortReadme(unittest.TestCase):
    def test_the_readme_is_supported(self):
        self.assertEqual(readme_problems(read('README.md'), read('TECHNICAL.md')), [])

    def test_the_links_and_anchors_of_the_readme(self):
        self.assertEqual(link_problems('README.md'), [])

    def test_the_readme_links_to_the_technical_part_and_back(self):
        self.assertTrue((ROOT / 'TECHNICAL.md').exists())
        self.assertTrue(links_to(read('README.md'), 'TECHNICAL.md'))
        self.assertTrue(links_to(read('TECHNICAL.md'), 'README.md'))

    def test_the_readme_installs_what_the_technical_part_describes(self):
        # the same two sources, the same host as the manifests
        for theme in THEMES:
            for source in manifest(theme)['data']:
                self.assertIs(source['location'], True)
                self.assertTrue(source['url'].startswith('http://api.open-meteo.com/'))
        self.assertIn('api.open-meteo.com', read('README.md'))


class TechnicalClaims(unittest.TestCase):
    def test_the_technical_part_is_supported(self):
        self.assertEqual(problems(read('TECHNICAL.md')), [])

    def test_the_links_and_anchors_of_the_technical_part(self):
        self.assertEqual(link_problems('TECHNICAL.md'), [])

    def test_the_packages_hold_the_same_manifests_as_the_folders(self):
        for theme in THEMES:
            entries = dict(package_lib.read_package((ROOT / 'packages' / f'{theme}.stheme').read_bytes()))
            self.assertEqual(json.loads(entries['theme.json']), manifest(theme))

    def test_the_license_has_the_notice_and_the_official_text(self):
        text = (ROOT / 'LICENSE').read_text(encoding='utf-8')
        self.assertIn('Creative Commons Attribution-NonCommercial 4.0 International', text)
        self.assertIn('Copyright (c) sanerdemirel', text)
        self.assertIn('Section 1 -- Definitions.', text)
        self.assertIn('Commercial use needs the author', text)
        self.assertIn(CONTACT, text)
        self.assertNotIn('FILL_IN', text)
        self.assertIsNone(EMAIL.search(text), EMAIL.search(text))
        self.assertTrue((ROOT / 'generator' / 'fonts' / 'OFL-arvo.txt').exists())
        self.assertIn('SIL OPEN FONT LICENSE Version 1.1', (ROOT / 'generator' / 'fonts' / 'OFL-arvo.txt').read_text(encoding='utf-8'))

    def test_the_pillow_requirement_is_the_same_in_both_places(self):
        lines = [line for line in (ROOT / 'requirements.txt').read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
        self.assertEqual(lines, ['Pillow>=11,<14'])
        self.assertIn('Pillow 11 to 13', read('TECHNICAL.md'))

    def test_both_themes_are_version_1_2_0(self):
        """All four packages have the same version."""
        for theme in THEMES:
            self.assertEqual(manifest(theme)['theme']['version'], '1.2.0', theme)
            entries = dict(package_lib.read_package((ROOT / 'packages' / f'{theme}.stheme').read_bytes()))
            self.assertEqual(json.loads(entries['theme.json'])['theme']['version'], '1.2.0', theme)
            self.assertEqual(twelve_manifest(theme)['theme']['version'], '1.2.0', f'{theme}-12h')

    def test_the_author_names_the_font(self):
        for theme in THEMES:
            author = manifest(theme)['theme']['author']
            self.assertIn('sanerdemirel', author)
            self.assertIn('Arvo Bold', author)
            self.assertLessEqual(len(author), 96)


class TheShortChecksCanFail(unittest.TestCase):
    """One damage at a time to a copy of README.md (or of a manifest): the checks must report it."""

    def setUp(self):
        self.readme = read('README.md')
        self.technical = read('TECHNICAL.md')

    def damaged(self, old, new, label=None):
        self.assertIn(old, self.readme, old)
        return readme_problems(self.readme.replace(old, new, 1), self.technical)

    def caught(self, old, new, code):
        found = self.damaged(old, new)
        self.assertTrue(any(code in p for p in found), f'{old!r} -> {new!r}: {found}')

    def test_a_wrong_wind_number(self):
        self.caught('Below about 20 km/h', 'Below about 25 km/h', 'S2')
        self.caught('From about 39 km/h', 'From about 40 km/h', 'S2')

    def test_a_wrong_interval(self):
        self.caught('every 10 minutes', 'every 30 minutes', 'S5')
        self.caught('the high and low every hour', 'the high and low every two hours', 'S5')
        self.caught('last 15 minutes', 'last 30 minutes', 'S5')

    def test_a_wrong_stale_time(self):
        self.caught('at least 30 minutes old', 'at least two hours old', 'S5')
        self.caught('at least 30 minutes old', 'at least an hour old', 'S5')

    def test_a_row_is_gone(self):
        self.caught('| Drizzle |', '| Mist |', 'S3')
        self.caught('| Heavy snow |', '| Hail |', 'S3')

    def test_the_cloud_counts_changed(self):
        self.caught('with one small cloud', 'with a small cloud', 'S3')
        self.caught('with two clouds', 'with a few clouds', 'S3')

    def test_the_half_of_the_sky_changed(self):
        self.caught('half of the sky', 'a third of the sky', 'S4')

    def test_the_links_are_checked(self):
        self.assertTrue(any('S1' in p for p in readme_problems(self.readme.replace('(TECHNICAL.md)', '(OTHER.md)'), self.technical)))

    def test_a_new_fill_in(self):
        self.caught('Credits and licence', 'Credits FILL_IN(speed) and licence', 'S1')
        self.caught(f'**{FEATURE_RELEASE}** or newer', '**FILL_IN(release)** or newer', 'S1')
        self.caught(f'**{FEATURE_RELEASE}** or newer', '**3.18.0** or newer', 'S7')

    def test_the_picture_set_changed(self):
        self.caught('![Sky City, rain](pictures/sky-city/rain.gif)', '', 'S1')

    def test_the_privacy_lines_changed(self):
        self.caught('about 1 km', 'about 10 m', 'S8')
        self.caught('without encryption', 'with encryption', 'S8')
        self.caught('only after you tick the box', 'always', 'S8')

    def test_an_email_address_is_found(self):
        self.caught('open an issue', 'write to someone@example.com or open an issue', 'S1')

    def test_the_readme_grows_too_long(self):
        self.assertTrue(any('S1' in p and 'short' in p for p in readme_problems(self.readme + '\nline\n' * MAX_README_LINES, self.technical)))

    def test_the_text_on_the_screen_changed(self):
        self.caught('Yellow sky', 'Blue sky', 'S6')
        self.caught('lit windows in Sky City', 'lit windows in Sky Hills', 'S6')

    def test_the_open_page_sentence_changed(self):
        self.caught(' If it does not, close the web page of your TV. The weather then comes by itself, within about 10 minutes (the high and low can take longer).', '', 'S10')
        self.caught('close the web page of your TV', 'wait', 'S10')
        self.caught('within about 10 minutes', 'within about 2 hours', 'S10')
        self.caught('within about 10 minutes', 'within about 10 minutes (9,512 bytes)', 'S10')
        self.caught('(the high and low can take longer)', '', 'S10')
        self.caught('The weather appears within a few minutes.', 'The weather appears at once.', 'S10')
        self.caught('The weather appears within a few minutes.', 'The weather appears after a few seconds.', 'S10')
        self.caught('The weather appears within a few minutes. ', '', 'S10')

    def test_the_moon_claim_changed(self):
        self.caught('the moon in about its real phase', 'the moon in its real phase', 'S6')
        self.caught('the moon in about its real phase', 'the moon', 'S6')

    def test_the_clock_lines_changed(self):
        self.caught('`sky-city-12h.stheme`', '`sky-city-12.stheme`', 'S11')
        self.caught('**Change between 24 and 12 hours?**', '**Another clock?**', 'S11')
        self.caught('install the other file', 'use the other file', 'S11')
        self.caught('Sky Clock', 'another font', 'S11')
        self.caught('## Install', 'On cold days AM/PM is smaller.\n\n## Install', 'S11')
        self.caught(f'({CLOCK_PICTURE})', '(pictures/sky-city/rain.gif)', 'S1')

    def test_the_update_line_changed(self):
        self.caught('Switch to another clock, click **Remove**', 'Click **Remove**', 'S9')
        self.caught('click **Remove**', 'click Remove', 'S9')
        self.caught('install the new file', 'install the file', 'S9')
        self.caught('tick the box again', 'leave the box as it is', 'S9')
        self.caught('**Update to a newer version of a theme?**', '**Newer version of a theme?**', 'S9')
        # the steps in another order
        self.caught('click **Remove**, install the new file as above, and tick the box again',
                    'install the new file as above, click **Remove**, and tick the box again', 'S9')

    def test_the_download_page_and_the_units_changed(self):
        self.caught(f'[download page]({PAGE})', '[download page](https://example.com/)', 'S12 step 1')
        self.caught(f'[**Download**]({PAGE})', '[**Download**](https://example.com/)', 'S12 the row')
        self.caught(f'[**Download**]({PAGE}) · [Install](#install)', f'[Install](#install) · [**Download**]({PAGE})', 'S12 the row')
        self.caught(f'[**Download**]({PAGE}) · ', '', 'S12 the row')
        self.caught('°C or °F', '°C', 'S12')
        self.caught('mm or inch', 'mm', 'S12')
        self.caught('in °C, or in °F if you chose that', 'in °C', 'S12')
        self.caught('or **in** for inch', 'or centimetres', 'S12')

    def test_the_link_checks_can_fail(self):
        import tempfile
        import test_readme as me
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'A.md').write_text('# A\n\n[x](#nope) [y](B.md#nope) [z](missing.md) [ok](B.md#b-heading) [ok2](#a)\n```sh\n# not a heading\n```\n', encoding='utf-8')
            (Path(folder) / 'B.md').write_text('# B\n\n## B heading\n', encoding='utf-8')
            old = me.ROOT
            me.ROOT = Path(folder)
            try:
                found = me.link_problems('A.md')
            finally:
                me.ROOT = old
        self.assertEqual(sorted(p[:2] for p in found), ['L1', 'L2', 'L3'], found)

    def test_a_changed_manifest_number_is_found(self):
        """The README says about 20 and about 39: a manifest with other wind numbers (every place that holds one) is not the README's."""
        import copy
        real = manifest('sky-hills')
        for old, new in ((19.5, 25), (39, 45)):
            data = copy.deepcopy(real)
            for layer in data['layers']:
                for rule in layer.get('show', []):
                    rule['in'] = [[new if lo == old else lo, hi] for lo, hi in rule['in']]
                for bind in layer.get('bind', {}).values():
                    for stop in bind.get('stops', []):
                        if stop.get('at') == old:
                            stop['at'] = new
            original = manifest
            globals()['manifest'] = lambda theme, data=data: data if theme == 'sky-hills' else original(theme)
            try:
                self.assertTrue(any('S2' in p for p in readme_problems(self.readme, self.technical)), (old, new))
            finally:
                globals()['manifest'] = original


class TheChecksCanFail(unittest.TestCase):
    """One damage at a time to a copy of TECHNICAL.md: the checks must report it."""

    def setUp(self):
        self.technical = read('TECHNICAL.md')

    def damaged(self, old, new):
        self.assertIn(old, self.technical, old)
        return problems(self.technical.replace(old, new, 1))

    def test_a_wrong_byte_count(self):
        self.assertTrue(any('R1' in p for p in self.damaged('The weather URL above is 192 bytes', 'The weather URL above is 193 bytes')))
        self.assertTrue(any('R1' in p for p in self.damaged('With that place the weather URL is 190 bytes', 'With that place the weather URL is 189 bytes')))
        self.assertTrue(any('R1' in p for p in self.damaged('makes 195 bytes', 'makes 199 bytes')))
        self.assertTrue(any('R1' in p for p in self.damaged('(199 bytes at most)', '(195 bytes at most)')))
        self.assertTrue(any('R1' in p for p in self.damaged('142 bytes as written and 145 bytes', '142 bytes as written and 149 bytes')))

    def test_the_old_four_decimal_counts_are_found(self):
        self.assertTrue(any('R1' in p for p in self.damaged('`{lat}` as 6 bytes and `{lon}` as 7', '`{lat}` as 8 bytes and `{lon}` as 9')))
        self.assertTrue(any('R16' in p for p in self.damaged('with 2 decimals', 'with 4 decimals')))
        self.assertTrue(any('R16' in p for p in self.damaged('2 decimals (about 1 km', '4 decimals (about 1 km')))

    def test_a_wrong_layer_count(self):
        self.assertTrue(any('35 layers for the hills' in p for p in self.damaged('Sky Hills has 35 layers and Sky City has 36', 'Sky Hills has 35 layers and Sky City has 35')))

    def test_a_wrong_wind_speed(self):
        self.assertTrue(any('wind speeds' in p for p in self.damaged('above 19.5 km/h', 'above 20 km/h')))

    def test_a_wrong_stale_time(self):
        self.assertTrue(any('stale-data time' in p for p in self.damaged('worked for 30 minutes', 'worked for 30 seconds')))

    def test_a_wrong_package_size(self):
        size = package_size('sky-hills')
        self.assertTrue(any('R4' in p for p in self.damaged(f'{size:,} bytes', f'{size + 1:,} bytes')))
        city = package_size('sky-city')
        self.assertTrue(any('R4' in p for p in self.damaged(f'`packages/sky-city.stheme` is {city:,} bytes', f'`packages/sky-city.stheme` is {city + 1:,} bytes')))

    def test_the_12_hour_text_changed(self):
        def r(code, old, new):
            return any(code in p for p in self.damaged(old, new))
        size = package_size('sky-city-12h')
        self.assertTrue(r('R4', f'{size:,} bytes', f'{size + 1:,} bytes'))
        self.assertTrue(r('R23', f'{COLD_PRINTED} or lower', f'{COLD_PRINTED - 1} or lower'))
        self.assertTrue(r('R23', 'The 12-hour packages have one layer more each', 'The 12-hour packages have the same layers'))
        self.assertTrue(r('R23', 'were not measured on a device yet', 'were measured on a device'))
        self.assertTrue(r('R23', '`--small 11`', '`--small 12`'))
        self.assertTrue(r('R23', 'hinting and kerning', 'nothing'))
        self.assertTrue(r('R10', '2,584 B', '2,512 B'))

    def test_a_package_that_is_not_there_is_named(self):
        self.assertTrue(any('R25' in p for p in self.damaged('`sky-hills-12h.stheme` is', '`packages/sky-hills-12h.stheme` is')))
        self.assertTrue(any('R25' in p for p in self.damaged('The two standard packages', 'The four packages')))

    def test_the_download_page_chapter_changed(self):
        for old, new in (('python3 generator/website.py --out out/site', 'python3 generator/site.py'), ('**GitHub Actions**', 'a branch'),
                         ('only the two standard packages', 'all packages'), ('`SKY_SITE`', '`SITE`'), ('| `web/` |', '| `page/` |')):
            self.assertTrue(any('R24' in p for p in self.damaged(old, new)), old)

    def test_a_missing_field(self):
        self.assertTrue(any('R3' in p for p in self.damaged('| `w.mid` | `current.cloud_cover_mid` |', '| `w.mid` | `current.cloud_cover_low` |')))

    def test_the_rain_row_changed(self):
        self.assertTrue(any('R3' in p and 'rain' in p for p in self.damaged('preceding 15 minutes', 'whole day')))
        self.assertTrue(any('R3' in p for p in self.damaged('with snow and showers', 'without snow')))

    def test_a_missing_picture(self):
        self.assertTrue(any('R5' in p for p in self.damaged('![Sky City: the weather states by day and by night](pictures/sky-city/weather-grid.png)', '')))

    def test_the_title_and_the_first_line(self):
        self.assertTrue(any('R0' in p for p in self.damaged('(README.md)', '(OTHER.md)')))
        self.assertTrue(any('R0' in p for p in problems(self.technical.replace('technical', 'long', 1))))

    def test_a_new_fill_in(self):
        self.assertTrue(any('R6' in p for p in self.damaged('Network:**', 'Network FILL_IN(speed):**')))

    def test_a_fill_in_that_came_back(self):
        # a mark that came back where a measured number is
        self.assertTrue(any('R6' in p for p in self.damaged('21 hours', 'FILL_IN(long-run)')))
        # a mark that came back where the release is named
        self.assertTrue(any('R6' in p for p in self.damaged(f'**{FEATURE_RELEASE}**', '**FILL_IN(release)**')))

    def test_a_wrong_release(self):
        self.assertTrue(any('R8' in p for p in self.damaged(f'smalltv-mod **{FEATURE_RELEASE}** or later', 'smalltv-mod **0.0.1** or later')))
        # the sentence that says from which release the packages with a place written in run
        self.assertTrue(any('R8' in p for p in self.damaged(f'runs from **{RELEASE}** on', 'runs from **3.15.0** on')))
        self.assertTrue(any('R8' in p for p in self.damaged(f'runs from **{RELEASE}** on', 'runs on every release')))
        self.assertTrue(any('R8' in p for p in self.damaged('allows **40 layers** by default', 'allows **32 layers** by default')))
        self.assertTrue(any('R8' in p for p in self.damaged('`data[0].location: unknown field`', 'an error')))

    def test_a_wrong_clone_tag(self):
        self.assertTrue(any('R8' in p for p in self.damaged(f'git clone --branch {CLONE_TAG}', 'git clone --branch v0.0.1')))

    def test_the_place_text_changed(self):
        # (each phrase is damaged where "Set your place" has it: the install text names the same controls once more)
        self.assertTrue(any('R16' in p for p in self.damaged('choose the theme and tick **Send the device location to api.open-meteo.com**', 'choose the theme and tick **the box**')))
        self.assertTrue(any('R16' in p for p in self.damaged('1. On the TV\'s web page open **Clock & night mode**', '1. On the TV\'s web page open **Display**')))
        self.assertTrue(any('R16' in p for p in self.damaged('fill in **Device location** (latitude and longitude, or search for a place)', 'fill in the place')))
        self.assertTrue(any('R16' in p for p in self.damaged('## Older firmware: a place of your own', '## Fixed places')))

    def test_a_build_in_set_your_place(self):
        # (text put in front of the heading after "Set your place" ends up in "Set your place")
        self.assertTrue(any('R16' in p and 'not about a build' in p for p in self.damaged('## When the weather appears', 'Use `python3 generator/build.py`.\n\n## When the weather appears')))

    def test_the_privacy_sentence_changed(self):
        self.assertTrue(any('R16' in p for p in self.damaged('over plain `http://`, and only after', 'over `https://`, and only after')))
        self.assertTrue(any('R16' in p for p in self.damaged('only after you tick', 'always')))
        self.assertTrue(any('R16' in p for p in self.damaged('is not rounded)', 'is rounded too)')))

    def test_a_package_with_a_place_still_sends_a_place(self):
        # the weather service always needs a place: a package with a place written in sends that place, not nothing
        self.assertTrue(any('R16' in p for p in self.damaged('A package with a place written in sends that place instead', 'A package with a place written in sends no location')))
        self.assertTrue(any('R16' in p for p in self.damaged("and does not read the TV's location setting", 'and needs no setting')))
        self.assertTrue(any('R16' in p for p in self.damaged("(it does not read the TV's location setting)", ', sends no location,')))
        self.assertTrue(any('R16' in p for p in self.damaged("(it does not read the TV's location setting)", '(it sends nothing)')))

    def test_the_text_about_the_screen_before_the_tick_changed(self):
        self.assertTrue(any('R16' in p for p in self.damaged('the sky is yellow, the moon is shown', 'the sky is blue, the moon is shown')))
        self.assertTrue(any('R16' in p for p in self.damaged('`--/--`', '`0/0`')))

    def test_the_waiting_times_changed(self):
        self.assertTrue(any('R17' in p for p in self.damaged('within about 5 seconds', 'within 15 minutes')))
        self.assertTrue(any('R17' in p for p in self.damaged('really failed', 'did not work')))
        self.assertTrue(any('R17' in p for p in problems(self.technical + '\nAfter the tick the TV tries again after 1, 2, 4 and 8 minutes.\n')))

    def test_the_update_paragraph_changed(self):
        for old, new in (('**Update a theme.**', '**Replace a theme.**'),
                         ('Theme ID already installed; remove it or use a new ID', 'The ID is taken'),
                         ('Switch away from theme mode or untick it in the carousel before removing this theme', 'Stop it first'),
                         ('with the same host or with other ones', 'with other hosts'),
                         ('factory reset', 'reboot'),
                         ('do not fit together', 'fit together'),
                         ('a package with a place of your own has the same ID', 'a package with a place of your own has another ID')):
            self.assertTrue(any('R18' in p for p in self.damaged(old, new)), (old, new))

    def test_the_open_page_paragraph_changed(self):
        for old, new in (('**With the web page open.**', '**With the page open.**'), ('is refused', 'is slow'), ('at most an hour', 'at most a minute'),
                         ('4,096 B', '4,000 B'), ('is expected to work with the page open', 'works with the page open'),
                         ('not measured with a browser', 'measured with a browser')):
            self.assertTrue(any('R20' in p for p in self.damaged(old, new)), (old, new))

    def test_a_text_in_the_wrong_chapter(self):
        def r22(old, new):
            return [p for p in self.damaged(old, new) if 'R22' in p]
        # a chapter with another name, and one that is missing
        self.assertTrue(r22('## Requirements', '## Requirements and more'))
        self.assertTrue(r22('## Memory and storage\n', ''))
        # one chapter too many, and two in the wrong order (every text still in its chapter)
        self.assertTrue(any('the chapters are' in p for p in r22('## Run the tests', '## Extra\n\nNothing.\n\n## Run the tests')))
        build = '## Build it yourself\n' + section(self.technical, 'Build it yourself')
        self.assertTrue(any('the chapters are' in p for p in problems(self.technical.replace(build, '') + '\n' + build)))
        # an open point and a measurement among the requirements (the text goes to the end of that chapter)
        self.assertTrue(any('open point' in p for p in r22('## Install or update a theme', 'The cause is not known.\n\n## Install or update a theme')))
        self.assertTrue(any('more than requirements' in p for p in r22('## Install or update a theme', '5 B were measured.\n\n## Install or update a theme')))
        # an open point in any other chapter
        self.assertTrue(any('open point' in p for p in r22('## Build it yourself', '## Build it yourself\n\nThis was not tested.')))
        # a fact in a second place
        self.assertTrue(any('belongs only in' in p for p in r22('## Build it yourself', '## Build it yourself\n\nabout 819 KB')))

    def test_history_that_came_back(self):
        for text in HISTORY + ('17 December 2026', '3 May 2027'):
            self.assertTrue(any('R21' in p for p in problems(self.technical + f'\nOnce there was: {text}.\n')), text)
        # the one date that has to stay: the limits of Open-Meteo are those of that day
        self.assertTrue(any('R21' in p for p in self.damaged(f'read on {READ_DATE}', 'read')))

    def test_the_moon_text_changed(self):
        self.assertTrue(any('R19' in p for p in self.damaged('0.75 days early or 0.4 days late', 'a few minutes off')))
        self.assertTrue(any('R19' in p for p in self.damaged('one of eight', 'one of many')))

    def test_the_text_about_the_older_firmware_changed(self):
        self.assertTrue(any('R16' in p for p in self.damaged(f'**{RELEASE}** and **{BEFORE_RELEASE}**', f'**{RELEASE}** and **3.18.1**')))

    def test_the_text_about_which_check_comes_first_changed(self):
        self.assertTrue(any('R16' in p for p in self.damaged('the box is checked first', 'the location is checked first')))

    def test_a_wrong_number_of_lit_windows(self):
        self.assertTrue(any('R9' in p for p in self.damaged('38 of its 75 windows', '39 of its 75 windows')))

    def test_the_device_measurement_changed(self):
        for text in DEVICE_HEAP + DEVICE_STACK:
            self.assertTrue(any('R10' in p for p in self.damaged(text, text[:-1] + '#')), text)
        for text in ('official release 3.19.0', 'Sky City 1.1.0'):
            self.assertTrue(any('R10' in p for p in self.damaged(text, text.replace('1', '2', 1))), text)
        self.assertTrue(any('R10' in p for p in self.damaged('Sky Hills was not measured', 'Sky Hills was measured')))
        self.assertTrue(any('R10' in p for p in self.damaged('- **Loop stack, on a device:**', '- **Stack:**')))

    def test_a_wrong_host_number(self):
        self.assertTrue(any('R10' in p for p in self.damaged('2,512 B', '2,440 B')))

    def test_the_storage_text_changed(self):
        self.assertTrue(any('R11' in p for p in self.damaged('Each package fits; both together do not', 'Both fit')))
        self.assertTrue(any('R11' in p for p in self.damaged('about 819 KB', 'about 1,819 KB')))

    def test_the_open_meteo_limits_changed(self):
        self.assertTrue(any('R12' in p for p in self.damaged('600 a minute', '6,000 a minute')))

    def test_the_contact_sentence_changed(self):
        self.assertTrue(any('R13' in p for p in self.damaged('I will then suggest a private way to talk.', 'Write to me.')))

    def test_an_email_address_is_found(self):
        self.assertTrue(any('R13' in p and 'e-mail' in p for p in self.damaged('Open an issue in this repository', 'Write to someone@example.com or open an issue in this repository')))

    def test_the_repository_name_changed(self):
        self.assertTrue(any('R14' in p for p in self.damaged('git clone https://github.com/sanerdemirel/smalltv-sky-themes', 'git clone https://github.com/sanerdemirel/other-repo')))


@unittest.skipUnless(MOD, 'needs SMALLTV_MOD (a checkout of smalltv-mod)')
class AgainstSmalltvMod(unittest.TestCase):
    def setUp(self):
        self.mod = Path(MOD)
        self.readme = read('README.md')
        self.technical = read('TECHNICAL.md')
        self.docs = (self.mod / 'docs' / 'src' / 'content' / 'docs' / 'features' / 'themes.md').read_text(encoding='utf-8')
        self.page = (self.mod / 'src' / 'webui.html').read_text(encoding='utf-8')

    def test_the_install_steps_name_real_controls(self):
        self.assertEqual(control_problems(self.readme, self.page), [])
        names = install_controls(self.readme)
        for words in ('Display', 'Theme clocks', 'Install .stheme', 'Use theme', 'Clock & night mode', 'Device location', 'Timezone',
                      'Save settings'):
            self.assertIn(words, names, words)
        self.assertEqual(update_controls(self.readme), ['Remove'])
        # the technical part names the same controls once more
        for words in ('Device location', 'Clock & night mode', 'Send the device location to'):
            self.assertIn(words, self.technical, words)

    def test_the_controls_check_can_fail(self):
        for old, new in (('**Install .stheme**', '**Install theme**'), ('**Use theme**', '**Apply theme**'), ('**Device location**', '**Home place**'),
                         ('**Send the device location to api.open-meteo.com**', '**Send the device location to example.org**'),
                         ('**Theme clocks**', '**Clocks**'), ('**Save settings**', '**Store settings**'), ('**Remove**', '**Take away**')):
            self.assertIn(old, self.readme, old)
            self.assertTrue(control_problems(self.readme.replace(old, new, 1), self.page), (old, new))

    def test_the_device_location_in_the_docs(self):
        docs = self.docs
        for text in ('A source with `"location": true` may use `{lat}` and `{lon}` in its `url`', 'as a decimal number with 2\nplaces',
                     '`"fetchLast":"nolocation"`', '`"fetchLast":"noconsent"`', '**"Send the device location to `<host>`"**',
                     'off by default', 'A firmware without this feature refuses the whole theme', 'The URL is at most 200 bytes after it is filled in',
                     'The location goes out with 2 decimals (about 1 km)', 'the saved setting keeps its decimals',
                     'the source is looked at again every 5 seconds', 'A change counts at the next look, within 5 seconds',
                     'A source that failed is tried\nagain after 1, 2, 4 and 8 minutes'):
            self.assertIn(text, docs, text)
        # (the docs mention 4 decimals once more, as the reason for 2: "4 decimals (about 10 m) can name a house")
        self.assertIn('4\n  decimals (about 10 m) can name a house', docs)
        for text in ('`noconsent`', '`nolocation`', '2 decimals', 'within about 5 seconds', 'is not rounded'):
            self.assertIn(text, self.technical, text)

    def test_the_firmware_counts_the_place_as_the_technical_part_says(self):
        engine = (self.mod / 'src' / 'features' / 'theme' / 'ThemeEngine.h').read_text(encoding='utf-8')
        self.assertRegex(engine, rf'constexpr size_t LocationLatBytes = {len(LONGEST_LAT)};')
        self.assertRegex(engine, rf'constexpr size_t LocationLonBytes = {len(LONGEST_LON)};')
        data = (self.mod / 'src' / 'features' / 'theme' / 'ThemeData.h').read_text(encoding='utf-8')
        self.assertIn('2\n// decimals', data.split('// ---- the device location in a data URL')[1][:400], 'ThemeData.h: the location goes out with 2 decimals')
        self.assertIn('The saved setting is not rounded', data)
        self.assertIn('constexpr uint32_t SkipRecheckMs = 5000;', data)
        self.assertIn('with 2 decimals', self.technical)

    def test_the_screen_before_the_first_data_is_what_the_text_says(self):
        """No values at all (no location set, or the box not ticked: no request is made): drawn by the engine's own renderer, the sky
        is the yellow of the manifest, a picture of the moon is on it, and the bar sweeps (the pictures of 6 seconds are not all equal)."""
        sys.path.insert(0, str(HERE))
        sys.path.insert(0, str(self.mod / 'tools'))
        import tempfile
        from datetime import datetime, timezone
        from PIL import Image
        import render_lib
        from theme_native import run
        epoch = int(datetime.fromisoformat(render_lib.DAY).replace(tzinfo=timezone.utc).timestamp())
        for theme in THEMES:
            with tempfile.TemporaryDirectory() as scratch:
                raw = Path(scratch) / 'frames.rgb'
                run('preview', ROOT / 'packages' / f'{theme}.stheme', raw, epoch, 1, 6)
                data = raw.read_bytes()
            frames = [Image.frombytes('RGB', (240, 240), data[12 + i * 172800:12 + (i + 1) * 172800]) for i in range(6)]
            self.assertEqual(len(data), 12 + 6 * 172800)
            for frame in frames:
                self.assertEqual(frame.getpixel((2, 2)), (246, 210, 24), 'the sky is yellow')
                self.assertEqual(frame.getpixel((2, 2)), frames[0].getpixel((2, 2)))
            self.assertGreater(len({frame.tobytes() for frame in frames}), 1, 'the bar moves: the pictures of 6 seconds are not all equal')
            # the moon is on the sky: pale pixels (not the yellow) in the box of the moon, in every picture
            for frame in frames:
                pale = sum(1 for x in range(150, 210) for y in range(20, 70) if frame.getpixel((x, y))[2] > 150)
                self.assertGreater(pale, 500, 'the moon is shown')

    def test_the_moon_is_the_mean_moon(self):
        """time.moon counts from a reference new moon in mean months, whole days: the real moon can be early or late by the
        numbers of the documentation, and the clock's local time is read as UTC (TECHNICAL.md and README.md say "about")."""
        docs = ' '.join(self.docs.split())
        self.assertIn('the real moon is up to about 0.75 days early or 0.4 days late', docs)
        self.assertIn('which adds up to the offset (at most about half a day) to that error', docs)
        engine = (self.mod / 'src' / 'features' / 'theme' / 'ThemeEngine.cpp').read_text(encoding='utf-8')
        self.assertIn('modulo the mean synodic month', engine)
        self.assertIn('2551443', engine)
        self.assertIn('0.75 days early or 0.4 days late', self.technical)

    def test_an_update_is_remove_then_install_then_tick_again(self):
        """The same ID cannot be installed twice, a selected theme cannot be removed, and a removal and an install both switch the
        tick off: so an update of a theme is remove, install, tick (whatever hosts the new package has)."""
        web = (self.mod / 'src' / 'features' / 'theme' / 'ThemeWeb.cpp').read_text(encoding='utf-8')
        mode = (self.mod / 'src' / 'features' / 'theme' / 'ThemeMode.h').read_text(encoding='utf-8')
        install = function_body(web, 'void finishUpload()')
        delete = function_body(web, 'void deleteTheme()')
        self.assertIn('reply(409, "Theme ID already installed; remove it or use a new ID");', install)
        self.assertIn('g_themeMode.forgetRefusal(entry.id.c_str());', install)
        self.assertNotIn('consent', install)                  # the new index line is never written with the switch on
        self.assertIn('reply(409, "Switch away from theme mode or untick it in the carousel before removing this theme");', delete)
        self.assertIn('g_themeMode.forgetRefusal(id.c_str());', delete)
        self.assertIn('locationConsent_.set(id, false);', function_body(mode, 'void forgetRefusal(const char* id)'))
        for text in ('**A new install asks again**', 'removing it, clear its switch', 'A factory reset switches every switch off'):
            self.assertIn(text, ' '.join(self.docs.split()), text)
        self.assertIn('installing the theme again asks again', self.page)
        for name in ('Remove', 'Install .stheme'):
            self.assertIn(f'>{name}</button>', self.page)
        for text in ('Theme ID already installed; remove it or use a new ID',
                     'Switch away from theme mode or untick it in the carousel before removing this theme'):
            self.assertIn(text, self.technical)

    def test_the_tick_works_before_use_theme(self):
        """README.md step 4 chooses the theme, ticks the box and only then clicks Use theme: the tick is a request of its own
        that names the theme in the list and does not look at the selection or reload the theme."""
        web = (self.mod / 'src' / 'features' / 'theme' / 'ThemeWeb.cpp').read_text(encoding='utf-8')
        route = function_body(web, 'void setLocationConsent()')
        self.assertNotIn('settings->', route)
        self.assertNotIn('appInvalidate', route)
        self.assertIn('The package itself is not changed and the theme is not reloaded.', re.sub(r'\s*\n//\s*', ' ', web))
        # the page sends the tick at once, for the theme chosen in the list (not for the one that runs)
        self.assertIn("function themeLocationChanged(){var id=$('themeSelect').value;", self.page)
        self.assertRegex(self.page, r"themeRequest\('/api/\w+/location',body\)")
        self.assertIn('onchange="themeLocationChanged()"', self.page)
        step4 = next(line for line in section(self.readme, 'Install').splitlines() if line.startswith('4. '))
        self.assertLess(step4.index('tick'), step4.index('**Use theme**'))

    def test_a_refused_fetch_comes_back_within_the_interval(self):
        """A fetch that finds too little free heap is refused, which is a failed fetch: the waits are 1, 2, 4 and 8 minutes but never
        more than the interval of the source, then the interval. So with the web page closed again the weather (600 s) comes within
        10 minutes and the high and low (3600 s) within an hour. The floor of this engine is 4,096 B."""
        data = (self.mod / 'src' / 'features' / 'theme' / 'ThemeData.h').read_text(encoding='utf-8')
        mode = (self.mod / 'src' / 'features' / 'theme' / 'ThemeMode.cpp').read_text(encoding='utf-8')
        client = (self.mod / 'src' / 'features' / 'theme' / 'ThemeDataClient.cpp').read_text(encoding='utf-8')
        for text in ('constexpr uint32_t FetchFreeHeap = 4096;', 'constexpr uint32_t RetryFirstWaitMs = 60000;', 'constexpr uint8_t RetryShortWaits = 4;'):
            self.assertIn(text, data)
        wait = function_body(data, 'inline uint32_t fetchWaitMs(')
        for text in ('if (failures > RetryShortWaits) return intervalMs;', 'const uint32_t retryMs = RetryFirstWaitMs << (failures - 1);',
                     'return retryMs < intervalMs ? retryMs : intervalMs;'):
            self.assertIn(text, wait)
        self.assertIn('} else if (!startThemeDataFetch(request)) request->finish(false);', mode)     # a refusal ends as a failed fetch
        self.assertIn('if (ESP.getFreeHeap() < smalltv::FetchFreeHeap || platformMaxFreeBlock() < smalltv::FetchLargestBlock) {\n    noteFetch(Outcome::Refused);\n    return false;', client)
        for interval, longest in ((600, 600), (3600, 3600)):
            waits = [min(60 * 2 ** step, interval) for step in range(4)] + [interval]
            self.assertEqual(waits[:4], [60, 120, 240, 480])
            self.assertEqual(max(waits), longest)
        intervals = {source['id']: source['interval'] for source in manifest('sky-hills')['data']}
        self.assertLessEqual(480, intervals['w'])               # (the 8-minute step is under the 10-minute interval)
        self.assertIn(f'within about {intervals["w"] // 60} minutes', self.readme)
        self.assertIn('4,096 B', self.technical)

    def test_the_function_body_check_can_fail(self):
        source = 'void a() {\n  one;\n}\nvoid b() {\n  two;\n}\n'
        self.assertEqual(function_body(source, 'void a()'), 'void a() {\n  one;\n}\n')
        self.assertNotIn('two', function_body(source, 'void a()'))
        with self.assertRaises(AssertionError):
            function_body(source, 'void c()')

    def test_the_layer_limit_and_the_pause_version(self):
        docs = self.docs
        self.assertIn('40 on release images (3.16.0 and before: 32)', docs)      # so 3.17.0 is the first release with 40 layers
        self.assertIn('`pause` needs firmware v3.11.0 or later', docs)           # (older than any release with 40 layers)
        self.assertIn('`smalltv_lean`', docs)
        self.assertIn('smalltv_lean', self.technical)
        self.assertIn('lean', self.readme)
        self.assertIn('It is the time\nsince the source\'s last successful fetch, in whole minutes', docs)

    def test_the_12_hour_sizes_are_those_of_a_build(self):
        with tempfile.TemporaryDirectory() as folder:
            packages = twelve_packages(folder)
            for theme in THEMES:
                data = (packages / f'{theme}-12h.stheme').read_bytes()
                self.assertEqual(len(data), TWELVE_SIZES[f'{theme}-12h'], theme)
                self.assertEqual(json.loads(dict(package_lib.read_package(data))['theme.json']), twelve_manifest(theme), theme)

    def test_the_memory_numbers(self):
        with tempfile.TemporaryDirectory() as folder:
            twelve = twelve_packages(folder)
            files = [f'{twelve}/{name}.stheme' if name in TWELVE_SIZES else f'packages/{name}.stheme' for name in PACKAGES]
            done = subprocess.run(['sh', str(HERE / 'check_memory.sh'), *files], cwd=ROOT,
                                  capture_output=True, text=True, env=dict(os.environ, SMALLTV_MOD=MOD))
        self.assertEqual(done.returncode, 0, done.stdout[-600:] + done.stderr[-600:])
        for theme, (adds, leaves, free) in HOST_MEMORY.items():
            line = [l for l in done.stdout.splitlines() if f'{theme}.stheme' in l and not l.startswith('==')]
            self.assertEqual(len(line), 2, done.stdout)
            self.assertRegex(line[0], rf'adds\s+{adds} B\s+predicted\s+{adds} B\s+over\s+0 B')
            self.assertRegex(line[1], rf'free at the check\s+{free} B\s+predicted\s+{adds} B\s+leaves\s+{leaves} B\s+reserve 5120 B\s+accepted')
            for number in (adds, leaves, free):
                self.assertIn(grouped(number), self.technical)
        self.assertIn('5,120 B', self.technical)

    def test_the_library_versions_are_the_ones_of_smalltv_mod(self):
        ini = (self.mod / 'platformio.ini').read_text(encoding='utf-8')
        for name, version in (('bblanchon/ArduinoJson', '7.4.3'), ('moononournation/GFX Library for Arduino', '1.6.9')):
            self.assertRegex(ini, rf'{re.escape(name)}\s*@\s*{re.escape(version)}')
            self.assertIn(f'{name.split("/")[1]}@{version}', LIBRARIES_COMMAND)

    def test_the_engine_has_40_layers_and_the_device_location(self):
        """The text needs two things of the engine: 40 layers by default (3.17.0 and later) and the device location in a data URL.
        The release that has the second is FEATURE_RELEASE, so the engine may not be older; the two features themselves are also
        checked in the engine's source."""
        config = (self.mod / 'src' / 'config.h').read_text(encoding='utf-8')
        version = tuple(int(part) for part in re.search(r'#define FW_VERSION\s+"(\d+)\.(\d+)\.(\d+)"', config).groups())
        self.assertGreaterEqual(version, ENGINE_FLOOR, 'smalltv-mod is older than the engine the packages were checked with')
        engine = (self.mod / 'src' / 'features' / 'theme' / 'ThemeEngine.h').read_text(encoding='utf-8')
        self.assertRegex(engine, r'#define THEME_MAX_LAYERS\s+40\b', 'the engine does not allow 40 layers by default')
        self.assertIn('bool location = false;', engine, 'the engine does not know a data source with "location": true')


@unittest.skipUnless(os.environ.get('OPEN_METEO_ONLINE') == '1', 'reads open-meteo.com: set OPEN_METEO_ONLINE=1')
class AgainstOpenMeteo(unittest.TestCase):
    """The two pages the text names, read again: if Open-Meteo changes its limits, this says so."""

    @staticmethod
    def page_text(url):
        import urllib.request
        request = urllib.request.Request(url, headers={'User-Agent': 'sky-themes-readme-check'})    # the site turns the default Python agent away
        with urllib.request.urlopen(request, timeout=30) as answer:
            text = answer.read().decode('utf-8', 'replace')
        text = re.sub(r'(?is)<(script|style|svg|noscript).*?</\1>', ' ', text)
        text = html.unescape(re.sub(r'<[^>]+>', ' ', text))
        return re.sub(r'\s+', ' ', text)

    def test_the_terms(self):
        terms = self.page_text('https://open-meteo.com/en/terms')
        for text in ("Less than 10'000 API calls per day, 5'000 per hour and 600 per minute", '300.000 calls / month',
                     'only use the free API services for non-commercial purposes', 'CC-BY 4.0'):
            self.assertIn(text, terms)

    def test_the_licence(self):
        licence = self.page_text('https://open-meteo.com/en/licence')
        self.assertIn('Attribution 4.0 International (CC BY 4.0)', licence)
        self.assertIn('You must include a link next to any location Open-Meteo data are displayed', licence)
        self.assertIn('Weather data by Open-Meteo.com', licence)


if __name__ == '__main__':
    unittest.main(verbosity=2)
