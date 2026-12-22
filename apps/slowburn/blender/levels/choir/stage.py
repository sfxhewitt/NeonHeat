"""North end: a lit deck, an organ whose pipes play the music, and Mother Lune's moon hanging in the middle."""
import math
import numpy as np
from nhkit import geo as G
from dims import *
from loft import SLOTS
from parts import *

NX0, NX1, ND = 2.3, 3.9, 1.5                    # step notches in the front edge
MOON = (0.0, 23.25, 5.15)
MOON_R = 2.35


def deck(L):
    with L.chunk('stage'):
        o = [(-SX, SY)]
        for s in (-1, 1):
            a, b = (NX1, NX0) if s < 0 else (NX0, NX1)
            o += [(s * a, SY), (s * a, SY + ND), (s * b, SY + ND), (s * b, SY)]
        o += [(SX, SY), (SX, LY), (-SX, LY)]
        L.prism(o, SZ, bevel=0.012, mat='wood_dark', tint='#e8d2e6', wet=0.7, lm=0.9)
        L.mirrors.append((np.array([-SX, SY, SZ]), np.array([SX, LY, SZ])))
        for lo, hi in (((-NX0, SY), (NX0, SY + ND)), ((-SX, SY), (-NX1, SY + ND)), ((NX1, SY), (SX, SY + ND)), ((-SX, SY + ND), (SX, LY))):
            L.collider(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0), (hi[0] - lo[0], hi[1] - lo[1], SZ), surface='wood')
        for s in (-1, 1):
            x = s * (NX0 + NX1) / 2
            L.stairs((x, SY, 0), NX1 - NX0 - 0.02, 5, SZ / 5, 0.3, mat='marble_black', nosing='brass', lm=0.6)
            for k in range(5):
                with L.at((x, SY + k * 0.3 - 0.004, (k + 1) * SZ / 5 - 0.035)):
                    L._emit(_strip(1.5, 0.016), GOLD, 6, group=2)
            L.area_light((x, SY + 0.7, 0.62), (1.5, 1.5), None, GOLD, 0.7, 2, tilt=-59)
        # front: equaliser panels in black frames, brass lip, shells of the footlights
        k = 0
        for x, w, n in ((0, 2 * NX0 - 0.12, 18), (-(SX + NX1) / 2, SX - NX1 - 0.12, 12), ((SX + NX1) / 2, SX - NX1 - 0.12, 12)):
            L.box((x, SY - 0.02, 0.06), (w + 0.1, 0.06, SZ - 0.16), mat='rubber', bevel=0.008, collide=None, lm=0.3)
            eq(L, (x, SY - 0.056, SZ / 2 + 0.01), w - 0.04, 0.6, k, n, col=MAG, intensity=5, group=0, light=1.1 * w)
            k += n
            L.box((x, SY - 0.03, SZ - 0.07), (w + 0.12, 0.09, 0.07), mat='brass', bevel=0.012, collide=None, lm=0.5)
        for x in (-6.4, -5.5, -4.6, -1.7, -0.6, 0.6, 1.7, 4.6, 5.5, 6.4):
            L.add(G.lathe([(0.12, 0), (0.105, 0.08), (0.06, 0.13), (0, 0.145)], 8, 0, 60, 180), (x, SY + 0.12, SZ), 180, mat='brass', lm=0.3)
            L._emit(G.sphere(0.045, 8).moved((x, SY + 0.15, SZ + 0.05)), GOLD, 9, group=2)


def _strip(w, h):
    from nhkit.level import _quad
    return _quad(w, h)


