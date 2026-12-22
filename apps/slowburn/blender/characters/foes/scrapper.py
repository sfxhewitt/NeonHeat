"""Rustmouth scrapper: layered oilskins, a cut-down drum lid for a shoulder, a welding mask with one acid triangle, tools, rope, rubber boots."""
import numpy as np
from nhf import body, cloth, geo, mats as M, rig, sdf as S, shared as K
from nhf.geo import slab, on, ang, flat, soften, lathe, sweep
from nhf.model import Model

OIL, OIL2, TAR, STEEL, ACID, ROPE, HIDE, RUB = '#302f1e', '#251e17', '#1d1c1c', '#565553', '#b3bd1c', '#8b7a56', '#432e1f', '#161615'
EXTRA = [dict(name='coat_bl1', parent='hips', head=[.105, .955, -.150]), dict(name='coat_bl2', parent='coat_bl1', head=[.125, .790, -.190]), dict(name='coat_br1', parent='hips', head=[-.105, .955, -.150]), dict(name='coat_br2', parent='coat_br1', head=[-.125, .790, -.190])]


# ------------------------------------------------------------------ painters
def oilskin(c0=OIL, *extra, wet=1.0):
    def cracks(c): f1, f2, k = c.w(34, 4); e = np.exp(-((f2 - f1) / .06) ** 2); m = e * M.sm(-.1, .4, c.n(7, 3, 12)); M.over(c, m * .35, M.col(c0) * 1.9, .6); c.h -= .00012 * m
    def crest(c): n = c.n(26, 4, 8); M.over(c, M.sm(.1, .55, n + .35 * c.N[:, 1]) * .28, M.col(c0) * 1.7, .5)
    return [M.base(c0, .38, 0, .20, .12, 9), crest, cracks, *extra, M.grime('#0e0b08', .75, .6, .55, 8), M.drips('#0d0b08', .45, .18, 55, 3.0, 2), M.wetfilm(.72 * wet, .15, .28, 5), M.beads(.0008, 88, .38, .08)]
canvas = lambda c0=TAR, *e: [M.base(c0, .72, 0, .16, .08, 16), M.bumps(.00035, 160, 2), *e, M.grime('#1b140d', .7, .85, .60), M.wetfilm(.5, .3, .3)]
def rusty(*extra, paint=None, seed=0):
    def rust(c): n = c.n(13, 6, 30 + seed); m = M.sm(-.05, .35, n + .4 * (1 - c.ao)); M.over(c, m, '#4a2411', .85, .15); M.over(c, M.sm(.25, .5, n) * .8, '#7a3b16', .9, 0); c.h += .0004 * c.n(90, 3, 3) * m
    def coat(c):
        if paint is None: return
        n = c.n(16, 5, 60 + seed); m = M.sm(.02, .07, .16 - n * .9 - 1.1 * c.wear(.012)); M.over(c, m, paint, .45, 0, h=.0005)
    return [M.base(STEEL, .42, 1.0, .12, .12, 18), rust, coat, *extra, M.edges('#a8a49c', .30, 1.0, .004, .8), M.scratches('#96928a', .5, .34, 1, 9, .5), M.grime('#150e08', .7, .8, .1), M.drips('#3a1c0c', .55, .6, 60, 3.5, 5), M.beads(.0007, 95, .3)]
rubber = lambda *e: [M.base(RUB, .46, 0, .12, .10), *e, M.grime('#2a2018', .55, .85, .16), M.wetfilm(.6, .14, .2), M.beads(.0008, 90, .4)]
leather = lambda *e: [M.base(HIDE, .58, 0, .22, .10, 12), M.bumps(.0004, 85, 3), *e, M.grime('#120c07', .75, .8, .1), M.edges('#8a6642', .6, 0, .004, .5), M.wetfilm(.5, .25, .3)]
def rope_p(c): t = (c.v / .018 + c.u / (c.part.info.get('girth', .05)) * 1.0) % 1; w = abs(np.sin(t * np.pi)); c.rgb = M.col(ROPE) * (.45 + .75 * w + .15 * c.n(120, 3))[:, None]; c.rough[:] = .9; c.h += .003 * w; M.grime('#1d150c', .7, .9)(c)
def lens(c): M.over(c, np.ones(c.n_), '#f4ff9a', .2, 0, 1.0)


