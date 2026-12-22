"""The hall: shell, sunken light floor, columns, lancets, the rose in the ceiling and the orrery hanging under it."""
import math
import numpy as np
from nhkit import geo as G
from dims import *
from parts import *

STEP = 0.31                                     # tread round the dance floor
EDGE = DX + 2 * STEP                            # |x| where the floor drops
EY0, EY1 = DY0 - 2 * STEP, DY1 + 2 * STEP
ROSE, ROSE_R = (1.7, 8.7), 2.0                  # opening in the ceiling the key light falls through
ORB = (0.0, 12.2, 5.35)                         # heart of the orrery
SLOTS = (3.15, 3.98, 4.81, 5.64, 6.47)          # light slots between the organ pipes, |x|
CREW_X = 11.0


def shell(L):
    slots = [('+y', LX + s * x, 0.2, 3.3, 1.35) for x in SLOTS for s in (-1, 1)]
    doors = [('-y', LX, TW, TH, 0, 'arch'), ('-y', LX, 2 * VX - 0.4, VH, GZ), *slots,
             ('+y', LX - CREW_X, 1.9, 2.5), ('+y', LX + CREW_X, 1.9, 2.5), ('+y', LX + CREW_X, 1.5, 2.3, GZ)]
    with L.chunk('hall'), L.style(mat='plaster', tint=PLUM, grime=0.0):
        walls = L.room((-LX, 0), (LX, LY), LH, T, doors=doors, lm=0.85)
        hole = [(ROSE[0] + math.cos(a) * ROSE_R, ROSE[1] + math.sin(a) * ROSE_R) for a in np.linspace(0, math.tau, 40, endpoint=False)]
        L.prism([(-LX - T, -T), (LX + T, -T), (LX + T, LY + T), (-LX - T, LY + T)], 0.3, (0, 0, LH), holes=[hole], bevel=0.01, tint=DUSK, lm=0.42, collide='box')
        # ribs springing from the walls, pale so that they take every colour
        for y in COLS[1:]:
            for s in (-1, 1):
                arc = [(s * (LX - 4.6 * (1 - math.cos(t))), y, 4.75 + 3.1 * math.sin(t)) for t in np.linspace(0, math.pi / 2, 9)]
                L.sweep([(-0.15, -0.14), (0.15, -0.14), (0.15, 0.14), (-0.15, 0.14)], [(s * LX, y, GZ), *arc], 0.02, mat='plaster', tint=BONE, smooth=30, up=(0, 1, 0), lm=0.8)
        for s in (-1, 1):
            L.beam((s * 8.4, 0, LH), (s * 8.4, LY, LH), 0.3, 0.26, tint=INK, style='box')
        for x in (-4.4, 0, 4.4):
            L.beam((x, 0, LH), (x, ROSE[1] - ROSE_R - 0.4 if x > -1 else LY, LH), 0.18, 0.2, tint=INK)
        for y in (13.4, 18.4):
            L.beam((-8.4, y, LH - 0.02), (8.4, y, LH - 0.02), 0.22, 0.3, tint=INK, style='box')
        # lancets above the galleries: the violet-blue group comes from here
        for y in (5.7, 10.9, 15.9, 21.2):
            for x, rot in ((-LX, '+x'), (LX, '-x')):
                with L.at((x, y, 4.5), rot):
                    lancet(L)
        # skirting under the galleries
        L.trim([(-LX, LY, 0), (LX, LY, 0), (LX, 0, 0), (2.0, 0, 0)], 'skirting', 1.3, tint=INK)
        L.trim([(-2.0, 0, 0), (-LX, 0, 0), (-LX, LY, 0)], 'skirting', 1.3, tint=INK)
    return walls


