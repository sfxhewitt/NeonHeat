"""Develops nhkit's raw previews the way the game does (src/render/post, sky from src/render/glsl/emit.ts): cloud sky, height fog
out to 400 m, light haze with the game's own formulas and its limit of 16 lamps, the key light marched through the vanes, bloom,
vignette and the `helipad` grade. A skyline cannot be judged with a fog that stops at 80 m."""
import json
import math
import os

import numpy as np
from nhkit import geo as G, mats, preview

FLASH = False
RAIN = False


def _post():
    with open(os.path.join(mats.APP, 'content', 'post.json')) as f:
        c = json.load(f)
    g = {**c['defaults'], **c['grades'].get('helipad', {})}
    return c, g


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fbm(u, v, seed=3, octaves=4, cells=5):
    """Tiling cloud noise, 0..1, period 1."""
    import cv2
    shape = np.shape(u)
    if len(shape) != 2 or max(shape) > 30000:  # OpenCV wants pictures, not lists
        m = int(np.prod(shape))
        k = math.ceil(m / 2048)
        pad = lambda a: np.pad(np.ravel(a), (0, k * 2048 - m)).reshape(k, 2048)
        return fbm(pad(u), pad(v), seed, octaves, cells).ravel()[:m].reshape(shape)
    rng = np.random.default_rng(seed)
    out, amp, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        n = cells * 2 ** o
        t = rng.random((n, n)).astype(np.float32)
        t = np.pad(t, ((0, 2), (0, 2)), 'wrap')
        x, y = np.mod(u, 1) * n, np.mod(v, 1) * n
        out = out + amp * cv2.remap(t, x.astype(np.float32), y.astype(np.float32), cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    return np.clip(((out / tot) - 0.5) * 1.5 + 0.5, 0, 1)


def sky(level, d):
    f = level.fog_spec['color']
    lo, hi = f * (2.4, 2.2, 2.2), f * (0.5, 0.55, 0.7)
    h = np.maximum(d[..., 2], 0)
    c = lo + (hi - lo) * (h ** 0.42)[..., None]
    q = d[..., [0, 1]] / (h + 0.22)[..., None]
    n = fbm(q[..., 0] * 0.055, -q[..., 1] * 0.055) * 0.6 + fbm(q[..., 1] * 0.16, q[..., 0] * 0.16, 8) * 0.4
    cloud = ss(0.35, 0.8, n)
    c = c * (0.75 + cloud * 1.1)[..., None]
    if FLASH:
        c = c + np.array([0.5, 0.62, 1.0]) * (0.5 * (0.25 + cloud * 1.3) * (0.3 + 0.7 * h))[..., None]
    dn = np.clip(-d[..., 2] * 6, 0, 1)[..., None]
    return c * (1 - dn) + lo * 0.35 * dn


class Air:
    def __init__(self, level, cam):
        s = level.fog_spec
        self.de, self.fa, self.base, self.cam = s['density'], s['falloff'], s['base'], cam

    def at(self, z):
        return self.de * np.exp(np.clip(-self.fa * (z - self.base), -12, 1))

    def depth(self, dz, t):
        k = self.fa * dz * t
        f = np.where(np.abs(k) < 1e-3, 1 - 0.5 * k, (1 - np.exp(-np.clip(k, -30, 30))) / np.where(np.abs(k) < 1e-3, 1, k))
        return self.at(self.cam[2]) * t * f


def _cone(oc, V, c, D, ta, tb):
    mv, dv, md, mm, c2 = -oc @ V, D @ V, -(D @ oc), oc @ oc, c * c
    a, b, k = dv * dv - c2, dv * mv - c2 * md, mv * mv - c2 * mm
    disc = b * b - a * k
    ok = disc > 0
    s = np.sqrt(np.maximum(disc, 0))
    a = np.where(np.abs(a) < 1e-5, 1e-5, a)
    t1, t2 = (-b - s) / a, (-b + s) / a
    lo, hi = np.minimum(t1, t2), np.maximum(t1, t2)
    inside = a < 0
    ok &= ~(inside & (mv + 0.5 * (lo + hi) * dv <= 0))
    ta2 = np.where(inside, np.maximum(ta, lo), np.where(dv > 0, np.maximum(ta, hi), ta))
    tb2 = np.where(inside, np.minimum(tb, hi), np.where(dv > 0, tb, np.minimum(tb, lo)))
    return ta2, tb2, ok & (tb2 > ta2)


def _point_lobe(s, d2, i2):
    i = 1 / np.sqrt(d2)
    return np.arctan(s * i) * i - s * i2 * (2 - i2 * (d2 + s * s / 3))


def _line_lobe(u, d2, i2):
    q = np.sqrt(d2 + u * u)
    a = np.arcsinh(u / np.sqrt(d2))
    return a - i2 * (u * q + d2 * a) + i2 * i2 * (0.25 * u * q ** 3 + 0.375 * d2 * (u * q + d2 * a))


def haze(level, L, V, cam, D, T, air):
    """One lamp's scattered light along the rays D (unit) up to T metres: the closed forms of glsl/volumetric.ts."""
    oc = L.pos - cam
    R = L.range * V['haloRange']
    i2, soft = 1 / (R * R), V['soft'] ** 2
    od = D @ oc
    if L.type == 'tube':
        h = max(float(np.linalg.norm(L.dir)), 0.02)
        U = L.dir / h
        ud, ou = D @ U, float(oc @ U)
        s2 = np.maximum(1 - ud * ud, 0.004)
        s = np.sqrt(s2)
        t0 = (od - ou * ud) / s2
        w = D * t0[..., None] - oc
        w = w - U * (w @ U)[..., None]
        d2 = (w * w).sum(-1) + soft
        ok = d2 * i2 < 1
        half = np.sqrt(np.maximum(R * R - d2, 0)) / s
        seg = h * np.abs(ud) + R
        ta, tb = np.maximum(np.maximum(0, t0 - half), od - seg), np.minimum(np.minimum(T, t0 + half), od + seg)
        ok &= tb > ta
        at = np.clip(t0, ta, np.maximum(tb, ta))
        v = at * ud - ou
        q = np.sqrt(d2 + (at - t0) ** 2 * s2)
        ends = (np.arctan((h - v) / q) + np.arctan((h + v) / q)) / math.pi
        k = 0.25 * ends * (_line_lobe((tb - t0) * s, d2, i2) - _line_lobe((ta - t0) * s, d2, i2)) / s
    else:
        d2 = np.maximum(oc @ oc - od * od, 0) + soft
        ok = d2 * i2 < 1
        half = np.sqrt(np.maximum(R * R - d2, 0))
        ta, tb = np.maximum(0, od - half), np.minimum(T, od + half)
        ok &= tb > ta
        edge = 1.0
        if L.type == 'spot':
            c = math.cos(L.cone)
            ta, tb, o2 = _cone(oc, L.dir, c, D, ta, tb)
            ok &= o2
            m = G.unit(D * (0.5 * (ta + tb))[..., None] - oc)
            edge = ss(c, c + (1 - c) * 0.7, m @ L.dir) * 2
        at = np.clip(od, ta, np.maximum(tb, ta))
        k = edge * 0.0795775 * (_point_lobe(tb - od, d2, i2) - _point_lobe(ta - od, d2, i2))
    k = np.where(ok & (k > 0), k, 0)
    lv = 1.0 if L.group < 0 else level.groups[L.group]['max']
    col = L.color * L.intensity * V[L.type] * lv
    return (k * air.at(cam[2] + D[..., 2] * at) * np.exp(-air.depth(D[..., 2], at)))[..., None] * col


def shafts(level, V, cam, D, T, air):
    import cv2
    k = level.key
    sh, sw = T.shape
    hh, hw = sh // 2, sw // 2
    d, t_ = D[::2, ::2][:hh, :hw].reshape(-1, 3), np.minimum(T[::2, ::2][:hh, :hw].ravel(), 48.0)
    oc, R = k['pos'] - cam, k['range']
    kd, c = G.unit(k['target'] - k['pos']), math.cos(k['angle'])
    od = d @ oc
    d2 = oc @ oc - od * od
    half = np.sqrt(np.maximum(R * R - d2, 0))
    ta, tb, ok = _cone(oc, kd, c, d, np.maximum(0, od - half), np.minimum(t_, od + half))
    ok &= d2 < R * R
    n = 16
    dt = np.where(ok, (tb - ta) / n, 0)
    jit = np.random.default_rng(3).random(len(d))
    bvh = preview.occluders(level)
    tot, lit = np.zeros(len(d)), np.zeros(len(d))
    for i in range(n):
        p = cam + d * (ta + dt * (i + jit))[:, None]
        l_ = p - k['pos']
        r2 = (l_ * l_).sum(1)
        x = r2 / R ** 2
        a = np.where(ok, (1 - x) ** 2 / np.maximum(r2, 0.2) * ss(c, c + (1 - c) * 0.35, (l_ @ kd) / np.sqrt(np.maximum(r2, 1e-6))), 0)
        m = fbm(p[:, 0] * V['smokeScale'], (p[:, 1] + p[:, 2] * 1.7) * V['smokeScale'], 5, 3, 4)
        a = a * air.at(p[:, 2]) * (1 - V['smoke'] + V['smoke'] * (m * 2) ** 2)
        tot += a
        for j in np.flatnonzero(a > 1e-7):
            ln = math.sqrt(r2[j])
            if bvh.ray_cast(k['pos'], l_[j] / ln, ln - 0.03)[0] is None:
                lit[j] += a[j]
    lit = lit * (lit / np.maximum(tot, 1e-9)) ** V['cut'] / (1 + np.maximum(tb - ta, 0) / V['saturate'])
    ld = G.unit(d * (0.5 * (ta + tb))[:, None] - oc)
    g = V['forward']
    q = 1 + g * g + 2 * g * (d * ld).sum(1)
    ph = 0.0795775 * (1 - g * g) / (q * np.sqrt(q))
    v = np.where(ok, lit * dt * ph * np.exp(-air.depth(d[:, 2], 0.5 * (ta + tb))), 0).reshape(hh, hw)
    v = cv2.GaussianBlur(cv2.resize(v.astype(np.float32), (sw, sh), interpolation=cv2.INTER_LINEAR), (0, 0), 1.0)
    return v[..., None] * k['color'] * k['intensity'] * k['volumetric'] * V['key']


def pick(level, V, cam, D, count=16):
    """The lamps the game would draw haze for, best first."""
    ax = G.unit(D.reshape(-1, 3).mean(0))
    wide = float(np.arccos(np.clip((D.reshape(-1, 3) @ ax).min(), -1, 1)))
    out = []
    for L in level.store.lights:
        if not L.volumetric or L.intensity <= 0 or (L.group == 0 and not FLASH):
            continue
        g = level.groups[L.group]['max'] if L.group >= 0 else 1
        lum = L.intensity * g * float(L.color.max())
        reach = L.range * V['haloRange']
        half = float(np.linalg.norm(L.dir)) if L.type == 'tube' else 0.0
        o = L.pos - cam
        dist = float(np.linalg.norm(o))
        if dist > reach + half and math.acos(np.clip(float(o @ ax) / dist, -1, 1)) > wide + math.asin(min(1, (reach + half) / dist)):
            continue
        near = max(0.0, dist - half)
        out.append((lum * reach ** 2 / (near ** 2 + reach ** 2), L))
    out.sort(key=lambda x: -x[0])
    return [L for _, L in out[:count]], len(out)


def film(x, g):
    """grade.ts without its gamut search."""
    ev = 2 ** g['exposure']
    w = ev * np.array([2 ** (0.5 * g['temp'] + 0.25 * g['tint']), 2 ** (-0.25 * g['tint']), 2 ** (-0.5 * g['temp'] + 0.25 * g['tint'])])
    lum = np.array([0.2126, 0.7152, 0.0722])
    w = w / ((w @ lum) / ev)
    c = np.maximum(x, 0) * w
    m = c.max(-1)
    r = (c / np.maximum(m, 1e-9)[..., None]) ** 2
    n = np.maximum(m * np.sqrt(np.cbrt((r ** 3).sum(-1) / 3)) * 0.5 + m * 0.5, 1e-9)
    a, ad, h = g['contrast'], g['contrast'] * g['shoulder'], g['white']
    b = (g['mid'] * h ** a - 0.18 ** a) / (g['mid'] * (h ** ad - 0.18 ** ad))
    t = np.minimum(1, n ** a / (n ** ad * b + (h ** a - b * h ** ad)))
    y = c * (t / n)[..., None]
    M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
    M2 = np.array([[0.2104542553, 0.793617785, -0.0040720468], [1.9779984951, -2.428592205, 0.4505937099], [0.0259040371, 0.7827717662, -0.808675766]])
    lab = np.cbrt(np.maximum(y @ M1.T, 0)) @ M2.T
    e = np.clip((np.log2(n) - g['burnout'][0]) / (g['burnout'][1] - g['burnout'][0]), 0, 1)
    wb = e ** 3 * (e * (6 * e - 15) + 10)
    ch = np.hypot(lab[..., 1], lab[..., 2])
    dull = g['mute'] + (1 - g['mute']) * ss(0.04, 0.16, ch)
    keep = (1 - wb) * (1 - 0.12 * wb) * g['saturation'] * dull
    lab = np.stack([lab[..., 0] * (1 - wb) + np.cbrt(t) * wb, lab[..., 1] * keep, lab[..., 2] * keep], -1)
    lin = (lab @ np.linalg.inv(M2).T) ** 3 @ np.linalg.inv(M1).T
    grey = np.maximum(lab[..., :1], 0) ** 3
    lo, hi = lin.min(-1, keepdims=True), lin.max(-1, keepdims=True)  # pull stray colours back towards their grey
    s = np.minimum(1, np.minimum(np.where(lo < 0, grey / np.maximum(grey - lo, 1e-9), 1), np.where(hi > 1, (1 - grey) / np.maximum(hi - grey, 1e-9), 1)))
    lin = np.clip(grey + (lin - grey) * np.clip(s, 0, 1), 0, 1)
    y = lin @ lum
    hh = ss(0.08, 0.7, y) * (1 - ss(0.78, 0.98, y))
    sh = 1 - ss(0, 0.22, y)
    H, S = np.array(g['highlights']) / (np.array(g['highlights']) @ lum), np.array(g['shadows']) / (np.array(g['shadows']) @ lum)
    lin = lin * (1 + (H - 1) * hh[..., None]) * (1 + (S - 1) * sh[..., None])
    e = mats.linear_to_srgb(lin) * np.array(g['gain'])
    lf = np.array(g['lift'])
    e = np.clip(e + lf * (1 - e), 0, 1)
    return e ** (1 / np.array(g['gamma']))


def streaks(img, cam, D, dist, w, h, seed=5):
    """Rain, roughly as FX draws it: only for pictures meant to be shown."""
    import cv2
    rng = np.random.default_rng(seed)
    lay = np.zeros((h, w), np.float32)
    for _ in range(int(900 * w * h / (960 * 440))):
        z = rng.uniform(1.2, 7.5)
        x, y = rng.uniform(-40, w), rng.uniform(-40, h)
        ln = h * 0.26 / z / 0.9753
        cv2.line(lay, (int(x * 8), int(y * 8)), (int((x + ln * 0.24) * 8), int((y + ln) * 8)), float(rng.uniform(0.25, 1.0) / z ** 0.6), 1, cv2.LINE_AA, 3)
    lay = cv2.GaussianBlur(lay, (0, 0), 0.6)
    air = cv2.GaussianBlur(img.astype(np.float32), (0, 0), h / 14)
    return img + lay[..., None] * (air * 0.9 + np.array([0.012, 0.016, 0.026]))


def develop(level, rgb, z, cam, target, fov, clean=False):
    import cv2
    c, g = _post()
    V = c['volumetrics']
    h, w = rgb.shape[:2]
    rgb = np.minimum(np.nan_to_num(rgb, posinf=60, neginf=0), 60).astype(np.float32)
    f = G.unit(target - cam)
    r = G.unit(np.cross(f, G.UP))
    u = np.cross(r, f)
    ty = math.tan(math.radians(fov) / 2)

    def rays(sw, sh):
        xs, ys = np.meshgrid((np.arange(sw) + 0.5) / sw * 2 - 1, 1 - (np.arange(sh) + 0.5) / sh * 2)
        d = f + xs[..., None] * r * ty * w / h + ys[..., None] * u * ty
        ln = np.linalg.norm(d, axis=-1)
        return d / ln[..., None], ln
    D, ln = rays(w, h)
    dist = np.minimum(z * ln, 1e4)
    rgb = np.where((z > 1e4)[..., None], sky(level, D), rgb)
    air = Air(level, cam)
    if not clean:
        fog = np.minimum(1 - np.exp(-air.depth(D[..., 2], np.minimum(dist, 400))), V['maxFog'])[..., None]
        k = 3
        sw, sh = w // k, h // k
        d2, _ = rays(sw, sh)
        t2 = np.minimum(cv2.resize(dist.astype(np.float32), (sw, sh), interpolation=cv2.INTER_NEAREST), 120.0)
        lamps, n = pick(level, V, cam, d2)
        light = sum((haze(level, L, V, cam, d2, t2, air) for L in lamps), np.zeros((sh, sw, 3)))
        if level.key and level.key['volumetric'] > 0:
            light = light + shafts(level, V, cam, d2, t2, air)
        light = cv2.resize(light.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
        rgb = rgb * (1 - fog) + level.fog_spec['color'] * fog + light
        if RAIN:
            rgb = streaks(rgb, cam, D, dist, w, h)
        rgb = rgb.astype(np.float32)
        B = c['bloom']
        ws = np.array(B['weights']) / sum(B['weights'])
        lev, acc = rgb / (1 + 0.6 * rgb.max(-1, keepdims=True)), np.zeros_like(rgb)
        for i, x in enumerate(ws):
            lev = cv2.pyrDown(lev)
            if i == 0:  # undo the weighting that keeps single sparks from flaring
                lev = lev / np.maximum(1 - 0.6 * lev.max(-1, keepdims=True), 0.12)
            acc = acc + x * cv2.resize(cv2.GaussianBlur(lev, (0, 0), 1.0), (w, h), interpolation=cv2.INTER_LINEAR)
        rgb = rgb + (acc * np.array(B['tint']) - rgb) * B['strength']
        xs, ys = np.meshgrid((np.arange(w) + 0.5) / w - 0.5, (np.arange(h) + 0.5) / h - 0.5)
        rr = np.hypot(xs * w / h, ys) / math.hypot(0.5 * w / h, 0.5)
        vg = c['vignette']
        rgb = rgb * (1 - vg['amount'] * ss(vg['start'], vg['end'], rr))[..., None]
    return (np.clip(film(rgb * level.exposure, g), 0, 1) * 255 + 0.5).astype(np.uint8)
