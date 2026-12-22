"""A sketch in seconds, without the render queue: one ray per pixel, one mirror bounce, the key light with true shadows, every
other lamp without them, and the toolkit's own fog, shafts and bloom on top. For composition and balance, not for judging.
    python3 blender/levels/tower.py quick [view...] [w=480]"""
import math
import os
import time
import numpy as np
from mathutils.bvhtree import BVHTree
from nhkit import geo as G, mats, preview, scene

OUT = '/tmp/nh/tower/q'
LOOK = {'marble_black': 0.02, 'metal_brushed': 0.22, 'brass': 0.2, 'metal_plate': 0.3, 'marble_white': 0.03}


def shafts(level, cam, d, dist, dens):
    """The key light in the air, by the game's own formula (src/render/post/glsl/volumetric.ts, numbers from content/post.json), so
    that what is tuned here holds there. It takes the place of the toolkit's preview._shafts, which is about 2.7 times as strong
    and gives lamps more than 31 m away no shadows. Only previews use it."""
    import cv2
    import json
    with open(os.path.join(mats.APP, 'content', 'post.json')) as f:
        v = json.load(f)['volumetrics']
    k, fog = level.key, level.fog_spec
    cast = preview.occluders(level).ray_cast
    sh, sw = dist.shape
    dd, ds = d.reshape(-1, 3), dist.ravel()
    n, spot = 26, k['type'] == 'spot'
    kd, ca = G.unit(k['target'] - k['pos']), math.cos(k['angle'])
    far = np.minimum(ds, 48.0)
    dt = far / n
    jit = np.random.default_rng(3).random(len(ds))
    lit, every, inside, tau = (np.zeros(len(ds)) for _ in range(4))
    air = lambda z: fog['density'] * np.exp(-np.clip(z - fog['base'], 0, 50) * fog['falloff'])
    for i in range(n):
        p = cam + dd * (dt * (i + jit))[:, None]
        to = p - k['pos']
        ln = np.linalg.norm(to, axis=1)
        to /= ln[:, None]
        q = np.clip((to @ kd - ca) / (1 - ca) / 0.35, 0, 1)
        w = q * q * (3 - 2 * q) * (1 - (ln / k['range']) ** 2) ** 2 / ln ** 2 if spot else np.ones(len(ds))
        w = w * air(p[:, 2])
        every += w
        inside += w > 0
        o = w.copy()
        for j in np.flatnonzero(w > 1e-9):
            if cast(k['pos'] if spot else p[j], to[j] if spot else -kd, (ln[j] if spot else 90.0) - 0.02)[0] is not None:
                o[j] = 0
        lit += o
        tau += air(p[:, 2]) * dt * 0.5
    lit = cv2.medianBlur(lit.reshape(sh, sw).astype(np.float32), 3).ravel()
    lit *= np.clip(lit / np.maximum(every, 1e-12), 0, 1) ** v['cut']
    lit /= 1 + inside * dt / v['saturate']
    g = v['forward']
    c = 1 + g * g + 2 * g * (dd @ kd)
    out = (lit * dt * 0.0795775 * (1 - g * g) / (c * np.sqrt(c)) * np.exp(-tau)).reshape(sh, sw)
    out = cv2.GaussianBlur(out.astype(np.float32), (0, 0), 0.8)
    return out[..., None] * k['color'] * k['intensity'] * k['volumetric'] * v['key'] * (1.0 if spot else v['sun']) + beams(level, cam, d, dist, v, air)