def build():
    m = Model('scrapper', 1024, EXTRA, [['coat_bl1', 'coat_bl2'], ['coat_br1', 'coat_br2']]); X = {e['name']: 22 + i for i, e in enumerate(EXTRA)}
    # ---------------------------------------------------------- trousers, boots
    bend = lambda l0, w, b=.25: (lambda a, l: b + (1 - b) * np.exp(-((l - l0) / w) ** 2))
    tl = cloth.table(body.leg, .285, .955, lambda a, l: .034 + .022 * np.exp(-((l - .41) / .09) ** 2) - .024 * M.sm(.35, .285, l) + .014 * np.exp(-((l - .70) / .12) ** 2), [cloth.creases(.018, 5, 13, 6, bend(.50, .13, .5)), cloth.diamonds(.014, 4, .085, 7, bend(.41, .09, .2))])
    m.both(cloth.cloth('trousers', tl, 13, [0, .06, .14, .22, .30, .38, .47, .60, .78, 1], cloth.leg_w, canvas(), dens=.8))
    m.add(geo.solid('crotch', S.ellipsoid(.095, .085, .115).at(0, .875, -.005), [-.12, .77, -.13], [.12, .98, .13], 'hips', .006, 60, paint=canvas(), dens=.5))
    m.both(K.boot(rubber(lambda c: M.over(c, M.sm(.040, .036, c.P[:, 1]), '#6d6750', .8, 0), lambda c: M.over(c, np.exp(-((c.P[:, 1] - .047) / .004) ** 2), '#0c0c0c', .4)), 270, .345, (.074, .080), .036, 1.05, .012, extra=boot_x, width=1.14, dens=.95))
    # ---------------------------------------------------------- coat
    hem = lambda a: .535 + .022 * np.sin(np.radians(a * 2 + 40)) + .014 * np.sin(np.radians(a * 3 + 10)) - .035 * np.exp(-(((a - 195 + 180) % 360 - 180) / 50) ** 2)
    def ease(a, l): f = np.cos(np.radians(a)); return .052 + .030 * np.exp(-((l - 1.15) / .11) ** 2) * np.maximum(f, -.3) - .016 * np.exp(-((l - .995) / .035) ** 2) + .112 * M.sm(1.0, .50, l) ** 1.1 + .012 * np.exp(-((l - .90) / .05) ** 2)
    tb = cloth.table(body.torso, 1.505, hem, ease, [cloth.creases(.016, 4, 12, 2, lambda a, l: .35 + .65 * np.exp(-((l - 1.06) / .09) ** 2) + .3 * np.exp(-((l - 1.36) / .06) ** 2)), cloth.flutes(.034, 6, 1.1, 1, .35, 1.5), cloth.lumps(.008, 6, 4)])
    def coat_w(P, W):
        W = np.c_[W, np.zeros((len(W), len(EXTRA)))]; k = M.sm(.99, .90, P[:, 1]); s = M.sm(-.07, .07, P[:, 0]); th = M.sm(.93, .66, P[:, 1]) * .62; bk = M.sm(.03, -.09, P[:, 2]); lo = M.sm(.86, .68, P[:, 1]); S_ = np.zeros_like(W); S_[:, 0] = 1 - th; S_[:, rig.B['thigh_l']] = th * s; S_[:, rig.B['thigh_r']] = th * (1 - s); B = np.zeros_like(W)
        for n, q in (('l', s), ('r', 1 - s)): B[:, X[f'coat_b{n}1']] = q * (1 - lo) * .85; B[:, X[f'coat_b{n}2']] = q * lo * .85; B[:, rig.B[f'thigh_{n}']] += q * .15
        S_ = S_ * (1 - bk)[:, None] + B * bk[:, None]; return W * (1 - k)[:, None] + S_ * k[:, None]
    def coat_p(c):
        a = c.q[:, 0] * 360; a = (a + 180) % 360 - 180; y = c.P[:, 1]; r = np.hypot(c.P[:, 0], c.P[:, 2]); x = np.radians(a - 14) * r; e = np.exp(-(x / .0035) ** 2); c.h += .0035 * M.sm(.004, -.004, x) * M.sm(-.075, -.066, np.radians(a + 14) * r - .0); c.rgb *= (1 - .55 * e)[:, None]
        for d in (.010,): c.rgb *= (1 - .3 * np.exp(-((x + d) / .0012) ** 2) * (np.sin(y / .006 * np.pi) > -.2))[:, None]
        for yy in (1.40, 1.28, 1.16, .90, .78, .66): q = np.maximum(abs(x + .018) - .024, abs(y - yy) - .007); M.over(c, 1 - M.sm(-.001, .001, q), '#6b5a3b', .8, 0, h=.003)
        for aa in (98, -98, 180): M.groove(c, np.radians((a - aa + 180) % 360 - 180) * r, .003, .0018, .45)
    t = cloth.cloth('coat', tb, 24, [0, .13, .26, .38, .47, .525, .58, .68, .79, .90, 1], 'hips', oilskin(OIL, coat_p), hem=(0, .010), lip=.05, dens=1.0); m.add(cloth.fit(t, cloth.TORSO, 3, coat_w))
    # sleeves, wide and slumped
    ta = cloth.table(body.arm, .150, .705, lambda a, l: .026 + .014 * np.exp(-((l - .42) / .12) ** 2) + .012 * M.sm(.58, .70, l) + .010 * np.cos(np.radians(a - 180)) * np.exp(-((l - .45) / .15) ** 2), [cloth.creases(.017, 6, 16, 3, bend(.47, .12, .4)), cloth.diamonds(.010, 5, .07, 14, bend(.42, .14, .25))])
    m.both(cloth.cloth('sleeve', ta, 13, [0, .1, .2, .31, .42, .51, .58, .65, .75, .87, 1], cloth.arm_w, oilskin(OIL), hem=(0, .008), lip=.03, dens=.9))
    # mantle: one skin over chest, back and shoulders
    sk = S.rings([(1.0, .205, .180, 0, .005, 2.3), (1.25, .222, .198, 0, .0, 2.3), (1.38, .215, .200, 0, -.020, 2.3), (1.46, .180, .172, 0, -.034, 2.2), (1.515, .110, .116, 0, -.028, 2.1), (1.60, .098, .104, 0, -.02, 2)]).add(S.capsule([.13, 1.447, -.066], [.60, 1.435, -.068], .104, .098).mx(), .12)
    st = lambda P, a: np.maximum(1.215 + .016 * np.sin(np.radians(a * 2 + 60)) - .025 * (np.cos(np.radians(a)) < 0) - P[..., 1], abs(P[..., 0]) - .355 - .012 * np.sin(np.radians(a * 3)))
    mt = cloth.drape(sk, [0, 1.36, -.03], [0, 1, 0], [0, 0, 1], [1, 0, 0], 26, 150, st, [cloth.flutes(.017, 8, .4, 1, .25, 1.3), cloth.creases(.007, 5, 9, 23), cloth.lumps(.006, 9, 5)])
    p = cloth.cloth('mantle', mt, 28, [0, .2, .4, .6, .8, 1], 'spine3', oilskin(OIL2, mantle_p, wet=1.1), hem=(0, .012), lip=.02); W = body.weights(p.V, ('spine2', 'spine3', 'clav_l', 'clav_r', 'uarm_l', 'uarm_r')); W = body.relax(W, p.F, 5, p.V); p.W = W / W.sum(1, keepdims=True); m.add(p)
    # collar roll and scarf
    sc = S.torus(.078, .030).warp(lambda q: q * [1, 1, .95]).at(0, 1.535, -.018).disp(lambda q: .006 * np.sin(np.arctan2(q[..., 0], q[..., 2]) * 7 + q[..., 1] * 60)); sc = sc.add(S.torus(.066, .026).rot('x', 12).at(0, 1.575, -.012), .012)
    m.add(geo.solid('scarf', sc, [-.13, 1.48, -.14], [.13, 1.625, .11], {'neck': .7, 'spine3': .3}, .005, 170, paint=canvas('#4a2f1c', lambda c: M.bumps(.0012, 45, 3)(c)), dens=.85))
    # ---------------------------------------------------------- hands
    cuff = lathe('gauntlet', [(.050, 0), (.055, .02), (.066, .085), (.071, .115), (.067, .117), (.056, .07)], 'farm_l', 12, K.look([-1, 0, 0], [0, 1, 0]), (.742, 1.436, -.065), paint=leather(lambda c: (M.groove(c, c.v - .100, .002, .0012), M.groove(c, c.v - .022, .003, .002))), dens=.9); m.both(cuff); m.both(K.fist(leather(lambda c: M.over(c, M.sm(.44, .5, c.n(6, 2, 5)) * .5, '#6b4a2c', .6)), 260, 1.22, cuff=False, bulk=.001))
    # ---------------------------------------------------------- salvage: shoulder lid, bracer, shin plate
    Mz = K.look([.14, 1, -.02], [0, 0, 1]); R = .118; lid = lambda u, v: .012 * M.sm(R - .012, R - .020, np.hypot(u, v)) + .016 * M.sm(.052, .044, np.hypot(u, v)); an = np.radians(np.arange(0, 360, 24)); o = np.stack([np.cos(an), np.sin(an) * 1.06], 1) * R; o[(o[:, 0] > .07) & (o[:, 1] < -.03)] *= .80
    def lid_p(c):
        r = np.hypot(c.u, c.v); M.rivet(c, [(np.cos(q) * .101, np.sin(q) * .106) for q in np.radians(np.arange(10, 360, 30))], .0055, .0022, '#7a746a', 1, .4); w = M.sm(.42, .05, c.n(26, 4, 3)); d = M.tri(c, 0, -.006, .088); M.over(c, (1 - M.sm(-.001, .001, abs(d + .009) - .0075)) * w, ACID, .5, 0); M.over(c, (1 - M.sm(-.001, .001, abs(r - .108) - .003)) * w * .6, ACID, .5, 0)
    m.add(slab('lid', geo.dome(.17, .21, Mz, (.232, 1.560, -.066)), o, 'uarm_l', lid, .008, .003, (.05, .05), paint=rusty(lid_p, paint='#20262b'), back=True, dens=1.15))
    m.add(K.strap('lid_strap', [(-150, .235), (-90, .225), (-60, .222)], .028, .005, 'uarm_l', wrap=body.arm.mod(lambda a, l, r: r + .045), paint=leather(), n=5, dens=.6))
    P = [.50, .56, .62, .68]; fa = cloth.arm_facets(P, [(x, 1.434, -.068) for x in P], [(0, [.074, .076, .078, .082]), (60, [.076, .078, .080, .084]), (-60, [.076, .080, .080, .084]), (120, .078), (-120, .078), (180, .074)], 14); ff = on(fa, -20, .60)
    br = soften(ang(ff, [(-104, .505), (-30, .488), (70, .50), (96, .53), (88, .66), (30, .690), (-60, .684), (-104, .655)]), .010, 1)
    def br_p(c): M.rivet(c, [(x, y) for x in (-.125, .105) for y in (.53, .59, .65)], .005, .002, '#7a746a', 1, .4); s = (c.u + c.v) / .034 % 1; M.over(c, (s < .5) * (1 - M.sm(-.001, .001, M.rect(c, -.01, .60, .15, .062))) * M.sm(.25, -.05, c.n(22, 5, 4)), '#131210', .6, 0)
    q = slab('bracer', ff, br, 'farm_l', lambda u, v: .003 * np.sin(v / .028 * 2 * np.pi), .007, .0025, (.045, .035), paint=rusty(br_p, paint='#a8761c', seed=4), back=True); m.add(q.mirror('bracer', unique=True))
    T_ = [.13, .22, .32, .42, .50]; sn = cloth.facets(T_, [(.092, y, -.04 + .02 * (y > .45)) for y in T_], [(0, [.090, .092, .104, .116, .118]), (55, [.078, .080, .092, .10, .10]), (-55, [.078, .080, .092, .10, .10]), (110, .09), (-110, .09), (180, .1)], 16); fs = on(sn, 0, .32)
    q = slab('shinplate', fs, soften(ang(fs, [(-58, .20), (-10, .175), (50, .19), (62, .40), (30, .475), (-40, .465), (-62, .42)]), .012, 1), 'calf_l', lambda u, v: .004 * M.sm(.012, .006, abs(u)), .007, .003, (.05, .08), paint=rusty(lambda c: (M.rivet(c, [(-.07, .23), (.07, .23), (-.07, .42), (.065, .43)], .005, .002, '#7a746a', 1, .4), M.text(c, 'HULL 9', 0, .33, .022, '#b9b4a2', 90, 'mono', .7, .6)), paint='#2f4a4d', seed=8), back=True, dens=.9); m.add(q)
    for y in (.25, .40): m.add(K.strap(f'shinstrap{y}', [(70, y), (130, y), (180, y), (230, y), (290, y)], .022, .005, 'calf_l', wrap=body.leg.mod(lambda a, l, r: r + .052), paint=leather(), n=7, dens=.5))
    # ---------------------------------------------------------- belt and tools
    hw = cloth.facets([.90, .95, 1.0, 1.06], [(0, .90, -.004), (0, .95, -.004), (0, 1.0, .0), (0, 1.06, .004)], [(0, [.172, .160, .150, .156]), (45, [.182, .172, .160, .165]), (-45, [.182, .172, .160, .165]), (90, [.196, .185, .172, .175]), (-90, [.196, .185, .172, .175]), (135, [.186, .172, .162, .166]), (-135, [.186, .172, .162, .166]), (180, [.178, .160, .148, .152])], 12)
    A_ = np.linspace(-180, 180, 21); sag = lambda a: .995 - .016 * np.cos(np.radians(a - 60)); G = np.stack([hw.P(A_, sag(A_) + dy, h) for dy, h in ((-.026, .0), (-.026, .008), (.026, .008), (.026, .0))]); m.add(geo.grid('belt', G, 'hips', leather(lambda c: (M.groove(c, abs(c.v - .034) - .020, .0012, .0008), M.rivet(c, [(x, .034) for x in np.arange(.03, 1.3, .055)], .005, .0022, '#8a8474', 1, .4))), angle=40, dens=.85))
    bx = lambda *a, **k: K.boxy(*a, **k)
    m.add(bx('buckle', .070, .064, .014, 'hips', *K.on_wrap(hw, 4, .980, .006), .010, .004, rusty(lambda c: (M.sunk(c, M.rect(c, 0, 0, .040, .034, .004), .004), M.groove(c, c.u, .0025, .002)), seed=3)))
    flap = lambda c: (M.groove(c, c.v - .010, .0022, .0018), M.rivet(c, [(0, -.004)], .006, .002, '#8a8474', 1, .4), M.groove(c, M.rect(c, 0, 0, c.part.info['size'][0] - .012, c.part.info['size'][1] - .012, .006), .0012, .0007, .35))
    for i, (a, w, h, d) in enumerate([(52, .078, .090, .046), (-74, .092, .110, .052), (-128, .080, .084, .050)]): M_, t_ = K.on_wrap(hw, a, .958, .006); m.add(bx(f'pouch{i}', w, h, d, 'hips', M_ @ S.rotm([0, 0, 1], (-5, 4, 6)[i]), t_, .014, .009, leather(flap) if i != 1 else canvas('#3b3a2c', flap), size=(w, h), dens=.8, round_=1))
    wr = [(-.012, -.090), (.012, -.090), (.010, .050), (.026, .066), (.028, .092), (.012, .104), (.010, .082), (-.010, .082), (-.012, .104), (-.028, .092), (-.026, .066), (-.010, .050)]; M_, t_ = K.on_wrap(hw, 96, .895, .024); m.add(slab('spanner', flat(M_ @ S.rotm([0, 0, 1], 174), t_), wr, 'hips', .012, .012, .003, (.2, .2), paint=rusty(lambda c: M.sunk(c, M.rect(c, 0, -.025, .010, .10, .004), .002), seed=6), back=True, dens=.8))
    bar = geo.smooth_path([(-.150, 1.045, -.165), (-.110, .92, -.196), (-.055, .74, -.226), (-.045, .705, -.248)], 6); m.add(sweep('prybar', bar, .0085, {'hips': 1}, (0, 0, 1), rusty(paint='#5a1710', seed=2), dens=.7, sides=5))
    # rope: a slung coil and its tail
    M_, t_ = K.on_wrap(hw, 136, .905, .030)
    for i, (r, off, s) in enumerate([(.066, 0, 0), (.060, .017, 16)]):
        an = np.linspace(0, 2 * np.pi, 13); ring = np.stack([np.cos(an) * r, np.sin(an) * r * 1.35, np.full(13, off) + .006 * np.sin(an * 2 + i)], 1) @ (M_ @ S.rotm([0, 0, 1], s)).T + t_; m.add(sweep(f'coil{i}', ring, .0125, 'hips', M_[:, 2], rope_p, dens=.7, sides=5, caps=False, girth=.078))
    # ---------------------------------------------------------- head
    head(m)
    kits(m, bx, hw, flap)
    return m


