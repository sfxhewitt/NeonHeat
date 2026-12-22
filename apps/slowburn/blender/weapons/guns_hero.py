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
    m = Model('wpn_twins')
    # --- shell: one long pearl slab with a beak that overhangs the barrel
    m.add(plate([(-58, 58), (-66, 72), (-60, 94, 5, 2), (72, 94), (104, 88), (152, 80), (156, 73), (150, 68), (88, 68), (78, 58)], 31, 5, share=False, cs=2, mat='pearl', tag='shell'))
    # rear block with charging ears, and a deck plate that carries the sight line
    m.add(plate([(-74, 64), (-78, 70), (-76, 88), (-68, 92), (-56, 92), (-56, 62)], 25, 2.5, mat='gunmetal', tag='rear'))
    m.add(box(41, 9, 13, 2, at=(0, 80, -69), mat='gunmetal', tag='ears'))
    m.add(plate([(-64, 93), (-60, 97.5), (70, 97.5), (75, 93)], 13, 1.6, mat='graphite', tag='deck'))
    m.add(plate([(-61, 97), (-59, 98.6), (68, 98.6), (70, 97)], 4.2, .5, mat='cyan', tag='line'))
    m.add(sweep([(0, 94.6, 78), (0, 89.4, 104.5), (0, 81.6, 149)], [(-2.1, -1), (2.1, -1), (2.1, .9), (-2.1, .9)], mat='cyan', tag='line2'))
    # rear sight dashes
    m.add(box(3, 7, 2, .4, at=(8.4, 97, -66), mat='cyan', tag='dash'), mirror=True)
    m.add(box(8, 11, 9, 1.6, at=(9.5, 95.5, -62), mat='gunmetal', tag='sight'), mirror=True)
    # --- frame
    m.add(plate([(-50, 60), (-46, 45), (-36, 38), (26, 38), (36, 45), (84, 45), (94, 50), (140, 55), (147, 63), (147, 69), (-50, 69)], 26, 3, mat='graphite', tag='frame'))
    m.add(plate([(92, 50.5), (138, 55.5), (134, 44), (124, 31), (112, 31), (106, 42)], 15, 3, mat='graphite', tag='fin'))
    # --- barrel and vented compensator
    m.add(plate([(140, 60), (176, 60), (182, 67), (182, 78), (174, 84), (140, 84)], 23, 2.6, mat='gunmetal', tag='comp',
                holes=[[(150, 65), (155, 65), (161, 79), (156, 79)], [(163, 65), (168, 65), (174, 79), (169, 79)]]))
    m.add(lathe([(0, 5.6), (0, 8.2), (3.5, 8.2), (5, 7)], 14, at=(0, 72, 180), rep=2, mat='steel', tag='crown'))
    m.add(lathe([(0, 5.6), (-16, 5.2), (-16, 0)], 10, at=(0, 72, 180), rep=2, mat='void', tag='bore').flip())
    # --- grip, panels, magazine
    grip(m)
    t = math.tan(math.radians(14))
    m.add(plate([(-15 - 40 * t, -40), (15 - 40 * t, -40), (19 + 26 * t, 26, 6), (-17 + 26 * t, 26)], 33, 2.2, mat='graphite2', tag='panel'))
    m.add(plate([(-33, -52), (10, -52), (2, -82), (-41, -82)], 21, 2.0, mat='gunmetal', tag='mag'))
    m.add(plate([(-45, -78), (6, -78), (3, -90, 4), (-42, -93, 4)], 27, 3, mat='pearl', tag='base'))
    m.add(plate([(-38, -46), (14, -46), (12, -55), (-40, -55)], 33, 3, mat='graphite', tag='well'))
    # --- trigger group
    m.add(sweep([(0, 40, 30), (0, 21, 27), (0, 13, 36), (0, 13, 62), (0, 22, 74), (0, 46, 78)], rrect(11, 5.4, 1.6, 1), mat='graphite', tag='guard', share=True, smooth=35, up=(0, 0, 1)))
    m.add(plate([(42, 42), (49, 42), (47, 30), (51, 20), (46.5, 18), (41, 29)], 6, 1.2, mat='steel', tag='trigger'))
    # small hardware
    m.add(lathe([(0, 0), (0, 6), (2.5, 6), (3.4, 5), (3.4, 0)], 12, axis='x', at=(12.4, 52, -28), rep=2, mat='steel', tag='pin'), mirror=True)
    m.add(plate([(-6, 47), (18, 47), (22, 51), (18, 54), (-6, 54)], 30, 1.2, mat='gunmetal', tag='lever'))
    # --- paint
    m.stamp('rect', on='shell', dir='R', at=(24, 78), w=46, h=15, r=2.5, d=2.2, col='#1a1c21', rough=.5, metal=.6, chips=0)          # ejection port
    m.stamp('rect', on='shell', dir='R', at=(24, 77), w=42, h=9, r=1.5, d=-1.6, col='#8d929b', rough=.3, metal=1)
    m.stamp('line', on='shell', dir='R', pts=[(2, 77), (46, 77)], w=1.2, d=.5)
    m.stamp('rect', on='shell', dir='L', at=(20, 78), w=48, h=13, r=6.5, d=1.2, col='#24262c', rough=.55)
    m.stamp('text', on='shell', dir='L', s='1 OF 2', at=(20, 78), h=7, font='archivo', col='#e8eaec')
    m.stamp('text', on='shell', dir='R', s='2 OF 2', at=(-12, 88), h=5, font='archivo', col='#24262c')
    m.stamp('line', on='shell', pts=[(60, 56), (60, 70), (72, 84), (150, 74)], w=1.5, d=.8)
    m.stamp('rect', on='shell', at=(-42, 76), w=2.6, h=22, r=1.2, n=5, pitch=(5.4, 0), rot=14, d=1.5, mul=.35)
    m.stamp('screw', on='shell', at=[(52, 64), (-20, 64)], r=3.1)
    m.stamp('poly', on='shell', pts=[(98, 80), (104.5, 75), (98, 70), (91.5, 75)], glow=CY, d=.4)
    m.stamp('knurl', on='panel', dir='S', pts=[(-20, -36), (2, -36), (18, 20), (-8, 20)], pitch=4.2, d=.9, rough=.72)
    m.stamp('rect', on='mag', at=(-17, -66), w=4, h=4, r=2, n=3, pitch=(8, 0), d=1, mul=.2)
    m.stamp('line', on='frame', pts=[(-44, 56), (30, 56), (38, 51), (138, 60)], w=1.3, d=.6)
    m.stamp('rect', on='frame', at=(112, 58.5), w=22, h=4, r=1.5, rot=6, d=1.2, mul=.3)
    m.stamp('screw', on='frame', at=[(-38, 51), (82, 51)], r=2.8, dark=True)
    m.stamp('rect', on='fin', at=(119, 42), w=3, h=14, r=1.2, n=3, pitch=(6, 0), rot=-14, d=1.0, mul=.3)
    m.stamp('screw', on='comp', at=[(145, 77)], r=2.6)
    info(m, (0, 72, 186), (-17, 78, 24), (6, -10, 26), (0, -66, -17))
    return m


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
    m.add(plate([(-74, 112), (-58, 141, 6), (118, 141, 6), (146, 108), (128, 106), (60, 112)], 15, 3, cs=2, mat='graphite', tag='bridge', holes=[[(-44, 117), (-36, 131), (106, 131), (122, 114), (64, 119)]], hc=1.6)); m.add(plate([(-50, 140.4), (-48, 142.4), (108, 142.4), (110, 140.4)], 4.4, .5, mat='amber', tag='line')); m.add(box(3.4, 12, 3, .5, at=(5.6, 130, -63), mat='amber', tag='dash'), mirror=True); m.add(plate([(-70, 120), (-66, 140), (-54, 140), (-54, 118)], 21, 2.4, mat='graphite2', tag='peep'))
    # --- fin foregrip under the shroud
    m.add(plate([(96, 44), (196, 46), (188, 28), (162, 0, 6), (136, -4, 6), (112, 18)], 25, 5, cs=2, mat='graphite', tag='fin')); grip(m, rake=12, y0=-56, y1=44); guard(m, 28, 92, 40, 46, 11); trigger(m, 44, 42)
    # --- magazine: two bends, lit window
    m.add(sweep([(0, 26, -128), (0, -10, -127), (0, -50, -118), (0, -92, -102)], [(-11, -20), (11, -20), (11, 20), (-11, 20)], up=(0, 0, 1), mat='gunmetal', tag='mag', share=True, smooth=20)); m.add(sweep([(0, -88, -103.6), (0, -101, -98)], [(-14, -24), (14, -24), (14, 24), (-14, 24)], up=(0, 0, 1), mat='honey', tag='magbase', share=True, smooth=20)); m.add(plate([(-154, 14), (-104, 14), (-102, 0), (-156, 0)], 32, 3, mat='graphite', tag='well'))
    m.add(tube((21, 98, 2), (32, 98, 2), 5.2, 10, mat='steel', tag='bolt')); m.add(box(7, 9, 22, 1.6, at=(29, 98, 6), mat='gunmetal', tag='bolt2')); m.add(lathe([(0, 0), (0, 7), (3, 7), (4, 5.6), (4, 0)], 12, axis='x', at=(19.5, 56, -20), rep=2, mat='steel', tag='pin'), mirror=True)
    # --- paint
    comb = dict(cell=10.4, wall=2.6, d=2.2, glow='#ff9a1f', fade=(206, 92), twinkle=True, inner=1.2, power=1.0)
    for sg in (1, -1):
        c, s_ = math.cos(math.radians(30)), math.sin(math.radians(30)); m.stamp('hex', on='shroud', dir=((41.5 * .75, hy + sg * 41.5 * .433, 0), (0, 0, -sg), (s_ * -sg, c, 0)) if False else ((31.1, hy + sg * 18, 0), (0, 0, -1), (-.5 * sg, .866, 0)), pts=[(-203, -17.5), (-90, -17.5), (-90, 17.5), (-203, 17.5)], **{**comb, 'fade': (-206, -92)})
    m.stamp('hex', on='shroud', dir='T', pts=[(-17.5, 90), (17.5, 90), (17.5, 203), (-17.5, 203)], **{k: v for k, v in comb.items() if k not in ('fade', 'glow')}); m.stamp('hex', on='shroud', dir='B', pts=[(-17.5, 90), (17.5, 90), (17.5, 203), (-17.5, 203)], **{k: v for k, v in comb.items() if k not in ('fade', 'glow')}) if False else None
    m.stamp('stripes', on='body', pts=[(-214, 14), (-164, 16), (-158, 78), (-200, 78), (-214, 74)], c1='#e2961b', period=26, rot=24, duty=.46, rough=.4); m.stamp('line', on='body', pts=[(-150, 16), (-150, 76), (-46, 84), (-36, 72), (60, 72)], w=1.7, d=.9); m.stamp('line', on='body', pts=[(-36, 72), (-36, 46)], w=1.7, d=.9)
    m.stamp('text', on='body', dir='L', s='HORNET', at=(-92, 58), h=17, font='anton', col='#e8b04a', sp=.06); m.stamp('text', on='body', dir='L', s='DO NOT SWAT', at=(-92, 42), h=6, font='anton', col='#c9ccd2', sp=.05)
    m.stamp('rect', on='body', dir='R', at=(-100, 60), w=52, h=20, r=3, d=2.4, col='#17191d', rough=.5, metal=.6, chips=0); m.stamp('rect', on='body', dir='R', at=(-100, 60), w=46, h=13, r=2, d=-1.8, col='#9298a2', rough=.28, metal=1); m.stamp('text', on='body', dir='R', s='NO. 7', at=(-10, 58), h=12, font='anton', col='#c9ccd2')
    m.stamp('rect', on='body', at=(14, 90), w=3, h=14, r=1.4, n=6, pitch=(7.4, 0), rot=18, d=1.5, mul=.3); m.stamp('poly', on='body', pts=diamond(-14, 58, 6), glow=CY, d=.4); m.stamp('screw', on='body', at=[(-142, 26), (-50, 46), (52, 58), (-210, 20)], r=3.6); m.stamp('screw', on='cheek', at=[(-196, 90), (-70, 97)], r=3.4); m.stamp('line', on='cheek', pts=[(-184, 88), (-172, 103), (-84, 108)], w=1.5, d=.8)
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
    for k in range(5):
        z = 136 + k * 17; rb += [(z, 25), (z + 2.5, 28.5), (z + 9.5, 28.5), (z + 12, 25)]
    rb += [(224, 25), (228, 21), (228, 0)]; m.add(lathe(rb, 12, at=(0, 26, 0), rep=2, smooth=42, mat='rubber', tag='pump', sx=1.0, sy=.92, phase=15)); m.add(sweep([(16, 27, 112), (16, 27, 226)], rrect(4, 9, 1, 1), mat='steel', tag='bar'), mirror=True)
    # --- the horn
    hp = [(276, 23), (278, 31), (290, 32.5), (296, 29), (304, 27), (334, 31), (366, 41), (394, 55), (412, 67), (420, 71.5), (428, 72.5), (431, 69.5), (428, 65), (412, 55), (384, 40), (352, 27), (322, 18), (316, 17), (300, 15), (300, 0)]
    m.add(lathe(hp, 20, at=(0, by, 0), rep=2, smooth=40, mats=['gunmetal'] * 4 + ['steel_h'] * 4 + ['red'] * 4 + ['horn_in'] * 4 + ['ember', 'horn_in', 'void'], tag='horn'))
    # --- stock: bent plate with a hole, pad, tape
    m.add(plate([(-108, 90), (-112, 40), (-148, 26), (-226, -22), (-240, -16), (-246, 56), (-238, 66), (-150, 78)], 26, 4, cs=2, mat='gunmetal', tag='stock', holes=[[(-142, 62), (-142, 44), (-218, 0), (-224, 50)]], hc=2)); m.add(plate([(-258, -26), (-262, -20), (-262, 62), (-254, 72), (-238, 70), (-232, -26)], 34, 5, cs=2, mat='rubber', tag='pad')); m.add(plate([(-112, 34), (-128, 38), (-128, 92), (-112, 96)], 40, 3, mat='gunmetal', tag='hinge'))
    grip(m, mat='wrap', rake=13, y0=-56, y1=34, w=31, d=50); m.add(plate([(-40, -52), (20, -52), (18, -63), (-42, -63)], 36, 4, mat='steel', tag='cap')); guard(m, 30, 90, 30, 32, 0, mat='gunmetal', w=13); trigger(m, 46, 32)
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
    m.stamp('fn', on='grip', dir='S', tol=-2, fn=tape(7.5, 24)); m.stamp('rect', on='pad', dir='K', at=(0, 22), w=24, h=3, r=1.2, n=8, pitch=(0, 10), d=1.6, mul=.5); m.stamp('text', on='stock', s='OI', at=(-134, 58), h=13, font='anton', col='#cfc6b2', dir='R', quiet=True); m.stamp('knurl', on='knob', dir='X', c=(78, 58), pts=[(26, -400), (37, -400), (37, 400), (26, 400)], pitch=24, rot=90, style='ribs', d=1.1, tol=.4)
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
        return zloft([(z - 13, inn(q, 3.5)), (z - 9, q), (z + 9, q), (z + 13, inn(q, 3.5)), (z + 13, inn(q, 13)), (z - 13, inn(q, 13))], loop=True, smooth=48, share=True, mats=lambda i, j: 'winding' if i < 3 else 'gunmetal', tag='coil')
    c0 = coil(0); zc = [196 + i * 66 for i in range(6)]; m.add(c0, T(0, 0, zc[0])); m.inst(c0, *[T(0, 0, z) for z in zc[1:]])
    hl = zloft([(z, inset(rrect(50, 70, 15, 2, 0, by), i)) for z, i in ((-3.2, 1.6), (-3.2, -1.6), (3.2, -1.6), (3.2, 1.6))], loop=True, smooth=30, share=True, mat='ice', tag='halo'); m.add(hl, T(0, 0, zc[0])); m.inst(hl, *[T(0, 0, z) for z in zc[1:]])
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
    m = Model('wpn_shunt'); by = 82
    # --- drum and collars
    m.add(lathe([(-118, 0), (-118, 30), (-112, 38), (-92, 44), (-84, 53), (-20, 53), (-14, 49), (-4, 49), (2, 53), (70, 53), (78, 46), (104, 46), (110, 52), (126, 52), (132, 46), (150, 40), (156, 30), (156, 0)], 20, at=(0, by, 0), rep=2, smooth=42, mats=['void', 'gunmetal', 'gunmetal', 'gunmetal', 'pearl', 'gunmetal', 'gunmetal', 'gunmetal', 'pearl', 'gunmetal', 'graphite', 'gunmetal', 'gunmetal', 'gunmetal', 'gunmetal', 'violet', 'gunmetal'], tag='drum'))
    # --- emitter rings on three struts
    def ring(z, r, w, d, tag, n, front='violet'):
        return lathe([(z - d, r - w * .5), (z - d, r + w * .2), (z - d * .5, r + w * .5), (z + d * .3, r + w * .5), (z + d, r + w * .22), (z + d, r - w * .22), (z + d * .3, r - w * .5), (z - d, r - w * .5)], n, at=(0, by, 0), rep=2, smooth=40, mats=['gunmetal', 'pearl', 'pearl', 'pearl', front, 'gunmetal', 'gunmetal'], tag=tag)
    m.add(ring(196, 73, 18, 11, 'ring3', 20)); m.add(ring(216, 49, 13, 9, 'ring2', 16)); m.add(ring(234, 28, 11, 8, 'ring1', 12)); st = plate([(128, by + 38), (128, by + 52), (186, by + 80), (204, by + 80), (206, by + 66), (222, by + 54), (226, by + 42), (240, by + 32), (242, by + 22), (228, by + 22), (212, by + 40), (190, by + 60)], 11, 2.2, mat='graphite', tag='strut'); m.add(st); m.inst(st, R('z', 120, (0, by, 0)), R('z', -120, (0, by, 0)))
    m.add(lathe([(150, 12), (196, 9), (206, 14), (216, 15), (226, 10), (229, 0)], 12, at=(0, by, 0), rep=2, smooth=62, mats=['steel', 'steel', 'violet', 'violet', 'violet'], tag='core'))
    # --- dampers: rods, bellows, clevises
    dp = [(-70, 0), (-70, 11), (-40, 11), (-40, 7)] ; bel = [(-40, 8)]
    for k in range(4):
        bel += [(-34 + k * 14, 14), (-27 + k * 14, 9.5)]
    m.add(lathe([(-84, 0), (-84, 11), (-80, 12.5), (-44, 12.5), (-41, 10)] + bel + [(22, 6), (98, 6)], 8, at=(64, by, 0), rep=2, smooth=40, mats=['gunmetal'] * 5 + ['rubber'] * (len(bel) - 1) + ['rubber', 'chrome'], tag='damper'), mirror=True); m.add(box(26, 20, 16, 3, at=(56, by, 104), mat='gunmetal', tag='clevis'), mirror=True); m.add(box(26, 22, 18, 3, at=(56, by, -78), mat='gunmetal', tag='clevis2'), mirror=True)
    # --- spine, carry handle, sight
    m.add(plate([(-96, 124), (-90, 142), (100, 142), (112, 126), (112, 118), (-96, 118)], 24, 4, cs=2, mat='graphite', tag='spine')); m.add(plate([(-64, 140), (-46, 176, 7), (48, 176, 7), (70, 140), (54, 140), (40, 162), (-34, 162), (-46, 140)], 18, 4, cs=2, mat='graphite2', tag='handle')); m.add(box(23, 15, 62, 5, at=(0, 169, 0), axis='z', mat='rubber', tag='wrap')); m.add(box(5, 2, 70, .5, at=(0, 142.6, -58) if False else (0, 143, 84), axis='y', mat='violet', tag='line')) if False else None; m.add(plate([(72, 141.6), (74, 143.6), (104, 143.6), (108, 136), (106, 134)], 5, .5, mat='violet', tag='line')); m.add(plate([(-90, 141.6), (-88, 143.6), (-68, 143.6), (-66, 141.6)], 5, .5, mat='violet', tag='line2'))
    # --- lower: chassis, grip, foregrip, cells
    m.add(plate([(-104, 34), (-108, 52), (118, 52), (118, 30), (104, 18), (60, 14), (40, 26), (-40, 26)], 40, 5, cs=2, share=False, mat='graphite2', tag='chassis')); grip(m, rake=12, y0=-58, y1=30, w=31, d=50); guard(m, 30, 84, 26, 24, -4, w=13); trigger(m, 46, 28); m.add(plate([(84, 22), (118, 22), (112, -50, 6), (88, -52, 6), (80, -20)], 30, 6, cs=2, mat='rubber', tag='fore')); ce = lathe([(0, 0), (0, 9.4), (3, 10.6), (34, 10.6), (37, 9.4), (37, 0)], 10, rep=2, smooth=45, mats=['gunmetal', 'gunmetal', 'violet_d', 'gunmetal', 'gunmetal'], tag='cell'); m.add(ce, T(0, 24, -98)); m.inst(ce, T(0, 24, -58) if False else T(0, 2, -98) if False else T(21, 40, -99) if False else T(0, 24, -60)); m.add(plate([(-120, 40), (-126, 48), (-126, 118), (-118, 126), (-104, 122), (-104, 38)], 52, 6, cs=2, mat='rubber', tag='pad', holes=[[(-119, 74), (-111, 74), (-111, 90), (-119, 90)]] if False else []))
    # --- paint
    m.stamp('fn', on='drum', dir='Z', c=(0, by), tol=.4, fn=drum_marks(by)); m.stamp('text', on='chassis', dir='L', s='SHUNT', at=(4, 39.6), h=14, font='anton', col='#e8eaec', sp=.1); m.stamp('text', on='chassis', dir='L', s='MOVES FURNITURE', at=(74, 38), h=6, font='anton', col='#c9ccd2', sp=.04); m.stamp('text', on='chassis', dir='R', s='MOVES PEOPLE', at=(20, 39), h=9, font='anton', col='#c9ccd2', sp=.06); m.stamp('poly', on='chassis', pts=diamond(-84, 43, 6), glow=CY, d=.4); m.stamp('screw', on='chassis', at=[(-58, 40), (106, 40), (-36, 32)], r=3.6)
    m.stamp('screw', on='clevis*', at=[(104, by), (-78, by)], r=5, slot='slot'); m.stamp('stripes', on='ring3', dir='Z', c=(0, by), z=(180, 200), c1='#24262c', period=30, rot=90, tol=.6, chips=1) if False else None; m.stamp('knurl', on='wrap', dir='S', pitch=5, d=1.0, style='dots', pts=[(-29, 163), (29, 163), (29, 175), (-29, 175)]); m.stamp('rect', on='fore', at=(98, -14), w=26, h=3.4, r=1.6, n=6, pitch=(0, 9), rot=-6, d=1.6, mul=.45); m.stamp('knurl', on='grip', pts=[(-17, -48), (1, -48), (14, 14), (-3, 14)], pitch=4.4, d=.9, rough=.72, tol=.55); m.stamp('rect', on='pad', dir='K', at=(0, 82), w=34, h=3.4, r=1.4, n=7, pitch=(0, 10), d=1.8, mul=.5); m.stamp('line', on='spine', pts=[(-90, 130), (106, 130)], w=1.5, d=.8); m.stamp('screw', on='strut', at=[(136, by + 48)], r=3, quiet=True)
    info(m, (0, by, 246), (-40, 60, -60), (0, -14, 98), (0, 24, -78)); return m