def lancet(L, w=2.3, h=2.95, spring=1.45):
    """Pointed window of light with three lights and a ring in its head."""
    o = gothic(w, h, spring, 6)
    path = [(x, -0.05, z) for x, z in o]
    L.sweep([(-0.07, -0.09), (0.09, -0.09), (0.09, 0.07), (-0.07, 0.07)], path, 0.012, closed=True, mat='plaster', tint=BONE, smooth=30, up=(0, 1, 0), lm=0.8)
    pane_of_light(L, gothic(w - 0.1, h - 0.07, spring, 6), VIO, 1.7, 6.0, 1, loc=(0, -0.025, 0.03))
    dark = dict(mat='metal_painted', tint=INK, lm=0.3)
    for x in (-w / 6, w / 6):
        L.box((x, -0.07, 0), (0.05, 0.08, spring + 0.32), collide=None, bevel=0.008, **dark)
    for x in (-w / 3, 0, w / 3):
        L.tube([(x + a, -0.07, b + spring - 0.12) for a, b in gothic(w / 3 - 0.02, 0.62, 0.06, 4)[1:]] + [(x - w / 6 + 0.01, -0.07, spring - 0.12)], 0.022, 4, **dark)
    L.tube([(a, -0.07, spring + 0.78 + b) for a, b, _ in ring(0.36, 14)], 0.026, 4, closed=True, **dark)
    L.box((0, -0.13, -0.09), (w + 0.34, 0.26, 0.09), mat='plaster', tint=BONE, collide=None, bevel=0.02)


def floors(L):
    with L.chunk('floor'):
        o = dict(mat='marble_black', wet=0.75, lm=0.38)  # so dark that baked light hardly shows: spend the texels elsewhere
        L.floor((-LX, 0), (LX, EY0), **o)
        L.floor((-LX, EY1), (LX, LY), **o)
        L.floor((-LX, EY0), (-EDGE, EY1), **o)
        L.floor((EDGE, EY0), (LX, EY1), **o)
        # two steps down to the light
        tr = dict(mat='marble_black', bevel=0.008, wet=0.5, lm=0.5)
        e, m = EDGE, EDGE - STEP
        for lo, hi in (((-e, EY0), (e, EY0 + STEP)), ((-e, EY1 - STEP), (e, EY1)), ((-e, EY0 + STEP), (-m, EY1 - STEP)), ((m, EY0 + STEP), (e, EY1 - STEP))):
            L.slab(lo, hi, -0.17, 0.3, **tr)
        loop = lambda d, z: [(-e + d, EY0 + d, z), (e - d, EY0 + d, z), (e - d, EY1 - d, z), (-e + d, EY1 - d, z)]
        for d, z in ((0, 0), (STEP, -0.17)):  # brass nosings with a line of light under each
            L.sweep([(-0.045, -0.02), (0.012, -0.02), (0.012, 0.004), (-0.045, 0.004)], loop(d, z), 0.003, closed=True, mat='brass', up=(0, 0, 1), lm=0.3, shadow=False)
        line(L, loop(0.02, -0.05), VIO, 0.3, 1, 7, 0.009, closed=True, bend=0)
        line(L, loop(STEP + 0.02, -0.22), MAG, 0.16, 0, 7, 0.009, closed=True, bend=0)
        L.floor((-m, EY0 + STEP), (m, EY1 - STEP), DZ - 0.006, mat='metal_painted', tint='#b3a6d0', wet=0.3, lm=0.3)
        # the light floor: rings of magenta and violet-blue
        cells = [(i, j) for i in range(11) for j in range(11)]
        dist = lambda c: math.hypot(c[0] - 5, c[1] - 5)
        far = [c for c in cells if 2.5 < dist(c) < 3.7 or dist(c) > 5.2]  # the orbits overhead, drawn in tiles
        led(L, [c for c in cells if c not in far], (-DX, DY0), DZ, MAG, 2.9, 0, 20)
        led(L, far, (-DX, DY0), DZ, VIO, 3.4, 1, 18)
        L.sweep([(-0.03, -0.03), (0.03, -0.03), (0.03, 0.004), (-0.03, 0.004)], [(-DX - 0.03, DY0 - 0.03, DZ), (DX + 0.03, DY0 - 0.03, DZ), (DX + 0.03, DY1 + 0.03, DZ), (-DX - 0.03, DY1 + 0.03, DZ)], 0, closed=True, mat='brass', up=(0, 0, 1), lm=0.2, shadow=False)
        # inlay that draws the eye from the throat to the floor
        for s in (-1, 1):
            floor_line(L, (s * 1.36, 0.3, 0), (s * 1.36, EY0 - 0.1, 0), 0.035, VIO, 0.12, 1)
            for y0, y1 in ((0.3, EY0 - 0.2),):
                L.box((s * 2.2, (y0 + y1) / 2, 0), (0.05, y1 - y0, 0.003), mat='brass', collide=None, bevel=0, lm=0.1, shadow=False)
            L.box((s * 7.0, (EY0 + EY1) / 2 - 0.6, 0), (0.05, EY1 - EY0 - 1.6, 0.003), mat='brass', collide=None, bevel=0, lm=0.1, shadow=False)


