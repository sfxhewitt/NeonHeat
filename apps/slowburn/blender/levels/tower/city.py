"""Vey City through wet glass: a forecourt, three rows of towers in the haze, a few thousand lit windows. Cheap, and never reached."""
import numpy as np
from nhkit.geo import Geo
from .grid import *

rnd = np.random.default_rng(41)


def build(L):
    forecourt(L)
    with L.chunk('city'):
        sky(L)
        row(L, -34, 11, (12, 25), 1.5, (0.62, 1.05), 0.30, '#20242e')
        row(L, -52, 12, (24, 42), 1.3, (0.8, 1.3), 0.36, '#343c4e')
        row(L, -72, 12, (34, 62), 1.1, (1.15, 1.9), 0.42, '#4a556e')
        beacons(L)


def forecourt(L):
    with L.chunk('city'), L.style(mat='paving', tint='#8a909b', wet=1.0):
        for a, b in ((-W - 3, -VW - 0.3), (VW + 0.3, W + 3)):
            L.slab((a, -16), (b, 0.0), -0.02, 0.2, bevel=0, lm=0.3)
        L.slab((-VW - 0.3, -16), (VW + 0.3, -VD - 0.0), -0.02, 0.2, bevel=0, lm=0.3)
        L.box((0, -16.3, -0.2), (2 * W + 8, 0.6, 0.95), mat='concrete_panel', tint='#6b707a', wet=0.6, lm=0.4)
        # canopy over the door
        L.span((-5.4, -12.0, 3.25), (5.4, -VD - 0.15, 3.4), 0.012, mat='metal_painted', tint=GRAPH, wet=0.5, lm=0.4)
        for x in (-4.9, 4.9):
            L.box((x, -11.7, 0), (0.14, 0.14, 3.25), mat='metal_brushed', wet=0.3, uvrot=90, lm=0.4)
        for x in (-11.4, -8.6, 8.6, 11.4):
            L.bollard((x, -13.2, -0.02), 0.85, light=COLD)
            L.store.lights[-1].volumetric = False            # too far off to deserve one of the sixteen halos
    with glow(L):
        for x in (-2.6, 2.6):
            line(L, (x, -10.0, 3.245), 3.4, 90, light=0.55, intensity=4.0, w=0.08)


def quads(L, c, w, h, col, intensity):
    """Many lit rectangles facing north (+y), one draw call. c (n, 3) centres; w, h, col per quad."""
    n = len(c)
    d = np.array([(1, -1), (-1, -1), (-1, 1), (1, 1)]) / 2.0
    v = np.repeat(c, 4, 0)
    v[:, 0] += np.tile(d[:, 0], n) * np.repeat(w, 4)
    v[:, 2] += np.tile(d[:, 1], n) * np.repeat(h, 4)
    q = np.arange(n)[:, None] * 4
    nn = np.tile((0, 1.0, 0), (n * 4, 1))
    g = Geo(v, nn, None, np.concatenate([q + (0, 1, 2), q + (0, 2, 3)]), nn, np.c_[np.repeat(col, 4, 0), np.ones(n * 4)])
    return L._emit(g, 'white', intensity)


def row(L, y, n, tall, dim, pitch, lit, tint):
    """One row of towers with their windows. dim = brightness of a window; lit = share of floors with a light on."""
    x = -46.0 * (-y / 31) ** 0.75
    span = -2 * x
    C, WW, HH, K = [], [], [], []
    for i in range(n):
        w = span / n * rnd.uniform(0.62, 0.98)
        cx = x + span * (i + 0.5) / n + rnd.uniform(-1, 1)
        h = rnd.uniform(*tall)
        L.span((cx - w / 2, y - 8, -1), (cx + w / 2, y, h), 0, collide=None, mat='concrete_panel', tint=tint, lm=0.05, shadow=False)
        if rnd.random() < 0.5:
            L.span((cx - w * 0.22, y - 6, h), (cx + w * 0.1, y - 1, h + rnd.uniform(1.5, 4)), 0, collide=None, mat='concrete_panel', tint=tint, lm=0.05, shadow=False)
        px, pz = pitch
        nx, nz = int((w - 0.8) / px), int((h - 3) / pz)
        style = rnd.random()                                 # some towers burn all night in bands, most are nearly asleep
        for k in range(nz):
            band = rnd.random() < (lit if style > 0.35 else lit * 0.35)
            for j in range(nx):
                p = 0.72 if band else 0.05
                if rnd.random() < p:
                    C.append((cx - w / 2 + 0.4 + (j + 0.5) * (w - 0.8) / nx, y + 0.05, 2.0 + (k + 0.5) * pz))
                    WW.append(px * 0.8), HH.append(pz * rnd.choice((0.4, 0.55)))
                    warm = rnd.random() < 0.16
                    b = rnd.uniform(0.25, 1.0) * (1.4 if band else 0.8)
                    K.append(np.array((1.0, 0.62, 0.30) if warm else (0.42, 0.62, 1.0)) * b)
    quads(L, np.array(C), np.array(WW), np.array(HH), np.clip(np.array(K), 0, 1), dim)


def sky(L):
    """City glow in low cloud: bright at the horizon, gone by the zenith."""
    zs = np.array([-4, 6, 16, 28, 44, 70, 110.0])
    cs = np.array([(0.34, 0.50, 0.86), (0.42, 0.62, 1.0), (0.33, 0.50, 0.88), (0.22, 0.34, 0.66), (0.11, 0.18, 0.40), (0.04, 0.07, 0.17), (0.012, 0.02, 0.06)])
    v = np.concatenate([np.c_[np.full(7, s * 130.0), np.full(7, -96.0), zs] for s in (1, -1)])
    i = np.arange(6)
    t = np.concatenate([np.c_[i, i + 7, i + 8], np.c_[i, i + 8, i + 1]])
    n = np.tile((0, 1.0, 0), (14, 1))
    L._emit(Geo(v, n, None, t, n, np.c_[np.tile(cs, (2, 1)), np.ones(14)]), 'white', 1.15)


def beacons(L):
    c = np.array([(-22, -47.5, 45.5), (14, -69.5, 60.0), (31, -47.5, 38.0), (-6.5, -30.8, 24.6)])
    quads(L, c, np.full(4, 0.7), np.full(4, 0.7), np.tile((1.0, 0.08, 0.12), (4, 1)), 5.0)
