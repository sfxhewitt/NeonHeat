"""The heavy, hired by everyone: a padded wall with an apron of ballistic slabs, pauldrons like car bonnets, a cage round a slot-eyed helmet, coolant on its back."""
import numpy as np
from nhf import body, cloth, geo, mats as M, rig, sdf as S, shared as K
from nhf.geo import slab, on, ang, flat, soften, lathe, sweep
from nhf.model import Model

PAD, PAINT, PAINT2, GUN, RUB, INK, BRASS = '#2f3036', '#26272c', '#3c3d44', '#565a62', '#151518', '#b9bcc4', '#8f7440'


def padded(c0=PAD, *extra, q=.062):
    """Quilted ballistic cloth: channels and tie-downs."""
    def quilt(c): a = c.u / q; b = c.v / q; d = np.minimum(abs(a % 1 - .5), 9) * 0 + np.minimum(abs((a + b) % 1 - .5), abs((a - b) % 1 - .5)); m = np.exp(-((.5 - d) / .055) ** 2) ; k = np.maximum(np.exp(-((abs((a + b) % 1 - .5) - .5) / .07) ** 2), np.exp(-((abs((a - b) % 1 - .5) - .5) / .07) ** 2)); c.h += .0050 * (1 - k) - .0010 * k; c.rgb *= (1 - .45 * k)[:, None]
    def cord(c): k = .5 + .5 * np.sin(c.u / .0040 * np.pi) * np.sin(c.v / .0040 * np.pi); c.h += .00022 * k; c.rgb *= (.90 + .16 * k)[:, None]
    return [M.base(c0, .80, 0, .12, .05, 15), quilt if q else (lambda c: None), cord, *extra, M.edges('#55565e', .7, 0, .004, .4), M.grime('#100f10', .65, .85, .35), M.wetfilm(.35, .4, .25)]
def plate(*extra, c0=PAINT, seed=0, wear=1.0):
    return [M.base(c0, .46, .1, .12, .10, 12), *extra, M.edges('#9ea2a9', .32, 1.0, .0045, .95 * wear, 45, .05), M.scratches('#80848c', .55, .34, 1, 7 + seed, .6), M.grime('#0d0c0c', .65, .72, .2), M.drips('#0b0a0a', .4, .3, 55, 3.2, 3), M.beads(.0006, 92, .14)]
steel = lambda *e: [M.base(GUN, .36, .9, .12, .12, 18), *e, M.edges('#c0c4cb', .24, 1, .003, .8), M.scratches('#aab0b8', .4, .26, 1, 5, .5), M.grime('#0d0c0c', .65, .7, .1)]
rubber = lambda *e: [M.base(RUB, .58, 0, .1, .08), *e, M.grime('#1f1b17', .5, .85, .12), M.wetfilm(.5, .16, .2)]
def bar(c): d = M.rect(c, 0, c.part.info.get('cy', 0), *c.part.info['size'], .006); m = 1 - M.sm(-.0035, -.0008, d); M.over(c, np.ones(c.n_), '#0c0c0e', .35, 0); M.over(c, m, '#ffffff', .2, 0, 1.0); g = np.exp(-(((c.u / .021) % 1 - .5) / .05) ** 2); M.over(c, m * g, None, None, None, .45)
def cool(c): t = c.v; k = .72 + .28 * np.sin(t * 70 + 3 * c.n(9, 3, 3)); M.over(c, np.ones(c.n_), '#dfe7ea', .12, 0, 1.0); c.emis *= np.clip(k + .3 * c.n(22, 3, 5), .25, 1); r = np.exp(-(((t / .034) % 1 - .5) / .10) ** 2); M.over(c, r, '#101012', .4, .6, 0)
def hazard(c, x, y, w, h): s = (c.u + c.v) / .040 % 1; r = 1 - M.sm(-.001, .001, M.rect(c, x, y, w, h)); M.over(c, r * (s < .5) * M.sm(.35, 0, c.n(24, 4, 9)), INK, .5, 0)


