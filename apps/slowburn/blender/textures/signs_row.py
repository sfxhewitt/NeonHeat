"""Lantern Row: shop signs, menus, lanterns, wayfinding. All names, marks and jokes are our own."""
from signlib import *  # noqa: F401,F403
from signreg import piece
import math

import numpy as np

import texlib as T


# ------------------------------------------------------------------ little pictures
def bowl(c, x, y, k, col, noodle, steam=None):
    """A bowl of noodles with chopsticks, about 60 units wide at k = 1, standing on (x, y)."""
    c.push(x, y, 0, k)
    if steam:
        for i, dx in enumerate((-12, 0, 12)):
            c.path(f"M {dx} -44 c -7 -6 7 -11 0 -18 c -6 -6 5 -9 1 -14").stroke(steam, 3.0)
    c.path("M 4 -36 L 40 -60 M -4 -35 L 34 -66").stroke(col, 3.0)
    for i in range(5):
        a = -22 + i * 11
        c.path(f"M {a - 5} -30 c 0 -9 10 -9 10 0").stroke(noodle, 2.6)
    c.path("M -30 -29 L 30 -29 C 29 -12 20 -4 13 -3 L 13 0 L -13 0 L -13 -3 C -20 -4 -29 -12 -30 -29 Z").fill(col)
    c.pop()


def arrow(c, x, y, L, w, col, rot=0, head=2.6):
    c.push(x, y, rot)
    h = w * head
    c.poly([(0, -w / 2), (L - h * 0.8, -w / 2), (L - h * 0.8, -h / 2), (L, 0), (L - h * 0.8, h / 2), (L - h * 0.8, w / 2), (0, w / 2)]).fill(col)
    c.pop()


def frame(c, w, h, m, col, lw, r=6, notch=False):
    if notch:
        n = r
        c.poly([(m + n, m), (w - m - n, m), (w - m - n, m + n), (w - m, m + n), (w - m, h - m - n), (w - m - n, h - m - n), (w - m - n, h - m), (m + n, h - m), (m + n, h - m - n), (m, h - m - n), (m, m + n), (m + n, m + n)]).stroke(col, lw, join="miter")
    else:
        c.rrect(m, m, w - 2 * m, h - 2 * m, r).stroke(col, lw)


# ------------------------------------------------------------------ shops
@piece("sign_noodle", "sign", 448, 160, 2.45)
def sign_noodle(w, h):
    red, cream = "#e8401c", "#fff0d2"
    c = C(w, h, red)
    c.src(c.lin(0, 0, 0, h, (0, "#f0521f"), (0.55, "#e63c1a"), (1, "#c42c14"))).c.paint()
    frame(c, w, h, 7, cream, 2.4, 9)
    c.circ(78, 80, 57).fill(cream)
    c.circ(78, 80, 51).stroke("#c42c14", 1.8)
    c.text("麺", 78, 109, 80, "jp", "#c42c14", "c")
    c.fit("SLOW", 151, 23, 176, "dela", "#7d1408", h=39)
    c.fit("SLOW", 148, 20, 176, "dela", cream, h=39)
    c.fit("BOIL", 211, 69, 219, "dela", "#7d1408", h=39)
    c.fit("BOIL", 208, 66, 219, "dela", cream, h=39)
    c.rect(148, 116, 282, 2).fill(cream)
    c.text("NOODLES", 148, 138, 20, "barlow9", cream, track=0.10)
    c.text("BROTH SINCE TUESDAY", 430, 137, 15, "barlow", "#ffd9a0", "r", track=0.09)
    bowl(c, 384, 60, 0.70, cream, "#ffb45a", "#ffb45a")
    c.path("M 150 76 h 42 m -42 12 h 42 m -42 12 h 42").stroke("#ffb45a", 5, cap="butt")
    return lightbox(c.arr(), 101, tubes=2)


