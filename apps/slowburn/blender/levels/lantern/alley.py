"""The service alley: 3.6 m wide, 15 m long, dripping. A warm door behind you, a failing sign half way, the row blazing at the end."""
import math
from . import parts as P

W0, W1, Y0 = .9, 4.5, -15.0
H = 9.0


def blade(L):
    """NOODLES, going out one letter at a time. Readable while you walk towards it."""
    with L.at((4.02, -4.6, 0)):
        L.box((0, .02, 2.45), (.62, .12, 2.5), mat='metal_painted', tint='#16131f', bevel=.02, collide='box', wet=.4)
        L.box((0, .02, 2.42), (.68, .16, .05), mat='metal_painted', tint=P.WINE, bevel=.01, collide=None)
        L.box((0, .02, 4.93), (.68, .16, .05), mat='metal_painted', tint=P.WINE, bevel=.01, collide=None)
        for i, ch in enumerate('NOODLES'):
            L.neon_text(ch, (0, -.06, 4.6 - i * .315), .235, 'magenta', group=0, light=1.5 if i % 3 else 1.9, intensity=11 if i != 4 else 5, standoff=.03, r=.011)
        L.neon_tube([(-.27, -.075, 2.52), (-.27, -.075, 4.88), (.27, -.075, 4.88), (.27, -.075, 2.52)], 'cyan', group=1, light=.35, r=.007, intensity=7, back=False, closed=True, glow=False)
        for z in (2.9, 4.5):
            L.tube([(.31, .02, z), (.48, .02, z)], .022, 6, mat='metal_brushed', lm=.2)
        P.halo(L, (0, -.12, 2.7), (0, -.12, 4.6), 'magenta', 5.0, 0, 'blade')


def skip(L, loc, rot):
    """Steel bin on castors, lid not quite shut."""
    with L.at(loc, rot):
        o = dict(mat='metal_painted', tint='#2f4f49', wet=.6)
        L.mesh([(-.85, -.42, .14), (.85, -.42, .14), (.85, .42, .14), (-.85, .42, .14), (-.92, -.52, 1.12), (.92, -.52, 1.12), (.92, .47, 1.2), (-.92, .47, 1.2)],
               [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], grime=.4, **o)
        P.boxes(L, [(0, -.545, 1.04, 1.94, .06, .09), (0, .49, 1.1, 1.94, .05, .1)] + [(x, -.5, .3, .06, .06, .74) for x in (-.6, 0, .6)], bevel=.008, lm=.5, **o)
        for x, a in ((-.47, -5), (.47, -13)):
            L.add(P.G.box((.92, 1.02, .045), .012).moved((0, -.51, 0)), (x, .48, 1.22), (a, 0, 0), mat='rubber', tint='#c8c8d8', wet=.7, lm=.6)
        for x in (-.7, .7):
            for y in (-.3, .3):
                L.cylinder((x, y, .0), .07, .13, seg=8, mat='rubber', lm=.2)
        L.collider((0, 0, 0), (1.9, 1.02, 1.24), surface='metal')
        P.letters(L, 'NOT A DOOR', (0, -.535, .62), .16, tint='#c9b27a', depth=.004, mat='plaster')
        L.cover((1.4, .0, 0), (-5, 0))
        L.cover((-1.4, .0, 0), (5, 0))


