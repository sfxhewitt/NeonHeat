"""What happens here: where people come from, in what order, where you start over, and the pictures to judge it by."""
from .grid import *

UP = MZ


def build(L):
    route(L)
    spawns(L)
    fights(L)
    loose(L)
    probes(L)
    views(L)


def route(L):
    L.start((0, -4.7, 0), yaw=180)
    L.exit((LX + 0.9, LIFTS[2], UP), radius=1.2)


def spawns(L):
    S = L.spawn
    # behind the arches
    S('d1', (-3.4, 2.6, 0), face=(-1, -9))
    S('d2', (3.4, 2.6, 0), face=(1, -9))
    S('d3', (0.0, 5.2, 0), face=(0, -9))
    # the staff corridor behind the desk wall
    for i, (x, y) in enumerate(((-2.6, 30.4), (2.6, 30.4), (-1.0, 32.2), (1.0, 32.2), (9.8, 29.6), (9.8, 31.8), (-3.4, 28.4), (3.4, 28.4))):
        S(f'a{i + 1}', (x, y, 0), face=(0 if abs(x) < 5 else 4, 20))
    S('a9', (-4.9, 32.4, 0), face=(-8, 20))
    # service doors on the mezzanine
    S('w1', (-W - 1.2, 30.0, UP), face=(-13, 28))
    S('w2', (-W - 1.2, 30.85, UP), face=(-13, 28))
    S('e1', (W + 1.25, 30.6, UP), face=(5, 28))
    S('e2', (W + 1.25, 31.4, UP), face=(5, 28))
    # the sniper stands where most of the hall floor can see him (52 per cent, the best spot up there), lit portal at his back
    S('nest', (-1.6, 27.0, UP), face=(0, 0))
    # in the meeting rooms
    S('ra', (3.3, 33.1, UP), face=(6, 28))
    S('rb', (-6.4, 33.1, UP), face=(-3, 28))
    S('rc1', (-12.2, 30.4, UP), face=(-8, 28))
    S('rc2', (-7.6, 33.1, UP), face=(-8, 28))
    S('hall', (1.3, 33.1, UP), face=(6, 28))
    # inside the lifts, each named after its gate
    for g, s, y in (('lift2', -1, LIFTS[1]), ('lift3', -1, LIFTS[2]), ('lift4', 1, LIFTS[0])):
        for k, dy in enumerate((-0.75, 0.75, 0.0)):
            S(f'{g}{"abc"[k]}', (s * (LX + 1.2 + (0.35 if k == 2 else 0)), y + dy, UP), face=(0, y))


def fights(L):
    x = W
    L.encounter('doors', 'Clear the front door', ((-VW, -3.4), (VW, 3.0)), [
        (0, 0, 'gunner@d1 d2 d3'),
    ], checkpoint=(0, -4.7, 0, 180))
    L.encounter('atrium', 'Take the lobby', ((-x, 3.4), (x, 27)), [
        (0, 0, 'gunner@a1 a2 a5 a9'),
        (16, 1, 'shotgunner@a3 a4, gunner@a6 a7 e1, sniper@nest'),
        (24, 2, 'heavy@a1, gunner@a5 a9 a8 a2'),
    ], gates=('g_in', 'g_gallery'), checkpoint=(0, 1.4, 0, 180))
    L.encounter('mezz', 'Clear the meeting rooms', ((-x, ME + 0.1, 3.7), (6.6, D, 7.2)), [
        (0, 0, 'gunner@ra rb rc1 rc2, rusher@w1 hall'),
        (15, 2, 'shotgunner@w2 e1 e2'),
    ], gates=('g_lobby_w', 'g_lobby_e', 'g_lift2', 'g_lift3', 'g_lift4'), checkpoint=(10.2, 28.4, UP, -90))
    L.encounter('lifts', 'Hold the lift hall', ((-LX, LY0 + 1.3, 3.7), (LX, LY1, 7.4)), [
        (0, 0, 'heavy@lift2a lift2b'),
        (12, 1, 'gunner@lift3a lift3b lift4a lift4b lift4c'),
    ], gates=('g_lift6',), checkpoint=(0, 31.6, UP, 180))


