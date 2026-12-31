// Puts a theme package (.stheme) together from a base package and a few parts. It knows nothing about the web page: bytes
// in, bytes out. The page and the tests use this same file.
//
// A package is "STH1", the number of entries (16 bit), a zero (16 bit), then for each entry: the length of its path (16 bit),
// the size of its file (32 bit), the path, the bytes. All numbers are little-endian. There is no checksum: a damaged package
// is found by its shape here, and by its size and SHA-256 where it is used.

const MAX_PACKAGE = 3 * 1024 * 1024; // the firmware's limit for a whole package
const MAX_ENTRIES = 256;
const MAGIC = [0x53, 0x54, 0x48, 0x31]; // "STH1"

export class PackageError extends Error {
  constructor(message) {
    super(message);
    this.name = 'PackageError';
  }
}

function fail(message) {
  throw new PackageError(message);
}

function isPath(path) {
  // printable ASCII, and not empty
  return typeof path === 'string' && /^[\x20-\x7e]+$/.test(path);
}

// The entries of a package as [{path, bytes}], in the order of the file. Throws PackageError unless the whole package is
// exactly right. `bytes` are views into `data`, not copies.
export function readPackage(data) {
  if (data.length > MAX_PACKAGE) fail('the package is larger than 3 MiB');
  if (data.length < 4 || MAGIC.some((byte, i) => data[i] !== byte)) fail('not a theme package: it does not start with STH1');
  if (data.length < 8) fail('the package is cut off inside its header');
  const view = new DataView(data.buffer, data.byteOffset, data.byteLength);
  const count = view.getUint16(4, true);
  if (view.getUint16(6, true) !== 0) fail('not a theme package: the reserved field is not zero');
  if (count < 1 || count > MAX_ENTRIES) fail(`not a theme package: ${count} entries (1 to ${MAX_ENTRIES} are allowed)`);
  const entries = [];
  const seen = new Set();
  let at = 8;
  for (let i = 0; i < count; i += 1) {
    if (at + 6 > data.length) fail(`the package is cut off: entry ${i + 1} of ${count} is missing`);
    const pathSize = view.getUint16(at, true);
    const size = view.getUint32(at + 2, true);
    at += 6;
    if (at + pathSize + size > data.length) fail(`entry ${i + 1} of ${count} goes past the end of the package`);
    const path = String.fromCharCode(...data.subarray(at, at + pathSize));
    at += pathSize;
    if (!isPath(path)) fail(`entry ${i + 1} has no usable path`);
    if (seen.has(path)) fail(`the path ${path} is in the package twice`);
    seen.add(path);
    entries.push({ path, bytes: data.subarray(at, at + size) });
    at += size;
  }
  if (at !== data.length) fail(`${data.length - at} bytes after the last entry`);
  return entries;
}

function writePackage(entries) {
  if (entries.length > MAX_ENTRIES) fail(`more than ${MAX_ENTRIES} entries`);
  const total = entries.reduce((sum, entry) => sum + 6 + entry.path.length + entry.bytes.length, 8);
  if (total > MAX_PACKAGE) fail('the package would be larger than 3 MiB');
  const out = new Uint8Array(total);
  const view = new DataView(out.buffer);
  out.set(MAGIC, 0);
  view.setUint16(4, entries.length, true);
  let at = 8;
  for (const { path, bytes } of entries) {
    view.setUint16(at, path.length, true);
    view.setUint32(at + 2, bytes.length, true);
    at += 6;
    for (let i = 0; i < path.length; i += 1) out[at + i] = path.charCodeAt(i);
    at += path.length;
    out.set(bytes, at);
    at += bytes.length;
  }
  return out;
}

// The package `base` with `parts` in it, as new bytes. A part is {path, bytes, before}: it replaces the entry of its path, in
// its place; a path that the base does not have goes in front of the entry `before`. Throws PackageError, and returns
// nothing, when the base is damaged or a part does not fit.
export function assemble(base, parts) {
  const entries = readPackage(base);
  const done = new Set();
  for (const { path, bytes, before } of parts) {
    if (!isPath(path)) fail('a part has no usable path');
    if (!(bytes instanceof Uint8Array)) fail(`the part ${path} has no bytes`);
    if (done.has(path)) fail(`the part ${path} is given twice`);
    done.add(path);
    const at = entries.findIndex((entry) => entry.path === path);
    if (at >= 0) {
      entries[at] = { path, bytes };
    } else {
      const next = entries.findIndex((entry) => entry.path === before);
      if (next < 0) fail(`the new part ${path} has no place in the package`);
      entries.splice(next, 0, { path, bytes });
    }
  }
  return writePackage(entries);
}
