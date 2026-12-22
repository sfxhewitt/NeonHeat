"""The vestibule: low, black and quiet. Revolving door, security arches, and a wall of steel that comes up behind you."""
from .grid import *

AY = -1.0                           # line of the security arches
ARCHES = (-3.1, 0.0, 3.1)


def build(L):
    shell(L)
    street_front(L)
    revolving_door(L, (0, -VD, 0))
    arches(L)
    rising_wall(L)


def shell(L):
    with L.chunk('south'):
        L.slab((-VW, -VD), (VW, 0), 0, 0.3, 0.0, mat='marble_black', lm=1.0, uv='own')
        for x in (-4.9, 4.9):
            inlay(L, (x, -VD + 0.3), (x, -0.45))
        inlay(L, (-VW + 0.3, -VD + 0.3), (VW - 0.3, -VD + 0.3))
        # side walls: tall black stones, one steel line at hand height
        for s, a, b in ((-1, (-VW, 0), (-VW, -VD - 0.3)), (1, (VW, -VD - 0.3), (VW, 0))):
            L.wall(a, b, VH, 0.3, align='right', mat='metal_painted', tint=INK, lm=0.4)
            with L.at((s * VW, -VD / 2, 0), '-x' if s > 0 else '+x'):
                L.panels((0, 0, 0.3), VD - 0.02, VH - 0.3, cols=4, rows=1, gap=0.014, t=0.05, mat='marble_black', vary=0.12, lm=0.9)
                L.box((0, -0.03, 0), (VD, 0.06, 0.28), mat='metal_brushed', collide=None, lm=0.6)
                L.box((0, -0.06, 1.02), (VD - 0.02, 0.05, 0.05), mat='metal_brushed', collide=None, bevel=0.008, lm=0.6)
        # ceiling: dark blades running towards the light
        L.slab((-VW - 0.3, -VD - 0.3), (VW + 0.3, -0.34), VH + 0.42, 0.3, mat='concrete', tint='#4a4f59', lm=0.6)
        for i in range(15):
            x = -VW + 0.5 + i * (2 * VW - 1.0) / 14
            if abs(abs(x) - 4.0) > 0.3:
                L.box((x, -VD / 2 - 0.17, VH - 0.14), (0.05, VD - 0.36, 0.25), mat='metal_painted', tint=GRAPH, collide=None, bevel=0.006, lm=0.4)
        with L.at((-VW + 0.05, -2.55, 1.86), '+x'):
            L.box((0, -0.02, -0.46), (0.72, 0.04, 0.92), mat='metal_painted', tint=INK, collide=None, bevel=0.01, lm=0.5)
            L.screen(region('notice_visitors'), (0, -0.045, 0), 0.62, 0.836, intensity=1.0, light=0.25, frame=0)
    with glow(L):
        for s in (-1, 1):                                    # and light rising along the black stone, so nobody in armour is lost against it
            line(L, (s * (VW - 0.14), -VD / 2, 0.007), VD - 0.5, '-x' if s > 0 else '+x', light=1.6, intensity=2.8, w=0.05, tilt=-90)
        for x in (-4.0, 4.0):                                # two lines that lead the eye out into the hall
            line(L, (x, -VD / 2 - 0.2, VH - 0.02), 7.0, 90, light=1.3, intensity=4.8, w=0.09)
        line(L, (0, AY - 0.72, VH - 0.16), 2 * VW - 0.3, light=1.7, intensity=5.5, w=0.07)       # and one across: the threshold


def street_front(L):
    y = -VD
    with L.chunk('south'):
        o = dict(mat='metal_painted', tint=GRAPH, collide=None, lm=0.5)
        for x in (-VW + 0.04, -5.0, -3.0, -1.72, 1.72, 3.0, 5.0, VW - 0.04):
            L.box((x, y, 0), (0.08, 0.26, VH), bevel=0.012, **o)
        for a, b in ((-VW, -1.72), (1.72, VW)):
            L.span((a, y - 0.1, 2.9), (b, y + 0.1, 2.98), **o)
            L.span((a, y - 0.1, 0), (b, y + 0.1, 0.14), mat='metal_brushed', collide=None, lm=0.5)
        L.span((-VW, y - 0.12, VH - 0.1), (VW, y + 0.12, VH + 0.1), **o)
    with panes(L):
        for a, b in ((-VW, -1.72), (1.72, VW)):
            L.glass_fixed(((a + b) / 2, y, 0.1), b - a, VH - 0.15, '+y')
        L.glass_fixed((0, y, 2.9), 3.4, VH - 2.95, '+y', collide=False)
    L.area_light((0, y - 1.9, 2.2), (13.4, 4.0), '+y', col=CITY, light=48, group=1)


