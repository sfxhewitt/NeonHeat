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


def setup(L):
    L.group(0, MAG, 'beat', speed=1.0, min=0.2, max=1.0)
    L.group(1, VIO, 'sweep', speed=0.6, min=0.35, max=1.0)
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
    for (x, y, tx, ty, tz, c, g), li, an in zip(HEADS[:6], (46, 46, 60, 60, 34, 34), (17, 17, 15, 15, 17, 17)):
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
    dim = '#8468ff'
    L.area_light((-4.5, 12, LH - 0.45), (7, 18), None, dim, 2.6, tilt=90)
    L.area_light((6.5, 15, LH - 0.45), (4, 14), None, dim, 1.6, tilt=90)
    for x, y in ((-6.0, 1.6), (0, 1.9), (6.0, 1.6)):
        L.area_light((x, y, UNDER - 0.03), (2.4, 0.5), None, '#b48cff', 0.55, tilt=90)
    for s in (-1, 1):
        L.area_light((s * 11.2, 16.0, UNDER - 0.03), (1.6, 1.0), None, WARM, 0.5, tilt=90)
        L.area_light((s * 11.2, 11.0, LH - 0.5), (2.0, 16), None, dim, 1.2, tilt=90)
    L.area_light((0, -3.0, GZ + VH - 0.05), (8, 3), None, '#b48cff', 0.8, tilt=90)
    L.area_light((0, 28.5, KH - 0.6), (20, 5), None, '#6f7cff', 1.6, tilt=90)


def finish(L):
    """Only the hand-placed halos draw haze."""
    for q in L.store.lights:
        q.volumetric = q.id.startswith('halo')
