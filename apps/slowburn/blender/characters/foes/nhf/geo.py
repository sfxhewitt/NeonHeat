"""Mesh parts: plates that wrap the body, lofted cloth, lathes, sweeps, prisms and distance-field solids. Every part carries UVs in
metres, skin weights, a painter and (optionally) a function giving the true surface normal for baking."""
import numpy as np
from scipy.spatial import Delaunay
from . import rig, sdf as S, body

SW = [rig.B[n[:-2] + ('_r' if n.endswith('_l') else '_l')] if n[-2:] in ('_l', '_r') else rig.B[n] for n in rig.NAMES]


class Part:
    def __init__(s, name, V, F, UV, W, paint=None, kit=0, angle=45, dens=1.0, nrm=None, edge=None, skip=None, q=None, info=None):
        s.name, s.V, s.F, s.UV, s.W, s.paint, s.kit, s.angle, s.dens, s.nrm, s.edge = name, np.asarray(V, float), np.asarray(F, int), np.asarray(UV, float), np.asarray(W, float), paint, kit, angle, dens, nrm, edge
        s.skip = np.zeros(len(s.F), bool) if skip is None else skip; s.q = q; s.info = info or {}; s.src = None; s.seed = abs(hash_(name)) % 997

    def mirror(s, name=None, unique=False, kit=None):
        """The other side. Shares UV space (and paint) unless unique."""
        W = s.W.copy(); W[:, :22] = s.W[:, SW]; ex = s.info.get('swap')
        if ex: W[:, [b for a, b in ex]], W[:, [a for a, b in ex]] = s.W[:, [a for a, b in ex]], s.W[:, [b for a, b in ex]]
        p = Part(name or s.name + '_r', s.V * [-1, 1, 1], s.F[:, ::-1], s.UV, W, s.paint, s.kit if kit is None else kit, s.angle, s.dens, None, s.edge, s.skip.copy(), s.q, s.info)
        if unique: p.nrm = s.nrm; p.info = {**s.info, 'flip': True}
        else: p.src = s
        return p

    def move(s, M=None, t=None):
        R = np.eye(3) if M is None else np.asarray(M, float); t = np.zeros(3) if t is None else np.asarray(t, float); s.V = s.V @ R.T + t
        if s.nrm: g = s.nrm; s.nrm = lambda c: g(MovedCtx(c, R, t)) @ R.T
        if np.linalg.det(R) < 0: s.F = s.F[:, ::-1]
        return s


def hash_(t):
    h = 2166136261
    for c in t.encode(): h = (h ^ c) * 16777619 % 2 ** 32
    return h


class MovedCtx:
    def __init__(s, c, R, t): s.c, s.R, s.t = c, R, t
    def __getattr__(s, k): v = getattr(s.c, k); return (v - s.t) @ s.R if k == 'P' else v @ s.R if k == 'N0' else v


def _w(bone, V):
    if callable(bone): return bone(V)
    if isinstance(bone, np.ndarray): return bone
    return body.rigid(bone, len(V))


# ------------------------------------------------------------------ outlines
def area2(p): x, y = p[:, 0], p[:, 1]; return .5 * (x * np.roll(y, -1) - np.roll(x, -1) * y).sum()
def ccw(p): p = np.asarray(p, float); return p if area2(p) > 0 else p[::-1]


def offset_poly(p, d, lim=2.5):
    """Inset (d>0) a CCW polygon with mitred corners."""
    e = np.roll(p, -1, 0) - p; e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-12); n = np.stack([-e[:, 1], e[:, 0]], 1); m = np.roll(n, 1, 0); b = n + m; k = 2 / np.maximum((b * b).sum(1), 4 / lim ** 2 / 1.0 if False else .32); return p + b * (k * d)[:, None]


def soften(p, r, n=2, only=None):
    """Round (n>1) or cut (n=1) the corners of a polygon by length r (scalar or per corner)."""
    p = np.asarray(p, float); k = len(p); r = np.broadcast_to(np.asarray(r, float), k); out = []
    for i in range(k):
        a, b, c = p[i - 1], p[i], p[(i + 1) % k]; la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b); q = min(r[i], .48 * la, .48 * lc)
        if q < 1e-5 or (only is not None and i not in only): out.append(b); continue
        s, t = b + (a - b) / la * q, b + (c - b) / lc * q
        for j in range(n + 1): u = j / n; out.append((1 - u) ** 2 * s + 2 * u * (1 - u) * b + u * u * t)
    return np.array(out)


