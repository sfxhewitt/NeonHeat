"""The Choir Loft: club and bar. Units cm."""
import math
import numpy as np
from armkit.geo import *
from kit import *


def bottle_tall():
    m = P('bottle_tall', 'cylinder', .9, 'glass', .35, .25, 1, 'glass', dens=1.6)
    m.add(lathe([(0, 0), (0, 3.6), (.6, 4), (19, 4), (22, 3.2), (24, 1.6), (29.6, 1.4), (29.8, 1.8), (32.6, 1.7), (33, 1.3), (33, 0)], 12, axis='y', rep=2, mir=False, smooth=50, mats=['gl_violet'] * 7 + ['gold'] * 3, tag='glass'))
    m.stamp('poly', on='glass', dir=cyl_frame(4, 90), pts=[(0, 17), (3.3, 11.5), (0, 6), (-3.3, 11.5)], col='#e8d3a0', metal=1, rough=.3); m.stamp('poly', on='glass', dir=cyl_frame(4, 90), pts=[(0, 14.6), (1.9, 11.5), (0, 8.4), (-1.9, 11.5)], col='#170a24', rough=.3, metal=0)
    m.stamp('fn', on='glass', dir='Y', tol=.2, fn=ring_paint(1.6, 2.1, '#e8d3a0', .3)); m.stamp('fn', on='glass', dir='Y', tol=.2, fn=ring_paint(19.4, 19.9, '#e8d3a0', .3)); return m


def glass_tumbler():
    m = P('glass_tumbler', 'cylinder', .28, 'glass', .35, .3, 1, 'glass', dens=1.8)
    m.add(thin(lathe([(0, 0), (0, 3.6), (.4, 3.8), (9.2, 4.2), (9.5, 4.1), (9.3, 3.8), (5.6, 3.5), (5.6, 0)], 12, axis='y', rep=2, smooth=50, mats=['gl_clear'] * 6 + ['drink'], tag='glass')))
    m.stamp('fn', on='glass', dir='Y', tol=.2, fn=ring_paint(1.0, 5.4, '#c8641c', .1)); m.stamp('rect', on='glass', dir='T', at=(1, .6), w=2.4, h=2.4, r=.3, rot=20, col='#f4e2c8', d=-3, tol=.8, y=(5, 6)); m.stamp('knurl', on='glass', dir='Y', tol=.2, pts=[(1.2, -200), (4.6, -200), (4.6, 200), (1.2, 200)], pitch=36, rot=90, style='ribs', d=1.4, shade=.6, fade=.3); return m


def stool():
    m = P('stool', 'cylinder', 7, 'metal', .5, .25, 0, 'none')
    m.add(lathe([(69, 0), (69, 15), (70, 18.4), (72.5, 19), (75, 17.8), (76, 15), (76.2, 0)], 16, axis='y', rep=2, smooth=62, mats=['chrome', 'chrome', 'velvet', 'velvet', 'velvet', 'velvet'], tag='seat'))
    m.add(lathe([(0, 0), (0, 18.4), (1.2, 18.4), (2.6, 15), (4, 4), (6, 3)], 14, axis='y', rep=2, smooth=50, mat='chrome', tag='base'))
    m.add(lathe([(5, 2.6), (44, 2.6), (44, 2), (69.5, 2)], 8, axis='y', rep=2, mat='chrome', tag='post')); ring = [(13 * math.cos(a), 28, 13 * math.sin(a)) for a in np.arange(10) * 2 * math.pi / 10]
    m.add(sweep(ring, (1.1, 5), closed=True, mat='gold', tag='ring', smooth=70)); m.add(tube((-13, 28, 0), (13, 28, 0), .8, 5, mat='gold', tag='spoke')); m.stamp('fn', on='seat', dir='T', fn=buttons(((0, 0), (9, 0), (-9, 0), (0, 9), (0, -9)), 9)); return m


