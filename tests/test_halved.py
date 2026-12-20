#!/usr/bin/env python3
"""Checks on the halved wind art (a package holds at most 256 entries; the full sky theme has 338).

Usage: python3 tests/test_halved.py     (Pillow only; draws the art in memory, about a minute)
The halved plan ('halved' in wind_art.PLANS) draws the flag, the streaks and the sway with half the pictures:
every second picture of the full loop, at half the fps, so the loop is as long as the full one and every motion keeps its speed.
What must hold:
  H1 the default is unchanged: the default plan writes the same layers as the built folders sky-hills and sky-city (theme.json)
  H2 the halved pictures are exactly the full loop's even pictures, and all of one layer have the layer's size
  H3 the loop closes: the last picture is one step before the first (drawn again at the loop's end it equals the first)
  H4 the streaks keep their speed in px/s, the other layers their tempo
  H5 the layer counts, fps and groups in the manifest; the package entries (test_theme's mirror of the packer)
     are at most 256 with a margin of at least 10, in both themes
  H6 make_assets.make() writes a folder that test_theme.py accepts, with the halved plan by default and the full plan on request
  H7 the light streaks are in the middle of the sky; the strong ones are the recorded pictures
Prints 'sky halved tests passed' at the end; the first failure stops with a message.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
sys.path.insert(0, str(here.parent / 'generator'))

import layout  # noqa: E402
import make_assets  # noqa: E402
import strip_art  # noqa: E402
import test_theme  # noqa: E402
import theme_json  # noqa: E402
import wind_art  # noqa: E402

LAYERS = ('streaks', 'sway', 'flag')
MARGIN = 10


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def same(a, b):
    return a.tobytes() == b.tobytes() and a.size == b.size


def groups_of(frames, per):
    return [frames[i:i + per] for i in range(0, len(frames), per)]


def layer_frames(layer, variant, mode):
    if layer == 'streaks':
        a, b = wind_art.streak_tiles(mode)
        return a, b
    if layer == 'sway':
        return wind_art.sway_frames(variant, mode)[0], None
    return wind_art.flag_frames(variant, mode=mode), None


def boxes_of(layer, variant, mode):
    if layer == 'sway':
        return wind_art.sway_frames(variant, mode)[1]
    if layer == 'flag':
        return wind_art._flag(variant, layout.FLAG_DEFAULT, mode)[1]
    return None


def lit_windows_box(variant):
    """Where the picture of the lit windows goes: only the city has one (the generator passes this to the manifest)."""
    return strip_art.windows_box() if variant == 'city' else None


def test_default_unchanged():
    for variant in ('hills', 'city'):
        boxes = wind_art.boxes(variant)
        lights = lit_windows_box(variant)
        made = theme_json.manifest(variant, strip_art.strip_y(variant), boxes, lights=lights)
        committed = json.load(open(here.parent / f'sky-{variant}' / 'theme.json'))
        check(made['layers'] == committed['layers'], f'{variant}: the default plan must write the layers that are committed (sky-{variant}/theme.json)')
        check(wind_art.PLANS['full'] == wind_art.FULL_PLAN == {'streaks': 'full', 'sway': 'full', 'flag': 'full'}, 'PLANS[full] is the full plan: every layer full')
        check(wind_art.DEFAULT_PLAN is wind_art.PLANS['halved'], 'the default plan is the halved one')
        check(theme_json.manifest(variant, strip_art.strip_y(variant), boxes, plan=wind_art.PLANS['halved'], lights=lights)['layers'] == made['layers'],
              'plan=halved is the default')
        full = theme_json.manifest(variant, strip_art.strip_y(variant), wind_art.boxes(variant, plan=wind_art.FULL_PLAN), plan=wind_art.FULL_PLAN, lights=lights)
        check(full['layers'] != made['layers'], 'the full plan still differs from the default (it is still available)')


def test_every_second_picture():
    for variant in ('hills', 'city'):
        for layer in LAYERS:
            full_a, full_b = layer_frames(layer, variant, 'full')
            half_a, half_b = layer_frames(layer, variant, 'skip')
            fper = wind_art.LOOPS[layer]['full'][0]
            hper = wind_art.LOOPS[layer]['skip'][0]
            check(fper == 2 * hper, f'{layer}: skip has half the pictures per group ({hper} against {fper})')
            check(len(full_a) == len(half_a) * 2, f'{layer} {variant}: {len(half_a)} halved pictures against {len(full_a)}')
            # the sway and the flag are cropped to the ink of their own set, so compare what is drawn, not the crop
            box_full, box_half = boxes_of(layer, variant, 'full'), boxes_of(layer, variant, 'skip')
            for fg, hg in zip(groups_of(full_a, fper), groups_of(half_a, hper)):
                for n, image in enumerate(hg):
                    if box_full is None:
                        check(same(image, fg[2 * n]), f'{layer} {variant}: halved picture {n} is not the full picture {2 * n}')
                    else:
                        a, b = Image.new('RGBA', (240, 240)), Image.new('RGBA', (240, 240))
                        a.paste(fg[2 * n], box_full[:2])
                        b.paste(image, box_half[:2])
                        check(same(a, b), f'{layer} {variant}: halved picture {n} is not the full picture {2 * n}')
            check(len({i.size for i in half_a}) == 1, f'{layer} {variant}: pictures of one layer must have one size')


def test_short_frames_are_drawn_for_the_short_loop():
    """The 'short' pictures (the sway alternative) are drawn with swings snapped to the 1 s loop, not the 2 s one."""
    for variant in ('hills', 'city'):
        color = layout.FLAG_COLORS[layout.FLAG_DEFAULT]
        for layer, draw_for in (
                ('sway', lambda lv, t, T: wind_art._sway_canvas(variant, lv, t, T)),
                ('flag', lambda lv, t, T: wind_art._windsock(lv, t, T) if variant == 'hills' else wind_art._pennant(lv, t, color, T))):
            per, fps = wind_art.LOOPS[layer]['short']
            T = per / fps
            frames, box = (wind_art.sway_frames(variant, 'short') if layer == 'sway' else wind_art._flag(variant, layout.FLAG_DEFAULT, 'short'))
            check(len(frames) == 3 * per, f'{layer} {variant} short: {len(frames)} pictures')
            for level in range(3):
                for n in range(per):
                    want = draw_for(level, n / fps, T).crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
                    check(same(frames[level * per + n], want), f'{layer} {variant} short: picture {level * per + n} is not drawn for a {T} s loop')
    # the same for the full and skip pictures: drawn for their own loop length (2 s)
    for variant in ('hills', 'city'):
        for mode in ('full', 'skip'):
            per, fps = wind_art.LOOPS['sway'][mode]
            frames, box = wind_art.sway_frames(variant, mode)
            want = wind_art._sway_canvas(variant, 1, 1 / fps, per / fps).crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
            check(same(frames[per + 1], want), f'sway {variant} {mode}: picture {per + 1} is not drawn at t = 1/{fps} s')


def test_loop_closes():
    """Drawn once more at the end of the loop, the picture equals the first one (the swings are whole in the loop)."""
    for variant in ('hills', 'city'):
        for mode in ('full', 'skip', 'short'):
            frames, fps = wind_art.LOOPS['sway'][mode]
            T = frames / fps
            box = wind_art.sway_frames(variant, mode)[1]
            for level in range(3):
                first = wind_art._sway_canvas(variant, level, 0.0, T)
                again = wind_art._sway_canvas(variant, level, T, T)
                check(ImageChops.difference(first, again).getbbox() is None, f'sway {variant} {mode} level {level}: the loop of {T} s does not close')
            frames, fps = wind_art.LOOPS['flag'][mode]
            T = frames / fps
            for level in range(3):
                draw = ((lambda t, lv=level: wind_art._windsock(lv, t, T)) if variant == 'hills'
                        else (lambda t, lv=level: wind_art._pennant(lv, t, layout.FLAG_COLORS[layout.FLAG_DEFAULT], T)))
                diff = ImageChops.difference(draw(0.0), draw(T)).getchannel('A').point(lambda v: 255 if v > 64 else 0).histogram()[255]
                check(diff == 0, f'flag {variant} {mode} level {level}: the loop of {T} s does not close ({diff} px differ)')
    # a wrong frequency must be caught: 0.5 swings a second does not fit a 1 s loop
    broken = wind_art._sway_canvas('hills', 1, 1.0, 2.0)          # drawn as if the loop were 2 s long, ended after 1 s
    check(ImageChops.difference(wind_art._sway_canvas('hills', 1, 0.0, 2.0), broken).getbbox() is not None,
          'self-check: half a swing is not the start')
    # the streaks: the last picture shifted by one step is the first (spacing / shift is a whole number of steps)
    a, b = wind_art.streak_tiles('skip')
    for g in range(2):
        step = (10, 20)[g]
        whole_last, whole_first = Image.new('RGBA', (240, 136)), Image.new('RGBA', (240, 136))
        whole_last.paste(a[12 * g + 11], (0, 0))
        whole_last.paste(b[12 * g + 11], (120, 0))
        whole_first.paste(a[12 * g], (0, 0))
        whole_first.paste(b[12 * g], (120, 0))
        left = ImageChops.difference(ImageChops.offset(whole_last, -step, 0), whole_first).getbbox()
        check(left is None, f'streaks group {g}: the last picture moved one step must be the first (the loop does not close)')
    # and the self-check: a loop cut short (12 pictures of the full 24) does NOT close
    fa, fb = wind_art.streak_tiles('full')
    cut_last, cut_first = Image.new('RGBA', (240, 136)), Image.new('RGBA', (240, 136))
    cut_last.paste(fa[11], (0, 0))
    cut_last.paste(fb[11], (120, 0))
    cut_first.paste(fa[0], (0, 0))
    cut_first.paste(fb[0], (120, 0))
    check(ImageChops.difference(ImageChops.offset(cut_last, -5, 0), cut_first).getbbox() is not None,
          'self-check: a 1 s streak loop must not close (the copies are 120 px apart, it moves 60)')


def shift_between(a, b, limit=60):
    best = (None, 1 << 30)
    for s in range(limit):
        d = ImageChops.difference(ImageChops.offset(a, -s, 0), b).getchannel('A').point(lambda v: 255 if v > 64 else 0).histogram()[255]
        if d < best[1]:
            best = (s, d)
    return best[0]


def test_speeds():
    """The streaks move 60 px/s (light) and 120 px/s (strong) in the full loop and in the halved one."""
    for mode in ('full', 'skip'):
        per, fps = wind_art.LOOPS['streaks'][mode]
        a, b = wind_art.streak_tiles(mode)
        for g, want in enumerate((60, 120)):
            pics = []
            for i in (per * g, per * g + 1):
                w = Image.new('RGBA', (240, 136))
                w.paste(a[i], (0, 0))
                w.paste(b[i], (120, 0))
                pics.append(w)
            got = shift_between(pics[0], pics[1]) * fps
            check(got == want, f'streaks {mode} group {g}: {got} px/s, the expected speed is {want}')
    # the tempo of the other layers: the same loop length in seconds
    for layer in ('sway', 'flag'):
        check(wind_art.loop_seconds(layer, 'skip') == wind_art.loop_seconds(layer, 'full'), f'{layer}: skip keeps the loop length')
    check(wind_art.loop_seconds('streaks', 'skip') == wind_art.loop_seconds('streaks', 'full'), 'streaks: skip keeps the loop length')


def test_entry_count_mirror():
    """test_theme.package_entries counts what tools/theme_pack.py puts in a package: theme.json, each picture file once."""
    check(test_theme.MAX_ENTRIES == 256, 'the limit is the packer\'s and the firmware\'s 256')

    def anim(id_, source, frames):
        return {'id': id_, 'type': 'animation', 'source': source, 'frames': frames}
    theme = {'layers': [
        {'id': 'bg', 'type': 'shape'}, {'id': 't', 'type': 'text'},
        {'id': 'strip', 'type': 'image', 'source': 'images/strip.png'},
        anim('fog-a', 'animations/fog', 8), anim('fog-b', 'animations/fog', 8),     # one folder, two layers: counted once
        anim('rain', 'animations/rain', 15)]}
    got = test_theme.package_entries(theme)
    check(len(got) == 1 + 1 + 8 + 15, f'entries: theme.json + 1 image + 8 shared + 15 = 25, counted {len(got)}')
    check('animations/fog/007.png' in got and 'animations/fog/008.png' not in got, 'a folder of 8 has 000..007')
    over = {'layers': [anim('a', 'animations/a', 200), anim('b', 'animations/b', 56)]}
    check(len(test_theme.package_entries(over)) == 257, 'theme.json + 200 + 56 = 257 (one over the limit)')
    try:
        test_theme.test_entries(Path('x'), over, {})
    except AssertionError:
        pass
    else:
        check(False, 'a theme with 257 entries must be refused by test_entries')


STRONG_SHA256 = {       # sha256 of the strong-wind streak pictures (tile a then tile b), a recording
    'full': '606448704d47ce0d3324ad2236911f103b5929c5aaa7712e9c9d3b98ba404f81',
    'skip': '823a44949bda39cadcf979b3403b36e0baa6572c69ff85dae65799888ab25931'}
BAND_TOLERANCE = 8      # px. The light band is about 40 px tall in a sky about 105 px tall; 8 px off centre leaves at least ~28 px
#                         of clear sky above and ~28 px below (checked below as MARGIN_MIN), the same look as "in the middle".
MARGIN_MIN = 20


def streak_band(frames_a, frames_b, group, per):
    """(top, bottom) rows of all ink in one wind group's pictures (the streak layers sit at y 0)."""
    top, bottom = 10 ** 6, -1
    for tiles in (frames_a, frames_b):
        for image in tiles[group * per:(group + 1) * per]:
            box = image.getchannel('A').point(lambda v: 255 if v > 0 else 0).getbbox()
            if box:
                top, bottom = min(top, box[1]), max(bottom, box[3])
    return top, bottom


