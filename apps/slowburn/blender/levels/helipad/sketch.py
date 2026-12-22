"""Quick look without Blender or the queue: a small rasteriser, every lamp of the level without shadows except the key light, one
mirror pass for the wet floors, then the same developer as the path-traced previews. Good for composition, colour and haze;
not for bounce light. About five seconds of CPU a picture."""
import ctypes
import math
import os
import subprocess

import numpy as np
from nhkit import geo as G, mats, scene

from . import develop

HERE = os.path.dirname(os.path.abspath(__file__))
_lib = None


def lib():
    global _lib
    if _lib is None:
        so = '/tmp/nh/helipad/raster.so'
        src = os.path.join(HERE, 'raster.c')
        if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
            os.makedirs(os.path.dirname(so), exist_ok=True)
            subprocess.run(['cc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', src, '-o', so, '-lm'], check=True)
        _lib = ctypes.CDLL(so)
    return _lib


class World:
    def __init__(self, level, hero=None):
        P = []  # geo, albedo rgb, wet, emission, metal, rough
        tab = mats.table()
        pic = None
        if mats.atlas()[1]:
            from PIL import Image
            pic = np.asarray(Image.open(mats._atlas_png(mats.atlas()[1])).convert('RGBA').resize((512, 512)), float) / 255
        for p in level.store.parts:
            g = p.geo
            if not len(g.t):
                continue
            if p.kind == 'static' or p.kind.startswith('gate_'):
                m = tab[p.mat]
                P.append((g, g.c[:, :3] * m['mean'], g.c[:, 3] * m['wetness'], np.zeros((len(g.v), 3)), m['metal'], m['rough'], p.shadow))
            elif p.kind == 'emit':
                e = g.c[:, :3] * g.c[:, 3:] * 32 * (level.groups[p.grp]['max'] if p.grp >= 0 else 1)
                if p.fx in (6, 7) and pic is not None:  # pictures: their average colour per corner is enough here
                    u0, v0, u1, v1 = g.uv[:, 0].min(), g.uv[:, 1].min(), g.uv[:, 0].max(), g.uv[:, 1].max()
                    if p.fx == 6 and len(g.v) == 4 or p.fx == 7:
                        b = pic[int(v0 * 511):int(v1 * 511) + 1, int(u0 * 511):int(u1 * 511) + 1, :3]
                        e = e * (b ** 2.2).mean((0, 1)) * 1.6
                P.append((g, np.zeros((len(g.v), 3)), np.zeros(len(g.v)), e, 0, 1, False))
        extra = [(pr.r, pr.pos, *q) for pr in level.store.props for q in scene.prop_geos(pr.type)]
        if hero is not None:
            extra += [(G.rot_matrix(hero[3]), np.array(hero[:3], float), *q) for q in scene.hero_geos()]
        for r, pos, g, m, tint in extra:
            mm = np.eye(4)
            mm[:3, :3], mm[:3, 3] = r, pos
            q = g.transformed(mm)
            t = tab[mats.index(m)]
            P.append((q, np.tile(t['mean'] * mats.color(tint), (len(q.v), 1)), np.zeros(len(q.v)), np.zeros((len(q.v), 3)), t['metal'], t['rough'], True))
        g = G.Geo.join([p[0] for p in P])
        self.v, self.n, self.t = g.v, g.n, g.t.astype(np.int32)
        self.alb, self.wet, self.emi = (np.concatenate([p[i] for p in P]) for i in (1, 2, 3))
        nv, nt = [len(p[0].v) for p in P], [len(p[0].t) for p in P]
        self.metal, self.rough = np.repeat([p[4] for p in P], nv), np.repeat([p[5] for p in P], nv)
        self.cast = np.repeat([p[6] for p in P], nt)
        self.level = level
        self.shadow = None

    def draw(self, eye, R, sx, sy, W, H, tris=None, cull=1, near=0.06):
        cam = ((self.v - eye) @ R.T).astype(np.float32)
        t = self.t if tris is None else self.t[tris]
        z = np.full(W * H, 1e10, np.float32)
        ids, bar = np.full(W * H, -1, np.int32), np.zeros(W * H * 3, np.float32)
        c, t = np.ascontiguousarray(cam), np.ascontiguousarray(t, np.int32)
        p = lambda a, k: a.ctypes.data_as(ctypes.POINTER(k))
        lib().raster(len(t), p(c, ctypes.c_float), p(t, ctypes.c_int), ctypes.c_float(sx), ctypes.c_float(sy), ctypes.c_float(near), cull, W, H, p(z, ctypes.c_float), p(ids, ctypes.c_int), p(bar, ctypes.c_float))
        return z, ids, bar.reshape(-1, 3), t

    def key_shadow(self):
        k = self.level.key
        f = G.unit(k['target'] - k['pos'])
        r = G.unit(np.cross(f, G.UP))
        R = np.stack([r, np.cross(r, f), f])
        S = 2048
        s = S / 2 / math.tan(min(k['angle'] * 1.12, 1.45))
        z, *_ = self.draw(k['pos'], R, s, s, S, S, self.cast, 0, 0.3)
        self.shadow = (R, s, S, z.reshape(S, S))

    def lit(self, p, n):
        """Key light at points: how much gets through, with a 3x3 soft edge."""
        k = self.level.key
        if self.shadow is None:
            self.key_shadow()
        R, s, S, z = self.shadow
        q = (p + n * 0.05 - k['pos']) @ R.T
        w = np.maximum(q[:, 2], 1e-3)
        x, y = S / 2 + q[:, 0] / w * s, S / 2 - q[:, 1] / w * s
        out = np.zeros(len(p))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                i, j = np.clip((x + dx * 1.3).astype(int), 0, S - 1), np.clip((y + dy * 1.3).astype(int), 0, S - 1)
                out += (z[j, i] > w - 0.06)
        l_ = k['pos'] - p
        r2 = (l_ * l_).sum(1)
        l_ = l_ / np.sqrt(r2)[:, None]
        c0, c1 = math.cos(k['angle']), math.cos(k['angle'] * 0.7)
        cone = develop.ss(c0, c1, -(l_ @ G.unit(k['target'] - k['pos'])))
        win = np.clip(1 - (r2 / k['range'] ** 2) ** 2, 0, 1)
        return (out / 9 * cone * win * win / np.maximum(r2, 0.01) * (q[:, 2] > 0))[:, None] * k['color'] * k['intensity'], l_

    def shade(self, eye, z, ids, bar, t, quick=False):
        """Colour of every hit pixel: diffuse from all lamps, key light with its shadow, a rough glint of both."""
        L = self.level
        hit = np.flatnonzero(ids >= 0)
        tt = t[ids[hit]]
        b = bar[hit]
        mix = lambda a: (a[tt] * (b[..., None] if a.ndim > 1 else b)).sum(1)
        p, n = mix(self.v), G.unit(mix(self.n))
        alb, wet, emi, metal, rough = mix(self.alb), mix(self.wet), mix(self.emi), mix(self.metal), mix(self.rough)
        v = G.unit(eye - p)
        flip = (n * v).sum(1) < 0
        n[flip] *= -1
        up = np.clip((n[:, 2] - 0.8) / 0.17, 0, 1)
        up = up * up * (3 - 2 * up)
        nn = develop.fbm(p[:, 0] * 0.061, -p[:, 1] * 0.061) * 0.62 + develop.fbm(-p[:, 1] * 0.21, p[:, 0] * 0.21, 8) * 0.38
        d = nn - (1 - wet * 0.56)
        puddle, film_ = up * develop.ss(-0.01, 0.13, d), up * develop.ss(-0.16, 0.06, d)
        damp = wet * (0.75 + 0.25 * nn)
        alb = alb * (1 - 0.5 * damp * (1 - metal))[:, None] * (1 - 0.38 * puddle)[:, None]
        rough = rough + (rough * 0.13 + 0.075 - rough) * develop.ss(0, 0.8, damp)
        rough = rough + (0.03 - rough) * puddle
        E = np.zeros((len(p), 3))
        top, hor = L.sky_light
        hor = top if hor is None else hor
        E += (top * (0.5 + 0.5 * n[:, 2:3]) * 0.8 + hor * 0.25) * 0.75
        S = np.zeros_like(E)
        lit = emi.max(1) <= 0
        for l_ in L.store.lights:
            if l_.group == 0 and not develop.FLASH:
                continue
            g = L.groups[l_.group]['max'] if l_.group >= 0 else 1
            q = np.broadcast_to(l_.pos, p.shape)
            if l_.type == 'tube':
                h = max(float(np.linalg.norm(l_.dir)), 1e-3)
                U = l_.dir / h
                q = l_.pos + U * np.clip((p - l_.pos) @ U, -h, h)[:, None]
            o = q - p
            r2 = (o * o).sum(1)
            near = lit & (r2 < (400 * l_.intensity))
            if not near.any():
                continue
            i = np.flatnonzero(near)
            oo, rr = o[i] / np.sqrt(r2[i])[:, None], r2[i]
            e = l_.intensity * g / np.maximum(rr + (0.0 if l_.type != 'tube' else 0.3 * h * h), 0.02)
            if l_.type == 'spot':
                c = math.cos(l_.cone)
                e = e * develop.ss(c, c + (1 - c) * 0.35, -(oo @ l_.dir))
            cs = np.clip((oo * n[i]).sum(1), 0, 1)
            E[i] += (e * cs)[:, None] * l_.color
            if not quick:
                hv = G.unit(oo + v[i])
                a2 = np.maximum(rough[i], 0.05) ** 4
                nh = np.clip((hv * n[i]).sum(1), 0, 1)
                D = a2 / (math.pi * ((nh * nh) * (a2 - 1) + 1) ** 2)
                S[i] += (np.minimum(D, 60) * e * cs * math.pi * 0.25 * (0.05 + 0.95 * (1 - np.clip((hv * v[i]).sum(1), 0, 1)) ** 5))[:, None] * l_.color
        ke, kl = self.lit(p, n)
        cs = np.clip((kl * n).sum(1), 0, 1)
        E += ke * cs[:, None]
        hv = G.unit(kl + v)
        a2 = np.maximum(rough, 0.06) ** 4
        nh = np.clip((hv * n).sum(1), 0, 1)
        D = a2 / (math.pi * ((nh * nh) * (a2 - 1) + 1) ** 2)
        S += ke * (np.minimum(D, 60) * cs * math.pi * 0.25 * 0.06)[:, None]
        f0 = 0.045 + (alb - 0.045) * metal[:, None]
        env = E * 0.35 + top * 0.6
        nov = np.clip((n * v).sum(1), 0.02, 1)
        fr = f0 + (1 - f0) * ((1 - nov) ** 5 * (1 - rough) ** 2)[:, None]
        col = alb * (1 - metal[:, None]) * E + S + env * fr * (0.4 if quick else 0.5) + emi
        return hit, p, n, col, dict(rough=rough, fr=fr, up=up, env=env)


