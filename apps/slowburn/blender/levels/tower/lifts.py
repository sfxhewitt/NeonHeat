"""The lift hall: six steel lifts, a wall of cold light to stand in front of, and the way up."""
from .atrium import cladding
from .grid import *

DW, DH = 1.5, 2.35                  # lift doors
CAB = (2.5, 1.75)                   # width, depth of a cab
FLOORS = ('lift_12', 'lift_31', 'lift_40', 'lift_g', 'lift_12', 'lift_r')   # what the indicators say; the sixth goes to the roof
OPEN = {('-x', 1): 'g_lift2', ('-x', 2): 'g_lift3', ('+x', 0): 'g_lift4', ('+x', 2): 'g_lift6'}   # the ones that are more than a door
Z = MZ


def build(L):
    shell(L)
    for side in ('-x', '+x'):
        for i, y in enumerate(LIFTS):
            lift(L, side, i, y)
    light_wall(L)
    console(L)


def shell(L):
    x, y0, y1 = LX, LY0, LY1
    with L.chunk('lifts'):
        doors = [(s, LIFTS[i] - y0, DW, DH, 0.0) for s, i in OPEN]
        L.room((-x, y0), (x, y1), LH, 0.3, doors=doors, sides='-x+x+y', z=Z, mat='metal_painted', tint=INK, lm=0.6)
        L.slab((-x - 0.3, y0), (x + 0.3, y1 + 0.3), Z - 0.02, 0.3, mat='concrete', tint='#4a4f59', bevel=0, lm=0.4)
        L.span((-x, y0 + 0.02, Z - 0.02), (x, y1, Z), 0.002, mat='marble_black', collide=None, uv='own', lm=1.1)
        L.slab((-x - 0.3, y0), (x + 0.3, y1 + 0.3), Z + LH + 0.3, 0.3, mat='plaster', tint='#8a9099', lm=0.7)
        for a in (-3.0, 3.0):
            inlay(L, (a, y0 + 0.3, Z), (a, y1 - 0.45, Z))
        for y in LIFTS:
            inlay(L, (-x + 0.12, y, Z), (x - 0.12, y, Z))
        # ceiling: two long slots of light between dark blades
        for i in range(13):
            a = -x + 0.5 + i * (2 * x - 1) / 12
            if abs(abs(a) - 3.0) > 0.4:
                L.box((a, (y0 + y1) / 2, Z + LH - 0.2), (0.05, y1 - y0 - 0.2, 0.2), mat='metal_painted', tint=GRAPH, collide=None, bevel=0.006, lm=0.4)
        for s in (-1, 1):
            with L.at((s * x, 0, Z), '-x' if s > 0 else '+x'):
                k = -1 if s > 0 else 1                       # local x runs with y on the west side, against it on the east
                cuts = [y0 + 0.02] + [c for y in LIFTS for c in (y - 1.18, y + 1.18)] + [y1 - 0.02]
                for a, b in zip(cuts[0::2], cuts[1::2]):     # stone between the lifts
                    if b - a > 0.06:
                        lo, hi = sorted((k * a, k * b))
                        cladding(L, lo, hi, (0.2, LH), mat='marble_white', vary=0.04, lm=0.8)
                L.box((k * (y0 + y1) / 2, -0.025, 0), (y1 - y0 - 0.04, 0.05, 0.17), mat='metal_brushed', collide=None, lm=0.5)
        # back of the atrium wall
        with L.at((0, y0, Z), '+y'):
            for a, b in ((-x, -PW / 2 - 0.1), (PW / 2 + 0.1, x)):
                cladding(L, a, b, (0.2, LH), mat='marble_black', lm=0.7)
                L.box(((a + b) / 2, -0.03, 0), (b - a, 0.06, 0.18), mat='metal_brushed', collide=None, lm=0.4)
            L.box((0, -0.03, PH + 0.02), (PW + 0.2, 0.06, LH - PH - 0.03), mat='metal_brushed', collide=None, lm=0.5)
    with glow(L, 'glow_far'):
        for a in (-3.0, 3.0):
            line(L, (a, (y0 + y1) / 2, Z + LH - 0.05), y1 - y0 - 0.7, 90, light=1.5, intensity=5.0, w=0.12, haze=a > 0)


    with glow(L, 'glow_far'):                                # and light rising along the stone between them, as in the hall below
        for s in (-1, 1):
            for y in ((LIFTS[0] + LIFTS[1]) / 2, (LIFTS[1] + LIFTS[2]) / 2):
                line(L, (s * (x - 0.13), y, Z + 0.007), 0.3, '-x' if s > 0 else '+x', light=1.6, intensity=2.6, w=0.05, tilt=-90)
            line(L, (s * (x + PW / 2) / 2, y0 + 0.13, Z + 0.007), 3.6, '+y', light=0.7, intensity=2.8, w=0.04, tilt=-90)


