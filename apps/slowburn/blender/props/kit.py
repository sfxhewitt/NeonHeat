"""Shared bits for the props: the PropDef record, patches wrapped on cylinders, and a few painted effects."""
import math
import numpy as np
from armkit.geo import *
from armkit import lettering, native
from armkit.paint import lin, ss, edge_aa


def P(name, shape, mass, surface, friction, restitution, hp, breaks, glow=None, fixed=False, dens=1.0):
    m = Model('prop_' + name, 0.01, dens); d = dict(mesh='prop_' + name, shape=shape, half=None, mass=mass, surface=surface, friction=friction, restitution=restitution, hp=hp, breaks=breaks)
    if glow:
        d['glow'] = list(glow)
    if fixed:
        d['fixed'] = True
    m.defn = d; m.type = name; return m


def thin(p):
    """Thin-walled thing (bowl, glass): the far wall is not an edge, so no edge wear."""
    p.flat = True; return p


def band_patch(r, y0, y1, a0, a1, n, mat='steel', tag='patch', bow=None):
    """Curved label standing just off a cylinder round Y; angles in degrees from +Z towards +X."""
    V_, F, U = [], [], []
    for k in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * k / n); V_ += [(r * math.sin(a), y0, r * math.cos(a)), (r * math.sin(a), y1, r * math.cos(a))]
    for k in range(n):
        s0, s1 = [r * math.radians(a0 + (a1 - a0) * q / n) for q in (k, k + 1)]; F.append([2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1]); U.append([(s0, y0), (s1, y0), (s1, y1), (s0, y1)])
    p = Part(V_, F, U, [0] * n, [mat] * n, 60, tag); p.flat = True; return p


def cyl_frame(r, a0=0.0):
    """Stamp frame wrapped round Y: a = arc length from angle a0 (degrees from +Z towards +X), b = height."""
    return ('cyl', r, a0)


def ring_paint(y0, y1, col, rough=None, chips=1.0):
    def f(t, a, b):
        m = edge_aa(np.maximum(y0 - a, a - y1), t.w) * (1 - t.chip * chips); t.mix(m, col=col, metal=0.0); t.mix(m, rough=rough) if rough else None
    return f


def gauge_marks(y0, y1):
    def f(t, a, b):
        k = np.abs(((a - y0) / (y1 - y0) * 6) % 1 - .5); m = ss(.36, .44, k); t.mix(m * .85, col='#1a0d06'); t.emis *= 1 - .9 * m
        lv = ss(y1 - 2.2, y1 - 2.8, a); t.emis *= .25 + .75 * lv
    return f


def barcode(x, y, w, h):
    def f(t, a, b):
        u = (a - x) / w + .5; k = np.floor(u * 38).astype(int); bar = (((k * 7919 + 13) * 104729 >> 3) % 5 < 2) & (u > 0) & (u < 1) & (np.abs(b - y) < h / 2); t.mix(bar.astype(np.float32), col='#15161a')
    return f


def paper_glow(y0, y1, r0):
    """Lit washi: bright belly, dark bamboo hoops, shaded ends."""
    def f(t, a, b):
        k = (a > y0 + .05) & (a < y1 - .05) & (t.metal < .5) & (t.emis > .01); hoop = np.abs(((a - y0) / (y1 - y0) * 12) % 1 - .5); rib = ss(.34, .47, hoop) * k; mid = np.sin(np.pi * np.clip((a - y0) / (y1 - y0), 0, 1)) ** .6; fib = t.fbm((60, 160, 60), 4, 3)
        c = lin('#f2581a') + (lin('#ffc27a') - lin('#f2581a')) * (mid ** 2.2)[:, None]; t.col[:] = np.where(k[:, None], c * (1 + .12 * fib)[:, None], t.col); t.emis[:] = np.where(k, (.10 + .34 * mid) * (1 - .55 * rib) * (1 + .12 * fib), t.emis); t.h += rib * -1.6; t.col *= (1 - .35 * rib)[:, None]
    return f


