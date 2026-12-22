"""Kurogane Tower and its roof: white space, red squares, exquisite manners. Then rotor wash."""
from signlib import *  # noqa: F401,F403
from signreg import piece
from signs_paper import label, mark_kuro, stencil
import math

import numpy as np

import texlib as T

RD, BK, WH, GR = "#ff2a3f", "#08080c", "#f5f6f8", "#8b8f9c"


@piece("mark_kurogane", "sign", 224, 224, 1.2, alpha=True)
def mark_kurogane(w, h):
    c = C(w, h)
    mark_kuro(c, 112, 112, 104, RD, "#0a0508", RD)
    c.rect(112 + 104 * 0.10 + 13, 112 - 7, 14, 14).fill("#ffffff")
    img = c.arr()
    img[..., :3] = img[..., :3] * img[..., 3:4] + np.array(rgb("#0a0508"), np.float32) * (1 - img[..., 3:4])
    return img


@piece("wordmark_kurogane", "sign", 512, 88, 6.0)
def wordmark_kurogane(w, h):
    c = C(w, h, BK)
    mark_kuro(c, 42, 44, 30, RD, BK, RD)
    c.fit("KUROGANE", 92, 20, 404, "unbounded", WH, track=0.045, h=48)
    return c.arr()


@piece("directory", "sign", 240, 376, 0.95)
def directory(w, h):
    c = C(w, h, "#f2f3f5")
    c.rect(0, 0, w, 62).fill(BK)
    mark_kuro(c, 33, 31, 17, RD, BK, RD)
    c.text("KUROGANE", 62, 31, 18.5, "unbounded", WH, track=0.02)
    c.text("DIRECTORY", 62, 46, 11, "plex6", "#aeb2bf", track=0.14)
    rows = [("40", "Mr Sato-Reyes", ""), ("39", "Reserved", "for Mr Sato-Reyes"), ("31", "Acquisitions", "willing"), ("30", "Acquisitions", "other"), ("24", "Legal", "and similar"), ("12", "Security", ""), ("11", "Security for Security", ""), ("3", "Personnel", "arriving"), ("B2", "Personnel", "leaving"), ("G", "You are here", "We did notice.")]
    y = 86
    for i, (a, b, s) in enumerate(rows):
        last = i == len(rows) - 1
        if last:
            c.rect(0, y - 19, w, 29).fill(RD)
        col = WH if last else BK
        c.text(a, 18, y, 17.5, "plex7", col if last else RD)
        c.text(b, 56, y, 16.5, "plex6", col)
        if s:
            c.text(s, 56 + text_width(b, 16.5, "plex6") + 6, y, 12.6, "plex", "#ffd5d9" if last else "#6a6e7a")
        if not last:
            c.rect(18, y + 7.5, w - 36, 0.9).fill("#c9ccd4")
        y += 26.6 if i < len(rows) - 2 else 32
    c.text("Please take the lift that takes you.", 18, h - 10, 11.2, "plex", "#6a6e7a")
    return c.arr()


def lift(n, sub, up):
    def fn(w, h):
        c = C(w, h, BK)
        c.rect(0, 0, w, 3).fill(RD)
        c.text(n, w / 2, 62, 58 if len(n) == 1 else 50, "plex7", WH, "c", track=-0.02)
        c.text(sub, w / 2, 81, 9.6 if len(sub) < 12 else 9.0, "plex6", GR, "c", track=0.10 if len(sub) < 12 else 0.0)
        for i, on in enumerate((up > 0, up < 0)):
            x = w / 2 + (i * 2 - 1) * 9
            c.poly([(x - 5, 95), (x + 5, 95), (x, 88)] if i == 0 else [(x - 5, 88), (x + 5, 88), (x, 95)]).fill(RD if on else "#34363f")
        return c.arr()
    return fn


for _n, _s, _u, _k in (("G", "GROUND", 1, "lift_g"), ("12", "SECURITY", 1, "lift_12"), ("31", "ACQUISITIONS", 1, "lift_31"), ("40", "BY APPOINTMENT", 1, "lift_40"), ("R", "ROOF", -1, "lift_r")):
    piece(_k, "sign", 80, 100, 0.3)(lift(_n, _s, _u))


