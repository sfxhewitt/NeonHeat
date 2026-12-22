"""Upstairs: galleries west, south and east, the two stairs beside the stage, and the VIP lounge over the throat."""
import math
import numpy as np
from nhkit import geo as G
from dims import *
from parts import *
from stage import _strip


def decks(L):
    with L.chunk('gallery'):
        areas = [((-LX, 0), (-GX, LY)), ((GX, 0), (LX, LY)), ((-GX, 0), (GX, GY)), ((-GX, STY1), (-ST0, LY)), ((ST0, STY1), (GX, LY))]
        for lo, hi in areas:
            L.floor(lo, hi, GZ, 0.1, mat='marble_black', wet=0.55, lm=0.4)
            L.slab(lo, hi, GZ - 0.1, GT - 0.1, mat='plaster', tint=PLUM, lm=0.7)
        # carpet runners along the walls
        for lo, hi in (((-LX + 0.25, 0.5), (-LX + 2.35, LY - 0.3)), ((LX - 2.35, 0.5), (LX - 0.25, LY - 0.3)), ((-LX + 2.35, 0.5), (LX - 2.35, 1.9))):
            L.slab(lo, hi, GZ + 0.006, 0.012, mat='plaster', tint='#a3527f', collide=None, bevel=0, lm=0.6)
        # fascias facing the void
        runs = [((-GX, STY1), (-GX, GY)), ((GX, GY), (GX, STY1)), ((-GX, GY), (GX, GY)), ((-ST0, LY), (-ST0, STY1)), ((ST0, STY1), (ST0, LY))]
        for a, b in runs:
            d = np.array(b) - np.array(a)
            ln = float(np.linalg.norm(d))
            with L.at(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0), math.degrees(math.atan2(d[1], d[0]))):
                # local: the void is on the +y side
                L.box((0, 0.045, GZ - 0.5), (ln, 0.09, 0.62), mat='metal_painted', tint=LACQUER, bevel=0.012, collide=None, lm=0.8)
                L.box((0, 0.05, GZ + 0.12), (ln, 0.15, 0.03), mat='brass', bevel=0.01, collide=None, lm=0.5)
                L.box((0, 0.1, GZ - 0.42), (ln, 0.03, 0.05), mat='brass', bevel=0.01, collide=None, lm=0.4)
                south = a[1] == b[1]
                if south:  # news of the night crawls along the south edge
                    u0, v0, u1, v1 = L.region(region(L, 'ticker'))
                    w, h = 8.6, 0.42
                    L.screen((u0, v0, u0 + (u1 - u0) * w / (16 * h), v1), (0, 0.125, GZ - 0.17), w, h, rot=180, intensity=2.2, light=2.4, fx='ticker', frame=0.03, depth=0.03, tint_light='#7ad8e8')
                for k in range(int(ln / 0.6)):
                    if south and abs(-ln / 2 + 0.3 + k * 0.6) < 4.5:
                        continue
                    L.box((-ln / 2 + 0.3 + k * 0.6, 0.1, GZ - 0.34), (0.035, 0.03, 0.4), mat='brass', bevel=0, collide=None, lm=0.15, shadow=False)
                line(L, [(-ln / 2 + 0.05, 0.06, GZ - 0.52), (ln / 2 - 0.05, 0.06, GZ - 0.52)], VIO, 0.8, 1, 10, 0.014)


