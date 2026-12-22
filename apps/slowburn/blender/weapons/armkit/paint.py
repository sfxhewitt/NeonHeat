"""The painter: turns baked occlusion, cavity, edge and rounded-normal maps into worn, readable materials.

Works on flat lists of covered texels. Noise is evaluated in 3D on the object, so it runs across UV seams unbroken.
"Stamps" draw machined and printed detail (panel lines, screws, vents, lettering, hazard stripes, light strips) as
signed-distance shapes in a projected frame of the model; relief goes into a height field that becomes normals at the end.
Lengths in stamps are model units (mm for guns, cm for props); heights are in millimetres.
"""
import fnmatch
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from . import lettering, native
from .bake import _nearest

FONTS = {'anton': '/usr/share/fonts/truetype/google-fonts/ofl/anton/Anton-Regular.ttf',
         'archivo': '/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf',
         'mono': '/usr/share/fonts/truetype/google-fonts/ofl/anonymouspro/AnonymousPro-Bold.ttf',
         'sans': '/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf',
         'medium': '/usr/share/fonts/truetype/google-fonts/Poppins-Medium.ttf',
         'narrow': '/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-Bold.ttf',
         'cjk': '/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc',
         'serif': '/usr/share/fonts/truetype/google-fonts/ofl/crimsontext/CrimsonText-Bold.ttf'}


def lin(c):
    """'#rrggbb' or 0..1 sRGB tuple -> linear rgb."""
    if isinstance(c, str):
        c = c.lstrip('#'); c = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = np.asarray(c, np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def ss(a, b, x):
    w = np.asarray(b - a); t = np.clip((x - a) / np.where(w == 0, 1e-9, w), 0, 1).astype(np.float32); return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


class Sub:
    """A selection of texels with local copies of everything a material needs."""

    def __init__(self, pt, s, seed=0):
        self.pt = pt; self.s = s; self.n = len(s); self.seed = seed
        self.P = pt.P[s]; self.N = pt.N[s]; self.ao = pt.ao[s]; self.cav = pt.cav[s]; self.edge = pt.edge[s]; self.px = pt.mpp[s]
        self.col = pt.col[s]; self.rough = pt.rough[s]; self.metal = pt.metal[s]; self.emis = pt.emis[s]; self.h = pt.h[s]; self.occ = pt.occ[s]; self.chip = pt.chip[s]
        self._off = (np.array([[17.1, 5.3, 9.7]]) * (seed % 23 + 1) * 0.37).astype(np.float32)

    def save(self):
        pt, s = self.pt, self.s
        pt.col[s] = self.col; pt.rough[s] = self.rough; pt.metal[s] = self.metal; pt.emis[s] = self.emis; pt.h[s] = self.h; pt.occ[s] = self.occ; pt.chip[s] = self.chip

    def band(self, f, oct=1, gain=0.5):
        """Keep noise coarser than the texels it lands on: finer octaves would only alias into grit. -> freq, octaves, amplitude."""
        lim = 0.45 / max(float(np.median(self.px)), 1e-9); f = np.array([f] * 3 if np.isscalar(f) else f, np.float32); top = float(f.max()); g = np.minimum(f, lim)
        o = max(1, min(oct, 1 + int(math.floor(math.log2(lim / float(g.max())) + 1e-6)))); r = lambda n: math.sqrt(sum(gain ** (2 * i) for i in range(n))) / sum(gain ** i for i in range(n))
        return g, o, r(oct) / r(o) * min(1.0, lim / top) ** .5

    def fbm(self, f, oct=4, seed=0, mode=0, gain=0.5, P=None):
        f, o, a = self.band(f, oct, gain); v = native.fbm(self.P + self._off if P is None else P, f, o, gain, self.seed * 31 + seed + 7, mode); return v * a if mode == 0 else v

    def cells(self, f, seed=0, jitter=1.0):
        return native.worley(self.P + self._off, self.band(f)[0], self.seed * 13 + seed + 3, jitter)

    def mix(self, m, col=None, rough=None, metal=None, emis=None, h=None, occ=None):
        """Lay something over what is there: m is coverage 0..1; h adds height (mm)."""
        m = np.broadcast_to(np.asarray(m, np.float32), (self.n,))
        if col is not None:
            c = lin(col) if isinstance(col, str) else np.asarray(col, np.float32)
            self.col += (c - self.col) * m[:, None]
        if rough is not None:
            self.rough += (rough - self.rough) * m
        if metal is not None:
            self.metal += (metal - self.metal) * m
        if emis is not None:
            self.emis += (emis - self.emis) * m
        if h is not None:
            self.h += h * m
        if occ is not None:
            self.occ += (occ - self.occ) * m

    def base(self, col, rough, metal=0.0):
        self.col[:] = lin(col) if isinstance(col, str) else np.asarray(col, np.float32); self.rough[:] = rough; self.metal[:] = metal; self.emis[:] = 0; self.occ[:] = 1; self.chip[:] = 0


# ---------------------------------------------------------------- distance helpers (all in stamp units)
def sd_poly(a, b, pts):
    p = np.asarray(pts, np.float32); d = np.full(a.shape, 1e18, np.float32); s = np.ones(a.shape, np.float32)
    m = len(p)
    for i in range(m):
        q, r = p[i], p[i - 1]; e = r - q; wx = a - q[0]; wy = b - q[1]
        t = np.clip((wx * e[0] + wy * e[1]) / max(float(e @ e), 1e-12), 0, 1); bx = wx - e[0] * t; by = wy - e[1] * t
        d = np.minimum(d, bx * bx + by * by)
        c1 = b >= q[1]; c2 = b < r[1]; c3 = e[0] * wy > e[1] * wx
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


def sd_line(a, b, pts, closed=False):
    p = np.asarray(pts, np.float32); d = np.full(a.shape, 1e18, np.float32)
    for i in range(len(p) if closed else len(p) - 1):
        q, r = p[i], p[(i + 1) % len(p)]; e = r - q; wx = a - q[0]; wy = b - q[1]
        t = np.clip((wx * e[0] + wy * e[1]) / max(float(e @ e), 1e-12), 0, 1); bx = wx - e[0] * t; by = wy - e[1] * t
        d = np.minimum(d, bx * bx + by * by)
    return np.sqrt(d)


def sd_box(a, b, w, h, r=0.0):
    qx = np.abs(a) - w / 2 + r; qy = np.abs(b) - h / 2 + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


def rot2(a, b, deg):
    if not deg:
        return a, b
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); return a * c + b * s, -a * s + b * c