def lift(L, side, i, y):
    s = 1 if side == '+x' else -1
    gate = OPEN.get((side, i))
    with L.at((s * LX, y, Z), '-x' if s > 0 else '+x'):
        with L.chunk('lifts'):
            for q in (-1, 1):                                # surround: deep steel jambs and a header
                L.box((q * (DW / 2 + 0.2), -0.05, 0), (0.4, 0.14, DH + 0.42), mat='metal_brushed', collide=None, bevel=0.014, uvrot=90, lm=0.9)
            L.box((0, -0.05, DH), (DW, 0.14, 0.42), mat='metal_brushed', collide=None, bevel=0.014, lm=0.8)
            L.box((DW / 2 + 0.2, -0.128, 1.02), (0.09, 0.02, 0.24), mat='metal_painted', tint=INK, collide=None, bevel=0.005, shadow=False, lm=0.2)
            L.box((DW / 2 + 0.2, -0.128, 1.52), (0.29, 0.02, 0.355), mat='metal_painted', tint=INK, collide=None, bevel=0.005, shadow=False, lm=0.2)
            L.box((0, 0.12, -0.012), (DW, 0.4, 0.016), mat='metal_plate', collide=None, bevel=0.003, lm=0.4)
            if gate is None:
                doors(L)
                L.collider((0, 0.05, 0), (DW, 0.1, DH), surface='metal')
        with glow(L, 'glow_far'):
            line(L, (0, -0.145, DH - 0.012), DW - 0.06, col=COLD, light=1.6, intensity=4.5, w=0.03)       # each door in its own light
            L.screen(region(FLOORS[i + (3 if s > 0 else 0)]), (DW / 2 + 0.2, -0.137, 1.7), 0.26, 0.325, intensity=2.4, light=0.12, frame=0)
            if gate:                                         # a red bar over the lifts that are coming
                L.glow_panel((0, -0.126, DH + 0.21), 0.9, 0.035, col=RED, intensity=4.5, light=0.35, group=0)
        if gate:
            cab(L, gate == 'g_lift6')
            with L.gate(gate, (0, 0.14, 0), (DW, 0.1, DH), (DW - 0.02, 0, 0), start='closed'):
                doors(L)


def doors(L):
    """Two leaves drawn as one: they meet in a dark line."""
    for q in (-1, 1):
        L.box((q * DW / 4, 0.06, 0.005), (DW / 2 - 0.008, 0.06, DH - 0.01), mat='metal_brushed', collide=None, bevel=0.006, uvrot=90)
        L.box((q * DW / 4, 0.028, 0.12), (DW / 2 - 0.16, 0.012, DH - 0.24), mat='metal_brushed', tint='#aeb4bf', collide=None, bevel=0.004, uvrot=90)