def rails(L):
    with L.chunk('gallery'):
        for s in (-1, 1):
            x = s * (GX + 0.05)
            slat_rail(L, (x, GY + 0.1, GZ), (x, 5.0, GZ), h=1.13)
            glass_rail(L, (x, 5.0, GZ), (x, 12.2, GZ), 2, h=1.13)
            slat_rail(L, (x, 12.2, GZ), (x, STY1, GZ), h=1.13)
            slat_rail(L, (s * 4.35, GY - 0.05, GZ), (s * (GX - 0.02), GY - 0.05, GZ), h=1.13)
            slat_rail(L, (s * (ST0 + 0.04), STY1 + 0.05, GZ), (s * (ST0 + 0.04), LY - 0.1, GZ), h=1.05)
            for y in (4.25, 13.4, 15.4):
                L.cover((s * (GX + 0.55), y, GZ), (0, y))
            for q in (5.4, 7.6):
                L.cover((s * q, GY - 0.6, GZ), (s * q, 20))
        glass_rail(L, (-4.35, GY - 0.05, GZ), (4.35, GY - 0.05, GZ), 2, h=1.13)
        for a, b in (((-GX + 0.1, GY - 0.17), (GX - 0.1, GY - 0.17)), ((-GX - 0.17, GY + 0.2), (-GX - 0.17, STY1 - 0.1)), ((GX + 0.17, GY + 0.2), (GX + 0.17, STY1 - 0.1))):
            floor_line(L, (*a, GZ), (*b, GZ), 0.03, GOLD, 0.34, 2, 5)


def stairs(L):
    with L.chunk('gallery'):
        for s in (-1, 1):
            xc = s * (ST0 + ST1) / 2
            L.stairs((xc, STY0, 0), ST1 - ST0 - 0.02, STN, STR, STG, mat='marble_black', nosing='brass', lm=0.6, wet=0.3)
            for k in range(STN):
                with L.at((xc, STY0 + k * STG - 0.005, (k + 1) * STR - 0.036)):
                    L._emit(_strip(ST1 - ST0 - 0.2, 0.018), GOLD, 7, group=2)
            L.area_light((xc, (STY0 + STY1) / 2, GZ / 2 + 0.14), (ST1 - ST0 - 0.3, 6.4), None, GOLD, 8.0, 2, tilt=-56.5)
            slat_rail(L, (s * (ST0 + 0.05), STY0 + 0.05, STR), (s * (ST0 + 0.05), STY1, GZ), h=1.0)
            L.tube([(s * (ST1 - 0.09), STY0 + 0.1, 1.0 + STR), (s * (ST1 - 0.09), STY1 - 1.0, 1.0 + GZ - 1.0 / STG * STR)], 0.024, 8, mat='brass', lm=0.4)
            # wall between stair and crew passage, and the passage's own doorway
            L.wall((s * (GX + 0.03), STY0 - 0.15), (s * (GX + 0.03), LY), UNDER, 0.14, mat='plaster', tint=PLUM, lm=0.8)
            L.box((s * (GX + 0.03), STY0 - 0.17, 0), (0.24, 0.1, UNDER), mat='brass', bevel=0.02, collide=None, lm=0.5)
            a, b = sorted((s * GX, s * LX))
            w = L.wall((a, CREW), (b, CREW), UNDER, 0.16, openings=[(11.0 - GX if s > 0 else LX - 11.0, 1.8, 2.5)], mat='plaster', tint=PLUM, lm=0.8)
            with L.at(w.hole(0)):
                for q in (-1, 1):
                    L.box((q * 0.942, 0, 0), (0.1, 0.24, 2.55), mat='brass', bevel=0.014, collide=None, lm=0.4)
                L.box((0, 0, 2.492), (1.98, 0.25, 0.1), mat='brass', bevel=0.014, collide=None, lm=0.4)
                L.neon_text('CREW' if s < 0 else 'CELLAR', (0, -0.1, 2.74), 0.24, MAG if s < 0 else GOLD, group=0 if s < 0 else 2, light=0.35, intensity=9)
            # stub under the landing
            L.box((xc, (STY1 + LY) / 2, 0), (ST1 - ST0 - 0.02, LY - STY1, UNDER), mat='metal_painted', tint=LACQUER, bevel=0.01, lm=0.4)
            # over the first step: the sign that keeps people out
            L.tube([(s * GX, STY0 - 0.2, 3.12), (s * (ST0 + 0.1), STY0 - 0.2, 3.12)], 0.024, 8, mat='brass', lm=0.3)
            for q in (-0.5, 0.5):
                L.tube([(xc + q, STY0 - 0.2, 3.12), (xc + q, STY0 - 0.2, 2.98)], 0.01, 5, mat='brass', lm=0.1, shadow=False)
            L.sign_box(region(L, 'sign_gallery'), (xc, STY0 - 0.14, 2.74), 1.25, 0.466, depth=0.11, intensity=3.0, light=1.0, two_sided=True, tint_light=GOLD)
        for s in (-1, 1):
            L.lathe([(0.12, 0), (0.12, 0.04), (0.07, 0.08), (0.07, 1.15), (0.1, 1.2), (0, 1.22)], (s * (ST0 + 0.05), STY0 - 0.12, 0), seg=14, bevel=0.008, mat='brass', collide='box', lm=0.5)
            tube(L, [(s * (ST0 + 0.05) + a, STY0 - 0.12 + b, 1.38 + c) for a, b, c in [(p, 0, q) for p, q, _ in ring(0.15, 20)]], GOLD, 0.5, 2, 11, 0.014, closed=True, bend=0)


