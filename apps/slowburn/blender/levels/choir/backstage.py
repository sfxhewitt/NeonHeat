"""Behind the stage: bare brick, road cases, and the drum of light that shines out through the organ. Loading door west."""
import math
import numpy as np
from nhkit import geo as G
from dims import *
from parts import *
from lobby import coat
from loft import SLOTS, CREW_X

LAND_Y = KY0 + 1.85                             # depth of the upper landing and the back stair
FOOT = 3.4                                      # x where the back stair meets the floor


def shell(L):
    with L.chunk('back'):
        L.floor((-LX, LY), (LX, KY1), mat='concrete', tint='#8c8794', wet=0.55, lm=0.8)
        L.floor((-LX - 3.4, DOCK_Y - 3.2), (-LX, DOCK_Y + 3.2), -0.02, mat='asphalt', wet=1.0, lm=0.5)
        with L.style(mat='brick', tint='#c9bfd0', grime=0.4):
            L.room((-LX, KY0), (LX, KY1), KH, 0.3, sides='-x+x+y', doors=[('-x', DOCK_Y - KY0, DOCK_W, DOCK_H)], lm=0.8)
        L.slab((-LX - 0.3, LY + T), (LX + 0.3, KY1 + 0.3), KH + 0.25, 0.25, mat='corrugated', tint='#8a8594', lm=0.5)
        # its own skin of old plaster on the back of the hall's marble wall
        o = [(LX + s * x, 0.2, 3.3, 1.35) for x in SLOTS for s in (-1, 1)] + [(LX - CREW_X, 1.9, 2.5), (LX + CREW_X, 1.9, 2.5), (LX + CREW_X, 1.5, 2.3, GZ)]
        L.wall((-LX, KY0), (LX, KY0), KH, 0.05, openings=o, align='left', bevel=0, mat='plaster', tint=PLUM, grime=0.4, collide=False)
        for x, w in ((-8.35, 3.1), (0, 5.9), (8.35, 3.1)):
            L.box((x, KY0 + 0.062, 0), (w, 0.024, 2.1), mat='plaster', tint='#5b5268', bevel=0.004, collide=None, grime=0.5)
        # black paint to head height, scuffed, with a white line somebody measured badly
        for (x, y), rot, w in (((3.0, KY1), '-y', 19.9), ((LX, (KY0 + KY1) / 2), '-x', KY1 - KY0), ((-LX, (KY0 + DOCK_Y - DOCK_W / 2) / 2), '+x', DOCK_Y - DOCK_W / 2 - KY0 - 0.2)):
            with L.at((x, y, 0), rot):
                L.box((0, -0.012, 0), (w, 0.024, 2.1), mat='plaster', tint='#5b5268', bevel=0.004, collide=None, grime=0.5)
                L.box((0, -0.016, 2.1), (w, 0.03, 0.05), mat='plaster', tint=BONE, bevel=0.004, collide=None, lm=0.4)
        for x in (-8.5, -4.2, 0.1, 4.4, 8.7):
            L.beam((x, KY0, KH), (x, KY1, KH), 0.2, 0.32, tint='#4b4658')
        for y in (26.6, 31.0):
            L.beam((-LX, y, KH - 0.32), (LX, y, KH - 0.32), 0.16, 0.22, tint='#4b4658')
        for x in (-10.6, -6.3, 6.6, 10.9):
            L.column((x, KY1 - 0.16, 0), KH, 0.3, 'steel', mat='metal_painted', tint='#6b6478')


