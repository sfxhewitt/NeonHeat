"""Key art for the level cards and loading screens: four night photographs that never happened.

Each picture is built as light, not paint: HDR lamps, signs and beams on a dark set, thrown out of focus with a lens-shaped
kernel, mirrored in wet ground, hazed, rained on, then exposed on a filmic curve with grain. All original, no inputs.
    python3 make_art.py out_dir [level ...]      writes <level>.avif (1280x720) and a .png beside it for review
"""
import sys
import numpy as np
import cv2
from PIL import Image
from scipy.signal import fftconvolve

W, H = 1280, 720
rng = np.random.default_rng(20261222)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def rgb(h, k=1.0):
    h = h.lstrip('#')
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
    return (c ** 2.2) * k


CYAN, MAG, RED, ACID = '#2bf0ff', '#ff2bd6', '#ff3b4e', '#e6ff2b'
WARM, AMBER, VIOLET, COLD, GOLD = '#ffb45a', '#ff8a2f', '#7a3bff', '#dfeaff', '#ffc65c'


def blank():
    return np.zeros((H, W, 3), np.float32)


def lens(r, rim=0.55, blades=7):
    """A bokeh disc: slightly polygonal, brighter at the rim, energy 1."""
    n = int(np.ceil(r)) + 2
    y, x = np.mgrid[-n:n + 1, -n:n + 1].astype(np.float32)
    a = np.arctan2(y, x) + 0.35
    d = np.hypot(x, y) * (1 + 0.045 * (1 - np.cos(((a * blades / (2 * np.pi)) % 1 - .5) * 2 * np.pi)))
    k = np.clip(r - d + .5, 0, 1) * (1 - rim + rim * np.clip(d / r, 0, 1) ** 4 * 2)
    return k / k.sum()


def blur(img, r, rim=0.55):
    if r < 0.7:
        return img
    k = lens(r, rim)
    return np.stack([fftconvolve(img[..., c], k, mode='same') for c in range(3)], -1).clip(0)


def gauss(img, sx, sy=None):
    return cv2.GaussianBlur(img, (0, 0), sx, sigmaY=sy or sx)


def box(pts, pad):
    """The part of the frame a shape touches: small masks keep thousands of strokes cheap."""
    x0, y0 = max(0, int(pts[:, 0].min() - pad)), max(0, int(pts[:, 1].min() - pad))
    x1, y1 = min(W, int(pts[:, 0].max() + pad) + 1), min(H, int(pts[:, 1].max() + pad) + 1)
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def poly(img, pts, col):
    pts = np.array(pts, np.float64)
    if col is None:
        m = np.zeros((H, W), np.float32)
        cv2.fillPoly(m, [np.array(pts * 16, np.int32)], 1.0, cv2.LINE_AA, 4)
        return m
    b = box(pts, 2)
    if b:
        x0, y0, x1, y1 = b
        m = np.zeros((y1 - y0, x1 - x0), np.float32)
        cv2.fillPoly(m, [np.array((pts - (x0, y0)) * 16, np.int32)], 1.0, cv2.LINE_AA, 4)
        img[y0:y1, x0:x1] += m[..., None] * col


def line(img, a, b, w, col):
    pts = np.array([a, b], np.float64)
    k = box(pts, w + 2)
    if k:
        x0, y0, x1, y1 = k
        m = np.zeros((y1 - y0, x1 - x0), np.float32)
        q = [tuple(int(v) for v in (p - (x0, y0)) * 16) for p in pts]
        cv2.line(m, q[0], q[1], 1.0, max(1, int(round(w))), cv2.LINE_AA, 4)
        img[y0:y1, x0:x1] += m[..., None] * col


def dot(img, x, y, r, col):
    x0, x1, y0, y1 = int(max(0, x - r - 2)), int(min(W, x + r + 3)), int(max(0, y - r - 2)), int(min(H, y + r + 3))
    if x0 >= x1 or y0 >= y1:
        return
    d = np.hypot(xx[y0:y1, x0:x1] - x, yy[y0:y1, x0:x1] - y)
    img[y0:y1, x0:x1] += np.clip(r - d + .5, 0, 1)[..., None] * col


