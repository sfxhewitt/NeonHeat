"""Checks that need no light: plans per floor, the nav mesh, faces that fight, pieces that float, and what it all costs."""
import json
import os
import subprocess
import sys
from collections import Counter
from types import SimpleNamespace
import numpy as np
from nhkit import build, export, mats, plan as planner
from .grid import MZ, W

OUT = '/tmp/nh/tower'


def floors(L, args=()):
    """One plan per storey, without the ceilings on top of everything."""
    os.makedirs(OUT, exist_ok=True)
    for name, z, lo, hi in (('ground', 0.0, (-16, -9), (16, 34.6)), ('upper', MZ, (-16, 17), (16, 45))):
        keep = lambda z0, z1: z1 > z - 0.35 and z0 < z + 2.4
        st = L.store
        boxes = []
        for b in st.boxes:
            c = planner.corners(b)
            if keep(c[:, 2].min(), c[:, 2].max()):
                boxes.append(type(b)(**{**b.__dict__, 'c': b.c - (0, 0, z)}))
        hulls = [type(h)(p=h.p - (0, 0, z), mat=h.mat) for h in st.hulls if keep(h.p[:, 2].min(), h.p[:, 2].max())]
        near = lambda s: abs(s.pos[2] - z) < 2.0
        down = lambda xs: [type(s)(**{**s.__dict__, 'pos': np.asarray(s.pos, float) - (0, 0, z)}) for s in xs if near(s)]
        enc = [{**e, 'lo': e['lo'] - (0, 0, z), 'hi': e['hi'] - (0, 0, z)} for e in L.encounters if e['lo'][2] - 1 < z + 0.6 < e['hi'][2]]
        store = SimpleNamespace(boxes=boxes, hulls=hulls, panes=[p for p in st.panes if z < p.pos[2] < z + 3.5], spawns=down(st.spawns), covers=down(st.covers), pickups=down(st.pickups), props=down(st.props),
                                lights=[x for x in st.lights if z < x.pos[2] < z + 5])
        ends = lambda s: s if s is not None and near(s) else None
        fake = SimpleNamespace(store=store, bounds=(np.array([*lo, 0.0]), np.array([*hi, 6.0])), mirrors=[], gates=[g for g in L.gates if keep(g['box'].c[2] - g['box'].h[2], g['box'].c[2] + g['box'].h[2])], encounters=enc,
                               start_at=ends(L.start_at), exit_at=ends(L.exit_at), views={k: v for k, v in L.views.items() if z < v['cam'][2] < z + 4}, title=f'{L.title}, {name} floor')
        print(planner.draw(fake, f'{OUT}/plan_{name}.png'))


def nav(L, args=()):
    """The walkable mesh and the reachability report, from a level.json that exists only in /tmp."""
    build.validate(L)
    info = {k: dict(file='-', range=1.0) for k in ('base', 'groups')}
    d = export.data(L, info, dict(file='-', min=[0, 0, 0], step=[1, 1, 1], dims=[1, 1, 1]), 64)
    os.makedirs(OUT, exist_ok=True)
    with open(f'{OUT}/level.json', 'w') as f:
        json.dump(d, f)
    r = subprocess.run(['node', 'tools/build_nav.mjs', f'{OUT}/level.json', f'{OUT}/nav.bin', '--preview', f'{OUT}/nav.png'], cwd=mats.APP, capture_output=True, text=True)
    print((r.stdout + r.stderr).strip()[-6000:])
    walkers(L)


def walkers(L):
    """How often would the Runner see somebody appear? For every spawn: the share of standing places in its fight's own area
    (camera height 1.9 m) with a clear line to it. The director avoids seen spawns, so a few hidden ones per fight are enough."""
    from mathutils.bvhtree import BVHTree
    from nhkit import geo as G
    g = G.Geo.join([p.geo for p in L.store.parts if p.kind == 'static' or p.kind.startswith('gate_lift') or p.kind.startswith('gate_g_l') or p.kind == 'gate_g_gallery'])
    cast = BVHTree.FromPolygons(g.v.tolist(), g.t.tolist()).ray_cast
    pos = {s.id: s.pos for s in L.store.spawns}
    for e in L.encounters:
        z = max(e['checkpoint'][2], 0.0)
        xs = [np.array([x, y, z + 1.9]) for x in np.arange(e['lo'][0] + 1, e['hi'][0], 2.2) for y in np.arange(e['lo'][1] + 1, e['hi'][1], 2.2)]
        xs = [q for q in xs if cast(q, (0, 0, -1), 2.6)[0] is not None and cast(q, (0, 0, -1), 1.2)[0] is None]
        row = []
        for s in dict.fromkeys(x['spawn'] for w in e['waves'] for x in w['enemies']):
            n = 0
            for q in xs:
                for h in (0.5, 1.5):
                    d = pos[s] + (0, 0, h) - q
                    ln = float(np.linalg.norm(d))
                    if cast(q, d / ln, ln - 0.1)[0] is None:
                        n += 1
                        break
            row.append(f'{s} {100 * n // max(len(xs), 1)}%')
        print(f"  {e['id']:7s} seen from: {', '.join(row)}")


