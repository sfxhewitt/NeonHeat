"""A Part is one garment or piece of kit on its way from idea to GLB.

Everything lives in the character's DESIGN POSE (runtime axes). At export the vertices are skinned backwards into the
T-pose, so what you see while modelling is exactly what the game shows in that pose.

    V, F      low-poly (quads, -1 padded)          W      dense weights (verts, bones), or None until weighted
    zone      material zone per face               isl    UV island id per face
    HV, HF    high-poly that shares F's topology (subdivided `levels` times), or None for hard parts
    Q         design-space position per low vertex: the un-wrinkled shape, where seams and prints are drawn
    density   texel density relative to the coat   share  name of a part whose UVs this one reuses (mirrored twin)
"""
from dataclasses import dataclass, field

import numpy as np

from . import mesh as M


@dataclass
class Part:
    name: str
    V: np.ndarray
    F: np.ndarray
    zone: object = 0
    W: np.ndarray = None
    isl: object = 0
    HV: np.ndarray = None
    levels: int = 0
    Q: np.ndarray = None
    density: float = 1.0
    share: str = None
    N: np.ndarray = None            # custom vertex normals (hard parts: weighted by face area)
    HN: np.ndarray = None           # custom normals for the high-poly
    tag: dict = field(default_factory=dict)   # any per-vertex data the painter wants (interpolated)
    curved: bool = False            # no HV given: the high-poly is the smooth (Catmull-Clark) version of the low-poly
    split: object = None            # per-face smoothing group: faces of different groups never share a normal

    def __post_init__(self):
        self.F = np.asarray(self.F)
        if self.F.shape[1] == 3:
            self.F = np.concatenate([self.F, np.full((len(self.F), 1), -1)], 1)
        n = len(self.F)
        self.zone = np.full(n, self.zone) if np.ndim(self.zone) == 0 else np.asarray(self.zone)
        self.isl = np.full(n, self.isl) if np.ndim(self.isl) == 0 else np.asarray(self.isl)
        if self.Q is None:
            self.Q = self.V.copy()

    def high(self):
        """(positions, faces, parent low face, split-corner matrix) of the high-poly."""
        S, F, par = M.subdivide(self.F, len(self.V), self.levels)
        if self.HV is not None:
            V = self.HV
        elif self.curved and self.levels:
            V = M.catmull_clark(self.F, len(self.V), self.levels)[0] @ self.V
        else:
            V = S @ self.V
        return V, F, par, S

    def tri_count(self):
        return int(np.sum(np.where(self.F[:, 3] < 0, 1, 2)))


def mirrored(p, name, bone_map, share=True):
    """Twin across x = 0. bone_map: index array, bone i of the twin takes the weight of bone_map[i]."""
    mx = np.array([-1.0, 1, 1])
    q = Part(name, p.V * mx, M.flip(p.F), p.zone.copy(), None if p.W is None else p.W[:, bone_map], p.isl.copy(),
             None if p.HV is None else p.HV * mx, p.levels, p.Q * mx, p.density, p.name if share else None,
             None if p.N is None else p.N * mx, None if p.HN is None else p.HN * mx, dict(p.tag), p.curved, p.split)
    return q


def merged(name, parts, **kw):
    """Join parts that have the same settings into one (hard kit pieces). Island ids are kept apart."""
    V, F, off = M.merge(*[(p.V, p.F) for p in parts])
    isl, b = [], 0
    for p in parts:
        u, i = np.unique(p.isl, return_inverse=True)
        isl.append(i + b)
        b += len(u)
    W = np.concatenate([p.W for p in parts]) if all(p.W is not None for p in parts) else None
    N = np.concatenate([p.N if p.N is not None else M.normals(p.V, p.F) for p in parts])
    tags = {}
    for k in set().union(*[p.tag.keys() for p in parts]):
        tags[k] = np.concatenate([np.asarray(p.tag.get(k, np.zeros(len(p.V))), float) for p in parts])
    return Part(name, V, F, np.concatenate([p.zone for p in parts]), W, np.concatenate(isl), Q=np.concatenate([p.Q for p in parts]), N=N, tag=tags, **kw)


# ---------------------------------------------------------------- hard-surface helpers
def weighted_normals(V, F, sharp=None):
    """Area-weighted normals: with small bevels this gives flat faces and soft shiny edges for free."""
    return M.normals(V, F, 'area')


