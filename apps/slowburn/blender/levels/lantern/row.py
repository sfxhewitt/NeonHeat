"""Lantern Row itself: which shop stands where, the gaps between them, the wall behind you, and what stands in the road."""
import math
from nhkit import geo as G
from . import parts as P, shops as S
from .ground import PAVE

# (function, from y, to y, how far it steps out)
LEFT = ((S.pawn, 0, 7.2, 0), (S.tea_house, 7.2, 11.2, .16), (S.capsule, 11.2, 14.2, 0), (S.laundry, 23.8, 31.2, 0))
RIGHT = ((S.repair, 0, 7.8, 0), (S.chemist, 7.8, 11.6, .06), (S.karaoke, 11.6, 15.4, 0), (S.splat, 18.8, 26.4, 0), (S.umbrellas, 26.4, 31.0, .05))


def closet(L, lo, hi, h=3.0, z=0.0, open_side='+x', lamp='red', mat='concrete', tint='#6d6f78', floor=True):
    """Somewhere to come from: a plain dark room, open on the side where the facade has a hole. Inner faces on lo, hi."""
    (x0, y0), (x1, y1), t = lo, hi, .15
    o = dict(mat=mat, tint=tint, grime=.4, wet=.3, lm=.45)
    if '-x' not in open_side:
        L.span((x0 - t, y0 - t, z), (x0, y1 + t, z + h), 0, **o)
    if '+x' not in open_side:
        L.span((x1, y0 - t, z), (x1 + t, y1 + t, z + h), 0, **o)
    if '-y' not in open_side:
        L.span((x0, y0 - t, z), (x1, y0, z + h), 0, **o)
    if '+y' not in open_side:
        L.span((x0, y1, z), (x1, y1 + t, z + h), 0, **o)
    L.span((x0 - t, y0 - t, z + h), (x1 + t, y1 + t, z + h + .12), 0, **o)
    if floor:
        out = lambda side: 0 if side in open_side else t  # meets the pavement at the hole
        L.span((x0 - out('-x'), y0 - out('-y'), z - .2), (x1 + out('+x'), y1 + out('+y'), z), 0, mat='concrete', tint='#5b5e67', wet=.6, lm=.6)
    if lamp:
        L.point_light(((x0 + x1) / 2, (y0 + y1) / 2, z + h - .35), lamp, .9, glow=False)


def ends(L):
    """The two narrow houses at the far end, each with a hole people come out of, and the gantry's feet."""
    with L.chunk('row_l'):
        with L.at((-5.5, 32.6, 0), '+x'):
            S.facade(L, 2.8, 8.4, 'brick', '#7d7078', [(-.3, 1.7, 2.6, 0)])
            P.win(L, (0, 0, 4.5), 1.5, 1.5, '#ffb766', 1.1, cols=3, who='plant', blind=.2)
            L.box((-.3, -.06, 2.62), (2.0, .16, .14), mat='metal_painted', tint=P.WINE, collide=None, wet=.4)
            P.letters(L, 'STAFF. OR NEARLY', (-.3, -.004, 2.86), .17, depth=.006, mat='plaster', tint='#c9b27a')
        closet(L, (-8.5, 31.3), (-5.8, 33.4), 2.9, PAVE)
    with L.chunk('row_r'):
        with L.at((5.5, 32.5, 0), '-x'):
            S.facade(L, 3.0, 8.0, 'concrete_panel', '#7f8590', [(.2, 1.7, 2.6, 0)])
            P.win(L, (0, 0, 4.4), 1.5, 1.4, None, cols=3)
            P.ac(L, (.9, 0, 6.3))
            L.lamp('bulkhead', (-1.1, 0, 2.6), 'amber', light=1.2, group=2, glow=False)
        closet(L, (5.8, 31.2), (8.5, 33.4), 2.9, PAVE, '-x')


