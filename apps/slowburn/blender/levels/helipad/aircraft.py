"""LIFT 7: an executive lifter of our own. A squat black pebble with a wrap-round glasshouse, sitting between two ducted fans
like a beetle with its wing cases open. The cabin is a real room, lit from inside; the light on the deck comes out of its windows.

Local axes: nose to -y, floor of the pad at z = 0. Drawn 9.6 m over the fans, 7.4 m long, 2.7 m high, then built at 1.2 times that."""
import math

import numpy as np
from nhkit.level import Part
from scipy.interpolate import PchipInterpolator

from .base import COAL, G, INK, L, PAD, STEEL, bar, lettering, lit_mark, paint, quads

def box(*a, **k):
    """Nothing on the aircraft has a collider of its own: a few plain ones stand in for the lot."""
    return L.box(*a, **{'collide': None, **k})


AT, TURN, SIZE = (0.4, 32.5, PAD), -13.0, 1.2
LACQUER = paint('#14171d')
# station, half width, half height, height of the middle
FORM = np.array([(-3.42, 0.50, 0.26, 1.06), (-3.22, 0.86, 0.50, 1.13), (-2.75, 1.16, 0.80, 1.33), (-2.0, 1.33, 1.02, 1.52), (-0.8, 1.40, 1.10, 1.60),
                 (0.8, 1.38, 1.09, 1.61), (1.9, 1.25, 0.96, 1.67), (2.8, 0.96, 0.70, 1.80), (3.5, 0.60, 0.42, 1.93), (3.75, 0.40, 0.26, 1.97)])
YS = np.array([-3.42, -3.34, -3.22, -3.02, -2.75, -2.42, -2.05, -1.72, -1.30, -0.62, -0.15, 0.45, 1.05, 1.5, 1.95, 2.4, 2.85, 3.2, 3.5, 3.75])
A = [PchipInterpolator(FORM[:, 0], FORM[:, i]) for i in (1, 2, 3)]
NA = 36  # steps round the body; 0 = right side, 9 = top, 18 = left, 27 = belly
POW = 2 / 3.1

DOOR = (7, 9)      # stations of the door
WIN_LO, WIN_HI = 1, 6  # glass between these steps, both sides


def hull_point(y, t, grow=0.0):
    a, b, c = (float(f(y)) for f in A)
    cs, sn = math.cos(t), math.sin(t)
    return np.array([(a + grow) * np.sign(cs) * abs(cs) ** POW, y, c + (b + grow) * np.sign(sn) * abs(sn) ** POW])


def grid(grow=0.0):
    t = [math.tau * j / NA for j in range(NA + 1)]
    p = np.array([[hull_point(y, a, grow) for a in t] for y in YS])
    du = np.gradient(p, axis=0)
    dv = np.concatenate([p[:, 1:2] - p[:, -2:-1], p[:, 2:] - p[:, :-2], p[:, 1:2] - p[:, -2:-1]], 1)
    n = G.unit(np.cross(du, dv))
    s = np.cumsum(np.r_[0, np.linalg.norm(np.diff(p[8], axis=0), axis=1)])
    return p, n, s


P, N, ARC = grid()
PI, NI, _ = grid(-0.07)


def patch(cells, p=P, n=N, flip=False, lift=0.0):
    """Geo of the chosen (station, step) cells, vertices shared, normals smooth."""
    ids, v, nn, uv, t = {}, [], [], [], []

    def vert(i, j):
        if (i, j) not in ids:
            ids[(i, j)] = len(v)
            v.append(p[i, j] + n[i, j] * lift), nn.append(-n[i, j] if flip else n[i, j]), uv.append((ARC[j], YS[i]))
        return ids[(i, j)]
    for i, j in cells:
        a, b, c, d = vert(i, j), vert(i, j + 1), vert(i + 1, j + 1), vert(i + 1, j)
        q = [(a, b, c), (a, c, d)]
        fn = np.cross(np.subtract(v[b], v[a]), np.subtract(v[c], v[a]))
        want = -n[i, j] if flip else n[i, j]
        if fn @ want < 0:
            q = [(x, z, y) for x, y, z in q]
        t += q
    return G.Geo(np.array(v), np.array(nn), np.array(uv), np.array(t))


