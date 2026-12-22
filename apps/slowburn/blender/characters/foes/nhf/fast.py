"""ctypes front for fast.c (compiled on demand into /tmp/nh/foes)."""
import ctypes as C, hashlib, os, subprocess
import numpy as np

_src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fast.c')
_tag = hashlib.sha1(open(_src, 'rb').read()).hexdigest()[:10]
_dir = '/tmp/nh/foes/lib'
os.makedirs(_dir, exist_ok=True)
_so = f'{_dir}/fast_{_tag}.so'
if not os.path.exists(_so):
    subprocess.check_call(['gcc', '-O3', '-march=native', '-mprefer-vector-width=256', '-ffast-math', '-fopenmp', '-shared', '-fPIC', '-w', '-o', _so + '.tmp', _src, '-lm'])
    os.replace(_so + '.tmp', _so)
L = C.CDLL(_so)
_fp = np.ctypeslib.ndpointer(np.float32, flags='C')
_ip = np.ctypeslib.ndpointer(np.int32, flags='C')
_bp = np.ctypeslib.ndpointer(np.uint8, flags='C')
_dp = np.ctypeslib.ndpointer(np.float64, flags='C')
f32 = lambda a: np.ascontiguousarray(a, np.float32)
i32 = lambda a: np.ascontiguousarray(a, np.int32)
L.bvh_build.restype = C.c_void_p; L.bvh_build.argtypes = [_fp, _ip, C.c_int]
L.bvh_free.argtypes = [C.c_void_p]
L.bvh_closest.argtypes = [C.c_void_p, _fp, _fp, C.c_int, C.c_float, C.c_float, _ip, _fp, _fp]
L.bvh_farthest.argtypes = [C.c_void_p, _fp, _fp, C.c_int, C.c_float, _ip, _fp]
L.bvh_nearest.argtypes = [C.c_void_p, _fp, C.c_int, _ip, _fp, _fp]
L.bvh_ao.argtypes = [C.c_void_p, _fp, _fp, C.c_int, C.c_int, C.c_float, C.c_float, C.c_float, _fp]
L.uvraster.argtypes = [_fp, _ip, C.c_int, C.c_int, C.c_int, _ip, _fp]
L.dilate.argtypes = [_bp, C.c_int, C.c_int, C.c_int, _ip]
L.noise3.argtypes = [_fp, C.c_int, _fp, C.c_int, C.c_float, C.c_float, C.c_int, C.c_int, _fp]
L.worley3.argtypes = [_fp, C.c_int, _fp, C.c_int, _fp, _fp, _fp]
L.simplify.argtypes = [_dp, C.c_int, _ip, C.c_int, C.c_int, _fp, _bp, C.c_double, C.POINTER(C.c_int)]
L.pack.argtypes = [C.c_int, C.c_int, C.c_int, _ip, _ip, C.POINTER(C.c_void_p), _ip, _ip, _ip]

L.poly2.argtypes = [_dp, C.c_int, _dp, C.c_int, _dp]


def poly2(p, v):
    p = np.asarray(p, np.float64); sh = p.shape[:-1]; q = np.ascontiguousarray(p.reshape(-1, 2)); v = np.ascontiguousarray(v, np.float64); o = np.empty(len(q)); L.poly2(q, len(q), v, len(v), o); return o.reshape(sh)


class Bvh:
    def __init__(s, V, F):
        s.V, s.F = f32(V), i32(F)
        s.h = L.bvh_build(s.V, s.F, len(s.F))

    def __del__(s):
        if getattr(s, 'h', None): L.bvh_free(s.h); s.h = None

    def closest(s, o, d, tmin=0.0, tmax=1e9):
        o, d = f32(o), f32(d); n = len(o); t = np.empty(n, np.int32); r = np.empty(n, np.float32); uv = np.empty((n, 2), np.float32)
        L.bvh_closest(s.h, o, d, n, tmin, tmax, t, r, uv); return t, r, uv

    def farthest(s, o, d, tmax=1e9):
        o, d = f32(o), f32(d); n = len(o); t = np.empty(n, np.int32); r = np.empty(n, np.float32)
        L.bvh_farthest(s.h, o, d, n, tmax, t, r); return t, r

    def nearest(s, p):
        p = f32(p); n = len(p); t = np.empty(n, np.int32); uv = np.empty((n, 2), np.float32); r = np.empty(n, np.float32)
        L.bvh_nearest(s.h, p, n, t, uv, r); return t, uv, r

    def ao(s, P, N, rays=48, maxd=.35, bias=.002, power=1.0):
        P, N = f32(P), f32(N); o = np.empty(len(P), np.float32); L.bvh_ao(s.h, P, N, len(P), rays, maxd, bias, power, o); return o