def revolving_door(L, at, r=1.5, h=2.4):
    with L.at(at):
        with L.chunk('south'):
            L.lathe([(r - 0.07, h), (r + 0.09, h), (r + 0.09, h + 0.42), (r - 0.07, h + 0.42)], seg=36, bevel=0.01, mat='metal_brushed', lm=0.6)
            L.lathe([(0, h + 0.03), (r - 0.05, h + 0.03)], seg=36, mat='metal_painted', tint=INK, lm=0.5)
            L.lathe([(r, h + 0.4), (0, h + 0.4)], seg=36, mat='metal_painted', tint=INK, lm=0.2)
            L.lathe([(r + 0.09, 0), (r + 0.09, 0.012), (r - 0.05, 0.012)], seg=36, mat='metal_brushed', lm=0.5)
            L.lathe([(r - 0.05, 0.009), (0, 0.009)], seg=36, mat='rubber', lm=0.7)
            L.cylinder((0, 0, 0), 0.045, h, seg=12, mat='metal_brushed', bevel=0.004, lm=0.4)
            for a in (45, 135, 225, 315):
                q = math.radians(a)
                L.box((math.cos(q) * r, math.sin(q) * r, 0), (0.07, 0.07, h), a, mat='metal_brushed', collide=None, bevel=0.01, uvrot=90, lm=0.4)
            for a in (24, 114, 204, 294):
                with L.at((0, 0, 0), a):
                    for z in (0.03, h - 0.1):
                        L.box((r / 2, 0, z), (r - 0.12, 0.045, 0.07), mat='metal_brushed', collide=None, bevel=0.006, lm=0.4)
                    L.box((r - 0.075, 0, 0.1), (0.045, 0.045, h - 0.2), mat='metal_brushed', collide=None, bevel=0.006, uvrot=90, lm=0.4)
                    L.tube([(r - 0.09, -0.02, 0.95), (r - 0.16, -0.07, 0.95), (r - 0.16, -0.07, 1.45), (r - 0.09, -0.02, 1.45)], 0.014, 6, elbow=0.03, mat='metal_brushed', shadow=False, lm=0.2)
        with panes(L):
            k = 4
            for side in (0, 180):
                for i in range(k):
                    a = side - 45 + 90 * (i + 0.5) / k
                    q, m = math.radians(a), r * math.cos(math.radians(45 / k))
                    L.glass_fixed((math.cos(q) * m, math.sin(q) * m, 0.02), 2 * r * math.sin(math.radians(45 / k)), h, a + 90, collide=False)
            for a in (24, 114, 204, 294):
                q = math.radians(a)
                L.glass_fixed((math.cos(q) * r / 2, math.sin(q) * r / 2, 0.1), r - 0.2, h - 0.2, a, collide=False)
        with glow(L):
            L._emit(ring(1.02, 1.12, h + 0.022), COLD, 5.0)
        L.spot_light((0, 0, h - 0.02), (0, 0, 0), COLD, 1.6, 120, glow=True)
        L.collider((0, 0, 0), (3.5, 0.5, 2.9), surface='glass')


def ring(r0, r1, z, seg=32):
    """Flat ring of light facing down."""
    import numpy as np
    from nhkit.geo import Geo
    a = np.linspace(0, 2 * math.pi, seg + 1)
    v = np.concatenate([np.c_[np.cos(a) * r, np.sin(a) * r, np.full(seg + 1, z)] for r in (r0, r1)])
    i = np.arange(seg)
    t = np.concatenate([np.c_[i, i + 1, i + seg + 2], np.c_[i, i + seg + 2, i + seg + 1]])
    n = np.tile((0, 0, -1.0), (len(v), 1))
    return Geo(v, n, None, t, n)


