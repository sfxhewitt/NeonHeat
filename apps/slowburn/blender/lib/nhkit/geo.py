"""Mesh building blocks in plain numpy: fast, bevelled, and unwrapped as they are made.

Every builder returns a `Geo`: vertices with shading normals, triangles and *metric* UVs (1 unit = 1 metre on the surface).
Vertices are only shared inside one smooth, undistorted patch, so each connected component is also a ready lightmap chart.
Bevels are one segment wide and shaded with face-weighted normals: flat faces stay flat, edges catch a rounded highlight.
"""
import math
import numpy as np
from mathutils import geometry as _mgeo

UP = np.array([0.0, 0.0, 1.0])


def vec(p):
    a = np.asarray(p, float).ravel()
    return np.array([a[0], a[1], 0.0]) if a.size == 2 else a[:3].copy()


def unit(a, axis=-1):
    a = np.asarray(a, float)
    return a / np.maximum(np.linalg.norm(a, axis=axis, keepdims=True), 1e-12)


def rot_matrix(rot):
    """Degrees: a number turns about Z; (x, y, z) are applied in that order."""
    if rot is None:
        return np.eye(3)
    if np.ndim(rot) == 2:
        return np.asarray(rot, float)[:3, :3]
    rx, ry, rz = (0.0, 0.0, rot) if np.ndim(rot) == 0 else rot
    m = np.eye(3)
    for ang, (i, j) in ((rx, (1, 2)), (ry, (2, 0)), (rz, (0, 1))):
        if ang:
            c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            r = np.eye(3)
            r[i, i] = r[j, j] = c
            r[i, j], r[j, i] = -s, s
            m = r @ m
    return m


def matrix(loc=(0, 0, 0), rot=None, scale=1.0):
    m = np.eye(4)
    m[:3, :3] = rot_matrix(rot) @ np.diag(np.broadcast_to(np.asarray(scale, float), 3))
    m[:3, 3] = vec(loc)
    return m


def frame(normal, up=UP):
    """Rotation whose local +Z is `normal` and local +Y leans towards `up`: for things stuck on walls."""
    n = unit(vec(normal))
    x = np.cross(up, n)
    if np.linalg.norm(x) < 1e-4:
        x = np.array([1.0, 0, 0])
    x = unit(x)
    return np.stack([x, np.cross(n, x), n], 1)


def planar_uv(v, pn):
    """Undistorted planar coordinates for points on faces with normals pn: u runs level, v runs up the slope."""
    u = np.cross(np.broadcast_to(UP, pn.shape), pn)
    ln = np.linalg.norm(u, axis=1, keepdims=True)
    flat = ln[:, 0] < 0.03
    u = u / np.maximum(ln, 1e-9)
    u[flat] = (1, 0, 0)
    w = np.cross(pn, u)
    return np.stack([(v * u).sum(1), (v * w).sum(1)], 1)


