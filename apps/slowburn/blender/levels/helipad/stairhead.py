"""Where the lift lets you out: a warm, dull little room with the storm in its doorway."""
from .base import COAL, INK, L, PALE, STEEL, bar, hazard, lettering, louvre, paint, rail

X0, X1, Y0, Y1, H = -9.4, -4.6, -19.2, -14.25, 3.0
XM = (X0 + X1) / 2
DOOR = 3.4


def build():
    with L.chunk('stairhead'), L.style(mat='metal_painted', wet=0.0):
        L.floor((X0, Y0), (X1, Y1 + 0.25), mat='tiles', tint=paint('#8b8f98', 'tiles', 0.55), wet=lambda x, y, z: max(0.0, min(1.0, (y + 17.4) / 2.6)), divide=0.9, mirror=False)
        o = dict(mat='concrete_panel', tint=paint('#8f959f', 'concrete_panel'), bevel=0.01, lm=0.8)
        L.wall((X0, Y0), (X0, Y1 + 0.25), H + 0.3, 0.25, align='left', **o)
        L.wall((X1, Y0), (X1, Y1 + 0.25), H + 0.3, 0.25, align='right', **o)
        L.wall((X0 - 0.25, Y0), (X1 + 0.25, Y0), H + 0.3, 0.25, align='right', **o)
        L.wall((X0, Y1), (X1, Y1), H + 0.3, 0.25, align='left', openings=[((X1 - X0) / 2, DOOR, 2.5)], **o)
        # roof with a lip and a canopy over the door
        L.slab((X0 - 0.45, Y0 - 0.45), (X1 + 0.45, Y1 + 0.45), H + 0.42, 0.42, mat='concrete', tint=paint('#4a515d', 'concrete'), wet=0.9, bevel=0.03)
        L.slab((XM - DOOR / 2 - 0.35, Y1 + 0.3), (XM + DOOR / 2 + 0.35, Y1 + 1.55), 2.86, 0.14, tint=COAL, bevel=0.02, wet=0.6)
        for s in (-1, 1):
            bar((XM + s * 1.7, Y1 + 0.27, 3.25), (XM + s * 1.7, Y1 + 1.45, 2.86), 0.016, 'metal_brushed')
        # inside: wainscot, skirting, handrail, ceiling battens
        for x, r in ((X0, '+x'), (X1, '-x')):
            with L.at((x, (Y0 + Y1) / 2, 0), r):
                L.box((0, -0.012, 0), (Y1 - Y0, 0.024, 1.25), mat='metal_painted', tint=paint('#3b4350'), collide=None, bevel=0.004, grime=0.4)
                L.box((0, -0.02, 1.25), (Y1 - Y0, 0.04, 0.05), mat='metal_brushed', collide=None, bevel=0.006)
                L.box((0, -0.02, 0), (Y1 - Y0, 0.04, 0.12), tint=INK, collide=None, bevel=0.006)
        # the lift behind you
        with L.at((XM, Y0, 0), '+y'):
            L.box((0, -0.03, 0), (2.5, 0.06, 2.62), tint=COAL, collide=None, bevel=0.01)
            for s in (-1, 1):
                L.box((s * 0.505, -0.05, 0.02), (1.0, 0.05, 2.2), mat='metal_brushed', collide=None, bevel=0.006, uvrot=90)
                L.box((s * 0.505, -0.078, 0.02), (0.9, 0.006, 0.34), mat='metal_plate', collide=None, bevel=0.002)
            L.box((0, -0.05, 2.22), (2.06, 0.06, 0.1), mat='metal_brushed', collide=None, bevel=0.008)
            L.box((1.5, -0.02, 1.1), (0.16, 0.04, 0.34), mat='metal_brushed', collide=None, bevel=0.006)
            L.glow_panel((1.5, -0.043, 1.32), 0.05, 0.05, col='red', intensity=6, light=0.02)
            L.neon_text('R', (0, -0.06, 2.36), 0.17, 'red', font='sans', intensity=8, light=0.7, r=0.006)
        # signs with the company's sense of humour
        with L.at((X1, -16.3, 0), '-x'):
            lettering('ROOF', (0, -0.002, 1.98), 0.52, col=paint('#23272f', 'plaster'))
            lettering('EXECUTIVES ONLY. ALL OTHERS: INDOORS.', (0, -0.002, 1.74), 0.115, col=paint('#23272f', 'plaster'))
        with L.at((X0, -16.6, 0), '+x'):
            lettering('MIND THE WEATHER', (0, -0.002, 1.72), 0.26, col=paint('#8a1a22', 'plaster'))
            L.fuse_box((-1.55, 0, 1.9), 0.5, 0.75, tint=PALE)
        # ceiling light: one good batten, one tired
        L.lamp('tube', (XM, -17.6, H), 'warm', light=2.2, size=2.4, intensity=9)
        L.lamp('tube', (XM, -15.5, H), 'warm', light=1.5, size=2.4, intensity=8, fx='flicker')
        # threshold: grating, striped nosing
        L.box((XM, Y1 + 0.12, 0), (DOOR, 0.5, 0.012), mat='metal_plate', wet=1, collide=None, bevel=0.003)
        hazard((XM, Y1 + 0.62, 0.0), DOOR, 0.16, (-90, 0, 0), 0.26)
        # rolled-up shutter and its guides: the way out is open
        with L.at((XM, Y1 + 0.25, 0), '+y'):
            L.box((0, -0.13, 2.5), (DOOR + 0.24, 0.26, 0.3), tint=COAL, collide=None, bevel=0.02, wet=0.4)
            for s in (-1, 1):
                L.box((s * (DOOR / 2 + 0.05), -0.05, 0), (0.1, 0.1, 2.5), tint=COAL, collide=None, bevel=0.01, wet=0.4)
                L.lamp('bulkhead', (s * (DOOR / 2 + 0.42), 0, 2.05), 'warm', light=2.0)
            lettering('STAIR HEAD 1', (-DOOR / 2 - 0.36, -0.004, 1.5), 0.13, font='sans')
    # outside dressing on the roof
    with L.chunk('stairhead'), L.style(mat='metal_painted', wet=0.7, lm=0.6):
        z = H + 0.42
        L.ac_unit((-8.6, -14.7, z), '+y', bracket=False, pipe=0, tint=paint('#8d949e'))
        L.lathe([(0.2, 0), (0.2, 0.5), (0.34, 0.56), (0.34, 0.66), (0.12, 0.82), (0, 0.82)], (-5.4, -16.2, z), seg=16, bevel=0.01, tint=STEEL)
        rail([(X0 - 0.3, Y1 + 0.3, z), (X1 + 0.3, Y1 + 0.3, z)], 0.9, solid=0)
        L.lamp('beacon', (X1 + 0.2, Y1 + 0.2, z), 'red', light=5.0, group=1)
        with L.at((X1 + 0.25, -16.4, 0), '+x'):
            louvre((0, 0, 1.5), 1.6, 1.1, tint=STEEL)
            L.conduit([(-1.4, 0, 0.0), (-1.4, 0, 2.7), (1.2, 0, 2.7)])
        with L.at((X0 - 0.25, -16.4, 0), '-x'):
            louvre((0, 0, 1.5), 1.6, 1.1, tint=STEEL)
