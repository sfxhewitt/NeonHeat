"""The Runner's five. Units mm, origin at the centre of the grip, +Z barrel, +Y up, +X left."""
import math
import numpy as np
from armkit.geo import *

CY = '#2bf0ff'


def info(m, muzzle, eject, support, mag):
    m.info = dict(muzzle=muzzle, eject=eject, support=support, mag=mag)


def grip(m, tag='grip', mat='graphite', rake=14, y0=-54, y1=44, w=29, d=49, swell=2.0, dz=0, n=3, rows=6, front=1.5):
    """Raked pistol grip: rounded sections with a palm swell and a waisted front strap."""
    t = math.tan(math.radians(rake)); secs = []
    for i in range(rows):
        f = i / (rows - 1); y = y0 + (y1 - y0) * f; s = math.sin(f * math.pi)
        ww = w + swell * s - 2 * (1 - f) ** 2; dd = d + 3 * f - front * s
        q = rrect(ww, dd, 10, n)                                     # (x, along z)
        secs.append(np.column_stack([q[:, 0], np.full(len(q), y), q[:, 1] + dz + y * t]))
    p = loft(secs, smooth=62, mat=mat, tag=tag, share=True); m.add(p); return p


def twins():
    """The pair. One mould, two jokes: the left side says 1 of 2, the right side says 2 of 2."""
    m = Model('wpn_twins', dens=1.22); by = 72
    # --- armour in two pearl pieces over a graphite core, so a dark seam runs all the way round
    m.add(plate([(-58, 57), (-67, 72), (-61, 95, 6, 2), (54, 95), (60, 89), (60, 62), (54, 57)], 32, 5.5, share=False, cs=3, mat='pearl', tag='shell'))
    m.add(plate([(65, 63), (65, 88), (72, 95), (84, 94), (112, 87), (155, 80), (160, 73), (153, 67), (90, 66), (82, 60), (70, 58)], 29, 5, share=False, cs=2, mat='pearl', tag='cowl', holes=[[(92, 74.4), (98, 74.4), (102, 81), (96, 82.4)], [(105.4, 74.2), (111, 74.2), (114.2, 79.4), (108.8, 80.6)], [(118.2, 74), (123.2, 74), (125.4, 77.4), (120.6, 78.6)]], hc=.8))
    m.add(plate([(-54, 60), (-54, 90), (150, 77), (150, 62)], 24, 1, mat='gunmetal', tag='core'))
    # --- tail: charging block, ears, two lit dashes for the eye behind them
    m.add(plate([(-77, 63), (-81, 70), (-79, 88), (-70, 93), (-56, 93), (-56, 61)], 25, 3, mat='gunmetal', tag='rear')); m.add(box(43, 9.5, 14, 2.4, at=(0, 80, -71), mat='gunmetal', tag='ears'))
    m.add(plate([(-66, 94), (-61, 99), (56, 99), (63, 94), (63, 91), (-66, 91)], 14, 1.8, mat='graphite', tag='deck')); m.add(plate([(-60, 98.4), (-58, 100.4), (52, 100.4), (55, 98.4)], 4.6, .6, mat='cyan', tag='line'))
    m.add(sweep([(0, 95.2, 68), (0, 94.8, 82), (0, 88.2, 112), (0, 81.4, 151)], [(-2.3, -1.2), (2.3, -1.2), (2.3, 1.0), (-2.3, 1.0)], mat='cyan', tag='line2')); m.add(plate([(-72, 92), (-70, 104), (-60, 104), (-55, 94)], (5, 14), 1.6, mat='gunmetal', tag='sight'), mirror=True); m.add(box(3.2, 7.4, 2, .4, at=(9.4, 98.6, -71.2), mat='cyan', tag='dash'), mirror=True)
    # --- frame, chin fin, barrel, vented compensator
    m.add(plate([(-50, 59), (-46, 45), (-36, 38), (26, 38), (36, 45), (84, 45), (94, 50), (142, 55), (150, 62), (150, 67), (-50, 67)], 26, 3.4, mat='graphite', tag='frame')); m.add(plate([(92, 50.5), (140, 55.5), (136, 44), (124, 30), (111, 30), (105, 42)], 15, 3, mat='graphite', tag='fin'))
    m.add(plate([(142, 59), (178, 59), (185, 66), (185, 79), (176, 86), (150, 86)], 24, 3, mat='gunmetal', tag='comp', holes=[[(154, 65), (159.4, 65), (164.4, 79.6), (159, 79.6)], [(165, 65), (170.4, 65), (175, 79.6), (170, 79.6)]], hc=.9))
    m.add(lathe([(0, 5.6), (0, 8.6), (3.5, 8.6), (5, 7.2)][::-1], 14, at=(0, by, 183), rep=2, mat='steel', tag='crown')); m.add(lathe([(0, 5.7), (-16, 5.2), (-16, 0)], 10, at=(0, by, 183), rep=2, mat='void', tag='bore').flip()); m.add(tube((0, by, 60), (0, by, 150), 7.4, 10, mat='steel', tag='barrel', rep=2))
    # --- grip, pearl backstrap, panels, magazine with four pips
    grip(m); t = math.tan(math.radians(14)); m.add(plate([(-25 - 44 * t, -44), (-19 - 44 * t, -46), (-20 + 34 * t, 34), (-27 + 36 * t, 36)], 17, 2.2, mat='pearl', tag='strap')); m.add(plate([(-14 - 40 * t, -40), (15 - 40 * t, -40), (19 + 26 * t, 26, 6), (-15 + 26 * t, 26)], 34, 2.4, mat='graphite2', tag='panel'))
    m.add(plate([(-33, -52), (10, -52), (2, -84), (-41, -84)], 21, 2.4, mat='gunmetal', tag='mag')); m.add(plate([(-46, -80), (7, -80), (4, -93, 4), (-43, -96, 4)], 28, 3.4, cs=2, mat='pearl', tag='base')); m.add(plate([(-39, -45), (15, -45), (13, -56), (-41, -56)], 34, 3.4, mat='graphite', tag='well'))
    guard(m, 30, 78, 40, 46, 13); trigger(m, 42, 42); m.add(lathe([(0, 0), (0, 6.4), (2.6, 6.4), (3.6, 5.2), (3.6, 0)], 12, axis='x', at=(12.4, 52, -28), rep=2, mat='steel', tag='pin'), mirror=True); m.add(plate([(-6, 47), (18, 47), (22, 51), (18, 54.5), (-6, 54.5)], 31, 1.6, mat='gunmetal', tag='lever'))
    # --- paint
    m.stamp('rect', on='shell', dir='R', at=(24, 77), w=48, h=17, r=3, d=2.4, col='#17191d', rough=.5, metal=.6, chips=0); m.stamp('rect', on='shell', dir='R', at=(24, 76), w=43, h=10, r=2, d=-1.8, col='#9aa0a9', rough=.28, metal=1); m.stamp('line', on='shell', dir='R', pts=[(4, 76), (44, 76)], w=1.2, d=.6, col='#3a3e47')
    m.stamp('rect', on='shell', dir='L', at=(22, 77), w=50, h=15, r=7.5, d=1.4, col='#1d1f24', rough=.5); m.stamp('text', on='shell', dir='L', s='1 OF 2', at=(22, 77), h=8, font='archivo', col='#f2f4f5'); m.stamp('text', on='shell', dir='R', s='2 OF 2', at=(-20, 88.4), h=5, font='archivo', col='#1d1f24')
    m.stamp('rect', on='shell', at=(-42, 76), w=2.8, h=24, r=1.3, n=5, pitch=(5.6, 0), rot=14, d=1.8, mul=.3); m.stamp('screw', on='shell', at=[(51, 64), (-14, 63.6)], r=3.2); m.stamp('line', on='shell', pts=[(-60, 66), (-26, 66), (-19, 60), (60, 60)], w=1.4, d=.8)
    m.stamp('poly', on='cowl', pts=diamond(77, 76, 6), glow=CY, d=.4); m.stamp('line', on='cowl', pts=[(86, 64), (86, 86), (92, 90)], w=1.4, d=.8); m.stamp('screw', on='cowl', at=[(146, 73)], r=2.8)
    m.stamp('knurl', on='panel', dir='S', pts=[(-20, -36), (2, -36), (18, 20), (-8, 20)], pitch=4.4, d=1.0, rough=.72); m.stamp('rect', on='mag', at=(-17, -68), w=4.4, h=4.4, r=1, n=4, pitch=(7.6, 0), glow=CY, power=.7, d=.4)
    m.stamp('line', on='frame', pts=[(-44, 56), (30, 56), (38, 51), (138, 60)], w=1.4, d=.8); m.stamp('rect', on='frame', at=(114, 59), w=24, h=4, r=1.5, rot=6, d=1.4, mul=.3); m.stamp('screw', on='frame', at=[(-38, 51), (82, 51)], r=2.9, dark=True); m.stamp('rect', on='fin', at=(120, 41), w=3, h=14, r=1.2, n=3, pitch=(6, 0), rot=-14, d=1.2, mul=.3); m.stamp('screw', on='comp', at=[(149, 78)], r=2.6); m.stamp('grad', on='comp', dir='S', f=(150, 190), col='#5b4a72', a=.5, noise=.3, nf=90); m.stamp('rect', on='ears', dir='S', at=(-71, 80), w=1.6, h=8, n=4, pitch=(3, 0), d=1, mul=.4)
    info(m, (0, by, 190), (-17, 78, 24), (6, -10, 26), (0, -66, -17)); return m


