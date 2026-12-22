"""Sounds shared by every track: they ship once, in the common music pack."""
from band import *  # noqa: F401,F403


def shared(tr):
    r = rng('kit', 1)
    tr.shared = {'crash', 'rise', 'down', 'low'}
    tr.clip('crash', shelf(crash(r, 2.3, 0.55, 0.3), 10000, -4))
    tr.clip('rise', riser(r, 3.6, 260, 8500, 'D3'))
    tr.clip('down', downer(r, 2.0))
    tr.clip('low', mono(boomer(r, 36.7, 1.8)))


def soft(x, f=9000, g=-5):
    """Take the hiss off a cymbal."""
    return lp(shelf(x, f, g), 15500, 1)
