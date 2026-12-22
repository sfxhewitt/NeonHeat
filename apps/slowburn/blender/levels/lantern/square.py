"""Shrine Square: a flooded courtyard, cold from the floodlight, with one warm thing in it."""
import math
import numpy as np
from nhkit import geo as G
from . import parts as P, shops as S
from .row import closet

TREE = (-1.9, 40.3)
SHRINE = (-7.0, 38.9, 40)     # x, y, turned towards the mouth of the row
BY0, BY1, BZ = 42.8, 45.2, 3.5  # bridge deck


# ---------------------------------------------------------------- the warm heart
def tree(L):
    """The lantern tree. It died years ago; nobody has told it, and everybody hangs a light on it."""
    x, y = TREE
    with L.at((x, y, 0)):
        # a stone ring full of rain
        n = 10
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n + .012, 2 * math.pi * (i + 1) / n - .012
            q = [(math.cos(a) * r, math.sin(a) * r) for a, r in ((a0, 1.02), (a0, 1.4), ((a0 + a1) / 2, 1.42), (a1, 1.4), (a1, 1.02), ((a0 + a1) / 2, 1.03))]
            L.prism(q, .5, (0, 0, 0), mat='concrete', tint='#a6a8b2', vary=.1, wet=.85, bevel=.025, lm=.8)
        L.prism(G.circle(1.05, 14), .36, (0, 0, 0), mat='marble_black', tint='#aab0c8', wet=1, bevel=0, lm=.8)
        L.hull([(math.cos(a) * 1.4, math.sin(a) * 1.4, z) for a in np.linspace(0, 2 * math.pi, 10, endpoint=False) for z in (0, .5)])
        bark = dict(mat='wood_dark', tint='#cbb8ac', wet=.7)
        trunk = [(0, 0, .2), (.05, .02, .8), (-.08, .06, 1.5), (.06, -.04, 2.2), (.0, .02, 2.75)]
        L.add(G.sweep([(math.cos(a) * r, math.sin(a) * r) for a, r in zip(np.linspace(0, 2 * math.pi, 9, endpoint=False), (.3, .25, .31, .24, .3, .27, .32, .24, .28))], G.spline(trunk, 4), smooth=70, scale=np.linspace(1.12, .72, 17)), lm=.9, **bark)
        L.collider((0, 0, .3), (.56, .56, 2.5), surface='wood')
        for a in np.radians((15, 95, 160, 230, 305)):  # roots over the edge
            c, s = math.cos(a), math.sin(a)
            L.tube(G.spline([(c * .15, s * .15, .8), (c * .5, s * .5, .42), (c * .95, s * .95, .46), (c * 1.3, s * 1.3, .52), (c * 1.48, s * 1.48, .1)], 3), .09, 6, scale=np.linspace(1.3, .35, 13), lm=.5, **bark)
        u = L.rng.uniform
        tips = []
        for i, (a, lift, reach) in enumerate(((10, 1.5, 2.2), (75, 2.4, 1.7), (130, 1.3, 2.4), (185, 2.1, 1.9), (250, 1.5, 2.3), (310, 2.5, 1.6), (345, 3.1, .8))):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            z0 = 2.35 + .1 * (i % 3)
            p = [(0, 0, z0), (c * reach * .3, s * reach * .3, z0 + lift * .55), (c * reach * .62 + u(-.12, .12), s * reach * .62 + u(-.12, .12), z0 + lift * .8), (c * reach, s * reach, z0 + lift)]
            L.tube(G.spline(p, 4), .13, 7, scale=np.linspace(1.15, .28, 13), lm=.5, **bark)
            tips.append((c * reach, s * reach, z0 + lift - .02, 1))
            tips.append((c * reach * .62, s * reach * .62, z0 + lift * .79 - .05, .75))
            for k, da in enumerate((-38, 34)):  # twigs
                b = math.radians(a + da)
                o = np.array(p[2 if k else 1])
                e = o + np.array([math.cos(b) * .95, math.sin(b) * .95, .25 + .3 * k])
                L.tube([o, (o + e) / 2 + (0, 0, .14), e], .045, 5, scale=[1.1, .7, .25], lm=.25, shadow=True, **bark)
                tips.append((*(e - (0, 0, .02)), .8))
        names = ('lantern_wave', None, 'lantern_lamp', None, None, 'lantern_night', None)
        for i, (tx, ty, tz, k) in enumerate(tips):
            if i % 7 == 6:
                continue
            P.lantern(L, (tx, ty, tz), k * u(.75, 1.15), 1.9 * k, u(.1, .4), names[i % 7], intensity=u(3.0, 4.2), sway=u(-4, 4))
        for i in range(14):  # wishes on strips of paper
            tx, ty, tz, _ = tips[(i * 5) % len(tips)]
            f = u(.5, .95)
            L.add(G.box((.05, .003, .3), 0), (tx * f, ty * f, tz * .97 - .42), (0, 0, u(0, 180)), mat='plaster', tint=L.rng.choice(('#f4eede', '#f0b8c8', '#b8dcf0')), shadow=False, lm=.12)
        L._level_light('point', (0, 0, 4.3), P.PAPER, 17, None, reach=11, name='tree')
        for s, t in ((-1, 5), (1, -5)):
            L.cover((0, s * 1.85, 0), (0, s * 1.85 + t), 'high')


