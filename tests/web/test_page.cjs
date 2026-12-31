// The page in a real browser (Playwright), against a website folder made by generator/website.py (SKY_SITE) and the 16
// packages of `generator/build.py --all-kinds` (SKY_KINDS). The folder is served as GitHub Pages serves it, under
// /smalltv-sky-themes/, and is not written to. Failures of the network are made in the browser (page.route).
//   P1 all 16 choices: the button names the file, the picture and its text follow, the downloaded bytes are build.py's
//   P2 the note about the 12-hour clock, °F and inch shows for those kinds only; a choice clears an old message
//   P3 a part that is missing, changed, cut off or not reachable: a message in plain words and no file; then it works again
//   P4 the list or the script does not load, or the browser cannot make a SHA-256: no file, and the page says what to do
//   P5 no request to another host, no error in the console, nothing stored; the content security policy is in force
//   P6 the keyboard alone; names, groups and live regions for a screen reader
//   P7 without JavaScript
//   P8 320 px to a desktop: nothing cut off or overlapping, the picture sharp; contrast of all text, light and dark
//   P9 the folder also works with `python3 -m http.server`, as TECHNICAL.md says
//
// Usage: SKY_SITE=<folder> SKY_KINDS=<folder> [BROWSER=chromium|firefox|webkit] node --test tests/web/test_page.cjs
'use strict';
const { test, before, after, describe } = require('node:test');
const assert = require('node:assert/strict');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const http = require('node:http');
const net = require('node:net');
const path = require('node:path');
const playwright = require('playwright');

assert.ok(process.env.SKY_SITE && process.env.SKY_KINDS, 'set SKY_SITE and SKY_KINDS (tests/run.sh web does)');
const site = path.resolve(process.env.SKY_SITE);
const kindsFolder = path.resolve(process.env.SKY_KINDS);
const browserName = process.env.BROWSER || 'chromium';
const BASE = '/smalltv-sky-themes/';
const TYPES = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
  '.json': 'application/json', '.png': 'image/png', '.svg': 'image/svg+xml', '.txt': 'text/plain; charset=utf-8',
};

const listFile = fs.readdirSync(site, { recursive: true }).find((name) => name.endsWith('list.json'));
const list = JSON.parse(fs.readFileSync(path.join(site, listFile), 'utf-8'));
const kindNamed = (name) => list.kinds.find((kind) => kind.name === name);
const built = (name) => fs.readFileSync(path.join(kindsFolder, 'packages', name));

// The names and the values of the 16 kinds, apart from what the list says.
const KINDS = [];
for (const theme of ['sky-hills', 'sky-city']) {
  for (const clock of ['24', '12']) {
    for (const temperature of ['celsius', 'fahrenheit']) {
      for (const rain of ['mm', 'inch']) {
        const name = theme + (clock === '12' ? '-12h' : '') + (temperature === 'fahrenheit' ? '-fahrenheit' : '')
          + (rain === 'inch' ? '-inch' : '') + '.stheme';
        KINDS.push({ theme, clock, temperature, rain, name });
      }
    }
  }
}

let server;
let damageOnce = null;
let origin;
let browser;

