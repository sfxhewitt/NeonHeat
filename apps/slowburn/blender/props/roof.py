"""Helipad, plant rooms and back alleys. Units cm."""
import math
import numpy as np
from armkit.geo import *
from kit import *


def coolant():
    m = P('coolant', 'cylinder', 20, 'metal', .5, .2, 20, 'explode', glow=(.10, .55, 1))
    m.add(lathe([(3, 0), (3, 12), (5, 14), (17, 14), (17, 12.6), (45, 12.6), (45, 14), (54, 14), (58, 10), (59.4, 5), (60, 5), (60, 0)], 14, axis='y', rep=2, mir=False, smooth=50, mats=['frost', 'frost', 'frost', 'steel_d', 'cryo', 'steel_d', 'frost', 'frost', 'frost', 'chrome', 'chrome'], tag='tank'))
    bar = box(2.6, 34, 2, .4, at=(0, 31, 13.6), axis='z', mat='steel_d', tag='bar'); m.add(bar); m.inst(bar, *[R('y', a) for a in (60, 120, 180, 240, 300)])
    m.add(lathe([(0, 13), (0, 16.6), (2.4, 17), (4.4, 16), (4.4, 13)], 14, axis='y', rep=2, smooth=50, mat='rubber', tag='foot')); m.add(lathe([(60, 2.4), (64, 2.4), (64, 3.4), (66, 3.4), (66, 0)], 8, axis='y', rep=2, mat='gold', tag='valve')); hd = sweep([(-9, 57, 0), (-9, 66.6, 0), (9, 66.6, 0), (9, 57, 0)], rrect(3, 1.8, .5, 1), mat='rubber', tag='hoop', up=(0, 0, 1)); m.add(hd)
    m.stamp('fn', on='tank', dir='Y', tol=.1, fn=cryo_window(17.4, 44.6)); m.stamp('text', on='tank', dir=cyl_frame(14, 90), s='COLD', at=(0, 49.6), h=5, font='anton', col='#15161a', quiet=True); m.stamp('text', on='tank', dir=cyl_frame(14, 90), s='REALLY COLD', at=(0, 11), h=3, font='anton', col='#15161a', quiet=True); return m


def gas_bottle():
    m = P('gas_bottle', 'cylinder', 17, 'metal', .5, .2, 26, 'explode')
    m.add(lathe([(3, 0), (3.4, 9), (7, 14), (10, 15), (25, 15), (25.8, 15.5), (27.2, 15.5), (28, 15), (40, 15), (45, 13), (48.6, 7), (49.6, 0)], 14, axis='y', rep=2, mir=False, smooth=55, mats=['gas_o'] * 11, tag='tank')); m.add(lathe([(0, 11.4), (0, 12.2), (5, 12.2), (5, 11.4)], 14, axis='y', rep=2, mat='gas_o', tag='foot')); m.add(tube((0, 48, 0), (0, 54, 0), 2.2, 8, mat='gold', tag='valve')); m.add(tube((0, 52.4, 0), (4.6, 52.4, 0), 1.3, 6, mat='gold', tag='outlet')); m.add(tube((0, 54, 0), (0, 56, 0), 3.0, 8, mat='black_m', tag='knob'))
    c = lathe([(46, 9.8), (59.4, 9.8), (60, 9.5), (60, 8.9), (46, 9.0)], 16, axis='y', smooth=50, mat='gas_o', tag='collar'); c.drop(lambda n, q: q[0] > 5 and 47.5 < q[1] < 57 and False); m.add(c)
    m.stamp('rect', on='collar', dir='S', at=(0, 54.6), w=8.6, h=4.6, r=2, d=6, mul=.15, tol=.4); m.stamp('poly', on='tank', dir=cyl_frame(15, 90), pts=[(0, 40), (5.6, 34), (0, 28.6), (-5.6, 34)], col='#f1efe9', quiet=True); m.stamp('text', on='tank', dir=cyl_frame(15, 90), s='BANG', at=(0, 34.2), h=3, font='anton', col='#b3261c', quiet=True); m.stamp('text', on='tank', dir=cyl_frame(15, 90), s='13 KG', at=(0, 18), h=4.4, font='anton', col='#f1efe9', quiet=True); return m