# ------------------------------------------------------------ security
def arches(L):
    with L.kit() as arch:                                    # clear opening 1.74 x 2.36
        for s in (-1, 1):
            L.box((s * 0.97, 0, 0), (0.2, 0.6, 2.36), mat='marble_white', bevel=0.014, uv='own', lm=1.0)
            L.box((s * 0.97, 0, 0), (0.24, 0.64, 0.09), mat='metal_painted', tint=INK, collide=None, lm=0.5)
            L.box((s * 0.863, 0, 0.09), (0.016, 0.5, 2.26), mat='metal_brushed', collide=None, bevel=0.004, lm=0.4)
        L.box((0, 0, 2.36), (2.14, 0.6, 0.3), mat='marble_white', bevel=0.014, uv='own', lm=1.0)
        for s in (-1, 1):
            L.box((0, s * 0.302, 2.44), (0.62, 0.012, 0.14), mat='rubber', collide=None, bevel=0.004, lm=0.3)
        L.box((0, 0, 0), (1.72, 0.6, 0.012), mat='metal_plate', collide=None, bevel=0.004, lm=0.5)
    with L.kit() as lit:
        for s in (-1, 1):
            with L.at((s * 0.853, 0, 1.18), '-x' if s > 0 else '+x'):
                for d in (-0.13, 0.13):
                    L.glow_panel((d, 0, 0), 0.022, 2.04, col=COLD, intensity=5.0, light=0.55)
        for r in (0, 180):
            with L.at((0, 0, 0), r):
                L.glow_panel((0, -0.31, 2.51), 0.1, 0.1, col=RED, intensity=5.0, light=0.10, group=0)
    with L.chunk('south'):
        for x in ARCHES:
            L.place(arch, (x, AY, 0), chunk='south')
        for x in (-1.55, 1.55):                              # waist-high steel between them
            L.box((x, AY, 0), (0.93, 0.34, 1.06), mat='marble_black', bevel=0.012, collide=None, lm=0.8)
            L.box((x, AY, 1.06), (0.95, 0.4, 0.04), mat='metal_brushed', bevel=0.01, collide=None, lm=0.6)
            L.collider((x, AY, 0), (0.96, 0.4, 1.1), surface='marble')
            L.cover((x, AY + 0.62, 0), (x, -9))
            L.cover((x, AY - 0.62, 0), (x, 9))
        for s in (-1, 1):
            scanner(L, (s * 5.02, AY, 0), s)
            x0, x1 = sorted((s * 5.62, s * VW))
            L.span((x0, AY - 0.2, 0), (x1, AY + 0.2, 1.06), mat='marble_black', bevel=0.012, collide=None, lm=0.8)
            L.span((x0, AY - 0.23, 1.06), (x1, AY + 0.23, 1.1), mat='metal_brushed', bevel=0.01, collide=None, lm=0.6)
            L.collider((s * 6.31, AY, 0), (1.4, 0.44, 1.1), surface='marble')
            L.cover((s * 6.2, AY + 0.65, 0), (s * 6.2, -9))
            L.cover((s * 6.2, AY - 0.65, 0), (s * 6.2, 9))
    with glow(L):
        for x in ARCHES:
            L.place(lit, (x, AY, 0), chunk='glow')


def scanner(L, loc, s):
    """Baggage scanner: a belt, a hood, two rubber curtains. Bags go through; so do people, if thrown."""
    with L.at(loc):
        L.box((0, 0, 0.1), (0.98, 2.9, 0.5), mat='metal_painted', tint=GRAPH, collide=None, bevel=0.02, lm=0.7)
        L.box((0, 0, 0), (0.86, 2.7, 0.1), mat='rubber', collide=None, bevel=0, lm=0.3)
        L.box((0, 0, 0.6), (0.7, 2.96, 0.05), mat='rubber', collide=None, bevel=0.01, lm=0.6)
        for x in (-0.43, 0.43):
            L.box((x, 0, 0.6), (0.1, 2.92, 0.07), mat='metal_brushed', collide=None, bevel=0.01, uvrot=90, lm=0.6)
        L.box((0, 0, 0.66), (1.0, 1.3, 0.72), mat='metal_brushed', collide=None, bevel=0.03, lm=0.9)
        for y in (-0.655, 0.655):
            L.box((0, y, 0.68), (0.7, 0.02, 0.42), mat='rubber', collide=None, bevel=0.003, lm=0.4)
        L.box((0, 0.1, 1.38), (0.52, 0.34, 0.05), mat='metal_painted', tint=INK, collide=None, bevel=0.01, lm=0.4)
        L.collider((0, 0, 0), (1.0, 2.94, 0.66), surface='metal')
        L.collider((0, 0, 0.6), (1.0, 1.3, 0.8), surface='metal')
        with glow(L):
            for y in (-0.652, 0.652):
                with L.at((0, y, 1.24), '-y' if y < 0 else '+y'):
                    L.glow_panel((0, -0.012, 0), 0.62, 0.02, col=COLD, intensity=4.0, light=0.12)


def rising_wall(L):
    """Flush with the floor until the hall fight starts. 1.2 m: nobody walks out, anybody can be thrown out."""
    y = -0.2
    with L.chunk('south'):
        L.span((-VW + 0.02, y - 0.14, -0.02), (VW - 0.02, y + 0.14, 0.006), 0.003, mat='metal_brushed', collide=None, lm=0.5)
    with L.gate('g_in', (0, y, 0), (2 * VW - 0.06, 0.18, 1.2), (0, 0, -1.26), start='open'):
        L.box((0, 0, 0), (2 * VW - 0.06, 0.16, 1.2), mat='metal_brushed', bevel=0.014)
        for i in range(14):
            for s in (-1, 1):
                L.box((-6.5 + i, s * 0.084, 0.12), (0.9, 0.014, 0.86), mat='metal_painted', tint=INK, bevel=0.005)
