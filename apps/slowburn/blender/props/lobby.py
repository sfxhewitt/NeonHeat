"""Kurogane Tower: lobby and offices. Units cm."""
import math
import numpy as np
from armkit.geo import *
from kit import *


def chair():
    m = P('chair', 'box', 6, 'metal', .5, .3, 0, 'none')
    fr = sweep([(20.5, .6, 20.8), (18.6, 42.5, 17), (18.6, 43.5, -15)], (1.25, 6), mat='chrome', tag='leg_f', smooth=65, up=(1, 0, 0)); m.add(fr, mirror=True)
    bk = sweep([(20.5, .6, -20.8), (18.8, 43, -15.5), (17.6, 66, -18), (16.4, 87.6, -20.6)], (1.25, 6), mat='chrome', tag='leg_b', smooth=65, up=(1, 0, 0)); m.add(bk, mirror=True)
    m.add(tube((-19.4, 24, 18.6), (19.4, 24, 18.6), .8, 5, mat='chrome', tag='bar')); m.add(tube((-19.4, 22, -18.2), (19.4, 22, -18.2), .8, 5, mat='chrome', tag='bar2'))
    m.add(plate(rrect(38, 39, 7, 2, 1.5, 0), (43.2, 46.2), 1.2, axis='y', mat='seat_o', tag='seat', share=True, cs=2, smooth=60).density(1.15))
    def back(u, v, off):
        x = (u - .5) * 38; y = 62 + v * 28; return (x, y, -18.2 - (v * 28) * .115 + 3.0 * (2 * u - 1) ** 2 + off)
    sec = []
    for u, k in ((0, .86), (.12, 1), (.5, 1), (.88, 1), (1, .86)):
        lo, hi = .5 - .5 * k, .5 + .5 * k; sec.append([back(u, lo, .9), back(u, hi, .9), back(u, hi, -.9), back(u, lo, -.9)])
    m.add(loft(sec, smooth=40, mat='seat_o', tag='back', share=True).density(1.15)); m.stamp('rect', on='back', dir='F', at=(0, 82), w=13, h=3.4, r=1.6, d=6, mul=.25, tol=.3); m.stamp('rect', on='seat', dir='T', at=(0, 1.5), w=24, h=1, r=.4, n=4, pitch=(0, 4), d=3, mul=.5); return m


def table_long():
    m = P('table_long', 'box', 34, 'wood', .5, .15, 110, 'planks', dens=.85)
    for i, x in enumerate((-26.3, -8.8, 8.8, 26.3)):
        if i < 2:
            q = plate([(-80, x - 8.6), (80, x - 8.6), (80, x + 8.6), (-80, x + 8.6)], (71, 75), .5, axis='x', mat='oak_x', tag=f'top{i}', share=False).tf(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.]])) if False else plate([(x - 8.6, -80), (x + 8.6, -80), (x + 8.6, 80), (x - 8.6, 80)], (71, 75), .5, axis='y', mat='oak_x', tag=f'top{i}', share=True, dens=1.2)
            q.drop(lambda n, c: n[1] < -.9 and False); m.add(q)
        else:
            m.inst(m.items[i - 2][0], T(0, 0, 35.1))
    leg = loft([[(x * k, y, z * k) for x, z in ((-3.2, -2.4), (3.2, -2.4), (3.2, 2.4), (-3.2, 2.4))] for y, k in ((0, .8), (71, 1.15))], mat='black_m', tag='leg'); L = [T(66, 0, 27) @ R('x', 0), T(-66, 0, 27), T(66, 0, -27), T(-66, 0, -27)]; m.add(leg, L[0]); m.inst(leg, *L[1:])
    rail = box(4, 6, 54, .5, at=(66, 67.8, 0), mat='black_m', tag='rail'); m.add(rail, mirror=True); m.add(box(132, 5, 3, .5, at=(0, 26, 0), axis='z', mat='black_m', tag='stretch')); fo = box(4, 5, 54, .5, at=(66, 26, 0), mat='black_m', tag='rail2'); m.add(fo, mirror=True)
    m.stamp('screw', on='top*', dir='T', at=[(sx * 66, z) for sx in (-1, 1) for z in (-30, -22.6, -12.6, -5)], r=.9, dark=True); m.stamp('circle', on='top*', dir='T', at=[(-30, -10), (22, -24)], r=4.2, ring=.4, col='#2c1a10', rough=.4, a=.7, d=0); return m


