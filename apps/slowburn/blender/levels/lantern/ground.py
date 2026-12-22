"""Everything underfoot: wet asphalt, kerbs, drains, the flooded square. All main floors lie at z = 0 so that one mirror serves them;
pavements and the bar are 7 cm up, still inside the mirror's reach."""
import math
from . import parts as P

PAVE = .07
# Where water stands: (x, y, radius, depth 0..1). Kept out from under the stalls, broad where a sign wants reflecting.
POOLS = ((2.7, -11.6, 1.5, .45), (2.2, -4.4, 1.7, .5), (2.4, .8, 2.0, .45), (-.6, 5.0, 2.0, .4), (1.4, 9.4, 1.8, .42), (-1.7, 13.2, 2.0, .42), (-2.6, 18.6, 2.6, .5),
         (1.2, 23.4, 2.1, .42), (-1.2, 28.0, 2.1, .42), (.8, 32.0, 2.6, .5))


def street_wet(x, y, z):
    w = .56 + .28 * max(0, 1 - abs(abs(x) - 3.4) / .8)  # gutters
    for px, py, r, d in POOLS:
        w += d * math.exp(-((x - px) ** 2 + (y - py) ** 2) / (r * r))
    return min(1, w)


def alley_wet(x, y, z):
    w = .55 + .35 * max(0, 1 - abs(x - 2.7) / .7)
    for px, py, r, d in POOLS[:3]:
        w += d * math.exp(-((x - px) ** 2 + (y - py) ** 2) / (r * r))
    return min(1, w)


def patched(x, y, z):
    """Asphalt that has been dug up and put back by people paid by the hour."""
    n = math.sin(x * 1.7 + 3) * math.sin(y * .9) + .6 * math.sin(x * .6 - y * .43)
    k = .92 + .16 * n
    return (k, k * .99, k * 1.04)


def flooded(x, y, z):
    edge = max(0, 1 - min(11 - abs(x), y - 34, 53 - y) / 1.6)
    return min(1, .98 - .22 * edge)


def manhole(L, x, y, r=.34, a=0):
    L.lathe([(0, .012), (r * .3, .012), (r * .3, .006), (r * .56, .006), (r * .56, .012), (r * .86, .012), (r * .86, .004), (r, .004), (r, .012), (r * 1.13, .012), (r * 1.16, 0)][::-1], (x, y, 0), a, seg=20, mat='metal_plate', wet=.8, shadow=False, lm=.6)


def build(L):
    with L.chunk('ground'):
        L.floor((.9, -15.0), (4.5, 0), mat='asphalt', wet=alley_wet, tint=patched, divide=1.4)
        L.floor((-3.9, 0), (3.9, 34), mat='asphalt', wet=street_wet, tint=patched, divide=1.5)
        for s in (-1, 1):
            lo, hi = (min(s * 3.9, s * 5.6), 0), (max(s * 3.9, s * 5.6), 34)
            L.slab(lo, hi, PAVE, .3, mat='paving', wet=.82, lm=1.0, bevel=0)
            y = 0
            while y < 34:  # kerb stones, some of them dropped
                n = L.rng.choice((1.5, 1.5, 1.9, 1.1))
                n = min(n, 34 - y)
                L.box((s * 3.86, y + n / 2, -.05), (.24, n - .012, .05 + PAVE + .008), mat='concrete', tint='#a3a5ad', vary=.12, wet=.8, bevel=.014, collide=None, lm=.7)
                y += n
            for y in (2.4, 9.0, 15.4, 24.4, 31.0):
                L.grate((s * 3.5, y, 0), .3, .9, bars=4)
        for x, y, a in ((1.0, 6.6, 20), (-.7, 21.4, 70), (3.5, -9.3, 0), (1.5, 30.2, 40), (4.4, 40.6, 10)):
            manhole(L, x, y, a=a)
        # the alley's gutter
        for y in (-12.6, -8.2, -2.2):
            L.grate((2.7, y, 0), .34, .9, bars=4)
        # threshold between the row and the square: a stone sill and the grille's track
        L.floor((-11, 34), (11, 53), mat='paving', wet=flooded, divide=1.6, tint='#c3c6d2', lm=1.2)
        L.box((0, 34.12, -.03), (11.0, .5, .038), mat='marble_black', tint='#8c90a4', wet=.9, collide=None, bevel=.004, lm=.8)
        L.box((0, 33.7, -.03), (9.6, .16, .04), mat='metal_plate', wet=.7, collide=None, bevel=.004, lm=.5)
        # the station floor: cheaper stone, polished by commuters
        L.floor((-3.0, 53), (10.0, 62.05), mat='tiles', tint='#6d7480', wet=.72, lm=1.0)


def dress(L):
    """Paint on the road, once the pictures exist."""
    with L.chunk('ground'):
        for x, y, a in ((.2, 3.4, 180), (.2, 25.6, 180), (3.4, 48.6, 180)):
            P.paste(L, 'arrow_paint', (x, y, .003), 1.0, tint='#8f949c', floor=True, spin=a, alpha=.75)
