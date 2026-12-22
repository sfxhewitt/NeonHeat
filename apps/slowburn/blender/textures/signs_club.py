"""The Choir Loft and the wireless: gold, magenta, and things that move to the music."""
from signlib import *  # noqa: F401,F403
from signreg import piece
from signs_row import frame, mic
import math

import numpy as np

import texlib as T

DARK = "#0b0512"


def dotted(img, cell, ss, gap=0.62):
    """Break a picture into the round diodes of a video wall."""
    h, w = img.shape[:2]
    c = cell * ss
    small = cv2.resize(img[..., :3], (max(1, int(round(w / c))), max(1, int(round(h / c)))), interpolation=cv2.INTER_AREA)
    big = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.hypot((xx / w * small.shape[1]) % 1 - 0.5, (yy / h * small.shape[0]) % 1 - 0.5)
    k = T.smooth(gap * 0.72, gap * 0.5, d)
    out = img.copy()
    out[..., :3] = big * (0.10 + 0.90 * k[..., None])
    return out


def crest(c, x, y, r, gold, mag, dark, text=True):
    """The Velvet Choir: five organ pipes standing in a crescent moon, inside a ring that never stops singing."""
    c.push(x, y, 0, r)
    c.circ(0, 0, 0.985).fill(dark)
    c.circ(0, 0, 0.95).stroke(gold, 0.045)
    c.circ(0, 0, 0.70).stroke(gold, 0.018)
    for i in range(48):
        a = 2 * math.pi * i / 48
        if not text or abs(math.sin(a)) < 0.25:
            c.path(f"M {0.75 * math.cos(a)} {0.75 * math.sin(a)} L {0.88 * math.cos(a)} {0.88 * math.sin(a)}").stroke(gold, 0.018)
    if text:
        c.on_circle("VELVET CHOIR", 0, 0, 0.755, 0.185, "gotisch9", gold, -90, 0.05)
        c.on_circle("EVERY NIGHT IS SUNDAY", 0, 0, 0.865, 0.105, "barlow9", gold, 90, 0.07, inside=True)
    c.c.save()
    c.circ(0, 0, 0.655).clip()
    c.circ(0, 0, 0.655).fill(mag)
    for i in range(24):
        a = 2 * math.pi * i / 24
        c.poly([(0, 0.05), (0.9 * math.cos(a), 0.05 + 0.9 * math.sin(a)), (0.9 * math.cos(a + 0.13), 0.05 + 0.9 * math.sin(a + 0.13))]).fill(lerp(mag, dark, 0.35))
    c.c.restore()
    # pipes: flat-topped, footed, the tallest in the middle
    for i, h in enumerate((0.26, 0.40, 0.56, 0.74, 0.56, 0.40, 0.26)):
        px, base = (i - 3) * 0.132, 0.24
        hw = 0.049
        c.poly([(px - hw, base - h), (px + hw, base - h), (px + hw, base - 0.10), (px + 0.014, base + 0.02), (px - 0.014, base + 0.02), (px - hw, base - 0.10)]).fill(gold)
        c.rect(px - hw - 0.008, base - h - 0.012, 2 * hw + 0.016, 0.030).fill(gold)
        c.poly([(px - hw * 0.62, base - 0.125), (px + hw * 0.62, base - 0.125), (px, base - 0.215)]).fill(dark)
        c.rect(px - hw, base - 0.118, 2 * hw, 0.014).fill(dark)
    c.path("M -0.60 -0.20 C -0.62 0.30 -0.28 0.60 0 0.60 C 0.28 0.60 0.62 0.30 0.60 -0.20 C 0.50 0.16 0.26 0.31 0 0.31 C -0.26 0.31 -0.50 0.16 -0.60 -0.20 Z").fill(gold)
    for i in range(5):
        c.circ((i - 2) * 0.15, 0.455 - abs(i - 2) * 0.030, 0.028).fill(dark)
    c.pop()


