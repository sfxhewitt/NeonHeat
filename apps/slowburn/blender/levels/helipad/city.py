"""Vey City from above: nothing here is lit by the bake. Dark boxes and lamps in four depths of haze, all of it self-coloured,
one draw call for each half of the horizon. Everything stays within 165 m, the game's camera sees 200."""
import math
import random

import numpy as np

from .base import CX, G, L, color, mats, quads

rng = random.Random(4107)
MID = np.array([CX, 14.0])
BOX = np.array([(x, y, z) for x in (-17, 17) for y in (-20, 39) for z in (1.0, 9.0)], float)  # where eyes can be
FOOT = -80.0

WARM, SOFT, COOL = np.array([1.0, 0.60, 0.27]), np.array([1.0, 0.84, 0.60]), np.array([0.58, 0.80, 1.0])
SKIN = np.array([0.30, 0.42, 1.0])  # what a dark wall has left at night: a little sky


class Half:
    """Collects rectangles for one side of the horizon."""

    def __init__(self, name):
        self.name, self.kind = name, {}

    def add(self, q, rgb, it, fx=0, group=None, uv=None):
        self.kind.setdefault((fx, group), []).append((np.asarray(q, float), np.broadcast_to(np.asarray(rgb, float), (4, 3)), np.broadcast_to(np.asarray(it, float), (4,)), uv))

    def flush(self):
        n = 0
        for (fx, group), r in self.kind.items():
            uv = None if r[0][3] is None else np.concatenate([x[3] for x in r])
            quads(np.array([x[0] for x in r]), np.array([x[1] for x in r]), np.array([x[2] for x in r]), fx, group, uv, chunk=f'city_{self.name}')
            n += len(r) * 2
        return n


north, south = Half('n'), Half('s')


def seen(mid, n):
    return ((BOX - mid) @ n).max() > 0.5