def folds(y0, y1):
    """Plastic sack: gathered folds running up to the knot, creases everywhere, wet sheen."""
    def f(t, a, b):
        g = ss(20, y0, a); w = np.sin(np.radians(b) * 17 + 2.2 * t.fbm(6, 3, 1) * 3); r1 = t.fbm(14, 4, 2, mode=1, gain=.55); r2 = t.fbm(38, 3, 3, mode=1, gain=.5)
        t.h += 5.0 * g * w + 7 * r1 + 1.2 * r2; t.rough[:] = np.clip(.36 - .10 * r1 + .10 * t.fbm(9, 3, 5), .2, .6); t.col *= (1 + .5 * r1 + .3 * r2)[:, None]
    return f


def brolly_panels(n):
    """Clear-ish PVC umbrella: bright cyan hem and ribs over a smoky sheet."""
    def f(t, a, b):
        x, z = t.Q[:, 0], t.Q[:, 2]; r = np.hypot(x, z); an = np.degrees(np.arctan2(z, x)); k = np.abs((an / (360 / n) + .5) % 1 - .5) * (360 / n) * np.pi / 180 * r; rib = 1 - ss(.35, .75, k); hem = ss(45.5, 46.2, r + .0 * an) * (1 - ss(49.5, 50.5, r) * 0)
        t.mix(hem * .95, col='#e8eef2', rough=.25); t.mix(rib * .9, col='#dfe6ea', rough=.3); t.h += rib * 1.2 + .8 * hem; t.h += 1.5 * t.fbm(5, 3, 2)
    return f


def buttons(at, r):
    """Deep-buttoned upholstery: dimples with folds between them."""
    def f(t, a, b):
        d = np.min([np.hypot(a - x, b - y) for x, y in at], 0); t.h -= 9 * np.exp(-(d / (r * .30)) ** 2); b_ = 1 - ss(.7, .95, d); t.mix(b_, col='#c99a45', metal=1.0, rough=.3); t.h += 2 * b_; t.occ *= 1 - .4 * np.exp(-(d / (r * .22)) ** 2)
    return f


def channels(p):
    """Vertical channel tufting round a shell (by angle, so it follows the curve)."""
    def f(t, a, b):
        x, z = t.Q[:, 0], t.Q[:, 2]; s = np.where(np.abs(t.N[:, 1]) < .75, np.where(np.abs(t.N[:, 0]) > np.abs(t.N[:, 2]), z, x), 0); k = np.abs((s / p) % 1 - .5) * 2; m = np.abs(t.N[:, 1]) < .75
        t.h += np.where(m, 11 * np.sqrt(np.clip(1 - k ** 2, 0, 1)), 0); t.occ *= np.where(m, 1 - .5 * ss(.8, 1, k), 1); t.col *= np.where(m, 1.1 - .45 * ss(.7, 1, k), 1)[:, None]
    return f


def ui_screen():
    return lettering.drawn('ui_screen', _ui_screen)


def _ui_screen():
    """Something for a security desk to look at: floor plan, traffic, and a cat."""
    from PIL import Image, ImageDraw, ImageFont
    from armkit.paint import FONTS
    W, H = 640, 352; im = Image.new('RGBA', (W, H), (5, 16, 26, 255)); d = ImageDraw.Draw(im); c, c2, w, r = (60, 220, 255), (18, 74, 104), (222, 244, 255), (255, 70, 84)
    f = lambda n, s: ImageFont.truetype(FONTS[n], s); d.rectangle((0, 0, W, 34), fill=(12, 48, 70)); d.text((12, 5), 'FLOOR 40 // ALL CALM', font=f('anton', 20), fill=w); d.ellipse((606, 10, 620, 24), fill=r)
    for x in range(20, 390, 37):
        d.line((x, 50, x, 330), fill=c2)
    for y in range(50, 331, 35):
        d.line((20, y, 390, y), fill=c2)
    d.line([(38, 312), (38, 84), (190, 84), (190, 150), (300, 150), (300, 84), (372, 84), (372, 312), (38, 312)], fill=c, width=6); d.rectangle((90, 190, 170, 270), outline=c, width=5); d.rectangle((230, 200, 320, 250), outline=c, width=5)
    for x, y in ((120, 130), (270, 285), (340, 180)):
        d.rectangle((x - 9, y - 9, x + 9, y + 9), fill=r)
    d.rectangle((410, 50, 624, 180), fill=(8, 30, 44), outline=c2, width=3); hs = [30, 62, 44, 88, 70, 104, 52, 96, 40, 76]
    for i, h in enumerate(hs):
        d.rectangle((422 + i * 20, 172 - h, 435 + i * 20, 172), fill=c if h < 90 else (255, 180, 60))
    d.rectangle((410, 194, 624, 330), fill=(8, 30, 44), outline=c2, width=3); d.polygon([(470, 310), (470, 250), (482, 228), (496, 246), (522, 246), (536, 228), (548, 250), (548, 310)], fill=c); d.ellipse((486, 262, 498, 274), fill=(5, 16, 26)); d.ellipse((520, 262, 532, 274), fill=(5, 16, 26)); d.text((560, 296), 'CAM 9', font=f('narrow', 20), fill=w)
    return np.asarray(im, np.float32) / 255


