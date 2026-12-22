"""Things made of paper, vinyl and spray paint: street posters, stickers, stencils, warning labels."""
from signlib import *  # noqa: F401,F403
from signreg import piece
import math

import numpy as np

import texlib as T

PW, PH = 224, 316  # a street poster: 0.6 x 0.85 m


# ------------------------------------------------------------------ faction marks, one drawing each, used everywhere
HOUND = [(-0.40, -0.60), (-0.27, -0.24), (0.27, -0.24), (0.40, -0.60), (0.43, -0.08), (0.27, 0.16), (0.17, 0.52), (0, 0.66), (-0.17, 0.52), (-0.27, 0.16), (-0.43, -0.08)]
HOUND_CUTS = ([(-0.33, -0.06), (-0.10, 0.04), (-0.13, 0.12), (-0.28, 0.05)], [(0.33, -0.06), (0.10, 0.04), (0.13, 0.12), (0.28, 0.05)], [(-0.105, 0.44), (0.105, 0.44), (0.05, 0.55), (-0.05, 0.55)])


def mark_hounds(c, x, y, r, col, lw=None, bg=None):
    """Glasshounds: a diamond cut like glass, and in it a hound seen head on: tall ears, long muzzle."""
    lw = lw or r * 0.10
    c.push(x, y, 0, r)
    c.poly([(0, -1), (1, 0), (0, 1), (-1, 0)])
    if bg:
        c.fill(bg, keep=True)
    c.stroke(col, lw / r, join="miter")
    c.poly(HOUND).fill(col)
    for cut in HOUND_CUTS:
        c.poly(cut).fill(bg or INK)
    c.pop()


def mark_saints(c, x, y, r, col, lw=None, bg=None):
    """Null Saints: a hexagon round a struck-out nought that wears a halo."""
    lw = lw or r * 0.10
    c.push(x, y, 0, r)
    c.ngon(0, 0, 1, 6)
    if bg:
        c.fill(bg, keep=True)
    c.stroke(col, lw / r, join="miter")
    c.ell(0, 0.13, 0.30, 0.42).stroke(col, 0.13)
    c.path("M 0.22 -0.12 L -0.22 0.38").stroke(col, 0.10)
    c.ell(0, -0.50, 0.34, 0.095).stroke(col, 0.075)
    c.pop()


def mark_rust(c, x, y, r, col, bg=INK):
    """Rustmouth: a triangle that is mostly teeth."""
    c.push(x, y + r * 0.14, 0, r)
    c.ngon(0, 0, 1.08, 3).fill(col)
    c.poly([(-0.60, 0.24), (-0.40, -0.02), (-0.27, 0.16), (-0.13, -0.06), (0, 0.14), (0.13, -0.06), (0.27, 0.16), (0.40, -0.02), (0.60, 0.24), (0.42, 0.40), (0.30, 0.25), (0.15, 0.42), (0, 0.26), (-0.15, 0.42), (-0.30, 0.25), (-0.42, 0.40)]).fill(bg)
    c.pop()


def mark_kuro(c, x, y, r, col, slit=INK, eye=None):
    """Kurogane: a solid square with one narrow, watchful slit."""
    c.rect(x - r, y - r, 2 * r, 2 * r).fill(col)
    c.rect(x - r * 0.72, y - r * 0.20, r * 1.44, r * 0.40).fill(slit)
    c.rect(x + r * 0.10, y - r * 0.20, r * 0.40, r * 0.40).fill(eye or col)


# ------------------------------------------------------------------ people and things
def seraphine(c, x, y, k, pal):
    """The singer as a saint: eyes shut, mouth round, half in the light and half in the neon."""
    pale, neon_, hair, lip, gold = pal
    c.push(x, y, 0, k)
    c.path("M -21 50 L -23 96 C -40 112 -96 112 -118 150 L -118 190 L 118 190 L 118 150 C 96 112 40 112 23 96 L 21 50 Z").fill(hair)
    c.path("M -19 46 L -20 92 L 0 108 L 20 92 L 19 46 Z").fill(lerp(pale, hair, 0.35))
    c.path("M 0 46 L 0 108 L 20 92 L 19 46 Z").fill(lerp(neon_, hair, 0.45))
    c.path("M 0 -112 C -70 -112 -88 -60 -84 -4 C -82 36 -86 58 -76 76 L -40 60 L 40 60 L 76 76 C 86 58 82 36 84 -4 C 88 -60 70 -112 0 -112 Z").fill(hair)
    head = "M -54 -44 C -58 6 -46 44 -18 70 C -8 79 8 79 18 70 C 46 44 58 6 54 -44 C 40 -84 -40 -84 -54 -44 Z"
    c.path(head).fill(pale)
    c.c.save()
    c.path(head).clip()
    c.path("M 2 -90 L 2 -10 L -8 22 L 3 27 L 3 90 L 70 90 L 70 -90 Z").fill(neon_)
    c.path("M 26 90 C 44 52 50 10 40 -40 L 80 -40 L 80 90 Z").fill(lerp(neon_, hair, 0.35))
    c.c.restore()
    c.path("M -58 -20 C -60 -70 -34 -92 0 -92 C 34 -92 60 -70 58 -20 C 40 -30 -40 -30 -58 -20 Z").fill(hair)
    for s in (-1, 1):
        c.push(s * 27, -3, 0, s, 1)
        c.path("M -17 -3 C -10 -15 10 -15 17 -4 C 9 4 -9 4 -17 -3 Z").fill(lerp(neon_, hair, 0.5) if s < 0 else lerp(neon_, "#ffffff", 0.55), 0.85)
        c.path("M -17 -3 C -9 6 9 6 17 -4").stroke(hair, 3.6)
        for q, (dx, dy, lx) in enumerate(((-9, 2.4, -2), (0, 3.6, 0), (9, 2.0, 3), (16, -3, 6))):
            c.path(f"M {dx} {dy} l {lx} 6.4").stroke(hair, 2.6)
        c.pop()
    c.ell(0, 50, 12.5, 13.5).fill(lip)
    c.ell(0, 51, 7.2, 8.6).fill(hair)
    c.path("M -5.5 45.6 h 11").stroke("#ffffff", 2.4, 0.9, cap="butt")
    c.push(-30, 18)
    c.ngon(0, 0, 5.2, 4).fill(gold)
    c.pop()
    for s in (-1, 1):
        c.circ(s * 64, 44, 8).fill(gold), c.circ(s * 64, 44, 3.4).fill(hair)
    for i in range(3):
        c.path(f"M {-24 - i * 5} {92 + i * 9} C -12 {104 + i * 9} 12 {104 + i * 9} {24 + i * 5} {92 + i * 9}").stroke(gold, 3)
    c.pop()


