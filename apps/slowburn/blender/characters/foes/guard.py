"""Kurogane guard: segmented matt-black and gunmetal armour over a grey undersuit, square red visor and shoulder lamps, stencilled numbers."""
import numpy as np
from nhf import body, cloth, geo, mats as M, rig, sdf as S, shared as K
from nhf.geo import slab, on, ang, flat, soften, lathe, sweep
from nhf.model import Model

BLACK, GUN, SUIT, RED, INK = '#1a1b1f', '#53575e', '#43464c', '#c3202e', '#d9dde2'
LAMP = 1.0


# ------------------------------------------------------------------ painters
def armour(*extra, c0=BLACK, wear=1.0):
    return [M.base(c0, .50, .0, .10, .07), *extra, M.edges('#8b9099', .34, 1.0, .0032, .85 * wear), M.scratches('#767b84', .35, .36, 1.0, 3, .35), M.grime('#0b0a0b', .55, .72, .12), M.beads(.0005, 105, .10)]
def gun(*extra): return [M.base(GUN, .38, .85, .10, .10, 20), *extra, M.edges('#b9bec6', .24, 1.0, .003, .8), M.scratches('#a7acb5', .4, .28, 1.0, 5, .5), M.grime('#0c0b0c', .6, .7, .1)]
def suit(rib=None):
    def ribs(c):
        if rib is None: return
        m = rib(c); w = .5 + .5 * np.cos(c.v / .011 * 2 * np.pi); c.h += m * .0022 * w; c.rgb *= (1 - m * (1 - w) * .55)[:, None]; c.rough += .08 * m
    def weave(c): k = .5 + .5 * np.sin((c.u + c.v) / .0042 * np.pi); c.h += .00018 * k; c.rgb *= (.93 + .1 * k)[:, None]
    return [M.base(SUIT, .78, 0, .10, .05, 18), weave, ribs, M.grime('#121114', .6, .85, .14), M.wetfilm(.35, .42, .25)]
rubber = lambda *e: [M.base('#141416', .62, 0, .1, .08), *e, M.grime('#1d1a17', .4, .8, .1)]
def lamp(c): M.over(c, np.ones(c.n_), '#ff9aa0', .25, 0, 0); d = M.rect(c, 0, 0, *c.part.info['size'], .004); m = 1 - M.sm(-.004, -.0012, d); M.over(c, m, None, None, None, 1.0); M.over(c, 1 - m, '#0c0c0e', .4, 0)


def visor_grid(c): g = np.maximum(np.exp(-((abs(abs(c.u) - .0112)) / .0008) ** 2), np.exp(-((abs(abs(c.v) - .0112)) / .0008) ** 2)); c.emis *= 1 - .55 * g


