"""What the other side carries: blunt, dark, bought by the pallet. Lights are neutral white so a faction colour can tint them.
Units mm, origin at the centre of the grip, +Z barrel, +Y up, +X left."""
import math
import numpy as np
from armkit.geo import *
from guns_hero import grip, guard, trigger, info, tape

LED = '#ffe6d2'


def sticker(m, on, d, z, y, w, h, head, seed, body='#e4e2da', ink='#15161a'):
    """Stores label: one word and a barcode, slightly crooked, scuffed with the paint under it."""
    r = np.random.RandomState(seed); a = (r.rand() - .5) * 5; k = dict(on=on, dir=d, chips=.8); m.stamp('rect', at=(z, y), w=w, h=h, r=1, rot=a, col=body, rough=.45, metal=0, d=-.15, **k)
    m.stamp('text', s=head, at=(z, y + h * .20), h=h * .40, rot=a, font='anton', col=ink, **k); sg = 1 if d == 'R' else -1; x = -w * .40
    while x < w * .40:
        b = .7 + r.rand() * 1.5; m.stamp('rect', at=(z + sg * (x + b / 2) * math.cos(math.radians(a)), y - h * .24 + sg * x * math.sin(math.radians(a))), w=b, h=h * .30, rot=a, col=ink, quiet=True, **k); x += b + .9 + r.rand() * 1.4


def tone(m, on, pts, col='#343942', d='S'):
    """Second colour on a painted body, masked off along a line."""
    m.stamp('poly', on=on, dir=d, pts=pts, col=col, chips=1, rough=.46)


def enemy_pistol():
    m = Model('wpn_enemy_pistol'); by = 74
    m.add(plate([(-56, 56), (-61, 82), (-50, 95), (108, 95), (136, 84), (138, 62), (126, 55)], 31, 4.5, cs=2, share=True, mat='dark', tag='slide')); m.add(plate([(-52, 58), (-46, 40), (24, 38), (34, 46), (112, 47), (124, 56), (122, 61)], 26, 3, mat='black', tag='frame')); m.add(plate([(58, 48), (116, 49), (120, 43), (112, 27), (72, 25)], 25, 3.5, mat='dark', tag='lug')); m.add(box(13, 9, 3, .8, at=(0, 38, 117), axis='z', mat='foe', tag='led'))
    m.add(plate([(-44, 93), (-40, 98), (94, 98), (100, 93)], 11, 1.4, mat='black', tag='rib')); m.add(box(20, 7, 9, 1.4, at=(0, 98.5, -46), mat='black', tag='rear')); m.add(box(5, 8, 10, 1.2, at=(0, 99.5, 92), mat='black', tag='front'))
    m.add(lathe([(130, 12), (141, 12), (143, 10.4), (143, 6.4), (128, 6), (128, 0)], 12, at=(0, by, 0), rep=2, mats=['steel', 'steel', 'steel', 'void', 'void'], tag='muzzle')); m.add(plate([(-62, 66), (-74, 78), (-72, 86), (-58, 84)], 9, 1.6, mat='steel', tag='hammer'))
    grip(m, rake=11, y0=-54, y1=44, mat='black', w=30, d=50); m.add(plate([(-34, -50), (16, -50), (17, -62), (-37, -62)], 28, 3, mat='dark', tag='base')); guard(m, 30, 80, 40, 46, 12, mat='black'); trigger(m, 44, 42); m.add(tube((12, 52, -30), (15.5, 52, -30), 6, 10, mat='steel', tag='pin')); m.add(tube((-12, 52, -30), (-15.5, 52, -30), 6, 10, mat='steel', tag='pin2'))
    m.stamp('rect', on='slide', at=(-36, 76), w=3.4, h=26, r=1.4, n=4, pitch=(7.4, 0), rot=-10, d=1.8, mul=.3); m.stamp('rect', on='slide', at=(92, 78), w=3.4, h=20, r=1.4, n=3, pitch=(7.4, 0), rot=-10, d=1.8, mul=.3); m.stamp('rect', on='slide', at=(32, 82), w=44, h=13, r=2, d=2.2, col='#0e0f12', rough=.5); m.stamp('rect', on='slide', at=(32, 81), w=39, h=8, r=1.5, d=-1.4, col='#9298a2', rough=.3, metal=1); tone(m, 'slide', [(-64, 50), (-64, 66), (56, 66), (68, 60), (142, 68), (142, 50)]); m.stamp('line', on='slide', pts=[(-58, 66), (56, 66), (68, 60), (138, 68)], w=1.6, d=.9)
    m.stamp('rect', on='slide', at=(4, 60.4), w=20, h=5.4, r=1, col='#b9bcc2', rough=.5, metal=0, chips=1, quiet=True); m.stamp('knurl', on='grip', pts=[(-17, -44), (1, -44), (14, 26), (-5, 26)], pitch=5, d=1.0, style='dots', tol=.5); m.stamp('screw', on='lug', at=[(82, 38), (104, 38)], r=3.2, slot='plus'); m.stamp('screw', on='grip', at=[(4, -26), (0, 14)], r=3.4, slot='slot', tol=.5); info(m, (0, by, 145), (-16, 82, 32), (4, -12, 26), (0, -56, -10)); return m


