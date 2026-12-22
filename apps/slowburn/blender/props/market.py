"""Lantern Row: market alley and noodle bar. Units cm, floor at y = 0, front +Z. Relief depths in mm."""
import math
import numpy as np
from armkit.geo import *
from kit import *


def crate():
    m = P('crate', 'box', 14, 'wood', .6, .15, 40, 'planks')
    for q, name in enumerate(('a', 'b')):
        f = plate([(-35, -35), (35, -35), (35, 35), (-35, 35)], (30.5, 35), 1.1, axis='z', holes=[[(-25.5, -25.5), (25.5, -25.5), (25.5, 25.5), (-25.5, 25.5)]], hc=.7, mat='pine', tag='frame_' + name, back=False)
        f.drop(lambda n, c: abs(c[0]) > 34.9 or abs(c[1]) > 34.9)
        p = quad([(-26, -26, 31.4), (26, -26, 31.4), (26, 26, 31.4), (-26, 26, 31.4)], mat='pine2', tag='panel_' + name)
        f.dens = p.dens = 1.4; parts = [f, p]
        if q == 0:
            parts.append(plate([(-25.8, -25.8), (-17, -25.8), (25.8, 17), (25.8, 25.8), (17, 25.8), (-25.8, -17)], (31, 34.2), .8, axis='z', mat='pine', tag='brace', back=False).density(1.4))
        face = [R('y', 0), R('y', 180)] if q == 0 else [R('y', 90), R('y', -90), R('x', -90), R('x', 90) @ R('z', 90)]
        for a in parts:
            m.add(a, face[0]); m.inst(a, *face[1:])
    # joints, nails and stencils
    def boards(on, dirn, ax):
        for s in (-1, 1):
            m.stamp('line', on=on, dir=dirn, pts=[(-25.5, s * 25.5), (-35, s * 25.5)], w=.35, d=3); m.stamp('line', on=on, dir=dirn, pts=[(25.5, s * 25.5), (35, s * 25.5)], w=.35, d=3)
        m.stamp('screw', on=on, dir=dirn, at=[(a, b) for a in (-31, 31) for b in (-32, -28.5, 28.5, 32)], r=.75, slot='none', dark=True)
    boards('frame_a', 'F', 0); boards('frame_b', 'L', 0)
    for on, dirn in (('panel_a', 'F'), ('panel_b', 'L')):
        for x in (-15.5, -5.2, 5.2, 15.5):
            m.stamp('line', on=on, dir=dirn, pts=[(x, -27), (x, 27)], w=.45, d=5)
    m.stamp('text', on=['panel_b', 'frame_b'], dir='L', s='VEY PORT', at=(0, 13), h=7, font='anton', col='#1d1712', a=.85, chips=1)
    m.stamp('text', on=['panel_b'], dir='L', s='THIS WAY UP-ISH', at=(0, -17), h=3.4, font='anton', col='#1d1712', a=.8, chips=1)
    for x in (-9, 9):
        m.stamp('poly', on='panel_b', dir='L', pts=[(x - 1.6, -12), (x + 1.6, -12), (x + 1.6, -2), (x + 4.2, -2), (x, 5), (x - 4.2, -2), (x - 1.6, -2)], col='#1d1712', a=.8, chips=1)
    return m


