"""What the rain, the years and the neighbours leave behind: drips, rust, stains, cracks, moss, scuffs, spray paint."""
from signlib import *  # noqa: F401,F403
from signreg import piece
from signs_paper import HOUND, HOUND_CUTS, mark_rust
import math

import numpy as np

import texlib as T


def fields(w, h, k=2):
    yy, xx = np.mgrid[0:h * k, 0:w * k].astype(np.float32) / k
    return xx, yy


def out(a, c, tone=None, w=None, h=None):
    """Colour and alpha at 2x -> a finished piece. tone: optional brightness field."""
    H, W = a.shape
    col = np.ones((H, W, 1), np.float32) * np.array(rgb(c), np.float32)
    if tone is not None:
        col = col * tone[..., None]
    img = np.concatenate([np.clip(col, 0, 1), np.clip(a, 0, 1)[..., None]], -1).astype(np.float32)
    return shrink(img, 2)


def fade(xx, yy, w, h, top=0, right=0, bottom=0, left=0):
    """Soft ends in atlas px, so no decal shows its frame."""
    k = np.ones_like(xx)
    for d, m in ((yy, top), (w - xx, right), (h - yy, bottom), (xx, left)):
        if m:
            k = k * T.smooth(0, m, d)
    return k


def streaks(seed, W, H, n, length, width, k=2):
    s = max(W, H)
    g = np.random.default_rng(seed)
    return T.drips(seed, n, s, length, width, top=[(x, 0.0) for x in g.random(max(4, n)) * W / s])[:H, :W]


@piece("grime_drips", "grime", 224, 224, 1.6, alpha=True)
def grime_drips(w, h):
    """Black water off a ledge."""
    xx, yy = fields(w, h)
    H, W = xx.shape
    a = 0.75 * streaks(701, W, H, 46, (0.25, 0.95), (3, 13)) + 0.65 * streaks(702, W, H, 90, (0.10, 0.5), (1.5, 6))
    z = noise(703, H, W, 1.6, 2, 200, 1.8, 0.25)
    a = np.maximum(a, 0.62 * T.smooth(26, 2, yy + 7 * z))
    a = a * (0.75 + 0.25 * T.norm01(noise(704, H, W, 1.0, 10, 400))) * fade(xx, yy, w, h, 0, 14, 20, 14)
    return out(np.clip(a * 1.25, 0, 0.94), "#0c0d0f", 1 + 0.2 * z)


@piece("grime_run", "grime", 104, 288, 0.55, alpha=True)
def grime_run(w, h):
    """One long leak, from an overflow pipe or a bad joint."""
    xx, yy = fields(w, h)
    H, W = xx.shape
    n1, n2 = noise(711, H, W, 2.4, 1.5, 40, 1.6, 0.3), noise(712, H, W, 1.3, 6, 300, 1.8, 0.2)
    t = yy / h
    wd = 8 + 26 * T.smooth(0.0, 0.5, t) * (1 - 0.35 * t)
    d = np.abs(xx - w / 2 - 5 * n1) / wd
    a = np.exp(-d ** 2 * 1.6) * (0.55 + 0.45 * T.smooth(-0.6, 1.0, n2)) * T.smooth(1.0, 0.35, t) * T.smooth(0, 0.02, t)
    core = np.exp(-(np.abs(xx - w / 2 - 6 * n1) / (3.5 + 5 * t)) ** 2) * T.smooth(1.0, 0.1, t)
    edge = np.exp(-((d - 1.05) / 0.10) ** 2) * 0.35 * T.smooth(0.95, 0.4, t) * T.smooth(0.04, 0.2, t)
    a = np.clip(0.55 * a + 0.55 * core + edge, 0, 0.92) * fade(xx, yy, w, h, 0, 8, 10, 8)
    return out(a, "#15130f", 1 + 0.5 * edge)