@piece("notice_visitors", "sign", 184, 248, 0.62)
def notice_visitors(w, h):
    c = C(w, h, "#f2f3f5")
    c.rect(0, 0, 10, h).fill(RD)
    c.fit("Visitors", 23, 18, 144, "syne", BK, h=24)
    y = 66
    for s in ("Welcome. Please:",):
        c.text(s, 24, y, 13.6, "plex6", BK)
    for i, (a, b) in enumerate((("Wear your badge.", "It is wearing you."), ("Speak quietly.", "We can hear you."), ("Do not run.", "It alarms the ceiling."), ("Leave as you arrived.", "Briefly, and once."))):
        y = 90 + i * 34
        c.rect(24, y - 9, 8, 8).fill(RD)
        c.text(a, 40, y, 14.4, "plex7", BK)
        c.text(b, 40, y + 14, 12.4, "plex", "#5b5f6b")
    c.rect(24, h - 24, w - 42, 1).fill("#c0c3cc")
    c.text("Kurogane. Your comfort is noted.", 24, h - 10, 10.4, "plex", "#6a6e7a")
    return c.arr()


@piece("notice_floor", "sign", 152, 112, 0.5)
def notice_floor(w, h):
    c = C(w, h, "#f2f3f5")
    c.rect(0, 0, w, 24).fill(RD)
    c.text("POLITE NOTICE", 12, 17.5, 14, "plex7", WH, track=0.05)
    c.text("This floor has", 12, 46, 15.5, "plex6", BK)
    c.text("just been polished.", 12, 63, 15.5, "plex6", BK)
    c.text("Please hover.", 12, 84, 15.5, "plex7", RD)
    mark_kuro(c, w - 18, h - 16, 7, RD, "#f2f3f5", RD)
    return c.arr()


@piece("sign_reception", "sign", 352, 64, 2.4)
def sign_reception(w, h):
    c = C(w, h, BK)
    c.fit("Reception", 14, 18, 186, "syne", WH, h=26)
    c.rect(214, 14, 1.4, h - 28).fill("#4a4d58")
    c.text("Take a seat.", 226, 29, 14.4, "plex6", WH)
    c.text("It has been screwed down.", 226, 45, 10.8, "plex", GR)
    return c.arr()


# ------------------------------------------------------------------ screens that would like a word
def ui(w, h):
    c = C(w, h, BK)
    for x in range(0, w + 1, 24):
        c.rect(x, 0, 0.6, h).fill("#1b1d27")
    for y in range(0, h + 1, 24):
        c.rect(0, y, w, 0.6).fill("#1b1d27")
    return c


@piece("screen_noticed", "screen", 384, 216, 2.4)
def screen_noticed(w, h):
    c = ui(w, h)
    c.rect(0, 0, w, 7).fill(RD)
    mark_kuro(c, 334, 48, 25, RD, BK, RD)
    c.fit("We noticed", 22, 34, 262, "syne", WH, h=38)
    c.fit("you.", 22, 86, 132, "syne", RD, h=38)
    c.text("Thank you for using the front door.", 22, 164, 17, "plex6", WH)
    c.text("Please remain where the light is best.", 22, 184, 17, "plex6", "#b9bdca")
    c.text("KS-04", w - 22, 202, 10, "mono6", GR, "r")
    c.rect(22, 196, 120, 3).fill("#34363f"), c.rect(22, 196, 84, 3).fill(RD)
    return c.arr()


@piece("screen_thanks", "screen", 384, 216, 2.4)
def screen_thanks(w, h):
    c = C(w, h, RD)
    c.rect(14, 14, w - 28, h - 28).stroke(WH, 2.0, join="miter")
    c.fit("THANK YOU", 30, 34, w - 60, "syne", WH, h=36)
    c.fit("FOR YOUR COOPERATION,", 30, 80, w - 60, "plex7", WH, h=17)
    c.fit("WHICH WE HAVE ALREADY FILED.", 30, 106, w - 60, "plex7", WH, h=17)
    c.rect(30, 140, 48, 48).fill(BK)
    mark_kuro(c, 54, 164, 16, WH, BK, WH)
    c.text("Resistance is a form.", 92, 160, 17, "plex6", WH)
    c.text("It is on the fourth floor.", 92, 180, 17, "plex6", "#ffd9dd")
    return c.arr()