def columns(L):
    with L.chunk('floor'):
        for s in (-1, 1):
            for y in COLS_W if s < 0 else COLS_E:
                column(L, (s * CX, y, 0), UNDER)
                uplight(L, (s * (CX - 0.95), y, 0), (s * (CX - 0.1), y, 2.4), GOLD, 3.4, 2)
            column(L, (s * 3.5, COLS[0], 0), UNDER)
            uplight(L, (s * 2.55, COLS[0] - 0.1, 0), (s * 3.4, COLS[0], 2.4), GOLD, 3.4, 2)  # on the side seen from the throat
        for x, y in [(-CX, y) for y in COLS_W[1:]] + [(CX, y) for y in COLS_E[1:]]:
            L.cover((x, y - 0.75, 0), (x, y + 9), 'high')
            L.cover((x, y + 0.75, 0), (x, y - 9), 'high')
        for s in (-1, 1):
            L.cover((s * 3.5, COLS[0] - 0.75, 0), (s * 3.5, 20), 'high')
            L.cover((s * CX, COLS[0] - 0.75, 0), (s * CX * 0.6, 20), 'high')


def rose(L):
    """A plate with eight petals cut out of it. The key light stands high above and throws one shaft through each."""
    with L.chunk('hall'), L.at((*ROSE, 0)):
        def petal(k):
            a = math.radians(45 * k + 11)
            pts = [(0.6, 0), (0.95, 0.2), (1.3, 0.285), (1.6, 0.25), (1.84, 0.0), (1.6, -0.25), (1.3, -0.285), (0.95, -0.2)]
            q = G.spline([(r * math.cos(a + b), r * math.sin(a + b), 0) for r, b in pts], 2, True)
            return q[:, :2]
        holes = [petal(k) for k in range(8)] + [G.circle(0.4, 12)]
        holes += [G.circle(0.12, 6) + (1.73 * math.cos(math.radians(45 * k + 33.5)), 1.73 * math.sin(math.radians(45 * k + 33.5))) for k in range(8)]
        L.prism(G.circle(ROSE_R + 0.06, 32), 0.07, (0, 0, LH - 0.1), holes=holes, bevel=0.012, mat='metal_painted', tint=INK, lm=0.4)
        for r, s in ((ROSE_R + 0.06, 0.1), (0.5, 0.05)):
            L.sweep(G.rect(s, s * 1.6), ring(r, 40, LH - 0.12), 0.012, closed=True, mat='brass', smooth=30, up=(0, 0, 1), lm=0.4)
        # what you see through it: the lamp room, a white-violet sky. It throws no shadow of its own.
        with L.at((0, 0, LH + 0.2)), L.at((0, 0, 0), (90, 0, 0)):
            pane_of_light(L, G.circle(ROSE_R, 32), KEY, 3.2, 7.0)