def boot_x(f):
    fold = S.cone(.080, .076, .024, .006).scale(1, 1, 1.12).at(.004, .318, -.044); f = f.add(fold, .004)
    for z in (-.06, -.02, .06, .10, .14): f = f.cut(S.box(.2, .007, .007).at(0, 0, z), .003)
    return f


def mantle_p(c):
    a, t = c.q[:, 0] * 360 % 360, c.q[:, 1]; P = c.P; M.groove(c, (1 - t) * .34 - .016, .0016, .001, .4); M.over(c, M.sm(.25, .5, c.n(5, 3, 44)) * .5, '#3b352a', .5); af = (a + 180) % 360 - 180; x = np.radians(af - 7) * np.hypot(P[:, 0], P[:, 2] + .03); c.h += .003 * M.sm(.004, -.004, x) * (abs(af) < 40); M.over(c, np.exp(-(x / .003) ** 2) * .7, '#0c0a08', .8)
    d = np.maximum(abs(P[:, 0] - .11) - .042, abs(P[:, 1] - 1.36) - .036); k = (P[:, 2] < 0) * (1 - M.sm(-.001, .001, d)); M.over(c, k, '#4a4630', .6, 0, h=.0012); M.over(c, (P[:, 2] < 0) * np.exp(-((d + .004) / .0012) ** 2) * (np.sin((P[:, 0] + P[:, 1]) / .004 * np.pi) > 0), '#8a7b50', .8)