_glyphs = {}


def text_mask(s, font, px=160, pad=8, spacing=0):
    k = (s, font, px, spacing)
    if k not in _glyphs:
        _glyphs[k] = lettering.drawn(k, lambda: _draw_text(s, font, px, pad, spacing))
    return _glyphs[k]


def _draw_text(s, font, px, pad, spacing):
    f = ImageFont.truetype(FONTS.get(font, font), px)
    if spacing:
        w = sum(f.getlength(ch) + spacing * px for ch in s); im = Image.new('L', (int(w) + pad * 2, int(px * 1.5))); d = ImageDraw.Draw(im); x = pad
        for ch in s:
            d.text((x, pad), ch, 255, font=f); x += f.getlength(ch) + spacing * px
    else:
        bb = f.getbbox(s); im = Image.new('L', (bb[2] - bb[0] + pad * 2, int(px * 1.6))); ImageDraw.Draw(im).text((pad - bb[0], pad), s, 255, font=f)
    bb = im.getbbox(); return np.asarray(im.crop((bb[0] - 2, bb[1] - 2, bb[2] + 2, bb[3] + 2)), np.float32) / 255


def sample(img, x, y, blur=0.0):
    """Bilinear lookup of a (h, w[, c]) image at x, y in 0..1 (y down), 0 outside; blur = footprint in image px."""
    import cv2
    if blur > 1:
        img = cv2.GaussianBlur(img, (0, 0), blur * 0.45)
    h, w = img.shape[:2]; mx = (x * w - 0.5).astype(np.float32); my = (y * h - 0.5).astype(np.float32)
    n = len(mx); pad = -n % 4096; mx = np.pad(mx, (0, pad), constant_values=-9).reshape(-1, 4096); my = np.pad(my, (0, pad), constant_values=-9).reshape(-1, 4096)
    r = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return r.reshape(-1, *img.shape[2:])[:n]


# ---------------------------------------------------------------- Painter
# side views use plain (z, y), top and bottom (x, z), front and back (x, y); lettering is mirrored where that view needs it
FRAMES = {'L': (2, 1, 0, 1), 'R': (2, 1, 0, -1), 'S': (2, 1, 0, 0), 'T': (0, 2, 1, 1), 'B': (0, 2, 1, -1), 'F': (0, 1, 2, 1), 'K': (0, 1, 2, -1)}
FLIP = 'LSTK'