def build():
    m = Model('heavy', 1024); bend = lambda l0, w, b=.25: (lambda a, l: b + (1 - b) * np.exp(-((l - l0) / w) ** 2)); w1 = lambda st: (lambda V: cloth.limb_w(V[:, 1], st))
    # ---------------------------------------------------------- padded suit
    tb = cloth.table(body.torso, .84, 1.50, lambda a, l: .050 + .034 * np.exp(-((l - 1.14) / .12) ** 2) + .016 * np.exp(-((l - 1.36) / .1) ** 2), [cloth.creases(.014, 4, 11, 2, bend(1.03, .09, .4))]); t = cloth.cloth('suit', tb, 20, [0, .12, .25, .38, .52, .68, .84, 1], 'hips', padded(), dens=.7); m.add(cloth.fit(t, cloth.TORSO, 4))
    ta = cloth.table(body.arm, .150, .735, lambda a, l: .038 + .012 * np.exp(-((l - .40) / .1) ** 2) - .020 * M.sm(.66, .735, l), [cloth.creases(.020, 6, 14, 3, bend(.466, .09, .35)), cloth.diamonds(.012, 5, .075, 4, bend(.45, .1, .2))]); m.both(cloth.cloth('sleeve', ta, 12, [0, .10, .22, .34, .44, .53, .61, .72, .86, 1], cloth.arm_w, padded(), dens=.75))
    tl = cloth.table(body.leg, .20, .955, lambda a, l: .050 + .016 * np.exp(-((l - .72) / .14) ** 2) - .012 * np.exp(-((l - .53) / .05) ** 2), [cloth.creases(.022, 5, 12, 6, bend(.53, .11, .4)), cloth.diamonds(.015, 4, .095, 7, bend(.33, .10, .2))]); m.both(cloth.cloth('legs', tl, 13, [0, .08, .18, .30, .39, .46, .54, .66, .82, 1], cloth.leg_w, padded(), dens=.75))
    m.add(geo.solid('crotch', S.ellipsoid(.125, .075, .115).at(0, .890, -.004), [-.15, .78, -.14], [.15, .99, .14], 'hips', .006, 60, paint=padded(), dens=.45))
    m.both(K.boot([*rubber(lambda c: M.over(c, M.sm(.052, .048, c.P[:, 1]), '#0a0a0b', .8), lambda c: (M.over(c, M.sm(.10, .106, c.P[:, 2]) * M.sm(.050, .053, c.P[:, 1]) * M.sm(.112, .108, c.P[:, 1]), PAINT2, .42, .3), M.groove(c, np.maximum(abs(c.P[:, 2] - .104), -(c.P[:, 1] - .05)), .002, .0015))), M.edges('#8d9198', .35, .9, .003, .5)], 280, .30, (.080, .086), .050, 1.06, 0, width=1.28, extra=boot_x, dens=.9))
    # ---------------------------------------------------------- barrel cuirass
    L = [.98, 1.06, 1.16, 1.26, 1.36, 1.45, 1.52]; zc = [.0, .008, .012, .006, -.010, -.028, -.038]; cu = cloth.facets(L, [(0, y, z) for y, z in zip(L, zc)], [(0, [.206, .222, .240, .248, .240, .212, .172]), (48, [.208, .222, .240, .252, .252, .230, .190]), (-48, [.208, .222, .240, .252, .252, .230, .190]), (92, [.212, .216, .224, .234, .240, .232, .21]), (-92, [.212, .216, .224, .234, .240, .232, .21]), (138, .216), (-138, .216), (180, [.180, .182, .190, .200, .206, .196, .175])], 16); f = on(cu, 0, 1.30); A = lambda p, g=f: ang(g, p)
    ch = soften(A([(-52, 1.250), (-22, 1.216), (22, 1.216), (52, 1.250), (58, 1.360), (40, 1.468), (18, 1.500), (-18, 1.500), (-40, 1.468), (-58, 1.360)]), .014, 1)
    def ch_p(c):
        M.groove(c, c.ed - .014, .0026, .0018); M.hexbolt(c, [(s * x, y) for s in (-1, 1) for x, y in ((.180, 1.275), (.192, 1.36), (.128, 1.452), (.075, 1.235))], .0075, .0026); q = M.rect(c, 0, 1.375, .150, .070, .008); M.groove(c, q, .0026, .002)
        for i in range(5): d = M.rect(c, 0, 1.352 + i * .0118, .120, .0062, .002); M.sunk(c, d, .004); M.over(c, 1 - M.sm(-.0008, .0008, d), '#040405', .85, 0)
        hazard(c, .125, 1.318, .075, .022); M.text(c, 'MASS 212', -.125, 1.320, .017, INK, 0, 'mono', .55)
    m.add(slab('chest', f, ch, 'spine3', lambda u, v: .010 * M.sm(.080, .070, abs(u)) * M.sm(1.330, 1.342, v) * M.sm(1.420, 1.408, v), .022, .007, (.075, .075), creases=[A([(-24, 1.2), (-24, 1.5)]), A([(24, 1.2), (24, 1.5)])], paint=plate(ch_p), dens=1.05))
    for i, (y0, y1, bone, w) in enumerate([(1.140, 1.226, 'spine2', 55), (1.052, 1.148, 'spine1', 53)]): m.add(slab(f'belly{i}', f, soften(A([(-w, y0 + .012), (-18, y0), (18, y0), (w, y0 + .012), (w + 1, y1 + .006), (-w - 1, y1 + .006)]), .010, 1), bone, lambda u, v, y0=y0, y1=y1: -.004 - .004 * i + .010 * (y1 - v) / (y1 - y0), .016, .005, (.08, .09), creases=[A([(-24, y0), (-24, y1)]), A([(24, y0), (24, y1)])], paint=plate(lambda c, y0=y0, y1=y1: (M.groove(c, c.ed - .011, .002, .0014), M.hexbolt(c, [(-.17, (y0 + y1) / 2 + .01), (.17, (y0 + y1) / 2 + .01)], .0065, .0024)), seed=i), dens=.85))
    fb = on(cu, 180, 1.30); m.add(slab('backplate', fb, soften(A([(-62, 1.15), (62, 1.15), (66, 1.36), (44, 1.480), (-44, 1.480), (-66, 1.36)], fb), .014, 1), 'spine3', -.006, .018, .005, (.09, .10), paint=plate(lambda c: M.groove(c, c.ed - .014, .0024, .0016)), dens=.65)); m.both(slab('flank', on(cu, 90, 1.2), soften(A([(-32, 1.06), (26, 1.06), (30, 1.27), (-28, 1.25)]), .012, 1), {'spine2': .7, 'spine1': .3}, -.012, .012, .004, (.08, .1), paint=steel(lambda c: [M.groove(c, c.v - y, .0026, .002) for y in (1.105, 1.15, 1.195)]), dens=.6))
    # ---------------------------------------------------------- apron: three hinged slabs
    ap = cloth.facets([.40, .60, .80, .95, 1.04], [(0, y, z) for y, z in ((.40, .05), (.60, .04), (.80, .02), (.95, .008), (1.04, .004))], [(0, [.196, .194, .196, .200, .198]), (55, [.20, .20, .204, .206, .204]), (-55, [.20, .20, .204, .206, .204]), (100, .22), (-100, .22), (180, .2)], 12); fa = on(ap, 0, .80)
    for i, (y0, y1, a0, a1, W) in enumerate([(.850, 1.052, 46, 50, {'hips': 1}), (.655, .866, 42, 45, {'hips': .60, 'thigh_l': .20, 'thigh_r': .20}), (.470, .672, 35, 41, {'hips': .46, 'thigh_l': .27, 'thigh_r': .27})]):
        def ap_p(c, y0=y0, y1=y1, i=i):
            M.groove(c, c.ed - .013, .0026, .0018); M.hexbolt(c, [(s * (.118 - .01 * i), y1 - .034) for s in (-1, 1)], .0075, .0026); 
            if i == 1: M.text(c, '重', 0, (y0 + y1) / 2 - .004, .105, INK, 0, 'jp', .5, .55)
            if i == 2: hazard(c, 0, y0 + .032, .22, .026)
        m.add(slab(f'apron{i}', fa, soften(ang(fa, [(-a0, y0 + .02), (-a0 * .55, y0), (a0 * .55, y0), (a0, y0 + .02), (a1, y1), (-a1, y1)]), .014, 1), W, lambda u, v, y0=y0, y1=y1, i=i: .012 - .012 * i + .012 * (y1 - v) / (y1 - y0), .014, .005, (.075, .11), paint=plate(ap_p, seed=20 + i), back=i > 0, dens=.95))
    # ---------------------------------------------------------- belt line and hip slabs
    hw = cloth.facets([.90, .96, 1.02, 1.08], [(0, y, 0) for y in (.90, .96, 1.02, 1.08)], [(b, .196 if b % 180 else .188) for b in range(0, 360, 45)], 10); A_ = np.linspace(-180, 180, 21); G = np.stack([hw.P(A_, np.full(21, y), h) for y, h in ((1.002, -.004), (1.002, .008), (1.062, .008), (1.062, -.004))]); m.add(geo.grid('belt', G, 'hips', rubber(lambda c: (M.groove(c, abs(c.v - .042) - .024, .0018, .001), M.groove(c, c.u % .08 - .04, .002, .0014))), angle=40, dens=.6))
    for s in (1, -1): fh = on(hw, 88 * s, .95); m.add(slab(f'hipslab{s}', fh, soften([(-.085, .72), (.075, .73), (.098, .985), (.080, 1.030), (-.080, 1.030), (-.098, .985)], .016, 1), {'hips': .45, ('thigh_l' if s > 0 else 'thigh_r'): .55}, lambda u, v: .018 + .16 * np.maximum(.98 - v, 0), .015, .005, (.075, .10), paint=plate(lambda c: (M.groove(c, c.ed - .013, .0026, .0018), M.hexbolt(c, [(-.05, .99), (.05, .99)], .0075, .0026)), seed=30), back=True, dens=.75))
    # ---------------------------------------------------------- pauldrons: two bonnets on each arm
    P = [.10, .15, .20, .27, .34, .40]; sp = cloth.arm_facets(P, [(x, 1.436, -.067) for x in P], [(0, [.150, .186, .204, .204, .188, .160]), (50, [.152, .186, .202, .202, .184, .160]), (-50, [.152, .186, .202, .202, .184, .160]), (100, [.150, .176, .186, .184, .168, .15]), (-100, [.150, .176, .186, .184, .168, .15]), (180, .16)], 16); fp = on(sp, 0, .24)
    po = soften(ang(fp, [(-100, .180), (-60, .108), (60, .108), (100, .180), (98, .310), (60, .368), (-60, .368), (-98, .310)]), .018, 1)
    def p_p(c):
        M.groove(c, c.ed - .016, .003, .002); M.hexbolt(c, [(s * x, y) for s in (-1, 1) for x, y in ((.265, .205), (.260, .295), (.130, .345))], .009, .0032); hazard(c, 0, .322, .22, .032); M.text(c, '212', .0, .232, .070, INK, 0, 'sans', .5, .55)
    m.both(unique=True, *[slab('pauldron', fp, po, 'uarm_l', lambda u, v: .007 * M.sm(.15, .14, abs(u)) * M.sm(.160, .172, v) * M.sm(.300, .288, v), .020, .007, (.075, .06), creases=[ang(fp, [(-25, .11), (-25, .35)]), ang(fp, [(25, .11), (25, .35)]), ang(fp, [(-75, .12), (-75, .34)]), ang(fp, [(75, .12), (75, .34)])], paint=plate(p_p, seed=40), dens=.85, back=True)]); m.both(slab('bonnet2', fp, soften(ang(fp, [(-86, .335), (86, .335), (76, .438), (40, .458), (-40, .458), (-76, .438)]), .014, 1), 'uarm_l', lambda u, v: -.030 - .22 * np.maximum(v - .36, 0), .014, .005, (.08, .08), paint=steel(lambda c: M.groove(c, c.ed - .012, .0024, .0016)), dens=.7))
    m.both(sweep('handle', geo.smooth_path([sp.P(np.array(a), np.array(x), h) for a, x, h in ((-14, .20, -.004), (-14, .20, .030), (14, .20, .030), (14, .20, -.004))], 7), .0085, 'uarm_l', (1, 0, 0), steel(), dens=.5, sides=5))
    # ---------------------------------------------------------- forearm drums, elbows, hands
    P = [.49, .53, .60, .68, .725]; fw = cloth.arm_facets(P, [(x, 1.433, -.066) for x in P], [(b, [.088, .098, .098, .088, .078]) for b in range(0, 360, 45)], 14)
    A_ = np.linspace(0, 360, 13); G = np.stack([fw.P(A_, np.full(13, x), h) for x, h in ((.488, -.022), (.488, 0), (.530, .004), (.600, .004), (.680, .002), (.728, 0), (.728, -.024))]); m.both(geo.grid('drum', G, 'farm_l', plate(lambda c: ([M.groove(c, c.P[:, 0] - x, .0026, .002) for x in (.532, .678)], hazard(c, .30, .10, .10, .030), M.hexbolt(c, [(u, .20) for u in np.arange(.04, .62, .10)], .0065, .0024)), seed=50), angle=35, dens=.9)); m.parts[-2].F = orient(m.parts[-2], [.6, 1.433, -.066], 0); m.parts[-1] = m.parts[-2].mirror()
    m.both(lathe('elbow', [(.052, 0), (.052, .012), (.040, .022), (.020, .022), (.016, .016), (0, .016)], {'uarm_l': .5, 'farm_l': .5}, 10, K.look([0, 0, -1]), (.466, 1.437, -.150), paint=steel(), dens=.6)); m.both(K.fist([M.base('#1d1c1d', .62, 0, .15, .08), lambda c: M.over(c, M.sm(.014, .018, c.P[:, 1] - 1.4408) * M.sm(.03, .04, c.P[:, 0] - .7389), PAINT2, .44, .5), M.edges('#7f838b', .4, .8, .003, .6), M.grime('#0b0a0a', .6, .75)], 280, 1.28, bulk=.002, extra=lambda f: f.add(S.chbox(.034, .009, .042, .005).at(.062, .023, .010), .004)))
    # ---------------------------------------------------------- knees and shins
    kn = (S.chbox(.072, .080, .045, .024) & S.sphere(.110).scale(.86, 1.0, .72)).at(.094, .540, .072).cut(S.box(.034, .012, .02, .004).at(.094, .540, .150), .004); m.both(geo.solid('knee', kn, [.01, .44, .01], [.18, .64, .17], {'calf_l': .5, 'thigh_l': .5}, .004, 110, paint=plate(seed=60), dens=.8))
    T_ = [.14, .22, .32, .42, .50]; sn = cloth.facets(T_, [(.093, y, z) for y, z in zip(T_, (-.03, -.044, -.044, -.032, -.012))], [(0, [.110, .112, .120, .128, .126]), (55, [.10, .100, .108, .116, .114]), (-55, [.10, .100, .108, .116, .114]), (110, .11), (-110, .11), (180, .11)], 16); fs = on(sn, 0, .30); so = soften(ang(fs, [(-70, .17), (-26, .135), (26, .135), (70, .17), (78, .36), (58, .450), (-58, .450), (-78, .36)]), .014, 1); m.both(slab('shin', fs, so, 'calf_l', lambda u, v: .006 * M.sm(.035, .028, abs(u)), .016, .005, (.07, .09), creases=[ang(fs, [(-26, .1), (-26, .5)]), ang(fs, [(26, .1), (26, .5)])], paint=plate(lambda c: (M.groove(c, c.ed - .013, .0026, .0018), M.hexbolt(c, [(s * .085, y) for s in (-1, 1) for y in (.21, .38)], .007, .0026)), seed=70), dens=.85))
    T_ = [.60, .70, .80, .90]; th = cloth.facets(T_, [(.094, y, .010) for y in T_], [(b, [.126, .136, .142, .142]) for b in range(0, 360, 45)], 12); ft = on(th, 52, .75); m.both(slab('thigh', ft, soften(ang(ft, [(-44, .640), (44, .640), (50, .80), (36, .845), (-36, .845), (-50, .80)]), .014, 1), 'thigh_l', 0, .014, .005, (.08, .10), paint=plate(lambda c: M.groove(c, c.ed - .013, .0026, .0018), seed=80), dens=.7))
    head(m); pack(m); kits(m, f, cu, sp, fp, plate, steel, padded)
    m.tints = [(1, 1, 1), (1.12, 1.04, .9), (.92, .96, 1.1), (1.1, .95, 1.0)]; return m