def inside(p, q): return S.poly2(q, p) < 0


def densify(p, gu, gv):
    out = []
    for i in range(len(p)):
        a, b = p[i], p[(i + 1) % len(p)]; n = max(1, int(np.ceil(np.hypot((b[0] - a[0]) / gu, (b[1] - a[1]) / gv) - .05))); out += [a + (b - a) * j / n for j in range(n)]
    return np.array(out)


# ------------------------------------------------------------------ plates
def slab(name, f, outline, bone, top=0.0, thick=.006, cham=.003, grid=(.06, .08), creases=(), back=False, paint=None, kit=0, dens=1.0, angle=50, rim=None, soft=True, **kw):
    """A plate: polygon `outline` in the (u, v) chart of f(u, v, h) -> xyz, outer face at height top(u, v), with chamfered rim.
    creases: polylines in (u, v) that must get vertices (ridges). rim: extra inward lip height (>0 makes the edge roll)."""
    o = ccw(outline); T = top if callable(top) else (lambda u, v: np.full(np.shape(u), float(top))); gu, gv = grid; o = densify(o, gu, gv)
    for it in range(6):
        i = offset_poly(o, cham); bb0, bb1 = i.min(0), i.max(0); nu, nv = max(1, round((bb1[0] - bb0[0]) / gu)), max(1, round((bb1[1] - bb0[1]) / gv)); U, Vv = np.meshgrid(np.linspace(bb0[0], bb1[0], nu + 1), np.linspace(bb0[1], bb1[1], nv + 1)); g = np.stack([U.ravel(), Vv.ravel()], 1); d = S.poly2(g / [gu, gv], i / [gu, gv]); g = g[d < -.38]
        cr = [densify_line(np.asarray(c, float), gu, gv) for c in creases]
        if cr: c = np.concatenate(cr); c = c[S.poly2(c, i) < -.002]; g = np.concatenate([c, g[np.min(np.linalg.norm((g[:, None] - c[None]) / [gu, gv], axis=-1), 1) > .45]]) if len(g) and len(c) else (c if len(c) else g)
        pts = np.concatenate([i, g]); sc = np.array([1 / gu, 1 / gv]); D = Delaunay(pts * sc + np.random.RandomState(1).rand(len(pts), 2) * 1e-7).simplices; c = pts[D].mean(1); tri = D[inside(i, c)]
        ar = np.cross(np.append(pts[tri[:, 1]] - pts[tri[:, 0]], np.zeros((len(tri), 1)), 1), np.append(pts[tri[:, 2]] - pts[tri[:, 0]], np.zeros((len(tri), 1)), 1))[:, 2]; tri = tri[abs(ar) > 1e-9]; ar = ar[abs(ar) > 1e-9]; tri[ar < 0] = tri[ar < 0][:, ::-1]
        E = {tuple(sorted(e)) for t in tri for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0]))}; n = len(i); miss = [k for k in range(n) if (min(k, (k + 1) % n), max(k, (k + 1) % n)) not in E]
        if not miss: break
        o2 = []
        for k in range(n):
            o2.append(o[k])
            if k in miss: o2.append((o[k] + o[(k + 1) % n]) / 2)
        o = np.array(o2)
    n = len(i); m = len(pts); out = offset_poly(o, -thick); r = np.arange(n); s = (r + 1) % n
    tf = T(pts[:, 0], pts[:, 1]); to = T(o[:, 0], o[:, 1]); V = np.concatenate([f(pts[:, 0], pts[:, 1], tf), f(o[:, 0], o[:, 1], to - cham), f(o[:, 0], o[:, 1], to - thick)]); UV = np.concatenate([pts, o, out])
    F = [tri, np.stack([r, r + m, s + m], 1), np.stack([r, s + m, s], 1), np.stack([r + m, r + m + n, s + m + n], 1), np.stack([r + m, s + m + n, s + m], 1)]; skip = [np.zeros(len(x), bool) for x in F]
    if back: V = np.concatenate([V, f(pts[:, 0], pts[:, 1], tf - thick)]); UV = np.concatenate([UV, pts]); k = m + 2 * n; b = tri[:, ::-1].copy(); b = np.where(b < n, b + m + n, b + k); F.insert(0, b); skip.insert(0, np.ones(len(b), bool)); V[k:k + n] = V[m + n:m + 2 * n]
    F = np.concatenate(F); c0 = pts.mean(0) if inside(i, pts.mean(0)[None])[0] else pts[tri[0]].mean(0); h = float(T(c0[0], c0[1])); up = f(c0[0], c0[1], h + .002) - f(c0[0], c0[1], h); t = F[skip_len(skip, back)]; fn = np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])
    if (fn * np.ravel(up)).sum() < 0: F = F[:, ::-1]
    e = lambda c: S.poly2(np.stack([c.u, c.v], -1), o)
    def nrm(c):
        q = .0012; ed = -e(c); m = ed > cham * .9; n = c.N0.copy()
        if m.any():
            u, v = c.u[m], c.v[m]; a = f(u + q, v, T(u + q, v)) - f(u - q, v, T(u - q, v)); b = f(u, v + q, T(u, v + q)) - f(u, v - q, T(u, v - q)); g = np.cross(a, b); g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12); g *= np.sign((g * c.N0[m]).sum(1, keepdims=True)); t = np.clip((ed[m] - cham) / (cham * 1.2), 0, 1)[:, None]; g = c.N0[m] * (1 - t) + g * t; n[m] = g / np.linalg.norm(g, axis=1, keepdims=True)
        return n
    return Part(name, V, F, UV, _w(bone, V), paint, kit, angle, dens, nrm, e, np.concatenate(skip), info={'outline': o, 'cham': cham, **kw})


