"""Above the row: lantern strings, cables, and the gantry with the big sign that has been about to fail for eleven years."""
import math
from nhkit import geo as G
from . import parts as P

# (left y, left z, right y, right z, lanterns, sag). Strings come in pairs with dark sky between the pairs.
STRINGS = ((1.5, 5.1, 2.9, 5.5, 6, .75), (5.4, 5.6, 4.2, 5.1, 6, .7), (10.6, 6.3, 8.4, 5.6, 6, .8), (13.6, 5.2, 12.2, 5.6, 6, .7),
           (20.6, 6.7, 22.6, 6.1, 6, .7), (25.4, 5.3, 24.4, 5.6, 6, .75), (28.8, 5.7, 30.0, 5.2, 6, .7))
SIGN_Y = 33.15


def gantry(L):
    """LANTERN (lamp) ROW in magenta tube, every letter its own neon. The grille it carries shuts the row off from the square."""
    for s in (-1, 1):
        L.box((s * 5.12, 33.5, 0), (.62, .7, 7.6), mat='metal_painted', tint='#3a2230', bevel=.03, wet=.5, grime=.5)
        L.box((s * 5.12, 33.5, 0), (.76, .84, .5), mat='concrete', tint='#7d8089', bevel=.03, wet=.7, collide=None)
        for z in (2.2, 4.4):
            L.box((s * 5.12, 33.5, z), (.7, .78, .09), mat='metal_painted', tint=P.DARK, bevel=.01, collide=None)
        L.neon_tube([(s * 4.98, 33.13, .8), (s * 4.98, 33.13, 4.25)], 'magenta', group=0, light=.7, r=.012, back=False, glow=False)
        L.lamp('beacon', (s * 4.62, 33.28, 4.62), 'amber', light=1.6, group=2, fx='pulse', glow=False)
    M = dict(mat='metal_painted', tint='#2a1c28', wet=.4)
    for z in (4.62, 7.36):
        L.beam((-4.85, 33.32, z), (4.85, 33.32, z), .2, .22, **M)
    L.box((0, 33.30, 4.66), (9.66, .06, 2.5), bevel=.01, collide='box', lm=.7, **M)
    P.boxes(L, [(x, 33.25, 4.7, .05, .05, 2.45) for x in (-4.2, -2.8, -1.4, 0, 2.6, 4.2)], bevel=.004, lm=.4, **M)
    for a in range(-4, 5):
        L.tube([(a * 1.1 - .55, 33.45, 4.62), (a * 1.1 + .55, 33.45, 7.2)], .025, 5, mat='metal_painted', tint=P.STEEL, lm=.2)
    o = dict(group=0, light=1.15, intensity=12, r=.021)
    P.neon_word(L, 'LANTERN', (-2.12, SIGN_Y + .06, 5.42), .92, 'magenta', weak=(5,), **o)
    P.neon_word(L, 'ROW', (3.42, SIGN_Y + .06, 5.42), .92, 'magenta', **o)
    with L.at((1.3, SIGN_Y - .02, 5.88)):
        L.add(P.disc(.92, 28).moved((0, .04, 0)), mat='metal_painted', tint='#170d18', lm=.5)
        P.ring(L, (0, .1, 0), .96, .06, .16, 32, mat='metal_painted', tint='#3a2230')
        L.neon_tube([(math.cos(a) * .82, -.03, math.sin(a) * .82) for a in [i * math.tau / 28 for i in range(28)]], '#ffb02e', closed=True, bend=0, light=.7, r=.018, back=False, glow=False)
        L.neon_text('灯', (0, .05, -.5), 1.02, '#ffb02e', font='kanji', light=.55, intensity=11, standoff=.07)
    P.halo(L, (-4.2, SIGN_Y - .1, 5.9), (4.2, SIGN_Y - .1, 5.9), 'magenta', 26, 0, 'gantry')


def grille(L):
    """Bars across the row until the noodle bar has been dealt with. Rolls up behind the sign."""
    with L.gate('grille', (0, 33.7, 0), (9.62, .14, 4.3), (0, 0, 3.5), start='closed'):
        M = dict(mat='metal_painted', tint='#59505e', wet=.4)
        n = 58
        P.boxes(L, [(-4.75 + 9.5 * i / n, 0, .06, .022, .022, 4.2) for i in range(n + 1)], **M)
        P.boxes(L, [(0, 0, z, 9.6, .05, .07) for z in (.03, 1.1, 2.15, 3.2, 4.22)] + [(s * 4.77, 0, 0, .07, .08, 4.3) for s in (-1, 1)], bevel=.006, **M)
        L.box((0, -.05, 1.42), (1.9, .03, .56), mat='metal_painted', tint='#c9a21c', collide=None, bevel=.006)
        P.letters(L, 'SHUT. OBVIOUSLY.', (0, -.066, 1.61), .19, tint='#14120c', depth=.004)


def wires(L):
    for a, b, n, s in (((-5.45, 7.0, 6.4), (5.45, 7.7, 5.9), 3, .5), ((-5.45, 11.3, 7.6), (5.45, 11.7, 7.2), 4, .6), ((-4.25, 14.05, 7.9), (5.45, 11.9, 8.3), 4, .7), ((-4.1, 14.05, 7.9), (-5.45, 1.0, 7.2), 4, 1.0),
                       ((-4.2, 14.05, 7.9), (-5.45, 24.0, 7.4), 4, .8), ((-4.0, 14.05, 7.2), (5.45, 19.4, 6.6), 3, .6), ((-5.45, 23.9, 7.8), (5.45, 26.2, 7.0), 4, .7), ((-5.45, 31.0, 6.4), (5.45, 31.2, 6.8), 3, .5),
                       ((5.45, 2.0, 7.0), (5.45, 15.0, 6.6), 3, .5), ((5.45, 19.0, 5.6), (5.45, 31.0, 5.9), 3, .4)):
        L.cables(a, b, n, spread=.16, sag=s)


def pennants(L):
    """Paper flags for a festival that was last week, or is next week."""
    for (x0, y0, z0), (x1, y1, z1), sag in (((-5.4, 17.0, 6.6), (5.4, 15.6, 6.9), .6), ((-5.4, 7.8, 7.9), (5.4, 9.6, 7.4), .7)):
        a, b = (x0, y0, z0), (x1, y1, z1)
        L.cable(a, b, sag, .005, seg=3, n=12)
        p = G.hang(a, b, sag, 44)
        v, f = [], []
        for i in range(1, 44, 2):
            q, r = p[i], p[i + 1]
            m = (q + r) / 2
            k = len(v)
            v += [q, r, m - (0, .03, .3)]
            f += [(k, k + 1, k + 2), (k + 2, k + 1, k)]
        t = {0: '#c43a50', 1: '#d8c9a8', 2: '#2f7f8a'}
        for c in range(3):
            sel = [i for i in range(len(f)) if (i // 2) % 3 == c]
            L.add(G.from_tris(v, [f[i] for i in sel][::2], 10), mat='plaster', tint=t[c], shadow=False, lm=.15)
            L.add(G.from_tris(v, [f[i] for i in sel][1::2], 10), mat='plaster', tint=t[c], shadow=False, lm=.15)


def build(L):
    with L.chunk('over'):
        for i, (y0, z0, y1, z1, n, sag) in enumerate(STRINGS):
            P.string(L, (-5.45, y0, z0), (5.45, y1, z1), n, sag, 1.0, 2.6, first=i * 2)
        wires(L)
        pennants(L)
        gantry(L)
        P.sign(L, 'way_row', (-2.6, 32.95, 4.3), 1.0, depth=.12, intensity=2.2, light=.9)
        grille(L)