def toolbox():
    m = P('toolbox', 'box', 8.5, 'metal', .5, .15, 0, 'none', dens=1.1)
    m.add(box(46, 14, 23, .6, at=(0, 7, 0), axis='y', mat='tool_red', tag='base').drop(lambda n, c: n[1] > .95).share(0)); m.add(quad([(-20, 3.4, 11.56), (20, 3.4, 11.56), (20, 9.4, 11.56), (-20, 9.4, 11.56)], mat='tool_red', tag='name')); m.add(loft([[(-23.4, y, -hz), (23.4, y, -hz), (23.4, y, hz), (-23.4, y, hz)] for y, hz in ((13.6, 11.9), (17.6, 11.9), (20.6, 7.6))], smooth=35, mat='tool_red', tag='lid', share=True)); m.add(sweep([(-9, 20, 0), (-8, 23.4, 0), (8, 23.4, 0), (9, 20, 0)], rrect(2.6, 1.3, .5, 1), mat='rubber', tag='handle', up=(0, 0, 1))); m.add(box(3.4, 5.2, 1, .25, at=(13, 13.6, 12), axis='z', mat='chrome', tag='latch'), mirror=True)
    m.stamp('text', on='name', dir='F', s='ODGE. HANDS OFF', at=(0, 6.4), h=3.6, font='anton', col='#f1efe9'); m.stamp('rect', on='base', dir='S', at=(0, 7), w=16, h=7, r=1, ring=.6, d=3, mul=.6); m.stamp('line', on='lid', dir='S', pts=[(-14, 15.2), (14, 15.2)], w=.5, d=2, tol=.3); return m


def stone_chunk():
    m = P('stone_chunk', 'box', 17, 'marble', .7, .08, 0, 'none'); m.add(rock(15, 11, 12.5, 3, 'marble_b', 26, 'rock').move(0, 11, 0)); return m


def ac_unit():
    m = P('ac_unit', 'box', 38, 'metal', .55, .15, 0, 'none', dens=.95)
    m.add(plate(rrect(84, 54, 2, 1, 0, 31), (-15, 15), 1.2, axis='z', mat='paint_w', tag='case', share=False).density(.68)); m.add(box(6, 5, 30, .6, at=(30, 2.5, 0), mat='steel_d', tag='foot'), mirror=True)
    m.add(lathe([(15, 23.4), (16.4, 22.8), (16.4, 21.4), (12.6, 20.8), (12.6, 0)], 18, at=(-14, 31, 0), rep=2, smooth=45, mats=['paint_w', 'paint_w', 'black_m', 'fanhole'], tag='fan'))
    m.add(lathe([(15.6, 0), (15.6, 4.6), (16.8, 3.8), (16.8, 0)], 10, at=(-14, 31, 0), rep=2, mat='paint_w', tag='hub')); sp = box(1.4, 19.4, 1.0, .2, at=(-14, 43.6, 15.9), axis='z', mat='steel_d', tag='spoke'); m.add(sp); m.inst(sp, *[R('z', a, (-14, 31, 0)) for a in (72, 144, 216, 288)])
    m.add(sweep([(42, 16, -4), (45, 16, -4), (45, 30, -4), (42, 30, -4)], (1.2, 6), mat='copper', tag='pipe', smooth=60)); m.add(box(20, 22, 1.4, .4, at=(27, 38, 15.2), axis='z', mat='paint_w', tag='hatch', back=False))
    m.stamp('fn', on='fan', dir='F', fn=fan_guard(-14, 31, 21)); m.stamp('rect', on='case', dir='F', at=(27, 14), w=22, h=1.1, n=6, pitch=(0, 2.4), r=.4, d=5, mul=.25); m.stamp('rect', on='case', dir='K', at=(0, 31), w=72, h=.9, n=16, pitch=(0, 2.8), r=.3, d=5, mul=.35); m.stamp('text', on='hatch', dir='F', s='KEEP COOL', at=(27, 42), h=2.3, font='archivo', col='#1c4e8c'); m.stamp('text', on='hatch', dir='F', s='(PLEASE)', at=(27, 37), h=2.0, font='archivo', col='#1c4e8c'); m.stamp('screw', on='case', dir='F', at=[(39, 7), (39, 55), (-39, 7), (-39, 55), (14, 55)], r=.9, slot='plus'); m.stamp('rect', on='case', dir='S', at=(0, 31), w=20, h=1.0, n=8, pitch=(0, 3), r=.3, d=5, mul=.35)
    m.stamp('fn', on='case', dir='F', tol=-2, fn=rust_run(5, 58)); return m