def dressing(L):
    with L.chunk('gallery'):
        for s in (-1, 1):
            for y in (7.2, 13.0, 18.6):
                planter(L, (s * 11.75, y, GZ), 2.1, col=VIO, group=1)
            planter(L, (s * 6.5, 1.05, GZ), 1.7, rot=90, col=GOLD, group=2)
            # wall lamps between the lancets
            for y in (3.0, 8.3, 13.4, 18.4):
                with L.at((s * LX, y, GZ + 1.75), '-x' if s > 0 else '+x'):
                    L.box((0, -0.04, -0.2), (0.12, 0.08, 0.4), mat='brass', collide=None, bevel=0.02, lm=0.3)
                    L._emit(G.lathe([(0.055, -0.14), (0.065, 0), (0.055, 0.14), (0, 0.15)], 10).moved((0, -0.13, 0.02)), WARM, 4)
                    L.point_light((0, -0.3, 0.02), WARM, 0.5, None, 0.06, glow=False)
        for x, y, r in ((-12.2, 10.1, 60), (-12.2, 11.3, 120), (12.2, 9.6, -60), (12.2, 10.9, -120), (-12.1, 16.0, 90), (12.2, 15.6, -90)):
            L.prop('chair_lounge', (x, y, GZ), r)
        L.prop('table_round', (-11.2, 10.7, GZ), 0)
        L.prop('table_round', (11.2, 10.25, GZ), 30)
        # south wall, either end: a mouth with a microphone, and the house crest
        with L.at((-11.0, 0, GZ + 1.75), '+y'):
            L.screen(region(L, 'screen_lips'), (0, -0.04, 0), 3.0, 1.65, intensity=2.4, light=3.0, tint_light=MAG)
        with L.at((11.0, 0, GZ + 1.75), '+y'):
            disc_screen(L, region(L, 'crest_choir'), (0, -0.1, 0), 0.95, 2.0, 1.6, tint_light=GOLD, seg=36)
            L.lathe([(1.07, 0), (1.07, 0.09), (1.0, 0.13), (0.95, 0.1), (0.95, 0.02), (0, 0.02)], (0, 0, 0), (90, 0, 0), seg=36, bevel=0.008, mat='brass', lm=0.5)
        # north ends: tall drapes that take the colour of whatever is playing
        for s in (-1, 1):
            with L.at((s * 8.0, LY, GZ)):
                drape(L, (0, -0.14, 0.02), 1.7, 3.9, 7)
        with L.at((-11.0, LY, GZ)):
            drape(L, (0, -0.14, 0.02), 3.4, 3.9, 12, 0.08)
            L.neon_text('ENCORE', (0, -0.3, 2.35), 0.36, MAG, group=0, light=0.4, intensity=10)
        drape(L, (12.42, LY - 0.14, GZ + 0.02), 0.9, 3.9, 4)