def skip_len(skip, back): return len(skip[0]) if back else 0
def densify_line(c, gu, gv):
    out = [c[0]]
    for a, b in zip(c[:-1], c[1:]): n = max(1, int(np.ceil(np.hypot((b[0] - a[0]) / gu, (b[1] - a[1]) / gv)))); out += [a + (b - a) * j / n for j in range(1, n + 1)]
    return np.array(out)


def on(wrap, a0=0.0, l0=None, twist=0.0):
    """Chart over a body wrap: u = metres around from angle a0 (at the radius of level l0), v = the lengthwise coordinate."""
    r = float(np.mean(wrap.rad(np.arange(0, 360, 15.0), l0 if l0 is not None else wrap.l.mean()))); k = 180 / np.pi / r
    f = lambda u, v, h: wrap.P(a0 + np.asarray(u) * k, v, h); f.k = k; f.r = r; return f


def ang(f, poly): p = np.array(poly, float); p[:, 0] /= f.k; return p
def flat(M=None, t=(0, 0, 0)):
    """Plane chart: u -> +X, v -> +Y, h -> +Z, then rotation M and offset t."""
    R = np.eye(3) if M is None else np.asarray(M, float); t = np.asarray(t, float); return lambda u, v, h: np.stack(np.broadcast_arrays(np.asarray(u, float), v, h), -1) @ R.T + t
def curved(R_, M=None, t=(0, 0, 0)):
    """Plane chart bent around a cylinder of radius R_ parallel to v (centre behind the plate)."""
    R = np.eye(3) if M is None else np.asarray(M, float); t = np.asarray(t, float)
    return lambda u, v, h: np.stack(np.broadcast_arrays((R_ + np.asarray(h)) * np.sin(np.asarray(u) / R_), np.asarray(v, float), (R_ + np.asarray(h)) * np.cos(np.asarray(u) / R_) - R_), -1) @ R.T + t