def halo(c, x, y, r, n, col, dot, spokes=True):
    c.circ(x, y, r).stroke(col, r * 0.035)
    c.circ(x, y, r * 0.86).stroke(col, r * 0.012)
    for i in range(n):
        a = 2 * math.pi * i / n
        px, py = x + r * 0.93 * math.cos(a), y + r * 0.93 * math.sin(a)
        c.circ(px, py, dot).fill(col)
        if spokes and i % 2 == 0:
            c.path(f"M {x + r * 1.06 * math.cos(a)} {y + r * 1.06 * math.sin(a)} L {x + r * 1.7 * math.cos(a)} {y + r * 1.7 * math.sin(a)}").stroke(col, r * 0.02)


def drone(c, x, y, k, col, eye, bg):
    c.push(x, y, 0, k)
    for s in (-1, 1):
        c.path(f"M {s * 20} -6 L {s * 62} -20 M {s * 22} 4 L {s * 78} 6").stroke(col, 5)
        c.rect(s * 62 - 3, -30, 6, 12).fill(col), c.rect(s * 78 - 3, -6, 6, 14).fill(col)
        c.ell(s * 62, -31, 26, 3.6, s * -4).fill(col), c.ell(s * 78, -7, 28, 4.0, s * 5).fill(col)
        c.path(f"M {s * 16} 16 L {s * 26} 34 L {s * 38} 34").stroke(col, 3.4)
    c.rrect(-28, -22, 56, 40, 15).fill(col)
    c.circ(0, 0, 14).fill(bg), c.circ(0, 0, 10).fill(col), c.circ(3.4, -3.4, 3.4).fill(eye)
    c.path("M -16 -22 L -20 -36").stroke(col, 2.6), c.circ(-20, -38, 3).fill(col)
    c.pop()


# ------------------------------------------------------------------ street posters
CACHE = {}


def finish_poster(c, seed, strips=0, holes=0.0, corners=0.0, edge=2.6, **k):
    """corners: chance that each corner has gone. The untorn print is kept for the layered walls."""
    img = runs(paper(c.arr(), seed, **k), seed + 3, 5)
    CACHE[seed] = img
    return tear(img, seed + 4, edge, strips, holes, corners)


def fresh(fn, w, h, seed):
    if seed not in CACHE:
        fn(w, h)
    return CACHE[seed]


@piece("poster_seraphine", "poster", PW, PH, 0.6, alpha=True)
def poster_seraphine(w, h):
    bg, gold = "#25083f", "#ffc861"
    c = C(w, h, bg)
    c.src(c.rad(112, 118, 10, 210, (0, "#5d1280"), (0.6, "#2d0a4c"), (1, "#160528"))).c.paint()
    halo(c, 112, 112, 92, 36, gold, 2.5)
    c.circ(112, 112, 77).fill("#ff2bd6")
    c.circ(112, 112, 66).fill("#c41499")
    c.c.save()
    c.rect(0, 0, w, 214).clip()
    seraphine(c, 112, 124, 0.78, ("#ffdcea", "#ff2bd6", "#120420", "#ff174d", gold))
    c.c.restore()
    c.rect(0, 212, w, h - 212).fill("#120420")
    c.fit("SERAPHINE", 12, 222, w - 24, "gotisch9", "#fff1d6", h=38)
    c.rect(12, 266, w - 24, 1.6).fill(gold)
    c.text("THE CHOIR LOFT", 12, 283, 17, "barlow9", MAG, track=0.03)
    c.text("FRIDAY", w - 12, 283, 17, "barlow9", gold, "r", track=0.03)
    c.text("DOORS TEN. SOULS OPTIONAL.", w / 2, 301, 12.4, "barlow6", "#e9c9ff", "c", track=0.10)
    return finish_poster(c, 201, fade=0.05, stain=0.35, yellow=0.02, corners=0.0)


