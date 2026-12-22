"""Build one atlas set. Used by weapons.py and props.py.

  1 model   Blender builds every part (armkit/model_bpy.py): bevelled high poly, and from the same modifiers the low poly
  2 pack    the parts' own texture layout, packed by armkit/uvpack.py
  3 bake    Cycles, high poly to low poly: occlusion, cavity, edges, normals (armkit/bake.py); cached
  4 paint   our own painter turns those maps into worn paint, metal, wood and lettering (armkit/paint.py)
  5 write   GLB from Blender's low poly, AVIF textures, JSON, and with --blend an editable .blend

  python3 blender/weapons/weapons.py [--only a,b] [--size 2048] [--spp 32] [--out DIR] [--blend guns.blend]
Full quality is meant for GitHub's runners: .github/workflows/slowburn-models.yml. Here, go through tools/heavy.sh blender.
--draft is the quick look without Blender: the script's own mesh and our own ray caster. --geo just counts.
"""
import argparse
import hashlib
import json
import os
import shutil
import time
import numpy as np
from PIL import Image
from armkit import bake, glb, lettering, mats, native, paint, uvpack


def args():
    a = argparse.ArgumentParser(); a.add_argument('--size', type=int, default=2048); a.add_argument('--draft', action='store_true'); a.add_argument('--only', default=''); a.add_argument('--out', default='')
    a.add_argument('--geo', action='store_true', help='geometry report only'); a.add_argument('--png', action='store_true')
    a.add_argument('--spp', type=int, default=0, help='Cycles samples for occlusion (normals get half)'); a.add_argument('--blend', default='', help='also save the editable file here'); return a.parse_args()


def save_tex(img, path, q, png=False, fast=False):
    im = Image.fromarray(img)
    if png:
        im.save(path + '.png', compress_level=1); return path + '.png'
    im.save(path + '.avif', quality=q, subsampling='4:4:4', speed=8 if fast else 5); return path + '.avif'


def _cached(key, builds, objs, size, o):
    h = hashlib.sha1()
    for b in builds:
        for k in ('P', 'N', 'uv', 'slave', 'item', 'dev'):
            h.update(np.ascontiguousarray(np.round(b[k].astype(float), 6)).tobytes())
    h.update(f'{size} {sorted(o.items())} high 2'.encode()); path = f'{bake.CACHE}/high_{key}_{h.hexdigest()[:16]}.npz'
    if os.path.exists(path):
        with np.load(path) as d:
            return {k: d[k] for k in d.files}
    maps = bake.bake_high(builds, objs, size, key, **o); os.makedirs(bake.CACHE, exist_ok=True); np.savez(path, **maps); return maps


def build(name, models, presets, a, out, quality, bake_opts, margin=4, texname=None, extra=None, table=None):
    t0 = time.time(); tn = texname or name; objs = None
    if a.draft or a.geo:
        builds = [m.build() for m in models]
    else:
        from armkit import finish_bpy, model_bpy
        builds, objs = model_bpy.build(models, bake_opts['bevel'])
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
        o.update(spp=a.spp, nspp=max(4, a.spp // 2)) if a.spp else None
        maps = _cached(tn, builds, objs, a.size, o)
    t2 = time.time()
    pt = paint.Painter(models, builds, maps, a.size, scale); pt.run(mats.lib(presets)); alb, nrm, msk = pt.maps(); t3 = time.time()
    # everything is written beside the scratch folder first, then moved in one go: readers never see half a set
    os.makedirs(out, exist_ok=True); tmp = f'{native.SCRATCH}/out_{os.getpid()}'; os.makedirs(tmp, exist_ok=True); done = []
    for k, im in (('albedo', alb), ('nrm', nrm), ('mask', msk)):
        done.append(save_tex(im, f'{tmp}/{tn}_{k}', quality[k], a.png, a.size < 2048))
    done_obs = finish_bpy.models(builds) if objs else None
    st = glb.write(f'{tmp}/plain.glb', [finish_bpy.read(done_obs[b['name']], b['name']) for b in builds] if objs else builds, name, 16); glb.pack(f'{tmp}/plain.glb', f'{tmp}/{name}.glb'); done.append(f'{tmp}/{name}.glb'); os.remove(f'{tmp}/plain.glb')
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
    if a.blend and objs:
        finish_bpy.blend(a.blend, done_obs, objs, presets, f'{out}/{tn}', {m.name: {k: [x * m.unit for x in v] for k, v in m.info.items()} for m in models}, table(builds) if table else {}, 'guns' if tn == 'weapons' else tn)
    if lettering.NEW:
        print(f'  ! {len(lettering.NEW)} new texts: run blender/weapons/lettering.py so that other machines can draw them')
    print('files KB', {k: round(v / 1024) for k, v in sz.items()}, 'total', round(sum(sz.values()) / 1024), 'KB')
    print(f'times model+pack {t1 - t0:.0f} bake {t2 - t1:.0f} paint {t3 - t2:.0f} write {time.time() - t3:.0f}')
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