class Painter:
    def __init__(self, models, builds, maps, size, scale):
        self.size = S = size; self.models = models; self.builds = builds
        uv, P, N, mod, part, mat, isl, dens, Tg, Bt = [], [], [], [], [], [], [], [], [], []
        self.tags = []; self.mats = []; pb = 0; ib = 0
        for i, b in enumerate(builds):
            m = ~b['slave']; uv.append(b['uv'][m]); P.append(b['P'][m]); N.append(b['N'][m]); mod.append(np.full(m.sum(), i)); part.append(b['part'][m] + pb); isl.append(b['isl'][m] + ib)
            mm = np.array([self._mat(x) for x in b['mats']]); mat.append(mm[b['mat'][m]]); dens.append(b['dens'][b['isl'][m]]); self.tags += b['tags']; pb += len(b['tags']); ib += len(b['dens'])
        uv, P, N, mod, part, mat, dens = [np.concatenate(x) for x in (uv, P, N, mod, part, mat, dens)]
        ids, b1, b2, core = native.raster(uv * S, S, 1.6)
        self.tex = np.nonzero(ids >= 0)[0]; t = ids[self.tex]; w1 = b1[self.tex][:, None]; w2 = b2[self.tex][:, None]; w0 = 1 - w1 - w2
        self.core = core; self.P = (P[t, 0] * w0 + P[t, 1] * w1 + P[t, 2] * w2).astype(np.float32)
        n = N[t, 0] * w0 + N[t, 1] * w1 + N[t, 2] * w2; self.N = (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)).astype(np.float32)
        self.mod = mod[t]; self.part = part[t]; self.mat = mat[t]; self.mpp = (1 / (scale * S * dens[t])).astype(np.float32)
        self.ao = _smooth(maps['ao'], ids >= 0, S)[self.tex]; self.cav = _smooth(maps['cav'], ids >= 0, S, 0.6)[self.tex]; self.edge = _smooth(maps['edge'], ids >= 0, S, 0.6)[self.tex]
        flat = np.concatenate([b['flat'] for b in builds])[self.part]; self.edge[flat] = 0
        k = len(self.tex); z = lambda v=0.0: np.full(k, v, np.float32)
        # rounded normals: average out the sampling noise, and leave open curved faces exactly as modelled
        ok2 = ids >= 0; bx = _smooth(maps['nrm'][:, 0], ok2, S, .7)[self.tex]; by = _smooth(maps['nrm'][:, 1], ok2, S, .7)[self.tex]; l = np.hypot(bx, by); f = ss(.05, .20, l); self.bev = np.stack([bx * f, by * f, np.sqrt(np.clip(1 - (l * f) ** 2, .04, 1))], 1).astype(np.float32)
        self.col = np.zeros((k, 3), np.float32); self.rough = z(.5); self.metal = z(); self.emis = z(); self.h = z(); self.occ = z(1); self.chip = z()
        self.scr = _scratches(S)
        self.units = [m.unit for m in models]

    def _mat(self, name):
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def run(self, lib):
        order = np.lexsort((self.part, self.mat)); key = self.mat[order].astype(np.int64) * 100000 + self.part[order]
        cut = np.nonzero(np.diff(key))[0] + 1
        for s in np.split(order, cut):
            sub = Sub(self, s, int(self.part[s[0]]) * 7 + 1); name = self.mats[self.mat[s[0]]]
            fn, args = lib(name); fn(sub, *args); sub.save()
        for i, m in enumerate(self.models):
            sel = np.nonzero(self.mod == i)[0]
            if not len(sel):
                continue
            tg = self.part[sel]
            for st in m.stamps:
                self._stamp(m, st, sel, tg)

    def coords(self, m, st, s):
        """Project texels of selection s into the stamp's frame -> a (right), b (up), keep-mask. Units of the model."""
        P = self.P[s] / m.unit + m.origin; N = self.N[s]; d = st.get('dir', 'S')
        if d in ('X', 'Y', 'Z'):                          # wrap around an axis: a = along, b = angle in degrees
            k = 'XYZ'.index(d); i, j = [(1, 2), (2, 0), (0, 1)][k]; c = st.get('c', (0, 0))
            u, v = P[:, i] - c[0], P[:, j] - c[1]; ang = np.degrees(np.arctan2(v, u)); r = np.hypot(u, v)
            a0 = st.get('a0', 0.0); b = (ang - a0 + 180) % 360 - 180
            nr = (N[:, i] * u + N[:, j] * v) / np.maximum(r, 1e-6)
            if st.get('arc'):
                b = b * np.pi / 180 * st['arc']           # degrees -> length at radius `arc`
            return P[:, k], b, nr > st.get('tol', 0.5)
        if isinstance(d, str):
            i, j, k, sg = FRAMES[d]; return P[:, i], P[:, j], (np.abs(N[:, k]) if sg == 0 else N[:, k] * sg) > st.get('tol', 0.6)
        if isinstance(d[0], str):                         # ('cyl', radius, angle0): wrapped round Y, a = arc length, b = height
            _, r, a0 = d; ang = (np.degrees(np.arctan2(P[:, 0], P[:, 2])) - a0 + 180) % 360 - 180; rr = np.maximum(np.hypot(P[:, 0], P[:, 2]), 1e-6)
            return np.radians(ang) * r, P[:, 1], (N[:, 0] * P[:, 0] + N[:, 2] * P[:, 2]) / rr > st.get('tol', 0.3)
        o, u, v = [np.array(x, np.float32) for x in d]; u = u / np.linalg.norm(u); v = v / np.linalg.norm(v)   # (origin, right, up)
        n = np.cross(u, v)
        return (P - o) @ u, (P - o) @ v, (N @ n) > st.get('tol', 0.6)

    def _stamp(self, m, st, sel, tg):
        on = st.get('on', '*'); on = [on] if isinstance(on, str) else on
        ok = np.array([any(fnmatch.fnmatch(t, o) for o in on) for t in self.tags])
        keep = ok[tg]
        if 'z' in st:
            z = self.P[sel, 2] / m.unit + m.origin[2]; keep &= (z >= st['z'][0]) & (z <= st['z'][1])
        if 'y' in st:
            z = self.P[sel, 1] / m.unit + m.origin[1]; keep &= (z >= st['y'][0]) & (z <= st['y'][1])
        if 'x' in st:
            z = self.P[sel, 0] / m.unit + m.origin[0]; keep &= (z >= st['x'][0]) & (z <= st['x'][1])
        s = sel[keep]
        if not len(s):
            if not st.get('quiet'):
                print(f'  ! {m.name}: stamp {st["kind"]} on {on} touches nothing')
            return
        a, b, k = self.coords(m, st, s)
        s, a, b = s[k], a[k], b[k]
        if not len(s):
            if not st.get('quiet'):
                print(f'  ! {m.name}: stamp {st["kind"]} on {on} dir {st.get("dir", "S")} faces nothing')
            return
        sub = Sub(self, s, m.seed); sub.unit = m.unit; sub.Q = (self.P[s] / m.unit + m.origin).astype(np.float32); sub.w = np.maximum(sub.px / m.unit, 1e-6)   # texel size in model units
        n0 = STAMPS[st['kind']](sub, a, b, st)
        if n0 == 0 and not st.get('quiet'):
            print(f'  ! {m.name}: stamp {st["kind"]} {st.get("at", st.get("s", ""))} missed ({on}, {st.get("dir", "S")})')
        sub.save()

    def maps(self, ao_floor=0.0, detail=1.0, grime=0.25):
        """-> albedo (S,S,3) sRGB u8, nrm u8, mask u8, all top row first."""
        S = self.size; near = _nearest_mask(self.tex, S)
        H = np.zeros(S * S, np.float32); H[self.tex] = self.h; H = H[near].reshape(S, S)
        mpp = np.zeros(S * S, np.float32); mpp[self.tex] = self.mpp; mpp = mpp[near].reshape(S, S) * 1000      # mm per texel
        gx = np.zeros_like(H); gy = np.zeros_like(H)
        gx[:, 1:-1] = (H[:, 2:] - H[:, :-2]) / 2; gy[1:-1] = (H[2:] - H[:-2]) / 2
        gx = (gx / mpp).ravel()[self.tex] * detail; gy = (gy / mpp).ravel()[self.tex] * detail
        bz = np.maximum(self.bev[:, 2], 0.2); nx = self.bev[:, 0] / bz - gx; ny = self.bev[:, 1] / bz - gy
        l = 1 / np.sqrt(nx * nx + ny * ny + 1); nx *= l; ny *= l
        full = lambda v: v[self._back(near)]
        idx = self._back(near)
        ao = np.clip(self.ao * self.occ, 0, 1)
        col = self.col * (1 - grime * (1 - np.clip(self.cav, 0, 1)) * (self.emis < .3))[:, None]
        alb = np.round(srgb(col) * 255).astype(np.uint8)[idx].reshape(S, S, 3)[::-1]
        nrm = np.stack([nx * .5 + .5, ny * .5 + .5, np.clip(self.rough, 0.04, 1)], 1); nrm = np.round(nrm * 255).astype(np.uint8)[idx].reshape(S, S, 3)[::-1]
        msk = np.stack([np.clip(self.metal, 0, 1), np.clip(self.emis, 0, 1), np.maximum(ao, ao_floor)], 1); msk = np.round(msk * 255).astype(np.uint8)[idx].reshape(S, S, 3)[::-1]
        return alb, nrm, msk

    def _back(self, near):
        if not hasattr(self, '_bk'):
            pos = np.zeros(self.size ** 2, np.int64); pos[self.tex] = np.arange(len(self.tex)); self._bk = pos[near]
        return self._bk