def build(L):
    mid = Y0 / 2
    with L.chunk('alley'):
        # ------------------------------------------------ left: old brick
        with L.at((W0, mid, 0), '+x'):
            L.wall((mid, 0), (-mid, 0), H, .3, align='left', mat='brick', tint='#9a8f98', grime=.6, wet=.5)
            at = lambda y: y - mid
            L.box((at(-7.5), -.02, 0), (14.98, .04, .34), mat='concrete', tint='#6a6d76', wet=.7, collide=None, lm=.8)
            L.trim([(mid, 0, 3.92), (-mid, 0, 3.92)], 'dado', 2.2, mat='concrete', tint='#6a6d76', wet=.5)
            L.door((at(-13.3), 0, 0), style='steel', tint='#5b2a2e')
            L.lamp('bulkhead', (at(-13.3), 0, 2.62), 'warm', light=2.6, glow=True)
            P.letters(L, '9', (at(-12.35), -.004, 1.62), .34, depth=.005, mat='plaster', tint='#b9b09a')
            L.fuse_box((at(-11.1), 0, 1.55), .5, .72, cables=3)
            L.vent((at(-9.9), 0, .72), .62, .42)
            L.pipe([(at(-9.0), -.1, 0), (at(-9.0), -.1, 3.3), (at(-3.0), -.1, 3.3), (at(-3.0), -.1, H)], .075, tint=P.RUST, clips=1.9)
            L.pipe([(at(-8.7), -.08, 0), (at(-8.7), -.08, 3.05), (at(-1.0), -.08, 3.05)], .042, tint='#5d6670', clips=2.4, flanges=False)
            L.pipe([(at(-8.45), -.07, 0), (at(-8.45), -.07, H)], .034, tint='#46616a', clips=2.4, flanges=False)
            L.conduit([(at(-10.4), 0, 1.6), (at(-10.4), 0, 3.6), (at(-5.6), 0, 3.6)])
            # fire-escape landing overhead, with washing on it
            y0, y1, z = at(-7.6), at(-3.4), 4.75
            c = (y0 + y1) / 2
            L.box((c, -.52, z - .05), (y1 - y0, 1.0, .05), mat='metal_plate', wet=.6, collide='box', lm=.5)
            P.boxes(L, [(x, -.5, z - .16, .07, 1.0, .11) for x in (y0 + .1, c, y1 - .1)] + [(c, -1.0, z - .16, y1 - y0, .05, .13)], mat='metal_painted', tint=P.STEEL, bevel=.006, lm=.4)
            for x in (y0 + .1, c, y1 - .1):
                L.tube([(x, -.03, z - .95), (x, -.95, z - .14)], .02, 5, mat='metal_painted', tint=P.STEEL, lm=.3)
            P.rail(L, [(y0, 0, z), (y0, -1.0, z), (y1, -1.0, z), (y1, 0, z)], gap=.16)
            L.ladder((y1 - .35, -.92, 2.75), 2.0, w=.4, off=.04, tint=P.STEEL)
            P.washing(L, (y0 + .1, -1.03, z + 1.0), (c + .3, -1.03, z + 1.0), 4, .06)
            for y, lit, who in ((-12.0, None, None), (-9.8, '#ffb45e', 'person'), (-1.6, None, None)):
                P.win(L, (at(y), 0, 5.1), 1.0, 1.25, lit, 1.5, cols=2, rows=2, who=who, blind=.3)
            P.win(L, (at(-5.4), 0, 4.95), .95, 1.3, '#8fb6ff', 1.0, cols=1, rows=2, blind=.0)
            P.ac(L, (at(-11.0), 0, 3.95))
        # ------------------------------------------------ right: back of somebody's concrete
        with L.at((W1, mid, 0), '-x'):
            L.wall((mid, 0), (-mid, 0), H, .3, align='left', mat='concrete_panel', tint='#8d9099', grime=.6, wet=.55)
            at = lambda y: mid - y
            L.box((0, -.025, 0), (14.98, .05, .22), mat='concrete', tint='#5b5e67', wet=.7, collide=None, lm=.8)
            L.shutter((at(-10.2), 0, 0), 2.5, 2.55, tint='#5a6670', wet=.5)
            L.lamp('bulkhead', (at(-10.2), 0, 3.15), 'cyan', light=1.8, group=1, glow=False)
            P.win(L, (at(-13.0), 0, 1.75), .9, .8, None, cols=4, rows=1)
            for x in (at(-7.9), at(-2.0)):  # shuttering ribs break the length
                L.box((x, -.07, 0), (.4, .14, H), mat='concrete', tint='#777a84', bevel=.025, grime=.5, wet=.55)
            P.downpipe(L, at(-7.45), 7.6, tint='#4b5661')
            L.pipe([(at(-1.6), -.09, .0), (at(-1.6), -.09, 2.72), (at(-6.9), -.09, 2.72), (at(-6.9), -.09, H)], .06, tint='#7a3a22', clips=2.0)
            L.fan((at(-5.9), -.02, 3.6), .36)
            P.ac(L, (at(-2.9), 0, 5.4))
            P.ac(L, (at(-8.8), 0, 4.2), drip=1.4)
            P.win(L, (at(-6.0), 0, 5.6), 1.2, 1.2, '#ffc27a', 1.2, who='plant', blind=.25)
            P.win(L, (at(-12.0), 0, 5.2), 1.2, 1.2, None)
            L.vent((at(-3.0), 0, .8), .5, .4)
            L.conduit([(at(-11.8), 0, 1.5), (at(-11.8), 0, 3.9), (at(-8.3), 0, 3.9)])
        skip(L, (3.95, -7.15, 0), '-x')
        blade(L)
        # ------------------------------------------------ behind you: the way in, bricked up last Tuesday
        with L.at((2.7, Y0, 0), '+y'):
            L.wall((-2.1, 0), (2.1, 0), H, .3, align='left', mat='concrete', tint='#7e818b', grime=.6, wet=.5)
            L.shutter((.25, 0, 0), 2.3, 2.5, tint='#46505a')
            P.paste(L, 'way_out', (.25, -.31, 2.67), .55, spin=0)
            L.lamp('bulkhead', (-1.45, 0, 2.5), 'warm', light=.9, glow=False)
        # ------------------------------------------------ overhead
        L.pipe([(W0, -9.2, 4.05), (W1, -9.2, 4.05)], .08, tint='#5d6670', clips=0)
        L.pipe([(W0, -9.45, 4.2), (W1, -9.45, 4.2)], .05, tint=P.RUST, clips=0)
        L.cables((W0, -12.6, 5.2), (W1, -10.4, 5.6), 3, sag=.4)
        L.cables((W0, -2.6, 5.7), (W1, -4.4, 6.0), 4, sag=.5)
        L.cables((W0, -1.2, 4.4), (W1, -.9, 4.8), 3, sag=.35)
        P.washing(L, (W0, -8.6, 6.6), (W1, -7.9, 6.8), 5, .2, 2)
        # one lantern to follow, and the beam it hangs from
        L.beam((W0 - .05, -.35, 3.75), (W1 + .05, -.35, 3.75), .16, .2, tint=P.WINE)
        P.lantern(L, (1.45, -.35, 3.55), 1.25, 2.4, .1, 'lantern_lamp')
        P.lantern(L, (3.95, -.35, 3.55), 1.05, 1.6, .1)


def dress(L):
    with L.chunk('alley'):
        with L.at((W0, Y0 / 2, 0), '+x'):
            at = lambda y: y - Y0 / 2
            for y, z, n in ((-6.5, 1.65, 'poster_rent'), (-5.75, 1.6, 'poster_drone'), (-5.0, 1.7, 'poster_seraphine_2'), (-2.1, 1.65, 'poster_lantern')):
                P.paste(L, n, (at(y), -.006, z), 1.05)
        with L.at((W1, Y0 / 2, 0), '-x'):
            at = lambda y: Y0 / 2 - y
            for y, z, n in ((-5.2, 1.5, 'poster_wall'), (-3.55, 1.6, 'poster_batteries')):
                P.paste(L, n, (at(y), -.006, z), 1.05)
    for x, y, a in ((1.35, -3.0, 10), (1.42, -2.2, -14)):
        L.prop('cardbox', (x, y, 0), a)
    L.prop('trash_bag', (4.1, -5.75, 0), 40)
    L.prop('trash_bag', (3.75, -5.55, 0), 190)