def enemy_smg():
    m = Model('wpn_enemy_smg'); by = 74
    m.add(plate([(-118, 48), (-126, 58), (-126, 96, 5), (-116, 106, 5), (112, 106), (122, 96), (122, 46), (96, 40), (-52, 40)], 42, 5.5, cs=2, share=False, mat='dark', tag='body')); m.add(plate([(-104, 104), (-98, 112), (96, 112), (104, 104)], 24, 3, mat='black', tag='deck'))
    # perforated jacket: real holes, so light comes through it
    sl = [[(z, 60), (z + 9, 60), (z + 15, 88), (z + 6, 88)] for z in (130, 151, 172, 193)]; m.add(plate([(118, 50), (118, 98), (212, 98), (222, 92), (222, 56), (212, 50)], 35, 4, mat='gunmetal', tag='jacket', holes=sl, hc=1.4)); m.add(lathe([(118, 8.5), (240, 8.5)], 10, at=(0, by, 0), rep=2, mat='steel', tag='barrel'))
    m.add(plate([(218, 57), (240, 57), (249, 64), (249, 84), (240, 91), (218, 91)], 31, 4, mat='dark', tag='brake')); m.add(lathe([(240, 11), (252, 11), (253.5, 9.4), (253.5, 6), (238, 5.4), (238, 0)], 12, at=(0, by, 0), rep=2, mats=['steel', 'steel', 'steel', 'void', 'void'], tag='muzzle')); m.add(box(7, 5, 3, .8, at=(10, 58.5, 222.5), axis='z', mat='foe', tag='led'), mirror=True)
    # magazine well and long raked magazine in front of the guard
    m.add(plate([(60, 44), (110, 44), (116, 0), (106, -8), (72, -8)], 35, 4, mat='black', tag='well')); m.add(plate([(76, 2), (108, 2), (124, -92), (92, -98)], 23, 2.4, mat='gunmetal', tag='mag')); m.add(plate([(88, -88), (128, -82), (128, -98), (88, -106)], 29, 3, mat='black', tag='magbase'))
    # wire stock and grip
    st = sweep([(17, 92, -112), (17, 92, -214), (17, 80, -226), (17, 6, -226)], (4.6, 6), mat='steel', tag='wire', smooth=62, up=(1, 0, 0)); m.add(st, mirror=True); m.add(box(46, 18, 12, 3, at=(0, 84, -228), mat='rubber', tag='pad')); m.add(box(46, 18, 12, 3, at=(0, 14, -228), mat='rubber', tag='pad2')); m.add(box(48, 16, 26, 3.4, at=(0, 91, -112), mat='gunmetal', tag='hinge'))
    grip(m, rake=12, y0=-56, y1=44, mat='black', w=30); guard(m, 30, 74, 40, 42, 12, mat='black'); trigger(m, 44, 42); m.add(plate([(94, 110), (100, 124), (112, 124), (118, 104)], 9, 2, mat='black', tag='post')); m.add(box(24, 12, 12, 2, at=(0, 116, -88), mat='black', tag='rear')); m.add(tube((20, 92, 62), (36, 92, 62), 5.6, 10, mat='steel', tag='bolt')); m.add(lathe([(0, 0), (0, 7), (3, 7), (4, 5.6), (4, 0)], 10, axis='x', at=(20.4, 54, -22), rep=2, mat='steel', tag='pin'), mirror=True)
    m.stamp('rect', on='body', dir='R', at=(24, 80), w=60, h=20, r=3, d=2.6, col='#0e0f12', rough=.5); m.stamp('rect', on='body', dir='R', at=(24, 79), w=54, h=12, r=2, d=-1.8, col='#9298a2', rough=.3, metal=1); m.stamp('rect', on='body', dir='L', at=(52, 92), w=88, h=5, r=2.5, d=2.4, col='#0e0f12'); m.stamp('text', on='body', dir='L', s='MODEL 9', at=(-54, 80), h=14, font='anton', col='#b9bcc2', chips=1); m.stamp('text', on='body', dir='L', s='THIS SIDE OUT', at=(-54, 67), h=5.4, font='anton', col='#b9bcc2', chips=1)
    tone(m, 'body', [(-130, 30), (-130, 58), (-40, 58), (-28, 50), (130, 50), (130, 30)]); tone(m, 'body', [(-130, 58), (-96, 58), (-78, 110), (-130, 110)], '#8a3a22', 'L'); sticker(m, 'body', 'R', -48, 78, 34, 17, 'STORES', 3)
    m.stamp('line', on='body', pts=[(-122, 58), (-40, 58), (-28, 50), (120, 50)], w=1.8, d=1); m.stamp('screw', on='body', at=[(-108, 100), (108, 100), (-106, 52), (104, 54)], r=3.8, slot='plus'); m.stamp('rect', on='body', at=(-88, 78) , w=3.4, h=26, r=1.5, n=5, pitch=(8, 0), d=2, mul=.3, dir='R'); m.stamp('rect', on='mag', at=(100, -40), w=4, h=9, r=2, n=4, pitch=(3.4, -17), rot=-10, d=1.6, mul=.2); m.stamp('knurl', on='grip', pts=[(-17, -46), (1, -46), (15, 24), (-4, 24)], pitch=5, d=1.0, style='dots', tol=.5); m.stamp('knurl', on='well', pts=[(66, 36), (106, 36), (110, 4), (74, 0)], pitch=6, style='ribs', d=1.2, rot=0); m.stamp('stripes', on='brake', dir='F', c1='#c9a21c', c2='#15161a', period=9, chips=1, tol=.8, quiet=True) if False else None
    m.stamp('rect', on='deck', dir='T', at=(0, 0), w=14, h=5, r=2, n=11, pitch=(0, 15), d=2, mul=.35); info(m, (0, by, 255), (-22, 80, 24), (2, -6, 92), (0, -44, 100)); return m