def picture(level, name, out=None, w=960, h=440, ss=1.5):
    import cv2
    from PIL import Image
    v = level.views[name]
    cam, target, fov = v['cam'], v['target'], v['fov']
    key = None if v['hero'] is None else tuple(v['hero'])
    if getattr(level, '_world', (0,))[0] != (key, len(level.store.parts)):
        old = getattr(level, '_world', None)
        level._world = ((key, len(level.store.parts)), World(level, v['hero']))
        if old:
            level._world[1].shadow = old[1].shadow
    W = level._world[1]
    ww, hh = int(w * ss), int(h * ss)
    f = G.unit(target - cam)
    r = G.unit(np.cross(f, G.UP))
    u = np.cross(r, f)
    s = hh / 2 / math.tan(math.radians(fov) / 2)
    z, ids, bar, t = W.draw(cam, np.stack([r, u, f]), s, s, ww, hh)
    hit, p, n, col, m = W.shade(cam, z, ids, bar, t)
    # wet floors: the scene again from below each floor's plane, blurred by how rough the water is
    for y in sorted({round(float(a[2]), 3) for a, _ in level.mirrors}):
        on = (m['up'] > 0.5) & (np.abs(p[:, 2] - y) < 0.08)
        if on.sum() < 200 or cam[2] < y + 0.05:
            continue
        ec = cam * (1, 1, -1) + (0, 0, 2 * y)
        fm, um = f * (1, 1, -1), u * (1, 1, -1)
        Rm = np.stack([r, um, fm])
        keep = (W.v[W.t][:, :, 2].max(1) > y + 0.02)
        z2, i2, b2, t2 = W.draw(ec, Rm, s * 0.5, s * 0.5, ww // 2, hh // 2, keep, 0)
        h2, _, _, c2, _ = W.shade(ec, z2, i2, b2, t2, True)
        img = np.zeros((ww // 2 * (hh // 2), 3))
        rays = _rays(ww // 2, hh // 2, fm, r, um, fov)
        img[:] = develop.sky(level, rays).reshape(-1, 3)
        img[h2] = c2
        dist2 = np.minimum(z2, 1e4).reshape(hh // 2, ww // 2) * np.linalg.norm(rays, axis=-1)
        air = develop.Air(level, cam)
        fog = np.minimum(1 - np.exp(-air.de * 0.7 * np.minimum(dist2, 400)), 0.9)[..., None]
        img = img.reshape(hh // 2, ww // 2, 3) * (1 - fog) + level.fog_spec['color'] * fog
        img = cv2.resize(np.minimum(img, 40).astype(np.float32), (ww, hh), interpolation=cv2.INTER_LINEAR)
        lv = [cv2.GaussianBlur(img, (0, 0), 1.2), cv2.GaussianBlur(img, (0, 0), 5.0, sigmaY=14.0), cv2.GaussianBlur(img, (0, 0), 12.0, sigmaY=40.0)]
        k = np.clip((m['rough'][on] - 0.03) / 0.35, 0, 1)
        px = hit[on]
        a = [x.reshape(-1, 3)[px] for x in lv]
        rf = np.where((k < 0.35)[:, None], a[0] + (a[1] - a[0]) * (k / 0.35)[:, None], a[1] + (a[2] - a[1]) * ((k - 0.35) / 0.65)[:, None])
        col[on] += (rf - m['env'][on] * 0.5) * np.minimum(m['fr'][on] * 1.7, 1)
    rgb = np.zeros((ww * hh, 3), np.float32)
    rgb[hit] = np.maximum(col, 0)
    rgb = rgb.reshape(hh, ww, 3)
    zz = z.reshape(hh, ww)
    if ss != 1:
        sky = (zz > 1e4)
        rgb = np.where(sky[..., None], 0, rgb)
    img = develop.develop(level, rgb, zz, cam, target, fov)
    im = Image.fromarray(img).resize((w, h), Image.LANCZOS)
    out = out or f'/tmp/nh/helipad/{name}_sketch.png'
    im.save(out)
    return out


def _rays(sw, sh, f, r, u, fov):
    ty = math.tan(math.radians(fov) / 2)
    xs, ys = np.meshgrid((np.arange(sw) + 0.5) / sw * 2 - 1, 1 - (np.arange(sh) + 0.5) / sh * 2)
    return G.unit(f + xs[..., None] * r * ty * sw / sh + ys[..., None] * u * ty)