@piece("screen_face", "screen", 224, 304, 1.2)
def screen_face(w, h):
    """The Runner, as seen by the building."""
    c = ui(w, h)
    c.rect(0, 0, w, 34).fill(RD)
    c.text("PERSON OF INTEREST", 12, 23, 17, "plex7", WH, track=0.02)
    c.c.save()
    c.rect(12, 44, w - 24, 176).clip()
    c.rect(12, 44, w - 24, 176).fill("#13141c")
    # hood, visor of light where the face should be
    c.path("M 26 224 C 28 186 48 170 70 160 C 60 130 62 92 82 74 C 98 60 126 60 142 74 C 162 92 164 130 154 160 C 176 170 196 186 198 224 Z").fill("#e9edf5")
    c.path("M 80 148 C 74 116 80 92 94 84 C 104 78 120 78 130 84 C 144 92 150 116 144 148 C 132 162 92 162 80 148 Z").fill("#0b0c12")
    c.path("M 88 116 C 100 109 124 109 136 116 L 134 127 C 122 121 102 121 90 127 Z").fill(CYA)
    c.path("M 112 224 L 108 176 L 116 176 Z").fill("#9aa2b4")
    c.path("M 70 160 C 84 178 140 178 154 160").stroke("#b3bac9", 3)
    c.c.restore()
    for x, y, sx, sy in ((58, 62, 1, 1), (166, 62, -1, 1), (58, 170, 1, -1), (166, 170, -1, -1)):
        c.path(f"M {x + 18 * sx} {y} L {x} {y} L {x} {y + 18 * sy}").stroke(RD, 3.4, cap="butt", join="miter")
    for i in range(10):
        c.rect(12 + i * 20.4, 214, 10, 3).fill(RD if i < 7 else "#34363f")
    c.text("NAME", 12, 240, 10.4, "mono6", GR), c.text("COURIER, PROBABLY", 60, 240, 13, "plex7", WH)
    c.text("MOOD", 12, 256, 10.4, "mono6", GR), c.text("DAMP", 60, 256, 13, "plex7", WH)
    c.text("ADVICE", 12, 272, 10.4, "mono6", GR), c.text("OFFER A TOWEL", 60, 272, 13, "plex7", WH)
    c.text("THEN DETAIN.", 60, 288, 13, "plex7", RD)
    return c.arr()


@piece("screen_air", "screen", 208, 352, 1.3)
def screen_air(w, h):
    """Street advert: what the tower sells to the row."""
    c = C(w, h, "#03262e")
    c.src(c.lin(0, 0, 0, h, (0, "#0a7c8c"), (0.55, "#0fc3c0"), (1, "#022a33"))).c.paint()
    c.ell(104, 232, 92, 18).fill("#e6fffb", 0.55)
    for x, y, r in ((40, 80, 7), (168, 120, 10), (30, 160, 4), (176, 60, 5), (52, 200, 8), (160, 190, 5), (150, 96, 3.4), (62, 118, 3.4)):
        c.circ(x, y, r).stroke("#dffffb", 1.8, 0.85), c.arc(x, y, r * 0.6, 190, 260).stroke("#ffffff", 1.4)
    c.rrect(88, 62, 32, 22, 4).fill("#f4fffe"), c.rect(92, 84, 24, 8).fill("#bfeeea")
    c.path("M 84 92 L 124 92 C 124 104 140 108 140 126 L 140 220 C 140 230 134 234 126 234 L 82 234 C 74 234 68 230 68 220 L 68 126 C 68 108 84 104 84 92 Z").fill("#dffcfb", 0.55, keep=True).stroke("#ffffff", 2.6)
    c.path("M 78 128 L 78 218").stroke("#ffffff", 5, 0.8)
    c.rect(68, 138, 72, 56).fill("#ff4a2b")
    c.fit("AIR", 76, 147, 56, "unbounded", "#ffffff", h=25)
    c.fit("0 CALORIES", 76, 180, 56, "barlow9", "#ffffff")
    c.fit("NOW WITH", 14, 20, 116, "unbounded", "#ffffff", h=13)
    c.fit("OXYGEN", 14, 38, 180, "unbounded", "#ffffff", h=20)
    c.rect(0, 262, w, 90).fill("#021a20")
    c.fit("BREATHE", 14, 274, 180, "unbounded", "#2bf0e0", h=24)
    c.text("ONE BREATH 2 CR. BREATHING OUT IS FREE.", 104, 317, 11, "barlow", "#c9fff9", "c", track=0.0)
    c.text("SMELLS SLIGHTLY OF MONEY", 104, 335, 11, "barlow6", "#7fc7c3", "c", track=0.05)
    return c.arr()