def rock(rx, ry, rz, seed, mat, cuts, tag, smooth=28):
    """Convex broken lump: a sphere of random cutting planes, solved as a half-space intersection."""
    from scipy.spatial import HalfspaceIntersection, ConvexHull
    rs = np.random.RandomState(seed); k = np.arange(cuts) + .5; ph = np.arccos(1 - 2 * k / cuts); th = np.pi * (1 + 5 ** .5) * k; d = np.stack([np.cos(th) * np.sin(ph), np.cos(ph), np.sin(th) * np.sin(ph)], 1) + rs.normal(size=(cuts, 3)) * .34; d = np.concatenate([d, [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]]); d /= np.linalg.norm(d, axis=1, keepdims=True); o = np.concatenate([.78 + .20 * rs.rand(cuts), np.ones(6)])
    hs = HalfspaceIntersection(np.column_stack([d, -o]), np.zeros(3)); pts = np.unique(np.round(hs.intersections, 6), axis=0); hull = ConvexHull(pts); keep = hull.vertices; pts = pts[keep]; hull = ConvexHull(pts)
    groups = {}
    for s, e in zip(hull.simplices, hull.equations):
        groups.setdefault(tuple(np.round(e, 4)), []).append(s)
    F, U, V_ = [], [], pts * [rx, ry, rz]
    for e, ss_ in groups.items():
        ids = np.unique(np.concatenate(ss_)); p = V_[ids]; n = unit(np.array(e[:3]) / [rx, ry, rz]); c = p.mean(0); a = unit(p[0] - c); b_ = np.cross(n, a); an = np.arctan2((p - c) @ b_, (p - c) @ a); ids = ids[np.argsort(an)]; F.append(list(ids)); U.append(np.column_stack([(V_[ids] - c) @ a, (V_[ids] - c) @ b_]))
    p = Part(V_, F, U, list(range(len(F))), [mat] * len(F), smooth, tag); p.rec = dict(kind='hull', pts=V_.copy()); return p.fix()


def leaf_veins():
    def f(t, a, b):
        t.mix(1 - ss(.10, .28, np.abs(a) if False else t.edge * 0 + np.abs(((a * .8) % 1.6) - .8)), col='#7fae5c') if False else None
        t.col *= (1 + .25 * np.sin(b * 1.9 + 1.5 * t.fbm(20, 3, 1)))[:, None]; t.rough[:] = .42
    return f


def kintsugi():
    """Glaze with gold-mended cracks: somebody already threw a body through this one."""
    def f(t, a, b):
        c1, c2, _ = t.cells((9, 7, 9), 5); w = c2 - c1; m = 1 - ss(.018, .034, w); t.mix(m, col='#d9a441', metal=1.0, rough=.28); t.h += .8 * m; c = t.fbm(120, 3, 6, mode=1, gain=.5); t.col *= (1 - .10 * ss(.8, .95, c))[:, None]
    return f


