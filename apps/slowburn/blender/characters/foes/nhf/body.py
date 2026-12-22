"""Body surfaces measured from the CC0 mannequin: smooth convex wraps of torso, leg and arm that garments and plates are built on,
and skin weights looked up on its surface. Angles in degrees. Torso and leg: 0 = front (+Z), 90 = the character's left (+X).
Arm (left, T-pose): 0 = up (+Y), 90 = front (+Z), 180 = down, 270 = back; the lengthwise coordinate is x."""
import os
import numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates
from scipy.spatial import ConvexHull
from . import fast, rig

_g = rig.Glb(rig.CHARS + '/mannequin.glb')
_dom = np.array(rig.NAMES)[_g.J[np.arange(len(_g.P)), _g.W.argmax(1)]]
_W = np.zeros((len(_g.P), 22)); np.add.at(_W, (np.repeat(np.arange(len(_g.P)), 4), _g.J.ravel()), _g.W.ravel())


def _faces(names, keep=None):
    ok = np.isin(_dom, names); f = _g.F[ok[_g.F].all(1)]
    if keep is not None: f = f[keep(_g.P[f].mean(1))]
    return f


class Wrap:
    """Closed surface S(angle, l) around an axis: centre c(l) and radius table r[l, angle]."""

    def __init__(s, l, c, r, e1, e2):
        s.l, s.c, s.r, s.e1, s.e2 = np.asarray(l, float), np.asarray(c, float), np.asarray(r, float), np.asarray(e1, float), np.asarray(e2, float); s.na = s.r.shape[1]

    def centre(s, l):  # the axis coordinate runs on past the ends of the table
        return np.stack([np.asarray(l, float) if np.allclose(s.c[:, k], s.l) else np.interp(l, s.l, s.c[:, k]) for k in range(3)], -1)

    def rad(s, a, l):
        a, l = np.broadcast_arrays(np.asarray(a, float), np.asarray(l, float)); i = np.interp(l, s.l, np.arange(len(s.l))); j = (a / 360.0 % 1.0) * s.na
        R = np.concatenate([s.r[:, -4:], s.r, s.r[:, :4]], 1); return map_coordinates(R, [i.ravel(), j.ravel() + 4], order=1 if len(s.l) < 4 else 3, mode='nearest').reshape(a.shape)

    def S(s, a, l, h=0.0):
        a, l = np.broadcast_arrays(np.asarray(a, float), np.asarray(l, float)); q = np.radians(a); d = np.cos(q)[..., None] * s.e1 + np.sin(q)[..., None] * s.e2
        return s.centre(l) + (s.rad(a, l) + h)[..., None] * d

    def N(s, a, l):
        da, dl = 2.0, .008; a, l = np.broadcast_arrays(np.asarray(a, float), np.asarray(l, float)); u = s.S(a + da, l) - s.S(a - da, l); v = s.S(a, l + dl) - s.S(a, l - dl)
        n = np.cross(u, v); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12); q = np.radians(a); d = np.cos(q)[..., None] * s.e1 + np.sin(q)[..., None] * s.e2
        return n * np.sign((n * d).sum(-1, keepdims=True))

    def P(s, a, l, h=0.0): return s.S(a, l) + s.N(a, l) * np.asarray(h, float)[..., None]

    def mod(s, f):
        """New surface with radius f(a_deg grid, l grid, r) -> r."""
        A, Lg = np.meshgrid(np.arange(s.na) * 360.0 / s.na, s.l); return Wrap(s.l, s.c, f(A, Lg, s.r), s.e1, s.e2)

    def resample(s, l): l = np.asarray(l, float); A, Lg = np.meshgrid(np.arange(s.na) * 360.0 / s.na, l); return Wrap(l, s.centre(l), s.rad(A, Lg), s.e1, s.e2)