before(async () => {
  server = http.createServer((request, response) => {
    const url = new URL(request.url, 'http://x');
    let name = url.pathname.startsWith(BASE) ? url.pathname.slice(BASE.length) || 'index.html' : null;
    const file = name && path.join(site, name);
    if (!file || !file.startsWith(site + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
      response.writeHead(404, { 'Content-Type': 'text/plain' });
      response.end('not found');
      return;
    }
    response.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream', 'Cache-Control': 'max-age=600' });
    // `damageOnce`: this file is sent damaged one time, and the browser may keep it like any other
    const data = fs.readFileSync(file);
    if (name === damageOnce) {
      damageOnce = null;
      data[data.length - 3] ^= 1;
    }
    response.end(data);
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  origin = `http://127.0.0.1:${server.address().port}`;
  browser = await playwright[browserName].launch();
});

after(async () => {
  await browser?.close();
  server?.close();
});

// A new browser context and page. It records what the page asks for, its errors and its downloads.
async function open(t, { options = {}, prepare, wait = true, at } = {}) {
  const context = await browser.newContext({ acceptDownloads: true, ...options });
  context.setDefaultTimeout(10000);
  t.after(() => context.close());
  const seen = { requests: [], errors: [], downloads: [], violations: [] };
  context.on('request', (request) => seen.requests.push(request.url()));
  const page = await context.newPage();
  page.on('console', (message) => { if (message.type() === 'error' || message.type() === 'warning') seen.errors.push(message.text()); });
  page.on('pageerror', (error) => seen.errors.push(String(error)));
  page.on('download', (download) => seen.downloads.push(download));
  await page.exposeFunction('reportViolation', (text) => seen.violations.push(text));
  await page.addInitScript(() => document.addEventListener('securitypolicyviolation',
    (event) => window.reportViolation(`${event.violatedDirective} ${event.blockedURI}`)));
  if (prepare) await prepare(page);
  await page.goto(at || origin + BASE);
  if (wait) await page.locator('#choices').waitFor({ state: 'visible' });
  return { page, context, seen };
}

const button = (page) => page.locator('#download');
const choose = async (page, kind) => {
  for (const name of ['theme', 'clock', 'temperature', 'rain']) {
    await page.locator(`label:has(input[name="${name}"][value="${kind[name]}"])`).click();
  }
};
async function downloaded(page, click = () => button(page).click()) {
  const [download] = await Promise.all([page.waitForEvent('download'), click()]);
  return { name: download.suggestedFilename(), bytes: fs.readFileSync(await download.path()) };
}
const same = (a, b) => Buffer.from(a).equals(Buffer.from(b));
const textOf = async (locator) => (await locator.textContent()).trim();

test('P1 at the start the standard choice is made', async (t) => {
  const { page } = await open(t);
  for (const [name, value] of [['theme', 'sky-hills'], ['clock', '24'], ['temperature', 'celsius'], ['rain', 'mm']]) {
    assert.equal(await page.locator(`input[name="${name}"]:checked`).getAttribute('value'), value);
  }
  assert.equal(await textOf(button(page)), 'Download sky-hills.stheme');
  assert.equal(await page.locator('#picture').getAttribute('src'), kindNamed('sky-hills.stheme').picture);
  assert.equal(await page.locator('#loading').isVisible(), false);
});

test('P1 all 16 choices give their file, their name and their picture', { timeout: 120000 }, async (t) => {
  const { page, seen } = await open(t);
  assert.equal(KINDS.length, 16);
  const pictures = new Set();
  for (const kind of KINDS) {
    await choose(page, kind);
    assert.equal(await textOf(button(page)), `Download ${kind.name}`);
    const listed = kindNamed(kind.name);
    assert.equal(await page.locator('#picture').getAttribute('src'), listed.picture, kind.name);
    assert.equal(await page.locator('#picture').getAttribute('alt'), listed.alt, kind.name);
    await page.waitForFunction(() => document.querySelector('#picture').complete && document.querySelector('#picture').naturalWidth === 240);
    pictures.add(await page.locator('#picture').getAttribute('src'));
    assert.equal(await page.locator('#untested').isVisible(),
      kind.clock === '12' || kind.temperature === 'fahrenheit' || kind.rain === 'inch', `${kind.name}: the note`);
    const got = await downloaded(page);
    assert.equal(got.name, kind.name);
    assert.ok(same(got.bytes, built(kind.name)), `${kind.name}: bytes (${got.bytes.length} B)`);
    assert.equal(await textOf(page.locator('#problem')), '');
    assert.match(await textOf(page.locator('#done')), new RegExp(kind.name.replaceAll('.', '\\.')));
  }
  assert.equal(pictures.size, 16);
  assert.equal(seen.downloads.length, 16);
  // P5: nothing from another host, no error, no violation, nothing stored
  assert.deepEqual(seen.requests.filter((url) => !url.startsWith(origin + BASE) && !url.startsWith('blob:')), []);
  assert.deepEqual(seen.errors, []);
  assert.deepEqual(seen.violations, []);
  assert.deepEqual(await page.context().cookies(), []);
  assert.deepEqual(await page.evaluate(() => [localStorage.length, sessionStorage.length]), [0, 0]);
});

test('P1 the base of a theme is loaded once', async (t) => {
  const { page, seen } = await open(t);
  await downloaded(page);
  await choose(page, KINDS[7]);
  await downloaded(page);
  assert.equal(seen.requests.filter((url) => url.endsWith('/sky-hills.stheme')).length, 1);
});

// ---- failures ------------------------------------------------------------------------------------------------------------------

const PART = 'sky-city-12h-fahrenheit.stheme';      // a kind with three parts and a new file
const part = (file) => kindNamed(PART).parts.find((entry) => entry.path === file).url;
const content = (url) => fs.readFileSync(path.join(site, url));
const flipped = (data) => { const copy = Buffer.from(data); copy[copy.length - 3] ^= 1; return copy; };
const otherPart = (file) => content(kindNamed('sky-city-12h-inch.stheme').parts.find((entry) => entry.path === file).url);

const LOAD = /did not load.*Reload the page/s;
const CHECK = /not exactly the file.*Reload the page/s;
const failures = [
  ['the theme.json is missing', () => part('theme.json'), () => ({ status: 404, body: 'not found' }), LOAD],
  ['a font is missing', () => part('fonts/sky-cold.stf'), () => ({ status: 404, body: 'not found' }), LOAD],
  ['the base is missing', () => kindNamed(PART).base, () => ({ status: 404, body: 'not found' }), LOAD],
  ['the server answers 500', () => part('theme.json'), () => ({ status: 500, body: 'error' }), LOAD],
  ['a part cannot be reached', () => part('theme.json'), null, LOAD],
  ['a font has one bit changed (same size)', () => part('fonts/sky-big.stf'), (url) => ({ status: 200, body: flipped(content(url)) }), CHECK],
  ['the theme.json of another kind (an old cache)', () => part('theme.json'), () => ({ status: 200, body: otherPart('theme.json') }), CHECK],
  ['a font is cut off', () => part('fonts/sky-cold.stf'), (url) => ({ status: 200, body: content(url).subarray(0, 100) }), CHECK],
  ['a part is empty', () => part('theme.json'), () => ({ status: 200, body: Buffer.alloc(0) }), CHECK],
  ['the base has one bit changed', () => kindNamed(PART).base, (url) => ({ status: 200, body: flipped(content(url)) }), CHECK],
  ['the base is cut off', () => kindNamed(PART).base, (url) => ({ status: 200, body: content(url).subarray(0, 1000) }), CHECK],
  ['the base is a web page', () => kindNamed(PART).base, () => ({ status: 200, body: '<!DOCTYPE html><p>portal' }), CHECK],
];

for (const [what, which, answer, message] of failures) {
  test(`P3 ${what}: a message, no file, and then it works`, async (t) => {
    const { page, seen } = await open(t);
    const url = which();
    const match = (address) => address.pathname === BASE + url;
    await page.route(match, (route) => (answer ? route.fulfill(answer(url)) : route.abort('connectionfailed')));
    await choose(page, KINDS.find((kind) => kind.name === PART));
    await button(page).click();
    await page.locator('#problem').filter({ hasText: message }).waitFor();
    await page.waitForTimeout(300);
    assert.equal(seen.downloads.length, 0, 'a file was offered');
    assert.equal(await textOf(page.locator('#done')), '');
    assert.equal(await page.locator('#problem').isVisible(), true);
    assert.equal(await button(page).isEnabled(), true);
    // the cause is gone: the same button gives the file
    await page.unroute(match);
    const got = await downloaded(page);
    assert.ok(same(got.bytes, built(PART)));
    assert.equal(await textOf(page.locator('#problem')), '');
  });
}

// (Without page.route, so that the browser's cache works as it does for a visitor.)
for (const [what, which] of [['a font', () => part('fonts/sky-big.stf')], ['the base', () => kindNamed(PART).base]]) {
  test(`P3 ${what} that reached the browser's cache damaged is asked for again`, async (t) => {
    const { page, seen } = await open(t);
    damageOnce = which();
    await choose(page, KINDS.find((kind) => kind.name === PART));
    await button(page).click();
    await page.locator('#problem').filter({ hasText: CHECK }).waitFor();
    assert.equal(damageOnce, null, 'the damaged file was sent');
    assert.equal(seen.downloads.length, 0);
    assert.ok(same((await downloaded(page)).bytes, built(PART)));
  });
}

test('P2 a new choice clears the message of the old one', async (t) => {
  const { page } = await open(t);
  await page.route((address) => address.pathname.endsWith('/sky-hills.stheme'), (route) => route.fulfill({ status: 404 }));
  await button(page).click();
  await page.locator('#problem').filter({ hasText: LOAD }).waitFor();
  await page.locator('label:has(input[value="sky-city"])').click();
  assert.equal(await textOf(page.locator('#problem')), '');
});

test('P3 the button waits while a file is made: two clicks give one file', async (t) => {
  const { page, seen } = await open(t);
  let release;
  const held = new Promise((done) => { release = done; });
  await page.route((address) => address.pathname.endsWith('/sky-hills.stheme'), async (route) => { await held; await route.continue(); });
  await button(page).click();
  assert.equal(await button(page).isDisabled(), true);
  await button(page).click({ force: true });
  release();
  await page.locator('#done').filter({ hasText: 'sky-hills.stheme' }).waitFor();
  await page.waitForTimeout(300);
  assert.equal(seen.downloads.length, 1);
  assert.equal(await button(page).isEnabled(), true);
});

const startFailures = [
  ['the list is missing', (page) => page.route('**/list.json', (route) => route.fulfill({ status: 404 }))],
  ['the list is damaged', (page) => page.route('**/list.json', (route) => route.fulfill({ status: 200, body: '{"kinds": [' }))],
];
for (const [what, prepare] of startFailures) {
  test(`P4 ${what}: the page says to reload it and offers nothing`, async (t) => {
    const { page } = await open(t, { prepare, wait: false });
    await page.locator('#loading').filter({ hasText: /did not load.*Reload the page/s }).waitFor();
    assert.equal(await page.locator('#choices').isVisible(), false);
  });
}

test('P4 the script does not load: the page still says what to do', async (t) => {
  const { page } = await open(t, { prepare: (p) => p.route('**/app.js', (route) => route.fulfill({ status: 404 })), wait: false });
  await page.waitForTimeout(300);
  assert.equal(await page.locator('#loading').isVisible(), true);
  assert.match(await textOf(page.locator('#loading')), /reload the page/i);
  assert.equal(await page.locator('#choices').isVisible(), false);
});

test('P4 a browser that cannot make a SHA-256 offers no file', async (t) => {
  const { page, seen } = await open(t, { prepare: (p) => p.addInitScript(() => Object.defineProperty(crypto, 'subtle', { value: undefined })) });
  await button(page).click();
  await page.locator('#problem').filter({ hasText: /cannot check the file.*https/s }).waitFor();
  await page.waitForTimeout(300);
  assert.equal(seen.downloads.length, 0);
});

test('P5 the content security policy is in force', async (t) => {
  const { page, seen } = await open(t);
  await page.evaluate(() => {
    const image = document.createElement('img');
    image.src = 'https://example.com/x.png';
    document.body.append(image);
    fetch('https://example.com/x').catch(() => {});
  });
  await page.waitForTimeout(500);
  assert.equal(seen.violations.length, 2, seen.violations.join(' | '));
});

test('P5 the page asks for no location and no permission', async (t) => {
  const { page } = await open(t, {
    prepare: (p) => p.addInitScript(() => {
      window.asked = [];
      for (const name of ['getCurrentPosition', 'watchPosition']) {
        if (navigator.geolocation) navigator.geolocation[name] = () => window.asked.push(name);
      }
    }),
  });
  await downloaded(page);
  assert.deepEqual(await page.evaluate(() => window.asked), []);
});

// ---- keyboard and screen reader ----------------------------------------------------------------------------------------------

test('P6 the keyboard alone: choose with Tab and the arrows, download with Enter and Space', async (t) => {
  const { page } = await open(t);
  // WebKit's Tab does not stop at links by itself; the radios and the button are reached in every browser.
  const focused = () => page.evaluate(() => {
    const element = document.activeElement;
    return element.tagName === 'INPUT' ? `${element.name}=${element.value}` : element.id || element.tagName;
  });
  const outline = () => page.evaluate(() => {
    let element = document.activeElement;
    if (element.tagName === 'INPUT') element = element.closest('label');
    const own = getComputedStyle(element);
    return { style: own.outlineStyle, width: parseFloat(own.outlineWidth) };
  });
  const tabTo = async (want) => {
    for (let i = 0; i < 20; i += 1) {
      await page.keyboard.press('Tab');
      if (await focused() === want) return;
    }
    assert.fail(`Tab never reached ${want}`);
  };
  const visible = async () => {
    const shown = await outline();
    assert.ok(shown.style !== 'none' && shown.width >= 2, `${await focused()}: no visible focus (${JSON.stringify(shown)})`);
  };
  await tabTo('theme=sky-hills');
  await visible();
  await page.keyboard.press('ArrowRight');
  assert.equal(await focused(), 'theme=sky-city');
  await visible();
  for (const [from, to] of [['clock=24', 'clock=12'], ['temperature=celsius', 'temperature=fahrenheit'], ['rain=mm', 'rain=inch']]) {
    await tabTo(from);
    await page.keyboard.press('ArrowRight');
    assert.equal(await focused(), to);
  }
  await tabTo('download');
  await visible();
  const name = 'sky-city-12h-fahrenheit-inch.stheme';
  assert.equal((await downloaded(page, () => page.keyboard.press('Enter'))).name, name);
  await page.locator('#download:enabled').waitFor();
  // the focus stays on the button after a file is made
  assert.equal(await focused(), 'download');
  assert.equal((await downloaded(page, () => page.keyboard.press('Space'))).name, name);
  // a choice made with the mouse shows no focus ring; the keyboard brings it back
  await page.locator('label:has(input[value="sky-hills"])').click();
  const ring = () => page.evaluate(() => getComputedStyle(document.querySelector('input[value="sky-hills"]').closest('label')).outlineStyle);
  assert.equal(await ring(), 'none');
  await page.locator('input[value="sky-hills"]').focus();
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('ArrowLeft');
  assert.notEqual(await ring(), 'none');
});

test('P6 names, groups and live regions', async (t) => {
  const { page } = await open(t);
  for (const [group, names] of [['Theme', ['Sky Hills', 'Sky City']], ['Clock', ['24 hours', '12 hours with AM and PM']],
    ['Temperature', ['°C', '°F']], ['Rain', ['mm', 'inch']]]) {
    const inside = page.getByRole('group', { name: group, exact: true });
    for (const name of names) assert.equal(await inside.getByRole('radio', { name, exact: true }).count(), 1, `${group}: ${name}`);
  }
  assert.equal(await page.getByRole('button', { name: 'Download sky-hills.stheme' }).count(), 1);
  assert.equal(await page.getByRole('img', { name: /^Sky Hills with a 24-hour clock/ }).count(), 1);
  assert.equal(await page.locator('#problem').getAttribute('role'), 'alert');
  assert.equal(await page.locator('#done').getAttribute('role'), 'status');
  const said = page.locator('#said');
  assert.equal(await said.getAttribute('role'), 'status');
  assert.equal(await textOf(said), '', 'nothing is announced before a choice');
  await page.locator('label:has(input[value="sky-city"])').click();
  assert.equal(await textOf(said), `Picture: ${kindNamed('sky-city.stheme').alt}`);
  await page.locator('label:has(input[value="inch"])').click();
  assert.equal(await textOf(said), `Picture: ${kindNamed('sky-city-inch.stheme').alt} The versions with a 12-hour clock, °F or inch have not run on a real TV yet.`);
  // the region that is only announced takes no room on the screen
  const box = await said.boundingBox();
  assert.ok(box.width <= 1 && box.height <= 1);
});

// ---- without JavaScript --------------------------------------------------------------------------------------------------------

test('P7 without JavaScript: a sentence and the two standard files', async (t) => {
  const { page, seen } = await open(t, { options: { javaScriptEnabled: false }, wait: false });
  // (Playwright's search by text and by role passes over <noscript>, so it is found by its tag.)
  const sentence = page.locator('noscript p');
  assert.match(await textOf(sentence), /This page needs JavaScript/);
  assert.equal(await sentence.isVisible(), true);
  assert.equal(await page.locator('#choices').isVisible(), false);
  // nothing is being waited for: no line that says so
  assert.equal(await page.locator('#loading').isVisible(), false);
  // the box with the sentence does not touch the picture under it
  const box = await page.locator('noscript > div').boundingBox();
  const image = await page.locator('#picture').boundingBox();
  assert.ok(image.y - (box.y + box.height) >= 8, `${image.y - (box.y + box.height)} px between the box and the picture`);
  for (const name of ['sky-hills.stheme', 'sky-city.stheme']) {
    const got = await downloaded(page, () => page.locator('noscript a', { hasText: name }).click());
    assert.equal(got.name, name);
    assert.ok(same(got.bytes, built(name)));
  }
  assert.deepEqual(seen.requests.filter((url) => !url.startsWith(origin + BASE)), []);
});

// ---- layout and colours ----------------------------------------------------------------------------------------------------------

// Every text on the page with its contrast to what is behind it (WCAG 2), the lowest first.
const contrasts = () => {
  const channel = (value) => { const c = value / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const parse = (text) => {
    const found = text.match(/^rgba?\(([^)]+)\)$/);
    if (!found) throw new Error(`a colour that is not rgb: ${text}`);
    const [r, g, b, a = 1] = found[1].split(/[ ,/]+/).filter(Boolean).map(Number);
    return { r, g, b, a };
  };
  const light = (c) => 0.2126 * channel(c.r) + 0.7152 * channel(c.g) + 0.0722 * channel(c.b);
  const behind = (element) => {
    for (let at = element; at; at = at.parentElement) {
      const style = getComputedStyle(at);
      if (style.backgroundImage !== 'none') throw new Error(`a background picture behind text: ${at.tagName}`);
      const colour = parse(style.backgroundColor);
      if (colour.a === 1) return colour;
      if (colour.a !== 0) throw new Error(`a half transparent background: ${at.tagName}`);
    }
    throw new Error('no background colour is set');
  };
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const element = walker.currentNode.parentElement;
    const text = walker.currentNode.textContent.trim();
    // (with JavaScript on, what is in <noscript> is not shown and checkVisibility says so)
    if (!text || !element.checkVisibility() || element.closest('.hidden-text, script')) continue;
    const style = getComputedStyle(element);
    let opacity = 1;
    for (let at = element; at; at = at.parentElement) opacity *= Number(getComputedStyle(at).opacity);
    if (opacity !== 1) throw new Error(`see-through text: ${text}`);
    const front = parse(style.color);
    const [high, low] = [light(front), light(behind(element))].sort((a, b) => b - a);
    out.push({ ratio: (high + 0.05) / (low + 0.05), text: text.slice(0, 40), tag: element.tagName });
  }
  return out.sort((a, b) => a.ratio - b.ratio);
};

// The boxes of the blocks of the page; none may overlap another or leave the window.
const boxes = () => [...document.querySelectorAll('h1, h2, header p, img#picture, figcaption, fieldset, fieldset label, #untested, #download, '
  + '#done:not(:empty), #problem:not(:empty), ol li, section > p, footer li')]
  .filter((element) => element.checkVisibility())
  .map((element) => {
    const r = element.getBoundingClientRect();
    return { element, name: `${element.tagName} ${element.id} ${element.textContent.trim().slice(0, 24)}`, l: r.left, r: r.right, t: r.top, b: r.bottom };
  });

const layoutProblems = (measure) => {
  const all = (0, eval)(`(${measure})`)();
  const problems = [];
  const width = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth > width) problems.push(`the page is ${document.documentElement.scrollWidth} px wide in ${width}`);
  for (let i = 0; i < all.length; i += 1) {
    const a = all[i];
    if (a.l < -0.5 || a.r > width + 0.5) problems.push(`outside the window: ${a.name}`);
    if (a.element.scrollWidth > a.element.clientWidth + 1 && a.element.clientWidth > 0) problems.push(`cut off: ${a.name}`);
    for (const b of all.slice(i + 1)) {
      if (a.element.contains(b.element) || b.element.contains(a.element)) continue;
      if (Math.min(a.r, b.r) - Math.max(a.l, b.l) > 0.5 && Math.min(a.b, b.b) - Math.max(a.t, b.t) > 0.5) problems.push(`overlap: ${a.name} / ${b.name}`);
    }
  }
  return problems;
};

const lowest = {};
for (const scheme of ['light', 'dark']) {
  for (const width of [320, 390, 768, 1280]) {
    test(`P8 ${width} px, ${scheme}: all in place, the picture sharp, the contrast enough`, async (t) => {
      const { page } = await open(t, { options: { viewport: { width, height: 800 }, colorScheme: scheme } });
      await choose(page, KINDS.find((kind) => kind.name === 'sky-city-12h-fahrenheit-inch.stheme'));
      await downloaded(page);
      for (const state of ['with a file', 'with an error']) {
        if (state === 'with an error') {
          await page.route('**/theme.json', (route) => route.fulfill({ status: 404 }));
          await page.locator('label:has(input[value="sky-hills"])').click();
          await button(page).click();
          await page.locator('#problem').filter({ hasText: LOAD }).waitFor();
        }
        assert.deepEqual(await page.evaluate(layoutProblems, String(boxes)), [], state);
        const texts = await page.evaluate(contrasts);
        assert.ok(texts.length > 20, `${texts.length} texts`);
        assert.ok(texts[0].ratio >= 4.5, `${state}: ${JSON.stringify(texts.slice(0, 3))}`);
        lowest[scheme] = Math.min(lowest[scheme] ?? 99, texts[0].ratio);
      }
      const picture = await page.locator('#picture').boundingBox();
      assert.ok([240, 480].includes(picture.width) && picture.height === picture.width, `the picture is ${picture.width} x ${picture.height}`);
      assert.equal(await page.locator('#picture').evaluate((element) => getComputedStyle(element).imageRendering), 'pixelated');
      const background = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
      const sum = background.match(/\d+/g).slice(0, 3).map(Number).reduce((a, b) => a + b, 0);
      assert.equal(sum < 200 ? 'dark' : 'light', scheme, background);
    });
  }
  test(`P8 without JavaScript, ${scheme}: the contrast is enough`, async (t) => {
    const { page } = await open(t, { options: { colorScheme: scheme, javaScriptEnabled: false }, wait: false });
    // without JavaScript in the page, the test's own script still runs
    const texts = await page.evaluate(contrasts);
    assert.ok(texts.some((entry) => entry.text.startsWith('This page needs')), 'the sentence in noscript is measured');
    assert.ok(texts[0].ratio >= 4.5, JSON.stringify(texts.slice(0, 3)));
  });
}
test('P8 the lowest contrast, measured', () => {
  for (const [scheme, ratio] of Object.entries(lowest)) console.log(`lowest text contrast, ${scheme}: ${ratio.toFixed(2)}:1`);
  assert.equal(Object.keys(lowest).length, 2);
});

// ---- the server of TECHNICAL.md --------------------------------------------------------------------------------------------------

test('P9 the folder works with python3 -m http.server', async (t) => {
  const port = await new Promise((done) => {
    const probe = net.createServer().listen(0, '127.0.0.1', () => { const { port: free } = probe.address(); probe.close(() => done(free)); });
  });
  const python = spawn('python3', ['-m', 'http.server', '-d', site, '--bind', '127.0.0.1', String(port)], { stdio: 'ignore' });
  t.after(() => python.kill());
  for (let i = 0; ; i += 1) {
    try { await fetch(`http://127.0.0.1:${port}/`); break; } catch (error) { if (i > 50) throw error; await new Promise((r) => setTimeout(r, 100)); }
  }
  const { page, seen } = await open(t, { at: `http://localhost:${port}/` });
  await choose(page, KINDS[15]);
  assert.ok(same((await downloaded(page)).bytes, built(KINDS[15].name)));
  assert.deepEqual(seen.errors, []);
});
