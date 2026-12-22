"""Review pictures of what is in public/assets, in Cycles (default) or with the quick previewer (--quick, no queue).

  tools/heavy.sh blender python3 blender/weapons/review.py rack hands guns market club lobby roof phone [--out DIR] [--spp 24] [--w 960]
"""
import argparse
import json
import os
import sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from armkit.geo import R, T  # noqa: E402

GUNS = 'twins hornet loudhailer longshot shunt enemy_smg enemy_shotgun enemy_rifle enemy_cannon enemy_pistol'.split()
RACK = [('longshot', .10, .92), ('twins', -.62, .90), ('enemy_rifle', .10, .62), ('enemy_pistol', -.62, .62), ('loudhailer', .16, .34), ('hornet', -.52, .33), ('enemy_shotgun', .20, .06), ('enemy_smg', -.50, .06), ('enemy_cannon', .22, -.27), ('shunt', -.46, -.26)]
LINES = dict(
    market=[('crate', 18, 0), ('crate_plastic', -20, .25), ('noodle_stool', 10, .35), ('table', 12, 0), ('sign_board', -12, .1), ('barrel', 30, 0), ('trash_bag', 0, .2), ('cardbox', -25, .1), ('lantern', 0, .1), ('umbrella', 0, .1), ('trash_can', 10, 0)],
    small=[('bottle', 20, 0), ('bottle_tall', 90, 0), ('glass_tumbler', 0, 0), ('bowl', 0, 0), ('brick_chunk', 30, 0), ('vase', 0, 0), ('desk_lamp', -40, 0), ('extinguisher', -20, 0), ('cash_box', -20, 0), ('briefcase', -15, 0), ('stone_chunk', 0, 0), ('toolbox', 15, 0)],
    club=[('speaker', 20, 0), ('stool', 0, .2), ('table_round', 0, 0), ('chair_lounge', -25, .1), ('mic_stand', 0, .2), ('drinks_trolley', -20, 0), ('stanchion', 20, .2), ('monitor', -10, .2)],
    lobby=[('sculpture', 35, 0), ('chair', 25, .2), ('planter', 0, 0), ('table_long', -14, 0), ('suitcase', -25, .35), ('chair', 205, .1), ('desk_lamp', -30, .3)],
    roof=[('vending', 18, 0), ('ac_unit', 15, .1), ('coolant', 70, .3), ('gas_bottle', 80, .3), ('fire_drum', 0, 0), ('crate_metal', -20, .1), ('light_stand', 0, 0), ('cone', 12, .2), ('plank', 70, .3)])


def row(spec, defs, gap=.10):
    out = []; x = 0
    for n, yaw, dz in spec:
        if n not in defs:
            continue
        h = defs[n]['half']; c, s = abs(np.cos(np.radians(yaw))), abs(np.sin(np.radians(yaw))); w = h[0] * c + h[2] * s; x += w; out.append(('prop_' + n, T(x, h[1], dz) @ R('y', yaw), 'props')); x += w + gap
    return out


def main():
    a = argparse.ArgumentParser(); a.add_argument('what', nargs='+'); a.add_argument('--out', default='/tmp/nh/armoury/review'); a.add_argument('--spp', type=int, default=24); a.add_argument('--w', type=int, default=960); a.add_argument('--quick', action='store_true'); a.add_argument('--light', default='')
    a = a.parse_args(); os.makedirs(a.out, exist_ok=True); pub = os.environ.get('ARMOURY_PUB', os.path.abspath(f'{HERE}/../../public/assets')); defs = json.load(open(f'{pub}/props/props.json')); w = a.w; sh = []
    def add(name, items, light, **k):
        sh.append(dict(out=f'{a.out}/{name}.png', items=items, light=a.light or light, spp=a.spp, **k))
    for x in a.what:
        if x == 'rack':
            it = [('wpn_' + n, T(0, y, z), 'weapons') for n, z, y in RACK]
            for l in ('neon', 'market', 'lobby'):
                add(f'rack_{l}', it, l, az=78, el=6, fov=22, size=(w, int(w * .66)), gain=.6)
        elif x == 'guns':
            for i, n in enumerate(GUNS):
                add(f'{n}_q', [('wpn_' + n, None, 'weapons')], ('neon', 'market', 'club')[i % 3], az=128, el=20, size=(w, int(w * .5))); add(f'{n}_s', [('wpn_' + n, None, 'weapons')], 'studio', az=-90, el=3, size=(w, int(w * .5)))
        elif x == 'hands':
            for n in ('twins', 'hornet', 'loudhailer', 'enemy_cannon'):
                add(f'hand_{n}', [('wpn_' + n, None, 'weapons'), ('#hand', None, 'weapons', (.62, .63, .66) if not n.startswith('enemy') else (.05, .055, .07))], 'neon', az=212, el=22, size=(w, int(w * .56)), ignore_helpers=True, margin=1.5)
        elif x in LINES:
            add(f'line_{x}', row(LINES[x], defs, .05 if x == 'small' else .10), 'studio' if x == 'small' else x, az=0, el=12, fov=16, size=(w, int(w * .36)), floor=0.0, margin=1.04, gain=.55, floor_rough=.35)
        elif x == 'phone':                                     # roughly what the game camera sees, at the game's CSS size
            it = [('wpn_' + n, T(-.9 + i * .47, 1.25, 0) @ R('y', 180 - 12 * (i - 2)), 'weapons') for i, n in enumerate(GUNS[:5])] + [('wpn_' + n, T(-1.1 + i * .55, 1.3, 3.2) @ R('y', 15 * (i - 2)), 'weapons') for i, n in enumerate(GUNS[5:])]
            it += [(n, T(px, 0, pz) @ M, s) for (n, M, s), px, pz in zip(row(LINES['market'][:6], defs), (0,) * 6, (4.4,) * 6)]
            add('phone', it, 'market', az=180, el=6, fov=50, size=(956, 440), target=(0, 1.0, 1.5), dist=4.2, light_radius=2.2, floor=0.0, gain=.7)
    if a.quick:
        from armkit import quick
        from PIL import Image
        for s in sh:
            it = [i for i in s['items'] if not i[0].startswith('#')]; im = quick.shot(it, az=s['az'], el=s['el'], fov=s.get('fov', 28), size=s['size'], light=s['light'], margin=s.get('margin', 1.1), gain=s.get('gain', 1.0) * 1.3, target=s.get('target'), dist=s.get('dist'), light_radius=s.get('light_radius')); Image.fromarray(im).save(s['out']); print('quick', s['out'])
    else:
        from armkit.render import render
        render(sh)


main()
