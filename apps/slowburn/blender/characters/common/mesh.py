"""Quad meshes in numpy: grids, sweeps, subdivision that remembers where it came from, smoothing, normals.

Faces are an (m, 4) int array; triangles repeat -1 in the last slot. Positions are runtime space.
"""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


# ---------------------------------------------------------------- basics
def quads(F):
    """Any list of 3- or 4-gons -> (m, 4) with -1 padding."""
    return np.array([list(f) + [-1] * (4 - len(f)) for f in F], int).reshape(-1, 4)


def tris(F, V=None):
    """Triangulate. With V, each quad is split along its shorter diagonal (keeps folds crisp)."""
    F = np.asarray(F)
    if F.shape[1] == 3:
        return F
    t = F[F[:, 3] < 0][:, :3]
    q = F[F[:, 3] >= 0]
    if V is None:
        return np.concatenate([t, q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    d1 = np.linalg.norm(V[q[:, 0]] - V[q[:, 2]], axis=1)
    d2 = np.linalg.norm(V[q[:, 1]] - V[q[:, 3]], axis=1)
    a = d1 <= d2
    A = np.where(a[:, None], q[:, [0, 1, 2]], q[:, [0, 1, 3]])
    B = np.where(a[:, None], q[:, [0, 2, 3]], q[:, [1, 2, 3]])
    return np.concatenate([t, A, B])


def tri_source(F, V=None):
    """Which face of F each triangle of tris(F, V) came from."""
    F = np.asarray(F)
    t = np.nonzero(F[:, 3] < 0)[0]
    q = np.nonzero(F[:, 3] >= 0)[0]
    return np.concatenate([t, q, q])


def face_normals(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    d = V[np.where(F[:, 3] < 0, F[:, 2], F[:, 3])]
    return np.cross(c - a, d - b)  # length = 2 x area for planar faces


def normals(V, F, weight='area'):
    n = face_normals(V, F)
    if weight != 'area':
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    out = np.zeros_like(V)
    for k in range(4):
        m = F[:, k] >= 0
        np.add.at(out, F[m, k], n[m])
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def edges(F):
    """Unique undirected edges, plus how many faces use each."""
    e = []
    for f0, f1 in ((0, 1), (1, 2), (2, 3), (3, 0)):
        a, b = F[:, f0], F[:, f1].copy()
        if f1 == 3:
            b = np.where(b < 0, F[:, 0], b)
        if f0 == 3:
            m = a >= 0
            a, b = a[m], b[m]
        e.append(np.stack([a, b], 1))
    e = np.sort(np.concatenate(e), 1)
    e, n = np.unique(e, axis=0, return_counts=True)
    m = e[:, 0] != e[:, 1]
    return e[m], n[m]


def boundary(F, nv):
    e, n = edges(F)
    b = np.zeros(nv, bool)
    b[e[n == 1].ravel()] = True
    return b


def laplacian(F, nv, V=None):
    """Row-normalised neighbour average (uniform, or inverse-length weights when V is given)."""
    e, _ = edges(F)
    w = np.ones(len(e)) if V is None else 1 / np.maximum(np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1), 1e-6)
    A = sp.coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (nv, nv)).tocsr()
    d = np.asarray(A.sum(1)).ravel()
    return sp.diags(1 / np.maximum(d, 1e-12)) @ A


def smooth(X, F, it=5, amount=0.5, fixed=None, V=None, edge_slide=True):
    """Laplacian smoothing of any per-vertex data. Boundary vertices only average along the boundary."""
    X = np.asarray(X, float).copy()
    nv = len(X)
    L = laplacian(F, nv, V)
    if edge_slide:
        e, n = edges(F)
        be = e[n == 1]
        if len(be):
            A = sp.coo_matrix((np.ones(2 * len(be)), (np.r_[be[:, 0], be[:, 1]], np.r_[be[:, 1], be[:, 0]])), (nv, nv)).tocsr()
            d = np.asarray(A.sum(1)).ravel()
            b = d > 0
            LB = sp.diags(1 / np.maximum(d, 1e-12)) @ A
            keep = sp.diags((~b).astype(float))
            L = keep @ L + sp.diags(b.astype(float)) @ LB
    a = np.full(nv, float(amount)) if np.isscalar(amount) else np.asarray(amount, float)
    if fixed is not None:
        a = np.where(fixed, 0, a)
    a = a.reshape((-1,) + (1,) * (X.ndim - 1))
    for _ in range(it):
        X += a * (L @ X - X)
    return X


# ---------------------------------------------------------------- building
def grid(nu, nv, closed_u=False, closed_v=False, flip=False, base=0):
    """Faces of a (nu, nv) vertex grid, vertex index = i * nv + j. Returns (m, 4)."""
    i = np.arange(nu if closed_u else nu - 1)
    j = np.arange(nv if closed_v else nv - 1)
    I, J = np.meshgrid(i, j, indexing='ij')
    I, J = I.ravel(), J.ravel()
    I2, J2 = (I + 1) % nu, (J + 1) % nv
    f = np.stack([I * nv + J, I2 * nv + J, I2 * nv + J2, I * nv + J2], 1)
    return (f[:, ::-1] if flip else f) + base


def merge(*parts):
    """[(V, F), ...] -> V, F, offsets."""
    vs, fs, off, b = [], [], [], 0
    for V, F in parts:
        F = np.asarray(F)
        vs.append(V)
        fs.append(np.where(F < 0, -1, F + b))
        off.append(b)
        b += len(V)
    return np.concatenate(vs), np.concatenate(fs), off


def weld(V, F, tol=1e-5, extra=()):
    """Merge vertices closer than tol. Returns V, F, map(old -> new); `extra` per-vertex arrays are averaged."""
    from scipy.spatial import cKDTree
    t = cKDTree(V)
    pr = t.query_pairs(tol, output_type='ndarray')
    n = len(V)
    if len(pr):
        g = sp.coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), (n, n))
        _, lab = sp.csgraph.connected_components(g, directed=False)
    else:
        lab = np.arange(n)
    _, first, inv = np.unique(lab, return_index=True, return_inverse=True)
    order = np.argsort(first)
    rank = np.empty(len(order), int)
    rank[order] = np.arange(len(order))
    m = rank[inv]
    cnt = np.bincount(m)
    av = lambda X: np.stack([np.bincount(m, X[:, k]) for k in range(X.shape[1])], 1) / cnt[:, None]
    F2 = np.where(F < 0, -1, m[np.where(F < 0, 0, F)])
    return (av(V), F2, m, *[av(np.asarray(x, float)) for x in extra])


