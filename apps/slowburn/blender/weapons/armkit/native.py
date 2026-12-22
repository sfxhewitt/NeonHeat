"""ctypes front for native.c (built into the scratch folder the first time, or when the source changes)."""
import ctypes as C
import hashlib
import os
import subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRATCH = os.environ.get('ARMOURY_TMP', '/tmp/nh/armoury')


def _load(name='native'):
    src = f'{HERE}/{name}.c'; h = hashlib.sha1(open(src, 'rb').read()).hexdigest()[:12]
    so = f'{SCRATCH}/cache/{name}_{h}.so'
    if not os.path.exists(so):
        os.makedirs(os.path.dirname(so), exist_ok=True)
        subprocess.check_call(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-o', so + '.tmp', src, '-lm'])
        os.replace(so + '.tmp', so)
    return C.CDLL(so)


_L = _load()
_f = np.ctypeslib.ndpointer(np.float32, flags='C'); _i = np.ctypeslib.ndpointer(np.int32, flags='C'); _b = np.ctypeslib.ndpointer(np.uint8, flags='C'); _q = np.ctypeslib.ndpointer(np.int64, flags='C')
_L.raster.argtypes = [_f, C.c_int, C.c_int, C.c_float, _i, _f, _f]
_L.fbm.argtypes = [_f, C.c_int64, _f, C.c_int, C.c_float, C.c_uint32, C.c_int, _f]
_L.worley.argtypes = [_f, C.c_int64, _f, C.c_uint32, C.c_float, _f, _f, _f]
_L.packmasks.argtypes = [_b, _q, _i, C.c_int, C.c_int, C.c_int, _i]
_L.trimask.argtypes = [_f, C.c_int, C.c_int, C.c_int, C.c_float, _b]
_L.tipsify.argtypes = [_i, C.c_int, C.c_int, C.c_int]


def raster(uv_px, size, grow=1.5):
    uv = np.ascontiguousarray(uv_px, np.float32).reshape(-1, 6); n = len(uv)
    ids = np.full(size * size, -1, np.int32); b1 = np.zeros(size * size, np.float32); b2 = np.zeros(size * size, np.float32)
    _L.raster(uv, n, size, 0.0, ids, b1, b2)
    core = ids >= 0
    if grow > 0:
        _L.raster(uv, n, size, grow, ids, b1, b2)
    return ids, b1, b2, core


def _freq(f):
    return np.array([f] * 3 if np.isscalar(f) else f, np.float32)


def fbm(P, f, oct=4, gain=0.5, seed=1, mode=0):
    P = np.ascontiguousarray(P, np.float32); o = np.empty(len(P), np.float32)
    _L.fbm(P, len(P), _freq(f), oct, gain, seed & 0xffffffff, mode, o); return o


def worley(P, f, seed=1, jitter=1.0):
    P = np.ascontiguousarray(P, np.float32); a, b, c = (np.empty(len(P), np.float32) for _ in range(3))
    _L.worley(P, len(P), _freq(f), seed & 0xffffffff, jitter, a, b, c); return a, b, c


def trimask(uv_px, w, h, grow):
    m = np.zeros((h, w), np.uint8); uv = np.ascontiguousarray(uv_px, np.float32).reshape(-1, 6); _L.trimask(uv, len(uv), w, h, grow, m); return m


def packmasks(masks, grid, rots=2):
    off = np.zeros(len(masks), np.int64); dims = np.zeros((len(masks), 2), np.int32); o = 0
    for i, m in enumerate(masks):
        off[i] = o; dims[i] = (m.shape[1], m.shape[0]); o += m.size
    out = np.zeros((len(masks), 3), np.int32)
    n = _L.packmasks(np.concatenate([m.ravel() for m in masks]), off, np.ascontiguousarray(dims), len(masks), grid, rots, out)
    return n, out


def tipsify(idx, nv, cache=16):
    a = np.ascontiguousarray(idx, np.int32).reshape(-1).copy(); _L.tipsify(a, len(a) // 3, nv, cache); return a.reshape(-1, 3)


_R = None


def draft_bake(tri, triN, grp, P, N, own, spp, nspp, ao, cav, edge, bevel):
    """Occlusion, cavity, edge and rounded world normals at points P, by our own ray caster (drafts only)."""
    global _R
    if _R is None:
        _R = _load('rays'); f = np.ctypeslib.ndpointer(np.float32, flags='C')
        _R.rays_init.argtypes = [f, C.c_int, _i]; _R.rays_occ.argtypes = [f, f, _i, C.c_int64, C.c_int, C.c_float, C.c_float, C.c_float, f, f, f]; _R.rays_round.argtypes = [f, f, f, C.c_int64, C.c_int, C.c_float, f]
    tri = np.ascontiguousarray(tri, np.float32).reshape(-1, 9); triN = np.ascontiguousarray(triN, np.float32).reshape(-1, 9); P = np.ascontiguousarray(P, np.float32); N = np.ascontiguousarray(N, np.float32); n = len(P); grp = np.ascontiguousarray(grp, np.int32); own = np.ascontiguousarray(own, np.int32)
    _R.rays_init(tri, len(tri), grp); a, c, e = (np.empty(n, np.float32) for _ in range(3)); r = np.empty((n, 3), np.float32); _R.rays_occ(P, N, own, n, spp, ao, cav, edge, a, c, e); _R.rays_round(triN, P, N, n, nspp, bevel, r); return a, c, e, r
