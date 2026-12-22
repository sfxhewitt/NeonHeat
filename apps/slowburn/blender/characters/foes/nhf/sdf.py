"""Signed-distance solids: compose, mesh (surface nets on a narrow band), simplify, and give exact normals for baking."""
import numpy as np
from . import fast

_len = lambda q: np.sqrt((q * q).sum(-1))


class Sdf:
    def __init__(s, f): s.f = f
    def __call__(s, p): return s.f(p)
    def __or__(s, o): return Sdf(lambda p: np.minimum(s.f(p), o.f(p)))
    def __and__(s, o): return Sdf(lambda p: np.maximum(s.f(p), o.f(p)))
    def __sub__(s, o): return Sdf(lambda p: np.maximum(s.f(p), -o.f(p)))
    def add(s, o, k):
        def f(p): a, b = s.f(p), o.f(p); h = np.maximum(k - abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25
        return Sdf(f)
    def cut(s, o, k):
        """Subtract with a rounded (k) lip."""
        def f(p): a, b = s.f(p), -o.f(p); h = np.maximum(k - abs(a - b), 0) / k; return np.maximum(a, b) + h * h * k * .25
        return Sdf(f)
    def both(s, o, k):
        def f(p): a, b = s.f(p), o.f(p); h = np.maximum(k - abs(a - b), 0) / k; return np.maximum(a, b) + h * h * k * .25
        return Sdf(f)
    def groove(s, o, w, d):
        """Engrave a line of half-width w and depth d where the surface of o meets this one."""
        return Sdf(lambda p: np.maximum(s.f(p), -np.maximum(abs(o.f(p)) - w, -(s.f(p) + d))))
    def emboss(s, o, h, k=.002):
        """Raise the skin by h inside o, with a soft edge k."""
        def f(p): a = s.f(p); b = o.f(p); t = np.clip(.5 - b / k, 0, 1); return a - h * t * t * (3 - 2 * t)
        return Sdf(f)
    def grow(s, d): return Sdf(lambda p: s.f(p) - d)
    def shell(s, t): return Sdf(lambda p: abs(s.f(p) + t / 2) - t / 2)
    def at(s, x, y=0, z=0): v = np.array(x if np.ndim(x) else [x, y, z], float); return Sdf(lambda p: s.f(p - v))
    def rot(s, axis, deg):
        """Rotate the solid by deg about axis ('x','y','z' or vector) through the origin."""
        a = {'x': [1, 0, 0], 'y': [0, 1, 0], 'z': [0, 0, 1]}.get(axis, axis) if isinstance(axis, str) else axis; R = rotm(a, deg); return Sdf(lambda p: s.f(p @ R))
    def mx(s): return Sdf(lambda p: s.f(np.stack([abs(p[..., 0]), p[..., 1], p[..., 2]], -1)))
    def warp(s, g): return Sdf(lambda p: s.f(g(p)))
    def disp(s, g): return Sdf(lambda p: s.f(p) + g(p))
    def scale(s, x, y, z): k = np.array([x, y, z], float); return Sdf(lambda p: s.f(p / k) * k.min())


def rotm(axis, deg):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a); t = np.radians(deg); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K