def enemy_shotgun():
    m = Model('wpn_enemy_shotgun'); by = 70
    m.add(plate([(-104, 34), (-116, 50), (-116, 96, 6), (-102, 110, 6), (92, 110), (112, 98), (112, 40), (84, 28), (-60, 28)], 50, 6.5, cs=2, share=False, mat='dark', tag='body'))
    # over-and-under barrels in a clamp frame, toothed muzzle
    for y, t in ((88, 'bar1'), (54, 'bar2')):
        b_ = lathe([(108, 15), (424, 15), (426, 17.4), (446, 17.4), (448, 15.6), (448, 11.4), (430, 11), (430, 0)], 14, at=(0, y, 0), rep=2, smooth=45, mats=['gunmetal', 'steel', 'steel', 'steel', 'steel', 'void', 'void'], tag=t); m.add(b_)
    for z in (150, 392):
        m.add(plate([(z - 9, 36), (z - 9, 104), (z - 5, 110), (z + 7, 110), (z + 11, 104), (z + 11, 36), (z + 7, 32), (z - 5, 32)], 41, 4, mat='dark', tag=f'clamp{z}'))
    m.add(plate([(116, 100), (120, 113), (380, 113), (386, 100)], 17, 1.6, mat='black', tag='rib', holes=[[(z, 104), (z + 24, 104), (z + 24, 109.5), (z, 109.5)] for z in (134, 176, 218, 260, 302, 344)], hc=.6)); tooth = plate([(440, 0), (456, 2), (462, 6), (456, 10), (440, 11)], 8, 1.6, mat='steel', tag='tooth').move(0, -5.5, 0)
    k = 0
    for y in (88, 54):
        for a in (30, 90, 150, 210, 270, 330):
            M = T(0, y, 0) @ R('z', a) @ T(0, 15.6, 0) @ R('y', 0); (m.add if k == 0 else lambda p, q: m.inst(p, q))(tooth, M); k += 1
    # revolving drum with six visible chambers
    m.add(lathe([(52, 0), (52, 30), (56, 40), (62, 43), (112, 43), (118, 40), (121, 30), (121, 0)], 18, at=(0, 4, 0), rep=2, smooth=42, mats=['gunmetal'] * 7, tag='drum')); m.add(lathe([(121, 9), (129, 8), (130, 0)], 10, at=(0, 4, 0), rep=2, mat='steel', tag='axle')); m.add(plate([(46, 34), (128, 34), (128, 24), (46, 24)], 34, 3, mat='dark', tag='yoke'))
    # pump, stock, grip
    pr = [(206, 0), (206, 20), (210, 24)]
    for q in range(4):
        z = 216 + q * 24; pr += [(z, 24), (z + 3, 27.5), (z + 15, 27.5), (z + 18, 24)]
    pr += [(314, 24), (318, 19), (318, 0)]; m.add(lathe(pr, 10, at=(0, 52, 0), rep=2, phase=18, smooth=42, mat='black', tag='pump', sx=1.0, sy=1.0))
    m.add(plate([(-108, 100), (-112, 44), (-150, 30), (-238, -8), (-248, 2), (-248, 84), (-238, 92), (-160, 96)], 36, 7, cs=2, mat='black', tag='stock')); m.add(plate([(-246, -14), (-262, -12), (-266, 0), (-266, 82), (-258, 96), (-244, 94)], 40, 5, cs=2, mat='rubber', tag='pad')); grip(m, rake=13, y0=-58, y1=38, mat='black', w=31, d=51); guard(m, 28, 58 + 20, 32, 34, 4, mat='dark', w=13) if False else m.add(sweep([(0, 34, 26), (0, 8, 22), (0, 2, 30), (0, 2, 46), (0, 14, 56), (0, 34, 58)], rrect(13, 5.6, 1.6, 1), mat='dark', tag='guard', share=True, smooth=35, up=(0, 0, 1))); trigger(m, 36, 32); m.add(box(12, 9, 4, 1, at=(0, 71, 394.6 + 8), axis='z', mat='foe', tag='led'))
    m.stamp('rect', on='body', dir='R', at=(20, 84), w=72, h=24, r=3, d=2.8, col='#0e0f12', rough=.5); m.stamp('rect', on='body', dir='R', at=(20, 83), w=66, h=15, r=2, d=-2, col='#9298a2', rough=.3, metal=1); m.stamp('text', on='body', dir='L', s='MIND THE GAP', at=(-6, 82), h=15, font='anton', col='#b9bcc2', chips=1); m.stamp('text', on='body', dir='L', s='THEN MAKE ONE', at=(-6, 66), h=7, font='anton', col='#b9bcc2', chips=1)
    tone(m, 'body', [(-120, 20), (-120, 54), (-30, 54), (-18, 44), (116, 44), (116, 20)]); sticker(m, 'body', 'R', -66, 82, 36, 18, 'NOT TOYS', 5); m.stamp('stripes', on='body', pts=[(84, 45), (110, 45), (110, 106), (84, 106)], c1='#c9a21c', c2='#1b1d22', period=15, rot=38, chips=1)
    m.stamp('line', on='body', pts=[(-112, 54), (-30, 54), (-18, 44), (110, 44)], w=1.8, d=1); m.stamp('screw', on='body', at=[(-102, 100), (96, 100), (-100, 44), (98, 48)], r=4.2, slot='slot'); m.stamp('circle', on='drum', dir='F', at=[(28 * math.cos(a), 4 + 28 * math.sin(a)) for a in np.arange(6) * math.pi / 3], r=9.5, d=3, mul=.15); m.stamp('circle', on='drum', dir='F', at=[(28 * math.cos(a), 4 + 28 * math.sin(a)) for a in np.arange(6) * math.pi / 3], r=6.6, d=-1.6, col='#b98b45', metal=1, rough=.3)
    m.stamp('fn', on='drum', dir='Z', c=(0, 4), tol=.6, fn=flutes(6, 87, 20, 8.5, 43)); m.stamp('line', on='stock', pts=[(-150, 84), (-236, 80)], w=1.8, d=1); m.stamp('line', on='stock', pts=[(-150, 44), (-236, 10)], w=1.8, d=1); m.stamp('knurl', on='grip', pts=[(-18, -48), (1, -48), (15, 20), (-4, 20)], pitch=5, d=1.0, style='dots', tol=.5); m.stamp('screw', on='clamp*', at=[(151, 71), (393, 71)], r=5, slot='hex'); m.stamp('rect', on='pad', dir='K', at=(0, 40), w=26, h=3.4, r=1.4, n=9, pitch=(0, 10), d=1.8, mul=.5); m.stamp('grad', on='bar*', dir='S', tol=-2, f=(330, 460), col='#5a4660', a=.5, noise=.3, nf=60); info(m, (0, by, 464), (-26, 84, 20), (0, 28, 262), (0, 4, 88)); return m


