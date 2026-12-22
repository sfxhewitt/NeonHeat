"""From records to a finished level folder: cull, unwrap, bake, denoise, encode, export, check."""
import hashlib
import json
import math
import os
import resource
import subprocess
import time
import warnings
import zipfile
import numpy as np
from . import export, geo as G, mats, scene

# size, samples (surfaces), samples (points: probes and small parts), probe spacing
PRESETS = {
    'none': dict(size=64, spp=0, pts=0, step=2.0),
    'draft': dict(size=512, spp=40, pts=64, step=2.0),
    'mid': dict(size=1024, spp=64, pts=160, step=1.5),
    'final': dict(size=2048, spp=64, pts=320, step=1.5),
}
PAD = 3  # empty texels between charts


class Log:
    def __init__(self):
        self.t0 = self.t = time.time()

    def __call__(self, msg):
        now = time.time()
        print(f'[build] {msg}  ({now - self.t:.1f}s, total {now - self.t0:.0f}s)', flush=True)
        self.t = now


def run(level, preset, out=None):
    ps = PRESETS[preset]
    log = Log()
    out = out or os.path.join(mats.ASSETS, 'levels', level.id)
    os.makedirs(out, exist_ok=True)
    validate(level)
    mesh = Mesh(level)
    log(f'{len(level.store.parts)} parts, {len(mesh.g.t)} triangles, {mesh.hidden.sum()} hidden ones dropped')
    layout = Layout(mesh, ps['size'], flat=not ps['spp'])
    log(f'{layout.count} charts and {layout.micro} small ones at {layout.density:.1f} texels per metre, {layout.fill * 100:.0f}% full')
    vol = Volume(level, mesh, ps['step'])
    if ps['spp']:
        maps = bake(level, mesh, layout, vol, ps, log)
    else:
        maps = placeholder(level, mesh, layout, vol)
    info = encode(maps, layout, out, log)
    export.write(level, mesh, layout, vol, maps, info, out)
    log(f'exported; peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576:.2f} GB, {time.process_time():.0f} s of CPU')
    level._built = dict(mesh=mesh, layout=layout, vol=vol, maps=maps, info=info, out=out)
    if ps['spp']:
        keep(level, mesh, layout, vol, maps, info, out)
    finish(level, out)
    return out


def keep(level, mesh, layout, vol, maps, info, out):
    """Remember the baked level (exactly as it was encoded) so that `baked` can show it without baking again."""
    from PIL import Image
    ok = ~mesh.hidden
    dec = {k: (np.asarray(Image.open(os.path.join(out, info[k]['file'])).convert('RGB'), np.float32)[::-1] / 255) ** 2 * info[k]['range'] for k in ('base', 'groups')}
    d = f'/tmp/nh/{level.id}'
    os.makedirs(d, exist_ok=True)
    np.savez(os.path.join(d, 'bake.npz'), v=mesh.g.v.astype(np.float32), n=mesh.g.n.astype(np.float32), t=mesh.g.t[ok], uv=layout.uv.astype(np.float32), tile=np.concatenate([scene.tile_uv(p) for p in mesh.parts]).astype(np.float32),
             col=mesh.g.c.astype(np.float32), mat=np.array([p.mat for p in mesh.parts])[mesh.tpart][ok], probes=maps['probes'].astype(np.float32), probe_groups=maps['probe_groups'].astype(np.float32),
             probe_dims=np.array(vol.dims), probe_lo=vol.lo, probe_step=vol.step, **dec)


def finish(level, out):
    app = mats.APP
    nav = os.path.join(app, 'tools', 'build_nav.mjs')
    if os.path.exists(nav):
        os.makedirs(f'/tmp/nh/{level.id}', exist_ok=True)
        r = subprocess.run(['node', nav, os.path.join(out, 'level.json'), os.path.join(out, 'nav.bin'), '--preview', f'/tmp/nh/{level.id}/nav.png'], cwd=app, capture_output=True, text=True)
        print((r.stdout + r.stderr).strip()[-600:], flush=True)
    chk = os.path.join(app, 'tools', 'level_check.mjs')
    if os.path.exists(chk):
        r = subprocess.run(['node', chk, out], cwd=app, capture_output=True, text=True)
        print((r.stdout + r.stderr).strip()[-3000:], flush=True)


def validate(level):
    """Mistakes that would only show up in the game, reported while the script is still open."""
    bad = []
    ids = [s.id for s in level.store.spawns]
    bad += [f'spawn id {i!r} used twice' for i in {i for i in ids if ids.count(i) > 1}]
    gates = {g['id'] for g in level.gates}
    for e in level.encounters:
        bad += [f"encounter {e['id']}: no spawn {x['spawn']!r}" for w in e['waves'] for x in w['enemies'] if x['spawn'] not in ids]
        bad += [f"encounter {e['id']}: no gate {g!r}" for g in e['gates'] if g not in gates]
    used = {r.group for r in level.store.emitters if r.group >= 0} | {p.grp for p in level.store.parts if p.grp >= 0}
    bad += [f'light group {g} is used but never described: call L.group({g}, colour, mode)' for g in used if g not in level.groups]
    kinds = scene.prop_types()
    bad += [f'no prop {t!r}. There are: {", ".join(kinds)}' for t in sorted({p.type for p in level.store.props} - set(kinds))]
    if level.start_at is None:
        bad.append('no L.start(...)')
    if level.exit_at is None:
        bad.append('no L.exit(...)')
    if bad:
        raise SystemExit('level script problems:\n  ' + '\n  '.join(bad))