def stone_lamp(L, loc, k=1.0, light=1.2):
    """Squat stone lantern with a live flame-coloured window on each side."""
    with L.at(loc, None, k):
        o = dict(mat='concrete', tint='#a6a8b2', wet=.8, lm=.5)
        L.lathe([(.26, 0), (.26, .1), (.14, .16), (.11, .62), (.2, .7), (.24, .74), (.24, .8), (0, .8)], seg=8, bevel=.01, **o)
        P.boxes(L, [(sx * .13, sy * .13, .8, .06, .06, .26) for sx in (-1, 1) for sy in (-1, 1)], **o)
        for r in (0, 90, 180, 270):
            with L.at((0, 0, .93), r):
                L.glow_panel((0, -.135, 0), .2, .24, col='#ffb45e', intensity=5, light=0)
        L.point_light((0, 0, .95), '#ffa24a', light, glow=False)
        L.lathe([(.18, 1.06), (.36, 1.08), (.34, 1.13), (.12, 1.3), (.06, 1.34), (.08, 1.4), (.05, 1.47), (0, 1.5)], seg=8, bevel=.008, **o)
        L.collider((0, 0, 0), (.42, .42, 1.3))


def shrine(L):
    """The rain shrine: a black stone drop the size of a child, kept dry, which everyone agrees is the joke."""
    x, y, a = SHRINE
    with L.at((x, y, 0), a):
        st = dict(mat='concrete', tint='#a6a8b2', wet=.9)
        L.box((0, .1, 0), (3.7, 3.5, .15), bevel=.02, **st)
        L.box((0, .2, .15), (3.0, 2.8, .15), bevel=.02, **st)
        z = .3
        W = dict(mat='wood_dark', tint='#d8503a', wet=.35)
        for px in (-1.05, 1.05):
            for py in (-.65, 1.15):
                L.box((px, py, z), (.16, .16, 2.25), bevel=.015, **W)
                L.box((px, py, z), (.24, .24, .12), collide=None, mat='concrete', tint='#7d8089', wet=.8, bevel=.012)
        for py in (-.65, 1.15):
            L.box((0, py, z + 2.058), (2.7, .12, .2), collide=None, bevel=.012, **W)
        for px in (-1.05, 1.05):
            L.box((px, .25, z + 2.035), (.12, 2.4, .2), collide=None, bevel=.012, **W)
        # lattice walls, back and sides
        L.span((-1.0, 1.12, z), (1.0, 1.2, z + 2.05), 0, mat='wood_dark', tint='#8a6a5a', collide='box', lm=.8)
        for s in (-1, 1):
            L.span((s * 1.02, -.1, z), (s * 1.09, 1.1, z + 1.0), 0, mat='wood_dark', tint='#8a6a5a', collide='box', lm=.6)
            P.boxes(L, [(s * 1.055, .02 + i * .17, z + 1.0, .035, .035, 1.05) for i in range(7)], mat='wood_dark', tint='#d8503a', lm=.3)
        # the drop on its stand, lit from both sides
        L.lathe([(.44, 0), (.44, .12), (.34, .16), (.3, .5), (.4, .56), (.4, .62), (0, .62)], (0, .5, z), seg=16, bevel=.012, mat='marble_white', tint='#c8ccd6', lm=.7)
        P.turn(L, [(0, 0), (.17, .03), (.29, .14), (.33, .29), (.3, .45), (.2, .62), (.09, .8), (.03, .93), (0, 1.0)], (0, .5, z + .62), seg=22, mat='marble_black', tint='#d8e0ff', smooth=80, wet=1, lm=1)
        L.collider((0, .5, z), (.8, .8, 1.5), surface='marble')
        L.point_light((0, .1, z + 1.85), '#ffb45e', 2.6, glow=False)
        for s in (-1, 1):
            L.neon_tube([(s * .92, 1.05, z + .1), (s * .92, 1.05, z + 1.95)], P.BULB, r=.01, intensity=9, light=.7, back=False, glow=False)
        # bell rope, coin box, bowl for the rain chain
        L.tube([(0, -.5, z + 2.05), (0, -.52, z + .95)], .035, 7, mat='velvet', tint='#e8d8b8', lm=.3)
        L.sphere((0, -.5, z + 2.0), .11, 10, mat='brass', lm=.3)
        L.box((0, -.55, z), (.95, .42, .5), mat='wood_dark', tint='#9a7a68', bevel=.015, wet=.3, surface='wood')
        P.boxes(L, [(-.4 + i * .1, -.55, z + .5, .03, .4, .03) for i in range(9)], mat='wood_dark', tint='#d8503a', lm=.25)
        # roof: two slopes of dark tiles
        L.tiled_roof((-1.85, .25, z + 3.15), (1.85, .25, z + 3.15), 1.75, .78, tint='#3a4560', row=.27)
        L.tiled_roof((1.85, .25, z + 3.15), (-1.85, .25, z + 3.15), 1.75, .78, tint='#3a4560', row=.27, ridge=False)
        for s in (-1, 1):
            L.prism([(-1.35, 0), (1.35, 0), (0, .62)], .06, (s * 1.12, .25, z + 2.28), (90, 0, 90), mat='wood_dark', tint='#8a6a5a', lm=.5, bevel=.005)
            L.tube([(s * 1.72, -1.42, z + 2.32), (s * 1.72, -1.42, .3)], .018, 5, mat='brass', lm=.2)
            L.lathe([(.12, 0), (.2, .12), (.22, .2), (.18, .2), (.14, .1), (0, .08)], (s * 1.72, -1.42, .15), seg=12, mat='metal_brushed', wet=1, lm=.4)
            P.lantern(L, (s * .98, -1.2, z + 2.42), 1.05, 1.8, .08, ('lantern_wave', 'lantern_lamp')[s > 0])
        L.hull([(px, py, pz) for px in (-1.85, 1.85) for py, pz in ((-1.5, z + 2.36), (.25, z + 3.2), (2.0, z + 2.36))], 'tile')
        L.shrine_gate((0, -2.75, 0), 2.3, 2.95, tint='#c8321f')
        for s in (-1, 1):
            stone_lamp(L, (s * 1.95, -2.1, 0), 1.0, 1.5)
        L.cover((1.6, -2.6, 0), (6, -6))
        L.cover((-1.5, 2.25, 0), (-1.5, -5), 'high')