@piece("crest_choir", "sign", 288, 288, 1.4, alpha=True)
def crest_choir(w, h):
    c = C(w, h)
    crest(c, 144, 144, 142, "#ffcb66", "#e0189f", "#14051c")
    img = c.arr()
    H, W = img.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sheen = 1 + 0.13 * np.cos((xx * 0.8 + yy) / W * 9.0) + 0.05 * noise(501, H, W, 1.4, 3, 200)
    lum = to_grey(img)
    img[..., :3] = np.clip(img[..., :3] * np.where(lum > 0.55, sheen, 1.0)[..., None], 0, 1)
    img[..., :3] = img[..., :3] * img[..., 3:4] + np.array(rgb("#0b0512"), np.float32) * (1 - img[..., 3:4])
    return img


@piece("sign_choir", "sign", 512, 128, 2.6)
def sign_choir(w, h):
    c = C(w, h, "#120418")
    c.src(c.rad(w / 2, h / 2, 10, 290, (0, "#48104f"), (1, "#0d0312"))).c.paint()
    c.rrect(17, 17, w - 34, h - 34, 7).stroke("#ffc861", 1.6)
    img = neon(w, h, lambda k: k.glyphs("The Choir Loft", w / 2, 88, 80, "gotisch9", "c", 0.012).stroke("#fff", 1.9), MAG, 2.6, glow=0.95, bg=c.arr(), reach=7, hot=0.6)
    d = C(w, h)
    d.text("The Choir Loft", w / 2, 88, 80, "gotisch9", "#ff9fe6", "c", 0.012, a=0.38)
    img = add_light(img, d.arr())
    b = C(w, h)
    pts = [(8 + i * (w - 16) / 32, y) for i in range(33) for y in (8, h - 8)] + [(x, 8 + i * (h - 16) / 7) for i in range(1, 7) for x in (8, w - 8)]
    for i, (x, y) in enumerate(pts):
        dead = i in (13, 40)
        b.circ(x, y, 4.0).fill("#ffcf70" if not dead else "#3a2a20")
        b.circ(x, y, 2.0).fill("#fff6dc" if not dead else "#4a3a2c")
    bulbs = b.arr()
    g = np.concatenate([np.ones_like(bulbs[..., :3]) * np.array(rgb("#ffb040"), np.float32), np.clip(blur(bulbs[..., 3], 4 * SS) * 0.8, 0, 1)[..., None]], -1).astype(np.float32)
    return over(add_light(img, g), bulbs)


@piece("sign_bar", "sign", 320, 112, 1.6)
def sign_bar(w, h):
    c = C(w, h, "#0d0610")
    c.rrect(4, 4, w - 8, h - 8, 8).stroke("#33203c", 1.6)
    img = neon(w, h, lambda k: [k.glyphs("Confessions", 150, 64, 60, "dafoe", "c").fill("#fff")], "#ffb23e", 3.0, glow=0.85, bg=c.arr(), reach=7, hot=0.6)
    img = add_light(img, neon(w, h, lambda k: [k.path("M 262 26 L 306 26 L 284 52 L 284 80 M 270 80 L 298 80 M 268 33 L 300 33").stroke("#fff", 2.6), k.circ(300, 20, 5).stroke("#fff", 2.2)], MAG, 2.6, glow=0.8, reach=6))
    d = C(w, h)
    d.text("COCKTAILS. ABSOLUTION EXTRA.", 150, 96, 13.2, "barlow6", "#e8c9f2", "c", track=0.09)
    return over(img, d.arr())


@piece("sign_gallery", "sign", 256, 96, 1.2)
def sign_gallery(w, h):
    g = "#ffd27a"
    c = C(w, h, "#16061c")
    frame(c, w, h, 5, g, 1.6, 8, True)
    c.fit("THE GALLERY", 24, 21, w - 48, "limelight", g, h=28)
    c.rect(24, 58, w - 48, 1.2).fill(g)
    c.text("BY INVITATION. YOU'D KNOW.", w / 2, 77, 14, "barlow6", "#ffeccb", "c", track=0.07)
    return lightbox(c.arr(), 521, tubes=1, dirt=0.05, flies=0, edge=0.3)


@piece("sign_cloaks", "sign", 176, 104, 0.8)
def sign_cloaks(w, h):
    g = "#ffd27a"
    c = C(w, h, "#16061c")
    frame(c, w, h, 4, g, 1.5, 7, True)
    c.path("M 40 38 C 40 30 50 30 50 37 C 50 42 44 42 44 48 L 16 64 L 72 64 L 44 48").stroke(g, 3.4)
    c.text("COATS,", 82, 38, 18, "limelight", g)
    c.text("HATS &", 82, 57, 18, "limelight", g)
    c.fit("WEAPONS", 82, 63, 78, "limelight", g, h=12.5)
    c.text("TICKETS ONLY", 44, 84, 9.4, "barlow6", "#ffeccb", "c", track=0.05)
    return c.arr()