@piece("grime_rust", "grime", 160, 256, 0.9, alpha=True)
def grime_rust(w, h):
    """Four bolts and what they have been crying."""
    xx, yy = fields(w, h)
    H, W = xx.shape
    n1, n2 = noise(721, H, W, 1.9, 2, 200), noise(722, H, W, 1.2, 6, 300, 1.8, 0.25)
    a, dark = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    for x, y, L, s in ((34, 20, 190, 1.0), (72, 24, 130, 0.8), (106, 18, 215, 1.15), (134, 26, 96, 0.7)):
        r = np.hypot(xx - x, yy - y)
        a = np.maximum(a, T.smooth(13 * s, 4 * s, r + 2.6 * n1))
        dark = np.maximum(dark, T.smooth(5.5 * s, 3 * s, r + 0.8 * n1))
        t = (yy - y) / L
        wd = (4 + 9 * T.smooth(0, 0.4, t)) * s
        run = np.exp(-((xx - x - 2.2 * n1) / wd) ** 2) * T.smooth(1.0, 0.15, t) * (t > 0)
        a = np.maximum(a, run * (0.45 + 0.55 * T.smooth(-0.8, 0.9, n2)))
    tone = 0.86 + 0.16 * blur(n2, 1.2) + 0.10 * n1 - 0.50 * dark
    return out(np.clip(a * 0.90, 0, 0.93) * fade(xx, yy, w, h, 0, 6, 10, 6), "#5e2f18", np.clip(tone, 0.25, 1.4))


@piece("grime_seam", "grime", 256, 80, 1.8, alpha=True)
def grime_seam(w, h):
    """Rust creeping out of a seam."""
    xx, yy = fields(w, h)
    H, W = xx.shape
    n1, n2 = noise(731, H, W, 1.7, 2, 260), noise(732, H, W, 1.2, 8, 400)
    d = np.abs(yy - 22 - 1.6 * noise(733, H, W, 2.6, 1, 20)) 
    core = T.smooth(9, 2, d + 3.2 * n1)
    run = streaks(734, W, H, 60, (0.03, 0.19), (3, 9))
    run = np.roll(run, 44, 0) * (yy > 22)
    a = np.clip(core * 0.85 + run * 0.7 * (0.5 + 0.5 * T.norm01(n2)), 0, 0.92)
    return out(a * fade(xx, yy, w, h, 6, 26, 6, 26), "#5e2f18", np.clip(0.9 + 0.18 * blur(n2, 1.2) - 0.4 * T.smooth(4, 1, d), 0.3, 1.4))


@piece("grime_puddle", "floor", 224, 224, 1.8, alpha=True)
def grime_puddle(w, h):
    """The tide marks of a puddle that comes and goes."""
    xx, yy = fields(w, h)
    H, W = xx.shape
    n = noise(741, H, W, 2.8, 1.2, 40)
    r = np.hypot((xx - w / 2) / 1.0, (yy - h / 2) / 0.86) + 13 * n
    a = np.zeros_like(r)
    for R, wd, k in ((88, 1.6, 0.8), (80, 1.2, 0.45), (66, 1.4, 0.55), (47, 1.0, 0.35)):
        s = r - R
        a = np.maximum(a, k * np.where(s < 0, np.exp(s / (wd * 5)), np.exp(-(s / wd) ** 2)))
    film = 0.40 * T.smooth(90, 60, r)
    grit = T.smooth(0.9, 2.2, noise(742, H, W, 0.7, 40, 500)) * np.exp(-np.abs(r - 84) / 7)
    a = np.clip(np.maximum(a, film) + 0.55 * grit, 0, 0.9) * (0.8 + 0.2 * T.norm01(noise(743, H, W, 1.5, 4, 200)))
    return out(a * fade(xx, yy, w, h, 6, 6, 6, 6), "#14151a", 1 + 1.1 * T.smooth(0.35, 0.9, a) * T.norm01(n))