# ---------------------------------------------------------------- four sides of wet wall
def west(L):
    with L.at((-11, 38.3, 0), '+x'):
        S.facade(L, 8.6, 8.8, 'plaster', '#8f8478', [(-2.6, 1.7, 2.6, 0)], grime=.65, trim='#4a4038')
        L.shutter((1.9, 0, 0), 2.6, 2.5, tint='#6d5548', wet=.5)
        L.awning((1.9, -.02, 3.1), 3.1, 1.0, .35, stripes=('#3a4a6a', '#8a93a8'))
        for x, z, lit, who in ((-2.8, 4.6, None, None), (-.3, 4.6, '#ffb766', 'cat'), (2.6, 4.6, None, None), (-1.5, 6.7, '#ffcf96', 'plant'), (1.6, 6.7, None, None)):
            P.win(L, (x, 0, z), 1.3, 1.35, lit, 1.2, rows=2, who=who, blind=.3 if lit else 0)
        P.ac(L, (1.1, 0, 5.3))
        P.downpipe(L, -4.0, 8.3)
        P.washing(L, (-3.9, -.5, 6.5), (.5, -.5, 6.5), 6, .1, 3)
        for x in (-3.9, .5):
            L.tube([(x, 0, 6.5), (x, -.5, 6.5)], .016, 5, mat='metal_brushed', lm=.2)
    with L.at((-11, 47.8, 0), '+x'):
        S.facade(L, 10.4, 11.4, 'concrete_panel', '#858a95', [(-3.8, 2.4, 2.5, BZ)], grime=.65)
        for x, z, lit in ((-.8, 5.2, '#8fb6ff'), (1.8, 5.2, None), (4.0, 5.2, None), (-3.8, 8.0, None), (-.8, 8.0, None), (1.8, 8.0, '#ffb766'), (4.0, 8.0, None)):
            P.win(L, (x, 0, z), 1.5, 1.5, lit, 1.0, cols=3)
        L.door((4.35, -.012, 0), tint='#24413f', lamp='warm')
        P.ac(L, (.5, 0, 6.9))
        P.ac(L, (-2.3, 0, 7.1))
        L.pipe([(-4.9, -.1, 0), (-4.9, -.1, 11)], .08, tint=P.RUST, clips=1.8)
    closet(L, (-14.2, 34.8), (-11.3, 38.6), 2.95, 0, '+x')
    closet(L, (-14.2, 41.8), (-11.3, 46.4), 2.65, BZ, '+x', 'amber')