def dome(Ru, Rv, M=None, t=(0, 0, 0)):
    """Doubly curved chart (barrel): u around radius Ru, v around radius Rv."""
    R = np.eye(3) if M is None else np.asarray(M, float); t = np.asarray(t, float)
    def f(u, v, h):
        u, v, h = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(h, float)); a, b = u / Ru, v / Rv; n = np.stack([np.sin(a) * np.cos(b), np.sin(b), np.cos(a) * np.cos(b)], -1)
        c = np.stack([Ru * np.sin(a) * (1 - (1 - np.cos(b)) * .6), Rv * np.sin(b), Ru * (np.cos(a) - 1) + Rv * (np.cos(b) - 1)], -1); return (c + n * h[..., None]) @ R.T + t
    return f


# ------------------------------------------------------------------ grids: cloth tubes, sheets
def grid(name, G, bone, paint=None, closed=True, kit=0, dens=1.0, angle=70, uv=None, nrm=None, q=None, flip=False, **kw):
    """Quad grid G[rows, cols, 3]. closed: last column repeats the first (its own UV column)."""
    G = np.asarray(G, float); nr, nc = G.shape[:2]
    if uv is None:
        du = np.linalg.norm(np.diff(G, axis=1), axis=-1).mean(0); dv = np.linalg.norm(np.diff(G, axis=0), axis=-1).mean(1); u = np.append(0, np.cumsum(du)); v = np.append(0, np.cumsum(dv)); uv = np.stack(np.broadcast_arrays(u[None, :], v[:, None]), -1)
    i = np.arange(nr * nc).reshape(nr, nc); a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel(); V = G.reshape(-1, 3); s = np.linalg.norm(V[a] - V[c], axis=1) <= np.linalg.norm(V[b] - V[d], axis=1)
    F = np.concatenate([np.stack([a, b, c], 1)[s], np.stack([a, c, d], 1)[s], np.stack([a, b, d], 1)[~s], np.stack([b, c, d], 1)[~s]])
    ar = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1); F = F[ar > 1e-10]
    if flip: F = F[:, ::-1]
    return Part(name, V, F, uv.reshape(-1, 2), _w(bone, V), paint, kit, angle, dens, nrm, kw.pop('edge', None), q=None if q is None else np.asarray(q, float).reshape(len(V), -1), info=kw)


class Table:
    """High-resolution surface table T[rows, cols, 3] over (s, t) in 0..1; periodic in s. Gives low-poly samples and true normals."""

    def __init__(s, T): s.T = np.asarray(T, float); s.nr, s.nc = s.T.shape[:2]; s._n = None

    def at(s, a, t, A=None):
        A = s.T if A is None else A; a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float)); x = (a % 1.0) * s.nc; y = np.clip(t, 0, 1) * (s.nr - 1); i = np.floor(x).astype(int); j = np.minimum(np.floor(y).astype(int), s.nr - 2); fx, fy = (x - i)[..., None], (y - j)[..., None]; i0, i1 = i % s.nc, (i + 1) % s.nc
        return (A[j, i0] * (1 - fx) + A[j, i1] * fx) * (1 - fy) + (A[j + 1, i0] * (1 - fx) + A[j + 1, i1] * fx) * fy

    @property
    def normals(s):
        if s._n is None:
            du = np.roll(s.T, -1, 1) - np.roll(s.T, 1, 1); dv = np.gradient(s.T, axis=0); n = np.cross(du, dv); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12)
            c = s.T.mean(1, keepdims=True)
            if ((s.T - c) * n).sum() < 0: n = -n
            s._n = n
        return s._n

    def normal(s, a, t): n = s.at(a, t, s.normals); return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)