def box(x, y, z, r=0.0):
    h = np.array([x, y, z], float) - r
    def f(p): q = abs(p) - h; return _len(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r
    return Sdf(f)


def chbox(x, y, z, c):
    """Box with chamfered edges of width c."""
    h = np.array([x, y, z], float)
    def f(p):
        q = abs(p) - h; m = q.max(-1); e = np.maximum(np.maximum(q[..., 0] + q[..., 1], q[..., 1] + q[..., 2]), q[..., 0] + q[..., 2]); return np.maximum(m, (e + c) * .7071)
    return Sdf(f)


def sphere(r): return Sdf(lambda p: _len(p) - r)
def ellipsoid(a, b, c):
    r = np.array([a, b, c], float)
    def f(p): k0 = _len(p / r); k1 = _len(p / (r * r)); return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
    return Sdf(f)
def _ax(p, ax): i = 'xyz'.index(ax); o = [k for k in range(3) if k != i]; return p[..., i], p[..., o[0]], p[..., o[1]]
def cyl(r, h, rr=0.0, ax='y'):
    def f(p): a, b, c = _ax(p, ax); q = np.stack([np.hypot(b, c) - r + rr, abs(a) - h + rr], -1); return _len(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - rr
    return Sdf(f)
def cone(r0, r1, h, rr=0.0, ax='y'):
    """Frustum from radius r0 at -h to r1 at +h."""
    k = (r1 - r0) / (2 * h); c = 1 / np.sqrt(1 + k * k)
    def f(p): a, b, d = _ax(p, ax); r = np.hypot(b, d); q = np.stack([(r - (r0 + k * (a + h))) * c + rr, abs(a) - h + rr], -1); return _len(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - rr
    return Sdf(f)
def capsule(a, b, r0, r1=None):
    a, b = np.array(a, float), np.array(b, float); r1 = r0 if r1 is None else r1; ab = b - a; L2 = (ab * ab).sum()
    def f(p): t = np.clip(((p - a) @ ab) / L2, 0, 1); return _len(p - a - t[..., None] * ab) - (r0 + (r1 - r0) * t)
    return Sdf(f)
def torus(R, r, ax='y'):
    def f(p): a, b, c = _ax(p, ax); return np.hypot(np.hypot(b, c) - R, a) - r
    return Sdf(f)
def half(n, d=0.0):
    """Solid half-space: points with n.p < d are inside."""
    n = np.asarray(n, float); n = n / np.linalg.norm(n); return Sdf(lambda p: p @ n - d)


def poly2(p2, poly):
    """Exact 2D polygon distance (negative inside)."""
    return fast.poly2(p2, poly)


def prism(poly, h, r=0.0, ax='z', c=0.0):
    """Extrude a polygon (in the two other axes, in order) by +-h; r rounds, c chamfers the rims."""
    def f(p):
        a, b, d = _ax(p, ax); e = poly2(np.stack([b, d], -1), poly) + r; z = abs(a) - h + r; q = np.stack([e, z], -1); o = _len(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r
        return np.maximum(o, (e + z + c) * .7071) if c else o
    return Sdf(f)


def rings(rows, ax='y', n=2.0, k=None):
    """Loft of superellipses along an axis. rows: (pos, half_b, half_c, centre_b, centre_c[, exponent]). For ax='y': b = x, c = z."""
    R = np.array([[*r, n] if len(r) == 5 else r for r in rows], float); y = R[:, 0]
    from scipy.interpolate import PchipInterpolator
    I = PchipInterpolator(y, R[:, 1:])
    def f(p):
        a, b, c = _ax(p, ax); ac = np.clip(a, y[0], y[-1]); q = I(ac); hb, hc = np.maximum(q[..., 0], 1e-3), np.maximum(q[..., 1], 1e-3); u, w = abs(b - q[..., 2]) / hb, abs(c - q[..., 3]) / hc; e = q[..., 4]
        g = (u ** e + w ** e) ** (1 / e); gu = np.where(g > 1e-6, (u / np.maximum(g, 1e-6)) ** (e - 1), 0) / hb; gw = np.where(g > 1e-6, (w / np.maximum(g, 1e-6)) ** (e - 1), 0) / hc
        d = (g - 1) / np.maximum(np.sqrt(gu * gu + gw * gw), 1 / np.maximum(hb, hc)); return np.maximum(d, np.maximum(y[0] - a, a - y[-1]))
    return Sdf(f)


def grad(f, p, e=6e-4):
    k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1.0]]); g = sum(k[i] * f(p + k[i] * e)[..., None] for i in range(4)); return g / (4 * e)


def project(f, p, it=3, lim=.006):
    q = p.copy()
    for _ in range(it): g = grad(f, q); d = f(q); q = q - np.clip(d / np.maximum((g * g).sum(-1), .2), -lim, lim)[:, None] * g
    return q


def nets(f, lo, hi, vox):
    lo, hi = np.array(lo, float), np.array(hi, float); n = np.ceil((hi - lo) / vox).astype(int) + 1; b = 8; nb = -(-n // b); C = np.stack(np.meshgrid(*[np.arange(k) for k in nb], indexing='ij'), -1).reshape(-1, 3)
    d = f(lo + (C * b + (b - 1) / 2) * vox); act = abs(d) < .87 * b * vox * 1.35 + 2 * vox; G = np.repeat(np.repeat(np.repeat(np.where(act, np.nan, d).reshape(nb), b, 0), b, 1), b, 2)[:n[0], :n[1], :n[2]].astype(np.float32)
    I = np.argwhere(np.isnan(G)); v = np.empty(len(I))
    for i in range(0, len(I), 400000): v[i:i + 400000] = f(lo + I[i:i + 400000] * vox)
    G[tuple(I.T)] = v; S = G < 0; c = np.zeros(tuple(n - 1), np.int8)
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1): c += S[i:n[0] - 1 + i, j:n[1] - 1 + j, k:n[2] - 1 + k]
    A = np.argwhere((c > 0) & (c < 8)); idx = np.full(tuple(n - 1), -1, np.int32); idx[tuple(A.T)] = np.arange(len(A)); P = np.zeros((len(A), 3)); m = np.zeros(len(A)); cor = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    for a in cor:
        for ax in range(3):
            if a[ax]: continue
            e = list(a); e[ax] = 1; g0 = G[tuple((A + a).T)]; g1 = G[tuple((A + e).T)]; x = (g0 < 0) != (g1 < 0); t = g0[x] / (g0[x] - g1[x]); q = A[x] + np.array(a, float); q[:, ax] += t; P[x] += q; m[x] += 1
    P = lo + P / m[:, None] * vox; F = []
    for ax in range(3):
        o = [k for k in range(3) if k != ax]; s0 = [slice(1, n[k] - 1) for k in range(3)]; s1 = list(s0); s0[ax] = slice(0, n[ax] - 1); s1[ax] = slice(1, n[ax]); x = S[tuple(s0)] != S[tuple(s1)]; E = np.argwhere(x); org = np.array([1, 1, 1]); org[ax] = 0; E = E + org; ins = S[tuple(E.T)]
        u = np.eye(3, dtype=int)[o[0]]; w = np.eye(3, dtype=int)[o[1]]; q = np.stack([idx[tuple((E - u - w).T)], idx[tuple((E - w).T)], idx[tuple(E.T)], idx[tuple((E - u).T)]], 1); fl = ins if ax != 1 else ~ins; q[~fl] = q[~fl][:, ::-1]; F.append(q)
    Q = np.concatenate(F); Q = Q[(Q >= 0).all(1)]; return P, np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])