def orient(p, c, ax):
    n = np.cross(p.V[p.F[:, 1]] - p.V[p.F[:, 0]], p.V[p.F[:, 2]] - p.V[p.F[:, 0]]); r = p.V[p.F].mean(1) - np.array(c, float); r[:, ax] = 0; return p.F if (n * r).sum() > 0 else p.F[:, ::-1]
def boot_x(f):
    f = f.add(S.chbox(.074, .036, .062, .016).at(.006, .076, .140), .006)
    for z in (-.075, -.045, -.015, .06, .09, .12, .15): f = f.cut(S.box(.2, .009, .006).at(0, 0, z), .003)
    return f


def head(m):
    f = S.rings([(1.535, .092, .100, 0, .004, 2.6), (1.58, .108, .128, 0, .002, 2.8), (1.66, .118, .140, 0, .0, 2.8), (1.74, .118, .140, 0, -.002, 2.6), (1.80, .102, .122, 0, -.006, 2.4), (1.842, .066, .082, 0, -.010, 2.2), (1.858, .030, .040, 0, -.012, 2)]).both(S.half([0, -.30, 1], -.366), .010); f = f.cut(S.box(.105, .026, .05, .006).at(0, 1.700, .150), .005)
    for s in (-1, 1):
        for i in range(3): f = f.cut(S.cyl(.0075, .05, 0, 'z').at(s * (.022 + .024 * i), 1.600, .13), .002)
    f = f.add(S.chbox(.016, .014, .10, .006).at(0, 1.846, -.010), .005); m.sym(geo.solid('helmet', f, [-.14, 1.52, -.16], [.14, 1.88, .16], 'head', .0038, 460, sym=True, share=True, paint=plate(lambda c: (M.groove(c, abs(c.P[:, 0]) - .066, .0024, .0016), M.groove(c, c.P[:, 1] - 1.765, .0022, .0014)), seed=90), dens=1.25)); q = cloth.facets([1.66, 1.74], [(0, 1.66, 0), (0, 1.74, 0)], [(0, .124), (40, .124), (-40, .124), (90, .110), (-90, .110)], 24); g = on(q, 0, 1.70); m.add(slab('lightbar', g, soften([(-.102, 1.679), (.102, 1.679), (.102, 1.721), (-.102, 1.721)], .006, 1), 'head', .0, .008, .002, (.030, .1), paint=bar, size=(.190, .030), cy=1.700, dens=1.1))
    # collar and cage
    m.add(cloth.ring_shell('collar', [(1.455, .222, .214, -.030), (1.500, .212, .206, -.028), (1.560, .202, .198, -.022), (1.592, .197, .194, -.018)], 'spine3', 24, .020, 2.7, plate(lambda c: (M.groove(c, c.v - .062, .0026, .0018), M.hexbolt(c, [(u, .100) for u in np.arange(.06, 1.3, .115)], .0075, .0026)), seed=95), front=lambda a: np.exp(-(((a + 180) % 360 - 180) / 48) ** 4), front_drop=.052, dens=.85))
    ring = lambda y, r, a0, a1, n: [np.array([np.sin(np.radians(a)) * r, y, np.cos(np.radians(a)) * r * .98 - .018]) for a in np.linspace(a0, a1, n)]
    top = ring(1.800, .194, 0, 360, 17); m.add(sweep('cage_top', top, .0095, 'spine3', (0, 1, 0), steel(), caps=False, sides=5, dens=.5))
    for a in (30, 72, 120, 163): q = np.radians(a); b = np.array([np.sin(q) * .186, 1.560 - .02 * (a < 50), np.cos(q) * .182 - .018]); mid = np.array([np.sin(q) * .218, 1.680, np.cos(q) * .213 - .018]); t = np.array([np.sin(q) * .194, 1.800, np.cos(q) * .190 - .018]); m.both(sweep(f'cage{a}', [b, mid, t], .0085, 'spine3', (np.cos(q), 0, -np.sin(q)), steel(), caps=False, sides=5, dens=.45))


