"""The shops of Lantern Row. Each function works in a facade's own axes: x to the right as you look at it, the wall face at y = 0,
the street at -y, rooms behind at +y. Pavement is at z = PAVE."""
import math
import numpy as np
from nhkit import geo as G
from . import parts as P
from .ground import PAVE


def facade(L, w, h, mat, tint, holes=(), grime=.5, wet=.45, t=.3, cornice=True, band=3.62, body=True, trim='#4a4c56', **kw):
    """Street wall with holes [(x, width, height, sill)], a plinth, a string course, a cornice and something solid behind the upper floors."""
    L.wall((-w / 2, 0), (w / 2, 0), h, t, align='left', openings=[(x + w / 2, a, b, s) for x, a, b, s in holes], mat=mat, tint=tint, grime=grime, wet=wet, **kw)
    if body:
        L.box((0, t + 1.6 - .006, 3.75), (w - .03, 3.2, h - 3.79), mat=mat, tint=tint, bevel=0, collide=None, lm=.1)
    if cornice:
        L.trim([(-w / 2 + .005, 0, h - .2), (w / 2 - .005, 0, h - .2)], 'cornice', 1.25, mat='concrete', tint=trim, wet=.5, lm=.4)
    if band:
        L.trim([(-w / 2 + .005, 0, band), (w / 2 - .005, 0, band)], 'dado', 2.0, mat='concrete', tint=trim, wet=.5, lm=.6)
    # plinth between the doors
    cuts = sorted((x - a / 2, x + a / 2) for x, a, b, s in holes if s < .3)
    x0 = -w / 2 + .004
    for a, b in cuts + [(w / 2 - .004, 0)]:
        if a - x0 > .15:
            L.box(((x0 + a) / 2, -.03, 0), (a - x0, .06, PAVE + .3), mat='concrete', tint='#5b5e67', wet=.7, collide=None, lm=.7, bevel=.014)
        x0 = b


def room(L, x0, x1, depth, h, z=PAVE, wall='plaster', tint='#8a7d70', floor='tiles', floor_tint='#565b66', ceiling='#4a4d57', y=.3, collide=True, grime=.3):
    """The inside of a shop: floor, three walls and a ceiling behind a facade opening from x0 to x1."""
    t = .1
    c = 'box' if collide else None
    L.span((x0 - t, y, z - .12), (x1 + t, depth + t, z), 0, mat=floor, tint=floor_tint, wet=.25, collide=c, lm=.8)
    L.span((x0 - t, depth, z), (x1 + t, depth + t, h + t), 0, mat=wall, tint=tint, grime=grime, collide=c)
    for a, b in ((x0 - t, x0), (x1, x1 + t)):
        L.span((a, y, z), (b, depth, h + t), 0, mat=wall, tint=tint, grime=grime, collide=c)
    L.span((x0, y, h), (x1, depth, h + t), 0, mat='plaster', tint=ceiling, collide=c, lm=.5)


def hang_sign(L, name, x, z, k=1.0, out=None, intensity=3.4, light=None, group=None, tint_light=None, glow=True):
    """Two-sided box sign at right angles to the wall, so that people walking down the row can read it."""
    n = P.pick(name)
    if not n:
        return
    w, h = P.size(n, k)
    o = out or w / 2 + .16
    L.sign_box(n, (x - .09, -o, z), w, h, rot='-x', depth=.18, intensity=intensity, light=light, group=group, two_sided=True, tint_light=tint_light)
    for s in (-1, 1):
        L.box((x, -(o - w / 2) / 2, z + s * h * .36), (.05, o - w / 2, .05), mat='metal_brushed', collide=None, bevel=.006, lm=.2)
    L.box((x, -.012, z - h * .42), (.14, .024, h * .84), mat='metal_painted', tint=P.DARK, collide=None, bevel=.005, lm=.2)


def front(L, x, w, h, sill, panes=2, frame=P.DARK, y=.15, bar=.05):
    """Shop window that breaks: frame plus panes in a facade hole."""
    P.boxes(L, [(x, y, sill, w, .1, bar), (x, y, sill + h - bar, w, .1, bar)] + [(x - w / 2 + w * i / panes, y, sill, bar if 0 < i < panes else bar * 1.6, .1, h) for i in range(panes + 1)], bevel=.006, mat='metal_painted', tint=frame, lm=.5, wet=.3)
    L.box((x, y - .11, sill - .05), (w + .1, .4, .05), mat='concrete', tint='#7d8089', wet=.6, collide=None, lm=.6)
    for i in range(panes):
        L.glass((x - w / 2 + w * (i + .5) / panes, y, sill + bar), w / panes - bar * 1.2, h - 2 * bar)