def chair_lounge():
    m = P('chair_lounge', 'box', 24, 'fabric', .7, .1, 0, 'none')
    # wrap-round shell, seat cushion, brass feet
    out = [(-38, 40), (-40, -10), (-33, -31), (-15, -39), (15, -39), (33, -31), (40, -10), (38, 40)]; secs = []
    def ring(y, k, top):
        inn = [(x * .72, z * .70 + (2 if z < 20 else 11.7)) for x, z in out]; return [(x * k, y, z * k) for x, z in out] + [(x, y, z) for x, z in reversed(inn)]
    def shell(y0, y1):
        r = []
        for f, k in ((0, .95), (.12, 1.0), (.88, 1.0), (1.0, .955)):
            q = np.array(ring(0, k, 0)); front = (q[:, 2] + 39) / 79; q[:, 1] = y0 + (y1 - 18 * np.clip(front, 0, 1) ** 1.3 - y0) * f
            if f in (0, 1.0):
                c = np.array([0, 0, 2.0]); mid = (q[:8] + q[8:][::-1]) / 2; q[:8] = mid + (q[:8] - mid) * .8; q[8:] = (mid + (q[8:][::-1] - mid) * .8)[::-1]
            r.append(q)
        return loft(r, smooth=50, mat='velvet_m', tag='shell', share=True).density(.75)
    m.add(shell(12, 78)); m.add(plate(rrect(66, 55, 12, 2, 6.5, 0), (28, 44), 4, axis='y', mat='velvet_m', tag='seat', share=True, cs=2, smooth=60)); m.add(plate(rrect(60, 56, 8, 1, 4, 0), (12, 28), 1, axis='y', mat='velvet_d', tag='under', share=True).density(.4))
    leg = lathe([(0, 0), (0, 1.2), (12.5, 2.4)], 8, axis='y', rep=2, mat='gold', tag='leg'); m.add(leg, T(27, 0, 27)); m.inst(leg, T(-27, 0, 27), T(24, 0, -24), T(-24, 0, -24))
    m.stamp('fn', on='shell', dir='F', tol=-2, fn=channels(8.6)); m.stamp('line', on='seat', dir='T', pts=[(-30, 34), (30, 34)], w=.8, d=3); m.stamp('line', on='shell', dir='S', pts=[(-60, 18), (60, 18)], w=1.4, col='#c99a45', d=-1, tol=.2) if False else None
    return m


def table_round():
    m = P('table_round', 'cylinder', 19, 'wood', .5, .15, 90, 'planks')
    m.add(lathe([(70.5, 0), (70.5, 34), (71.6, 37), (73.4, 38), (74.6, 37.4), (75, 36.2), (75, 0)], 24, axis='y', rep=2, smooth=50, mats=['black_l', 'gold', 'gold', 'gold', 'gold', 'top_b'], tag='top'))
    m.add(lathe([(0, 0), (0, 23), (1.2, 23), (2.6, 19), (4.4, 5), (8, 3.4), (66, 3.4), (70.5, 10)], 14, axis='y', rep=2, smooth=50, mats=['black_l'] * 5 + ['gold'] * 2, tag='foot')); m.stamp('circle', on='top', dir='T', at=(0, 0), r=31, ring=.7, col='#c99a45', metal=1, rough=.3, d=1)
    for a in range(0, 360, 45):
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a)); m.stamp('poly', on='top', dir='T', pts=[(c * 29, s_ * 29), (c * 20 - s_ * 4, s_ * 20 + c * 4), (c * 13, s_ * 13), (c * 20 + s_ * 4, s_ * 20 - c * 4)], ring=.5, col='#c99a45', metal=1, rough=.3, d=1, quiet=True)
    m.stamp('circle', on='top', dir='T', at=[(12, 9), (-6, -14)], r=3.6, ring=.4, col='#3a3540', rough=.15, quiet=True); return m


