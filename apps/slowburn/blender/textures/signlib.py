"""Drawing kit for the signage atlas: cairo for shapes, HarfBuzz for type, numpy for paper, rain and time.

Canvas units are final atlas pixels, drawn SS times larger. Pictures travel as float32 RGBA arrays (sRGB values, straight alpha).
"""
from __future__ import annotations

import math
import os
import re

import cairocffi as cairo
import cv2
import numpy as np
import uharfbuzz as hb
from fontTools.pens.recordingPen import RecordingPen

import texlib as T

SS = 3
FONTS = os.environ.get("NH_TEX_FONTS", "/tmp/nh/tex/fonts")
CJK = "/usr/share/fonts/opentype/noto"
f32 = np.float32

# short names for the typefaces
F = {
    "chakra": "chakra-petch-700", "chakra5": "chakra-petch-500", "chakra6": "chakra-petch-600", "chakrai": "chakra-petch-700-italic",
    "shoulders": "big-shoulders-display-900", "shoulders7": "big-shoulders-display-700", "shoulders5": "big-shoulders-display-500",
    "anton": "anton-400", "archivo": "archivo-black-400", "monoton": "monoton-400", "tilt": "tilt-neon-400", "dafoe": "mr-dafoe-400",
    "bungee": "bungee-400", "bungeein": "bungee-inline-400", "bodoni": "bodoni-moda-800", "bodoni5": "bodoni-moda-500",
    "gotisch": "grenze-gotisch-700", "gotisch9": "grenze-gotisch-900", "gotisch5": "grenze-gotisch-500", "dela": "dela-gothic-one-400",
    "caveat": "caveat-brush-400", "gochi": "gochi-hand-400", "mono": "ibm-plex-mono-400", "mono6": "ibm-plex-mono-600",
    "plex": "ibm-plex-sans-condensed-400", "plex6": "ibm-plex-sans-condensed-600", "plex7": "ibm-plex-sans-condensed-700",
    "syne": "syne-800", "syne6": "syne-600", "unbounded": "unbounded-800", "unbounded5": "unbounded-500", "climate": "climate-crisis-400",
    "silk": "silkscreen-400", "silkb": "silkscreen-700", "jersey": "jersey-10-400", "barlow": "barlow-condensed-700", "barlow5": "barlow-condensed-500",
    "barlow6": "barlow-condensed-600", "barlow9": "barlow-condensed-900", "limelight": "limelight-400", "shrikhand": "shrikhand-400",
    "sedgwick": "sedgwick-ave-display-400", "knewave": "knewave-400", "league": "league-gothic-400", "stencil": "saira-stencil-one-400",
    "rubikmono": "rubik-mono-one-400", "stardos": "stardos-stencil-700", "poiret": "poiret-one-400", "staat": "staatliches-400",
    "jp": (f"{CJK}/NotoSansCJK-Black.ttc", 0), "jpb": (f"{CJK}/NotoSansCJK-Bold.ttc", 0), "jpserif": (f"{CJK}/NotoSerifCJK-Black.ttc", 0),
}
MAG, CYA, ACID, RED, GREEN = "#ff2bd6", "#2bf0ff", "#e6ff2b", "#ff3b4e", "#3bff8a"
INK, CREAM, WARM, GOLD, VIOLET = "#0b0d1a", "#fff1d6", "#ffb45a", "#ffc861", "#7a3bff"