def organ(L):
    with L.chunk('stage'):
        for s in (-1, 1):
            # wind chest
            L.box((s * (SX + 2.68) / 2, 23.6, SZ), (SX - 2.68, 0.66, 0.5), mat='metal_painted', tint=LACQUER, bevel=0.016)
            L.box((s * (SX + 2.68) / 2, 23.58, SZ + 0.5), (SX - 2.66, 0.7, 0.035), mat='brass', bevel=0.01, collide=None, lm=0.5)
            L.box((s * (SX + 2.68) / 2, 23.25, SZ + 0.1), (SX - 2.8, 0.03, 0.3), mat='wood_dark', tint='#ffd9c0', bevel=0.008, collide=None)
            L.collider((s * (SX + 2.68) / 2, 23.62, SZ + 0.5), (SX - 2.68, 0.4, 5), surface='metal')
            xs = [2.86] + [q + d for q in SLOTS for d in (0.28, 0.55)][:-1]
            for i, x in enumerate(xs):
                f = (x - xs[0]) / (xs[-1] - xs[0])
                top = 3.2 + 4.1 * f ** 1.2
                z0, r = SZ + 0.53, 0.155 - 0.02 * (i % 2)
                lit = i % 2 == 1
                L.lathe([(0.03, 0), (0.05, 0.03), (r, 0.42), (r, top - z0), (r * 1.08, top - z0 + 0.02), (r * 1.08, top - z0 + 0.05), (r * 0.8, top - z0 + 0.05), (r * 0.8, top - z0 - 0.1)], (s * x, 23.62, z0), seg=12, bevel=0.004,
                        mat='metal_painted' if lit else 'marble_white', tint=INK if lit else BONE, lm=0.8)
                if lit:
                    h = top - z0 - 0.72
                    eq(L, (s * x, 23.62 - r - 0.012, z0 + 0.52 + h / 2), 0.15, h, 40 + i * 3 + (0 if s < 0 else 1), 1, col=MAG if i % 4 == 1 else VIO, intensity=6, group=0 if i % 4 == 1 else 1, light=h * 0.5)
                    for q in (-1, 1):
                        L.box((s * x + q * 0.09, 23.62 - r - 0.008, z0 + 0.5), (0.018, 0.02, h + 0.04), mat='brass', bevel=0, collide=None, lm=0.2, shadow=False)
                else:
                    L.box((s * x, 23.62 - r + 0.012, z0 + 0.5), (0.13, 0.03, 0.1), mat='rubber', bevel=0.004, collide=None, lm=0.2)
                    L.lathe([(r * 1.03, 0), (r * 1.03, 0.04)], (s * x, 23.62, z0 + 0.72), seg=12, mat='brass', lm=0.2)
        # troughs on the deck: magenta climbs the pipes from below; a batten overhead sends violet down them
        for s in (-1, 1):
            L.box((s * 4.75, 22.5, SZ), (3.9, 0.06, 0.16), mat='metal_painted', tint=INK, bevel=0.01, collide=None, lm=0.2)
            with L.at((s * 4.75, 22.56, SZ + 0.09), 180):
                L.glow_panel((0, 0, 0), 3.8, 0.12, col=MAG, intensity=5, light=3.6, group=0, tilt=-58)
            L.box((s * 4.75, 22.1, 7.5), (4.0, 0.16, 0.14), mat='metal_painted', tint=INK, bevel=0.01, collide=None, lm=0.2)
            for q in (-1.4, 1.4):
                L.tube([(s * 4.75 + q, 22.1, 7.62), (s * 4.75 + q, 22.1, LH)], 0.012, 5, mat='metal_brushed', lm=0.1, shadow=False)
            with L.at((s * 4.75, 22.19, 7.49), 180):
                L.glow_panel((0, 0, 0), 3.9, 0.1, col=VIO, intensity=5, light=15.0, group=1, tilt=48)
        # low rank that cradles the moon
        n = 17
        for i in range(n):
            x = -2.44 + 4.88 * i / (n - 1)
            top = MOON[2] - math.sqrt(max(2.86 ** 2 - x * x, 0)) - 0.02
            L.lathe([(0.02, 0), (0.095, 0.3), (0.095, top - SZ - 0.35), (0.075, top - SZ - 0.35), (0.075, top - SZ - 0.45)], (x, 23.62, SZ + 0.35), seg=10, mat='marble_white', tint=BONE, lm=0.6)
        L.box((0, 23.6, SZ), (5.3, 0.5, 0.35), mat='metal_painted', tint=LACQUER, bevel=0.016)
        L.box((0, 23.58, SZ + 0.35), (5.32, 0.54, 0.03), mat='brass', bevel=0.01, collide=None, lm=0.5)
        L.collider((0, 23.68, SZ), (5.3, 0.4, 6.6), surface='metal')