def east(L):
    with L.at((11, 38.3, 0), '-x'):
        S.facade(L, 8.6, 10.2, 'brick', '#8a7880', [], grime=.65)
        L.shutter((2.85, 0, 0), 2.6, 2.6, tint='#b85a2a', wet=.5)
        L.box((2.85, -.05, 3.02), (2.9, .1, .5), mat='metal_painted', tint='#0f3a44', collide=None, wet=.4)
        P.letters(L, 'FRESH COAT', (2.85, -.1, 3.12), .3, tint='#ff8a4a')
        L.lamp('bulkhead', (1.1, 0, 2.7), 'warm', light=1.2, glow=False)
        for x, z, lit, who in ((2.7, 5.2, None, None), (0, 5.2, '#ffb766', 'person'), (-2.7, 5.2, None, None), (2.7, 7.6, None, None), (0, 7.6, None, None), (-2.7, 7.6, '#8fb6ff', None)):
            P.win(L, (x, 0, z), 1.35, 1.45, lit, 1.2, rows=2, who=who, blind=.3 if who else 0)
        P.ac(L, (1.35, 0, 6.2))
        P.downpipe(L, 4.05, 9.7)
        L.pipe([(-4.0, -.1, 4.6), (-4.0, -.1, 9.6)], .07, tint='#5d6670', clips=1.8)
    with L.at((11, 47.8, 0), '-x'):
        S.facade(L, 10.4, 8.4, 'tiles', '#6f8290', [(3.8, 2.4, 2.5, BZ), (-.3, 1.8, 2.6, 0)], grime=.6, trim='#2c3a44')
        L.shutter((-3.4, 0, 0), 2.5, 2.5, tint='#4f6470', wet=.5)
        L.awning((-3.4, -.02, 3.1), 3.0, 1.1, .38, stripes=('#1f5a5a', '#c8d8d0'))
        L.box((3.9, -.075, 0), (2.4, .13, 2.9), mat='metal_plate', wet=.5, collide=None, bevel=.01)
        P.win(L, (1.75, 0, 4.4), 1.3, 1.4, None)
        P.win(L, (-1.0, 0, 4.4), 1.3, 1.4, '#ffcf96', 1.0, who='plant')
        P.win(L, (-3.4, 0, 4.4), 1.3, 1.4, None)
        P.ac(L, (-2.2, 0, 5.9))
        P.downpipe(L, -4.9, 7.9, tint='#4b5661')
    closet(L, (11.3, 46.2), (14.2, 49.6), 2.95, 0, '-x')
    closet(L, (11.3, 41.8), (14.2, 46.0), 2.65, BZ, '-x', 'amber')


