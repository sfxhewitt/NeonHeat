"""Tools for building tiling PBR materials: periodic noise, scan loading, slopes, grading, AVIF output.

Conventions. Working size is S = 2048, output 1024. Images are float32, row 0 = top (v = 1). A surface is a dict:
  a  linear RGB albedo (H, W, 3)          r  perceptual roughness (H, W)
  p  slope to the right, -dh/dx (= n.x/n.z)     q  slope up, -dh/dy with y up (= n.y/n.z, OpenGL)
Everything wraps on both axes. All randomness is seeded, so a rebuild gives the same files.
"""
from __future__ import annotations

import io
import os

import cv2
import numpy as np
from PIL import Image

S = 2048
SRC = os.environ.get("NH_TEX_SRC", "/tmp/nh/tex/src")
f32 = np.float32
cv2.setNumThreads(2)


# ------------------------------------------------------------------ colour
def lin(c):
    c = np.asarray(c, f32)
    return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4).astype(f32)


def srgb(c):
    c = np.clip(np.asarray(c, f32), 0, None)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-8), 1 / 2.4) - 0.055).astype(f32)


def hexlin(h):
    h = h.lstrip("#")
    return lin(np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], f32))


def luma(a):
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722


def desat(a, k):
    """k = 0 keeps the colour, 1 = grey."""
    y = luma(a)[..., None]
    return a * (1 - k) + y * k


def set_mean(a, target):
    """Scale so that the mean luminance is `target`."""
    return a * (target / max(1e-6, float(luma(a).mean())))


def contrast(x, k, pivot=None):
    m = float(x.mean()) if pivot is None else pivot
    return m + (x - m) * k


def tint(a, rgb):
    """Multiply by a colour of luminance 1, so the brightness stays put."""
    c = np.asarray(rgb, f32)
    return a * (c / max(1e-6, float(c @ np.array([0.2126, 0.7152, 0.0722], f32))))


# ------------------------------------------------------------------ small maths
def sat(x):
    return np.clip(x, 0, 1)


