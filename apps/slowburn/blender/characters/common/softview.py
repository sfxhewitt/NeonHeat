"""A small software renderer for looking at finished characters: no Blender, no GPU, no queue, about a second a frame.

It reads the shipped files and shades them the way the game does (albedo sRGB; normal.x, normal.y, roughness; metal, glow,
occlusion; exported tangents, bitangent = cross(N, T) * w), under a magenta key with a shadow, a cyan rim, a warm practical
and a neon environment, then blooms and tone maps. Good for judging form, materials and phone-size reads between builds.

    v = Soft('.../runner')                       # .glb + _albedo/_nrm/_mask (.png or .avif)
    img = v.shot(P, N, T, eye, target, fov=30, size=(480, 640))
"""
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

from . import glb


def _lin(a):
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4).astype(np.float32)


def _n(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


class Soft:
    def __init__(self, stem, tex=None):
        self.m = glb.read_glb(stem + '.glb')
        t = tex or stem

        def load(k):
            p = next(q for q in (f'{t}_{k}.png', f'{t}_{k}.avif', f'{t}_{k}.webp') if os.path.exists(q))
            return np.asarray(Image.open(p).convert('RGB'), np.float32) / 255
        a, n, k = load('albedo'), load('nrm'), load('mask')
        if k.shape != a.shape:
            k = np.asarray(Image.fromarray((k * 255).astype(np.uint8)).resize(a.shape[1::-1], Image.BILINEAR), np.float32) / 255
        S = np.concatenate([_lin(a), n, k], 2)
        self.mips = [S]
        while self.mips[-1].shape[0] > 64:
            b = self.mips[-1]
            self.mips.append((b[::2, ::2] + b[1::2, ::2] + b[::2, 1::2] + b[1::2, 1::2]) / 4)
        # texels per metre, for the mip level
        P, I, U = self.m['P'], self.m['I'], self.m['UV']
        a3 = np.linalg.norm(np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]), axis=1)
        d1, d2 = U[I[:, 1]] - U[I[:, 0]], U[I[:, 2]] - U[I[:, 0]]
        a2 = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0])
        self.rho = float(np.sqrt(np.median(a2 / np.maximum(a3, 1e-12)))) * S.shape[0]

    def sample(self, uv, level):
        level = float(np.clip(level, 0, len(self.mips) - 1.001))
        l0 = int(level)
        out = 0
        for l, w in ((l0, 1 - (level - l0)), (l0 + 1, level - l0)):
            if w <= 0:
                continue
            M = self.mips[l]
            h, wd = M.shape[:2]
            x, y = uv[:, 0] * wd - .5, uv[:, 1] * h - .5
            xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
            fx, fy = (x - xi)[:, None].astype(np.float32), (y - yi)[:, None].astype(np.float32)
            x0, x1, y0, y1 = np.clip(xi, 0, wd - 1), np.clip(xi + 1, 0, wd - 1), np.clip(yi, 0, h - 1), np.clip(yi + 1, 0, h - 1)
            out = out + w * ((M[y0, x0] * (1 - fx) + M[y0, x1] * fx) * (1 - fy) + (M[y1, x0] * (1 - fx) + M[y1, x1] * fx) * fy)
        return out

    @staticmethod
    def zbuffer(S, Z, I, w, h):
        """S screen xy, Z depth (smaller = nearer) per vertex. Returns triangle id and screen barycentrics per pixel."""
        a, b, c = S[I[:, 0]], S[I[:, 1]], S[I[:, 2]]
        lo = np.maximum(np.ceil(np.minimum(np.minimum(a, b), c) - .5), 0).astype(int)
        hi = np.minimum(np.floor(np.maximum(np.maximum(a, b), c) - .5), [w - 1, h - 1]).astype(int)
        wh = hi - lo + 1
        det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
        ok = (wh > 0).all(1) & (np.abs(det) > 1e-9) & np.isfinite(S[I]).all((1, 2))
        cls = np.zeros(len(I), int)
        cls[ok] = np.ceil(np.log2(np.maximum(wh[ok].max(1), 1))).astype(int)
        px, dz, tr, bu, bv = [], [], [], [], []
        for k in np.unique(cls[ok]):
            n = 1 << k
            ids = np.nonzero(ok & (cls == k))[0]
            gy, gx = np.mgrid[0:n, 0:n]
            gx, gy = gx.ravel(), gy.ravel()
            step = max(1, 3000000 // (n * n))
            for s in range(0, len(ids), step):
                q = ids[s:s + step]
                x, y = lo[q, 0:1] + gx[None], lo[q, 1:2] + gy[None]
                dx, dy = x + .5 - a[q, 0:1], y + .5 - a[q, 1:2]
                u = (dx * (c[q, 1:2] - a[q, 1:2]) - dy * (c[q, 0:1] - a[q, 0:1])) / det[q, None]
                v = (dy * (b[q, 0:1] - a[q, 0:1]) - dx * (b[q, 1:2] - a[q, 1:2])) / det[q, None]
                m = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (x < w) & (y < h)
                r, col = np.nonzero(m)
                t = q[r]
                uu, vv = u[r, col], v[r, col]
                z = Z[I[t, 0]] * (1 - uu - vv) + Z[I[t, 1]] * uu + Z[I[t, 2]] * vv
                px.append(y[r, col] * w + x[r, col]); dz.append(z); tr.append(t); bu.append(uu); bv.append(vv)
        px, dz, tr, bu, bv = map(np.concatenate, (px, dz, tr, bu, bv))
        o = np.lexsort((dz, px))
        px = px[o]
        first = np.r_[True, px[1:] != px[:-1]]
        o = o[first]
        return px[first], dz[o], tr[o], bu[o], bv[o]

    def shot(self, P, N, T, eye, target, fov=30, size=(480, 640), ss=2, glow=5.0, look='neon', turn=0.0, exposure=1.0, extra=None, bg=(.010, .011, .022)):
        """P, N posed; T (n, 4) posed. turn = degrees the light rig is turned about the vertical (0: camera behind the figure).
        extra: list of (V, I, rgb, rough) plain meshes, such as stand-in guns."""
        I, UV = self.m['I'], self.m['UV']
        nchar = len(I)
        plain = np.zeros((len(P), 4), np.float32)
        if extra:
            for V, F, rgb, rough in extra:
                b = len(P)
                V, F = np.asarray(V, float), np.asarray(F)
                fn = np.zeros_like(V)
                n_ = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
                for k in range(3):
                    np.add.at(fn, F[:, k], n_)
                P, N = np.r_[P, V], np.r_[N, _n(fn)]
                T, UV = np.r_[T, np.tile([1., 0, 0, 1], (len(V), 1))], np.r_[UV, np.zeros((len(V), 2))]
                I = np.r_[I, F + b]
                plain = np.r_[plain, np.tile(np.float32([*rgb, rough]), (len(V), 1))]
        w, h = size[0] * ss, size[1] * ss
        eye, target = np.asarray(eye, float), np.asarray(target, float)
        f = _n(target - eye)
        r = _n(np.cross(f, [0, 1.0, 0]))
        u = np.cross(r, f)
        q = P - eye
        z = q @ f
        k = h / (2 * np.tan(np.radians(fov) / 2))
        zz = np.maximum(z, 1e-3)
        S = np.stack([w / 2 + (q @ r) / zz * k, h / 2 - (q @ u) / zz * k], 1)
        good = (z[I] > .05).all(1)
        ids = np.nonzero(good)[0]
        px, _, tr, bu, bv = self.zbuffer(S, -1 / zz, I[good], w, h)
        tr = ids[tr]
        t = I[tr]
        iz = 1 / zz[t]
        b0, b1, b2 = (1 - bu - bv) * iz[:, 0], bu * iz[:, 1], bv * iz[:, 2]
        s = b0 + b1 + b2
        B = np.stack([b0 / s, b1 / s, b2 / s], 1)
        L = lambda A: np.einsum('nk,nkj->nj', B, A[t])
        pos, ng, tg, uv = L(P), _n(L(N)), L(T), L(UV)
        dist = np.linalg.norm(pos - eye, axis=1)
        V_ = (eye - pos) / dist[:, None]
        back = np.sum(ng * V_, 1) < -.05
        ng = np.where(back[:, None], -ng, ng)
        level = np.log2(max(self.rho * float(np.median(dist)) / k, 1e-3))
        M = self.sample(uv, level)
        alb, nr, mk = M[:, :3].copy(), M[:, 3:6], M[:, 6:9].copy()
        x, y = nr[:, 0] * 2 - 1, nr[:, 1] * 2 - 1
        tz = np.sqrt(np.maximum(1 - x * x - y * y, .06))
        tx = _n(tg[:, :3] - ng * np.sum(ng * tg[:, :3], 1, keepdims=True))
        bt = np.cross(ng, tx) * np.where(tg[:, 3:4] < 0, -1, 1)
        n = _n(tx * x[:, None] + bt * y[:, None] + ng * tz[:, None])
        rough = np.clip(nr[:, 2], .05, 1)
        isp = tr >= nchar
        if isp.any():
            pl = plain[t[isp, 0]]
            alb[isp], rough[isp], n[isp], mk[isp] = pl[:, :3], pl[:, 3], ng[isp], (0, 0, 1)
        metal, em, ao = mk[:, :1], mk[:, 1:2], mk[:, 2:3]
        nv = np.clip(np.sum(n * V_, 1), .02, 1)
        f0 = .045 * (1 - metal) + alb * metal
        a_ = np.radians(turn)
        rot = lambda v: np.array([v[0] * np.cos(a_) + v[2] * np.sin(a_), v[1], -v[0] * np.sin(a_) + v[2] * np.cos(a_)])
        c = np.array([target[0], 1.0, target[2]]) if False else target
        if look == 'neon':
            lights = [(rot((-2.4, 2.5, -2.0)), (1.0, .16, .60), 2.1, True), (rot((2.6, 1.5, 1.9)), (.08, .74, 1.0), 4.0, False), (rot((2.0, .1, -2.4)), (1.0, .50, .18), .60, False)]
            sky, ground = np.array([.085, .092, .135]), np.array([.036, .033, .046])
            env = [(rot((-1, .25, -.5)), (1.0, .10, .62), 2.4, .30), (rot((1, .3, .35)), (.06, .75, 1.0), 2.6, .28), (rot((.7, -.1, -.8)), (1.0, .48, .16), .9, .20), ((0, 1, 0), (.32, .38, .75), .5, .6)]
        else:
            lights = [(rot((-2.2, 2.6, -2.4)), (1, .97, .93), 2.6, True), (rot((2.4, 1.6, 2.0)), (.85, .92, 1), 1.6, False)]
            sky, ground = np.array([.34, .36, .40]), np.array([.16, .16, .17])
            env = [((0, 1, 0), (1, 1, 1), .7, .7), (rot((-1, .5, -.6)), (1, .97, .92), 1.2, .3)]
        up = n[:, 1:2] * .5 + .5
        E = (ground * (1 - up) + sky * up) * ao
        spec = np.zeros_like(alb)
        al2 = (rough ** 2) ** 2
        for ld, col, inten, sh in lights:
            l = _n(np.asarray(ld, float))
            nl = np.clip(n @ l, 0, 1)
            vis = 1.0
            if sh:
                # orthographic shadow map from the key
                lr = _n(np.cross(l, [0, 1.0, 0]))
                lu = np.cross(lr, l)
                sz = 700
                sc = sz / 2.6
                X = P - c
                Q = np.stack([sz / 2 + X @ lr * sc, sz / 2 + X @ lu * sc], 1)
                sp, sd, _, _, _ = self.zbuffer(Q, -(X @ l), I, sz, sz)
                D = np.full(sz * sz, 1e3)
                D[sp] = sd
                D = D.reshape(sz, sz)
                X = pos + ng * .006 - c
                qx, qy, qd = sz / 2 + X @ lr * sc - .5, sz / 2 + X @ lu * sc - .5, -(X @ l)
                vis = 0
                for ox, oy in ((-.7, -.4), (.4, -.8), (.8, .5), (-.3, .8), (0, 0)):
                    ix, iy = np.clip(np.round(qx + ox * 1.6), 0, sz - 1).astype(int), np.clip(np.round(qy + oy * 1.6), 0, sz - 1).astype(int)
                    vis = vis + (qd < D[iy, ix] + .010) / 5
            hv = _n(l + V_)
            nh, vh = np.clip(np.sum(n * hv, 1), 0, 1), np.clip(np.sum(V_ * hv, 1), 0, 1)
            d = al2 / (np.pi * (nh * nh * (al2 - 1) + 1) ** 2)
            g = 1 / np.maximum(4 * (nl * (1 - rough ** 2 / 2) + rough ** 2 / 2) * (nv * (1 - rough ** 2 / 2) + rough ** 2 / 2), 1e-3)
            fr = f0 + (1 - f0) * ((1 - vh) ** 5)[:, None]
            col = np.asarray(col) * inten
            E = E + (nl * vis)[:, None] * col / np.pi * 1.4 * (.35 + .65 * ao)
            spec += (nl * vis * np.minimum(d * g, 30))[:, None] * fr * col * .8
        rf = 2 * np.sum(n * V_, 1, keepdims=True) * n - V_
        env_ = np.zeros_like(alb) + np.array(bg) * 2
        for d, col, inten, wd in env:
            d = _n(np.asarray(d, float))
            ww = np.sqrt(wd ** 2 + (rough * .9) ** 2)
            env_ += (np.exp(-((1 - np.clip(rf @ d, -1, 1)) / ww ** 2)) * inten * (wd / ww) ** 1.5)[:, None] * np.asarray(col)
        fe = f0 + (np.maximum(1 - rough[:, None], f0) - f0) * ((1 - nv) ** 5)[:, None]
        spec += env_ * fe * (.3 + .7 * ao)
        out = alb * (1 - metal) * E + spec
        out += np.array([.024, .87, 1.0]) * em * glow * (.55 + .6 * nv[:, None]) + .12 * em * glow
        H = np.tile(np.array(bg, np.float32), (w * h, 1))
        yy = np.repeat(np.linspace(1.5, .6, h), w)[:, None]
        H *= yy.astype(np.float32)
        H[px] = out
        H = H.reshape(h, w, 3) * exposure
        H = np.minimum(H, 12)
        # bloom, before the downsample
        br = np.maximum(H - .9, 0)
        s_ = h / 640
        bl = sum(np.stack([gaussian_filter(br[..., i], s_ * q_) for i in range(3)], 2) * k_ for q_, k_ in ((2.0, .30), (7, .16), (22, .09)))
        H = H + bl
        H = H.reshape(size[1], ss, size[0], ss, 3).mean((1, 3))
        # filmic curve per channel with a little cross-talk so neon goes white-hot
        X = H @ np.array([[.90, .05, .05], [.06, .88, .06], [.05, .06, .89]])
        X = np.clip(X * (2.51 * X + .03) / (X * (2.43 * X + .59) + .14), 0, 1)
        return (np.where(X <= .0031308, X * 12.92, 1.055 * X ** (1 / 2.4) - .055) * 255).round().astype(np.uint8)
