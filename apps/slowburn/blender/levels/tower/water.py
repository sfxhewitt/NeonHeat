"""The water wall: 17 m of split slate, a steel lip, and a sheet of water that never stops falling."""
from .grid import *
from .atrium import BASIN

Y0, Y1, TOP = BASIN[1], BASIN[3], 9.7
MIDY = (Y0 + Y1) / 2


def build(L):
    slate(L)
    lip(L)


def slate(L):
    ln = Y1 - Y0
    with L.chunk('water'), L.style(mat='concrete', tint=SLATE, wet=0.95, lm=0.8):
        L.box((-W + 0.07, MIDY, 0), (0.14, ln, TOP), collide=None, bevel=0, tint='#30343c', lm=0.3)
        u = L.rng.uniform
        z = 0.02
        with L.at((-W + 0.12, MIDY, 0), '+x'):               # local x runs north, -y points into the room
            while z < TOP - 0.05:
                h = min(L.rng.choice((0.34, 0.46, 0.46, 0.62)), TOP - z)
                x = -ln / 2 - u(0, 0.8)
                while x < ln / 2 - 0.02:
                    b = min(x + u(1.1, 2.6), ln / 2)
                    b = ln / 2 if ln / 2 - b < 0.5 else b
                    a, d = max(x, -ln / 2), u(0.05, 0.17)
                    L.box(((a + b) / 2, -d / 2, z), (b - a - 0.008, d, h - 0.008), collide=None, bevel=0.016, uv='own', vary=0.16, lm=0.9 if z < 4 else 0.55)
                    x = b
                z += h
        L.collider((-W + 0.17, MIDY, 0), (0.34, ln, TOP), surface='water')
    with panes(L):                                           # the falling film: the game runs water down every fixed pane when it rains
        L.glass_fixed((-W + 0.36, MIDY, 0.01), ln - 0.02, TOP - 0.02, '+x', collide=False)
        # fixed glass takes the key light unshadowed on its film of dust: black and clear, or the whole sheet turns to white blotches
        L._cur.parts[-1].geo.c[:] = 0.0


def lip(L):
    ln = Y1 - Y0
    with L.chunk('water'):
        L.box((-W + 0.32, MIDY, TOP), (0.64, ln + 0.5, 0.6), mat='metal_brushed', collide=None, bevel=0.02, lm=0.6)
        for y in (Y0 - 0.12, Y1 + 0.12):
            L.box((-W + 0.24, y, 0), (0.48, 0.24, TOP), mat='metal_brushed', bevel=0.02, uvrot=90, lm=0.6)
    with glow(L):
        line(L, (-W + 0.52, MIDY, TOP - 0.006), ln - 0.3, '+x', light=2.2, intensity=4.5, w=0.05)
        line(L, (-W + 0.5, MIDY, TOP + 0.61), ln, '+x', light=0.9, intensity=3.0, w=0.05, tilt=-90)
    n = 6
    for i in range(n):                                       # and pools of light with gaps between them
        y = Y0 + ln * (i + 0.5) / n
        L.spot_light((-W + 0.58, y, TOP - 0.04), (-W + 0.2, y, 3.2), COLD, 260, 38, glow=False, reach=11)