def is_glass(i, j):
    j %= NA
    side = WIN_LO <= j < WIN_HI or NA // 2 - WIN_HI <= j < NA // 2 - WIN_LO
    if 2 <= i < 7:                       # windscreen: right over the top
        return WIN_LO <= j < NA // 2 - WIN_LO
    return side and 7 <= i < 13


def is_door(i, j):
    return DOOR[0] <= i < DOOR[1] and 12 <= j < 22   # left side, sill to cant rail


def glass_part(g):
    g = g.transformed(L._m)
    g.c[:, :3], g.c[:, 3] = (0.72, 0.92, 1.0), 0.22
    L._cur.parts.append(Part(geo=g, kind='glass', mat=0, chunk='aircraft', shadow=False, lm=0, uvrot=0, uvoff=None, upright=None, neon=-1, fx=0, grp=-1))


def body():
    gloss = dict(mat='metal_painted', tint=LACQUER, uv='own', collide=None, wet=1.0, lm=0.7)
    cells = [(i, j) for i in range(len(YS) - 1) for j in range(NA)]
    skin = [c for c in cells if not is_glass(*c) and not is_door(*c)]
    L.add(patch(skin), **gloss)
    for i, s in ((0, -1), (len(YS) - 1, 1)):  # ends
        ring = P[i, :-1]
        c = ring.mean(0)
        v = np.r_[ring, [c]]
        m = len(ring)
        t = [(k, (k + 1) % m, m) for k in range(m)]
        n = np.tile((0, s, 0.0), (m + 1, 1))
        if np.cross(v[1] - v[0], c - v[0])[1] * s < 0:
            t = [(b, a, q) for a, b, q in t]
        L.add(G.Geo(v, n, None, t, n), **gloss)
    # lining, and the glass
    lining = [c for c in cells if 1 <= c[0] < 14 and not is_glass(*c) and not is_door(*c)]
    L.add(patch(lining, PI, NI, True), mat='plaster', tint=paint('#d8c3a0', 'plaster'), collide=None, uv='own', lm=0.8, shadow=False)
    glass_part(patch([c for c in cells if is_glass(*c) and not is_door(*c)], lift=-0.02))
    # pillars and frames: bright metal lines along the edges of the glass
    line = lambda pts, r=0.022, m='metal_brushed', **k: L.tube([P[i, j] for i, j in pts], r, 6, mat=m, lm=0.4, **k)
    top, bot = NA // 2 - WIN_LO, WIN_LO
    line([(2, j) for j in range(bot, top + 1)])
    line([(i, bot) for i in range(2, 14)])
    line([(i, top) for i in range(2, DOOR[0] + 1)])
    line([(i, top) for i in range(DOOR[1], 14)])
    for lo, hi in ((WIN_LO, WIN_HI), (NA // 2 - WIN_HI, NA // 2 - WIN_LO)):
        for i in (9, 11, 13):
            line([(i, j) for j in range(lo, hi + 1)], 0.032, 'metal_painted', tint=COAL)
    line([(7, j) for j in range(WIN_LO, NA // 2 - WIN_LO + 1)], 0.045, 'metal_painted', tint=COAL)
    line([(i, WIN_HI) for i in range(7, 14)], 0.022)
    line([(i, NA // 2 - WIN_HI) for i in range(9, 14)], 0.022)
    for j in (NA // 4 - 2, NA // 4 + 2):  # windscreen bars
        line([(i, j) for i in range(2, 8)], 0.028, 'metal_painted', tint=COAL)
    # door frame and sill light
    line([(DOOR[0], j) for j in range(12, 23)], 0.03)
    line([(DOOR[1], j) for j in range(12, 23)], 0.03)
    # belt line: one red thread round the whole thing
    for j, s in ((0, 1), (NA // 2, -1)):
        run = [P[i, j] + N[i, j] * 0.012 - (0, 0, 0.10) for i in range(2, len(YS) - 1)]
        if s < 0:
            L.neon_tube(run[:DOOR[0] - 2], 'red', intensity=7, r=0.012, light=0.25, back=False, glow=False)
            L.neon_tube(run[DOOR[1] - 2:], 'red', intensity=7, r=0.012, light=0.25, back=False, glow=False)
        else:
            L.neon_tube(run, 'red', intensity=7, r=0.012, light=0.25, back=False, glow=False)
    # door: up and out like a wing
    hinge = (P[DOOR[0], 12] + P[DOOR[1], 12]) / 2
    open_ = G.matrix(hinge) @ G.matrix((0, 0, 0), (0, 82, 0)) @ G.matrix(-hinge)
    leaf = [(i, j) for i in range(*DOOR) for j in range(12, 22)]
    with L.at(open_):
        L.add(patch([c for c in leaf if not is_glass(*c)]), **gloss)
        L.add(patch([c for c in leaf if not is_glass(*c)], P, N, True, -0.05), mat='plaster', tint=paint('#d8c3a0', 'plaster'), collide=None, uv='own', lm=0.6)
        glass_part(patch([c for c in leaf if is_glass(*c)], lift=-0.02))
        for i in DOOR:
            line([(i, j) for j in range(12, 23)], 0.03)
        line([(i, 22) for i in range(DOOR[0], DOOR[1] + 1)], 0.03)
    for i in DOOR:
        bar(P[i, 12] + (0.05, 0, -0.02), hinge + (-0.55, (YS[i] - hinge[1]), 0.42), 0.018, 'metal_brushed')


def cabin():
    """Four seats, a sideboard, somebody waiting."""

    with L.style():
        z = 0.76
        L.span((-1.18, -2.55, z - 0.06), (1.18, 1.5, z), 0.01, collide=None, mat='carpet', tint=paint('#7c2530', 'carpet'), lm=0.8)
        # rear bulkhead with the company's square on it
        box((0, 1.52, z), (2.3, 0.06, 1.72), mat='wood_dark', bevel=0.01, lm=0.8)
        lit_mark(1.48, 1.62, 0.42, red=3.5, eye=6)
        for x, y_, r in ((-0.62, 0.95, 0), (0.62, 0.95, 0), (0.62, -0.55, 180), (-0.55, -1.95, 180), (0.55, -1.95, 180)):
            seat((x, y_, z), r)
        box((0.0, 0.95, z), (0.34, 0.5, 0.52), mat='wood_dark', bevel=0.02, lm=0.5)
        L.lathe([(0.03, 0), (0.05, 0.1), (0.015, 0.14), (0.015, 0.2), (0, 0.2)], (0.03, 0.85, z + 0.52), seg=8, mat='marble_black', lm=0.2)
        # dashboard
        L.sweep([(-0.16, 0), (0.2, 0), (0.2, 0.22), (-0.02, 0.34), (-0.16, 0.3)], [(-1.0, -2.72, z), (1.0, -2.72, z)], 0.01, mat='metal_painted', tint=INK, up=(0, 0, 1), lm=0.5)
        for x in (-0.55, 0.0, 0.55):
            with L.at((x, -2.60, z + 0.31), (58, 0, 180)):
                L.glow_panel((0, 0, 0), 0.38, 0.16, col='#38c8e8', intensity=2.2, light=0.12)
        # light
        for x in (-0.5, 0.5):
            L.glow_panel((x, -0.1, 2.56), 0.12, 2.5, col='#ffd2a0', intensity=7, light=0, tilt=90)
        L.point_light((0, 0.75, 2.3), '#ffb870', light=6.5, size=0.12, glow=False)
        L.point_light((0, -0.9, 2.3), '#ffb870', light=8.0, size=0.12, glow=True, reach=8)
        with L.at((-0.62, 0.95, z), 0, 0.88):
            passenger((0, 0, 0.06))


def seat(loc, rot):
    with L.at(loc, rot):
        o = dict(mat='plaster', tint=paint('#c9ad84', 'plaster'), lm=0.6)
        box((0, 0, 0.0), (0.34, 0.4, 0.3), mat='metal_painted', tint=COAL, bevel=0.02, lm=0.4)
        box((0, -0.03, 0.3), (0.6, 0.56, 0.16), bevel=0.05, **o)
        L.add(G.box((0.58, 0.15, 0.68), 0.05).moved((0, 0, 0.34)), (0, 0.24, 0.42), (-12, 0, 0), **o)
        L.add(G.box((0.32, 0.1, 0.18), 0.04).moved((0, 0, 0.09)), (0, 0.385, 1.08), (-12, 0, 0), **o)
        for s in (-1, 1):
            box((s * 0.31, -0.02, 0.44), (0.1, 0.5, 0.13), bevel=0.03, **o)


def passenger(loc):
    """Vesper, arms folded, unimpressed. Seen through glass at ten metres."""
    skin, coat, hair = paint('#a9745a', 'plaster'), paint('#2a2f3c', 'plaster'), paint('#16323a', 'plaster')
    with L.at(loc), L.style(mat='plaster', lm=0.4):
        for s in (-1, 1):
            L.tube([(s * 0.10, 0.08, 0.53), (s * 0.13, -0.38, 0.56), (s * 0.12, -0.42, 0.10)], 0.075, 8, elbow=0.08, tint=coat)
            L.tube([(s * 0.20, 0.10, 1.00), (s * 0.25, -0.02, 0.76), (-s * 0.06, -0.17, 0.80)], 0.048, 7, elbow=0.06, tint=coat)
        L.lathe([(0.17, 0.48), (0.16, 0.7), (0.19, 0.95), (0.12, 1.06), (0.06, 1.08), (0.05, 1.12)], (0, 0.09, 0), seg=12, tint=coat)
        L.add(G.sphere(0.1, 12, 1.2), (0.0, 0.05, 1.24), tint=skin)
        L.add(G.sphere(0.115, 12, 1.12), (0.0, 0.085, 1.275), tint=hair)
        quads([[(0.05, -0.115, 0.86), (0.085, -0.115, 0.90), (0.05, -0.115, 0.94), (0.015, -0.115, 0.90)]], (0.02, 0.87, 1.0), [6.0])


def fan(s):
    """Ducted fan: bell mouth, seven blades, a red ring. Low enough to hide behind, solid enough to land on."""
    with L.at((s * 3.12, 1.05, 0)):
        o = dict(uv='own', wet=1.0)
        r0, r1, z0, z1 = 1.44, 1.72, 0.32, 1.0
        L.lathe([(r0 + 0.02, z0), (r1 - 0.06, z0), (r1, z0 + 0.10), (r1 + 0.02, z0 + 0.38), (r1 - 0.02, z1 - 0.12), (r1 - 0.10, z1 - 0.02), (r1 - 0.18, z1), (r0 + 0.03, z1 - 0.05), (r0, z1 - 0.2), (r0, z0 + 0.1), (r0 + 0.02, z0)], seg=44, mat='metal_painted', tint=LACQUER, lm=0.7, **o)
        L.lathe([(r0 - 0.004, z0 + 0.24), (r0 - 0.004, z0 + 0.40)][::-1], seg=36, mat='plaster', tint=paint('#a31b26', 'plaster'), lm=0.3)
        L.lathe([(0.34, 0.36), (0.36, 0.48), (0.34, 0.70), (0.24, 0.84), (0.10, 0.92), (0, 0.93)], seg=18, mat='metal_painted', tint=COAL, bevel=0.01, lm=0.5)
        L.cylinder((0, 0, 0.32), 0.3, 0.1, seg=16, mat='metal_painted', tint=STEEL, lm=0.3)
        for i in range(7):
            with L.at((0, 0, 0.70), i * 360 / 7 + 8):
                for q, w, tw in ((0.56, 0.30, 34), (0.86, 0.27, 24), (1.18, 0.22, 16)):
                    L.add(G.box((0.36, w, 0.02), 0.006), (q, 0, 0), (tw, 0, 0), mat='metal_brushed', lm=0.4)
        for a in (30, 150, 270):  # stator arms
            c, k = math.cos(math.radians(a)), math.sin(math.radians(a))
            L.sweep(G.rect(0.05, 0.16), [(c * 0.3, k * 0.3, 0.44), (c * (r0 + 0.05), k * (r0 + 0.05), 0.44)], 0.01, mat='metal_painted', tint=STEEL, up=(0, 0, 1), lm=0.3)
        L._emit(G.lathe([(r1 + 0.016, z0 + 0.50), (r1 + 0.008, z0 + 0.53)], 44), 'red', 9)
        L._shine(G.lathe([(r1 + 0.03, z0 + 0.50), (r1 + 0.03, z0 + 0.54)], 12), 'red', 1.4, None, 2 * r1 * 0.04)
        L._level_light('point', (0, 0, 0.8), 'red', 1.0, None, name='fan', volumetric=False)
        L.hull([(math.cos(a) * (r1 + 0.02), math.sin(a) * (r1 + 0.02), z) for a in np.radians(np.arange(0, 360, 36)) for z in (0.0, z1)], 'metal')
        # NO STEP, obviously
        with L.at((0, 0, 0), 0):
            for a0, t in ((200, 'NO STEP'), (340, 'NO STEP')):
                for i, ch in enumerate(t):
                    if ch != ' ':
                        a = math.radians(a0 + i * 4.6)
                        lettering(ch, (math.cos(a) * (r1 + 0.018), math.sin(a) * (r1 + 0.018), z0 + 0.16), 0.16, math.degrees(a) + 90)
    # shoulder: thick little wing between body and fan
    o = dict(mat='metal_painted', tint=LACQUER, uv='own', collide=None, wet=1.0, lm=0.6, up=(0, 0, 1))
    for y, w in ((0.35, 0.5), (1.75, 0.5)):
        L.sweep([(-w / 2, -0.12), (w / 2, -0.12), (w / 2 + 0.03, 0.0), (w / 2 - 0.06, 0.13), (-w / 2 + 0.06, 0.13), (-w / 2 - 0.03, 0.0)], [(s * 1.2, y, 1.05), (s * 1.9, y + (0.1 if y < 1 else -0.1), 0.74)], 0.02, **o)
    L.collider((s * 1.55, 1.05, 0.0), (0.7, 1.9, 1.2), surface='metal')


def legs():
    with L.style(mat='metal_painted'):
        for x in (-0.92, 0.92):
            for y in (-2.0, 1.75):
                bar((x * 0.86, y, 0.75), (x, y, 0.14), 0.055, 'metal_brushed', seg=8)
                bar((x * 0.86, y, 0.75), (x, y, 0.3), 0.08, tint=COAL, seg=8)
                L.lathe([(0.21, 0), (0.21, 0.05), (0.12, 0.09), (0.05, 0.14), (0, 0.14)], (x, y, 0), seg=14, tint=COAL, bevel=0.008, lm=0.3)
        # steps under the door
        for i, (z, d) in enumerate(((0.52, 1.52), (0.27, 1.82))):
            box((-d, (YS[DOOR[0]] + YS[DOOR[1]]) / 2, z), (0.3, 0.86, 0.045), mat='metal_plate', bevel=0.008)
        for y in (YS[DOOR[0]] + 0.12, YS[DOOR[1]] - 0.12):
            L.sweep(G.rect(0.03, 0.12), [(-1.30, y, 0.62), (-1.98, y, 0.10)], 0.004, tint=STEEL, up=(0, 0, 1), lm=0.3)
        L.neon_tube([(-1.40, YS[DOOR[0]] + 0.06, 0.66), (-1.40, YS[DOOR[1]] - 0.06, 0.66)], 'warm', intensity=9, r=0.012, light=1.0, back=False)


def details():
    with L.style(mat='metal_painted'):
        # nose lamps, one each side of the chin
        for s in (-1, 1):
            q = hull_point(-3.1, math.radians(-38 if s > 0 else 218))
            with L.at(q + (s * 0.02, -0.10, 0), (0, 0, s * 14)):
                box((0, 0.05, -0.07), (0.42, 0.18, 0.14), tint=COAL, bevel=0.02)
                L.glow_panel((0, -0.045, 0), 0.34, 0.07, col='white', intensity=22, light=0)
        L.spot_light((0, -3.55, 0.95), (0, -10.0, 0.1), 'cold', light=15, angle=95, size=0.25, glow=True, reach=9)
        # V tail with lamps
        for s in (-1, 1):
            root = np.array([s * 0.42, 3.0, 2.2])
            tip = np.array([s * 1.35, 3.75, 3.05])
            L.sweep([(-0.42, -0.03), (0.34, -0.018), (0.42, 0.0), (0.34, 0.018), (-0.42, 0.03), (-0.5, 0.0)], [root, tip], 0.008, mat='metal_painted', tint=LACQUER, wet=1.0, uv='own', up=(0, 0.2, 1), scale=[1.0, 0.55], lm=0.6)
            L.lamp('beacon', tuple(tip + (0, 0, -0.03)), 'red', light=3.2, group=1)
        # roof: air intakes and a hatch
        for s in (-1, 1):
            L.sweep([(-0.16, 0), (0.16, 0), (0.13, 0.12), (-0.13, 0.12)], [(s * 0.62, 0.2, 2.60), (s * 0.62, 1.7, 2.50)], 0.02, tint=COAL, up=(0, 0, 1), scale=[1, 0.6], lm=0.5)
        # exhausts
        for s in (-1, 1):
            with L.at((s * 0.42, 3.62, 1.95), '+y'):
                L.lathe([(0.14, 0), (0.17, 0.02), (0.17, 0.16), (0.14, 0.18), (0.12, 0.05), (0, 0.05)], (0, 0, 0), (90, 0, 0), seg=14, tint=STEEL, lm=0.4)
        # name and number, where the sides are flattest
        for s, r in ((1, '+x'), (-1, '-x')):
            with L.at((s * (float(A[0](0.0)) + 0.002), 0, 0), r):
                k = 1 if s > 0 else -1
                lettering('LIFT 7', (0.12 if k > 0 else -0.55, 0, 1.12), 0.3, col=paint('#a31b26', 'plaster'))
        hs = [(x * float(A[0](y)), y, z) for y in (-3.3, -2.4, 1.6, 3.5) for x in (-0.95, 0.95) for z in (float(A[2](y) - A[1](y)), float(A[2](y) + A[1](y)))]
        L.hull(hs, 'metal')
        L.collider((0, -0.3, 0.0), (2.2, 4.6, 0.6), surface='metal')


def build():
    with L.chunk('aircraft'), L.at(AT, TURN, SIZE):
        body()
        cabin()
        for s in (-1, 1):
            fan(s)
        legs()
        details()
        for s in (-1, 1):  # the fans are the cover on this side of the pad
            for x in (-0.7, 0.75):
                L.cover((s * 3.12 + x, 1.05 - 2.12, 0), (s * 3.12 + x, 9))