@piece("poster_seraphine_2", "poster", PW, PH, 0.6, alpha=True)
def poster_seraphine_2(w, h):
    """Nothing but her name, sung louder and louder."""
    c = C(w, h, "#ff2bd6")
    ink_ = "#19031f"
    y, n = 14, 9
    for i in range(n):
        t = i / (n - 1)
        k = 0.5 - 0.5 * math.cos(2 * math.pi * (t * 0.92 + 0.04))
        ww = 58 + (w - 24 - 58) * k
        hh = 9 + 26 * k
        y += c.fit("SERAPHINE", (w - ww) / 2, y, ww, "syne", ink_ if i != 4 else "#fff1d6", h=hh) + 3.6
    c.rect(0, 258, w, h - 258).fill(ink_)
    c.fit("ONE NIGHT ONLY", 12, 268, w - 24, "anton", "#fff1d6", h=19)
    c.text("(AGAIN)", w - 12, 304, 13, "barlow9", MAG, "r", track=0.06)
    c.text("THE CHOIR LOFT, SATURDAY", 12, 304, 13, "barlow", "#ffb7f0", track=0.02)
    return finish_poster(c, 205, strips=1, fade=0.07, stain=0.35, yellow=0.03)


@piece("poster_rent", "poster", PW, PH, 0.6, alpha=True)
def poster_rent(w, h):
    cream, red, k = "#f2e6cd", "#d8231c", "#17120f"
    c = C(w, h, cream)
    for i in range(24):
        a0, a1 = math.radians(i * 15), math.radians(i * 15 + 7.5)
        c.poly([(112, 150), (112 + 320 * math.cos(a0), 150 + 320 * math.sin(a0)), (112 + 320 * math.cos(a1), 150 + 320 * math.sin(a1))]).fill(red)
    c.circ(112, 142, 74).fill(cream)
    # a fist, and the key in it
    c.push(112, 158, 0, 0.92)
    c.push(8, -40, 12)
    c.rect(-6, -66, 12, 70).fill(k)
    c.rect(4, -62, 17, 9).fill(k), c.rect(4, -46, 12, 9).fill(k)
    c.pop()
    c.path("M -36 40 L -40 130 L 40 130 L 36 40 Z").fill(k)
    c.rrect(-48, -26, 94, 74, 16).fill(k)
    for i in range(4):
        c.rrect(-50 + i * 24.4, -40, 22, 52, 10).fill(k)
        if i:
            c.path(f"M {-51.4 + i * 24.4} -30 L {-51.4 + i * 24.4} 8").stroke(cream, 3)
    c.path("M -48 12 C -30 6 -6 8 14 18 C 24 24 22 38 8 38 C -8 38 -24 36 -36 32").stroke(cream, 3.2)
    c.pop()
    c.rect(0, 206, w, h - 206).fill(k)
    c.fit("RENT", 12, 214, 88, "anton", cream, h=48)
    c.fit("STRIKE", 106, 214, 106, "anton", red, h=48)
    c.fit("STOP PAYING FOR THE LEAK", 12, 271, w - 24, "barlow9", cream)
    c.text("LANTERN SQUARE, THURSDAY. BRING A BUCKET.", w / 2, 303, 10.4, "barlow6", "#cbbda3", "c", track=0.035)
    return finish_poster(c, 211, strips=1, stain=0.6)


@piece("poster_drone", "poster", 200, 268, 0.42, alpha=True)
def poster_drone(w, h):
    k = "#15140f"
    c = C(w, h, "#f4f1e6")
    c.fit("MISSING", 12, 13, w - 24, "archivo", k, h=33)
    c.rect(12, 53, w - 24, 98).fill("#c9c6ba")
    c.src(c.lin(0, 53, 0, 151, (0, "#dedbd0"), (1, "#8f8c82")))
    c.rect(15, 56, w - 30, 92).c.fill()
    c.ell(100, 138, 46, 5).fill("#55534c", 0.6)
    drone(c, 100, 100, 0.84, "#1c1b18", "#ffffff", "#e9e6da")
    c.fit("DRONE. ANSWERS TO GARY.", 12, 157, w - 24, "archivo", k, h=11.5)
    for i, s in enumerate(("Does not answer to Kurogane.", "Last seen following a pigeon.", "Shy. Do not make eye contact.")):
        c.text(s, 100, 184 + i * 12.6, 12.2, "mono6", k, "c", sx=0.88)
    c.text("REWARD: NOODLES", 100, 224, 13, "archivo", k, "c", sx=0.9)
    # tear-off tabs, some taken
    gone = (2, 3, 6)
    for i in range(9):
        x = 6 + i * (w - 12) / 9
        c.path(f"M {x} 231 L {x} {h}").stroke(k, 0.9, dash=[2, 2])
        if i not in gone:
            c.text("555 GARY", x + 13.6, 262, 7.6, "mono6", k, rot=-90)
    img = paper(photocopy(c.arr(), 221, 1.35), 222, stain=0.7, yellow=0.14, fade=0.06)
    CACHE[221] = img.copy()
    for i in gone:
        x0, x1 = int((6 + i * (w - 12) / 9) * SS), int((6 + (i + 1) * (w - 12) / 9) * SS)
        y0 = int((232 + (i % 2) * 5) * SS)
        img[y0:, x0:x1, 3] = 0
    return tear(runs(img, 224, 3), 225, 2.0, 0, 0, corners=0.0, sides=(1, 1, 0.15, 1))


