// The page: the choices, the picture and the download. The file is put together by assemble.mjs from the standard package
// of the theme and a few parts, and is offered only when its size and SHA-256 are the ones of the list.
import { assemble } from './assemble.mjs';

const form = document.getElementById('choices');
const loading = document.getElementById('loading');
const picture = document.getElementById('picture');
const button = document.getElementById('download');
const untested = document.getElementById('untested'); // the note about the 12-hour clock, °F and inch; it can be taken out of index.html
const done = document.getElementById('done');
const problem = document.getElementById('problem');
const said = document.getElementById('said');

const NOT_LOADED = 'The file could not be made: a part of it did not load. Check your connection. Reload the page and try again.';
const NOT_RIGHT = 'No file was made: it is not exactly the file it should be. This can happen just after an update of this page. '
  + 'Reload the page and try again.';
const NO_CHECK = 'This browser cannot check the file on this address, so no file is offered. Open the page with https.';

const bases = new Map(); // the standard packages that gave a good file, by address
let fresh = false; // after a failure: ask the server again instead of the browser's cache
let busy = false;

async function load(address) {
  const reply = await fetch(address, fresh ? { cache: 'reload' } : {});
  if (!reply.ok) throw new Error(`${reply.status} ${address}`);
  return new Uint8Array(await reply.arrayBuffer());
}

async function sha256(bytes) {
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, '0')).join('');
}

function chosen(kinds) {
  const { theme, clock, temperature, rain } = form.elements;
  return kinds.find((kind) => kind.theme === theme.value && String(kind.clock) === clock.value
    && kind.temperature === temperature.value && kind.rain === rain.value);
}

function show(kind) {
  picture.src = kind.picture;
  picture.alt = kind.alt;
  button.textContent = `Download ${kind.name}`;
  if (untested) untested.hidden = kind.clock === 24 && kind.temperature === 'celsius' && kind.rain === 'mm';
  done.textContent = '';
  problem.textContent = '';
}

function save(bytes, name) {
  const address = URL.createObjectURL(new Blob([bytes], { type: 'application/octet-stream' }));
  const link = document.createElement('a');
  link.href = address;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(address), 60000);
}

// The finished file of a kind, or an Error whose message is for the visitor.
async function make(kind) {
  if (!globalThis.crypto?.subtle) throw new Error(NO_CHECK);
  let base;
  let parts;
  try {
    [base, parts] = await Promise.all([
      bases.get(kind.base) ?? load(kind.base),
      Promise.all(kind.parts.map(async ({ path, url, before }) => ({ path, before, bytes: await load(url) }))),
    ]);
  } catch {
    throw new Error(NOT_LOADED);
  }
  let bytes;
  try {
    bytes = assemble(base, parts);
  } catch {
    throw new Error(NOT_RIGHT);
  }
  if (bytes.length !== kind.size || await sha256(bytes) !== kind.sha256) throw new Error(NOT_RIGHT);
  bases.set(kind.base, base);
  return bytes;
}

async function download(kind) {
  if (busy) return;
  busy = true;
  button.setAttribute('aria-disabled', 'true'); // not `disabled`: the keyboard's focus stays on the button
  done.textContent = '';
  problem.textContent = '';
  try {
    save(await make(kind), kind.name);
    done.textContent = `Your file is ready: ${kind.name}. Look in your downloads, then follow the steps under Install.`;
    fresh = false;
  } catch (error) {
    problem.textContent = error.message;
    bases.clear();
    fresh = true;
  } finally {
    busy = false;
    button.removeAttribute('aria-disabled');
  }
}

async function start() {
  let kinds;
  try {
    const reply = await fetch(form.dataset.list);
    if (!reply.ok) throw new Error(`${reply.status}`);
    ({ kinds } = await reply.json());
    show(chosen(kinds));
  } catch {
    loading.textContent = 'This page did not load completely. Reload the page.';
    return;
  }
  form.addEventListener('change', () => {
    const kind = chosen(kinds);
    show(kind);
    const note = untested && !untested.hidden ? ` ${untested.textContent}` : '';
    said.textContent = `Picture: ${kind.alt}${note}`;
  });
  button.addEventListener('click', () => download(chosen(kinds)));
  form.addEventListener('submit', (event) => event.preventDefault());
  // WebKit shows no :focus-visible after an arrow key moves between radio buttons, so the page notes itself that the
  // keyboard is in use (style.css draws the ring then).
  document.addEventListener('keydown', () => form.classList.add('keys'));
  document.addEventListener('pointerdown', () => form.classList.remove('keys'));
  loading.hidden = true;
  form.hidden = false;
}

start();