def planter():
    m = P('planter', 'box', 42, 'marble', .7, .1, 70, 'stone')
    q = lambda k, y: [(x * k, y, z * k) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    def cut(h, c, y):
        return [(-h + c, y, -h), (h - c, y, -h), (h, y, -h + c), (h, y, h - c), (h - c, y, h), (-h + c, y, h), (-h, y, h - c), (-h, y, -h + c)]
    pot = loft([cut(17, 2, 0), cut(18, 2, 1.4), cut(24, 2.4, 44), cut(25.5, 2.6, 45), cut(25.5, 2.6, 49), cut(24.6, 2.4, 50), cut(21.5, 2, 50), cut(21, 2, 45.5)], smooth=48, mat='pot', tag='pot', cap_mat='soil', caps=(False, True)).density(.85); m.add(pot.share(0, 2))
    rs = np.random.RandomState(11); blades = []
    kinds = []
    for k in range(3):
        h = (46, 38, 28)[k]; w = (4.4, 4.0, 3.6)[k]; bend = (6, 10, 13)[k]; row = []
        for f, wf in ((0, .55), (.35, 1), (.72, .8), (1, 0)):
            z = bend * f ** 2; y = 45 + h * f; ww = w * wf; row.append([(-ww, y, z), (0, y - .0, z - 1.3 * wf - .01), (ww, y, z)])
        V_, F, U = [], [], []
        for r in row:
            V_ += r
        for i in range(3):
            for j in range(2):
                a = i * 3 + j; F.append([a, a + 3, a + 4, a + 1] if i < 2 else [a, (i + 1) * 3 + 1, a + 1]); 
        vv = np.array(V_); fl = Part(vv, F, [np.column_stack([vv[f][:, 0], vv[f][:, 1]]) for f in F], [0] * len(F), ['leaf'] * len(F), 50, f'leaf{k}'); bk = Part(vv, [f[::-1] for f in F], [np.column_stack([vv[f][:, 0], vv[f][:, 1]])[::-1] for f in F], [0] * len(F), ['leaf'] * len(F), 50, f'leaf{k}', mst=None)
        two = Part(vv, F + [f[::-1] for f in F], fl.U + bk.U, [0] * len(F) * 2, ['leaf'] * len(F) * 2, 50, f'leaf{k}', 1.0, [-1] * len(F) + list(range(len(F)))); kinds.append(two)
    n = 15
    for i in range(n):
        k = 0 if i < 4 else (1 if i < 9 else 2); a = i * 137.5 + rs.rand() * 20; r = (4, 9, 14)[k]; tl = (4, 13, 24)[k] + rs.rand() * 6; M = T(r * math.sin(math.radians(a)), 0, r * math.cos(math.radians(a))) @ R('y', a) @ R('x', tl, (0, 45, 0))
        if i in (0, 4, 9):
            m.add(kinds[k], M)
        else:
            m.inst(kinds[k], M)
    m.stamp('rect', on='pot', dir='S', at=(0, 25), w=40, h=1.0, r=.3, d=3, mul=.5, tol=.4, quiet=True); m.stamp('fn', on='leaf*', dir='F', tol=-2, fn=leaf_veins()); return m


def briefcase():
    m = P('briefcase', 'box', 4.5, 'metal', .45, .2, 0, 'none', dens=1.15)
    m.add(plate(rrect(46, 31, 2.6, 2, 0, 15.5), 12, 1.2, axis='z', mat='alu', tag='shell', share=True, cs=1)); m.add(box(9, 3, .8, .25, at=(0, 28, 6.2), axis='z', mat='black_l', tag='dial', back=False)); m.add(sweep([(-6.4, 31, 0), (-6.4, 34, 0), (6.4, 34, 0), (6.4, 31, 0)], rrect(2.6, 1.6, .5, 1), mat='black_l', tag='handle', up=(0, 0, 1)))
    for x in (-15,):
        m.add(box(4.2, 5.4, 1.2, .3, at=(x, 28.2, 6.3), axis='z', mat='chrome', tag='latch'), mirror=True)
    m.stamp('line', on='shell', dir='T', pts=[(-24, 0), (24, 0)], w=.7, d=4); m.stamp('line', on='shell', dir='S', pts=[(0, -2), (0, 40)], w=.7, d=4); m.stamp('line', on='shell', dir='B', pts=[(-24, 0), (24, 0)], w=.7, d=4)
    m.stamp('rect', on='shell', dir='F', at=(0, 13.5), w=1.1, h=21, r=.5, n=7, pitch=(5.6, 0), d=-5)
    m.stamp('text', on='dial', dir='F', s='4 0 7 7', at=(0, 28), h=1.5, font='mono', glow='#ff3b4e', power=.8); return m


def cash_box():
    m = P('cash_box', 'box', 3.2, 'metal', .5, .2, 0, 'none', dens=1.2)
    m.add(box(30, 7.6, 22, .5, at=(0, 3.8, 0), axis='y', mat='enamel_g', tag='base')); m.add(box(30.6, 4, 22.6, .8, at=(0, 9.6, 0), axis='y', mat='enamel_g', tag='lid')); m.add(sweep([(-6, 11.4, 0), (-5.4, 13.2, 0), (5.4, 13.2, 0), (6, 11.4, 0)], (.55, 5), mat='chrome', tag='handle', smooth=65)); m.add(plate(rrect(4.4, 4.8, .8, 1, 0, 7.6), (11, 12), .3, axis='z', mat='chrome', tag='lock', back=False))
    m.stamp('circle', on='lock', dir='F', at=(0, 8.2), r=.8, d=2, col='#0b0c10'); m.stamp('rect', on='lock', dir='F', at=(0, 7.2), w=.5, h=1.6, d=2, col='#0b0c10'); m.stamp('text', on='lid', dir='T', s='TIPS', at=(-7.5, 5), rot=180, h=4.4, font='anton', col='#e8e2d2'); m.stamp('text', on='base', dir='F', s='IOU', at=(9.4, 4), h=2.6, font='anton', col='#e8e2d2'); return m


def desk_lamp():
    m = P('desk_lamp', 'box', 1.7, 'metal', .5, .2, 6, 'glass', glow=(1, .62, .28), dens=1.2)
    m.add(lathe([(0, 0), (0, 8.4), (1.2, 8.4), (2.2, 7.2), (2.6, 0)], 12, axis='y', at=(0, 0, -4.6), rep=2, smooth=50, mat='enamel_b', tag='base')); m.add(sweep([(0, 2, -7), (0, 20, -12), (0, 40, -4)], (.8, 6), mat='gold', tag='arm', smooth=30, up=(1, 0, 0))); m.add(tube((-1.8, 20, -12), (1.8, 20, -12), 1.5, 8, mat='gold', tag='joint')); m.add(tube((-1.8, 40, -4), (1.8, 40, -4), 1.5, 8, mat='gold', tag='joint2'))
    M = T(0, 40.5, -4) @ R('x', 52); sh = lathe([(-3, 0), (-3, 2), (0, 2.8), (3, 4), (11, 8.6), (11.4, 8.6), (3.2, 3.4), (3.2, 0)], 12, rep=2, smooth=45, mats=['enamel_b'] * 5 + ['shade_in'] * 2, tag='shade'); m.add(sh, M); m.add(lathe([(3.4, 1.6), (6, 2.8), (8.4, 2.4), (9.8, 0)], 8, rep=2, smooth=70, mat='bulb', tag='bulb'), M); return m


def vase():
    m = P('vase', 'cylinder', 2.4, 'tile', .45, .15, 3, 'glass', dens=1.2)
    m.add(lathe([(0, 0), (0, 6.4), (.8, 6.8), (4, 8.6), (11, 12.2), (18, 12.9), (24, 10.6), (29, 6), (32.4, 4.6), (35.6, 6.2), (36, 5.4), (31, 3.6), (31, 0)], 16, axis='y', rep=2, smooth=55, mats=['celadon'] * 11 + ['void'], tag='vase')); m.stamp('fn', on='vase', dir='Y', tol=.05, fn=kintsugi()); m.stamp('fn', on='vase', dir='Y', tol=.1, fn=ring_paint(33.8, 36.2, '#c99a45', .25, 0)); return m


def sculpture():
    """A paper crane the size of a dog, in marble. Kurogane call it 'Humility'."""
    m = P('sculpture', 'box', 150, 'marble', .7, .08, 90, 'stone')
    side = plate([(-22, 6), (22, 6), (22, 58), (-22, 58)], (20.4, 22), 1.6, axis='z', mat='plinth', tag='plinth', share=False, back=False).drop(lambda n, c: abs(n[2]) < .3); m.add(side, R('y', 180)); m.inst(side, *[R('y', a) for a in (0, 90, 270)]); m.add(quad([(-20.4, 58, 20.4), (20.4, 58, 20.4), (20.4, 58, -20.4), (-20.4, 58, -20.4)], mat='plinth', tag='plinth_top')); m.add(plate(rrect(48, 48, 1.5, 1), (0, 6), 1.2, axis='y', mat='plinth', tag='foot').share(0, 1, 2)); m.add(plate(rrect(26, 11, .6, 1, 0, 39), (21.6, 22.8), .4, axis='z', mat='gold', tag='plaque', back=False))
    Y = 58
    turn = R('y', -58)                                # best side towards the plaque
    def solid(rings, tag, **k):
        return loft(rings, smooth=12, mat='marble', tag=tag, **k)
    # folded body: a kite in plan, ridge on top, keel below
    m.add(solid([[(0, Y + 1, 15.6), (.3, Y + 6, 15.4), (0, Y + 12, 15), (-.3, Y + 6, 15.4)], [(0, Y - .5, 5), (9.5, Y + 9, 4), (0, Y + 21, 3), (-9.5, Y + 9, 4)], [(0, Y - .5, -5), (9.5, Y + 9, -4), (0, Y + 21, -3), (-9.5, Y + 9, -4)], [(0, Y + 1, -15.6), (.3, Y + 6, -15.4), (0, Y + 12, -15), (-.3, Y + 6, -15.4)]], 'body', share=True), turn)
    # broad wings with a crease, swept up and back
    def wing(k):
        a = np.array([(2.5, Y + 15, 12), (16, Y + 29, 13.5), (31, Y + 45, 7), (44, Y + 58, -5)]); b_ = np.array([(2.5, Y + 15, -12), (15, Y + 28, -15), (29, Y + 43, -17), (43.4, Y + 57.6, -9)]); mid = (a + b_) / 2 + np.array([(0, 2.0, 0), (-.6, 3.6, 0), (-.8, 2.8, 0), (0, .3, 0)]); t = np.array([1.5, 1.2, .9, .35])[:, None]; n = np.array([(-.72, .69, 0)]); return [[a[i] + n[0] * t[i], mid[i] + n[0] * t[i], b_[i] + n[0] * t[i], b_[i] - n[0] * t[i], mid[i] - n[0] * t[i], a[i] - n[0] * t[i]] for i in range(4)]
    w_ = solid(wing(1), 'wing'); m.add(w_, turn); m.inst(w_, turn @ MIRROR)
    # neck rises forward and folds into a beak; the tail answers it behind
    m.add(solid([[(0, Y + 3, 13), (3.4, Y + 9, 10), (0, Y + 17, 6), (-3.4, Y + 9, 10)], [(0, Y + 38, 32), (2.0, Y + 40.4, 29.6), (0, Y + 43.6, 26.8), (-2.0, Y + 40.4, 29.6)], [(0, Y + 53, 38.6), (1.5, Y + 54.6, 36.6), (0, Y + 56.8, 34.4), (-1.5, Y + 54.6, 36.6)]], 'neck', share=True), turn); m.add(solid([[(0, Y + 50.6, 37.4), (1.7, Y + 53, 37), (0, Y + 57.4, 34.6), (-1.7, Y + 53, 37)], [(0, Y + 43.6, 47.4), (.35, Y + 44.2, 47.2), (0, Y + 44.9, 46.9), (-.35, Y + 44.2, 47.2)]], 'beak', share=True), turn)
    m.add(solid([[(0, Y + 17, -6), (-3.4, Y + 9, -10), (0, Y + 3, -13), (3.4, Y + 9, -10)], [(0, Y + 40, -29), (-1.7, Y + 37, -32), (0, Y + 34, -35), (1.7, Y + 37, -32)], [(0, Y + 57, -42), (-.4, Y + 56.4, -42.6), (0, Y + 55.8, -43.2), (.4, Y + 56.4, -42.6)]], 'tail', share=True), turn)
    m.stamp('text', on='plaque', dir='F', s='HUMILITY', at=(0, 40.8), h=3.6, font='serif', col='#1a120a', d=1.0); m.stamp('text', on='plaque', dir='F', s='LARGEST IN THE CITY', at=(0, 36.4), h=1.7, font='serif', col='#1a120a', d=.6); return m


def suitcase():
    m = P('suitcase', 'box', 9, 'plastic', .4, .25, 0, 'none')
    m.add(plate(rrect(42, 56, 5, 3, 0, 32), 24, 2.2, axis='z', mat='shell_t', tag='shell', share=True, cs=2)); m.add(quad([(5.0, 44.4, 12.12), (14.2, 44.4, 12.12), (14.2, 51.6, 12.12), (5.0, 51.6, 12.12)], mat='shell_t', tag='sticker')); m.add(quad([(-14.6, 14.4, 12.12), (-5.4, 14.4, 12.12), (-5.4, 23.6, 12.12), (-14.6, 23.6, 12.12)], mat='shell_t', tag='sticker2')); w = lathe([(-1.1, 0), (-1.1, 2.4), (1.1, 2.4), (1.1, 0)], 8, axis='x', rep=2, mat='rubber', tag='wheel')
    for i, (x, z) in enumerate(((15, 8), (-15, 8), (15, -8), (-15, -8))):
        M = T(x, 2.4, z); m.add(w, M) if i == 0 else m.inst(w, M)
    y = box(3.4, 3, 3.4, .4, mat='black_l', tag='caster'); m.add(y, T(15, 3.6, 8)); m.inst(y, T(-15, 3.6, 8), T(15, 3.6, -8), T(-15, 3.6, -8)); m.add(sweep([(-8, 59.6, -9), (-8, 63, -9), (8, 63, -9), (8, 59.6, -9)], rrect(2, 1.4, .4, 1), mat='black_l', tag='handle', up=(0, 0, 1)))
    for d in 'F':
        m.stamp('rect', on='shell', dir=d, at=(0, 32), w=2.2, h=44, r=1.1, n=7, pitch=(5.2, 0), d=-5, soft=.25)
    m.stamp('line', on='shell', dir='S', pts=[(0, -2), (0, 70)], w=1, d=4, tol=.2); m.stamp('line', on='shell', dir='T', pts=[(-30, 0), (30, 0)], w=1, d=4, tol=.2); m.stamp('line', on='shell', dir='B', pts=[(-30, 0), (30, 0)], w=1, d=4, tol=.2)
    m.stamp('rect', on='sticker', dir='F', at=(9.6, 48), w=12, h=12, col='#ffd166'); m.stamp('text', on='sticker', dir='F', s='ANYWHERE', at=(9.6, 49.6), h=2.3, font='anton', col='#15161a'); m.stamp('text', on='sticker', dir='F', s='BUT HERE', at=(9.6, 46.4), h=2.3, font='anton', col='#15161a'); m.stamp('circle', on='sticker2', dir='F', at=(-10, 19), r=4.4, col='#ff2b8a'); m.stamp('text', on='sticker2', dir='F', s='VEY', at=(-10, 19), rot=14, h=3.2, font='anton', col='#f4f2ee'); return m


def extinguisher():
    m = P('extinguisher', 'cylinder', 8, 'metal', .45, .2, 10, 'explode', dens=1.25)
    m.add(lathe([(0, 0), (0, 7.8), (1, 8.4), (38, 8.4), (42.6, 6.4), (45, 3.2), (47, 3), (47, 0)], 12, axis='y', rep=2, smooth=52, mats=['ext_red'] * 5 + ['gold', 'gold'], tag='tank')); m.add(plate([(-3, 46.8), (3.4, 46.8), (9.6, 51.6), (9.2, 53), (3, 50), (-2.8, 50)], 3.4, .5, mat='black_m', tag='valve')); m.add(plate([(-3, 50.6), (3, 50.6), (9.4, 54), (9, 55), (2, 52.4), (-3, 52.4)], 3.0, .4, mat='chrome', tag='lever')); m.add(sweep([(0, 48.6, -2), (0, 48.4, -8), (0, 42, -10.4), (0, 24, -10.2), (0, 15, -9.8)], (1.0, 5), mat='rubber', tag='hose', smooth=65, up=(1, 0, 0))); m.add(tube((0, 15.4, -9.8), (0, 8, -9.8), 1.1, 6, r1=1.8, mat='black_m', tag='horn'))
    m.add(band_patch(8.6, 12, 32, -52, 52, 4).named('label').mat('ext_red')); d = cyl_frame(8.6); m.stamp('rect', on='label', dir=d, at=(0, 22), w=14.4, h=18.4, r=.8, col='#f1efe9', rough=.35, chips=.4); m.stamp('text', on='label', dir=d, s='CALM', at=(0, 27.4), h=5, font='anton', col='#b3261c'); m.stamp('text', on='label', dir=d, s='DUST', at=(0, 21), h=5, font='anton', col='#b3261c'); m.stamp('text', on='label', dir=d, s='AIM AWAY FROM FACE', at=(0, 15.4), h=1.15, font='narrow', col='#15161a')
    m.stamp('fn', on='tank', dir='Y', tol=.2, fn=ring_paint(34.6, 36.8, '#f1efe9', .35)); m.add(lathe([(0, 0), (0, 1.5), (.8, 1.7), (1, 1.4), (1, 0)], 8, at=(0, 48.4, 2.6), rep=2, mats=['gold', 'gold', 'gold', 'white_l'], tag='dial')) if False else None; return m


LOBBY = [chair, table_long, planter, briefcase, cash_box, desk_lamp, vase, sculpture, suitcase, extinguisher]