def south(L):
    with L.at((-8.4, 34, 0), '+y'):
        S.facade(L, 5.2, 9.0, 'concrete', '#8a8d96', [], grime=.65)
        P.vending(L, (-.4, 0, 0), None, 'cyan', 1, 2.0, '#6a2a3a')
        for x, z, lit in ((-1.4, 4.7, None), (1.2, 4.7, '#ffb766'), (-1.4, 7.0, None), (1.2, 7.0, None)):
            P.win(L, (x, 0, z), 1.4, 1.35, lit, 1.1, blind=.3 if lit else 0)
        L.vent((1.5, 0, .7), .7, .5)
    with L.at((8.4, 34, 0), '+y'):
        S.facade(L, 5.2, 8.2, 'plaster', '#7f7a80', [], grime=.65)
        for x, z, lit in ((-1.3, 4.6, '#8fb6ff'), (1.3, 4.6, None), (0, 6.6, None)):
            P.win(L, (x, 0, z), 1.4, 1.35, lit, 1.0)
        P.ac(L, (0, 0, 5.2))
        S.eel_stall(L)
        P.letters(L, 'EELS (LIVELY)', (0, -.004, 3.0), .3, depth=.006, mat='plaster', tint='#9fe0ea')


# ---------------------------------------------------------------- the footbridge and its cold light
def bridge(L):
    M = dict(mat='metal_painted', tint='#3f5f66', wet=.5)
    L.slab((-11.0, BY0), (11.0, BY1), BZ, .1, mat='metal_plate', wet=.8, bevel=.008, lm=1.0)
    for y in (BY0 + .08, BY1 - .08):
        L.beam((-11, y, BZ - .09), (11, y, BZ - .09), .2, .46, lm=.8, **{k: v for k, v in M.items()})
        L.collider((0, y, BZ - .55), (22, .2, .46), surface='metal')
    for i in range(9):
        L.beam((-10.0 + i * 2.5, BY0 + .1, BZ - .1), (-10.0 + i * 2.5, BY1 - .1, BZ - .1), .12, .26, lm=.4, **M)
    P.boxes(L, [(x, y, BZ - .5, .05, .03, .38) for x in np.arange(-10.6, 10.7, 1.325) for y in (BY0 - .02, BY1 + .02)], bevel=.004, lm=.3, **M)
    for x in (-6.3, 6.7):
        for y in (BY0 + .3, BY1 - .3):
            L.column((x, y, 0), BZ - .55, .26, 'steel', mat='metal_painted', tint='#3f5f66', wet=.5)
        L.beam((x, BY0 + .1, BZ - .54), (x, BY1 - .1, BZ - .54), .3, .2, lm=.5, **M)
        for s in (-1, 1):
            L.tube([(x, 44 + s * .86, 1.9), (x, 44 - s * .7, BZ - .75)], .028, 5, mat='metal_painted', tint='#3f5f66', lm=.3)
        L.cover((x, BY1 + .35, 0), (x, 30), 'high')
        L.cover((x, BY0 - .35, 0), (x, 60), 'high')
    # rails you can fold over: 0.92 m, with gaps where the stairs arrive
    r = dict(h=.92, style='cables', mat='metal_painted', tint='#c9ced6', post=1.55, r=.024)
    L.railing([(-10.98, BY0 + .05, BZ), (9.0, BY0 + .05, BZ)], **r)
    L.railing([(-9.0, BY1 - .05, BZ), (10.98, BY1 - .05, BZ)], **r)
    # two boards on the rail to crouch behind
    for x, t in ((-5.4, 'MIND THE DROP'), (7.6, 'NO RUNNING, NO FALLING')):
        L.box((x, BY0 + .0, BZ + .04), (2.3, .05, 1.06), mat='metal_painted', tint='#1c2430', wet=.5, bevel=.01)
        P.letters(L, t, (x, BY0 - .026, BZ + .44), .26 if len(t) < 15 else .19, tint='#f0d23a', depth=.006)
        L.cover((x, BY0 + .5, BZ), (x, BY0 - 5))
    # the news, for people with nowhere to be
    P.screen(L, 'ticker', (-2.6, BY0 - .1, BZ - .315), 7.2, part=1.0, intensity=3.2, light=2.4, tint_light='#9fdcff', fx='ticker', frame=.03, depth=.08)
    # cloth hung from the girder, for the light to cut through
    for x, t in ((-9.3, '#a8242f'), (-8.4, '#a8242f'), (-7.5, '#a8242f'), (8.6, '#a8242f')):
        P.cloth(L, (x, BY0 - .06, BZ - .06), .62, 1.25, None, t, .05, 4, 4, wet=.8, shadow=True)
        L.tube([(x - .34, BY0 - .06, BZ - .05), (x + .34, BY0 - .06, BZ - .05)], .014, 5, mat='metal_brushed', lm=.2)
    for x in (-8.7, -3.75, 1.25, 8.75):
        L.lamp('tube', (x, 44, BZ - .36), P.TUBE, light=.7, size=1.3, glow=False)
    L.pipe([(-11, BY1 - .45, BZ - .5), (11, BY1 - .45, BZ - .5)], .06, tint=P.RUST, clips=2.2, flanges=False)
    # way up, east side from the south; way down, west side to the north
    for x, y, rot, side in ((10.0, 37.0, 0, 'l'), (-10.0, 51.0, 180, 'l')):
        L.stairs((x, y, 0), 1.8, 20, .175, .29, rot, mat='concrete', tint='#9a9da8', nosing='metal_brushed', wet=.8)
        with L.at((x, y, 0), rot):
            xx = -.86
            p = [(xx, .0, .175), (xx, 19 * .29, BZ), (xx, 20 * .29, BZ)]
            L.tube([G.vec(q) + (0, 0, .92) for q in p], .028, 8, mat='metal_painted', tint='#c9ced6', lm=.4)
            for i in range(0, 21, 4):
                L.tube([(xx, i * .29 + .06, min(BZ, (i + 1) * .175)), (xx, i * .29 + .06, min(BZ, (i + 1) * .175) + .92)], .02, 6, mat='metal_painted', tint='#c9ced6', lm=.3)
            L.hull([(xx + s, q[1], q[2] + z) for q in (p[0], p[1]) for s in (-.03, .03) for z in (0, .92)], 'metal')
    P.sign(L, 'icon_stairs', (8.95, 37.4, 2.75), 1.4, depth=.12, intensity=3, light=.4)
    L.tube([(8.95, 37.45, 0), (8.95, 37.45, 2.5)], .03, 6, mat='metal_brushed', lm=.3)