def noise(p, freq, octv=4, seed=0, lac=2.03, gain=.5, mode=0):
    """mode 0: fbm about -1..1; 1: ridged 0..1; 2: billow 0..1. freq scalar or 3-vector (cycles per metre)."""
    p = f32(p); o = np.empty(len(p), np.float32); L.noise3(p, len(p), f32(np.broadcast_to(np.asarray(freq, np.float32), 3).copy()), int(octv), lac, gain, int(seed), mode, o); return o


def worley(p, freq, seed=0):
    p = f32(p); n = len(p); a, b, c = (np.empty(n, np.float32) for _ in range(3)); L.worley3(p, n, f32(np.broadcast_to(np.asarray(freq, np.float32), 3).copy()), seed, a, b, c); return a, b, c


def uvraster(uv, F, W, H=None):
    H = H or W; i = np.empty(W * H, np.int32); b = np.zeros((W * H, 2), np.float32); L.uvraster(f32(uv), i32(F), len(F), W, H, i, b); return i, b


def dilate_index(mask, iters=16):
    H, W = mask.shape; o = np.empty(W * H, np.int32); L.dilate(np.ascontiguousarray(mask, np.uint8), W, H, iters, o); return o


def simplify(V, F, target, vw=None, lock=None, bw=50.0):
    V = np.array(V, np.float64, order='C'); F = np.array(F, np.int32, order='C'); n = C.c_int()
    vw = f32(vw if vw is not None else np.ones(len(V))); lock = np.ascontiguousarray(lock if lock is not None else np.zeros(len(V)), np.uint8)
    m = L.simplify(V, len(V), F, len(F), int(target), vw, lock, bw, C.byref(n)); return V[:n.value].copy(), F[:m].copy()


def pack(W, H, bitmaps, groups):
    n = len(bitmaps); bm = [np.ascontiguousarray(b, np.uint8) for b in bitmaps]; ptr = (C.c_void_p * n)(*[b.ctypes.data for b in bm])
    w = i32([b.shape[1] for b in bm]); h = i32([b.shape[0] for b in bm]); ox = np.empty(n, np.int32); oy = np.empty(n, np.int32)
    ok = L.pack(W, H, n, w, h, ptr, i32(groups), ox, oy); return bool(ok), ox, oy


class _Tex(C.Structure):
    _fields_ = [('alb', C.c_void_p), ('nrm', C.c_void_p), ('msk', C.c_void_p), ('w', C.c_int)]


L.render.argtypes = [C.c_void_p, _fp, _fp, _ip, _ip, C.POINTER(_Tex), _fp, _fp, C.c_int, C.c_int, C.c_int, C.c_int, _fp, _fp, C.c_float, _fp, C.c_void_p]


def render(bvh, VN, UV, FM, texs, mats, cam, W, H, spp, lights, env, ao=1.0):
    """texs: list of (alb, nrm, msk) uint8 square images or None; see fast.c for the packed layouts."""
    keep = []; T = (_Tex * max(1, len(texs)))()
    for i, t in enumerate(texs):
        if t is None: continue
        t = [np.ascontiguousarray(x, np.uint8) for x in t]; keep.append(t); T[i] = _Tex(t[0].ctypes.data, t[1].ctypes.data, t[2].ctypes.data, t[0].shape[0])
    out = np.empty((H, W, 4), np.float32); ids = np.empty((H, W), np.int32); lights = f32(lights).reshape(-1, 13)
    L.render(bvh.h, f32(VN), f32(UV), bvh.F, i32(FM), T, f32(mats), f32(cam), W, H, spp, len(lights), lights if len(lights) else np.zeros((1, 13), np.float32), f32(env), ao, out.reshape(-1), ids.ctypes.data); return out, ids