def head(m):
    skull = S.ellipsoid(.094, .134, .116).at(0, 1.700, -.004).add(S.cyl(.070, .06, .01).at(0, 1.575, -.016), .04); m.sym(geo.solid('cowl', skull, [-.11, 1.52, -.14], [.11, 1.85, .13], 'head', .006, 130, sym=True, share=True, paint=canvas('#1b1a1a', lambda c: M.groove(c, abs(c.P[:, 0]) - .03, .002, .001)), dens=.7))
    L = [1.545, 1.60, 1.68, 1.76, 1.815]; hw = cloth.facets(L, [(0, y, -.004) for y in L], [(0, [.142, .156, .166, .160, .144]), (34, [.128, .148, .160, .156, .142]), (-34, [.128, .148, .160, .156, .142]), (78, [.104, .118, .128, .128, .120]), (-78, [.104, .118, .128, .128, .120]), (180, .13)], 22); f = on(hw, 0, 1.68)
    o = soften(ang(f, [(-17, 1.543), (17, 1.543), (40, 1.580), (74, 1.640), (84, 1.690), (80, 1.765), (44, 1.812), (-44, 1.812), (-80, 1.765), (-84, 1.690), (-74, 1.640), (-40, 1.580)]), .010, 1); T0 = (0, 1.694, .074)
    td = lambda u, v: S.poly2(np.stack(np.broadcast_arrays(u, v), -1), np.array([(T0[0] + T0[2] * np.cos(a), T0[1] + T0[2] * np.sin(a)) for a in np.radians([90, 210, 330])])); top = lambda u, v: .003 + .0085 * (M.sm(.003, .0, td(u, v)) - .85 * M.sm(-.0085, -.0115, td(u, v))) + .003 * M.sm(.010, .005, abs(u)) * M.sm(1.655, 1.645, v)
    def mask_p(c):
        d = td(c.u, c.v); M.over(c, M.sm(.0, -.002, d) * (d > -.011), '#45423d', .36, 1.0); M.rivet(c, [(sx * x, y) for sx in (-1, 1) for x, y in ((.100, 1.780), (.152, 1.738), (.152, 1.668), (.082, 1.604))], .005, .0022, '#8a8478', 1, .35)
        for i in range(3):
            for s in (-1, 1): q = M.rect(c, s * .036, 1.578 + i * .0115, .030, .0048, .0024, s * -14); M.sunk(c, q, .003); M.over(c, 1 - M.sm(-.0006, .0006, q), '#040404', .9, 0)
        w = M.sm(.05, .0, d) * (d > 0); c.rgb = c.rgb * (1 - .35 * w)[:, None] + M.col('#2a2f52') * (w * .10)[:, None]  # heat tint round the window
        M.over(c, (1 - M.sm(-.001, .001, abs(c.v - 1.792) - .005)) * M.sm(.2, -.2, c.n(24, 4, 6)) * .7, ACID, .5, 0)
        g = M.sm(-.0125, -.0145, d); M.over(c, M.sm(-.0100, -.0115, d), '#0a0b06', .4, 0); M.over(c, g, '#f4ff9a', .2, 0, 1.0); c.emis *= 1 - .35 * g * np.exp(-((((c.v - T0[1]) / .013) % 1 - .5) / .07) ** 2)
    m.add(slab('mask', f, o, 'head', top, .010, .0035, (.036, .044), creases=[[(k * T0[2] * np.cos(a), T0[1] + k * T0[2] * np.sin(a)) for a in np.radians([90, 210, 330, 450])] for k in (1.0, .72)] + [ ang(f, [(-34, 1.55), (-34, 1.81)]), ang(f, [(34, 1.55), (34, 1.81)])], paint=rusty(mask_p, seed=12), back=True, dens=1.6))
    m.both(lathe('hinge', [(.024, 0), (.024, .012), (.019, .018), (.010, .018), (.010, .026), (0, .026)], 'head', 10, K.look([1, 0, 0]), (.112, 1.722, -.006), paint=rusty(seed=5), dens=.9)); m.add(K.strap('headband', [(80, 1.745), (125, 1.752), (180, 1.758), (235, 1.752), (280, 1.745)], .030, .005, 'head', wrap=cloth.facets([1.70, 1.80], [(0, 1.70, -.004), (0, 1.80, -.004)], [(a, .112) for a in range(0, 360, 45)], 8), paint=leather(), n=9, dens=.7))