def sky_bottom(variant):
    """The first screen row that holds strip ink: the sky above it is what the streaks cross."""
    box = strip_art.make(variant)['images/strip.png'].getchannel('A').getbbox()
    return strip_art.strip_y(variant) + box[1]


def test_light_streaks_in_the_middle_and_strong_untouched():
    for mode in ('full', 'skip'):
        per = wind_art.LOOPS['streaks'][mode][0]
        a, b = wind_art.streak_tiles(mode)
        for variant in ('hills', 'city'):
            low = sky_bottom(variant)
            top, bottom = streak_band(a, b, 0, per)
            mid = low / 2
            centre = (top + bottom) / 2
            check(abs(centre - mid) <= BAND_TOLERANCE,
                  f'{mode} {variant}: the light-wind streaks run over rows {top}..{bottom} (centre {centre}); the sky is rows 0..{low} (centre {mid}); '
                  f'they must be centred within {BAND_TOLERANCE} px')
            check(top >= MARGIN_MIN and low - bottom >= MARGIN_MIN,
                  f'{mode} {variant}: light streaks rows {top}..{bottom} must keep {MARGIN_MIN} px clear above and below (sky 0..{low})')
        import hashlib
        h = hashlib.sha256()
        for tiles in (a, b):
            for image in tiles[per:]:
                h.update(image.tobytes())
        check(h.hexdigest() == STRONG_SHA256[mode], f'{mode}: the strong-wind streak pictures changed (they must stay byte-identical)')