def crate_plastic():
    m = P('crate_plastic', 'box', 2.6, 'plastic', .45, .3, 22, 'plastic')
    W, H, D = 60, 30, 40
    def wall(w, tag):
        o = [(-w / 2, 0), (w / 2, 0), (w / 2, H), (-w / 2, H)]; return plate(o, (-1.6, 0), .5, axis='z', holes=[rrect(12, 4.4, 1.6, 1, 0, H - 6)], hc=.35, mat='crate_y', tag=tag, share=False)
    a = wall(W, 'long'); m.add(a, T(0, 0, D / 2)); m.inst(a, R('y', 180) @ T(0, 0, D / 2))
    b_ = wall(D - 3, 'short'); m.add(b_, R('y', 90) @ T(0, 0, W / 2)); m.inst(b_, R('y', -90) @ T(0, 0, W / 2))
    m.add(plate([(-D / 2 + 1, -W / 2 + 1), (D / 2 - 1, -W / 2 + 1), (D / 2 - 1, W / 2 - 1), (-D / 2 + 1, W / 2 - 1)], (.6, 2.4), 0, axis='y', mat='crate_y', tag='floor', share=True))
    rim = plate(rrect(D + .001, W + .001, .8, 1), (H - 3, H - 1.6), .0, axis='y', mat='crate_y') if False else None
    for on, dr, w in (('long', 'F', W), ('short', 'L', D - 3)):
        n = 8 if on == 'long' else 5; p = w / n * .92
        m.stamp('rect', on=on, dir=dr, at=(0, 9.5), w=p * .62, h=11, r=.8, n=n, pitch=(p, 0), d=7, mul=.35, rough=.6)
        m.stamp('line', on=on, dir=dr, pts=[(-w / 2, 17.6), (w / 2, 17.6)], w=.7, d=-4); m.stamp('line', on=on, dir=dr, pts=[(-w / 2, H - 1.4), (w / 2, H - 1.4)], w=1.4, d=-3); m.stamp('line', on=on, dir=dr, pts=[(-w / 2, 1.5), (w / 2, 1.5)], w=.7, d=-4)
    m.stamp('text', on='long', dir='F', s='RETURN ME', at=(-18, 23.4), h=2.7, font='archivo', col='#22262e', chips=1)
    m.stamp('hex', on='floor', dir='T', cell=5, wall=1.6, d=3, mul=.4); return m


def cardbox():
    m = P('cardbox', 'box', 3.2, 'fabric', .7, .05, 12, 'card')
    W, H, D = 50, 40, 40
    s = plate([(-W / 2, 0), (W / 2, 0), (W / 2, H), (-W / 2, H)], D, .5, axis='z', mat='card', tag='box', share=False, smooth=60); m.add(s)
    # one flap has sprung
    m.add(plate([(-W / 2 + .3, 0), (W / 2 - .3, 0), (W / 2 - 1, D / 2 - .5), (-W / 2 + 1, D / 2 - .5)], .5, 0, axis='z', mat='card', tag='flap', share=False).rot('x', -84).move(0, H + .15, D / 2 - .4)) if False else None
    m.stamp('line', on='box', dir='T', pts=[(-26, 0), (26, 0)], w=.35, d=4); m.stamp('rect', on='box', dir='T', at=(0, 0), w=52, h=5.4, col='#c9ab74', rough=.25, d=-.4, a=.75)
    for d in 'FK':
        m.stamp('rect', on='box', dir=d, at=(0, 38), w=5.4, h=9, col='#c9ab74', rough=.25, a=.75, d=-.4)
    m.stamp('text', on='box', dir='F', s='FRAGILE', at=(0, 24), h=10, font='anton', col='#c01f14', a=.95, chips=.6); m.stamp('text', on='box', dir='F', s='(NOT YOUR PROBLEM)', at=(0, 14.5), h=3, font='anton', col='#a3271c', a=.8, chips=.6)
    m.stamp('rect', on='box', dir='R', at=(4, 22), w=22, h=14, col='#e6e4dc', rough=.5, d=-.3); m.stamp('text', on='box', dir='R', s='LITANY & CO.', at=(4, 26), h=2.6, font='narrow', col='#15161a')
    m.stamp('fn', on='box', dir='R', at=(0, 0), fn=barcode(4, 19.5, 16, 5)); m.stamp('rect', on='box', dir='S', at=(0, 31), w=9, h=2.8, r=1.3, d=5, mul=.25); return m