def _wrap(F, ls, cen, e1, e2, na=96, sm=(1.5, 1.2)):
    bv = fast.Bvh(_g.P, F); ang = np.radians(np.arange(na) * 360 / na); D = np.cos(ang)[:, None] * e1 + np.sin(ang)[:, None] * e2; R = np.zeros((len(ls), na)); C = np.zeros((len(ls), 3))
    for i, l in enumerate(ls):
        c = np.asarray(cen(l), float)
        for _ in range(2):
            t, r = bv.farthest(np.tile(c, (na, 1)), D, .4); ok = t >= 0
            if ok.sum() < 6: break
            p = c + D[ok] * r[ok, None]; x, y = (p - c) @ e1, (p - c) @ e2; mv = e1 * (x.max() + x.min()) / 2 + e2 * (y.max() + y.min()) / 2
            if abs(mv).max() < 1e-4: break
            c = c + mv
        if ok.sum() < 6: R[i] = np.nan; C[i] = c; continue
        q = np.stack([x, y], 1); h = q[ConvexHull(q).vertices]; rr = np.full(na, 1e9); hn = np.roll(h, -1, 0) - h; n2 = np.stack([hn[:, 1], -hn[:, 0]], 1); n2 /= np.linalg.norm(n2, axis=1, keepdims=True); off = (n2 * h).sum(1)
        dd = np.stack([np.cos(ang), np.sin(ang)], 1) @ n2.T; rr = np.where(dd > 1e-6, off / np.maximum(dd, 1e-6), 1e9).min(1); R[i] = rr; C[i] = c
    ok = ~np.isnan(R[:, 0])
    for k in range(na): R[:, k] = np.interp(ls, ls[ok], R[ok, k])
    for k in range(3): C[:, k] = np.interp(ls, ls[ok], C[ok, k])
    R = gaussian_filter1d(gaussian_filter1d(R, sm[1], axis=1, mode='wrap'), sm[0], axis=0, mode='nearest'); C = gaussian_filter1d(C, sm[0], axis=0, mode='nearest'); C[:, int(np.argmin(abs(e1) + abs(e2)))] = ls; return Wrap(ls, C, R, e1, e2)


X, Y, Z = np.eye(3)
_T = ['hips', 'spine1', 'spine2', 'spine3', 'neck', 'clav_l', 'clav_r']
_cache = '/tmp/nh/foes/lib/wraps_%d.npz' % int(os.path.getmtime(rig.CHARS + '/mannequin.glb'))
_c = np.load(_cache) if os.path.exists(_cache) else None


def _get(name, make):
    if _c is not None: return Wrap(_c[name + 'l'], _c[name + 'c'], _c[name + 'r'], _c[name + 'e1'], _c[name + 'e2'])
    return make()


torso = _get('torso', lambda: _wrap(np.concatenate([_faces(_T), _faces(['thigh_l', 'thigh_r'], lambda c: c[:, 1] > .74)]), np.linspace(.78, 1.54, 77), lambda y: [0, y, -.01], Z, X))
leg = _get('leg', lambda: _wrap(_faces(['thigh_l', 'calf_l', 'foot_l']), np.linspace(.07, .98, 92), lambda y: [.089, y, -.01], Z, X))
arm = _get('arm', lambda: _wrap(_faces(['uarm_l', 'farm_l', 'hand_l']), np.linspace(.16, .78, 63), lambda x: [x, 1.4408, -.066], Y, Z))
if _c is None: np.savez(_cache, **{n + k: getattr(w, k) for n, w in (('torso', torso), ('leg', leg), ('arm', arm)) for k in ('l', 'c', 'r', 'e1', 'e2')})
_bv = fast.Bvh(_g.P, _g.F)
_bones = {}


def weights(P, only=None, smooth=None, F=None):
    """(n,22) weights from the nearest point of the mannequin. only: restrict to these bones' faces."""
    if only is None: bv, F0 = _bv, _g.F
    else:
        k = tuple(only)
        if k not in _bones: f = _faces(list(k)); _bones[k] = (fast.Bvh(_g.P, f), f)
        bv, F0 = _bones[k]
    t, uv, _ = bv.nearest(P); f = F0[t]; w = _W[f[:, 0]] * (1 - uv.sum(1))[:, None] + _W[f[:, 1]] * uv[:, :1] + _W[f[:, 2]] * uv[:, 1:]
    if smooth and F is not None: w = relax(w, F, smooth, P)
    return w


def relax(w, F, it, P=None):
    """Laplacian smoothing of per-vertex data over mesh edges (vertices at the same position count as one)."""
    n = len(w)
    if P is not None: _, inv = np.unique(np.round(P, 5), axis=0, return_inverse=True); inv = inv.ravel()
    else: inv = np.arange(n)
    m = inv.max() + 1; x = np.zeros((m, w.shape[1])); c = np.zeros(m); np.add.at(x, inv, w); np.add.at(c, inv, 1); x /= c[:, None]; G = inv[F]; e = np.unique(np.sort(np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 0]]]), 1), axis=0); e = e[e[:, 0] != e[:, 1]]
    d = np.zeros(m); np.add.at(d, e.ravel(), 1); d = np.maximum(d, 1)
    for _ in range(it): s = np.zeros_like(x); np.add.at(s, e[:, 0], x[e[:, 1]]); np.add.at(s, e[:, 1], x[e[:, 0]]); x = .5 * x + .5 * s / d[:, None]
    return x[inv]


def rigid(bone, n):
    w = np.zeros((n, 22))
    if isinstance(bone, dict):
        for k, v in bone.items(): w[:, rig.B[k]] = v
    else: w[:, rig.B[bone]] = 1
    return w