@piece("sign_noodle_v", "sign", 104, 352, 0.5)
def sign_noodle_v(w, h):
    red, cream = "#d83417", "#ffeccb"
    c = C(w, h, cream)
    c.rect(0, 0, w, 100).fill(red)
    c.rect(0, h - 58, w, 58).fill(red)
    c.text("麺", w / 2, 84, 86, "jp", cream, "c")
    c.upright("NOODLES", w / 2, 110, 35, "bungee", red, lead=0.755)
    arrow(c, w / 2, h - 50, 28, 9, cream, 90, 2.9)
    c.text("DOWN HERE", w / 2, h - 7, 12.5, "barlow9", cream, "c", track=0.08)
    frame(c, w, h, 3.5, "#8f1c0b", 2.0, 5)
    return lightbox(c.arr(), 102, tubes=2, vertical=True, flies=3)


@piece("menu_noodle", "sign", 256, 240, 0.9)
def menu_noodle(w, h):
    c = C(w, h, "#1c0f0a")
    cream, amb, red = "#ffeccb", "#ffae4d", "#ff5a34"
    c.rect(0, 0, w, 40).fill("#d83417")
    c.fit("WHAT THERE IS", 14, 12, 192, "dela", cream, h=17)
    c.text("麺", w - 12, 31, 26, "jp", cream, "r")
    rows = [("THE USUAL", "9"), ("THE UNUSUAL", "11"), ("BROTH, NO QUESTIONS", "6"), ("DUMPLINGS (6)", "5"), ("DUMPLINGS (5)", "6"), ("EGG", "ASK"), ("EXTRA CHILLI", "+1"), ("TOO MUCH CHILLI", "+2")]
    y = 62
    for i, (a, b) in enumerate(rows):
        hot = i >= 6
        c.text(a, 16, y, 19, "barlow", red if hot else cream, track=0.02)
        x0, x1 = 20 + text_width(a, 19, "barlow", 0.02), w - 50
        c.path(f"M {x0} {y - 4} L {x1} {y - 4}").stroke(amb, 1.4, 0.55, dash=[0.01, 5.2])
        c.text(b, w - 16, y, 20, "barlow9", amb, "r")
        y += 20.4
    c.rect(14, 214, w - 28, 1.6).fill(amb, 0.8)
    c.text("CREDITS, CHIT OR A GOOD STORY", w / 2, 231, 12.5, "barlow6", amb, "c", track=0.10)
    return lightbox(c.arr(), 103, tubes=3, dirt=0.5, depth=0.10, flies=2)


@piece("sign_tea", "sign", 320, 176, 1.6)
def sign_tea(w, h):
    gold, mint = "#ffd98a", "#c9ffe2"
    c = C(w, h, "#0c6b4e")
    c.src(c.rad(w * 0.5, h * 0.4, 10, 210, (0, "#12906a"), (1, "#0a5a42"))).c.paint()
    frame(c, w, h, 7, gold, 1.8, 9, True)
    frame(c, w, h, 12, gold, 0.9, 7, True)
    # one leaf, very patient
    c.push(52, 92, -28)
    c.path("M 0 46 C -34 22 -30 -22 0 -52 C 30 -22 34 22 0 46 Z").fill(gold)
    c.path("M 0 60 L 0 -40 M 0 26 L -15 8 M 0 26 L 15 8 M 0 4 L -15 -14 M 0 4 L 15 -14 M 0 -18 L -9 -30 M 0 -18 L 9 -30").stroke("#0c6b4e", 2.2)
    c.pop()
    c.text("The Patient", 98, 66, 37, "bodoni", "#fff6df", sx=0.94)
    c.text("Leaf", 97, 121, 60, "bodoni", "#fff6df", sx=0.96)
    c.text("茶", 299, 125, 58, "jpserif", gold, "r")
    c.rect(98, 133, 200, 1.4).fill(gold)
    c.text("TEA HOUSE · IT IS READY WHEN IT IS READY", 98, 149, 10.6, "barlow6", mint, track=0.055)
    return lightbox(c.arr(), 104, tubes=2, edge=0.3)


def cross(c, x, y, r):
    q = r / 3
    return c.poly([(x + a, y + b) for a, b in ((-q, -r), (q, -r), (q, -q), (r, -q), (r, q), (q, q), (q, r), (-q, r), (-q, q), (-r, q), (-r, -q), (-q, -q))])


