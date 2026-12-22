"""Sculpting with signed distance fields: hands, boots, hoods and the design surfaces that garments are fitted to.

Every shape is a function p (n, 3) -> distance (n,), negative inside. Combine with `union`, `inter`, `cut` (k = blend
radius in metres), then `mesh(f, lo, hi, voxel)` for a dense high-poly, or `project(f, V)` to pull a clean low-poly on to it.
"""
import numpy as np


def _n(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


# ---------------------------------------------------------------- primitives
def sphere(c, r):
    c = np.asarray(c, float)
    return lambda p: np.linalg.norm(p - c, axis=1) - r


def ellipsoid(c, r, axes=None):
    """r = three radii; axes = 3x3 with the local axes as rows."""
    c, r = np.asarray(c, float), np.asarray(r, float)

    def f(p):
        q = p - c
        if axes is not None:
            q = q @ np.asarray(axes, float).T
        k0 = np.linalg.norm(q / r, axis=1)
        k1 = np.linalg.norm(q / (r * r), axis=1)
        return np.where(k1 < 1e-9, -r.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-9))
    return f


def capsule(a, b, r):
    return cone(a, b, r, r)


def cone(a, b, ra, rb, squash=None, up=(0, 1, 0)):
    """Rounded cone from a to b. squash = (side, up) scale of the cross-section relative to `up`."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    L2 = max(ab @ ab, 1e-12)
    if squash is not None:
        d = ab / np.sqrt(L2)
        s = _n(np.cross(d, up))
        u = np.cross(s, d)

    def f(p):
        q = p - a
        t = np.clip(q @ ab / L2, 0, 1)
        e = q - t[:, None] * ab
        r = ra + (rb - ra) * t
        if squash is None:
            return np.linalg.norm(e, axis=1) - r
        k = np.sqrt((e @ s / squash[0]) ** 2 + (e @ u / squash[1]) ** 2 + (e @ d) ** 2)
        return (k - r) * min(squash)
    return f


def tube(pts, radii):
    """Smooth chain of rounded cones along a polyline."""
    pts = [np.asarray(q, float) for q in pts]
    fs = [cone(pts[i], pts[i + 1], radii[i], radii[i + 1]) for i in range(len(pts) - 1)]
    return lambda p: np.min([f(p) for f in fs], axis=0)


def box(c, h, axes=None, r=0.0):
    """Rounded box: centre, half extents (outer), local axes as rows, edge radius."""
    c, h = np.asarray(c, float), np.asarray(h, float) - r

    def f(p):
        q = p - c
        if axes is not None:
            q = q @ np.asarray(axes, float).T
        d = np.abs(q) - h
        return np.linalg.norm(np.maximum(d, 0), axis=1) + np.minimum(d.max(1), 0) - r
    return f


def plane(o, n):
    """Half space: inside is behind the plane (against the normal)."""
    o, n = np.asarray(o, float), _n(n)
    return lambda p: (p - o) @ n


def torus(c, axis, R, r):
    c, a = np.asarray(c, float), _n(axis)

    def f(p):
        q = p - c
        h = q @ a
        d = np.linalg.norm(q - h[:, None] * a, axis=1) - R
        return np.sqrt(d * d + h * h) - r
    return f


# ---------------------------------------------------------------- combining
def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * h * k / 6


def smax(a, b, k):
    return -smin(-a, -b, k)


def union(*fs, k=0.0):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = smin(d, g(p), k)
        return d
    return f


def inter(*fs, k=0.0):
    def f(p):
        d = fs[0](p)
        for g in fs[1:]:
            d = smax(d, g(p), k)
        return d
    return f


def cut(a, *bs, k=0.0):
    def f(p):
        d = a(p)
        for g in bs:
            d = smax(d, -g(p), k)
        return d
    return f


def offset(a, r):
    """r: number, or a function of p."""
    return (lambda p: a(p) - r(p)) if callable(r) else (lambda p: a(p) - r)


def shell(a, t):
    """Hollow skin of thickness t, inside the surface."""
    return lambda p: np.maximum(a(p), -(a(p) + t))


def mirror_x(a):
    """Shape modelled on +X, copied to -X."""
    def f(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        return a(q)
    return f


def baked(f, lo, hi, h=0.012, blur=0.0, grow=0.0):
    """Sample a field on a grid, optionally blur it (metres: rounds knobs, fills creases), and read it back with smooth
    cubic interpolation. Much faster than a deep tree of primitives."""
    from scipy.ndimage import gaussian_filter, map_coordinates, spline_filter
    lo = np.asarray(lo, float)
    n = np.ceil((np.asarray(hi) - lo) / h).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * h for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    D = np.concatenate([f(G[i:i + 200000]) for i in range(0, len(G), 200000)]).reshape(n)
    if blur:
        D = gaussian_filter(D, blur / h, mode='nearest')
    C = spline_filter(D - grow, order=3)
    return lambda p: map_coordinates(C, ((p - lo) / h).T, order=3, prefilter=False, mode='nearest')


# ---------------------------------------------------------------- to and from meshes
def gradient(f, p, h=1e-4):
    g = np.empty_like(p)
    for i in range(3):
        e = np.zeros(3)
        e[i] = h
        g[:, i] = (f(p + e) - f(p - e)) / (2 * h)
    return g


def project(f, V, steps=6, level=0.0, max_step=0.02):
    """Newton steps on to the level set (works for fields that are not true distances)."""
    V = V.copy()
    for _ in range(steps):
        d = f(V) - level
        g = gradient(f, V)
        s = d / np.maximum(np.sum(g * g, 1), 1e-6)
        m = s[:, None] * g
        n = np.linalg.norm(m, axis=1, keepdims=True)
        V -= m * np.minimum(1, max_step / np.maximum(n, 1e-12))
    return V


def mesh(f, lo, hi, voxel, smooth=0, chunk=400000):
    """Marching cubes. Returns (V, tris) with outward normals."""
    from skimage.measure import marching_cubes
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.ceil((hi - lo) / voxel).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * voxel for i in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    D = np.concatenate([f(G[i:i + chunk]) for i in range(0, len(G), chunk)]).reshape(n)
    V, F, _, _ = marching_cubes(D, 0.0, spacing=(voxel,) * 3, gradient_direction='ascent')
    V = V + lo
    # outward: along the gradient of f
    c = V[F].mean(1)[:2000]
    nn = np.cross(V[F[:2000, 1]] - V[F[:2000, 0]], V[F[:2000, 2]] - V[F[:2000, 0]])
    if np.sum(np.sum(nn * gradient(f, c), 1)) < 0:
        F = F[:, ::-1]
    return V, F