FLOOD = (6.9, 45.42, 8.0)
AIM = (-1.6, 36.6, 0)
_d = G.unit(np.array(AIM) - np.array(FLOOD))
LENS = tuple(np.array(FLOOD) + (0, -.18, .06) + _d * .24)  # the light starts in front of the glass, or its own housing would shade it


def flood(L):
    """The one cold light: on a mast on the bridge, over everyone's heads, raking the water."""
    x, y, z = FLOOD
    L.lathe([(.13, BZ - .5), (.13, BZ + .3), (.085, BZ + .4), (.07, z + .1), (0, z + .1)], (x, y, 0), seg=10, mat='metal_painted', tint='#c9ced6', wet=.4, lm=.5)
    L.collider((x, y, BZ), (.2, .2, 3))
    L.box((x, y - .12, BZ + .3), (.12, .3, .12), mat='metal_painted', tint=P.STEEL, collide=None, lm=.2)
    L.box((x, y, z - .02), (1.5, .09, .09), mat='metal_painted', tint=P.STEEL, collide=None)
    d = G.unit(np.array(AIM) - np.array(FLOOD))
    for i, dx in enumerate((-.52, 0, .52)):
        m = np.eye(4)
        m[:3, :3] = G.frame(d)
        m[:3, 3] = (x + dx, y - .18, z + .06)
        with L.at(m):
            L.box((0, 0, -.13), (.44, .34, .16), mat='metal_painted', tint=P.DARK, collide=None, bevel=.015, lm=.4)
            g = G.box((.38, .28, .01), 0).moved((0, 0, .036))
            L._emit(g, 'cold', 31)
            P.boxes(L, [(0, .165, .03, .44, .012, .14), (-.215, 0, .03, .012, .32, .1), (.215, 0, .03, .012, .32, .1)], mat='metal_painted', tint=P.DARK, lm=.2)
    L.cables((x, y, z), (11.0, 46.5, 7.2), 3, sag=.4)
    L.box((x + .2, y, BZ + .9), (.3, .2, .5), mat='metal_painted', tint='#5a656c', collide=None, lm=.4)