@piece("poster_kurogane", "poster", PW, PH, 0.6, alpha=True)
def poster_kurogane(w, h):
    red, k, wht = "#e3172c", "#0d0d10", "#f6f4f2"
    c = C(w, h, wht)
    c.rect(0, 0, w, 200).fill(red)
    # the helmet: squares all the way down
    c.path("M 34 200 L 34 176 L 62 156 L 162 156 L 190 176 L 190 200 Z").fill(k)
    c.rrect(66, 40, 92, 122, 10).fill(k)
    c.rect(58, 84, 108, 30).fill(k)
    c.rect(66, 89, 92, 20).fill(wht)
    c.rect(116, 89, 20, 20).fill(red)
    c.rect(82, 132, 60, 5).fill("#3a3a42"), c.rect(82, 142, 60, 5).fill("#3a3a42")
    c.rect(66, 58, 92, 3).fill("#3a3a42")
    mark_kuro(c, 24, 24, 11, wht, red)
    c.fit("YOUR SAFETY.", 13, 211, w - 26, "barlow9", k, h=32)
    c.fit("OUR PROPERTY.", 13, 249, w - 26, "barlow9", red, h=32)
    c.text("KUROGANE SECURITY IS HIRING.", 13, 296, 12.2, "plex7", k, track=0.0)
    c.text("DENTAL INCLUDED. THEIRS, MOSTLY.", 13, 308, 10.2, "plex6", "#55555c", track=0.01)
    return finish_poster(c, 231, stain=0.3, yellow=0.03, fade=0.04, wrinkle=0.7)


@piece("poster_batteries", "poster", PW, PH, 0.6, alpha=True)
def poster_batteries(w, h):
    y, k = "#e9e81f", "#12110a"
    c = C(w, h, y)
    c.push(112, 158, -9)
    c.rrect(-47, -62, 94, 140, 9).fill(k)
    c.rect(-17, -76, 34, 16).fill(k)
    c.rrect(-39, -54, 78, 124, 5).fill(y)
    c.rect(-39, 48, 78, 22).fill(k)  # all the charge there is
    c.path("M -26 -22 l 16 16 m 0 -16 l -16 16 M 10 -22 l 16 16 m 0 -16 l -16 16").stroke(k, 6)
    c.path("M -22 32 C -10 14 10 14 22 32").stroke(k, 6)
    c.path("M 47 -20 C 76 -26 80 -60 64 -78 M -47 10 C -72 20 -76 48 -62 64").stroke(k, 7)
    c.path("M 58 -76 l 12 -10 m -4 14 l 14 -4").stroke(k, 5)
    c.pop()
    g = c.arr()
    tone = 1 - 0.55 * np.linspace(0, 1, g.shape[0])[:, None] * np.ones((1, g.shape[1]))
    dots = halftone(tone.astype(np.float32), 4.2, 22)
    g = ink_on(g, dots * (1 - (to_grey(g) < 0.4)) * 0.32, "#8b8a05")
    d = C(w, h)
    d.rect(10, 12, 132, 30).fill(k)
    d.fit("THE LOW", 18, 17, 116, "rubikmono", y, h=20)
    d.push(0, 0, -2.2)
    d.rect(16, 46, w - 38, 35).fill("#ffffff")
    d.fit("BATTERIES", 23, 52, w - 52, "rubikmono", k, h=23)
    d.pop()
    d.rect(0, 246, w, h - 246).fill(k)
    d.fit("WITH DAMP FUSE + MY OTHER ARM", 12, 254, w - 24, "barlow9", y)
    d.text("LIVE (JUST) UNDER THE RAIL", 12, 284, 14.5, "barlow9", "#ffffff", track=0.0)
    d.text("3 CR", w - 12, 284, 14.5, "barlow9", "#ffffff", "r")
    d.text("EARPLUGS 4 CR. THURSDAY, UNTIL SOMEONE COMPLAINS.", w / 2, 302, 9.2, "barlow6", y, "c", track=0.02)
    img = over(g, d.arr())
    img = runs(paper(img, 241, stain=0.4, fade=0.05, yellow=0.0), 243, 4)
    CACHE[241] = img
    return tear(img, 256, 2.6, 0, 0, corners=0.3)


@piece("poster_freshcoat", "poster", 224, 288, 0.6, alpha=True)
def poster_freshcoat(w, h):
    o, t, cr = "#ff6a1f", "#0b4a57", "#fff0d8"
    c = C(w, h, t)
    # one wide lick of new paint, with a car underneath deciding who it is
    c.path("M -10 96 L 196 82 C 212 82 214 100 206 108 L 212 122 C 214 134 206 140 196 140 L 204 156 C 204 168 198 172 190 172 L -10 186 Z").fill(o)
    c.push(112, 164, 0, 0.98)
    c.path("M -88 6 C -92 -12 -86 -18 -62 -22 L -40 -44 C -34 -50 -20 -52 4 -52 C 26 -52 34 -46 48 -26 C 74 -22 88 -16 88 2 L 86 10 L 70 10 C 68 -10 38 -10 36 10 L -34 10 C -36 -10 -66 -10 -68 10 L -86 10 Z").fill(cr)
    c.path("M -34 -26 L -24 -40 C -20 -44 -12 -45 -2 -45 L -2 -26 Z M 5 -26 L 5 -45 C 22 -45 28 -40 38 -26 Z").fill(t)
    c.circ(-51, 10, 13.5).fill("#111418"), c.circ(-51, 10, 6).fill(cr), c.circ(53, 10, 13.5).fill("#111418"), c.circ(53, 10, 6).fill(cr)
    c.rect(-91, -10, 8, 6).fill(o), c.rect(-20, 0, 38, 7).fill(t)
    c.text("?", -1, 6.4, 8, "archivo", cr, "c")
    c.pop()
    c.fit("FRESH", 12, 14, 122, "knewave", cr)
    c.fit("COAT", 116, 40, 96, "knewave", o)
    y = c.stack([("NEW COLOUR.", "barlow9", cr, {"h": 21}), ("NEW PLATES.", "barlow9", cr, {"h": 21}), ("NEVER SEEN YOU BEFORE.", "barlow9", o, {})], 12, 194, w - 24, 5)
    c.text("DRIVE IN DIRTY. LEAVE INNOCENT. 150 CR", w / 2, min(h - 8, y + 16), 10.6, "barlow6", "#a9d6dc", "c", track=0.02)
    return finish_poster(c, 251, stain=0.4, fade=0.05, yellow=0.03)