@piece("grime_stain", "grime", 224, 208, 1.6, alpha=True)
def grime_stain(w, h):
    """Damp coming through: brown rings on a wall or a ceiling."""
    xx, yy = fields(w, h)
    H, W = xx.shape
    n = noise(751, H, W, 2.7, 1.3, 60)
    r = np.minimum(np.hypot(xx - 88, (yy - 92)) + 12 * n, np.hypot(xx - 146, (yy - 122) * 1.1) + 14 * n + 14)
    a = 0.16 * T.smooth(76, 50, r)
    for R, k, q in ((74, 0.95, 5.0), (59, 0.62, 3.5), (45, 0.55, 3.0), (27, 0.40, 2.5)):
        s = r - R
        a = np.maximum(a, k * np.where(s < 0, 0.16 + 0.84 * np.exp(s / q), np.exp(-(s / 1.2) ** 2)) * T.smooth(R + 6, R - 2, r))
    a = a * (0.75 + 0.25 * T.norm01(noise(752, H, W, 1.2, 6, 300)))
    return out(np.clip(a, 0, 0.8) * fade(xx, yy, w, h, 5, 5, 5, 5), "#4a3a25", 1.05 - 0.35 * T.smooth(0.3, 0.8, a))


@piece("grime_scuffs", "grime", 256, 112, 1.6, alpha=True)
def grime_scuffs(w, h):
    """Boots, trolleys, somebody dragged."""
    c = C(w, h)
    g = np.random.default_rng(761)
    for i in range(46):
        x, y, L, a = g.uniform(14, w - 60), h * (1 - g.beta(1.2, 2.6)) * 0.92 + 4, g.uniform(10, 74), g.normal(0, 0.22)
        c.path(f"M {x} {y} q {L / 2} {g.normal(0, 7)} {L * math.cos(a)} {L * math.sin(a) * 0.6}").stroke("#ffffff", g.uniform(0.8, 5.5), g.uniform(0.3, 0.95), cap="butt")
    m = c.arr()[..., 3]
    H, W = m.shape
    z = noise(762, H, W, 0.9, 6, 500, 0.35, 1.6)
    a = m * T.smooth(-0.5, 1.0, z)
    xx, yy = np.meshgrid(np.arange(W) / SS, np.arange(H) / SS)
    img = np.concatenate([np.ones((H, W, 3), np.float32) * np.array(rgb("#0e0f12"), np.float32), (np.clip(a, 0, 0.85) * fade(xx, yy, w, h, 4, 10, 2, 10))[..., None]], -1).astype(np.float32)
    return img


@piece("grime_moss", "grime", 256, 88, 1.6, alpha=True)
def grime_moss(w, h):
    """Moss climbing out of a corner; its bottom edge sits on the floor line."""
    xx, yy = fields(w, h)
    H, W = xx.shape
    n1, n2, n3 = noise(771, H, W, 2.2, 2, 80), noise(772, H, W, 1.1, 10, 300), noise(773, H, W, 0.6, 60, 600)
    up = (h - yy) / h
    lim = 0.30 + 0.20 * n1 * 0.8 + 0.10 * n2
    a = T.smooth(0.04, -0.06, up - lim)
    crumbs = T.smooth(1.5, 2.3, n2 + 0.9 * n3) * T.smooth(0.55, 0.15, up - lim)
    a = np.maximum(a, crumbs * 0.9) * (0.82 + 0.18 * T.norm01(n3))
    tone = np.clip(0.95 + 0.34 * n2 + 0.28 * n3 - 0.6 * T.smooth(0.10, 0.0, up), 0.25, 2.0)
    return out(a * fade(xx, yy, w, h, 4, 34, 0, 34), "#3c5320", tone)
    return img


def crack_path(g, x, y, a, L, w, c, depth=0):
    """Concrete breaks in short straight runs that keep to one heading, and forks where it kinks."""
    n = max(3, int(L / 9))
    pts = [(x, y)]
    for i in range(n):
        b = a + g.normal(0, 0.36) + (g.choice([-1, 1]) * 0.7 if g.random() < 0.14 else 0)
        s = L / n * g.uniform(0.5, 1.6)
        x, y = x + math.cos(b) * s, y + math.sin(b) * s
        pts.append((x, y))
        if depth < 3 and g.random() < 0.24:
            crack_path(g, x, y, a + g.choice([-1, 1]) * g.uniform(0.45, 1.15), L * g.uniform(0.2, 0.5) * (1 - i / n * 0.6), w * 0.6, c, depth + 1)
    for i in range(len(pts) - 1):
        ww = w * (1 - i / len(pts)) ** 0.7 * g.uniform(0.5, 1.4) + 0.25
        c.path(f"M {pts[i][0]} {pts[i][1]} L {pts[i + 1][0]} {pts[i + 1][1]}").stroke("#ffffff", ww, join="miter")


