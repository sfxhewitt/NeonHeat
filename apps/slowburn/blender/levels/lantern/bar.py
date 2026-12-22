"""SLOW BOIL: the noodle bar. 9 x 7 m inside, all glass to the street, open at both ends, a counter to be thrown over
and a wall of bottles to be thrown into. Local axes: x along the street (right = north), the glass at y = 0, kitchen at the back (y = 7)."""
import math
from nhkit import geo as G
from . import parts as P
from .ground import PAVE

Y = 19.0       # middle of the front, world y
D, HX, HC = 7.0, 4.5, 3.4   # depth, half length, ceiling
CX = .3        # middle of the counter
RED, LACQUER, OAK = '#b02a18', '#8f1f16', '#b89878'


def frame():
    return (-5.5, Y, 0), '+x'


def outside(L):
    W = dict(mat='wood_dark', tint=OAK, wet=.45)
    for x, w in ((-4.65, .3), (-2.74, .16), (2.74, .16), (4.65, .3)):
        L.box((x, .15, 0), (w, .3, 2.8), bevel=.018, grime=.4, **W)
    L.box((0, .15, 2.79), (9.6, .36, .32), bevel=.02, **W)
    # three panes from the floor up: the whole front is made to be walked, or flown, through
    n = 3
    pw = 5.32 / n
    L.box((0, .15, PAVE - .02), (5.32, .12, .07), mat='brass', collide=None, wet=.3, bevel=.008)
    L.box((0, .15, 2.72), (5.32, .1, .07), mat='metal_painted', tint=P.DARK, collide=None)
    for i in range(1, n):
        L.box((-2.66 + pw * i, .15, PAVE), (.05, .08, 2.68), mat='metal_painted', tint=P.DARK, collide=None, bevel=.008, lm=.5)
    for i in range(n):
        L.glass((-2.66 + pw * (i + .5), .15, PAVE + .06), pw - .07, 2.58, id=f'bar{i}')
    for s in (-1, 1):
        P.curtain(L, (s * 3.66, .08, 2.76), 1.62, .6, 4, RED)
    L.awning((0, -.03, 3.16), 9.4, 1.25, .44, stripes=(RED, '#e8d8b8'), stripe=.47, valance=.14, mat='plaster')
    L.hull([(x, y, z + s) for x in (-4.72, 4.72) for y, z in ((-.03, 3.16), (-1.3, 2.72)) for s in (-.05, 0)], 'fabric')
    L.neon_tube([(-4.4, -.12, 2.93), (4.4, -.12, 2.93)], P.BULB, r=.009, intensity=8, light=.9, back=False, glow=False)  # under the awning
    for x, k, w in ((-4.55, 1.75, 'lantern_lamp'), (4.55, 1.75, 'lantern_night')):
        P.lantern(L, (x, -.95, 2.86), k, 3.2, .05, w, intensity=3.0)
    # upper floors
    L.span((-4.8, 0, 3.1), (4.8, .3, 9.4), .012, mat='corrugated', tint='#8a7468', wet=.45)
    L.box((0, 1.9, 3.75), (9.57, 3.2, 5.6), mat='corrugated', tint='#6f6058', bevel=0, collide=None, lm=.1)
    L.trim([(-4.795, 0, 9.2), (4.795, 0, 9.2)], 'cornice', 1.25, mat='metal_painted', tint='#3a2c2c', wet=.5, lm=.4)
    L.box((0, -.04, 3.24), (9.58, .1, .1), mat='metal_painted', tint=LACQUER, collide=None, wet=.4)
    P.sign(L, 'sign_noodle', (-2.35, -.05, 4.12), 1.5, light=5.5, tint_light='#ff7a40', intensity=3.6)
    bowl_sign(L, (2.45, -.95, 4.05))
    from .shops import hang_sign
    hang_sign(L, 'sign_noodle_v', -4.7, 4.75, 1.3, tint_light='#ff7a40', light=2.4)
    for x, z, lit, who in ((-3.4, 6.2, None, None), (-1.2, 6.2, '#ffb766', 'person'), (3.9, 6.4, None, None)):
        P.win(L, (x, 0, z), 1.3, 1.5, lit, 1.3, rows=2, who=who, blind=.2 if lit else 0)
    P.balcony(L, (-2.4, 0, 5.85), 4.2, wash=7, first=1)
    P.ac(L, (1.1, 0, 7.0))
    P.ac(L, (2.2, 0, 7.0))
    # the kitchen breathes out here
    L.duct([(4.35, -.26, 3.5), (4.35, -.26, 8.9)], .42, .36, tint='#8f8a84', lm=.4)
    L.box((4.35, -.36, 8.8), (.6, .7, .3), mat='corrugated', tint='#8f8a84', collide=None, lm=.3)
    P.downpipe(L, -4.62, 8.9, tint='#4b5661', z0=0)


