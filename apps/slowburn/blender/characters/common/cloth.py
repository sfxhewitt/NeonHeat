"""Small-step position based cloth in plain numpy: deterministic, no Blender needed, about 20 ms a step for 15k vertices.

    body  = GridSDF(field, lo, hi, 0.012)                       # any sdf function -> fast collider
    cloth = Cloth(V, F, ease=lambda mid, d: ..., bend=0.2)      # rest lengths from V, scaled by the pattern ease
    cloth.pin(mask)                                             # optional: cloth.goal(k, target), cloth.pull(fn)
    V2 = cloth.run(2000, body, thickness=0.006)

The trick for good folds is `ease`: cut the cloth a few per cent longer than the shape it hangs on (more along sleeves,
a little everywhere else) and let it buckle. Solve coarse first, then again on the subdivided result: big folds come from
the coarse pass, crisp ones from the fine pass.
"""
import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree

from . import mesh as M


class GridSDF:
    def __init__(self, f, lo, hi, h=0.012):
        self.lo, self.h = np.asarray(lo, float), h
        n = np.ceil((np.asarray(hi) - self.lo) / h).astype(int) + 1
        self.n = n
        ax = [self.lo[i] + np.arange(n[i]) * h for i in range(3)]
        G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
        self.D = np.concatenate([f(G[i:i + 300000]) for i in range(0, len(G), 300000)]).astype(np.float64)

    def __call__(self, p):
        """distance and unit gradient"""
        q = (p - self.lo) / self.h
        i = np.clip(np.floor(q).astype(np.int64), 0, self.n - 2)
        t = np.clip(q - i, 0, 1)
        nx, ny, nz = self.n
        b = (i[:, 0] * ny + i[:, 1]) * nz + i[:, 2]
        D = self.D
        sx, sy = ny * nz, nz
        c000, c001, c010, c011 = D[b], D[b + 1], D[b + sy], D[b + sy + 1]
        c100, c101, c110, c111 = D[b + sx], D[b + sx + 1], D[b + sx + sy], D[b + sx + sy + 1]
        x, y, z = t.T
        c00, c01, c10, c11 = c000 + (c100 - c000) * x, c001 + (c101 - c001) * x, c010 + (c110 - c010) * x, c011 + (c111 - c011) * x
        c0, c1 = c00 + (c10 - c00) * y, c01 + (c11 - c01) * y
        d = c0 + (c1 - c0) * z
        gz = c1 - c0
        gy = (c10 - c00) * (1 - z) + (c11 - c01) * z
        gx = ((c100 - c000) * (1 - y) + (c110 - c010) * y) * (1 - z) + ((c101 - c001) * (1 - y) + (c111 - c011) * y) * z
        g = np.stack([gx, gy, gz], 1)
        return d, g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def _colour(pairs, nv):
    """Greedy edge colouring so every colour touches each vertex at most once."""
    used = [0] * nv
    col = np.empty(len(pairs), int)
    for k, (a, b) in enumerate(pairs.tolist()):
        m = used[a] | used[b]
        c = 0
        while m >> c & 1:
            c += 1
        col[k] = c
        used[a] |= 1 << c
        used[b] |= 1 << c
    return col