def crack_img(w, h, starts, seed):
    c = C(w, h)
    g = np.random.default_rng(seed)
    for s in starts:
        crack_path(g, *s, c)
    m = c.arr()[..., 3]
    H, W = m.shape
    lip = np.clip(np.roll(m, (SS, SS), (0, 1)) - m, 0, 1) * 0.55 * T.smooth(-0.6, 0.8, noise(seed + 1, H, W, 1.2, 6, 300))
    dust = blur(m, 5 * SS) * 0.5
    a = np.clip(np.maximum(m * 0.96, np.maximum(lip, dust * 0.55)), 0, 1)
    col = np.where((m > 0.25)[..., None], np.array(rgb("#08080a"), np.float32), np.where((lip > dust * 0.55)[..., None], np.array(rgb("#9a9ca3"), np.float32), np.array(rgb("#15161a"), np.float32)))
    xx, yy = np.meshgrid(np.arange(W, dtype=np.float32) / SS, np.arange(H, dtype=np.float32) / SS)
    return np.concatenate([col.astype(np.float32), (a * fade(xx, yy, w, h, 3, 3, 3, 3))[..., None]], -1).astype(np.float32)


@piece("grime_crack", "grime", 256, 144, 1.6, alpha=True)
def grime_crack(w, h):
    return crack_img(w, h, [(8, 96, -0.25, 240, 2.6), (120, 60, 1.2, 80, 1.6)], 781)


@piece("grime_impact", "grime", 208, 208, 1.1, alpha=True)
def grime_impact(w, h):
    """Somebody has met this wall at speed."""
    c = C(w, h)
    g = np.random.default_rng(787)
    for i in range(13):
        a = 2 * math.pi * i / 13 + g.normal(0, 0.14)
        r0 = g.uniform(9, 16)
        crack_path(g, 104 + r0 * math.cos(a), 104 + r0 * math.sin(a), a, g.uniform(44, 92), 2.3, c, 1)
    for R in (18, 31, 47):
        p = [(104 + (R + g.normal(0, 3)) * math.cos(2 * math.pi * i / 17), 104 + (R + g.normal(0, 3)) * math.sin(2 * math.pi * i / 17)) for i in range(17)]
        for i in range(17):
            if g.random() < 0.74 - R * 0.006:
                c.path(f"M {p[i][0]} {p[i][1]} L {p[(i + 1) % 17][0]} {p[(i + 1) % 17][1]}").stroke("#ffffff", g.uniform(0.6, 1.7))
    m = c.arr()[..., 3]
    H, W = m.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32) / SS
    r = np.hypot(xx - 104, yy - 104)
    z = noise(788, H, W, 1.8, 3, 200)
    bowl_ = T.smooth(19, 10, r + 3.5 * z)
    lip = np.clip(np.roll(m, (SS, SS), (0, 1)) - m, 0, 1) * 0.6
    dust = np.exp(-r / 34) * 0.62 * T.smooth(-1.2, 1.2, z)
    a = np.clip(np.maximum.reduce([m * 0.96, lip, dust, bowl_ * 0.92]), 0, 1)
    col = np.ones((H, W, 3), np.float32) * np.array(rgb("#a4a6ac"), np.float32)
    col = np.where((bowl_ > 0.4)[..., None], np.array(rgb("#55575e"), np.float32) * (1 + 0.35 * z[..., None] - 0.012 * (xx - yy)[..., None]), col)
    col = np.where((m > 0.25)[..., None], np.array(rgb("#0a0a0c"), np.float32), col)
    return np.concatenate([np.clip(col, 0, 1).astype(np.float32), (a * T.smooth(104, 92, r))[..., None]], -1).astype(np.float32)


