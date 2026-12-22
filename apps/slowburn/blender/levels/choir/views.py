"""Cameras. Route views sit exactly where the game's camera sits; heroes are composed."""
import math
from dims import *


def behind(L, name, x, y, z, yaw, pitch=0.0, fov=52):
    """2.75 m behind, 0.56 m right and 1.52 m above the Runner's feet, looking the way he faces (yaw 0 looks along -y)."""
    a, p = math.radians(yaw), math.radians(pitch)
    f = (math.sin(a), -math.cos(a))
    r = (f[1], -f[0])
    k = 2.75 * math.cos(p)
    cam = (x - f[0] * k + r[0] * 0.56, y - f[1] * k + r[1] * 0.56, z + 1.52 - 2.75 * math.sin(p))
    L.view(name, cam, (cam[0] + f[0] * 10, cam[1] + f[1] * 10, cam[2] + 10 * math.tan(p)), fov, hero=(x, y, z, yaw))


def build(L):
    behind(L, 'lobby', 0, -17.7, 0, 180)
    behind(L, 'cloaks', 1.6, -16.6, 0, 232)
    behind(L, 'throat', 0, -9.6, 0, 180)
    behind(L, 'enter', -0.3, 1.9, 0, 180, 3)
    behind(L, 'floor', -2.6, 7.4, DZ, 196, 2)
    behind(L, 'booths', 1.0, 13.0, DZ, 282)
    behind(L, 'back', 0.6, 16.2, DZ, 4, 4)
    behind(L, 'stairs', -7.6, 13.6, 0, 184, 6)
    behind(L, 'deck', -2.7, 20.9, SZ, 12, 1)
    behind(L, 'gallery', -10.0, 20.4, GZ, -3, -4)
    behind(L, 'terrace', -7.4, 2.0, GZ, 118, -5)
    behind(L, 'lounge', 1.2, 0.9, GZ, 6)
    behind(L, 'landing', 9.7, KY0 + 0.85, GZ, 284, -11)
    behind(L, 'drum', 7.2, 28.0, 0, 276)
    behind(L, 'dock', -4.6, 27.0, 0, 292)
    # composed
    L.view('hero_throat', (0.45, -0.95, 1.3), (0.1, 12.0, 2.7), 56, hero=(-0.75, 1.75, 0, 184))
    L.view('hero_bar', (11.75, 4.0, 1.82), (6.3, 12.4, 1.95), 54, hero=(6.95, 11.0, 0, 205))
    L.view('hero_vip', (1.0, 0.55, GZ + 1.95), (-0.25, 13.0, 1.55), 58, hero=(-0.55, 2.45, GZ, 186))