def build():
    m = Model('guard', 2048)
    # ---------------------------------------------------------- undersuit
    tb = cloth.table(body.torso, .86, 1.525, .008, [cloth.creases(.006, 4, 20, 2, lambda a, l: .35 + .65 * np.exp(-((l - 1.12) / .07) ** 2))]); t = cloth.cloth('suit_torso', tb, 18, [0, .12, .24, .36, .5, .66, .82, .94, 1], None if False else 'spine2', suit(lambda c: M.sm(1.0, 1.04, c.P[:, 1]) * M.sm(1.24, 1.2, c.P[:, 1])), dens=.8); m.add(cloth.fit(t, cloth.TORSO, 3))
    bend = lambda l0, w, b=.25: (lambda a, l: b + (1 - b) * np.exp(-((l - l0) / w) ** 2))
    ta = cloth.table(body.arm, .165, .755, lambda a, l: .010 + .004 * np.exp(-((l - .40) / .08) ** 2), [cloth.creases(.008, 6, 22, 3, bend(.46, .07)), cloth.diamonds(.004, 5, .05, 4, bend(.45, .08, .15))]); s = cloth.cloth('suit_arm', ta, 12, [0, .1, .22, .34, .43, .50, .57, .68, .82, .94, 1], cloth.arm_w, suit(lambda c: np.exp(-((c.P[:, 0] - .466) / .035) ** 2)), dens=.85); m.both(s)
    tl = cloth.table(body.leg, .10, .965, lambda a, l: .012 + .006 * np.exp(-((l - .60) / .1) ** 2), [cloth.creases(.010, 5, 17, 6, bend(.54, .09)), cloth.diamonds(.006, 5, .07, 7, bend(.52, .09, .15))]); s = cloth.cloth('suit_leg', tl, 13, [0, .1, .24, .38, .46, .52, .58, .66, .78, .9, 1], cloth.leg_w, suit(lambda c: np.exp(-((c.P[:, 1] - .532) / .04) ** 2)), dens=.85); m.both(s)
    m.add(geo.solid('crotch', S.ellipsoid(.105, .052, .080).at(0, .905, -.004), [-.1, .78, -.12], [.1, .98, .11], 'hips', .006, 70, paint=suit(), dens=.6))
    m.add(lathe('neck', [(.066, 0), (.060, .03), (.060, .075), (.066, .11)], lambda V: cloth.limb_w(V[:, 1], [(1.44, {'spine3': 1}), (1.50, {'neck': 1}), (1.56, {'neck': .4, 'head': .6}), (1.6, {'head': 1})]), 12, K.look([0, 1, -.10], [0, 0, -1]), (0, 1.462, -.028), paint=suit(lambda c: np.ones(c.n_)), dens=.7))
    # ---------------------------------------------------------- torso armour on a faceted shell
    L = [1.00, 1.08, 1.17, 1.25, 1.33, 1.41, 1.475]; zc = [.0, .008, .014, .008, -.010, -.028, -.040]
    sh = cloth.facets(L, [(0, y, z) for y, z in zip(L, zc)], [(0, [.128, .126, .134, .160, .184, .178, .146]), (38, [.138, .133, .142, .168, .196, .192, .166]), (-38, [.138, .133, .142, .168, .196, .192, .166]), (90, [.158, .145, .148, .170, .194, .202, .19]), (-90, [.158, .145, .148, .170, .194, .202, .19]), (142, [.140, .134, .142, .165, .186, .186, .168]), (-142, [.140, .134, .142, .165, .186, .186, .168]), (180, [.128, .126, .134, .156, .176, .172, .150])], 26)
    f = on(sh, 0, 1.33); A = lambda p: ang(f, p)
    # breastplate: a raised keystone between two raked side plates
    ks = soften(A([(-15, 1.218), (0, 1.206), (15, 1.218), (17.5, 1.300), (13, 1.425), (7, 1.468), (-7, 1.468), (-13, 1.425), (-17.5, 1.300)]), .006, 1)
    def ks_p(c):
        M.groove(c, c.ed - .009, .002, .0013); q = M.rect(c, 0, 1.392, .046, .046, .003); M.groove(c, q, .0022, .0018); M.over(c, 1 - M.sm(-.0008, .0008, M.rect(c, 0, 1.392, .034, .034, .002)), RED, .35, 0, h=-.0012); M.over(c, 1 - M.sm(-.0006, .0006, M.rect(c, 0, 1.392, .012, .012, .001)), '#0c0c0e', .4, 0)
        for i in range(4): d = M.rect(c, 0, 1.250 + i * .0105, .050, .0052, .002); M.sunk(c, d, .003); M.over(c, 1 - M.sm(-.0006, .0006, d), '#050506', .8, 0)
        M.hexbolt(c, [(-.034, 1.312), (.034, 1.312)], .0045)
    m.add(slab('keystone', f, ks, 'spine3', lambda u, v: .013 - .005 * M.sm(1.30, 1.21, v), .020, .0045, (.045, .06), paint=armour(ks_p), dens=1.1))
    po_ = soften(A([(16.5, 1.232), (40, 1.222), (64, 1.246), (78, 1.300), (76, 1.375), (56, 1.448), (26, 1.470), (14.5, 1.440), (19, 1.300)]), .008, 1)
    def pl_p(c):
        M.groove(c, c.ed - .010, .002, .0013); k = 38 / f.k; M.groove(c, np.maximum(abs(c.v - 1.300 - .10 * (c.u - k)), -(c.u - .055)), .002, .0014); M.hexbolt(c, [(.158, 1.415), (.205, 1.325)], .0045)
        for i in range(4): d = M.rect(c, .148, 1.268 + i * .0098, .040, .0050, .002, 4); M.sunk(c, d, .003); M.over(c, 1 - M.sm(-.0006, .0006, d), '#050506', .8, 0)
        M.text(c, 'K-07', .110, 1.420, .017, INK, 0, 'sans', .5)
    m.both(unique=True, *[slab('breast', f, po_, 'spine3', lambda u, v: .003 + .004 * M.sm(1.235, 1.262, v), .015, .0045, (.05, .06), creases=[A([(38, 1.2), (38, 1.49)])], paint=armour(pl_p), dens=1.0)])
    # abdomen lames
    for i, (y0, y1, bone, w) in enumerate([(1.137, 1.194, 'spine2', 58), (1.083, 1.140, 'spine1', 56), (1.028, 1.086, 'spine1', 54)]):
        o = soften(A([(-w, y0 + .010), (-14, y0), (14, y0), (w, y0 + .010), (w, y1 + .004), (16, y1 - .008), (-16, y1 - .008), (-w, y1 + .004)]), .006, 1)
        def lame(c, y0=y0, y1=y1): M.groove(c, abs(c.u) - .040, .0016, .001); M.hexbolt(c, [(-.105, (y0 + y1) / 2 + .006), (.105, (y0 + y1) / 2 + .006)], .004)
        m.add(slab(f'lame{i}', f, o, bone, lambda u, v, y0=y0, y1=y1: .000 + .006 * (y1 - v) / (y1 - y0), .012, .003, (.055, .08), creases=[A([(-38, y0), (-38, y1)]), A([(38, y0), (38, y1)])], paint=armour(lame), dens=.95))
    def side_p(c):
        for i in range(4): M.groove(c, c.v - (1.155 + i * .034), .002, .0016)
    m.both(slab('ribs', f, soften(A([(70, 1.10), (108, 1.10), (112, 1.285), (84, 1.275), (74, 1.225)]), .008, 1), {'spine2': .7, 'spine3': .3}, -.003, .010, .003, (.05, .07), paint=gun(side_p), dens=.8))
    # back
    def back_p(c):
        M.groove(c, M.poly(c, geo.offset_poly(geo.ccw(bk), .012)), .002, .0012); 
        for s in (-1, 1):
            for i in range(5): d = M.rect(c, s * .105, 1.300 + i * .0105, .055, .0055, .002); M.sunk(c, d, .003); M.over(c, 1 - M.sm(-.0006, .0006, d), '#050506', .85, 0)
        M.text(c, 'KUROGANE', .0, 1.436, .013, INK, 0, 'sans', .5, space=8); M.hexbolt(c, [(-.155, 1.42), (.155, 1.42), (-.145, 1.27), (.145, 1.27)], .005)
    fb = on(sh, 180, 1.33); bk = soften(ang(fb, [(-66, 1.262), (-26, 1.225), (26, 1.225), (66, 1.262), (70, 1.36), (48, 1.452), (-48, 1.452), (-70, 1.36)]), .010, 1)
    m.add(slab('back', fb, bk, 'spine3', .004, .016, .0045, (.055, .065), creases=[ang(fb, [(-38, 1.2), (-38, 1.47)]), ang(fb, [(38, 1.2), (38, 1.47)])], paint=armour(back_p)))
    Mk = K.look([0, .05, -1]); m.add(K.boxy('powerunit', .150, .168, .042, 'spine3', Mk, (0, 1.330, -.172), .018, .008, armour(lambda c: (M.groove(c, c.ed - .012, .002, .0014), [(M.sunk(c, M.rect(c, sx * .042, -.040 + i * .0125, .040, .0062, .002), .003), M.over(c, 1 - M.sm(-.0006, .0006, M.rect(c, sx * .042, -.040 + i * .0125, .040, .0062, .002)), '#050506', .8, 0)) for i in range(5) for sx in (-1, 1)], M.text(c, '07', -.036, .052, .026, INK, 0, 'sans', .5), M.over(c, 1 - M.sm(-.0006, .0006, M.rect(c, .038, .052, .022, .022, .002)), '#ff5058', .3, 0, .9))), dens=.95))
    for i, (y, bone, w) in enumerate([(1.062, 'spine1', .050), (1.112, 'spine1', .054), (1.166, 'spine2', .058), (1.218, 'spine2', .060)]): m.add(K.boxy(f'vert{i}', w, .040, .026, bone, K.look([0, 0, -1]), (0, y, -.112 - .003 * i), .008, .005, gun(lambda c: M.groove(c, abs(c.u) - .014, .0016, .0012)), dens=.7))
    for i, (y0, y1, bone) in enumerate([(1.150, 1.222, 'spine2'), (1.075, 1.150, 'spine1')]): m.add(slab(f'blame{i}', fb, soften(ang(fb, [(-58, y0), (58, y0), (60, y1), (-60, y1)]), .007, 1), bone, lambda u, v, y0=y0, y1=y1: .005 * (y1 - v) / (y1 - y0), .012, .003, (.055, .08), paint=armour(), dens=.75))
    # gorget
    g = S.rings([(1.435, .118, .115, 0, -.030, 2.6), (1.475, .098, .102, 0, -.030, 2.5), (1.515, .090, .098, 0, -.024, 2.4), (1.535, .092, .100, 0, -.022, 2.4)]); g = (g - S.rings([(1.42, .11, .105, 0, -.03, 2.6), (1.475, .082, .086, 0, -.030, 2.5), (1.515, .078, .086, 0, -.024, 2.4), (1.56, .080, .088, 0, -.022, 2.4)])); g = g.cut(S.box(.030, .05, .08, .004).at(0, 1.545, .08), .004) & S.half([0, -1, .0], -1.44)
    m.add(geo.solid('gorget', g, [-.13, 1.43, -.16], [.13, 1.545, .10], {'spine3': .75, 'neck': .25}, .0032, 260, sym=True, share=True, paint=armour(), dens=.8)); m.parts.append(m.parts[-1].mirror())
    # ---------------------------------------------------------- shoulders
    def yoke_p(c): M.groove(c, M.rect(c, 0, .002, .072, .085, .006), .0018, .0012); M.hexbolt(c, [(-.026, -.030), (.026, -.030)], .0042)
    My = K.look([.42, 1, .06], [0, .1, -1]); m.both(slab('yoke', geo.dome(.16, .11, My, (.128, 1.527, -.052)), soften([(-.052, -.066), (.050, -.066), (.056, .02), (.040, .060), (-.044, .060), (-.056, .02)], .010, 1), 'clav_l', .004, .014, .004, (.04, .045), paint=armour(yoke_p)))
    m.both(K.boxy('yoke_lamp', .040, .030, .014, 'clav_l', K.look([.12, .10, 1], [0, 1, 0]), (.137, 1.497, .040), .004, .003, [lamp], size=(.040, .030)))
    P = [.142, .175, .215, .265, .305]; sp = cloth.arm_facets(P, [(x, 1.440, -.067) for x in P], [(0, [.092, .108, .113, .110, .102]), (52, [.094, .109, .114, .110, .101]), (-52, [.094, .109, .114, .110, .101]), (104, [.098, .106, .108, .102, .095]), (-104, [.098, .106, .108, .102, .095]), (180, .1)], 34); fp = on(sp, 0, .22)
    po = soften(ang(fp, [(-98, .178), (-60, .150), (60, .150), (98, .178), (92, .262), (56, .292), (-56, .292), (-92, .262)]), .008, 1)
    def paul_p(c):
        M.groove(c, M.poly(c, geo.offset_poly(geo.ccw(po), .010)), .002, .0012); d = M.rect(c, 0, .225, .052, .060, .004); M.groove(c, d, .0022, .0016); M.hexbolt(c, [(-.105, .205), (.105, .205)], .0045); M.text(c, '07', .068, .222, .034, INK, 90, 'sans', .55)
    m.both(unique=True, *[slab('pauldron', fp, po, 'uarm_l', lambda u, v: .003 * M.sm(.030, .027, abs(u)) * M.sm(.032, .029, abs(v - .225)), .013, .0045, (.045, .05), creases=[ang(fp, [(-28, .15), (-28, .30)]), ang(fp, [(28, .15), (28, .30)]), ang(fp, [(-78, .17), (-78, .27)]), ang(fp, [(78, .17), (78, .27)])], paint=armour(paul_p), dens=.95)])
    m.both(K.boxy('paul_lamp', .026, .026, .009, 'uarm_l', *K.on_wrap(sp, 0, .225, .001), .003, .002, [lamp], size=(.026, .026)))
    lo = soften(ang(fp, [(-84, .270), (84, .270), (76, .335), (40, .350), (-40, .350), (-76, .335)]), .007, 1); m.both(slab('paul_lame', fp, lo, 'uarm_l', lambda u, v: -.012 - .10 * np.maximum(v - .29, 0), .010, .003, (.05, .06), paint=gun(), dens=.8))
    P = [.32, .36, .40, .44]; bw = cloth.arm_facets(P, [(x, 1.437, -.067) for x in P], [(b, [.076, .076, .073, .068]) for b in range(0, 360, 45)], 14); fw = on(bw, 0, .38); m.both(slab('biceps', fw, soften(ang(fw, [(-80, .345), (80, .345), (70, .420), (-70, .420)]), .008, 1), 'uarm_l', 0, .009, .003, (.05, .09), paint=gun(lambda c: M.groove(c, abs(c.u) - .030, .0018, .0014)), dens=.7))
    # ---------------------------------------------------------- forearms
    P = [.495, .54, .60, .66, .715]; fa = cloth.arm_facets(P, [(x, 1.434, -.068) for x in P], [(0, [.064, .066, .062, .054, .048]), (60, [.064, .067, .064, .056, .050]), (-60, [.066, .070, .066, .058, .050]), (120, [.062, .064, .060, .052, .046]), (-120, [.064, .068, .062, .054, .047]), (180, [.060, .062, .058, .050, .044])], 24); ff = on(fa, -30, .60)
    bo = soften(ang(ff, [(-92, .515), (-40, .498), (40, .498), (92, .515), (92, .690), (50, .718), (-50, .718), (-92, .690)]), .008, 1)
    def brac_p(c): M.groove(c, M.poly(c, geo.offset_poly(geo.ccw(bo), .009)), .0018, .0012); M.groove(c, np.maximum(abs(c.u - .030), abs(c.v - .60) - .07), .0018, .0012); M.hexbolt(c, [(-.068, .54), (-.060, .68), (.066, .54), (.060, .68)], .004); M.over(c, 1 - M.sm(-.0006, .0006, M.rect(c, .052, .605, .006, .070, .001)), RED, .4, 0)
    m.both(slab('bracer', ff, bo, 'farm_l', .002, .011, .0035, (.04, .07), creases=[ang(ff, [(0, .5), (0, .72)]), ang(ff, [(-60, .5), (-60, .72)]), ang(ff, [(60, .5), (60, .72)])], paint=armour(brac_p)))
    m.both(slab('bracer_in', on(fa, 150, .60), soften(ang(ff, [(-76, .530), (76, .530), (72, .690), (-72, .690)]), .008, 1), 'farm_l', -.002, .010, .003, (.05, .09), paint=gun(), dens=.7))
    def mod_p(c): M.groove(c, M.rect(c, 0, .010, .024, .040, .003), .0016, .0012); d = M.rect(c, 0, -.026, .020, .006, .001); M.over(c, 1 - M.sm(-.0005, .0005, d), '#ff5058', .3, 0, .6)
    m.both(K.boxy('module', .036, .080, .015, 'farm_l', *K.on_wrap(fa, -30, .612, .002), .005, .004, armour(mod_p), taper=.1))
    m.both(geo.solid('elbow', (S.chbox(.036, .040, .020, .012) & S.sphere(.048).scale(1, 1, .75)).at(.466, 1.437, -.128), [.41, 1.38, -.16], [.52, 1.49, -.09], {'uarm_l': .5, 'farm_l': .5}, .0035, 60, paint=armour(), dens=.8))
    m.both(K.fist([M.base('#17181a', .6, 0, .1, .08), lambda c: M.over(c, M.sm(.012, .016, c.P[:, 1] - 1.4408) * M.sm(.03, .04, c.P[:, 0] - .7389), GUN, .42, .7), M.edges('#6d7178', .4, .6, .003, .5), M.grime('#0b0a0b', .5, .7)], 300, 1.06, extra=lambda f: f.add(S.chbox(.030, .006, .036, .004).at(.062, .0185, .0), .003)))
    # ---------------------------------------------------------- belt, hips, legs
    hw = cloth.facets([.93, .97, 1.01, 1.05], [(0, .93, -.004), (0, .97, -.004), (0, 1.01, 0), (0, 1.05, .004)], [(0, .128), (45, .146), (-45, .146), (90, .162), (-90, .162), (135, .146), (-135, .146), (180, .130)], 22); fh = on(hw, 0, .99)
    A_ = np.linspace(-180, 180, 21); G = np.stack([hw.P(A_, np.full(21, y), h) for y, h in ((.968, -.004), (.968, .006), (1.012, .006), (1.012, -.004))]); 
    def belt_p(c): M.groove(c, abs(c.v - .032) - .017, .0014, .0008); M.groove(c, (c.u % .052) - .026, .0014, .001)
    m.add(geo.grid('belt', G, 'hips', rubber(belt_p), angle=40, dens=.8))
    m.add(K.boxy('buckle', .062, .052, .012, 'hips', *K.on_wrap(hw, 0, .990, .004), .006, .003, gun(lambda c: (M.groove(c, M.rect(c, 0, 0, .040, .030, .003), .0018, .0014), M.groove(c, c.u, .0012, .001)))))
    pch = lambda *e: [M.base('#26282c', .72, 0, .10, .06), lambda c: (M.groove(c, c.v - .014, .002, .0016), M.groove(c, M.rect(c, 0, 0, c.part.info['size'][0] - .010, c.part.info['size'][1] - .010, .004), .0011, .0006, .3)), *e, M.edges('#55585e', .6, 0, .003, .5), M.grime('#0c0b0c', .6, .8)]
    for i, (a, w, h, d) in enumerate([(-64, .050, .070, .030), (-92, .056, .078, .034), (118, .060, .080, .036), (-128, .060, .066, .030)]): m.add(K.boxy(f'pouch{i}', w, h, d, 'hips', *K.on_wrap(hw, a, .972, .002), .008, .005, pch(), size=(w, h), dens=.8))
    T_ = [.60, .68, .76, .84, .90]; th = cloth.facets(T_, [(.094, y, z) for y, z in zip(T_, (.016, .014, .010, .006, .003))], [(0, [.084, .096, .104, .106, .104]), (50, [.080, .092, .100, .104, .104]), (100, [.074, .084, .092, .098, .100]), (150, [.08, .09, .098, .1, .1]), (-50, [.080, .092, .100, .102, .100]), (-100, .09), (180, .1)], 24); ft = on(th, 38, .76)
    to = soften(ang(ft, [(-54, .665), (-34, .620), (34, .620), (56, .665), (58, .800), (40, .862), (-24, .845), (-54, .790)]), .010, 1)
    def thigh_p(c): M.groove(c, M.poly(c, geo.offset_poly(geo.ccw(to), .011)), .002, .0012); M.groove(c, np.maximum(abs(c.v - .70), abs(c.u) - .045), .002, .0014); M.hexbolt(c, [(-.055, .69), (.060, .69), (.045, .835)], .0045)
    m.both(slab('thigh', ft, to, 'thigh_l', .002, .013, .004, (.05, .07), creases=[ang(ft, [(-13, .6), (-13, .9)]), ang(ft, [(37, .6), (37, .9)])], paint=armour(thigh_p)))
    kn = (S.chbox(.050, .062, .034, .016) & S.sphere(.078).scale(.86, 1.04, .75)).at(.093, .535, .058); kn = kn.emboss(S.box(.020, .026, .1, .004).at(.093, .538, .08), -.003, .002)
    m.both(geo.solid('knee', kn, [.03, .46, .02], [.16, .61, .11], {'calf_l': .5, 'thigh_l': .5}, .0035, 100, paint=armour(), dens=.9))
    T_ = [.13, .20, .30, .40, .48]; sn = cloth.facets(T_, [(.093, y, z) for y, z in zip(T_, (-.036, -.046, -.046, -.034, -.012))], [(0, [.066, .070, .084, .092, .086]), (52, [.056, .060, .076, .084, .078]), (-52, [.056, .060, .076, .084, .078]), (104, [.05, .054, .068, .076, .07]), (-104, [.05, .054, .068, .076, .07]), (180, .08)], 26); fs = on(sn, 0, .30)
    so = soften(ang(fs, [(-60, .175), (-24, .150), (24, .150), (60, .175), (74, .33), (62, .440), (28, .462), (-28, .462), (-62, .440), (-74, .33)]), .008, 1)
    def shin_p(c): M.groove(c, M.poly(c, geo.offset_poly(geo.ccw(so), .010)), .002, .0012); M.groove(c, np.maximum(abs(abs(c.u) - .016), abs(c.v - .33) - .10), .0018, .0014); M.hexbolt(c, [(-.055, .41), (.055, .41), (-.045, .20), (.045, .20)], .0042); M.over(c, 1 - M.sm(-.0006, .0006, M.rect(c, 0, .195, .034, .006, .001)), RED, .4, 0)
    m.both(slab('shin', fs, so, 'calf_l', .003, .012, .004, (.04, .075), creases=[ang(fs, [(-26, .14), (-26, .47)]), ang(fs, [(26, .14), (26, .47)])], paint=armour(shin_p)))
    m.both(slab('calf', on(sn, 180, .30), soften(ang(fs, [(-56, .21), (56, .21), (64, .40), (-64, .40)]), .010, 1), 'calf_l', -.012, .010, .003, (.05, .09), paint=gun(), dens=.6))
    m.both(K.boot([M.base('#17181a', .58, 0, .1, .08), lambda c: M.over(c, M.sm(.034, .029, c.P[:, 1]), '#0b0b0c', .8, 0), lambda c: M.over(c, M.sm(.075, .08, c.P[:, 2]) * M.sm(.033, .036, c.P[:, 1]), BLACK, .45, 0), M.edges('#7d828a', .36, 1, .003, .6), M.grime('#1c1916', .6, .8, .10), M.wetfilm(.5, .15, .3)], 300, .235, extra=lambda f: f.add(S.chbox(.048, .030, .055, .014).at(.006, .046, .135) & S.half([0, .75, .55], .135), .004).groove(S.half([0, 0, 1], .078), .0016, .002)))
    # ---------------------------------------------------------- helmet
    m.sym(helmet())
    m.add(K.boxy('visor', .070, .070, .011, 'head', K.look([0, .02, 1]), (0, 1.694, .1215), .004, .0025, [lamp, visor_grid], size=(.070, .070), dens=1.3))
    # ---------------------------------------------------------- kits
    kits(m, sh, hw, armour, gun, pch, rubber)
    m.post = lambda c: None
    return m