def orrery(L):
    """Mother Lune's orrery: a mirrored moon inside three orbits of light, 45 m of tube."""
    with L.chunk('hall'), L.at(ORB):
        for r, tilt, c, g, li in ((3.35, (-15, 6, 0), VIO, 1, 1.1), (2.4, (19, 13, 0), MAG, 0, 0.8), (1.45, (-30, -24, 0), GOLD, 2, 2.2)):
            with L.at((0, 0, 0), tilt):
                n = int(26 + r * 9)
                tube(L, ring(r, n), c, li, g, 12, 0.02, closed=True, bend=0)
                L.sweep([(0.03, -0.055), (0.055, -0.055), (0.055, 0.055), (0.03, 0.055)], ring(r, n), closed=True, mat='brass', smooth=30, up=(0, 0, 1), lm=0.3)
                m = L._m
                for a in (15, 105, 195, 285):
                    p = (math.cos(math.radians(a)) * (r + 0.045), math.sin(math.radians(a)) * (r + 0.045), 0)
                    w = L.world(p)
                    q = np.linalg.inv(m) @ np.r_[w[0] * 0.55 + ORB[0] * 0.45, w[1] * 0.55 + ORB[1] * 0.45, LH, 1]
                    L.tube([p, q[:3]], 0.005, 4, mat='metal_brushed', lm=0.1, shadow=False, caps=False)
        # the moon: flat facets
        nu, nv, R = 20, 11, 0.55
        v = [(R * math.cos(b) * math.cos(a), R * math.cos(b) * math.sin(a), R * math.sin(b)) for b in np.linspace(-1.5, 1.5, nv + 1) for a in np.linspace(0, math.tau, nu, endpoint=False)]
        f = [(j * nu + i, j * nu + (i + 1) % nu, (j + 1) * nu + (i + 1) % nu, (j + 1) * nu + i) for j in range(nv) for i in range(nu)]
        L.mesh(v, f, smooth=1.0, mat='metal_brushed', lm=0.3)
        L.tube([(0, 0, R), (0, 0, LH - ORB[2])], 0.012, 6, mat='metal_brushed', lm=0.1)


def rig(L):
    with L.chunk('hall'):
        for s in (-1, 1):
            L.truss((s * 6.3, 3.9, 7.2), (s * 6.3, 18.6, 7.2), 0.42, tint='#8b88a0')
            for y in (5.0, 9.4, 14.0, 17.6):
                L.tube([(s * 6.3, y, 7.36), (s * 6.3, y, LH)], 0.012, 5, mat='metal_brushed', lm=0.1, shadow=False)
        L.truss((-6.3, 17.9, 7.2), (6.3, 17.9, 7.2), 0.42, tint='#8b88a0')
        for i, (x, y, tx, ty, tz, c, g) in enumerate(HEADS):
            head(L, (x, y, 7.02), (tx, ty, tz), c, g)


# position on the rig, what it is aimed at, colour, group. light.py hangs the beams of the first six.
HEADS = [(-6.3, 6.2, -12.4, 13.0, 1.0, VIO, 1), (6.3, 6.2, 12.4, 13.6, 4.4, VIO, 1), (-3.0, 17.9, -5.2, 23.6, 1.2, MAG, 0), (3.0, 17.9, 5.2, 23.6, 1.2, MAG, 0),
         (-6.3, 14.2, 5.0, 23.5, 3.6, GOLD, 2), (6.3, 14.2, -5.0, 23.5, 3.6, GOLD, 2), (-6.3, 10.6, 3.0, 2.0, 4.0, MAG, 0), (6.3, 10.6, -3.0, 2.0, 4.0, VIO, 1)]


def lasers(L):
    """Two fans of hair-thin beams over everyone's heads, from the stage to the far gallery."""
    with L.chunk('hall'):
        for s in (-1, 1):
            o = (s * 6.7, 19.1, 6.75)
            for k in range(7):
                f = k / 6
                L._emit(G.tube([o, (s * (6.0 - 14.5 * f), 0.1, 6.55 + 0.9 * math.sin(f * math.pi))], 0.0055, 3, caps=False), MAG if s < 0 else VIO, 2.4, 'steady', 0 if s < 0 else 1)


def build(L):
    shell(L)
    floors(L)
    columns(L)
    rose(L)
    orrery(L)
    rig(L)
    lasers(L)