def noise(sx, sy, seed=0, octaves=4):
    r = np.random.default_rng(seed)
    out = np.zeros((H, W), np.float32)
    amp = 1.0
    for _ in range(octaves):
        g = r.random((max(2, int(H / sy) + 3), max(2, int(W / sx) + 3))).astype(np.float32)
        out += amp * cv2.resize(g, (W, H), interpolation=cv2.INTER_CUBIC)
        amp *= .5
        sx, sy = max(2, sx / 2), max(2, sy / 2)
    return (out - out.min()) / (out.max() - out.min())


def wet(img, horizon, seed, strength=0.8, tint=None):
    """Mirror everything above the horizon into the ground: stretched by distance, broken by puddles and ripples."""
    h = int(horizon * H)
    depth = np.clip((yy - h) / (H - h), 0, 1)
    ripple = (noise(90, 7, seed) - .5) * (3 + 26 * depth) + (noise(24, 4, seed + 1) - .5) * 14 * depth
    my = np.clip(2 * h - yy, 0, H - 1).astype(np.float32)
    ref = cv2.remap(img, (xx + ripple * .8).astype(np.float32), my + ripple * .5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    soft = gauss(ref, 3, 34)
    tight = gauss(ref, 1.6, 7)
    pud = np.clip((noise(260, 46, seed + 2) - .46) * 5, 0, 1)[..., None]
    fres = (.95 - .5 * depth)[..., None]
    g = (soft * (1 - pud) * .5 + (tight * .7 + soft * .35) * pud) * fres * strength
    below = (yy > h)[..., None]
    out = np.where(below, g + (tint if tint is not None else 0), img)
    return out


def rain(img, n, length, slant, k, seed):
    """Drops are only seen where there is light behind or beside them."""
    r = np.random.default_rng(seed)
    m = np.zeros((H, W), np.float32)
    for _ in range(n):
        x, y, s = r.uniform(-80, W + 80), r.uniform(-60, H), r.uniform(.4, 1.6)
        cv2.line(m, (int(x), int(y)), (int(x + slant * length * s), int(y + length * s)), float(r.uniform(.25, 1)), 1, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), .7)
    glow = gauss(img, 60)
    return img + m[..., None] * (glow * k + .004)


def film(img, exposure, seed, grain=.034, vig=.55):
    d = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
    img = img * exposure * (1 - vig * np.clip(d - .35, 0, 1.1) ** 1.6)[..., None]
    img = img + gauss(img, 20) * .12 + gauss(img, 70) * .06  # halation
    a, b, c, dd, e = 2.51, .03, 2.43, .59, .14
    img = np.clip(img * (a * img + b) / (img * (c * img + dd) + e), 0, 1)
    # A cool toe, as on tungsten stock.
    img = img + (1 - img) ** 9 * np.array([.0012, .0012, .0042], np.float32)
    out = np.clip(img, 0, 1) ** (1 / 2.2)
    r = np.random.default_rng(seed)
    g = cv2.GaussianBlur(r.normal(0, 1, (H, W)).astype(np.float32), (0, 0), .75) * 1.5
    lum = out.mean(-1)
    return np.clip(out + (g * grain * (.35 + .65 * np.sqrt(np.clip(lum, 0, 1)) * (1.15 - lum)))[..., None], 0, 1)