def _scratches(S, n=5200, seed=5):
    """Fine random hairlines over the whole atlas: islands cut them, nobody can tell."""
    import cv2
    r = np.random.RandomState(seed); im = np.zeros((S, S), np.uint8)
    for _ in range(int(n * (S / 2048) ** 2)):
        x, y = r.rand(2) * S; a = r.rand() * 6.283; l = 6 + r.exponential(26); b = a + r.normal() * .25; m = (x + math.cos(a) * l * .5, y + math.sin(a) * l * .5); e = (m[0] + math.cos(b) * l * .5, m[1] + math.sin(b) * l * .5)
        cv2.polylines(im, [np.int32(np.array([(x, y), m, e]) * 16)], False, int(50 + 205 * r.rand() ** 2), 1, cv2.LINE_AA, 4)
    return (im.astype(np.float32) / 255).ravel()


def _nearest_mask(tex, S):
    ok = np.zeros(S * S, bool); ok[tex] = True
    return _nearest(ok, S)


def _smooth(a, ok, S, sig=1.0):
    import cv2
    m = ok.reshape(S, S).astype(np.float32); v = a.reshape(S, S).astype(np.float32) * m
    b = cv2.GaussianBlur(v, (0, 0), sig) / np.maximum(cv2.GaussianBlur(m, (0, 0), sig), 1e-4)
    return b.ravel()


