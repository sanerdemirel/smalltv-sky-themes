// The assembly module of the website (web/assemble.mjs): a base package and a few parts in, the finished .stheme out.
//
// It runs on a website folder made by generator/website.py (SKY_SITE) and on the 16 packages of
// `generator/build.py --all-kinds` (SKY_KINDS, the folder given to --out). The module is taken from the website folder, so
// the file that is tested is the file that goes live.
//   A1 each of the 16 kinds, put together from the files of the website folder, is the package of build.py, byte for byte,
//      and has the size and the SHA-256 of the list
//   A2 with no part the result is the base itself; the inputs are not changed
//   A3 a damaged base package of each sort is refused with a clear message
//   A4 parts that do not fit are refused
//
// Usage: SKY_SITE=<folder> SKY_KINDS=<folder> node --test tests/web/test_assemble.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const site = resolve(process.env.SKY_SITE ?? '');
const kindsFolder = resolve(process.env.SKY_KINDS ?? '');
assert.ok(process.env.SKY_SITE && process.env.SKY_KINDS, 'set SKY_SITE and SKY_KINDS (tests/run.sh web does)');

const only = (names, what) => {
  assert.equal(names.length, 1, `${what}: ${names.length} found`);
  return names[0];
};
const siteFiles = readdirSync(site, { recursive: true }).map((name) => name.split('\\').join('/'));
const modulePath = only(siteFiles.filter((name) => name.endsWith('/assemble.mjs')), 'assemble.mjs in the website folder');
const listPath = only(siteFiles.filter((name) => name.endsWith('/list.json')), 'list.json in the website folder');
const { assemble, readPackage, PackageError } = await import(pathToFileURL(join(site, modulePath)));
const list = JSON.parse(readFileSync(join(site, listPath), 'utf-8'));

// Addresses in the list are relative to the page (the top of the website folder).
const file = (url) => new Uint8Array(readFileSync(join(site, url)));
const partsOf = (kind) => kind.parts.map(({ path, url, before }) => ({ path, before, bytes: file(url) }));
const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');
const same = (a, b) => Buffer.from(a).equals(Buffer.from(b));

test('A1 all 16 kinds are the packages of build.py, byte for byte', () => {
  const names = readdirSync(join(kindsFolder, 'packages')).sort();
  assert.equal(names.length, 16);
  assert.deepEqual(list.kinds.map((kind) => kind.name).sort(), names);
  for (const kind of list.kinds) {
    const got = assemble(file(kind.base), partsOf(kind));
    const want = new Uint8Array(readFileSync(join(kindsFolder, 'packages', kind.name)));
    assert.equal(got.length, want.length, `${kind.name}: size`);
    assert.ok(same(got, want), `${kind.name}: bytes`);
    assert.equal(kind.size, want.length, `${kind.name}: size in the list`);
    assert.equal(kind.sha256, sha256(want), `${kind.name}: SHA-256 in the list`);
  }
});

const standard = list.kinds.find((kind) => kind.name === 'sky-city.stheme');
const base = file(standard.base);

test('A2 no part gives the base; the inputs stay as they are', () => {
  assert.equal(standard.parts.length, 0);
  assert.ok(same(assemble(base, []), base));
  const kind = list.kinds.find((entry) => entry.name === 'sky-city-12h-fahrenheit-inch.stheme');
  const parts = partsOf(kind);
  const before = [sha256(base), ...parts.map((part) => sha256(part.bytes))];
  assemble(base, parts);
  assert.deepEqual([sha256(base), ...parts.map((part) => sha256(part.bytes))], before);
});

test('A2 a package that lies inside a larger buffer is read from its own bytes only', () => {
  const buffer = new Uint8Array(base.length + 20);
  buffer.set(base, 10);
  assert.ok(same(assemble(buffer.subarray(10, 10 + base.length), []), base));
});

// ---- damaged packages --------------------------------------------------------------------------------------------------------

// A small package of made-up entries, written here by hand, so the test does not lean on the module's own writer.
function pack(entries, { magic = 'STH1', count = entries.length, reserved = 0 } = {}) {
  const chunks = [Buffer.from(magic), u16(count), u16(reserved)];
  for (const [path, data, sizes = {}] of entries) {
    const name = Buffer.from(path, 'latin1');
    chunks.push(u16(sizes.pathSize ?? name.length), u32(sizes.size ?? data.length), name, Buffer.from(data));
  }
  return new Uint8Array(Buffer.concat(chunks));
}
function u16(value) { const b = Buffer.alloc(2); b.writeUInt16LE(value); return b; }
function u32(value) { const b = Buffer.alloc(4); b.writeUInt32LE(value); return b; }

const good = [['theme.json', '{}'], ['fonts/a.stf', 'AAAA'], ['fonts/c.stf', 'CC']];
const goodBytes = pack(good);

test('A3 the small package of the test is read', () => {
  assert.deepEqual(readPackage(goodBytes).map((entry) => [entry.path, Buffer.from(entry.bytes).toString()]), good);
  assert.ok(same(assemble(goodBytes, []), goodBytes));
});