# ------------------------------------------------------------------ Lantern Row
def lantern_one(img, x, y, s, k=1.0, ribs=True, col=WARM):
    """A paper lantern: bright heart, ribs, dark caps."""
    rx, ry = .50 * s, .60 * s
    x0, x1, y0, y1 = int(max(0, x - rx - 3)), int(min(W, x + rx + 4)), int(max(0, y - ry - 8)), int(min(H, y + ry + s * .5))
    if x0 >= x1 or y0 >= y1:
        return
    X, Y = xx[y0:y1, x0:x1] - x, yy[y0:y1, x0:x1] - y
    q = (X / rx) ** 2 + (Y / ry) ** 2
    body = np.clip((1 - q) * s * .25, 0, 1)
    heart = np.exp(-(X ** 2 + (Y - .06 * s) ** 2) / (2 * (.26 * s) ** 2))
    v = body * (.30 + .70 * heart)
    if ribs:
        v *= .62 + .38 * np.cos(np.arcsin(np.clip(Y / ry, -1, 1)) * 15) ** 2
    cap = np.clip((.30 * s - np.abs(X)) * 2, 0, 1) * np.clip((np.abs(Y) - .53 * s) * 2, 0, 1) * (np.abs(Y) < .62 * s)
    v = v * (1 - cap)
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - np.maximum(body, cap)[..., None]) + v[..., None] * (rgb('#ff4a12', 1.5 * k) + heart[..., None] * rgb(col, 1.9 * k))
    # tassel
    line(img, (x, y + .62 * s), (x, y + .95 * s), max(1, s * .035), rgb('#ff5a2f', .9 * k))


def lantern():
    vx, vy = .5 * W, .47 * H
    far, mid, near = blank(), blank(), blank()
    # The alley walls, falling away to a bright end.
    base = blank()
    end = np.exp(-(((xx - vx) / 95) ** 2 + ((yy - vy + 6) / 120) ** 2))
    base += end[..., None] * (rgb('#6a4bff', .30) + rgb(MAG, .22) + rgb(WARM, .12))
    n = noise(38, 60, 3)
    side = np.abs(xx - vx) / (W / 2)
    base += (np.clip(side, 0, 1) ** .8 * .035 * (.4 + n))[..., None] * rgb('#8a7bff')
    # windows and shop fronts along both walls
    r = np.random.default_rng(5)
    for s in (-1, 1):
        for z in np.linspace(1.15, 9, 26):
            x = vx + s * 560 / z
            for lvl in range(3):
                y = vy + (150 - lvl * 230) / z
                if r.random() < .55:
                    c = r.choice([WARM, AMBER, CYAN, MAG, '#fff0d0'])
                    w = 70 / z * r.uniform(.5, 1.1)
                    hh = 80 / z * r.uniform(.4, 1)
                    poly(far, [(x, y - hh), (x + s * w, y - hh * 1.05), (x + s * w, y + hh * 1.05), (x, y + hh)], rgb(c, r.uniform(.15, .9)))
    # tall signs: cyan on the left, magenta on the right, with invented glyph blocks
    def sign(img, s, z, top, bot, w, col, k):
        x = vx + s * 430 / z
        poly(img, [(x, vy + top / z), (x + s * w / z, vy + top / z * 1.04), (x + s * w / z, vy + bot / z * 1.04), (x, vy + bot / z)], rgb(col, .16 * k))
        rows = 5
        for i in range(rows):
            y0 = top + (bot - top) * (i + .16) / rows
            y1 = top + (bot - top) * (i + .84) / rows
            for a, b in ((.18, .82),):
                X0, X1 = x + s * w * a / z, x + s * w * b / z
                t = max(1.5, 7 / z)
                gl = (i * 7 + int(z * 3)) % 4
                c = rgb(col, 3.4 * k)
                if gl in (0, 1, 3):
                    line(img, (X0, vy + y0 / z), (X1, vy + y0 / z), t, c)
                if gl in (0, 2):
                    line(img, (X0, vy + y1 / z), (X1, vy + y1 / z), t, c)
                line(img, ((X0 + X1) / 2, vy + y0 / z), ((X0 + X1) / 2, vy + y1 / z), t, c)
                if gl in (1, 2, 3):
                    line(img, (X0, vy + (y0 + y1) / 2 / z), (X1, vy + (y0 + y1) / 2 / z), t, c)
    sign(mid, -1, 1.55, -330, 40, 120, CYAN, 1.0)
    sign(mid, 1, 1.9, -400, -20, 120, MAG, 1.15)
    sign(far, -1, 3.4, -420, -40, 130, MAG, 1.0)
    sign(far, 1, 4.6, -460, 40, 150, CYAN, .9)
    sign(far, -1, 6.0, -380, 60, 150, WARM, .8)
    # strings of lanterns across the alley, near to far
    for z, k in ((7.5, .7), (5.6, .8), (4.2, .9), (3.1, 1.0)):
        for i in range(9):
            t = i / 8
            x = vx + (t - .5) * 1180 / z
            y = vy + (-330 + 230 * (1 - (2 * t - 1) ** 2)) / z
            lantern_one(far, x, y, 78 / z, k, ribs=False, col=WARM if i % 3 else '#ff7a3a')
    for z in (2.1,):
        for i in range(8):
            t = (i + .3) / 8
            x = vx + (t - .5) * 1240 / z
            y = vy + (-300 + 210 * (1 - (2 * t - 1) ** 2)) / z
            lantern_one(mid, x, y, 94 / z, 1.05, col=WARM if (i + 1) % 4 else '#ff7a3a')
    # the string in focus
    for i in range(6):
        t = (i + .12) / 6
        x = vx + (t - .46) * 1150 / 1.22
        y = vy + (-250 + 190 * (1 - (2 * t - 1) ** 2)) / 1.22
        lantern_one(near, x, y, 132 / 1.22, .92, col=WARM if i != 4 else '#ff6a3a')
    wall = 1 - .82 * np.clip((side - .56) * 6, 0, 1)
    pic = base + blur(far, 7.5, .7) * .95 + blur(mid * wall[..., None], 2.2, .2) + gauss(far + mid, 44) * .22
    m = np.clip(near.max(-1) * 3, 0, 1)[..., None]
    pic = pic * (1 - gauss(m[..., 0], 1.2)[..., None]) + gauss(near, .8) + gauss(near, 30) * .30
    # cables
    c = np.zeros((H, W), np.float32)
    for (a, b, sag) in ((-20, W + 20, 118), (W * .1, W * 1.02, 40)):
        px = np.linspace(a, b, 60)
        py = vy - 262 + sag * (1 - ((px - a) / (b - a) * 2 - 1) ** 2) - 34
        cv2.polylines(c, [np.stack([px, py], 1).astype(np.int32)], False, 1.0, 2, cv2.LINE_AA)
    pic *= 1 - .8 * c[..., None]
    pic = wet(pic, .655, 21, 1.0)
    steam = np.clip(noise(260, 180, 31) - .42, 0, 1) * np.exp(-((yy - .6 * H) / 190) ** 2)
    pic += steam[..., None] * gauss(pic, 80) * 1.1
    pic = rain(pic, 900, 34, -.12, 1.0, 8)
    return film(pic, .92, 1)


