"""What happens here: start, four fights, where people come from, what lies about, where to look.
Pickups are given at the height of the feet of whoever takes them; the game floats the thing a metre higher."""
from . import parts as P
from .ground import PAVE
from .square import BZ


def spawns(L):
    S = lambda i, x, y, z, fx, fy: L.spawn(i, (x, y, z), face=(fx, fy))
    # the row: three idlers under the lanterns, then trouble from the side passage and the far end
    S('r1', 1.3, 12.7, 0, 2.7, 0)
    S('r2', -1.2, 15.4, 0, 1.5, 0)
    S('r3', 2.9, 17.2, 0, 2.0, 0)
    S('r4', 9.5, 20.6, PAVE, 9.5, 16)
    S('r5', 9.9, 19.5, PAVE, 9.5, 16)
    S('r6', -7.2, 32.3, PAVE, 0, 32)
    # the noodle bar: behind its south wall and in the store; then the far end of the row
    S('n1', -8.0, 15.2, PAVE, -4, 18)
    S('n2', -9.7, 15.5, PAVE, -4, 18)
    S('n3', -13.6, 22.7, PAVE, -9, 22.8)
    S('n4', -13.6, 21.4, PAVE, -9, 22.8)
    S('n5', 7.3, 32.3, PAVE, 0, 32)
    S('n6', -7.6, 32.0, PAVE, 0, 32)
    S('n7', 7.6, 31.8, PAVE, 0, 32)
    # the square: both ends of the bridge, both side doors, the north passage
    S('b1', -12.9, 45.4, BZ, 0, 44)
    S('b2', 12.9, 45.2, BZ, 0, 44)
    S('b3', -13.2, 42.7, BZ, 0, 44)
    S('b4', 13.2, 42.7, BZ, 0, 44)
    S('s1', -12.9, 37.7, 0, -8, 35.5)
    S('s2', 12.9, 46.9, 0, 8, 48.2)
    S('s3', -9.6, 55.2, 0, -7.7, 50)
    S('s4', -7.2, 55.4, 0, -7.7, 50)
    S('s5', 13.2, 48.7, 0, 8, 48.2)
    S('s6', -13.4, 36.4, 0, -8, 35.5)
    # the gate: a man in a boiler on the platform, friends in the side rooms
    S('g1', 3.5, 60.4, 0, 3.5, 50)
    S('g2', -4.9, 60.9, 0, 0, 60)
    S('g3', 11.9, 60.9, 0, 7, 60)
    S('g4', -5.4, 59.5, 0, 0, 60)
    S('g5', 12.4, 59.6, 0, 7, 60)


def fights(L):
    L.encounter('row', 'Clear the row', ((-5.5, 1.0), (5.5, 13.0)),
                [(0, 0, 'gunner@r1 r2 r3'), (15, 1, 'rusher@r4 r5, gunner@r6')], checkpoint=(2.7, -2.4, 0, 180))
    L.encounter('noodles', 'Last orders', ((-12.5, 14.6), (5.5, 30.0)),
                [(0, 0, 'shotgunner@n1 n2, gunner@n3 n4'), (17, 1, 'gunner@n5 n6 n7')], gates=['grille'], checkpoint=(.4, 11.9, 0, 180))
    L.encounter('square', 'Shrine Square', ((-11, 35.6), (11, 52.6)),
                [(0, 0, 'gunner@b1 b2 b3, rusher@s1 s2'), (20, 2, 'shotgunner@s3 s5, gunner@b4 s4 s6'), (20, 2, 'rusher@s1 s2 s3 s6')], gates=['tram'], checkpoint=(.6, 32.2, 0, 180))
    L.encounter('gate', 'Catch the tram', ((-2.8, 50.4), (9.8, 62.0)),
                [(0, 0, 'heavy@g1, gunner@g2 g3 g4'), (22, 1, 'gunner@g5 g2 g3')], checkpoint=(3.5, 48.6, 0, 180))


