"""Quick previews with the native renderer: line-ups, turntables, posed frames. Not a beauty renderer; use cycles_review.py for that."""
import numpy as np
from PIL import Image
from . import fast

LIGHTS = {  # centre, half-u, half-v, colour, visible(2)
    'studio': [([-2.2, 2.6, 2.4], 1.0, 1.0, [9, 8.5, 8]), ([2.6, 1.8, 1.6], .5, 1.1, [2.2, 2.6, 3.4]), ([1.2, 2.6, -2.6], 1.2, .5, [7, 7.5, 9])],
    'neon': [([-2.4, 1.9, 1.2], .5, 1.2, [14, 1.2, 9]), ([2.5, 1.7, .9], .4, 1.2, [.7, 9, 11]), ([.6, 2.9, -2.4], 1.0, .4, [15, 7.5, 3.0])],
    'warm': [([-1.8, 2.4, 2.2], .7, .7, [13, 7.2, 3.2]), ([2.6, 1.6, -1.2], .4, 1.1, [1.0, 5, 8]), ([-2.0, 2.2, -2.2], .5, .8, [8, 1.2, 6])],
    'cold': [([.4, 3.6, 1.0], .8, .8, [12, 13, 15]), ([2.6, 1.6, -1.4], .3, 1.2, [9, .9, 1.1]), ([-2.6, 1.8, -1.0], .4, 1.2, [2.5, 3.2, 5])],
}
ENV = {'studio': [.30, .31, .34, .20, .20, .22, .10, .10, .11, .35], 'neon': [.05, .055, .10, .05, .035, .075, .035, .02, .04, .35], 'warm': [.05, .055, .09, .06, .045, .05, .04, .025, .02, .35], 'cold': [.10, .11, .13, .06, .065, .08, .02, .02, .025, .35]}


def light_array(name, at=(0, 0, 0), scale=1.0):
    out = []
    for c, a, b, col in LIGHTS[name]:
        c = np.array(c, float); tgt = np.array([0, 1.1, 0]); n = tgt - c; n /= np.linalg.norm(n); u = np.cross([0, 1, 0], n); u /= np.linalg.norm(u); v = np.cross(n, u)
        out.append([*(c + at), *(u * a), *(v * b), *(np.array(col) * scale), 0])
    return np.array(out, np.float32)


def camera(eye, target, fov=30, ortho=0):
    e = np.array(eye, float); d = np.array(target, float) - e; d /= np.linalg.norm(d); r = np.cross(d, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, d)
    return np.array([*e, *r, *u, *d, np.tan(np.radians(fov) / 2), ortho], np.float32)


def tonemap(h, exposure=1.0, bloom=.12):
    from scipy.ndimage import gaussian_filter
    c = np.nan_to_num(h[..., :3]) * exposure
    if bloom:
        b = np.minimum(np.maximum(c - 1.0, 0), 12); s = c.shape[0] / 540
        c = c + bloom * sum(np.stack([gaussian_filter(b[..., k], r * s) for k in range(3)], -1) for r in (3, 9, 24))
    a = c * (2.51 * c + .03) / (c * (2.43 * c + .59) + .14); a = np.clip(a, 0, 1); return (np.where(a < .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055) * 255 + .5).astype(np.uint8)


class Scene:
    """Collects posed meshes, then renders them together."""

    def __init__(s): s.V, s.N, s.U, s.F, s.M, s.tex, s.mats, s.n = [], [], [], [], [], [], [], 0

    def add(s, V, N, F, U=None, tex=None, color=(.5, .5, .55), rough=.55, metal=0.0, glow=(1, 1, 1), glow_amt=6.0):
        s.V.append(V); s.N.append(N); s.U.append(U if U is not None else np.zeros((len(V), 2))); s.F.append(np.asarray(F) + s.n); s.M.append(np.full(len(F), len(s.mats), np.int32)); s.n += len(V)
        s.tex.append(tex); s.mats.append([*(color if tex is None else (1, 1, 1)), rough, metal, *glow, glow_amt, 0 if tex is None else 1, 0, 0]); return s

    def floor(s, y=0.0, r=30, color=(.03, .03, .04), rough=.22):
        return s.add(np.array([[-r, y, -r], [-r, y, r], [r, y, r], [r, y, -r]], float), np.tile([0, 1.0, 0], (4, 1)), [[0, 1, 2], [0, 2, 3]], color=color, rough=rough)

    def render(s, cam, W=480, H=270, spp=4, lights='studio', exposure=1.0, at=(0, 0, 0), ao=1.0, bloom=.12, raw=False, extra_lights=None):
        b = fast.Bvh(np.concatenate(s.V), np.concatenate(s.F)); L = light_array(lights, at)
        if extra_lights is not None: L = np.concatenate([L, np.asarray(extra_lights, np.float32)])
        h, ids = fast.render(b, np.concatenate(s.N), np.concatenate(s.U), np.concatenate(s.M), s.tex, np.array(s.mats), cam, W, H, spp, L, ENV[lights], ao)
        return (h, ids) if raw else tonemap(h, exposure, bloom)


def save(img, path): Image.fromarray(img).save(path)


def sheet(ims, cols, path=None, pad=2):
    h, w = ims[0].shape[:2]; rows = -(-len(ims) // cols); o = np.zeros((rows * (h + pad) - pad, cols * (w + pad) - pad, 3), np.uint8) + 24
    for i, im in enumerate(ims): y, x = (i // cols) * (h + pad), (i % cols) * (w + pad); o[y:y + im.shape[0], x:x + im.shape[1]] = im
    if path: save(o, path)
    return o