def landing(L):
    with L.chunk('back'):
        L.slab((FOOT + STN * STG, KY0), (LX, LAND_Y), GZ, 0.12, mat='metal_plate', wet=0.2)
        for x in (9.1, 11.0, 12.9):
            L.beam((x, KY0, GZ - 0.12), (x, LAND_Y, GZ - 0.12), 0.1, 0.16, tint=INK)
        L.box((11.0, LAND_Y - 0.04, GZ - 0.3), (3.98, 0.1, 0.32), mat='metal_painted', tint='#6b6478', collide=None, bevel=0.012)
        for x in (9.15, 12.85):
            L.column((x, LAND_Y - 0.12, 0), GZ - 0.28, 0.14, 'steel', mat='metal_painted', tint='#6b6478')
        L.stairs((FOOT, KY0 + 0.94, 0), 1.7, STN, STR, STG, rot='-x', style='metal', tint=INK, rails='', wet=0.2)
        # stairs run up towards +x: their open side is north
        slat_rail(L, (FOOT + 0.1, LAND_Y - 0.1, STR), (FOOT + STN * STG, LAND_Y - 0.1, GZ), h=1.0, cap='metal_brushed')
        slat_rail(L, (FOOT + STN * STG, LAND_Y - 0.1, GZ), (LX - 0.05, LAND_Y - 0.1, GZ), h=1.05, cap='metal_brushed')
        for k in range(0, STN, 2):
            line(L, [(FOOT + k * STG + 0.03, KY0 + 0.2, (k + 1) * STR - 0.05), (FOOT + k * STG + 0.03, LAND_Y - 0.2, (k + 1) * STR - 0.05)], AQUA, 0.12, None, 4, 0.007)
        with L.at((11.0, KY0, GZ), '+y'):
            for s in (-1, 1):
                L.box((s * 0.8, -0.03, 0), (0.1, 0.1, 2.35), mat='metal_painted', tint=INK, bevel=0.01, collide=None)
            L.box((0, -0.03, 2.3), (1.7, 0.1, 0.1), mat='metal_painted', tint=INK, bevel=0.01, collide=None)
            L.lamp('bulkhead', (0, 0, 2.62), WARM, light=0.8, glow=False)
        for s in (-1, 1):  # crew doors seen from behind
            with L.at((s * 11.0, KY0, 0), '+y'):
                for q in (-1, 1):
                    L.box((q * 1.0, -0.03, 0), (0.1, 0.1, 2.55), mat='metal_painted', tint=INK, bevel=0.01, collide=None)
                L.box((0, -0.03, 2.5), (2.1, 0.1, 0.1), mat='metal_painted', tint=INK, bevel=0.01, collide=None)


def drum(L):
    """The lantern: tubes on nine flat sides, a tall sheet of glass on the tenth, facing east."""
    R = DRUM_R
    P = [(math.cos(math.radians(a)) * R, math.sin(math.radians(a)) * R) for a in range(45, 316, 30)]
    kinds = ((MAG, 0), (KEY, None), (VIO, 1), (KEY, None))
    with L.chunk('back'), L.at((*DRUM, 0)):
        L.prism(G.circle(R + 0.3, 12, 15), 0.16, bevel=0.02, mat='metal_painted', tint=LACQUER, collide='hull', wet=0.3)
        L.lathe([(R + 0.3, 0.05), (R + 0.3, 0.09)], seg=36, mat='brass', lm=0.3)
        for z, h, gold in ((0.16, 0.12, 0), (2.72, 0.12, 0), (5.0, 0.18, 0), (5.18, 0.05, 1)):
            w = 0.05 + 0.03 * gold
            L.sweep([(-w, 0), (w, 0), (w, h), (-w, h)], [(x, y, z) for x, y in P], 0.01, closed=True, mat='brass' if gold else 'metal_painted', tint=None if gold else INK, up=(0, 0, 1), lm=0.6)
        for x, y in P:
            L.box((x, y, 0.16), (0.1, 0.1, 5.0), math.degrees(math.atan2(y, x)), mat='metal_painted', tint=INK, bevel=0.012, collide='box', lm=0.5)
        i = 0
        for k, ((x0, y0), (x1, y1)) in enumerate(zip(P, P[1:] + P[:1])):
            east = k == len(P) - 1
            ln, deg = math.hypot(x1 - x0, y1 - y0), math.degrees(math.atan2(y1 - y0, x1 - x0))
            m = 9 if east else 4
            for q in range(m):
                f = (q + 0.5) / m
                x, y = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
                col, g = kinds[i % 4]
                fx = 'chase' if g == 1 else 'steady'
                if not east:
                    tube(L, [(x, y, 0.32), (x, y, 2.68)], col, 0.13 if g is None else 0.45, g, 7, 0.02, seg=5, fx=fx)
                line(L, [(x, y, 2.88), (x, y, 4.96)], col, 0.13 if g is None else 0.45, g, 7, 0.02, seg=5, fx=fx)
                i += 1
            z0 = 2.72 if east else 0.16
            L.collider(((x0 + x1) / 2, (y0 + y1) / 2, z0), (ln, 0.08, 5.2 - z0), deg, 'metal')
            if east:
                L.box(((x0 + x1) / 2, 0, 0.17), (ln - 0.08, 0.13, 0.13), deg, mat='brass', bevel=0.012, collide='box', lm=0.4)
                L.glass(((x0 + x1) / 2, 0, 0.3), ln - 0.14, 2.4, '+x', tint=(0.85, 0.8, 1.0))
        # its floor glows, its crown hangs from the roof
        L._emit(G.lathe([(R - 0.25, 0.166), (0, 0.17)], 24), KEY, 1.6)
        L._shine(G.lathe([(R - 0.3, 0.19), (0, 0.19)], 12), KEY, 3.0, None, math.pi * (R - 0.3) ** 2)
        for a in (60, 150, 210, 300):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            L.tube([(c * R * 0.96, s * R * 0.96, 5.2), (c * R * 0.6, s * R * 0.6, KH)], 0.014, 6, mat='metal_brushed', lm=0.1, shadow=False)