def barrel():
    m = P('barrel', 'cylinder', 40, 'metal', .5, .2, 30, 'explode', glow=(1, .35, .05))
    r = 28.2; n = 18
    prof = [(0, 0), (0, 27), (1.2, 29), (3, r), (28, r), (29.2, 29), (31, 29), (32.2, r), (58, r), (59.2, 29), (61, 29), (62.2, r), (87, r), (88.8, 29), (90, 28.2), (90, 26.6), (87.4, 26), (87.4, 0)]
    m.add(lathe(prof, n, axis='y', rep=2, smooth=50, mats=['drum'] * 17, tag='drum').density(1.12))
    # bungs and the glowing gauge band
    m.add(lathe([(87.4, 4.4), (89, 4.4), (89.6, 3.6), (89.6, 0)], 8, axis='y', at=(14, 0, 8), mat='steel', tag='bung'), mirror=True)
    g = band_patch(28.9, 36, 54, -38, 38, 4); m.add(g.named('label').mat('drum'))
    m.add(band_patch(28.6, 39, 51, 84, 96, 1).named('gauge').mat('hot')); m.add(band_patch(28.6, 39, 51, 264, 276, 1).named('gauge2').mat('hot'))
    m.stamp('grad', on=['drum'], dir='Y', f=(33, 34), col='#e9620f', chips=1, a=1, tol=.3) if False else None
    m.stamp('fn', on='drum', dir='Y', tol=.2, fn=ring_paint(34, 56, '#e8e2d2')); m.stamp('fn', on='drum', dir='Y', tol=.2, fn=ring_paint(33, 34.2, '#14151a')); m.stamp('fn', on='drum', dir='Y', tol=.2, fn=ring_paint(55.8, 57, '#14151a'))
    m.stamp('fn', on='label', dir='Y', tol=.2, fn=ring_paint(0, 100, '#e8e2d2'))
    d = cyl_frame(28.9)
    m.stamp('poly', on='label', dir=d, pts=[(-6.4, 38.6), (6.4, 38.6), (0, 50.2)], r=.4, col='#14151a', chips=.8); m.stamp('poly', on='label', dir=d, pts=[(-4.2, 39.8), (4.2, 39.8), (0, 47.6)], col='#ffb114', chips=.8); m.stamp('text', on='label', dir=d, s='!', at=(0, 42.6), h=4.6, font='archivo', col='#14151a')
    m.stamp('text', on='label', dir=d, s='KEEP CALM', at=(-12.6, 47.4), h=2.6, font='anton', col='#14151a', chips=.8); m.stamp('text', on='label', dir=d, s='AND STAND', at=(-12.6, 43.4), h=2.6, font='anton', col='#14151a', chips=.8); m.stamp('text', on='label', dir=d, s='WELL BACK', at=(-12.6, 39.6), h=2.6, font='anton', col='#14151a', chips=.8)
    m.stamp('text', on='label', dir=d, s='NO', at=(12.6, 47), h=4.4, font='anton', col='#b3261c', chips=.8); m.stamp('text', on='label', dir=d, s='SMOKING', at=(12.6, 41.6), h=3, font='anton', col='#b3261c', chips=.8)
    m.stamp('fn', on='gauge*', dir='Y', tol=.1, fn=gauge_marks(39, 51)); return m


def bottle():
    m = P('bottle', 'cylinder', .5, 'glass', .35, .25, 1, 'glass', dens=1.7)
    m.add(lathe([(0, 0), (0, 2.9), (.5, 3.4), (14, 3.4), (16.6, 2.6), (18.4, 1.5), (22, 1.35), (22.2, 1.6), (23.4, 1.6), (24, 1.2), (24, 0)], 12, axis='y', rep=2, mir=False, smooth=50, mats=['gl_amber'] * 7 + ['cap_red'] * 3, tag='glass'))
    m.stamp('fn', on='glass', dir='Y', tol=.2, fn=ring_paint(4.6, 11.6, '#e9dfc4', .5)); m.stamp('fn', on='glass', dir='Y', tol=.2, fn=ring_paint(4.6, 5.2, '#b3261c', .5)); m.stamp('fn', on='glass', dir='Y', tol=.2, fn=ring_paint(11, 11.6, '#b3261c', .5)); m.stamp('fn', on='glass', dir='Y', tol=.2, fn=ring_paint(18.8, 20.6, '#e9dfc4', .5))
    m.stamp('text', on='glass', dir=cyl_frame(3.4, 90), s='OLD', at=(0, 9.4), h=1.5, font='archivo', col='#b3261c', quiet=True); m.stamp('text', on='glass', dir=cyl_frame(3.4, 90), s='ODGE', at=(0, 7), h=2.0, font='anton', col='#1b1c20', quiet=True); return m


def bowl():
    m = P('bowl', 'cylinder', .45, 'tile', .45, .2, 2, 'glass', dens=1.5)
    m.add(thin(lathe([(0, 0), (0, 3.6), (1.1, 3.9), (1.4, 4.6), (4.2, 7.6), (7.3, 8.5), (7.5, 8.2), (4.6, 7.1), (3.4, 6.4), (3.4, 0)], 14, axis='y', rep=2, smooth=52, mats=['ceramic'] * 8 + ['broth'], tag='bowl')))
    m.stamp('fn', on='bowl', dir='Y', tol=-2, fn=ring_paint(5.7, 6.7, '#1f4e8c', .16)); m.stamp('circle', on='bowl', dir='T', at=[(2.4, 1.6), (.6, 3.2)], r=1.4, col='#f0d9a8', d=-2, tol=.8, y=(3.1, 3.7)); m.stamp('circle', on='bowl', dir='T', at=[(2.2, -1.9)], r=1.7, col='#e9e4dc', d=-2, tol=.8, y=(3.1, 3.7)); m.stamp('circle', on='bowl', dir='T', at=[(2.2, -1.9)], r=.8, col='#f29a1c', d=-1, tol=.8, y=(3.1, 3.7)); return m