def crate_metal():
    m = P('crate_metal', 'box', 30, 'metal', .5, .15, 0, 'none')
    W, H, D = 80, 60, 60; w, h, d = W / 2 - .8, H / 2 - .8, D / 2 - .8; up = T(0, H / 2, 0)
    for tag, q, turn in (('body_f', quad([(-w, -h, d), (w, -h, d), (w, h, d), (-w, h, d)], mat='flight', tag='body_f'), R('y', 180)), ('body_s', quad([(w, -h, d), (w, -h, -d), (w, h, -d), (w, h, d)], mat='flight', tag='body_s'), R('y', 180)), ('body_t', quad([(-w, h, d), (w, h, d), (w, h, -d), (-w, h, -d)], mat='flight', tag='body_t').density(.7), R('x', 180))):
        m.add(q, up); m.inst(q, up @ turn)
    # aluminium edge frame: one face module per side pair
    def fr(w, h, d, tag, mat='alu2'):
        f = plate([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], (d - 1.0, d), .7, axis='z', holes=[[(-w / 2 + 3.6, -h / 2 + 3.6), (w / 2 - 3.6, -h / 2 + 3.6), (w / 2 - 3.6, h / 2 - 3.6), (-w / 2 + 3.6, h / 2 - 3.6)]], hc=.3, mat=mat, tag=tag, back=False); f.drop(lambda n, c: abs(n[2]) < .05 and (abs(c[0]) > w / 2 - .1 or abs(c[1]) > h / 2 - .1)); return f
    a = fr(W, H, D / 2, 'fr_f'); m.add(a, T(0, H / 2, 0)); m.inst(a, T(0, H / 2, 0) @ R('y', 180)); b_ = fr(D, H, W / 2, 'fr_s'); m.add(b_, T(0, H / 2, 0) @ R('y', 90)); m.inst(b_, T(0, H / 2, 0) @ R('y', -90)); c = fr(W, D, H / 2, 'fr_t'); m.add(c, T(0, H / 2, 0) @ R('x', -90)); m.inst(c, T(0, H / 2, 0) @ R('x', 90))
    lt = box(10, 8, 1.4, .4, axis='z', mat='steel_d', tag='latch'); m.add(lt, T(22, 40, 29.8)); m.inst(lt, T(-22, 40, 29.8), T(22, 40, -29.8) @ R('y', 180), T(-22, 40, -29.8) @ R('y', 180)); hd = box(14, 9, 1.4, .4, axis='z', mat='steel_d', tag='grab'); m.add(hd, R('y', 90) @ T(0, 28, 39.8)); m.inst(hd, R('y', -90) @ T(0, 28, 39.8))
    m.stamp('line', on='fr_*', dir='F', pts=[(-60, 45), (60, 45)], w=.6, d=4); m.stamp('line', on='body_f', dir='F', pts=[(-60, 45), (60, 45)], w=1.6, col='#a3a8b0', metal=1, rough=.35, d=-2); m.stamp('line', on='body_s', dir='S', pts=[(-60, 45), (60, 45)], w=1.6, col='#a3a8b0', metal=1, rough=.35, d=-2); m.stamp('line', on='fr_*', dir='S', pts=[(-60, 45), (60, 45)], w=.6, d=4)
    m.stamp('circle', on='latch', dir='F', at=(22, 40), r=2.6, d=-6, mul=1.3); m.stamp('rect', on='latch', dir='F', at=(22, 40), w=5, h=1.1, r=.4, d=-6, mul=1.3); m.stamp('rect', on='grab', dir='S', at=(0, 28), w=11, h=5.4, r=1, d=8, mul=.25); m.stamp('text', on='body_f', dir='F', s='TOUR 7', at=(0, 24), h=12, font='anton', col='#e8e2d2', chips=1); m.stamp('text', on='body_f', dir='F', s='THE LAST ONE WAS TOUR 6', at=(0, 14.6), h=3.2, font='anton', col='#e8e2d2', chips=1); m.stamp('text', on='body_s', dir='S', s='HEAVY. SORRY.', at=(0, 12), h=4, font='anton', col='#e8e2d2', chips=1)
    m.stamp('screw', on='fr_f', dir='F', at=[(x, y) for x in (-38.2, -13, 13, 38.2) for y in (1.8, 58.2)], r=.75, slot='none'); return m


def fire_drum():
    m = P('fire_drum', 'cylinder', 24, 'metal', .55, .15, 0, 'none', glow=(1, .38, .08))
    r = 28; m.add(lathe([(0, 0), (0, 27.4), (1.4, 28.8), (3, r), (29, r), (30, 29), (32, 29), (33, r), (57, r), (58, 29), (60, 29), (61, r), (85, r), (86.4, 29), (88, 28.6), (87.6, 27), (74, 26.4), (70, 0)], 18, axis='y', rep=2, smooth=50, mats=['rusty'] * 14 + ['burnt', 'burnt', 'embers'], tag='drum').density(.85))
    lg = tube((0, 0, 0), (0, 0, 46), 3.6, 7, r1=3.2, mat='char', tag='log'); m.add(lg, T(-8, 73, -20) @ R('x', -20)); m.inst(lg, T(14, 74, -14) @ R('y', -48) @ R('x', -24)); m.stamp('fn', on='drum', dir='Y', tol=.2, fn=drum_holes(12, 24, 40, 52)); return m