def helmet():
    fr = S.sym2([(.046, 1.546), (.076, 1.578), (.100, 1.640), (.107, 1.715), (.104, 1.778), (.084, 1.826), (.050, 1.854)]); sd = [(-.070, 1.560), (.092, 1.546), (.126, 1.572), (.137, 1.640), (.134, 1.748), (.112, 1.806), (.060, 1.848), (-.046, 1.854), (-.108, 1.820), (-.140, 1.748), (-.134, 1.650), (-.104, 1.590)]; tp = S.sym2([(.048, -.136), (.096, -.090), (.109, -.010), (.100, .070), (.054, .138)])
    f = S.tri_view(fr, sd, tp, .010); face = S.prism(S.sym2([(.044, 1.630), (.066, 1.652), (.083, 1.700), (.078, 1.752)]), .3, .003)
    front = S.half([0, 0, -1], -.06); f = f.emboss(S.prism(S.sym2([(.050, 1.758), (.092, 1.758), (.098, 1.790), (.040, 1.812)]), .3) & front, .006, .003); f = f.cut(face & S.half([0, 0, -1], -.1215), .003)
    f = f.emboss(S.prism(S.sym2([(.034, 1.556), (.050, 1.622)]), .3) & front, .005, .003).groove(S.half([0, 0, 1], .036), .0014, .003).groove(S.prism([(-.0, 1.62), (.3, 1.70), (.3, 1.78), (-.3, 1.78)], .3, 0, 'x') & S.half([0, 0, 1], .0), .0012, .002)
    ear = S.chbox(.012, .034, .034, .006).at(.106, 1.690, -.024); f = f.add(ear.mx(), .003).cut(S.box(.006, .021, .021, .002).at(.120, 1.690, -.024).mx(), .0015); f = f.add(S.chbox(.017, .010, .078, .006).at(0, 1.853, -.012), .003)
    for i in range(3): f = f.cut(S.box(.0145, .0032, .03, .0015).rot('z', -24).at(.068, 1.590 + i * .0115, .115).mx(), .0015)
    for i in range(3): f = f.cut(S.box(.034, .0042, .02, .002).at(0, 1.640 + i * .017, -.143), .002)
    f = f.add(S.chbox(.066, .016, .020, .008).at(0, 1.580, -.112), .006)
    def paint(c):
        P = c.P; x, y, z = P.T; q = getattr(c, 'hit', P); vis = (S.poly2(P[:, :2], S.sym2([(.044, 1.630), (.066, 1.652), (.083, 1.700), (.078, 1.752)])) < -.002) & (q[:, 2] < .1232) & (z > .08); M.over(c, vis.astype(float), '#060609', .09, 0)
        M.over(c, (abs(x) > .104) * (abs(y - 1.690) < .025) * (abs(z + .024) < .025) * 1.0, GUN, .35, .8); k = (abs(x) < .018) * (y > 1.852) * 1.0; M.over(c, k * (z > -.02) * (z < .05), RED, .4, 0)
        sd_ = c.N[:, 0] * np.sign(x); side = M.sm(.55, .75, sd_); u, v = c.u, c.v; c.u, c.v = -z * np.sign(x), y; M.over(c, M.stamp(c, M.glyphs('K-07'), 0, 1.762, .019) * side, INK, .5); c.u, c.v = u, v; M.over(c, (1 - M.sm(-.0006, .0006, abs(y - 1.8) - .0035)) * (z < .02) * (abs(x) > .05) * .9, RED, .4, 0)
    return geo.solid('helmet', f, [-.14, 1.53, -.165], [.14, 1.88, .165], 'head', .0030, 860, sym=True, share=False, paint=armour(paint), dens=1.4, weight=lambda V: 1 + 1.2 * (V[:, 2] > .09) * (V[:, 1] > 1.6))