def guard(m, z0=30, z1=78, y0=40, y1=46, low=13, mat='graphite', w=11):
    m.add(sweep([(0, y0, z0), (0, low + 8, z0 - 3), (0, low, z0 + 6), (0, low, z1 - 16), (0, low + 9, z1 - 4), (0, y1, z1)], rrect(w, 5.4, 1.6, 1), mat=mat, tag='guard', share=True, smooth=35, up=(0, 0, 1)))


def trigger(m, z=42, y=42, mat='steel'):
    m.add(plate([(z, y), (z + 7, y), (z + 5, y - 12), (z + 9, y - 22), (z + 4.5, y - 24), (z - 1, y - 13)], 6, 1.2, mat=mat, tag='trigger'))


def diamond(z, y, r):
    return [(z, y + r), (z + r * 1.25, y), (z, y - r), (z - r * 1.25, y)]


def hornet():
    """Bullpup SMG: fat hexagonal shroud with a lit comb inside, striped abdomen, honey-window magazine."""
    m = Model('wpn_hornet'); hy = 74
    # --- abdomen: bullpup body and butt
    m.add(plate([(-222, 4), (-226, 88, 8, 2), (-206, 108, 8, 2), (-40, 116), (56, 116), (70, 104), (70, 48), (34, 40), (-34, 40), (-62, 22), (-92, 12), (-160, 10)], 40, 6, share=False, cs=2, mat='graphite2', tag='body'))
    m.add(plate([(-236, -14), (-244, -6), (-244, 92), (-234, 102), (-222, 100), (-220, -8)], 36, 5, cs=2, mat='rubber', tag='butt')); m.add(plate([(-222, 6), (-160, 11), (-158, -4), (-206, -12), (-222, -10)], 30, 3, mat='graphite', tag='toe'))
    m.add(plate([(-214, 92), (-200, 111), (-60, 119), (-46, 100), (-66, 88), (-190, 80)], 45, 3.4, share=False, mat='honey', tag='cheek'))
    # --- hexagonal shroud, front collar and muzzle
    hx = lambda r: ngon(6, r, 0, cy=hy)
    m.add(zloft([(58, hx(36)), (63, hx(41.5)), (208, hx(41.5)), (216, hx(37)), (216, hx(27)), (196, hx(24))], smooth=30, share=True, mat='honey', tag='shroud', mats=lambda i, j: 'honey' if i < 3 else 'gunmetal', cap_mat='void'))
    m.add(zloft([(206, hx(20)), (238, hx(20)), (242, hx(17)), (242, hx(8.5)), (226, hx(7.5))], smooth=30, share=True, mat='gunmetal', tag='muzzle', cap_mat='void')); m.add(zloft([(70, hx(43.5)), (84, hx(43.5))], smooth=30, share=True, mat='graphite', tag='collar')); m.add(zloft([(186, hx(43.5)), (194, hx(43.5))], smooth=30, share=True, mat='graphite', tag='collar2'))
    # --- sight bridge
    m.add(plate([(-74, 112), (-58, 141, 6), (118, 141, 6), (146, 108), (128, 106), (60, 112)], 15, 3, cs=2, mat='graphite', tag='bridge', holes=[[(-44, 117), (-36, 131), (106, 131), (122, 114), (64, 119)]], hc=1.6)); m.add(plate([(-50, 140.4), (-48, 142.4), (108, 142.4), (110, 140.4)], 4.4, .5, mat='amber', tag='line')); m.add(box(3.6, 13, 2.4, .5, at=(5.6, 129.5, -69.6), mat='amber', tag='dash'), mirror=True); m.add(plate([(-70, 120), (-66, 140), (-54, 140), (-54, 118)], 21, 2.4, mat='graphite2', tag='peep'))
    # --- fin foregrip under the shroud
    m.add(plate([(96, 44), (196, 46), (188, 28), (162, 0, 6), (136, -4, 6), (112, 18)], 25, 5, cs=2, mat='graphite', tag='fin')); grip(m, rake=12, y0=-56, y1=44); guard(m, 28, 92, 40, 46, 11); trigger(m, 44, 42)
    # --- magazine: two bends, lit window
    m.add(sweep([(0, 26, -128), (0, -10, -127), (0, -50, -118), (0, -92, -102)], [(-11, -20), (11, -20), (11, 20), (-11, 20)], up=(0, 0, 1), mat='gunmetal', tag='mag', share=True, smooth=20)); m.add(sweep([(0, -88, -103.6), (0, -101, -98)], [(-14, -24), (14, -24), (14, 24), (-14, 24)], up=(0, 0, 1), mat='honey', tag='magbase', share=True, smooth=20)); m.add(plate([(-154, 14), (-104, 14), (-102, 0), (-156, 0)], 32, 3, mat='graphite', tag='well'))
    m.add(tube((19, 98, -8), (31, 98, -8), 5.2, 10, mat='steel', tag='bolt')); m.add(box(7, 9, 22, 1.6, at=(28.5, 98, -4), mat='gunmetal', tag='bolt2')); m.add(lathe([(0, 0), (0, 7), (3, 7), (4, 5.6), (4, 0)], 12, axis='x', at=(19.5, 56, -20), rep=2, mat='steel', tag='pin'), mirror=True)
    # --- paint
    comb = dict(cell=10.4, wall=2.6, d=2.2, glow='#ff9a1f', fade=(206, 92), twinkle=True, inner=1.2, power=1.0)
    for sg in (1, -1):
        c, s_ = math.cos(math.radians(30)), math.sin(math.radians(30)); m.stamp('hex', on='shroud', dir=((41.5 * .75, hy + sg * 41.5 * .433, 0), (0, 0, -sg), (s_ * -sg, c, 0)) if False else ((31.1, hy + sg * 18, 0), (0, 0, -1), (-.5 * sg, .866, 0)), pts=[(-203, -17.5), (-90, -17.5), (-90, 17.5), (-203, 17.5)], **{**comb, 'fade': (-206, -92)})
    m.stamp('hex', on='shroud', dir='T', pts=[(-17.5, 90), (17.5, 90), (17.5, 203), (-17.5, 203)], **{k: v for k, v in comb.items() if k not in ('fade', 'glow')}); m.stamp('hex', on='shroud', dir='B', pts=[(-17.5, 90), (17.5, 90), (17.5, 203), (-17.5, 203)], **{k: v for k, v in comb.items() if k not in ('fade', 'glow')}) if False else None
    m.stamp('stripes', on='body', pts=[(-214, 14), (-164, 16), (-158, 78), (-200, 78), (-214, 74)], c1='#e2961b', period=26, rot=24, duty=.46, rough=.4); m.stamp('line', on='body', pts=[(-150, 16), (-150, 76), (-46, 84), (-36, 72), (60, 72)], w=1.7, d=.9); m.stamp('line', on='body', pts=[(-36, 72), (-36, 46)], w=1.7, d=.9)
    m.stamp('text', on='body', dir='L', s='HORNET', at=(-92, 58), h=17, font='anton', col='#e8b04a', sp=.06); m.stamp('text', on='body', dir='L', s='DO NOT SWAT', at=(-92, 42), h=6, font='anton', col='#c9ccd2', sp=.05)
    m.stamp('rect', on='body', dir='R', at=(-100, 60), w=52, h=20, r=3, d=2.4, col='#17191d', rough=.5, metal=.6, chips=0); m.stamp('rect', on='body', dir='R', at=(-100, 60), w=46, h=13, r=2, d=-1.8, col='#9298a2', rough=.28, metal=1); m.stamp('text', on='body', dir='R', s='NO. 7', at=(-10, 58), h=12, font='anton', col='#c9ccd2')
    m.stamp('rect', on='body', at=(40, 90), w=3, h=14, r=1.4, n=5, pitch=(7.4, 0), rot=18, d=1.5, mul=.3); m.stamp('poly', on='body', pts=diamond(18, 58, 7), glow=CY, d=.4); m.stamp('screw', on='body', at=[(-142, 26), (-50, 46), (54, 58), (-206, 22)], r=3.6); m.stamp('screw', on='cheek', at=[(-196, 90), (-70, 97)], r=3.4); m.stamp('line', on='cheek', pts=[(-184, 88), (-172, 103), (-84, 108)], w=1.5, d=.8)
    m.stamp('text', on='cheek', s='VEY CITY', at=(-128, 95), h=7, font='anton', col='#2a2c31', dir='R'); m.stamp('text', on='cheek', s='VEY CITY', at=(-128, 95), h=7, font='anton', col='#2a2c31', dir='L')
    m.stamp('hex', on='mag', cell=9, wall=2.4, d=1.4, glow='#ffae3a', twinkle=True, inner=1, pts=[(-136, 6), (-120, 8), (-112, -40), (-98, -80), (-112, -86), (-128, -40)], whole=.2); m.stamp('knurl', on='grip', pts=[(-17, -46), (0, -46), (15, 24), (-3, 24)], pitch=4.4, d=.9, rough=.72, tol=.55); m.stamp('rect', on='fin', at=(148, 20), w=3.4, h=20, r=1.6, n=5, pitch=(8, 0), rot=-10, d=1.4, mul=.3); m.stamp('rect', on='butt', dir='K', at=(0, 44), w=24, h=3, r=1.2, n=9, pitch=(0, 10), d=1.6, mul=.5); m.stamp('screw', on='bridge', at=[(-50, 124), (134, 112)], r=2.8)
    info(m, (0, hy, 248), (-22, 60, -100), (6, 18, 146), (0, -20, -124)); return m