def cloth(name, tab, na, ts, bone, paint=None, hem=(0, 0), lip=.012, a0=.5, kit=0, dens=1.0, **kw):
    """Low-poly tube over a Table. ts: list of t rows. hem: cloth thickness turned in at the start/end (0 = open edge)."""
    A = a0 + np.arange(na + 1) / na; ts = np.asarray(ts, float); G = tab.at(A[None, :], ts[:, None]); N = tab.normal(A[None, :], ts[:, None]); Q = np.stack(np.broadcast_arrays(A[None, :], ts[:, None]), -1); rows, qs = [G], [Q]
    for e, h in enumerate(hem):
        if not h: continue
        r = 0 if e == 0 else -1; ax = G[r] - G[1 if e == 0 else -2]; ax = ax / np.maximum(np.linalg.norm(ax, axis=-1, keepdims=True), 1e-9); inn = [(G[r] - N[r] * h * .85 + ax * h * .1)[None], (G[r] - N[r] * h - ax * lip)[None]]
        if e == 0: rows = [inn[1], inn[0]] + rows; qs = [Q[:1], Q[:1]] + qs
        else: rows += inn; qs += [Q[-1:], Q[-1:]]
    G = np.concatenate(rows); Q = np.concatenate(qs); n0 = 2 if hem[0] else 0; n1 = len(G) - (2 if hem[1] else 0)
    lipmask = np.ones(G.shape[:2]); lipmask[n0:n1] = 0; Q = np.concatenate([Q, lipmask[..., None]], -1)
    def nrm(c): n = tab.normal(c.q[:, 0], c.q[:, 1]); k = np.clip(c.q[:, 2:3] * 1.5, 0, 1); n = n * (1 - k) + c.N0 * k; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    p = grid(name, G, bone, paint, kit=kit, dens=dens, nrm=nrm, q=Q, **kw); f = p.F[0]; nn = np.cross(p.V[p.F[:, 1]] - p.V[p.F[:, 0]], p.V[p.F[:, 2]] - p.V[p.F[:, 0]]); nt = tab.normal(p.q[p.F, 0].mean(1), p.q[p.F, 1].mean(1)); k = p.q[p.F, 2].max(1) == 0
    if (nn * nt)[k].sum() < 0: p.F = p.F[:, ::-1]
    return p


# ------------------------------------------------------------------ lathes, sweeps
def lathe(name, prof, bone, seg=12, M=None, t=(0, 0, 0), arc=360.0, a0=0.0, paint=None, kit=0, dens=1.0, angle=38, cap=True, **kw):
    """Revolve profile [(r, z)...] about local +Z (z up the axis), then rotation M and offset t. Zero radii close the ends."""
    p = np.array(prof, float); A = np.radians(a0 + np.arange(seg + 1) * arc / seg); c, s = np.cos(A), np.sin(A); G = np.stack([p[:, :1] * c, p[:, :1] * s, np.repeat(p[:, 1:], seg + 1, 1)], -1); L = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))); rm = max(p[:, 0].max() * .7, 1e-3)
    uv = np.stack(np.broadcast_arrays((A - A[0])[None, :] * rm, L[:, None]), -1); R = np.eye(3) if M is None else np.asarray(M, float); G = G @ R.T + np.asarray(t, float)
    # discs map better as discs: rows from the axis outwards on a flat cap get a polar chart
    pt = grid(name, G, bone, paint, kit=kit, dens=dens, angle=angle, uv=uv, q=np.stack(np.broadcast_arrays(np.degrees(A)[None, :], L[:, None], p[:, :1]), -1), prof=p, **kw)
    fc = pt.V[pt.F].mean(1) - np.asarray(t, float); ax = R[:, 2]; rad = fc - (fc @ ax)[:, None] * ax; n = np.cross(pt.V[pt.F[:, 1]] - pt.V[pt.F[:, 0]], pt.V[pt.F[:, 2]] - pt.V[pt.F[:, 0]])
    d = np.diff(p, axis=0); sgn = np.sign(sum((d[i, 1] * (p[i, 0] + p[i + 1, 0])) for i in range(len(d))) or 1.0); want = (n * rad).sum()
    if want * 1.0 < 0 and sgn > 0 or want < 0: pt.F = pt.F[:, ::-1]
    turn = [L[i] for i in range(1, len(p) - 1) if abs(np.degrees(np.arctan2(*(d[i][::-1])) - np.arctan2(*(d[i - 1][::-1])))) > 25]
    if turn: tt = np.array(turn); pt.edge = lambda c: -np.min(abs(c.q[:, 1:2] - tt[None]), 1)
    return pt


