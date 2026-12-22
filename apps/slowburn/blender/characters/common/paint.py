"""A canvas in UV space. Every covered texel knows where it is on the un-wrinkled garment (Q), on the finished surface (P),
which part and material zone it belongs to and its tangent frame, so materials, seams, prints and rain are written as plain
numpy functions of position. Heights are metres and end up in the normal map; everything else is a flat array per texel."""
import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

from . import mesh as M
from .uv import Raster


def smooth01(a, b, x):
    return M.smoothstep(a, b, x).astype(np.float32)


def to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def lin(r, g, b):
    """sRGB bytes -> linear floats"""
    c = np.array([r, g, b]) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


class Noise:
    """Tiling 3D value noise, sampled anywhere, about 0.1 s per million points and octave."""

    def __init__(self, seed=0, n=64):
        r = np.random.default_rng(seed).normal(size=(n, n, n)).astype(np.float32)
        r = gaussian_filter(r, .8, mode='wrap')
        self.g = ((r - r.mean()) / r.std()).astype(np.float32)
        self.n = n

    def __call__(self, p, scale, octaves=1, gain=.5, stretch=(1, 1, 1)):
        """p metres, scale = size of the largest blob in metres. Unit-ish deviation."""
        out, a, tot = 0, 1.0, 0.0
        for k in range(octaves):
            q = (np.asarray(p, np.float32) / np.asarray(stretch, np.float32)) * (2 ** k / scale * 2.0) + 17.3 * k
            out = out + a * map_coordinates(self.g, q.T, order=1, mode='grid-wrap')
            tot += a * a
            a *= gain
        return (out / np.sqrt(tot)).astype(np.float32)


