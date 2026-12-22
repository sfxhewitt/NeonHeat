"""Ready-made architecture and street furniture. Every fixture stands or hangs at `loc`, faces -y at rot 0 (rot='+x' faces +x),
and takes the usual options (mat, tint, wet, chunk, lm...) where they make sense."""
import math
import numpy as np
from . import geo as G

TRIMS = {
    'skirting': [(0, 0), (0.022, 0), (0.022, 0.1), (0.012, 0.135), (0, 0.14)],
    'step': [(0, 0), (0.05, 0), (0.05, 0.06), (0.025, 0.06), (0.025, 0.12), (0, 0.12)],
    'cornice': [(0, 0), (0.02, 0), (0.035, 0.05), (0.1, 0.11), (0.12, 0.12), (0.12, 0.16), (0, 0.16)],
    'dado': [(0, 0), (0.018, 0.008), (0.03, 0.03), (0.018, 0.052), (0, 0.06)],
    'coping': [(-0.04, 0), (0.26, 0), (0.28, 0.05), (0.11, 0.09), (-0.06, 0.05)],
    'angle': [(0, 0), (0.05, 0), (0.05, 0.008), (0.008, 0.008), (0.008, 0.05), (0, 0.05)],
    'kerb': [(0, 0), (0.15, 0), (0.15, 0.1), (0.125, 0.14), (0, 0.14)],
    'channel': [(-0.05, 0), (0.05, 0), (0.05, 0.06), (0.038, 0.06), (0.038, 0.012), (-0.038, 0.012), (-0.038, 0.06), (-0.05, 0.06)],
}