def frames(path, up=(0, 1, 0), closed=False):
    p = np.asarray(path, float); d = np.gradient(p, axis=0) if not closed else np.roll(p, -1, 0) - np.roll(p, 1, 0); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-12); up = np.asarray(up, float)
    if up.ndim == 1:
        u = up - d[0] * (up @ d[0]); u = u / np.linalg.norm(u) if np.linalg.norm(u) > 1e-3 else np.cross(d[0], [1, 0, .01]); us = []
        for k in range(len(p)): u = u - d[k] * (u @ d[k]); u = u / np.linalg.norm(u); us.append(u)
        us = np.array(us)
    else: us = up - d * (up * d).sum(1, keepdims=True); us /= np.maximum(np.linalg.norm(us, axis=1, keepdims=True), 1e-12)
    return d, us, np.cross(d, us)


def smooth_path(p, n):
    from scipy.interpolate import CubicSpline
    p = np.asarray(p, float); t = np.append(0, np.cumsum(np.maximum(np.linalg.norm(np.diff(p, axis=0), axis=1), 1e-6))); return CubicSpline(t, p)(np.linspace(0, t[-1], n))


def sweep(name, path, sec, bone, up=(0, 1, 0), paint=None, kit=0, dens=1.0, angle=50, caps=True, scale=None, **kw):
    """Sweep a closed section [(side, up)...] (or a radius, giving a round tube) along a path."""
    p = np.asarray(path, float); d, u, w = frames(p, up)
    if np.isscalar(sec): k = kw.pop('sides', 6); a = np.arange(k) * 2 * np.pi / k; sec = np.stack([np.cos(a), np.sin(a)], 1) * sec
    q = np.asarray(sec, float); q = np.concatenate([q, q[:1]]); sc = np.ones(len(p)) if scale is None else np.asarray(scale, float); G = p[:, None] + (w[:, None] * q[None, :, :1] + u[:, None] * q[None, :, 1:]) * sc[:, None, None]
    pt = grid(name, G, bone, paint, kit=kit, dens=dens, angle=angle, **kw); c = p[np.minimum(np.arange(len(p)), len(p) - 1)]
    fc = pt.F // len(q); cen = p[fc].mean(1); n = np.cross(pt.V[pt.F[:, 1]] - pt.V[pt.F[:, 0]], pt.V[pt.F[:, 2]] - pt.V[pt.F[:, 0]])
    if (n * (pt.V[pt.F].mean(1) - cen)).sum() < 0: pt.F = pt.F[:, ::-1]
    if caps:
        n0 = len(pt.V); m = len(q) - 1; L = pt.UV[:, 1].max(); V = [pt.V]; UV = [pt.UV]; F = [pt.F]
        for e, r in enumerate((0, len(p) - 1)):
            ring = G[r, :m]; V.append(ring); UV.append(q[:m] + [q[:, 0].max() + .0, L + .004 + abs(q[:, 1]).max() if e else -.004 - abs(q[:, 1]).max()]); t = np.array([[0, i, i + 1] for i in range(1, m - 1)]) + n0; nn = np.cross(ring[1] - ring[0], ring[2] - ring[0]); s = (nn @ d[r]) * (1 if e else -1); F.append(t if s > 0 else t[:, ::-1]); n0 += m
        pt.V, pt.UV, pt.F = np.concatenate(V), np.concatenate(UV), np.concatenate(F); pt.W = _w(bone, pt.V); pt.skip = np.zeros(len(pt.F), bool)
    return pt