@piece("grime_soot", "grime", 160, 176, 1.3, alpha=True)
def grime_soot(w, h):
    """Smoke above a vent."""
    xx, yy = fields(w, h)
    H, W = xx.shape
    n = noise(791, H, W, 2.6, 1.5, 60)
    t = 1 - yy / h
    d = np.abs(xx - w / 2 - 9 * n * t) / (22 + 54 * t)
    a = np.exp(-d ** 2 * 1.5) * T.smooth(1.0, 0.25, t) * T.smooth(0.0, 0.05, t) * (0.72 + 0.2 * n)
    return out(np.clip(a, 0, 0.85) * fade(xx, yy, w, h, 10, 10, 2, 10), "#08080a")


@piece("grime_foot", "grime", 256, 72, 2.4, alpha=True, wrap=True)
def grime_foot(w, h):
    """The dirty foot of a wall. Repeats sideways."""
    k = 2
    n1 = T.spectral(796, 1.9, 2, 120, 1, 1, 512)[:h * k, :]
    n2 = T.spectral(797, 1.0, 8, 250, 1.8, 0.4, 512)[:h * k, :]
    yy = np.mgrid[0:h * k, 0:w * k][0].astype(np.float32) / k
    up = (h - yy) / h
    a = T.smooth(0.95, 0.0, up + 0.13 * n1 + 0.07 * n2) ** 1.5 * (0.8 + 0.1 * n2)
    return out(np.clip(a, 0, 0.9), "#101113", 1 + 0.18 * n2)


@piece("grime_gum", "floor", 128, 128, 0.9, alpha=True)
def grime_gum(w, h):
    """Old chewing gum, flat and black, and one that is not old."""
    c = C(w, h)
    g = np.random.default_rng(799)
    for i in range(26):
        x, y, r = g.uniform(10, 118), g.uniform(10, 118), g.uniform(1.8, 5.2)
        c.ell(x, y, r * g.uniform(0.8, 1.25), r, g.uniform(0, 180)).fill("#0e0f13" if i != 7 else "#d98aa8", 0.85)
    return c.arr()


# ------------------------------------------------------------------ spray paint
@piece("graf_saints", "grime", 288, 288, 1.9, alpha=True)
def graf_saints(w, h):
    """The Null Saints sign their work. The nought has a halo. The halo has a drip."""
    base = layer(w, h, lambda c: [c.ngon(140, 126, 112, 6).fill("#fff")])
    img = paint(spray(base, 801, 3.2, 0.9, 0) * 0.62, "#07130c", 801)
    ring = layer(w, h, lambda c: [c.ngon(140, 126, 106, 6).stroke("#fff", 12)])
    img = over(img, paint(spray(ring, 802, 1.7, 0.8, 6), GREEN, 802))
    zero = layer(w, h, lambda c: [c.ell(140, 142, 36, 50).stroke("#fff", 17), c.path("M 172 98 L 108 186").stroke("#fff", 12), c.ell(141, 66, 38, 10, -5).stroke("#fff", 8)])
    img = over(img, paint(spray(zero, 803, 1.4, 0.8, 7), "#e8fff1", 803))
    tag = layer(w, h, lambda c: [c.push(142, 268, -4), c.glyphs("NULL SAINTS", 0, 0, 40, "sedgwick", "c", 0.02).fill("#fff", keep=True).stroke("#fff", 1.6), c.pop()])
    return over(img, paint(spray(tag, 804, 0.9, 0.7, 3), GREEN, 804))