def pack(m):
    M_ = K.look([0, 0, -1]); m.add(K.boxy('packframe', .30, .36, .060, 'spine3', M_, (0, 1.315, -.214), .030, .010, plate(lambda c: (M.groove(c, c.ed - .016, .0026, .0018), M.hexbolt(c, [(s * .125, y) for s in (-1, 1) for y in (-.145, .145)], .008, .003), M.text(c, 'COOLANT', 0, -.158, .016, INK, 0, 'mono', .5, .7)), seed=99), dens=.8))
    for s in (1, -1):
        x = s * .082; m.add(lathe(f'tank{s}', [(.052, -.150), (.052, .150)], 'spine3', 12, K.look([0, 1, 0], [0, 0, 1]), (x, 1.320, -.302), paint=cool, dens=.9)); 
        for y, sg in ((1.470, 1), (1.170, -1)): m.add(lathe(f'cap{s}{sg}', [(.058, 0), (.061, .006), (.061, .034), (.050, .050), (.022, .054), (.020, .070), (0, .070)], 'spine3', 12, K.look([0, sg, 0], [0, 0, 1]), (x, y - sg * .004, -.302), paint=steel(), dens=.6))
        m.add(sweep(f'hose{s}', geo.smooth_path([(x, 1.535, -.302), (x + s * .012, 1.590, -.270), (x + s * .055, 1.570, -.190), (x + s * .095, 1.500, -.120), (x + s * .105, 1.440, -.060)], 7), .0145, 'spine3', (0, 0, 1), rubber(lambda c: (setattr(c, 'h', c.h + .003 * np.cos(c.v / .012 * 2 * np.pi)))), sides=6, caps=False, dens=.5))
    for y in (1.235, 1.405): m.add(K.boxy(f'yoke{y}', .270, .020, .020, 'spine3', M_, (0, y, -.345), .006, .004, steel(), dens=.5))