def flutes(n, z, hz, w, r):
    def f(t, a, b):
        from armkit.paint import edge_aa
        k = np.abs(((b + 180 / n * 0 + 180) % (360 / n)) - 180 / n) * np.pi / 180 * r; d = np.hypot(np.maximum(np.abs(a - z) - hz, 0), k) - w; m = edge_aa(d, t.w, 1.2); t.h -= 4 * m * np.clip(1 - (k / w) ** 2, 0, 1); t.occ *= 1 - .45 * m; t.col *= (1 - .35 * m)[:, None]
    return f


def enemy_rifle():
    m = Model('wpn_enemy_rifle'); by = 68
    m.add(plate([(-88, 36), (-98, 58), (-90, 98, 5), (92, 104), (136, 94), (150, 82), (150, 46), (120, 32), (-44, 30)], 40, 6, cs=2, share=False, mat='dark', tag='body')); m.add(plate([(146, 44), (146, 92), (330, 84), (338, 78), (338, 54), (330, 48)], 33, 6, cs=2, mat='black', tag='fore', holes=[[(z, 60), (z + 20, 60), (z + 26, 74), (z + 6, 74)] for z in (170, 208, 246, 284)], hc=1.6)); m.add(lathe([(140, 11), (420, 10), (560, 9)], 10, at=(0, by, 0), rep=2, mat='steel', tag='barrel'))
    m.add(plate([(548, 48), (544, 54), (544, 82), (548, 88), (690, 88), (700, 80), (700, 56), (690, 48)], 38, 6, cs=2, mat='dark', tag='can', holes=[[(z, 58), (z + 8, 58), (z + 13, 78), (z + 5, 78)] for z in (572, 594, 616, 638, 660)], hc=1.4)); m.add(lathe([(694, 12), (706, 12), (708, 10), (708, 6.4), (690, 6), (690, 0)], 12, at=(0, by, 0), rep=2, mats=['steel', 'steel', 'steel', 'void', 'void'], tag='muzzle'))
    m.add(plate([(-86, 96), (-292, 92), (-304, 82), (-304, -16), (-290, -24), (-250, -8), (-176, 28), (-86, 34)], 30, 6, cs=2, mat='black', tag='stock', holes=[[(-150, 66), (-146, 48), (-206, 30), (-262, 8), (-272, 14), (-272, 60)]], hc=2)); m.add(plate([(-262, 88), (-256, 108, 5), (-124, 112, 5), (-112, 94)], 32, 5, cs=2, mat='rubber', tag='cheek')); m.add(plate([(-300, -30), (-318, -28), (-322, -14), (-322, 84), (-314, 98), (-298, 96)], 36, 5, cs=2, mat='rubber', tag='butt'))
    grip(m, rake=15, y0=-58, y1=40, mat='black', w=30); guard(m, 30, 80, 36, 36, 6, mat='dark'); trigger(m, 44, 38); m.add(plate([(84, 34), (138, 36), (142, -30), (92, -36)], 25, 3, mat='gunmetal', tag='mag')); m.add(plate([(88, -28), (146, -22), (146, -34), (88, -42)], 30, 3, mat='black', tag='magbase'))
    q = lambda r, y: ngon(8, r, 22.5, cy=y); m.add(zloft([(-78, q(17, 138)), (-74, q(20, 138)), (-34, q(20, 138)), (-20, q(16, 138)), (52, q(16, 138)), (74, q(25, 138)), (128, q(26, 138)), (132, q(24, 138)), (132, q(21, 138)), (112, q(19, 138))], smooth=30, share=True, mat='black', tag='scope', cap_mat='lens_r'))
    for z in (-6, 40):
        a = plate([(z - 11, 98), (z - 8, 128), (z + 8, 128), (z + 11, 98)], 22, 2.4, mat='gunmetal', tag=f'mount{z}'); m.add(a)
    m.add(tube((0, 152, 14), (0, 166, 14), 9, 10, mat='gunmetal', tag='turret')); m.add(box(9, 5, 3, .8, at=(0, 118, 133), axis='z', mat='foe', tag='led')); m.add(box(14, 16, 26, 2.4, at=(0, 116, 118), mat='gunmetal', tag='pod')); lg = sweep([(12, 46, 326), (17, 40, 316), (19, 40, 160)], (4.6, 6), mat='steel', tag='leg', smooth=62); m.add(lg, mirror=True); m.add(tube((20, 88, -20), (40, 82, -20), 4.4, 8, mat='steel', tag='bolt')); m.add(tube((38, 82.6, -20), (50, 79, -20), 7.4, 10, mat='black', tag='knob'))
    m.stamp('rect', on='body', dir='R', at=(-18, 80), w=66, h=19, r=3, d=2.6, col='#0e0f12', rough=.5); m.stamp('rect', on='body', dir='R', at=(-18, 79), w=60, h=12, r=2, d=-1.8, col='#9298a2', rough=.3, metal=1); m.stamp('text', on='body', dir='L', s='LONG WALK', at=(0, 82), h=13, font='anton', col='#b9bcc2', chips=1); m.stamp('text', on='body', dir='L', s='DO NOT LICK THE LENS', at=(0, 69), h=5.4, font='anton', col='#b9bcc2', chips=1); tone(m, 'body', [(-104, 20), (-104, 56), (-30, 56), (-18, 46), (154, 50), (154, 20)]); tone(m, 'body', [(92, 50), (110, 50), (120, 106), (102, 106)], '#b8351f'); sticker(m, 'body', 'R', 60, 80, 30, 15, 'LONG', 7); m.stamp('line', on='body', pts=[(-94, 56), (-30, 56), (-18, 46), (146, 50)], w=1.8, d=1); m.stamp('screw', on='body', at=[(-78, 46), (128, 40), (-78, 90)], r=3.8, slot='plus')
    m.stamp('rect', on='mag', at=(114, 0), w=36, h=3.6, r=1.6, n=4, pitch=(0, 11), rot=2, d=1.6, mul=.3); m.stamp('knurl', on='grip', pts=[(-19, -48), (-1, -48), (17, 22), (-2, 22)], pitch=5, d=1.0, style='dots', tol=.5); m.stamp('rect', on='butt', dir='K', at=(0, 34), w=26, h=3.4, r=1.4, n=10, pitch=(0, 10), d=1.8, mul=.5, tol=.5); m.stamp('grad', on=['barrel', 'can'], dir='S', tol=-2, f=(500, 720), col='#4e4058', a=.45, noise=.3, nf=60); m.stamp('stripes', on='can', pts=[(676, 46), (688, 46), (688, 90), (676, 90)], c1='#b8351f', period=60, duty=1, chips=1); info(m, (0, by, 710), (-22, 80, -16), (0, 46, 240), (0, -4, 114)); return m