@piece("graf_hounds", "grime", 320, 256, 2.1, alpha=True)
def graf_hounds(w, h):
    back = layer(w, h, lambda c: [c.poly([(160, 6), (300, 116), (160, 226), (20, 116)]).fill("#fff")])
    img = paint(spray(back, 811, 3.0, 0.8, 0) * 0.72, "#0a2f66", 811)
    lines = layer(w, h, lambda c: [c.poly([(160, 14), (290, 116), (160, 218), (30, 116)]).stroke("#fff", 9, join="miter")])
    img = over(img, paint(spray(lines, 812, 1.4, 0.8, 6), CYA, 812))
    at = [(160 + x * 122, 112 + y * 122) for x, y in HOUND]
    dog = layer(w, h, lambda c: [c.poly(at).fill("#fff")])
    img = over(img, paint(spray(dog, 813, 1.3, 0.7, 5), CYA, 813))
    cuts = layer(w, h, lambda c: [c.poly([(160 + x * 122, 112 + y * 122) for x, y in cut]).fill("#fff") for cut in HOUND_CUTS] + [c.path("M 160 179 L 160 188 M 133 84 L 146 112 M 187 84 L 174 112 M 128 124 L 142 158 M 192 124 L 178 158").stroke("#fff", 3.0)])
    img = over(img, paint(spray(cuts, 814, 0.8, 0.5, 0), "#061a33", 814))
    glint = layer(w, h, lambda c: [c.path("M 60 84 L 92 58 M 70 98 L 86 86 M 232 170 L 252 154").stroke("#fff", 5)])
    img = over(img, paint(spray(glint, 815, 0.9, 0.6, 0), "#ffffff", 815))
    tag = layer(w, h, lambda c: hand(c, "GLASSHOUNDS", 40, 250, 240, -3, 1.8))
    return over(img, paint(spray(tag, 816, 0.9, 0.7, 4), "#f2feff", 816))


def hand(c, s, x, y, w, rot, lw=1.6, size=40, font="sedgwick"):
    """A line of tag lettering squeezed to a width. The tag face draws an H that reads as an N, so we spray our own."""
    adv = [0.58 * size if ch == "H" else text_width(ch, size, font) for ch in s]
    k = w / sum(adv)
    c.push(x, y, rot, k)
    px = 0.0
    for ch, a in zip(s, adv):
        if ch == "H":
            q = size
            c.path(f"M {px + 0.13 * q} {-0.66 * q} L {px + 0.11 * q} 0 M {px + 0.45 * q} {-0.70 * q} L {px + 0.44 * q} {-0.02 * q} M {px + 0.06 * q} {-0.31 * q} L {px + 0.52 * q} {-0.38 * q}").stroke("#fff", 0.125 * q)
        elif ch != " ":
            c.glyphs(ch, px, 0, size, font).fill("#fff", keep=True).stroke("#fff", lw / k)
        px += a
    c.pop()


@piece("graf_slogan", "grime", 320, 136, 2.2, alpha=True)
def graf_slogan(w, h):
    img = paint(spray(layer(w, h, lambda c: hand(c, "WHO WATCHES US?", 12, 50, 292, -3)), 821, 0.9, 0.8, 5), "#ff3b4e", 821)
    white = layer(w, h, lambda c: [hand(c, "SOMEBODY ON", 18, 86, 176, -2, 1.4), hand(c, "NINE CREDITS AN HOUR", 40, 122, 264, -2, 1.4)])
    return over(img, paint(spray(white, 822, 0.8, 0.7, 5), "#f4f1ea", 822))


@piece("graf_vesper", "grime", 224, 96, 1.3, alpha=True)
def graf_vesper(w, h):
    m = layer(w, h, lambda c: [hand(c, "VESPER WAS HERE", 10, 46, 200, -4, 1.2), hand(c, "TWICE.", 112, 80, 76, -5, 1.2)])
    return paint(spray(m, 831, 0.75, 0.6, 5), CYA, 831)


@piece("graf_rust", "grime", 160, 144, 1.0, alpha=True)
def graf_rust(w, h):
    img = paint(spray(layer(w, h, lambda c: [mark_rust(c, 80, 70, 62, "#ffffff", "#ffffff")]), 841, 2.0, 0.8, 5), ACID, 841)
    teeth = layer(w, h, lambda c: [c.push(80, 70 + 62 * 0.14, 0, 62), c.poly([(-0.60, 0.24), (-0.40, -0.02), (-0.27, 0.16), (-0.13, -0.06), (0, 0.14), (0.13, -0.06), (0.27, 0.16), (0.40, -0.02), (0.60, 0.24), (0.42, 0.40), (0.30, 0.25), (0.15, 0.42), (0, 0.26), (-0.15, 0.42), (-0.30, 0.25), (-0.42, 0.40)]).fill("#fff"), c.pop()])
    return over(img, paint(spray(teeth, 842, 0.9, 0.5, 2), "#14150a", 842))