def passage(L):
    """A side alley with a bend in it: a drinks machine you can see, and whoever is waiting round the corner that you cannot."""
    with L.chunk('row_r'):
        o = dict(grime=.6, wet=.5)
        L.slab((5.8, 15.4), (10.8, 18.8), PAVE, .3, mat='asphalt', wet=.9, lm=.9, bevel=0)
        L.slab((8.2, 18.8), (10.8, 22.0), PAVE, .3, mat='asphalt', wet=.8, lm=.7, bevel=0)
        L.wall((5.8, 15.4), (11.1, 15.4), 7.6, .3, align='right', mat='marble_black', tint='#b8a8d0', **o)
        L.wall((8.2, 18.8), (5.8, 18.8), 7.6, .3, align='right', mat='brick', tint='#8a7078', **o)
        L.wall((10.8, 15.4), (10.8, 22.3), 7.6, .3, align='right', mat='concrete', tint='#7e818b', **o)
        L.wall((8.2, 22.0), (8.2, 18.81), 7.6, .3, align='right', mat='brick', tint='#8a7078', **o)
        L.wall((10.8, 22.0), (7.9, 22.0), 7.6, .3, align='right', mat='concrete', tint='#7e818b', **o)
        P.vending(L, (10.8, 17.0, PAVE), '-x', 'cyan', 1, 2.8)
        L.lamp('bulkhead', (9.6, 21.95, 2.6), 'red', light=1.0, glow=False)
        with L.at((8.6, 15.4, 0), '+y'):
            L.vent((.4, 0, 2.6), .6, .4)
            L.pipe([(1.9, -.1, 0), (1.9, -.1, 7.2)], .07, tint=P.RUST, clips=1.8)
            L.fuse_box((-.8, 0, 1.7), .5, .7)
        P.washing(L, (6.6, 15.45, 5.3), (6.9, 18.75, 5.5), 4, .15, 3)
        L.cables((5.5, 15.5, 4.4), (5.6, 18.7, 4.6), 4, sag=.3)
        L.beam((5.65, 15.4, 3.75), (5.65, 18.8, 3.75), .18, .24, tint=P.WINE)
        P.lantern(L, (5.65, 16.2, 3.5), 1.1, 1.6, .1, 'lantern_night')
        P.lantern(L, (5.65, 18.0, 3.5), 1.0, 1.5, .1)


def south(L):
    """Behind you as you step out: a big bright screen that paints everybody's back pink."""
    with L.chunk('row_l'), L.at((-2.45, 0, 0), '+y'):
        S.facade(L, 6.1, 10.8, 'concrete', '#8a8d96', [], grime=.6)
        P.screen(L, 'screen_lips', (.15, -.14, 5.95), 5.3, intensity=2.3, light=11.0, tint_light='#ff5fc4', frame=.12, depth=.14)
        for z in (4.2, 7.72):
            L.beam((-2.6, -.05, z), (2.9, -.05, z), .14, .14, tint=P.STEEL)
        L.shutter((1.3, 0, PAVE), 2.6, 2.5, tint='#7a5a64', wet=.5)
        L.door((-1.15, 0, PAVE), tint='#24413f', lamp='warm')
        L.conduit([(-2.2, 0, .4), (-2.2, 0, 3.9), (2.7, 0, 3.9)])
        P.ac(L, (-1.9, 0, 8.3))
        P.ac(L, (.6, 0, 8.3))
        P.downpipe(L, -2.86, 10.2)
        P.boxes(L, [(-2.35, -.12, PAVE, .5, .24, .9)], bevel=.02, mat='metal_painted', tint='#3e4a52', wet=.4)
    with L.chunk('row_r'):
        L.span((4.8, -.3, 0), (5.52, 0, 9.6), .012, mat='concrete_panel', tint='#8d9099', grime=.6, wet=.5)


def trike(L, loc, rot):
    """The bar's delivery trike: one wheel in front, a hot box behind, a roof against the weather."""
    with L.at(loc, rot):
        M = dict(mat='metal_painted', wet=.5)
        L.box((0, .62, .42), (1.16, 1.24, 1.02), tint=P.RED, bevel=.05, collide=None, lm=.8, **M)
        L.box((0, .62, 1.44), (1.22, 1.3, .06), tint='#e8d8b8', bevel=.02, collide=None, lm=.6, **M)
        L.box((0, .62, .36), (1.2, 1.28, .08), tint=P.DARK, collide=None, lm=.4, **M)
        for s in (-1, 1):
            P.bicycle_wheel(L, (s * .66, .66, .3), .3, .13)
            L.sheet(lambda u, v: (s * .66 + (v - .5) * .19, .66 - .37 * math.cos(math.pi * u), .3 + .37 * math.sin(math.pi * u)), 8, 1, .012, tint=P.DARK, lm=.3, **M)
            with L.at((s * .585, .62, 0), '+x' if s > 0 else '-x'):
                P.letters(L, 'SLOW BOIL', (0, 0, 1.02), .2, tint='#fff0d2', depth=.006)
                P.letters(L, 'DELIVERED EVENTUALLY', (0, 0, .82), .085, tint='#ffd070', depth=.005)
            L.glow_panel((s * .42, 1.248, .66), .12, .07, rot=180, col='red', intensity=5, light=.12)
        with L.at((0, 1.24, 0), '+y'):
            L.box((0, -.012, .52), (1.0, .02, .84), tint='#d8482a', collide=None, lm=.4, **M)
            P.letters(L, '麺', (0, -.022, .74), .4, font='kanji', tint='#fff0d2', depth=.005)
        # frame, seat, fork
        L.tube([(0, .1, .42), (0, -.55, .4), (0, -1.0, .78), (0, -1.12, 1.02)], .035, 7, elbow=.1, tint='#1c2a30', lm=.4, **M)
        L.box((0, -.2, .74), (.36, .5, .1), mat='leather', tint='#3a2a26', collide=None, bevel=.03, lm=.4)
        L.box((0, -.18, .42), (.26, .4, .33), tint='#1c2a30', collide=None, bevel=.03, lm=.4, **M)
        P.bicycle_wheel(L, (0, -1.28, .28), .28, .1)
        for s in (-1, 1):
            L.tube([(s * .08, -1.28, .28), (s * .08, -1.12, .92)], .02, 6, mat='metal_brushed', lm=.3)
            L.tube([(s * .08, -1.12, 1.0), (s * .34, -1.0, 1.1), (s * .4, -.86, 1.08)], .016, 6, elbow=.05, mat='metal_brushed', lm=.2)
            L.tube([(s * .5, .08, 1.44), (s * .5, -.3, 1.96), (s * .42, -1.0, 1.9), (s * .3, -1.32, 1.02)], .018, 6, elbow=.12, mat='metal_brushed', lm=.3)
        L.box((0, -1.2, .6), (.34, .12, .42), tint=P.RED, collide=None, bevel=.04, lm=.4, **M)
        L.sheet(lambda u, v: ((u - .5) * 1.1, .12 - 1.2 * v, 1.93 + .06 * math.cos((u - .5) * 3) - .05 * abs(v - .4)), 4, 4, .012, mat='plaster', tint='#e8d8b8', wet=.6, lm=.5)
        P.glow_disc(L, (0, -1.275, .84), .075, '#fff0c8', 9, 1.6)
        L.collider((0, .55, 0), (1.34, 1.5, 1.5), surface='metal')
        L.collider((0, -.7, 0), (.5, 1.3, 1.1), surface='metal')
        for x, y, t in ((0, 1.75, -5), (0, -1.85, 5), (1.15, .5, None), (-1.15, .5, None)):
            L.cover((x, y, 0), (x, y + t) if t else (-5 * x, y), 'low')