def kits(m, f, cu, sp, fp, plate, steel, padded):
    # 1: dozer blade over the brow and a tool bar on the chest
    m.add(slab('visorplate', geo.curved(.16, K.look([0, .22, 1]), (0, 1.790, .134)), soften([(-.115, -.028), (.115, -.028), (.105, .030), (-.105, .030)], .010, 1), 'head', .010, .013, .004, (.045, .07), paint=plate(lambda c: hazard(c, 0, 0, .18, .024), seed=101), back=True, kit=1, dens=.9))
    m.both(K.boxy('lampbox', .070, .052, .046, 'spine3', K.look([.25, .1, 1]), (.150, 1.452, .172), .010, .006, plate(lambda c: (M.groove(c, M.rect(c, 0, 0, .046, .030, .004), .002, .0014), M.over(c, 1 - M.sm(-.0008, .0008, M.rect(c, 0, 0, .040, .024, .003)), '#ffffff', .2, 0, .55)), seed=102), kit=1, dens=.8))
    # 2: slabs stacked on the left shoulder
    for i, (h, w) in enumerate([(.026, .30), (.048, .24)]): m.add(slab(f'stack{i}', fp, soften(ang(fp, [(-w * 170, .15), (w * 170, .15), (w * 160, .30), (-w * 160, .30)]), .014, 1), 'uarm_l', h, .016, .005, (.08, .08), paint=plate(lambda c: M.hexbolt(c, [(-.05, .19), (.05, .19), (-.05, .27), (.05, .27)], .008, .003), seed=110 + i, c0=PAINT2), kit=2, dens=.8))
    # 3: bandolier of drum rounds
    m.add(K.strap('bandolier', [(-46, 1.47), (-30, 1.40), (-8, 1.30), (18, 1.20), (44, 1.12), (70, 1.07)], .070, .008, 'spine3', wrap=cu.mod(lambda a, l, r: r + .016), paint=padded('#3a3024', q=0), kit=3, n=9, dens=.6)); p = m.parts[-1]; p.W = body.relax(body.weights(p.V, ('spine1', 'spine2', 'spine3')), p.F, 2, p.V)
    for i, (a, y) in enumerate([(-34, 1.418), (-19, 1.350), (-3, 1.280), (14, 1.216), (31, 1.158)]): m.add(lathe(f'round{i}', [(.0235, 0), (.0235, .030), (.018, .038), (0, .038)], 'spine3' if y > 1.27 else 'spine2', 9, *K.on_wrap(cu, a, y, .022), paint=[M.base(BRASS, .32, 1, .1, .1), lambda c: M.groove(c, c.v - .022, .002, .0012), M.grime('#1a1208', .6, .6)], kit=3, dens=.7))
    # 4: neck guard and a stowed riot bar
    m.add(slab('nape', on(cloth.facets([1.56, 1.88], [(0, 1.56, -.018), (0, 1.88, -.018)], [(b, .226) for b in range(0, 360, 30)], 10), 180, 1.7), soften(np.array([(-.235, 1.575), (.235, 1.575), (.225, 1.76), (.12, 1.845), (-.12, 1.845), (-.225, 1.76)]), .016, 1), 'spine3', 0, .014, .005, (.08, .10), paint=plate(lambda c: (M.groove(c, c.ed - .014, .0026, .0018), M.text(c, 'STAND CLEAR', 0, 1.66, .026, INK, 0, 'sans', .5, .6)), seed=120), back=True, kit=4, dens=.7))