class Geo:
    """v positions, n shading normals, uv metres, pn projection normal (nan = uv is authoritative), c rgb multiplier + wetness."""
    __slots__ = ('v', 'n', 'uv', 'pn', 't', 'c')

    def __init__(self, v, n, uv, t, pn=None, c=None):
        self.v = np.asarray(v, float).reshape(-1, 3)
        self.n = np.asarray(n, float).reshape(-1, 3)
        self.t = np.asarray(t, np.int64).reshape(-1, 3)
        self.pn = np.full_like(self.v, np.nan) if pn is None else np.asarray(pn, float).reshape(-1, 3)
        self.uv = planar_uv(self.v, self.pn) if uv is None else np.asarray(uv, float).reshape(-1, 2)
        self.c = np.ones((len(self.v), 4)) if c is None else np.asarray(c, float).reshape(-1, 4)

    def copy(self):
        return Geo(self.v.copy(), self.n.copy(), self.uv.copy(), self.t.copy(), self.pn.copy(), self.c.copy())

    @staticmethod
    def join(items):
        items = [g for g in items if len(g.t)]
        if not items:
            return Geo(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)))
        o = np.cumsum([0] + [len(g.v) for g in items])
        cat = lambda k: np.concatenate([getattr(g, k) for g in items])
        return Geo(cat('v'), cat('n'), cat('uv'), np.concatenate([g.t + o[i] for i, g in enumerate(items)]), cat('pn'), cat('c'))

    def moved(self, loc=(0, 0, 0), rot=None, scale=1.0):
        return self.transformed(matrix(loc, rot, scale))

    def transformed(self, m):
        r = m[:3, :3]
        g = self.copy()
        g.v = self.v @ r.T + m[:3, 3]
        it = np.linalg.inv(r)
        g.n = unit(self.n @ it)
        ok = ~np.isnan(self.pn[:, 0])
        g.pn[ok] = unit(self.pn[ok] @ it)
        s = abs(np.linalg.det(r)) ** (1 / 3)
        if abs(s - 1) > 1e-6:
            g.uv = g.uv * s
        if np.linalg.det(r) < 0:
            g.t = g.t[:, ::-1]
        return g

    def world_uv(self):
        """Flat faces take their UVs from where they are, so textures line up across neighbouring pieces."""
        ok = ~np.isnan(self.pn[:, 0])
        if ok.any():
            self.uv[ok] = planar_uv(self.v[ok], self.pn[ok])
        return self

    def compact(self):
        """Drop zero-area triangles and unused vertices."""
        a, b, c = (self.v[self.t[:, i]] for i in range(3))
        keep = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-10
        t = self.t[keep]
        used, inv = np.unique(t, return_inverse=True)
        self.v, self.n, self.uv, self.pn, self.c = (x[used] for x in (self.v, self.n, self.uv, self.pn, self.c))
        self.t = inv.reshape(-1, 3)
        return self

    def keep_tris(self, mask):
        self.t = self.t[mask]
        return self.compact()

    def face_normals(self):
        a, b, c = (self.v[self.t[:, i]] for i in range(3))
        return np.cross(b - a, c - a)

    @property
    def lo(self):
        return self.v.min(0)

    @property
    def hi(self):
        return self.v.max(0)

    def slice(self, normal, offset):
        """Add an edge loop where the plane crosses, so colours can change along it."""
        d = self.v @ np.asarray(normal, float) - offset
        s = np.where(np.abs(d) < 1e-6, 0, np.sign(d))
        ts = s[self.t]
        cross = (ts.max(1) > 0) & (ts.min(1) < 0)
        if not cross.any():
            return self
        keep, cut = self.t[~cross], self.t[cross]
        e = np.sort(np.stack([cut[:, [0, 1]], cut[:, [1, 2]], cut[:, [2, 0]]], 1), axis=2)
        es = s[e]
        act = es[..., 0] * es[..., 1] < 0
        uniq, inv = np.unique(e[act], axis=0, return_inverse=True)
        f = (d[uniq[:, 0]] / (d[uniq[:, 0]] - d[uniq[:, 1]]))[:, None]
        base = len(self.v)
        mid = np.full(act.shape, -1)
        mid[act] = base + inv.ravel()
        out = [keep]
        two = act.sum(1) == 2
        # Rotate each triangle so that the lone vertex (on its own side) comes first.
        for k in range(3):
            m = two & act[:, k] & act[:, (k + 2) % 3]
            if m.any():
                a, b, c = cut[m, k], cut[m, (k + 1) % 3], cut[m, (k + 2) % 3]
                p, q = mid[m, k], mid[m, (k + 2) % 3]
                out += [np.stack([a, p, q], 1), np.stack([p, b, c], 1), np.stack([p, c, q], 1)]
            m = ~two & act[:, k]
            if m.any():
                a, b, c = cut[m, k], cut[m, (k + 1) % 3], cut[m, (k + 2) % 3]
                p = mid[m, k]
                out += [np.stack([a, p, c], 1), np.stack([p, b, c], 1)]
        lerp = lambda x: np.concatenate([x, x[uniq[:, 0]] * (1 - f) + x[uniq[:, 1]] * f])
        self.v, self.uv, self.c, self.pn = lerp(self.v), lerp(self.uv), lerp(self.c), lerp(self.pn)
        self.n = unit(lerp(self.n))
        self.t = np.concatenate(out)
        return self

    def divide(self, step, axes='xyz'):
        """Cut along a grid no coarser than `step` metres: for smoothly varying tint and wetness on big faces."""
        lo, hi = self.lo, self.hi
        for i, a in enumerate('xyz'):
            if a in axes:
                n = int(math.ceil((hi[i] - lo[i]) / step - 1e-6))
                for k in range(1, n):
                    self.slice(np.eye(3)[i], lo[i] + (hi[i] - lo[i]) * k / n)
        return self

    def charts(self):
        """Chart number per vertex: connected components."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        n = len(self.v)
        i = self.t[:, [0, 1]].ravel()
        j = self.t[:, [1, 2]].ravel()
        return connected_components(coo_matrix((np.ones(len(i), bool), (i, j)), shape=(n, n)), directed=False)[1]


# ---------------------------------------------------------------- boxes
def _box_template():
    faces = [(0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)]
    verts, index, tris = [], {}, []

    def vert(at, sign, proj):
        key = (at, tuple(sign), proj)
        if key not in index:
            index[key] = len(verts)
            verts.append(key)
        return index[key]

    def quad(ids):
        tris.extend([[ids[0], ids[1], ids[2]], [ids[0], ids[2], ids[3]]])

    def corner(f, su, sv):
        a, sg = faces[f]
        s = [0, 0, 0]
        s[a], s[(a + 1) % 3], s[(a + 2) % 3] = sg, su, sv
        return s

    for f in range(6):
        quad([vert(f, corner(f, *c), f) for c in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    owner = {}
    for f in range(6):
        for g in range(f + 1, 6):
            if faces[f][0] == faces[g][0]:
                continue
            a, b = (g, f) if g >= 4 else (f, g)
            owner[(f, g)] = a
            ax = 3 - faces[f][0] - faces[g][0]
            ends = []
            for e in (-1, 1):
                s = [0, 0, 0]
                s[faces[f][0]], s[faces[g][0]], s[ax] = faces[f][1], faces[g][1], e
                ends.append(s)
            quad([vert(a, ends[0], a), vert(a, ends[1], a), vert(b, ends[1], a), vert(b, ends[0], a)])
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                top = 4 if sz > 0 else 5
                s = (sx, sy, sz)
                tris.append([vert(top, s, top), vert(0 if sx > 0 else 1, s, top), vert(2 if sy > 0 else 3, s, top)])
    at = np.array([k[0] for k in verts])
    sign = np.array([k[1] for k in verts], float)
    proj = np.array([k[2] for k in verts])
    normals = np.zeros((6, 3))
    for i, (a, s) in enumerate(faces):
        normals[i, a] = s
    p = sign * 0.9
    p[np.arange(len(p)), at // 2] = sign[np.arange(len(p)), at // 2]
    t = np.array(tris)
    fn = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    flip = (fn * p[t].mean(1)).sum(1) < 0
    t[flip] = t[flip][:, ::-1]
    return at, sign, normals[at], normals[proj], t


_BOX = _box_template()


def box(size, bevel=0.012):
    """Centred at the origin."""
    h = np.broadcast_to(np.asarray(size, float), 3) / 2
    at, sign, n, pn, t = _BOX
    b = min(bevel, h.min() * 0.6)
    if b <= 1e-5:
        v = sign[:24] * h
        return Geo(v, n[:24], None, t[:12], pn[:24])
    v = sign * (h - b)
    i = np.arange(len(v))
    v[i, at // 2] = sign[i, at // 2] * h[at // 2]
    return Geo(v, n, None, t, pn)


# ---------------------------------------------------------------- 2D profiles
def profile(pts, closed=False, bevel=0.0, smooth=35.0, wrap=True):
    """Polyline -> points, normals (right of travel: outwards for anticlockwise loops), inset direction, length, segments.
    Convex corners sharper than `smooth` degrees get a bevel; the rest are smoothed or left crisp. wrap=False starts a new
    patch after every bevel, so that long outlines do not unwrap into one endless strip."""
    p = np.asarray(pts, float)[:, :2]
    keep = np.linalg.norm(p - np.roll(p, 1, 0), axis=1) > 1e-6
    keep[0] = keep[0] or not closed
    p = p[keep]
    k = len(p)
    d = unit((np.roll(p, -1, 0) - p))
    ln = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1)
    nr = np.stack([d[:, 1], -d[:, 0]], 1)
    P, N, I, brk = [], [], [], []

    def put(q, n, i, start):
        P.append(q), N.append(n), I.append(i), brk.append(start)

    for i in range(k):
        if not closed and i in (0, k - 1):
            n = nr[0] if i == 0 else nr[k - 2]
            put(p[i], n, n, i == 0)
            continue
        a, b = (i - 1) % k, i
        cosang = float(np.clip(d[a] @ d[b], -1, 1))
        turn = d[a][0] * d[b][1] - d[a][1] * d[b][0]
        m = (nr[a] + nr[b]) / max(1 + cosang, 0.2)
        if math.degrees(math.acos(cosang)) <= smooth:
            put(p[i], unit(nr[a] + nr[b]), m, False)
        elif bevel > 0 and turn > 0:
            c = min(bevel, 0.4 * ln[a], 0.4 * ln[b])
            put(p[i] - d[a] * c, nr[a], nr[a], False)
            put(p[i] + d[b] * c, nr[b], nr[b], False)
            if not wrap:
                put(p[i] + d[b] * c, nr[b], nr[b], True)
        else:
            put(p[i], nr[a], m, False)
            put(p[i], nr[b], m, True)
    P, N, I = np.array(P), np.array(N), np.array(I)
    brk = np.array(brk)
    if closed:  # repeat the first point at the end; rotate so that a crisp corner (if any) is the seam
        s = int(np.argmax(brk)) if brk.any() else 0
        order = np.r_[np.arange(s, len(P)), np.arange(0, s + 1)]
        if brk.any():
            order = order[:-1]
        P, N, I, brk = P[order], N[order], I[order], brk[order].copy()
        brk[0] = True
    else:
        brk[0] = True
    step = np.r_[0, np.linalg.norm(np.diff(P, axis=0), axis=1)]
    segs = np.array([(i - 1, i) for i in range(1, len(P)) if not brk[i]], int).reshape(-1, 2)
    return P, N, I, np.cumsum(step), segs


def _strip(rows, cols_segs, cols):
    """Quads between consecutive rows (index = row * cols + col) for the given column segments; outward for our profiles."""
    out = []
    a, b = cols_segs[:, 0], cols_segs[:, 1]
    for r0, r1 in rows:
        i00, i01, i10, i11 = r0 * cols + a, r0 * cols + b, r1 * cols + a, r1 * cols + b
        out += [np.stack([i00, i01, i11], 1), np.stack([i00, i11, i10], 1)]
    return np.concatenate(out)


def _tess(loops):
    polys = [[(float(x), float(y), 0.0) for x, y in lp] for lp in loops]
    t = np.array(_mgeo.tessellate_polygon(polys), int).reshape(-1, 3)
    p = np.concatenate([np.asarray(lp, float) for lp in loops])
    a, b, c = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
    ar = (b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]
    t[ar < 0] = t[ar < 0][:, ::-1]
    return p, t[np.abs(ar) > 1e-10]


def _area(p):
    p = np.asarray(p, float)
    q = np.roll(p, -1, 0)
    return 0.5 * float((p[:, 0] * q[:, 1] - p[:, 1] * q[:, 0]).sum())


def prism(outline, depth, holes=(), bevel=0.012, smooth=35.0, caps='both', rows=()):
    """Extrude a polygon (with holes) from z = 0 to depth. Cap edges and convex corners are bevelled."""
    b = min(bevel, depth * 0.4)
    out, cap_loops = [], []
    for k, loop in enumerate([outline, *holes]):
        lp = np.asarray(loop, float)[:, :2]
        if (_area(lp) > 0) == (k > 0):
            lp = lp[::-1]
        around = np.linalg.norm(lp - np.roll(lp, 1, 0), axis=1).sum()
        P, N, I, L, segs = profile(lp, True, bevel, smooth, wrap=around < 3.0)
        q = P - I * b
        m = len(P)
        z = [(q, 0.0, (0, 0, -1.0)), (P, b, None)] if b > 0 else [(P, 0.0, None)]
        z += [(P, r, None) for r in rows if b < r < depth - b]
        z += [(P, depth - b, None), (q, depth, (0, 0, 1.0))] if b > 0 else [(P, depth, None)]
        v = np.concatenate([np.c_[a, np.full(m, h)] for a, h, _ in z])
        n = np.concatenate([np.c_[N, np.zeros(m)] if nn is None else np.tile(nn, (m, 1)) for _, _, nn in z])
        uv = np.concatenate([np.c_[L, np.full(m, h)] for _, h, _ in z])
        out.append(Geo(v, n, uv, _strip([(i, i + 1) for i in range(len(z) - 1)], segs, m)))
        keep = np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-6
        cap_loops.append(q[keep])
    p, t = _tess(cap_loops)
    for zc, s in ((depth, 1.0), (0.0, -1.0)):
        if caps == 'both' or (caps == 'top') == (s > 0):
            nn = np.tile((0, 0, s), (len(p), 1))
            out.append(Geo(np.c_[p, np.full(len(p), zc)], nn, None, t if s > 0 else t[:, ::-1], nn))
    return Geo.join(out).compact()


def lathe(pts, seg=20, bevel=0.0, smooth=35.0, arc=360.0):
    """Turn a profile of (radius, z), drawn bottom to top on the outside, about Z."""
    P, N, _, L, segs = profile(pts, False, bevel, smooth)
    flat = np.array([abs(N[a][1]) > 0.94 and abs(N[b][1]) > 0.94 and abs(P[a][1] - P[b][1]) < 0.12 * abs(P[a][0] - P[b][0]) + 1e-9 for a, b in segs], bool)
    ang = np.radians(np.linspace(0, arc, seg + 1))
    cs, sn = np.cos(ang), np.sin(ang)
    k, out = len(P), []
    ref = max(float(np.mean(P[:, 0])), 1e-3) if len(P) else 1.0

    def shell(ss, planar):
        v = np.stack([np.outer(cs, P[:, 0]), np.outer(sn, P[:, 0]), np.tile(P[:, 1], (seg + 1, 1))], -1).reshape(-1, 3)
        n = np.stack([np.outer(cs, N[:, 0]), np.outer(sn, N[:, 0]), np.tile(N[:, 1], (seg + 1, 1))], -1).reshape(-1, 3)
        t = _strip([(i, i + 1) for i in range(seg)], ss, k)[:, ::-1]
        if planar:
            pn = np.tile((0, 0, 1.0), (len(v), 1)) * np.sign(n[:, 2:3] + 1e-9)
            g = Geo(v, n, None, t, pn)
        else:
            g = Geo(v, n, np.stack([np.repeat(ang * ref, k), np.tile(L, seg + 1)], 1), t)
        return g.compact()

    if (~flat).any():
        out.append(shell(segs[~flat], False))
    for s in segs[flat]:
        out.append(shell(s[None], True))
    return Geo.join(out)


def cylinder(r, h, seg=16, bevel=0.01, r2=None):
    """Standing on z = 0."""
    r2 = r if r2 is None else r2
    b = min(bevel, r * 0.4, h * 0.4)
    return lathe([(0, 0), (r, 0), (r2, h), (0, h)], seg, b)


def sphere(r, seg=14, squash=1.0):
    a = np.radians(np.linspace(-90, 90, max(5, seg // 2 + 1)))
    return lathe(np.stack([np.cos(a) * r, np.sin(a) * r * squash], 1), seg, 0, 180)


# ---------------------------------------------------------------- paths
def fillet(points, r, n=5, closed=False):
    """Round the corners of a 3D polyline with arcs."""
    p = np.array([vec(q) for q in points])
    out = []
    k = len(p)
    for i in range(k):
        if not closed and i in (0, k - 1):
            out.append(p[i])
            continue
        a, b, c = p[i - 1], p[i], p[(i + 1) % k]
        d0, d1 = unit(a - b), unit(c - b)
        ang = math.acos(float(np.clip(d0 @ d1, -1, 1)))
        if ang > math.pi - 0.05 or ang < 0.02:
            out.append(b)
            continue
        cut = min(r / math.tan(ang / 2), 0.48 * np.linalg.norm(a - b), 0.48 * np.linalg.norm(c - b))
        rr = cut * math.tan(ang / 2)
        o = b + unit(d0 + d1) * (rr / math.sin(ang / 2))
        s, e = b + d0 * cut - o, b + d1 * cut - o
        w = math.acos(float(np.clip(unit(s) @ unit(e), -1, 1)))
        for j in range(n + 1):
            f = j / n
            out.append(o + (s * math.sin((1 - f) * w) + e * math.sin(f * w)) / max(math.sin(w), 1e-6))
    return np.array(out)


def spline(points, n=8, closed=False):
    """Smooth curve through the points (centripetal Catmull-Rom)."""
    p = np.array([vec(q) for q in points])
    if len(p) < 3:
        return p
    q = np.concatenate([p[-1:], p, p[:2]]) if closed else np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for i in range(len(q) - 3):
        a, b, c, d = q[i:i + 4]
        t0 = 0.0
        t1 = t0 + np.linalg.norm(b - a) ** 0.5 + 1e-9
        t2 = t1 + np.linalg.norm(c - b) ** 0.5 + 1e-9
        t3 = t2 + np.linalg.norm(d - c) ** 0.5 + 1e-9
        for t in np.linspace(t1, t2, n, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * a + (t - t0) / (t1 - t0) * b
            a2 = (t2 - t) / (t2 - t1) * b + (t - t1) / (t2 - t1) * c
            a3 = (t3 - t) / (t3 - t2) * c + (t - t2) / (t3 - t2) * d
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    if not closed:
        out.append(p[-1])
    return np.array(out)


def hang(a, b, sag=0.3, n=10):
    """A cable hanging between two points."""
    a, b = vec(a), vec(b)
    f = np.linspace(0, 1, n + 1)[:, None]
    p = a + (b - a) * f
    p[:, 2] -= (4 * f * (1 - f))[:, 0] * sag
    return p


def circle(r, n=8, phase=0.0):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False) + math.radians(phase)
    return np.stack([np.cos(a) * r, np.sin(a) * r], 1)


def rect(w, h, cx=0.0, cy=0.0):
    return np.array([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]) + (cx, cy)


def arch_shape(w, h, rise=None, n=10):
    """Door-like outline standing on y = 0 with a round (or flatter) top; h is the full height."""
    rise = w / 2 if rise is None else rise
    r = (w * w / 4 + rise * rise) / (2 * rise)
    a0 = math.asin(min(1.0, w / 2 / r))
    a = np.linspace(a0, -a0, n + 1)
    top = np.stack([np.sin(a) * r, h - r + np.cos(a) * r], 1)
    return np.concatenate([[(-w / 2, 0), (w / 2, 0)], top])


def sweep(shape, path, closed_shape=True, bevel=0.0, smooth=40.0, up=None, caps=True, closed=False, scale=None, spin=0.0):
    """Run a 2D shape along a 3D path. Shape x points right of travel, y up. Sharp turns are mitred, gentle ones smoothed."""
    p = np.array([vec(q) for q in path])
    keep = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-6]
    p = p[keep]
    if closed and np.linalg.norm(p[0] - p[-1]) < 1e-6:
        p = p[:-1]
    ns = len(p) if closed else len(p) - 1
    d = unit(np.roll(p, -1, 0) - p)[:ns]
    # Rotation-minimising frames, one per straight piece.
    ref = UP if up is None else unit(vec(up))
    side = np.cross(d[0], ref)
    if np.linalg.norm(side) < 1e-3:
        side = np.cross(d[0], (0, 1.0, 0))
    S = [unit(side)]
    for i in range(1, ns):
        a, b = d[i - 1], d[i]
        ax = np.cross(a, b)
        s = np.linalg.norm(ax)
        v = S[-1]
        if s > 1e-6:
            ax, ang = ax / s, math.atan2(s, float(a @ b))
            v = v * math.cos(ang) + np.cross(ax, v) * math.sin(ang) + ax * float(ax @ v) * (1 - math.cos(ang))
        S.append(unit(v - b * float(v @ b)))
    S = np.array(S)
    U = np.cross(S, d)
    if spin:
        c, s = math.cos(math.radians(spin)), math.sin(math.radians(spin))
        S, U = S * c + U * s, U * c - S * s
    shape = np.asarray(shape, float)[:, :2]
    if closed_shape and _area(shape) < 0:
        shape = shape[::-1]
    P, N, _, L, segs = profile(shape, closed_shape, bevel, smooth)
    k = len(P)
    sc = np.ones(len(p)) if scale is None else np.asarray(scale, float)
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.concatenate([p, p[:1]]) if closed else p, axis=0), axis=1))]
    V, NN, UV, rows = [], [], [], []

    def ring(i, seg, bis, soft):
        q = P * sc[i % len(p)]
        o = np.outer(q[:, 0], S[seg]) + np.outer(q[:, 1], U[seg])
        if bis is not None:
            o = o - np.outer((o @ bis) / max(float(d[seg] @ bis), 0.2), d[seg])
        n = np.outer(N[:, 0], S[seg]) + np.outer(N[:, 1], U[seg])
        if soft is not None:
            n = unit(n + np.outer(N[:, 0], S[soft]) + np.outer(N[:, 1], U[soft]))
        V.append(p[i % len(p)] + o), NN.append(n), UV.append(np.c_[np.full(k, run[i]), L])
        return len(V) - 1

    def joint(i, a, b):
        ang = math.degrees(math.acos(float(np.clip(d[a] @ d[b], -1, 1))))
        return unit(d[a] + d[b]), ang <= smooth

    prev = None
    for s in range(ns):
        if prev is None:
            if closed:
                bis, soft = joint(0, ns - 1, 0)
                prev = ring(0, 0, bis, ns - 1 if soft else None)
            else:
                prev = ring(0, 0, None, None)
        nxt = s + 1
        if nxt < ns or closed:
            bis, soft = joint(nxt, s, nxt % ns)
            e = ring(nxt, s, bis, nxt % ns if soft else None)
            rows.append((prev, e))
            prev = e if soft else (ring(nxt, nxt % ns, bis, None) if nxt < ns else None)
        else:
            rows.append((prev, ring(nxt, s, None, None)))
    out = [Geo(np.concatenate(V), np.concatenate(NN), np.concatenate(UV), _strip(rows, segs, k)[:, ::-1])]
    if caps and closed_shape and not closed:
        cap = P[np.linalg.norm(P - np.roll(P, 1, 0), axis=1) > 1e-6]
        cp, ct = _tess([cap])
        for i, s, sg in ((0, 0, -1.0), (len(p) - 1, ns - 1, 1.0)):
            q = cp * sc[i]
            nn = np.tile(d[s] * sg, (len(cp), 1))
            # shape x = right, y = up: seen from behind, so the far cap keeps its winding reversed
            out.append(Geo(p[i] + np.outer(q[:, 0], S[s]) + np.outer(q[:, 1], U[s]), nn, None, ct if sg < 0 else ct[:, ::-1], nn))
    return Geo.join(out).compact()


def tube(path, r, seg=8, caps=True, closed=False, scale=None):
    return sweep(circle(r, seg), path, True, 0, 60, None, caps, closed, scale)


def sheet(fn, nu, nv, thick=0.0):
    """Surface from fn(u, v) -> (x, y, z) with u, v in 0..1: cloth, tarpaulins, curtains. Two-sided."""
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing='ij')
    p = np.array([vec(fn(a, b)) for a, b in zip(u.ravel(), v.ravel())]).reshape(nu + 1, nv + 1, 3)
    du, dv = np.gradient(p, axis=0), np.gradient(p, axis=1)
    n = unit(np.cross(du, dv))
    lu = np.cumsum(np.r_[0, np.linalg.norm(np.diff(p, axis=0), axis=2).mean(1)])
    lv = np.cumsum(np.r_[0, np.linalg.norm(np.diff(p, axis=1), axis=2).mean(0)])
    uv = np.stack(np.meshgrid(lu, lv, indexing='ij'), -1).reshape(-1, 2)
    i = np.arange(nu)[:, None] * (nv + 1) + np.arange(nv)[None]
    a, b, c, e = i.ravel(), (i + nv + 1).ravel(), (i + nv + 2).ravel(), (i + 1).ravel()
    t = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
    pp, nn = p.reshape(-1, 3), n.reshape(-1, 3)
    return Geo.join([Geo(pp, nn, uv, t), Geo(pp - nn * max(thick, 0.002), -nn, uv * (-1, 1), t[:, ::-1])])


def from_tris(v, t, smooth=35.0):
    """Any triangle mesh: hard edges split by angle, UVs by projecting along the nearest of 26 directions."""
    v = np.asarray(v, float)
    t = np.asarray(t, int).reshape(-1, 3)
    _, inv = np.unique(np.round(v, 6), axis=0, return_inverse=True)
    inv = inv.ravel()
    first = np.zeros(inv.max() + 1, int)
    first[inv] = np.arange(len(v))
    v, t = v[first], inv[t]
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    ok = np.linalg.norm(fn, axis=1) > 1e-12
    t, fn = t[ok], fn[ok]
    un = unit(fn)
    dirs = unit(np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if x or y or z], float))
    grp = np.argmax(un @ dirs.T + (np.abs(dirs).sum(1) < 1.01) * 0.08, axis=1)
    cosT = math.cos(math.radians(smooth))
    # Corner normals: average the faces round the vertex that lie within the smoothing angle.
    corner_v, corner_f = t.ravel(), np.repeat(np.arange(len(t)), 3)
    order = np.argsort(corner_v, kind='stable')
    cn = np.zeros((len(t) * 3, 3))
    start = np.searchsorted(corner_v[order], np.arange(len(v) + 1))
    for i in range(len(v)):
        cs = order[start[i]:start[i + 1]]
        if len(cs):
            fs = corner_f[cs]
            w = (un[fs] @ un[fs].T) >= cosT
            cn[cs] = w @ fn[fs]
    cn = unit(cn)
    key = np.c_[corner_v, grp[corner_f], np.round(cn * 200).astype(int)]
    _, idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return Geo(v[corner_v[idx]], cn[idx], None, inv.reshape(-1, 3), dirs[grp[corner_f[idx]]])


def from_faces(verts, faces, smooth=35.0):
    """Vertices and polygons (convex) as lists."""
    t = [(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)]
    return from_tris(np.asarray(verts, float), t, smooth)


def hull_points(v, limit=24):
    """Corners of the convex hull, thinned to at most `limit`."""
    from scipy.spatial import ConvexHull
    v = np.unique(np.round(np.asarray(v, float), 4), axis=0)
    try:
        h = v[ConvexHull(v, qhull_options='QJ').vertices]
    except Exception:
        return v
    if len(h) > limit:  # farthest-point thinning keeps the silhouette
        pick = [int(np.argmax(np.linalg.norm(h - h.mean(0), axis=1)))]
        dist = np.linalg.norm(h - h[pick[0]], axis=1)
        while len(pick) < limit:
            pick.append(int(np.argmax(dist)))
            dist = np.minimum(dist, np.linalg.norm(h - h[pick[-1]], axis=1))
        h = h[pick]
    return h