def beams(level, cam, d, dist, v, air):
    """Haze of the lamps called 'shaft' (tubes along the free shafts, see light.py), again by the game's formula."""
    tot = np.zeros((*dist.shape, 3))
    for q in level.store.lights:
        if q.id != 'shaft':
            continue
        h = np.linalg.norm(q.dir)
        U, oc = q.dir / h, q.pos - cam
        R = min(q.range * v['haloRange'], v['haloMost'])
        ud, ou, od = d @ U, float(oc @ U), d @ oc
        s2 = np.maximum(1 - ud * ud, 0.004)
        sn, t0 = np.sqrt(s2), (od - ou * ud) / s2
        w = d * t0[..., None] - oc
        w = w - U * (w @ U)[..., None]
        d2 = (w * w).sum(-1) + v['soft'] ** 2
        hit = d2 < R * R
        half = np.sqrt(np.maximum(R * R - d2, 0)) / sn
        seg = h * np.abs(ud) + R
        ta, tb = np.maximum(np.maximum(0, t0 - half), od - seg), np.minimum(np.minimum(dist, t0 + half), od + seg)
        hit &= tb > ta
        at = np.clip(t0, ta, np.maximum(tb, ta))
        y, qq = at * ud - ou, np.sqrt(d2 + (at - t0) ** 2 * s2)
        ends = (np.arctan((h - y) / qq) + np.arctan((h + y) / qq)) / math.pi
        i2 = 1 / (R * R)

        def lobe(u):
            k = np.sqrt(d2 + u * u)
            a = np.arcsinh(u / np.sqrt(d2))
            return a - i2 * (u * k + d2 * a) + i2 * i2 * (0.25 * u * k ** 3 + 0.375 * d2 * (u * k + d2 * a))
        g = 0.25 * ends * (lobe((tb - t0) * sn) - lobe((ta - t0) * sn)) / sn
        z = cam[2] + d[..., 2] * at
        tot += (np.where(hit, g, 0) * air(z) * np.exp(-air(0.5 * (cam[2] + z)) * at))[..., None] * q.color * q.intensity * v['tubeMetres'] / max(1.5, 2 * h) * v['tube']
    return tot