def noodle_stool():
    m = P('noodle_stool', 'box', 2.8, 'plastic', .5, .3, 26, 'plastic', dens=1.1)
    m.add(plate(rrect(29, 29, 5, 2), (41, 45), 1.2, axis='y', mat='stool_red', tag='top', share=False))
    sk = plate(rrect(25, 25, 4, 1), (37.5, 41.2), 0, axis='y', mat='stool_red', tag='skirt', share=True); sk.drop(lambda n, c: abs(n[1]) > .9); m.add(sk)
    def L(y, o, t, w):
        return np.array([(o, y, o), (o - w, y, o), (o - w, y, o - t), (o - t, y, o - t), (o - t, y, o - w), (o, y, o - w)])
    leg = loft([L(0, 17, 1.6, 5.5), L(41.6, 13, 1.4, 7.5)], mat='stool_red', tag='leg', smooth=40, caps=(True, False)); m.add(leg); m.inst(leg, R('y', 90), R('y', 180), R('y', 270))
    bar = box(24, 2.6, 1.2, 0, at=(0, 13, 14.9), axis='z', mat='stool_red', tag='bar').drop(lambda n, c: abs(n[0]) > .9); m.add(bar); m.inst(bar, R('y', 90), R('y', 180), R('y', 270))
    for k in range(6):
        a = math.radians(60 * k + 30); m.stamp('rect', on='top', dir='T', at=(7.4 * math.cos(a), 7.4 * math.sin(a)), w=5.6, h=1.5, r=.7, rot=60 * k + 30, d=5, mul=.3)
    m.stamp('rect', on='top', dir='T', at=(0, 0), w=24.5, h=24.5, r=3.5, ring=.5, d=2, mul=.7); m.stamp('circle', on='top', dir='T', at=(0, 0), r=2.2, d=8, mul=.1); return m


def lantern():
    m = P('lantern', 'cylinder', .9, 'fabric', .5, .15, 6, 'card', glow=(1, .42, .12))
    n = 16; ys = np.linspace(4, 44, 9); prof = [(0, 0), (0, 8.4), (3.4, 8.8), (3.4, 9.4)] + [(y, 9.6 + 9.4 * math.sin(math.pi * (y - 4) / 40) ** .62) for y in ys] + [(44.6, 9.4), (44.6, 8.8), (48, 8.4), (48, 0)]
    m.add(lathe(prof, n, axis='y', rep=2, mir=False, phase=-90, smooth=60, mats=['lac'] * 3 + ['paper'] * 9 + ['lac'] * 4, tag='paper')); m.add(sweep([(-6, 47, 0), (-5, 53, 0), (0, 55, 0), (5, 53, 0), (6, 47, 0)], (.5, 4), mat='steel_d', tag='hook', caps=(False, False)))
    m.add(plate([(-1.2, -7), (1.2, -7), (.7, 0.5), (-.7, .5)], 2, .2, axis='z', mat='tassel', tag='tassel'))
    m.stamp('fn', on='paper', dir='Y', tol=-2, fn=paper_glow(4, 44, 9.6)); m.stamp('text', on='paper', dir=cyl_frame(18.4), s='麺', at=(0, 24), h=19, font='cjk', col='#120807', tol=.2, chips=0, quiet=True); return m


def trash_bag():
    m = P('trash_bag', 'box', 5, 'fabric', .85, .05, 0, 'none')
    p = lathe([(0, 0), (0, 14), (3, 21), (12, 25), (24, 23.5), (34, 17), (40, 8), (43, 3.6), (45, 3.2), (50, 8), (50.5, 0)], 14, axis='y', smooth=75, mat='binbag', tag='bag').density(.8)
    rs = np.random.RandomState(4); ph = rs.rand(6) * 6.28
    def f(x, y, z):
        a = math.atan2(z, x); k = 1 + .10 * math.sin(3 * a + ph[0] + y * .05) + .06 * math.sin(5 * a + ph[1] - y * .11) + .05 * math.sin(y * .3 + ph[2]); s = min(1, y / 6); return x * (1 + (k - 1) * s) * 1.02, y, z * (1 + (k - 1) * s) * .94
    p.deform(f); m.add(p); m.stamp('fn', on='bag', dir='Y', tol=-2, fn=folds(43, 46)); return m