def test_manifest_and_entries():
    want = {'streaks': (24, 6, 12), 'sway': (18, 3, 6), 'flag': (36, 6, 12)}       # frames, fps, group
    plan = wind_art.PLANS['halved']
    check(plan == {'streaks': 'skip', 'sway': 'skip', 'flag': 'skip'}, f'the halved plan is every second picture everywhere: {plan}')
    for variant in ('hills', 'city'):
        manifest = theme_json.manifest(variant, strip_art.strip_y(variant), wind_art.boxes(variant, plan=plan), plan=plan, lights=lit_windows_box(variant))
        layers = {l['id']: l for l in manifest['layers']}
        for id_ in ('streaks-a', 'streaks-b'):
            l = layers[id_]
            check((l['frames'], l['fps'], l['bind']['frame']['group']) == want['streaks'], f'{id_} {(l["frames"], l["fps"], l["bind"]["frame"]["group"])}')
        for id_ in ('sway', 'flag'):
            l = layers[id_]
            check((l['frames'], l['fps'], l['bind']['frame']['group']) == want[id_], f'{id_} {(l["frames"], l["fps"], l["bind"]["frame"]["group"])}')
        want_layers = 36 if variant == 'city' else 35
        check(len(manifest['layers']) == want_layers, f'{want_layers} layers (the base theme + the two fog layers + the peek layer{" + the lit windows" if variant == "city" else ""})')
        entries = len(test_theme.package_entries(manifest))
        check(entries <= test_theme.MAX_ENTRIES - MARGIN, f'{variant}: {entries} package entries, wanted at most {test_theme.MAX_ENTRIES - MARGIN} (margin {MARGIN})')
        print(f'  {variant}: {entries} package entries of {test_theme.MAX_ENTRIES}, margin {test_theme.MAX_ENTRIES - entries}')