# ---------------------------------------------------------------- left side, from the alley up
def pawn(L):
    """SECOND THOUGHTS: other people's best things in a warm window. A fruit stall trades in front of the shut half."""
    facade(L, 7.2, 10.4, 'brick', '#8d7a80', [(-1.5, 2.2, 1.75, .72), (.45, 1.05, 2.32, 0)])
    room(L, -2.6, -.4, 1.05, 2.47, .72, tint='#6d4a34', floor='wood_dark', floor_tint=None, ceiling='#3a2c26', grime=0, collide=False)
    L.collider((-1.5, .7, .3), (2.4, .7, .42), surface='wood')
    L.collider((-1.5, 1.1, 0), (2.4, .12, 2.6), surface='wood')
    front(L, -1.5, 2.2, 1.75, .72, 1, P.WINE)
    L.neon_tube([(-2.5, .36, 2.4), (-.5, .36, 2.4)], P.BULB, light=1.25, r=.012, intensity=9, back=False, glow=False)
    # what people brought in
    for i, (x, z, r) in enumerate(((-2.25, 1.95, .17), (-1.78, 2.1, .12), (-1.36, 1.92, .2), (-.8, 2.05, .15))):
        P.ring(L, (x, 1.05, z), r, .025, .05, 18, mat='brass', shadow=False)
        L.add(P.disc(r - .02, 16), (x, 1.03, z), mat='plaster', tint='#e8dfc8', lm=.3, shadow=False)
        for a, k in ((37 * i, .62), (100 + 71 * i, .85)):
            L.add(G.box((.012, .004, r * k), 0).moved((0, 0, r * k / 2)), (x, 1.022, z), (0, a, 0), mat='rubber', lm=.1, shadow=False)
    L.box((-1.5, .82, .72), (2.15, .34, .3), mat='velvet', tint='#4a1020', collide=None, lm=.6)
    o = dict(shadow=False, lm=.3)
    L.lathe([(.07, 0), (.13, .08), (.15, .2), (.07, .34), (.055, .4), (.09, .44)], (-2.3, .8, 1.02), seg=14, mat='brass', **o)
    L.lathe([(.06, 0), (.11, .12), (.1, .24), (.05, .3), (.07, .33)], (-1.95, .86, 1.02), seg=12, mat='tiles', tint='#3f6fa8', **o)
    L.box((-1.45, .84, 1.02), (.42, .16, .26), mat='wood_dark', collide=None, bevel=.02, **o)
    L.add(P.disc(.09, 14), (-1.54, .755, 1.15), mat='metal_brushed', **o)
    P.glow_disc(L, (-1.32, .752, 1.2), .035, 'amber', 4, .04, seg=10)
    with L.at((-.85, .86, 1.02), (0, 12, 0)):  # a guitar with a past
        for z, r in ((.17, .17), (.42, .125)):
            L.add(G.lathe([(0, 0), (r, 0), (r, .07), (0, .07)], 16, .01).moved(rot=(90, 0, 0)), (0, .03, z), mat='wood_dark', tint='#e8a45c', **o)
        L.box((0, -.02, .5), (.045, .03, .5), mat='wood_dark', collide=None, bevel=.004, **o)
    for x, r in ((-2.32, .1), (-1.1, .13), (-1.7, .08)):  # helmets, bowls, somebody's bell
        L.sphere((x, .46, .72 + r * .7), r, 10, .8, mat='metal_brushed' if r > .1 else 'brass', **o)
    with L.at((.45, .27, PAVE)):
        L.door((0, 0, 0), .92, 2.12, style='panel', tint='#5e1a28', window=True)
        L.lamp('bulkhead', (0, -.02, 2.19 - .08), 'warm', light=.0001, glow=False)
    # fascia
    L.box((-.85, -.07, 2.62), (3.9, .14, .66), mat='wood_dark', tint='#c06a70', bevel=.02, wet=.4)
    L.trim([(-2.8, -.14, 3.28), (1.1, -.14, 3.28)], 'cornice', .8, mat='wood_dark', tint='#b8686c', wet=.5)
    P.letters(L, 'SECOND THOUGHTS', (-.85, -.14, 2.8), .3, mat='brass', depth=.02)
    hang_sign(L, 'sign_pawn', -3.05, 4.25, 1.05)
    # the shut half
    L.shutter((2.2, 0, PAVE), 2.2, 2.4, tint='#7a5a3a', wet=.5)
    # upstairs
    for x, z, lit, who in ((-2.4, 4.55, '#ffb766', 'plant'), (0, 4.55, None, None), (-2.4, 7.4, None, None), (0, 7.4, '#8fb6ff', None), (2.4, 7.4, '#ffb766', 'cat')):
        P.win(L, (x, 0, z), 1.25, 1.45, lit, 1.35, rows=2, who=who, blind=.35 if lit == '#ffb766' else 0)
    P.balcony(L, (2.35, 0, 4.0), 2.3, wash=4, first=1)
    P.win(L, (2.35, 0, 4.1), 1.2, 1.95, '#ffcf96', .8, cols=2, sill=False, blind=.5)
    P.ac(L, (-1.2, 0, 6.55))
    P.downpipe(L, 3.4, 9.9)
    L.conduit([(-3.3, 0, 3.75), (-3.3, 0, 6.3), (1.2, 0, 6.3)])


def fruit_stall(L):
    with P.stall(L, (2.2, -.04, PAVE), None, 2.35, 1.2) as s:
        P.table(s, 2.2, .82, .84, -.76, '#5b1d2a')
        for i, (x, c, r) in enumerate(((-.8, '#e2641a', .052), (-.23, '#c9281e', .045), (.34, '#7fae2a', .05), (.84, '#f0b52a', .055))):
            P.tray(s, (x, -.98, .86), .54, .4, c, .1, 14, r)
        L.box((0, -.42, .84), (2.14, .4, .22), mat='wood_dark', collide=None, wet=.2, lm=.5)
        for x, c, r in ((-.78, '#8a2f8f', .042), (-.2, '#e9a33a', .06), (.4, '#d8d2c0', .05), (.86, '#b5232a', .045)):
            P.tray(s, (x, -.42, 1.06), .52, .36, c, .1, 14, r)
        for x in (-.62, .62):
            P.bulb(s, (x, -.74, 2.42), .32, 2.3)
        # bananas do not grow here either
        for i in range(5):
            s.add(G.tube([(0, 0, 0), (.03, -.05, -.07), (.03, -.06, -.16), (0, -.03, -.22)], .018, 5, scale=[.5, 1, 1, .3]), (-.05 + .035 * i, -1.1, 2.2), (0, 0, -40 + 20 * i), mat='marble_white', tint='#f2c832', shadow=False, lm=.15)
        for x in (-.52, .04, .6):
            s.box((x, -1.21, .93), (.16, .006, .1), mat='plaster', tint='#efe7d2', collide=None, bevel=0, lm=.25, shadow=False)