def smooth(E, n, z):
    """Edge-aware blur of noisy light (a-trous), guided by normal and distance."""
    for s in (1, 2, 4, 8):
        acc, wt = np.zeros_like(E), np.zeros(z.shape, np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                r = lambda a: np.roll(a, (dy * s, dx * s), (0, 1))
                w = np.clip((n * r(n)).sum(-1), 0, 1) ** 16 * np.exp(-np.abs(z - r(z)) / (0.02 * z + 0.05 * s)) * (1.0 if dx or dy else 1.6)
                acc += r(E) * w[..., None]
                wt += w
        E = acc / np.maximum(wt, 1e-6)[..., None]
    return E


class Sketch:
    def __init__(self, L, hero=None):
        self.L = L
        tab = mats.table()
        geos, col, emit, mat = [], [], [], []

        def put(g, m, tint=None, e=None):
            if not len(g.t):
                return
            geos.append(g)
            n = len(g.t)
            c = g.c[g.t].mean(1)
            wet = 1 - 0.45 * tab[m]['wetness'] * c[:, 3:] if e is None else 1
            col.append(c[:, :3] * (tab[m]['mean'] * wet if e is None else 0) * (mats.color(tint) if tint is not None else 1))
            emit.append(c[:, :3] * c[:, 3:] * 32 if e else np.zeros((n, 3)))
            mat.append(np.full(n, m if e is None else -1))

        opened = {f"gate_{g['id']}": g['move'] for g in L.gates if g['start'] == 'open'}
        for p in L.store.parts:
            if p.kind == 'static' or p.kind.startswith('gate_'):
                put(p.geo.moved(opened[p.kind]) if p.kind in opened else p.geo, p.mat)
            elif p.kind == 'emit':
                put(p.geo, 0, e=True)
        extra = [(pr.r, pr.pos, *x) for pr in L.store.props for x in scene.prop_geos(pr.type)]
        if hero is not None:
            extra += [(G.rot_matrix(hero[3]), np.array(hero[:3], float), *x) for x in scene.hero_geos()]
        for r, pos, g, m, tint in extra:
            mm = np.eye(4)
            mm[:3, :3], mm[:3, 3] = r, pos
            q = g.transformed(mm)
            q.c[:, 3] = 0
            put(q, mats.index(m), tint)
        g = G.Geo.join(geos)
        self.tn = G.unit(g.face_normals())
        self.col, self.emit, self.mat = np.concatenate(col), np.concatenate(emit), np.concatenate(mat)
        self.bvh = BVHTree.FromPolygons(g.v.tolist(), g.t.tolist())
        gl = [G.box(p.size[:1] + p.size[2:] + p.size[1:2], 0).transformed(np.block([[p.r, np.asarray(p.pos, float)[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]])) for p in L.store.panes]
        gl += [p.geo for p in L.store.parts if p.kind == 'glass']
        q = G.Geo.join(gl)
        self.gn, self.glass = G.unit(q.face_normals()), BVHTree.FromPolygons(q.v.tolist(), q.t.tolist())
        self.lamps()

    def lamps(self):
        """Every baked light as points with a facing; big and long ones in pieces. Then the key light's first bounce."""
        P, N, C, R = [], [], [], []
        for e in self.L.store.emitters:
            k = e.color * (self.L.groups[e.group]['max'] if e.group >= 0 else 1)
            if e.kind != 'mesh':
                P.append(e.pos), N.append(e.dir if e.dir is not None else (0, 0, 0)), C.append(k * e.light), R.append((0.02, math.cos(e.cone / 2) if e.cone else -2))
                continue
            v = e.geo.v
            if len(v) == 4:
                a, b = v[1] - v[0], v[3] - v[0]
                na, nb = (max(1, min(12, int(np.linalg.norm(x) / 1.6))) for x in (a, b))
                n = G.unit(np.cross(a, b))
                for i in range(na):
                    for j in range(nb):
                        P.append(v[0] + a * (i + 0.5) / na + b * (j + 0.5) / nb), N.append(n), C.append(k * e.light / (na * nb)), R.append((max(0.02, min(np.linalg.norm(a) / na, np.linalg.norm(b) / nb) ** 2 / 3), -1))
            else:
                n = max(1, int(np.ptp(v, 0).max() / 1.5))
                o = np.argsort(v @ (np.ptp(v, 0) + 1e-6))
                for q in np.array_split(v[o], n):
                    P.append(q.mean(0)), N.append((0, 0, 0)), C.append(k * e.light / n), R.append((0.02, -2))
        key = self.L.key
        if key:
            rng = np.random.default_rng(1)
            d0 = G.unit(key['target'] - key['pos'])
            f = G.frame(d0)
            m, ca = 5000, math.cos(key['angle'])
            z = 1 - rng.random(m) * (1 - ca)
            ph = rng.random(m) * 2 * math.pi
            s = np.sqrt(1 - z * z)
            dirs = (np.stack([s * np.cos(ph), s * np.sin(ph), z], 1)) @ f.T
            omega = 2 * math.pi * (1 - ca) / m
            lo, hi = self.L.bounds
            for d in dirs:
                h = self.bvh.ray_cast(key['pos'], d, 200)
                if h[0] is None:
                    continue
                q = np.array(h[0])
                if (q < lo + 0.05).any() or (q > hi - 0.05).any() or q[1] < 0 or self.tn[h[2]] @ d > 0:
                    continue
                P.append(q + self.tn[h[2]] * 0.05), N.append(self.tn[h[2]])
                C.append(key['color'] * key['intensity'] * omega * self.col[h[2]]), R.append((0.4, -1))     # flux * albedo, as brightness at 1 m
        self.P, self.N, self.C, self.R = (np.array(x, np.float32) for x in (P, N, C, R))

    def cast(self, O, D, bvh=None):
        bvh = bvh or self.bvh
        n = len(D)
        t, i = np.full(n, 300.0), np.full(n, -1)
        c = bvh.ray_cast
        one = np.ndim(O) == 1
        for k in range(n):
            h = c(O if one else O[k], D[k], 300.0)
            if h[0] is not None:
                t[k], i[k] = h[3], h[2]
        return t, i

    def light(self, X, Nr, rays=0):
        """Light on the points X. rays > 0: that many shadow rays each, towards lamps picked by how much they would give."""
        E = np.full((len(X), 3), 0.0, np.float32)
        X, Nr = X.astype(np.float32), Nr.astype(np.float32)
        rng = np.random.default_rng(5)
        cast = self.bvh.ray_cast
        lum = self.C @ np.array((0.3, 0.5, 0.2), np.float32)
        for a in range(0, len(X), 4000):
            x, n = X[a:a + 4000], Nr[a:a + 4000]
            v = self.P[None] - x[:, None]
            r2 = (v * v).sum(-1)
            v /= np.sqrt(np.maximum(r2, 1e-6))[..., None]
            w = np.clip((v * n[:, None]).sum(-1), 0, 1) / (r2 + self.R[None, :, 0])
            away = -(v * self.N[None]).sum(-1)
            cone = self.R[None, :, 1]
            w *= np.where(cone < -1.5, 1, np.where(cone < -0.5, np.clip(away, 0, 1), np.clip((away - cone) / np.maximum(1 - cone, 1e-4) / 0.35, 0, 1)))
            if not rays:
                E[a:a + 4000] = w @ self.C
                continue
            y = w * lum
            cum = np.cumsum(y, 1)
            tot = cum[:, -1]
            for _ in range(rays):
                j = np.minimum((cum < (rng.random(len(x)) * tot)[:, None]).sum(1), len(lum) - 1)
                d = v[np.arange(len(x)), j]
                r = np.sqrt(r2[np.arange(len(x)), j])
                k = self.C[j] / np.maximum(lum[j], 1e-9)[:, None] * tot[:, None] / rays
                o = x + n * 0.012
                for i in np.flatnonzero(tot > 1e-4):
                    if r[i] > 0.12 and cast(o[i], d[i], float(r[i]) - 0.1)[0] is not None:
                        k[i] = 0
                E[a:a + 4000] += k
        return E

    def shade(self, O, D, t, i, rays=0, size=None):
        """Colour of what each ray met: emission + albedo x (lamps + key + a breath of ambient)."""
        out = np.tile(self.L.sky_light[0], (len(D), 1)).astype(float)
        ok = i >= 0
        if not ok.any():
            return out
        k = i[ok]
        X = (O if np.ndim(O) == 1 else O[ok]) + D[ok] * t[ok][:, None]
        n = self.tn[k].copy()
        n[(n * D[ok]).sum(1) > 0] *= -1
        E = self.light(X, n, rays)
        if size:
            full = np.zeros((len(D), 3), np.float32)
            full[ok] = E
            nn, zz = np.zeros((len(D), 3), np.float32), np.full(len(D), 1e3, np.float32)
            nn[ok], zz[ok] = n, t[ok]
            E = smooth(full.reshape(*size, 3), nn.reshape(*size, 3), zz.reshape(size)).reshape(-1, 3)[ok]
        E = E * 1.05 + 0.008 + 0.014 * np.array((0.5, 0.7, 1.0)) * (0.6 + 0.4 * n[:, 2:])
        key = self.L.key
        if key:
            v = key['pos'] - X
            r = np.linalg.norm(v, axis=1)
            v /= r[:, None]
            c = -(v @ G.unit(key['target'] - key['pos']))
            ca = math.cos(key['angle'])
            w = np.clip((n * v).sum(1), 0, 1) * np.clip((c - ca) / (1 - ca) / 0.35, 0, 1) / r ** 2 * key['intensity']
            for j in np.flatnonzero(w > 0.02):
                if self.bvh.ray_cast(X[j] + n[j] * 0.01, v[j], r[j])[0] is not None:
                    w[j] = 0
            E = E + w[:, None] * key['color']
        out[ok] = self.emit[k] + self.col[k] * E
        return out

    def render(self, cam, target, fov, w, h):
        f = G.unit(target - cam)
        r = G.unit(np.cross(f, G.UP))
        u = np.cross(r, f)
        ty = math.tan(math.radians(fov) / 2)
        xs, ys = np.meshgrid((np.arange(w) + 0.5) / w * 2 - 1, 1 - (np.arange(h) + 0.5) / h * 2)
        D = G.unit((f + xs[..., None] * r * ty * w / h + ys[..., None] * u * ty).reshape(-1, 3))
        t, i = self.cast(cam, D)
        rgb = self.shade(cam, D, t, i, 3, (h, w))
        names = mats.NAMES
        rough = np.array([LOOK.get(n, -1) for n in names] + [-1.0])[np.where(i >= 0, self.mat[i], -1)]
        m = np.flatnonzero(rough >= 0)
        if len(m):
            n = self.tn[i[m]].copy()
            n[(n * D[m]).sum(1) > 0] *= -1
            X = cam + D[m] * t[m][:, None] + n * 0.004
            rng = np.random.default_rng(2)
            Q = D[m] - 2 * (D[m] * n).sum(1)[:, None] * n
            Q = G.unit(Q + rng.normal(size=Q.shape) * (rough[m] ** 2)[:, None])
            Q[(Q * n).sum(1) < 0.01] += n[(Q * n).sum(1) < 0.01] * 0.05
            t2, i2 = self.cast(X, Q)
            c = self.shade(X, Q, t2, i2, 1)
            nv = np.clip(-(D[m] * n).sum(1), 0, 1)
            metal = np.array([x['metal'] for x in mats.table()])[self.mat[i[m]]]
            f0 = 0.045 + (self.col[i[m]] - 0.045) * metal[:, None]
            fr = f0 + (1 - f0) * ((1 - nv) ** 5 * (1 - rough[m]))[:, None]
            rgb[m] = rgb[m] * (1 - metal * 0.95)[:, None] + np.minimum(c, 12) * fr
        tg, ig = self.cast(cam, D, self.glass)
        m = np.flatnonzero(tg < t - 0.01)
        nv = np.abs((self.gn[ig[m]] * D[m]).sum(1))
        fr = 0.06 + 0.9 * (1 - nv) ** 5
        rgb[m] = rgb[m] * (0.93 - fr)[:, None] + fr[:, None] * np.array((0.10, 0.14, 0.2)) + 0.004
        return rgb.reshape(h, w, 3), (t * (D @ f)).reshape(h, w)


def quick(L, args=()):
    from PIL import Image
    os.makedirs(OUT, exist_ok=True)
    w = next((int(a[2:]) for a in args if a.startswith('w=')), 480)
    clean = 'clean' in args
    names = [a for a in args if a in L.views] or list(L.views)
    t0 = time.time()
    last, sk = 'none', None
    for n in names:
        v = L.views[n]
        if sk is None or v['hero'] != last:
            sk, last = Sketch(L, v['hero']), v['hero']
        rgb, z = sk.render(v['cam'], v['target'], v['fov'], w, round(w * 440 / 960))
        img = preview.develop(L, rgb, z, v['cam'], v['target'], v['fov'], clean)
        Image.fromarray(img).save(f'{OUT}/{n}.png')
        print(f'{OUT}/{n}.png  ({time.time() - t0:.1f}s)', flush=True)


def sheet(L, args=()):
    """Contact sheet of the sketches made so far."""
    from PIL import Image, ImageDraw
    names = [a for a in args if a in L.views] or [n for n in L.views if os.path.exists(f'{OUT}/{n}.png')]
    ims = [Image.open(f'{OUT}/{n}.png').resize((640, 293), Image.LANCZOS) for n in names]
    rows = -(-len(ims) // 2)
    s = Image.new('RGB', (1284, rows * 297))
    d = ImageDraw.Draw(s)
    for k, (n, im) in enumerate(zip(names, ims)):
        at = ((k % 2) * 644, (k // 2) * 297)
        s.paste(im, at)
        d.text((at[0] + 8, at[1] + 6), n, fill=(255, 255, 255))
    s.save(f'{OUT}/_sheet.png')
    print(f'{OUT}/_sheet.png')