def cryo_window(y0, y1):
    """Blue plasma behind frosted glass, brightest low down, with rime creeping in from both ends."""
    def f(t, a, b):
        k = (a > y0) & (a < y1) & (t.emis > .01); s = t.fbm((16, 7, 16), 4, 1); g = np.clip((a - y0) / (y1 - y0), 0, 1); fr = ss(.16, 0, g + .08 * s) + ss(.84, 1, g + .08 * s); e = np.clip(.36 + .42 * s + .16 * (1 - g), .08, .8) * (1 - .8 * np.clip(fr, 0, 1)); c = lin('#0f5cff') + (lin('#6fd0ff') - lin('#0f5cff')) * np.clip(.35 + .9 * s, 0, 1)[:, None]
        t.col[:] = np.where(k[:, None], c + (.75 - c) * np.clip(fr, 0, 1)[:, None], t.col); t.emis[:] = np.where(k, e, t.emis)
        rime = ss(.15, .6, t.fbm(30, 5, 3) + .5 * ss(16, 6, np.minimum(np.abs(a - y0), np.abs(a - y1)))) * ~k * (t.metal < .5); t.mix(rime * .55, col='#eef6ff', rough=.8); t.h += .6 * rime
    return f


def fan_guard(x, y, r):
    def f(t, a, b):
        d = np.hypot(a - x, b - y); an = np.degrees(np.arctan2(b - y, a - x)); bl = ss(.35, .55, np.abs(((an + d * 2.2) / 72) % 1 - .5) * 2); k = d < r - .4; t.mix(k * bl * .8, col='#565c66', rough=.5); t.h += k * bl * 6; ring = np.abs((d / 2.1) % 1 - .5) * 2.1; w = 1 - ss(.16, .36, ring); t.mix(k * w, col='#c3c7cc', metal=.9, rough=.35); t.h += k * w * 8
    return f


def rust_run(y0, y1):
    """Rust tears below every seam."""
    def f(t, a, b):
        s = t.fbm((55, 3.5, 55), 4, 9); m = ss(.18, .5, s + .22 * t.fbm(9, 3, 4)) * ss(y1 + 6, y1 - 20, b) * .55; t.mix(m, col='#6b3c1e', rough=.8)
    return f


def drum_holes(a0, a1, b0, b1):
    """Punched air holes glowing with what is inside, scorched and rusted around."""
    def f(t, a, b):
        d = np.full(len(a), 99., np.float32); rr = 28.0
        for (y, off) in ((a0 + 4, 0), (a1 - 1, 12), (b0 + 4, 5), (b1 - 1, 19)):
            k = ((b - off + 180) % 24) - 12; d = np.minimum(d, np.hypot(a - y, np.radians(k) * rr))
        h = edge_aa(d - 1.9, t.w); sc = np.exp(-np.maximum(d - 1.9, 0) / 2.6); t.col *= (1 - .75 * sc)[:, None]; t.mix(h, col='#ff7a1f', rough=.5, metal=0.0); t.emis = np.maximum(t.emis, h * (.55 + .4 * t.fbm(12, 2, 2))); t.h -= 5 * h
        top = ss(62, 88, a + 8 * t.fbm(9, 4, 3)); t.col *= (1 - .7 * top)[:, None]
    return f


def flood_lamp(x, y):
    def f(t, a, b):
        g = np.minimum(np.abs((a - x) % 5.8 - 2.9), np.abs((b - y) % 5.2 - 2.6)); bar = 1 - ss(.16, .34, g); r = np.hypot((a - x) / 11, (b - y) / 7.6); t.emis *= (1 - .85 * bar) * (.45 + .55 * ss(1.2, .1, r)); t.mix(bar, col='#3a3d44')
    return f


def corrugate(y0, y1, n, d):
    def f(t, a, b):
        k = np.cos(np.radians(b) * n); m = ss(y0, y0 + 3, a) * ss(y1, y1 - 3, a); t.h += m * d * k * .5; t.occ *= 1 - .3 * m * ss(0, -1, k); t.col *= (1 + .10 * m * k)[:, None]
    return f


def _im(w, h, bg):
    from PIL import Image, ImageDraw
    im = Image.new('RGBA', (w, h), bg); return im, ImageDraw.Draw(im)


def _ft(n, s):
    from PIL import ImageFont
    from armkit.paint import FONTS
    return ImageFont.truetype(FONTS[n], s)