def smooth(a, b, x):
    t = sat((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    if getattr(a, "ndim", 0) == 3 and getattr(t, "ndim", 0) == 2:
        t = t[..., None]
    elif getattr(b, "ndim", 0) == 3 and getattr(t, "ndim", 0) == 2:
        t = t[..., None]
    return (a * (1 - t) + b * t).astype(f32)


def norm01(x, lo=1.0, hi=99.0):
    a, b = np.percentile(x[::4, ::4], [lo, hi])
    return sat((x - a) / max(1e-9, b - a)).astype(f32)


def unit(x):
    """Zero mean, unit deviation."""
    return ((x - x.mean()) / max(1e-9, x.std())).astype(f32)


def blur(x, sx, sy=None):
    """Gaussian blur that wraps."""
    sy = sx if sy is None else sy
    if max(sx, sy) < 12:
        k = int(np.ceil(max(sx, sy) * 4)) + 2
        y = np.pad(x, ((k, k), (k, k)) + ((0, 0),) * (x.ndim - 2), mode="wrap")
        y = cv2.GaussianBlur(y, (0, 0), sigmaX=max(sx, 1e-3), sigmaY=max(sy, 1e-3), borderType=cv2.BORDER_REFLECT)
        return y[k:-k, k:-k].astype(f32)
    h, w = x.shape[:2]
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    g = np.exp(-2 * (np.pi ** 2) * ((fx * sx) ** 2 + (fy * sy) ** 2))
    if x.ndim == 3:
        return np.stack([np.fft.irfft2(np.fft.rfft2(x[..., i]) * g, s=(h, w)) for i in range(x.shape[2])], -1).astype(f32)
    return np.fft.irfft2(np.fft.rfft2(x) * g, s=(h, w)).astype(f32)


def flatten(x, sigma, k):
    """Take out blotches wider than sigma px (k = how much), keep the mean."""
    lo = blur(x, sigma)
    m = x.mean(axis=(0, 1), keepdims=True) if x.ndim == 3 else x.mean()
    return x - (lo - m) * k


def flatten_mul(x, sigma, k):
    """Same, multiplicative: right for albedo."""
    lo = np.maximum(blur(x, sigma), 1e-4)
    m = x.mean(axis=(0, 1), keepdims=True) if x.ndim == 3 else x.mean()
    return (x * np.power(m / lo, k)).astype(f32)


# ------------------------------------------------------------------ periodic noise
def rng(seed):
    return np.random.default_rng(seed)


def spectral(seed, beta=2.0, lo=1.0, hi=None, ax=1.0, ay=1.0, n=S):
    """Periodic noise with amplitude 1/f^(beta/2), unit deviation. lo..hi: cycles per tile. Below 1, ax makes features
    wide and ay makes them tall; above 1 the opposite."""
    g = rng(seed)
    hi = hi or n / 2
    fy = np.fft.fftfreq(n)[:, None] * n / ay
    fx = np.fft.rfftfreq(n)[None] * n / ax
    f = np.hypot(fx, fy)
    f[0, 0] = 1
    amp = np.where((f >= lo) & (f <= hi), np.power(f, -beta / 2), 0)
    amp = amp * np.exp(-np.power(f / hi, 4))
    ph = g.standard_normal((n, n)).astype(f32)
    z = np.fft.irfft2(np.fft.rfft2(ph) * amp, s=(n, n))
    return unit(z)


def warp(x, dx, dy, interp=cv2.INTER_LINEAR):
    """Sample x at (col + dx, row + dy), wrapping."""
    h, w = x.shape[:2]
    gy, gx = np.mgrid[0:h, 0:w].astype(f32)
    mx = np.mod(gx + dx, w).astype(f32)
    my = np.mod(gy + dy, h).astype(f32)
    pad = 4
    y = np.pad(x, ((pad, pad), (pad, pad)) + ((0, 0),) * (x.ndim - 2), mode="wrap")
    return cv2.remap(y, mx + pad, my + pad, interp)


def worley(seed, cells, n=S, jitter=1.0, k=2, aspect=1.0):
    """Distances to the k nearest feature points (in tiles) and the id of the nearest; periodic."""
    from scipy.spatial import cKDTree
    g = rng(seed)
    cy = max(1, int(round(cells * aspect)))
    iy, ix = np.mgrid[0:cy, 0:cells]
    pts = np.stack([(ix + 0.5 + jitter * (g.random(ix.shape) - 0.5)) / cells, (iy + 0.5 + jitter * (g.random(iy.shape) - 0.5)) / cy], -1).reshape(-1, 2)
    tree = cKDTree(np.mod(pts, 1.0), boxsize=1.0)
    m = 1024 if n > 1024 else n
    yy, xx = np.mgrid[0:m, 0:m]
    d, i = tree.query(np.stack([(xx + 0.5) / m, (yy + 0.5) / m], -1).reshape(-1, 2), k=k, workers=2)
    d = d.reshape(m, m, k).astype(f32)
    i = i.reshape(m, m, k)[..., 0] if k > 1 else i.reshape(m, m)
    if m != n:
        d = cv2.resize(np.pad(d, ((8, 8), (8, 8), (0, 0)), mode="wrap"), (n + 16 * n // m, n + 16 * n // m), interpolation=cv2.INTER_CUBIC)
        o = 8 * n // m
        d = d[o:-o, o:-o]
        i = np.repeat(np.repeat(i, n // m, 0), n // m, 1)
    return d, i, len(pts)


def white(seed, n=S):
    return rng(seed).random((n, n), dtype=f32)


# ------------------------------------------------------------------ scans
def load(asset, m, size=S):
    """One map of a scan at size x size. A 2:1 scan is stacked twice, the second copy shifted sideways."""
    im = Image.open(f"{SRC}/{asset}/{m}.jpg")
    if m in ("Color", "NormalGL"):
        im = im.convert("RGB")
    a = np.asarray(im).astype(f32)
    if a.ndim == 3 and m not in ("Color", "NormalGL"):
        a = a[..., 0]
    a /= 65535.0 if a.max() > 256 else 255.0
    h, w = a.shape[:2]
    if w == 2 * h:
        a = np.concatenate([a, np.roll(a, w * 9 // 20, axis=1)], 0)
    if a.shape[0] != size:
        a = cv2.resize(a, (size, size), interpolation=cv2.INTER_AREA)
    return a


def scan(asset, disp=False):
    n = load(asset, "NormalGL") * 2 - 1
    z = np.maximum(n[..., 2], 0.15)
    s = {"a": lin(load(asset, "Color")), "r": load(asset, "Roughness"), "p": n[..., 0] / z, "q": n[..., 1] / z}
    s["p"] = s["p"] - s["p"].mean()
    s["q"] = s["q"] - s["q"].mean()
    if disp:
        s["h"] = load(asset, "Displacement")
    if os.path.exists(f"{SRC}/{asset}/AmbientOcclusion.jpg"):
        s["ao"] = load(asset, "AmbientOcclusion")
    if os.path.exists(f"{SRC}/{asset}/Metalness.jpg"):
        s["m"] = load(asset, "Metalness")
    return s


# ------------------------------------------------------------------ geometry
def slopes(h, metres):
    """Height field in metres -> (p, q)."""
    d = metres / h.shape[0]
    p = -(np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * d)
    q = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * d)  # row grows downwards
    return p.astype(f32), q.astype(f32)


def add_height(s, h, metres, k=1.0):
    p, q = slopes(h, metres)
    s["p"] = s["p"] + p * k
    s["q"] = s["q"] + q * k
    return s


def cavity(h, sigma):
    """> 0 in hollows, < 0 on ridges, about -1..1."""
    c = blur(h, sigma) - h
    return np.clip(c / max(1e-9, 2.5 * c.std()), -1, 1).astype(f32)


def edt_wrap(mask, pad=256):
    """Distance in px to the nearest False pixel, wrapping."""
    m = np.pad(mask.astype(np.uint8), pad, mode="wrap")
    return cv2.distanceTransform(m, cv2.DIST_L2, 5)[pad:-pad, pad:-pad].astype(f32)


def drips(seed, n_drips, n=S, length=(0.1, 0.5), width=(2, 7), top=None, wobble=1.0):
    """Runs of dirty water: 0..1, wrapping. top: optional list of (x, y) in tiles where runs start."""
    g = rng(seed)
    out = np.zeros((n * 2, n), f32)
    for i in range(n_drips):
        if top is not None:
            x0, y0 = top[g.integers(len(top))]
            x0 = x0 * n + g.normal(0, 3)
            y0 = y0 * n
        else:
            x0, y0 = g.random() * n, g.random() * n
        L = int(n * g.uniform(*length))
        w = g.uniform(*width)
        t = np.linspace(0, 1, L)
        dx = np.cumsum(g.normal(0, 0.16 * wobble, L))
        m = min(25, L)
        dx = np.convolve(dx, np.ones(m) / m, mode="same")
        prof = (1 - t) ** 0.8 * smooth(0, 0.10, t) * g.uniform(0.35, 1.0)
        wid = w * (0.35 + 0.65 * smooth(0, 0.12, t)) * (1 - 0.55 * t)
        ys = (y0 + np.arange(L)).astype(int)
        r = int(np.ceil(w * 2.5))
        off = np.arange(-r, r + 1)
        cols = (x0 + dx)[:, None] + off[None]
        a = np.exp(-0.5 * (off[None] / wid[:, None]) ** 2) * prof[:, None]
        rows = np.repeat(ys[:, None] % (2 * n), len(off), 1)
        cc = np.mod(np.round(cols).astype(int), n)
        np.maximum.at(out, (rows, cc), a.astype(f32))
    return np.maximum(out[:n], out[n:])


def scratches(seed, count, n=S, length=(0.02, 0.2), width=(0.6, 1.6), curve=0.25, angle=None, spread=np.pi):
    """Thin scratch lines, 0..1, wrapping."""
    g = rng(seed)
    p = 512
    img = np.zeros((n + 2 * p, n + 2 * p), np.uint8)
    out = np.zeros((n, n), f32)
    for i in range(count):
        L = n * g.uniform(*length)
        th = g.random() * 2 * np.pi if angle is None else angle + g.normal(0, spread)
        k = g.normal(0, curve) / L
        m = max(6, int(L / 12))
        t = np.linspace(0, L, m)
        a = th + k * t
        x = g.random() * n + np.cumsum(np.cos(a)) * L / m
        y = g.random() * n + np.cumsum(np.sin(a)) * L / m
        pts = np.stack([x, y], -1)
        v = int(g.uniform(60, 255))
        w = g.uniform(*width)
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                q = pts + [ox + p, oy + p]
                if q[:, 0].max() < p or q[:, 0].min() > n + p or q[:, 1].max() < p or q[:, 1].min() > n + p:
                    continue
                cv2.polylines(img, [np.round(q * 16).astype(np.int32)], False, v, max(1, int(round(w))), cv2.LINE_AA, 4)
    out = img[p:-p, p:-p].astype(f32) / 255
    return out


# ------------------------------------------------------------------ units: slabs, tiles, bricks, planks
def units(rows, metres, joint, seed, wobble=0.0, n=S):
    """Lay out rectangular units. rows: list of (height, [(width), ...], offset), all in fractions of the tile, wrapping.
    Returns dict: id map, count, d = distance to the unit's edge in metres (0 at the joint's edge, negative inside the joint),
    u, v local coords in metres from the unit's centre, plus w, h of each unit. `wobble` metres of edge waviness."""
    ys = np.cumsum([0] + [r[0] for r in rows])
    ys = ys / ys[-1]
    yy = (np.arange(n, dtype=f32) + 0.5) / n
    X = np.tile(((np.arange(n, dtype=f32) + 0.5) / n)[None], (n, 1))
    Y = np.tile(yy[:, None], (1, n))
    if wobble:
        X = X + spectral(seed + 71, 2.4, 3, 90, n=n) * wobble / metres
        Y = Y + spectral(seed + 72, 2.4, 3, 90, n=n) * wobble / metres
    Yw = np.mod(Y, 1.0)
    row = np.clip(np.searchsorted(ys, Yw, side="right") - 1, 0, len(rows) - 1)
    ident = np.zeros((n, n), np.int32)
    d = np.zeros((n, n), f32)
    u = np.zeros((n, n), f32)
    v = np.zeros((n, n), f32)
    sizes = []
    base = 0
    for ri, (rh, widths, off) in enumerate(rows):
        m = row == ri
        xs = np.cumsum([0] + list(widths)).astype(f32)
        xs = xs / xs[-1]
        xx = np.mod(X[m] - off, 1.0)
        c = np.clip(np.searchsorted(xs, xx, side="right") - 1, 0, len(widths) - 1)
        ident[m] = base + c
        x0, x1 = xs[c], xs[c + 1]
        y0, y1 = ys[ri], ys[ri + 1]
        dx = np.minimum(xx - x0, x1 - xx) * metres
        dy = np.minimum(Yw[m] - y0, y1 - Yw[m]) * metres
        d[m] = np.minimum(dx, dy) - joint / 2
        u[m] = (xx - (x0 + x1) / 2) * metres
        v[m] = -(Yw[m] - (y0 + y1) / 2) * metres
        for i in range(len(widths)):
            sizes.append(((xs[i + 1] - xs[i]) * metres, (y1 - y0) * metres))
        base += len(widths)
    return {"id": ident, "n": base, "d": d, "u": u, "v": v, "size": np.array(sizes, f32)}


def per_unit(un, seed, lo=-1.0, hi=1.0, kind="uniform"):
    g = rng(seed)
    t = g.uniform(lo, hi, un["n"]) if kind == "uniform" else np.clip(g.normal(0, 1, un["n"]), -2.2, 2.2) * hi
    return t.astype(f32)[un["id"]]


def bevel(d, w):
    """0 at the joint's edge, 1 at w metres in: a round-over."""
    t = sat(d / w)
    return np.sqrt(np.maximum(0, 1 - (1 - t) ** 2)).astype(f32)


def sample_per_unit(x, un, seed, flip=True, rot=False):
    """Give every unit its own patch of a tiling map (list of maps -> list), so nothing repeats inside a tile."""
    g = rng(seed)
    n = x[0].shape[0]
    ox = g.integers(0, n, un["n"])[un["id"]]
    oy = g.integers(0, n, un["n"])[un["id"]]
    gy, gx = np.mgrid[0:n, 0:n]
    fx = (g.random(un["n"]) < 0.5)[un["id"]] if flip else np.zeros((n, n), bool)
    fy = (g.random(un["n"]) < 0.5)[un["id"]] if flip else np.zeros((n, n), bool)
    ix = np.mod(np.where(fx, -gx, gx) + ox, n)
    iy = np.mod(np.where(fy, -gy, gy) + oy, n)
    if rot:
        ix, iy = iy, ix
    out = [m[iy, ix] for m in x]
    return out, np.where(fx, -1, 1).astype(f32), np.where(fy, -1, 1).astype(f32)


# ------------------------------------------------------------------ output
def finish(s, size=1024, rmin=0.04, rmax=1.0, spec_aa=1.0):
    """2048 -> 1024. Slopes average; detail lost on the way down goes into the roughness, so highlights stay honest."""
    k = s["a"].shape[0] // size

    def down(x):
        return cv2.resize(x, (size, size), interpolation=cv2.INTER_AREA) if k > 1 else x
    a, p, q = down(s["a"]), down(s["p"]), down(s["q"])
    var = np.maximum(0, 0.5 * (down(s["p"] ** 2) - p ** 2 + down(s["q"] ** 2) - q ** 2))
    r = np.clip(s["r"], rmin, rmax)
    al = down(r * r)
    al = np.sqrt(al * al + 2 * np.minimum(var, 0.09) * spec_aa)
    r = np.sqrt(np.clip(al, rmin * rmin, rmax * rmax))
    L = 1 / np.sqrt(1 + p * p + q * q)
    return a, np.stack([p * L * 0.5 + 0.5, q * L * 0.5 + 0.5, r], -1).astype(f32)


def to8(x, seed=1):
    """Dither a little before rounding: smooth gradients in dark albedo band otherwise."""
    g = rng(seed)
    return np.clip(x * 255 + 0.5 + (g.random(x.shape[:2], dtype=f32)[..., None] - 0.5) * 0.5, 0, 255).astype(np.uint8)


def put(path, data):
    """Write beside the file, then swap: others read these while we work, and must never see half a file."""
    tmp = f"{os.path.dirname(path)}/.{os.path.basename(path)}.{os.getpid()}"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    return len(data)


def avif(img, quality, speed=4):
    b = io.BytesIO()
    (img if isinstance(img, Image.Image) else Image.fromarray(img)).save(b, "AVIF", quality=int(quality), subsampling="4:4:4", speed=speed, range="full", max_threads=2)
    return b.getvalue()


def save_avif(path, img8, quality, speed=4):
    return put(path, avif(img8, quality, speed))