def sign_board():
    m = P('sign_board', 'box', 8, 'wood', .55, .15, 34, 'planks')
    f = plate([(-30, 0), (30, 0), (30, 100, 4), (-30, 100, 4)], 3, .5, axis='z', holes=[[(-26, 14), (26, 14), (26, 95), (-26, 95)]], hc=.4, mat='frame_g', tag='frame'); b_ = plate([(-26.5, 13.5), (26.5, 13.5), (26.5, 95.5), (-26.5, 95.5)], 1.4, 0, axis='z', mat='chalk', tag='board', share=False); b_.drop(lambda n, c: n[2] < .5)
    M = T(0, 0, 21) @ R('x', -11.5); m.add(f, M); m.add(b_, M); M2 = R('y', 180) @ M; m.inst(f, M2); m.inst(b_, M2)
    m.add(box(1.4, 1.2, 40, .2, at=(28, 34, 0), mat='steel_d', tag='stay'), mirror=True)
    fr = ((0, 0, 21), (1, 0, 0), (0, math.cos(math.radians(11.5)), -math.sin(math.radians(11.5))))
    def tx(s, y, h, col, font='anton', **k):
        m.stamp('text', on='board', dir=fr, s=s, at=(k.pop('x', 0), y), h=h, col=col, font=font, chips=0, a=.92, **k)
    tx('NOODLES', 83, 11, '#ffd166'); tx('HOT. WET. OPEN.', 71.5, 4.4, '#f3efe6'); tx('BROTH OF REGRET', 58, 4.6, '#ff7ac8'); tx('8.50', 51.5, 4.4, '#f3efe6'); tx('MYSTERY DUMPLING', 42, 4.6, '#7fe9ff'); tx('YOU PAY AFTER', 35.5, 3.6, '#f3efe6'); tx('NO GUNS AT THE COUNTER', 22, 3.6, '#ffd166')
    m.stamp('line', on='board', dir=fr, pts=[(-20, 65.5), (20, 65.5)], w=.5, col='#f3efe6', d=0); m.stamp('line', on='board', dir=fr, pts=[(-20, 28.5), (20, 28.5)], w=.5, col='#f3efe6', d=0); return m


def table():
    """Square cafe table: slatted top, four splayed legs."""
    m = P('table', 'box', 13, 'wood', .5, .15, 70, 'planks')
    sl = plate([(-8.4, -34), (8.4, -34), (8.4, 34), (-8.4, 34)], (70.8, 74), .6, axis='y', mat='teak_x', tag='slat', share=True, dens=1.15); s2 = plate([(-8.4, -34), (8.4, -34), (8.4, 34), (-8.4, 34)], (70.8, 74), .6, axis='y', mat='teak_x', tag='slat2', share=True, dens=1.15); m.add(sl, T(0, 0, -25.8)); m.inst(sl, T(0, 0, 8.6)); m.add(s2, T(0, 0, -8.6)); m.inst(s2, T(0, 0, 25.8) @ R('y', 180))
    leg = sweep([(33, .4, 33), (27.5, 70, 27.5)], rrect(3.6, 3.6, .6, 1), mat='enamel_t', tag='leg', smooth=35); m.add(leg); m.inst(leg, R('y', 90), R('y', 180), R('y', 270)); ap = box(54, 5, 2, .4, at=(0, 68, 27), axis='z', mat='enamel_t', tag='apron'); m.add(ap); m.inst(ap, R('y', 90), R('y', 180), R('y', 270)); br = tube((30.6, 30, 30.6), (-30.6, 30, -30.6), .8, 5, mat='steel_d', tag='brace'); m.add(br); m.inst(br, R('y', 90))
    m.stamp('screw', on='slat*', dir='T', at=[(a, b) for a in (-28.4, 28.4) for b in (-31, -20.6, -13.8, -3.4)], r=.75, dark=True); m.stamp('circle', on='slat', dir='T', at=[(12, -24)], r=3.9, ring=.4, col='#2c1a10', rough=.4, a=.7, d=0); m.stamp('text', on='apron', dir='F', s='WIPE YOUR OWN', at=(0, 68), h=2.2, font='anton', col='#e8e2d2', chips=1); return m