# ------------------------------------------------------------------ The Choir Loft
def choir():
    cx, top = .5 * W, .16 * H
    hz = .60 * H
    pic = blank()
    haze = .35 + .65 * noise(300, 160, 7)
    pic += (np.exp(-(((xx - cx) / 520) ** 2 + ((yy - .36 * H) / 230) ** 2)) * .07 * haze)[..., None] * rgb('#6a2bff', 2.2)
    # lasers: two fans, each beam a hard core in a soft sheet
    beams = blank()
    for (ox, oy, a0, a1, n, col) in ((cx - 210, top + 20, 18, 96, 9, MAG), (cx + 210, top + 20, 84, 162, 9, '#8f5bff'), (cx, top - 60, 40, 140, 7, '#ff4be0')):
        for a in np.linspace(a0, a1, n):
            t = np.radians(a)
            b = (ox + np.cos(t) * 1500, oy + np.sin(t) * 1500)
            line(beams, (ox, oy), b, 2, rgb(col, 2.6))
    fall = 1 / (1 + ((yy - top) / 260).clip(0) ** 1.4)
    above = (yy < hz + 6)
    beams = beams * (fall * haze * above)[..., None]
    pic += gauss(beams, .8) * .8 + gauss(beams, 5) * .45 + gauss(beams, 22) * .55
    # the balcony: two gold rails sweeping round, balusters between
    rail = blank()
    for (ry, k) in ((86, .55), (62, .38)):
        th = np.linspace(.06, np.pi - .06, 240)
        px, py = cx + np.cos(th) * 610, .335 * H + np.sin(th) * ry
        for i in range(len(th) - 1):
            line(rail, (px[i], py[i]), (px[i + 1], py[i + 1]), 4 if ry == 86 else 3, rgb(GOLD, k * (1.0 + .9 * np.sin(th[i] * 9) ** 8)))
    for th in np.linspace(.1, np.pi - .1, 44):
        x = cx + np.cos(th) * 610
        line(rail, (x, .335 * H + np.sin(th) * 62), (x, .335 * H + np.sin(th) * 86), 2, rgb(GOLD, .4))
    pic += gauss(rail, .9) + gauss(rail, 12) * .5
    under = poly(None, [(cx + np.cos(t) * 612, .335 * H + np.sin(t) * 90 + 3) for t in np.linspace(.04, np.pi - .04, 80)] + [(cx - 612, .40 * H), (cx + 612, .40 * H)], None)
    # stage: equaliser columns behind the desk
    eq = blank()
    r = np.random.default_rng(4)
    for i, x in enumerate(np.linspace(cx - 250, cx + 250, 21)):
        hgt = 34 + 120 * abs(np.sin(i * .9) * np.cos(i * .37)) * r.uniform(.7, 1.1)
        for y in np.arange(hz - 8, hz - 8 - hgt, -9):
            k = (hz - y) / 170
            poly(eq, [(x - 7, y), (x + 7, y), (x + 7, y - 5), (x - 7, y - 5)], rgb('#7a3bff' if k < .4 else MAG if k < .8 else '#ff8be9', .5 + .9 * k))
    pic += blur(eq, 2.0, .2) + gauss(eq, 24) * .3
    # mirror ball
    bx, by, br = cx, .175 * H, 52
    ball = blank()
    for la in np.linspace(-1.45, 1.45, 17):
        for lo in np.linspace(-1.5, 1.5, 21):
            X, Y = np.sin(lo) * np.cos(la), np.sin(la)
            k = max(0., .05 + r.random() ** 8 * 4.5)
            c = r.choice(['#ffffff', '#ff9bf0', '#b9a4ff', '#ffd9a0'])
            s = br * .062
            x, y = bx + X * br, by + Y * br
            poly(ball, [(x - s * np.cos(lo), y - s), (x + s * np.cos(lo), y - s), (x + s * np.cos(lo), y + s), (x - s * np.cos(lo), y + s)], rgb(c, k))
    disc = np.clip(br + 1 - np.hypot(xx - bx, yy - by), 0, 1)[..., None]
    pic = pic * (1 - disc * .9) + gauss(ball, .6) + gauss(ball, 16) * .5
    line(pic, (bx, -5), (bx, by - br), 2, rgb('#8a7bff', .12))
    # sparkle thrown round the room
    sp = blank()
    for _ in range(150):
        x, y = r.uniform(0, W), r.uniform(.03 * H, hz)
        dot(sp, x, y, r.uniform(1, 2.6), rgb(r.choice([MAG, '#c9a4ff', '#ffd9a0', '#ffffff']), r.uniform(2, 11)))
    pic += blur(sp, 11, .7) * .9
    # LED floor in perspective
    fl = blank()
    yp = np.linspace(0, 1, 11) ** 1.9
    for j in range(10):
        y0, y1 = hz + yp[j] * (H - hz + 40), hz + yp[j + 1] * (H - hz + 40)
        s0, s1 = 60 + 250 * yp[j] * 1.35, 60 + 250 * yp[j + 1] * 1.35
        for i in range(-13, 13):
            v = np.sin(i * 1.3 + j * .8) * np.cos(j * 1.7 - i * .45)
            k = .02 + max(0, v) ** 2.4 * .85
            c = ('#d81bd0' if (i + j) % 2 else '#5a2bff') if (i + 2 * j) % 5 else '#ff8be9'
            g = .06
            poly(fl, [(cx + (i + g) * s0, y0 + 1), (cx + (i + 1 - g) * s0, y0 + 1), (cx + (i + 1 - g) * s1, y1 - 2 - 4 * yp[j]), (cx + (i + g) * s1, y1 - 2 - 4 * yp[j])], rgb(c, k))
    foc = np.clip((yy - hz) / (H - hz), 0, 1)[..., None]
    ref = wet(pic, .60, 44, .9)
    fl = (gauss(fl, 1.2) * (1 - foc) + blur(fl, 7, .3) * foc)
    pic = np.where((yy > hz)[..., None], ref * .6 + fl * (1.0 - .35 * foc), pic) + gauss(fl, 46) * .18
    return film(pic, 1.0, 2)