def vend_window():
    return lettering.drawn('vend_window', _vend_window)


def _vend_window():
    """Five shelves of lit bottles and cans, price tickets, one gap where somebody got lucky."""
    W, H = 570, 1080; im, d = _im(W, H, (112, 142, 176, 255)); rs = np.random.RandomState(8); cols = [(240, 40, 120), (30, 190, 240), (250, 190, 30), (60, 200, 110), (150, 80, 240), (240, 90, 40), (245, 245, 250)]
    for r in range(5):
        y = 30 + r * 210; d.rectangle((0, y + 160, W, y + 178), fill=(52, 58, 72)); d.rectangle((0, y + 178, W, y + 186), fill=(230, 246, 255)); d.rectangle((0, y + 186, W, y + 204), fill=(150, 184, 216))
        for c in range(7):
            x = 14 + c * 79; q = cols[(r * 3 + c // 2) % 7]; dk = tuple(int(v * .55) for v in q)
            if (r, c) == (2, 4):
                continue
            if r % 2 == 0:
                d.rounded_rectangle((x + 8, y + 42, x + 60, y + 160), 12, fill=q); d.rectangle((x + 24, y + 12, x + 44, y + 46), fill=q); d.rectangle((x + 21, y + 4, x + 47, y + 18), fill=(245, 245, 245)); d.rectangle((x + 8, y + 80, x + 60, y + 124), fill=(250, 250, 250)); d.ellipse((x + 22, y + 88, x + 46, y + 114), fill=dk); d.rectangle((x + 12, y + 48, x + 18, y + 156), fill=tuple(min(255, v + 90) for v in q))
            else:
                d.rounded_rectangle((x + 6, y + 58, x + 62, y + 160), 8, fill=q); d.rectangle((x + 10, y + 52, x + 58, y + 62), fill=(210, 214, 220)); d.polygon([(x + 34, y + 76), (x + 54, y + 108), (x + 34, y + 140), (x + 14, y + 108)], fill=(250, 250, 250)); d.rectangle((x + 10, y + 64, x + 16, y + 156), fill=tuple(min(255, v + 90) for v in q))
            d.rectangle((x + 16, y + 163, x + 52, y + 176), fill=(255, 240, 120))
    return np.asarray(im, np.float32) / 255


def vend_header():
    return lettering.drawn('vend_header', _vend_header)


def _vend_header():
    im, d = _im(800, 224, (170, 14, 92, 255)); d.polygon([(0, 224), (260, 0), (420, 0), (160, 224)], fill=(206, 30, 120)); d.text((40, 4), 'GLUG', font=_ft('anton', 150), fill=(255, 255, 255)); d.text((420, 34), 'DRINKS', font=_ft('anton', 66), fill=(255, 240, 120)); d.text((420, 116), 'OF SOME KIND', font=_ft('anton', 58), fill=(255, 255, 255)); return np.asarray(im, np.float32) / 255


def vend_panel():
    return lettering.drawn('vend_panel', _vend_panel)


def _vend_panel():
    im, d = _im(156, 580, (16, 18, 24, 255)); d.rectangle((14, 16, 142, 96), fill=(10, 60, 70)); d.text((22, 26), '1.80', font=_ft('mono', 44), fill=(120, 255, 240))
    for r in range(4):
        for c in range(3):
            d.rounded_rectangle((16 + c * 44, 120 + r * 46, 50 + c * 44, 156 + r * 46), 6, fill=(70, 78, 92)); d.text((25 + c * 44, 122 + r * 46), '123456789*0#'[r * 3 + c], font=_ft('narrow', 28), fill=(235, 240, 245))
    d.rectangle((40, 330, 116, 346), fill=(0, 0, 0)); d.rectangle((36, 324, 120, 352), outline=(120, 255, 140), width=4); d.rounded_rectangle((26, 380, 130, 470), 12, fill=(40, 46, 58)); d.text((44, 396), 'TAP', font=_ft('anton', 42), fill=(43, 240, 255)); d.rectangle((60, 510, 96, 560), fill=(4, 4, 6)); return np.asarray(im, np.float32) / 255
