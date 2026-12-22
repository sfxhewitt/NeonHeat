"""Neon throat: ten arches of light in a tiled vault. The black floor closes every arch to an oval."""
from dims import *
from parts import *

Y0, Y1 = BY1 + 0.3, -T


def build(L):
    with L.chunk('throat'):
        L.floor((-TW / 2, BY1), (TW / 2, 0), mat='marble_black', wet=0.85, lm=0.6)
        n = 10
        step = (Y1 - Y0) / n
        # vault: one sheet, seen from inside only
        L.sweep(arch_path(TW, TH, 18), [(0, Y0 - 0.02, 0), (0, Y1 + 0.02, 0)], closed_shape=False, caps=False, smooth=30, mat='tiles', tint='#8a78b4', lm=0.9)
        for s in (-1, 1):
            L.collider((s * (TW / 2 + 0.15), (Y0 + Y1) / 2, 0), (0.3, Y1 - Y0, TH + 0.3), surface='tile')
        L.collider((0, (Y0 + Y1) / 2, TH), (TW, Y1 - Y0, 0.3), surface='tile')
        for i in range(n):
            y = Y0 + step * (i + 0.5)
            rib = [(x, y, z) for x, z in arch_path(TW - 0.02, TH - 0.01, 14)]
            L.sweep([(-0.09, -0.13), (0.05, -0.13), (0.05, 0.13), (-0.09, 0.13)], rib, 0.012, mat='metal_painted', tint=LACQUER, smooth=30, up=(0, 1, 0), lm=0.7)
            for d in (-0.115, 0.115):
                L.tube([(x, y + d, z) for x, z in arch_path(TW - 0.21, TH - 0.105, 14)], 0.011, 5, mat='brass', lm=0.3, shadow=False)
            last = i == n - 1
            g = 2 if last else (1 if i % 2 == 0 else 0)
            tube(L, [(x, y, z) for x, z in arch_path(TW - 0.27, TH - 0.135, 14)], (MAG, VIO, GOLD)[g] if not last else GOLD, 0.17, g, 11, 0.016, bend=0)
        for s in (-1, 1):
            floor_line(L, (s * 1.36, BY1, 0), (s * 1.36, 0.3, 0), 0.035, VIO, 0.1, 1)
            # skirting glow, steady: the throat never goes out
            line(L, [(s * (TW / 2 - 0.03), Y0 + 0.1, 0.05), (s * (TW / 2 - 0.03), Y1 - 0.1, 0.05)], '#b48cff', 0.1, None, 3.5, 0.008)
    # portcullis at the hall end: slides out of the pocket behind the east panelling
    with L.chunk('throat'), L.gate('throat', (0, 0.12, 0), (TW + 0.1, 0.1, TH), (TW + 0.2, 0, 0), start='open'):
        for z in (0.02, 1.02, TH - 0.12):
            L.box((0, 0, z), (TW + 0.06, 0.05, 0.08), mat='brass', collide=None, bevel=0.008)
        for i in range(19):
            x = -TW / 2 + TW * i / 18
            L.box((x, 0, 0), (0.03 if i % 3 else 0.06, 0.04, TH), mat='metal_painted' if i % 3 else 'brass', tint=INK if i % 3 else None, collide=None, bevel=0.006)
        for x in (-1.2, 0, 1.2):
            L.tube([(x + a * 0.8, -0.03, 1.95 + b * 0.8) for a, b, _ in ring(0.6, 24)], 0.022, 6, closed=True, mat='brass')