@piece("sign_pharmacy", "sign", 320, 144, 1.6)
def sign_pharmacy(w, h):
    c = C(w, h, "#f2fff6")
    g = "#06a552"
    c.rect(0, 0, 132, h).fill("#05200f")
    cross(c, 66, 72, 15).fill("#7dffb0")
    c.fit("NIGHT", 146, 22, 118, "unbounded", g, h=33)
    c.fit("CHEMIST", 146, 64, 160, "unbounded", g, h=34)
    c.rect(146, 108, 160, 2).fill(g)
    c.text("PILLS · PLASTERS · ONE QUESTION", 146, 126, 12.2, "barlow", "#0b5f35", track=0.035)
    c.text("薬", 307, 55, 37, "jp", "#0b7a40", "r")
    img = lightbox(c.arr(), 105, tubes=2, depth=0.12)
    return add_light(img, neon(w, h, lambda k: [cross(k, 66, 72, r).stroke("#fff", 3.2, join="miter") for r in (54, 41, 28)], "#1dff7a", 3.2, glow=0.55, reach=5))


@piece("sign_repair", "sign", 384, 128, 1.92)
def sign_repair(w, h):
    y, k = "#ffd21c", "#14120c"
    c = C(w, h, y)
    c.rect(0, 0, 98, h).fill(k)
    # a hand with a screw where the ring finger was
    c.push(49, 70, 0, 1.0)
    for i, (dx, L, on) in enumerate(((-25, 34, 1), (-9, 45, 1), (7, 47, 0), (23, 36, 1))):
        if on:
            c.rrect(dx - 6, -14 - L, 12, L + 10, 6).fill(y)
            c.rect(dx - 6, -14 - L * 0.45, 12, 2.2).fill(k)
    c.path("M 2 -12 L 12 -12 L 12 -50 L 2 -50 Z").fill("#f5f5f0")
    for i in range(6):
        c.path(f"M 1 {-16 - i * 6} L 13 {-20 - i * 6}").stroke(k, 1.8)
    c.rrect(-4, -58, 22, 9, 3).fill("#f5f5f0")
    c.rect(5.6, -58, 2.8, 5).fill(k)
    c.rrect(-31, -10, 60, 48, 11).fill(y)
    c.push(-31, 12, -38)
    c.rrect(-28, -7, 30, 14, 7).fill(y)
    c.pop()
    for q in (0, 1, 2):
        c.circ(-16 + q * 15, 28, 2.6).fill(k)
    c.pop()
    c.fit("MEND", 112, 11, 104, "anton", k, h=50)
    c.fit("OR", 224, 11, 22, "anton", k, h=22), c.rect(224, 38, 22, 23).fill(k), c.poly([(229, 43), (241, 49.5), (229, 56)]).fill(y)
    c.fit("SPARE", 254, 11, 116, "anton", k, h=50)
    c.rect(98, 72, w - 98, 56).fill(k)
    c.text("HANDS", 114, 105, 25, "barlow9", y, track=0.05)
    c.text("EYES", 200, 105, 25, "barlow9", y, track=0.05)
    c.text("KETTLES", 268, 105, 25, "barlow9", y, track=0.05)
    c.text("WHILE YOU WAIT, AND YOU WILL WAIT", 114, 121, 10.4, "barlow6", "#c9a51a", track=0.085)
    return lightbox(c.arr(), 106, tubes=2, dirt=0.8, edge=0.3)