class Canvas:
    def __init__(self, model, dense, size=2048, keep=None, only=None):
        """keep: names of the per-vertex tags the painter uses (each costs 12 MB at 2048).
        only: names of the parts on this canvas. Painting a big model in a few groups keeps memory small; see `Sheet`."""
        self.model, self.size = model, size
        t = np.ones(len(dense['T']), bool) if only is None else np.isin(dense['part'], [k for k, p in enumerate(model.parts) if p.name in only])
        self.r = Raster(dense['UV'], dense['T'][t], size)
        r = self.r
        self.zone = r.face(dense['zone'][t]).astype(np.int16)
        self.part = r.face(dense['part'][t]).astype(np.int16)
        self.P = r.attr(dense['V'])
        self.Q = r.attr(dense['Q'])
        n = r.attr(dense['N'])
        self.N = (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)).astype(np.float32)
        self.tag = {k: r.attr(v) for k, v in dense['tags'].items() if keep is None or k in keep}
        self.ao = r.attr(dense['ao']) if 'ao' in dense else np.ones(len(r.idx), np.float32)
        self.n = len(r.idx)
        self.names = {p.name: k for k, p in enumerate(model.parts)}
        self.density = np.array([p.density if not p.share else 1 for p in model.parts], np.float32) * model.ppm
        self.rho = self.density[self.part]                # texels per metre
        # low-poly frames through the runtime triangles
        tl_ = model.T if only is None else model.T[np.isin(model.tri_part, [k for k, p in enumerate(model.parts) if p.name in only])]
        low = Raster(model.UV, tl_, size)
        fr = lambda A: low.image(low.attr(A)).reshape(size * size, -1)[r.idx]
        nl, tl = fr(model.N), fr(model.Tan)
        nl = nl / np.maximum(np.linalg.norm(nl, axis=1, keepdims=True), 1e-6)
        t = tl[:, :3] - np.sum(tl[:, :3] * nl, 1, keepdims=True) * nl
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-6)
        s = np.where(tl[:, 3] < 0, -1, 1).astype(np.float32)
        self.Nl, self.Tl, self.Bl = (a.astype(np.float32) for a in (nl, t, np.cross(nl, t) * s[:, None]))
        del low, tl, tl_
        z = lambda *c: np.tile(np.array(c, np.float32), (self.n, 1))
        self.albedo = z(.5, .5, .5)
        self.rough = np.full(self.n, .5, np.float32)
        self.metal = np.zeros(self.n, np.float32)
        self.glow = np.zeros(self.n, np.float32)
        self.h = np.zeros(self.n, np.float32)
        self.cav = np.zeros(self.n, np.float32)
        self.noise = Noise(3)
        self.noise2 = Noise(7)

    # ---- selections
    def on(self, *names):
        """Texels of the named parts (prefix match with a trailing *)."""
        ids = [k for n, k in self.names.items() if any(n == q or (q.endswith('*') and n.startswith(q[:-1])) for q in names)]
        return np.isin(self.part, ids)

    def z(self, *zones):
        return np.isin(self.zone, zones)

    def fill(self, sel, color=None, rough=None, metal=None, k=1.0):
        """Mix material values into a selection. sel: bool mask or weights 0..1."""
        w = np.asarray(sel, np.float32) * k
        if color is not None:
            c = np.asarray(color, np.float32)
            self.albedo += w[:, None] * (c - self.albedo)
        if rough is not None:
            self.rough += w * (rough - self.rough)
        if metal is not None:
            self.metal += w * (metal - self.metal)

    # ---- lines on the garment
    def line(self, sel, poly, reach=.03, closed=False, space='Q'):
        """Distance to a 3D polyline and arc length along it, inside `sel` and within `reach`; elsewhere distance = 9."""
        poly = np.asarray(poly, float)
        if closed:
            poly = np.vstack([poly, poly[:1]])
        X = self.Q if space == 'Q' else self.P
        lo, hi = poly.min(0) - reach, poly.max(0) + reach
        i = np.nonzero(sel & (X >= lo).all(1) & (X <= hi).all(1))[0]
        d = np.full(self.n, 9.0, np.float32)
        s = np.zeros(self.n, np.float32)
        if not len(i):
            return d, s
        seg = np.linalg.norm(np.diff(poly, axis=0), axis=1)
        sl = np.r_[0, np.cumsum(seg)]
        n = max(int(sl[-1] / .0015), 8)
        u = np.linspace(0, sl[-1], n)
        C = np.stack([np.interp(u, sl, poly[:, k]) for k in range(3)], 1)
        dd, j = cKDTree(C).query(X[i], distance_upper_bound=reach)
        ok = np.isfinite(dd)
        i, j = i[ok], np.clip(j[ok], 1, n - 2)
        a, b = C[j - 1], C[j + 1]
        ab = b - a
        t = np.clip(np.sum((X[i] - a) * ab, 1) / np.maximum(np.sum(ab * ab, 1), 1e-12), 0, 1)
        d[i] = np.linalg.norm(X[i] - (a + t[:, None] * ab), axis=1)
        s[i] = u[j - 1] + t * (u[j + 1] - u[j - 1])
        return d, s

    def aa(self, d, w):
        """Anti-aliased coverage of a band of half width w at distance d."""
        px = 1 / self.rho
        return np.clip((w - d) / px + .5, 0, 1).astype(np.float32)

    def stitch(self, d, s, at, pitch=.0042, length=.0028, width=.00055, height=.00028, color=None, sag=.0003):
        """A row of stitches at distance `at` from a line."""
        e = np.abs(d - at)
        near = e < .006
        ph = np.abs((s / pitch) % 1 - .5) * pitch
        k = self.aa(e, width) * self.aa(ph, length / 2) * near
        self.h += (k * height - np.exp(-(e / .0016) ** 2) * sag * near).astype(np.float32)
        if color is not None:
            self.fill(k * .8, color, .6)
        return k

    def tape(self, d, half=.0085, height=.00035, rough=None, color=None, k=1.0):
        """Bonded seam tape: a thin flat band with a crisp edge."""
        c = self.aa(d, half)
        self.h += c * height * k
        if rough is not None or color is not None:
            self.fill(c * k, color, rough)
        return c

    def groove(self, d, half=.0006, depth=.0006, soft=.0012):
        g = np.exp(-(np.maximum(d - half, 0) / soft) ** 2) * (d < .02)
        self.h -= (depth * g).astype(np.float32)
        self.cav += (.55 * g).astype(np.float32)
        return g

    def pucker(self, d, s, reach=.016, amp=.0005, pitch=.017, seed=0):
        """Cloth drawn up along a seam: small ripples across it that die away."""
        w = np.exp(-(d / reach) ** 2) * (d < .05)
        n = self.noise(np.stack([s, s * 0 + seed, d * .5], 1), pitch, 2)
        self.h += (w * n * amp).astype(np.float32)

    def piping(self, d, half=.0021, height=.0013, on=1.0, color=(.52, .74, .80), welt=.0044):
        """Light piping: a round silicone bead in a narrow welt."""
        r = np.clip(1 - (d / half) ** 2, 0, 1)
        w = self.aa(d, welt)
        k = self.aa(d, half)
        self.h += (np.sqrt(r) * height * k + w * .0004).astype(np.float32)
        self.cav += np.where((d > half) & (d < half + .0012), .5, 0).astype(np.float32)
        self.fill(k, color, .28, 0)
        g = self.aa(d, half * .86) * on
        self.glow = np.maximum(self.glow, g.astype(np.float32))
        return k

    # ---- print
    def decal(self, sel, image, centre, right, up, width, depth=.05, space='Q'):
        """Project a greyscale PIL image or array (white = ink) on to the surface. Returns coverage 0..1."""
        A = np.asarray(image, np.float32)
        if A.max() > 1.5:
            A = A / 255
        hh, ww = A.shape[:2]
        X = self.Q if space == 'Q' else self.P
        c = np.asarray(centre, float)
        r = np.asarray(right, float) / np.linalg.norm(right)
        u = np.asarray(up, float) - np.dot(up, r) * r
        u /= np.linalg.norm(u)
        n = np.cross(r, u)
        q = X - c
        x, y, z = q @ r, q @ u, q @ n
        h = width * hh / ww
        i = np.nonzero(sel & (np.abs(x) < width / 2) & (np.abs(y) < h / 2) & (np.abs(z) < depth) & (self.N @ n > .1))[0]
        out = np.zeros(self.n, np.float32)
        if len(i):
            # box-filter to the texel size before sampling, so small print stays legible instead of aliasing
            s = ww / width / float(np.median(self.rho[i]))
            B = gaussian_filter(A, max(s * .42, .01)) if s > .6 else A
            out[i] = map_coordinates(B, [(.5 - y[i] / h) * hh - .5, (x[i] / width + .5) * ww - .5], order=1, mode='constant')
        return out

    # ---- rain
    def beads(self, density, rmin=.0009, rmax=.0032, seed=1, per_m2=9000, height=.42):
        """Droplets: density 0..1 per texel. Returns coverage; adds height and darkens nothing (the caller decides)."""
        rng = np.random.default_rng(seed)
        size = self.size
        D = np.zeros(size * size, np.float32)
        D[self.r.idx] = density
        cnt = int(self.n / float(np.median(self.rho)) ** 2 * per_m2)
        pick = rng.integers(0, self.n, cnt)
        pick = pick[rng.random(cnt) < density[pick]]
        rho = self.rho[pick]
        t = self.r.idx[pick]
        cx, cy = (t % size) + rng.random(len(t)), (t // size) + rng.random(len(t))
        rad = (rmin + (rmax - rmin) * rng.random(len(t)) ** 3.2) * rho
        H = np.zeros(size * size, np.float32)
        K = np.zeros(size * size, np.float32)
        cls = np.ceil(rad).astype(int) + 1
        for c in np.unique(cls):
            q = np.nonzero(cls == c)[0]
            g = np.arange(-c, c + 1)
            gy, gx = np.meshgrid(g, g, indexing='ij')
            gx, gy = gx.ravel(), gy.ravel()
            for s in range(0, len(q), 4000):
                j = q[s:s + 4000]
                x = np.floor(cx[j]).astype(int)[:, None] + gx
                y = np.floor(cy[j]).astype(int)[:, None] + gy
                # beads are not quite round
                e = 1 + .22 * np.sin(j * 2.4)[:, None]
                dd = np.sqrt(((x + .5 - cx[j, None]) * e) ** 2 + ((y + .5 - cy[j, None]) / e) ** 2)
                r = rad[j, None]
                h = np.sqrt(np.clip(1 - (dd / r) ** 2, 0, 1)) * r * height / rho[j, None]
                k = np.clip(r - dd + .5, 0, 1)
                ok = (x >= 0) & (y >= 0) & (x < size) & (y < size)
                tt = (y * size + x)[ok]
                np.maximum.at(H, tt, h[ok].astype(np.float32))
                np.maximum.at(K, tt, k[ok].astype(np.float32))
        cov = K[self.r.idx]
        self.h += H[self.r.idx]
        return cov

    # ---- out
    def base_slopes(self):
        n = self.N
        z = np.maximum(np.sum(n * self.Nl, 1), .22)
        return np.stack([-np.sum(n * self.Tl, 1) / z, -np.sum(n * self.Bl, 1) / z], 1)

    def compose(self, detail=1.0, cavity=.6):
        """Nine bytes per covered texel: albedo (sRGB), normal x, y, roughness, metal, glow, occlusion."""
        r, size = self.r, self.size
        H = r.image(self.h.astype(np.float32))
        rho = r.image(self.rho.astype(np.float32))
        sl = self.base_slopes().astype(np.float32)
        g = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * .5 * rho
        sx = sl[:, 0] + detail * np.clip(r.take(g), -1.6, 1.6)
        g = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * .5 * rho           # down the image = +v = against B
        sy = sl[:, 1] - detail * np.clip(r.take(g), -1.6, 1.6)
        del sl, g, rho
        l = 1 / np.sqrt(1 + sx * sx + sy * sy)
        nx, ny = -sx * l, -sy * l
        del sx, sy, l
        # fine occlusion from the height field at two scales
        occ = np.zeros(self.n, np.float32)
        for px, k in ((1.6, 900.0), (5.0, 330.0)):
            occ += r.take(np.clip((gaussian_filter(H, px) - H) * k, -.25, .6)).astype(np.float32)
        del H
        ao = np.clip(self.ao * (1 - cavity * np.clip(occ, 0, .7)) * (1 - .8 * np.clip(self.cav, 0, .8)), .03, 1)
        q = lambda x: np.clip(np.round(np.asarray(x) * 255), 0, 255).astype(np.uint8)
        return np.stack([*(q(to_srgb(self.albedo[:, i])) for i in range(3)), q(nx * .5 + .5), q(ny * .5 + .5), q(self.rough), q(self.metal), q(self.glow), q(ao)], 1)


class Sheet:
    """Collects painted canvases (one per group of parts) into the three maps, then pads every island outwards."""

    def __init__(self, size):
        self.size = size
        self.im = np.zeros((size * size, 9), np.uint8)
        self.mask = np.zeros(size * size, bool)

    def add(self, canvas, **k):
        self.im[canvas.r.idx] = canvas.compose(**k)
        self.mask[canvas.r.idx] = True

    def maps(self):
        from scipy.ndimage import distance_transform_edt
        n = self.size
        i = distance_transform_edt(~self.mask.reshape(n, n), return_distances=False, return_indices=True)
        near = (i[0] * n + i[1]).astype(np.int32).ravel()
        del i
        out = self.im[near]
        out[~self.mask, 7] = 0                                 # nothing glows outside its island
        out = out.reshape(n, n, 9)
        return out[..., :3], out[..., 3:6], out[..., 6:]


def save_avif(path, im, quality=80, speed=4):
    from PIL import Image
    import os
    Image.fromarray(im).save(path, quality=quality, speed=speed, subsampling='4:4:4', range='full')
    return os.path.getsize(path)


def save_webp(path, im):
    """Lossless: for maps whose channels must not leak into each other (metal, glow, occlusion)."""
    from PIL import Image
    import os
    Image.fromarray(im).save(path, lossless=True, quality=100, method=6, exact=True)
    return os.path.getsize(path)