const refused = (bytes, message) => assert.throws(() => assemble(bytes, []), (error) => {
  assert.ok(error instanceof PackageError, `${error}`);
  assert.match(error.message, message);
  return true;
});

const damaged = [
  ['nothing at all', new Uint8Array(0), /STH1/],
  ['another start', pack(good, { magic: 'STH2' }), /STH1/],
  ['a web page instead of a package', new Uint8Array(Buffer.from('<!DOCTYPE html><p>404</p>')), /STH1/],
  ['cut inside the header', goodBytes.slice(0, 6), /STH1|cut off/],
  ['the reserved field is not zero', pack(good, { reserved: 1 }), /reserved/],
  ['no entry', pack([], { count: 0 }), /entries/],
  ['too many entries', pack(good, { count: 257 }), /entries/],
  ['cut after the header', goodBytes.slice(0, 8), /cut off/],
  ['cut inside an entry header', goodBytes.slice(0, 11), /cut off/],
  ['cut inside a path', goodBytes.slice(0, 16), /past the end/],
  ['cut inside the last entry', goodBytes.slice(0, -1), /past the end/],
  ['one entry fewer than the header says', pack(good, { count: 4 }), /cut off/],
  ['a size past the end', pack([['theme.json', '{}', { size: 3 }]]), /past the end/],
  ['a very large size', pack([['theme.json', '{}', { size: 0xffffffff }]]), /past the end/],
  ['a path size past the end', pack([['theme.json', '{}', { pathSize: 200 }]]), /past the end/],
  ['bytes after the last entry', pack(good, { count: 2 }), /after the last entry/],
  ['one byte more', new Uint8Array([...goodBytes, 0]), /after the last entry/],
  ['an empty path', pack([['', 'x']]), /path/],
  ['a path that is not ASCII', pack([['fonts/\u00e9.stf', 'x']]), /path/],
  ['a path twice', pack([['theme.json', '{}'], ['theme.json', '{}']]), /twice/],
  ['larger than 3 MiB', pack([['theme.json', new Uint8Array(3 * 1024 * 1024)]]), /3 MiB/],
];

for (const [name, bytes, message] of damaged) {
  test(`A3 refused: ${name}`, () => refused(bytes, message));
}

test('A3 every possible cut of the small package is refused', () => {
  for (let length = 0; length < goodBytes.length; length += 1) {
    assert.throws(() => assemble(goodBytes.slice(0, length), []), PackageError, `cut to ${length} bytes`);
  }
});

test('A3 a real package that is cut off is refused', () => {
  refused(base.slice(0, base.length - 1), /past the end/);
  refused(base.slice(0, base.length >> 1), /past the end|cut off/);
});

// ---- parts -------------------------------------------------------------------------------------------------------------------

const bytes = (text) => new Uint8Array(Buffer.from(text));
const paths = (result) => readPackage(result).map((entry) => entry.path);

test('A4 a part replaces the entry of its path in its place', () => {
  const got = assemble(goodBytes, [{ path: 'fonts/a.stf', bytes: bytes('a much longer font') }]);
  assert.ok(same(got, pack([['theme.json', '{}'], ['fonts/a.stf', 'a much longer font'], ['fonts/c.stf', 'CC']])));
});

test('A4 a new part goes in front of the entry it names', () => {
  const got = assemble(goodBytes, [{ path: 'fonts/b.stf', before: 'fonts/c.stf', bytes: bytes('BBB') }]);
  assert.deepEqual(paths(got), ['theme.json', 'fonts/a.stf', 'fonts/b.stf', 'fonts/c.stf']);
  assert.ok(same(got, pack([good[0], good[1], ['fonts/b.stf', 'BBB'], good[2]])));
});

const badParts = [
  ['a new path without a place', [{ path: 'fonts/b.stf', bytes: bytes('B') }], /place/],
  ['a new path in front of an entry that is not there', [{ path: 'fonts/b.stf', before: 'fonts/z.stf', bytes: bytes('B') }], /place/],
  ['the same path twice', [{ path: 'theme.json', bytes: bytes('1') }, { path: 'theme.json', bytes: bytes('2') }], /twice/],
  ['an empty path', [{ path: '', before: 'theme.json', bytes: bytes('1') }], /path/],
  ['a path that is not ASCII', [{ path: '\u0174', before: 'theme.json', bytes: bytes('1') }], /path/],
  ['no bytes', [{ path: 'theme.json' }], /bytes/],
  ['a result larger than 3 MiB', [{ path: 'theme.json', bytes: new Uint8Array(3 * 1024 * 1024) }], /3 MiB/],
];

for (const [name, parts, message] of badParts) {
  test(`A4 refused: ${name}`, () => {
    assert.throws(() => assemble(goodBytes, parts), (error) => {
      assert.ok(error instanceof PackageError, `${error}`);
      assert.match(error.message, message);
      return true;
    });
  });
}
