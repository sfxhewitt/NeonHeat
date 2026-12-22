"""Where to look from. `route` puts the lens exactly where the game's camera hangs: 2.75 m behind, 0.56 m right, eyes at 1.52."""
import math

from .base import L, PAD, np


def route(name, at, heading, pitch=-4.0, hero=True):
    """heading: compass, 0 = north (+y), 90 = east."""
    h, p = math.radians(heading), math.radians(pitch)
    f = np.array([math.sin(h) * math.cos(p), math.cos(h) * math.cos(p), math.sin(p)])
    r = np.array([math.cos(h), -math.sin(h), 0])
    a = np.asarray(at, float)
    cam = a + (0, 0, 1.52) + r * 0.56 - f * 2.75
    L.view(name, tuple(cam), tuple(cam + f * 10), hero=(*a, math.degrees(math.atan2(math.sin(h), -math.cos(h)))) if hero else None)


def build():
    # the walk, in order
    route('door', (-7.0, -15.4, 0), 14, -1)                 # hero 1: out of the stair head into the storm
    route('storm', (-7.2, -12.0, 0), -14, 3)                # one step further: mast, city, sky
    route('deck', (-5.8, -11.6, 0), 62, -3)                 # across the plant deck
    route('mid', (1.6, -9.0, 0), -38, -2)                   # back to the mast and the cooler
    route('east', (1.4, -8.4, 0), 78, -2)                  # tanks, night shift, open edge
    route('foot', (0.0, -2.6, 0), 0, 1)                     # hero 2: first sight of pad, aircraft and sign
    route('ramp', (0.0, 4.6, PAD * 5.6 / 7), 0, -2)         # top of the ramp
    route('ring_w', (-2.0, 15.0, PAD), -58, -3)             # west half: flood tower, net, city
    route('ring_e', (2.0, 15.0, PAD), 62, -3)               # east half
    route('boss', (0.4, 13.2, PAD), 2, -2)                  # what the Auditor stands against
    route('craft', (-1.2, 26.2, PAD), 14, -2)               # the way out
    route('back', (5.9, 28.6, PAD), 207, -6)                # hero 3: from the edge, back across the fight
    route('net', (10.8, 11.0, PAD), 132, -20)               # over the rail and down
    route('stair', (11.4, 22.4, PAD), 128, -14)             # crew stairs
    route('perch', (-9.0, -2.4, 3.0), 142, -12)             # what the sniper sees
