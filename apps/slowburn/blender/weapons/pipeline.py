"""Build one atlas set: geometry -> pack -> Cycles bake -> paint -> GLB + textures. Used by weapons.py and props.py.

usage (through the queue), Cycles first in a process of its own, then paint and export from the cached maps:
  tools/heavy.sh blender python3 blender/weapons/weapons.py --bakeonly
  tools/heavy.sh cpu python3 blender/weapons/weapons.py
  --draft swaps Cycles for our own ray caster (look-dev), --only a,b builds a few, --out DIR writes elsewhere, --geo just counts
"""
import argparse
import json
import os
import shutil
import time
import numpy as np
from PIL import Image
from armkit import bake, glb, mats, native, paint, uvpack


def args():
    a = argparse.ArgumentParser(); a.add_argument('--size', type=int, default=2048); a.add_argument('--draft', action='store_true'); a.add_argument('--only', default=''); a.add_argument('--out', default='')
    a.add_argument('--geo', action='store_true', help='geometry report only'); a.add_argument('--png', action='store_true')
    a.add_argument('--bakeonly', action='store_true', help='stop once the Cycles maps are cached: run it first, on its own, to keep memory low'); return a.parse_args()


def save_tex(img, path, q, png=False, fast=False):
    im = Image.fromarray(img)
    if png:
        im.save(path + '.png', compress_level=1); return path + '.png'
    im.save(path + '.avif', quality=q, subsampling='4:4:4', speed=8 if fast else 5); return path + '.avif'


def build(name, models, presets, a, out, quality, bake_opts, margin=4, texname=None, extra=None):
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
    if a.bakeonly:
        print(f'maps cached: pack {t1 - t0:.0f} bake {t2 - t1:.0f}'); return builds, None
    pt = paint.Painter(models, builds, maps, a.size, scale); pt.run(mats.lib(presets)); alb, nrm, msk = pt.maps(); t3 = time.time()
    # everything is written beside the scratch folder first, then moved in one go: readers never see half a set
    os.makedirs(out, exist_ok=True); tmp = f'{native.SCRATCH}/out_{os.getpid()}'; os.makedirs(tmp, exist_ok=True); done = []
    for k, im in (('albedo', alb), ('nrm', nrm), ('mask', msk)):
        done.append(save_tex(im, f'{tmp}/{tn}_{k}', quality[k], a.png, a.size < 2048))
    st = glb.write(f'{tmp}/plain.glb', builds, name, 16); glb.pack(f'{tmp}/plain.glb', f'{tmp}/{name}.glb'); done.append(f'{tmp}/{name}.glb'); os.remove(f'{tmp}/plain.glb')
    sz = {os.path.basename(p): os.path.getsize(p) for p in done}
    if extra:
        done += extra(tmp, builds)
    for p in done:
        shutil.move(p, f'{out}/{os.path.basename(p)}')
    for k in ('albedo', 'nrm', 'mask'):
        for ext in (('avif', 'webp') if a.png else ('png', 'webp')):
            p = f'{out}/{tn}_{k}.{ext}'
            if os.path.exists(p):
                os.remove(p)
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