# ---------------------------------------------------------------- stamps
def _apply(sub, m, st, depth=None):
    """Colour, relief and light for coverage m. d > 0 sinks, d < 0 raises (mm)."""
    d = st.get('d', 0.0) if depth is None else depth
    keep = 1 - sub.chip * st.get('chips', 0.0)
    mm = m * keep
    if 'mul' in st:
        sub.col *= (1 + (st['mul'] - 1) * m)[:, None]
    if 'col' in st:
        sub.mix(mm * st.get('a', 1.0), col=st['col'])
    if 'rough' in st:
        sub.mix(mm, rough=st['rough'])
    if 'metal' in st:
        sub.mix(mm, metal=st['metal'])
    if 'glow' in st:
        g = st['glow']; sub.mix(m, col=g, emis=st.get('power', 1.0), rough=0.35, metal=0.0)
    if d:
        sub.h -= d * m
        if d > 0:
            sub.occ *= 1 - np.clip(0.5 * d, 0, 0.75) * m * (0 if 'glow' in st else 1)
    return int((m > 0.05).sum())


def edge_aa(d, w, soft=0.0):
    """Coverage of the inside of a signed distance with one-texel antialiasing (plus a softer wall if asked)."""
    h = 0.6 * w + soft; return 1 - ss(-h, h, d)


