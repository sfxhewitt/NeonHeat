"""Mirrored lobby: cloakroom west, mirrors east, the mouth of the throat straight ahead."""
import math
from nhkit import geo as G
from dims import *
from parts import *


def coat(L, loc, tint, w=0.2, h=1.02):
    L.add(G.lathe([(0, 0), (w * 0.95, 0.02), (w * 0.8, h * 0.5), (w, h * 0.88), (w * 0.35, h), (0, h)], 9, 0, 70), (loc[0], loc[1], loc[2] - h), (0, 0, L.rng.uniform(-14, 14)), scale=(0.42, 1, 1), mat='plaster', tint=tint, lm=0.3, shadow=False)


def build(L):
    cx = (BY0 + BY1) / 2
    with L.chunk('lobby'):
        L.floor((-BX, BY0), (BX, BY1), mat='marble_black', wet=0.7, lm=0.6)
        L.floor((-1.7, BY0 - PORCH), (1.7, BY0), mat='marble_black', wet=0.9, lm=0.6)
        L.slab((-BX - 2.6, -17.5), (-BX, -12.9), 0.0, 0.2, mat='carpet', tint='#c08ab0', lm=0.5)
        L.slab((-BX - 2.6, BY0 - PORCH - 0.3), (BX + 0.3, BY1 + 0.3), BH + 0.25, 0.25, **WALL, lm=0.6)
        # shell
        with L.style(**WALL):
            walls = L.room((-BX, BY0), (BX, BY1), BH, 0.3, doors=[('-y', BX, 3.4, 2.95), ('+y', BX, TW, TH, 0, 'arch'), ('-x', 4.4, 4.2, 2.55)])
            L.wall((-BX - 2.6, -17.5), (-BX - 2.6, -12.9), BH, 0.2, align='left')
            L.wall((-BX - 2.6, -17.5), (-BX - 0.3, -17.5), BH, 0.2, align='right')
            L.wall((-BX - 2.6, -12.9), (-BX - 0.3, -12.9), BH, 0.2, align='left')
            for x, al in ((-1.7, 'left'), (1.7, 'right')):
                L.wall((x, BY0 - PORCH), (x, BY0 - 0.3), 2.95, 0.2, align=al)
            L.wall((-1.9, BY0 - PORCH), (1.9, BY0 - PORCH), 2.95, 0.2, align='right', mat='metal_painted', tint=NIGHT)
            L.slab((-1.9, BY0 - PORCH - 0.2), (1.9, BY0 - 0.02), 3.144, 0.2, **CEILING, lm=0.5)

        # ---------------- street doors, blue with the night outside
        with L.at((0, BY0 - PORCH, 0), '+y'):
            for s in (-1, 1):
                L.door((s * 0.6, 0, 0), 1.12, 2.25, style='panel', tint='#4d2438', frame_tint=INK)
                pane_of_light(L, [(math.cos(a) * 0.21, math.sin(a) * 0.21) for a in np.linspace(0, math.tau, 18, endpoint=False)], STEEL_BLUE, 1.6, 0.35, loc=(s * 0.6, -0.071, 1.62))
                L.add(G.lathe([(0.25, 0), (0.25, 0.02), (0.21, 0.03), (0.2, 0)], 18, 0.004), (s * 0.6, -0.062, 1.62), (90, 0, 0), mat='brass', lm=0.3)
                L.tube([(s * 0.13, -0.075, 0.85), (s * 0.13, -0.14, 0.85), (s * 0.13, -0.14, 1.35), (s * 0.13, -0.075, 1.35)], 0.014, 6, elbow=0.03, mat='brass', lm=0.3)
            L.glow_panel((0, -0.05, 2.64), 2.5, 0.4, col=STEEL_BLUE, intensity=1.4, light=0.9)
            for x in (-0.42, 0.42):
                L.box((x, -0.07, 2.44), (0.03, 0.04, 0.4), mat='metal_painted', tint=INK, collide=None, bevel=0.005, lm=0.3)
        L.box((0, BY0 - PORCH + 0.75, 0), (2.4, 0.9, 0.012), mat='rubber', collide=None, bevel=0.004)  # doormat

        # ---------------- panelling: timber to the shoulder, brass line, pilasters
        runs = [((BX, cx), '-x', BY1 - BY0, ()), ((-BX, (BY0 - 17.3) / 2), '+x', -17.3 - BY0, ()), ((-BX, (BY1 - 13.1) / 2), '+x', BY1 + 13.1, ()),
                ((-3.75, BY1), '-y', 3.3, ()), ((3.75, BY1), '-y', 3.3, ()), ((-3.65, BY0), '+y', 3.7, ()), ((3.65, BY0), '+y', 3.7, ())]
        for (x, y), rot, w, _ in runs:
            with L.at((x, y, 0), rot):
                L.box((0, -0.02, 0), (w - 0.02, 0.04, 0.95), mat='wood_dark', tint='#ffd9c0', collide=None, bevel=0.008)
                L.box((0, -0.035, 0), (w - 0.02, 0.07, 0.14), mat='metal_painted', tint=INK, collide=None, bevel=0.01, lm=0.5)
                L.box((0, -0.03, 0.95), (w - 0.02, 0.06, 0.035), mat='brass', collide=None, bevel=0.008, lm=0.4)
        L.trim([(-BX, BY1, BH - 0.17), (BX, BY1, BH - 0.17), (BX, BY0, BH - 0.17), (-BX, BY0, BH - 0.17)], 'cornice', 1.1, mat='marble_white', tint=BONE, closed=True)
        for s in (-1, 1):
            column(L, (s * 2.42, BY1 - 0.32, 0), BH, 0.36)

        # ---------------- mirrors: two on the east wall, one beside the throat
        for (x, y), rot, w in (((BX, -17.35), '-x', 2.3), ((BX, -13.25), '-x', 2.3), ((-3.95, BY1), '-y', 1.5)):
            with L.at((x, y, 0), rot):
                L.box((0, -0.03, 0.3), (w + 0.04, 0.05, 2.72), mat='rubber', collide=None, bevel=0, lm=0.2)
                for z in (0.22, 3.02):
                    L.box((0, -0.06, z), (w + 0.2, 0.12, 0.08), mat='brass', collide=None, bevel=0.014, lm=0.5)
                for s in (-1, 1):
                    L.box((s * (w / 2 + 0.06), -0.06, 0.3), (0.08, 0.12, 2.72), mat='brass', collide=None, bevel=0.014, lm=0.5)
                    line(L, [(s * (w / 2 + 0.115), -0.05, 0.34), (s * (w / 2 + 0.115), -0.05, 2.98)], GOLD, 0.8, 2, 7)
                L.glass((0, -0.085, 0.31), w - 0.02, 2.7, kind='mirror', tint=(0.94, 0.9, 1.0))
        with L.at((BX, cx - 0.2, 0), '-x'):  # bench between the mirrors
            L.box((0, -0.27, 0.12), (1.3, 0.46, 0.3), **VELVET, bevel=0.045, collide=None)
            L.box((0, -0.27, 0), (1.2, 0.38, 0.12), mat='brass', bevel=0.01, collide=None, lm=0.4)
            L.collider((0, -0.27, 0), (1.3, 0.46, 0.42), surface='fabric')
            L.screen(region(L, 'screen_face'), (0, -0.03, 1.95), 1.15, 1.56, intensity=2.2, light=0.9, frame=0.05, tint_light='#ffb0b8')

        # ---------------- cloakroom
        with L.at((-BX - 0.42, -15.95, 0), '+x'):  # its flap stands open at the north end
            L.counter((0, 0, 0), 2.62, 0.56, 1.08, mat='wood_dark', tint='#ffd9c0', light=GOLD, group=2)
        with L.at((-BX, -15.2, 0), '+x'):
            L.box((0, 0.14, 2.54), (4.4, 0.36, 0.1), mat='brass', collide=None, bevel=0.012, lm=0.4)
            for s in (-1, 1):
                L.box((s * 2.14, 0.14, 0), (0.1, 0.36, 2.55), mat='brass', collide=None, bevel=0.012, lm=0.4)
            L.neon_text('CLOAKS', (0, -0.05, 2.84), 0.42, GOLD, group=2, light=0.4, intensity=9)
        xs = -BX - 2.05
        L.tube([(xs, -17.3, 1.86), (xs, -13.1, 1.86)], 0.018, 8, mat='brass')
        pal = ('#2f2b3a', '#6b2744', '#1c2a44', '#8c7f6a', '#40223f', '#24333a', '#a8a1b5', '#55202a')
        for i in range(17):
            if i not in (4, 5, 11):
                coat(L, (xs, -17.05 + i * 0.235, 1.83), L.rng.choice(pal), L.rng.uniform(0.17, 0.23), L.rng.uniform(0.86, 1.2))
        L.box((xs, -15.2, 2.12), (0.42, 4.2, 0.03), mat='wood_dark', collide=None, bevel=0.006, lm=0.4)
        for y, t in ((-16.7, '#8d6b45'), (-16.1, '#3a3f58'), (-14.6, '#7a3a52'), (-13.6, '#4a4436')):
            L.lathe([(0.15, 0), (0.16, 0.02), (0.085, 0.03), (0.09, 0.11), (0, 0.13)], (xs, y, 2.15), seg=12, mat='plaster', tint=t, lm=0.2, shadow=False)  # hats
        L.lamp('pendant', (-BX - 1.15, -16.2, BH), WARM, light=1.5, drop=1.35, glow=False)
        L.lamp('pendant', (-BX - 1.15, -14.2, BH), WARM, light=1.5, drop=1.35, glow=False)

        # ---------------- moon lamp and the floor under it
        with L.at((0, -15.4, 0)):
            for r, z, tilt, c, g, li in ((1.55, 3.42, 5, VIO, 1, 0.8), (1.12, 3.5, -7, MAG, 0, 0.85), (0.68, 3.45, 9, GOLD, 2, 1.1)):
                with L.at((0, 0, z), (tilt, -tilt * 0.6, 0)):
                    tube(L, ring(r, 40), c, li, g, 9, 0.013, closed=True, bend=0)
                    L.sweep([(-0.012, 0.02), (0.012, 0.02), (0.012, 0.06), (-0.012, 0.06)], ring(r, 40), closed=True, mat='brass', lm=0.3, smooth=30, up=(0, 0, 1))
                for a in (20, 140, 260):
                    c_, s_ = math.cos(math.radians(a + r * 40)) * r, math.sin(math.radians(a + r * 40)) * r
                    L.tube([(c_, s_, z + 0.05), (c_ * 0.4, s_ * 0.4, BH)], 0.004, 4, mat='brass', lm=0.1, shadow=False, caps=False)
            # an opal moon at its heart: the one steady lamp in here
            L.lathe([(0.36, 3.58), (0.36, 3.64), (0.1, 3.7), (0.03, 3.72), (0.03, BH)][::1], seg=24, mat='brass', lm=0.3, shadow=False)
            L._emit(G.lathe([(0, 3.44), (0.2, 3.46), (0.31, 3.52), (0.345, 3.59)], 24, 0, 80), '#ffe0c4', 4.0)
            L.point_light((0, 0, 3.36), '#ffd9b8', 3.2, None, 0.3, glow=False)
            for a, b in ((1.24, 1.28), (2.5, 2.58)):
                inlay(L, a, b, (0, 0, 0))
            L.decal(region(L, 'crest_choir'), (0, 0, 0), 2.4, 2.4, floor=True)
        for s in (-1, 1):
            floor_line(L, (s * 1.36, BY0 + 0.2, 0), (s * 1.36, BY1, 0), 0.035, VIO, 0.12, 1)

        # two troughs of black reeds: the only cover in here, and the first thing anybody is thrown over
        planter(L, (3.3, -13.1, 0), 1.7, col=GOLD, group=2)
        planter(L, (-3.1, -12.7, 0), 1.7, col=GOLD, group=2)

        # ---------------- over the arch
        with L.at((0, BY1, 0), '-y'):
            L.screen(region(L, 'sign_choir'), (0, -0.1, 3.53), 2.5, 0.63, intensity=3.4, light=3.4, frame=0.03, tint_light='#ff7ad0')
            path = [(x, -0.04, z) for x, z in arch_path(TW + 0.3, TH + 0.15)]
            L.sweep([(-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05)], path, 0.01, mat='brass', smooth=30, up=(0, 1, 0), lm=0.5)
            # the new management has left a message
            L.screen(region(L, 'screen_noticed'), (4.02, -0.03, 1.95), 2.0, 1.125, intensity=2.4, light=1.1, frame=0.05, tint_light='#ff8a90')
        with L.at((-BX, -11.75, 0), '+x'):
            L.sign_box(region(L, 'sign_cloaks'), (0, 0, 2.0), 0.95, 0.563, depth=0.1, intensity=2.6, light=0.6, tint_light=GOLD)
        # steady: a soft line hidden on the cornice, so nobody gets lost between beats
        for a, b in (((-BX + 0.2, BY1 - 0.18), (BX - 0.2, BY1 - 0.18)), ((-BX + 0.18, BY0 + 0.3), (-BX + 0.18, BY1 - 0.3)), ((BX - 0.18, BY0 + 0.3), (BX - 0.18, BY1 - 0.3))):
            line(L, [(*a, BH - 0.05), (*b, BH - 0.05)], '#b09aff', 0.62, None, 4, 0.012)
    return walls
