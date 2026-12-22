"""Fast look-dev pictures from the shipped GLB + textures (no Blender, no queue): quick.shot(...), quick.sheet(...)."""
import ctypes as C
import hashlib
import math
import os
import subprocess
import numpy as np
from PIL import Image, ImageDraw
from . import glb, native
from .render import PUB, RIGS

HERE = os.path.dirname(os.path.abspath(__file__)); _lib = None; _set = {}


def _L():
    global _lib
    if _lib is None:
        src = f'{HERE}/preview.c'; so = f'{native.SCRATCH}/cache/preview_{hashlib.sha1(open(src, "rb").read()).hexdigest()[:12]}.so'
        if not os.path.exists(so):
            subprocess.check_call(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-o', so, src, '-lm'])
        _lib = C.CDLL(so)
    return _lib


def _mips(a):
    out = [a]
    while out[-1].shape[0] > 4:
        q = out[-1]; out.append((q[::2, ::2] + q[1::2, ::2] + q[::2, 1::2] + q[1::2, 1::2]) / 4)
    off = np.cumsum([0] + [x.size for x in out[:-1]]).astype(np.int64); return np.concatenate([x.ravel() for x in out]).astype(np.float32), off, len(out)


def load(name):
    if name not in _set:
        d = {}
        for k in ('albedo', 'nrm', 'mask'):
            p = next(f'{PUB}/{name}/{name}_{k}.{e}' for e in ('avif', 'webp', 'png') if os.path.exists(f'{PUB}/{name}/{name}_{k}.{e}')); a = np.asarray(Image.open(p).convert('RGB'), np.float32) / 255
            if k == 'albedo':
                a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
            d[k], d['off'], d['lv'] = _mips(a); d['S'] = a.shape[0]
        d['glb'] = glb.read(f'{PUB}/{name}/{name}.glb'); _set[name] = d
    return _set[name]


def tonemap(x):
    a = x * 1.05; m = a.max(-1, keepdims=True); y = (a * (2.51 * a + .03)) / (a * (2.43 * a + .59) + .14); y = np.clip(y, 0, 1); w = np.clip((m - 1.2) / 8, 0, 1) * .75; y = y + (np.minimum(1, m / (m + .2)) - y) * w; return np.where(y <= .0031308, y * 12.92, 1.055 * np.maximum(y, 1e-9) ** (1 / 2.4) - .055)


def shot(items, az=60, el=14, fov=28, size=(640, 360), light='neon', set_='weapons', margin=1.1, dist=None, target=None, ss=2, bg=None, bloom=.35, emit=7.0, gain=1.0, light_radius=None, clay=False, ground=None):
    """items: [(name, 4x4 or None[, set])]. Returns an RGB uint8 image."""
    P, N, U, M = [], [], [], []; sets = []
    for it in items:
        s = it[2] if len(it) > 2 else set_
        if s not in sets:
            sets.append(s)
        g = load(s)['glb'][it[0]]; p, n, u = g['P'][g['I']], g['N'][g['I']], g['U'][g['I']]; m = it[1] if len(it) > 1 else None
        if m is not None:
            p = p @ m[:3, :3].T + m[:3, 3]; n = n @ np.linalg.inv(m[:3, :3])
        P.append(p); N.append(n); U.append(u); M.append(np.full(len(p), sets.index(s), np.int32))
    P, N, U, M = np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(M); v = P.reshape(-1, 3); lo, hi = v.min(0), v.max(0); cen = np.array(target, float) if target is not None else (lo + hi) / 2; rad = light_radius or np.linalg.norm(hi - lo) / 2; w, h = size[0] * ss, size[1] * ss
    a, e = math.radians(az), math.radians(el); d = np.array([math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)]); f = -d; r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f); t = math.tan(math.radians(fov) / 2); asp = w / h; lc = cen.copy()
    if dist is None:
        for _ in range(4):
            q = v - cen; x, y, z = q @ r, q @ u, q @ f; dist = max((np.abs(y) * margin / t - z).max(), (np.abs(x) * margin / (t * asp) - z).max())
            if target is None:
                px, py = x / (z + dist), y / (z + dist); cen = cen + r * (px.max() + px.min()) / 2 * dist + u * (py.max() + py.min()) / 2 * dist
    eye = cen + d * dist; cam = np.concatenate([eye, r, u, f, [t * asp, t]]).astype(np.float32); rig = RIGS[light]; wc = np.array(rig['world']) * 1.5
    L = np.array([[*(lc + np.array(dd) * rad * 1.7), *(np.array(c) * pw * rad * rad * .62 * gain), sz * rad * 1.1] for dd, c, pw, sz in rig['lights']], np.float32); env = np.concatenate([wc * 2.2 + .012, wc * .6 + .004, wc * 1.6 + .01]).astype(np.float32)
    if bg is None:
        bg = np.array(rig['world']) * .8 + .004
    out = np.zeros((h, w, 3), np.float32); yy = np.linspace(1.5, .6, h)[:, None, None]; out[:] = np.asarray(bg, np.float32) * yy; zb = np.zeros((h, w), np.float32)
    D = [load(s) for s in sets]; pf = C.POINTER(C.c_float); arr = lambda k: (pf * len(D))(*[x[k].ctypes.data_as(pf) for x in D]); g = lambda x: np.ascontiguousarray(x, np.float32).ctypes.data_as(pf)
    P_, N_, U_ = (np.ascontiguousarray(x.reshape(len(P), -1), np.float32) for x in (P, N, U)); M_ = np.ascontiguousarray(M)
    _L().preview(P_.ctypes.data_as(pf), N_.ctypes.data_as(pf), U_.ctypes.data_as(pf), M_.ctypes.data_as(C.POINTER(C.c_int32)), len(P), g(cam), w, h, arr('albedo'), arr('nrm'), arr('mask'), D[0]['off'].ctypes.data_as(C.POINTER(C.c_int64)), D[0]['S'], D[0]['lv'], g(L), len(L), g(env), C.c_float(emit), out.ctypes.data_as(pf), zb.ctypes.data_as(pf))
    if ss > 1:
        out = np.minimum(out, 12); out = out.reshape(size[1], ss, size[0], ss, 3).mean((1, 3))
    if bloom:
        import cv2
        b = np.maximum(out - .9, 0); acc = sum(cv2.GaussianBlur(b, (0, 0), s * size[1] / 360) * k for s, k in ((2, .5), (6, .3), (18, .2))); out = out + acc * bloom
    return (np.clip(tonemap(out), 0, 1) * 255 + .5).astype(np.uint8)


def sheet(images, cols, path, labels=None, pad=4):
    h, w = images[0].shape[:2]; rows = -(-len(images) // cols); S = Image.new('RGB', (cols * (w + pad) - pad, rows * (h + pad) - pad), (0, 0, 0))
    for i, im in enumerate(images):
        q = Image.fromarray(im)
        if labels:
            ImageDraw.Draw(q).text((6, 4), labels[i], fill=(150, 155, 165))
        S.paste(q, ((i % cols) * (w + pad), (i // cols) * (h + pad)))
    S.save(path)
