"""Painters: small functions over a Ctx (texels of one part). Combine them in lists. Colours are given as sRGB hex and used linear."""
import functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .sdf import poly2


def col(h): h = h.lstrip('#'); c = np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)]) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): t = np.asarray(t); return a + (b - a) * (t[:, None] if np.ndim(a) == 2 or np.ndim(b) == 1 and np.ndim(t) == 1 else t)


def over(c, m, rgb=None, rough=None, metal=None, emis=None, h=None, wet=None):
    """Blend a layer in by mask m (0..1)."""
    m = np.clip(m, 0, 1)
    if rgb is not None: r = col(rgb) if isinstance(rgb, str) else np.asarray(rgb); c.rgb = c.rgb + (r - c.rgb) * m[:, None]
    for k, v in (('rough', rough), ('metal', metal), ('emis', emis), ('wet', wet)):
        if v is not None: o = getattr(c, k); setattr(c, k, o + (v - o) * m)
    if h is not None: c.h = c.h + h * m
    return c


def base(rgb, rough=.5, metal=0.0, var=.12, rvar=.08, freq=14, wet=1.0):
    r = col(rgb)
    def f(c): n = c.n(freq, 5); c.rgb = r * (1 + var * n)[:, None]; c.rough = np.clip(rough + rvar * c.n(freq * 1.7, 4, 5), .05, 1); c.metal = np.full(c.n_, float(metal)); c.wet = np.full(c.n_, wet)
    return f


# ------------------------------------------------------------------ shapes in the plate's own (u, v), metres: negative inside
def rect(c, x, y, w, h, r=0.0, rot=0.0):
    u, v = c.u - x, c.v - y
    if rot: a = np.radians(rot); u, v = u * np.cos(a) + v * np.sin(a), -u * np.sin(a) + v * np.cos(a)
    q = np.stack([abs(u) - w / 2 + r, abs(v) - h / 2 + r], 1); return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r
def circ(c, x, y, r): return np.hypot(c.u - x, c.v - y) - r
def tri(c, x, y, r, rot=0): a = np.radians(rot + np.array([90, 210, 330])); return poly2(np.stack([c.u - x, c.v - y], 1), np.stack([np.cos(a), np.sin(a)], 1) * r)
def poly(c, p): return poly2(np.stack([c.u, c.v], 1), np.asarray(p, float))
def line(c, pts):
    d = np.full(c.n_, 1e9); p = np.stack([c.u, c.v], 1); pts = np.asarray(pts, float)
    for a, b in zip(pts[:-1], pts[1:]): e = b - a; w = p - a; t = np.clip((w @ e) / max(e @ e, 1e-12), 0, 1); d = np.minimum(d, np.linalg.norm(w - t[:, None] * e, axis=1))
    return d


def groove(c, d, w=.0022, depth=.0014, dark=.55, rough=.1):
    """Engraved line where |d| < w."""
    m = 1 - sm(w * .35, w, abs(d)); c.h = c.h - depth * m; c.rgb = c.rgb * (1 - dark * m)[:, None]; c.rough = np.clip(c.rough + rough * m, 0, 1); c.groove = np.maximum(getattr(c, 'groove', np.zeros(c.n_)), m); return m
def raised(c, d, h=.0015, k=.002): m = 1 - sm(-k, 0, d); c.h = c.h + h * m; return m
def sunk(c, d, h=.0015, k=.002): m = 1 - sm(-k, 0, d); c.h = c.h - h * m; return m
def rivet(c, pts, r=.0045, h=.0018, rgb=None, metal=None, rough=None):
    for x, y in pts:
        d = np.hypot(c.u - x, c.v - y); m = 1 - sm(r * .82, r, d); c.h = c.h + h * np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1)) - h * .5 * np.exp(-((d - r * 1.25) / (r * .3)) ** 2); c.rgb = c.rgb * (1 - .45 * np.exp(-((d - r * 1.2) / (r * .35)) ** 2))[:, None]
        if rgb is not None: over(c, m, rgb, rough, metal)
def hexbolt(c, pts, r=.006, h=.0016, rgb='#8d9198'):
    for x, y in pts:
        u, v = c.u - x, c.v - y; a = np.arctan2(v, u) + x * 91; k = np.cos(np.pi / 6) / np.cos((a % (np.pi / 3)) - np.pi / 6); d = np.hypot(u, v) - r * k; m = 1 - sm(-.0008, .0004, d); c.h += h * m; over(c, m, rgb, .38, 1.0); s = 1 - sm(r * .36, r * .5, np.hypot(u, v)); c.h -= h * .8 * s; c.rgb *= (1 - .7 * s)[:, None]; c.rgb *= (1 - .5 * np.exp(-(d / .0012) ** 2) * (d > 0))[:, None]


# ------------------------------------------------------------------ text and marks
FONTS = {}
@functools.lru_cache(None)
def _font(size, kind):
    import glob
    want = {'sans': ['DejaVuSansCondensed-Bold', 'LiberationSansNarrow-Bold', 'DejaVuSans-Bold'], 'mono': ['DejaVuSansMono-Bold', 'LiberationMono-Bold'], 'jp': ['NotoSansCJK-Bold', 'NotoSansCJK-Black']}[kind]; fs = glob.glob('/usr/share/fonts/**/*.[to]t[fc]', recursive=True)
    for w in want:
        for f in fs:
            if w in f: return ImageFont.truetype(f, size)
    return ImageFont.truetype(fs[0], size)