class Tower:
    """A box with its own idea of who is still at work. mode: office flats dark grid."""

    def __init__(self, x, y, w, d, top, turn=0.0, mode=None, near=2, foot=FOOT, tone=None, lit=None, crown=None, spine=None, step=None):
        self.half = north if y > 14 else south
        self.near = near  # 0 far .. 3 next door
        self.mode = mode or rng.choice(('office', 'office', 'flats', 'dark', 'grid'))
        self.tone = tone if tone is not None else rng.choice((WARM, SOFT, COOL, COOL))
        self.lit = lit if lit is not None else {'office': 0.52, 'flats': 0.36, 'dark': 0.16, 'grid': 0.62}[self.mode]
        a = math.radians(turn)
        self.u, self.v = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])
        self.c = np.array([x, y, 0.0])
        self.w, self.d, self.top, self.foot = w, d, top, foot
        self.crown, self.spine = crown, spine
        self.body(w, d, foot, top)
        if step:  # a narrower piece on top
            k, h = step
            self.body(w * k, d * k, top, top + h)
            self.top = top + h
            self.w, self.d = w * k, d * k

    def faces(self, w, d):
        for n, u, half, off in ((-self.v, self.u, w, d), (self.v, -self.u, w, d), (self.u, self.v, d, w), (-self.u, -self.v, d, w)):
            yield n, u, half, off / 2

    def body(self, w, d, z0, z1):
        h, near = self.half, self.near
        dim = (0.55, 0.75, 1.0, 1.0)[near] * rng.uniform(0.75, 1.2)
        for n, u, fw, off in self.faces(w, d):
            m = self.c + n * off + np.array([0, 0, (z0 + z1) / 2])
            if not (seen(self.c + n * off + np.array([0, 0, z1]), n) or seen(self.c + n * off + np.array([0, 0, z0]), n)):
                continue
            o = self.c + n * off - u * fw / 2
            side = rng.uniform(0.75, 1.25)
            # walls: a little lighter towards the street, where the light comes from
            cuts = [z for z in (z0, -52.0, -26.0, z1) if z0 <= z <= z1] if z0 < -26 else [z0, z1]
            glow = lambda z: (0.055 + 0.10 * float(np.clip((-18 - z) / 45, 0, 1))) * dim * side
            tint = lambda z: SKIN * (1 - 0.45 * float(np.clip((-18 - z) / 45, 0, 1))) + np.array([0.34, 0.16, 0.22]) * float(np.clip((-18 - z) / 45, 0, 1))
            for a, b in zip(cuts, cuts[1:]):
                h.add([o + (0, 0, a), o + u * fw + (0, 0, a), o + u * fw + (0, 0, b), o + (0, 0, b)], np.array([tint(a), tint(a), tint(b), tint(b)]) * 0.35, np.array([glow(a), glow(a), glow(b), glow(b)]))
            self.windows(n, u, o + n * 0.12, fw, z0, z1)
            if near >= 2:  # an edge that catches the haze
                for s in (0, 1):
                    e = o + n * 0.10 + u * (fw - 0.35) * s
                    h.add([e + (0, 0, max(z0, -45)), e + u * 0.35 + (0, 0, max(z0, -45)), e + u * 0.35 + (0, 0, z1), e + (0, 0, z1)], SKIN * 0.7, 0.10 * dim)
            if self.crown is not None and z1 >= self.top:
                q = o + n * 0.15 + np.array([0, 0, z1 - 1.5])
                h.add([q, q + u * fw, q + u * fw + (0, 0, 0.7), q + (0, 0, 0.7)], self.crown, 4.0 if near < 2 else 3.0)
            if self.spine is not None:
                q = o + n * 0.2 + u * (fw * 0.5 - 0.45)
                ln = z1 - max(z0, -45)
                h.add([q + (0, 0, z1 - ln), q + u * 0.9 + (0, 0, z1 - ln), q + u * 0.9 + (0, 0, z1), q + (0, 0, z1)], self.spine, 2.6, 3, None, np.array([(0, 0), (0, 1), (ln / 26, 1), (ln / 26, 0)], float))
        if z1 < 8:  # roofs we look down on
            a, b = self.u * w / 2, self.v * d / 2
            t = self.c + (0, 0, z1)
            h.add([t - a - b, t + a - b, t + a + b, t - a + b], SKIN * 0.4, 0.045 * dim)
            if near >= 2:
                for _ in range(3):
                    p = t + a * rng.uniform(-0.7, 0.7) + b * rng.uniform(-0.7, 0.7)
                    s, k = rng.uniform(1.2, 2.6), rng.uniform(0.8, 2.2)
                    self.hut(p, s, k)

    def hut(self, p, s, k):
        """A lump of plant on a roof with a bulkhead lamp."""
        for n, u in ((-self.v, self.u), (self.v, -self.u), (self.u, self.v), (-self.u, -self.v)):
            if seen(p, n):
                o = p + n * s / 2 - u * s / 2
                self.half.add([o, o + u * s, o + u * s + (0, 0, k), o + (0, 0, k)], SKIN * 0.4, 0.11)
        if rng.random() < 0.6:
            o = p - self.v * (s / 2 + 0.05) + (0, 0, k * 0.6)
            self.half.add([o, o + self.u * 0.35, o + self.u * 0.35 + (0, 0, 0.3), o + (0, 0, 0.3)], WARM, 5.0)

    def windows(self, n, u, o, fw, z0, z1):
        fh, bay = {3: (2.9, 1.15), 2: (3.0, 1.5), 1: (3.5, 2.2), 0: (4.6, 3.4)}[self.near]
        cols = max(2, int((fw - 1.2) / bay))
        x0 = (fw - cols * bay) / 2
        rows = int((z1 - max(z0, {3: -48, 2: -36, 1: -26, 0: -22}[self.near]) - 2.2) / fh)
        gain = {3: 1.25, 2: 1.7, 1: 2.4, 0: 3.4}[self.near]
        gw, gh = bay * (0.84 if self.mode in ('office', 'grid') else 0.60), fh * (0.52 if self.mode != 'office' else 0.44)
        if self.near >= 2:  # dark glass in every storey: long strips a little lighter than the wall
            for r in range(rows):
                z = z1 - 2.6 - (r + 1) * fh + (fh - gh) / 2
                p = o - n * 0.05 + u * x0 + np.array([0, 0, z])
                w = cols * bay
                self.half.add([p, p + u * w, p + u * w + (0, 0, gh), p + (0, 0, gh)], self.tone * 0.4 + SKIN * 0.3, 0.05 * rng.uniform(0.6, 1.5))
        for r in range(rows):
            z = z1 - 2.6 - (r + 1) * fh + (fh - gh) / 2
            busy = self.lit
            if self.mode == 'office':  # whole floors work late or do not
                busy = rng.choice((0.0, 0.04, 0.12, 0.5, 0.85, 0.95)) * self.lit * 2.2
            run = None
            for c in range(cols + 1):
                on = c < cols and rng.random() < busy
                if on and run is None:
                    run = c
                if run is not None and (not on or self.mode == 'flats' or c - run > 6):
                    e = c if not on else c + 1
                    if e > run:
                        p = o + u * (x0 + run * bay + (bay - gw) / 2) + np.array([0, 0, z])
                        w = (e - run) * bay - (bay - gw)
                        t = self.tone if rng.random() < 0.8 else rng.choice((WARM, SOFT, COOL))
                        k = gain * rng.uniform(0.25, 1.0) ** 1.6
                        self.half.add([p, p + u * w, p + u * w + (0, 0, gh), p + (0, 0, gh)], t * rng.uniform(0.85, 1.0), k * (0.45 if self.mode == 'grid' else 1.0))
                    run = None

    def beacon(self, z=None, s=0.5, col='red'):
        """Aviation light: a little diamond on a stick, pulsing with its own sign-less seed."""
        p = self.c + (0, 0, (z if z is not None else self.top) + 1.2)
        d = G.unit(np.r_[MID, 0] - (*self.c[:2], 0))
        u = np.array([-d[1], d[0], 0])
        self.half.add([p - (0, 0, s), p + u * s, p + (0, 0, s), p - u * s], color(col), 12.0, 2 if rng.random() < 0.6 else 0)
        return self

    def mast(self, h, r=0.35):
        d = G.unit(np.r_[MID, 0] - (*self.c[:2], 0))
        u = np.array([-d[1], d[0], 0])
        p = self.c + (0, 0, self.top)
        self.half.add([p - u * r, p + u * r, p + u * r * 0.3 + (0, 0, h), p - u * r * 0.3 + (0, 0, h)], SKIN * 0.5, 0.12)
        self.top += h
        return self.beacon()

    def mark(self, shape, col, size, z, k=3.2):
        """One of the city's four signs, as big as a block of flats, on the face that looks at us."""
        n, u, fw, off = self.front()
        o = self.c + n * (off + 0.6) + (0, 0, z)
        s = size / 2
        k_ = {'circle': 20, 'triangle': 3, 'square': 4, 'diamond': 4}[shape]
        ph = {'circle': 90, 'triangle': 90, 'square': 45, 'diamond': 90}[shape]
        r1 = s * (1.35 if shape in ('triangle', 'square') else 1.0)
        a = [math.radians(ph + 360 * i / k_) for i in range(k_ + 1)]
        P = lambda r, t: o + u * (-math.cos(t) * r) * -1 + np.array([0, 0, math.sin(t) * r])
        for t0, t1 in zip(a, a[1:]):
            self.half.add([P(r1, t0), P(r1, t1), P(r1 * 0.78, t1), P(r1 * 0.78, t0)], color(col), k)
        return self


    def advert(self, region, w, z, k=2.4):
        """A picture from the signage atlas the size of a tennis court. z = its middle."""
        if region not in mats.atlas()[0]:
            return self
        r = mats.atlas()[0][region]
        h = w * r.get('h', 1) / r.get('w', 1)
        n, u, fw, off = self.front()
        o = self.c + n * (off + 0.7) + np.array([0, 0, z])
        u0, v0, u1, v1 = L.region(region)
        P = lambda a, b, d=0.0: o + u * a + np.array([0, 0, b]) + n * d
        b = w / 2 + 0.45
        t = h / 2 + 0.45
        self.half.add([P(-b, -t, -0.1), P(b, -t, -0.1), P(b, t, -0.1), P(-b, t, -0.1)], SKIN * 0.3, 0.05)
        self.half.add([P(-w / 2, -h / 2), P(w / 2, -h / 2), P(w / 2, h / 2), P(-w / 2, h / 2)], (1, 1, 1), k, 6, None, np.array([(u0, v1), (u1, v1), (u1, v0), (u0, v0)], float))
        return self

    def front(self):
        """The face turned most towards us."""
        to = np.r_[MID, 0] - self.c
        return max(self.faces(self.w, self.d), key=lambda f: float(to @ f[0]))