def loudhailer():
    """Sawn-off with a public-address problem: vented steel horn, pump, shells on the side, volume knob."""
    m = Model('wpn_loudhailer'); by = 66
    m.add(plate([(-96, 26), (-112, 42), (-112, 86, 6, 2), (-98, 100, 6, 2), (84, 100), (106, 90), (106, 32), (60, 24), (-60, 24)], 48, 6, cs=2, share=False, mat='cream', tag='body')); m.add(plate([(82, 22), (82, 104), (100, 104), (112, 94), (112, 30), (100, 22)], 53, 4, mat='gunmetal', tag='collar'))
    # --- barrel, tube, heat shield
    m.add(lathe([(104, 21), (286, 21)], 16, at=(0, by, 0), rep=2, mat='steel', tag='barrel')); m.add(lathe([(104, 14.5), (262, 14.5), (266, 17), (278, 17), (281, 14), (281, 0)], 12, at=(0, 27, 0), rep=2, mat='gunmetal', tag='tube')); o = 27.5
    m.add(zloft([(z, np.array([(-o, by - 6), (-o * .98, by + 8), (-o * .62, by + o * .82), (o * -.24, by + o), (o * .24, by + o), (o * .62, by + o * .82), (o * .98, by + 8), (o, by - 6), (o - 5, by - 6), (0, by + 21), (-o + 5, by - 6)])[::-1]) for z in (116, 262)], smooth=32, share=True, mat='gunmetal', tag='shield'))
    # --- pump with real ribs
    rb = [(128, 0), (128, 22), (131, 25)]
    for k in range(4):
        z = 137 + k * 21; rb += [(z, 25), (z + 3, 29), (z + 13, 29), (z + 16, 25)]
    rb += [(224, 25), (228, 21), (228, 0)]; m.add(lathe(rb, 10, at=(0, 26, 0), rep=2, smooth=42, mat='rubber', tag='pump', sx=1.0, sy=.92, phase=15)); m.add(sweep([(16, 27, 112), (16, 27, 226)], rrect(4, 9, 1, 1), mat='steel', tag='bar'), mirror=True)
    # --- the horn
    hp = [(276, 23), (278, 31), (290, 32.5), (296, 29), (304, 27), (334, 31), (366, 41), (394, 55), (412, 67), (420, 71.5), (428, 72.5), (431, 69.5), (427, 65), (398, 46), (356, 28), (320, 17), (300, 15), (300, 0)]
    m.add(lathe(hp, 24, at=(0, by, 0), rep=2, smooth=40, mats=['gunmetal'] * 4 + ['steel_h'] * 4 + ['red'] * 4 + ['horn_in'] * 2 + ['horn_g', 'horn_in', 'void'], tag='horn'))
    # --- stock: bent plate with a hole, pad, tape
    m.add(plate([(-108, 90), (-112, 40), (-148, 26), (-226, -22), (-240, -16), (-246, 56), (-238, 66), (-150, 78)], 26, 4, cs=2, mat='gunmetal', tag='stock', holes=[[(-142, 62), (-142, 44), (-218, 0), (-224, 50)]], hc=2)); m.add(plate([(-258, -26), (-262, -20), (-262, 62), (-254, 72), (-238, 70), (-232, -26)], 34, 5, cs=2, mat='rubber', tag='pad')); m.add(plate([(-112, 34), (-128, 38), (-128, 92), (-112, 96)], 40, 3, mat='gunmetal', tag='hinge'))
    m.add(plate([(-228, 49), (-229, 70), (-164, 80), (-162, 58)], 32, 5, cs=2, mat='wrap', tag='sleeve')); grip(m, mat='wrap', rake=13, y0=-56, y1=34, w=31, d=50); m.add(plate([(-40, -52), (20, -52), (18, -63), (-42, -63)], 36, 4, mat='steel', tag='cap')); guard(m, 30, 90, 30, 32, 0, mat='gunmetal', w=13); trigger(m, 46, 32)
    # --- side saddle: four shells, and the knob
    sh = lathe([(0, 0), (0, 9.4), (4, 9.4), (4, 8.6), (9, 8.6), (44, 8.6), (47, 6), (47, 0)], 10, axis='y', rep=2, mats=['brass', 'brass', 'brass', 'red', 'red', 'red', 'red'], tag='shell'); zs = (-66, -46, -26, -6); m.add(sh, T(33, 34, zs[0])); m.inst(sh, *[T(33, 34, z) for z in zs[1:]]); m.add(plate([(-79, 46), (7, 46), (7, 62), (-79, 62)], (23, 43), 2.4, mat='gunmetal', tag='saddle'))
    m.add(lathe([(0, 13), (3, 15), (12, 13.6), (14, 11.6), (14, 0)], 14, axis='x', at=(24, 78, 58), rep=1, mats=['gunmetal', 'black', 'black', 'steel'], tag='knob')); m.add(plate(rrect(7, 9, 1.5, 1, 58, 86), (37, 39.6), .6, mat='white', tag='tick', back=False)) if False else None
    m.add(plate([(-90, 99), (-86, 104), (76, 104), (80, 99)], 17, 2, mat='black', tag='deck'))
    # --- paint: level meter along the top, seen from behind
    vu = ['#2bff9a', '#2bff9a', '#8dff5a', '#ffd23a', '#ffab2a', '#ff7a1f', '#ff4a1c', '#ff2a1c']
    for i, c in enumerate(vu):
        m.stamp('rect', on='deck', dir='T', at=(0, -74 + i * 19), w=11, h=11, r=1.4, glow=c, d=.4, power=.75 + .03 * i)
    m.stamp('rect', on='shield', dir='S', at=(189, by + 2), w=15, h=5.4, r=2.7, n=6, pitch=(21, 0), d=2.4, mul=.12, tol=.75); m.stamp('rect', on='shield', dir='T', at=(0, 189), w=5.4, h=15, r=2.7, n=6, pitch=(0, 21), d=2.4, mul=.12, tol=.75)
    def vents(t, a, b):
        k = np.abs(((b + 180) % 30) - 15) * np.pi / 180 * np.hypot(t.Q[:, 0], t.Q[:, 1] - by); d = np.maximum(k - 3.6, np.abs(a - 362) - 24 + np.maximum(k - .6, 0) * .9); from armkit.paint import edge_aa, ss; o_ = edge_aa(d, t.w); t.mix(o_, col='#08080a', rough=.8, metal=0.0); t.h -= 3 * o_; g = edge_aa(d + 1.8, t.w, .8); t.mix(g * .95, col='#ff4a1c'); t.emis = np.maximum(t.emis, g * (.25 + .55 * ss(386, 340, a))); t.col *= (1 + .4 * np.exp(-np.maximum(d, 0) / 1.2) * (d > 0))[:, None]
    m.stamp('fn', on='horn', dir='Z', c=(0, by), fn=vents, z=(320, 404), tol=.3)
    m.stamp('text', on='body', dir='R', s='LOUDHAILER', at=(-2, 50), h=17, font='anton', col='#a3241a', chips=1); m.stamp('text', on='body', dir='R', s='PUBLIC ADDRESS SYSTEM', at=(-2, 36), h=6, font='anton', col='#2a2624', chips=1); m.stamp('rect', on='body', dir='R', at=(4, 78), w=66, h=20, r=3, d=2.6, col='#17191d', rough=.5, metal=.6, chips=0); m.stamp('rect', on='body', dir='R', at=(4, 77), w=60, h=12, r=2, d=-1.8, col='#9aa0a9', rough=.28, metal=1)
    m.stamp('text', on='body', dir='L', s='SHH', at=(82, 78), h=6, font='anton', col='#2a2624') ; m.stamp('text', on='body', dir='L', s='SORRY', at=(28, 78), h=6, font='anton', col='#a3241a'); m.stamp('circle', on='body', dir='L', at=(58, 78), r=20, ring=1.6, col='#2a2624', d=.3); m.stamp('text', on='body', dir='L', s='VOLUME', at=(58, 52), h=7.6, font='anton', col='#2a2624'); m.stamp('rect', on='knob', dir='L', at=(53, 82), w=9, h=2.6, rot=-38, r=1, glow='#fff1dc', d=.3)
    m.stamp('grad', on='body', dir='S', f=(-94, -96), col='#a3241a', chips=1, a=1); m.stamp('line', on='body', pts=[(-94, 20), (-94, 104)], w=1.6, d=.9); m.stamp('line', on='body', pts=[(-94, 34), (-60, 34), (-50, 28)], w=1.4, d=.8) if False else None; m.stamp('screw', on='body', at=[(-103, 48), (-103, 82), (72, 34)], r=4); m.stamp('screw', on='collar', at=[(97, 36), (97, 94)], r=4.4, slot='slot'); m.stamp('screw', on='saddle', at=[(-76.5, 54), (4.5, 54)], r=2.6); m.stamp('screw', on='hinge', at=[(-120, 48), (-120, 82)], r=4, slot='slot')
    m.stamp('fn', on='grip', dir='S', tol=-2, fn=tape(7.5, 24)); m.stamp('fn', on='sleeve', dir='S', tol=-2, fn=tape(8.5, 100)); m.stamp('rect', on='pad', dir='K', at=(0, 22), w=24, h=3, r=1.2, n=8, pitch=(0, 10), d=1.6, mul=.5); m.stamp('text', on='stock', s='OI', at=(-134, 58), h=13, font='anton', col='#cfc6b2', dir='R', quiet=True); m.stamp('knurl', on='knob', dir='X', c=(78, 58), pts=[(26, -400), (37, -400), (37, 400), (26, 400)], pitch=24, rot=90, style='ribs', d=1.1, tol=.4)
    info(m, (0, by, 434), (-26, 77, 4), (0, 26, 178), (0, 27, 110)); return m