def dock(L):
    w, h = DOCK_W, DOCK_H
    with L.chunk('back'):
        with L.at((-LX, DOCK_Y, 0), '+x'):
            for s in (-1, 1):
                L.box((s * (w / 2 + 0.09), -0.05, 0), (0.18, 0.12, h + 0.1), mat='metal_painted', tint='#c9a227', bevel=0.012, collide=None)
            L.box((0, -0.2, h), (w + 0.4, 0.42, 0.5), mat='metal_painted', tint='#5b5668', bevel=0.03, collide=None)
            L.sign_box(region(L, 'way_out'), (0, -0.42, h + 0.27), 1.9, 0.36, depth=0.08, intensity=3.2, light=1.6)
            for s in (-1, 1):
                L.lamp('beacon', (s * (w / 2 - 0.2), -0.3, h + 0.5), 'amber', light=0.6, glow=False)
            L.box((0, -0.9, 0), (w + 0.6, 0.14, 0.012), mat='metal_painted', tint='#c9a227', bevel=0.003, collide=None)
        # outside: wet kerb, blue street light
        x0 = -LX - 3.4
        with L.style(mat='brick', tint='#a9a6c0', lm=0.4):
            L.wall((x0, DOCK_Y - 3.2), (x0, DOCK_Y + 3.2), 4.6, 0.2, align='left')
            L.wall((x0, DOCK_Y - 3.2), (-LX - 0.3, DOCK_Y - 3.2), 4.6, 0.2, align='right')
            L.wall((x0, DOCK_Y + 3.2), (-LX - 0.3, DOCK_Y + 3.2), 4.6, 0.2, align='left')
        L.slab((x0 - 0.2, DOCK_Y - 3.4), (-LX, DOCK_Y + 3.4), 4.8, 0.2, mat='metal_painted', tint=INK, lm=0.3)
        L.box((x0 + 0.25, DOCK_Y, 0), (0.5, 6.4, 0.16), mat='concrete', wet=0.8, bevel=0.02, lm=0.4)
        with L.at((x0, DOCK_Y, 0), '+x'):
            L.glow_panel((0, -0.03, 2.4), 5.2, 1.7, col=STEEL_BLUE, intensity=1.2, light=5.0)
            for k in range(7):
                L.box((-2.6 + k * 0.867, -0.07, 1.5), (0.07, 0.1, 1.8), mat='metal_painted', tint=INK, bevel=0.008, collide=None, lm=0.2)
            L.pipe([(-2.9, -0.12, 0), (-2.9, -0.12, 4.4)], 0.07)
        for y in (-1.6, 1.6):
            L.bollard((x0 + 0.9, DOCK_Y + y, 0), light='amber')
    with L.chunk('back'), L.gate('dock', (-LX - 0.17, DOCK_Y, 0), (w, 0.1, h), (0, 0, h - 0.12), rot='+x', start='closed'):
        n = 32
        pts = []
        for i in range(n):
            z = i * h / n
            q = h / n
            pts += [(-0.03, z), (-0.055, z + q * 0.3), (-0.055, z + q * 0.62), (-0.03, z + q * 0.92)]
        m = np.array([[0, 0, 1, -w / 2], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
        L.add(G.prism([(0.0, 0), *pts, (-0.03, h), (0.0, h)], w, bevel=0, smooth=60).transformed(m), mat='corrugated', tint='#8d8a9c')
        L.box((0, -0.04, 0), (w, 0.07, 0.1), mat='metal_brushed', collide=None)


def case(L, loc, rot, w=1.15, d=0.62, h=1.08, tint='#3a3f58', cover=True):
    """Road case: ply in a colour, metal edges, corner balls, castors."""
    with L.at(loc, rot):
        z = 0.13
        L.box((0, 0, z), (w - 0.02, d - 0.02, h - z), mat='metal_painted', tint=tint, vary=0.12, bevel=0.01, collide=None, uv='own')
        e = dict(mat='metal_brushed', bevel=0, collide=None, lm=0.3)
        for zz in (z - 0.004, h - 0.26, h - 0.034):
            L.box((0, 0, zz), (w + 0.006, d + 0.006, 0.036), **e)
        for x in (-w / 2 + 0.015, w / 2 - 0.015):
            for y in (-d / 2 + 0.015, d / 2 - 0.015):
                L.box((x, y, z), (0.04, 0.04, h - z), **e)
                L.cylinder((x * 0.86, y * 0.8, 0.0), 0.05, 0.035, (0, 0, 0), seg=8, bevel=0.004, mat='rubber', lm=0.1)
                L.box((x * 0.86, y * 0.8, 0.035), (0.07, 0.07, z - 0.035), mat='metal_painted', tint=INK, bevel=0, collide=None, lm=0.1)
        for x in (-w * 0.25, w * 0.25):
            L.box((x, -d / 2 - 0.006, h * 0.52), (0.16, 0.02, 0.1), mat='rubber', bevel=0.004, collide=None, lm=0.1)
        L.decal(region(L, 'sticker_sheet'), (-w * 0.02, -d / 2 + 0.008, h * 0.42), 0.5, 0.285, spin=L.rng.uniform(-8, 8))
        L.decal(region(L, 'sticker_fragile'), (w * 0.3, d / 2 - 0.008, h * 0.45), 0.3, 0.13, rot=180, spin=L.rng.uniform(-10, 10))
        L.collider((0, 0, 0), (w, d, h), surface='metal')
        if cover:
            for s in (-1, 1):
                L.cover((0, s * (d / 2 + 0.42), 0), (0, -s * 6))


def dressing(L):
    with L.chunk('back'):
        for x, y, r, t in ((-6.4, 26.6, 82, '#5a2440'), (-6.1, 31.3, 100, '#27324e'), (-9.4, 27.0, 90, '#3a3f58'), (-9.6, 31.9, 84, '#4b3a2a'), (6.0, 28.2, 88, '#27324e'), (6.3, 31.2, 96, '#5a2440'), (10.1, 29.5, 90, '#3a3f58')):
            case(L, (x, y, 0), r, w=1.7 if abs(x) < 8 else 1.3, tint=t)
        case(L, (4.6, 32.4, 0), 4, 1.3, h=0.7, tint='#4b3a2a', cover=False)
        case(L, (4.7, 32.42, 0.7), -7, 1.1, h=0.6, tint='#5a2440', cover=False)
        # robes of a choir that has gone home
        L.tube([(6.9, 32.5, 1.85), (9.9, 32.5, 1.85)], 0.018, 8, mat='metal_brushed')
        for x in (6.9, 9.9):
            L.tube([(x, 32.5, 0.05), (x, 32.5, 1.86)], 0.018, 8, mat='metal_brushed')
            L.tube([(x, 32.2, 0.04), (x, 32.8, 0.04)], 0.018, 6, mat='metal_brushed')
        for i in range(12):
            with L.at((7.1 + i * 0.235, 32.5, 0), 90):
                coat(L, (0, 0, 1.82), '#8a2f66' if i % 3 else '#c9bccf', 0.21, 1.42)
        # dressing table with bulbs
        with L.at((LX, 28.3, 0), '-x'):
            L.box((0, -0.28, 0.72), (1.9, 0.5, 0.05), mat='wood_dark', bevel=0.01, collide=None)
            for x in (-0.9, 0.9):
                L.box((x, -0.28, 0), (0.05, 0.46, 0.72), mat='metal_painted', tint=INK, collide=None, bevel=0.006)
            L.collider((0, -0.28, 0), (1.9, 0.5, 0.77), surface='wood')
            L.box((0, -0.04, 0.95), (1.7, 0.04, 1.0), mat='marble_black', tint=(0.6, 0.6, 0.7), bevel=0.006, collide=None)
            for i in range(6):
                for z in (0.95, 1.95):
                    L._emit(G.sphere(0.036, 7).moved((-0.8 + i * 0.32, -0.08, z)), WARM, 9)
            L.point_light((0, -0.35, 1.5), WARM, 1.7, None, 0.2, glow=False)
        # stage lamps left burning on the floor: the show leaks in here too
        for x, y, tx, ty, c, g in ((-2.6, 31.9, -2.4, KY1, MAG, 0), (8.4, 31.6, 8.4, KY1, VIO, 1), (-12.1, 27.2, -LX, 27.0, VIO, 1), (12.1, 30.6, LX, 30.7, MAG, 0), (4.3, 31.8, 4.4, KY1, GOLD, 2), (-8.4, 32.0, -8.2, KY1, GOLD, 2)):
            uplight(L, (x, y, 0), (tx, ty, 2.6), c, 6.0, g, 70)
        # walls
        with L.at((0, KY1, 0), '-y'):
            L.neon_text('QUIET PLEASE', (-0.2, -0.06, 3.0), 0.42, 'red', light=0.45, plate='metal_painted')
            L.fuse_box((-4.6, -0.03, 1.7), 0.6, 0.9)
            L.pipe([(-12.6, -0.14, 0), (-12.6, -0.14, 5.4), (12.6, -0.14, 5.4)], 0.09, tint='#7a5a6a')
            L.pipe([(-12.2, -0.12, 0), (-12.2, -0.12, 5.1), (12.6, -0.12, 5.1)], 0.05, tint='#5d6670')
            L.ladder((3.3, 0, 0), 6.4, tint='#c9a227')
            L.fan((-9.4, 0, 4.2), 0.55)
            L.vent((9.0, 0, 4.1), 1.0, 0.6)
        L.duct([(-LX, 32.2, 6.2), (LX, 32.2, 6.2)], 0.6, 0.42)
        L.truss((-12.2, 32.65, 0.22), (-7.8, 32.65, 0.22), 0.42)
        L.cables((-LX, 25.4, 6.4), (LX, 25.8, 6.3), 4, sag=0.6)
        L.cables((-3.6, KY0, 5.8), (-3.0, KY1, 5.9), 3, sag=0.5)
        with L.at((LX, 0, 0), '-x'):
            L.conduit([(-31.6, 0, 0.4), (-31.6, 0, 5.2), (-26.4, 0, 5.2)])
        for x, y, ln in ((-8.4, 26.4, 1.8), (-8.4, 31.2, 1.8), (6.6, 29.8, 1.8), (10.6, 27.6, 1.8)):
            L.lamp('tube', (x, y, 5.4), 'cold', light=1.7, size=ln, glow=False)
            for q in (-0.6, 0.6):
                L.cable((x + q, y, 5.42), (x + q, y, KH - 0.05), 0)
        for t, x, y, z, r in (('crate_metal', -11.9, 25.2, 0, 8), ('crate_metal', -11.85, 25.25, 0.62, -6), ('crate_metal', 12.2, 31.9, 0, 12), ('light_stand', 3.2, 31.9, 0, 200), ('light_stand', -3.6, 31.9, 0, 160),
                              ('extinguisher', 5.0, 26.9, 0, 0), ('extinguisher', -4.4, 32.5, 0, 0), ('trash_can', 12.4, 26.9, 0, 0), ('speaker', -4.0, 25.0, 0, 0), ('speaker', -4.55, 25.05, 0, 8), ('toolbox', -9.4, 27.0, 1.09, 20)):
            L.prop(t, (x, y, z), r)
        # an old marquee and the painted moons of a show that closed
        with L.at((0, KY0, 0), '+y'):
            L.box((-6.3, -0.05, 4.62), (4.3, 0.1, 1.14), mat='wood_dark', tint='#ffd9c0', bevel=0.014, collide=None)
            L.decal(region(L, 'sign_choir'), (-6.3, -0.106, 5.19), 4.1, 1.02, tint='#a8a0ac')
            for x, r, lean, t, z in ((8.3, 1.15, -7, '#e9d9a8', 0.0), (7.2, 0.8, -10, '#b9a0d8', 0.0)):
                a = np.linspace(-2.45, 2.45, 17)
                o = [(math.cos(q) * r, math.sin(q) * r) for q in a]
                c = [(-0.42 * r + math.cos(q) * r * 0.86, math.sin(q) * r * 0.86) for q in np.linspace(2.05, -2.05, 13)]
                m = np.array([[1, 0, 0, 0], [0, 0, -1, 0.02], [0, 1, 0, 0], [0, 0, 0, 1]], float)
                with L.at((x, -0.34 if r > 1 else -0.5, r * 0.98), (lean, 0, 0)):
                    L.add(G.prism(o + c, 0.035, bevel=0.004).transformed(m), mat='plaster', tint=t, lm=0.5, grime=0.35)
        # writing on the walls: Vesper came through here
        L.decal(region(L, 'stencil_keepclear'), (-LX + 1.7, DOCK_Y, 0), 3.0, 1.0, rot=90, floor=True, tint='#e8c860')
        L.decal(region(L, 'floor_hazard'), (-LX + 0.55, DOCK_Y, 0), 4.6, 0.43, rot=90, floor=True)
        with L.at((-LX, 0, 0), '+x'):
            L.decal(region(L, 'graf_vesper'), (26.1, 0, 3.1), 2.0, 0.86)
            L.decal(region(L, 'grime_run'), (31.9, 0, 4.2), 0.9, 2.5, alpha=0.8)
            L.decal(region(L, 'poster_seraphine_2'), (32.3, -0.02, 1.75), 0.62, 0.87)
        with L.at((0, KY1, 0), '-y'):
            L.decal(region(L, 'graf_saints'), (7.9, 0, 3.55), 1.7, 1.7)
            L.decal(region(L, 'poster_wall'), (-7.6, -0.03, 1.45), 1.5, 1.02)
            L.decal(region(L, 'grime_soot'), (1.6, 0, 3.6), 2.2, 2.4, alpha=0.7)
            L.decal(region(L, 'grime_drips'), (-3.0, 0, 4.4), 2.0, 2.0, alpha=0.8)
            L.decal(region(L, 'label_voltage'), (-4.6, -0.21, 1.75), 0.3, 0.2)
        with L.at((LX, 0, 0), '-x'):
            L.decal(region(L, 'poster_mercy'), (-26.9, -0.03, 1.5), 0.6, 0.78)
            L.decal(region(L, 'graf_slogan'), (-30.2, 0, 3.3), 2.4, 1.02)
        for x, y in ((-3.5, 27.0), (4.8, 29.9), (-8.0, 29.0)):
            L.decal(region(L, 'grime_puddle'), (x, y, 0), 2.2, 2.2, floor=True, alpha=0.7)
    # crew passages under the galleries: a lamp, a shelf, cables. Foes wait here.
    with L.chunk('gallery'):
        for s in (-1, 1):
            with L.at((s * LX, 20.6, 0), '-x' if s > 0 else '+x'):
                L.shelf((1.3, 0, 0.0), 2.2, 2.2, rows=4, light=None, bottles=0, mat='metal_painted', tint='#6b6478')
                for i in range(9):
                    L.box((0.4 + (i % 3) * 0.7, -0.17, 0.03 + (i // 3) * 0.55), (0.42, 0.26, 0.3), mat='plaster', tint=('#8a6a4a', '#6a5a4a', '#4a5a6a')[i % 3], vary=0.2, bevel=0.01, collide=None, lm=0.2, uv='own')
                L.lamp('tube', (0, -2.0, UNDER), 'cold' if s < 0 else WARM, light=0.7, size=1.5, glow=False)
                L.box((-1.6, -0.09, 1.35), (0.5, 0.18, 0.7), mat='metal_painted', tint='#5d6670', bevel=0.012, collide=None)


def build(L):
    shell(L)
    landing(L)
    drum(L)
    dock(L)
    dressing(L)
    # doors that stay shut until the gallery is won
    with L.chunk('back'):
        for id, x, z, w, h in (('crew_w', -11.0, 0, 1.9, 2.5), ('crew_e', 11.0, 0, 1.9, 2.5), ('loft', 11.0, GZ, 1.5, 2.3)):
            with L.gate(id, (x, LY + T / 2, z), (w, 0.1, h), (w + 0.05 if x < 0 or z else -(w + 0.05), 0, 0), start='closed'):
                L.box((0, 0, 0.005), (w - 0.01, 0.07, h - 0.01), mat='metal_painted', tint='#6d2c4a', bevel=0.012, collide=None)
                for q in (-1, 1):
                    L.box((0, q * 0.042, 0.1), (w * 0.88, 0.016, 0.26), mat='metal_plate', bevel=0.004, collide=None)
                    L.box((0, q * 0.042, 0.55), (w * 0.8, 0.016, h - 0.85), mat='metal_painted', tint='#6d2c4a', bevel=0.006, collide=None)
                    L.box((w * 0.36, q * 0.07, 0.95), (0.04, 0.05, 0.3), mat='brass', bevel=0.01, collide=None)