def compact(V, F, *extra):
    """Drop unused vertices."""
    used = np.unique(F[F >= 0])
    m = np.full(len(V), -1)
    m[used] = np.arange(len(used))
    return (V[used], np.where(F < 0, -1, m[np.where(F < 0, 0, F)]), used, *[np.asarray(x)[used] for x in extra])


def subdivide(F, nv, levels=1):
    """Linear (bilinear) quad subdivision as a matrix: V_fine = S @ V_coarse. All faces must be quads after the first level;
    triangles become three quads. Returns S (csr), F_fine, parent face of every fine face, and its (level) corner id."""
    S = sp.identity(nv, format='csr')
    par = np.arange(len(F))
    for _ in range(levels):
        e, _n = edges(F)
        key = {}
        nvv = S.shape[0]
        ei = {(int(a), int(b)): k for k, (a, b) in enumerate(e)}
        ne = len(e)
        E = lambda a, b: nvv + np.array([ei[(int(min(x, y)), int(max(x, y)))] for x, y in zip(a, b)])
        q = np.nonzero(F[:, 3] >= 0)[0]
        t = np.nonzero(F[:, 3] < 0)[0]
        nf = len(F)
        rows, cols, vals = [np.arange(nvv)], [np.arange(nvv)], [np.ones(nvv)]
        rows += [nvv + np.arange(ne)] * 2
        cols += [e[:, 0], e[:, 1]]
        vals += [np.full(ne, .5)] * 2
        for k in range(4):
            rows.append(nvv + ne + q); cols.append(F[q, k]); vals.append(np.full(len(q), .25))
        for k in range(3):
            rows.append(nvv + ne + t); cols.append(F[t, k]); vals.append(np.full(len(t), 1 / 3))
        M = sp.coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), (nvv + ne + nf, nvv)).tocsr()
        out, op = [], []
        if len(q):
            a, b, c, d = F[q].T
            ab, bc, cd, da = E(a, b), E(b, c), E(c, d), E(d, a)
            m = nvv + ne + q
            for f in ((a, ab, m, da), (ab, b, bc, m), (m, bc, c, cd), (da, m, cd, d)):
                out.append(np.stack(f, 1)); op.append(par[q])
        if len(t):
            a, b, c = F[t, :3].T
            ab, bc, ca = E(a, b), E(b, c), E(c, a)
            m = nvv + ne + t
            for f in ((a, ab, m, ca), (ab, b, bc, m), (ca, m, bc, c)):
                out.append(np.stack(f, 1)); op.append(par[t])
        S = M @ S
        F = np.concatenate(out)
        par = np.concatenate(op)
    return S.tocsr(), F, par