# ------------------------------------------------------------------ Kurogane Tower
def tower():
    vx, vy = .54 * W, .47 * H
    hz = .56
    pic = blank()
    n = noise(420, 60, 9)
    # back wall: white marble with veins, a black band, the red square
    back = [(vx - 190, vy - 235), (vx + 190, vy - 235), (vx + 190, hz * H), (vx - 190, hz * H)]
    m = poly(None, back, None)
    vein = np.clip(1 - np.abs(noise(170, 120, 12) - .5) * 26, 0, 1)
    pic += (m * (.13 - .06 * vein))[..., None] * rgb(COLD)
    poly(pic, [(vx - 24, vy - 150), (vx + 24, vy - 150), (vx + 24, vy - 102), (vx - 24, vy - 102)], rgb('#ff1f34', 1.7))
    halo = np.exp(-(((xx - vx) / 80) ** 2 + ((yy - vy + 126) / 80) ** 2))
    pic += halo[..., None] * rgb('#ff1f34', .16)
    poly(pic, [(vx - 130, vy + 38), (vx + 130, vy + 38), (vx + 130, vy + 43), (vx - 130, vy + 43)], rgb('#ff1f34', 1.5))
    # three storeys of glass on the left: bright panes, dark mullions
    glass = blank()
    zs = 1 / np.linspace(1 / 1.0, 1 / 4.4, 15)
    for i in range(14):
        z0, z1 = zs[i], zs[i + 1]
        for l in range(4):
            a, b = -560 + l * 172, -560 + l * 172 + 158
            x0, x1 = vx - 780 / z0 * 1.0, vx - 780 / z1 * 1.0
            k = .72 - .07 * l + .16 * np.sin(i * 2.1 + l)
            poly(glass, [(x0 + 4 / z0, vy + a / z0), (x1 - 4 / z1, vy + a / z1), (x1 - 4 / z1, vy + b / z1), (x0 + 4 / z0, vy + b / z0)], rgb(COLD, k * .95))
    pic += glass
    # right wall: glass offices, mostly dark, a few lit
    r = np.random.default_rng(2)
    for i in range(14):
        z0, z1 = zs[i], zs[i + 1]
        for l in range(4):
            a, b = -540 + l * 170, -540 + l * 170 + 140
            x0, x1 = vx + 700 / z0, vx + 700 / z1
            k = r.choice([.02, .03, .05, .5], p=[.4, .25, .2, .15])
            poly(pic, [(x0 - 5 / z0, vy + a / z0), (x1 + 5 / z1, vy + a / z1), (x1 + 5 / z1, vy + b / z1), (x0 - 5 / z0, vy + b / z0)], rgb('#cfe0ff' if k < .4 else '#ffe2b0', k))
    pic = blur(pic, 2.2, .2)
    # columns: near-black marble, lit down one edge
    cols = []
    for z in (3.3, 2.3, 1.6, 1.12):
        for s in (-1, 1):
            cols.append((vx + s * 330 / z, 52 / z, z))
    for x, w, z in cols:
        m = np.clip((w - np.abs(xx - x)) * .8, 0, 1) * (yy < vy + 128 / z + (hz * H - vy) * .0 + 60)
        t = np.clip((xx - (x - w)) / (2 * w), 0, 1)
        shade = .012 + .55 * np.exp(-((t - .03) / .07) ** 2) + .05 * np.exp(-((t - .8) / .2) ** 2)
        v = np.clip(1 - np.abs(noise(60, 200, int(z * 10)) - .5) * 30, 0, 1) * .06
        pic = pic * (1 - m[..., None]) + (m * (shade + v * (1 - t)))[..., None] * rgb(COLD, 1.1)
    # the shafts: slabs of light through haze, cut where the columns stand
    haze = .45 + .55 * noise(340, 220, 17)
    sh = np.zeros((H, W), np.float32)
    for (x, w, k) in ((.10, 92, .9), (.27, 110, 1.0), (.46, 86, .8), (.63, 60, .5)):
        c = (xx - x * W) - (yy + 40) * .58
        sh += k * np.clip(1 - np.abs(c) / w, 0, 1) ** .7
    for x, w, z in cols:
        c = (xx - x) - (yy - vy) * .58
        sh *= 1 - .5 * np.exp(-(c / (w * 1.3)) ** 2) * (xx > x - w)
    sh = cv2.GaussianBlur(sh, (0, 0), 5) * haze * np.clip(1.25 - yy / H * .9, .1, 1.2)
    pic += sh[..., None] * rgb('#cfe0ff', .30)
    pic = wet(pic, .665, 61, 1.15)
    # hard pools of light where the shafts land on the floor, with a chequer of polish
    f = np.clip((yy - .665 * H) / (.335 * H), 0, 1)
    pool = np.zeros((H, W), np.float32)
    for (x, w) in ((.44, 120), (.74, 120)):
        c = (xx - x * W) - (yy - .665 * H) * 1.15
        pool += np.clip(1 - np.abs(c) / (w * (1 + f)), 0, 1) ** .5
    tile = .86 + .14 * (((np.floor((xx - vx) / (38 + 210 * f)) + np.floor(np.log1p(f * 14) * 3)) % 2))
    pic += (pool * f * tile * (.5 + .5 * n))[..., None] * rgb(COLD, .13)
    return film(pic, .95, 3, grain=.03)