class Fixtures:
    # ------------------------------------------------------------ structure
    def trim(self, path, kind='skirting', scale=1.0, mat='metal_painted', tint='#22242c', closed=False, **kw):
        """Moulding along a 3D path; it grows to the right of travel. kind: skirting step cornice dado coping angle kerb channel."""
        kw.setdefault('lm', 0.7)
        shape = np.asarray(TRIMS[kind] if isinstance(kind, str) else kind, float) * scale
        return self.sweep(shape, path, 0.004 * scale, closed=closed, up=(0, 0, 1), mat=mat, tint=tint, **kw)

    def column(self, loc, h, size=0.6, style='square', mat='concrete', tint=None, base=True, trim_mat='metal_brushed', trim_tint=None, wet=None, **kw):
        """style: square, round, fluted, octagon, steel."""
        s = size
        with self.at(loc):
            o = dict(tint=trim_tint, wet=wet, lm=0.8)
            if style == 'steel':
                a, b, f = s / 2, s / 2, s * 0.1
                shape = [(-a, -b), (a, -b), (a, -b + f), (f / 2, -b + f), (f / 2, b - f), (a, b - f), (a, b), (-a, b), (-a, b - f), (-f / 2, b - f), (-f / 2, -b + f), (-a, -b + f)]
                self.add(G.prism(shape, h, bevel=0.006), mat=mat, tint=tint, wet=wet, collide='box', **kw)
                for z in (0, h - 0.03):
                    self.box((0, 0, z), (s * 1.5, s * 1.5, 0.03), mat=trim_mat, collide=None, **o)
                for x in (-1, 1):
                    for y in (-1, 1):
                        self.cylinder((x * s * 0.62, y * s * 0.62, 0.03), 0.022, 0.03, seg=6, mat=trim_mat, shadow=False, bevel=0.004, lm=0.2)
                return
            n = {'square': 0, 'round': 28, 'fluted': 28, 'octagon': 8}[style]
            if style == 'square':
                self.box((0, 0, 0), (s, s, h), mat=mat, tint=tint, wet=wet, bevel=0.03, **kw)
            elif style == 'fluted':
                k = 16
                a = np.linspace(0, 2 * math.pi, k * 4, endpoint=False)
                r = s / 2 * (1 - 0.055 * (0.5 - 0.5 * np.cos(a * k)) ** 0.6)
                self.add(G.prism(np.stack([np.cos(a) * r, np.sin(a) * r], 1), h, bevel=0, smooth=50, caps='top'), mat=mat, tint=tint, wet=wet, **kw)
            else:
                self.add(G.prism(G.circle(s / 2, n, 22.5 if n == 8 else 0), h, bevel=0.02, smooth=30), mat=mat, tint=tint, wet=wet, **kw)
            if style != 'square':
                self.collider((0, 0, 0), (s * 0.9, s * 0.9, h), surface='concrete')
            if base:
                for z0, up in ((0, 1), (h, -1)):
                    if style == 'square':
                        self.box((0, 0, 0 if up > 0 else h - 0.2), (s + 0.12, s + 0.12, 0.2), mat=trim_mat, collide=None, bevel=0.02, **o)
                        self.box((0, 0, 0.2 if up > 0 else h - 0.25), (s + 0.05, s + 0.05, 0.05), mat=trim_mat, collide=None, bevel=0.015, **o)
                    else:
                        r = s / 2
                        q = [(r + 0.09, 0), (r + 0.09, 0.12), (r + 0.055, 0.15), (r + 0.07, 0.19), (r + 0.015, 0.24)]
                        q = q if up > 0 else [(a, h - b) for a, b in q[::-1]]
                        self.lathe(q, seg=n, bevel=0.012, mat=trim_mat, **o)

    def stairs(self, loc, width, n, rise=0.17, run=0.29, rot=None, style='solid', mat='concrete', tint=None, nosing='metal_brushed', rails='', rail_style='bars', wet=None, collide='ramp', **kw):
        """Steps climbing away from you (+y) from loc (middle of the first riser). style solid or metal; rails 'l', 'r', 'lr'.
        Top is at n * rise, n * run further on. The collider is a smooth ramp over the nosings."""
        L, H, w = n * run, n * rise, width
        side = lambda pts: np.array(pts, float)
        to_x = np.array([[0, 0, 1, -w / 2], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
        with self.at(loc, rot):
            if style == 'solid':
                pts = [(0, 0), (L, 0), (L, H)] + [p for k in range(n - 1, -1, -1) for p in ((k * run, (k + 1) * rise), (k * run, k * rise))][:-1]
                self.add(G.prism(side(pts), w, bevel=0.01).transformed(to_x), mat=mat, tint=tint, wet=wet, **kw)
            else:
                for x in (-w / 2, w / 2 - 0.05):
                    s = np.array(to_x)
                    s[0, 3] = x
                    slope = 0.26
                    self.add(G.prism(side([(-0.02, 0), (0.12, 0), (L, H - slope), (L, H), (L - run, H), (-0.02, rise)]), 0.05, bevel=0.008).transformed(s), mat='metal_painted', tint=tint or '#1b1d24', wet=wet, **kw)
                for k in range(n):
                    self.box((0, (k + 0.5) * run + 0.01, (k + 1) * rise - 0.035), (w - 0.1, run + 0.02, 0.035), mat='metal_plate', wet=wet, collide=None, bevel=0.006)
            if nosing:
                for k in range(n):
                    self.box((0, k * run + 0.02, (k + 1) * rise - 0.001), (w - (0.06 if style == 'solid' else 0.12), 0.045, 0.007), mat=nosing, collide=None, bevel=0.003, shadow=False, lm=0.5)
            if collide:
                p = [(x, y, z) for x in (-w / 2, w / 2) for y, z in ((-run * 0.98, 0), (L, 0), ((n - 1) * run, H), (L, H))]
                self.hull(p, 'metal' if style == 'metal' else 'concrete')
            for s in rails:
                x = (-1 if s == 'l' else 1) * (w / 2 - 0.05)
                self.railing([(x, 0, rise), (x, L - run, H)], style=rail_style)

    def ramp(self, loc, width, length, height, rot=None, mat='concrete', **kw):
        w, m = width, np.array([[0, 0, 1, -width / 2], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
        return self.add(G.prism([(0, 0), (length, 0), (length, height)], w, bevel=0.01).transformed(m), loc, rot, mat=mat, collide='hull', **kw)

    def railing(self, points, h=1.05, style='bars', mat='metal_brushed', tint=None, post=1.3, r=0.022, collide=True, light=None, **kw):
        """Handrail along floor points. style: bars, cables, glass (breakable), mesh, plain. light = colour for a glowing strip under the rail."""
        p = np.array([G.vec(q) for q in points])
        up = np.array([0, 0, 1.0])
        o = dict(mat=mat, tint=tint, lm=0.45, **kw)
        self.tube(p + up * h, r * 1.25, 10, **o)
        if style in ('bars', 'mesh', 'plain'):
            self.tube(p + up * 0.12, r * 0.7, 6, **o)
        if style == 'cables':
            for z in np.linspace(0.15, h - 0.14, 6):
                self.tube(p + up * z, 0.005, 4, **{**o, 'shadow': False, 'lm': 0.2})
        for a, b in zip(p[:-1], p[1:]):
            d = b - a
            ln = float(np.linalg.norm(d))
            deg = math.degrees(math.atan2(d[1], d[0]))
            k = max(1, round(ln / post))
            for i in range(k + 1):
                q = a + d * i / k
                self.box(q, (0.045, 0.045, h - r), deg, collide=None, bevel=0.006, **o)
                self.box(q, (0.12, 0.12, 0.014), deg, collide=None, bevel=0.004, **{**o, 'lm': 0.3})
            if style == 'bars':
                m = max(2, round(ln / 0.13))
                for i in range(1, m):
                    q = a + d * i / m
                    self.tube([q + up * 0.12, q + up * (h - 0.01)], 0.0075, 5, caps=False, **{**o, 'lm': 0.25})
            if style == 'glass':
                for i in range(k):
                    q0, q1 = a + d * (i + 0.04) / k, a + d * (i + 0.96) / k
                    self.glass((q0 + q1) / 2 + up * 0.1, ln / k * 0.92, h - 0.2, deg, 'rail')
            if collide:
                flat = math.hypot(d[0], d[1])
                if abs(d[2]) < 0.05:
                    self.collider((a + b) / 2, (flat + 0.05, 0.06, h), deg, 'metal')
                else:
                    n = np.array([-d[1], d[0], 0]) / max(flat, 1e-6) * 0.03
                    self.hull([q + s + up * z for q in (a, b) for s in (n, -n) for z in (0, h)], 'metal')
            if light is not None:
                self.neon_tube([a + up * (h - 0.05), b + up * (h - 0.05)], light, r=0.006, intensity=7, light=0.35, back=False)

    def beam(self, a, b, w=0.2, h=0.3, mat='metal_painted', tint='#1c1e26', style='h', **kw):
        """Girder between two points, top at the line. style h, box or c."""
        t = min(w, h) * 0.12
        sh = {'h': [(-w / 2, -h), (w / 2, -h), (w / 2, -h + t), (t / 2, -h + t), (t / 2, -t), (w / 2, -t), (w / 2, 0), (-w / 2, 0), (-w / 2, -t), (-t / 2, -t), (-t / 2, -h + t), (-w / 2, -h + t)],
              'box': [(-w / 2, -h), (w / 2, -h), (w / 2, 0), (-w / 2, 0)],
              'c': [(-w / 2, -h), (w / 2, -h), (w / 2, -h + t), (-w / 2 + t, -h + t), (-w / 2 + t, -t), (w / 2, -t), (w / 2, 0), (-w / 2, 0)]}[style]
        kw.setdefault('lm', 0.6)
        return self.sweep(sh, [a, b], 0.006, mat=mat, tint=tint, up=(0, 0, 1), **kw)

    def truss(self, a, b, size=0.3, r=0.022, mat='metal_brushed', tint=None, **kw):
        """Lighting truss: four chords and diagonals."""
        a, b = G.vec(a), G.vec(b)
        d = G.unit(b - a)
        s = G.unit(np.cross(d, (0, 0, 1.0)) if abs(d[2]) < 0.9 else np.cross(d, (1.0, 0, 0)))
        u = np.cross(s, d)
        o = dict(mat=mat, tint=tint, lm=0.3, **kw)
        cs = [(s * i + u * j) * size / 2 for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for c in cs:
            self.tube([a + c, b + c], r, 6, **o)
        n = max(1, round(np.linalg.norm(b - a) / size))
        for i in range(n):
            p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            for k in range(4):
                c0, c1 = cs[k], cs[(k + 1) % 4]
                self.tube([p + c0, q + c1] if i % 2 else [p + c1, q + c0], r * 0.5, 4, caps=False, **{**o, 'shadow': False})

    # ------------------------------------------------------------ pipes and cables
    def pipe(self, points, r=0.05, mat='metal_painted', tint='#3a3f4a', elbow=None, clips=1.6, flanges=True, seg=10, **kw):
        """Service pipe with rounded elbows, flanges and wall clips."""
        p = np.array([G.vec(q) for q in points])
        kw.setdefault('lm', 0.6)
        self.tube(p, r, seg, elbow=elbow or r * 2.2, mat=mat, tint=tint, **kw)
        o = {**kw, 'lm': 0.3}
        for a, b in zip(p[:-1], p[1:]):
            d = b - a
            ln = float(np.linalg.norm(d))
            u = d / max(ln, 1e-6)
            for i in range(1, int(ln / clips) + 1) if clips else ():
                c = a + d * i / (int(ln / clips) + 1)
                self.tube([c - u * 0.018, c + u * 0.018], r * 1.18, seg, mat='metal_brushed', **o)
        if flanges:
            for e, f in ((p[0], p[1]), (p[-1], p[-2])):
                u = G.unit(f - e)
                self.tube([e, e + u * 0.025], r * 1.7, seg, mat=mat, tint=tint, **o)
                self.tube([e + u * 0.025, e + u * 0.05], r * 1.3, seg, mat='metal_brushed', **o)

    def cable(self, a, b, sag=0.25, r=0.011, mat='rubber', seg=5, n=10, **kw):
        kw = {'shadow': False, 'lm': 0.25, **kw}
        return self.add(G.tube(G.hang(a, b, sag, n), r, seg, caps=False), mat=mat, **kw)

    def cables(self, a, b, n=4, spread=0.18, sag=0.35, **kw):
        """An untidy bunch of cables between two points."""
        a, b, u = G.vec(a), G.vec(b), self.rng.uniform
        for _ in range(n):
            j = lambda: np.array([u(-spread, spread), u(-spread, spread) * 0.4, u(-spread, spread) * 0.6])
            self.cable(a + j(), b + j(), sag * u(0.4, 1.5), u(0.006, 0.016), **kw)

    def conduit(self, points, r=0.014, boxes=True, mat='metal_brushed', **kw):
        """Thin electrical pipe with junction boxes at its corners. Points lie on the wall; the pipe stands 2 cm off it (towards -y)."""
        p = np.array([G.vec(q) for q in points]) + (0, -0.022, 0)
        self.tube(p, r, 6, elbow=0.05, mat=mat, **{'lm': 0.3, 'shadow': False, **kw})
        for q in (p[0], p[-1]) if boxes else ():
            self.box(q + (0, -0.01, -0.05), (0.09, 0.05, 0.1), mat='metal_painted', tint='#5a5f68', collide=None, bevel=0.006, lm=0.3)

    def duct(self, points, w=0.4, h=0.3, mat='corrugated', tint=None, step=1.1, **kw):
        """Square air duct with flanges."""
        p = np.array([G.vec(q) for q in points])
        kw.setdefault('lm', 0.6)
        self.sweep(G.rect(w, h), p, 0.012, mat=mat, tint=tint, up=(0, 0, 1), **kw)
        for a, b in zip(p[:-1], p[1:]):
            d = b - a
            ln = float(np.linalg.norm(d))
            u = d / ln
            for i in range(int(ln / step) + 1):
                c = a + u * (0.05 + i * step)
                if i * step + 0.1 < ln:
                    self.sweep(G.rect(w + 0.05, h + 0.05), [c, c + u * 0.035], 0.006, mat='metal_brushed', up=(0, 0, 1), lm=0.3)

    # ------------------------------------------------------------ openings
    def shutter(self, loc, w, h, rot=None, open=0.0, mat='corrugated', tint='#6b7480', box_tint='#23262e', slat=0.085, collide=True, wet=None, **kw):
        """Roller shutter hanging in front of the wall. open 0..1 rolls it up."""
        with self.at(loc, rot):
            z0 = open * h
            n = max(1, round((h - z0) / slat))
            s = (h - z0) / n
            pts = []
            for i in range(n):
                z = z0 + i * s
                pts += [(-0.035, z), (-0.055, z + s * 0.3), (-0.055, z + s * 0.62), (-0.035, z + s * 0.92)]
            shape = [(-0.02, z0), *pts[::1], (-0.035, h), (-0.02, h)]
            m = np.array([[0, 0, 1, -w / 2], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
            self.add(G.prism(shape, w, bevel=0, smooth=60, caps='both').transformed(m), mat=mat, tint=tint, wet=wet, **kw)
            self.box((0, -0.05, z0 - 0.0), (w, 0.06, 0.07), mat='metal_brushed', collide=None, lm=0.5)
            for x in (-w / 2 - 0.035, w / 2 + 0.035):
                self.box((x, -0.045, 0), (0.07, 0.09, h + 0.02), mat='metal_painted', tint=box_tint, wet=wet, collide=None, lm=0.6)
            self.box((0, -0.15, h), (w + 0.16, 0.3, 0.32), mat='metal_painted', tint=box_tint, wet=wet, collide=None, bevel=0.02)
            self.box((0, -0.305, h + 0.03), (w + 0.1, 0.012, 0.22), mat='metal_painted', tint=box_tint, collide=None, bevel=0.004, lm=0.4)
            if collide and h - z0 > 0.1:
                self.collider((0, -0.03, z0), (w, 0.08, h - z0), surface='metal')

    def window(self, loc, w, h, rot=None, cols=2, rows=1, glass='dark', frame=0.055, depth=0.1, mat='metal_painted', tint='#1a1c22', sill=True, glow='warm', intensity=1.6, light=None, group=None, region=None, collide=None):
        """Framed window; loc = middle of its lower edge. glass: dark (black mirror-like), lit (glowing room), break (shatters), fixed (clear), None.
        In a wall opening put it at the hole's frame; on a solid wall it stands `depth` proud."""
        with self.at(loc, rot):
            o = dict(mat=mat, tint=tint, collide=None, bevel=0.008, lm=0.6)
            y = -depth / 2
            for z in (0, h - frame):
                self.box((0, y, z), (w, depth, frame), **o)
            for x in (-w / 2 + frame / 2, w / 2 - frame / 2):
                self.box((x, y, frame), (frame, depth, h - 2 * frame), **o)
            thin = frame * 0.6
            for i in range(1, cols):
                self.box((-w / 2 + w * i / cols, y, frame), (thin, depth * 0.7, h - 2 * frame), **o)
            for i in range(1, rows):
                self.box((0, y, h * i / rows - thin / 2), (w - 2 * frame, depth * 0.7, thin), **o)
            if sill:
                self.box((0, -depth * 0.8 - 0.02, -0.045), (w + 0.14, depth * 1.6, 0.045), mat='concrete', collide=None, bevel=0.01, lm=0.6)
            iw, ih = w - 2 * frame, h - 2 * frame
            if glass == 'dark':
                self.box((0, y + 0.02, frame), (iw, 0.012, ih), mat='marble_black', tint=(0.3, 0.32, 0.4), collide=None, bevel=0, lm=0.5)
            elif glass == 'lit':
                if region:
                    self.screen(region, (0, y + 0.03, h / 2), iw, ih, intensity=intensity, col=glow, light=light, group=group, frame=0, tint_light=glow)
                else:
                    self.glow_panel((0, y + 0.03, h / 2), iw, ih, col=glow, intensity=intensity, light=light, group=group)
            elif glass == 'break':
                for i in range(cols):
                    self.glass((-w / 2 + w * (i + 0.5) / cols, y, frame), iw / cols - thin * 0.5, ih)
            elif glass == 'fixed':
                self.glass_fixed((0, y, frame), iw, ih)
            if collide:
                self.collider((0, y, 0), (w, depth, h), surface='glass')

    def door(self, loc, w=1.1, h=2.2, rot=None, mat='metal_painted', tint='#2b3038', frame_tint='#14151a', style='steel', collide=True, window=False, lamp=None, group=None):
        """Closed door on a wall. style: steel, panel, wood, slats. lamp = colour of a small light above it."""
        with self.at(loc, rot):
            f = 0.09
            o = dict(mat='metal_painted', tint=frame_tint, collide=None, bevel=0.01, lm=0.6)
            for x in (-w / 2 - f / 2, w / 2 + f / 2):
                self.box((x, -0.06, 0), (f, 0.12, h), **o)
            self.box((0, -0.06, h), (w + 2 * f, 0.12, f), **o)
            self.box((0, -0.03, 0.01), (w - 0.012, 0.05, h - 0.015), mat='wood_dark' if style == 'wood' else mat, tint=None if style == 'wood' else tint, collide=None, bevel=0.006)
            q = dict(mat='wood_dark' if style == 'wood' else mat, tint=None if style == 'wood' else tint, collide=None, bevel=0.008, lm=0.6)
            if style in ('panel', 'wood'):
                for z, ph in ((0.18, h * 0.34), (0.18 + h * 0.42, h * 0.42)):
                    self.box((0, -0.06, z), (w * 0.72, 0.014, ph), **q)
            elif style == 'slats':
                for i in range(12):
                    self.box((0, -0.062, 0.2 + i * (h - 0.45) / 12), (w * 0.8, 0.02, (h - 0.45) / 12 * 0.6), **q)
            else:
                self.box((0, -0.058, 0.06), (w * 0.88, 0.006, 0.28), mat='metal_plate', collide=None, bevel=0.002, lm=0.5)
                for z in (0.55, h - 0.35):
                    self.box((0, -0.058, z), (w * 0.86, 0.012, 0.05), **q)
            if window:
                self.box((w * 0.2, -0.06, h * 0.62), (0.2, 0.012, 0.5), mat='marble_black', collide=None, bevel=0.004, lm=0.4)
            self.box((-w / 2 + 0.1, -0.075, 1.0), (0.045, 0.02, 0.2), mat='metal_brushed', collide=None, bevel=0.006, shadow=False, lm=0.3)
            self.tube([(-w / 2 + 0.1, -0.075, 1.12), (-w / 2 + 0.1, -0.12, 1.12), (-w / 2 + 0.24, -0.12, 1.12)], 0.011, 6, elbow=0.02, mat='metal_brushed', shadow=False, lm=0.2)
            if collide:
                self.collider((0, -0.03, 0), (w, 0.06, h), surface='metal')
            if lamp is not None:
                self.lamp('bulkhead', (0, 0, h + 0.3), col=lamp, group=group)

    def awning(self, loc, w, depth=1.1, drop=0.35, rot=None, stripes=('#8a1d2c', '#d9cdb8'), stripe=0.3, valance=0.16, mat='velvet', wet=0.3):
        """Striped canvas over a shop front; loc = middle of the edge fixed to the wall."""
        with self.at(loc, rot):
            n = max(1, round(w / stripe))
            for i in range(n):
                x0, x1 = -w / 2 + w * i / n, -w / 2 + w * (i + 1) / n
                sag = lambda u, v: (x0 + (x1 - x0) * u, -depth * v, -drop * v - 0.035 * math.sin(math.pi * v))
                self.sheet(sag, 1, 5, 0.006, mat=mat, tint=stripes[i % len(stripes)], wet=wet, lm=0.7)
                self.sheet(lambda u, v: (x0 + (x1 - x0) * u, -depth - 0.012 * v, -drop - v * valance * (0.72 + 0.28 * math.sin(math.pi * u))), 4, 1, 0.005, mat=mat, tint=stripes[i % len(stripes)], wet=wet, lm=0.5)
            self.tube([(-w / 2, -depth, -drop), (w / 2, -depth, -drop)], 0.016, 6, mat='metal_brushed')
            self.box((0, -0.04, -0.03), (w + 0.04, 0.08, 0.08), mat='metal_painted', tint='#22242c', collide=None, lm=0.5)
            for x in (-w / 2 + 0.05, w / 2 - 0.05):
                self.tube([(x, 0, -drop - 0.25), (x, -depth + 0.03, -drop)], 0.011, 5, mat='metal_brushed', lm=0.3)

    def curtain(self, loc, w, h, rot=None, folds=None, depth=0.09, mat='velvet', tint='#7a1230', rail=True, gather=0.0):
        """Hanging cloth, loc = middle of its foot. gather 0..1 pulls it in at two thirds height."""
        k = folds or max(3, round(w / 0.22))
        ph = [self.rng.uniform(-0.6, 0.6) for _ in range(k + 1)]

        def fn(u, v):
            pull = 1 - gather * math.exp(-((v - 0.42) / 0.16) ** 2)
            i = min(int(u * k), k - 1)
            p = ph[i] + (ph[i + 1] - ph[i]) * (u * k - i)
            return ((u - 0.5) * w * pull, depth * math.sin(u * k * 2 * math.pi + p * (1 - v)) * (0.45 + 0.55 * (1 - v)) * pull, v * h)

        with self.at(loc, rot):
            self.sheet(fn, k * 8, 8 if gather else 3, 0.004, mat=mat, tint=tint, lm=0.8)
            if rail:
                self.tube([(-w / 2 - 0.08, 0, h + 0.02), (w / 2 + 0.08, 0, h + 0.02)], 0.018, 8, mat='brass')

    # ------------------------------------------------------------ things on walls and roofs
    def vent(self, loc, w=0.5, h=0.35, rot=None, mat='metal_painted', tint='#4a4f59', **kw):
        """Louvred grille; loc = its centre."""
        with self.at(loc, rot):
            f, o = 0.03, dict(mat=mat, tint=tint, collide=None, bevel=0.005, lm=0.5, **kw)
            self.box((0, -0.004, -h / 2), (w - f, 0.008, h - f), mat='rubber', collide=None, bevel=0, lm=0.2)
            for z in (-h / 2, h / 2 - f):
                self.box((0, -0.025, z), (w, 0.05, f), **o)
            for x in (-w / 2 + f / 2, w / 2 - f / 2):
                self.box((x, -0.025, -h / 2), (f, 0.05, h), **o)
            n = max(2, round((h - 2 * f) / 0.05))
            for i in range(n):
                z = -h / 2 + f + (h - 2 * f) * (i + 0.5) / n
                self.add(G.box((w - 2 * f, 0.045, 0.007), 0.002), (0, -0.024, z), (35, 0, 0), mat=mat, tint=tint, shadow=False, lm=0.3)

    def fan(self, loc, r=0.3, rot=None, mat='metal_painted', tint='#2c2f37', blades=5):
        """Extractor fan in a round housing; loc = its centre on the wall."""
        with self.at(loc, rot):
            with self.at((0, 0, 0), (90, 0, 0)):
                self.lathe([(r * 0.98, 0), (r * 1.12, 0), (r * 1.12, 0.12), (r, 0.12), (r, 0.01)], seg=22, bevel=0.008, mat=mat, tint=tint)
                self.cylinder((0, 0, 0.0), r, 0.012, seg=22, bevel=0, mat='rubber', lm=0.3)
                self.cylinder((0, 0, 0.03), r * 0.22, 0.06, seg=12, mat=mat, tint=tint, lm=0.3)
                for i in range(blades):
                    with self.at((0, 0, 0.06), i * 360 / blades + 11):
                        self.add(G.box((r * 0.74, r * 0.42, 0.006), 0.002), (r * 0.57, 0, 0), (24, 0, 0), mat='metal_brushed', shadow=False, lm=0.3)
                for q in (0.35, 0.68, 0.97):
                    self.tube([(math.cos(a) * r * q, math.sin(a) * r * q, 0.115) for a in np.linspace(0, 2 * math.pi, 20, endpoint=False)], 0.004, 4, closed=True, mat='metal_brushed', shadow=False, lm=0.2)
                for a in (0, 60, 120):
                    c, s = math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r
                    self.tube([(-c, -s, 0.118), (c, s, 0.118)], 0.004, 4, mat='metal_brushed', shadow=False, lm=0.2)

    def ac_unit(self, loc, rot=None, w=0.85, h=0.6, d=0.34, tint='#9aa0a4', bracket=True, wet=0.4, pipe=1.2):
        """Air-conditioner outdoor unit; loc = middle of its underside at the wall. pipe = length of the hose running down."""
        with self.at(loc, rot):
            o = dict(mat='metal_painted', tint=tint, wet=wet)
            self.box((0, -d / 2 - 0.08, 0), (w, d, h), bevel=0.022, **o)
            self.box((0, -d / 2 - 0.08, h), (w + 0.03, d + 0.03, 0.02), bevel=0.006, collide=None, **o)
            with self.at((-w * 0.14, -d - 0.082, h * 0.5)):
                with self.at((0, 0, 0), (90, 0, 0)):
                    r = min(w * 0.32, h * 0.42)
                    self.lathe([(r * 1.05, 0), (r * 1.05, 0.014), (r * 0.96, 0.014), (r * 0.96, 0)], seg=20, bevel=0.004, mat='metal_painted', tint=tint, lm=0.4)
                    self.cylinder((0, 0, 0), r * 0.97, 0.003, seg=20, bevel=0, mat='rubber', lm=0.3)
                    for i in range(4):
                        self.add(G.box((r * 0.8, r * 0.4, 0.004), 0.001), (0, 0, 0.004), (0, 0, i * 45), mat='metal_painted', tint='#3a3d44', shadow=False, lm=0.2)
                    for i in range(7):
                        x = (i - 3) * r * 0.3
                        y = math.sqrt(max(r * r - x * x, 0))
                        self.tube([(x, -y, 0.016), (x, y, 0.016)], 0.0035, 4, mat='metal_painted', tint=tint, shadow=False, lm=0.2)
            for i in range(6):
                self.box((w * 0.34, -d - 0.084, h * (0.2 + i * 0.1)), (w * 0.2, 0.008, 0.02), mat='rubber', collide=None, bevel=0, shadow=False, lm=0.2)
            if bracket:
                for x in (-w * 0.36, w * 0.36):
                    self.tube([(x, 0, -0.32), (x, -d * 0.9, -0.02)], 0.014, 5, mat='metal_brushed', lm=0.3)
                    self.box((x, -d / 2 - 0.05, -0.035), (0.045, d + 0.1, 0.035), mat='metal_brushed', collide=None, bevel=0.005, lm=0.3)
            if pipe:
                self.tube([(w / 2, -0.16, h * 0.3), (w / 2 + 0.09, -0.16, h * 0.3), (w / 2 + 0.09, -0.04, h * 0.1), (w / 2 + 0.09, -0.04, -pipe)], 0.02, 7, elbow=0.05, mat='rubber', tint='#c8c8c4', shadow=False, lm=0.4)

    def fuse_box(self, loc, w=0.4, h=0.6, d=0.16, rot=None, tint='#4c545c', cables=3):
        """Electrical cabinet; loc = its centre on the wall."""
        with self.at(loc, rot):
            self.box((0, -d / 2, -h / 2), (w, d, h), mat='metal_painted', tint=tint, bevel=0.012)
            self.box((0, -d - 0.004, -h / 2 + 0.03), (w - 0.06, 0.012, h - 0.06), mat='metal_painted', tint=tint, collide=None, bevel=0.005, lm=0.5)
            self.box((w * 0.3, -d - 0.016, -0.04), (0.03, 0.02, 0.09), mat='metal_brushed', collide=None, bevel=0.004, shadow=False, lm=0.2)
            for i in range(cables):
                x = (i - (cables - 1) / 2) * 0.08
                self.tube([(x, -d * 0.5, h / 2), (x, -d * 0.5, h / 2 + 0.12), (x, -0.02, h / 2 + 0.2), (x, -0.02, h / 2 + 0.8)], 0.012, 6, elbow=0.04, mat='rubber', shadow=False, lm=0.2)

    def ladder(self, loc, h, rot=None, w=0.42, off=0.16, mat='metal_painted', tint='#b8a02a'):
        with self.at(loc, rot):
            for x in (-w / 2, w / 2):
                self.tube([(x, -off, 0), (x, -off, h)], 0.02, 6, mat=mat, tint=tint)
                for z in np.arange(0.4, h, 1.6):
                    self.tube([(x, -off, z), (x, 0, z)], 0.012, 5, mat=mat, tint=tint, lm=0.2)
            for z in np.arange(0.3, h - 0.05, 0.3):
                self.tube([(-w / 2, -off, z), (w / 2, -off, z)], 0.012, 5, caps=False, mat=mat, tint=tint, lm=0.2)

    def bolts(self, a, b, n, rot=None, r=0.016, mat='metal_brushed'):
        """A row of bolt heads facing -y between two points."""
        a, b = G.vec(a), G.vec(b)
        for i in range(n):
            with self.at(a + (b - a) * (i / max(n - 1, 1)), rot):
                self.cylinder((0, 0, 0), r, r * 0.8, (90, 0, 0), seg=6, bevel=r * 0.2, mat=mat, shadow=False, lm=0.15)

    def panels(self, loc, w, h, rot=None, cols=3, rows=2, gap=0.02, t=0.03, mat='concrete_panel', tint=None, vary=0.08, bolts=False, wet=None, seed=None, uv='own', **kw):
        """Cladding: a grid of bevelled plates on a wall, loc = middle of its foot."""
        with self.at(loc, rot):
            pw, ph = w / cols, h / rows
            for i in range(cols):
                for j in range(rows):
                    x, z = -w / 2 + pw * (i + 0.5), ph * j
                    self.box((x, -t / 2, z + gap / 2), (pw - gap, t, ph - gap), mat=mat, tint=tint, vary=vary, wet=wet, collide=None, uv=uv, bevel=min(0.012, t * 0.4), **kw)
                    if bolts:
                        for sx in (-1, 1):
                            for sz in (0.07, ph - 0.07):
                                self.cylinder((x + sx * (pw / 2 - 0.07), -t, z + sz), 0.014, 0.01, (90, 0, 0), seg=6, bevel=0.003, mat='metal_brushed', shadow=False, lm=0.15)

    def greeble(self, loc, w, h, rot=None, density=1.0, seed=None, depth=0.12, palette=('metal_painted', 'metal_plate', 'corrugated'), tint='#2a2e37', wet=None):
        """Random plates, boxes, vents and conduits on a wall area; loc = its middle foot. Same seed, same result."""
        old = self.rng
        self.rng = type(old)(seed if seed is not None else old.random())
        u, pick = self.rng.uniform, self.rng.choice
        with self.at(loc, rot):
            for _ in range(int(w * h * 1.6 * density)):
                a, b = u(0.15, min(0.9, w * 0.5)), u(0.12, min(0.7, h * 0.5))
                x, z, d = u(-w / 2 + a / 2, w / 2 - a / 2), u(0, h - b), u(0.02, depth)
                self.box((x, -d / 2, z), (a, d, b), mat=pick(palette), tint=tint, vary=0.25, wet=wet, collide=None, bevel=0.01, lm=0.5, uv='own')
                if a > 0.3 and b > 0.25 and u(0, 1) < 0.5:
                    if u(0, 1) < 0.5:
                        self.vent((x, -d, z + b / 2), a * 0.7, b * 0.7, tint=tint)
                    else:
                        self.bolts((x - a / 2 + 0.04, -d, z + b - 0.04), (x + a / 2 - 0.04, -d, z + b - 0.04), 4, r=0.01)
            for _ in range(int(w * density) + 1):
                x0, x1, z0, z1 = u(-w / 2, w / 2), u(-w / 2, w / 2), u(0.1, h), u(0.1, h)
                self.conduit([(x0, -0.02, z0), (x0, -0.02, z1), (x1, -0.02, z1)], u(0.008, 0.018))
        self.rng = old

    # ------------------------------------------------------------ on the ground
    def barrier(self, loc, w, h=1.1, t=0.3, rot=None, mat='concrete', tint=None, cap='metal_brushed', wet=0.4, cover=True, stripe=None, **kw):
        """Low wall to hide behind, with a cap, a foot and cover points on both sides. stripe = colour of a glowing line under the cap."""
        with self.at(loc, rot):
            self.box((0, 0, 0), (w, t, h - 0.05), mat=mat, tint=tint, wet=wet, bevel=0.02, collide=None, grime=0.3, **kw)
            self.box((0, 0, h - 0.05), (w + 0.05, t + 0.06, 0.05), mat=cap, collide=None, bevel=0.012)
            self.box((0, 0, 0), (w + 0.03, t + 0.05, 0.1), mat='metal_painted', tint='#17181d', collide=None, bevel=0.012, wet=wet, lm=0.7)
            self.collider((0, 0, 0), (w + 0.03, t + 0.05, h), surface='concrete')
            n = max(1, round(w / 2.4))
            if n > 1:
                for i in range(1, n):
                    self.box((-w / 2 + w * i / n, 0, 0.1), (0.05, t + 0.03, h - 0.15), mat='metal_painted', tint='#17181d', collide=None, bevel=0.008, lm=0.5)
            if stripe:
                for s in (-1, 1):
                    self.neon_tube([(-w / 2 + 0.08, s * (t / 2 + 0.012), h - 0.075), (w / 2 - 0.08, s * (t / 2 + 0.012), h - 0.075)], stripe, r=0.007, intensity=8, light=0.35, back=False)
            if cover:
                for i in range(n):
                    x = -w / 2 + w * (i + 0.5) / n
                    for s in (-1, 1):
                        self.cover((x, s * (t / 2 + 0.38), 0), (x, -s * 5), 'low' if h < 1.5 else 'high')

    def counter(self, loc, w, d=0.62, h=1.05, rot=None, mat='wood_dark', tint=None, top='marble_black', top_tint=None, kick=True, light=None, group=None, panels=True, cover=True):
        """Bar or shop counter; the customer side faces -y. light = colour of a hidden strip under the top."""
        with self.at(loc, rot):
            self.box((0, 0, 0.1), (w, d - 0.1, h - 0.15), mat=mat, tint=tint, bevel=0.01, collide=None)
            self.box((0, 0.02, 0), (w - 0.06, d - 0.2, 0.1), mat='rubber', collide=None)
            self.box((0, -0.03, h - 0.05), (w + 0.08, d + 0.1, 0.05), mat=top, tint=top_tint, collide=None, bevel=0.014)
            if panels:
                n = max(2, round(w / 0.7))
                for i in range(n):
                    self.box((-w / 2 + w * (i + 0.5) / n, -d / 2 + 0.04, 0.17), (w / n - 0.07, 0.024, h - 0.32), mat=mat, tint=tint, vary=0.1, uv='own', collide=None, bevel=0.01)
            if kick:
                self.tube([(-w / 2 + 0.03, -d / 2 - 0.1, 0.18), (w / 2 - 0.03, -d / 2 - 0.1, 0.18)], 0.022, 8, mat='brass')
                for i in range(max(2, round(w / 1.2)) + 1):
                    x = -w / 2 + 0.1 + (w - 0.2) * i / max(2, round(w / 1.2))
                    self.tube([(x, -d / 2 + 0.04, 0.18), (x, -d / 2 - 0.1, 0.18)], 0.012, 6, mat='brass', lm=0.2)
            self.collider((0, -0.02, 0), (w + 0.04, d + 0.04, h), surface='wood')
            if light is not None:
                self.neon_tube([(-w / 2 + 0.05, -d / 2 + 0.015, h - 0.075), (w / 2 - 0.05, -d / 2 + 0.015, h - 0.075)], light, r=0.008, intensity=9, light=0.7, back=False, group=group)
            if cover:
                n = max(1, round(w / 2.2))
                for i in range(n):
                    x = -w / 2 + w * (i + 0.5) / n
                    self.cover((x, d / 2 + 0.42, 0), (x, -5))
                    self.cover((x, -d / 2 - 0.5, 0), (x, 5))

    def shelf(self, loc, w, h, d=0.32, rows=4, rot=None, mat='wood_dark', tint=None, back=True, light=None, bottles=0, group=None):
        """Wall shelving, loc = middle of its foot. light = colour of strips under each board; bottles = how full (0..1) of glassware."""
        with self.at(loc, rot):
            o = dict(mat=mat, tint=tint, collide=None, bevel=0.006, lm=0.7)
            for x in (-w / 2, w / 2):
                self.box((x, -d / 2, 0), (0.035, d, h), **o)
            if back:
                self.box((0, -0.01, 0), (w, 0.02, h), **o)
            for i in range(rows + 1):
                z = (h - 0.03) * i / rows
                self.box((0, -d / 2, z), (w, d, 0.03), **o)
                if light is not None and i < rows:
                    self.neon_tube([(-w / 2 + 0.06, -0.035, z + 0.04), (w / 2 - 0.06, -0.035, z + 0.04)], light, r=0.006, intensity=7, light=0.5, back=False, group=group)
                if bottles and i < rows:
                    x = -w / 2 + 0.09
                    while x < w / 2 - 0.08:
                        if self.rng.random() < bottles:
                            self.bottle((x, -d * self.rng.uniform(0.4, 0.75), z + 0.03), min((h / rows) * 0.8, 0.34) * self.rng.uniform(0.75, 1))
                        x += self.rng.uniform(0.085, 0.13)
            self.collider((0, -d / 2, 0), (w + 0.035, d, h), surface='wood')

    def bottle(self, loc, h=0.3, tint=None):
        """Static bottle for shelves (props are the ones that break)."""
        r = h * self.rng.uniform(0.11, 0.15)
        t = tint or self.rng.choice(('#3f6b4a', '#7a4a1c', '#2b3b57', '#6f7f86', '#5c1f2a', '#8a7a3a'))
        self.lathe([(r * 0.9, 0), (r, h * 0.03), (r, h * 0.55), (r * 0.36, h * 0.74), (r * 0.34, h * 0.96), (r * 0.42, h * 0.965), (r * 0.42, h), (0, h)], loc, seg=8, mat='marble_black', tint=np.clip(np.array(_lin(t)) * 6 + 0.1, 0, 1), shadow=False, lm=0.25)

    def bench(self, loc, w=1.8, rot=None, mat='wood_dark', legs='metal_painted'):
        with self.at(loc, rot):
            for i in range(4):
                self.box((0, -0.165 + i * 0.11, 0.42), (w, 0.095, 0.04), mat=mat, vary=0.15, uv='own', collide=None, bevel=0.008)
            for x in (-w / 2 + 0.2, w / 2 - 0.2):
                self.box((x, 0, 0), (0.05, 0.38, 0.42), mat=legs, tint='#1a1b20', collide=None)
            self.collider((0, 0, 0), (w, 0.44, 0.46), surface='wood')

    def planter(self, loc, w=1.2, d=0.5, h=0.5, rot=None, mat='concrete', tint=None, leaves=26, leaf='#1f4a2c'):
        """Trough with spiky leaves."""
        with self.at(loc, rot):
            self.box((0, 0, 0), (w, d, h), mat=mat, tint=tint, bevel=0.02, wet=0.4)
            self.box((0, 0, h - 0.02), (w - 0.08, d - 0.08, 0.025), mat='gravel', tint='#4a3a2c', collide=None, bevel=0)
            u = self.rng.uniform
            for _ in range(leaves):
                x, y, a, ln = u(-w / 2 + 0.08, w / 2 - 0.08), u(-d / 2 + 0.08, d / 2 - 0.08), u(0, 6.28), u(0.3, 0.75)
                lean = u(0.15, 0.7)
                p = [(x + math.cos(a) * lean * ln * t * t, y + math.sin(a) * lean * ln * t * t, h + ln * t * (1 - 0.35 * lean * t)) for t in (0, 0.4, 0.75, 1)]
                self.add(G.sweep([(-0.018, 0), (0, 0.004), (0.018, 0), (0, -0.004)], p, scale=[0.8, 1, 0.7, 0.08], caps=False), mat='plaster', tint=leaf, vary=0.3, shadow=False, lm=0.25)

    def bollard(self, loc, h=0.9, r=0.07, light=None, group=None, tint='#20222a'):
        self.lathe([(r * 1.5, 0), (r * 1.5, 0.03), (r, 0.05), (r, h - 0.05), (r * 0.8, h), (0, h)], loc, seg=16, bevel=0.008, mat='metal_painted', tint=tint, collide='box')
        if light is not None:
            with self.at(loc):
                self._ring_light(r * 1.03, h - 0.17, 0.05, light, 8, 0.8, group)

    def _ring_light(self, r, z, h, col, intensity, light, group):
        self._emit(G.lathe([(r, z), (r, z + h)], 16), col, intensity, group=group)
        self._shine(G.lathe([(r, z), (r, z + h)], 6), col, light, group, 2 * r * h)
        self._level_light('point', (0, 0, z + h / 2), col, light, group, name='ring')

    def grate(self, loc, w=0.8, d=0.5, rot=None, bars=None, mat='metal_brushed', glow=None, group=None):
        """Drain or floor vent set into the ground; glow = coloured light from below."""
        with self.at(loc, rot):
            for y in (-d / 2, d / 2):
                self.box((0, y, -0.02), (w + 0.05, 0.05, 0.028), mat=mat, collide=None, bevel=0.004, shadow=False)
            for x in (-w / 2, w / 2):
                self.box((x, 0, -0.02), (0.05, d, 0.028), mat=mat, collide=None, bevel=0.004, shadow=False)
            n = bars or max(4, round(w / 0.06))
            for i in range(1, n):
                self.box((-w / 2 + w * i / n, 0, -0.018), (0.016, d - 0.04, 0.024), mat=mat, collide=None, bevel=0.003, shadow=False, lm=0.3)
            if glow is not None:
                with self.at((0, 0, 0.001), (-90, 0, 0)):
                    self.glow_panel((0, 0, 0), w - 0.05, d - 0.05, col=glow, intensity=3, group=group)
            else:
                self.box((0, 0, 0.0005), (w - 0.04, d - 0.04, 0.001), mat='rubber', collide=None, bevel=0, shadow=False, lm=0.2)

    # ------------------------------------------------------------ lamps
    def lamp(self, kind, loc, col='warm', light=None, intensity=None, rot=None, drop=0.8, group=None, size=1.0, target=None, glow=True, **kw):
        """Light fittings. loc = where it is fixed.
        pendant   shade on a cable `drop` below a ceiling       lantern  paper lantern, likewise
        tube      fluorescent batten under a ceiling (size = length)         strip   the same on a wall, facing -y
        bulkhead  caged lamp on a wall                 flood    floodlight on a bracket aimed at target      spot  stage can aimed at target
        beacon    warning light standing on loc        street   arm over a road from a pole standing on loc   bulb  naked bulb on a wire"""
        L = lambda d: d if light is None else light
        I = lambda d: d if intensity is None else intensity
        dark = dict(mat='metal_painted', tint=kw.get('tint', '#191b21'), lm=0.5)
        with self.at(loc, rot):
            if kind in ('pendant', 'lantern', 'bulb'):
                self.tube([(0, 0, 0), (0, 0, -drop)], 0.006, 5, caps=False, mat='rubber', shadow=False, lm=0.2)
                self.lathe([(0.05, -0.03), (0.05, 0), (0, 0)], seg=10, mat='rubber', shadow=False, lm=0.2)
            if kind == 'pendant':
                r = 0.2 * size
                self.lathe([(r, -drop - 0.17 * size), (r * 0.92, -drop - 0.1 * size), (r * 0.55, -drop - 0.03 * size), (0.035, -drop), (0.03, -drop + 0.05), (0, -drop + 0.05)], seg=20, bevel=0.003, **dark)
                self.lathe([(0.03, -drop - 0.005), (r * 0.53, -drop - 0.035 * size), (r * 0.9, -drop - 0.103 * size), (r * 0.985, -drop - 0.168 * size)][::-1], seg=20, mat='metal_painted', tint='#e8dcc4', shadow=False, lm=0.4)
                c = (0, 0, -drop - 0.12 * size)
                self._bulb(c, 0.045 * size, col, I(14), group)
                self.spot_light((0, 0, -drop - 0.13 * size), (0, 0, -9), col, L(3.0), 130, group, 0.05 * size, glow)
            elif kind == 'lantern':
                r, h = 0.2 * size, 0.42 * size
                z0 = -drop - h
                prof = [(r * (0.62 + 0.38 * math.sin(math.pi * (0.06 + 0.88 * t))) * (1 + (0.018 if i % 2 else 0)), z0 + h * t) for i, t in enumerate(np.linspace(0, 1, 15))]
                nid = self.new_neon()
                self._emit(G.lathe(prof, 18, 0, 75), col, I(3.2), group=group, neon=nid)
                self._shine(G.lathe([(r * 0.7, z0), (r, z0 + h / 2), (r * 0.7, z0 + h)], 6), col, L(1.4), group, 2 * r * h, nid)
                self._level_light('point', (0, 0, z0 + h / 2), col, L(1.4), group, name='lantern', volumetric=glow, neon=nid)
                for z, s in ((z0 + h, 1), (z0, -1)):
                    self.lathe([(r * 0.66, z - 0.012), (r * 0.66, z + 0.018), (0, z + 0.018)], seg=14, bevel=0.004, mat='wood_dark', lm=0.3)
                self.tube([(0, 0, z0), (0, 0, z0 - 0.16 * size)], 0.012 * size, 5, scale=[1, 0.5], mat='velvet', tint='#8c1c22', shadow=False, lm=0.2)
            elif kind == 'bulb':
                self.lathe([(0.02, -drop - 0.01), (0.022, -drop + 0.05), (0, -drop + 0.05)], seg=8, mat='rubber', shadow=False, lm=0.2)
                self._bulb((0, 0, -drop - 0.045), 0.036, col, I(18), group)
                self.point_light((0, 0, -drop - 0.045), col, L(1.6), group, 0.036, glow)
            elif kind in ('tube', 'strip'):
                ln = 1.2 if size == 1.0 else size
                with self.at((0, 0, 0), (0 if kind == 'strip' else 90, 0, 0)):  # work as if on a wall facing -y
                    self.box((0, -0.025, -0.045), (ln + 0.06, 0.05, 0.09), collide=None, bevel=0.008, mat='metal_painted', tint='#8d929a', lm=0.5)
                    for x in (-ln / 2, ln / 2):
                        self.box((x, -0.065, -0.02), (0.03, 0.05, 0.04), collide=None, bevel=0.005, mat='rubber', lm=0.2)
                    self.neon_tube([(-ln / 2 + 0.02, -0.075, 0), (ln / 2 - 0.02, -0.075, 0)], col, I(10), 0.014, L(1.3), group, kw.get('fx', 'steady'), back=False, glow=glow)
            elif kind == 'bulkhead':
                self.box((0, -0.03, -0.09), (0.26, 0.06, 0.18), collide=None, bevel=0.015, **dark)
                with self.at((0, -0.06, 0), (90, 0, 0)):
                    self._emit(G.lathe([(0.075, 0), (0.07, 0.035), (0.045, 0.06), (0, 0.068)], 14), col, I(9), group=group)
                    for a in (0, 90):
                        self.tube([(math.cos(math.radians(a)) * q, math.sin(math.radians(a)) * q, z) for q, z in ((-0.09, 0), (-0.085, 0.05), (0, 0.082), (0.085, 0.05), (0.09, 0))], 0.005, 5, mat='metal_brushed', shadow=False, lm=0.2)
                self.point_light((0, -0.16, 0), col, L(1.0), group, 0.06, glow)
            elif kind in ('flood', 'spot'):
                t = G.vec(target if target is not None else (0, -3, -2))
                d = G.unit(t - np.array([0, -0.2, 0.0]) if kind == 'flood' else t)
                m = np.eye(4)
                m[:3, :3] = G.frame(d)
                o = np.array([0, -0.2, 0.0]) if kind == 'flood' else np.zeros(3)
                if kind == 'flood':
                    self.tube([(0, 0, 0), (0, -0.2, 0)], 0.018, 6, mat='metal_brushed', lm=0.3)
                    self.box((0, -0.01, -0.06), (0.12, 0.02, 0.12), collide=None, bevel=0.005, **dark)
                m[:3, 3] = o
                with self.at(m):
                    if kind == 'flood':
                        s = 0.17 * size
                        self.add(G.box((s * 2, s * 1.5, 0.1), 0.012), (0, 0, 0.0), **dark)
                        for i in range(6):
                            self.box((-s + s * 2 * (i + 0.5) / 6, 0, -0.085), (0.008, s * 1.3, 0.04), collide=None, bevel=0.002, shadow=False, **{**dark, 'lm': 0.2})
                        with self.at((0, 0, 0.052), (90, 0, 0)):
                            self._emit(_face(s * 1.8, s * 1.3), col, I(16), group=group)
                    else:
                        r = 0.1 * size
                        self.lathe([(r * 0.7, -0.16 * size), (r, -0.12 * size), (r, 0.12 * size), (r * 1.08, 0.13 * size), (r * 1.08, 0.16 * size), (r * 0.94, 0.16 * size), (r * 0.94, 0.1 * size)], seg=16, bevel=0.004, **dark)
                        self.lathe([(0, 0.1 * size), (r * 0.94, 0.1 * size)][::-1], seg=16, mat='rubber', lm=0.2)
                        self._emit(G.lathe([(r * 0.9, 0.102 * size), (0, 0.108 * size)], 16), col, I(18), group=group)
                a = kw.get('angle', 100 if kind == 'flood' else 24)
                self.spot_light(o + d * (0.06 if kind == 'flood' else 0.17 * size), o + d * 4, col, L(10.0 if kind == 'flood' else 16.0), a, group, 0.08, glow)
            elif kind == 'beacon':
                self.lathe([(0.09, 0), (0.09, 0.06), (0.07, 0.08), (0, 0.08)], seg=14, bevel=0.006, **dark)
                self._emit(G.lathe([(0.062, 0.08), (0.062, 0.19), (0.045, 0.225), (0, 0.235)], 14), col, I(12), kw.get('fx', 'pulse'), group)
                self.point_light((0, 0, 0.3), col, L(1.5), group, 0.06, glow)
            elif kind == 'street':
                h, arm = kw.get('h', 4.6), kw.get('arm', 1.3)
                self.lathe([(0.13, 0), (0.13, 0.25), (0.08, 0.32), (0.06, h)], seg=14, bevel=0.01, collide='box', **dark)
                self.tube([(0, 0, h - 0.1), (0, 0, h + 0.25), (0, -arm, h + 0.35)], 0.035, 8, elbow=0.35, **dark)
                self.box((0, -arm - 0.25, h + 0.29), (0.26, 0.62, 0.1), collide=None, bevel=0.02, **dark)
                self.glow_panel((0, -arm - 0.25, h + 0.286), 0.18, 0.5, col=col, intensity=I(14), light=0, group=group, tilt=90)
                self.spot_light((0, -arm - 0.25, h + 0.24), (0, -arm - 0.25, 0), col, L(14.0), 130, group, 0.12, glow)
            else:
                raise ValueError(f'no lamp {kind!r}')

    def _bulb(self, c, r, col, intensity, group):
        self._emit(G.sphere(r, 12).moved(c), col, intensity, group=group)

    def lantern_string(self, a, b, n=5, sag=0.4, col='lantern', size=0.8, light=1.1, group=None, drop=0.12):
        """Paper lanterns on a wire between two points."""
        p = G.hang(a, b, sag, 24)
        self.cable(a, b, sag, 0.008, n=16)
        for i in range(n):
            f = (i + 0.5) / n * 24
            k = int(f)
            q = p[k] + (p[k + 1] - p[k]) * (f - k)
            self.lamp('lantern', q, col, light, size=size * self.rng.uniform(0.9, 1.1), drop=drop, group=group)

    # ------------------------------------------------------------ set pieces
    def tiled_roof(self, a, b, depth, drop, mat='tiles', tint='#1d2230', wet=0.6, row=0.24, ridge=True, soffit=True):
        """One curved slope of pan tiles. a -> b is the upper edge; it falls to the right of travel."""
        a, b = G.vec(a), G.vec(b)
        d = b - a
        ln = float(np.linalg.norm(d))
        u = d / ln
        o = G.unit(np.cross(u, (0, 0, 1.0)))
        n = max(2, round(ln / row))
        path = lambda s: o * depth * s + np.array([0, 0, -drop * (s ** 0.8)])
        half = [(math.cos(t) * row * 0.27, math.sin(t) * row * 0.24) for t in np.linspace(math.pi, 0, 6)]
        ribs = np.array([path(s) for s in np.linspace(0, 1, 6)])
        base = lambda p, q: a + u * (p * ln) + path(q)
        self.sheet(base, 1, 6, 0.05, mat=mat, tint=tint, wet=wet)
        for i in range(n):
            q = a + u * (row * 0.5 + i * (ln - row) / max(n - 1, 1))
            self.add(G.sweep([(-row * 0.27, -0.01), (row * 0.27, -0.01), *half[::-1]], ribs + q + (0, 0, 0.005), smooth=50), mat=mat, tint=tint, wet=wet, vary=0.12, lm=0.6)
        if ridge:
            self.sweep([(-0.09, -0.02), (0.09, -0.02), (0.09, 0.08), (0.05, 0.14), (-0.05, 0.14), (-0.09, 0.08)], [a - u * 0.06, b + u * 0.06], 0.01, mat=mat, tint=tint, wet=wet)
        if soffit:
            self.sweep([(-0.03, -0.12), (0.03, -0.12), (0.03, -0.02), (-0.03, -0.02)], [a + path(1) * 0.97 - (0, 0, 0.02), b + path(1) * 0.97 - (0, 0, 0.02)], 0.006, mat='wood_dark')

    def shrine_gate(self, loc, w=2.6, h=2.9, rot=None, tint='#a8231c', mat='metal_painted'):
        """Two posts, a curved lintel and a tie beam."""
        with self.at(loc, rot):
            for s in (-1, 1):
                self.tube([(s * w / 2, 0, 0.0), (s * (w / 2 - 0.08), 0, h * 0.93)], 0.1, 14, mat=mat, tint=tint, wet=0.3, lm=1)
                self.cylinder((s * w / 2, 0, 0), 0.15, 0.22, mat='rubber', seg=14)
                self.collider((s * (w / 2 - 0.03), 0, 0), (0.22, 0.22, h * 0.9), surface='wood')
            self.box((0, 0, h * 0.72), (w * 1.12, 0.1, 0.16), mat=mat, tint=tint, collide=None)
            top = lambda k: [(x * w * 0.72 * k, 0, h * 0.93 + 0.16 * abs(x) ** 2.4) for x in np.linspace(-1, 1, 13)]
            self.sweep([(-0.08, 0), (0.08, 0), (0.09, 0.14), (-0.09, 0.14)], top(0.97), 0.01, mat=mat, tint=tint, smooth=50)
            self.sweep([(-0.12, 0.14), (0.12, 0.14), (0.14, 0.2), (0, 0.24), (-0.14, 0.2)], top(1.03), 0.008, mat='rubber', smooth=50, wet=0.5)
            self.box((0, 0, h * 0.72 + 0.16), (0.2, 0.08, h * 0.93 - h * 0.72 - 0.14), mat='wood_dark', collide=None)


def _face(w, h):
    from .level import _quad
    return _quad(w, h)


def _lin(c):
    from .mats import color
    return color(c)