def furniture(L):
    """Low cover round the water, never in a straight line, never more than seven metres apart."""
    P.trough(L, (4.0, 38.0, 0), -6, 2.3)
    P.trough(L, (1.2, 48.3, 0), 6, 2.2)
    P.sacks(L, (-4.9, 47.2, 0), -8, tint='#8a8d98')
    L.barrier((6.9, 48.9, 0), 2.4, rot=-14, stripe=None, tint='#8b8e98')
    L.barrier((6.9, 41.0, 0), 2.0, rot=8, tint='#8b8e98')
    # a wall of old crates by the west stair
    with L.at((-8.2, 48.9, 0), 90):
        for x, z, s in ((-.42, 0, .74), (.4, 0, .74), (0.05, .74, .66)):
            L.box((x, 0, z), (s, s, s), (0, 0, L.rng.uniform(-8, 8)), mat='wood_dark', tint='#b8a088', wet=.5, bevel=.02, collide=None, lm=.6)
            P.boxes(L, [(x, -s / 2 - .01, z + q, s + .02, .03, .07) for q in (.02, s - .1)], mat='wood_dark', tint='#8a7464', lm=.3)
        L.collider((0, 0, 0), (1.6, .76, 1.05), surface='wood')


def build(L):
    with L.chunk('square'):
        tree(L)
        shrine(L)
        furniture(L)
    with L.chunk('walls'):
        west(L)
        east(L)
        south(L)
    with L.chunk('bridge'):
        bridge(L)
        flood(L)