@piece("sign_pawn", "sign", 304, 160, 1.5)
def sign_pawn(w, h):
    gold, wine = "#ffcf6b", "#6d0f22"
    c = C(w, h, wine)
    c.src(c.rad(w / 2, h / 2, 20, 200, (0, "#9b1830"), (1, "#5a0a1b"))).c.paint()
    frame(c, w, h, 6, gold, 2.2, 14)
    c.circ(52, 46, 17).fill(gold), c.circ(34, 78, 17).fill(gold), c.circ(70, 78, 17).fill(gold)
    for x, y in ((52, 46), (34, 78), (70, 78)):
        c.circ(x - 5, y - 6, 4.4).fill("#fff3cf")
    c.text("質", 52, 137, 42, "jp", gold, "c")
    c.fit("SECOND", 102, 24, 184, "limelight", gold, h=42)
    c.fit("THOUGHTS", 102, 73, 184, "limelight", gold, h=36)
    c.rect(102, 118, 184, 1.6).fill(gold)
    c.text("PAWN · LOAN · NO SUDDEN REGRETS", 194, 138, 12.6, "barlow6", "#ffe5ac", "c", track=0.075)
    return lightbox(c.arr(), 107, tubes=2, edge=0.35, dirt=0.5)


def mic(c, x, y, k, rot, col, w):
    c.push(x, y, rot, k)
    c.circ(0, 0, 15).stroke(col, w)
    c.path("M -14 -5 L 14 -5 M -14 5 L 14 5 M -5 -14 L -5 14 M 5 -14 L 5 14").stroke(col, w * 0.55)
    c.path("M -11 13 L -6 52 L 6 52 L 11 13").stroke(col, w)
    c.pop()


@piece("sign_karaoke", "sign", 384, 192, 1.92)
def sign_karaoke(w, h):
    c = C(w, h, "#0d0816")
    c.src(c.rad(w * 0.42, h * 0.42, 10, 260, (0, "#2a0f38"), (1, "#0a0612"))).c.paint()
    frame(c, w, h, 5, "#3a2148", 2, 10)
    for i in range(0, w, 16):
        c.path(f"M {i} 0 L {i} {h}").stroke("#000000", 0.8, 0.25)
    bg = c.arr()
    img = neon(w, h, lambda k: [k.glyphs("Loud", 26, 78, 86, "dafoe").fill("#fff"), k.glyphs("& Wrong", 92, 124, 68, "dafoe").fill("#fff")], MAG, 3.4, glow=0.8, bg=bg, reach=8, hot=0.62)
    img = add_light(img, neon(w, h, lambda k: k.glyphs("KARAOKE", 26, 166, 34, "tilt", track=0.10).stroke("#fff", 1.3), CYA, 2.4, glow=0.7, reach=6, hot=0.55))
    img = add_light(img, neon(w, h, lambda k: mic(k, 326, 52, 1.0, 32, "#fff", 3.2), "#ffd23f", 3.0, glow=0.7, reach=7))
    img = add_light(img, neon(w, h, lambda k: k.glyphs("歌", 364, 174, 54, "jpb", "r").stroke("#fff", 1.6), "#ff5a34", 2.0, glow=0.55, reach=5, hot=0.4))
    d = C(w, h)
    d.text("SIX FLOORS.", 298, 153, 12, "barlow", "#e3bdf2", "r", track=0.08)
    d.text("NO REFUNDS.", 298, 167, 12, "barlow", "#e3bdf2", "r", track=0.08)
    return over(img, d.arr())


@piece("sign_capsule", "sign", 160, 352, 0.8)
def sign_capsule(w, h):
    b, wht = "#1257d6", "#eef6ff"
    c = C(w, h, b)
    c.src(c.lin(0, 0, 0, h, (0, "#1a6cf0"), (1, "#0d47b8"))).c.paint()
    c.text("宿", w / 2, 84, 84, "jp", wht, "c")
    c.fit("LIE", 16, 98, w - 32, "unbounded", wht, h=38)
    c.fit("DOWN", 16, 142, w - 32, "unbounded", wht, h=30)
    # three berths: asleep, asleep, wide awake
    for i in range(3):
        y = 186 + i * 40
        c.rrect(16, y, w - 32, 34, 15).fill("#ffd98a" if i == 1 else "#8fc0ff")
        ink_ = "#0b2f7a"
        c.circ(38, y + 19, 7.5).fill(ink_)
        c.path(f"M 48 {y + 27} C 60 {y + 10} 104 {y + 12} 126 {y + 27} Z").fill(ink_)
        if i == 1:
            c.circ(35.5, y + 17.5, 2.0).fill("#ffffff"), c.circ(40.5, y + 17.5, 2.0).fill("#ffffff")
        else:
            c.text("z", 122 - i * 4, y + 14, 12, "unbounded", ink_), c.text("z", 131 - i * 4, y + 11, 8, "unbounded", ink_)
    c.text("CAPSULE HOTEL", w / 2, 322, 19.5, "barlow9", wht, "c", track=0.05)
    c.text("9 CR A NAP. SOCKS STAY ON.", w / 2, 339, 10.6, "barlow6", "#cfe2ff", "c", track=0.04)
    return lightbox(c.arr(), 109, tubes=2, vertical=True, flies=4)