def light_stand():
    m = P('light_stand', 'box', 11, 'metal', .5, .2, 14, 'glass', glow=(1, .86, .62))
    m.add(lathe([(34, 2.4), (40, 2.4), (40, 1.7), (100, 1.7), (100, 2.2), (104, 2.2), (104, 1.2), (160, 1.2)], 8, axis='y', rep=2, mats=['steel_d', 'steel_d', 'safety', 'black_m', 'black_m', 'black_m', 'chrome'], tag='pole')); lg = sweep([(0, 38, 2), (0, 2, 34), (0, .8, 37)], (1.2, 6), mat='safety', tag='leg', smooth=60, up=(1, 0, 0)); m.add(lg, R('y', 0)); m.inst(lg, R('y', 120), R('y', 240)); br = tube((0, 17, 2), (0, 17, 19.5), .6, 5, mat='steel_d', tag='brace'); m.add(br); m.inst(br, R('y', 120), R('y', 240)); m.add(tube((0, 16, 0), (0, 36, 0), 1.4, 6, mat='steel_d', tag='inner')); m.add(tube((-31, 160, 0), (31, 160, 0), 1.4, 6, mat='safety', tag='bar'))
    hd = [plate([(-13, -10), (13, -10), (14, -8), (14, 8), (13, 10), (-13, 10), (-14, 8), (-14, -8)], (-3, 5), 1.0, axis='z', mat='safety', tag='head', share=False), quad([(-11.6, -7.8, 5.15), (11.6, -7.8, 5.15), (11.6, 7.8, 5.15), (-11.6, 7.8, 5.15)], mat='flood', tag='lamp'), sweep([(-15, 0, 0), (-15, -14, 0), (15, -14, 0), (15, 0, 0)], rrect(2.4, .8, .2, 1), mat='steel_d', tag='yoke', up=(0, 0, 1))]
    for h in hd:
        m.add(h, T(17.5, 175, 0) @ R('x', 8)); m.inst(h, T(-17.5, 175, 0) @ R('x', 8))
    m.stamp('rect', on='head', dir='K', at=(17.5, 175), w=20, h=1.2, n=6, pitch=(0, 2.4), r=.4, d=-6); m.stamp('fn', on='lamp', dir='F', fn=flood_lamp(17.5, 175.7)); return m


def cone():
    m = P('cone', 'box', 2.6, 'plastic', .75, .25, 0, 'none')
    m.add(plate([(-18, -14), (-14, -18), (14, -18), (18, -14), (18, 14), (14, 18), (-14, 18), (-18, 14)], (0, 3), .7, axis='y', mat='rubber', tag='base', share=True)); m.add(lathe([(3, 14), (4.6, 13), (68, 3), (70, 2.5), (70, 1.6), (62, 1.6), (62, 0)], 12, axis='y', rep=2, smooth=50, mats=['cone_o'] * 5 + ['void'], tag='cone'))
    m.stamp('fn', on='cone', dir='Y', tol=.1, fn=ring_paint(26, 40, '#e9ebec', .3)); m.stamp('fn', on='cone', dir='Y', tol=.1, fn=ring_paint(48, 56, '#e9ebec', .3)); m.stamp('text', on='base', dir='T', s='VEY CITY WORKS', at=(0, -15.6), h=2.2, font='anton', col='#8d929b'); return m


def trash_can():
    m = P('trash_can', 'cylinder', 9, 'metal', .5, .25, 0, 'none')
    m.add(lathe([(0, 0), (0, 19), (2, 20), (62, 23.6), (63.4, 24.4), (65, 24.4)], 16, axis='y', rep=4, smooth=45, mat='galv', tag='can')); m.add(lathe([(64, 23.6), (64, 24.8), (66.6, 24.8), (68, 23), (73, 10), (74, 0)], 16, axis='y', rep=4, smooth=50, mat='galv', tag='lid'), R('z', -2.5, (0, 65, 0))); m.add(sweep([(-6, 72.4, 0), (-5, 76, 0), (5, 76, 0), (6, 72.4, 0)], (.8, 5), mat='steel_d', tag='knob', smooth=65)); h = sweep([(22.4, 48, -5), (26, 47, -5), (26, 47, 5), (22.4, 48, 5)], (.8, 5), mat='steel_d', tag='ear', smooth=65); m.add(h, mirror=True)
    m.stamp('fn', on='can', dir='Y', tol=.1, fn=corrugate(5, 58, 24, 7)); m.add(band_patch(22.4, 28, 40, -32, 32, 4).named('label').mat('tag_y')); m.stamp('text', on='label', dir=cyl_frame(22.4), s='EVIDENCE', at=(0, 35.6), h=5.4, font='anton', col='#15161a', chips=.6); m.stamp('text', on='label', dir=cyl_frame(22.4), s='DO NOT LICK', at=(0, 30.4), h=2.4, font='anton', col='#15161a', chips=.6); return m