def speaker():
    m = P('speaker', 'box', 26, 'plastic', .6, .15, 60, 'plastic')
    m.add(loft([[(-17, y, -19), (17, y, -19), (21, y, 14), (21, y, 17), (-21, y, 17), (-21, y, 14)] for y in (0, 70)], smooth=40, mat='tolex', tag='cab', share=True).density(.6)); m.add(plate([(-20.6, .4), (20.6, .4), (20.6, 69.6), (-20.6, 69.6)], (17, 19), .8, axis='z', holes=[[(-17.8, 3.4), (17.8, 3.4), (17.8, 66.6), (-17.8, 66.6)]], hc=.6, mat='black_l', tag='bezel', back=False))
    m.add(quad([(-18.4, 3, 17.3), (18.4, 3, 17.3), (18.4, 67, 17.3), (-18.4, 67, 17.3)], mat='baffle', tag='baffle'))
    for y, r, k in ((22, 15.4, 14), (52, 8.4, 12)):
        m.add(lathe([(17.4, r), (18.7, r * .96), (18.7, r * .84), (17.6, r * .76), (14.4 if r > 10 else 15.6, r * .36), (15.6 if r > 10 else 16.4, r * .22), (16.2 if r > 10 else 16.9, 0)], k, at=(0, y, 0), rep=2, smooth=60, mats=['rubber', 'rubber', 'rubber', 'cone_p', 'cone_d', 'cone_d'], tag='cone'))
    m.add(plate([(-6, 39), (6, 39), (5, 41), (-5, 41)], (17.3, 19.4), .4, axis='z', mat='gold', tag='badge', back=False)) if False else None
    for y in (45,):
        m.add(box(2.4, 5, 13, .6, at=(20.2, y, -3), mat='black_l', tag='handle'), mirror=True)
    m.add(plate(rrect(13, 22, 2, 1, 0, 0), (70, 70.6), .3, axis='y', mat='rubber', tag='pad', back=False)) if False else None
    m.stamp('circle', on='baffle', dir='F', at=(0, 22), r=16.4, ring=.8, glow='#ff2bd6', power=.9); m.stamp('circle', on='baffle', dir='F', at=(0, 52), r=9.3, ring=.6, glow='#ff2bd6', power=.9)
    m.stamp('hex', on='baffle', dir='F', cell=1.6, wall=.5, d=2, mul=.5, pts=[(-18, 3), (18, 3), (18, 67), (-18, 67)], quiet=True) if False else None
    m.stamp('rect', on='baffle', dir='F', at=(0, 39.2), w=20, h=2.0, r=.9, d=5, mul=.2); m.stamp('screw', on='bezel', dir='F', at=[(x, y) for x in (-19.2, 19.2) for y in (3, 35, 67)], r=.7, slot='plus'); m.stamp('text', on='baffle', dir='F', s='HALLELUJAH 900', at=(0, 63.2), h=2.8, font='anton', col='#e8c98a', rough=.4, chips=0); return m


def mic_stand():
    m = P('mic_stand', 'cylinder', 5, 'metal', .5, .2, 0, 'none', dens=1.1)
    m.add(lathe([(0, 0), (0, 15.6), (1.4, 15.6), (2.8, 13), (4, 2.6), (6, 2)], 12, axis='y', rep=2, smooth=50, mat='black_m', tag='base')); m.add(lathe([(5, 1.3), (84, 1.3), (84, 1.9), (90, 1.9), (90, .9), (140, .9)], 6, axis='y', rep=2, mats=['chrome', 'gold', 'gold', 'gold', 'chrome'], tag='pole'))
    m.add(tube((0, 139, 0), (0, 146, 4), 1.5, 6, mat='black_m', tag='clip')); mic = lathe([(0, 0), (0, 1.3), (13, 2), (13.6, 2.6), (15.2, 3.2), (18, 3.1), (19.8, 1.9), (20.2, 0)], 8, rep=2, smooth=62, mats=['black_m', 'black_m', 'gold', 'mesh', 'mesh', 'mesh', 'mesh'], tag='mic'); m.add(mic, T(0, 142.4, -5) @ R('x', -34)); return m


