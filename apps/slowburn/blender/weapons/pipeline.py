"""Build one atlas set: geometry -> pack -> Cycles bake -> paint -> GLB + textures. Used by weapons.py and props.py.

usage (through the queue): tools/heavy.sh blender python3 blender/weapons/weapons.py [--size 2048] [--draft] [--only a,b] [--out DIR]
"""
import argparse
import json
import os
import time
import numpy as np
from PIL import Image
from armkit import bake, glb, mats, paint, uvpack


def args():
    a = argparse.ArgumentParser(); a.add_argument('--size', type=int, default=2048); a.add_argument('--draft', action='store_true'); a.add_argument('--only', default=''); a.add_argument('--out', default='')
    a.add_argument('--geo', action='store_true', help='geometry report only'); a.add_argument('--png', action='store_true'); return a.parse_args()


def save_tex(img, path, q, png=False):
    im = Image.fromarray(img)
    if png:
        im.save(path + '.png', compress_level=1); return os.path.getsize(path + '.png')
    im.save(path + '.avif', quality=q, subsampling='4:4:4', speed=3); return os.path.getsize(path + '.avif')


def build(name, models, presets, a, out, quality, bake_opts, margin=4, normal_bits=8, texname=None):
    t0 = time.time(); builds = [m.build() for m in models]; tn = texname or name
    for m, b in zip(models, builds):
        nt = len(b['P']); print(f'{m.name:22s} {nt:5d} tris  {len(b["dens"]):4d} islands  size {np.round(np.ptp(b["P"].reshape(-1, 3), 0), 3)}')
    print(f'total {sum(len(b["P"]) for b in builds)} tris')
    if a.geo:
        return builds, None
    scale, fill = uvpack.pack(builds, a.size, margin, key=tn, cell=4 if a.draft else 2); t1 = time.time()
    o = dict(bake_opts)
    if a.draft:
        o.update(spp=10, nspp=9); maps = bake.draft(builds, a.size, tn, **o)
    else:
        maps = bake.bake(builds, a.size, tn, **o)
    t2 = time.time()
    pt = paint.Painter(models, builds, maps, a.size, scale); pt.run(mats.lib(presets)); alb, nrm, msk = pt.maps(); t3 = time.time()
    os.makedirs(out, exist_ok=True); sz = {}
    for k, im in (('albedo', alb), ('nrm', nrm), ('mask', msk)):
        sz[k] = save_tex(im, f'{out}/{tn}_{k}', quality[k], a.png)
        for ext in (('avif', 'webp') if a.png else ('png',)):
            p = f'{out}/{tn}_{k}.{ext}'
            if os.path.exists(p):
                os.remove(p)
    st = glb.write(f'{out}/{name}.glb', builds, name, normal_bits); sz['glb'] = os.path.getsize(f'{out}/{name}.glb')
    print('files KB', {k: round(v / 1024) for k, v in sz.items()}, 'total', round(sum(sz.values()) / 1024), 'KB')
    print(f'times pack {t1 - t0:.0f} bake {t2 - t1:.0f} paint {t3 - t2:.0f} write {time.time() - t3:.0f}')
    return builds, st


def dump(path, obj, prec=4):
    def r(x):
        if isinstance(x, dict):
            return {k: r(v) for k, v in x.items()}
        if isinstance(x, (list, tuple, np.ndarray)):
            return [r(v) for v in x]
        if isinstance(x, (float, np.floating)):
            v = round(float(x), prec); return int(v) if v == int(v) else v
        if isinstance(x, np.integer):
            return int(x)
        return x
    lines = [f' {json.dumps(k)}: {json.dumps(r(v), separators=(", ", ": "))}' for k, v in obj.items()]
    open(path, 'w').write('{\n' + ',\n'.join(lines) + '\n}\n')