@piece("poster_mercy", "poster", 208, 272, 0.55, alpha=True)
def poster_mercy(w, h):
    m, k = "#8ff0c8", "#06382c"
    c = C(w, h, m)
    for a, col in ((45, "#ffd9b5"), (-45, "#ffc795")):
        c.push(104, 88, a)
        c.rrect(-78, -22, 156, 44, 22).fill(col)
        c.rect(-23, -22, 46, 44).fill(lerp(col, "#ffffff", 0.45))
        for i in range(3):
            for j in range(3):
                c.circ(-12 + i * 12, -12 + j * 12, 2).fill("#b98a62")
        for s in (-1, 1):
            for i in range(3):
                for j in range(3):
                    c.circ(s * (36 + i * 11), -11 + j * 11, 1.5).fill("#b98a62", 0.7)
        c.pop()
    c.fit("WE'VE SEEN", 12, 166, w - 24, "unbounded", k, h=23)
    c.fit("WORSE.", 12, 195, w - 24, "unbounded", k, h=31)
    c.text("(TUESDAY.)", 12, 243, 13, "barlow", k)
    c.text("MERCY LINE CLINIC", w - 12, 243, 13, "barlow9", k, "r", track=0.02)
    c.text("NO APPOINTMENT. NO NAMES. SOME QUEUE.", 104, 260, 10, "barlow6", "#0c5a47", "c", track=0.04)
    return finish_poster(c, 261, strips=1, stain=0.45)


@piece("poster_lantern", "poster", 208, 288, 0.55, alpha=True)
def poster_lantern(w, h):
    n, r, g = "#101a3d", "#ff4a2b", "#ffc861"
    c = C(w, h, n)
    c.circ(104, 104, 74).fill("#1c2b63")
    c.circ(104, 104, 54).fill(g)
    for y0, xs, k in ((30, (20, 62, 104, 146, 188), 0.62), (92, (0, 52, 104, 156, 208), 1.0)):
        c.path(f"M -10 {y0 - 18} Q 104 {y0 + 16} 218 {y0 - 18}").stroke("#0a1129", 2)
        for i, x in enumerate(xs):
            y = y0 - 16 + 32 * (0.25 - ((x - 104) / 228) ** 2) * 1.6
            c.push(x, y, 0, k)
            c.path("M 0 -6 L 0 8").stroke("#0a1129", 2)
            c.ell(0, 26, 19, 20).fill(r)
            c.rect(-9, 5, 18, 5).fill("#0a1129"), c.rect(-9, 43, 18, 5).fill("#0a1129")
            for q in (-10, 0, 10):
                c.path(f"M {-18 + abs(q) * 0.4} {26 + q} H {18 - abs(q) * 0.4}").stroke("#b32412", 1.5)
            c.path("M -4 48 L -4 60 M 0 48 L 0 63 M 4 48 L 4 60").stroke(g, 1.6)
            c.pop()
    c.rect(0, 176, w, h - 176).fill("#0a1129")
    c.fit("LANTERN", 12, 187, w - 24, "staat", g, h=31)
    c.fit("NIGHT", 12, 223, 124, "staat", r, h=31)
    c.text("夜", w - 14, 256, 42, "jp", g, "r")
    c.text("BRING A LIGHT.", 12, 269, 11.4, "barlow", "#fff1d6", track=0.03)
    c.text("TAKE IT HOME AGAIN.", 12, 281, 11.4, "barlow", "#fff1d6", track=0.03)
    return finish_poster(c, 271, strips=1, stain=0.45, fade=0.06, yellow=0.02)


def stick(base, im, x, y, rot, k, dull=1.0):
    """Paste a picture on to base: centre at x, y (atlas px), turned and scaled, with the soft dark edge of a thick layer."""
    H, W = base.shape[:2]
    m = cv2.getRotationMatrix2D((im.shape[1] / 2, im.shape[0] / 2), rot, k)
    m[0, 2] += x * SS - im.shape[1] / 2
    m[1, 2] += y * SS - im.shape[0] / 2
    pre = np.concatenate([im[..., :3] * im[..., 3:4], im[..., 3:4]], -1)
    q = cv2.warpAffine(pre, m, (W, H), flags=cv2.INTER_LINEAR)
    a = q[..., 3:4]
    sh = np.clip(blur(np.roll(a[..., 0], (4, 3), (0, 1)), 4), 0, 1) * 0.5
    base[..., :3] *= (1 - sh)[..., None]
    return over(base, np.concatenate([np.where(a > 1e-3, q[..., :3] / np.maximum(a, 1e-3), 0) * dull, a], -1))


