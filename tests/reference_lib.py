"""Helpers that compare a fresh build of a theme with a recorded reference.

A picture is compared by its pixels, not by its PNG file: the same picture can be saved in different PNG files.
`snapshot()` turns a built theme folder into {path: fingerprint}; `compare()` lists every difference from the reference.
"""
import hashlib
import json
from pathlib import Path

from PIL import Image

# The manifest keys that may differ from the reference. Everything else must be equal.
# Paths are written the way `walk()` writes them: dictionary keys, and list items by their `id` when they have one.
ALLOWED_MANIFEST_DIFFERENCES = (
    'theme.name',
    'theme.author',
    'theme.version',
    'data[w].url',
    'data[d].url',
    'data[w].location',     # the default build takes its place from the TV ("location": true and {lat}, {lon} in the URL)
    'data[d].location',
)

# A build with a place written in (--lat and --lon) has no "location" key: the reference has none either,
# so for such a build the key is not allowed.
ALLOWED_FIXED_PLACE_DIFFERENCES = tuple(key for key in ALLOWED_MANIFEST_DIFFERENCES if not key.endswith('.location'))


def pixel_fingerprint(path):
    """'MODE WxH sha256' of the decoded pixels of a PNG file."""
    with Image.open(path) as image:
        image.load()
        digest = hashlib.sha256(image.tobytes()).hexdigest()
        return f'{image.mode} {image.width}x{image.height} {digest}'


def file_fingerprint(path):
    return 'file ' + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def snapshot(folder):
    """{relative path: fingerprint} of every file of a built theme folder, except theme.json (it is compared on its own)."""
    folder = Path(folder)
    out = {}
    for path in sorted(p for p in folder.rglob('*') if p.is_file()):
        name = path.relative_to(folder).as_posix()
        if name == 'theme.json':
            continue
        out[name] = pixel_fingerprint(path) if path.suffix == '.png' else file_fingerprint(path)
    return out


def walk(value, prefix=''):
    """{path: leaf value} of a manifest. List items are named by their `id` (or by their position when they have none)."""
    out = {}
    if isinstance(value, dict):
        for key, item in value.items():
            out.update(walk(item, f'{prefix}.{key}' if prefix else key))
    elif isinstance(value, list):
        for position, item in enumerate(value):
            name = item.get('id', position) if isinstance(item, dict) else position
            out.update(walk(item, f'{prefix}[{name}]'))
        out[f'{prefix}#length'] = len(value)
    else:
        out[prefix] = value
    return out


def compare_manifests(fresh, reference, allowed=ALLOWED_MANIFEST_DIFFERENCES):
    """The differences between two manifests as readable lines. The paths in `allowed` may differ; nothing else may.
    The order of the layers counts: the layers are drawn in the order of the list."""
    problems = []
    a, b = walk(fresh), walk(reference)
    for key in sorted(set(a) | set(b)):
        if key in allowed:
            continue
        if key not in a:
            problems.append(f'manifest: {key} is missing (the reference has {b[key]!r})')
        elif key not in b:
            problems.append(f'manifest: {key} is new (value {a[key]!r})')
        elif a[key] != b[key] or type(a[key]) is not type(b[key]):
            problems.append(f'manifest: {key} is {a[key]!r}, the reference has {b[key]!r}')
    ids_a = [layer.get('id') for layer in fresh.get('layers', [])]
    ids_b = [layer.get('id') for layer in reference.get('layers', [])]
    if ids_a != ids_b:
        problems.append(f'manifest: the layers are in another order: {ids_a} instead of {ids_b}')
    return problems


def compare_files(fresh, reference):
    problems = []
    for name in sorted(set(fresh) | set(reference)):
        if name not in fresh:
            problems.append(f'file {name} is missing')
        elif name not in reference:
            problems.append(f'file {name} is new')
        elif fresh[name] != reference[name]:
            problems.append(f'file {name} differs: {fresh[name]} instead of {reference[name]}')
    return problems


def load_reference(folder, variant):
    """(manifest, {path: fingerprint}) recorded for a variant ('hills' or 'city')."""
    folder = Path(folder)
    manifest = json.loads((folder / f'sky-{variant}.theme.json').read_text(encoding='utf-8'))
    files = json.loads((folder / 'files.json').read_text(encoding='utf-8'))[variant]
    return manifest, files