def _line(sub, a, b, st):
    d = sd_line(a, b, st['pts'], st.get('closed', False)) - st.get('w', 1.4) / 2
    if st.get('dash'):
        on, per = st['dash']; p = np.asarray(st['pts'], np.float32); e = p[-1] - p[0]; e = e / np.linalg.norm(e); t = (a - p[0][0]) * e[0] + (b - p[0][1]) * e[1]
        d = np.maximum(d, np.abs((t % per) - on / 2) - on / 2)
    m = edge_aa(d, sub.w)
    st2 = dict(st); st2.setdefault('mul', 0.45) if 'glow' not in st and 'col' not in st else None
    n = _apply(sub, m, st2, st.get('d', 0.6 if 'glow' not in st else 0.3))
    if st.get('lip', 'glow' not in st and 'col' not in st):   # light catches the edge of the groove
        r = np.exp(-np.maximum(d, 0) / np.maximum(sub.w * 1.1, .4)) * (d > 0); sub.col *= (1 + 0.22 * r)[:, None]
    return n


def _poly(sub, a, b, st):
    d = sd_poly(a, b, st['pts']) - st.get('r', 0.0)
    if st.get('ring'):
        d = np.abs(d) - st['ring'] / 2
    return _apply(sub, edge_aa(d, sub.w, st.get('soft', 0)), st)


def _rect(sub, a, b, st):
    x, y = rot2(a - st['at'][0], b - st['at'][1], st.get('rot', 0)); w, h = st['w'], st['h']
    n = st.get('n', 1); p = st.get('pitch', (0, 0)); p = (p, 0) if np.isscalar(p) else p; tot = np.zeros(len(a), np.float32)
    for i in range(n):
        k = i - (n - 1) / 2; X = a - st['at'][0] - k * p[0]; Y = b - st['at'][1] - k * p[1]; X, Y = rot2(X, Y, st.get('rot', 0))
        d = sd_box(X, Y, w, h, st.get('r', 0.0))
        if st.get('ring'):
            d = np.abs(d) - st['ring'] / 2
        tot = np.maximum(tot, edge_aa(d, sub.w, st.get('soft', 0)))
    r = _apply(sub, tot, st)
    if st.get('lip'):
        pass
    return r


def _circle(sub, a, b, st):
    tot = np.zeros(len(a), np.float32); ats = st['at'] if isinstance(st['at'], list) else [st['at']]
    for at in ats:
        d = np.hypot(a - at[0], b - at[1]) - st['r']
        if st.get('ring'):
            d = np.abs(d) - st['ring'] / 2
        tot = np.maximum(tot, edge_aa(d, sub.w, st.get('soft', 0)))
    return _apply(sub, tot, st)


def _screw(sub, a, b, st):
    """Countersunk machine screw(s): dark seat, domed steel head, driver recess."""
    r = st.get('r', 3.5); n = 0; ats = st['at'] if isinstance(st['at'], list) else [st['at']]; mm = sub.unit * 1000
    for q, at in enumerate(ats):
        x, y = rot2(a - at[0], b - at[1], st.get('rot', 25 + q * 47)); d = np.hypot(x, y)
        seat = edge_aa(d - r * 1.22, sub.w); head = edge_aa(d - r, sub.w)
        n += int((head > .1).sum())
        sub.mix(seat * (1 - head), col='#0b0c10', rough=0.8, metal=0.0); sub.h -= seat * (1 - head) * 0.5 * r * mm / 3.5
        dark = st.get('dark', False)
        sub.mix(head, col=st.get('col', '#4a4d55' if dark else '#a9adb5'), rough=0.34, metal=1.0); sub.h += head * (0.18 * r * mm * (1 - (d / r) ** 2) - 0.12)
        sub.col *= (1 + 0.5 * head * ss(0.7, 0.98, d / r) * (1 - ss(0.98, 1.05, d / r)))[:, None]
        k = st.get('slot', 'hex')
        if k == 'hex':
            ang = np.arctan2(y, x); e = d * np.cos((ang + math.pi / 6) % (math.pi / 3) - math.pi / 6) - r * 0.45
        elif k == 'plus':
            e = np.minimum(sd_box(x, y, r * 1.25, r * .34, .1), sd_box(x, y, r * .34, r * 1.25, .1))
        elif k == 'slot':
            e = sd_box(x, y, r * 1.7, r * .36, .05)
        else:                                             # three-lobed security bit
            ang = np.arctan2(y, x); e = d - r * (0.42 + 0.12 * np.cos(3 * ang))
        m = edge_aa(e, sub.w) * head; sub.mix(m, col='#08090c', rough=.7, metal=0.0); sub.h -= m * 0.35 * r * mm / 3.5; sub.occ *= 1 - .5 * m
    return n


