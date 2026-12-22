"""Break pieces for the effects module: little, chunky, readable while tumbling. Origin = centre of the box. Units cm."""
import math
import numpy as np
from armkit.geo import *
from kit import *


def piece(name, dens=1.6):
    m = Model('piece_' + name, 0.01, dens); m.defn = None; m.type = name; return m


def _plank(name, L, W, H, seed, mat='pine_x'):
    m = piece(name); r = np.random.RandomState(seed); e = lambda s: [(s * (L / 2 - r.rand() * L * .16), y) for y in np.linspace(-W / 2, W / 2, 5)]
    a = e(-1); b_ = e(1); a[0] = (-L / 2, -W / 2); b_[-1] = (L / 2, W / 2); o = [(x, y) for x, y in a[::-1]] + b_; o = [(y, x) for x, y in o]
    m.add(plate(o, H, .2, axis='y', mat=mat, tag='p', share=False)); return m


def plank_a(): return _plank('plank_a', 46, 9, 2.2, 1)
def plank_b(): return _plank('plank_b', 30, 9, 2.2, 5)
def plank_c(): return _plank('plank_c', 27, 3.4, 2.0, 9)


def _shard(name, pts, th, mat, bend=0.0, dens=1.6, c=.12):
    m = piece(name, dens); p = plate(pts, th, c, axis='y', mat=mat, tag='s', share=True)
    if bend:
        p.deform(lambda x, y, z: (x, y + bend * (x * x + .4 * z * x) / 40, z))
    m.add(p); return m


def plastic_a(): return _shard('plastic_a', [(-8, -5), (2, -6.5), (8, -2), (5, 2), (7, 6), (-1, 4.4), (-7, 6)], .7, 'crate_y', 1.0)
def plastic_b(): return _shard('plastic_b', [(-5, -3), (3, -4.4), (5, 1), (0, 4.2), (-4, 2)], .7, 'stool_red', 1.6)
def metal_a():
    m = piece('metal_a'); m.add(loft([[(x - .25, y + .1, z), (x + .25, y - .1, z), (x + .25, y - .1, -z), (x - .25, y + .1, -z)] for x, y, z in ((-11, 3.4, 5), (-5, 0, 7), (1, -.6, 6), (6, 2.6, 7), (11, 1.4, 3))], smooth=20, mat='steel_d', tag='s')); return m
def metal_b():
    m = piece('metal_b'); m.add(loft([[(x - .2, y + .15, z0), (x + .2, y - .15, z0), (x + .2, y - .15, z1), (x - .2, y + .15, z1)] for x, y, z0, z1 in ((-6, 2, 3, -2), (-2, -.4, 4.4, -4), (3, -.2, 3, -4.4), (6, 2.4, 1, -2))], smooth=20, mat='galv', tag='s')); return m
def card_a(): return _shard('card_a', [(-13, -9), (6, -9), (13, -5), (11, 2), (13, 9), (-4, 8), (-13, 9)], .7, 'card', .9, c=.1)
def card_b(): return _shard('card_b', [(-7, -6), (5, -5), (7, 2), (2, 6), (-6, 5)], .7, 'card', -1.6, c=.1)
def _stone(name, r, seed, cuts=16):
    m = piece(name); m.add(rock(r, r * .72, r * .86, seed, 'marble_b', cuts, 'r')); return m
def stone_a(): return _stone('stone_a', 8.5, 21, 18)
def stone_b(): return _stone('stone_b', 6.2, 33, 16)
def stone_c(): return _stone('stone_c', 4.2, 47, 14)
def stone_d(): return _stone('stone_d', 2.6, 52, 12)


PIECES = [plank_a, plank_b, plank_c, plastic_a, plastic_b, metal_a, metal_b, stone_a, stone_b, stone_c, stone_d, card_a, card_b]