def drinks_trolley():
    m = P('drinks_trolley', 'box', 22, 'metal', .35, .2, 60, 'metal')
    for x in (-37, 37):
        for z in (-19, 19):
            pass
    post = lathe([(6, 1.1), (84, 1.1), (85.4, 1.7), (87, 1.4), (87.6, 0)], 6, axis='y', rep=2, smooth=50, mat='gold', tag='post'); m.add(post, T(36, 0, 19)); m.inst(post, T(-36, 0, 19), T(36, 0, -19), T(-36, 0, -19))
    wheel = lathe([(-1, 0), (-1, 4.6), (-.6, 5.2), (.6, 5.2), (1, 4.6), (1, 0)], 8, axis='x', rep=2, mats=['gold', 'rubber', 'rubber', 'rubber', 'gold'], tag='wheel'); m.add(wheel, T(36, 5.2, 19)); m.inst(wheel, T(-36, 5.2, 19), T(36, 5.2, -19), T(-36, 5.2, -19))
    sh = plate([(-19, -36), (19, -36), (19, 36), (-19, 36)], (25, 27.2), .5, axis='y', mat='top_b', rim='gold', tag='shelf', share=True); m.add(sh); m.inst(sh, T(0, 45, 0)); rail = sweep([(36, 32, 19), (36, 32, -19), (-36, 32, -19), (-36, 32, 19)], (.7, 4), closed=True, mat='gold', tag='rail', smooth=80); m.add(rail); m.inst(rail, T(0, 45, 0))
    m.add(sweep([(36, 84, -15), (42, 86, -14), (42, 86, 14), (36, 84, 15)], (.9, 5), mat='gold', tag='push', smooth=60))
    # what it carries: three bottles, an ice bucket, glasses
    bt = lathe([(0, 0), (0, 3.8), (15, 3.8), (18, 3), (20, 1.5), (27, 1.4), (27.4, 0)], 8, axis='y', rep=2, smooth=50, mats=['gl_green'] * 4 + ['gold'] * 2, tag='btl'); m.add(bt, T(-26, 72.2, -8)); m.inst(bt, T(-16, 72.2, -11), T(-24, 27.2, 4))
    b2 = lathe([(0, 0), (0, 4.4), (11, 4.4), (13, 1.8), (19, 1.8), (19.4, 0)], 8, axis='y', rep=2, smooth=50, mats=['gl_amber2'] * 3 + ['gold'] * 2, tag='btl2'); m.add(b2, T(-20, 72.2, 6)); m.inst(b2, T(-6, 72.2, -10), T(8, 27.2, -6), T(20, 27.2, 3))
    m.add(lathe([(0, 0), (0, 6.6), (1, 7), (15, 8.6), (16, 9.2), (16, 8.2), (12, 7.8), (12, 0)], 10, axis='y', at=(14, 72.2, 0), rep=2, smooth=50, mats=['chrome'] * 6 + ['ice'], tag='bucket')); return m


def stanchion():
    m = P('stanchion', 'cylinder', 9, 'metal', .5, .2, 0, 'none')
    m.add(lathe([(0, 0), (0, 15.6), (1.4, 16), (3, 14.6), (5, 5), (8, 2.8), (12, 2.5), (86, 2.5), (86.6, 3.6), (89.4, 3.6), (90, 2.6), (91, 3.4), (94.4, 3.6), (97, 2.2), (98, 0)], 12, axis='y', rep=2, smooth=52, mats=['gold'] * 14, tag='post'))
    hook = sweep([(2, 87.6, 0), (5.4, 88.4, 0), (6.4, 86, 0), (5.6, 83.6, 0)], (.7, 5), mat='gold', tag='hook'); m.add(hook); m.inst(hook, R('y', 180)); return m


def monitor():
    m = P('monitor', 'box', 5, 'plastic', .45, .15, 14, 'glass', glow=(.12, .55, .9))
    m.add(plate(rrect(62, 36, 1.4, 1, 0, 28), (-2.6, 1.6), .8, axis='z', mat='black_l', tag='case', share=False).density(.6)); m.add(quad([(-29.8, 12, 1.75), (29.8, 12, 1.75), (29.8, 44.6, 1.75), (-29.8, 44.6, 1.75)], mat='screen', tag='screen').density(1.15))
    m.add(plate(rrect(26, 20, 1.6, 1, 0, 28), (-6, -2.4), 1.2, axis='z', mat='black_l', tag='hump', share=True)); m.add(loft([[(-3.5, 1, -5), (3.5, 1, -5), (3.5, 1, -2.4), (-3.5, 1, -2.4)], [(-2.6, 24, -7), (2.6, 24, -7), (2.6, 24, -5), (-2.6, 24, -5)]], mat='steel_d', tag='neck', share=True)); m.add(plate(rrect(18, 26, 2, 1, -2, 0), (0, 1.2), .4, axis='y', mat='steel_d', tag='foot', share=True))
    m.stamp('image', on='screen', dir='F', img=ui_screen(), at=(0, 28.3), w=59.6, h=32.6, emit=.75, rough=.08, chips=0); m.stamp('rect', on='hump', dir='F', at=(0, 31), w=16, h=.6, n=6, pitch=(0, 1.8), r=.2, d=3, mul=.3, quiet=True); m.stamp('circle', on='case', dir='F', at=(27, 11), r=.35, glow='#2bf0ff', quiet=True); return m


CLUB = [bottle_tall, glass_tumbler, stool, chair_lounge, table_round, speaker, mic_stand, drinks_trolley, stanchion, monitor]