def tape(p, ang):
    """Overlapping turns of grip tape."""
    def f(t, a, b):
        from armkit.paint import ss
        u = (b * math.cos(math.radians(ang)) + a * math.sin(math.radians(ang)) + .8 * t.fbm(60, 2, 3)) / p; k = u - np.floor(u); t.h += 1.0 * k; e = ss(.90, 1.0, k) + ss(.10, 0, k); t.col *= (1 - .55 * ss(.12, .0, k) + .5 * ss(.8, .96, k) * (1 - ss(.96, 1, k)))[:, None]; t.occ *= 1 - .4 * ss(.14, 0, k)
    return f


def longshot():
    """Rail rifle: two rails with nothing between them but light, six copper coils, a lens as big as a letterbox."""
    m = Model('wpn_longshot'); by = 66
    m.add(plate([(-96, 34), (-104, 60), (-94, 98, 5, 2), (70, 102), (138, 92), (142, 42), (108, 28), (-44, 28)], 40, 6, cs=2, share=False, mat='pearl', tag='body')); m.add(plate([(116, 24), (124, 100), (150, 98), (158, 90), (158, 38), (148, 28)], 46, 4, mat='gunmetal', tag='breech'))
    # --- rails: pearl fairings behind, bare steel fork at the front
    m.add(plate([(150, 80), (150, 96), (580, 92), (600, 84), (600, 79)], 20, 3, mat='graphite', tag='rail_t')); m.add(plate([(150, 36), (150, 52), (600, 53), (600, 47), (570, 40)], 20, 3, mat='graphite', tag='rail_b')); m.add(plate([(590, 78), (590, 90), (650, 88), (690, 80), (694, 75), (686, 73)], 14, 2.2, mat='steel', tag='fork_t')); m.add(plate([(590, 54), (590, 42), (644, 44), (690, 52), (694, 57), (686, 59)], 14, 2.2, mat='steel', tag='fork_b'))
    m.add(box(3.4, 3.4, 470, .4, at=(0, by, 392), axis='z', mat='ice', tag='beam'))
    # --- coils
    def coil(z, k=1.0):
        q = rrect(50, 70, 15, 2, 0, by); inn = lambda p, d: np.array(inset(p, d))
        return zloft([(z - 13, inn(q, 3.5)), (z - 9, q), (z + 9, q), (z + 13, inn(q, 3.5)), (z + 13, inn(q, 13)), (z - 13, inn(q, 13))], loop=True, smooth=48, share=True, mats=lambda i, j: 'ice_d' if i == 4 else 'winding', tag='coil')
    c0 = coil(0); zc = [196 + i * 66 for i in range(6)]; m.add(c0, T(0, 0, zc[0])); m.inst(c0, *[T(0, 0, z) for z in zc[1:]])
    hl = zloft([(z, inset(rrect(50, 70, 15, 2, 0, by), i)) for z, i in ((-1.7, 1.6), (-1.7, -1.4), (1.7, -1.4), (1.7, 1.6))], loop=True, smooth=30, share=True, mat='ice', tag='halo'); m.add(hl, T(0, 0, zc[0])); m.inst(hl, *[T(0, 0, z) for z in zc[1:]])
    # --- skeleton stock, cheek rest, butt
    m.add(plate([(-92, 92), (-292, 84), (-300, 78), (-300, -18), (-286, -24), (-262, -8), (-190, 26), (-92, 34)], 24, 4, cs=2, mat='graphite', tag='stock', holes=[[(-122, 74), (-122, 52), (-186, 42), (-258, 12), (-276, 14), (-276, 68)]], hc=2)); m.add(plate([(-252, 80), (-246, 100, 5), (-128, 105, 5), (-116, 84)], 34, 5, cs=2, mat='pearl', tag='cheek')); m.add(plate([(-298, -30), (-316, -30), (-322, -20), (-314, 30), (-318, 80), (-310, 90), (-296, 88)], 34, 5, cs=2, mat='rubber', tag='butt'))
    grip(m, rake=16, y0=-58, y1=38); guard(m, 30, 84, 34, 34, 6); trigger(m, 44, 36)
    # --- capacitor block: four lit cells = four shots
    m.add(plate([(88, 30), (150, 30), (146, -26), (134, -34), (98, -34), (88, -26)], 34, 4, cs=2, mat='gunmetal', tag='cap')); m.add(box(38, 8, 46, 2, at=(0, -14, 118), mat='pearl', tag='capband'))
    # --- letterbox scope
    sc = lambda w, h, y: rrect(w, h, 6, 1, 0, y); m.add(zloft([(-66, sc(30, 24, 134)), (-62, sc(34, 28, 134)), (-20, sc(34, 28, 134)), (6, sc(38, 32, 135)), (84, sc(44, 40, 137)), (90, sc(41, 37, 137)), (90, sc(35, 31, 137)), (80, sc(33, 29, 137))], smooth=30, share=True, mat='graphite2', tag='scope', cap_mat='lens')); m.add(zloft([(-70, sc(24, 18, 134)), (-65, sc(24, 18, 134))], smooth=30, share=True, mat='black', tag='eye', cap_mat='reticle'))
    for z in (-30, 44):
        m.add(plate([(z - 14, 98), (z - 9, 124), (z + 9, 124), (z + 14, 98)], 24, 2.4, mat='gunmetal', tag='mount')) if z < 0 else m.add(plate([(z - 14, 98), (z - 9, 122), (z + 9, 122), (z + 14, 98)], 24, 2.4, mat='gunmetal', tag='mount2'))
    m.add(tube((0, 146, -10), (0, 158, -10), 9, 12, mat='gunmetal', tag='turret')); m.add(tube((17, 134, -10), (28, 134, -10), 8, 10, mat='gunmetal', tag='turret2'))
    # --- folded bipod
    m.add(sweep([(13, 34, 168), (15, 27, 180), (15, 27, 372), (15, 24, 392)], (5, 6), mat='steel', tag='pod', smooth=62), mirror=True); m.add(box(36, 14, 20, 3, at=(0, 34, 168), mat='gunmetal', tag='podhinge'))
    # --- paint
    m.stamp('text', on='body', dir='L', s='LONGSHOT', at=(-22, 78), h=15, font='anton', col='#24262c', sp=.08); m.stamp('text', on='body', dir='L', s='EVERYONE IN THE QUEUE', at=(-22, 66), h=5, font='anton', col='#24262c', sp=.06); m.stamp('text', on='body', dir='R', s='LONGSHOT', at=(60, 84), h=11, font='anton', col='#24262c', sp=.08); m.stamp('rect', on='body', dir='R', at=(-30, 76), w=62, h=17, r=3, d=2.6, col='#17191d', rough=.5, metal=.6, chips=0); m.stamp('rect', on='body', dir='R', at=(-30, 75), w=56, h=10, r=2, d=-1.8, col='#9aa0a9', rough=.28, metal=1)
    m.stamp('line', on='body', pts=[(-90, 54), (-40, 54), (-26, 42), (128, 42)], w=1.6, d=.9); m.stamp('line', on='body', pts=[(40, 100), (52, 88), (52, 54), (66, 42)], w=1.6, d=.9); m.stamp('rect', on='body', at=(98, 70), w=3.4, h=28, r=1.6, n=5, pitch=(8.4, 0), rot=12, d=2, mul=.25); m.stamp('poly', on='body', pts=diamond(34, 64, 8), glow=CY, d=.4); m.stamp('screw', on='body', at=[(-84, 44), (118, 36), (-84, 88)], r=3.6); m.stamp('screw', on='breech', at=[(137, 44), (137, 84)], r=4.2)
    for i in range(4):
        m.stamp('rect', on=['cap', 'capband'], at=(118, 15 - i * 12 + (-6 if i > 1 else 0) * 0), w=26, h=5.4, r=1.4, glow='#a9f3ff', d=.4, quiet=True)
    m.stamp('knurl', on='grip', pts=[(-19, -48), (-1, -48), (18, 20), (-1, 20)], pitch=4.4, d=.9, rough=.72, tol=.55); m.stamp('rect', on='butt', dir='K', at=(0, 30), w=24, h=3, r=1.2, n=9, pitch=(0, 10), d=1.6, mul=.5, tol=.5); m.stamp('line', on='cheek', pts=[(-240, 92), (-126, 97)], w=1.4, d=.8); m.stamp('text', on='stock', s='4 EA.', at=(-106, 62), h=9, font='anton', col='#c9ccd2', quiet=True, dir='L'); m.stamp('screw', on='stock', at=[(-104, 42), (-290, 72), (-290, -10)], r=3.2, dark=True)
    m.stamp('fn', on='coil', dir='Z', c=(0, by), tol=-2, fn=windings(4.2)); m.stamp('rect', on='rail_*', at=(230, 88), w=44, h=3, r=1.4, n=6, pitch=(66, 0), d=1.2, mul=.3); m.stamp('text', on='rail_t', s='KEEP CLEAR OF THE LIGHT', at=(560, 87), h=4.4, font='anton', col='#c9ccd2', dir='L', quiet=True); m.stamp('fn', on='scope', dir='S', fn=lambda t, a, b: None); m.stamp('line', on='scope', pts=[(-60, 128), (0, 128), (84, 124)], w=1.4, d=.8); m.stamp('rect', on='scope', at=(48, 142), w=24, h=4, r=1.6, glow=CY, d=.3)
    m.stamp('fn', on='eye', dir='K', tol=.8, fn=reticle(134)); m.stamp('grad', on='fork_*', dir='S', f=(640, 700), col='#4a3a66', a=.55, noise=.3, nf=60)
    info(m, (0, by, 696), (-24, 75, -30), (0, 36, 172), (0, -4, 118)); return m