@piece("poster_wall", "poster", 448, 304, 1.5, alpha=True)
def poster_wall(w, h):
    """Years of paste: posters over posters, each one losing its argument."""
    base = np.zeros((h * SS, w * SS, 4), np.float32)
    plan = [(poster_mercy, 208, 272, 261, 76, 96, 5, 0.9, 0.03, 1), (poster_freshcoat, 224, 288, 251, 222, 110, -4, 0.9, 0.05, 1), (poster_lantern, 208, 288, 271, 372, 106, 6, 0.92, 0.03, 1),
            (poster_seraphine_2, PW, PH, 205, 74, 214, -5, 0.82, 0.08, 2), (poster_batteries, PW, PH, 241, 372, 226, -4, 0.80, 0.05, 2), (poster_kurogane, PW, PH, 231, 160, 176, 3, 0.74, 0.05, 2),
            (poster_rent, PW, PH, 211, 268, 168, -3, 0.80, 0.03, 2), (poster_drone, 200, 268, 221, 398, 118, 9, 0.62, 0.0, 0), (poster_drone, 200, 268, 221, 44, 120, -7, 0.58, 0.0, 1)]
    for i, (fn, pw, ph, seed, x, y, rot, k, holes, strips) in enumerate(plan):
        im = tear(fresh(fn, pw, ph, seed), 290 + i * 7, 4.0, strips, holes, corners=0.45)
        base = stick(base, im, x, y, rot, k, 1 - 0.05 * (len(plan) - i))
    base = runs(base, 299, 16, k=0.5, length=(0.3, 0.9))
    return tear(base, 298, 7.0, 2, 0.012, corners=0.5)


@piece("poster_scraps", "poster", 224, 144, 0.75, alpha=True)
def poster_scraps(w, h):
    """What is left when somebody scrapes them off: corners, a strip, half a word."""
    out = np.zeros((h * SS, w * SS, 4), np.float32)
    glue = T.smooth(0.2, 1.0, noise(318, h * SS, w * SS, 2.2, 2, 160, 1.0, 1.6)) * 0.42 * T.smooth(0, 60, edge_dist(h * SS, w * SS))
    out[..., :3] = np.array(rgb("#c9c3b5"), np.float32)
    out[..., 3] = glue
    for i, (fn, pw, ph, seed, box, x, y, rot, k) in enumerate(((poster_rent, PW, PH, 211, (0, 200, 118, 288), 58, 52, -4, 0.92), (poster_seraphine, PW, PH, 201, (50, 60, 176, 150), 156, 50, 5, 0.9),
                                                              (poster_batteries, PW, PH, 241, (0, 20, 130, 96), 84, 108, 3, 0.86), (poster_kurogane, PW, PH, 231, (90, 200, 224, 290), 176, 112, -6, 0.8))):
        im = fresh(fn, pw, ph, seed)[box[1] * SS:box[3] * SS, box[0] * SS:box[2] * SS]
        out = stick(out, tear(im, 330 + i * 5, 7.0, 2, 0.05, corners=0.8), x, y, rot, k)
    return out


def edge_dist(h, w):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))


# ------------------------------------------------------------------ stickers: die-cut vinyl with a white edge
def sticker(w, h, shape, draw, seed, bg="#ffffff", rim=3.0, wear=0.05, k_tone=0.05):
    """shape(c) puts the outline on the path; draw(c) prints inside it."""
    c = C(w, h)
    shape(c)
    c.fill("#f4f4f0", keep=True).stroke("#f4f4f0", rim * 2, join="round")
    c.c.save()
    shape(c)
    c.clip()
    c.src(bg).c.paint()
    draw(c)
    c.c.restore()
    img = c.arr()
    H, W = img.shape[:2]
    z = noise(seed, H, W, 1.8, 2, 200)
    img[..., :3] = img[..., :3] * (1 + k_tone * noise(seed + 1, H, W, 2.2, 1, 20))[..., None]
    q = T.smooth(np.quantile(z, 1 - wear), np.quantile(z, 1 - wear) + 0.12, z)
    img[..., :3] = img[..., :3] * (1 - q[..., None]) + 0.80 * q[..., None]
    z2 = noise(seed + 2, H, W, 2.1, 2, 90)
    edge = blur(img[..., 3], 3 * SS)
    img[..., 3] *= T.smooth(0.45, 0.60, edge + 0.42 - 0.17 * np.maximum(0, z2 - 0.6)) if wear > 0 else 1
    img[..., :3] = np.clip(img[..., :3], 0, 0.93)
    return img


@piece("sticker_saints", "sticker", 92, 104, 0.12, alpha=True)
def sticker_saints(w, h):
    def d(c):
        mark_saints(c, 46, 37, 22, "#0b1a12", 3)
        c.text("FORGIVE US", 46, 70, 10.4, "barlow9", "#0b1a12", "c", track=0.03)
        c.text("OUR TRACES", 46, 80, 10.4, "barlow9", "#0b1a12", "c", track=0.0)
    return sticker(w, h, lambda c: c.ngon(46, 52, 45, 6), d, 401, GREEN)


@piece("sticker_hounds", "sticker", 96, 96, 0.12, alpha=True)
def sticker_hounds(w, h):
    def d(c):
        mark_hounds(c, 48, 38, 40, "#06262b", 0.01, CYA)
        c.text("NICE CAR", 48, 76.5, 10.5, "barlow9", "#06262b", "c")
    return sticker(w, h, lambda c: c.poly([(48, 5), (91, 48), (48, 91), (5, 48)]), d, 405, CYA)


@piece("sticker_rust", "sticker", 104, 96, 0.13, alpha=True)
def sticker_rust(w, h):
    def d(c):
        mark_rust(c, 52, 52, 36, "#191a05", ACID)
        c.text("BITE BACK", 52, 86.5, 11, "barlow9", "#191a05", "c", track=0.04)
    return sticker(w, h, lambda c: c.poly([(52, 7), (99, 90), (5, 90)]), d, 409, ACID)