def test_written_folders():
    with tempfile.TemporaryDirectory() as scratch:
        for variant in ('hills', 'city'):
            # halved is the default: the flag has 36 pictures
            out = Path(scratch) / f'sky-{variant}'
            make_assets.make(variant, out)
            check(len(list((out / 'animations' / 'flag').glob('*.png'))) == 36, 'the halved flag folder holds 36 pictures')
            t = subprocess.run([sys.executable, '-W', 'ignore', str(here / 'test_theme.py'), str(out)], capture_output=True, text=True)
            check(t.returncode == 0 and 'sky theme tests passed' in t.stdout, f'test_theme.py on the halved {variant}: {(t.stdout + t.stderr)[-400:]}')
        # the full plan is still available to make_assets.make(): the flag has 72 pictures
        out = Path(scratch) / 'sky-full'
        make_assets.make('hills', out, plan=wind_art.FULL_PLAN)
        check(len(list((out / 'animations' / 'flag').glob('*.png'))) == 72, 'the full plan keeps the 72 flag pictures')


def main():
    test_default_unchanged()
    print('H1 default unchanged ok')
    test_every_second_picture()
    print('H2 every second picture ok')
    test_short_frames_are_drawn_for_the_short_loop()
    test_loop_closes()
    print('H3 loops close ok')
    test_speeds()
    print('H4 speeds ok')
    test_light_streaks_in_the_middle_and_strong_untouched()
    print('H7 light streaks in the middle, strong untouched ok')
    test_entry_count_mirror()
    test_manifest_and_entries()
    print('H5 manifest and entries ok')
    test_written_folders()
    print('H6 written folders ok')
    print('sky halved tests passed')


if __name__ == '__main__':
    main()