def _hex(sub, a, b, st):
    """Honeycomb openings inside a polygon (pts) or everywhere: cell = pitch, wall = bar width."""
    c = st.get('cell', 8.0); wall = st.get('wall', 2.0); s3 = math.sqrt(3); x, y = rot2(a - st.get('o', (0, 0))[0], b - st.get('o', (0, 0))[1], st.get('rot', 0))
    def near(ox, oy):
        px = np.round((x - ox) / c) * c + ox; py = np.round((y - oy) / (c * s3)) * c * s3 + oy; return x - px, y - py, px, py
    x0, y0, p0, q0 = near(0, 0); x1, y1, p1, q1 = near(c / 2, c * s3 / 2); t = x0 ** 2 + y0 ** 2 < x1 ** 2 + y1 ** 2
    dx = np.where(t, x0, x1); dy = np.where(t, y0, y1); cx = np.where(t, p0, p1); cy = np.where(t, q0, q1)
    adx, ady = np.abs(dx), np.abs(dy); d = np.maximum(adx, adx * .5 + ady * s3 / 2) - (c - wall) / 2
    if 'pts' in st:                                       # only whole cells
        ux, uy = rot2(cx, cy, -st.get('rot', 0)); d = np.where(sd_poly(ux + st.get('o', (0, 0))[0], uy + st.get('o', (0, 0))[1], st['pts']) < -c * st.get('whole', 0.45), d, 1e3)
    m = edge_aa(d, sub.w); st2 = dict(st)
    glow = st2.pop('glow', None); st2.setdefault('mul', 0.18); st2.setdefault('rough', 0.8); st2.setdefault('metal', 0.0)
    r = _apply(sub, m, st2, st.get('d', 1.6))
    if glow is not None:
        inner = edge_aa(d + st.get('inner', 1.1), sub.w, .3); f = np.ones(len(a), np.float32)
        if 'fade' in st:
            f = ss(st['fade'][0], st['fade'][1], a)
        if st.get('twinkle'):
            f = f * (0.45 + 0.55 * ((np.sin(cx * 12.9898 + cy * 78.233) * 43758.5453) % 1))
        sub.mix(inner * (f > 0.02), col=glow); sub.emis = np.maximum(sub.emis, inner * f * st.get('power', 1.0))
    lip = np.exp(-np.maximum(d, 0) / np.maximum(sub.w, .4)) * (d > 0) * (d < wall); sub.col *= (1 + 0.35 * lip)[:, None]
    return r


def _text(sub, a, b, st):
    img = text_mask(st['s'], st.get('font', 'anton'), spacing=st.get('sp', 0)); ih, iw = img.shape; h = st['h']; w = h * iw / ih * st.get('sx', 1.0)
    x, y = rot2(a - st['at'][0], b - st['at'][1], st.get('rot', 0))
    if bool(st.get('flip')) != (str(st.get('dir', 'S')) in FLIP if isinstance(st.get('dir', 'S'), str) else False):
        x = -x
    y = -y if st.get('vflip') else y
    al = st.get('al', 'c'); x = x + {'c': w / 2, 'l': 0, 'r': w}[al]
    u = x / w; v = 0.5 - y / h; k = (u > -.05) & (u < 1.05) & (v > -.1) & (v < 1.1)
    m = np.zeros(len(a), np.float32)
    if not k.any():
        return 0
    m[k] = sample(img, u[k], v[k], float(np.median(sub.w[k])) * ih / h)
    m = ss(0.25, 0.75, m) if st.get('crisp', True) else m
    st2 = dict(st); st2.setdefault('chips', 0.9); st2.setdefault('col', '#d8dade') if 'glow' not in st else None
    return _apply(sub, m, st2)


def _stripes(sub, a, b, st):
    """Hazard stripes inside a polygon."""
    m = edge_aa(sd_poly(a, b, st['pts']), sub.w) if 'pts' in st else np.ones(len(a), np.float32); x, _ = rot2(a, b, st.get('rot', 45)); p = st.get('period', 14.0)
    t = np.abs(((x + st.get('phase', 0)) / p) % 1 - 0.5) * p - p * st.get('duty', 0.5) / 2; on = edge_aa(t, sub.w); keep = 1 - sub.chip * st.get('chips', 1.0)
    if st.get('c1'):
        sub.mix(m * keep * on, col=st['c1'], rough=st.get('rough', .5), metal=0.0)
    if st.get('c2'):
        sub.mix(m * keep * (1 - on), col=st['c2'], rough=st.get('rough', .5), metal=0.0)
    return int((m > .1).sum())