def catmull_clark(F, nv, levels=1, crease=None):
    """Catmull-Clark as a matrix: V_fine = S @ V_coarse, same vertex order as `subdivide`. Boundaries are smooth curves."""
    S = sp.identity(nv, format='csr')
    par = np.arange(len(F))
    for _ in range(levels):
        L, F2, p2 = subdivide(F, S.shape[0], 1)
        nvv = S.shape[0]
        e, n = edges(F)
        ne = len(e)
        nf = len(F)
        # face points are right already; edge points: interior = average of ends and the two face points
        fe = {}
        ei = {(int(a), int(b)): k for k, (a, b) in enumerate(e)}
        Rr, Cc = [], []
        for k in range(4):
            a = F[:, k]
            b = F[:, (k + 1) % 4]
            b = np.where(b < 0, F[:, 0], b)
            m = np.nonzero(a >= 0)[0]
            ids = np.array([ei[(int(min(x, y)), int(max(x, y)))] for x, y in zip(a[m], b[m])])
            Rr.append(ids); Cc.append(m)
        EF = sp.coo_matrix((np.ones(sum(map(len, Rr))), (np.concatenate(Rr), np.concatenate(Cc))), (ne, nf)).tocsr()
        FP = L[nvv + ne:]
        EP = L[nvv:nvv + ne]
        inter = (n == 2).astype(float)
        EN = sp.diags(inter) @ (0.5 * EP + 0.25 * (EF @ FP)) + sp.diags(1 - inter) @ EP
        # vertex points
        VF = sp.coo_matrix((np.ones(np.sum(F >= 0)), (F[F >= 0], np.nonzero(F >= 0)[0])), (nvv, nf)).tocsr()
        val = np.asarray(VF.sum(1)).ravel()
        VE = sp.coo_matrix((np.ones(2 * ne), (np.r_[e[:, 0], e[:, 1]], np.r_[np.arange(ne), np.arange(ne)])), (nvv, ne)).tocsr()
        dv = np.asarray(VE.sum(1)).ravel()
        b = np.zeros(nvv, bool)
        b[e[n == 1].ravel()] = True
        Id = sp.identity(nvv, format='csr')
        nn = np.maximum(val, 1)
        Q = sp.diags(1 / nn) @ VF @ FP
        R = sp.diags(1 / np.maximum(dv, 1)) @ VE @ EP
        VI = sp.diags(1 / nn) @ Q + sp.diags(2 / nn) @ R + sp.diags((nn - 3) / nn) @ Id
        be = np.nonzero(n == 1)[0]
        VB = sp.coo_matrix((np.ones(2 * len(be)), (np.r_[e[be, 0], e[be, 1]], np.r_[be, be])), (nvv, ne)).tocsr()
        cnt = np.asarray(VB.sum(1)).ravel()
        VBd = sp.diags(0.5 / np.maximum(cnt, 1)) @ VB @ EP + 0.5 * Id
        corner = b & (dv == 2)
        keep = sp.diags(corner.astype(float)) @ Id
        VN = sp.diags((~b).astype(float)) @ VI + sp.diags((b & ~corner).astype(float)) @ VBd + keep
        S = sp.vstack([VN, EN, FP]).tocsr() @ S
        F = F2
        par = par[p2]
    return S, F, par


def fit_coarse(S, target, V0, F0, reg=0.02, fixed=None):
    """Coarse vertices whose linear subdivision best matches `target`: the low-poly that hugs a simulated high-poly."""
    n = S.shape[1]
    L = laplacian(F0, n)
    D = sp.identity(n) - L
    A = (S.T @ S + reg * (D.T @ D) + 1e-6 * sp.identity(n)).tocsc()
    B = S.T @ target + reg * (D.T @ (D @ V0)) + 1e-6 * V0
    if fixed is not None and fixed.any():
        w = 1e4 * fixed.astype(float)
        A = (A + sp.diags(w)).tocsc()
        B = B + w[:, None] * V0
    lu = spla.splu(A)
    return np.stack([lu.solve(B[:, k]) for k in range(3)], 1)


def relax_on(f_project, V, F, it=30, amount=0.5, fixed=None, every=1):
    """Even out a mesh while keeping it on a surface: slide along the surface towards the neighbours' average, then
    f_project(V) -> V. Sliding is tangential, so tight curves (shoulders, elbows) do not collapse inwards."""
    keep = (lambda X, P: P) if fixed is None else (lambda X, P: np.where(fixed[:, None], X, P))
    V = keep(V, f_project(V.copy()))
    for k in range(it):
        D = smooth(V, F, 1, amount, fixed) - V
        n = normals(V, F)
        D -= np.sum(D * n, 1, keepdims=True) * n
        V = V + D
        if k % every == 0:
            V = keep(V, f_project(V.copy()))
    return V