def tea_house(L):
    """The Patient Leaf: a round window like a slow moon, a tiled eave, two lanterns."""
    facade(L, 4.0, 7.3, 'plaster', '#b9a992', [(-1.2, 1.3, 2.4, 0)], band=0, cornice=False, body=False, grime=.6)
    L.box((0, 1.9, 3.75), (3.97, 3.2, 3.5), mat='plaster', tint='#8d8171', bevel=0, collide=None, lm=.1)
    room(L, -1.85, -.55, 1.25, 2.5, tint='#a5835c', floor='wood_dark', floor_tint=None)
    with L.at((-1.2, 1.22, PAVE)):
        L.door((0, 0, 0), .98, 2.1, style='slats', mat='wood_dark', tint=None, frame_tint='#3a2a22')
    L.point_light((-1.2, .75, 2.3), P.BULB, 1.5, glow=False)
    P.curtain(L, (-1.2, .1, 2.36), 1.26, .52, 3, '#23484c')
    W = dict(mat='wood_dark', tint='#a08876', wet=.4, collide=None)
    P.boxes(L, [(x, -.05, 0, .14, .1, 3.2) for x in (-1.93, -.47, 1.93)] + [(0, -.05, 2.5, 4.0, .12, .14), (.73, -.045, .82, 2.3, .09, .09)], bevel=.012, **W)
    # slats under the moon
    P.boxes(L, [(-.33 + i * .132, -.04, PAVE + .3, .05, .05, .48) for i in range(17)], bevel=0, lm=.4, **W)
    # the moon
    P.glow_disc(L, (.73, -.012, 1.68), .7, '#ffc77e', 1.5, 1.9, seg=28)
    P.ring(L, (.73, 0, 1.68), .8, .1, .13, 32, mat='wood_dark', tint='#b89a84', wet=.3)
    P.boxes(L, [(.73 + x, -.04, 1.68 - math.sqrt(.7 ** 2 - x * x), .022, .022, 2 * math.sqrt(.7 ** 2 - x * x)) for x in (-.42, -.14, .14, .42)] +
            [(.73, -.04, 1.68 + z, 2 * math.sqrt(.7 ** 2 - z * z), .022, .022) for z in (-.36, .02, .38)], bevel=0, mat='wood_dark', tint='#7a6456', lm=.2, shadow=False)
    with L.at((.5, -.034, 1.24), (90, 0, 0)):  # someone inside is still pouring
        L.add(G.prism([(-.3, -.12), (.42, -.12), (.4, .06), (.3, .2), (.2, .22), (.23, .36), (.17, .46), (.06, .45), (.02, .34), (.05, .22), (-.06, .16), (-.2, .2), (-.24, .15), (-.1, .06), (-.3, .0)], .004, bevel=0), mat='rubber', lm=.1, shadow=False)
    L.tiled_roof((-2.12, -.02, 3.5), (2.12, -.02, 3.5), 1.05, .48, tint='#39425c')
    L.tube([(-1.95, 0, 2.75), (-1.95, -.85, 3.02)], .03, 6, mat='wood_dark')
    L.tube([(1.95, 0, 2.75), (1.95, -.85, 3.02)], .03, 6, mat='wood_dark')
    P.lantern(L, (-.42, -.86, 2.98), 1.2, 2.2, .06, 'lantern_wave')
    P.lantern(L, (1.86, -.86, 2.98), 1.2, 2.0, .06, 'lantern_lamp')
    hang_sign(L, 'sign_tea', -1.93, 4.5, 1.0)
    # upstairs: one long lattice window with a low light behind it
    L.glow_panel((.2, -.02, 5.25), 2.9, 1.2, col='#ffb45e', intensity=.75, light=1.0)
    P.boxes(L, [(-1.25 + i * .1812, -.045, 4.65, .03, .03, 1.2) for i in range(17)] + [(.2, -.045, z, 2.95, .035, .035) for z in (4.95, 5.55)] + [(.2, -.05, 4.58, 3.1, .1, .08), (.2, -.05, 5.84, 3.1, .1, .08)] + [(x, -.05, 4.58, .08, .1, 1.34) for x in (-1.33, 1.73)], lm=.25, **W)
    L.tiled_roof((-2.15, .25, 7.75), (2.15, .25, 7.75), 1.25, .62, tint='#333b54')
    L.box((0, .4, 7.3), (4.0, .4, .42), mat='plaster', tint='#6f6558', collide=None, lm=.2)