def plank():
    m = P('plank', 'box', 5, 'wood', .55, .2, 18, 'planks')
    o = [(-80, -9), (74, -9), (79, -5), (75, -1), (80, 3), (76, 9), (-78, 9), (-80, 4)]
    p = plate([(b, a) for a, b in o], 3.8, .35, axis='y', mat='pine_x', tag='plank', share=True); m.add(p)
    m.stamp('screw', on='plank', dir='T', at=[(-73, -5), (-73, 5), (66, -5)], r=.7, slot='none', dark=True); m.stamp('line', on='plank', dir='T', pts=[(-80, 1), (-52, 1.6), (-44, 1.2)], w=.3, d=5); m.stamp('line', on='plank', dir='T', pts=[(76, -1), (52, -1.4), (40, -.6)], w=.3, d=5); return m


def brick_chunk():
    m = P('brick_chunk', 'box', 3.4, 'concrete', .7, .1, 0, 'none', dens=1.2)
    a = plate([(-11, 0), (6.4, 0), (8.6, 2.6), (7.2, 4.4), (9.4, 6.5), (-11, 6.5)], 10.5, .45, axis='z', mat='brick', tag='b1', share=False); m.add(a, T(0, 0, 1) @ R('y', 4)); b_ = plate([(-6.2, 0), (-3.8, 3), (-6, 6.2), (9, 6.2), (9, 0)], 10.2, .45, axis='z', mat='brick', tag='b2', share=False); m.add(b_, T(1, 7.2, -1.5) @ R('y', -9) @ R('z', 2))
    m.add(plate([(-7, 0), (8, 0), (7, 1.4), (-5, 1.6)], 9.4, .2, axis='z', mat='mortar', tag='mortar'), T(0, 6.2, -.5)); return m


def umbrella():
    m = P('umbrella', 'cylinder', .8, 'fabric', .4, .25, 0, 'none')
    n = 8; R_ = 52; ys = [86, 84.6, 78.6, 66]; rs = [0, 20, 39, 52]
    def pt(i, j, dr=0.0):
        a = 2 * math.pi * (j % (2 * n)) / (2 * n); r = rs[i] * (1 if j % 2 == 0 else (.93 if i == 3 else .97)); return (r * math.cos(a), ys[i] - dr - (1.0 if j % 2 else 0) * (i > 0) * .8, r * math.sin(a))
    for side, dr, mt in ((1, 0, 'brolly'), (-1, .8, 'brolly_in')):
        V_, F = [], []
        for j in range(4):                                # a quarter of the canopy, used four times
            for i in range(3):
                q = [pt(i, j, dr), pt(i + 1, j, dr), pt(i + 1, j + 1, dr), pt(i, j + 1, dr)]; q = q[:3] if i == 0 else q; q = q if side < 0 else q[::-1]; b0 = len(V_); V_ += q; F.append(list(range(b0, b0 + len(q))))
        vv, inv = np.unique(np.round(np.array(V_), 5), axis=0, return_inverse=True); F = [[int(inv[k]) for k in f] for f in F]
        P_ = Part(vv, F, [vv[f][:, [0, 2]] * 1.06 for f in F], [0] * len(F), [mt] * len(F), 60, 'canopy' if side > 0 else 'canopy_in').density(.9 if side > 0 else .6); P_.flat = True; m.add(P_); m.inst(P_, R('y', 90), R('y', 180), R('y', 270))
    m.add(tube((0, 6, 0), (0, 86, 0), .55, 6, mat='steel', tag='shaft')); m.add(tube((0, 85.5, 0), (0, 88.4, 0), 1.0, 6, r1=.4, mat='steel', tag='tip')); m.add(sweep([(0, 12, 0), (0, 4, 0), (1.2, 1.2, 0), (4, 0.2, 0), (6.6, 1.6, 0), (7.4, 4.4, 0)], (1.1, 6), mat='handle', tag='handle', smooth=65))
    m.stamp('fn', on='canopy*', dir='Y', tol=-2, fn=brolly_panels(n)); return m


MARKET = [crate, crate_plastic, cardbox, barrel, bottle, bowl, noodle_stool, lantern, trash_bag, sign_board, table, plank, brick_chunk, umbrella]