def polar(deg, dist):
    return MID[0] + dist * math.cos(math.radians(deg)), MID[1] + dist * math.sin(math.radians(deg))


def build():
    taken = []

    def free(x, y, r):
        if abs(x) < 30 + r and -34 - r < y < 66 + r:  # our own two roofs
            return False
        return all(math.hypot(x - a, y - b) > r + c for a, b, c in taken)

    def put(deg, dist, w, d, top, **kw):
        x, y = polar(deg, dist)
        taken.append((x, y, max(w, d) * 0.62))
        return Tower(x, y, w, d, top, **kw)

    # ---- the ones that were placed by hand, for the pictures
    put(136, 57, 17, 20, 33, turn=8, mode='dark', near=3, tone=COOL, lit=0.24, spine=color('cyan')).advert('screen_air', 7.5, 4.0).mast(9)   # left of the ramp view
    put(47, 66, 13, 16, 21, turn=-14, mode='office', near=3, tone=SOFT, crown=color('warm')).advert('sign_capsule', 5.2, 8.5, 2.0).beacon()   # right of it: a pair ...
    put(39, 70, 13, 16, 15, turn=-14, mode='office', near=3, tone=SOFT, crown=color('warm'))                                     # ... with a bridge
    x0, y0 = polar(47, 66)
    x1, y1 = polar(39, 70)
    for z, k in ((3.0, 1.8), (6.6, 2.6)):
        a, b = np.array([x0, y0, z]), np.array([x1, y1, z])
        north.add([a, b, b + (0, 0, 1.6), a + (0, 0, 1.6)][::-1] if np.cross(b - a, (0, 0, 1))[:2] @ (MID - a[:2]) < 0 else [a, b, b + (0, 0, 1.6), a + (0, 0, 1.6)], SOFT, k)
    put(63, 118, 15, 15, 24, turn=20, mode='grid', near=1, tone=COOL, crown=color('cyan')).mast(26)                             # the needle
    put(112, 122, 26, 18, 27, turn=4, mode='office', near=1, tone=COOL).mark('circle', 'magenta', 11, 17)
    put(196, 60, 18, 18, 19, turn=-10, mode='flats', near=3, tone=WARM, step=(0.7, 8)).mast(7)
    put(166, 76, 22, 14, 4, turn=6, mode='office', near=2, tone=COOL).advert('ad_softrain', 16, -1.5)
    put(225, 66, 16, 20, 26, turn=24, mode='grid', near=3, tone=COOL, crown=color('blue')).beacon()
    put(258, 72, 24, 16, 13, turn=-6, mode='office', near=2, tone=SOFT).advert('screen_noticed', 16, 5.0).beacon()
    put(281, 63, 15, 15, 30, turn=10, mode='flats', near=3, tone=WARM, spine=color('magenta')).mast(8)
    put(304, 74, 20, 18, 8, turn=-22, mode='office', near=2, tone=COOL).advert('ad_nightdrive', 15, 3.0)
    put(340, 62, 17, 17, 10, turn=16, mode='flats', near=3, tone=WARM, crown=color('red')).beacon()
    put(8, 68, 20, 15, -2, turn=-4, mode='office', near=2, tone=COOL).beacon()
    put(22, 98, 24, 20, 19, turn=8, mode='grid', near=1, tone=SOFT).advert('screen_lips', 15, 11.0)
    put(182, 92, 20, 16, 14, turn=-4, mode='office', near=1, tone=COOL).mark('diamond', 'cyan', 9, 7)
    put(318, 104, 18, 18, 17, turn=12, mode='flats', near=1, tone=WARM).mark('triangle', 'acid', 8, 9)

    # ---- everybody else
    for layer, count, lo, hi in ((2, 30, 52, 86), (1, 64, 84, 120), (0, 96, 116, 158)):
        for _ in range(count):
            for _ in range(40):
                a, d = rng.uniform(0, 360), rng.uniform(lo, hi)
                w, dp = rng.uniform(11, 22), rng.uniform(11, 22)
                x, y = polar(a, d)
                if free(x, y, max(w, dp) * 0.62):
                    break
            else:
                continue
            top = {2: rng.triangular(-46, 3, -20), 1: rng.triangular(-34, 16, -6), 0: rng.triangular(-22, 34, 2)}[layer]
            t = put(a, d, w, dp, top, turn=rng.choice((0, 0, 8, -12, 24, 45)) + rng.uniform(-3, 3), near=layer,
                    crown=rng.choice((None, None, None, WARM, COOL, color('violet'), color('red'))),
                    step=(rng.uniform(0.5, 0.75), rng.uniform(4, 10)) if rng.random() < 0.3 else None)
            if rng.random() < (0.5 if top > 5 else 0.12):
                t.mast(rng.uniform(3, 12)) if rng.random() < 0.5 else t.beacon()

    # ---- streets: long smears of traffic at the bottom of the haze
    for k in range(-6, 7):
        for along in (0, 1):
            c = np.array([k * 24.0 + 7, 0, FOOT + 1]) if along else np.array([0, k * 24.0 + 9, FOOT + 1])
            u = np.array([0, 1.0, 0]) if along else np.array([1.0, 0, 0])
            s = np.array([1.0, 0, 0]) if along else np.array([0, 1.0, 0])
            for lane, col in ((-3.2, (1.0, 0.50, 0.20)), (3.2, (1.0, 0.16, 0.12))):
                for seg in range(-3, 3):
                    if rng.random() < 0.8:
                        a, b = c + s * lane + u * (seg * 42 + 2), c + s * lane + u * (seg * 42 + 40)
                        q = [a - s * 2.4, b - s * 2.4, b + s * 2.4, a + s * 2.4]
                        if np.cross(np.subtract(q[1], q[0]), np.subtract(q[3], q[0]))[2] < 0:
                            q = q[::-1]
                        (north if (a + b)[1] / 2 > 14 else south).add(q, col, rng.uniform(5, 12))

    # ---- people going home over the traffic: strings of lamps, lit in turn
    for half, a, b, n, z in ((north, (-118, 92), (96, 104), 60, -7.0), (south, (74, 62), (88, -78), 40, -16.0), (south, (-92, 48), (-70, -92), 40, -11.0)):
        a, b = np.array([*a, z], float), np.array([*b, z + 7], float)
        u = G.unit(b - a)
        for i in range(n):
            p = a + (b - a) * (i / n) + np.array([0, 0, 2.2 * math.sin(i * 0.21)])
            q = [p, p + u * 1.5, p + u * 1.5 + (0, 0, 0.5), p + (0, 0, 0.5)]
            if np.cross(u, (0, 0, 1))[:2] @ (MID - p[:2]) < 0:
                q = [q[1], q[0], q[3], q[2]]
            half.add(q, WARM if i % 3 else color('red'), 6.0, 3, None, np.array([(i * 0.21, 0), (i * 0.21, 1), (i * 0.21, 1), (i * 0.21, 0)]))
    return north.flush() + south.flush()