def stats(L, args=()):
    n = Counter()
    for p in L.store.parts:
        n[(p.kind.split('_')[0], p.chunk)] += len(p.geo.t)
    tot = Counter()
    for (k, c), v in sorted(n.items()):
        print(f'  {k:7s} {c:10s} {v:7d}')
        tot[k] += v
    st = L.store
    print(f'  triangles {sum(tot.values())} ({dict(tot)}), parts {len(st.parts)}, draw calls {len(n)}')
    print(f'  props {len(st.props)}/70, panes {len(st.panes)}/14, volumetric lights {sum(x.volumetric for x in st.lights)}/16 of {len(st.lights)}, neons {len({p.neon for p in st.parts if p.neon >= 0})}, '
          f'covers {len(st.covers)}, colliders {len(st.boxes)} + {len(st.hulls)} hulls, gates {len(L.gates)}, probes {len(L.probes_at)}')
    area = Counter()
    for p in st.parts:
        if p.kind == 'static':
            area[p.chunk] += 0.5 * np.linalg.norm(p.geo.face_normals(), axis=1).sum() * p.lm ** 2
    print('  lightmap weight, m2:', {k: round(v) for k, v in area.items()}, round(sum(area.values())))


def check(L, args=()):
    """Coplanar faces of different pieces that overlap, and pieces that touch nothing."""
    ps = [p for p in L.store.parts if p.kind == 'static']
    faces = []
    for i, p in enumerate(ps):
        g = p.geo
        fn = g.face_normals()
        ar = np.linalg.norm(fn, axis=1)
        nn = fn / np.maximum(ar[:, None], 1e-12)
        for ax in range(3):
            for s in (1, -1):
                m = (nn[:, ax] * s > 0.9999) & (ar > 4e-4)
                if m.any():
                    v = g.v[g.t[m]]
                    off = np.round(v[:, :, ax].mean(1), 4)
                    for o in np.unique(off):
                        q = v[off == o].reshape(-1, 3)
                        faces.append((ax, s, o, i, *np.delete(q.min(0), ax), *np.delete(q.max(0), ax)))
    F = np.array(faces)
    bad = []
    solid = [p for p in ps if len(p.geo.t) in (12, 44)]       # boxes: they hide what lies inside them
    slo, shi = np.array([p.lo for p in solid]), np.array([p.hi for p in solid])
    b0, b1 = L.bounds

    def seen(ax, s, o, mid):
        """Is the middle of the overlap out in the open, on the side it faces?"""
        q = np.insert(np.asarray(mid, float), ax, o + s * 0.004)
        return bool((q > b0 - 0.2).all() and (q < b1 + 0.2).all()) and not ((slo < q) & (shi > q)).all(1).any()

    for ax in range(3):
        for s in (1, -1):
            f = F[(F[:, 0] == ax) & (F[:, 1] == s)]
            f = f[np.argsort(f[:, 2])]
            for a in range(len(f)):
                b = a + 1
                while b < len(f) and f[b, 2] - f[a, 2] < 0.0016:
                    if f[a, 3] != f[b, 3]:
                        lo, hi = np.maximum(f[a, 4:6], f[b, 4:6]), np.minimum(f[a, 6:8], f[b, 6:8])
                        d = hi - lo
                        if (d > 0.004).all() and d[0] * d[1] > 0.002 and seen(ax, s, f[a, 2], (lo + hi) / 2):
                            bad.append((d[0] * d[1], 'xyz'[ax], s, f[a, 2], lo, hi, ps[int(f[a, 3])], ps[int(f[b, 3])]))
                    b += 1
    bad.sort(key=lambda t: -t[0])
    names = mats.NAMES
    print(f'  {len(bad)} pairs of faces in one plane')
    for a, ax, s, o, lo, hi, p, q in bad[:40]:
        print(f'   {a:7.3f} m2  {"+" if s > 0 else "-"}{ax} at {o:.3f}  {np.round(lo, 2)}..{np.round(hi, 2)}  {p.chunk}/{names[p.mat]} and {q.chunk}/{names[q.mat]}')
    lo, hi = np.array([p.lo for p in ps]) - 0.006, np.array([p.hi for p in ps]) + 0.006
    alone = []
    for i, p in enumerate(ps):
        t = ((lo < hi[i]) & (hi > lo[i])).all(1)
        t[i] = False
        if not t.any():
            alone.append(p)
    print(f'  {len(alone)} pieces touch nothing')
    for p in alone[:20]:
        print(f'   {p.chunk}/{names[p.mat]} {np.round(p.lo, 2)}..{np.round(p.hi, 2)}')


def open_gates(L):
    """Slide every gate to where it goes when it opens (previews only)."""
    for g in L.gates:
        for p in L.store.parts:
            if p.kind == f"gate_{g['id']}":
                p.geo = p.geo.moved(g['move'])


def atlas_guard(strict=False):
    """The signage picture is made elsewhere and is sometimes half written: then preview with checkers instead of falling over.
    strict (exports): stop, because the screens would point at the wrong pictures."""
    pic = mats.atlas()[1]
    if pic:
        try:
            from PIL import Image
            Image.open(pic).load()
            return
        except Exception:
            if strict:
                raise SystemExit('public/assets/textures/signage.* is being rewritten: try again in a minute')
            print('signage atlas not readable right now: using checkers')
    mats.atlas = lambda: ({}, None)


COMMANDS = dict(floors=floors, nav=nav, stats=stats, check=check)