@piece("sticker_smile", "sticker", 144, 72, 0.2, alpha=True)
def sticker_smile(w, h):
    def d(c):
        c.circ(36, 36, 22).fill("#15120a")
        c.circ(29, 31, 3.6).fill("#ffd21c"), c.circ(43, 31, 3.6).fill("#ffd21c")
        c.path("M 24 41 C 30 51 42 51 48 41").stroke("#ffd21c", 3.6)
        c.fit("SMILE.", 65, 15, 68, "archivo", "#15120a", h=17)
        c.fit("SOMEBODY IS BEING", 65, 38, 68, "barlow9", "#15120a", h=7.4)
        c.fit("PAID TO WATCH THIS.", 65, 49.5, 68, "barlow9", "#15120a", h=7.4)
    return sticker(w, h, lambda c: c.rrect(5, 5, w - 10, h - 10, 7), d, 413, "#ffd21c")


@piece("sticker_inspected", "sticker", 136, 64, 0.15, alpha=True)
def sticker_inspected(w, h):
    def d(c):
        c.rect(0, 0, w, 24).fill("#1c4fbf")
        c.text("INSPECTED", 11, 19.5, 16.5, "barlow9", "#ffffff", track=0.04)
        c.text("BY:", 11, 38, 10, "plex7", "#22252e")
        c.text("nobody", 34, 41, 21, "gochi", "#22252e")
        c.text("NEXT:", 11, 54, 10, "plex7", "#22252e")
        c.text("don't", 44, 57, 17, "gochi", "#22252e")
        c.path("M 98 34 l 8 9 l 15 -18").stroke("#d8231c", 3.4)
    return sticker(w, h, lambda c: c.rrect(5, 5, w - 10, h - 10, 4), d, 417, "#f7f7f2", 2.4)


@piece("sticker_static", "sticker", 104, 104, 0.13, alpha=True)
def sticker_static(w, h):
    def d(c):
        for i in range(9):
            a = 5 + 8 * abs(math.sin(i * 1.9 + 1)) + 6 * (4 - abs(i - 4)) * 0.6
            c.path(f"M {28 + i * 6} {52 - a} L {28 + i * 6} {52 + a}").stroke(CYA, 3.2)
        c.on_circle("STATIC CHAPEL", 52, 52, 35, 11.5, "barlow9", "#ffffff", -90, 0.08)
        c.on_circle("101.9", 52, 52, 43, 11.5, "chakra", CYA, 90, 0.08, inside=True)
    return sticker(w, h, lambda c: c.circ(52, 52, 47), d, 421, "#10102a")


@piece("sticker_fragile", "sticker", 128, 56, 0.24, alpha=True)
def sticker_fragile(w, h):
    def d(c):
        c.rect(0, 0, w, h).fill("#e4261f")
        c.fit("FRAGILE", 12, 12, w - 24, "staat", "#ffffff", h=18)
        c.text("SO AM I. THIS WAY UP, IF YOU CAN.", w / 2, 44, 8.4, "barlow", "#ffffff", "c", track=0.02)
    return sticker(w, h, lambda c: c.rrect(4, 4, w - 8, h - 8, 3), d, 425, "#e4261f", 2.0, 0.08)


@piece("sticker_sheet", "sticker", 224, 128, 0.62, alpha=True)
def sticker_sheet(w, h):
    """A doorframe's worth of overlapping stickers."""
    out = np.zeros((h * SS, w * SS, 4), np.float32)
    for fn, sw, sh, x, y, r, k in ((sticker_fragile, 128, 56, 60, 30, 5, 0.86), (sticker_inspected, 136, 64, 160, 98, -6, 0.86), (sticker_static, 104, 104, 176, 42, 14, 0.74), (sticker_rust, 104, 96, 38, 82, -12, 0.78),
                                   (sticker_smile, 144, 72, 112, 66, -3, 0.84), (sticker_saints, 92, 104, 92, 98, 9, 0.62), (sticker_hounds, 96, 96, 204, 84, -8, 0.6), (sticker_hounds, 96, 96, 118, 24, 20, 0.46)):
        out = stick(out, fn(sw, sh), x, y, r, k)
    return out


# ------------------------------------------------------------------ warning labels: plates and printed vinyl, half worn
def label(c, seed, wear=0.05, grime=0.4):
    img = c.arr()
    H, W = img.shape[:2]
    z = noise(seed, H, W, 1.5, 3, 300)
    q = T.smooth(np.quantile(z, 1 - wear), np.quantile(z, 1 - wear) + 0.2, z)[..., None]
    img[..., :3] = img[..., :3] * (1 - q) + np.array(rgb("#8d9096"), np.float32) * q
    d = T.smooth(-0.4, 2.0, noise(seed + 1, H, W, 2.0, 1.5, 80))[..., None] * grime
    img[..., :3] = img[..., :3] * (1 - 0.5 * d)
    return runs(img, seed + 2, 3, k=0.4)


def warn_tri(c, x, y, r, k="#15130a", y_="#ffce1c"):
    c.poly([(x, y - r), (x + r * 1.02, y + r * 0.78), (x - r * 1.02, y + r * 0.78)]).fill(k, keep=True).stroke(k, r * 0.2)
    c.poly([(x, y - r * 0.78), (x + r * 0.82, y + r * 0.66), (x - r * 0.82, y + r * 0.66)]).fill(y_)