@piece("sign_laundry", "sign", 224, 224, 1.05)
def sign_laundry(w, h):
    c = C(w, h, "#e9fbff")
    t, d = "#0089a8", "#053a4a"
    c.rrect(5, 5, w - 10, h - 10, 18).stroke(t, 3)
    c.circ(112, 104, 70).fill(t)
    c.circ(112, 104, 60).fill(d)
    c.c.save()
    c.circ(112, 104, 57).clip()
    for i, col in enumerate(("#2bf0ff", "#ff2bd6", "#e6ff2b", "#ffffff")):
        c.push(112, 104, i * 90 + 20)
        c.path("M 4 -6 C 26 -40 58 -26 60 8 C 44 -10 24 -10 4 -6 Z").fill(col)
        c.pop()
    for x, y, r in ((82, 130, 6), (140, 138, 8), (128, 62, 5), (90, 66, 3.4), (150, 112, 4), (104, 150, 4)):
        c.circ(x, y, r).fill("#ffffff", 0.9)
    c.c.restore()
    c.arc(112, 104, 50, 200, 245).stroke("#ffffff", 4, 0.55)
    c.on_circle("SPIN CYCLE", 112, 104, 78, 25, "dela", t, -90, 0.05)
    c.text("洗", 30, 208, 34, "jp", t, "c")
    c.text("OPEN 24 HOURS.", 54, 196, 17.5, "barlow9", d, track=0.03)
    c.text("SO ARE YOU, BY THE LOOK OF IT.", 54, 209, 10.2, "barlow6", d, track=0.02)
    return lightbox(c.arr(), 110, tubes=2, flies=4)


@piece("sign_open", "sign", 160, 88, 0.62)
def sign_open(w, h):
    c = C(w, h, "#0a0912")
    c.rrect(3, 3, w - 6, h - 6, 10).stroke("#2a2036", 1.6)
    img = neon(w, h, lambda k: k.glyphs("OPEN", w / 2, 50, 46, "tilt", "c", 0.06).stroke("#fff", 1.6), "#ff3b2e", 2.6, glow=0.8, bg=c.arr(), reach=6, hot=0.55)
    return add_light(img, neon(w, h, lambda k: k.glyphs("probably", w / 2, 75, 25, "dafoe", "c").fill("#fff"), "#38b6ff", 1.6, glow=0.6, reach=4, hot=0.4))