def drum_marks(by):
    """Pearl shells: seams, hazard ticks, a pressure window that glows."""
    def f(t, a, b):
        from armkit.paint import edge_aa, ss
        shell = (t.metal < .5) & (t.emis < .1) & (np.hypot(t.Q[:, 0], t.Q[:, 1] - by) > 50)
        for a0 in (-60, 60):
            k = np.abs(((b - a0 + 180) % 360) - 180) * np.pi / 180 * 53; m = edge_aa(k - .9, t.w) * shell; t.col *= (1 - .6 * m)[:, None]; t.h -= .9 * m
        for z0, z1 in ((-78, -26), (8, 64)):
            m = edge_aa(np.maximum(np.maximum(z0 - a, a - z1), np.abs(np.abs(b) - 0) * np.pi / 180 * 53 - 5.4), t.w) * shell; t.mix(m, col='#0c0a16', rough=.15); g = edge_aa(np.maximum(np.maximum(z0 + 3 - a, a - z1 + 3), np.abs(b) * np.pi / 180 * 53 - 3), t.w) * shell; t.mix(g, col='#8f6bff', emis=.8)
        tick = edge_aa(np.maximum(np.abs((b % 12) - 6) * np.pi / 180 * 53 - 1.6, np.abs(a - 58) - 4), t.w) * shell; t.mix(tick * (1 - t.chip), col='#3a3e47')
    return f


HERO = [twins, hornet, loudhailer, longshot, shunt]