def moon(L):
    with L.chunk('stage'), L.at(MOON):
        # the picture is TEX's singing moon, cropped to her rim; lips and lashes stand on it as real shapes so that she
        # stays sharp from the front row, and the lips belong to the beat: she sings
        px = MOON_R / 91.2
        disc_screen(L, region(L, 'screen_stage'), (0, 0, 0), MOON_R, 1.9, 17.0, tint_light='#ffdcb0', crop=(448.3, 116.5, 90.8))
        cz = -5.5 * px
        annulus(L, (43.8 * px, 48.8 * px), (26.6 * px, 29.6 * px), -0.03, cz, '#ff2596', 4.2, 0, 4.0)
        for q in (22, 16.5, 11, 5.5):
            line(L, oval(q * px, q * 1.115 * px, 30, cz, -0.035), MAG, 0, 0, 7, 0.017, closed=True, bend=0, fx='chase')
        lash = dict(mat='rubber', tint='#c080a0', lm=0.1, shadow=False)
        for x0 in (-157.5, 157.5):
            e = lambda x, z: ((x0 + x) / 4 * px, -0.03, z / 4 * px)
            L.tube(G.spline([e(-71, 216), e(-40, 182), e(0, 170), e(40, 182), e(71, 216)], 4), 0.034, 5, scale=[0.35, *[1] * 15, 0.35], **lash)
            for a, b in (((-50, 181), (-64, 158)), ((-16, 169), (-23, 144)), ((17, 169), (25, 144)), ((52, 183), (66, 158))):
                L.tube([e(*a), e(*b)], 0.022, 4, **lash)
        with L.at((0, 0, 0), (90, 0, 0)):  # housing: z now points at the hall
            L.lathe([(0, -0.22), (MOON_R - 0.2, -0.22), (MOON_R + 0.06, -0.1), (MOON_R + 0.06, 0.05), (MOON_R - 0.01, 0.05), (MOON_R - 0.02, -0.01)], seg=48, bevel=0.012, mat='metal_painted', tint=INK, lm=0.5)
            L.lathe([(MOON_R + 0.07, 0.0), (MOON_R + 0.16, 0.0), (MOON_R + 0.16, 0.07), (MOON_R + 0.12, 0.09), (MOON_R + 0.07, 0.07)], seg=48, bevel=0.01, mat='brass', lm=0.5)
            tube(L, ring(MOON_R + 0.29, 52, 0.06), MAG, 0.8, 0, 12, 0.026, closed=True, bend=0)
            line(L, ring(MOON_R + 0.46, 52, 0.02), VIO, 0.35, 1, 9, 0.013, closed=True, bend=0, fx='chase')
            for k in range(16):
                a = math.radians(k * 22.5 + 11)
                L.tube([(math.cos(a) * (MOON_R + 0.12), math.sin(a) * (MOON_R + 0.12), 0.0), (math.cos(a) * (MOON_R + 0.5), math.sin(a) * (MOON_R + 0.5), 0.0)], 0.012, 5, mat='brass', lm=0.2, shadow=False)
        L.collider((0, 0.02, -1.75), (3.5, 0.24, 3.5), surface='glass')  # somebody will hit the moon
        for s in (-1, 1):
            L.tube([(s * 1.5, 0.12, 2.0), (s * 1.5, 0.12, LH - MOON[2])], 0.012, 5, mat='metal_brushed', lm=0.1, shadow=False)