# ---------------------------------------------------------------- geometry
class Mesh:
    """All static parts joined, with a flag for triangles nobody can ever see."""

    def __init__(self, level):
        self.parts = [p for p in level.store.parts if p.kind == 'static' and len(p.geo.t)]
        self.g = G.Geo.join([p.geo for p in self.parts])
        nv = [len(p.geo.v) for p in self.parts]
        nt = [len(p.geo.t) for p in self.parts]
        self.vpart = np.repeat(np.arange(len(self.parts)), nv)
        self.tpart = np.repeat(np.arange(len(self.parts)), nt)
        self.voff, self.toff = np.r_[0, np.cumsum(nv)], np.r_[0, np.cumsum(nt)]
        from mathutils.bvhtree import BVHTree
        self.bvh = BVHTree.FromPolygons(self.g.v.tolist(), self.g.t.tolist())
        self.fn = G.unit(self.g.face_normals())
        self.hidden = self._cull(level)
        mean = np.array([m['mean'] for m in mats.table()])
        wet = np.array([m['wetness'] for m in mats.table()])
        metal = np.array([m['metal'] for m in mats.table()])
        mi = np.array([p.mat for p in self.parts])[self.vpart]
        alb = mean[mi] * self.g.c[:, :3] * (1 - 0.45 * wet[mi] * self.g.c[:, 3])[:, None]
        self.albedo = np.clip(alb * (1 - 0.35 * metal[mi])[:, None], 0, 0.85)

    def _air(self, level, cell=0.4):
        """Voxels of open air connected to where the player starts: the places a camera can be."""
        lo, hi = level.bounds
        dims = np.maximum(np.ceil((hi - lo) / cell).astype(int), 1)
        size = (hi - lo) / dims
        cast = self.bvh.ray_cast
        eye = lambda s: tuple(np.clip(((s.pos + (0, 0, 1.3) - lo) / size).astype(int), 0, dims - 1))
        full = np.zeros(dims, bool)
        todo = [eye(s) for s in [level.start_at, *level.store.spawns] if s is not None]
        for q in todo:
            full[q] = True
        steps = [(np.array(d), np.array(d) * size) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        reach = float(size.max()) + 1e-3
        while todo:
            q = todo.pop()
            p = lo + (np.array(q) + 0.5) * size
            for d, v in steps:
                r = (q[0] + d[0], q[1] + d[1], q[2] + d[2])
                if min(r) < 0 or r[0] >= dims[0] or r[1] >= dims[1] or r[2] >= dims[2] or full[r]:
                    continue
                if cast(p, d.tolist(), min(reach, abs(float(v.sum()))))[0] is None:
                    full[r] = True
                    todo.append(r)
        return full, lo, size

    def _cull(self, level):
        g, n = self.g, self.fn
        a, b, c = (g.v[g.t[:, i]] for i in range(3))
        mid = (a + b + c) / 3
        lo, hi = level.bounds[0] - (1.0, 1.0, 0.0), level.bounds[1] + (1.0, 1.0, 1.0)
        box = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        away = (np.einsum('ij,kj->ik', n, box) - (n * mid).sum(1)[:, None]).max(1) < 1e-3
        cast = self.bvh.ray_cast
        air, a0, cell = self._air(level)
        dims = np.array(air.shape)
        along = np.array([0.06, 0.2, 0.45, 0.8, 1.3, 2.0, 3.0, 4.5, 6.5, 9.0, 13.0, 18.0])

        def open_(p, v, far):
            """Does the free stretch of this ray pass through air a camera can reach?"""
            q = p + v * along[along < far][:, None]
            i = np.floor((q - a0) / cell).astype(int)
            i = i[((i >= 0) & (i < dims)).all(1)]
            return bool(air[i[:, 0], i[:, 1], i[:, 2]].any())

        t1 = G.unit(np.cross(n, np.where(np.abs(n[:, 2:3]) < 0.9, (0, 0, 1.0), (1.0, 0, 0))))
        t2 = np.cross(n, t1)
        rays = [(1.0, 0.0, 0.0), *[(0.55, 0.83 * math.cos(q), 0.83 * math.sin(q)) for q in np.radians((20, 110, 200, 290))], *[(0.2, 0.98 * math.cos(q), 0.98 * math.sin(q)) for q in np.radians((65, 155, 245, 335))]]
        todo = np.flatnonzero(~away)
        for w in ((1 / 3, 1 / 3, 1 / 3), (0.86, 0.07, 0.07), (0.07, 0.86, 0.07), (0.07, 0.07, 0.86)):
            o = a[todo] * w[0] + b[todo] * w[1] + c[todo] * w[2] + n[todo] * 0.004
            left = np.ones(len(todo), bool)
            for r in rays:
                k = np.flatnonzero(left)
                if not len(k):
                    break
                j = todo[k]
                d = n[j] * r[0] + t1[j] * r[1] + t2[j] * r[2]
                for i, p, v in zip(k, o[k], d):
                    h = cast(p, v)
                    if (h[0] is None or h[1].dot(v) < 0) and open_(p, v, h[3] if h[0] is not None else 30.0):
                        left[i] = False
            todo = todo[left]
        # Distant things (a skyline beyond the bounds) hardly ever hit the playable air by chance: aim for it.
        spots = np.argwhere(air)
        if len(todo) and len(spots):
            pick = a0 + (spots[np.linspace(0, len(spots) - 1, 60).astype(int)] + 0.5) * cell
            seen = np.zeros(len(todo), bool)
            for i, j in enumerate(todo):
                v = pick - mid[j]
                ln = np.linalg.norm(v, axis=1)
                front = np.flatnonzero((v @ n[j]) > 0.02 * ln)
                for q in front:
                    if cast(mid[j] + n[j] * 0.004, v[q] / ln[q], ln[q])[0] is None:
                        seen[i] = True
                        break
            todo = todo[~seen]
        out = away
        out[todo] = True
        return out


# ---------------------------------------------------------------- lightmap layout
class Layout:
    """Texel-aligned packing. The outermost texel centres of a chart lie exactly on its edges, so neighbours agree without gutters;
    thin and tiny charts collapse to rows and dots of texels that are baked as points."""

    def __init__(self, mesh, size, flat=False):
        self.size = size
        g = mesh.g
        if flat:  # nothing will be baked: every point reads the middle of a plain picture
            self.uv = np.full((len(g.v), 2), 0.5)
            self.count = self.micro = self.n = 0
            self.density = self.fill = 0.0
            return
        lab = g.charts()
        used = np.zeros(len(g.v), bool)
        used[g.t[~mesh.hidden].ravel()] = True
        live = np.unique(lab[used])
        remap = np.full(lab.max() + 1, -1)
        remap[live] = np.arange(len(live))
        self.chart = np.where(used, remap[lab], -1)  # per vertex
        n = len(live)
        self.n = n
        order = np.argsort(self.chart, kind='stable')
        order = order[self.chart[order] >= 0]
        start = np.searchsorted(self.chart[order], np.arange(n + 1))
        uv = g.uv[order]
        lo = np.minimum.reduceat(uv, start[:-1])
        hi = np.maximum.reduceat(uv, start[:-1])
        self.lo, self.dim = lo, np.maximum(hi - lo, 1e-4)
        first = order[start[:-1]]
        part = mesh.vpart[first]
        weight = np.array([p.lm for p in mesh.parts])[part]
        # Flat or curved? Area-weighted mean normal.
        tc = self.chart[g.t[:, 0]]
        ok = (tc >= 0) & ~mesh.hidden
        area = np.linalg.norm(g.face_normals(), axis=1)
        s = np.zeros((n, 3))
        np.add.at(s, tc[ok], (mesh.fn * area[:, None])[ok])
        tot = np.bincount(tc[ok], area[ok], n)
        self.curved = np.linalg.norm(s, axis=1) / np.maximum(tot, 1e-12) < 0.88
        weight = weight * np.where((s[:, 2] / np.maximum(tot, 1e-12)) < -0.7, 0.7, 1.0)  # ceilings are seen from afar
        self.weight = np.maximum(weight, 0.02)
        self._pack(size)
        self._place(mesh, order, start)

    def _sizes(self, T):
        px = self.dim * (T * self.weight)[:, None]
        # round things need a few texels round them to look round
        lim = np.where(self.curved[:, None] & (self.dim > 0.12), np.maximum(px, np.minimum(8.0, self.dim * 40)), px)
        w = np.maximum(np.round(lim).astype(int) + 1, 1)
        thin = lim < 1.6
        w[thin] = 1
        return w

    def _pack(self, size):
        from scipy.ndimage import maximum_filter1d
        est = math.sqrt(size * size * 0.8 / max(float((self.dim.prod(1) * self.weight ** 2).sum()), 1e-6))
        lo, hi, best = 0.0, None, None
        T = min(est, 400.0)
        for _ in range(9):
            w = self._sizes(T)
            r = self._try(w, size, maximum_filter1d)
            if r is not None:
                best, lo = (T, w, *r), T
                if hi is None:
                    if T >= 400:
                        break
                    T *= 1.12
                    continue
            else:
                hi = T
            if hi - lo < 0.015 * hi:
                break
            T = (lo + hi) / 2 if lo else T * 0.85
        if best is None:
            raise SystemExit('the lightmap cannot hold this level: lower lm= on big or numerous parts')
        self.density, self.wh, self.small, self.pos, self.rot, self.mpos, self.fill = best
        self._no_overlap()

    def _no_overlap(self):
        """Two charts on the same texels would light one surface with another's light: refuse to go on."""
        seen = np.zeros((self.size, self.size), bool)
        for i in range(self.n):
            w, h = self.wh[i][::-1] if self.rot[i] else self.wh[i]
            x, y = self.pos[i]
            if self.small[i]:
                (x, y), w, h = self.mpos[i], int(self.wh[i].max()), 1
            s = seen[y:y + h, x:x + w]
            if s.shape != (h, w) or s.any():
                raise SystemExit(f'nhkit bug: lightmap chart {i} overlaps another or leaves the atlas')
            s[:] = True

    def _try(self, w, size, winmax):
        """Skyline packing of the real charts, then rows of small ones on top."""
        small = w.min(1) == 1
        big = np.flatnonzero(~small)
        rot = w[:, 1] > w[:, 0]
        a = np.where(rot, w[:, 1], w[:, 0])
        b = np.where(rot, w[:, 0], w[:, 1])
        if len(big) and a[big].max() + 2 > size:
            return None
        sky = np.ones(size + 1, int)
        sky[size] = size * 4
        pos = np.zeros((self.n, 2), int)
        filled = 0
        for i in big[np.lexsort((-a[big], -b[big]))]:
            cw, ch = a[i] + PAD, b[i] + PAD
            cw = min(cw, size - 1)
            m = winmax(sky[1:size], cw, mode='constant', cval=size * 4)
            m = m[cw // 2:cw // 2 + size - cw]
            x = int(np.argmin(m))
            y = int(m[x])
            if y + ch > size:
                return None
            sky[x + 1:x + 1 + cw] = y + ch
            pos[i] = x + 1, y
            filled += (cw - PAD) * (ch - PAD)
        # rows: lengths sorted, each on its own line, packed left to right
        idx = np.flatnonzero(small)
        ln = np.maximum(a[idx], b[idx])
        y0 = int(sky[:size].max()) + 1
        x, y = 1, y0
        mpos = np.zeros((self.n, 2), int)
        for i, l in zip(idx[np.argsort(-ln, kind='stable')], np.sort(ln)[::-1]):
            if x + l > size - 1:
                x, y = 1, y + 3
            mpos[i] = x, y
            x += l + 2
        if y + 2 > size:
            return None
        return small, pos, rot, mpos, (filled + (ln + 2).sum() * 3) / size ** 2

    def _place(self, mesh, order, start):
        """Texel coordinates per vertex: `uv` for the game, `bake` slightly wider so that edge texels are sampled just inside."""
        N = self.size
        g = mesh.g
        self.uv = np.full((len(g.v), 2), -4.0)
        self.bake = np.full((len(g.v), 2), -4.0)
        c = self.chart[order]
        q = (g.uv[order] - self.lo[c]) / self.dim[c]  # 0..1 in the chart
        w = self.wh[c]
        r = self.rot[c]
        px = q * (w - 1)
        inset = np.minimum(0.004 / self.dim[c], 0.2)
        pb = (q - 0.5) * (w - 1) / (1 - 2 * inset) + (w - 1) / 2
        flip = lambda p: np.where(r[:, None], p[:, ::-1] * (1, 1), p)
        at = np.where(self.small[c][:, None], self.mpos[c], self.pos[c]) + 0.5
        self.uv[order] = (flip(px) + at) / N
        self.bake[order] = np.where(self.small[c][:, None], -4.0, (flip(pb) + at) / N)
        # small charts: one sample point per texel, on the triangle nearest to that texel's middle
        self.count, self.micro = int((~self.small).sum()), int(self.small.sum())
        tc = self.chart[g.t[:, 0]].copy()
        tc[mesh.hidden] = -1
        tl = np.argsort(tc, kind='stable')
        ts = np.searchsorted(tc[tl], np.arange(self.n + 1))
        P, Nn, tex = [], [], []
        gu = g.uv
        for i in np.flatnonzero(self.small):
            tr = g.t[tl[ts[i]:ts[i + 1]]]
            if not len(tr):
                continue
            nx, ny = self.wh[i]
            k = max(nx, ny)
            f = (np.arange(k) + 0.5) / k
            u = self.lo[i] + self.dim[i] * np.stack([f if nx > 1 else np.full(k, 0.5), f if ny > 1 else np.full(k, 0.5)], 1)
            A, B, C = gu[tr[:, 0]], gu[tr[:, 1]], gu[tr[:, 2]]
            for j in range(k):
                bc, t = _closest(u[j], A, B, C)
                v = tr[t]
                P.append(bc @ g.v[v]), Nn.append(bc @ g.n[v])
                tex.append(self.mpos[i] + (j, 0))
        self.points = (np.array(P).reshape(-1, 3), G.unit(np.array(Nn).reshape(-1, 3)), np.array(tex, int).reshape(-1, 2))


def _closest(p, A, B, C):
    """Barycentrics of the point nearest to p among 2D triangles, pulled a little inside."""
    v0, v1, v2 = B - A, C - A, p - A
    d = v0[:, 0] * v1[:, 1] - v0[:, 1] * v1[:, 0]
    d = np.where(np.abs(d) < 1e-12, 1e-12, d)
    b = (v2[:, 0] * v1[:, 1] - v2[:, 1] * v1[:, 0]) / d
    c = (v0[:, 0] * v2[:, 1] - v0[:, 1] * v2[:, 0]) / d
    w = np.stack([1 - b - c, b, c], 1)
    w = np.clip(w, 0.06, None)
    w /= w.sum(1, keepdims=True)
    q = A * w[:, :1] + B * w[:, 1:2] + C * w[:, 2:]
    e = ((q - p) ** 2).sum(1) - 1e-7 * np.abs(d)
    t = int(np.argmin(e))
    return w[t], t


# ---------------------------------------------------------------- probe volume
class Volume:
    """Regular grid of light probes over the playable bounds. Points buried in solids borrow from their neighbours."""
    DIRS = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)

    def __init__(self, level, mesh, step):
        lo, hi = level.bounds[0] + (0.35, 0.35, 0), level.bounds[1] - (0.35, 0.35, 0)  # the outer layer stands clear of the walls
        size = hi - lo
        nx, ny = (max(2, int(round(s / step)) + 1) for s in size[:2])
        # Heights matter most where people are: close layers near the floor of tall spaces would need a non-uniform grid, so keep z finer.
        nz = int(np.clip(round((size[2] - 0.4) / min(step, 1.4)) + 1, 3, 8))
        self.lo = lo + (0, 0, 0.35)
        top = hi[2] - 0.3 - self.lo[2]
        self.step = np.array([size[0] / (nx - 1), size[1] / (ny - 1), max(top, 0.5) / (nz - 1)])
        self.dims = (nx, ny, nz)
        i = np.stack(np.meshgrid(np.arange(nx), np.arange(ny), np.arange(nz), indexing='ij'), -1).reshape(-1, 3)
        p = self.lo + i * self.step
        # Nudge out of nearby surfaces, then judge: a probe is buried if it mostly sees the inside of things.
        cast = mesh.bvh.ray_cast
        a = np.arange(26) + 0.5
        ph, th = np.arccos(1 - 2 * a / 26), math.pi * (1 + 5 ** 0.5) * a
        rays = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1)
        ok = np.ones(len(p), bool)
        for k in range(len(p)):
            back, near = 0, np.zeros(3)
            for r in rays:
                h = cast(p[k], r)
                if h[0] is not None:
                    if h[1].dot(r) > 0:
                        back += 1
                    elif h[3] < 0.18:
                        near -= r * (0.18 - h[3])
            ok[k] = back < 6
            if ok[k] and near.any():
                p[k] += np.clip(near, -0.15, 0.15)
        self.p, self.ok = p, ok

    def points(self):
        n = len(self.p)
        return np.repeat(self.p, 6, 0), np.tile(self.DIRS, (n, 1))

    def fit(self, E):
        """E (probes, 6 faces, channels) -> c0 + c . n per channel."""
        c0 = E.mean(1)
        c = np.stack([(E[:, 0] - E[:, 1]) / 2, (E[:, 2] - E[:, 3]) / 2, (E[:, 4] - E[:, 5]) / 2], 1)
        return np.concatenate([c0[:, None], c], 1)  # (probes, 4, channels)

    def heal(self, X):
        """Fill buried probes from their valid neighbours, ring by ring."""
        nx, ny, nz = self.dims
        a = X.reshape(nx, ny, nz, -1).copy()
        ok = self.ok.reshape(nx, ny, nz).copy()
        if not ok.any():
            return X
        while not ok.all():
            acc, cnt = np.zeros_like(a), np.zeros(ok.shape)
            for ax in range(3):
                for s in (1, -1):
                    src = [slice(None)] * 3
                    dst = [slice(None)] * 3
                    src[ax], dst[ax] = (slice(1, None), slice(None, -1)) if s > 0 else (slice(None, -1), slice(1, None))
                    w = ok[tuple(src)] * (0.3 if ax == 2 else 1.0)
                    acc[tuple(dst)] += a[tuple(src)] * w[..., None]
                    cnt[tuple(dst)] += w
            new = ~ok & (cnt > 0)
            a[new] = acc[new] / cnt[new][:, None]
            ok |= new
        return a.reshape(X.shape)