@piece("sign_loos", "sign", 144, 88, 0.6)
def sign_loos(w, h):
    g = "#ffd27a"
    c = C(w, h, "#16061c")
    frame(c, w, h, 4, g, 1.4, 6, True)
    for x, kind in ((30, 0), (54, 1)):
        c.circ(x, 24, 6.4).fill(g)
        if kind:
            c.poly([(x, 32), (x + 11, 60), (x - 11, 60)]).fill(g)
        else:
            c.rrect(x - 8, 33, 16, 27, 4).fill(g)
        c.rect(x - 6, 60, 4.4, 14).fill(g), c.rect(x + 1.6, 60, 4.4, 14).fill(g)
    c.fit("LOOS", 74, 30, 56, "limelight", g, h=17)
    c.fit("ALL SOULS", 75, 56, 54, "barlow6", "#ffeccb")
    return c.arr()


@piece("menu_cocktails", "sign", 168, 256, 0.62)
def menu_cocktails(w, h):
    g, p = "#ffd27a", "#ffeccb"
    c = C(w, h, "#17051f")
    frame(c, w, h, 5, g, 1.5, 9, True)
    crest(c, w / 2, 33, 23, g, "#e0189f", "#17051f", False)
    c.text("Tonight's Sins", w / 2, 80, 25, "gotisch", g, "c")
    y = 102
    for a, b, s in (("MOTHER SUPERIOR", "18", "gin, violets, judgement"), ("LAST RITES", "16", "smoke, lime, a small flag"), ("THE LOW NOTE", "14", "served in a boot"), ("HOLY WATER", "9", "water"), ("SAME AGAIN", "?", "we remember. do you?")):
        c.text(a, 15, y, 14.2, "barlow", p, track=0.03)
        c.text(b, w - 15, y, 15, "barlow9", MAG, "r")
        c.text(s, 15, y + 11.5, 10.4, "plex", "#c9a6cf")
        y += 28.6
    c.text("NO TABS. NO EXCEPTIONS. NO, LISTEN.", w / 2, 246, 8.6, "barlow6", g, "c", track=0.03)
    return c.arr()


# ------------------------------------------------------------------ pictures for screens (drawn at 2x)
def grid(w, h, k=2):
    yy, xx = np.mgrid[0:h * k, 0:w * k].astype(np.float32) / k
    return xx, yy


def glow_line(d, w):
    return np.exp(-(d / w) ** 2) + 0.30 * np.exp(-np.abs(d) / (w * 4))


def compose(parts, shape):
    out = np.zeros((*shape, 3), np.float32)
    for m, c in parts:
        out = 1 - (1 - out) * (1 - np.clip(m, 0, 1)[..., None] * np.array(rgb(c), np.float32))
    return out