# ------------------------------------------------------------------ the roof
@piece("floor_helipad", "floor", 448, 448, 9.0, alpha=True)
def floor_helipad(w, h):
    y, wh = "#e9b91e", "#d7dade"
    c = C(w, h)
    c.circ(224, 224, 214).stroke(y, 11)
    c.circ(224, 224, 190).stroke(wh, 3)
    for i in range(24):
        a = math.radians(i * 15 + 7.5)
        c.push(224 + 202 * math.cos(a), 224 + 202 * math.sin(a), i * 15 + 7.5)
        c.rect(-3, -8, 6, 16).fill(wh)
        c.pop()
    for x in (150, 262):
        c.rect(x, 130, 36, 188).fill(wh)
    c.rect(150, 207, 148, 34).fill(wh)
    img = c.arr()
    img = scuff(img, 601, 0.13, (6, 260))
    img = scuff(img, 607, 0.05, (3, 40))
    # repainted last spring, so still sharp
    n = C(w, h)
    mark_kuro(n, 224, 86, 18, "#d8202f", "#17181c", "#d8202f")
    n.fit("6.2 T MAX", 156, 336, 136, "stencil", y, h=24)
    n.fit("KEEP HAT ON", 156, 370, 136, "stencil", wh, h=17)
    img = over(img, scuff(n.arr(), 608, 0.05, (8, 300)))
    # skid marks and the shine of rubber
    H, W = img.shape[:2]
    g = np.random.default_rng(603)
    s = C(w, h)
    for sx in (-1, 1):
        for q in range(4):
            x, yy = 224 + sx * g.uniform(48, 70), g.uniform(150, 240)
            s.path(f"M {x} {yy} C {x + g.normal(0, 6)} {yy + 40} {x + g.normal(0, 8)} {yy + 70} {x + g.normal(0, 10)} {yy + g.uniform(80, 130)}").stroke("#101116", g.uniform(3, 6), 0.55)
    return over(img, scuff(s.arr(), 604, 0.35, (4, 200)))


@piece("floor_hazard", "floor", 512, 48, 4.0, alpha=True, wrap=True)
def floor_hazard(w, h):
    c = C(w, h, "#16171b")
    for i in range(-2, 18):
        x = i * 32
        c.poly([(x, h), (x + 16, h), (x + 16 + h * 0.667, 0), (x + h * 0.667, 0)]).fill("#f0b81a")
    img = c.arr()
    H, W = img.shape[:2]
    z = T.spectral(611, 1.5, 4, 300, 1, 1, 2048)[:H, :1536]
    t = np.linspace(0, 1, 120, dtype=np.float32)
    z = z.copy()
    z[:, -120:] = z[:, -120:] * (1 - t) + T.spectral(611, 1.5, 4, 300, 1, 1, 2048)[:H, 2048 - 120:] * 0 + z[:, :120][:, ::-1] * t
    q = np.quantile(z, 0.80)
    img[..., 3] *= 1 - T.smooth(q - 0.1, q + 0.3, z)
    return img


@piece("notice_rotor", "sign", 160, 216, 0.55, alpha=True)
def notice_rotor(w, h):
    k, y = "#15130a", "#ffcf1c"
    c = C(w, h)
    c.rrect(2, 2, w - 4, h - 4, 7).fill(y)
    c.rrect(6, 6, w - 12, h - 12, 5).stroke(k, 2.2)
    # tail rotor, and a hat on its way somewhere
    c.push(80, 66)
    for i in range(4):
        c.push(0, 0, 45 + i * 90)
        c.rrect(6, -5.5, 40, 11, 5).fill(k)
        c.pop()
    c.circ(0, 0, 9).fill(k), c.circ(0, 0, 3.4).fill(y)
    c.arc(0, 0, 52, -60, 10).stroke(k, 3.4), c.arc(0, 0, 52, 120, 190).stroke(k, 3.4)
    c.pop()
    c.push(128, 34, 28)
    c.rrect(-11, -12, 22, 12, 4).fill(k), c.rrect(-18, -1, 36, 4.6, 2.3).fill(k)
    c.pop()
    c.fit("MIND", 16, 130, 56, "barlow9", k, h=17)
    c.fit("THE ROTOR", 78, 130, 66, "barlow9", k, h=17)
    c.rect(16, 154, w - 32, 2.2).fill(k)
    c.text("IT TURNS WHETHER OR NOT", 80, 172, 12, "barlow", k, "c", track=0.01)
    c.text("YOU ARE LOOKING, AND HAS", 80, 186, 12, "barlow", k, "c", track=0.01)
    c.text("NEVER ONCE SAID SORRY.", 80, 200, 12, "barlow", k, "c", track=0.01)
    return label(c, 621, 0.04, 0.5)