# ---------------------------------------------------------------- baking
def _image(name, w, h):
    import bpy
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    return bpy.data.images.new(name, w, h, alpha=True, float_buffer=True, is_data=True)


def _pixels(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def _bake(ob, kind, spp):
    import bpy
    sc = bpy.context.scene
    cy = sc.cycles
    cy.samples, cy.use_adaptive_sampling, cy.use_denoising = spp, False, False
    for o in sc.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    kw = dict(target='IMAGE_TEXTURES', margin=0, use_clear=True)
    if kind == 'DIFFUSE':
        kw['pass_filter'] = {'DIRECT', 'INDIRECT'}
    if kind == 'NORMAL':
        kw['normal_space'] = 'OBJECT'
    bpy.ops.object.bake(type=kind, **kw)


class Stage:
    """A Blender scene ready for baking: the level, sample points, lights."""

    def __init__(self, level, mesh, layout, pts, size):
        import bpy
        self.sc = scene.boot()
        cy = self.sc.cycles
        cy.max_bounces = cy.diffuse_bounces = 5
        cy.glossy_bounces = cy.transmission_bounces = 0
        cy.sample_clamp_indirect, cy.sample_clamp_direct = 6.0, 0.0
        self.level, self.mesh = level, mesh
        g = mesh.g
        self.surf = _image('nh_surface', size, size)
        self.mat = mats.bake_material(self.surf)
        # Culled triangles still block light but own no texels. All three corners must leave the atlas: one left behind on a
        # shared vertex would drag the triangle across everybody else's texels.
        corners = layout.bake[g.t]
        corners[mesh.hidden] = -4.0
        self.ob = scene.mesh_object('nh_level', g.v, g.n, g.t, {'lm': corners}, {'alb': np.c_[mesh.albedo, np.ones(len(g.v))]}, [self.mat])
        P, N = pts
        m = len(P)
        self.m = m
        self.side = s = max(1, math.ceil(math.sqrt(m)))
        self.dots = _image('nh_points', s, s)
        t = G.unit(np.cross(N, np.where(np.abs(N[:, 2:3]) < 0.9, (0, 0, 1.0), (1.0, 0, 0))))
        b = np.cross(N, t)
        e = 0.003
        i = np.arange(m)
        x, y = i % s, i // s
        o = P + N * 0.002
        v = np.stack([o - t * e - b * e, o + t * e - b * e, o + t * e + b * e, o - t * e + b * e], 1).reshape(-1, 3)
        uv = np.stack([np.stack([x + dx, y + dy], 1) for dx, dy in ((0, 0), (1, 0), (1, 1), (0, 1))], 1).reshape(-1, 2) / s
        q = i[:, None] * 4
        self.dot_mat = mats.bake_material(self.dots)
        self.pt = scene.mesh_object('nh_dots', v, np.repeat(N, 4, 0), np.concatenate([q + (0, 1, 2), q + (0, 2, 3)]), {'lm': uv}, {'alb': np.full((m * 4, 4), 0.5)}, [self.dot_mat])
        for k in ('camera', 'diffuse', 'glossy', 'transmission', 'volume_scatter', 'shadow'):
            setattr(self.pt, f'visible_{k}', False)
        del bpy

    def lights(self, **kw):
        import bpy
        for o in [o for o in self.sc.objects if o.name.startswith(('nh_glow', 'nh_lamp'))]:
            bpy.data.objects.remove(o)
        scene.add_lights(self.level, **kw)

    def albedo(self, alb):
        a = self.ob.data.color_attributes['alb']
        a.data.foreach_set('color', np.c_[alb, np.ones(len(alb))].astype(np.float32).ravel())
        self.ob.data.update()

    def surface(self, spp, kind='DIFFUSE'):
        _bake(self.ob, kind, spp)
        return _pixels(self.surf).copy()

    def points(self, spp):
        _bake(self.pt, 'DIFFUSE', spp)
        return _pixels(self.dots)[..., :3].reshape(-1, 3)[:self.m].copy()


class Shelf:
    """Raw results of every pass, written after each batch of samples. A bake that is interrupted, or repeated with only the
    lights of one pass changed, picks up what is still valid. Lives in /tmp/nh/<id>/bake."""

    def __init__(self, level, size):
        self.dir = f'/tmp/nh/{level.id}/bake'
        self.size = size
        os.makedirs(self.dir, exist_ok=True)

    @staticmethod
    def key(*things):
        h = hashlib.sha1()
        for x in things:
            h.update(np.ascontiguousarray(x).tobytes() if isinstance(x, np.ndarray) else repr(x).encode())
        return h.hexdigest()[:16]

    def run(self, name, key, batches, spp, shoot, log):
        """Average `batches` calls of shoot(samples, seed), saving the running sum after each."""
        path = os.path.join(self.dir, f'{name}_{self.size}.npz')
        done, total = 0, None
        try:
            with np.load(path) as z:
                if str(z['key']) == key:
                    done, total = int(z['done']), z['total']
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            pass
        if done:
            log(f'{name}: {min(done, batches)} of {batches} batches taken from the last run')
        while done < batches:
            a = shoot(spp, done)
            total = a if total is None else total + a
            done += 1
            tmp = f'{path}.{os.getpid()}.tmp'
            with open(tmp, 'wb') as f:
                np.savez(f, key=key, done=done, total=total)
            os.replace(tmp, path)
            log(f'{name}: batch {done} of {batches}, {spp} samples')
        return total / done


def _lamps(level, group):
    """Everything about the lights of a pass that changes its result."""
    out = []
    for e in level.store.emitters:
        if (e.group >= 0) == group:
            out += [e.kind, e.group, e.light, e.area, e.cone, e.size, e.color.tolist(), None if e.pos is None else e.pos.tolist(), None if e.dir is None else np.asarray(e.dir).tolist()]
            out += [] if e.geo is None else [e.geo.v.sum(0).tolist(), (e.geo.v ** 2).sum(0).tolist(), len(e.geo.t)]
    return out


def _prove(st, mesh, layout):
    """Ask the baker where its texels are and compare with where each triangle's own mapping puts them. The error is measured in
    texels of that triangle, so coarse charts (small lm) are judged as strictly as fine ones. Any mix-up of charts shows at once."""
    pos = st.surface(1, 'POSITION')
    g, n = mesh.g, layout.size
    t = np.flatnonzero(~mesh.hidden & (layout.bake[g.t].min((1, 2)) > 0))
    uv = layout.bake[g.t[t]] * n
    e0, e1 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    det = e0[:, 0] * e1[:, 1] - e0[:, 1] * e1[:, 0]
    k = np.abs(det) > 12  # comfortably larger than a texel
    t, uv, e0, e1, det = t[k], uv[k], e0[k], e1[k], det[k]
    if not len(t):
        return 0.0
    i = np.floor(uv.mean(1)).astype(int)  # the texel under the middle of the triangle
    q = i + 0.5 - uv[:, 0]
    b1, b2 = (q[:, 0] * e1[:, 1] - q[:, 1] * e1[:, 0]) / det, (e0[:, 0] * q[:, 1] - e0[:, 1] * q[:, 0]) / det
    a, b, c = (g.v[g.t[t, j]] for j in range(3))
    want = a + (b - a) * b1[:, None] + (c - a) * b2[:, None]
    texel = np.sqrt(np.linalg.norm(np.cross(b - a, c - a), axis=1) / np.abs(det))
    got = pos[i[:, 1], i[:, 0]]
    off = np.where(got[:, 3] < 0.5, np.inf, np.linalg.norm(got[:, :3] - want, axis=1) / texel)
    bad = off > 0.75
    if bad.mean() > 0.003:
        worst = np.argsort(-off)[:5]
        where = '; '.join(f'{mesh.parts[mesh.tpart[t[j]]].chunk} at {tuple(np.round(want[j], 1).tolist())}' for j in worst)
        raise SystemExit(f'nhkit bug: {bad.sum()} of {len(t)} triangles got the light of another surface. Worst: {where}')
    return float(bad.mean())


def bake(level, mesh, layout, vol, ps, log):
    P, N, tex = layout.points
    vp, vn = vol.points()
    size, k = ps['size'], len(P)
    st = Stage(level, mesh, layout, (np.r_[P, vp], np.r_[N, vn]), size)
    cy, shelf = st.sc.cycles, Shelf(level, size)
    shape = shelf.key(mesh.g.v, mesh.g.n, mesh.g.t, mesh.hidden, layout.bake, P, N, vp)
    nrm = st.surface(1, 'NORMAL')
    cover = nrm[..., 3] > 0.5
    log(f'layout proved: {_prove(st, mesh, layout) * 100:.2f}% of triangles off, {cover.mean() * 100:.0f}% of texels in use')

    # Which texels lie inside other solids? Those borrow from their neighbours, which is what stops leaks along wall feet.
    def inside_(spp, seed):
        m0, m1, b0 = st.mat, st.dot_mat, cy.max_bounces
        st.ob.data.materials[0], st.pt.data.materials[0] = mats.backface_material(st.surf), mats.backface_material(st.dots)
        st.lights(groups=-1, key=None, sky=False)
        for o in [o for o in st.sc.objects if o.name.startswith(('nh_glow', 'nh_lamp'))]:
            o.hide_render = True
        cy.max_bounces = 1
        a, d = st.surface(spp)[..., :2], st.points(48)[:, :2]
        cy.max_bounces = b0
        st.ob.data.materials[0], st.pt.data.materials[0] = m0, m1
        return np.concatenate([a.reshape(-1, 2), d])

    r = shelf.run('buried', shelf.key(shape), 1, 32, inside_, log)
    (inside, crack), pin = np.moveaxis(r[:size * size].reshape(size, size, 2), -1, 0), r[size * size:, 0]
    valid = cover & (inside < 0.6) & (crack < 0.74)
    log(f'{(cover & ~valid).sum() / max(cover.sum(), 1) * 100:.1f}% of those are buried')
    # A texel that is only partly covered gets no light from its buried samples: scale the rest up.
    lift = (1 / np.clip(1 - np.where(inside < 0.02, 0, inside), 0.4, 1))[..., None].astype(np.float32)

    def shots(name, tag, spp, pts, **lights):
        """One light pass: surfaces in batches, then the sample points."""
        ready = []

        def once():
            if not ready:
                st.lights(**lights)
                ready.append(1)

        def surf(n, seed):
            once()
            cy.seed = seed * 7 + 1
            return st.surface(n)[..., :3]

        def dots(n, seed):
            once()
            cy.seed = seed * 7 + 3
            return st.points(n)

        n = max(1, round(spp / 32))
        a = shelf.run(name, tag, n, max(8, round(spp / n)), surf, log)
        n = max(1, round(pts / 160))
        return a * lift, shelf.run(f'{name}_points', tag, n, max(8, round(pts / n)), dots, log)

    sky = [None if x is None else np.asarray(x).tolist() for x in level.sky_light]
    keyed = None if level.key is None else {a: np.asarray(b).tolist() if isinstance(b, np.ndarray) else b for a, b in level.key.items() if a not in ('volumetric', 'range')}
    base, bp = shots('base', shelf.key(shape, mesh.albedo, _lamps(level, False), sky, keyed, ps['spp'], ps['pts']), ps['spp'], ps['pts'], groups=-1, key='bounce')
    grp, gp = np.zeros_like(base), np.zeros_like(bp)
    if any(e.group >= 0 for e in level.store.emitters):
        w = np.zeros((3, 3))
        for i in range(3):
            c = level.groups[i]['color'] if i in level.groups else np.ones(3)
            w[i] = c / max(c.sum(), 1e-6)
        alb = np.clip(mesh.albedo @ w.T, 0, 0.85)
        st.albedo(alb)
        grp, gp = shots('groups', shelf.key(shape, alb, _lamps(level, True), w, ps['spp'], ps['pts']), ps['spp'] * 0.75, ps['pts'], groups='rgb', key=None, sky=False)
    del st
    scene.boot()  # the scene is no longer needed: give its memory back before the big arrays come
    out = dict(valid=valid, cover=cover)
    good = valid.copy()
    good[tex[:, 1], tex[:, 0]] = pin[:k] < 0.6
    n3 = nrm[..., :3] * 2 - 1
    out['base'], out['groups'] = (tidy(img, dots, tex, good, valid, layout, n3, split) for img, dots, split in ((base, bp[:k], False), (grp, gp[:k], True)))
    log('denoised')
    n = len(vol.p)
    eb, eg = bp[k:].reshape(n, 6, 3), gp[k:].reshape(n, 6, 3)
    vol.ok &= pin[k:].reshape(n, 6).mean(1) < 0.4
    out['probes'], out['probe_groups'] = vol.heal(vol.fit(eb).reshape(n, -1)).reshape(n, 4, 3), vol.heal(eg.mean(1))
    return out


def tidy(img, dots, tex, good, valid, layout, nrm, split):
    """Raw light -> clean light. Buried texels and gutters borrow from their chart; broad charts go through the denoiser; narrow
    ones, where it would take noise for texture, are smoothed within themselves."""
    a = fill(img, valid, layout)
    a[tex[:, 1], tex[:, 0]] = dots
    N = layout.size
    ids = np.zeros((N, N), np.int32)
    narrow = np.zeros(layout.n + 1, bool)
    for i in range(layout.n):
        w, h = layout.wh[i][::-1] if layout.rot[i] else layout.wh[i]
        x, y = layout.pos[i]
        if layout.small[i]:
            (x, y), w, h = layout.mpos[i], int(layout.wh[i].max()), 1
        ids[y:y + h, x:x + w] = i + 1
        narrow[i + 1] = min(w, h) < 24
    even = even_out(a, ids, good, narrow, split)
    d = np.maximum(denoise(even, nrm), 0)
    pick = narrow[ids]
    d[pick] = even[pick]
    d = fill(d, valid, layout)
    v = even[tex[:, 1], tex[:, 0]]
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (-1, 0), (1, 0), (0, -1), (0, 1), (0, 0)):  # a rim round small charts; own texel last
        d[tex[:, 1] + dy, tex[:, 0] + dx] = v
    return d


