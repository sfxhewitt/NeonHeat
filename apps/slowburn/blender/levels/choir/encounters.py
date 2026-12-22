"""Who waits where. Arrivals come out of the crew passages behind the stairs and the back of the VIP,
which nobody on the floor can see into; the other points are spares for the endless mode."""
from dims import *


def build(L):
    L.start((0, -18.0, 0), yaw=180)
    L.exit((-LX - 1.3, DOCK_Y, 0), 1.6)

    # ---------------- 1 door
    L.spawn('d1', (-6.85, -14.5, 0), face=(0, -17))
    L.spawn('d2', (3.7, -11.9, 0), face=(0, -18))
    L.spawn('d3', (-0.5, -8.9, 0), face=(0, -18))
    L.cover((2.42, BY1 - 0.98, 0), (2.0, -20), 'high')
    L.cover((-2.42, BY1 - 0.98, 0), (-2.0, -20), 'high')
    L.encounter('door', 'Get past the doormen', ((-BX, -16.7), (BX, BY1)), [(0, 0, 'gunner@d1 d2, shotgunner@d3')], checkpoint=(0, -18.0, 0, 180))

    # ---------------- 2 floor
    W, E = -11.0, 11.0
    L.spawn('f1', (-9.9, 9.4, 0), face=(0, 2))              # by the booths
    L.spawn('f2', (11.6, 7.6, 0), face=(0, 2))              # behind the bar
    L.spawn('f3', (1.5, 21.5, SZ), face=(0, 2))             # at the pulpit
    L.spawn('f4', (3.6, 15.0, DZ), face=(0, 2))             # on the light
    L.spawn('w1', (-12.2, 20.0, 0), face=(W, 16))           # west crew passage
    L.spawn('w2', (-9.9, 22.6, 0), face=(W, 16))
    L.spawn('w3', (-12.2, 22.8, 0), face=(W, 16))
    L.spawn('e1', (12.2, 19.2, 0), face=(E, 16))            # cellar passage
    L.spawn('e2', (9.9, 22.6, 0), face=(E, 16))
    L.spawn('e3', (12.3, 22.8, 0), face=(E, 16))
    L.spawn('c1', (-12.0, 1.3, 0), face=(0, 10))            # corners under the south gallery
    L.spawn('c2', (11.9, 1.2, 0), face=(0, 10))
    L.spawn('g1', (-12.0, 8.9, GZ), face=(0, 8))            # galleries
    L.spawn('g2', (12.0, 7.9, GZ), face=(0, 8))
    L.spawn('v1', (-5.9, -5.7, GZ), face=(0, 6))            # VIP
    L.spawn('v2', (5.9, -5.7, GZ), face=(0, 6))
    L.encounter('floor', 'Clear the dance floor', ((-LX, 0.7), (LX, 17.0)), [
        (0, 0, 'gunner@f1 f2 f3 f4'),
        (16, 1, 'rusher@w1 e1 w3, gunner@w2 e2'),
        (18, 2, 'shotgunner@w3 e3, gunner@e2 w1 v1 v2'),   # the last two run out of the lounge to the rails
    ], gates=['throat'], checkpoint=(0, -2.6, 0, 180))

    # ---------------- 3 gallery: the tower's people now
    L.spawn('s1', (-6.9, 1.9, GZ), face=(-3, 20))           # long rifles on the south side, across the void from either stair
    L.spawn('s2', (6.9, 1.9, GZ), face=(3, 20))
    L.spawn('k1', (-11.0, 10.2, GZ), face=(-9, 22))
    L.spawn('k2', (11.0, 10.2, GZ), face=(9, 22))
    L.encounter('gallery', 'Silence the gallery', ((-GX, 0.1, GZ - 0.4), (GX, GY - 0.05, GZ + 2.9)), [
        (0, 0, 'sniper@s1 s2, gunner@k1 k2'),
        (12, 2, 'gunner@v1, shotgunner@v2'),
    ], gates=['crew_w', 'crew_e', 'loft'], checkpoint=(-8.0, 14.6, 0, 180), faction='kurogane')

    # ---------------- 4 stage: the drum room
    L.spawn('h1', (-10.6, 29.9, 0), face=(4, 27))
    L.spawn('h2', (-7.4, 26.0, 0), face=(4, 27))
    L.spawn('b1', (12.0, 31.9, 0), face=(4, 28))
    L.spawn('b2', (-12.1, 32.2, 0), face=(0, 28))
    L.spawn('b3', (-11.2, 22.4, 0), face=(W, 26))
    L.spawn('b4', (11.2, 22.4, 0), face=(E, 26))
    L.spawn('b5', (-12.2, 18.6, 0), face=(W, 26))
    L.spawn('b6', (12.2, 18.6, 0), face=(E, 26))
    L.encounter('stage', 'Escort them off the premises', ((-12.0, KY0 + 0.05), (3.1, KY1 - 0.1)), [
        (0, 0, 'heavy@h1 h2'),
        (20, 1, 'gunner@b3 b4 w2 e2, rusher@b5 b6'),       # through both passages at once
    ], gates=['dock'], checkpoint=(10.4, KY0 + 0.95, GZ, -90), faction='kurogane')

    # ---------------- things to pick up
    L.pickup('health', (1.35, -4.3, 0))
    L.pickup('burn', (-1.35, -4.3, 0))
    L.pickup('health', (-9.9, 15.5, 0))
    L.pickup('longshot', (0, -3.7, GZ + 0.11))
    L.pickup('health', (12.2, KY0 + 0.5, GZ))
    L.pickup('burn', (12.2, KY0 + 1.3, GZ))

    # ---------------- reflections are photographed from here
    L.reflection_probe((0, -15.2, 1.7), (-BX, BY0, 0), (BX, BY1, BH))
    L.reflection_probe((0, -5.2, 1.5), (-TW / 2, BY1, 0), (TW / 2, 0, TH))
    L.reflection_probe((0, 11.0, 2.4), (-LX, 0, DZ), (LX, LY, LH))
    L.reflection_probe((10.9, 9.7, 1.7), (GX, GY, 0), (LX, CREW, UNDER))
    L.reflection_probe((-10.9, 9.4, 1.7), (-LX, GY, 0), (-GX, CREW, UNDER))
    L.reflection_probe((0, -2.6, GZ + 1.6), (-VX, VY, GZ), (VX, 0, GZ + VH))
    L.reflection_probe((4.2, 28.8, 2.0), (-LX, KY0, 0), (LX, KY1, KH))
