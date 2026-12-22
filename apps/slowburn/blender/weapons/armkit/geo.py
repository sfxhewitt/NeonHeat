"""Hard-surface modelling primitives with analytic UVs.

A Part is a polygon soup with shared vertices. Every face carries chart coordinates in model units (so texel density is
right by construction), a chart id and a material name. Faces that reuse another face's texels are "slaves": they are
drawn like any other but never baked or painted. Islands are found later: faces of one chart that meet at an edge
flatter than `smooth` degrees stay together, everything else is split (hard edge = UV seam, always).
"""
import math
import numpy as np


def V(*a):
    return np.array(a, dtype=float)


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v * 0


# ---------------------------------------------------------------- 2D outlines
def rnd(pts):
    """Expand (a, b), (a, b, r) or (a, b, r, n) points: r cuts the corner, n > 1 rounds it with n segments."""
    out = []
    m = len(pts)
    for i, p in enumerate(pts):
        if len(p) == 2 or p[2] <= 0:
            out.append((float(p[0]), float(p[1])))
            continue
        q = V(p[0], p[1]); r = p[2]; n = p[3] if len(p) > 3 else 1
        a = unit(V(*pts[i - 1][:2]) - q); b = unit(V(*pts[(i + 1) % m][:2]) - q)
        ang = math.acos(max(-1, min(1, float(a @ b))))
        if ang > math.pi - 1e-3:
            out.append(tuple(q)); continue
        if n == 1:
            t = r
            out += [tuple(q + a * t), tuple(q + b * t)]
            continue
        t = r / math.tan(ang / 2)
        lim = 0.49 * min(np.linalg.norm(V(*pts[i - 1][:2]) - q), np.linalg.norm(V(*pts[(i + 1) % m][:2]) - q))
        if t > lim:
            t = lim; r = t * math.tan(ang / 2)
        c = q + unit(a + b) * (r / math.sin(ang / 2))
        p0, p1 = q + a * t, q + b * t
        a0 = math.atan2(*(p0 - c)[::-1]); a1 = math.atan2(*(p1 - c)[::-1])
        d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        out += [tuple(c + r * V(math.cos(a0 + d * k / n), math.sin(a0 + d * k / n))) for k in range(n + 1)]
    return np.array(out)


def ngon(n, r, phase=0.0, sx=1.0, sy=1.0, cx=0.0, cy=0.0):
    a = math.radians(phase) + np.arange(n) * 2 * math.pi / n
    return np.stack([cx + r * sx * np.cos(a), cy + r * sy * np.sin(a)], 1)


def rrect(w, h, r=0.0, n=2, cx=0.0, cy=0.0):
    w, h = w / 2, h / 2
    return rnd([(cx - w, cy - h, r, n), (cx + w, cy - h, r, n), (cx + w, cy + h, r, n), (cx - w, cy + h, r, n)])