def loose(L):
    P = L.prop
    # queue posts in front of the desk, a planter either side of the backdrop, luggage nobody came back for
    for q in (-1, 1):
        for y in (18.7, 19.8):
            P('stanchion', (q * 1.5, y, 0))
        P('planter', (q * 3.8, 26.12, 0))
        P('extinguisher', (q * (CX + 0.0), CY[1] + 1.0, 0), 180)
    P('extinguisher', (-LX + 0.35, 35.45, UP), 90)
    P('extinguisher', (12.6, 33.6, UP), -90)
    P('extinguisher', (-12.6, 25.3, 0), 90)
    P('suitcase', (-9.1, 7.0, 0), 65)
    P('suitcase', (5.02, 1.2, 0), 12)
    P('briefcase', (-9.9, 14.5, 0.43), 80)
    P('planter', (8.4, 33.3, UP))
    P('planter', (-LX + 0.6, LY1 - 0.6, UP))
    P('planter', (LX - 0.6, LY1 - 0.6, UP))
    # the waiting area under the west end of the mezzanine
    P('table_round', (-10.2, 29.0, 0))
    for r, p in ((90, (-11.7, 29.0)), (-90, (-8.7, 29.1)), (0, (-10.1, 30.5))):
        P('chair_lounge', (*p, 0), r)
    K = L.pickup
    K('health', (-2.6, 1.3, 0))
    K('burn', (2.6, 1.3, 0))
    K('shunt', (1.7, 21.35, 1.12))
    K('health', (12.0, 28.0, UP))
    K('health', (-1.2, 31.4, UP))
    K('burn', (1.2, 31.4, UP))


def probes(L):
    R = L.reflection_probe
    R((0, -4.0, 1.9), (-VW, -VD, 0), (VW, -0.3, VH))
    R((0, 11.0, 2.2), (-W, 0, 0), (W, ME, H))
    R((-8.6, 30.0, 1.7), (-W, ME, 0), (W, D, MZ - 0.4))
    R((0.0, 29.0, UP + 1.9), (-W, ME, UP), (W, D, H))
    R((4.7, 31.6, UP + 1.5), (HALL, RY, UP), (7.0, D, UP + RH))
    R((-4.7, 31.6, UP + 1.5), (-7.0, RY, UP), (-HALL, D, UP + RH))
    R((-10.0, 31.6, UP + 1.5), (-W, RY, UP), (-7.0, D, UP + RH))
    R((0, 38.0, UP + 1.6), (-LX, LY0, UP), (LX, LY1, UP + LH))


def views(L):
    V = lambda *a, **k: stand(L, *a, **k)
    V('start', 0.2, -4.7, 0, 180, -2)
    V('arches', -1.3, -2.6, 0, 176, 3)                        # hero 1: the hall opens up beyond the arches
    V('atrium', -0.8, 2.2, 0, 178, 1)
    V('crane', -3.4, 6.2, 0, 160, -1)
    V('water', -4.2, 8.2, 0, -138, 0)
    V('aisle', 9.4, 8.4, 0, 176, 0)
    V('desk', 0.5, 16.2, 0, 184, 2)
    V('back', 0.9, 19.6, 0, -4, 3)                            # hero 2: from the desk, back to the street
    V('under', -9.6, 22.6, 0, 172, -2)
    V('stair', 9.8, 16.4, 0, 180, 4)
    V('landing', 9.5, 28.5, UP, -92, -3)
    V('gallery', 5.2, 28.35, UP, -88, -5)
    V('rail', -0.6, 27.6, UP, 8, -12)
    L.view('through', (-12.3, 33.2, UP + 1.75), (-1.6, 21.0, 2.0))      # hero 3: down through a meeting room to the columns
    V('portal', 0.4, 30.4, UP, 180, 0)
    V('lifts', -0.6, 38.0, UP, 178, -2)
    V('exit', -2.2, 38.4, UP, 116, -3)
    L.view('roof', (11.5, 1.6, 11.6), (-3.0, 22.0, 1.0))