def rgb(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        c = "".join(x * 2 for x in c) if len(c) == 3 else c
        return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(c[:3])


def lerp(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ------------------------------------------------------------------ type
class Face:
    def __init__(self, key):
        v = F.get(key, key)
        path, idx = v if isinstance(v, tuple) else (f"{FONTS}/{v}.ttf", 0)
        self.face = hb.Face(hb.Blob.from_file_path(path), idx)
        self.font = hb.Font(self.face)
        self.upem = self.face.upem
        self.cache = {}
        x = self.bounds("H") if self.has("H") else None
        self.cap = (x[3] if x else 0.73 * self.upem) / self.upem

    def has(self, ch):
        return self.font.get_nominal_glyph(ord(ch)) is not None

    def outline(self, gid):
        if gid not in self.cache:
            pen = RecordingPen()
            self.font.draw_glyph_with_pen(gid, pen)
            self.cache[gid] = pen.value
        return self.cache[gid]

    def shape(self, text, features=None):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, features or {"kern": True, "liga": True})
        out, x = [], 0
        for i, p in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((i.codepoint, x + p.x_offset, p.y_offset, p.x_advance, i.cluster))
            x += p.x_advance
        return out, x

    def bounds(self, text):
        xs, ys = [], []
        for gid, x, y, _, _ in self.shape(text)[0]:
            for _, pts in self.outline(gid):
                for p in pts:
                    xs.append(p[0] + x)
                    ys.append(p[1] + y)
        return (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 0, 0)


_faces = {}


def face(key):
    if key not in _faces:
        _faces[key] = Face(key)
    return _faces[key]


def text_width(s, size, font, track=0.0, sx=1.0):
    f = face(font)
    g, w = f.shape(s)
    return (w / f.upem * size + track * size * max(0, len(g) - 1)) * sx


def ink(s, size, font, track=0.0):
    """(left, right) of the inked part relative to the pen start."""
    f = face(font)
    k = size / f.upem
    lo, hi = 1e9, -1e9
    for n, (gid, x, y, _, _) in enumerate(f.shape(s)[0]):
        xs = [p[0] for _, pts in f.outline(gid) for p in pts]
        if xs:
            lo, hi = min(lo, (min(xs) + x) * k + n * track * size), max(hi, (max(xs) + x) * k + n * track * size)
    return (lo, hi) if hi > lo else (0, 0)


# ------------------------------------------------------------------ canvas
class C:
    def __init__(self, w, h, bg=None, ss=SS):
        self.w, self.h, self.ss = w, h, ss
        self.surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(round(w * ss)), int(round(h * ss)))
        self.c = cairo.Context(self.surf)
        self.c.scale(ss, ss)
        self.c.set_line_join(cairo.LINE_JOIN_ROUND)
        if bg is not None:
            self.src(bg)
            self.c.paint()

    # state
    def src(self, c, a=1.0):
        if isinstance(c, cairo.Pattern):
            self.c.set_source(c)
        else:
            r = rgb(c)
            self.c.set_source_rgba(r[0], r[1], r[2], c[3] * a if not isinstance(c, str) and len(c) == 4 else a)
        return self

    def push(self, x=0, y=0, rot=0, sx=1.0, sy=None):
        self.c.save()
        self.c.translate(x, y)
        self.c.rotate(math.radians(rot))
        self.c.scale(sx, sx if sy is None else sy)
        return self

    def pop(self):
        self.c.restore()
        return self

    # shapes: they add to the current path, fill()/stroke() use it up
    def rect(self, x, y, w, h):
        self.c.rectangle(x, y, w, h)
        return self

    def rrect(self, x, y, w, h, r):
        r = min(r, w / 2, h / 2)
        self.c.new_sub_path()
        for cx, cy, a in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
            self.c.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
        self.c.close_path()
        return self

    def circ(self, x, y, r):
        self.c.new_sub_path()
        self.c.arc(x, y, r, 0, 2 * math.pi)
        self.c.close_path()
        return self

    def ell(self, x, y, rx, ry, rot=0):
        self.c.save()
        self.c.translate(x, y)
        self.c.rotate(math.radians(rot))
        self.c.scale(rx, ry)
        self.c.new_sub_path()
        self.c.arc(0, 0, 1, 0, 2 * math.pi)
        self.c.close_path()
        self.c.restore()
        return self

    def arc(self, x, y, r, a0, a1):
        self.c.new_sub_path()
        self.c.arc(x, y, r, math.radians(a0), math.radians(a1))
        return self

    def poly(self, pts, closed=True):
        for i, p in enumerate(pts):
            (self.c.line_to if i else self.c.move_to)(*p)
        if closed:
            self.c.close_path()
        return self

    def ngon(self, x, y, r, n, rot=-90):
        return self.poly([(x + r * math.cos(math.radians(rot + 360 * i / n)), y + r * math.sin(math.radians(rot + 360 * i / n))) for i in range(n)])

    def path(self, d, x=0, y=0, k=1.0, kx=None):
        """SVG path data: M L H V C S Q Z, absolute or relative, placed at x, y and scaled."""
        kx = k if kx is None else kx
        tok = re.findall(r"[MLHVCSQZmlhvcsqz]|-?\d*\.?\d+(?:e-?\d+)?", d)
        i, cmd, px, py, sx, sy, lx, ly = 0, None, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

        def pt(ax, ay):
            return x + ax * kx, y + ay * k
        while i < len(tok):
            if tok[i].isalpha():
                cmd = tok[i]
                i += 1
            rel = cmd.islower()
            u = cmd.upper()
            n = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "Z": 0}[u]
            a = [float(v) for v in tok[i:i + n]]
            i += n
            ox, oy = (px, py) if rel else (0, 0)
            if u == "M":
                px, py = a[0] + ox, a[1] + oy
                sx, sy = px, py
                self.c.move_to(*pt(px, py))
                cmd = "l" if rel else "L"
            elif u == "L":
                px, py = a[0] + ox, a[1] + oy
                self.c.line_to(*pt(px, py))
            elif u == "H":
                px = a[0] + ox
                self.c.line_to(*pt(px, py))
            elif u == "V":
                py = a[0] + oy
                self.c.line_to(*pt(px, py))
            elif u in "CS":
                if u == "S":
                    a = [2 * px - lx - ox, 2 * py - ly - oy] + a
                c1, c2, e = (a[0] + ox, a[1] + oy), (a[2] + ox, a[3] + oy), (a[4] + ox, a[5] + oy)
                self.c.curve_to(*pt(*c1), *pt(*c2), *pt(*e))
                lx, ly = c2
                px, py = e
                continue
            elif u == "Q":
                q, e = (a[0] + ox, a[1] + oy), (a[2] + ox, a[3] + oy)
                c1 = (px + 2 / 3 * (q[0] - px), py + 2 / 3 * (q[1] - py))
                c2 = (e[0] + 2 / 3 * (q[0] - e[0]), e[1] + 2 / 3 * (q[1] - e[1]))
                self.c.curve_to(*pt(*c1), *pt(*c2), *pt(*e))
                px, py = e
            elif u == "Z":
                self.c.close_path()
                px, py = sx, sy
            lx, ly = px, py
        return self

    def fill(self, c, a=1.0, keep=False, evenodd=False):
        self.src(c, a)
        self.c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD if evenodd else cairo.FILL_RULE_WINDING)
        (self.c.fill_preserve if keep else self.c.fill)()
        return self

    def stroke(self, c, w, a=1.0, keep=False, cap="round", dash=None, join="round"):
        self.src(c, a)
        self.c.set_line_width(w)
        self.c.set_line_cap({"round": cairo.LINE_CAP_ROUND, "butt": cairo.LINE_CAP_BUTT, "square": cairo.LINE_CAP_SQUARE}[cap])
        self.c.set_line_join({"round": cairo.LINE_JOIN_ROUND, "miter": cairo.LINE_JOIN_MITER, "bevel": cairo.LINE_JOIN_BEVEL}[join])
        self.c.set_dash(dash or [])
        (self.c.stroke_preserve if keep else self.c.stroke)()
        return self

    def clip(self, evenodd=False):
        self.c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD if evenodd else cairo.FILL_RULE_WINDING)
        self.c.clip()
        return self

    def lin(self, x0, y0, x1, y1, *stops):
        g = cairo.LinearGradient(x0, y0, x1, y1)
        for t, c, *a in stops:
            g.add_color_stop_rgba(t, *rgb(c), a[0] if a else 1.0)
        return g

    def rad(self, x, y, r0, r1, *stops):
        g = cairo.RadialGradient(x, y, r0, x, y, r1)
        for t, c, *a in stops:
            g.add_color_stop_rgba(t, *rgb(c), a[0] if a else 1.0)
        return g

    # type
    def glyphs(self, s, x, y, size, font, align="l", track=0.0, sx=1.0, wob=None):
        """Add the outlines of a line of text to the path. y = baseline. wob(i) -> (dx, dy, rot, scale) per letter."""
        f = face(font)
        k = size / f.upem
        g, _ = f.shape(s)
        w = text_width(s, size, font, track) * sx
        x -= {"l": 0, "c": w / 2, "r": w}[align]
        for i, (gid, gx, gy, adv, _) in enumerate(g):
            self.c.save()
            self.c.translate(x + (gx * k + i * track * size) * sx, y - gy * k)
            if wob:
                dx, dy, rot, sc = wob(i)
                self.c.translate(dx + adv * k * sx / 2, dy)
                self.c.rotate(math.radians(rot))
                self.c.scale(sc, sc)
                self.c.translate(-adv * k * sx / 2, 0)
            self.c.scale(k * sx, -k)
            cur = (0, 0)
            for op, pts in f.outline(gid):
                if op == "moveTo":
                    self.c.move_to(*pts[0])
                    cur = pts[0]
                elif op == "lineTo":
                    self.c.line_to(*pts[0])
                    cur = pts[0]
                elif op == "curveTo":
                    self.c.curve_to(*pts[0], *pts[1], *pts[2])
                    cur = pts[2]
                elif op == "qCurveTo":
                    q = list(pts)
                    for j in range(len(q) - 1):
                        e = q[-1] if j == len(q) - 2 else ((q[j][0] + q[j + 1][0]) / 2, (q[j][1] + q[j + 1][1]) / 2)
                        a = q[j]
                        self.c.curve_to(cur[0] + 2 / 3 * (a[0] - cur[0]), cur[1] + 2 / 3 * (a[1] - cur[1]), e[0] + 2 / 3 * (a[0] - e[0]), e[1] + 2 / 3 * (a[1] - e[1]), *e)
                        cur = e
                else:
                    self.c.close_path()
            self.c.restore()
        return self

    def text(self, s, x, y, size, font="chakra", c="#ffffff", align="l", track=0.0, sx=1.0, a=1.0, rot=0, wob=None, outline=None):
        """Draw a line of text. outline = (colour, width) goes behind the fill."""
        if rot:
            self.push(x, y, rot)
            self.text(s, 0, 0, size, font, c, align, track, sx, a, 0, wob, outline)
            return self.pop()
        self.glyphs(s, x, y, size, font, align, track, sx, wob)
        if outline:
            self.stroke(outline[0], outline[1], keep=True, join="miter" if len(outline) > 2 else "round")
        return self.fill(c, a)

    def fit(self, s, x, y, w, font="chakra", c="#ffffff", track=0.0, h=None, a=1.0, max_size=None, outline=None, draw=True):
        """One line set exactly w wide (ink to ink) with its cap tops at y. h squeezes or stretches it to a cap height.
        Returns the cap height, so blocks can be stacked."""
        lo, hi = ink(s, 100, font, track)
        size = 100 * w / max(1e-6, hi - lo)
        if max_size and size > max_size:
            size = max_size
        cap = face(font).cap * size
        ky = 1.0 if h is None else h / cap
        lo, hi = ink(s, size, font, track)
        if draw:
            self.push(x + (w - (hi - lo)) / 2 - lo, y + cap * ky, 0, 1, ky)
            self.text(s, 0, 0, size, font, c, "l", track, a=a, outline=outline)
            self.pop()
        return cap * ky

    def stack(self, lines, x, y, w, gap=4):
        """Poster block: [(text, font, colour, opts)], each line as wide as the column. Returns the y below it."""
        for s, font, c, *o in lines:
            y += self.fit(s, x, y, w, font, c, **(o[0] if o else {})) + gap
        return y - gap

    def upright(self, s, x, y, size, font, c, lead=1.0, **k):
        """Letters stacked one below the other, centred on x, first cap top at y."""
        f = face(font)
        for i, ch in enumerate(s):
            if ch != " ":
                self.text(ch, x, y + f.cap * size + i * size * lead, size, font, c, "c", **k)
        return self

    def on_circle(self, s, x, y, r, size, font, c, start=-90, track=0.04, inside=False, a=1.0):
        """Text centred on the angle `start`, running round a circle."""
        f = face(font)
        k = size / f.upem
        g, _ = f.shape(s)
        w = text_width(s, size, font, track)
        sgn = -1 if inside else 1
        for i, (gid, gx, gy, adv, cl) in enumerate(g):
            mid = gx * k + i * track * size + adv * k / 2 - w / 2
            ang = math.radians(start) + sgn * mid / r
            self.c.save()
            self.c.translate(x + r * math.cos(ang), y + r * math.sin(ang))
            self.c.rotate(ang + (math.pi / 2 if not inside else -math.pi / 2))
            self.text(s[cl], -adv * k / 2, 0, size, font, c, a=a)
            self.c.restore()
        return self

    def arr(self):
        self.surf.flush()
        b = np.frombuffer(self.surf.get_data(), np.uint8).reshape(self.surf.get_height(), self.surf.get_stride() // 4, 4)[:, :self.surf.get_width()].astype(f32) / 255
        a = b[..., 3:4]
        return np.concatenate([np.where(a > 0, b[..., 2::-1] / np.maximum(a, 1e-4), 0), a], -1).clip(0, 1)


def layer(w, h, fn, ss=SS):
    """Coverage mask (h*ss, w*ss) of whatever fn(canvas) draws in white."""
    c = C(w, h, None, ss)
    fn(c)
    return c.arr()[..., 3]


# ------------------------------------------------------------------ picture maths
def solid(w, h, c, ss=SS):
    return np.ones((int(h * ss), int(w * ss), 1), f32) * np.array([*rgb(c), 1.0], f32)


def over(dst, src, k=1.0):
    """src over dst, both straight alpha."""
    sa = src[..., 3:4] * k
    da = dst[..., 3:4]
    oa = sa + da * (1 - sa)
    c = np.where(oa > 1e-5, (src[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-5), dst[..., :3])
    return np.concatenate([c, oa], -1).astype(f32)


def ink_on(img, mask, c, k=1.0):
    """Lay a flat colour through a mask (keeps alpha)."""
    m = (mask * k)[..., None]
    img = img.copy()
    img[..., :3] = img[..., :3] * (1 - m) + np.array(rgb(c), f32) * m
    return img


def noise(seed, h, w, beta=2.0, lo=1.0, hi=None, ax=1.0, ay=1.0):
    """Non-tiling crop of spectral noise at any size, unit deviation. lo, hi: cycles over the longer side."""
    n = 1 << int(math.ceil(math.log2(max(h, w))))
    k = n / max(h, w)
    z = T.spectral(seed, beta, lo * k, (hi or max(h, w) / 2) * k, ax, ay, n)[:h, :w]
    return ((z - z.mean()) / max(z.std(), 1e-6)).astype(f32)


def blur(x, s):
    return cv2.GaussianBlur(x, (0, 0), s) if s > 0 else x


def shrink(img, ss=SS, size=None):
    """Down to atlas pixels: area average in linear light, premultiplied."""
    w, h = size or (img.shape[1] // ss, img.shape[0] // ss)
    a = img[..., 3:4]
    p = np.concatenate([T.lin(img[..., :3]) * a, a], -1)
    p = cv2.resize(p, (w, h), interpolation=cv2.INTER_AREA)
    a = p[..., 3:4]
    return np.concatenate([T.srgb(np.where(a > 1e-4, p[..., :3] / np.maximum(a, 1e-4), 0)), a], -1).clip(0, 1).astype(f32)


def sharpen(img, k=0.35, s=0.8):
    c = img[..., :3]
    out = img.copy()
    out[..., :3] = np.clip(c + (c - blur(c, s)) * k, 0, 1)
    return out


# ------------------------------------------------------------------ light
def neon(w, h, fn, c, tube=3.0, core="#ffffff", glow=1.0, bg=None, ss=SS, reach=9.0, hot=0.72):
    """Glass tube lettering: fn(canvas) strokes the shape in white. Returns an RGBA picture on bg (or on black, alpha from the light)."""
    m = layer(w, h, fn, ss)
    col = np.array(rgb(c), f32)
    inner = blur(m, tube * ss * 0.16)
    hotm = np.clip((inner - 0.35) / 0.55, 0, 1) ** 1.5
    g = (0.55 * blur(m, reach * ss * 0.35) + 0.75 * blur(m, reach * ss) + 0.55 * blur(m, reach * ss * 2.4)) * glow
    light = np.maximum(m[..., None] * (col * (1 - hot * hotm[..., None]) + np.array(rgb(core), f32) * hot * hotm[..., None]), 0)
    light = np.maximum(light, 0) + col * (g * (1 - m))[..., None]
    if bg is None:
        a = np.clip(np.maximum(m, g * 1.6), 0, 1)
        return np.concatenate([np.clip(light / np.maximum(a, 1e-3)[..., None], 0, 1), a[..., None]], -1).astype(f32)
    out = bg.copy()
    out[..., :3] = np.clip(1 - (1 - out[..., :3] * (1 - 0.85 * m[..., None])) * (1 - np.clip(light, 0, 1)), 0, 1)
    return out


def add_light(img, light):
    """Screen a light picture (RGBA) over img."""
    out = img.copy()
    out[..., :3] = 1 - (1 - out[..., :3]) * (1 - light[..., :3] * light[..., 3:4])
    out[..., 3] = np.maximum(out[..., 3], light[..., 3])
    return out


def lightbox(img, seed, tubes=2, vertical=False, depth=0.16, dirt=0.35, edge=0.22, flies=5):
    """Backlit acrylic: brighter over the tubes, darker at the frame, rain dirt running down, a few late insects."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(f32)
    t = (xx / w if vertical else yy / h)
    band = 0.5 + 0.5 * np.cos((t * tubes - 0.5) * 2 * np.pi)
    k = 1 - depth * (1 - band)
    d = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / min(w, h)
    k = k * (1 - edge * np.exp(-d / 0.05))
    st = noise(seed, h, w, 1.6, 2, 120, 1.8, 0.10)
    k = k * (1 - dirt * 0.30 * T.smooth(0.2, 2.2, st)) * (1 - dirt * 0.22 * T.smooth(-0.2, 2.0, noise(seed + 1, h, w, 2.0, 2, 60)))
    g = np.random.default_rng(seed)
    sp = C(w / SS, h / SS)
    for _ in range(flies):
        x, y = g.uniform(0.04, 0.96) * w / SS, h / SS * (1 - abs(g.normal(0, 0.05)) - 0.02)
        sp.ell(x, y, g.uniform(0.5, 1.1), g.uniform(0.4, 0.7), g.uniform(0, 180)).fill("#000000")
    k = k * (1 - 0.7 * blur(sp.arr()[..., 3], 1.2)[:h, :w])
    out = img.copy()
    out[..., :3] = T.srgb(T.lin(out[..., :3]) * k[..., None])
    return out


# ------------------------------------------------------------------ paper and time
def paper(img, seed, wrinkle=1.0, fade=0.12, stain=0.5, folds=True, grain=0.03, yellow=0.10, creases=7):
    """Cheap paper that has been outdoors: folds, a few hard creases, bubbles in the paste, faded ink, damp marks."""
    h, w = img.shape[:2]
    g = np.random.default_rng(seed)
    c = T.lin(img[..., :3])
    yy, xx = np.mgrid[0:h, 0:w].astype(f32)
    hgt = 1.6 * noise(seed + 1, h, w, 4.2, 1.5, 12)
    jag = noise(seed + 3, h, w, 2.4, 3, 90)
    k = np.ones((h, w), f32)
    rubbed = np.zeros((h, w), f32)
    for i in range(creases):
        a = g.uniform(0, math.pi)
        cx, cy = g.uniform(0, w), g.uniform(0, h)
        L = g.uniform(0.15, 0.55) * max(h, w)
        u = (xx - cx) * math.cos(a) + (yy - cy) * math.sin(a)
        v = -(xx - cx) * math.sin(a) + (yy - cy) * math.cos(a) + 2.2 * SS * jag
        along = T.smooth(L, L * 0.4, np.abs(u))
        k = k + along * (np.where(v > 0, 1, -1) * np.exp(-np.abs(v) / (4.5 * SS)) * 0.12 * wrinkle)
        rubbed = np.maximum(rubbed, along * np.exp(-(v / (0.55 * SS)) ** 2) * 0.55)
    sh = np.gradient(hgt, axis=0) + 0.6 * np.gradient(hgt, axis=1)
    k = k * (1 + np.clip(sh * 26 / SS, -0.10, 0.10) * wrinkle)
    if folds:
        for ax, n in ((0, h), (1, w)):
            for f in ([1 / 2] if g.random() < 0.5 else [1 / 3, 2 / 3]):
                p = n * f + g.normal(0, 2)
                t = np.arange(n, dtype=f32) - p
                v = 1 + np.where(t > 0, 1, -1) * np.exp(-np.abs(t) / (9 * SS)) * 0.06
                k = k * (v[:, None] if ax == 0 else v[None])
                q = (yy if ax == 0 else xx) - p + 0.6 * SS * jag
                rubbed = np.maximum(rubbed, np.exp(-(q / (0.6 * SS)) ** 2) * 0.75 * T.smooth(-0.5, 1.1, noise(seed + 9 + ax, h, w, 1.2, 4, 200)))
    m = (rubbed * T.smooth(-1.4, 0.4, noise(seed + 12, h, w, 1.0, 20, 500)))[..., None]
    c = c * (1 - m) + 0.58 * m
    y = np.array([0.86, 0.80, 0.68], f32)
    c = c * (1 - yellow) + c * y * yellow
    c = c * (1 - fade) + (0.42 * y) * fade
    st = noise(seed + 2, h, w, 2.4, 1.5, 60)
    ring = np.exp(-((st - 0.7) / 0.06) ** 2)
    c = c * (1 - stain * (0.30 * T.smooth(0.6, 0.9, st) + 0.28 * ring))[..., None]
    c = c * (k * (1 + grain * g.standard_normal((h, w)).astype(f32)))[..., None]
    out = img.copy()
    out[..., :3] = T.srgb(np.clip(c, 0, 0.78))
    return out


def tear(img, seed, edge=5.0, strips=0, holes=0.0, corners=0.35, core="#d9d2c4", sides=(1, 1, 1, 1)):
    """Ragged paper: nibbled edges, torn strips, corners gone, a pale fibrous lip where the surface came away.
    edge in atlas px; sides = top, right, bottom, left."""
    h, w = img.shape[:2]
    g = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(f32) / SS
    W, H = w / SS, h / SS
    n1 = noise(seed + 1, h, w, 1.9, 3, 200)
    n2 = noise(seed + 2, h, w, 2.5, 2, 24)
    d = np.full((h, w), 1e3, f32)
    for on, q in zip(sides, (yy, W - xx, H - yy, xx)):
        if on:
            d = np.minimum(d, q - edge * on * (0.35 + 0.30 * n2 + 0.14 * n1))
    for cx, cy in ((0, 0), (W, 0), (0, H), (W, H)):
        if g.random() < corners:
            r = g.uniform(0.08, 0.26) * min(W, H)
            a = g.uniform(0.3, 1.2)
            q = np.abs(xx - cx) * math.cos(a) + np.abs(yy - cy) * math.sin(a) - r
            d = np.minimum(d, q + 3.0 * n2 + 1.4 * n1)
    for _ in range(strips):
        # a strip pulled off from one side, tapering to a point
        side = g.integers(0, 4)
        L = g.uniform(0.35, 0.9) * (H if side in (0, 2) else W)
        p = g.uniform(0.12, 0.88) * (W if side in (0, 2) else H)
        wd = g.uniform(6, 20)
        lean = g.normal(0, 0.22)
        along, across = {0: (yy, xx), 1: (W - xx, yy), 2: (H - yy, xx), 3: (xx, yy)}[int(side)]
        t = along / L
        q = np.abs(across - p - lean * along - 2.5 * n2) - wd * np.sqrt(np.clip(1 - t, 0, 1)) + 1.2 * n1
        d = np.minimum(d, np.where(t < 1, q, 1e3))
    if holes > 0:
        z = noise(seed + 7, h, w, 2.3, 2, 90)
        d = np.minimum(d, (np.quantile(z, 1 - holes) - z) * 14)
    lipw = 1.1 + 1.3 * T.smooth(-0.8, 1.6, noise(seed + 4, h, w, 1.7, 3, 80))
    a = T.smooth(-0.35, 0.35, d)
    lip = a * T.smooth(lipw + 0.5, lipw - 0.5, d)
    out = img.copy()
    fib = 0.90 + 0.10 * noise(seed + 5, h, w, 0.8, 40, 600)
    out[..., :3] = out[..., :3] * (1 - lip[..., None]) + np.array(rgb(core), f32) * fib[..., None] * lip[..., None]
    out[..., 3] = out[..., 3] * a
    return out


def scuff(img, seed, amount=0.3, scale=(6, 400), c=None, streak=1.0):
    """Ink or paint rubbed away: alpha falls (or colour c shows) in a broken pattern."""
    h, w = img.shape[:2]
    z = noise(seed, h, w, 1.5, scale[0], scale[1], 1.0, 1.0 / streak)
    q = np.quantile(z[::3, ::3], 1 - amount)
    m = T.smooth(q - 0.10, q + 0.22, z)
    out = img.copy()
    if c is None:
        out[..., 3] = out[..., 3] * (1 - m)
    else:
        out[..., :3] = out[..., :3] * (1 - m[..., None]) + np.array(rgb(c), f32) * m[..., None]
    return out


def runs(img, seed, n=6, c="#151318", k=0.35, length=(0.2, 0.7), width=(1.5, 5.0)):
    """Dirty rain runs down a picture."""
    h, w = img.shape[:2]
    s = max(h, w)
    m = T.drips(seed, n, s, length, (width[0] * SS, width[1] * SS), top=[(x, 0.0) for x in np.random.default_rng(seed).random(n * 2)])[:h, :w]
    out = img.copy()
    q = (m * k)[..., None]
    out[..., :3] = out[..., :3] * (1 - q) + np.array(rgb(c), f32) * q
    return out


def halftone(grey, cell=3.4, angle=30, ss=SS):
    """Tone (0 black .. 1 white) to a dot mask: 1 = ink."""
    h, w = grey.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(f32)
    a = math.radians(angle)
    c = cell * ss
    u, v = (xx * math.cos(a) + yy * math.sin(a)) / c, (-xx * math.sin(a) + yy * math.cos(a)) / c
    d = np.hypot(u - np.round(u), v - np.round(v))
    r = np.sqrt(np.clip(1 - grey, 0, 1)) * 0.74
    return T.smooth(0.06, -0.06, d - r) * (grey < 0.985)


def to_grey(img):
    return img[..., 0] * 0.3 + img[..., 1] * 0.59 + img[..., 2] * 0.11


def photocopy(img, seed, k=1.5):
    """Third-generation photocopy: blown contrast, toner specks, streaks."""
    h, w = img.shape[:2]
    g = to_grey(img)
    g = np.clip((g - 0.5) * k + 0.52, 0, 1)
    n = noise(seed, h, w, 0.9, 30, 700)
    g = np.clip(g + 0.05 * n - 0.5 * (noise(seed + 1, h, w, 0.6, 60, 900) > 3.1) + 0.03 * noise(seed + 2, h, w, 1.0, 2, 200, 3.0, 0.03), 0.06, 0.93)
    out = img.copy()
    out[..., :3] = g[..., None] * np.array([1.0, 0.985, 0.95], f32)
    return out


def spray(mask, seed, r=1.6, over_spray=0.5, drips_n=5, ss=SS):
    """Aerosol paint: soft edge, speckle in the overspray, runs from heavy spots. mask -> alpha."""
    h, w = mask.shape
    g = np.random.default_rng(seed)
    soft = blur(mask, r * ss * 0.55)
    halo = blur(mask, r * ss * 3.2)
    sp = (g.random((h, w)) < halo * 0.30 * over_spray).astype(f32)
    sp = np.clip(blur(sp, 0.55 * ss / 3) * 2.4, 0, 1)
    a = np.clip(T.smooth(0.12, 0.72, soft) * (0.90 + 0.06 * noise(seed, h, w, 1.4, 4, 300)) + 0.20 * halo * over_spray + sp * 0.75 * (1 - soft), 0, 1)
    ys, xs = np.nonzero(mask[::4, ::4] > 0.9)
    if len(ys) and drips_n:
        d = np.zeros((h, w), f32)
        for _ in range(drips_n):
            i = g.integers(len(ys))
            y, x = ys[i] * 4, xs[i] * 4
            while y < h - 1 and mask[y, min(x, w - 1)] > 0.5:
                y += 1
            L = int(g.uniform(0.05, 0.30) * h)
            wd = g.uniform(0.55, 1.1) * ss
            for j in range(-3, L):
                yy = y + j
                if 0 <= yy < h:
                    ww = wd * (1.0 if j < L - 6 else 1.35)
                    x0 = x + 0.6 * math.sin(j / 40)
                    lo, hi = int(x0 - ww - 2), int(x0 + ww + 3)
                    xx = np.arange(max(0, lo), min(w, hi))
                    d[yy, xx] = np.maximum(d[yy, xx], np.clip(ww + 0.5 - np.abs(xx - x0), 0, 1))
        a = np.maximum(a, d * 0.95)
    return np.clip(a, 0, 1).astype(f32)


def paint(alpha, c, seed=0, vary=0.06):
    """RGBA of one colour through an alpha mask, with a little tone in it."""
    h, w = alpha.shape
    k = 1 + vary * noise(seed + 77, h, w, 1.8, 2, 80)
    return np.concatenate([np.clip(np.array(rgb(c), f32) * k[..., None], 0, 1), alpha[..., None]], -1).astype(f32)