def area2(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def inset(p, d):
    """Miter offset of a CCW polygon towards its inside (d > 0) or outside (d < 0)."""
    e = np.roll(p, -1, 0) - p
    n = np.stack([-e[:, 1], e[:, 0]], 1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    n0 = np.roll(n, 1, 0)
    k = 1 + np.sum(n0 * n, 1, keepdims=True)
    return p + d * (n0 + n) / np.maximum(k, 0.35)


def earclip(p):
    """Triangles (index triples) of a simple CCW polygon (n, 2)."""
    n = len(p)
    if n == 3:
        return [(0, 1, 2)]
    if n == 4:
        def ok(i, j, k):
            a, b, c = p[i], p[j], p[k]
            return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0
        d1 = np.sum((p[0] - p[2]) ** 2); d2 = np.sum((p[1] - p[3]) ** 2)
        o1 = ok(0, 1, 2) and ok(0, 2, 3); o2 = ok(1, 2, 3) and ok(1, 3, 0)
        if o1 and (d1 <= d2 * 1.0001 or not o2):
            return [(0, 1, 2), (0, 2, 3)]
        if o2:
            return [(1, 2, 3), (1, 3, 0)]
    idx = list(range(n)); tris = []
    def cr(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        best = None
        m = len(idx)
        pts = p[idx]
        for i in range(m):
            a, b, c = idx[i - 1], idx[i], idx[(i + 1) % m]
            A, B, C = p[a], p[b], p[c]
            k = cr(A, B, C)
            if k <= 1e-12:
                continue
            w0 = (B[0] - A[0]) * (pts[:, 1] - A[1]) - (B[1] - A[1]) * (pts[:, 0] - A[0])
            w1 = (C[0] - B[0]) * (pts[:, 1] - B[1]) - (C[1] - B[1]) * (pts[:, 0] - B[0])
            w2 = (A[0] - C[0]) * (pts[:, 1] - C[1]) - (A[1] - C[1]) * (pts[:, 0] - C[0])
            eps = 1e-9 * max(1.0, k)
            ins = (w0 >= -eps) & (w1 >= -eps) & (w2 >= -eps)
            same = (np.abs(pts - A).max(1) < 1e-9) | (np.abs(pts - B).max(1) < 1e-9) | (np.abs(pts - C).max(1) < 1e-9)
            if np.any(ins & ~same):
                continue
            l = [np.sum((A - B) ** 2), np.sum((B - C) ** 2), np.sum((C - A) ** 2)]
            q = k / (sum(l) + 1e-12)          # prefer fat ears
            if best is None or q > best[0]:
                best = (q, i)
        if best is None:                       # degenerate leftovers
            i = max(range(m), key=lambda i: cr(p[idx[i - 1]], p[idx[i]], p[idx[(i + 1) % m]]))
        else:
            i = best[1]
        tris.append((idx[i - 1], idx[i], idx[(i + 1) % m]))
        idx.pop(i)
    tris.append(tuple(idx))
    return tris


def _inside(p, loops):
    """Even-odd test of points (n, 2) against several loops."""
    c = np.zeros(len(p), bool)
    for l in loops:
        a = l; b = np.roll(l, -1, 0)
        for (ax, ay), (bx, by) in zip(a, b):
            k = (ay > p[:, 1]) != (by > p[:, 1])
            with np.errstate(divide='ignore', invalid='ignore'):
                c ^= k & (p[:, 0] < (bx - ax) * (p[:, 1] - ay) / (by - ay) + ax)
    return c


def tri_holes(outer, holes):
    """Triangles of a CCW outline with CW holes, by greedy triangulation: outline edges first, then the shortest
    diagonals that cross nothing. Slow and simple, but it cannot cover a hole. Returns (triangles, stacked points)."""
    loops = [np.asarray(outer, float)] + [np.asarray(h, float) for h in holes]; pts = np.concatenate(loops); n = len(pts); E = []; base = 0
    for l in loops:
        E += [(base + k, base + (k + 1) % len(l)) for k in range(len(l))]; base += len(l)
    A = [pts[i] for i, _ in E]; B = [pts[j] for _, j in E]; have = {(min(e), max(e)) for e in E}
    iu, ju = np.triu_indices(n, 1); d = np.linalg.norm(pts[iu] - pts[ju], axis=1); inside = _inside((pts[iu] + pts[ju]) / 2, loops); eps = 1e-9 * max(np.ptp(pts, axis=0).max(), 1) ** 2
    def side(a, b, c):
        return (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0])
    for q in np.argsort(d, kind='stable'):
        i, j = int(iu[q]), int(ju[q])
        if (i, j) in have or not inside[q]:
            continue
        p, r = pts[i], pts[j]; a, b = np.array(A), np.array(B); s1, s2, s3, s4 = side(p, r, a), side(p, r, b), side(a, b, p), side(a, b, r)
        if np.any((s1 * s2 < -eps ** 2) & (s3 * s4 < -eps ** 2)):
            continue
        t = np.clip((pts - p) @ (r - p) / max(d[q] ** 2, 1e-12), 0, 1); near = np.linalg.norm(p + t[:, None] * (r - p) - pts, axis=1); near[[i, j]] = 1
        if near.min() < 1e-6 * d[q] + 1e-9:                # would run through another corner
            continue
        have.add((i, j)); A.append(p); B.append(r)
    nb = [set() for _ in range(n)]
    for i, j in have:
        nb[i].add(j); nb[j].add(i)
    out = []
    for i, j in sorted(have):
        for k in nb[i] & nb[j]:
            if k <= j:
                continue
            t = (i, j, k); a = side(pts[i], pts[j], pts[k])
            if abs(a) < eps:
                continue
            if a < 0:
                t = (i, k, j)
            w = np.stack([side(pts[t[x]], pts[t[(x + 1) % 3]], pts) for x in range(3)]).min(0); w[[i, j, k]] = -1
            if w.max() > eps or not _inside(pts[[i, j, k]].mean(0)[None], loops)[0]:
                continue
            out.append(t)
    return out, pts


# ---------------------------------------------------------------- transforms
def T(x=0, y=0, z=0):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m


def R(axis, deg, at=(0, 0, 0)):
    a = {'x': V(1, 0, 0), 'y': V(0, 1, 0), 'z': V(0, 0, 1)}[axis] if isinstance(axis, str) else unit(axis)
    t = math.radians(deg); c, s = math.cos(t), math.sin(t)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    m = np.eye(4); m[:3, :3] = np.eye(3) * c + s * K + (1 - c) * np.outer(a, a)
    return T(*at) @ m @ T(*(-np.asarray(at, float)))


def S(x=1, y=1, z=1):
    return np.diag([x, y, z, 1.0])


MIRROR = S(-1, 1, 1)


# ---------------------------------------------------------------- Part
class Part:
    def __init__(self, V_, F, U, C, M, smooth=50, tag='', dens=1.0, mst=None, K=None, rsm=31):
        self.V = np.asarray(V_, float).reshape(-1, 3)
        self.F = [tuple(int(i) for i in f) for f in F]
        self.U = [np.asarray(u, float) for u in U]
        self.C = list(C); self.M = list(M)
        self.smooth = smooth; self.tag = tag; self.dens = dens
        self.mst = list(mst) if mst is not None else [-1] * len(self.F)
        # face class: 2 = rim. Two rims only blend below `rsm` degrees, so cut corners stay crisp while chamfers stay soft.
        self.K = list(K) if K is not None else [0] * len(self.F); self.rsm = rsm; self.rec = None; self.X = np.eye(4); self.fns = []; self.partial = False     # how Blender builds it (model_bpy.py): recipe, placement since, free-form edits
        self.flat = False   # flat: open sheet close to a surface, no edge wear

    def copy(self):
        p = Part(self.V.copy(), self.F, [u.copy() for u in self.U], self.C, self.M, self.smooth, self.tag, self.dens, self.mst, self.K, self.rsm)
        p.rec = self.rec; p.X = self.X.copy(); p.fns = list(self.fns); p.flat = self.flat; p.partial = self.partial; return p

    def limit(self, f, g):
        return math.cos(math.radians(min(self.smooth, self.rsm) if self.K[f] == 2 and self.K[g] == 2 else self.smooth)) - 1e-6

    def normals(self):
        out = np.zeros((len(self.F), 3))
        for i, f in enumerate(self.F):
            p = self.V[list(f)]
            q = np.roll(p, -1, 0)
            out[i] = 0.5 * np.sum(np.cross(p, q), 0)
        return out                             # length = area

    def volume(self):
        v = 0.0
        for f in self.F:
            p = self.V[list(f)]
            for k in range(1, len(f) - 1):
                v += float(p[0] @ np.cross(p[k], p[k + 1]))
        return v / 6

    def fix(self):
        if self.volume() < 0:
            self.flip()
        return self

    def flip(self):
        self.F = [tuple(reversed(f)) for f in self.F]
        self.U = [u[::-1].copy() for u in self.U]
        return self

    def tf(self, m):
        self.V = self.V @ m[:3, :3].T + m[:3, 3]; self.X = m @ self.X
        if np.linalg.det(m[:3, :3]) < 0:
            self.flip()
        return self

    def move(self, x=0, y=0, z=0):
        return self.tf(T(x, y, z))

    def rot(self, axis, deg, at=(0, 0, 0)):
        return self.tf(R(axis, deg, at))

    def deform(self, fn):
        self.V = np.array([fn(*p) for p in self.V], float); self.fns.append((self.X, fn)); self.X = np.eye(4); return self

    def named(self, tag):
        self.tag = tag; return self

    def density(self, d):
        self.dens = d; return self

    def mat(self, m, where=None):
        n = self.normals()
        for i in range(len(self.F)):
            if where is None or where(unit(n[i]), self.V[list(self.F[i])].mean(0)):
                self.M[i] = m
        return self

    def drop(self, where):
        """Remove faces nobody can see: where(normal, centroid) -> bool."""
        n = self.normals(); keep = [i for i in range(len(self.F)) if not where(unit(n[i]), self.V[list(self.F[i])].mean(0))]
        old = {o: k for k, o in enumerate(keep)}; self.partial |= len(keep) < len(self.F)
        self.mst = [old.get(self.mst[i], -1) if self.mst[i] >= 0 else -1 for i in keep]
        self.F = [self.F[i] for i in keep]; self.U = [self.U[i] for i in keep]
        self.C = [self.C[i] for i in keep]; self.M = [self.M[i] for i in keep]; self.K = [self.K[i] for i in keep]
        return self

    def share(self, *axes, tol=1e-4):
        """Faces on the negative side of the given mirror planes (default x) reuse the texels of their images on the positive side."""
        axes = list(axes) or [0]; n = len(self.F); cen = np.array([self.V[list(f)].mean(0) for f in self.F]); t = tol * max(np.ptp(self.V, axis=0).max(), 1e-9)
        for i in range(n):
            neg = [a for a in axes if cen[i, a] < -t]
            if not neg or self.mst[i] >= 0:
                continue
            fl = np.ones(3); fl[neg] = -1; d = np.abs(cen - cen[i] * fl).max(1)
            for j in np.argsort(d)[:6]:
                if d[j] > t * 20 or j == i or self.mst[j] >= 0 or len(self.F[j]) != len(self.F[i]) or self.M[j] != self.M[i]:
                    continue
                pj = self.V[list(self.F[j])]; ok = True; u = np.zeros((len(self.F[i]), 2))
                for k, vi in enumerate(self.F[i]):
                    dd = np.abs(pj - self.V[vi] * fl).max(1); b = int(np.argmin(dd))
                    if dd[b] > t * 20:
                        ok = False; break
                    u[k] = self.U[j][b]
                if ok:
                    self.U[i] = u; self.C[i] = self.C[j]; self.mst[i] = int(j); break
        return self


def join(parts, tag=''):
    """Weld several parts into one list-like Part (no vertex merging)."""
    Vs, F, U, C, M, S_, K = [], [], [], [], [], [], []
    b = 0; cb = 0; fb = 0
    for p in parts:
        Vs.append(p.V); F += [tuple(i + b for i in f) for f in p.F]; U += p.U
        C += [c + cb for c in p.C]; M += p.M; S_ += [m + fb if m >= 0 else -1 for m in p.mst]; K += p.K
        b += len(p.V); cb += (max(p.C) + 1 if p.C else 0); fb += len(p.F)
    return Part(np.concatenate(Vs), F, U, C, M, parts[0].smooth, tag or parts[0].tag, parts[0].dens, S_, K, parts[0].rsm)


# ---------------------------------------------------------------- primitives
_AX = {'x': (2, 1, 0), 'y': (2, 0, 1), 'z': (0, 1, 2)}      # (a, b, height) -> xyz columns


def plate(out, w, c=1.5, holes=(), axis='x', mat='steel', rim=None, share=True, smooth=50, tag='', dens=1.0, back=True, cd=None, cs=1, rsm=31, hc=None):
    """Extruded outline with chamfered edges. axis x: outline in (z, y) (side view); y: (z, x) (from above); z: (x, y).
    w: width centred on 0, or (h0, h1). c: chamfer (0 = none), cd: its depth along the axis if different.
    share: the far side reuses the near side's texels. cs: chamfer segments (2+ = rounded). hc: chamfer of the holes (default 40% of c)."""
    p = rnd(out) if not isinstance(out, np.ndarray) else np.asarray(out, float)
    if area2(p) < 0:
        p = p[::-1]
    hs = []
    for h in holes:
        q = rnd(h) if not isinstance(h, np.ndarray) else np.asarray(h, float)
        hs.append(q[::-1] if area2(q) > 0 else q)
    h0, h1 = (-w / 2, w / 2) if np.isscalar(w) else w
    cd = c if cd is None else cd
    loops = [p] + hs
    if c <= 0:
        cs = 0
    # chamfer profile: k = 0 at the side face .. cs at the rim -> (inset, depth)
    prof = [(c * (1 - math.sin(math.pi / 2 * k / cs)), cd * (1 - math.cos(math.pi / 2 * k / cs))) for k in range(cs + 1)] if cs else [(0.0, 0.0)]
    kh = 1.0 if c <= 0 else (0.4 if hc is None else hc / c); ks = [1.0] + [kh] * len(hs)
    ins = [inset(l, c * k) for l, k in zip(loops, ks)] if c > 0 else loops
    Vs, F, U, C, M = [], [], [], [], []; mst = []
    rim = rim or mat
    base = 0; ids = []
    for l, k_ in zip(loops, ks):
        n = len(l); rings = []
        for q, h in [(inset(l, i0 * k_) if i0 > 0 else l, h1 - d0 * k_) for i0, d0 in prof] + [(inset(l, i0 * k_) if i0 > 0 else l, h0 + d0 * k_ * back) for i0, d0 in reversed(prof)]:
            Vs.append(np.column_stack([q, np.full(n, h)])); rings.append(base); base += n
        ids.append((rings, n))
    # side faces
    tr, _ = tri_holes(ins[0], ins[1:]) if hs else (None, None)
    flat = np.concatenate(ins)
    def side(k):
        out_ = []
        if tr is None:
            out_.append([ids[0][0][k] + i for i in range(ids[0][1])])
        else:
            off = []
            for (r, n) in ids:
                off += [r[k] + i for i in range(n)]
            out_ += [[off[a] for a in t] for t in tr]
        return out_
    allv = np.concatenate(Vs); rims = []
    top = side(0); bot = side(-1)
    for f in top:
        F.append(f); U.append(allv[f][:, :2]); C.append(0); M.append(mat); mst.append(-1)
    if back:
        for q, f in enumerate(bot):
            F.append(f[::-1]); U.append(allv[f[::-1]][:, :2]); C.append(0 if share else 1); M.append(mat); mst.append(q if share else -1)
    nxt = 2
    for (r, n), l in zip(ids, loops):
        for k in range(cs):
            st = len(F)
            for i in range(n):
                j = (i + 1) % n
                f = [r[k + 1] + i, r[k + 1] + j, r[k] + j, r[k] + i]
                F.append(f); U.append(allv[f][:, :2]); C.append(0); M.append(mat); mst.append(-1)
            if back:
                for i in range(n):
                    j = (i + 1) % n
                    f = [r[-1 - k] + i, r[-1 - k] + j, r[-2 - k] + j, r[-2 - k] + i]
                    F.append(f); U.append(allv[f][:, :2]); C.append(0 if share else 1); M.append(mat); mst.append(st + i if share else -1)
        # rim, unrolled along the outline
        e = np.roll(l, -1, 0) - l; L = np.linalg.norm(e, axis=1); s = np.concatenate([[0], np.cumsum(L)])
        for i in range(n):
            j = (i + 1) % n
            f = [r[cs + 1] + i, r[cs + 1] + j, r[cs] + j, r[cs] + i]
            h = allv[f][:, 2]
            F.append(f); U.append(np.column_stack([[s[i], s[i + 1], s[i + 1], s[i]], h])); C.append(nxt); M.append(rim); mst.append(-1); rims.append(len(F) - 1)
        nxt += 1
    a, b, hcol = _AX[axis]
    v = np.zeros_like(allv); v[:, a] = allv[:, 0]; v[:, b] = allv[:, 1]; v[:, hcol] = allv[:, 2]
    K = [0] * len(F)
    for i in rims:
        K[i] = 2
    part = Part(v, F, U, C, M, smooth, tag, dens, mst, K, rsm)
    part.rec = dict(kind='plate', out=p, holes=hs, h=(h0, h1), c=c, cs=cs, hc=c * kh if c > 0 else 0.0, axis=axis, back=back); part.partial = not back
    if back:
        part.fix()
    elif np.mean(part.normals()[0] * np.sign(1)) and part.normals()[0][hcol] < 0:
        part.flip()
    return part


def box(sx, sy, sz, c=1.5, at=(0, 0, 0), axis='x', **k):
    """Chamfered box, chamfers on the four edges around each `axis` face pair (and mitred corners)."""
    d = {'x': (sz, sy, sx), 'y': (sz, sx, sy), 'z': (sx, sy, sz)}[axis]
    return plate([(-d[0] / 2, -d[1] / 2), (d[0] / 2, -d[1] / 2), (d[0] / 2, d[1] / 2), (-d[0] / 2, d[1] / 2)], d[2], c, axis=axis, **k).move(*at)


def loft(secs, caps=(True, True), smooth=40, mat='steel', tag='', dens=1.0, share=False, loop=False, cap_mat=None, mats=None):
    """Skin over rings of equal length (m, k, 3). Longitudinal edges sharper than `smooth` split the unrolled strips."""
    P = np.asarray(secs, float); m, k = P.shape[:2]
    nxt = np.roll(P, -1, 1)
    # face normals per (segment, column)
    segs = m if loop else m - 1
    def ring(i): return P[i % m]
    fn = np.zeros((segs, k, 3))
    for i in range(segs):
        a, b = ring(i), ring(i + 1); a2, b2 = np.roll(a, -1, 0), np.roll(b, -1, 0)
        n = np.cross(b2 - a, b - a2); l = np.linalg.norm(n, axis=1, keepdims=True); fn[i] = n / np.maximum(l, 1e-12)
    # hard longitudinal columns
    dots = np.array([np.mean([fn[i, j] @ fn[i, j - 1] for i in range(segs)]) for j in range(k)])
    hard = [j for j in range(k) if dots[j] < math.cos(math.radians(smooth))]
    seg_len = np.linalg.norm(nxt - P, axis=2)                      # (m, k)
    groups = []
    if not hard:
        groups.append(list(range(k)))
    else:
        for q, j in enumerate(hard):
            e = hard[(q + 1) % len(hard)]
            g = []; x = j
            while True:
                g.append(x); x = (x + 1) % k
                if x == e:
                    break
            groups.append(g)
    F, U, C, M, mst = [], [], [], [], []
    vid = lambda i, j: (i % m) * k + (j % k)
    for gi, g in enumerate(groups):
        cum = np.zeros((m, len(g) + 1))
        for i in range(m):
            cum[i, 1:] = np.cumsum([seg_len[i, j] for j in g])
            cum[i] -= cum[i, -1] / 2
        mid = [(np.mean([ring(i)[j % k] for j in g + [g[-1] + 1]], 0)) for i in range(m + (1 if loop else 0))]
        v = np.concatenate([[0], np.cumsum([max(np.linalg.norm(mid[i + 1] - mid[i]), np.mean([np.linalg.norm(ring(i + 1)[j % k] - ring(i)[j % k]) for j in g])) for i in range(segs)])])
        for i in range(segs):
            for q, j in enumerate(g):
                f = [vid(i, j), vid(i, j + 1), vid(i + 1, j + 1), vid(i + 1, j)]
                i2 = (i + 1) % m
                uv = [(v[i], cum[i, q]), (v[i], cum[i, q + 1]), (v[i + 1], cum[i2, q + 1]), (v[i + 1], cum[i2, q])]
                # collapse degenerate quads
                keep = []
                for a in range(4):
                    if np.linalg.norm(P.reshape(-1, 3)[f[a]] - P.reshape(-1, 3)[f[a - 1]]) > 1e-9:
                        keep.append(a)
                if len(keep) < 3:
                    continue
                F.append([f[a] for a in keep]); U.append([uv[a] for a in keep]); C.append(gi)
                M.append(mats(i, j) if callable(mats) else mat); mst.append(-1)
    c = len(groups)
    if not loop:
        for e, i in enumerate((0, m - 1)):
            if not caps[e]:
                continue
            q = P[i]; o = q.mean(0); n = unit(np.sum(np.cross(q - o, np.roll(q, -1, 0) - o), 0))
            ax = unit(q[1] - q[0]) if np.linalg.norm(q[1] - q[0]) > 1e-9 else unit(q[2] - q[0])
            ay = np.cross(n, ax)
            f = [vid(i, j) for j in range(k)]
            F.append(f if e == 1 else f[::-1])
            pts = q if e == 1 else q[::-1]
            U.append(np.column_stack([(pts - o) @ ax, (pts - o) @ ay])); C.append(c); M.append(cap_mat or mat); mst.append(-1); c += 1
    p = Part(P.reshape(-1, 3), F, U, C, M, smooth, tag, dens, mst); p.rec = dict(kind='loft', rings=P.copy(), loop=loop, caps=tuple(caps))
    q = p.copy(); q.V = q.V - q.V.mean(0)               # measured about the middle, so a missing cap cannot fool it
    if q.volume() < 0:
        p.flip()
    if share:
        p.share()
    return p


def zloft(rows, **k):
    """Loft along +Z from (z, polygon (k, 2) in (x, y)) rows."""
    return loft([np.column_stack([np.asarray(s, float), np.full(len(s), z)]) for z, s in rows], **k)


def oct8(yb, yt, wb, wm, wt, cb, ct):
    """Eight-point body section: bottom, lower flare, side, upper flare, top (half widths wb, wm, wt). CCW from below-left."""
    return np.array([(-wb, yb), (wb, yb), (wm, yb + cb), (wm, yt - ct), (wt, yt), (-wt, yt), (-wm, yt - ct), (-wm, yb + cb)], float)


def lathe(prof, n=16, axis='z', at=(0, 0, 0), rep=1, smooth=40, mat='steel', tag='', dens=1.0, phase=0.0, mats=None, sx=1.0, sy=1.0, mir=True):
    """Revolve (t, r) along +axis. rep: how many sectors share texels (mirrored so seams match, unless mir=False: readable lettering). mats: one material per band."""
    P = [(float(t), float(r)) for t, r in prof]
    m = len(P)
    assert n % rep == 0
    q = n // rep
    ang = math.radians(phase) + np.arange(n) * 2 * math.pi / n
    Vs = []; idx = []
    for t, r in P:
        if r <= 1e-9:
            idx.append([len(Vs)] * n); Vs.append((0, 0, t))
        else:
            idx.append(list(range(len(Vs), len(Vs) + n)))
            Vs += [(r * math.cos(a) * sx, r * math.sin(a) * sy, t) for a in ang]
    F, U, C, M, mst = [], [], [], [], []
    kind = [abs(P[b + 1][1] - P[b][1]) > 1.2 * abs(P[b + 1][0] - P[b][0]) for b in range(m - 1)]
    s = np.concatenate([[0], np.cumsum([math.hypot(P[b + 1][0] - P[b][0], P[b + 1][1] - P[b][1]) for b in range(m - 1)])])
    chart = -1; prev = None
    rmax = {}
    ch = []
    for b in range(m - 1):
        if kind[b] or kind[b] != prev:
            chart += 1
        prev = kind[b]; ch.append(chart); rmax[chart] = max(rmax.get(chart, 0), P[b][1], P[b + 1][1])
    for b in range(m - 1):
        start = len(F); made = {}
        for j in range(n):
            j2 = (j + 1) % n
            f = [idx[b][j], idx[b][j2], idx[b + 1][j2], idx[b + 1][j]]
            k = j // q; jj = j % q
            even = k % 2 == 0 or not mir; a0, a1 = (jj, jj + 1) if even else (q - jj, q - jj - 1)
            mj = jj if even else q - 1 - jj
            if kind[b]:
                fa = lambda a, r: (r * math.cos(a * 2 * math.pi / n), r * math.sin(a * 2 * math.pi / n))
                uv = [fa(a0, P[b][1]), fa(a1, P[b][1]), fa(a1, P[b + 1][1]), fa(a0, P[b + 1][1])]
            else:
                w = 2 * math.pi * rmax[ch[b]] / n
                uv = [(s[b], a0 * w), (s[b], a1 * w), (s[b + 1], a1 * w), (s[b + 1], a0 * w)]
            keep = [a for a in range(4) if f[a] != f[a - 1]]
            if len(keep) < 3:
                continue
            if P[b][1] <= 1e-9 and not kind[b]:
                uv[0] = uv[1] = (s[b], (a0 + a1) / 2 * w)
            if P[b + 1][1] <= 1e-9 and not kind[b]:
                uv[2] = uv[3] = (s[b + 1], (a0 + a1) / 2 * w)
            made[j] = len(F)
            F.append([f[a] for a in keep]); U.append([uv[a] for a in keep]); C.append(ch[b])
            M.append(mats[b] if mats else mat); mst.append(-1 if k == 0 else made[mj])
    v = np.array(Vs, float)
    if axis == 'y':
        v = v[:, [1, 2, 0]]
    elif axis == 'x':
        v = v[:, [2, 0, 1]]
    p = Part(v, F, U, C, M, smooth, tag, dens, mst); p.rec = dict(kind='lathe', prof=P, n=n, axis=axis, phase=phase, sx=sx, sy=sy)
    return p.move(*at)


def frames(path, up=(0, 1, 0), closed=False):
    """Tangent, right and up per path point (parallel transported), with miter scale."""
    P = np.asarray(path, float); m = len(P)
    d = [unit((P[(i + 1) % m] - P[i])) for i in range(m if closed else m - 1)]
    t = []; k = []
    for i in range(m):
        if closed:
            a, b = d[i - 1], d[i]
        else:
            a, b = d[max(i - 1, 0)], d[min(i, m - 2)]
        h = unit(a + b); t.append(h); k.append(1 / max(0.35, float(h @ b)))
    u = np.asarray(up, float)
    r = unit(np.cross(u, t[0])) if np.linalg.norm(np.cross(u, t[0])) > 1e-6 else unit(np.cross(V(1, 0, 0), t[0]))
    out = []
    for i in range(m):
        if i:                                             # rotation-minimising: turn the frame with the tangent
            ax = np.cross(t[i - 1], t[i]); sn = np.linalg.norm(ax); cs = float(t[i - 1] @ t[i])
            if sn > 1e-9:
                ax = ax / sn; r = r * cs + np.cross(ax, r) * sn + ax * float(ax @ r) * (1 - cs)
        r = unit(r - t[i] * float(r @ t[i])); out.append((t[i], r, np.cross(t[i], r), k[i]))
    return P, out, d


def sweep(path, sec, up=(0, 1, 0), closed=False, caps=(True, True), smooth=45, mat='steel', tag='', dens=1.0, share=False, scale=None):
    """Sweep a (k, 2) section (right, up) or (radius, sides) along a 3D path with mitred corners."""
    if isinstance(sec, tuple) and np.isscalar(sec[0]):
        sec = ngon(int(sec[1]), sec[0], 180 / sec[1])
    sec = np.asarray(sec, float)
    P, fr, d = frames(path, up, closed)
    secs = []
    for i, (t, r, u, k) in enumerate(fr):
        sc = scale[i] if scale is not None else 1.0
        # widen along the bend direction only
        a = d[i - 1] if (closed or i > 0) else d[0]; b = d[i % len(d)] if (closed or i < len(P) - 1) else d[-1]
        bend = b - a; bend = bend - t * float(bend @ t); bl = np.linalg.norm(bend)
        ring = []
        for x, y in sec:
            q = r * x * sc + u * y * sc
            if bl > 1e-6:
                h = bend / bl; q = q + h * float(q @ h) * (k - 1)
            ring.append(P[i] + q)
        secs.append(ring)
    return loft(secs, caps=caps, smooth=smooth, mat=mat, tag=tag, dens=dens, loop=closed, share=share)


def tube(p0, p1, r, n=10, r1=None, **k):
    """Straight cylinder or cone between two points."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L = np.linalg.norm(p1 - p0); r1 = r if r1 is None else r1
    p = lathe([(0, 0), (0, r), (L, r1), (L, 0)], n, **k)
    z = unit(p1 - p0); x = unit(np.cross(V(0, 1, 0), z)) if abs(z[1]) < 0.99 else V(1, 0, 0); y = np.cross(z, x)
    m = np.eye(4); m[:3, 0] = x; m[:3, 1] = y; m[:3, 2] = z; m[:3, 3] = p0
    return p.tf(m)


def quad(pts, mat='steel', tag='', dens=1.0, uv=None, both=False):
    """Single planar polygon (decal plates, cloth)."""
    P = np.asarray(pts, float); n = unit(np.sum(np.cross(P - P[0], np.roll(P, -1, 0) - P[0]), 0))
    ax = unit(P[1] - P[0]); ay = np.cross(n, ax)
    u = uv if uv is not None else np.column_stack([(P - P[0]) @ ax, (P - P[0]) @ ay])
    f = list(range(len(P)))
    if both:
        return Part(P, [f, f[::-1]], [u, np.asarray(u)[::-1]], [0, 0], [mat, mat], 1, tag, dens, [-1, 0])
    p = Part(P, [f], [u], [0], [mat], 30, tag, dens); p.flat = True; return p


def grid(fn, nu, nv, mat='steel', tag='', dens=1.0, smooth=60, closed_u=False, size=None):
    """Open surface from fn(u, v) -> xyz over [0,1]^2; chart follows true lengths. For cloth, bags, dents."""
    us = np.linspace(0, 1, nu + 1); vs = np.linspace(0, 1, nv + 1)
    P = np.array([[fn(u, v) for v in vs] for u in us], float)
    if closed_u:
        P[-1] = P[0]
    Lu = size[0] if size else np.mean(np.sum(np.linalg.norm(np.diff(P, axis=0), axis=2), 0))
    Lv = size[1] if size else np.mean(np.sum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1))
    W = nv + 1; rows = nu if closed_u else nu + 1
    vid = lambda i, j: (i % rows) * W + j
    F, U = [], []
    for i in range(nu):
        for j in range(nv):
            F.append([vid(i, j), vid(i + 1, j), vid(i + 1, j + 1), vid(i, j + 1)])
            U.append([(us[i] * Lu, vs[j] * Lv), (us[i + 1] * Lu, vs[j] * Lv), (us[i + 1] * Lu, vs[j + 1] * Lv), (us[i] * Lu, vs[j + 1] * Lv)])
    return Part(P[:rows].reshape(-1, 3), F, U, [0] * len(F), [mat] * len(F), smooth, tag, dens)


# ---------------------------------------------------------------- Model
class Model:
    """A named object: parts placed in space plus the paint instructions ("stamps") that go on them."""

    def __init__(self, name, unit=0.001, dens=1.0):
        self.name = name; self.unit = unit; self.dens = dens
        self.items = []        # (Part, 4x4, slave)
        self.stamps = []; self.info = {}; self.origin = np.zeros(3, np.float32); self.seed = sum(map(ord, name)) % 997

    def add(self, p, m=None, mirror=False, slave=False):
        m = np.eye(4) if m is None else m
        self.items.append((p, m, slave))
        if mirror:
            self.items.append((p, MIRROR @ m, True))
        return p

    def inst(self, p, *ms):
        for m in ms:
            self.items.append((p, m, True))
        return p

    def stamp(self, kind, **k):
        k['kind'] = kind; self.stamps.append(k); return k

    def build(self):
        """-> dict of flat arrays: V (nv,3) m, tri (nt,3) corner positions, normals, chart uv, island, part, mat, slave."""
        tp, tn, tu, ti, tpart, tm, ts, tit = [], [], [], [], [], [], [], []
        isl = 0; mats = {}; tags = []; seen = {}; flats = []
        islands = []
        for item, (p, m, slave) in enumerate(self.items):
            if id(p) not in seen:
                if slave:
                    raise ValueError(f'{self.name}/{p.tag}: instance before its master')
                seen[id(p)] = isl; ids, cnt = _islands(p); p._isl = ids
                p._base = isl; isl += cnt; p._idx = len(tags); tags.append(p.tag); flats.append(p.flat)
                islands += [(p.dens * self.dens)] * cnt
            q = p.copy(); q.V = q.V @ m[:3, :3].T + m[:3, 3]
            flip = np.linalg.det(m[:3, :3]) < 0
            if flip:
                q.flip()
            nl = _corner_normals(q)
            for fi, f in enumerate(q.F):
                pts = q.V[list(f)]
                for t in _tri(pts):
                    t = list(t); e = pts[t]
                    if np.linalg.norm(np.cross(e[1] - e[0], e[2] - e[0])) * self.unit ** 2 < 2e-10:
                        continue                         # zero-area slivers from collapsed chamfers
                    tp.append(pts[t]); tn.append(nl[fi][t]); tu.append(q.U[fi][t] * self.unit)
                    ti.append(p._base + p._isl[fi]); tpart.append(p._idx); tm.append(mats.setdefault(q.M[fi], len(mats)))
                    ts.append(slave or p.mst[fi] >= 0); tit.append(item)
        return dict(name=self.name, P=np.array(tp) * self.unit, N=np.array(tn), U=np.array(tu), isl=np.array(ti), part=np.array(tpart),
                    mat=np.array(tm), slave=np.array(ts), item=np.array(tit), mats=list(mats), tags=tags, dens=np.array(islands), flat=np.array(flats))

    def tris(self):
        return sum(sum(len(f) - 2 for f in p.F) for p, _, _ in self.items)


def _tri(p):
    if len(p) == 3:
        return [(0, 1, 2)]
    n = np.sum(np.cross(p, np.roll(p, -1, 0)), 0); a = int(np.argmax(np.abs(n)))
    q = np.delete(p, a, 1)
    if area2(q) < 0:
        r = earclip(q[::-1]); k = len(p) - 1
        return [(k - c, k - b, k - a_) for a_, b, c in r]
    return earclip(q)


def _edges(p):
    e = {}
    for fi, f in enumerate(p.F):
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            e.setdefault((min(a, b), max(a, b)), []).append(fi)
    return e


def _islands(p):
    n = len(p.F); par = list(range(n))
    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    nn = np.array([unit(x) for x in p.normals()])
    for (a, b), fs in _edges(p).items():
        for i in range(len(fs)):
            for j in range(i + 1, len(fs)):
                f, g = fs[i], fs[j]
                if p.mst[f] < 0 and p.mst[g] < 0 and p.C[f] == p.C[g] and nn[f] @ nn[g] >= p.limit(f, g):
                    # joined only if the chart really is continuous across the edge
                    ua = p.U[f][p.F[f].index(a)] - p.U[g][p.F[g].index(a)]; ub = p.U[f][p.F[f].index(b)] - p.U[g][p.F[g].index(b)]
                    if np.abs(ua).max() < 1e-6 and np.abs(ub).max() < 1e-6:
                        par[find(f)] = find(g)
    ids = {}; out = [0] * n
    for f in range(n):
        if p.mst[f] < 0:
            out[f] = ids.setdefault(find(f), len(ids))
    for f in range(n):
        if p.mst[f] >= 0:
            out[f] = out[p.mst[f]]
    return out, len(ids)


def _corner_normals(p):
    fn = p.normals(); un = np.array([unit(x) for x in fn])
    at = {}
    for fi, f in enumerate(p.F):
        for v in f:
            at.setdefault(v, []).append(fi)
    out = []
    for fi, f in enumerate(p.F):
        r = np.zeros((len(f), 3))
        for k, v in enumerate(f):
            s = np.zeros(3)
            for g in at[v]:
                if un[g] @ un[fi] >= p.limit(fi, g):
                    s += fn[g]
            r[k] = unit(s) if np.linalg.norm(s) > 1e-14 else un[fi]
        out.append(r)
    return out