def cab(L, last):
    w, d = CAB
    y0 = 0.3                                                 # outer face of the wall
    with L.chunk('lifts'):
        o = dict(mat='metal_brushed', uvrot=90, lm=0.6)
        L.box((0, y0 + d + 0.05, -0.02), (w + 0.2, 0.1, 2.72), **o)
        for q in (-1, 1):
            L.box((q * (w / 2 + 0.05), y0 + d / 2, -0.02), (0.1, d, 2.72), **o)
        L.box((0, y0 + d / 2, 2.6), (w, d, 0.1), mat='metal_painted', tint=MID, lm=0.4)
        L.box((0, y0 + d / 2, -0.2), (w + 0.2, d, 0.2), mat='marble_black', bevel=0.002, lm=0.8)
        L.tube([(-w / 2 + 0.15, y0 + d, 0.95), (-w / 2 + 0.15, y0 + d - 0.07, 0.95), (w / 2 - 0.15, y0 + d - 0.07, 0.95), (w / 2 - 0.15, y0 + d, 0.95)], 0.018, 8, elbow=0.04, mat='metal_brushed', lm=0.3)
        if last:                                             # the last thing the tower has to say, once the doors open
            L.screen(region('screen_thanks'), (0, y0 + d - 0.09, 1.62), 1.75, 0.985, intensity=2.2, light=1.2, group=0)
    with glow(L, 'glow_far'):
        L.glow_panel((0, y0 + d / 2, 2.592), w - 0.7, d - 0.5, tilt=90, col='#ffffff' if last else COLD, intensity=5.0 if last else 2.6, light=5.5 if last else 1.6, glow=last)


def light_wall(L):
    """Frosted glass lit from behind. Everyone in this room is a silhouette until you turn round."""
    w, h = 6.4, 2.75
    with L.at((0, LY1, Z + 0.2)):
        with L.chunk('lifts'):
            for z, hh in ((-0.2, 0.2), (h, LH - h - 0.2)):
                L.box((0, -0.05, z), (w + 0.24, 0.1, hh), mat='metal_brushed', collide=None, bevel=0.01, lm=0.6)
            for i in range(5):
                x = -w / 2 + w * i / 4
                L.box((x, -0.06, 0), (0.07 if 0 < i < 4 else 0.12, 0.12, h), mat='metal_painted', tint=INK, collide=None, bevel=0.008, lm=0.5)
            for a, b in ((-LX, -w / 2 - 0.12), (w / 2 + 0.12, LX)):
                cladding(L, a, b, (0.0, LH - 0.2), mat='marble_white', lm=0.7)
                L.box(((a + b) / 2, -0.03, -0.2), (b - a, 0.06, 0.19), mat='metal_brushed', collide=None, lm=0.4)
        with glow(L, 'glow_far'):
            for i in range(4):
                L.glow_panel((-w / 2 + w * (i + 0.5) / 4, -0.012, h / 2), w / 4 - 0.07, h - 0.01, col='#a9c4ff', intensity=1.3, light=3.6, glow=i == 1)
                L._cur.parts[-1].geo.c[2:, :3] *= 0.22             # bright at the foot, gone by the top: light rises here as well


def console(L):
    """One long block of stone in the middle: the only cover in the room, and it works both ways."""
    with L.at((0, 40.1, Z)), L.chunk('lifts'):
        w, d, h = 3.4, 0.7, 1.05
        L.box((0, 0, 0), (w - 0.1, d - 0.1, 0.08), mat='metal_painted', tint=INK, collide=None, lm=0.4)
        for q in (-1, 1):
            L.box((q * w / 4, 0, 0.08), (w / 2 - 0.012, d, h - 0.12), mat='marble_white', vary=0.05, uv='own', collide=None, bevel=0.014)
        L.box((0, 0, h - 0.04), (w + 0.03, d + 0.03, 0.04), mat='metal_brushed', collide=None, bevel=0.008, lm=0.7)
        L.collider((0, 0, 0), (w, d, h), surface='marble')
        for x in (-0.85, 0.85):
            L.cover((x, 0.78, 0), (x, -9))
            L.cover((x, -0.78, 0), (x, 9))
    L.prop('vase', (-1.2, 40.1, Z + 1.05))
    L.prop('vase', (1.2, 40.1, Z + 1.05))