def kits(m, sh, hw, armour, gun, pch, rubber):
    # 1: signals pack with whip aerial
    Mb = K.look([0, .06, -1]); m.add(K.boxy('radio', .180, .200, .050, 'spine3', Mb, (0, 1.335, -.214), .014, .008, armour(lambda c: (M.groove(c, M.rect(c, 0, .02, .13, .11, .006), .002, .0014), M.hexbolt(c, [(-.07, -.08), (.07, -.08), (-.07, .08), (.07, .08)], .005), M.text(c, 'NET 4', .0, -.066, .015, INK), M.over(c, 1 - M.sm(-.0005, .0005, M.rect(c, .052, .072, .012, .006, .001)), '#ff5058', .3, 0, .8))), kit=1))
    m.add(sweep('aerial', [(-.066, 1.40, -.240), (-.070, 1.62, -.246), (-.078, 1.90, -.266)], .0036, 'spine3', (0, 0, 1), rubber(), 1, .6, sides=4)); m.add(lathe('aerial_base', [(.011, 0), (.011, .035), (.006, .045), (0, .045)], 'spine3', 8, K.look([0, 1, -.03], [0, 0, 1]), (-.066, 1.425, -.240), paint=gun(), kit=1, dens=.6))
    # 2: cheek shields and brow plate on the helmet
    b = S.rings([(1.60, .118, .144, 0, .006, 3.2), (1.68, .128, .155, 0, .002, 3.3), (1.76, .129, .155, 0, -.002, 3.2), (1.815, .120, .144, 0, -.004, 3.0), (1.87, .09, .11, 0, -.006, 2.8)]); br = (b.shell(.012) & S.prism([(1.755, .02), (1.80, .02), (1.835, .20), (1.765, .20)], .2, 0, 'x').warp(lambda p: p) & S.box(.2, .2, .2)).both(S.half([-1, 0, -.1], .1), .003)
    m.add(K.boxy('cheek', .070, .110, .012, 'head', K.look([1, -.08, .42]), (.104, 1.640, .058), .016, .004, armour(lambda c: (M.groove(c, M.rect(c, 0, 0, .048, .086, .008), .0018, .0012), M.hexbolt(c, [(0, .034), (0, -.034)], .0045))), kit=2, back=True)); m.parts.append(m.parts[-1].mirror())
    m.add(slab('brow', geo.curved(.135, K.look([0, .34, 1]), (0, 1.790, .130)), soften([(-.085, -.020), (.085, -.020), (.075, .022), (.03, .030), (-.03, .030), (-.075, .022)], .006, 1), 'head', .008, .012, .003, (.035, .06), paint=armour(lambda c: M.over(c, 1 - M.sm(-.0005, .0005, M.rect(c, 0, .004, .10, .008, .001)), RED, .4, 0)), kit=2))
    # 3: chest rig with magazine pouches and shoulder straps
    f = on(sh, 0, 1.33)
    for i, a in enumerate((-34, 0, 34)): m.add(K.boxy(f'mag{i}', .064, .090, .032, 'spine2', *K.on_wrap(sh, a, 1.165, .008), .008, .006, pch(), size=(.064, .090), kit=3, dens=.8))
    m.both(K.strap('rig_strap', [(30, 1.19), (34, 1.30), (44, 1.42), (58, 1.468)], .030, .006, 'spine3', wrap=sh.mod(lambda a, l, r: r + .012), paint=rubber(), kit=3, n=6, dens=.6))
    # 4: hip shields and a tall left shoulder guard
    for s in (1, -1): m.add(slab(f'tasset{s}', on(hw.mod(lambda a, l, r: r + .012), 66 * s, .99), soften([(-.060, .800), (.052, .812), (.066, .985), (-.066, .985)], .012, 1), {'hips': .55, ('thigh_l' if s > 0 else 'thigh_r'): .45}, lambda u, v: .014 + .16 * np.maximum(.96 - v, 0), .010, .004, (.05, .07), paint=armour(lambda c: (M.groove(c, M.rect(c, 0, .895, .080, .130, .010), .002, .0012), M.text(c, '07', 0, .90, .030, INK))), kit=4, back=True, dens=.8))
    m.add(slab('nape', geo.curved(.125, K.look([0, .42, -1]), (0, 1.590, -.128)), soften([(-.085, -.052), (.085, -.052), (.098, .010), (.080, .040), (-.080, .040), (-.098, .010)], .010, 1), 'head', .006, .009, .0035, (.035, .05), paint=armour(lambda c: (M.groove(c, c.ed - .010, .0018, .0012), M.over(c, 1 - M.sm(-.0006, .0006, abs(c.v + .024) - .0045), RED, .4, 0))), kit=4, back=True, dens=.8))