def vip(L):
    with L.chunk('vip'), L.at((0, 0, GZ)):
        L.floor((-VX - 0.3, VY - 0.3), (VX + 0.3, -0.002), 0.004, 0.3, mat='marble_black', wet=0.5, lm=0.6)
        L.slab((-VX, VY), (VX, -1.35), 0.008, 0.02, mat='plaster', tint='#a3527f', collide=None, bevel=0, lm=0.7)
        L.room((-VX, VY), (VX, -T), VH + 0.05, 0.25, sides='-x+x-y', mat='plaster', tint=WINE, lm=0.8)
        L.slab((-VX - 0.3, VY - 0.3), (VX + 0.3, -0.03), VH + 0.29, 0.3, mat='plaster', tint=DUSK, lm=0.6)
        # front: brass frames, two big panes, the middle open between drapes
        for x in (-6.75, -5.35, -1.75, 1.75, 5.35, 6.75):
            L.box((x, -T / 2, 0), (0.1, T + 0.06, VH), mat='brass', bevel=0.014, collide='box', lm=0.5)
        for s in (-1, 1):
            L.box((s * 6.05, -T / 2, 0), (1.3, 0.12, VH), mat='metal_painted', tint=LACQUER, bevel=0.01, lm=0.6)
            for k in range(5):
                L.box((s * 6.05 - 0.5 + k * 0.25, -T / 2 + 0.07, 0.2), (0.04, 0.05, VH - 0.4), mat='brass', bevel=0.008, collide=None, lm=0.3)
            L.glass((s * 3.55, -T / 2, 0.09), 3.48, VH - 0.24, tint=(0.95, 0.82, 1.0))
            L.box((s * 3.55, -T / 2, 0), (3.5, 0.12, 0.08), mat='brass', bevel=0.012, lm=0.4)
            drape(L, (s * 1.42, -T - 0.12, 0.02), 0.62, VH - 0.12, 4)
        L.box((0, -T / 2, VH - 0.14), (13.5, 0.14, 0.14), mat='brass', bevel=0.014, collide=None, lm=0.5)
        L.neon_text('THE HIGH NOTE', (0, 0.1, VH + 0.22), 0.42, MAG, rot=180, group=0, light=0.4, intensity=10)
        # sofas
        for s, rot in ((-1, '+x'), (1, '-x')):
            with L.at((s * (VX - 0.05), -3.35, 0), rot):
                banquette(L, 3.6, 2.3)
            L.prop('table_round', (s * 5.15, -3.35, 0), 15)
            L.prop('bottle_tall', (s * 5.1, -3.25, 0.75), 0)
            if s < 0:
                L.prop('glass_tumbler', (s * 5.25, -3.5, 0.75), 0)
            with L.at((s * VX, -3.35, 2.1), '-x' if s > 0 else '+x'):
                L.lathe([(0.66, 0), (0.66, 0.05), (0.61, 0.07), (0, 0.05)], (0, 0, 0), (90, 0, 0), seg=30, bevel=0.006, mat='brass', lm=0.6)
                disc_screen(L, region(L, 'crest_choir'), (0, -0.075, 0), 0.6, 1.8, 2.2, 2, tint_light=GOLD, seg=30)
            for z, c, g in ((VH - 0.1, MAG, 0), (0.05, VIO, 1)):  # colour along the top and foot of the side walls
                line(L, [(s * (VX - 0.06), VY + 0.2, z), (s * (VX - 0.06), -T - 0.3, z)], c, 0.42, g, 8, 0.011)
        # the tank: moon jellies
        with L.at((0, VY, 0)):
            w, z0, h, d = 5.6, 0.86, 1.98, 0.95
            L.box((0, -0.0 + d / 2, 0), (w + 0.3, d, z0 - 0.04), mat='metal_painted', tint=LACQUER, bevel=0.018, collide=None)
            L.box((0, d / 2, z0 - 0.04), (w + 0.36, d + 0.06, 0.04), mat='brass', bevel=0.012, collide=None, lm=0.4)
            L.box((0, d / 2, z0 + h), (w + 0.36, d + 0.06, 0.3), mat='metal_painted', tint=LACQUER, bevel=0.018, collide=None)
            L.box((0, d + 0.02, z0 + h), (w + 0.38, 0.05, 0.04), mat='brass', bevel=0.012, collide=None, lm=0.4)
            for x in (-w / 2 - 0.09, w / 2 + 0.09):
                L.box((x, d / 2, z0), (0.16, d, h), mat='metal_painted', tint=LACQUER, bevel=0.012, collide=None)
            L.collider((0, d / 2 - 0.06, 0), (w + 0.36, d - 0.1, z0 + h + 0.3), surface='metal')
            with L.at((0, d - 0.03, 0), 180):
                L.glass((0, 0, z0), w, h, kind='tank', tint=(0.6, 0.95, 1.0))
                L.glow_panel((0, d - 0.12, z0 + h / 2), w, h, col='#1497c8', intensity=0.9, light=5.0)
                L.glow_panel((0, d / 2, z0 + h - 0.015), w - 0.1, 0.35, col=AQUA, intensity=2.2, light=0.6, tilt=90)
                for x, z, r, c in ((-2.25, 0.8, 0.2, '#b8f4ff'), (-1.3, 1.5, 0.28, '#ff9af0'), (-0.4, 0.85, 0.17, '#b8f4ff'), (0.5, 1.58, 0.24, '#d9c2ff'), (1.3, 0.95, 0.3, '#b8f4ff'), (2.25, 1.52, 0.2, '#ff9af0')):
                    jelly(L, (x, d * 0.42 + 0.12 * math.sin(x * 3), z0 + z), r, c)
                L.box((0, d / 2, z0 - 0.02), (w, d - 0.2, 0.1), mat='gravel', tint='#8fd0e8', bevel=0, collide=None, lm=0.4)
        # dais with a line of light: something worth climbing for floats here
        L.lathe([(0.72, 0), (0.72, 0.05), (0.62, 0.11), (0, 0.11)], (0, -3.7, 0), seg=28, bevel=0.01, mat='marble_black', lm=0.5)
        with L.at((0, -3.7, 0)):
            line(L, ring(0.735, 28, 0.03), GOLD, 0.3, 2, 8, 0.01, closed=True, bend=0)
        L.collider((0, -3.7, 0), (1.2, 1.2, 0.11), surface='marble')
        with L.at((0, -3.7, VH)):
            for r, z in ((1.25, -0.34), (0.85, -0.52)):
                tube(L, ring(r, 36, z), GOLD, 0.8, 2, 10, 0.014, closed=True, bend=0)
                for a in (0, 120, 240):
                    L.tube([(math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r, z), (0, 0, 0)], 0.004, 4, mat='brass', lm=0.1, shadow=False, caps=False)
        for s in (-1, 1):  # low bar tables that double as cover
            ledge(L, (s * 2.55, -1.75, 0), 1.7, 0, col=GOLD, group=2, light=0.35)
        for s in (-1, 1):
            L.lamp('pendant', (s * 5.15, -3.35, VH), WARM, light=1.0, intensity=8, drop=1.0, size=0.8, glow=False)


def jelly(L, loc, r, col):
    """Moon jelly: a glowing bell and a few trailing threads."""
    with L.at(loc):
        bell = [(0, r * 0.62), (r * 0.5, r * 0.55), (r * 0.86, r * 0.28), (r, -0.02), (r * 0.93, -0.06), (r * 0.7, 0.0)][::-1]
        g = G.lathe(bell, 14, 0, 80)
        g.c[:, :3] *= 0.45 + 0.55 * np.clip(1 - np.hypot(g.v[:, 0], g.v[:, 1]) / r, 0, 1)[:, None] ** 0.6
        L._emit(g, col, 2.0)
        for k in range(6):
            a = k * 1.05 + r * 9
            q = [(math.cos(a) * r * 0.55 + 0.05 * math.sin(4 * t + k), math.sin(a) * r * 0.4, -0.02 - t * r * (2.0 + 0.7 * (k % 3))) for t in np.linspace(0, 1, 6)]
            L._emit(G.tube(q, 0.006, 3, caps=False, scale=[1, 1, 0.9, 0.7, 0.5, 0.2]), col, 1.2)


def build(L):
    decks(L)
    rails(L)
    stairs(L)
    dressing(L)
    vip(L)