def even_out(a, ids, good, narrow, split):
    """Edge-preserving smoothing (a-trous, 3 x 3 at growing steps) that never looks beyond a chart and measures each chart's own noise.
    split = the channels are separate lights and must not steer each other."""
    h, w, _ = a.shape
    A, I = a.reshape(-1, 3).astype(np.float32).copy(), ids.ravel()
    at = np.flatnonzero(narrow[I] & (I > 0))
    if not len(at):
        return a
    y, x = np.divmod(at, w)
    me, own = I[at], np.where(good.ravel(), 1.0, 0.02).astype(np.float32)
    log2 = lambda v: np.log2((v if split else v.mean(-1, keepdims=True)) + 0.004)

    def near(dy, dx):
        ok = (x + dx >= 0) & (x + dx < w) & (y + dy >= 0) & (y + dy < h)
        j = np.where(ok, at + dy * w + dx, at)
        return j, (I[j] == me) & (j != at)

    # stray bright samples: nothing may outshine the typical neighbour by much
    ring = np.stack([np.where(same[:, None], A[j], np.nan) for j, same in (near(*q) for q in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)))])
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)  # a lone texel has no neighbours
        mid = np.nanmedian(ring, axis=0)
    A[at] = np.where(np.isnan(mid), A[at], np.minimum(A[at], mid * 1.8 + 0.01))
    # noise of each chart: typical difference between neighbours, in stops
    f = np.zeros((len(A), 3 if split else 1), np.float32)
    f[at] = log2(A[at])
    num, cnt = np.zeros((len(narrow), f.shape[1])), np.zeros(len(narrow))
    for dy, dx in ((0, 1), (1, 0)):
        j, same = near(dy, dx)
        df = np.minimum(np.abs(f[j[same]] - f[at[same]]), 1.5)
        for c in range(f.shape[1]):
            num[:, c] += np.bincount(me[same], df[:, c], len(narrow))
        cnt += np.bincount(me[same], minlength=len(narrow))
    sigma = np.clip(0.886 * num / np.maximum(cnt, 1)[:, None], 0.03, 0.9)[me].astype(np.float32)
    for step, keen in ((1, 1.6), (2, 1.1), (4, 0.8), (8, 0.6), (1, 0.6)):
        # compare smoothed values, or the noise itself would decide who is alike
        g = np.zeros_like(A)
        g[at] = A[at]
        acc, wt = A[at] * 1.0, np.ones(len(at), np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            j, same = near(dy, dx)
            acc += A[j] * same[:, None]
            wt += same
        g[at] = acc / wt[:, None]
        f[at] = log2(g[at])
        k0 = own[at][:, None]
        acc, wt = A[at] * k0, np.broadcast_to(k0, (len(at), f.shape[1])).copy()
        for dy, dx, k in ((0, 1, .6), (0, -1, .6), (1, 0, .6), (-1, 0, .6), (1, 1, .36), (1, -1, .36), (-1, 1, .36), (-1, -1, .36)):
            j, same = near(dy * step, dx * step)
            q = k * own[j][:, None] * same[:, None] * np.exp(-0.5 * ((f[j] - f[at]) / (sigma * keen)) ** 2)
            acc += A[j] * q
            wt += q
        A[at] = acc / wt
    return A.reshape(a.shape)


def fill(img, valid, layout):
    """Every texel without its own light takes the nearest valid one of the same chart; gutters take the nearest chart."""
    from scipy.ndimage import distance_transform_edt
    out = np.where(valid[..., None], img, 0).astype(np.float32)
    done = valid.copy()
    for i in np.flatnonzero(~layout.small):
        x, y = layout.pos[i]
        w, h = layout.wh[i][::-1] if layout.rot[i] else layout.wh[i]
        s = np.s_[y:y + h, x:x + w]
        v = valid[s]
        if v.all():
            continue
        if v.any():
            j = distance_transform_edt(~v, return_distances=False, return_indices=True)
            out[s] = out[s][j[0], j[1]]
            done[s] = True
    if not done.all() and done.any():
        j = distance_transform_edt(~done, return_distances=False, return_indices=True)
        out = out[j[0], j[1]]
    return out


def denoise(img, nrm=None):
    from . import oidn
    return oidn.denoise(img, nrm)


def placeholder(level, mesh, layout, vol):
    """No bake: soft sky light, so that the level can be walked through seconds after an edit."""
    N = layout.size
    n = len(vol.p)
    sh = np.zeros((n, 4, 3))
    sh[:, 0] = 0.22
    sh[:, 3] = 0.12
    return dict(base=np.full((N, N, 3), 0.25, np.float32), groups=np.full((N, N, 3), 0.02, np.float32), probes=sh, probe_groups=np.full((n, 3), 0.02), valid=np.ones((N, N), bool))


# ---------------------------------------------------------------- encoding
def encode(maps, layout, out, log):
    """sqrt(E / range) in 8 bits, whichever file is smaller at no visible error. Row 0 is the top of the picture."""
    info = {}
    for key, name in (('base', 'lightmap'), ('groups', 'groups')):
        E = maps[key][::-1]
        v = maps['valid'][::-1]
        top = E.max(-1)[v] if v.any() else E.max(-1)
        rng = float(np.clip(np.percentile(top, 99.7), 0.02, 4.0)) if top.size else 1.0  # above 4 everything is white on screen
        c = np.sqrt(np.clip(E / rng, 0, 1))
        img = np.round(c * 255).astype(np.uint8)
        f, size, how = _save(img, v, os.path.join(out, name))
        info[key] = dict(file=f, range=rng, bytes=size)
        log(f'{f}: {size / 1024:.0f} kB {how}, range {rng:.2f}')
    return info


def _save(img, used, stem):
    from PIL import Image
    import io
    for e in ('avif', 'webp', 'png'):
        if os.path.exists(f'{stem}.{e}'):
            os.remove(f'{stem}.{e}')
    im = Image.fromarray(img)
    best = None
    for q in (78, 88, 95):
        b = io.BytesIO()
        im.save(b, 'AVIF', quality=q, subsampling='4:4:4', speed=7, range='full')
        d = np.abs(np.asarray(Image.open(io.BytesIO(b.getvalue())).convert('RGB'), int) - img)[used]
        if not d.size or (d.mean() < 0.8 and np.percentile(d, 99.5) <= 4):
            best = ('avif', b.getvalue(), f'AVIF q{q}, mean error {d.mean() if d.size else 0:.2f}/255')
            break
    if best is None or img.shape[0] <= 512:
        b = io.BytesIO()
        im.save(b, 'WEBP', lossless=True, quality=40, method=3)
        if best is None or len(b.getvalue()) < len(best[1]):
            best = ('webp', b.getvalue(), 'lossless WebP')
    with open(f'{stem}.{best[0]}', 'wb') as f:
        f.write(best[1])
    return f'{os.path.basename(stem)}.{best[0]}', len(best[1]), best[2]


def dump(level, path):
    """Developer aid: the atlas as a picture."""
    from PIL import Image
    m = level._built['maps']
    a = np.concatenate([np.sqrt(np.clip(m[k] / max(np.percentile(m[k], 99.5), 1e-3), 0, 1)) for k in ('base', 'groups')], 1)[::-1]
    Image.fromarray((a * 255).astype(np.uint8)).save(path)
    return path


def read_info(out):
    with open(os.path.join(out, 'level.json')) as f:
        return json.load(f)