# ---------------------------------------------------------------- curves and sweeps
def catmull(points, n, closed=False):
    """n points evenly spaced (by length) along a smooth curve through `points`."""
    P = np.asarray(points, float)
    from scipy.interpolate import CubicSpline
    if closed:
        P = np.vstack([P, P[:1]])
    d = np.r_[0, np.cumsum(np.sqrt(np.linalg.norm(np.diff(P, axis=0), axis=1)))]
    cs = CubicSpline(d, P, bc_type='periodic' if closed else 'natural')
    t = np.linspace(0, d[-1], max(400, 8 * n))
    Q = cs(t)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    u = np.linspace(0, s[-1], n + 1)[:-1] if closed else np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, Q[:, k]) for k in range(Q.shape[1])], 1)


def resample(P, n, closed=False):
    P = np.asarray(P, float)
    if closed:
        P = np.vstack([P, P[:1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    u = np.linspace(0, s[-1], n + 1)[:-1] if closed else np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, P[:, k]) for k in range(P.shape[1])], 1)


def frames(P, up, closed=False):
    """Tangent, side, normal along a path; `up` is a per-point (or single) approximate normal."""
    P = np.asarray(P, float)
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    U = np.broadcast_to(np.asarray(up, float), P.shape)
    N = U - np.sum(U * T, 1, keepdims=True) * T
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    return T, np.cross(N, T), N


def sweep(P, up, section, closed=False, caps=False, scale=None):
    """Sweep a closed 2D section [(side, normal), ...] along P. Returns V, F (section runs along the second grid axis).
    `scale` optional (n,) or (n, 2) per-point scale of the section."""
    T, S, N = frames(P, up, closed)
    sec = np.asarray(section, float)
    n, m = len(P), len(sec)
    k = np.ones((n, 2)) if scale is None else (np.repeat(np.asarray(scale, float)[:, None], 2, 1) if np.ndim(scale) == 1 else np.asarray(scale, float))
    V = P[:, None] + S[:, None] * (sec[None, :, 0] * k[:, :1])[:, :, None] + N[:, None] * (sec[None, :, 1] * k[:, 1:])[:, :, None]
    F = grid(n, m, closed_u=closed, closed_v=True)
    V = V.reshape(-1, 3)
    # make the outside face outwards
    c = V.reshape(n, m, 3).mean(1)
    fn = face_normals(V, F)
    cc = V[F].mean(1) - np.repeat(c[:n if closed else n - 1], m, 0)
    if np.sum(np.sum(fn * cc, 1)) < 0:
        F = F[:, ::-1]
        flip = True
    else:
        flip = False
    if caps and not closed:
        for r, rev in ((0, flip), (n - 1, not flip)):
            ring = [r * m + q for q in range(m)]
            if rev:
                ring = ring[::-1]
            F = np.concatenate([F, fan(ring)])
    return V, F


def fan(ring):
    """Cap a ring with quads (strip fill)."""
    r = list(ring)
    out = []
    a, b = 0, len(r) - 1
    while b - a >= 3:
        out.append([r[a], r[a + 1], r[b - 1], r[b]])
        a += 1
        b -= 1
    if b - a == 2:
        out.append([r[a], r[a + 1], r[b], -1])
    return np.array(out, int).reshape(-1, 4)


def orient(V, F, inside):
    """Flip all faces if they look towards `inside` on average."""
    n = face_normals(V, F)
    c = V[np.where(F < 0, F[:, :1], F)].mean(1) - np.asarray(inside, float)
    return F if np.sum(np.sum(n * c, 1)) > 0 else np.where(F[:, 3:] < 0, F[:, [2, 1, 0, 3]], F[:, ::-1])


def flip(F):
    return np.where(F[:, 3:] < 0, F[:, [2, 1, 0, 3]], F[:, ::-1])


# ---------------------------------------------------------------- splines for profiles
def curve(keys):
    """Smooth monotone-ish 1D profile through (x, y) keys (PCHIP, clamped at the ends)."""
    from scipy.interpolate import PchipInterpolator
    k = np.asarray(sorted(keys), float)
    f = PchipInterpolator(k[:, 0], k[:, 1])
    return lambda x: f(np.clip(x, k[0, 0], k[-1, 0]))


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def polyline_distance(P, line, chunk=200000):
    """Distance from points to a polyline, and the arc length at the closest point."""
    from scipy.spatial import cKDTree
    line = np.asarray(line, float)
    seg = np.linalg.norm(np.diff(line, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    n = max(int(s[-1] / 0.002), 8)
    u = np.linspace(0, s[-1], n)
    Q = np.stack([np.interp(u, s, line[:, k]) for k in range(line.shape[1])], 1)
    d, i = cKDTree(Q).query(P)
    i = np.clip(i, 1, n - 2)
    a = Q[i - 1]
    ab = Q[i + 1] - a
    t = np.clip(np.sum((P - a) * ab, 1) / np.maximum(np.sum(ab * ab, 1), 1e-12), 0, 1)
    d2 = np.linalg.norm(P - (a + t[:, None] * ab), axis=1)
    return np.minimum(d, d2), u[i - 1] + t * (u[i + 1] - u[i - 1])