def bowl_sign(L, loc):
    """A bowl two metres across with neon noodles on their way up. You can see it from the alley."""
    with L.at(loc):
        P.turn(L, [(.34, 0), (.38, .02), (.38, .14), (.5, .2), (.86, .5), (1.02, .84), (1.06, .86), (1.06, .92), (1.0, .92), (.94, .84), (0, .8)], seg=28, mat='tiles', tint='#f2ead8', wet=.4, lm=.6, smooth=50, collide='hull')
        L.lathe([(.995, .74), (1.03, .835), (1.043, .835), (1.008, .735)], seg=28, mat='metal_painted', tint=RED, lm=.4, shadow=False)
        L._emit(P.disc(.95, 24).moved((0, 0, .845), (-90, 0, 0)), '#ff9a3c', 1.6)
        L.point_light((0, 0, 1.15), '#ffb45e', 2.4, glow=False)
        for s in (-1, 1):  # chopsticks, holding the lot
            L.tube([(-.55, -.1 + s * .06, 2.02 + s * .05), (1.15, .25 + s * .16, 2.45 + s * .12)], .034, 7, scale=[.7, 1.25], mat='wood_dark', tint='#e0602c', wet=.4, lm=.4)
        nid = L.new_neon()
        for i in range(7):
            x, y = -.36 + i * .11, -.16 + .05 * math.sin(i * 2.1)
            L.neon_tube([(x + .1 * math.sin(i + 1.3), y, .86), (x - .05 * math.sin(i * 1.7), y - .05, 1.25), (x + .06 * math.sin(i * 2.3), y, 1.65), (x, y, 2.06 + .02 * i), (x + .03, y + .12, 1.95 + .02 * i)], '#ffd070', 10, .014, .55, smooth=True, back=False, neon=nid, glow=False, seg=5)
        nid = L.new_neon()
        for i, x in enumerate((-.72, .5, .78)):
            L.neon_tube([(x, -.3, 1.05), (x - .12, -.3, 1.3), (x + .1, -.3, 1.6), (x - .06, -.3, 1.95 + .1 * i)], 'cyan', 8, .013, .5, 1, smooth=True, back=False, neon=nid, glow=False, seg=5)
        for x in (-.5, .5):
            L.box((x, .55, .3), (.07, .8, .07), mat='metal_painted', tint=P.STEEL, collide=None, lm=.2)
        P.halo(L, (0, -.2, .9), (0, -.2, 2.0), '#ffc070', 7.0, None, 'bowl')


