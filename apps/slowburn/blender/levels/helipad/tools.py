"""Command line of the roof: nhkit's commands plus our own previews and checks."""
import json
import math
import os
import subprocess
import sys

import numpy as np

from . import base, develop
from .base import CX, CY, L, PAD

OUT = '/tmp/nh/helipad'


def calm():
    """Take the lightning out of the store (for pictures; bakes keep it)."""
    st = L.store
    st.emitters = [e for e in st.emitters if e.group != 0]
    st.parts = [p for p in st.parts if p.grp != 0]


def open_gates():
    """Pictures show the level as it is when you may walk on: gates out of the way."""
    for g in L.gates:
        for p in L.store.parts:
            if p.kind == f"gate_{g['id']}":
                p.geo.v = p.geo.v + g['move']
            elif p.kind == 'emit' and p.fx == 0 and (abs(p.geo.v.mean(0) - g['box'].c) < g['box'].h + 0.1).all():
                p.geo.v = p.geo.v + g['move']


def stats():
    rows, tot = {}, 0
    for p in L.store.parts:
        k = f'{p.kind.split("_")[0]}_{p.chunk}'
        r = rows.setdefault(k, [0, 0, 0.0])
        n = len(p.geo.t)
        r[0] += 1
        r[1] += n
        tot += n
        if p.kind == 'static':
            r[2] += 0.5 * float(np.linalg.norm(p.geo.face_normals(), axis=1).sum()) * p.lm ** 2
    area = sum(r[2] for r in rows.values())
    for k, (a, n, m) in sorted(rows.items(), key=lambda x: -x[1][1]):
        print(f'{k:22s} {a:5d} parts {n:7d} tris  {m / max(area, 1e-9) * 100:5.1f}% of the lightmap')
    st = L.store
    print(f'{sum(len(p.geo.v) for p in L.store.parts)} vertices')
    print(f'total {tot} tris, weighted area {area:.0f} m2 -> about {math.sqrt(2048 ** 2 * 0.72 / area):.0f} texels per metre at 2048')
    print(f'{len(rows)} nodes, {len(st.boxes) + len(st.hulls)} colliders, {len(st.panes)} panes, {len(st.props)} props, {L._neon} neons, {len(st.lights)} lights ({sum(x.volumetric for x in st.lights)} volumetric), {len(st.emitters)} emitters, {len(st.covers)} covers, {len(st.spawns)} spawns')


def level_json():
    """What the game would read, without a bake: good enough for the nav builder and for physics questions."""
    from nhkit import export
    info = {k: dict(file=f'{k}.png', range=1.0) for k in ('base', 'groups')}
    d = export.data(L, info, dict(file='probes.bin', min=[0, 0, 0], step=[1, 1, 1], dims=[2, 2, 2]), 64)
    os.makedirs(OUT, exist_ok=True)
    p = f'{OUT}/level.json'
    with open(p, 'w') as f:
        json.dump(d, f)
    return p


def nav():
    p = level_json()
    app = base.mats.APP
    r = subprocess.run(['node', os.path.join(app, 'tools', 'build_nav.mjs'), p, f'{OUT}/nav.bin', '--preview', f'{OUT}/nav.png'], cwd=app, capture_output=True, text=True)
    print((r.stdout + r.stderr).strip()[-4000:])