@piece("notice_edge", "sign", 192, 112, 0.7, alpha=True)
def notice_edge(w, h):
    k, r = "#f6f4f0", "#c9141f"
    c = C(w, h)
    c.rrect(2, 2, w - 4, h - 4, 6).fill(r)
    c.rrect(6, 6, w - 12, h - 12, 4).stroke(k, 2)
    c.path("M 18 88 L 44 88 L 44 98 L 18 98 Z").fill(k)
    c.circ(52, 38, 7).fill(k)
    c.path("M 50 48 L 45 66 M 45 66 L 58 78 M 45 66 L 34 80 M 49 50 L 64 44 M 49 50 L 36 46").stroke(k, 6)
    c.fit("ROOF ENDS HERE", 76, 20, 102, "barlow9", k)
    c.text("The view continues", 76, 56, 12.4, "plex6", k)
    c.text("for some distance.", 76, 70, 12.4, "plex6", k)
    c.text("STAY THIS SIDE.", 76, 92, 13, "barlow9", k, track=0.02)
    return label(c, 625, 0.04, 0.5)


@piece("notice_wind", "sign", 168, 104, 0.6, alpha=True)
def notice_wind(w, h):
    b, k = "#e9edf2", "#152033"
    c = C(w, h)
    c.rrect(2, 2, w - 4, h - 4, 5).fill(b)
    c.rect(2, 2, 44, h - 4).fill("#ff7a1a")
    c.path("M 12 20 L 12 88").stroke(k, 4)
    c.poly([(14, 22), (40, 28), (40, 40), (14, 46)]).fill(k)
    c.rect(22, 24, 6, 20).fill(b), c.rect(33, 27, 5, 14).fill(b)
    c.text("ABOVE 40 KNOTS", 54, 26, 15.4, "barlow9", k)
    c.text("NO FLYING.", 54, 42, 15.4, "barlow9", k)
    c.text("ABOVE 60 KNOTS", 54, 64, 15.4, "barlow9", "#c9141f")
    c.text("NO CHOICE.", 54, 80, 15.4, "barlow9", "#c9141f")
    c.text("Roof Services, ext. 40", 54, 94, 8.6, "plex", "#5a6579")
    return label(c, 629, 0.04, 0.5)


# ------------------------------------------------------------------ the ticker: a band right across the atlas
@piece("ticker", "screen", 2048, 128, 16.0, wrap=True)
def ticker(w, h):
    """Lamps 4 px apart, 32 rows. It repeats every 2048 px, not sooner: the shader slides u across the whole atlas."""
    k_ = 4
    cols, rows = w // k_, h // k_
    msgs = [("RAIN UNTIL FURTHER NOTICE", CYA), ("LOST DRONE. ANSWERS TO GARY", "#ffb02e")]
    size, tr = 24.5, 0.035
    c = C(cols, rows, None, 8)
    gap = 14.0
    k = (cols - len(msgs) * 2 * gap) / sum(text_width(m, size, "barlow", tr) for m, _ in msgs)
    x = gap / 2
    for m, col in msgs:
        c.push(x, 24.6, 0, k, 1)
        c.text(m, 0, 0, size, "barlow", col, track=tr)
        c.pop()
        x += text_width(m, size, "barlow", tr) * k + gap
        c.ngon(x, 16, 4.6, 4).fill(MAG)
        x += gap
    a = c.arr()
    lamp = cv2.resize(a[..., :3] * a[..., 3:4], (cols, rows), interpolation=cv2.INTER_AREA)
    lamp = np.clip(lamp * 1.35 - 0.12, 0, 1)
    yy, xx = np.mgrid[0:h * 2, 0:w * 2].astype(np.float32) / 2
    d = np.hypot((xx % k_) - (k_ - 0.5) / 2, (yy % k_) - (k_ - 0.5) / 2) / k_
    dot = cv2.resize(T.smooth(0.56, 0.30, d), (w, h), interpolation=cv2.INTER_AREA)
    big = np.repeat(np.repeat(lamp, k_, 0), k_, 1)
    halo_ = cv2.GaussianBlur(np.concatenate([big[:, -64:], big, big[:, :64]], 1), (0, 0), 4)[:, 64:-64]
    img = np.array(rgb("#0c0d14"), np.float32) * (0.6 + 0.8 * dot[..., None]) + big * (0.22 + 0.78 * dot[..., None]) + halo_ * 0.14
    return np.concatenate([np.clip(img, 0, 1), np.ones((h, w, 1), np.float32)], -1).astype(np.float32)