@piece("label_voltage", "sticker", 144, 96, 0.3, alpha=True)
def label_voltage(w, h):
    k, y = "#15130a", "#ffce1c"
    c = C(w, h)
    c.rrect(2, 2, w - 4, h - 4, 6).fill(y)
    c.rrect(5, 5, w - 10, h - 10, 4).stroke(k, 1.8)
    warn_tri(c, 38, 52, 25)
    c.path("M 40 34 L 30 53 L 38 53 L 34 68 L 47 47 L 39 47 L 44 34 Z").fill(k)
    c.text("DANGER", 70, 34, 21, "barlow9", k, track=0.02)
    c.rect(70, 39, 63, 2).fill(k)
    c.text("IT BITES,", 70, 56, 14.5, "barlow", k)
    c.text("AND IT DOES", 70, 69, 14.5, "barlow", k)
    c.text("NOT LET GO.", 70, 82, 14.5, "barlow", k)
    return label(c, 431)


@piece("label_fingers", "sticker", 144, 80, 0.3, alpha=True)
def label_fingers(w, h):
    k, o = "#15130a", "#ff7a1a"
    c = C(w, h)
    c.rrect(2, 2, w - 4, h - 4, 5).fill("#f3f1ea")
    c.rect(2, 2, 46, h - 4).fill(o)
    c.push(25, 42, 0, 0.92)
    c.path("M -14 26 L -14 2 L -14 -14 M -5 26 L -5 -20 M 4 26 L 4 -22 M 13 26 L 13 -8").stroke(k, 7.4)
    c.rrect(-18, 4, 35, 24, 6).fill(k)
    c.pop()
    c.poly([(6, 8), (44, 8), (44, 17), (25, 25), (6, 17)]).fill(k)
    c.text("COUNT YOUR", 55, 24, 15, "barlow9", k)
    c.text("FINGERS.", 55, 38, 15, "barlow9", k)
    c.text("AFTERWARDS,", 55, 54, 11.4, "barlow", "#55524a")
    c.text("COUNT AGAIN.", 55, 66, 11.4, "barlow", "#55524a")
    return label(c, 435)


@piece("label_panel", "sticker", 160, 112, 0.34, alpha=True)
def label_panel(w, h):
    c = C(w, h)
    c.rrect(2, 2, w - 4, h - 4, 5).fill("#c8ccd1")
    c.rrect(6, 6, w - 12, 20, 2).fill("#1b2230")
    c.text("IN CASE OF FAULT", 12, 21, 13.5, "chakra", "#eef2f8", track=0.02)
    for i, s in enumerate(("1. PRESS RESET.", "2. PRESS IT AS IF YOU MEAN IT.", "3. STEP BACK.", "4. FURTHER.", "5. TELL SOMEBODY ELSE'S BOSS.")):
        c.text(s, 12, 41 + i * 13, 10.0, "plex6", "#1b2230")
    for x, y in ((9, 105), (w - 9, 105)):
        c.circ(x, y, 2.4).fill("#767c85")
    c.text("VCP-7", w - 18, 106, 7, "mono6", "#5b626d", "r")
    return label(c, 439, 0.03)


@piece("label_gas", "sticker", 96, 96, 0.22, alpha=True)
def label_gas(w, h):
    k = "#15130a"
    c = C(w, h)
    c.poly([(48, 3), (93, 48), (48, 93), (3, 48)]).fill("#e4261f", keep=True).stroke("#f4f1ea", 2.4)
    c.poly([(48, 9), (87, 48), (48, 87), (9, 48)]).stroke("#f4f1ea", 1.4)
    c.path("M 48 20 C 52 30 62 34 60 46 C 59 53 54 56 48 56 C 42 56 37 53 36 46 C 35 40 40 38 41 32 C 44 35 45 36 45 40 C 49 34 49 28 48 20 Z").fill("#f4f1ea")
    c.rect(34, 58.5, 28, 2.6).fill("#f4f1ea")
    c.text("NO SPARKS", 48, 71, 10.2, "barlow9", "#f4f1ea", "c")
    c.text("NO WIT", 48, 80, 8.2, "barlow9", "#f4f1ea", "c")
    return label(c, 443, 0.05)


# ------------------------------------------------------------------ stencils
def stencil(w, h, fn, c, seed, amount=0.12, spray_k=0.5):
    m = layer(w, h, fn)
    a = spray(m, seed, 0.7, spray_k, 2)
    return scuff(paint(a, c, seed), seed + 1, amount, (4, 260))


@piece("stencil_nobills", "grime", 208, 176, 0.9, alpha=True)
def stencil_nobills(w, h):
    def d(c):
        c.fit("NO BILLS", 10, 10, w - 20, "stencil", "#fff")
        c.fit("NO DRONES", 10, 52, w - 20, "stencil", "#fff")
        c.fit("NO IDLING", 10, 88, w - 20, "stencil", "#fff")
        c.fit("NO", 10, 128, 62, "stencil", "#fff", h=36)
    return stencil(w, h, d, "#dfe3e6", 451)


@piece("stencil_keepclear", "floor", 288, 96, 2.4, alpha=True)
def stencil_keepclear(w, h):
    def d(c):
        c.fit("KEEP CLEAR", 8, 8, w - 16, "stencil", "#fff", h=50)
        c.fit("(YES, YOU)", 74, 68, 140, "stencil", "#fff", h=19)
    return stencil(w, h, d, "#ffcf2e", 455, 0.22, 0.3)


@piece("stencil_bay", "grime", 128, 128, 0.7, alpha=True)
def stencil_bay(w, h):
    def d(c):
        c.fit("BAY", 10, 8, 64, "stencil", "#fff", h=26)
        c.fit("7", 78, 8, 40, "stencil", "#fff", h=62)
        c.path("M 12 58 L 60 58").stroke("#fff", 8, cap="butt")
        c.fit("8 IS CURSED", 10, 86, w - 20, "stencil", "#fff", h=22)
    return stencil(w, h, d, "#f4f4f0", 459, 0.16)