def enemy_cannon():
    """Carried at the hip by somebody very large: three barrels in a cage, a drum on the left, a fire in the middle."""
    m = Model('wpn_enemy_cannon'); by = 92
    m.add(plate([(-196, 46), (-208, 62), (-208, 126, 8), (-190, 144, 8), (120, 148), (148, 132), (148, 52), (120, 36), (-60, 34)], 78, 10, cs=2, share=False, mat='dark', tag='body')); m.add(plate([(136, 30), (136, 154), (168, 154), (180, 142), (180, 42), (168, 30)], 92, 8, cs=2, mat='gunmetal', tag='bulk'))
    # three barrels and the cage rings
    bl = lathe([(176, 15), (560, 15), (562, 19), (612, 19), (616, 16.6), (616, 11.6), (590, 11), (590, 0)], 12, rep=2, smooth=45, mats=['gunmetal', 'steel', 'steel', 'steel', 'steel', 'void', 'void'], tag='barrel'); Bm = [T(0, by, 0) @ R('z', a) @ T(0, 25, 0) for a in (0, 120, 240)]; m.add(bl, Bm[0]); m.inst(bl, *Bm[1:])
    cage = lathe([(-11, 38), (-9, 47), (-5, 50), (5, 50), (9, 47), (11, 38), (11, 0)], 18, rep=2, smooth=45, mats=['dark'] * 6 + ['gunmetal'], tag='cage'); cage.F.append(cage.F[0]) if False else None; m.add(cage, T(0, by, 330)); m.inst(cage, T(0, by, 548)); m.add(lathe([(176, 50), (180, 52), (236, 52), (244, 46), (244, 0)], 18, at=(0, by, 0), rep=2, smooth=45, mats=['black', 'black', 'black', 'gunmetal'], tag='sleeve')); rod = tube((0, by + 46, 240), (0, by + 46, 548), 4.6, 6, mat='steel', tag='rod'); m.add(rod); m.inst(rod, R('z', 120, (0, by, 0)), R('z', 240, (0, by, 0))) if False else None; m.add(lathe([(616, 4.6), (621, 4.6), (622.5, 0)], 8, at=(0, by, 0), rep=2, mat='foe', tag='led')); m.add(tube((0, by, 240), (0, by, 618), 7.4, 8, mat='dark', tag='spine'))
    # ammunition drum on the left, feed cover, belt links
    m.add(lathe([(38, 0), (38, 58), (43, 66), (50, 70), (98, 70), (106, 64), (110, 50), (106, 44), (106, 18), (112, 14), (112, 0)], 20, axis='x', at=(0, 60, -62), rep=2, smooth=42, mats=['black', 'gunmetal', 'gunmetal', 'gunmetal', 'gunmetal', 'gunmetal', 'dark', 'dark', 'steel', 'steel'], tag='drum')); m.add(plate([(-92, 118), (-92, 152), (-80, 160), (-20, 160), (-8, 148), (-8, 118)], (-20, 78), 7, cs=2, mat='dark', tag='feed', share=False))
    # carry handle, foregrip, grip
    m.add(plate([(-40, 146), (-20, 200, 9), (112, 200, 9), (132, 146), (112, 146), (98, 184), (-6, 184), (-20, 146)], 21, 5, cs=2, mat='gunmetal', tag='handle')); m.add(box(27, 19, 88, 6, at=(0, 192, 46), axis='z', mat='rubber', tag='wrap')); m.add(plate([(-60, 40), (-52, 22), (52, 22), (76, 40)], 44, 5, mat='black', tag='keel')); grip(m, rake=10, y0=-62, y1=30, mat='black', w=33, d=53); guard(m, 32, 92, 26, 28, -8, mat='gunmetal', w=15); trigger(m, 48, 26); m.add(plate([(-204, 40), (-226, 44), (-234, 56), (-234, 130), (-224, 146), (-204, 142)], 66, 8, cs=2, mat='rubber', tag='pad'))
    # vents over the furnace
    m.stamp('rect', on='body', dir='R', at=(20, 96), w=8, h=52, r=3, n=9, pitch=(15, 0), rot=16, d=4, mul=.12); m.stamp('rect', on='body', dir='R', at=(20, 96), w=3.4, h=46, r=1.7, n=9, pitch=(15, 0), rot=16, glow='#ff5a1c', power=.7, d=0); m.stamp('rect', on='body', dir='L', at=(84, 100), w=7, h=44, r=3, n=5, pitch=(14, 0), rot=16, d=4, mul=.12); m.stamp('rect', on='body', dir='L', at=(84, 100), w=3, h=38, r=1.5, n=5, pitch=(14, 0), rot=16, glow='#ff5a1c', power=.7, d=0); m.stamp('rect', on='sleeve', dir='Z', c=(0, by), at=(210, 0), w=40, h=9, r=4, n=9, pitch=(0, 40), d=3, mul=.15, tol=.5); m.stamp('text', on='body', dir='R', s='COMPLAINTS DEPT.', at=(-126, 110), h=15, font='anton', col='#b9bcc2', chips=1); m.stamp('text', on='body', dir='R', s='QUEUE HERE', at=(-126, 90), h=11, font='anton', col='#b9bcc2', chips=1)
    m.stamp('circle', on='drum', dir='L', at=(-62, 60), r=56, ring=3, d=2, mul=.4); m.stamp('text', on='drum', dir='L', s='500', at=(-62, 83), h=17, font='anton', col='#b9bcc2', chips=1); m.stamp('text', on='drum', dir='L', s='OR SO', at=(-62, 34), h=9, font='anton', col='#b9bcc2', chips=1); m.stamp('screw', on='drum', dir='L', at=[(-62 + 36 * math.cos(a), 60 + 36 * math.sin(a)) for a in (0, math.pi)], r=4.4); m.stamp('fn', on='drum', dir='X', c=(60, -62), tol=.6, fn=flutes(12, 74, 16, 6, 70)); m.stamp('stripes', on='bulk', dir='S', pts=[(138, 34), (178, 34), (178, 48), (138, 48)], c1='#c9a21c', c2='#15161a', period=16, chips=1); m.stamp('screw', on='bulk', dir='S', at=[(158, 62), (158, 92), (158, 122)], r=5, slot='hex'); tone(m, 'body', [(-214, 28), (-214, 74), (-90, 74), (-76, 60), (152, 60), (152, 28)]); sticker(m, 'body', 'R', -56, 104, 44, 22, 'TWO-MAN LIFT', 9); m.stamp('text', on='body', dir='L', s='03', at=(-160, 110), h=34, font='anton', col='#b9bcc2', chips=1); m.stamp('line', on='body', dir='S', pts=[(-204, 74), (-90, 74), (-76, 60), (140, 60)], w=2, d=1.2); m.stamp('screw', on='body', dir='S', at=[(-190, 60), (-190, 128), (120, 50)], r=5, slot='slot'); m.stamp('rect', on='pad', dir='K', at=(0, 92), w=48, h=4, r=1.8, n=7, pitch=(0, 12), d=2, mul=.5); m.stamp('grad', on='barrel', dir='S', tol=-2, f=(480, 640), col='#5a4058', a=.55, noise=.3, nf=50); m.stamp('rect', on='feed', dir='T', at=(30, -50), w=64, h=4, r=1.6, n=4, pitch=(0, 13), d=2, mul=.4)
    info(m, (0, by, 628), (-40, 120, -40), (0, 184, 46), (74, 60, -62)); return m


FOE = [enemy_smg, enemy_shotgun, enemy_rifle, enemy_cannon, enemy_pistol]