class Cloth:
    def __init__(self, V, F, ease=None, stretch=1.0, shear=0.5, bend=0.1, rest=None, curl=0.0):
        """stretch/shear/bend: how much of each error one step corrects (0..1). Shell fabric: 1, .5, .15..4; silk: 1, .1, .01.
        ease(mid, dir) -> scale of the rest length of an edge: how much longer than `rest` (default V) the pattern is cut.
        curl: 0 = the cloth wants to lie flat, 1 = it wants the curvature of `rest`."""
        self.F = np.asarray(F)
        self.x = np.asarray(V, float).copy()
        self.v = np.zeros_like(self.x)
        n = len(self.x)
        R = self.x if rest is None else np.asarray(rest, float)
        A = np.linalg.norm(M.face_normals(R, self.F), axis=1) / 2
        m = np.zeros(n)
        for k in range(4):
            q = self.F[:, k] >= 0
            np.add.at(m, self.F[q, k], A[q] / 4)
        self.w = np.clip(np.median(m) / np.maximum(m, 1e-9), 0.3, 3.0)
        e, cnt = M.edges(self.F)
        Q = self.F[self.F[:, 3] >= 0]
        diag = np.concatenate([Q[:, [0, 2]], Q[:, [1, 3]]])
        # bending struts: opposite corners across every inner edge (two steps along the grid, and across diagonals)
        nb = sp.coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr()
        opp = {}
        for f in self.F.tolist():
            f = [i for i in f if i >= 0]
            L = len(f)
            for i in range(L):
                a, b = f[i], f[(i + 1) % L]
                key = (a, b) if a < b else (b, a)
                # vertex next to a and to b on the far side of this face
                fa, fb = f[(i - 1) % L], f[(i + 2) % L]
                opp.setdefault(key, []).append((fa, fb) if key == (a, b) else (fb, fa))
        bp = set()
        for (a, b), sides in opp.items():
            if len(sides) == 2:
                for k in range(2):
                    p, q = sides[0][k], sides[1][k]
                    if p != q:
                        bp.add((p, q) if p < q else (q, p))
        bendp = np.array(sorted(bp), int).reshape(-1, 2)
        groups = []
        for kind, (pairs, stiff) in enumerate(((e, stretch), (diag, shear), (bendp, bend))):
            if not len(pairs):
                continue
            d = R[pairs[:, 1]] - R[pairs[:, 0]]
            L = np.linalg.norm(d, axis=1)
            if kind == 2:  # flat length of the two-edge strut, so curvature costs energy
                a = self._through(pairs, nb, R)
                L = a * (1 - curl) + L * curl
            if ease is not None:
                L = L * ease((R[pairs[:, 1]] + R[pairs[:, 0]]) / 2, d / np.maximum(L, 1e-9)[:, None])
            c = _colour(pairs, n)
            for k in range(c.max() + 1):
                q = c == k
                k_ = stiff(R[pairs[q]].mean(1)) if callable(stiff) else stiff
                groups.append([pairs[q, 0], pairs[q, 1], L[q], k_])
        self.groups = groups
        self.pinned = np.zeros(n, bool)
        self.pin_to = None
        self.goals = []
        self.pulls = []
        # pairs closer than two edges never count as self-collision
        nb2 = (nb @ nb + nb + sp.identity(n)).tocsr()
        self.near = nb2
        self.edge = float(np.median(np.linalg.norm(R[e[:, 0]] - R[e[:, 1]], axis=1)))
        self.selfpairs = None

    @staticmethod
    def _through(pairs, nb, R):
        """Length of the shortest two-edge path between the ends of each strut."""
        out = np.empty(len(pairs))
        ip, ix = nb.indptr, nb.indices
        for k, (a, b) in enumerate(pairs):
            A, B = ix[ip[a]:ip[a + 1]], ix[ip[b]:ip[b + 1]]
            c = np.intersect1d(A, B, assume_unique=True)
            out[k] = (np.linalg.norm(R[c] - R[a], axis=1) + np.linalg.norm(R[c] - R[b], axis=1)).min() if len(c) else np.linalg.norm(R[a] - R[b])
        return out

    def pin(self, mask, target=None):
        self.pinned = np.asarray(mask, bool)
        self.w = np.where(self.pinned, 0, self.w)
        self.pin_to = self.x.copy() if target is None else np.asarray(target, float)
        self.pin_from = self.x.copy()
        return self

    def goal(self, k, target=None):
        """Weak shape memory: every step closes the fraction k (number or per-vertex) of the gap to target."""
        self.goals.append((np.asarray(k, float).reshape(-1, 1) if np.ndim(k) else k, self.x.copy() if target is None else np.asarray(target, float)))
        return self

    def pull(self, fn):
        """fn(x) -> acceleration per vertex (pressure, wind)."""
        self.pulls.append(fn)
        return self

    def _self(self, r):
        t = cKDTree(self.x)
        p = t.query_pairs(r, output_type='ndarray')
        if len(p):
            k = np.asarray(self.near[p[:, 0], p[:, 1]]).ravel() == 0
            p = p[k]
        self.selfpairs = p

    def run(self, steps, body=None, thickness=0.006, dt=1 / 500, gravity=9.81, damping=2.0, friction=0.3, self_radius=None,
            ramp=0.3, report=0, extra=None):
        g = np.array([0, -gravity, 0.0])
        x, v, w = self.x, self.v, self.w
        ww = w[:, None]
        for s in range(steps):
            a = np.tile(g, (len(x), 1))
            for fn in self.pulls:
                a += fn(x)
            v += a * dt
            v *= max(0.0, 1 - damping * dt)
            sp_ = np.linalg.norm(v, axis=1, keepdims=True)
            v *= np.minimum(1, 3.0 / np.maximum(sp_, 1e-9))
            p = np.where(ww > 0, x + v * dt, x)
            if self.pin_to is not None:
                t = min(1.0, (s + 1) / max(1, steps * ramp))
                t = t * t * (3 - 2 * t)
                p[self.pinned] = (self.pin_from * (1 - t) + self.pin_to * t)[self.pinned]
            for i, j, L, stiff in (self.groups if s % 2 == 0 else self.groups[::-1]):
                d = p[j] - p[i]
                l = np.sqrt(np.einsum('ij,ij->i', d, d))
                wi, wj = w[i], w[j]
                den = wi + wj
                lam = np.where(den > 0, stiff * (l - L) / np.maximum(den * l, 1e-12), 0)[:, None] * d
                p[i] += wi[:, None] * lam
                p[j] -= wj[:, None] * lam
            for k, tgt in self.goals:
                p += np.where(ww > 0, k * (tgt - p), 0)
            if self_radius:
                if s % 8 == 0:
                    self.x = p
                    self._self(self_radius * 1.4)
                sp2 = self.selfpairs
                if sp2 is not None and len(sp2):
                    i, j = sp2.T
                    d = p[j] - p[i]
                    l = np.linalg.norm(d, axis=1)
                    q = (l < self_radius) & (w[i] + w[j] > 0)
                    if q.any():
                        i, j, d, l = i[q], j[q], d[q], l[q]
                        c = 0.5 * (self_radius - l) / np.maximum(l, 1e-6)
                        D = np.zeros_like(p)
                        n = np.zeros(len(p))
                        np.add.at(D, i, -c[:, None] * d); np.add.at(D, j, c[:, None] * d)
                        np.add.at(n, i, 1); np.add.at(n, j, 1)
                        p += np.where(ww > 0, D / np.maximum(n, 1)[:, None], 0)
            if body is not None:
                d, nrm = body(p)
                pen = thickness - d
                q = (pen > 0) & (w > 0)
                if q.any():
                    p[q] += pen[q, None] * nrm[q]
                    mv = p[q] - x[q]
                    tn = mv - np.sum(mv * nrm[q], 1, keepdims=True) * nrm[q]
                    p[q] -= tn * friction
            if extra is not None:
                p = extra(p, s)
            v = (p - x) / dt
            x = p
            if report and (s + 1) % report == 0:
                print(f'  cloth {s + 1}/{steps} speed {np.linalg.norm(v, axis=1).mean():.4f} m/s', flush=True)
        self.x, self.v = x, v
        return x


def anisotropic(axis, along, across):
    """Ease for tubes: `axis(mid)` -> unit direction per point; rest lengths grow by `along` in that direction, `across` around."""
    def f(mid, d):
        a = axis(mid) if callable(axis) else np.asarray(axis, float)
        c2 = np.sum(d * a, 1) ** 2
        al = along(mid) if callable(along) else along
        ac = across(mid) if callable(across) else across
        return np.sqrt((al ** 2) * c2 + (ac ** 2) * (1 - c2))
    return f