def check():
    """Spacing, sight and height questions a drawing does not answer."""
    from nhkit.build import validate
    validate(L)
    st = L.store
    pad = [s for s in st.covers if s.pos[2] > 1.2 and math.hypot(s.pos[0] - CX, s.pos[1] - CY) < 15]
    a = sorted((math.degrees(math.atan2(s.pos[1] - CY, s.pos[0] - CX)), s) for s in pad)
    print('pad covers by bearing:', ', '.join(f'{b:.0f}' for b, _ in a))
    # clear circle in the middle of the pad
    near = 99.0
    for b in st.boxes:
        c = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * b.h @ b.r.T + b.c
        if c[:, 2].max() > PAD + 0.1 and c[:, 2].min() < PAD + 1.8:
            near = min(near, float(np.hypot(c[:, 0] - CX, c[:, 1] - CY).min()))
    print(f'nearest obstacle to the middle of the pad: {near:.1f} m')
    # can a dive (feet 0.71 m up) carry the Runner over an edge from something he can stand on?
    for b in st.boxes:
        c = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * b.h @ b.r.T + b.c
        g = PAD if c[:, 1].mean() > 6 else 0.0
        t = c[:, 2].max() - g
        if 0.2 < t < 0.75 and c[:, 2].min() < g + 0.4:
            print(f'  climbable: top {t:.2f} m at ({b.c[0]:.1f}, {b.c[1]:.1f})')
    from nhkit.plan import _clear
    eyes = {'stair head': (-7, -14.6, 1.9), 'deck middle': (2, -8, 1.9), 'ramp foot': (0, -3, 1.9), 'pad middle': (0, 18, PAD + 1.9), 'pad south': (0, 9, PAD + 1.9)}
    for s in st.spawns:
        see = [n for n, e in eyes.items() if _clear(L, np.array(e, float), s.pos + (0, 0, 1.5)) > 0.98 or _clear(L, np.array(e, float), s.pos + (0, 0, 0.5)) > 0.98]
        print(f'  spawn {s.id:9s} seen from: {", ".join(see) or "nowhere"}')


def layout():
    """Would the lightmap hold it? Culling and packing only: no light, nothing written."""
    from nhkit import build
    m = build.Mesh(L)
    bad = ~np.isfinite(m.g.v).all(1) | ~np.isfinite(m.g.n).all(1) | ~np.isfinite(m.g.uv).all(1)
    print(f'{len(m.g.t)} static triangles, {int(m.hidden.sum())} never seen, {int(bad.sum())} bad vertices')
    for n in (2048, 1024, 512):
        y = build.Layout(m, n)
        print(f'{n}: {y.count} charts, {y.micro} small ones, {y.density:.1f} texels per metre, {y.fill * 100:.0f}% full')
    seen = ~m.hidden
    a = 0.5 * np.linalg.norm(m.g.face_normals(), axis=1) * seen * np.array([p.lm for p in m.parts])[m.tpart] ** 2
    c = np.array([p.chunk for p in m.parts])[m.tpart]
    print(', '.join(f'{k} {a[c == k].sum() / a.sum() * 100:.0f}%' for k in sorted(set(c), key=lambda k: -a[c == k].sum())))


def pad_plan():
    """The floor plan of the pad: same drawing with everything north of the ramp lowered to z = 0."""
    st = L.store
    keep = [(b, b.c.copy()) for b in st.boxes], [(h, np.array(h.p)) for h in st.hulls]
    for b in st.boxes:
        if b.c[1] > 6:
            b.c = b.c - (0, 0, PAD)
    for h in st.hulls:
        if np.asarray(h.p)[:, 1].mean() > 6:
            h.p = np.asarray(h.p) - (0, 0, PAD)
    print(L.plan(f'{OUT}/plan_pad.png', cut=1.7))
    for b, c in keep[0]:
        b.c = c
    for h, p in keep[1]:
        h.p = p


def main():
    from nhkit import preview
    a = sys.argv[1:] or ['plan']
    if 'flash' in a:
        a.remove('flash')
        develop.FLASH = True
    elif not any(x in a for x in ('none', 'draft', 'mid', 'final', 'check', 'nav', 'stats', 'layout')):
        calm()
    if 'shut' in a:
        a.remove('shut')
    elif any(x in a for x in ('clay', 'look', 'view', 'walk', 'sketch')):
        open_gates()
    if 'rain' in a:
        a.remove('rain')
        develop.RAIN = True
    if 'kit' in a:  # nhkit's own quick developer, for comparison
        a.remove('kit')
    else:
        preview.develop = develop.develop
    if 'sketch' in a:
        i = a.index('sketch')
        names = a[i + 1:] or list(L.views)
        from . import sketch
        import time
        for n in names:
            t = time.process_time()
            print(sketch.picture(L, n, w=640, h=294, ss=1.0), f'{time.process_time() - t:.1f}s cpu', flush=True)
        del a[i:]
        if not a:
            return
    own = {'stats': stats, 'check': check, 'nav': nav, 'padplan': pad_plan, 'layout': layout}
    while a and a[0] in own:
        own[a.pop(0)]()
    if a:
        sys.argv[1:] = a
        L.main()
