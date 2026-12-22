"""The proving ground: a flooded pump hall somebody turned into a shooting range. 24 x 18 m.
    tools/heavy.sh blender python3 blender/levels/testroom.py plan | view [name...] | walk | none | draft | mid | final"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lib'))
from nhkit import Level, arch_shape

X, Y, H, DECK = 12.0, 9.0, 7.0, 3.2
EDGE = 5.3  # front edge of the balcony
STEEL, DARK, PAINT = '#262a34', '#15171d', '#3d4a52'

L = Level('testroom', 'Proving Ground', 'Pump Hall Nine', bounds=((-X, -Y, 0), (X, Y, H)), ambience='lobby', music='tower', exposure=1.0)
L.group(0, 'magenta', 'flicker', speed=1.0, min=0.35, max=1.0)
L.group(1, 'cyan', 'steady', min=1.0, max=1.0)
L.group(2, 'amber', 'pulse', speed=0.6, min=0.45, max=1.0)
L.sky('#2a3f66', 0.7)
L.fog('#0e1428', density=0.022, falloff=0.16)
L.key_light((6.4, -4.6, 13.5), (-0.6, 0.9, 0), 'moon', light=230, angle=34, reach=26, shafts=1.0)


def puddles(x, y, z):
    """Wetter in the middle, where the roof leaks, and in a few old hollows."""
    a = math.exp(-((x + 0.5) ** 2 + (y - 0.5) ** 2) / 26)
    b = math.exp(-((x - 7) ** 2 + (y + 5) ** 2) / 9) + math.exp(-((x + 8) ** 2 + (y + 4) ** 2) / 10)
    return min(1, 0.45 + 0.6 * a + 0.5 * b)


# ------------------------------------------------------------ shell
with L.chunk('floor'):
    L.floor((-X, -Y), (X, Y), mat='concrete', tint='#b9bcc4', wet=puddles, divide=1.5)
    for x in (-3.2, 3.2):  # drains either side of the middle lane
        for y in range(-8, 5, 2):
            L.grate((x, y + 0.6, 0), 0.34, 1.7, bars=5)
    L.trim([(-X, Y, 0), (X, Y, 0), (X, -Y, 0), (-X, -Y, 0)], 'skirting', 1.4, mat='concrete', tint='#6d7078', closed=True, wet=0.6)

with L.chunk('walls'), L.style(wet=0.35):
    doors = [('-y', 12, 3.4, 3.0), ('+y', 4.2, 1.1, 2.2), ('+y', 5.0, 1.1, 2.2, DECK),
             *[('+x', y, 2.2, 3.4, 2.4, 'arch') for y in (3.2, 7.4, 11.6)], *[('-x', y, 1.6, 1.1, 4.9) for y in (3.4, 6.4)]]
    walls = L.room((-X, -Y), (X, Y), H, 0.35, doors=doors, mat='concrete_panel', tint='#a9adb5', grime=0.5)
    # tiled lower band with a brass line, broken by pilasters
    for a, b, rot in (((-X, 0), (-X, 0), '+x'), ((X, 0), (X, 0), '-x')):
        with L.at((a[0], 0, 0), rot):
            L.box((0, -0.02, 0.18), (2 * Y - 0.02, 0.04, 1.5), mat='tiles', tint='#54707a', collide=None, bevel=0.006, grime=0.55)
            L.box((0, -0.03, 1.68), (2 * Y - 0.02, 0.06, 0.05), mat='metal_painted', tint=DARK, collide=None)
            for s in range(-2, 3):
                L.box((s * 4.2, -0.1, 0), (0.42, 0.2, H), mat='concrete', tint='#8f939c', bevel=0.025, grime=0.45)
                L.box((s * 4.2, -0.12, 0), (0.52, 0.24, 0.32), mat='metal_painted', tint=DARK, collide=None, bevel=0.015)
    with L.at((0, -Y, 0), '+y'):
        for s in (-1, 1):
            L.box((s * 6.95, -0.02, 0.18), (10.0, 0.04, 1.5), mat='tiles', tint='#54707a', collide=None, bevel=0.006, grime=0.55)
            L.box((s * 6.95, -0.03, 1.68), (10.0, 0.06, 0.05), mat='metal_painted', tint=DARK, collide=None)

with L.chunk('roof'), L.style(lm=0.6):
    # roof with a broken skylight: the key light falls through it
    sx0, sx1, sy0, sy1 = 0.6, 6.2, -5.0, -0.6
    for lo, hi in (((-X, -Y), (sx0, Y)), ((sx1, -Y), (X, Y)), ((sx0, -Y), (sx1, sy0)), ((sx0, sy1), (sx1, Y))):
        L.slab(lo, hi, H + 0.3, 0.3, mat='concrete', tint='#7a7d86')
    for i in range(1, 6):
        x = sx0 + (sx1 - sx0) * i / 6
        L.box((x, (sy0 + sy1) / 2, H + 0.12), (0.07, sy1 - sy0, 0.12), mat='metal_painted', tint=DARK, collide=None)
    for i in range(1, 4):
        if i != 2:
            L.box(((sx0 + sx1) / 2, sy0 + (sy1 - sy0) * i / 4, H + 0.12), (sx1 - sx0, 0.07, 0.1), mat='metal_painted', tint=DARK, collide=None)
    L.trim([(sx0, sy0, H - 0.12), (sx0, sy1, H - 0.12), (sx1, sy1, H - 0.12), (sx1, sy0, H - 0.12)], 'step', 2, tint=DARK, closed=True)
    for y in (-7.4, -5.4, -0.2, 3.4, 7.4):
        L.beam((-X, y, H), (X, y, H), 0.24, 0.42, tint=STEEL)
    for x in (-6.4, 6.9):
        L.beam((x, -Y, H - 0.42), (x, Y, H - 0.42), 0.16, 0.24, tint=STEEL)

# ------------------------------------------------------------ balcony and stairs
with L.chunk('balcony'):
    L.slab((-X, EDGE), (X, Y), DECK, 0.16, mat='metal_plate', wet=0.3)
    L.box((0, EDGE + 0.04, DECK - 0.36), (2 * X, 0.12, 0.42), mat='metal_painted', tint=PAINT, collide=None, bevel=0.015, wet=0.2)
    for z in (DECK - 0.33, DECK + 0.02):
        L.box((0, EDGE - 0.03, z), (2 * X, 0.03, 0.04), mat='metal_painted', tint=DARK, collide=None, bevel=0.006)
    for x in (-8.6, -4.3, 0, 4.3, 8.6):
        L.beam((x, EDGE, DECK - 0.16), (x, Y, DECK - 0.16), 0.14, 0.2, tint=STEEL)
        L.column((x, EDGE + 0.5, 0), DECK - 0.36, 0.2, 'steel', mat='metal_painted', tint=PAINT)
    L.stairs((-10.55, EDGE - 17 * 0.29, 0), 1.9, 18, DECK / 18, 0.29, style='metal', rails='r')
    L.railing([(-9.55, EDGE + 0.1, DECK), (-3.2, EDGE + 0.1, DECK)], style='cables')
    L.railing([(-3.2, EDGE + 0.1, DECK), (3.2, EDGE + 0.1, DECK)], style='glass', post=2.1)
    L.railing([(3.2, EDGE + 0.1, DECK), (X, EDGE + 0.1, DECK)], style='cables')
    L.neon_tube([(-9.4, EDGE - 0.04, DECK - 0.44), (X - 0.1, EDGE - 0.04, DECK - 0.44)], 'amber', group=2, light=0.75, r=0.011, back=False)
    for k, o in enumerate((dict(lamp='red', window=True), dict(tint='#5a2a2c'))):
        with L.at(walls['+y'].hole(k)):
            L.door((0, -0.1, 0), w=1.08, **o)

# ------------------------------------------------------------ range booth under the balcony
with L.chunk('booth'):
    for i, x in enumerate((-2.15, 0, 2.15)):
        L.glass((x, EDGE + 1.05, 0.95), 2.0, 1.55)
    L.box((0, EDGE + 1.05, 0), (6.6, 0.16, 0.95), mat='wood_dark', bevel=0.012)
    L.box((0, EDGE + 1.05, 2.5), (6.6, 0.16, 0.34), mat='wood_dark', bevel=0.012)
    for x in (-3.24, -1.08, 1.08, 3.24):
        L.box((x, EDGE + 1.05, 0.95), (0.13, 0.13, 1.55), mat='metal_painted', tint=DARK, bevel=0.01)
    L.shelf((1.6, Y, 0.9), 2.6, 1.7, rows=4, light='warm', bottles=0.8)
    L.counter((1.6, Y - 1.0, 0), 2.6, 0.5, 0.95, panels=False, kick=False, cover=False)
    L.lamp('pendant', (-1.9, 7.6, DECK - 0.16), light=4.2, drop=0.65)
    L.lamp('pendant', (1.6, 7.6, DECK - 0.16), light=4.2, drop=0.65)
    L.prop('table_round', (-1.9, 7.7, 0))
    for r, p in ((20, (-2.7, 7.6, 0)), (200, (-1.1, 7.9, 0))):
        L.prop('chair', p, r + 90)
    for i, p in enumerate(((-2.05, 7.75), (-1.75, 7.55), (-1.7, 7.9))):
        L.prop('bottle', (*p, 0.75), i * 40)

# ------------------------------------------------------------ columns, cover, clutter
with L.chunk('hall'):
    for x in (-5.4, 7.6):
        for y in (-3.4, 2.4):
            L.column((x, y, 0), H, 0.8, 'square', mat='concrete', tint='#9da1aa', trim_mat='metal_painted', trim_tint=PAINT, wet=0.4, grime=0.5)
            for z in (2.35, 2.55):
                L.box((x, y, z), (0.84, 0.84, 0.05), mat='brass', collide=None, bevel=0.008)
            L.cover((x, y - 0.8, 0), (x, 9), 'high')
            L.cover((x, y + 0.8, 0), (x, -9), 'high')
    L.barrier((-1.9, -2.6, 0), 2.6, stripe='cyan')
    L.barrier((2.6, 0.6, 0), 2.6, stripe='cyan')
    L.barrier((-2.4, 2.7, 0), 3.0, stripe='amber')
    L.barrier((9.7, -0.6, 0), 2.2, rot=90)
    L.barrier((-8.4, -2.0, 0), 2.2, rot=90)
    # the old pump, now furniture
    with L.at((9.3, 3.4, 0), 20):
        L.box((0, 0, 0), (2.2, 1.2, 0.16), mat='concrete', wet=0.6, bevel=0.02)
        L.cylinder((-0.35, 0, 0.72), 0.46, 1.1, (0, 90, 0), seg=24, bevel=0.03, mat='metal_painted', tint='#3f6a63')
        L.lathe([(0.46, 0), (0.56, 0), (0.56, 0.07), (0.44, 0.07), (0.3, 0.3), (0.16, 0.34), (0.16, 0.5), (0, 0.5)], (0.72, 0, 0.72), (0, 90, 0), seg=24, bevel=0.012, mat='metal_painted', tint='#3f6a63')
        for i in range(10):
            a = i * math.tau / 10
            L.cylinder((0.79, math.cos(a) * 0.51, 0.72 + math.sin(a) * 0.51), 0.028, 0.03, (0, 90, 0), seg=6, bevel=0.004, mat='metal_brushed', lm=0.2)
        for x in (-0.25, 0.45):
            L.box((x, 0, 0.16), (0.16, 0.9, 0.3), mat='metal_painted', tint='#2c4a46', collide=None, bevel=0.015)
        L.pipe([(0.2, 0, 1.1), (0.2, 0, 1.75), (0.2, 2.2, 1.75)], 0.11, tint='#3f6a63')
        L.collider((0, 0, 0), (2.2, 1.1, 1.25), surface='metal')
    L.prop('crate', (4.6, -4.4, 0), 8)
    L.prop('crate', (5.4, -4.5, 0), -5)
    L.prop('crate', (5.0, -4.45, 0.7), 14)
    L.prop('crate', (-8.8, 2.0, 0), 30)
    L.prop('barrel', (-3.9, 0.4, 0))
    L.prop('barrel', (10.8, -6.2, 0))
    L.prop('barrel', (10.1, -6.7, 0))
    L.prop('chair', (0.6, -5.2, 0), 160)
    L.prop('chair', (-7.2, -5.6, 0), 40)
    L.prop('table_round', (8.9, -7.4, 0), 10)
    for i, p in enumerate(((8.8, -7.3), (9.05, -7.5), (8.75, -7.6))):
        L.prop('bottle', (*p, 0.75), i * 70)

# ------------------------------------------------------------ light and signs
with L.chunk('signs'):
    with L.at((-X, -3.4, 0), '+x'):
        L.neon_text('SLOW', (0, -0.06, 4.05), 0.95, 'magenta', group=0, light=0.8, plate='metal_painted')
        L.neon_text('DOWN', (0, -0.06, 2.75), 0.95, 'magenta', group=0, light=0.8, plate='metal_painted')
    with L.at((0, Y, 0), '-y'):
        L.neon_text('HALL NINE', (3.4, -0.05, 5.0), 0.85, 'cyan', group=1, light=0.9)
        L.neon_shape('diamond', (-0.2, -0.05, 5.4), 1.1, 'cyan', group=1, light=0.9)
        L.neon_text('MIND THE GLASS', (7.6, -0.05, 1.9), 0.24, 'amber', group=2, light=0.6)
    for i, a in enumerate(walls['+x'].hole(k) for k in range(3)):
        with L.at(a):
            L.window((0, 0.1, 0), 2.16, 3.36, glass=None, cols=3, rows=5, sill=False, depth=0.08)
            L.glow_panel((0, 0.02, 1.7), 2.1, 3.3, col='#7fa6ff', intensity=1.4, light=6.0)
    for k in range(2):
        with L.at(walls['-x'].hole(k)):
            L.window((0, 0.0, 0), 1.6, 1.1, glass='lit', cols=2, rows=2, glow='lantern', intensity=1.6, light=1.4, rot=180)
    for x, y in ((-8.4, -7.0), (-0.4, -7.0), (9.6, -2.6)):
        L.lamp('tube', (x, y, 4.6), 'cold', light=1.7, size=1.5)
        for s in (-0.6, 0.6):
            L.cable((x + s, y, 4.62), (x + s, y, H - 0.05), 0)
    for x in (-10.2, -6.4, 6.4, 10.2):
        L.lamp('bulkhead', (x, Y, 2.3), 'warm', light=1.3)

with L.chunk('service'):
    with L.at((-X, 0, 0), '+x'):
        L.pipe([(8.4, -0.16, 0), (8.4, -0.16, 5.9), (-8.4, -0.16, 5.9)], 0.09, tint='#6a4a30')
        L.pipe([(8.1, -0.13, 0), (8.1, -0.13, 5.65), (-8.4, -0.13, 5.65)], 0.05, tint='#5d6670')
        L.fuse_box((-6.3, -0.04, 1.75), 0.6, 0.8)
        L.vent((1.4, 0, 6.3), 0.9, 0.5)
    with L.at((X, 0, 0), '-x'):
        L.ac_unit((-7.0, 0, 3.4))
        L.fuse_box((7.9, 0, 3.0), 0.5, 0.7)
        L.conduit([(6.9, 0, 1.75), (6.9, 0, 5.9), (2.0, 0, 5.9)])
    with L.at((0, -Y, 0), '+y'):
        L.shutter((0, 0.12, 0), 3.4, 3.0, tint='#59636c', wet=0.4)
        L.fan((-7.2, 0, 4.6), 0.5)
        L.fan((7.2, 0, 4.6), 0.5)
        L.neon_tube([(-1.9, -0.06, 3.55), (1.9, -0.06, 3.55)], 'red', light=0.5)
    L.duct([(-3.4, -Y, H - 0.75), (-3.4, 4.6, H - 0.75), (-3.4, Y, H - 0.75)], 0.6, 0.4)
    L.cables((-X, 1.6, 6.2), (X, 1.9, 6.1), 4, sag=0.7)
    L.cables((6.9, -8, 6.2), (6.9, 8, 6.2), 3, sag=0.4)

# ------------------------------------------------------------ game
L.start((0, -7.6, 0), yaw=180)
L.exit((-7.8, 8.1, 0))
for i, (x, y, z) in enumerate(((-4.0, 4.6, 0), (4.4, 4.4, 0), (0.2, 4.4, 0), (10.6, 6.6, 0), (-8.2, 4.9, 0), (2.0, 8.0, DECK), (-3.2, 8.0, DECK), (10.8, 1.2, 0))):
    L.spawn(f's{i}', (x, y, z), face=(0, -6))
L.encounter('e0', 'Clear the hall', ((-X, -6.6), (X, Y)), [(0, 0, 'gunner@s0 s1 s2, rusher@s4'), (14, 1, 'gunner@s3 s5 s6, rusher@s7, shotgunner@s2, gunner@s0')], checkpoint=(0, -7.6, 0, 180))
L.pickup('hornet', (-6.0, -7.4, 0))
L.pickup('loudhailer', (6.4, -7.6, 0))
L.pickup('health', (-0.4, 5.7, 0))
L.reflection_probe((0, -1.5, 1.9), (-X, -Y, 0), (X, EDGE, H))
L.reflection_probe((0, 7.4, 1.7), (-X, EDGE, 0), (X, Y, DECK))

L.view('start', (0.9, -10.6 + 2.2, 2.15), (-0.2, 2.0, 1.75), hero=(0, -5.4, 0, 180))
L.view('left', (4.6, -5.6, 2.0), (-9.5, 1.4, 1.9), hero=(1.6, -3.9, 0, 215))
L.view('right', (-6.4, -6.0, 2.1), (8.5, 2.4, 1.8), hero=(-4.2, -5.2, 0, 140))
L.view('booth', (1.9, 1.9, 1.8), (-0.6, 8.6, 1.5), hero=(1.2, 3.6, 0, 170))
L.view('deck', (7.5, 8.2, 5.2), (-3.0, -2.4, 0.8), hero=(5.4, 6.9, DECK, 40))
L.view('back', (0.5, 7.6, 5.4), (0.4, -6.0, 1.4))

if __name__ == '__main__':
    L.main()