def inside(L):
    L.floor((-HX, .3), (HX, D), PAVE, .3, mat='tiles', tint='#6e3a2e', wet=.5, lm=1.0)
    o = dict(mat='plaster', tint='#d8a07a', grime=.35)
    L.span((-HX - .15, D, 0), (3.05, D + .15, HC + .1), 0, **o)
    L.span((4.4, D, 0), (HX + .15, D + .15, HC + .1), 0, **o)
    L.span((3.05, D, 2.4), (4.4, D + .15, HC + .1), 0, **o)
    for s in (-1, 1):
        L.span((s * HX, .3, 0), (s * (HX + .15), D, HC + .1), 0, **o)
    L.span((-HX, .3, HC), (HX, D, HC + .12), 0, mat='plaster', tint='#8a5a3c', lm=.5)
    W = dict(mat='wood_dark', tint=OAK, collide=None)
    for x in (-3.0, -1.0, 1.0, 3.0):
        L.box((x, D / 2 + .1, HC - .2), (.16, D - .4, .2), lm=.4, bevel=.015, **W)
    # dado panelling and its rail
    for s, r in ((-1, '+x'), (1, '-x')):
        with L.at((s * HX, 3.6, PAVE), r):
            L.panels((0, 0, 0), 6.4, 1.1, cols=8, rows=1, gap=.03, t=.035, mat='wood_dark', tint=OAK, vary=.12, lm=.6)
            L.box((0, -.035, 1.1), (6.4, .07, .06), lm=.5, **W)
    # ------------------------------------------------ the counter
    L.counter((CX, 3.5, PAVE), 5.6, .68, 1.05, mat='wood_dark', tint='#c8a888', top='marble_black', top_tint='#c8ccd8', light='#ffb45e')
    L.box((CX, 3.92, PAVE + 1.05), (5.5, .2, .26), mat='wood_dark', tint=OAK, collide=None, lm=.5)  # the pass
    L.box((CX, 3.92, PAVE + 1.31), (5.56, .28, .03), mat='wood_dark', tint='#c8a888', collide=None, lm=.5)
    u = L.rng.uniform
    for i, x in enumerate((-2.2, -1.25, -.2, .7, 1.75, 2.7)):  # what lives on it
        with L.at((x, 3.62, PAVE + 1.05)):
            L.lathe([(.035, 0), (.04, .1), (.03, .1), (.03, .02), (0, .02)], (-.1, 0, 0), seg=8, mat='brass', shadow=False, lm=.2)
            for k in range(4):
                L.box((-.1 + u(-.012, .012), u(-.012, .012), .02), (.006, .006, .21), (u(-8, 8), u(-8, 8), 0), mat='wood_dark', tint='#ffe2b0', collide=None, bevel=0, shadow=False, lm=.1)
            P.bottle(L, (.04, .03, 0), .15, ('#3a1408', '#7a1a10', '#c8a03a')[i % 3], 7)
            P.bottle(L, (.12, .0, 0), .13, ('#c8a03a', '#3a1408', '#7a1a10')[i % 3], 7)
    for i in range(9):  # finished bowls on the pass, stacked by somebody in a hurry
        x = -2.1 + i * .6
        for j in range(1 + i % 3):
            L.lathe([(.035, 0), (.05, .012), (.088, .062), (.084, .066), (.04, .02), (0, .02)], (x, 3.93, PAVE + 1.345 + .03 * j), seg=12, mat='tiles', tint=('#f2ead8', '#c9d8e6')[i % 2], shadow=False, lm=.25)
    for x in (-1.95, -.65, .65, 1.95):
        L.lamp('pendant', (CX + x, 3.3, HC), '#ffbe7a', light=7.0, drop=1.12, size=1.15, glow=False, tint=LACQUER)
    P.halo(L, (CX - 2.0, 3.3, 2.1), (CX + 2.0, 3.3, 2.1), '#ffb060', 7.0, None, 'bar')
    for x in (-2.4, 0, 2.4):  # steam holds the light above the range
        L.point_light((x * .5 - .3, 5.75, 2.9), '#ffb868', 3.4, size=.16, glow=False)
    for x in (-2.0, 2.0):
        L.point_light((x, 1.5, 3.05), '#ffb060', 2.2, size=.12, glow=False)
    for x in (-1.75, 2.35):
        for dx in (-.3, .3):
            L.cable((x + dx, 4.25, 3.1), (x + dx, 4.25, HC), 0, n=1)
        P.sign(L, 'menu_noodle', (x, 4.3, 2.72), .95, depth=.1, intensity=2.6, light=.9, tint_light='#ffb060')
    # ------------------------------------------------ the kitchen wall
    L.box((-.35, 6.62, PAVE), (3.3, .72, .9), mat='metal_brushed', bevel=.015, collide='box')
    L.box((-.35, 6.6, PAVE + .9), (3.36, .78, .04), mat='metal_brushed', collide=None)
    L.box((-.35, 6.975, .9), (3.3, .05, 1.5), mat='tiles', tint='#e2d8c4', collide=None, lm=.8)
    for i, (x, r, h) in enumerate(((-1.45, .3, .44), (-.6, .35, .52), (.3, .3, .38), (.95, .22, .3))):
        P.glow_disc_up(L, (x, 6.55, PAVE + .946), r * .8, '#5a8cff', 3.0, .1)
        P.can(L, (x, 6.55, PAVE + .97), r, h, lid=i in (1, 3))
    L.tube([(-1.85, 6.93, 2.18), (-.85, 6.93, 2.18)], .01, 5, mat='metal_brushed', shadow=False, lm=.12)
    for i in range(6):  # ladles
        L.tube([(-1.75 + i * .16, 6.93, 2.18), (-1.75 + i * .16, 6.93, 1.84)], .008, 4, mat='metal_brushed', shadow=False, lm=.12)
        L.sphere((-1.75 + i * .16, 6.92, 1.8), .042, 7, .6, mat='metal_brushed', shadow=False, lm=.12)
    # the round neon that every seat looks at
    with L.at((-.35, 6.95, 2.55)):
        L.add(P.disc(.84, 28).moved((0, -.03, 0)), mat='metal_painted', tint='#1a0c10', lm=.5)
        P.ring(L, (0, 0, 0), .86, .05, .07, 32, mat='metal_painted', tint=LACQUER)
        L.neon_tube([(math.cos(a) * .74, -.09, math.sin(a) * .74) for a in [i * math.tau / 28 for i in range(28)]], '#ffb02e', closed=True, bend=0, light=.45, r=.014, back=False, glow=False)
        L.neon_text('麺', (0, -.03, -.47), .95, P.RED, font='kanji', light=.5, intensity=10, standoff=.06)
    # shelves: bowls low, bottles high, light under every board
    for x0, x1, n in ((-3.62, -2.12, 6), (1.42, 2.95, 6)):
        w, c = x1 - x0, (x0 + x1) / 2
        L.box((c, 6.7, PAVE), (w, .58, .95), mat='wood_dark', tint=OAK, bevel=.012)
        for j in range(3):
            L.box((x0 + w * (j + .5) / 3, 6.4, PAVE + .1), (w / 3 - .05, .02, .76), mat='wood_dark', tint='#c8a888', collide=None, vary=.1, uv='own', lm=.4)
        L.box((c, 6.97, 1.2), (w, .03, 1.85), mat='wood_dark', tint='#8a7464', collide=None, lm=.6)
        for j, z in enumerate((1.36, 1.82, 2.28, 2.74)):
            L.box((c, 6.83, z), (w, .3, .035), mat='wood_dark', tint=OAK, collide=None, lm=.5)
            if j < 3:
                L.neon_tube([(x0 + .05, 6.93, z + .43), (x1 - .05, 6.93, z + .43)], P.BULB, r=.007, intensity=9, light=1.7, back=False, glow=False)
                x = x0 + .09
                while x < x1 - .06:
                    if j == 0 and L.rng.random() < .5:
                        for q in range(L.rng.randint(1, 4)):
                            L.lathe([(.035, 0), (.05, .012), (.085, .06), (.081, .064), (.04, .02), (0, .02)], (x + .03, 6.8, z + .035 + .028 * q), seg=10, mat='tiles', tint=L.rng.choice(('#f2ead8', '#c9d8e6', '#d88a5a')), shadow=False, lm=.2)
                        x += .2
                    else:
                        P.bottle(L, (x, 6.8 + u(-.04, .03), z + .035), u(.24, .36), None, 7)
                        x += u(.095, .15)
        L.collider((c, 6.83, 1.3), (w, .32, 1.5), surface='wood')
    # the drinks machine glows at the cold end
    P.vending(L, (-HX, 5.75, PAVE), '+x', 'cyan', 1, 2.4)
    # ------------------------------------------------ odds and ends people touch
    for i in range(5):
        L.box((-HX + .05, 1.0 + i * .34, 1.72), (.09, .03, .03), mat='brass', collide=None, bevel=.004, lm=.2)
    P.cloth(L, (-HX + .1, 1.34, 1.74), .42, .85, '+x', '#3a4252', .05, wet=.8)
    with L.at((HX, 2.2, 0), '-x'):  # the telly nobody watches
        P.screen(L, 'screen_lips', (0, -.09, 2.2), 1.5, intensity=1.7, light=1.1, tint_light='pink', depth=.08)
        L.box((0, -.03, 2.05), (.3, .06, .3), mat='metal_painted', tint=P.DARK, collide=None, lm=.2)
    L.lamp('bulkhead', (3.72, D, 2.62), 'red', light=.8, glow=False)