def kit(L):
    """What stands on the deck."""
    with L.chunk('stage'):
        # pulpit: the desk the music is played from
        with L.at((0, 20.55, SZ)):
            L.box((0, 0, 0.06), (2.5, 0.72, 0.98), mat='metal_painted', tint=LACQUER, bevel=0.02, collide=None)
            L.box((0, 0, 0), (2.36, 0.6, 0.06), mat='rubber', bevel=0, collide=None, lm=0.2)
            L.box((0, -0.01, 1.04), (2.62, 0.84, 0.05), mat='marble_black', bevel=0.014, collide=None)
            L.collider((0, 0, 0), (2.6, 0.8, 1.1), surface='metal')
            L.box((0, -0.37, 0.2), (2.3, 0.03, 0.66), mat='rubber', bevel=0.006, collide=None, lm=0.3)
            eq(L, (0, -0.392, 0.6), 2.2, 0.5, 90, 14, col=VIO, intensity=5, group=1, light=1.4)
            for x in (-1.2, 1.2):
                L.box((x, -0.375, 0.1), (0.05, 0.05, 0.9), mat='brass', bevel=0.01, collide=None, lm=0.4)
            L.neon_text('NO REQUESTS', (0, -0.36, 0.235), 0.1, GOLD, group=2, light=0.2, intensity=8, r=0.006)
            for x in (-0.72, 0.72):
                L.lathe([(0.17, 0), (0.17, 0.02), (0.15, 0.03), (0, 0.03)], (x, 0.02, 1.09), seg=18, mat='metal_painted', tint=INK, lm=0.3)
                line(L, [(x + a, 0.02 + b, c) for a, b, c in ring(0.176, 18, 1.112)], AQUA, 0, None, 4, 0.004, closed=True, bend=0, seg=3)
            L.box((0, 0.02, 1.09), (0.5, 0.42, 0.06), mat='metal_painted', tint=INK, bevel=0.008, collide=None, lm=0.3)
            for i in range(8):
                L._emit(G.box((0.018, 0.018, 0.008), 0).moved((-0.18 + 0.05 * i, 0.1 - 0.05 * (i % 3), 1.154)), (AQUA, 'magenta', 'amber')[i % 3], 5)
            for x in (-0.65, 0.65):
                L.cover((x, 0.84, 0), (x, -9))
                L.cover((x, -0.84, 0), (x, 9))
        for x in (-3.0, -1.55, 1.55, 3.0):  # the choir that is not here tonight
            L.prop('mic_stand', (x, 22.35 - abs(x) * 0.12, SZ), 180)
        for x in (-3.0, -1.55, 1.55, 3.0):
            inlay(L, 0.4, 0.43, (x, 22.35 - abs(x) * 0.12, SZ), 20)
        for s in (-1, 1):  # speaker stacks
            for i, x in enumerate((5.28, 5.76)):
                for k in range(3):
                    L.prop('speaker', (s * x, 19.55 + 0.02 * k, SZ + 0.705 * k), L.rng.uniform(-3, 3))
            L.prop('monitor', (s * 2.1, 19.2, SZ), 180 - s * 14)
            # wall of the stair beside the stage: lines of light that climb with it
            for i in range(9):
                y = SY + 0.35 + i * 0.58
                top = min((y - STY0) / STG * STR, GZ) - 0.5
                if top > SZ + 0.3:
                    line(L, [(s * (ST0 - 0.03), y, SZ + 0.18), (s * (ST0 - 0.03), y, max(top, SZ + 0.4))], GOLD, 0.16, 2, 7, 0.01)
            # hanging arrays
            for i in range(6):
                a = 3 + i * 5
                L.box((s * 6.55, 18.55 + 0.045 * i * i * 0.22, 6.5 - 0.31 * i), (0.86, 0.42, 0.28), (a, 0, -s * 8), mat='metal_painted', tint=INK, bevel=0.014, collide=None, lm=0.3)
            L.tube([(s * 6.55, 18.6, 6.75), (s * 6.55, 18.6, 7.1)], 0.02, 6, mat='metal_brushed', lm=0.1)


def build(L):
    deck(L)
    organ(L)
    moon(L)
    kit(L)
