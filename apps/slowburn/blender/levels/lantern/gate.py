"""The tram gate: a tall arch of blue light, turnstiles, and the last tram of the night with its doors open."""
import math
import numpy as np
from nhkit import geo as G
from . import parts as P, shops as S
from .row import closet

CX = 3.5          # middle of the arch
R, SPRING = 3.3, 3.0
Y0, Y1, X0, X1, ROOF = 53.6, 62.05, -3.0, 10.0, 6.5
TILE = '#6f8890'


def arch(r, spring=SPRING, foot=.0, n=18):
    """Points of a round arch in the x-z plane, from the left foot over the top to the right foot."""
    a = np.linspace(math.pi, 0, n)
    return [(-r, 0, foot)] + [(math.cos(t) * r, 0, spring + math.sin(t) * r) for t in a] + [(r, 0, foot)]


def front(L):
    """North side of the square."""
    with L.at((-5.95, 53, 0)):
        S.facade(L, 10.1, 7.8, 'tiles', TILE, [(-1.75, 1.8, 2.6, 0), (2.55, 2.8, 1.4, 1.05)], grime=.6, trim='#22343c')
        S.room(L, 1.15, 3.95, 1.9, 2.6, 1.05, tint='#a5835c', floor='wood_dark', floor_tint=None, ceiling='#6a5a4a', grime=0)
        S.front(L, 2.55, 2.8, 1.4, 1.05, 1, '#1d3a44')
        L.point_light((2.55, .9, 2.3), P.BULB, 2.6, glow=False)
        L.box((2.55, .75, 1.05), (2.6, .5, .3), mat='wood_dark', collide=None, lm=.4)
        for i in range(12):
            L.box((1.4 + (i % 6) * .45, 1.86, 1.55 + (i // 6) * .45), (.34, .06, .34), mat='plaster', tint=('#d8c9a8', '#b85a4a', '#5a7f8a', '#c8a03a')[(i * 5) % 4], collide=None, bevel=0, lm=.25, shadow=False)
        L.box((2.55, -.06, 2.62), (3.1, .12, .4), mat='metal_painted', tint='#12303a', collide=None, wet=.4)
        P.letters(L, 'TICKETS, IN THEORY', (2.55, -.12, 2.72), .2, tint='#f2e6c8')
        for x, lit in ((-3.8, None), (-1.75, '#8fb6ff'), (.6, None), (2.9, '#ffb766')):
            P.win(L, (x, 0, 4.4), 1.3, 1.5, lit, 1.0, rows=2)
        P.ac(L, (1.75, 0, 5.4))
        P.downpipe(L, -4.8, 7.2)
        P.downpipe(L, 4.72, 7.2, tint='#4b5661')
        L.vent((-3.7, 0, 1.0), .7, .5)
    with L.at((9.45, 53, 0)):
        S.facade(L, 3.1, 8.2, 'tiles', TILE, [], grime=.6, trim='#22343c')
        P.vending(L, (0, 0, 0), None, 'cyan', 1, 2.0)
        P.win(L, (0, 0, 4.5), 1.4, 1.5, None, rows=2)
        P.ac(L, (.3, 0, 6.5))
    closet(L, (-10.4, 53.3), (-6.2, 56.2), 2.95, 0, '-y')


def portal(L):
    with L.at((CX, 53, 0)):
        L.wall((-4.4, 0), (4.4, 0), 10.8, .6, align='left', openings=[(4.4, 2 * R, SPRING + R, 0, 'arch')], mat='concrete_panel', tint='#6f7a86', grime=.5, wet=.55, lm=1.1)
        for s in (-1, 1):
            L.box((s * 4.1, -.22, 0), (.62, .44, 10.2), mat='concrete', tint='#7f8894', bevel=.03, grime=.5, wet=.55)
            L.box((s * 4.1, -.24, 0), (.78, .6, .55), mat='marble_black', tint='#a8b0c8', bevel=.03, collide=None, wet=.7)
            L.box((s * 4.1, -.22, 10.2), (.8, .62, .3), mat='concrete', tint='#7f8894', bevel=.03, collide=None, lm=.5)
        L.trim([(-4.4, 0, 10.62), (4.4, 0, 10.62)], 'cornice', 1.6, mat='concrete', tint='#7f8894', wet=.5, lm=.5)
        L.trim([(-3.78, 0, 7.12), (3.78, 0, 7.12)], 'dado', 2.2, mat='metal_painted', tint='#22343c', wet=.5, lm=.5)
        # steel rib round the opening, three rings of light on it
        L.sweep(G.rect(.36, .3), [(x, -.1, z) for x, _, z in arch(R + .16)], .02, up=(0, 1, 0), mat='metal_painted', tint='#1c3038', wet=.5)
        for r, col, li, i in ((R + .03, 'cyan', .75, 12), (R + .3, '#c8fbff', .5, 11), (R + .56, 'cyan', .75, 12)):
            L.neon_tube([(x, -.29 if r < R + .5 else -.07, z) for x, _, z in arch(r, foot=.35)], col, i, .02, li, 1, back=False, bend=0, glow=False)
        P.halo(L, (-2.6, -.4, 5.6), (2.6, -.4, 5.6), 'cyan', 22, 1, 'arch')
        P.neon_word(L, 'TRAM', (0, -.02, 7.5), 1.0, 'cyan', group=1, light=1.0, intensity=12, r=.022, standoff=.1)
        # station clock, eleven minutes to something
        P.glow_disc(L, (0, -.12, 9.52), .56, '#ffe9c0', 2.4, 1.3, seg=26)
        P.ring(L, (0, 0, 9.52), .64, .09, .2, 28, mat='metal_painted', tint='#1c3038')
        o = dict(mat='rubber', lm=.1, shadow=False)
        for i in range(12):
            L.add(G.box((.03, .01, .09), 0).moved((0, 0, .44)), (0, -.13, 9.52), (0, i * 30, 0), **o)
        for a, k, w in ((-66, .42, .035), (24, .3, .05)):
            L.add(G.box((w, .012, k), 0).moved((0, 0, k / 2 - .05)), (0, -.14, 9.52), (0, a, 0), **o)
    with L.gate('tram', (CX, 53.86, 0), (6.7, .14, 3.1), (0, 0, -3.3), start='closed'):
        M = dict(mat='metal_painted', tint='#4a6670', wet=.4)
        P.boxes(L, [(-3.25 + 6.5 * i / 38, 0, .05, .024, .024, 2.95 if i % 2 else 3.05) for i in range(39)], **M)
        P.boxes(L, [(0, 0, z, 6.6, .06, .08) for z in (.03, 1.0, 2.0, 2.86)], bevel=.006, **M)
        L.box((0, -.06, 1.3), (1.7, .03, .5), mat='metal_painted', tint='#c9a21c', collide=None, bevel=.006)
        P.letters(L, 'WAIT NICELY', (0, -.076, 1.45), .2, tint='#14120c', depth=.004)
    for s in (-1, 1):
        L.lamp('bulkhead', (CX + s * 4.1, 52.56, 2.5), 'amber', light=1.3, group=2, glow=False)


def hall(L):
    """Behind the arch: an old iron shed, ribs of light getting smaller, a row of turnstiles."""
    o = dict(mat='tiles', tint=TILE, grime=.6, wet=.35)
    for x, al, a, b in ((X0, 'left', (X0, Y0), (X0, Y1 + 3.6)), (X1, 'left', (X1, Y1 + 3.6), (X1, Y0))):
        at = (60.3 - Y0) if x == X0 else (Y1 + 3.6 - 60.3)
        L.wall(a, b, ROOF, .3, align=al, openings=[(at, 1.8, 2.6)], **o)
    L.span((X0 - .3, Y0 - .05, ROOF), (X1 + .3, Y1 + 3.9, ROOF + .2), 0, mat='corrugated', tint='#5a6068', lm=.35)
    L.span((X0, Y1 + 3.6, 0), (X1, Y1 + 3.9, ROOF), 0, mat='concrete', tint='#3a4048', lm=.35)
    # the wall above and beside the arch, inside
    for x, side in ((X0, '+x'), (X1, '-x')):
        with L.at((x, 57.6, 0), side):
            k = 1 if side == '+x' else -1
            L.box((k * -.9, -.02, 0), (5.6, .05, 1.5), mat='tiles', tint='#2f5560', collide=None, lm=.8, wet=.4, grime=.4)
            L.trim([(-3.95, 0, 1.52), (1.85, 0, 1.52)] if k > 0 else [(-1.85, 0, 1.52), (3.95, 0, 1.52)], 'dado', 1.5, mat='brass', tint=None, lm=.4)
            P.screen(L, ('screen_noticed', 'screen_thanks')[k > 0], (k * -1.7, -.1, 2.95), 2.5, intensity=1.7, light=1.6, tint_light='#ff8a94')
            L.bench((k * -1.6, -.42, 0), 1.9)
    for i, y in enumerate((55.7, 57.75)):
        with L.at((CX, y, 0)):
            L.sweep(G.rect(.18, .22), [(x, 0, z) for x, _, z in arch(R - .02)], .012, up=(0, 1, 0), mat='metal_painted', tint='#1c3038', lm=.6)
            L.neon_tube([(x, -.13, z) for x, _, z in arch(R - .1, foot=.3)], 'cyan', 11, .017, .6 - .12 * i, 1, back=False, bend=0, glow=False)
            for s in (-1, 1):
                L.collider((s * (R - .02), 0, 0), (.2, .24, 3.2), surface='metal')
    for y in (55.7, 57.75, 59.8, 61.6):
        L.beam((X0, y, ROOF), (X1, y, ROOF), .16, .34, tint='#1c3038', lm=.4)
    for x in (-1.2, 8.2):
        for y in (56.6, 60.6):
            L.lamp('tube', (x, y, ROOF - .75), P.TUBE, light=1.6, size=1.8, glow=False)
            for s in (-.7, .7):
                L.cable((x + s, y, ROOF - .74), (x + s, y, ROOF), 0, n=1)
    # turnstiles: gaps of a metre and a half, one of them dead centre
    for i, x in enumerate((-1.0, .8, 2.6, 4.4, 6.2, 8.0)):
        with L.at((x, 58.5, 0)):
            L.box((0, 0, 0), (.28, 1.25, .92), mat='metal_brushed', bevel=.03, collide=None)
            L.box((0, 0, .92), (.3, 1.29, .07), mat='rubber', bevel=.02, collide=None, lm=.5)
            L.collider((0, 0, 0), (.3, 1.29, 1.0), surface='metal')
            L.glow_panel((0, -.646, .7), .16, .16, col='green' if i != 3 else 'red', intensity=7, light=.25)
            L.glow_panel((0, -.2, .996), .16, .5, col='#9fe8ff', intensity=2.2, light=.1, rot=(-90, 0, 0))
            for s in (-1, 1) if 0 < i < 5 else ((1,) if i == 0 else (-1,)):
                L.add(G.box((.34, .02, .5), .008), (s * .3, .1, .62), mat='metal_painted', tint='#c83a2a', lm=.3, shadow=False)
    L.barrier((-2.08, 58.5, 0), 1.75, h=1.05, t=.24, mat='tiles', tint='#2f5560')
    L.barrier((9.08, 58.5, 0), 1.75, h=1.05, t=.24, mat='tiles', tint='#2f5560')
    P.trough(L, (-.9, 55.3, 0), 12, 1.9, tint='#7f8894')
    P.trough(L, (7.9, 55.6, 0), -12, 1.9, tint='#7f8894')
    # platform edge, and the only news this station has
    L.box((CX, 61.92, 0), (12.98, .24, .03), mat='concrete', tint='#a6a8b2', collide=None, wet=.6, lm=.6)
    P.screen(L, 'ticker', (CX, 58.5, 4.05), 6.4, intensity=3.0, light=2.0, tint_light='#9fdcff', fx='ticker', frame=.04, depth=.16)
    for s in (-1, 1):
        L.tube([(CX + s * 2.6, 58.6, 4.3), (CX + s * 2.6, 58.6, ROOF)], .02, 5, mat='metal_brushed', lm=.2)
    closet(L, (-6.4, 58.6), (-3.3, 61.9), 2.95, 0, '+x')
    closet(L, (10.3, 58.6), (13.4, 61.9), 2.95, 0, '-x')


def tram(L):
    """Line 7. It is warm in there."""
    y0, y1, a, b = 62.25, 64.75, X0 + .02, X1 - .02
    dx0, dx1 = CX - .85, CX + .85
    B = dict(mat='metal_painted', tint='#154a50', wet=.4)
    C = dict(mat='metal_painted', tint='#e6dcc2', wet=.4)
    for x0, x1 in ((a, dx0), (dx1, b)):
        L.span((x0, y0, .12), (x1, y0 + .1, 1.08), .02, collide=None, **B)
        L.span((x0, y0 - .012, .92), (x1, y0 + .06, 1.0), .004, collide=None, lm=.5, **C)
        L.span((x0, y0, 2.32), (x1, y0 + .1, 3.0), .02, collide=None, **C)
        n = max(1, round((x1 - x0) / 1.35))
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            L.box((min(max(x, x0 + .05), x1 - .05), y0 + .05, 1.08), (.1, .1, 1.24), collide=None, bevel=.01, lm=.4, **B)
        L.glass_fixed(((x0 + x1) / 2, y0 + .05, 1.08), x1 - x0, 1.24, collide=False)
    L.span((dx0, y0, 2.42), (dx1, y0 + .1, 3.0), .02, collide=None, **C)
    for x in (dx0 - .02, dx1 + .02):
        L.box((x, y0 + .03, .1), (.06, .16, 2.34), mat='brass', collide=None, bevel=.01, lm=.4)
    # doors slid back
    for s in (-1, 1):
        L.box((CX + s * 1.28, y0 - .03, .12), (.8, .04, 2.26), mat='metal_painted', tint='#d8482a', collide=None, bevel=.015, wet=.4, lm=.6)
        L.box((CX + s * 1.28, y0 - .056, 1.05), (.5, .012, 1.1), mat='marble_black', tint='#606a80', collide=None, bevel=.004, lm=.4)
    prof = [(math.cos(t) * 1.25, 3.0 + math.sin(t) * .5) for t in np.linspace(0, math.pi, 9)]
    m = np.eye(4)
    m[:3, :3] = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)
    m[:3, 3] = (a, (y0 + y1) / 2, 0)
    L.add(G.prism(prof, b - a, bevel=0, smooth=60, caps='both').transformed(m), mat='metal_painted', tint='#9aa3a6', wet=.6, lm=.4)
    # inside: floor, far side, benches, poles, light
    L.span((a, y0, .02), (b, y1, .12), 0, mat='rubber', tint='#ffffff', collide='box', lm=.5)
    L.span((a, y1 - .1, .12), (b, y1, 3.0), 0, mat='metal_painted', tint='#f2e2c0', collide=None, lm=.6)
    for x in np.arange(a + .9, b - .6, 1.5):
        L.box((float(x), y1 - .11, 1.15), (1.1, .02, 1.05), mat='marble_black', tint='#505a70', collide=None, bevel=0, lm=.4)
    for x0, x1 in ((a + .2, dx0 - .4), (dx1 + .4, b - .2)):
        L.span((x0, y1 - .62, .42), (x1, y1 - .12, .56), .03, mat='velvet', tint='#a8341f', collide=None, lm=.6)
        L.span((x0, y1 - .2, .56), (x1, y1 - .12, 1.05), .03, mat='velvet', tint='#a8341f', collide=None, lm=.6)
    for x in (-1.6, 1.4, 5.6, 8.6):
        L.tube([(x, 63.3, .12), (x, 63.3, 2.95)], .02, 7, mat='brass', lm=.3)
    for x0, x1 in ((a + .3, 3.2), (3.8, b - .3)):
        L.glow_panel(((x0 + x1) / 2, 63.5, 2.96), x1 - x0, .28, col='#ffc88a', intensity=8, light=15, tilt=90)
    P.halo(L, (-1.5, 62.6, 1.9), (8.5, 62.6, 1.9), '#ffbf78', 16, None, 'tram')
    for x in (-1.2, 1.6, 5.4, 8.2):
        L.point_light((x, 62.0, 2.1), '#ffb868', 2.6, size=.12, glow=False)
    # where it says it is going
    L.box((CX, y0 - .03, 2.5), (2.1, .06, .42), mat='rubber', collide=None, bevel=.01, lm=.4)
    L.neon_text('7 CHOIR LOFT', (CX, y0 - .05, 2.61), .19, 'amber', light=.35, intensity=8, standoff=.02, r=.007)
    P.letters(L, 'LINE 7', (-.9, y0 - .012, .4), .32, tint='#e6dcc2', depth=.005)
    # what stops you walking anywhere but through the door
    L.collider(((a + dx0) / 2, y0 + .05, 0), (dx0 - a, .16, 3.4), surface='metal')
    L.collider(((dx1 + b) / 2, y0 + .05, 0), (b - dx1, .16, 3.4), surface='metal')
    L.collider((CX, y1, 0), (b - a, .2, 3.4), surface='metal')
    L.span((X0, Y1, -.6), (X1, Y1 + 3.6, -.35), 0, mat='gravel', wet=.6, collide=None, lm=.3)


def build(L):
    with L.chunk('walls'):
        front(L)
    with L.chunk('gate'):
        portal(L)
        hall(L)
        tram(L)
