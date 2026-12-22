"""Colour, haze, the key light, the beams and the steady base. Each group owns a part of the room:
    0 magenta, on the beat     from below and the stage: dance floor, moon, organ, booths, half the throat
    1 violet-blue, sweeping    from above and all round: lancets, gallery edges, outer orbit, the other half of the throat
    2 gold, slow pulse         from the east and the stairs: bottles, steps, inner orbit, VIP rings
Steady light underneath is dim, cool above and warm at the tables."""
import math
import numpy as np
from nhkit import geo as G
from dims import *
from loft import HEADS, ORB, ROSE
from parts import *


# Master faders for baked light, per group (-1 = steady): touch these first if the game comes out too dark or too hot.
# They leave the glow of the lamps themselves, and the beams from the rig, alone.
GAIN = {-1: 1.35, 0: 1.2, 1: 1.5, 2: 1.5}


def setup(L):
    L.group(0, MAG, 'beat', speed=1.0, min=0.2, max=1.0)
    # 'sweep' turns the hue all the way round. At speed 1 violet-blue is magenta or green most of the time and the room loses its
    # second colour, so it drifts very slowly, backwards: violet at the door, azure by the time the drum room is won.
    L.group(1, VIO, 'sweep', speed=-0.014, min=0.35, max=1.0)
    L.group(2, GOLD, 'pulse', speed=0.2, min=0.35, max=1.0)
    L.fog('#1a1038', density=0.026, falloff=0.08)
    # through the rose, down on to the floor a little north-west of its middle
    a, b = np.array([*ROSE, LH]), np.array([-0.7, 11.6, DZ])
    up = (a - b) / (a - b)[2]
    L.key_light(a + up * 9.0, b, KEY, light=360, angle=26, reach=27, shafts=1.0)


def beam(L, loc, target, col, light, angle, group):
    """A lamp on the rig: baked pool, plus its cone in the haze."""
    d = G.unit(G.vec(target) - G.vec(loc))
    L.spot_light(loc, target, col, light, angle, group, 0.08, glow=False)
    halo(L, 'spot', loc, col, light, group, dir=d, cone=angle, reach=float(np.linalg.norm(G.vec(target) - G.vec(loc))) + 3)


def build(L):
    for (x, y, tx, ty, tz, c, g), li, an in zip(HEADS[:6], (110, 110, 60, 60, 95, 95), (19, 19, 15, 15, 19, 19)):
        beam(L, (x, y, 6.6), (tx, ty, tz), c, li, an, g)
    # haze round the other big sources (the game draws at most sixteen)
    halo(L, 'point', (0, -14.6, 3.0), MAG, 2.2, 0)
    halo(L, 'tube', (0, -8.0, 1.9), VIO, 2.4, 1, dir=(0, 2.2, 0))
    halo(L, 'tube', (0, -3.2, 1.9), MAG, 2.4, 0, dir=(0, 2.2, 0))
    halo(L, 'point', ORB, VIO, 9.0, 1)
    halo(L, 'point', (0, 22.3, 5.1), MAG, 9.0, 0)
    halo(L, 'tube', (12.2, 9.7, 2.1), GOLD, 5.0, 2, dir=(0, 4.6, 0))
    halo(L, 'point', (0, 11.1, 0.3), MAG, 7.0, 0)
    halo(L, 'point', (0, -5.2, GZ + 1.5), AQUA, 2.6)
    halo(L, 'tube', (*DRUM, 2.7), KEY, 12.0, None, dir=(0, 0, 2.2))
    halo(L, 'point', (-LX - 1.6, DOCK_Y, 2.5), STEEL_BLUE, 3.0)
    # steady base: a dim violet ceiling, and just enough under the galleries to tell a wall from a man
    dim = '#9a84ff'
    L.area_light((-4.5, 12, LH - 0.45), (7, 18), None, dim, 9.0, tilt=90)
    L.area_light((6.5, 15, LH - 0.45), (4, 14), None, dim, 6.0, tilt=90)
    for s in (-1, 1):
        L.area_light((s * 11.2, 11.0, LH - 0.5), (2.0, 16), None, dim, 4.0, tilt=90)
    slots(L)
    L.area_light((0, -3.0, GZ + VH - 0.02), (9, 3.4), None, '#c49cff', 4.6, tilt=90)
    L.area_light((0, 28.5, KH - 0.6), (20, 5), None, '#8f9cff', 7.0, tilt=90)


def slots(L):
    """Recessed slots under the galleries: just enough to tell a wall from a man."""
    with L.chunk('gallery'):
        for s in (-1, 1):
            for x in (5.9, 11.0):
                slot(L, (s * x, 1.7, UNDER), 1.9, '#c0a2ff', 1.1)
            slot(L, (s * 11.2, 16.0, UNDER), 1.7, WARM, 0.9)
            slot(L, (s * 9.85, 6.9 if s < 0 else 7.3, UNDER), 2.2, '#c0a2ff', 0.8, rot=90)
            slot(L, (s * 9.85, 12.2 if s < 0 else 13.0, UNDER), 2.2, '#c0a2ff', 0.8, rot=90)
        slot(L, (0, 1.2, UNDER), 3.0, '#c0a2ff', 1.3)


def finish(L):
    """Master faders; and only the hand-placed halos draw haze."""
    for e in L.store.emitters:
        if e.kind != 'spot' or e.light < 30:
            e.light *= GAIN[e.group]
    for q in L.store.lights:
        q.volumetric = q.id.startswith('halo')