def clip_x(V, F, x0=0.0):
    """Keep the part with x >= x0, cutting triangles exactly."""
    V = V.copy(); V[abs(V[:, 0] - x0) < 1e-5, 0] = x0; s = V[:, 0] >= x0; k = s[F].sum(1); out = [F[k == 3]]; nv = [V]; n = len(V); cache = {}
    def cutv(a, b):
        nonlocal n
        key = (min(a, b), max(a, b))
        if key not in cache: t = (x0 - V[a, 0]) / (V[b, 0] - V[a, 0]); q = V[a] + t * (V[b] - V[a]); q[0] = x0; nv.append(q[None]); cache[key] = n; n += 1
        return cache[key]
    add = []
    for f in F[(k > 0) & (k < 3)]:
        i = [j for j in range(3) if s[f[j]]]
        if len(i) == 1: a, b, c = f[i[0]], f[(i[0] + 1) % 3], f[(i[0] + 2) % 3]; add.append([a, cutv(a, b), cutv(a, c)])
        else: o = [j for j in range(3) if not s[f[j]]][0]; a, b, c = f[o], f[(o + 1) % 3], f[(o + 2) % 3]; p, q = cutv(a, b), cutv(a, c); add += [[p, b, c], [p, c, q]]
    if add: out.append(np.array(add))
    V, F = np.concatenate(nv), np.concatenate(out); u, inv = np.unique(F, return_inverse=True); return V[u], inv.reshape(-1, 3)


def solid(f, lo, hi, vox, tris, sym=False, weight=None):
    """Mesh a solid down to about `tris` triangles. sym: only the x >= 0 half is made (mirror it afterwards); tris counts that half."""
    lo = np.array(lo, float)
    if sym: lo[0] = -2.5 * vox
    V, F = nets(f, lo, hi, vox); V = project(f, V, 2, vox)
    if sym: V, F = clip_x(V, F)
    ar = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1); F = F[ar > 1e-12]; w = weight(V) if weight else None
    V, F = fast.simplify(V, F, tris, vw=w)
    q = project(f, V, 2, .002)
    if sym: b = abs(V[:, 0]) < 1.5e-3; q[b, 0] = 0
    return q, F


def tri_view(front, side, top, r=.010):
    """Hard-surface block from three outlines: front (x, y), side (z, y), top (x, z); edges rounded by about r."""
    F = prism(front, 9, 0, 'z'); T = Sdf(lambda p: poly2(np.stack([p[..., 0], p[..., 2]], -1), top)); Sd = Sdf(lambda p: poly2(np.stack([p[..., 2], p[..., 1]], -1), side)); F = Sdf(lambda p: poly2(p[..., :2], front)); return F.both(Sd, r * 2.4).both(T, r * 2.4)


def sym2(half):
    """Mirror a list of (x, y) with x >= 0 (listed bottom to top) into a closed outline."""
    return [*half, *[(-x, y) for x, y in half[::-1] if x > 1e-6]]
