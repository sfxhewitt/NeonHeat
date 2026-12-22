"""UVs: unwrap islands with Blender's minimum-stretch solver, give them the right texel density, pack one 0..1 square.
Also a vectorised UV-space rasteriser, which is how every map is baked here: no ray misses, no cages."""
import numpy as np

from . import mesh as M


def split_islands(F, isl, nv):
    """Give every UV island its own vertices. Returns F2 and src (new vertex -> old vertex)."""
    key = {}
    src = []
    F2 = np.full_like(F, -1)
    for i, (f, s) in enumerate(zip(F.tolist(), np.asarray(isl).tolist())):
        for k, v in enumerate(f):
            if v < 0:
                continue
            q = (v, s)
            if q not in key:
                key[q] = len(src)
                src.append(v)
            F2[i, k] = key[q]
    return F2, np.array(src)


def unwrap(V, F, isl, method='MINIMUM_STRETCH', iterations=40):
    """UV per (island-split) vertex in metres, one island at a time laid out anywhere. Returns F2, src, UV."""
    import bpy
    F2, src = split_islands(F, isl, len(V))
    P = V[src]
    me = bpy.data.meshes.new('uvtmp')
    me.from_pydata(P.tolist(), [], [[i for i in f if i >= 0] for f in F2.tolist()])
    me.uv_layers.new(name='UVMap')
    ob = bpy.data.objects.new('uvtmp', me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    try:
        bpy.ops.uv.unwrap(method=method, fill_holes=True, correct_aspect=False, iterations=iterations, margin=0.001)
    except TypeError:
        bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=True, correct_aspect=False, margin=0.001)
    bpy.ops.object.mode_set(mode='OBJECT')
    li = np.empty(len(me.loops), int)
    me.loops.foreach_get('vertex_index', li)
    uv = np.empty(len(me.loops) * 2, 'f')
    me.uv_layers['UVMap'].data.foreach_get('uv', uv)
    UV = np.zeros((len(P), 2))
    UV[li] = uv.reshape(-1, 2)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    # metric scale per island
    T = M.tris(F2)
    ti = np.asarray(isl)[M.tri_source(F2)]
    a3 = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) / 2
    d1, d2 = UV[T[:, 1]] - UV[T[:, 0]], UV[T[:, 2]] - UV[T[:, 0]]
    a2 = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2
    for s in np.unique(isl):
        q = ti == s
        vs = np.unique(T[q])
        k = np.sqrt(a3[q].sum() / max(abs(a2[q]).sum(), 1e-12))
        if a2[q].sum() < 0:  # mirrored unwrap: flip, so the normal map is not inverted
            UV[vs, 0] *= -1
        UV[vs] *= k
    return F2, src, UV


def auto_charts(V, F, angle=66.0):
    """Island ids for a sculpted or closed mesh, from Blender's smart projection (connected charts only)."""
    import bpy
    import scipy.sparse as sp
    me = bpy.data.meshes.new('chart')
    me.from_pydata(V.tolist(), [], [[i for i in f if i >= 0] for f in F.tolist()])
    me.uv_layers.new(name='UVMap')
    ob = bpy.data.objects.new('chart', me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=np.radians(angle), island_margin=0.02, area_weight=.3)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(me.loops) * 2, 'f')
    me.uv_layers['UVMap'].data.foreach_get('uv', uv)
    li = np.empty(len(me.loops), int)
    me.loops.foreach_get('vertex_index', li)
    ls = np.array([p.loop_start for p in me.polygons])
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    fi = np.repeat(np.arange(len(F)), np.diff(np.r_[ls, len(li)]))
    key = {}
    a, b = [], []
    for l, (v, (x, y)) in enumerate(zip(li.tolist(), np.round(uv.reshape(-1, 2), 5).tolist())):
        k = (v, x, y)
        if k in key:
            a.append(fi[l]); b.append(key[k])
        else:
            key[k] = fi[l]
    g = sp.coo_matrix((np.ones(len(a)), (a, b)), (len(F), len(F)))
    n, lab = sp.csgraph.connected_components(g, directed=False)
    return merge_small(V, F, lab)