def capsule(L):
    """LIE DOWN: a slot of blue light at the bottom, people in drawers above."""
    facade(L, 3.0, 12.4, 'tiles', '#7f8ea6', [(.1, 1.75, 2.55, 0)], grime=.4, trim='#2b3142')
    room(L, -.775, .975, 1.75, 2.6, wall='tiles', tint='#7c96bd', floor='rubber', floor_tint=None, ceiling='#8f9bb0')
    L.glow_panel((.1, 1.0, 2.585), 1.5, .16, col='#8fc4ff', intensity=7, light=2.6, tilt=90)
    with L.at((.1, 1.73, PAVE)):
        L.box((0, -.03, 0), (1.3, .06, 2.2), mat='metal_painted', tint='#1c2b4a', collide=None)
        L.glow_panel((0, -.066, 1.25), .9, 1.5, col='#5f9cff', intensity=1.1, light=.8)
        P.boxes(L, [(x, -.075, .06, .05, .03, 2.1) for x in (-.47, 0, .47)], mat='metal_brushed', lm=.3)
    # pigeonholes for shoes
    P.boxes(L, [(-.74, .55 + j * .3, .5 + k * .32, .06, .27, .02) for j in range(3) for k in range(5)] + [(-.74, .4 + j * .3, .5, .06, .02, 1.3) for j in range(4)], mat='metal_painted', tint='#c8d2e2', lm=.25)
    # the drawers
    rr = lambda s, r: G.fillet([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], r, 4, True)[:, :2]
    cols = ('#7fb2ff', None, '#ffcf8a', '#7fb2ff', None, '#7fb2ff', '#ff9ad2', None)
    for i in range(8):
        x, z = (-.68, .78)[i % 2], 4.35 + (i // 2) * 1.42
        with L.at((x, 0, z), (90, 0, 0)):
            L.add(G.prism(rr(.58, .2), .2, [rr(.45, .13)], .02), mat='metal_painted', tint='#b9c2d2', wet=.4, lm=.4)
        if cols[i]:
            g = G.prism(rr(.46, .13), .01, bevel=0, caps='top').moved(rot=(90, 0, 0))
            with L.at((x, -.05, z)):
                L._emit(g, cols[i], 1.7)
                L._shine(P._q(.7, .7), cols[i], .75, None, .49)
            if i in (2, 5):  # one of them is wide awake
                with L.at((x - .1, -.065, z - .44), (90, 0, 0)):
                    L.add(G.prism([(-.3, 0), (.42, 0), (.38, .12), (.1, .2), (-.02, .18), (-.05, .32), (-.16, .36), (-.25, .28), (-.24, .16), (-.3, .1)], .005, bevel=0), mat='rubber', lm=.1, shadow=False)
        else:
            L.box((x, -.06, z - .46), (.92, .02, .92), mat='metal_painted', tint='#39445e', collide=None, bevel=.004, lm=.3)
    L.ladder((.05, 0, 3.9), 5.6, w=.3, off=.24, tint='#8a94a8')
    hang_sign(L, 'sign_capsule', -1.28, 4.7, 1.2, tint_light='#5f9cff', light=2.2)
    P.downpipe(L, 1.36, 11.8, .045, '#4b5661')


def laundry(L):
    """SPIN CYCLE: the coldest light in the row, eight round windows going round."""
    facade(L, 7.4, 11.0, 'concrete_panel', '#9aa0ac', [(-1.8, 2.9, 2.0, .5), (.35, 1.0, 2.35, 0)])
    room(L, -3.25, .85, 1.95, 2.7, wall='tiles', tint='#b7ccd6', floor='tiles', floor_tint='#7f8b98', ceiling='#9fb0bd', grime=.2)
    front(L, -1.8, 2.9, 2.0, .5, 2, '#d6dde4')
    L.collider((-1.8, .2, 0), (2.9, .2, .5))
    for i in range(8):
        x, z = -2.86 + (i % 4) * .84, .22 + (i // 4) * .98
        L.box((x, 1.66, z), (.8, .56, .94), mat='metal_painted', tint='#dfe4ea', bevel=.02, collide=None, lm=.5)
        P.ring(L, (x, 1.38, z + .44), .3, .055, .05, 20, mat='metal_brushed')
        P.glow_disc(L, (x, 1.365, z + .44), .245, 'cyan' if i != 5 else 'magenta', 2.2 if i != 2 else .5, .42 if i != 2 else .1, 1 if i != 5 else 0, 16)
        L.add(G.sphere(.15, 8, .6), (x + .04, 1.35, z + .36), mat='velvet', tint=('#c9ccd6', '#8a2a36', '#d8b34a', '#2d5a66')[i % 4], lm=.15, shadow=False)
        L.box((x, 1.375, z + .8), (.5, .012, .07), mat='rubber', collide=None, bevel=0, lm=.2)
    L.collider((-1.6, 1.68, 0), (3.4, .6, 2.1), surface='metal')
    L.lamp('tube', (-1.6, .9, 2.7), P.TUBE, light=1.5, size=2.4, glow=False)
    L.bench((-1.9, .72, PAVE), 1.7)
    with L.at((.35, .3, PAVE)):
        L.door((0, 0, 0), .9, 2.15, tint='#7b8894', window=True)
    L.box((-.9, -.06, 2.66), (5.2, .12, .56), mat='metal_painted', tint='#0f6f86', bevel=.015, wet=.4)
    P.letters(L, 'SPIN CYCLE', (-1.7, -.12, 2.79), .32, tint='#e9fbff')
    hang_sign(L, 'sign_laundry', -3.5, 4.3, 1.15, tint_light='cyan')
    # the shut half, where the bottle stall trades
    L.shutter((2.45, 0, PAVE), 2.1, 2.4, tint='#5f7078', wet=.5)
    for x, z, lit in ((-2.6, 7.6, None), (-.2, 7.6, '#ffc27a'), (2.4, 7.6, None), (2.4, 4.6, '#ffb45e')):
        P.win(L, (x, 0, z), 1.3, 1.4, lit, 1.2, who='person' if z == 4.6 else None, blind=.2 if lit else 0)
    for x, w in ((-2.55, 4), (-.1, 5)):
        P.balcony(L, (x, 0, 4.05), 2.2, wash=w, first=w)
        P.win(L, (x, 0, 4.12), 1.15, 1.95, '#ffcf96' if w == 5 else None, .8, sill=False, blind=.45)
    P.ac(L, (1.2, 0, 5.4))
    P.ac(L, (-1.3, 0, 6.7), drip=2.0)
    P.downpipe(L, 1.25, 10.4, tint='#4b5661')


def bottle_stall(L):
    """Home-made fizz. It glows; do not ask."""
    with P.stall(L, (2.45, -.04, PAVE), None, 2.2, 1.15, ('#1d3f6a', '#c9d6e6')) as s:
        P.table(s, 2.05, .74, .9, -.74, '#1b2a4a')
        s.box((0, -.2, 0), (2.0, .34, 1.12), mat='wood_dark', collide=None, wet=.2, lm=.4)
        for j, z in enumerate((1.12, 1.46, 1.8)):
            s.box((0, -.18, z), (2.0, .3 - j * .04, .025), mat='wood_dark', collide=None, lm=.3)
            for i in range(9):
                c = ('#2bf0ff', '#ff6fb5', '#e6ff2b', '#ffa22b', '#3bff9a')[(i * 2 + j * 3) % 5]
                P.bottle(s, (-.88 + i * .22, -.2, z + .025), .24 * s.rng.uniform(.85, 1.1), c, 6, .95)
        s.point_light((0, -.42, 1.5), '#9fe8ff', 1.3, glow=False)
        P.bulb(s, (.5, -.75, 2.4), .34, 1.7)
        for x in (-.8, -.55):
            P.tray(s, (x + .1, -.86, .9), .42, .36, '#3f8fa8', .12, 6, .036)


# ---------------------------------------------------------------- right side, from the alley up
def arm(L, loc, rot, tint='#c9cdd6', bend=30, k=1.0):
    """A spare arm on a hook, fingers down."""
    with L.at(loc, rot, k):
        o = dict(shadow=False, lm=.2)
        L.tube([(0, 0, 0), (0, 0, -.28)], .05, 7, scale=[.9, 1.05], mat='metal_painted', tint=tint, **o)
        L.sphere((0, 0, -.31), .055, 8, mat='metal_brushed', **o)
        with L.at((0, 0, -.31), (bend, 0, 0)):
            L.tube([(0, 0, 0), (0, 0, -.25)], .042, 7, scale=[1, .75], mat='metal_painted', tint=tint, **o)
            L.box((0, 0, -.36), (.085, .035, .1), mat='metal_brushed', collide=None, bevel=.01, **o)
            for i in range(4):
                L.tube([(-.032 + i * .021, 0, -.36), (-.036 + i * .024, .01, -.43 - .01 * (i % 3)), (-.036 + i * .024, .035, -.48)], .008, 4, mat='metal_brushed', **o)
            L.tube([(.045, 0, -.3), (.075, .015, -.36), (.07, .03, -.4)], .009, 4, mat='metal_brushed', **o)


def repair(L):
    """MEND OR SPARE: hands, eyes, kettles. The first shop you see when you turn right out of the alley."""
    facade(L, 7.8, 11.2, 'concrete_panel', '#8f949f', [(1.3, 3.8, 2.75, 0)])
    room(L, -.6, 3.2, 1.9, 2.85, wall='concrete', tint='#7c8390', floor='metal_plate', floor_tint=None, ceiling='#4a4f5b')
    L.box((1.3, -.12, 2.75), (3.96, .3, .34), mat='metal_painted', tint='#23262e', wet=.4, bevel=.02)  # rolled-up shutter
    L.counter((1.5, .52, PAVE), 2.5, .6, 1.0, mat='metal_painted', tint='#3e4a52', top='metal_plate', kick=False, light=None, cover=False)
    L.cover((3.0, -.15, 0), (3, 5))
    # peg board with spare limbs, in order of regret
    L.box((1.3, 1.87, .95), (3.5, .05, 1.75), mat='corrugated', tint='#5d6b74', collide=None, lm=.6)
    for i, x in enumerate((-.2, .22, .64, 1.62, 2.04, 2.46, 2.86)):
        arm(L, (x, 1.72, 2.5), (0, 0, L.rng.uniform(-15, 15)), ('#d9d2c2', '#7f93a8', '#c96a3a', '#e6e2da', '#8b2f38', '#5d6b74', '#d8b34a')[i], L.rng.uniform(5, 40))
    for i in range(5):  # eyes, in a row, all looking at you
        with L.at((1.13 + (i - 2) * .16, 1.83, 2.33 - .16 * (i % 2)), (90, 0, 0)):
            L.sphere((0, 0, .02), .042, 9, mat='marble_white', shadow=False, lm=.2)
        P.glow_disc(L, (1.13 + (i - 2) * .16, 1.768, 2.33 - .16 * (i % 2)), .018, 'cyan', 5, .02, 1, 8)
    L.neon_tube([(-.45, 1.8, 2.72), (3.05, 1.8, 2.72)], 'cyan', group=1, light=1.0, r=.012, back=False)
    L.lamp('pendant', (1.0, .7, 2.85), 'warm', light=4.2, drop=.5, glow=False)
    L.lamp('pendant', (2.3, .7, 2.85), 'warm', light=3.2, drop=.62, glow=False)
    # on the bench: a kettle, a vice, a hand that is nearly finished, a small screen
    o = dict(shadow=False, lm=.3)
    L.lathe([(.1, 0), (.12, .04), (.1, .15), (.04, .2), (.04, .22), (0, .23)], (.65, .5, PAVE + 1.0), seg=12, mat='metal_brushed', **o)
    L.tube([(.74, .5, PAVE + 1.08), (.86, .5, PAVE + 1.2)], .014, 5, mat='metal_brushed', **o)
    arm(L, (1.55, .5, PAVE + 1.07), (90, 0, 65), '#e6e2da', 10, .9)
    L.box((2.3, .55, PAVE + 1.0), (.2, .26, .14), mat='metal_painted', tint='#2f5d8a', collide=None, **o)
    n = P.pick('screen_repair', 'sign_repair')
    if n:
        L.screen(n, (2.62, .62, PAVE + 1.25), .42, .28, rot=(0, 0, -20), intensity=2.2, col='cyan', light=.4)
    P.sign(L, 'sign_repair', (1.3, -.27, 3.42), 1.35, light=2.6, tint_light='#ffd84a')
    hang_sign(L, 'sign_repair', 3.62, 4.7, .8, tint_light='#ffd84a')
    # shut half
    L.shutter((-2.45, 0, PAVE), 2.2, 2.4, tint='#59636c', wet=.5)
    for x, z, lit, who in ((-2.5, 4.6, None, None), (-.2, 4.6, '#ffb766', 'person'), (-2.5, 7.7, '#8fb6ff', None), (-.2, 7.7, None, None), (2.4, 7.7, '#ffb766', 'plant')):
        P.win(L, (x, 0, z), 1.4, 1.4, lit, 1.25, who=who, cols=3, blind=.25 if who else 0)
    P.balcony(L, (2.2, 0, 4.6), 2.5, wash=0)
    P.ac(L, (-1.4, 0, 5.2))
    P.ac(L, (-1.4, 0, 6.2))
    P.downpipe(L, -3.75, 10.6, tint='#4b5661')
    L.pipe([(.95, -.1, 3.9), (.95, -.1, 7.3), (3.7, -.1, 7.3), (3.7, -.1, 11.0)], .07, tint='#5d6670', clips=1.8)


def lantern_stall(L):
    """The lantern seller: the warmest three metres in the city, first thing on the right out of the alley."""
    with P.stall(L, (-2.45, -.04, PAVE), None, 2.35, 1.2, ('#1f3a40', '#c9a56a')) as s:
        P.table(s, 2.2, .7, .9, -.8, '#23343a')
        spots = ((-.95, -.35, 2.45, 1.5, 'lantern_wave'), (-.42, -.3, 2.5, 1.15, None), (.05, -.38, 2.42, 1.6, 'lantern_night'), (.52, -.3, 2.5, 1.1, 'lantern_lamp'), (.95, -.36, 2.45, 1.45, None),
                 (-.7, -1.12, 2.3, .8, None), (.3, -1.12, 2.3, .85, 'lantern_wave'), (.78, -1.1, 2.3, .75, None))
        for x, y, z, k, w in spots:
            P.lantern(s, (x, y, z), k, 1.5 * k, .05, w, intensity=3.6)
        for x, k in ((-.75, .9), (-.38, .7), (.2, 1.0), (.62, .75), (.92, .62)):  # and some standing about on the table
            P.lantern(s, (x, -.8, .9 + .46 * k), k, .7 * k, .0, None, intensity=2.8, tassel=False)


def chemist(L):
    """NIGHT CHEMIST: white shelves, green cross, one question."""
    facade(L, 3.8, 8.8, 'tiles', '#a9b8b2', [(-.38, 2.5, 2.1, .5), (1.32, .95, 2.35, 0)], grime=.45, trim='#2f4a42')
    room(L, -1.63, .87, 1.15, 2.72, .5, wall='plaster', tint='#d8e6de', floor='tiles', floor_tint='#b8c8c0', ceiling='#c8d8d0', grime=0)
    front(L, -.38, 2.5, 2.1, .5, 2, '#dfe8e4')
    L.glow_panel((-.38, .75, 2.705), 2.3, .5, col='#d9ffe9', intensity=4.5, light=3.4, tilt=90)
    u = L.rng
    for j in range(4):
        z = .82 + j * .46
        L.box((-.38, 1.0, z), (2.46, .28, .025), mat='metal_painted', tint='#e8efec', collide=None, bevel=0, lm=.4)
        x = -1.5
        while x < .72:
            r = u.random()
            if r < .45:
                w = u.uniform(.08, .2)
                h = u.uniform(.1, .26)
                L.box((x + w / 2, .98, z + .025), (w, .14, h), mat='plaster', tint=u.choice(('#f4f4f0', '#d8483a', '#3aa87a', '#f0c23a', '#e6e2ff', '#3a7ad8')), collide=None, bevel=0, lm=.2, shadow=False)
                x += w + .03
            else:
                P.bottle(L, (x + .05, .98, z + .025), u.uniform(.16, .3), u.choice(('#7a4a1c', '#3f6b4a', '#2b3b57')))
                x += .12
    for x, c in ((-1.2, '#3bff9a'), (-.38, '#ff6fb5'), (.45, '#2bf0ff')):  # show globes, as every proper chemist has
        with L.at((x, .55, .5)):
            L._emit(G.lathe([(.06, .04), (.15, .14), (.17, .24), (.13, .36), (.05, .43)], 12, 0, 80), c, 1.9)
            L.point_light((0, -.05, .25), c, .3, glow=False)
            L.lathe([(.09, 0), (.09, .03), (.06, .04)], seg=10, mat='brass', lm=.2, shadow=False)
            L.lathe([(.05, .43), (.035, .5), (.05, .52), (0, .58)], seg=8, mat='brass', lm=.2, shadow=False)
    with L.at((1.32, .27, PAVE)):
        L.door((0, 0, 0), .84, 2.15, tint='#d5ded9', window=True)
    P.sign(L, 'sign_pharmacy', (-.38, -.02, 3.12), 1.2, light=2.2, tint_light='#c9ffe0')
    # the cross, for people who have stopped reading
    q, r = .13, .42
    cross = [(-q, -r), (q, -r), (q, -q), (r, -q), (r, q), (q, q), (q, r), (-q, r), (-q, q), (-r, q), (-r, -q), (-q, -q)]
    with L.at((1.62, -.72, 4.75), '+x'):
        L.box((0, .0, -.52), (1.08, .1, 1.04), mat='metal_painted', tint='#0d1f18', collide='box', bevel=.02)
        for s, a in ((-1, 0), (1, 180)):
            with L.at((0, s * .05, 0), a):
                for k in (1.0, .62):
                    L.neon_tube([(x * k, -.03, z * k) for x, z in cross], '#1dff7a', closed=True, bend=.012, light=.65, r=.012, back=False, glow=False)
        L.box((-.36, .0, .2), (.4, .05, .05), mat='metal_brushed', collide=None, lm=.2)
    P.halo(L, (1.62, -.9, 4.4), (1.62, -.9, 5.1), '#1dff7a', 3.0, None, 'cross')
    for x, lit in ((-1.0, None), (.6, '#d9ffe9')):
        P.win(L, (x, 0, 4.35), 1.2, 1.5, lit, .8, rows=2)
    P.balcony(L, (-.1, 0, 6.35), 3.0, wash=6, first=3)
    P.win(L, (-.1, 0, 6.42), 1.6, 1.8, '#ffb766', .9, cols=3, sill=False, blind=.4)
    P.ac(L, (1.35, 0, 6.6))
    P.downpipe(L, -1.8, 8.3, .045, '#46616a')


def karaoke(L):
    """LOUD & WRONG: six floors, no refunds. Light arches lead down to a padded door."""
    facade(L, 3.8, 13.0, 'marble_black', '#c9b8e6', [(0, 2.3, 2.85, 0)], grime=.15, wet=.7, trim='#1c1826')
    room(L, -1.15, 1.15, 1.95, 2.95, wall='velvet', tint='#54122f', floor='rubber', floor_tint=None, ceiling='#2a1424', grime=0)
    for i, y in enumerate((-.05, .55, 1.15, 1.7)):
        s = 1.09 - i * .02
        L.neon_tube([(-s, y, PAVE + .06), (-s, y, 2.35 - .02 * i), (-.62, y, 2.82 - .02 * i), (.62, y, 2.82 - .02 * i), (s, y, 2.35 - .02 * i), (s, y, PAVE + .06)], 'magenta', group=0, light=.85 - .12 * i, r=.016, bend=.12, back=False, glow=i == 0)
    with L.at((0, 1.95, PAVE)):
        for s in (-1, 1):
            L.box((s * .5, -.05, 0), (.97, .1, 2.25), mat='leather', tint='#8f2446', collide=None, bevel=.03, lm=.7)
            for j in range(4):
                for k in range(2):
                    L.sphere((s * .5 + (k - .5) * .42, -.1, .4 + j * .5), .022, 6, mat='brass', shadow=False, lm=.1)
            L.tube([(s * .1, -.12, .85), (s * .1, -.12, 1.45)], .018, 6, mat='brass', lm=.2)
        L.collider((0, -.05, 0), (2.2, .1, 2.6), surface='wood')
    P.sign(L, 'sign_karaoke', (-.1, -.04, 3.72), 1.55, light=5.0, tint_light='#ff5ad0', group=0)
    # fins of light all the way up
    for i, x in enumerate((-1.66, -1.38, 1.38, 1.66)):
        L.box((x, -.1, 4.6), (.07, .2, 7.6), mat='metal_painted', tint='#171320', collide=None, bevel=.01, lm=.3)
        L.neon_tube([(x, -.215, 4.8), (x, -.215, 12.0)], 'magenta' if i in (0, 3) else '#8a3bff', group=0 if i in (0, 3) else None, light=.55, r=.014, intensity=9, back=False, glow=False)
    for j in range(3):
        z = 5.05 + j * 2.35
        P.win(L, (0, 0, z), 2.3, 1.55, ('#ff7ac0', '#8a5bff', '#ffb766')[j], (1.0, .8, .6)[j], cols=3, light=.8, who=('person', None, 'person')[j], frame='#0f0c16')
    P.downpipe(L, 1.84, 12.4, .04, '#1c1826')


def splat(L):
    """The wall opposite the noodle bar. It has been painted on, papered over and hit with people."""
    facade(L, 7.6, 9.4, 'brick', '#a08078', [], grime=.6)
    for x, w in ((-2.7, 1.3), (2.75, 1.2)):  # two bricked-up windows
        L.box((x, -.02, 1.15), (w + .3, .05, 2.05), mat='brick', tint='#6f5a58', collide=None, wet=.4, bevel=.008)
        L.box((x, -.06, 1.05), (w + .5, .14, .1), mat='concrete', tint='#7d8089', wet=.6, collide=None, lm=.6)
        L.box((x, -.05, 3.18), (w + .5, .1, .2), mat='concrete', tint='#7d8089', wet=.4, collide=None, lm=.6)
    for i, t in enumerate(('BOILED', 'SLOWLY')):
        P.letters(L, t, (0.0, -.003, 2.42 - i * .98), .82, depth=.006, mat='plaster', tint=('#b8a78a', '#a8583f')[i], wet=.3, lm=.6)
    L.box((0, -.008, 1.2), (3.05, .012, .06), mat='plaster', tint='#b8a78a', collide=None, bevel=0)
    for x, z, lit, who in ((-2.6, 4.5, '#ffb766', 'cat'), (.1, 4.5, None, None), (-2.6, 6.9, None, None), (2.6, 6.9, '#ffcf96', 'person')):
        P.win(L, (x, 0, z), 1.25, 1.45, lit, 1.2, rows=2, who=who, blind=.3 if lit else 0)
    P.balcony(L, (2.5, 0, 4.05), 2.4, rust=P.RUST, wash=5, first=2)
    P.win(L, (2.5, 0, 4.12), 1.2, 1.95, None, sill=False)
    P.balcony(L, (.1, 0, 6.5), 2.2, rust=P.RUST, wash=4, first=5)
    P.ac(L, (-1.2, 0, 4.4))
    L.pipe([(-3.55, -.1, .1), (-3.55, -.1, 9.0)], .08, tint=P.RUST, clips=1.6)
    L.pipe([(-3.3, -.08, .1), (-3.3, -.08, 3.85), (3.4, -.08, 3.85), (3.4, -.08, 9.2)], .05, tint='#5d6670', clips=1.8)
    L.fuse_box((1.72, -.0, 1.62), .42, .62)


def bun_stall(L):
    """Steamed buns, stacked like a small city."""
    with P.stall(L, (-2.6, -.12, PAVE), None, 2.1, 1.2, ('#b8461f', '#e8d8b8')) as s:
        P.table(s, 1.95, .8, .9, -.78, '#6b2a1a')
        for x, y, r, n in ((-.6, -.75, .25, 5), (-.02, -.8, .27, 3), (.54, -.72, .24, 6)):
            for j in range(n):
                s.lathe([(r, 0), (r, .11), (r * .94, .115), (r * .94, .0)], (x + s.rng.uniform(-.012, .012), y, .9 + j * .118), seg=14, mat='wood_dark', tint='#fff0cc', vary=.08, shadow=False, lm=.35, wet=.2)
            s.lathe([(r * 1.02, 0), (r * 1.02, .03), (r * .5, .08), (0, .09)], (x, y, .9 + n * .118), seg=14, mat='wood_dark', tint='#fff0cc', shadow=False, lm=.35)
        for i in range(6):
            s.sphere((-.28 + (i % 3) * .12, -1.03 + (i // 3) * .12, .94), .055, 8, .7, mat='plaster', tint='#fff6e6', shadow=False, lm=.2)
        P.bulb(s, (-.4, -.72, 2.42), .28, 2.2)
        P.bulb(s, (.45, -.72, 2.42), .36, 2.2)


def umbrellas(L):
    """DRY ENOUGH: umbrellas lit from inside. The best window in the rain."""
    facade(L, 4.6, 10.2, 'plaster', '#6f8c90', [(.1, 2.9, 2.2, .45), (-1.8, .95, 2.35, 0)], grime=.6, trim='#2c4448')
    room(L, -1.35, 1.55, 1.55, 2.8, .45, wall='plaster', tint='#54484e', floor='wood_dark', floor_tint=None, ceiling='#2a2c36', grime=0)
    front(L, .1, 2.9, 2.2, .45, 2, '#1d2f33')
    for x, y, z, r, c, a, b in ((-.75, .95, 1.75, .52, '#ffd9b0', 24, 20), (.35, 1.05, 2.05, .56, '#ff8fd0', -18, -24), (1.0, .8, 1.25, .46, '#9fe8ff', 30, -70), (-.15, .8, .95, .44, '#fff2dc', 12, 118)):
        umbrella(L, (x, y, z), r, c, (a, 0, b), 1.5)
        L.point_light((x, y - .15, z - .12), c, .75, glow=False)
    with L.at((-1.8, .27, PAVE)):
        L.door((0, 0, 0), .84, 2.15, style='panel', tint='#3d5a5e', window=True)
    L.box((0, -.07, 2.78), (4.2, .14, .62), mat='metal_painted', tint='#16282c', bevel=.02, wet=.4)
    L.neon_text('DRY ENOUGH', (0, -.15, 2.93), .32, '#ffe2b8', light=.7, intensity=10, standoff=.03)
    for x, z, lit, who in ((-1.3, 4.5, None, None), (1.2, 4.5, '#ffb766', 'plant'), (-1.3, 7.3, '#8fb6ff', 'person'), (1.2, 7.3, None, None)):
        P.win(L, (x, 0, z), 1.3, 1.5, lit, 1.2, rows=2, who=who, blind=.3 if who == 'plant' else 0)
    P.ac(L, (-.05, 0, 5.1))
    P.balcony(L, (1.1, 0, 6.85), 2.0, wash=4, first=0)
    P.downpipe(L, 2.18, 9.7, tint='#4b5661')
    umbrella(L, (1.75, -.62, 3.62), .5, '#ffc27a', (180, 0, 10), 1.1)  # one hung out as a sign
    L.tube([(1.75, 0, 4.05), (1.75, -.62, 4.05)], .015, 5, mat='metal_brushed', lm=.2)


def umbrella(L, loc, r, col, rot, glow=0.0, ribs=8):
    """Open umbrella; the canopy glows softly when lit from inside."""
    with L.at(loc, rot):
        def fn(u, v):
            a = u * 2 * math.pi
            k = 1 - .07 * (.5 - .5 * math.cos(a * ribs)) * v
            return (math.cos(a) * r * v * k, math.sin(a) * r * v * k, r * .52 * (1 - v ** 1.9))
        g = G.sheet(fn, ribs * 2, 3, .004)
        if glow:
            L._emit(g, col, glow)
        else:
            L.add(g, mat='velvet', tint=col, wet=.6, lm=.3)
        for i in range(ribs):
            a = i * 2 * math.pi / ribs
            L.tube([(math.cos(a) * r * v, math.sin(a) * r * v, r * .52 * (1 - v ** 1.9) - .006) for v in (.05, .5, .99)], .004, 3, caps=False, mat='metal_brushed', shadow=False, lm=.1)
        L.tube([(0, 0, r * .6), (0, 0, -r * .8)], .009, 5, mat='wood_dark', shadow=False, lm=.1)


def eel_stall(L):
    """EELS (LIVELY). One tank, breakable, much regretted."""
    with P.stall(L, (0, -.04, PAVE), None, 2.0, 1.15, ('#0f5a6a', '#cfe6ea')) as s:
        P.table(s, 1.9, .8, .72, -.7, '#143a44', cover=True)
        s.box((0, -.7, .72), (1.5, .6, .06), mat='metal_brushed', collide=None, lm=.3)
        s.glow_panel((0, -.46, 1.08), 1.42, .56, col='#35e6ff', intensity=1.7, light=1.5, group=1)
        P.boxes(s, [(x, -.7, .78, .03, .54, .62) for x in (-.74, .74)] + [(0, -.44, .78, 1.5, .03, .62), (0, -.7, 1.38, 1.54, .6, .035)], mat='metal_painted', tint='#1b2a30', bevel=.004, lm=.3)
        s.glass((0, -.97, .79), 1.44, .58, kind='tank', tint=(.6, .95, 1.0))
        for i in range(5):
            y, z, p = -.62 - .06 * (i % 3), .86 + .1 * i, i * 1.7
            s.add(G.tube([(-.55 + .16 * k, y + .05 * math.sin(k * 1.1 + p), z + .05 * math.sin(k * 1.4 + p)) for k in range(8)], .026, 5, scale=[.35, .9, 1, 1, 1, .9, .6, .15]), mat='rubber', tint='#c8d0c0', shadow=False, lm=.15, wet=1)
        P.bulb(s, (.6, -.72, 2.4), .3, 1.6)
