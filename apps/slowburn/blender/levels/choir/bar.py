"""East side: the long bar. Its bottles make one big stained-glass window, gold at heart, violet at the edges."""
import math
import numpy as np
from nhkit import color
from dims import *
from parts import *

MID, LEN = 9.7, 10.4                            # y of its middle, length
FRONT = 10.05                                   # x of the counter


def glow(x, z):
    """Colour of a bottle by its place in the window: amber heart, rose, then violet, with a halo ring."""
    d = math.hypot(x * 0.42, (z - 2.05) * 0.95)
    stops = ((0.0, '#ffd08a'), (0.45, '#ff9a3c'), (0.85, '#ff5a4a'), (1.2, '#ff3f9e'), (1.6, '#a24bff'), (2.3, '#4d6bff'))
    for (a, c0), (b, c1) in zip(stops, stops[1:]):
        if d <= b:
            f = (d - a) / (b - a)
            return np.array(color(c0)) * (1 - f) + np.array(color(c1)) * f
    return np.array(color(stops[-1][1]))


def build(L):
    with L.chunk('bar'), L.at((LX, MID, 0), '-x'):  # local: x runs south, -y into the room
        bay = 2.04
        # cabinets under the window
        L.box((0, -0.27, 0.08), (LEN, 0.54, 0.9), mat='wood_dark', tint='#ffd9c0', bevel=0.01, collide=None)
        L.box((0, -0.25, 0), (LEN - 0.06, 0.44, 0.08), mat='rubber', bevel=0, collide=None, lm=0.2)
        for i in range(14):
            L.box((-LEN / 2 + LEN * (i + 0.5) / 14, -0.55, 0.13), (LEN / 14 - 0.05, 0.025, 0.8), mat='wood_dark', tint='#ffd9c0', vary=0.12, uv='own', bevel=0.008, collide=None, lm=0.6)
            L.box((-LEN / 2 + LEN * (i + 0.5) / 14 + 0.24, -0.575, 0.74), (0.02, 0.02, 0.14), mat='brass', bevel=0.004, collide=None, lm=0.1, shadow=False)
        L.box((0, -0.28, 0.98), (LEN + 0.04, 0.6, 0.04), mat='marble_black', bevel=0.012, collide=None, wet=0.4)
        L.collider((0, -0.28, 0), (LEN, 0.58, 1.02), surface='wood')
        L.box((0, -0.01, 1.02), (LEN, 0.02, UNDER - 1.02), mat='metal_painted', tint=INK, bevel=0, collide=None, lm=0.3)
        # five bays between brass pilasters
        for i in range(6):
            L.box((-2.5 * bay + i * bay, -0.2, 1.02), (0.1, 0.4, 2.2), mat='brass', bevel=0.014, collide='box', lm=0.6)
        L.box((0, -0.21, 3.22), (LEN, 0.44, UNDER - 3.22), mat='wood_dark', tint='#ffd9c0', bevel=0.012, collide=None)
        L.box((0, -0.45, 3.24), (LEN + 0.02, 0.05, 0.05), mat='brass', bevel=0.012, collide=None, lm=0.4)
        spots = []
        for b in range(5):
            x0 = (b - 2) * bay
            mid = b == 2
            L.glow_panel((x0, -0.03, 2.1), bay - 0.12, 2.12, col=GOLD, intensity=1.15, light=1.5, group=2)
            for r in range(5):
                z = 1.02 + r * 0.44
                if r and not (mid and r < 3):
                    L.box((x0, -0.19, z - 0.022), (bay - 0.1, 0.3, 0.016), mat='metal_brushed', bevel=0, collide=None, lm=0.2, shadow=False)
                if mid and (r in (0, 1, 2)):
                    continue
                n = 13
                for k in range(n):
                    if L.rng.random() < 0.94:
                        spots.append((x0 - bay / 2 + 0.13 + (bay - 0.26) * (k + L.rng.uniform(-0.18, 0.18)) / (n - 1), -L.rng.uniform(0.14, 0.27), z, L.rng.uniform(0.25, 0.375)))
        bottles(L, spots, glow)
        # the middle bay: loose bottles behind a glass door
        L.glass((0, -0.4, 1.03), bay - 0.13, 1.27, tint=(1.0, 0.86, 0.7))
        L.box((0, -0.4, 2.3), (bay - 0.1, 0.05, 0.05), mat='brass', bevel=0.01, collide=None, lm=0.3)
        for k in range(6):
            L.prop('bottle_tall', (-0.75 + k * 0.3, -0.2, 1.02), k * 50)
        # counter, five pendants, taps
        L.counter((0, -(LX - FRONT), 0), LEN, 0.66, 1.1, mat='wood_dark', tint='#ffd9c0', light=GOLD, group=2)
        for x in (-4.1, -2.05, 0, 2.05, 4.1):
            L.lamp('pendant', (x, -(LX - FRONT), UNDER), WARM, light=1.5, intensity=9, drop=0.86, size=0.85, glow=False)
        for x in (-2.9, 0.9, 3.4):
            y = -(LX - FRONT) + 0.12
            L.lathe([(0.07, 0), (0.07, 0.015), (0.022, 0.04), (0.022, 0.36), (0, 0.36)], (x, y, 1.1), seg=10, mat='brass', lm=0.3)
            L.tube([(x - 0.2, y, 1.42), (x + 0.2, y, 1.42)], 0.034, 8, mat='brass', lm=0.3)
            for k in (-0.14, 0, 0.14):
                L.tube([(x + k, y, 1.44), (x + k, y - 0.02, 1.62)], 0.014, 6, mat='metal_painted', tint=INK, lm=0.2, shadow=False)
                L.tube([(x + k, y - 0.03, 1.41), (x + k, y - 0.09, 1.38), (x + k, y - 0.09, 1.31)], 0.009, 5, mat='brass', lm=0.2, shadow=False)
        L.neon_text('LAST ORDERS', (0, -0.47, 2.6), 0.42, GOLD, group=2, light=0.5, intensity=10)
        L.box((0, -0.43, 2.52), (3.3, 0.03, 0.6), mat='metal_painted', tint=INK, bevel=0.008, collide=None, lm=0.4)
        L.box((0, -1.55, 0), (LEN - 0.6, 1.0, 0.02), mat='rubber', bevel=0.004, collide=None, lm=0.4)
    with L.chunk('bar'), L.at((GX - 0.1, MID, GZ - 0.22), '-x'):  # over the counter, on the edge of the gallery
        L.sign_box(region(L, 'sign_bar'), (0, 0, 0), 2.5, 0.876, depth=0.16, intensity=3.4, light=3.0, tint_light='#ffc27a')
    # loose things on and at the counter (world axes)
    for y in (5.4, 6.7, 9.7, 10.9, 12.1, 14.5):
        L.prop('stool', (9.28, y, 0), y * 37)
    for x, y in ((9.95, 5.6), (9.92, 9.75), (10.0, 10.9), (9.92, 12.2)):
        L.prop('glass_tumbler', (x, y, 1.1), y * 20)
    for x, y in ((10.12, 6.0), (10.1, 10.3), (10.15, 13.9)):
        L.prop('bottle_tall', (x, y, 1.1), y * 20)
    # south-east corner
    with L.chunk('bar'):
        with L.at((LX, 1.55, 0), '-x'):
            L.box((0, -0.03, 0.14), (2.9, 0.06, 3.0), mat='wood_dark', tint='#ffd9c0', bevel=0.01, collide=None)
            L.screen(region(L, 'menu_cocktails'), (-0.75, -0.08, 1.75), 0.92, 1.4, intensity=2.0, light=0.8, frame=0.05)
            L.screen(region(L, 'poster_seraphine_2'), (0.6, -0.08, 1.8), 0.92, 1.3, intensity=1.5, light=0.5, frame=0.04)
        L.prop('vending', (12.45, 2.35, 0), '-x')


