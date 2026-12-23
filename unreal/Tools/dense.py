"""Builds the level's solid parts again from the same Blender scripts, rounder: real curves on every edge, pipe and lamp.

The browser version has to fit a phone, so its bevels are one flat cut and its pipes have eight sides. Nanite does not care,
so here each edge is a proper curve and round things are round. Same places, same materials, about ten times the triangles.

usage: python3 dense.py <app dir> <unreal dir> [level]
"""
import inspect
import sys
from pathlib import Path
import numpy as np

APP, UE = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
LEVEL = sys.argv[3] if len(sys.argv) > 3 else 'lantern'
sys.argv = [str(APP / f'blender/levels/{LEVEL}.py')]
sys.path[:0] = [str(APP / 'blender/lib'), str(APP / 'blender/levels'), str(Path(__file__).parent)]
sys.dont_write_bytecode = True

import importlib.util                                   # noqa: E402
import bpy                                              # noqa: E402,F401
spec = importlib.util.spec_from_file_location('nhkit', APP / 'blender/lib/nhkit/__init__.py', submodule_search_locations=[str(APP / 'blender/lib/nhkit')])
pkg = importlib.util.module_from_spec(spec)
sys.modules['nhkit'] = pkg
geo = importlib.import_module('nhkit.geo')              # before anything else has taken its functions by name

CURVE = 4      # steps round a bevel
ROUND = 3      # times as many sides


def edit(name, *swaps):
    src = inspect.getsource(getattr(geo, name))
    for old, new in swaps:
        assert old in src, f'{name} has changed: cannot find {old!r}'
        src = src.replace(old, new)
    exec(compile(src, f'dense:{name}', 'exec'), geo.__dict__)


# A true arc, not a near one: pulled in by its own radius (as the caps do) it has to shrink to a single point, or the caps
# end up with a tangle of points a hair apart and come out with holes in them. Very sharp corners keep the single cut.
edit('profile', ("            put(p[i] - d[a] * c, nr[a], nr[a], False)\n            put(p[i] + d[b] * c, nr[b], nr[b], False)\n",
                 "            half = math.acos(cosang) / 2\n"
                 "            if half > 0.82:\n"
                 "                put(p[i] - d[a] * c, nr[a], nr[a], False)\n"
                 "                put(p[i] + d[b] * c, nr[b], nr[b], False)\n"
                 "            else:\n"
                 "                rad = c / math.tan(half)\n"
                 "                mid = p[i] - d[a] * c - nr[a] * rad\n"
                 "                for s in np.linspace(0, 1, CURVE + 1):\n"
                 "                    n = (nr[a] * math.sin((1 - s) * 2 * half) + nr[b] * math.sin(s * 2 * half)) / math.sin(2 * half)\n"
                 "                    put(mid + n * rad, n, n, False)\n"))
geo.CURVE = CURVE
edit('lathe', ("    P, N, _, L, segs = profile(", "    seg = int(seg * ROUND)\n    P, N, _, L, segs = profile("))
geo.ROUND = ROUND
edit('sphere', ("max(5, seg // 2 + 1)", "max(5, seg * 2 + 1)"))
old_tube, old_sheet, old_box = geo.tube, geo.sheet, geo.box
geo.tube = lambda path, r, seg=8, *a, **k: old_tube(path, r, max(12, seg * 2), *a, **k)
geo.sheet = lambda fn, nu, nv, *a, **k: old_sheet(fn, nu * ROUND, nv * ROUND, *a, **k)


def box(size, bevel=0.012):
    """The one-cut bevel, bent into a curve: each edge strip and corner is split and pushed out onto a quarter circle."""
    h = np.broadcast_to(np.asarray(size, float), 3) / 2
    b = min(bevel, h.min() * 0.6)
    if b <= 1e-5:
        return old_box(size, bevel)
    core = h - b
    V, N, PN, T = [], [], [], []
    # A grid on each face of a cube; points past the flat part wrap round the edge, and all of them are projected on to
    # the sphere at the nearest corner. That is a rounded box, with no seams between face, edge and corner.
    t = np.tan(np.linspace(0, np.pi / 4, CURVE // 2 + 1))
    for axis in range(3):
        for sign in (-1.0, 1.0):
            u, v = (axis + 1) % 3, (axis + 2) % 3

            def line(c):
                return np.concatenate([-c * np.ones(len(t)), c * np.ones(len(t))]), np.concatenate([-t[::-1], t])
            cu, tu = line(core[u])
            cv, tv = line(core[v])
            nu, nv = len(cu), len(cv)
            C = np.zeros((nu, nv, 3))
            D = np.zeros((nu, nv, 3))
            C[..., axis] = sign * core[axis]
            C[..., u], C[..., v] = cu[:, None], cv[None, :]
            D[..., axis] = sign
            D[..., u], D[..., v] = tu[:, None], tv[None, :]
            D /= np.linalg.norm(D, axis=-1, keepdims=True)
            base = sum(len(x) for x in V)
            V.append((C + D * b).reshape(-1, 3))
            N.append(D.reshape(-1, 3))
            pn = np.zeros((nu * nv, 3))
            pn[:, axis] = sign
            PN.append(pn)
            i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv - 1), indexing='ij')
            a = base + (i * nv + j).reshape(-1)
            q = np.stack([a, a + nv, a + nv + 1, a + 1], 1)
            if sign < 0:
                q = q[:, ::-1]
            T += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    return geo.Geo(np.concatenate(V), np.concatenate(N), None, np.concatenate(T), np.concatenate(PN))


geo.box = box
spec.loader.exec_module(pkg)

# The script and its folder of parts share a name, so the script is loaded by its path.
main = importlib.util.spec_from_file_location('level_script', APP / f'blender/levels/{LEVEL}.py')
mod = importlib.util.module_from_spec(main)
main.loader.exec_module(mod)
level = mod.L
from nhkit import export, scene, mats                    # noqa: E402
from glb import Glb                                      # noqa: E402

LAYERS = [m['name'] for m in mats.table()]
chunks = {}
for p in level.store.parts:
    if p.kind == 'static' and len(p.geo.t):
        chunks.setdefault(p.chunk, {}).setdefault(p.mat, []).append(p)
total = 0
for c, by in sorted(chunks.items()):
    g = Glb()
    prims = []
    for m, ps in sorted(by.items()):
        j = geo.Geo.join([p.geo for p in ps])
        uv = np.concatenate([scene.tile_uv(p) for p in ps]) * (1, -1)
        t = scene.clean_tris(j.v, j.t)
        prims.append(g.primitive(t, LAYERS[m], export.axes(j.v), export.axes(j.n), uv, None, j.c))
        total += len(t)
    g.save(UE / 'Import/Level' / f'static_{c}.glb', [g.mesh(f'static_{c}', prims)])
print(len(chunks), 'solid pieces rebuilt,', total, 'triangles')