def merge_small(V, F, lab, share=.02):
    """Give charts under `share` of the area to the neighbour they touch most, while the pair still faces one way."""
    fn = M.face_normals(V, F)
    A = np.linalg.norm(fn, axis=1) / 2
    e = {}
    for i, f in enumerate(F.tolist()):
        f = [q for q in f if q >= 0]
        for k in range(len(f)):
            e.setdefault((min(f[k], f[(k + 1) % len(f)]), max(f[k], f[(k + 1) % len(f)])), []).append(i)
    pairs = [(k, v) for k, v in e.items() if len(v) == 2]
    lab = lab.copy()
    for _ in range(200):
        ids, inv = np.unique(lab, return_inverse=True)
        area = np.bincount(inv, A)
        nor = np.stack([np.bincount(inv, fn[:, k]) for k in range(3)], 1)
        nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-12)
        touch = {}
        for (a, b), (i, j) in pairs:
            p, q = inv[i], inv[j]
            if p != q:
                L = np.linalg.norm(V[a] - V[b])
                touch[(p, q)] = touch.get((p, q), 0) + L
                touch[(q, p)] = touch.get((q, p), 0) + L
        done = True
        for s in np.argsort(area):
            if area[s] > share * A.sum():
                break
            best = max(((L * max(np.dot(nor[s], nor[q]) + .35, 0), q) for (p, q), L in touch.items() if p == s), default=(0, None))
            if best[1] is not None and best[0] > 0:
                lab[inv == s] = ids[best[1]]
                done = False
                break
        if done:
            break
    return np.unique(lab, return_inverse=True)[1]