def bevel_box(half, r, seg=1, taper=(1, 1)):
    """Box centred on the origin with every edge bevelled by r (seg = 1 chamfer, 2 rounder). taper scales x,z at the top (+y)."""
    h = np.asarray(half, float)
    r = min(r, h.min() * 0.98)
    import itertools
    # build from a subdivided cube: coordinates per axis with the bevel rows
    ts = [0.0] + [np.sin((k + 1) / (seg + 1) * np.pi / 2) for k in range(seg)] + [1.0]
    V, F, ids = [], [], {}

    def vid(p):
        k = tuple(np.round(p, 6))
        if k not in ids:
            ids[k] = len(V)
            V.append(p)
        return ids[k]
    core = h - r
    # six faces, each a grid of (seg-split) rows projected on to the rounded box
    lin = lambda H, c: np.r_[-H, -c, c, H] if seg == 0 else np.r_[[-c - r * np.tan((1 - k / (seg + 1)) * np.pi / 4) for k in range(seg + 1)], -c, c, [c + r * np.tan((k + 1) / (seg + 1) * np.pi / 4) for k in range(seg + 1)]]
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        U, W_ = lin(h[u], core[u]), lin(h[v], core[v])
        for sg in (1, -1):
            idx = np.empty((len(U), len(W_)), int)
            for i, a in enumerate(U):
                for j, b in enumerate(W_):
                    p = np.zeros(3)
                    p[ax], p[u], p[v] = sg * h[ax], a, b
                    c = np.clip(p, -core, core)
                    d = p - c
                    n = np.linalg.norm(d)
                    p = c + d / n * r if n > 1e-12 else p
                    idx[i, j] = vid(p)
            for i in range(len(U) - 1):
                for j in range(len(W_) - 1):
                    q = [idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]]
                    F.append(q if sg > 0 else q[::-1])
    V = np.array(V)
    F = np.array(F)
    # drop collapsed corners
    keep = [len(set(f)) == 4 for f in F.tolist()]
    F = F[keep]
    t = (V[:, 1] / h[1] + 1) / 2
    V[:, 0] *= 1 + (taper[0] - 1) * t
    V[:, 2] *= 1 + (taper[1] - 1) * t
    return V, F


def chamfer_box(half, r, taper=(1, 1), open_back=False):
    """The cheap one: 6 faces, 12 chamfers, 8 corners = 44 triangles. With area-weighted normals the edges catch light softly.
    open_back drops what faces -z (30 triangles left, and it unwraps in one piece): for anything that sits on a surface."""
    h = np.asarray(half, float)
    r = min(r, h.min() * 0.95)
    V, ids = [], {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                s = np.array([sx, sy, sz])
                for ax in range(3):
                    p = s * (h - r)
                    p[ax] = s[ax] * h[ax]
                    ids[(sx, sy, sz, ax)] = len(V)
                    V.append(p)
    V = np.array(V)
    F = []
    for ax in range(3):
        u, v = (ax + 1) % 3, (ax + 2) % 3
        for sg in (-1, 1):
            q = []
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                c = [0, 0, 0]
                c[ax], c[u], c[v] = sg, a, b
                q.append(ids[(*c, ax)])
            F.append(q)
        for a in (-1, 1):
            for b in (-1, 1):  # edge along ax between faces u and v
                c0, c1 = [0, 0, 0], [0, 0, 0]
                c0[ax], c1[ax] = -1, 1
                c0[u] = c1[u] = a
                c0[v] = c1[v] = b
                F.append([ids[(*c0, u)], ids[(*c1, u)], ids[(*c1, v)], ids[(*c0, v)]])
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                F.append([ids[(sx, sy, sz, 0)], ids[(sx, sy, sz, 1)], ids[(sx, sy, sz, 2)], -1])
    F = np.array(F)
    n = M.face_normals(V, F)
    c = V[np.where(F < 0, F[:, :1], F)].mean(1)
    bad = np.sum(n * c, 1) < 0
    F[bad] = M.flip(F[bad])
    t = (V[:, 1] / h[1] + 1) / 2
    V[:, 0] *= 1 + (taper[0] - 1) * t
    V[:, 2] *= 1 + (taper[1] - 1) * t
    if open_back:
        V, F = drop_back(V, F)
    return V, F


def drop_back(V, F, limit=-.35):
    """Remove faces that look towards -z, and the vertices only they used."""
    n = M.face_normals(V, F)
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    V, F, _ = M.compact(V, F[n[:, 2] > limit])
    return V, F


def place(V, origin, x=None, y=None, z=None):
    """Local axes given as runtime directions (two are enough) -> placed vertices."""
    n = lambda a: np.asarray(a, float) / np.linalg.norm(a)
    if x is not None and y is not None:
        x = n(x); z = n(np.cross(x, y)); y = np.cross(z, x)
    elif y is not None and z is not None:
        z = n(z); x = n(np.cross(y, z)); y = np.cross(z, x)
    else:
        x = n(x); y = n(np.cross(z, x)); z = np.cross(x, y)
    return np.asarray(V, float) @ np.stack([x, y, z]) + np.asarray(origin, float)