def _knurl(sub, a, b, st):
    """Grip texture inside a polygon: diamonds, ribs (along a), or dimples. d = height in mm."""
    d0 = sd_poly(a, b, st['pts']) if 'pts' in st else np.full(len(a), -99, np.float32); m = 1 - ss(-st.get('fade', 1.5), 0, d0); p = st.get('pitch', 3.0); x, y = rot2(a, b, st.get('rot', 0)); k = st.get('style', 'diamond'); d = st.get('d', .5)
    if k == 'diamond':
        u = np.abs((x + y) / p % 1 - .5) * 2; v = np.abs((x - y) / p % 1 - .5) * 2; h = np.minimum(u, v); h = ss(.1, .6, h)
    elif k == 'ribs':
        h = ss(.15, .55, np.abs(x / p % 1 - .5) * 2)
    else:
        X = (x / p) % 1 - .5; Y = ((y / p) + .5 * (np.floor(x / p) % 2)) % 1 - .5; h = 1 - ss(.22, .36, np.hypot(X, Y))
    sub.h += m * d * (h - .6); sub.col *= (1 + m * st.get('shade', .5) * (h - .7))[:, None]; sub.occ *= 1 - .4 * m * (1 - h)
    sub.mix(m, rough=st['rough']) if 'rough' in st else None
    sub.mix(m * st.get('a', 1.0), col=st['col'] if isinstance(st.get('col'), np.ndarray) else lin(st['col']) * (.55 + .6 * h)[:, None]) if 'col' in st else None
    return int((m > .1).sum())


def _grad(sub, a, b, st):
    """Colour wash along the frame's a axis from st['f'][0] to st['f'][1]."""
    t = ss(st['f'][0], st['f'][1], a if st.get('along', 'a') == 'a' else b) * st.get('a', 1.0) * (1 - sub.chip * st.get('chips', 0.0))
    if st.get('noise'):
        t = np.clip(t + st['noise'] * sub.fbm(st.get('nf', 80), 4, 5) * (t > 0.001), 0, 1)
    k = {q: st[q] for q in ('col', 'rough', 'metal') if q in st}; sub.mix(t, **k)
    if 'mul' in st:
        sub.col *= (1 + (st['mul'] - 1) * t)[:, None]
    return int((t > .05).sum())


def _image(sub, a, b, st):
    """RGBA picture (float 0..1 sRGB, alpha last) centred at `at`, w x h."""
    if '_pm' not in st:
        q = np.asarray(st['img'], np.float32); st['_pm'] = np.concatenate([q[..., :3] * q[..., 3:], q[..., 3:]], 2)
    img = st['_pm']; x, y = rot2(a - st['at'][0], b - st['at'][1], st.get('rot', 0)); x = -x if bool(st.get('flip')) != (st.get('dir', 'S') in FLIP if isinstance(st.get('dir', 'S'), str) else False) else x; u = x / st['w'] + .5; v = .5 - y / st['h']; k = (u > 0) & (u < 1) & (v > 0) & (v < 1)
    if not k.any():
        return 0
    c = sample(img, u[k], v[k], float(np.median(sub.w[k])) * img.shape[0] / st['h']); m = np.zeros(len(a), np.float32); m[k] = c[:, 3] * (1 - sub.chip[k] * st.get('chips', .8)); col = sub.col.copy(); col[k] = lin(c[:, :3] / np.maximum(c[:, 3:], 1e-3))
    sub.col += (col - sub.col) * m[:, None]
    sub.mix(m, rough=st.get('rough', .45), metal=st.get('metal', 0.0))
    if 'emit' in st:
        e = np.zeros(len(a), np.float32); lum = c[:, :3].max(1); e[k] = c[:, 3] * lum * st['emit']; sub.emis = np.maximum(sub.emis * (1 - m), e)
    if st.get('d'):
        sub.h -= st['d'] * m
    return int((m > .1).sum())


def _fn(sub, a, b, st):
    r = st['fn'](sub, a, b); return 1 if r is None else r


STAMPS = dict(line=_line, poly=_poly, rect=_rect, circle=_circle, screw=_screw, hex=_hex, text=_text, stripes=_stripes, knurl=_knurl, grad=_grad, image=_image, fn=_fn)