def windings(p):
    """Enamelled copper wire laid side by side, baked darker where the current pinches."""
    def f(t, a, b):
        from armkit.paint import ss, lin
        k = np.abs((a / p) % 1 - .5) * 2; out = (t.metal > .5) & (np.abs(t.N[:, 2]) < .8); t.h += np.where(out, 1.5 * np.sqrt(np.clip(1 - k * k, 0, 1)), 0); t.occ *= np.where(out, 1 - .5 * ss(.75, 1, k), 1); t.col *= np.where(out, 1.12 - .75 * ss(.72, 1, k), 1)[:, None]
    return f


def reticle(y):
    def f(t, a, b):
        from armkit.paint import edge_aa
        d = np.minimum(np.minimum(np.maximum(np.abs(a) - .8, np.abs(b - y) - 6), np.maximum(np.abs(b - y) - .8, np.abs(a) - 9)), np.abs(np.hypot(a, b - y) - 5) - .7); m = edge_aa(d, t.w); t.mix(1.0, col='#0a2a33', rough=.1); t.emis[:] = .35; t.mix(m, col='#a9f3ff', emis=1.0)
    return f


def shunt():
    """Concussion launcher: a pressure drum, two dampers and three rings that shove the air."""
    m = Model('wpn_shunt'); by = 84; z = lambda p, n, **k: lathe(p, n, at=(0, by, 0), **k)
    # --- drum: dark core, two pearl jackets, clamps, a padded tail with a lit throat
    m.add(z([(-152, 46.5), (128, 46.5)], 20, rep=2, mat='gunmetal', tag='core_t'))
    for a, b_, t in ((-142, -26, 'jacket_r'), (-2, 92, 'jacket_f')):
        m.add(z([(a, 46), (a + 5, 53.5), (b_ - 5, 53.5), (b_, 46)], 20, smooth=50, mat='pearl', tag=t, phase=-90))
    m.add(z([(-23, 46), (-22, 50.5), (-6, 50.5), (-5, 46)], 20, rep=2, smooth=50, mat='graphite', tag='clamp')); m.add(z([(98, 46), (102, 55), (122, 55), (128, 48), (146, 42), (156, 31), (158, 13)], 20, rep=2, smooth=46, mats=['gunmetal', 'graphite', 'gunmetal', 'gunmetal', 'violet', 'gunmetal'], tag='collar'))
    m.add(z([(-148, 46), (-154, 53), (-172, 53), (-182, 46), (-182, 34), (-170, 30), (-170, 0)][::-1], 20, rep=2, smooth=46, mats=['throat', 'violet', 'rubber', 'rubber', 'rubber', 'rubber'], tag='tail'))
    # --- emitter rings on three struts
    def ring(q, r, w, d, tag, n):
        return z([(q - d, r - w * .5), (q - d, r + w * .2), (q - d * .4, r + w * .5), (q + d * .3, r + w * .5), (q + d, r + w * .2), (q + d, r - w * .24), (q - d, r - w * .5)], n, rep=2, smooth=40, mats=['graphite', 'pearl', 'pearl', 'pearl', 'violet', 'gunmetal'], tag=tag)
    m.add(ring(214, 75, 19, 12, 'ring3', 24)); m.add(ring(242, 50, 14, 10, 'ring2', 16)); m.add(ring(266, 28, 12, 9, 'ring1', 12)); st = plate([(118, by + 40), (118, by + 54), (200, by + 83), (222, by + 82), (226, by + 68), (250, by + 55), (256, by + 42), (272, by + 32), (272, by + 22), (252, by + 24), (236, by + 40), (208, by + 62)], 11, 2.2, mat='graphite', tag='strut'); m.add(st); m.inst(st, R('z', 120, (0, by, 0)), R('z', -120, (0, by, 0)))
    m.add(z([(156, 13), (214, 9), (228, 15), (240, 16), (252, 10), (256, 0)], 12, rep=2, smooth=62, mats=['steel', 'steel', 'violet', 'violet', 'violet'], tag='core'))
    # --- dampers
    m.add(lathe([(-112, 0), (-112, 10), (-108, 13), (-62, 13), (-58, 10), (-54, 13), (6, 13), (10, 6.4), (92, 6.4)], 8, at=(66, by, 0), rep=2, smooth=48, mats=['gunmetal'] * 5 + ['rubber', 'rubber', 'chrome'], tag='damper'), mirror=True); m.add(box(28, 22, 18, 3, at=(58, by, 98), mat='gunmetal', tag='clevis'), mirror=True); m.add(box(24, 24, 20, 0, at=(57, by, -100), mat='gunmetal', tag='clevis2'), mirror=True)
    # --- spine with light, carry handle
    m.add(plate([(-128, 126), (-120, 145), (96, 145), (110, 128), (110, 120), (-128, 120)], 25, 4, cs=2, mat='graphite', tag='spine')); m.add(plate([(-66, 142), (-46, 182, 7), (46, 182, 7), (70, 142), (52, 142), (38, 167), (-34, 167), (-46, 142)], 18, 4, mat='graphite2', tag='handle')); m.add(box(23, 15, 60, 5, at=(0, 174.6, 0), axis='z', mat='rubber', tag='wrap')); m.add(plate([(-122, 143), (-119, 146.8), (-72, 146.8), (-69, 143)], 8, .8, mat='violet', tag='line')); m.add(plate([(74, 143), (77, 146.8), (94, 146.8), (102, 137), (99, 135)], 8, .8, mat='violet', tag='line2'))
    # --- chassis, grip, foregrip, pressure cells
    m.add(plate([(-150, 36), (-154, 56), (112, 56), (112, 30), (100, 18), (60, 14), (40, 26), (-40, 26), (-52, 34)], 40, 5, share=False, mat='graphite2', tag='chassis')); grip(m, rake=12, y0=-58, y1=30, w=31, d=50); guard(m, 30, 84, 26, 24, -4, w=13); trigger(m, 46, 28); m.add(plate([(84, 22), (116, 22), (112, -50, 6), (88, -52, 6), (80, -20)], 30, 6, mat='rubber', tag='fore'))
    ce = lathe([(0, 0), (0, 9), (3, 11), (35, 11), (38, 9), (38, 0)], 8, rep=2, smooth=50, mats=['gunmetal', 'gunmetal', 'violet_d', 'gunmetal', 'gunmetal'], tag='cell'); m.add(ce, T(0, 27, -142)); m.inst(ce, T(0, 27, -98))
    # --- paint
    m.stamp('fn', on='jacket_*', dir='Z', c=(0, by), tol=.4, fn=drum_marks())
    for a0, vf, fl in ((38, False, True), (142, True, False)):
        k = dict(dir='Z', c=(0, by), a0=a0, arc=53.5, vflip=vf, flip=fl, tol=.4); m.stamp('text', on='jacket_r', s='SHUNT', at=(-84, 0), h=22, font='anton', col='#24262c', sp=.08, **k); m.stamp('text', on='jacket_f', s='MOVES FURNITURE.' if fl else 'MOVES PEOPLE.', at=(39, 0), h=7.4, font='anton', col='#24262c', sp=.02, **k)
    m.stamp('knurl', on='damper', dir='Z', c=(66, by), z=(-53, 5), pitch=9.6, d=2.6, style='ribs', tol=-2, shade=.8); m.stamp('poly', on='chassis', pts=diamond(-84, 45, 6), glow=CY, d=.4); m.stamp('screw', on='chassis', at=[(-134, 47), (100, 40), (-44, 36)], r=3.6); m.stamp('rect', on='chassis', at=(10, 38), w=62, h=8, r=2, d=1.4, mul=.4)
    m.stamp('screw', on='clevis', at=[(98, by)], r=6, slot='slot'); m.stamp('screw', on='clevis2', at=[(-100, by)], r=6, slot='slot'); m.stamp('knurl', on='wrap', dir='S', pitch=5, d=1.0, style='dots', pts=[(-28, 169), (28, 169), (28, 180), (-28, 180)]); m.stamp('rect', on='fore', at=(98, -14), w=26, h=3.4, r=1.6, n=6, pitch=(0, 9), rot=-6, d=1.6, mul=.45); m.stamp('knurl', on='grip', pts=[(-17, -48), (1, -48), (14, 14), (-3, 14)], pitch=4.4, d=.9, rough=.72, tol=.55); m.stamp('line', on='spine', pts=[(-120, 133), (104, 133)], w=1.5, d=.8); m.stamp('screw', on='strut', at=[(130, by + 50)], r=3.4, quiet=True)
    m.stamp('hex', on='tail', dir='K', o=(0, by), cell=11, wall=3, d=3, tol=.8, pts=[tuple(q) for q in ngon(12, 29, 0, cy=by)], glow='#8f6bff', inner=1.4, power=.8, whole=.4)
    info(m, (0, by, 276), (-44, 60, -80), (0, -14, 98), (0, 27, -100)); return m


def drum_marks():
    """Pearl jackets: a split line underneath, hazard ticks and a lit pressure slot on top of each side."""
    def f(t, a, b):
        from armkit.paint import edge_aa
        shell = (t.metal < .6) & (t.emis < .1); arc = np.pi / 180 * 53.5; k = np.abs(((b + 90 + 180) % 360) - 180) * arc; m = edge_aa(k - .9, t.w) * shell; t.col *= (1 - .6 * m)[:, None]; t.h -= .9 * m
        d = np.maximum(np.abs(((b + 6) % 12) - 6) * arc - 1.8, np.minimum(np.abs(a + 131), np.abs(a - 81)) - 3.4); m = edge_aa(d, t.w) * shell; t.mix(m * (1 - t.chip), col='#3a3e47')
    return f


HERO = [twins, hornet, loudhailer, longshot, shunt]