@functools.lru_cache(None)
def glyphs(txt, kind='sans', space=0):
    f = _font(96, kind); l, t, r, b = f.getbbox(txt); W = r - l + space * (len(txt) - 1); im = Image.new('L', (W + 8, b - t + 8)); d = ImageDraw.Draw(im); x = 4 - l
    for ch in txt: d.text((x, 4 - t), ch, 255, f); x += f.getlength(ch) + space
    return np.asarray(im, float) / 255
def stamp(c, img, x, y, h, rot=0, flip=False):
    """Mask of a grey image h metres tall centred on (x, y)."""
    H, W = img.shape; u, v = c.u - x, c.v - y; a = np.radians(rot); u, v = u * np.cos(a) + v * np.sin(a), -u * np.sin(a) + v * np.cos(a); u = -u if flip != getattr(c, 'flip', False) else u; X, Y = u / h * H + W / 2, -v / h * H + H / 2
    from scipy.ndimage import gaussian_filter, map_coordinates
    s = np.median(c.mpt) / h * H * .45; g = gaussian_filter(img, s) if s > .6 else img; return map_coordinates(g, [Y, X], order=1, cval=0)
def text(c, t, x, y, h, rgb='#cfd3da', rot=0, kind='sans', rough=None, wear=.35, space=0, flip=False, emis=None):
    m = stamp(c, glyphs(t, kind, space), x, y, h, rot, flip)
    if wear: m = m * (1 - wear * sm(.05, .5, c.n(90, 4, 77)))
    over(c, m, rgb, rough, None, emis); return m


# ------------------------------------------------------------------ surface effects
def edges(rgb='#9a9ea6', rough=.32, metal=1.0, w=.003, amt=.9, freq=60, bias=0.0):
    """Paint worn off exposed edges, showing bare metal (or a lighter substrate)."""
    def f(c): e = c.wear(w); n = c.n(freq, 5, 3); m = sm(.42, .62, e * (.72 + .5 * n) + bias) * amt; over(c, m, rgb, rough, metal, h=-.0002)
    return f
def scratches(rgb='#9a9ea6', amt=.5, rough=.3, metal=1.0, seed=0, dens=.5):
    def f(c):
        m = np.zeros(c.n_)
        for k in range(3): r = np.random.RandomState(seed + k + c.seed); R = np.linalg.qr(r.randn(3, 3))[0]; from . import fast; n = fast.noise(c.P @ R, [260, 9, 9], 2, seed + k); g = fast.noise(c.P, 9, 3, seed + k + 40); m = np.maximum(m, sm(.52 + .1 * (1 - dens), .72, n) * sm(-.1, .35, g + dens - .5))
        over(c, m * amt, rgb, rough, metal, h=-.0003)
    return f
def grime(rgb='#15110d', amt=.6, rough=.75, low=.0, freq=11):
    """Dirt in occluded places, blotches, and from the ground up (low: height in metres it reaches)."""
    def f(c): n = c.n(freq, 5, 9); m = sm(.25, .95, (1 - c.ao) * 1.25 + .25 * n + .55 * c.cav()); g = sm(0, 1, (low - c.P[:, 1]) / max(low, 1e-3) + .35 * n) if low else 0; over(c, np.maximum(m, g) * amt, rgb, rough, 0.0)
    return f
def drips(rgb='#0c0a09', amt=.4, rough=.25, freq=70, long=3.5, seed=0):
    """Rain and rust runs, down the T-pose vertical."""
    def f(c): from . import fast; n = fast.noise(c.P, [freq, long, freq], 3, seed + c.seed); m = sm(.12, .5, n) * sm(-.3, .3, c.n(5, 3, 21)) * (1 - abs(c.N[:, 1])) ; over(c, m * amt, rgb, rough)
    return f
def beads(amt=.0007, freq=95, cover=.45, rough=.08):
    """Standing water: beads on upward surfaces."""
    def f(c): f1, f2, k = c.w(freq, 3); r = .18 + .26 * k; m = sm(0, .12, r - f1) * (k > 1 - cover) * sm(-.25, .35, c.n(8, 3, 31) + .3 * c.N[:, 1]) * c.wet; c.h += amt * np.sqrt(np.clip(1 - (f1 / r) ** 2, 0, 1)) * (m > 0) * c.wet; over(c, m, None, rough); c.rgb *= (1 - .25 * m)[:, None]
    return f
def wetfilm(amt=.5, rough=.12, dark=.3, freq=6):
    def f(c): m = sm(-.15, .4, c.n(freq, 4, 51) + .25 * c.N[:, 1]) * amt * c.wet; over(c, m, None, rough); c.rgb *= (1 - dark * m)[:, None]
    return f
def bumps(amt=.0006, freq=60, octv=3, mode=0, seed=1):
    def f(c): c.h += amt * c.n(freq, octv, seed, mode)
    return f
def glow(c, m, rgb='#ffffff', keep=.25): over(c, m, col(rgb) * keep, .25, 0.0, 1.0)
def when(pred, *fs):
    """Apply painters only where pred(c) (0..1 mask) holds."""
    def f(c):
        m = np.asarray(pred(c), float); o = {k: getattr(c, k).copy() for k in ('rgb', 'rough', 'metal', 'emis', 'h', 'wet')}
        for g in fs: g(c)
        for k, v in o.items(): n = getattr(c, k); setattr(c, k, v + (n - v) * (m[:, None] if v.ndim == 2 else m))
    return f
def do(fn): return fn