# ------------------------------------------------------------------ Helipad
def helipad():
    pic = blank()
    hz = .50 * H
    # storm: layered cloud, lit from inside by one strike
    c1, c2 = noise(420, 150, 71, 6), noise(210, 90, 72, 6)
    sky = np.clip(1 - yy / hz, 0, 1)
    strike = np.exp(-(((xx - .60 * W) / 330) ** 2 + ((yy - .12 * H) / 170) ** 2))
    body = (c1 * .65 + c2 * .35)
    pic += ((.012 + .34 * strike * np.clip(body * 1.7 - .38, 0, 1) ** 1.5) * (yy < hz + 4))[..., None] * rgb('#7fa8ff', 1.5)
    pic += (sky * .02 * body)[..., None] * rgb('#4a6bff')
    # the bolt
    r = np.random.default_rng(14)
    bolt = blank()

    def fork(x, y, ang, step, n, w, k):
        for i in range(n):
            nx, ny = x + np.sin(ang + r.normal(0, .55)) * step, y + np.cos(ang) * step * r.uniform(.6, 1.1)
            line(bolt, (x, y), (nx, ny), max(1, w * (1 - i / n * .6)), rgb('#e4edff', k))
            if r.random() < .17 and n > 8 and w > 1.5:
                fork(nx, ny, ang + r.choice([-1, 1]) * r.uniform(.5, .9), step * .8, int((n - i) * .5), w * .5, k * .45)
            x, y = nx, ny
            if y > hz:
                break
    fork(.585 * W, -10, -.16, 21, 40, 3.4, 5)
    pic += gauss(bolt, .8) + gauss(bolt, 7) * .5 + gauss(bolt, 46) * .55
    # the city far below the edge: bokeh in every colour
    city = blank()
    for _ in range(620):
        x = r.uniform(-20, W + 20)
        y = hz + 4 + r.exponential(26)
        dot(city, x, y, r.uniform(.8, 1.8), rgb(r.choice([WARM, WARM, AMBER, CYAN, MAG, '#ffffff', RED]), r.uniform(1, 6)))
    towers = np.zeros((H, W), np.float32)
    for _ in range(26):
        x, w, h = r.uniform(0, W), r.uniform(16, 52), r.exponential(66) + 14
        cv2.rectangle(towers, (int(x), int(hz - h)), (int(x + w), int(hz + 60)), 1.0, -1)
        for _ in range(int(h * w / 210)):
            dot(city, x + r.uniform(3, w - 3), hz - r.uniform(0, h - 4), .9, rgb(r.choice([WARM, '#cfe0ff', CYAN]), r.uniform(.6, 5)))
    pic *= 1 - .86 * cv2.GaussianBlur(towers, (0, 0), 1.2)[..., None]
    pic += blur(city, 6.5, .65) + gauss(city, 36) * .5
    # the deck
    pad_y = .655 * H
    ground = np.clip((yy - pad_y + 60) * .5, 0, 1)
    pic = pic * (1 - ground[..., None]) + ground[..., None] * (rgb('#2a3560', .035) + gauss(pic, 70) * .10)
    deck = blank()
    cx, cy, rx, ry = .5 * W, .80 * H, 520, 118
    for (k, w, a) in ((1.0, 5, .8), (.55, 6, .55)):
        th = np.linspace(0, 2 * np.pi, 260)
        for i in range(259):
            line(deck, (cx + np.cos(th[i]) * rx * k, cy + np.sin(th[i]) * ry * k), (cx + np.cos(th[i + 1]) * rx * k, cy + np.sin(th[i + 1]) * ry * k), w, rgb('#e9eeff', .10 * a * (1.2 + np.sin(th[i]))))
    for (x0, y0, x1, y1) in ((-.26, -.36, -.30, .40), (.26, -.36, .30, .40), (-.28, .0, .28, .0)):
        line(deck, (cx + x0 * rx * .8, cy + y0 * ry), (cx + x1 * rx * .8, cy + y1 * ry), 13, rgb('#e9eeff', .17))
    pic += gauss(deck, 1.6)
    lamps = blank()
    for i in range(26):
        t = i / 26 * 2 * np.pi
        d = 1 + .45 * np.sin(t)
        dot(lamps, cx + np.cos(t) * rx * 1.06, cy + np.sin(t) * ry * 1.1, 2.4 * d, rgb('#d9ffe8' if i % 2 else '#9fe8ff', 26 * d))
    # beacons on their masts
    for (x, y, k) in ((.115, .37, 1.), (.885, .33, 1.1), (.955, .52, .7)):
        line(pic, (x * W, y * H), (x * W, pad_y + 30), 4, -np.minimum(.02, pic.mean()))
        dot(lamps, x * W, y * H, 5, rgb('#ff1f34', 26 * k))
    pic += blur(lamps, 6.5, .6) * .8 + gauss(lamps, 34) * .75
    ref = wet(pic, .80, 91, .8)
    pic += np.where((yy > cy)[..., None], ref * .4, 0) + (ground * .5)[..., None] * gauss(np.roll(lamps, 34, 0), 5, 26) * .8
    # sheets of rain, blown hard, brightest against the strike
    pic = rain(pic, 2600, 64, -.42, 1.15, 77)
    sheet = np.clip(noise(60, 500, 81) - .4, 0, 1)
    pic += (sheet * .09)[..., None] * gauss(pic, 90) * 3
    return film(pic, 1.0, 4)


LEVELS = {'lantern': lantern, 'choir': choir, 'tower': tower, 'helipad': helipad}
if __name__ == '__main__':
    out = sys.argv[1]
    for name in sys.argv[2:] or LEVELS:
        im = Image.fromarray((LEVELS[name]() * 255 + .5).astype(np.uint8))
        im.save(f'{out}/{name}.png')
        im.save(f'{out}/{name}.avif', quality=52, speed=3)
        print(name, 'done')