# ------------------------------------------------------------------ lanterns: the strip wraps right round
def lantern(seed, w, h, top, mid, draw):
    c = C(w, h, mid)
    c.src(c.lin(0, 0, 0, h, (0, top), (0.16, mid), (0.5, lerp(mid, "#ffffff", 0.22)), (0.84, mid), (1, top))).c.paint()
    for ox in (-w, 0, w):
        c.push(ox, 0)
        draw(c)
        c.pop()
    img = c.arr()
    H, W = img.shape[:2]
    yy = np.arange(H, dtype=np.float32) / H
    ribs = 15
    r = np.abs(((yy * ribs) % 1) - 0.5) * 2
    k = 1 - 0.34 * np.exp(-((1 - r) / 0.09) ** 2) + 0.05 * np.cos((r - 0.4) * 3)
    fib = T.spectral(seed, 1.3, 6, 400, 1.0, 0.5, 1024)[:H, :]
    fib = np.concatenate([fib] * (W // 1024 + 1), 1)[:, :W]
    # make the fibre wrap: cross-fade the seam
    q = 60
    t = np.linspace(0, 1, q)
    fib = fib.copy()
    fib[:, -q:] = fib[:, -q:] * (1 - t) + fib[:, :q][:, ::1] * 0 + np.roll(fib, q, 1)[:, :q] * t
    k = k[:, None] * (1 + 0.035 * fib)
    out = img.copy()
    out[..., :3] = T.srgb(T.lin(out[..., :3]) * k[..., None].clip(0, 1.2)).clip(0, 1)
    return out


@piece("lantern_lamp", "sign", 320, 128, 1.26, wrap=True)
def lantern_lamp(w, h):
    def d(c):
        for x in (80, 240):
            c.text("灯", x, 98, 86, "jpserif", "#5a0d08", "c")
        for x in (0, 160):
            c.circ(x, 64, 22).stroke("#7d1408", 3), c.circ(x, 64, 8).fill("#7d1408")
        c.rect(0, 0, w, 9).fill("#7d1408"), c.rect(0, h - 9, w, 9).fill("#7d1408")
    return lantern(121, w, h, "#e2541a", "#ff9a3d", d)


@piece("lantern_wave", "sign", 320, 128, 1.26, wrap=True)
def lantern_wave(w, h):
    def d(c):
        red = "#c4160f"
        for r in range(4):
            for i in range(-1, 10):
                x, y = i * 40 + (r % 2) * 20, 92 + r * 12
                for k in (20, 16.5, 12.5, 9, 5):
                    c.circ(x, y + 14, k).fill(red if k in (20, 12.5, 5) else "#ffdcae")
        c.circ(160, 46, 25).fill(red)
        c.path("M 40 38 l 14 -7 l 12 6 m 6 10 l 12 -6 l 11 6 M 250 30 l 13 -6 l 12 6").stroke(red, 3)
        c.rect(0, 0, w, 8).fill(red)
    return lantern(122, w, h, "#ffb068", "#ffdcae", d)


@piece("lantern_night", "sign", 320, 128, 1.26, wrap=True)
def lantern_night(w, h):
    def d(c):
        for x in (80, 240):
            c.circ(x, 64, 42).fill("#fff2df")
            c.text("夜", x, 90, 66, "jp", "#a80f3c", "c")
        for x in (0, 160):
            for i, y in enumerate((34, 64, 94)):
                c.ngon(x, y, 10, 4).fill("#fff2df")
        c.rect(0, 0, w, 7).fill("#fff2df", 0.8), c.rect(0, h - 7, w, 7).fill("#fff2df", 0.8)
    return lantern(123, w, h, "#b3123f", "#ff3d63", d)


# ------------------------------------------------------------------ wayfinding
@piece("way_row", "sign", 448, 88, 2.2)
def way_row(w, h):
    c = C(w, h, "#0f1220")
    wht, dim = "#f4f7ff", "#a9b2d6"
    c.rrect(3, 3, w - 6, h - 6, 7).stroke("#3a4160", 1.6)
    c.rect(0, 0, 8, h).fill(MAG)
    arrow(c, 50, 44, 28, 8, wht, 180, 2.8)
    c.text("SHRINE", 60, 45, 24, "chakra", wht, track=0.02)
    c.text("QUIETLY, PLEASE", 60, 63, 10.8, "chakra5", dim, track=0.05)
    c.rect(166, 18, 1.4, h - 36).fill("#3a4160")
    arrow(c, 188, 60, 30, 8, wht, -90, 2.8)
    c.fit("FOOTBRIDGE", 206, 30, 118, "chakra", wht, h=14.5)
    c.text("MIND THE THIRD STEP", 206, 63, 10.8, "chakra5", dim, track=0.02)
    c.rect(342, 18, 1.4, h - 36).fill("#3a4160")
    c.text("BAR", 354, 45, 24, "chakra", wht, track=0.02)
    c.text("ALWAYS", 354, 63, 10.8, "chakra5", dim, track=0.05)
    arrow(c, 408, 44, 28, 8, wht, 0, 2.8)
    return lightbox(c.arr(), 131, tubes=1, dirt=0.4, flies=3)


@piece("way_out", "sign", 208, 88, 0.95)
def way_out(w, h):
    g = "#0fae5c"
    c = C(w, h, g)
    c.rrect(4, 4, w - 8, h - 8, 6).stroke("#eafff3", 2)
    # somebody leaving briskly, drawn from sticks
    c.push(46, 48, 0, 0.92)
    c.circ(7, -29, 7.2).fill("#eafff3")
    c.path("M 2 -18 L -5 4 M -5 4 L 10 14 L 6 32 M -5 4 L -12 18 L -28 22 M 2 -16 L 17 -8 L 26 -16 M 2 -16 L -14 -12 L -20 1").stroke("#eafff3", 7.4)
    c.pop()
    c.text("WAY OUT", 84, 45, 30, "barlow9", "#ffffff", track=0.02)
    c.text("NO RUSH. SOME RUSH.", 85, 63, 12.2, "barlow6", "#d6ffe8", track=0.05)
    return lightbox(c.arr(), 132, tubes=1, dirt=0.2, flies=1)


@piece("arrow_neon", "arrow", 160, 104, 0.8)
def arrow_neon(w, h):
    img = neon(w, h, lambda k: [k.path("M 22 38 L 88 38 L 88 20 L 138 52 L 88 84 L 88 66 L 22 66 Z").stroke("#fff", 4.0), k.path("M 38 52 L 112 52").stroke("#fff", 3.0)], "#ffb02e", 4.0, glow=0.75, bg=solid(w, h, "#0a0810"), reach=7)
    return img


@piece("arrow_chevrons", "arrow", 256, 64, 1.6, wrap=True)
def arrow_chevrons(w, h):
    c = C(w, h, "#0b0d16")
    for i in range(-1, 5):
        x = i * 64 + 8
        c.poly([(x, 8), (x + 26, 8), (x + 50, 32), (x + 26, 56), (x, 56), (x + 24, 32)]).fill(CYA)
    return c.arr()


@piece("arrow_paint", "floor", 112, 224, 1.0, alpha=True)
def arrow_paint(w, h):
    m = layer(w, h, lambda c: [c.poly([(56, 10), (102, 82), (72, 82), (72, 214), (40, 214), (40, 82), (10, 82)]).fill("#fff")])
    img = paint(m, "#d9dcdf", 133)
    img = scuff(img, 134, 0.20, (3, 160), streak=2.5)
    return scuff(img, 135, 0.12, (2, 50))


@piece("icon_stairs", "sign", 88, 88, 0.36)
def icon_stairs(w, h):
    c = C(w, h, "#0f1220")
    c.rrect(3, 3, w - 6, h - 6, 8).stroke("#59628c", 1.6)
    c.path("M 16 70 L 30 70 L 30 58 L 44 58 L 44 46 L 58 46 L 58 34 L 73 34").stroke("#f4f7ff", 5.2, cap="butt", join="miter")
    c.circ(29, 26, 6).fill("#f4f7ff")
    c.path("M 30 35 L 34 46").stroke("#f4f7ff", 5)
    arrow(c, 46, 26, 22, 4.6, MAG, -28, 2.9)
    return c.arr()


@piece("icon_lift", "sign", 88, 88, 0.36)
def icon_lift(w, h):
    c = C(w, h, "#0f1220")
    c.rrect(3, 3, w - 6, h - 6, 8).stroke("#59628c", 1.6)
    c.rrect(16, 30, 56, 44, 3).stroke("#f4f7ff", 3.6)
    for i, x in enumerate((29, 44, 59)):
        c.circ(x, 43, 4.6).fill("#f4f7ff")
        c.rrect(x - 5, 50, 10, 21, 3.5).fill("#f4f7ff")
    c.poly([(34, 24), (42, 24), (38, 15)]).fill(MAG)
    c.poly([(46, 15), (54, 15), (50, 24)]).fill(MAG)
    return c.arr()