def road(L):
    """Cover and clutter in the road. A lane two and a half metres wide stays clear from one end to the other."""
    with L.chunk('row_l'):
        P.trough(L, (-2.55, 10.5, 0), None, 2.1, light='cyan', group=1)
        P.sacks(L, (-2.7, 26.3, 0), 4)
        P.trough(L, (-1.9, 30.7, 0), None, 2.0, tint='#7f7a80')
        # a cable post with everybody's electricity on it
        L.lathe([(.17, 0), (.17, .5), (.13, .56), (.11, 8.6), (0, 8.6)], (-4.25, 14.05, 0), seg=10, mat='concrete', tint='#7d8089', wet=.5, lm=.5)
        L.collider((-4.25, 14.05, 0), (.28, .28, 6))
        with L.at((-4.25, 14.05, 0)):
            for z, w in ((7.9, 2.0), (7.2, 1.6), (4.6, .9)):
                L.box((.1, -.1, z), (w, .1, .12), mat='wood_dark', collide=None, lm=.25)
                P.boxes(L, [(x, -.1, z + .12, .05, .05, .11) for x in (-w * .4, -w * .15, w * .25, w * .45)], mat='tiles', tint='#6a4a34', lm=.12)
            for s in (-1, 1):
                L.cylinder((s * .34 + .05, -.02, 5.7), .24, .82, seg=14, mat='metal_painted', tint='#6d757c', wet=.4, lm=.3)
                L.lathe([(.12, 0), (.12, .05), (.05, .1), (0, .1)], (s * .34 + .05, -.02, 6.52), seg=10, mat='metal_painted', tint='#6d757c', lm=.2)
            L.box((.02, -.18, 2.3), (.34, .16, .5), mat='metal_painted', tint='#5a656c', collide=None, wet=.4, lm=.3)
            L.lamp('bulkhead', (0, -.13, 3.4), 'warm', light=1.4, glow=False)
    with L.chunk('row_r'):
        P.sacks(L, (2.75, 14.3, 0), -5, tint='#8f8a94')
        trike(L, (3.0, 21.2, 0), 78)
        P.trough(L, (2.7, 28.6, 0), None, 2.1, tint='#8b8e98', light='cyan', group=1)


def build(L):
    for name, side, x, rot in (('row_l', LEFT, -5.5, '+x'), ('row_r', RIGHT, 5.5, '-x')):
        with L.chunk(name):
            for fn, y0, y1, dx in side:
                with L.at((x + (dx if x < 0 else -dx), (y0 + y1) / 2, 0), rot):
                    fn(L)
    with L.chunk('row_l'):
        with L.at((-5.5, 3.6, 0), '+x'):
            S.fruit_stall(L)
        with L.at((-5.5, 27.5, 0), '+x'):
            S.bottle_stall(L)
    with L.chunk('row_r'):
        with L.at((5.5, 3.9, 0), '-x'):
            S.lantern_stall(L)
        with L.at((5.5, 22.6, 0), '-x'):
            S.bun_stall(L)
    ends(L)
    passage(L)
    south(L)
    road(L)
