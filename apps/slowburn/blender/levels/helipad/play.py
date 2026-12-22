"""The fight: where you start, who comes from where, what they hide behind, what lies about."""
from .base import L, PAD
from .cover import on_pad


def build():
    L.start((-7.0, -16.1, 0), face=(-7.0, 0))
    L.exit((-2.35, 30.55, PAD), radius=1.5)  # foot of the aircraft's steps

    # ---- plant deck
    # drones hang 2.4 m above their mark
    for i, p in enumerate(((-9.4, -11.2, 0), (1.4, -8.6, 0), (7.6, -10.2, 0), (4.6, -2.4, 0), (10.1, -4.9, 0), (-4.6, -3.6, 0))):
        L.spawn(f'd{i}', p, face=(-6, -13))
    # guards: out of the night shift's room, from behind the cooler, from behind the cabinets under the mast
    L.spawn('shift_a', (6.1, -12.7, 0), face=(7.2, -9))
    L.spawn('shift_b', (9.9, -12.7, 0), face=(7.2, -9))
    L.spawn('shift_c', (8.4, -12.9, 0), face=(7.2, -9))
    L.spawn('cooler', (-5.6, -4.7, 0), face=(0, -6))
    L.spawn('mast_low', (-9.5, -1.5, 0), face=(-9, -9))
    L.spawn('perch', (-8.75, -2.6, 3.0), face=(1, -8))
    L.encounter('plant', 'Clear the plant deck', ((-11, -13.7), (11, -0.4)), [
        (0, 0, 'drone@d0 d1 d2 d3'),
        (16, 1, 'gunner@shift_a shift_b cooler, drone@d4 d5'),
        (18, 2, 'sniper@perch, gunner@mast_low shift_c shift_a'),
    ], gates=['pad'], checkpoint=(-7.0, -15.4, 0, 180))

    # ---- pad
    L.spawn('auditor', (0.6, 22.4, PAD), face=(0, 6))
    low = PAD - 2.6
    for s, n in ((-1, 'west'), (1, 'east')):
        L.spawn(f'{n}_a', (s * 14.9, 15.4, low), face=(s * 14.9, 20))
        L.spawn(f'{n}_b', (s * 14.9, 16.7, low), face=(s * 14.9, 20))
    L.encounter('auditor', 'The Auditor', ((-13.6, 7.6, PAD - 0.4), (13.6, 33.5, PAD + 3)), [
        (0, 0, 'boss@auditor'),
        (25, 1, 'drone@west_a east_a east_b'),
        (25, 2, 'gunner@west_a east_a west_b'),
    ], gates=['pad'], checkpoint=(0.0, 3.4, PAD * 4.4 / 7, 180))

    # ---- help
    L.pickup('health', (1.9, 2.6, PAD * 3.6 / 7))
    L.pickup('burn', (-1.9, 2.6, PAD * 3.6 / 7))
    L.pickup('health', (-10.6, 26.6, PAD))
    L.pickup('burn', (11.0, 24.2, PAD))
    L.pickup('health', (8.6, -5.2, 0))
    props()

    L.reflection_probe((-7.0, -16.6, 1.6), (-9.4, -19.2, 0), (-4.6, -14.0, 3.0))
    L.reflection_probe((1.5, -7.0, 2.2), (-11, -14, 0), (11, 0.5, 11.8))
    L.reflection_probe((8.5, -2.1, 1.5), (6.5, -3.6, 0), (10.5, -0.7, 2.7))
    L.reflection_probe((0, 19.0, PAD + 1.8), (-16, 0.5, -1.0), (16, 38.5, 11.8))


def props():
    P = L.prop
    # plant deck: things that burst, things that skid
    for x, y, r in ((7.5, -7.75, 0), (10.3, -10.6, 40), (-4.4, -5.0, 10)):
        P('coolant', (x, y, 0), r)
    for x, y in ((5.6, -4.3), (6.0, -4.05), (-10.4, -9.4), (3.9, -12.9)):
        P('gas_bottle', (x, y, 0), x * 40)
    # nothing to climb on within a dive (4.6 m) of an open edge: boxes stay in the middle
    for x, y, r in ((-1.35, -5.4, 20), (1.9, -7.2, -35), (4.7, -8.0, 80), (-1.5, -8.7, 15)):
        P('ac_unit', (x, y, 0), r)
    for x, y, z, r in ((3.9, -6.0, 0, 5), (3.95, -6.05, 0.6, 12), (3.0, -5.7, 0, 30)):
        P('crate_metal', (x, y, z), r)
    P('toolbox', (-5.0, -8.8, 0), 25)
    P('toolbox', (3.2, -8.8, 0), -60)
    P('trash_can', (-4.0, -13.3, 0))
    for x, y in ((4.3, -1.4), (-4.4, -1.4), (3.5, -2.2)):
        P('cone', (x, y, 0), x * 25)
    # pad control
    P('monitor', (7.6, -3.25, 0.83), 170)
    P('monitor', (9.0, -3.25, 0.83), 190)
    P('desk_lamp', (9.9, -3.2, 0.83), 200)
    P('chair', (8.0, -2.4, 0), 200)
    P('chair', (9.3, -2.5, 0), 150)
    P('briefcase', (7.0, -1.1, 0), 30)
    # pad: explosives near cover, light things in the open lanes' edges
    for deg, r, t in ((-14, 11.9, 'coolant'), (24, 11.8, 'coolant'), (152, 11.4, 'coolant'), (196, 12.2, 'coolant'), (228, 11.0, 'gas_bottle'), (231, 11.3, 'gas_bottle'), (-44, 11.9, 'gas_bottle'), (61, 11.6, 'coolant')):
        x, y, z = on_pad(deg, r)
        P(t, (x, y, z), deg)
    for deg, r, a in ((-36, 10.2, 12), (31, 10.0, -20), (214, 9.9, 35)):
        x, y, z = on_pad(deg, r)
        P('suitcase', (x, y, z), a)
        P('briefcase', (x + 0.6, y + 0.3, z), a + 50)
    for x, y, a in ((-6.2, 28.4, 20), (6.0, 28.0, -40), (-1.4, 27.6, 5), (3.6, 27.4, 70)):
        P('cone', (x, y, PAD), a)
    for x, y in ((-7.4, 30.6), (7.9, 31.2)):
        P('light_stand', (x, y, PAD), 180 + x * 4)
    P('toolbox', (5.6, 29.4, PAD), 30)
    P('toolbox', (-4.9, 31.8, PAD), 110)
    P('barrel', (8.3, 30.1, PAD), 12)
    P('barrel', (8.9, 30.75, PAD), 48)
    P('barrel', (-9.4, -12.9, 0), 5)
    P('barrel', (-9.9, -13.3, 0), 80)