def half(rgb_):
    q = cv2.resize(T.lin(rgb_), (rgb_.shape[1] // 2, rgb_.shape[0] // 2), interpolation=cv2.INTER_AREA)
    q = T.srgb(q).clip(0, 1)
    return np.concatenate([q, np.ones((*q.shape[:2], 1), np.float32)], -1).astype(np.float32)


@piece("screen_stage", "screen", 1024, 256, 9.0)
def screen_stage(w, h):
    """The moon opens its mouth and the pipes answer. Symmetrical, so it can be cut down the middle."""
    xx, yy = grid(w, h)
    cx, cy = w / 2, h * 0.52
    dx, dy = xx - cx, yy - cy
    r, th = np.hypot(dx, dy), np.arctan2(dy, dx)
    far = np.clip(np.abs(dx) / (w / 2), 0, 1)
    rings = np.zeros_like(r)
    for i in range(15):
        R = 122 + i * i * 1.65 + i * 14
        wob = 3.5 * np.sin(th * 10 + i * 1.3) * (i % 3 == 0) * np.exp(-((np.abs(th) % np.pi) - np.pi / 2) ** 2 * 2)
        rings = np.maximum(rings, glow_line(r - R - wob, 1.1 + 0.10 * i) * (1.0 - 0.045 * i))
    rays = (0.5 + 0.5 * np.cos(th * 44)) ** 6 * T.smooth(112, 150, r) * np.exp(-r / 330)
    disc = T.smooth(103, 101, r)
    sea = np.full_like(r, 0.96)
    for ox, oy, rr in ((-72, 8, 13), (-62, 44, 8), (70, 30, 16), (52, 68, 7), (76, -22, 7), (-34, 80, 6), (-84, -24, 6), (20, -86, 9), (-22, -84, 5)):
        sea = sea - 0.22 * T.smooth(rr, rr - 1.5, np.hypot(dx - ox, dy - oy)) + 0.12 * glow_line(np.hypot(dx - ox - 1, dy - oy - 1) - rr, 0.9)
    mouth = np.hypot(dx / 0.92, (dy - 6) * 0.98)
    lips = T.smooth(56, 53, mouth) * T.smooth(33, 36, mouth)
    inside = T.smooth(34, 32, mouth)
    mr = np.zeros_like(r)
    for q in (27, 20, 13, 6):
        mr = np.maximum(mr, glow_line(mouth - q, 1.4))
    eyes = np.zeros_like(r)
    for s in (-1, 1):
        ex, ey = dx - s * 45, dy + 60
        eyes = np.maximum(eyes, np.exp(-((ey - 11 * (1 - (ex / 21) ** 2)) / 3.0) ** 2) * (np.abs(ex) < 21))
        for q in (-14, -5, 5, 14):
            u = ex - q * 1.0
            lash = np.exp(-((u - (ey - 11 * (1 - (q / 21) ** 2)) * q * 0.035) / 1.4) ** 2) * ((ey > 11 * (1 - (q / 21) ** 2)) & (ey < 11 * (1 - (q / 21) ** 2) + 9))
            eyes = np.maximum(eyes, lash)
    # organ pipes, tall at the wings
    pipes, mouths, edgeL = np.zeros_like(r), np.zeros_like(r), np.zeros_like(r)
    n, pw = 15, 19.0
    for s in (-1, 1):
        for i in range(n):
            px = s * (212 + i * 20.6)
            t = i / (n - 1)
            top = h * (0.86 - 0.80 * (0.5 - 0.5 * math.cos(math.pi * (0.12 + 0.88 * t)))) + (7 if i % 2 else 0)
            q = np.abs(dx - px) - pw / 2
            inp = T.smooth(0.7, -0.7, q) * T.smooth(top - 0.7, top + 0.7, yy)
            pipes = np.maximum(pipes, inp * (0.28 + 0.72 * np.clip(1 - np.abs(dx - px + 3.5) / 7, 0, 1) ** 2) * (0.35 + 0.65 * (yy - top) / h))
            edgeL = np.maximum(edgeL, glow_line(yy - top, 1.3) * (np.abs(dx - px) < pw / 2 - 1))
            my = min(h - 26, top + 46)
            tri = (np.abs(dx - px) < (yy - my) * 0.42) & (yy > my) & (yy < my + 15)
            mouths = np.maximum(mouths, tri.astype(np.float32))
    back = pipes > 0
    rings = rings * (1 - 0.88 * back)
    haze = np.exp(-r / 210)
    img = compose([(0.30 * haze, "#7a1fd0"), (0.55 * rays * (1 - back), "#b31cff"), (rings * T.smooth(0.0, 0.5, far), "#6a4bff"), (rings * T.smooth(0.75, 0.15, far), "#ff2bd6"),
                   (np.sqrt(pipes) * 0.95, "#c42bff"), (edgeL, "#ffd27a"), (mouths, "#ff6ae6")], r.shape)
    moon = np.array(rgb("#ffe6b0"), np.float32) * (sea * (1.0 - 0.25 * T.smooth(-60, 100, dy * 0.4 + dx)))[..., None]
    img = img * (1 - disc[..., None]) + moon * disc[..., None]
    ink_ = disc[..., None]
    img = img * (1 - np.clip(lips, 0, 1)[..., None]) + lips[..., None] * np.array(rgb("#ff1f8f"), np.float32)
    img = img * (1 - inside[..., None]) + inside[..., None] * (np.array(rgb("#16021f"), np.float32) + np.clip(mr, 0, 1)[..., None] * np.array(rgb("#ff2bd6"), np.float32))
    img = img * (1 - np.clip(eyes, 0, 1)[..., None] * ink_) + np.clip(eyes, 0, 1)[..., None] * ink_ * np.array(rgb("#5a0b3e"), np.float32)
    rim = glow_line(r - 103, 1.6)
    img = 1 - (1 - img) * (1 - rim[..., None] * np.array(rgb("#fff1d6"), np.float32))
    return half(np.clip(img, 0, 1))


@piece("screen_pulse", "screen", 256, 256, 2.0)
def screen_pulse(w, h):
    """A well of rings, each broken in a different place."""
    xx, yy = grid(w, h)
    dx, dy = xx - w / 2, yy - h / 2
    r, th = np.hypot(dx, dy), np.arctan2(dy, dx)
    g = np.random.default_rng(541)
    out = np.zeros((*r.shape, 3), np.float32)
    cols = ["#ff2bd6", "#7a3bff", "#ffc861", "#ff2bd6", "#2bf0ff", "#b31cff"]
    for i in range(12):
        t = i / 11
        R = 9 + 118 * t ** 1.35
        wd = 1.6 + 6.0 * t
        seg = g.integers(1, 5)
        ph = g.uniform(0, 2 * math.pi)
        gap = 0.5 + 0.5 * np.cos(seg * (th - ph))
        m = T.smooth(wd, wd - 1.2, np.abs(r - R)) * T.smooth(0.10, 0.20, gap) + 0.22 * np.exp(-np.abs(r - R) / (wd * 2))
        out = 1 - (1 - out) * (1 - np.clip(m, 0, 1)[..., None] * np.array(rgb(cols[i % 6]), np.float32) * (0.45 + 0.55 * t))
    core = np.exp(-(r / 10) ** 2)
    out = 1 - (1 - out) * (1 - core[..., None])
    return half(out)


@piece("screen_lips", "screen", 320, 176, 2.4)
def screen_lips(w, h):
    """LED wall: a mouth, mid-note."""
    k = 2
    c = C(w, h, "#07020c", k)
    c.src(c.rad(160, 88, 10, 190, (0, "#5b0a63"), (1, "#07020c"))).c.paint()
    c.path("M 40 88 C 74 50 112 20 138 22 C 150 23 155 30 160 32 C 165 30 170 23 182 22 C 208 20 246 50 280 88 C 252 134 206 160 160 160 C 114 160 68 134 40 88 Z").fill("#ff1f8f")
    c.path("M 62 88 C 94 66 120 58 160 60 C 200 58 226 66 258 88 C 232 116 200 128 160 128 C 120 128 88 116 62 88 Z").fill("#12021a")
    c.c.save()
    c.path("M 62 88 C 94 66 120 58 160 60 C 200 58 226 66 258 88 C 232 116 200 128 160 128 C 120 128 88 116 62 88 Z").clip()
    c.path("M 70 60 L 250 60 L 238 80 C 210 74 190 73 160 73 C 130 73 110 74 82 80 Z").fill("#fff6fb")
    c.ell(160, 128, 52, 20).fill("#c4135f")
    c.c.restore()
    c.path("M 92 60 C 112 44 128 36 140 36 M 116 144 C 140 152 180 152 208 142").stroke("#ff9fd0", 7)
    c.push(258, 136, -52, 1.15)
    c.circ(0, 0, 17).fill("#ffc861")
    c.path("M -13 14 L -7 78 L 7 78 L 13 14 Z").fill("#8a5cff")
    c.pop()
    img = dotted(c.arr(), 3.2, k, 0.86)
    return np.concatenate([half(img[..., :3])[..., :3], np.ones((h, w, 1), np.float32)], -1)


# ------------------------------------------------------------------ the wireless, from the world of NEON HEAT
@piece("ad_softrain", "sign", 384, 160, 2.0)
def ad_softrain(w, h):
    a, k = "#c8ff2b", "#131a05"
    c = C(w, h, a)
    g = np.random.default_rng(551)
    for i in range(70):
        x, y, L = g.uniform(-10, w + 20), g.uniform(-20, h), g.uniform(10, 34)
        c.path(f"M {x} {y} l {-L * 0.28} {L}").stroke("#93c40f", 2.0)
    c.push(66, 84)
    c.path("M -50 6 C -50 -34 -26 -54 0 -54 C 26 -54 50 -34 50 6 C 42 -4 32 -4 25 6 C 18 -4 7 -4 0 6 C -7 -4 -18 -4 -25 6 C -32 -4 -42 -4 -50 6 Z").fill(k)
    c.path("M 0 -60 L 0 44 C 0 58 18 58 18 44").stroke(k, 5)
    for i, hh in enumerate((8, 16, 26, 16, 8)):
        c.path(f"M {-24 + i * 12} {-24 - hh / 2} L {-24 + i * 12} {-24 + hh / 2}").stroke(a, 4)
    c.pop()
    c.fit("SOFT RAIN", 132, 24, 238, "unbounded", k, h=36)
    c.fit("FM", 132, 68, 54, "unbounded", k, h=24)
    c.fit("92.4", 196, 68, 174, "unbounded", k, h=48)
    c.rect(132, 98, 54, 18).fill(k)
    c.text("ON AIR", 159, 111.5, 12, "barlow9", a, "c", track=0.05)
    c.text("IT'S RAINING ANYWAY. MIGHT AS WELL HAVE A TUNE.", 132, 141, 13.6, "barlow", k, track=0.0)
    return lightbox(c.arr(), 552, tubes=2)


@piece("ad_nightdrive", "sign", 384, 160, 2.0)
def ad_nightdrive(w, h):
    """A driving mirror with somebody still in it."""
    c = C(w, h, "#150433")
    c.src(c.lin(0, 0, w, 0, (0, "#2a0a63"), (1, "#0a021c"))).c.paint()
    mx, my = 292, 66
    c.path(f"M {mx} -6 L {mx} 24").stroke("#4a3a78", 9, cap="butt")
    body = f"M {mx - 78} {my - 30} C {mx - 60} {my - 42} {mx + 60} {my - 42} {mx + 78} {my - 30} C {mx + 88} {my - 14} {mx + 86} {my + 20} {mx + 74} {my + 32} C {mx + 50} {my + 40} {mx - 50} {my + 40} {mx - 74} {my + 32} C {mx - 86} {my + 20} {mx - 88} {my - 14} {mx - 78} {my - 30} Z"
    c.path(body).fill("#0a0518", keep=True).stroke("#8a5cff", 3)
    c.c.save()
    c.path(body)
    c.clip()
    c.rect(mx - 90, my + 6, 180, 40).fill("#1d0c44")
    c.poly([(mx - 6, my + 6), (mx + 6, my + 6), (mx + 96, my + 44), (mx - 96, my + 44)]).fill("#2b1263")
    for t in (0.05, 0.3, 0.75):
        c.rect(mx - 1 - 3 * t, my + 9 + 30 * t, 2 + 6 * t, 4 + 9 * t).fill("#ffd23f")
    c.c.restore()
    img = c.arr()
    lights = C(w, h)
    for s_ in (-1, 1):
        lights.circ(mx + s_ * 17, my + 4, 7.5).fill("#ffffff")
    m = lights.arr()[..., 3]
    g = 0.9 * blur(m, 5 * SS) * 2.2 + 0.8 * blur(m, 14 * SS) * 5.0
    flare = np.repeat(blur(m, 1.2 * SS).max(0)[None], m.shape[0], 0) * 0
    img = add_light(img, np.concatenate([np.ones((*m.shape, 3), np.float32) * np.array(rgb("#ff7ae4"), np.float32), np.clip(g + flare, 0, 1)[..., None]], -1).astype(np.float32))
    img = over(img, lights.arr())
    d = C(w, h)
    d.fit("NIGHT", 16, 20, 178, "monoton", "#ffffff", h=37)
    d.fit("DRIVE", 16, 64, 178, "monoton", "#ffb7f0", h=37)
    d.rect(0, 114, w, 46).fill("#ff2bd6")
    d.fit("88.1", 16, 122, 82, "chakra", "#150433", h=29)
    d.fit("STILL BEHIND YOU. STAY TUNED.", 114, 128, 254, "barlow9", "#150433", h=16)
    return lightbox(over(img, d.arr()), 556, tubes=2)