def vending():
    m = P('vending', 'box', 230, 'metal', .7, .05, 0, 'none', glow=(.95, .35, .75), dens=.9)
    W, H, D = 90, 188, 76; m.add(plate([(-W / 2, 4), (W / 2, 4), (W / 2, H), (-W / 2, H)], (-D / 2, D / 2 - 6), 2, axis='z', mat='vend_red', tag='case', share=False).density(.42).drop(lambda n, c: n[2] > .9 or n[1] < -.9)); m.add(box(84, 4.4, 64, 0, at=(0, 2.2, -3), axis='y', mat='black_m', tag='plinth').density(.3)); sg = quad([(45.15, 72, 24), (45.15, 72, -32), (45.15, 148, -32), (45.15, 148, 24)], mat='vend_red', tag='side').density(.62); m.add(sg); m.inst(sg, T(0, 0, -8) @ R('y', 180))
    # door frame with a recessed lit window, a glowing header and a control column
    f = plate([(-W / 2 + .4, 5), (W / 2 - .4, 5), (W / 2 - .4, H - .6), (-W / 2 + .4, H - .6)], (D / 2 - 6, D / 2), 2, axis='z', mat='vend_red', tag='door', back=False, share=False, dens=.85, hc=1.4, holes=[[(-40, 46), (17, 46), (17, 154), (-40, 154)], [(-34, 17), (12, 17), (12, 33), (-34, 33)]]); m.add(f)
    m.add(quad([(-41, 45, D / 2 - 5.6), (18, 45, D / 2 - 5.6), (18, 155, D / 2 - 5.6), (-41, 155, D / 2 - 5.6)], mat='white', tag='window')); m.add(quad([(-35, 16, D / 2 - 5.6), (13, 16, D / 2 - 5.6), (13, 34, D / 2 - 5.6), (-35, 34, D / 2 - 5.6)], mat='black_m', tag='slot')); m.add(plate(rrect(82, 24, 2, 1, 0, 171), (D / 2 - 1, D / 2 + 1.6), .8, axis='z', mat='white', tag='header', back=False)); m.add(plate(rrect(17, 60, 1.5, 1, 31, 112), (D / 2 - 1, D / 2 + 1.0), .6, axis='z', mat='black_l', tag='panel', back=False)); m.add(plate(rrect(44, 14, 1, 1, -11, 25), (D / 2 - 4, D / 2 - 3), .4, axis='z', mat='steel_d', tag='flap', back=False))
    m.stamp('image', on='window', dir='F', img=vend_window(), at=(-11.5, 100), w=57, h=108, emit=.34, rough=.08, chips=0); m.stamp('image', on='header', dir='F', img=vend_header(), at=(0, 171), w=80, h=22.4, emit=.5, rough=.15, chips=0); m.stamp('image', on='panel', dir='F', img=vend_panel(), at=(31, 112), w=15.6, h=58, emit=.5, rough=.3, chips=0)
    m.stamp('text', on='flap', dir='F', s='PUSH. HARDER.', at=(-11, 25), h=4.4, font='anton', col='#e8e2d2', chips=.6); m.stamp('stripes', on='door', dir='F', pts=[(-42, 7), (42, 7), (42, 12), (-42, 12)], c1='#e8e2d2', period=9, rot=35); m.stamp('text', on='side', dir='S', s='GLUG', at=(-4, 122), rot=0, h=34, font='anton', col='#f1efe9', chips=1); m.stamp('text', on='side', dir='S', s='COLD. PROBABLY.', at=(-4, 92), h=7, font='anton', col='#f1efe9', chips=1); m.stamp('rect', on='case', dir='K', at=(0, 40), w=60, h=1.6, n=10, pitch=(0, 4), r=.6, d=6, mul=.3); m.stamp('line', on='case', dir='S', pts=[(-32, 12), (-32, 180)], w=.7, d=3); return m


ROOF = [coolant, gas_bottle, toolbox, stone_chunk, ac_unit, crate_metal, fire_drum, light_stand, cone, trash_can, vending]