def store(L):
    """Back room behind the kitchen door: where the last shift hides. World axes."""
    x0, x1, y0, y1 = -14.4, -12.65, 20.6, 23.6
    o = dict(mat='concrete', tint='#6d6f78', grime=.4, lm=.5)
    L.span((x0 - .15, y0 - .15, 0), (x0, y1 + .15, 2.9), 0, **o)
    L.span((x0, y0 - .15, 0), (x1, y0, 2.9), 0, **o)
    L.span((x0, y1, 0), (x1, y1 + .15, 2.9), 0, **o)
    L.span((x0 - .15, y0 - .15, 2.9), (x1, y1 + .15, 3.0), 0, **o)
    L.span((x0 - .15, y0 - .15, PAVE - .25), (x1 + .16, y1 + .15, PAVE), 0, mat='concrete', tint='#5b5e67', wet=.4, lm=.6)
    L.point_light((-13.6, 21.6, 2.6), 'red', .7, glow=False)
    P.boxes(L, [(-14.2, 21.0 + i * .6, PAVE + (.02 if i % 2 else 0), .4, .5, .38 + .1 * (i % 3)) for i in range(3)], bevel=.01, mat='wood_dark', lm=.2)


def build(L):
    loc, rot = frame()
    with L.chunk('bar'):
        with L.at(loc, rot):
            outside(L)
            inside(L)
        store(L)