def kits(m, bx, hw, flap):
    # 1: hood up
    hs = S.ellipsoid(.143, .163, .158).at(0, 1.716, -.002).add(S.ellipsoid(.130, .120, .118).at(0, 1.555, -.045), .05).add(S.capsule([0, 1.795, -.090], [0, 1.735, -.190], .066, .024), .07).add(S.capsule([0, 1.850, .080], [0, 1.868, -.02], .030, .030), .05); rim = lambda a: 55 + 7 * (1 - np.cos(np.radians(a))) / 2 + 3 * np.sin(np.radians(a)) ** 2
    ht = cloth.drape(hs, [0, 1.70, -.02], [0, 0, 1], [0, 1, 0], [1, 0, 0], rim, 179.7, None, [cloth.creases(.007, 6, 12, 5, lambda a, l: .3 + .7 * M.sm(.05, .25, l)), cloth.lumps(.004, 9, 2)]); m.add(cloth.cloth('hood', ht, 18, [0, .09, .22, .38, .55, .72, .88, 1], {'head': .85, 'neck': .15}, oilskin(OIL2, lambda c: (M.groove(c, c.q[:, 1] * .3 - .018, .0016, .001, .4), M.groove(c, (abs(c.P[:, 0]) + (c.P[:, 1] < 1.7)), .0022, .0014))), hem=(.012, 0), lip=.022, kit=1))
    # 2: sou'wester
    A_ = np.linspace(0, 360, 19); qa = np.radians(A_); cx, sx = np.cos(qa), np.sin(qa); back = np.clip(-cx, 0, 1); rows = []
    for r, y in ((.0, 1.918), (.055, 1.911), (.095, 1.882), (.114, 1.838), (.121, 1.808)): rows.append(np.stack([sx * r * .93, np.full(19, y), cx * r * 1.14 - .012], 1))
    for k in (.4, 1.0): r = .121 + (.066 + .060 * back ** 1.5 - .018 * np.clip(cx, 0, 1)) * k; rows.append(np.stack([sx * r * .95, 1.808 - k * (.016 + .070 * back) + .006 * np.sin(qa * 4 + 1) * k, cx * r * 1.08 - .012], 1))
    e = rows[-1]; rows += [e - [0, .009, 0], rows[-2] * [.99, 1, .99] - [0, .010, 0], rows[4] * [.95, 1, .95] - [0, .008, 0]]; ht = geo.grid('souwester', np.array(rows), 'head', oilskin('#48431a', lambda c: [M.groove(c, c.v - y, .0014, .0007, .3) for y in (.155, .172, .19, .207, .224, .241)] + [M.groove(c, ((c.u + .02) % .118) - .02, .002, .0012) if False else None]), kit=2, angle=60); n = np.cross(ht.V[ht.F[:, 1]] - ht.V[ht.F[:, 0]], ht.V[ht.F[:, 2]] - ht.V[ht.F[:, 0]]); ht.F = ht.F if n[:18, 1].sum() > 0 else ht.F[:, ::-1]; m.add(ht)
    # 3: pot helmet cut from a buoy, with a fin, and a gas bottle on the back
    pot = (S.ellipsoid(.132, .118, .150).at(0, 1.762, -.012).shell(.008) & S.half([0, -1, 0], -1.760)).add(S.torus(.135, .0075).scale(.97, 1, 1.10).at(0, 1.763, -.012), .003).add(S.box(.006, .030, .110, .003).at(0, 1.870, -.02) & S.ellipsoid(.05, .140, .165).at(0, 1.765, -.012), .006)
    m.sym(geo.solid('pot', pot, [-.17, 1.74, -.19], [.17, 1.93, .17], 'head', .0045, 380, sym=True, share=True, kit=3, paint=rusty(lambda c: M.over(c, (1 - M.sm(-.001, .001, abs(c.P[:, 1] - 1.80) - .010)) * M.sm(.25, -.1, c.n(20, 5, 2)), ACID, .5, 0), paint='#521d12', seed=20), dens=.9))
    btl = [(0, 0), (.040, .004), (.056, .022), (.058, .05), (.058, .30), (.050, .335), (.026, .360), (.022, .385), (.030, .388), (.030, .410), (0, .412)]; m.add(lathe('bottle', btl, 'spine3', 11, K.look([.10, 1, -.05], [0, 0, 1]), (-.045, 1.055, -.262), paint=rusty(lambda c: (M.over(c, (1 - M.sm(-.001, .001, abs(c.v - .27) - .016)) * M.sm(.3, 0, c.n(24, 4, 3)), ACID, .5, 0), [M.over(c, 1 - M.sm(-.001, .001, abs(c.v - y) - .011), '#1c1916', .6, 0, h=.002) for y in (.12, .34)]), paint='#27433f', seed=14), kit=3, dens=.8))
    # 4: knitted cap and a slung bandolier of rope
    cap = (S.ellipsoid(.106, .108, .126).at(0, 1.775, -.010).add(S.torus(.106, .017).scale(.96, 1, 1.14).at(0, 1.772, -.008), .004) & S.half([0, -1, 0], -1.752)).disp(lambda p: .0025 * np.cos(np.arctan2(p[..., 0], p[..., 2] + .01) * 26)); m.sym(geo.solid('knitcap', cap, [-.14, 1.74, -.16], [.14, 1.90, .15], 'head', .0045, 260, sym=True, share=True, kit=4, paint=canvas('#47201a', lambda c: M.bumps(.0012, [60, 150, 60], 2)(c)), dens=.95))
    tw = body.torso.mod(lambda a, l, r: r + .072 + .01 * np.exp(-((l - 1.36) / .1) ** 2)); pts = [(-60, 1.505), (-40, 1.43), (-12, 1.32), (20, 1.20), (55, 1.10), (95, 1.05), (135, 1.09), (170, 1.20), (205, 1.33), (240, 1.44), (268, 1.505)]; q = geo.smooth_path(np.c_[pts, np.zeros(11)], 20)
    for i, dy in enumerate((0, .026)): P = tw.P(q[:, 0], q[:, 1] - dy * np.cos(np.radians(q[:, 0])) * .5 - dy, .006 * (1 - i)); r = sweep(f'sling{i}', P, .0125, 'spine3', (0, 0, 1), rope_p, 4, .55, sides=5, caps=False, girth=.078); r.W = body.relax(body.weights(r.V, ('spine1', 'spine2', 'spine3')), r.F, 3, r.V); m.add(r)