def things(L):
    # the Hornet somebody left on a crate, by the light of the chemist
    with L.chunk('row_r'):
        with L.at((3.35, 11.5, 0), 12):
            L.box((0, 0, .01), (.7, .7, .68), mat='wood_dark', tint='#b8a088', wet=.4, bevel=.02)
            P.boxes(L, [(sx * .33, sy * .33, 0, .07, .07, .71) for sx in (-1, 1) for sy in (-1, 1)] + [(0, s * .345, z, .6, .03, .08) for s in (-1, 1) for z in (.02, .6)], mat='wood_dark', tint='#8a7464', lm=.3)
    L.pickup('hornet', (3.35, 11.5, .05))
    L.pickup('loudhailer', (-9.0, 19.9, .32))
    L.pickup('health', (-3.3, 12.4, 0))
    L.pickup('health', (-3.4, 32.6, 0))
    L.pickup('burn', (3.6, 32.5, 0))
    L.pickup('health', (6.9, 50.6, 0))
    # loose furniture: what bodies go through
    F = lambda items: [L.prop(t, (x, y, z), a) for t, x, y, z, a in items]
    F([  # fruit stall and pawnbroker, left
        ('crate', -3.42, 7.55, 0, 8), ('crate_plastic', -3.5, 6.74, 0, 84), ('crate_plastic', -3.48, 6.74, .3, 95), ('cardbox', -4.6, 7.55, PAVE, 12),
        # lantern seller, right
        ('crate', 3.42, 7.75, 0, -10), ('crate', 3.46, 7.72, .7, 14), ('lantern', 3.5, 5.1, 0, 0), ('lantern', 3.12, 4.7, 0, 40), ('sign_board', 3.1, 3.9, 0, 200),
        # tea house bench corner and capsule door
        ('sign_board', -3.5, 8.9, 0, 175), ('umbrella', -4.7, 10.7, PAVE, 0),
        # karaoke corner
        ('barrel', 4.7, 15.0, PAVE, 0), ('crate_plastic', 3.5, 12.4, 0, 20), ('crate_plastic', 3.5, 12.4, .3, 32),
        # a table made of two crates and a plank, full of glass: one in front of the splat wall, one by the laundry
        ('crate', 3.40, 23.55, 0, 90), ('crate', 3.40, 24.7, 0, 84), ('plank', 3.40, 24.12, .7, 90), ('bottle', 3.35, 23.8, .74, 0), ('bottle', 3.45, 24.0, .74, 30), ('bottle', 3.37, 24.25, .74, 60), ('bowl', 3.43, 24.5, .74, 0),
        ('crate', -3.40, 24.4, 0, 6), ('crate', -3.40, 25.42, 0, -5), ('plank', -3.40, 24.9, .7, 88), ('bottle', -3.35, 24.6, .74, 0), ('bottle', -3.45, 24.85, .74, 50), ('bottle', -3.37, 25.15, .74, 80),
        ('barrel', 4.3, 19.6, PAVE, 0), ('cardbox', 4.75, 26.9, PAVE, 30), ('cardbox', -4.6, 31.6, PAVE, -12), ('trash_bag', 4.8, 31.0, PAVE, 0),
        # the square
        ('crate', 4.52, 36.1, 0, 14), ('crate', 5.42, 36.0, 0, -8), ('crate', 4.98, 36.05, .7, 5), ('barrel', 8.2, 45.6, 0, 0), ('barrel', -4.6, 50.6, 0, 0), ('crate_plastic', 7.0, 34.7, 0, 5),
        ('noodle_stool', 7.2, 35.7, 0, 10), ('noodle_stool', 9.6, 35.8, 0, 50), ('crate', -6.0, 51.4, 0, 20), ('umbrella', -3.7, 41.9, 0, 0),
        # the station
        ('barrel', 9.2, 54.6, 0, 0), ('crate', -2.2, 54.4, 0, 12), ('crate_plastic', .9, 60.6, 0, 40)])


def probes(L):
    L.reflection_probe((2.7, -7.0, 1.9), (.9, -15, 0), (4.5, .5, 9))
    L.reflection_probe((.2, 7.0, 2.1), (-5.5, .5, 0), (5.5, 15.5, 9))
    L.reflection_probe((.2, 24.0, 2.1), (-5.5, 15.5, 0), (5.5, 34, 9))
    L.reflection_probe((-7.2, 19.0, 1.8), (-12.5, 14.5, 0), (-5.6, 23.5, 3.4))
    L.reflection_probe((1.6, 39.5, 2.0), (-11, 34, 0), (11, 53, 11))
    L.reflection_probe((3.5, 56.8, 2.0), (-3, 53.6, 0), (10, 62, 6.5))


def views(L):
    """The walk, at the height of the player's camera: 2.8 m behind and 0.6 m to the right, eye 1.9 m up."""
    def walk(name, x, y, tx, ty, tz=1.9, z=0.0, up=1.9):
        import math
        d = math.hypot(tx - x, ty - y)
        fx, fy = (tx - x) / d, (ty - y) / d
        yaw = math.degrees(math.atan2(fx, -fy))
        L.view(name, (x - fx * 2.75 + fy * .58, y - fy * 2.75 - fx * .58, z + up), (tx, ty, tz), hero=(x, y, z, yaw))
    walk('01_start', 2.7, -11.4, 2.45, 10, 2.7)
    walk('02_alley', 2.5, -5.2, 2.1, 12, 2.6)
    walk('03_mouth', 2.3, -.3, -.7, 14, 2.5)            # hero shot 1: out of the alley, into the light
    walk('04_row', .4, 5.6, -.3, 22, 2.5)
    walk('05_chemist', -.8, 9.8, 5.0, 16.5, 2.4)
    walk('06_glass', 1.9, 18.2, -9.0, 19.3, 1.75)       # hero shot 2: the bar through its window
    walk('07_counter', -7.1, 17.75, -8.9, 23.4, 1.65, PAVE)
    walk('08_out', -6.6, 21.6, 3.5, 24.0, 1.8, PAVE)
    walk('09_far_end', .2, 25.4, .3, 40, 2.9)
    walk('10_square', 2.3, 37.3, -.6, 46, 3.7, up=1.65)  # hero shot 3: the bridge, the cold light, the flood
    walk('11_shrine', -2.6, 36.6, -8.2, 40.4, 1.9)
    walk('12_bridge', 2.6, 44.0, -3.0, 36.0, 3.7, BZ)
    walk('13_back', -6.0, 44.0, 1.5, 26.0, 3.2, BZ)
    walk('14_gate', 2.6, 47.6, 3.6, 58, 2.9)
    walk('15_tram', 3.4, 55.0, 3.5, 63, 2.0)
    L.view('17_flood', (3.0, 38.6, 1.7), (4.4, 45.4, 5.6))
    walk('16_home', .3, 30.0, .2, 6.0, 2.6)