# ------------------------------------------------------------------ distance-field solids
def charts(V, F, maxdev=58, minarea=.03):
    """Split a mesh into nearly flat charts and project each along its mean normal: per-corner UVs in metres."""
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); A = np.linalg.norm(fn, axis=1); fn /= np.maximum(A, 1e-15)[:, None]; A = A / 2; C = [fn[np.argmax(A)]]
    while len(C) < 14:
        d = (fn @ np.array(C).T).max(1); j = np.argmin(d - 0 * A)
        if np.degrees(np.arccos(np.clip(np.percentile(d, 2), -1, 1))) < maxdev: break
        C.append(fn[j])
    C = np.array(C)
    for _ in range(12):
        l = (fn @ C.T).argmax(1)
        for k in range(len(C)):
            if (l == k).any(): c = (fn[l == k] * A[l == k, None]).sum(0); C[k] = c / max(np.linalg.norm(c), 1e-12)
    l = (fn @ C.T).argmax(1); ed = {}
    for i, f in enumerate(F):
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])): ed.setdefault((min(a, b), max(a, b)), []).append(i)
    nb = [[] for _ in F]
    for (a, b), fs in ed.items():
        for x in fs:
            for y in fs:
                if x != y: nb[x].append((y, np.linalg.norm(V[a] - V[b])))
    def comps():
        c = np.full(len(F), -1); n = 0
        for i in range(len(F)):
            if c[i] >= 0: continue
            st = [i]; c[i] = n
            while st:
                x = st.pop()
                for y, _ in nb[x]:
                    if c[y] < 0 and l[y] == l[x]: c[y] = n; st.append(y)
            n += 1
        return c, n
    tot = A.sum()
    for _ in range(12):
        # smooth borders, then fold small islands into a neighbour
        for i in range(len(F)):
            v = {}
            for y, w in nb[i]: v[l[y]] = v.get(l[y], 0) + w
            if v:
                k = max(v, key=v.get)
                if k != l[i] and v[k] > .6 * sum(w for _, w in nb[i]) and fn[i] @ C[k] > .25: l[i] = k
        c, n = comps(); ar = np.bincount(c, A, n); ch = False
        for k in np.argsort(ar):
            if ar[k] > minarea * tot: break
            m = np.where(c == k)[0]; v = {}; mn = (fn[m] * A[m, None]).sum(0); mn /= max(np.linalg.norm(mn), 1e-12)
            for i in m:
                for y, w in nb[i]:
                    if c[y] != k: v[l[y]] = v.get(l[y], 0) + w * max(.02, mn @ C[l[y]])
            v = {q: w for q, w in v.items() if mn @ C[q] > .05}
            if v: l[m] = max(v, key=v.get); ch = True; break
        if not ch: break
    c, n = comps(); UV = np.zeros((len(F), 3, 2))
    for k in range(n):
        m = c == k; d = (fn[m] * A[m, None]).sum(0); d = d / np.linalg.norm(d) if np.linalg.norm(d) > 1e-10 else np.array([0, 0, 1.0]); up = np.array([0, 1.0, 0]) if abs(d[1]) < .85 else np.array([0, 0, -np.sign(d[1])]); r = np.cross(up, d); r /= np.linalg.norm(r); u = np.cross(d, r); UV[m] = np.stack([V[F[m]] @ r, V[F[m]] @ u], -1) + [k * 10.0, 0]
    return UV, c


def solid(name, f, lo, hi, bone, vox=.003, tris=600, sym=False, share=True, paint=None, kit=0, dens=1.0, angle=180, maxdev=58, weight=None, eps=6e-4, econ=.004, **kw):
    """Distance-field solid as a Part. sym: build the +X half and mirror (share: both halves use the same texels)."""
    V, F = S.solid(f, lo, hi, vox, tris // 2 if sym else tris, sym, weight); hv, hf = V, F
    if sym and not share: n = len(V); ax = abs(V[:, 0]) < 1e-9; mp = np.where(ax, np.arange(n), 0); k = np.cumsum(~ax) - 1 + n; mp = np.where(ax, np.arange(n), k); V = np.concatenate([V, V[~ax] * [-1, 1, 1]]); F = np.concatenate([F, mp[F][:, ::-1]])
    UV, c = charts(V, F, maxdev); key = np.stack([F.ravel(), np.repeat(c, 3)], 1); u, ix, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); V2 = V[u[:, 0]]; UV2 = UV.reshape(-1, 2)[ix]; F2 = inv.reshape(-1, 3)
    def nrm(c): q = S.project(f, c.P, 3); c.hit = q; g = S.grad(f, q, eps); return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
    def edge(c):
        q = getattr(c, 'hit', c.P); e = econ; k = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1.0]]) * e; lap = sum(f(q + d) for d in k) / (6 * e) - f(q) / e; return lap  # >0 convex, <0 concave
    pt = Part(name, V2, F2, UV2, _w(bone, V2), paint, kit, angle, dens, nrm, edge, info={'sdf': f, 'lap': True, **kw})
    if sym and share: pt.info['half'] = True
    return pt
