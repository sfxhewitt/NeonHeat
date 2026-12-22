"""Reception: nine metres of black stone and dark ribs with one warm line under the lip, and the wall behind it."""
from .grid import *

DX, DY = DESK
LEN, DEEP, TOPZ = 9.0, 0.95, 1.12
BACK = 26.55                        # face of the wall behind the desk


def build(L):
    desk(L)
    backdrop(L)
    guards_room(L)


def ribs(L, w, h, r=0.05, **kw):
    """Half-round wooden ribs side by side on a wall: local x, front to -y, standing on z = 0."""
    n = round(w / (2 * r))
    pts = [(-w / 2, 0.02)]
    for i in range(n):
        c = -w / 2 + r + 2 * r * i
        pts += [(c + r * 0.94 * math.cos(a), r * 0.8 * math.sin(a)) for a in (math.pi, math.pi * 1.28, math.pi * 1.5, math.pi * 1.72)]
    pts += [(w / 2, 0.0), (w / 2, 0.02)]
    return L.prism(pts, h, bevel=0.0, mat='wood_dark', uvrot=90, collide=None, **kw)


def desk(L):
    with L.at((DX, DY, 0)), L.chunk('desk'):
        f = -DEEP / 2
        for s in (-1, 1):
            L.box((s * (LEN / 2 - 0.3), 0, 0), (0.6, DEEP, TOPZ - 0.06), mat='marble_black', bevel=0.014, collide=None)
        L.box((0, 0.06, 0.1), (LEN - 1.2, DEEP - 0.2, TOPZ - 0.16), mat='metal_painted', tint=INK, collide=None, lm=0.6)
        L.box((0, 0.06, 0), (LEN - 1.2, DEEP - 0.3, 0.1), mat='rubber', collide=None, bevel=0, lm=0.4)
        with L.at((0, f + 0.12, 0.1)):
            ribs(L, LEN - 1.2, TOPZ - 0.24, lm=1.2, tint='#fff2e2')
        L.box((0, -0.03, TOPZ - 0.06), (LEN + 0.12, DEEP + 0.16, 0.06), mat='marble_black', bevel=0.012, collide=None, lm=1.2)
        L.box((0, f + 0.06, 0.1), (LEN - 1.2, 0.05, 0.03), mat='brass', collide=None, bevel=0.006, lm=0.6)
        # the working side
        L.box((0, 0.68, 0.7), (LEN - 1.4, 0.5, 0.04), mat='wood_dark', collide=None, bevel=0.008)
        for x in (-3.7, -1.25, 1.25, 3.7):
            L.box((x, 0.68, 0), (0.05, 0.46, 0.7), mat='metal_painted', tint=INK, collide=None, lm=0.4)
        L.collider((0, 0, 0), (LEN + 0.06, DEEP + 0.06, TOPZ), surface='marble')
        L.collider((0, 0.72, 0), (LEN - 1.4, 0.5, 0.74), surface='wood')
        for x in (-3.4, -1.15, 1.15, 3.4):
            L.cover((x, 1.42, 0), (x, -9))
            L.cover((x, -0.95, 0), (x, 9))
        L.neon_tube([(-LEN / 2 + 0.62, f + 0.03, TOPZ - 0.085), (LEN / 2 - 0.62, f + 0.03, TOPZ - 0.085)], WARM, r=0.012, intensity=7, light=0.9, group=2, back=False)
        L.text('RECEPTION', (0, f - 0.108, TOPZ - 0.052), 0.042, mat='brass', depth=0.004)
    # one thin lamp above it, as long as the desk
    with L.at((DX, DY - 0.05, 2.95)), L.chunk('desk'):
        L.box((0, 0, 0), (LEN - 0.8, 0.07, 0.1), mat='metal_painted', tint=INK, collide=None, bevel=0.01, lm=0.5)
        for x in (-3.6, 3.6):
            L.tube([(x, 0, 0.1), (x, 0, H - 2.95 - 0.3)], 0.006, 5, caps=False, mat='metal_brushed', shadow=False, lm=0.15)
        with glow(L):
            for i in range(4):
                line(L, (-3.05 + i * 2.033, 0, -0.004), 2.0, col=WARM, light=0.75, intensity=6.5, w=0.05, group=2, haze=i in (1, 2))
    for i, x in enumerate((-2.5, 0.3, 2.5)):
        L.prop('monitor', (DX + x, DY + 0.7, 0.74), 180 + (8, -6, 4)[i])
    L.prop('desk_lamp', (DX - 3.75, DY + 0.05, TOPZ), 160)
    L.prop('vase', (DX + 3.8, DY + 0.02, TOPZ))
    L.prop('chair', (DX - 2.1, DY + 1.75, 0), 170)
    L.prop('chair', (DX + 1.5, DY + 1.8, 0), 200)


def backdrop(L):
    w, h, t = 8.4, 3.84, 0.4
    with L.at((0, BACK, 0)), L.chunk('desk'):
        L.box((0, t / 2 + 0.02, 0), (w - 0.06, t, h), mat='metal_painted', tint=INK, lm=0.5)
        n = 5
        for i in range(n):
            for z, dz in ((0.12, 2.42), (2.55, h - 2.56)):
                L.box((-w / 2 + w * (i + 0.5) / n, 0, z), (w / n - 0.014, 0.06, dz - 0.014), mat='marble_white', vary=0.04, uv='own', collide=None, bevel=0.01, lm=1.1)
        for s in (-1, 1):
            L.box((s * (w / 2 + 0.02), t / 2, 0), (0.05, t + 0.08, h), mat='metal_brushed', collide=None, bevel=0.01, uvrot=90, lm=0.6)
        L.text('KUROGANE', (0, -0.07, 2.72), 0.52, mat='metal_brushed', depth=0.045, lm=0.6)
    with glow(L):                                            # light falls down the stone from under the mezzanine
        line(L, (0, BACK - 0.16, 3.79), w - 0.2, col=WARM, light=0.62, intensity=4.0, w=0.05, group=2)


def guards_room(L):
    """Behind the wall: a plain staff corridor, out of sight of the hall. Where the tower keeps its people."""
    with L.chunk('desk'):
        with L.at((0, D - 0.06, 0)):
            for x in (-2.2, 2.2):
                L.door((x, 0, 0), 1.1, 2.2, style='panel', tint=GRAPH, frame_tint=INK)
            L.door((9.6, 0, 0), 1.7, 2.3, style='panel', tint=GRAPH, frame_tint=INK)
        with L.at((0, BACK + 0.44, 0), '+y'):
            L.panels((0, 0, 0.1), 8.2, 2.7, cols=5, rows=1, t=0.03, mat='metal_painted', tint=MID, lm=0.5)