def stretch(V, F, UV):
    """Per-triangle (max, min) singular values of the UV -> surface map: 1, 1 is perfect at metric scale."""
    T = M.tris(F)
    e1, e2 = V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]
    d1, d2 = UV[T[:, 1]] - UV[T[:, 0]], UV[T[:, 2]] - UV[T[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    det = np.where(np.abs(det) < 1e-14, 1e-14, det)
    Su = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det[:, None]
    Sv = (e2 * d1[:, :1] - e1 * d2[:, :1]) / det[:, None]
    a, b, c = np.sum(Su * Su, 1), np.sum(Su * Sv, 1), np.sum(Sv * Sv, 1)
    r = np.sqrt(np.maximum((a - c) ** 2 + 4 * b * b, 0))
    return np.sqrt((a + c + r) / 2), np.sqrt(np.maximum((a + c - r) / 2, 0)), det


def pack(F, UV, isl, scale, size=2048, margin_px=5, rotate='ANY'):
    """Pack islands (any number of vertices, metres) with per-island scale factors into 0..1. Returns UV and pixels per metre."""
    import bpy
    U = UV.copy()
    for s in np.unique(isl):
        vs = np.unique(F[isl == s][F[isl == s] >= 0])
        U[vs] = (U[vs] - U[vs].min(0)) * scale[s]
    me = bpy.data.meshes.new('packtmp')
    P = np.concatenate([U, np.zeros((len(U), 1))], 1)
    me.from_pydata(P.tolist(), [], [[i for i in f if i >= 0] for f in F.tolist()])
    lay = me.uv_layers.new(name='UVMap')
    li = np.empty(len(me.loops), int)
    me.loops.foreach_get('vertex_index', li)
    ext = max(np.ptp(U[:, 0]), np.ptp(U[:, 1]))
    lay.data.foreach_set('uv', (U[li] / ext * .5).astype('f').ravel())
    ob = bpy.data.objects.new('packtmp', me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(udim_source='CLOSEST_UDIM', rotate=True, rotate_method=rotate, scale=True, merge_overlap=False,
                            margin_method='FRACTION', margin=margin_px / size, pin=False, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = np.empty(len(me.loops) * 2, 'f')
    me.uv_layers['UVMap'].data.foreach_get('uv', uv)
    out = np.zeros_like(U)
    out[li] = uv.reshape(-1, 2)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    T = M.tris(F)
    ar = lambda X: abs(np.cross(np.c_[X[T[:, 1]] - X[T[:, 0]], np.zeros(len(T))], np.c_[X[T[:, 2]] - X[T[:, 0]], np.zeros(len(T))])[:, 2]).sum() / 2
    return out, float(np.sqrt(ar(out) / ar(U))) * size, float(ar(out))


def pack_tight(F, UV, isl, scale, size=2048, margin_px=5, cell=6, start=.80, verbose=False, hint=None):
    """Raster packer: islands as bitmaps, largest first, each dropped where it nestles best (four right-angle turns), at the
    largest common scale that fits. Slower than Blender's (some seconds) and usually 10 to 15 points tighter.
    `hint` = the last item of an earlier result: when the islands have hardly changed their old places are kept (no search).
    Returns UV 0..1, pixels per metre, share of the square used, layout."""
    import cv2
    from scipy.fft import irfft2, next_fast_len, rfft2
    T = M.tris(F)
    ids = np.unique(isl)
    ti = np.asarray(isl)[M.tri_source(F)]
    shapes = []
    for s in ids:
        t = T[ti == s]
        vs = np.unique(t)
        P = (UV[vs] - UV[vs].min(0)) * scale[s]
        m = np.full(len(UV), -1)
        m[vs] = np.arange(len(vs))
        d1, d2 = P[m[t[:, 1]]] - P[m[t[:, 0]]], P[m[t[:, 2]]] - P[m[t[:, 0]]]
        shapes.append(dict(vs=vs, P=P, t=m[t], a=np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum() / 2))
    total = sum(q['a'] for q in shapes)
    order = np.argsort([-max(np.ptp(q['P'], 0)) * .4 * np.sqrt(total) - q['a'] for q in shapes])
    n = size // cell
    L = next_fast_len(2 * n)
    turn = [np.array(r, float) for r in (((1, 0), (0, 1)), ((0, 1), (-1, 0)), ((-1, 0), (0, -1)), ((0, -1), (1, 0)))]

    def attempt(k):
        occ = np.zeros((n, n), np.float32)
        out = [None] * len(shapes)
        pad = margin_px / cell
        for i in order:
            q = shapes[i]
            best = None
            fo = rfft2(occ, (L, L))
            # reward lying against what is there (and the border): fewer lost corners
            edge = cv2.dilate(occ, np.ones((3, 3), np.uint8)) - occ
            edge[0] = edge[-1] = edge[:, 0] = edge[:, -1] = 1
            fe = rfft2(edge * (1 - occ), (L, L))
            for r, R in enumerate(turn):
                P = q['P'] @ R.T
                P = (P - P.min(0)) * k / cell
                w = np.ceil(P.max(0) + 2 * pad).astype(int) + 1
                if (w > n).any():
                    continue
                m = np.zeros((w[1], w[0]), np.uint8)
                cv2.fillPoly(m, [np.round((P[t] + pad) * 16).astype(np.int32) for t in q['t']], 1, lineType=8, shift=4) if False else None
                for t in np.round((P[q['t']] + pad) * 16).astype(np.int32):
                    cv2.fillConvexPoly(m, t, 1, lineType=8, shift=4)
                z = int(np.ceil(pad)) * 2 + 1
                m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (z, z)))
                fm = np.conj(rfft2(m.astype(np.float32), (L, L)))
                hit = irfft2(fo * fm, (L, L))[:n - w[1] + 1, :n - w[0] + 1]
                free = hit < .5
                if not free.any():
                    continue
                touch = irfft2(fe * fm, (L, L))[:n - w[1] + 1, :n - w[0] + 1]
                yy, xx = np.mgrid[0:free.shape[0], 0:free.shape[1]]
                cost = np.where(free, np.maximum(yy + w[1], xx + w[0]) * 1.0 + .25 * (yy + xx) - 1.3 * touch / np.sqrt(m.sum()) * 4, 1e9)
                j = np.argmin(cost)
                c = cost.ravel()[j]
                if best is None or c < best[0]:
                    y, x = divmod(j, free.shape[1])
                    best = (c, r, x, y, m)
            if best is None:
                return None
            _, r, x, y, m = best
            occ[y:y + m.shape[0], x:x + m.shape[1]] = np.maximum(occ[y:y + m.shape[0], x:x + m.shape[1]], m)
            out[i] = (r, x, y)
        return out
    def result(got, lo):
        out = np.zeros_like(UV)
        for q, (r, x, y) in zip(shapes, got):
            P = q['P'] @ turn[r].T
            out[q['vs']] = ((P - P.min(0)) * lo + margin_px + np.array([x, y]) * cell) / size
        return out, float(lo), float(total * lo * lo / size / size), (got, float(lo), cell, size)
    if hint is not None and len(hint[0]) == len(shapes) and hint[2:] == (cell, size):
        for f in (1.0, .994, .988, .980):
            out = result(hint[0], hint[1] * f)
            occ = np.zeros((size // 2, size // 2), np.uint8)
            clash = 0
            for q in shapes:
                m = np.zeros_like(occ)
                for t in np.round(out[0][q['vs']][q['t']] * (size // 2) * 16).astype(np.int32):
                    cv2.fillConvexPoly(m, t, 1, lineType=8, shift=4)
                clash += int((cv2.dilate(m, np.ones((3, 3), np.uint8)) & occ).sum())
                occ |= m
            if clash == 0 and out[0].max() < 1 - 1 / size and out[0].min() > 0:
                return out
    k = np.sqrt(start * size * size / total)
    got = None
    lo, hi = None, k
    # walk down until it fits, then try half steps back up
    step = .035
    while got is None:
        got = attempt(k)
        if got is None:
            hi = k
            k *= 1 - step
        else:
            lo = k
    for _ in range(2):
        mid = (lo + hi) / 2
        g = attempt(mid)
        if g is None:
            hi = mid
        else:
            got, lo = g, mid
    return result(got, lo)


# ---------------------------------------------------------------- rasteriser
class Raster:
    """Which triangle covers each texel of a square map, and where in it. Row 0 is v = 0 (flip when saving)."""

    def __init__(self, UV, T, size=2048, chunk=6000000):
        self.size = size
        self.T = np.asarray(T)
        P = np.asarray(UV, float) * size - 0.5
        a, b, c = P[self.T[:, 0]], P[self.T[:, 1]], P[self.T[:, 2]]
        lo = np.clip(np.ceil(np.minimum(np.minimum(a, b), c) - 1e-6), 0, size - 1).astype(int)
        hi = np.clip(np.floor(np.maximum(np.maximum(a, b), c) + 1e-6), 0, size - 1).astype(int)
        wh = hi - lo + 1
        ok = (wh > 0).all(1)
        self.tri = np.full(size * size, -1, np.int32)
        self.bary = np.zeros((size * size, 2), np.float32)
        det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        ok &= np.abs(det) > 1e-12
        cls = np.ceil(np.log2(np.maximum(wh.max(1), 1))).astype(int)
        for k in np.unique(cls[ok]):
            n = 1 << k
            ids = np.nonzero(ok & (cls == k))[0]
            step = max(1, chunk // (n * n))
            gy, gx = np.mgrid[0:n, 0:n]
            gx, gy = gx.ravel(), gy.ravel()
            for s in range(0, len(ids), step):
                q = ids[s:s + step]
                x = lo[q, 0:1] + gx[None]
                y = lo[q, 1:2] + gy[None]
                dx, dy = x - a[q, 0:1], y - a[q, 1:2]
                u = (dx * (c[q, 1:2] - a[q, 1:2]) - dy * (c[q, 0:1] - a[q, 0:1])) / det[q, None]
                v = (dy * (b[q, 0:1] - a[q, 0:1]) - dx * (b[q, 1:2] - a[q, 1:2])) / det[q, None]
                e = 1e-5
                m = (u >= -e) & (v >= -e) & (u + v <= 1 + e) & (x < size) & (y < size)
                r, col = np.nonzero(m)
                t = y[r, col] * size + x[r, col]
                self.tri[t] = q[r]
                self.bary[t, 0] = u[r, col]
                self.bary[t, 1] = v[r, col]
        self.mask = self.tri >= 0
        self.idx = np.nonzero(self.mask)[0]
        self._near = None

    def attr(self, A):
        """Interpolate a per-vertex array at every covered texel: (covered, channels)."""
        A = np.asarray(A, np.float32)
        t = self.T[self.tri[self.idx]]
        u, v = self.bary[self.idx, 0], self.bary[self.idx, 1]
        w = 1 - u - v
        if A.ndim == 1:
            return A[t[:, 0]] * w + A[t[:, 1]] * u + A[t[:, 2]] * v
        return A[t[:, 0]] * w[:, None] + A[t[:, 1]] * u[:, None] + A[t[:, 2]] * v[:, None]

    def face(self, A):
        """Look up a per-triangle array."""
        return np.asarray(A)[self.tri[self.idx]]

    def image(self, X, fill=0.0, pad=True):
        """Covered values -> (size, size, ...) image; empty texels take the nearest covered one."""
        X = np.asarray(X)
        im = np.full((self.size * self.size,) + X.shape[1:], fill, X.dtype)
        im[self.idx] = X
        if pad:
            if self._near is None:
                from scipy.ndimage import distance_transform_edt
                i = distance_transform_edt(~self.mask.reshape(self.size, self.size), return_distances=False, return_indices=True)
                self._near = (i[0] * self.size + i[1]).astype(np.int32).ravel()
                del i
            im = im[self._near]
        return im.reshape((self.size, self.size) + X.shape[1:])

    def take(self, im):
        return np.asarray(im).reshape((self.size * self.size,) + np.shape(im)[2:])[self.idx]
