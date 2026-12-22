"""Velvet Choir turncoat: black-violet tails over lacquer, a collar like a lily, a blank lacquer face mended with gold, and a ring of light behind it."""
import numpy as np
from nhf import body, cloth, geo, mats as M, rig, sdf as S, shared as K
from nhf.geo import slab, on, ang, flat, soften, lathe, sweep
from nhf.model import Model

WOOL, SATIN, LACQ, GOLD, PLUM, SHIRT, WINE = '#1f1927', '#17111d', '#130a12', '#c89a4c', '#3b1430', '#a79fb3', '#6a1040'
EXTRA = [dict(name=f'tail_{s}{i + 1}', parent='hips' if i == 0 else f'tail_{s}{i}', head=[k * x, y, z]) for s, k in (('l', 1), ('r', -1)) for i, (x, y, z) in enumerate([(.075, .985, -.135), (.090, .800, -.165), (.098, .610, -.180)])]


# ------------------------------------------------------------------ painters
def wool(c0=WOOL, *extra):
    def twill(c): k = .5 + .5 * np.sin((c.u * 1.0 + c.v * 1.6) / .0046 * np.pi); c.h += .00010 * k; c.rgb *= (.93 + .12 * k)[:, None]
    return [M.base(c0, .70, 0, .10, .05, 16), twill, *extra, M.grime('#08060a', .5, .8, .10), M.edges('#4b4058', .6, 0, .004, .4)]
satin = lambda c0=SATIN, *e: [M.base(c0, .27, 0, .08, .07, 10), M.bumps(.00012, [220, 30, 220], 2), *e, M.grime('#070509', .5, .5, .1)]
def lacquer(*extra, c0=LACQ, veins=1.0, rim=None, seed=0):
    """Deep gloss over a warm ground, hairline scratches, mended cracks filled with gold."""
    def depth(c): M.over(c, M.sm(-.2, .5, c.n(9, 3, 4)) * .6, '#33091f', None); c.h += .00012 * c.n(18, 3, 6)
    def gold(c):
        if not veins: return
        from nhf import fast; p = c.P + .018 * np.stack([c.n(16, 3, 60 + k) for k in range(3)], 1); f1, f2, k = fast.worley(p, 7.5, 5 + seed); gate = M.sm(-.05, .12, c.n(5, 2, 33 + seed) + .12 * veins - .06); d = (f2 - f1) / 7.5 * .55; m = (1 - M.sm(.0006, .0016, d)) * gate; M.over(c, m, GOLD, .24, 1.0, h=.0007)
    def edge(c):
        if rim and c.ed is not None: m = 1 - M.sm(rim * .8, rim, c.ed); M.over(c, m, GOLD, .25, 1.0, h=.0006); c.rgb *= (1 - .5 * np.exp(-((c.ed - rim) / .0012) ** 2))[:, None]
    return [M.base(c0, .10, 0, .10, .03, 8), depth, gold, *extra, edge, M.scratches('#5a4a55', .25, .22, 0, 3, .35), M.grime('#060406', .45, .45, .08), M.beads(.0006, 100, .25, .05)]
gold = lambda *e: [M.base(GOLD, .26, 1.0, .10, .08, 25), *e, M.grime('#2a1606', .7, .6, 0), M.scratches('#e8c98a', .3, .2, 1, 4, .4)]
def halo(c): M.over(c, np.ones(c.n_), '#ffb4ee', .2, 0, 1.0)


def build():
    m = Model('chorister', 1024, EXTRA, [[f'tail_{s}{i}' for i in (1, 2, 3)] for s in 'lr']); X = {e['name']: 22 + i for i, e in enumerate(EXTRA)}
    bend = lambda l0, w, b=.25: (lambda a, l: b + (1 - b) * np.exp(-((l - l0) / w) ** 2))
    # ---------------------------------------------------------- trousers, shoes
    tl = cloth.table(body.leg, .075, .965, lambda a, l: .012 + .012 * M.sm(.45, .10, l) + .006 * np.exp(-((l - .62) / .1) ** 2), [cloth.creases(.009, 4, 14, 6, bend(.52, .10, .22)), lambda p, a, l, t: .005 * np.exp(-(((a - 2 + 180) % 360 - 180) / 7) ** 2) * (l < .80), cloth.creases(.008, 5, 22, 9, bend(.11, .05, .0))])
    def stripe(c): a = c.q[:, 0] * 360; x = np.radians((a - 90 + 180) % 360 - 180) * .075; M.over(c, 1 - M.sm(.008, .0095, abs(x)), SATIN, .25)
    m.both(cloth.cloth('trousers', tl, 12, [0, .06, .14, .28, .42, .49, .55, .64, .80, 1], cloth.leg_w, wool('#1a1521', stripe), hem=(.004, 0), dens=.85))
    m.add(geo.solid('crotch', S.ellipsoid(.105, .052, .078).at(0, .905, -.004), [-.1, .78, -.12], [.1, .98, .11], 'hips', .006, 60, paint=wool('#1a1521'), dens=.5))
    ts = cloth.table(body.torso, .850, 1.060, lambda a, l: .013 - .010 * M.sm(.93, 1.0, l)); w = cloth.cloth('seat', ts, 14, [0, .35, .7, 1], 'hips', wool('#1a1521', lambda c: M.groove(c, c.P[:, 1] - 1.008, .002, .0014)), dens=.6); w.W = seat_w(w.V); m.add(w)
    shoe = lambda f: f.both(S.half([0, 1, 0], .115), .01)
    m.both(K.boot([*lacquer(veins=0, c0='#0c090d'), lambda c: M.over(c, M.sm(.016, .012, c.P[:, 1]), '#08070a', .6), lambda c: M.over(c, np.exp(-((c.P[:, 1] - .0165) / .0022) ** 2), GOLD, .3, 1), lambda c: M.groove(c, c.P[:, 2] - .115 + .8 * abs(c.P[:, 0] - .088), .0016, .001)], 230, .12, (.045, .055), .015, 1.10, 0, width=.86, heel=.028, extra=shoe, dens=.9))
    # ---------------------------------------------------------- coat body
    def ease(a, l): f = np.cos(np.radians(a)); return .017 + .010 * np.exp(-((l - 1.33) / .09) ** 2) - .006 * np.exp(-((l - 1.07) / .05) ** 2) + .012 * M.sm(1.03, .96, l)
    tb = cloth.table(body.torso, 1.512, lambda a: .950 + .062 * np.exp(-(((a + 180) % 360 - 180) / 42) ** 4), ease, [cloth.creases(.006, 4, 13, 2, lambda a, l: .3 + .7 * np.exp(-((l - 1.10) / .06) ** 2) * (np.cos(np.radians(a)) < .4))])
    def coat_p(c):
        a = (c.q[:, 0] * 360 + 180) % 360 - 180; r = np.hypot(c.P[:, 0], c.P[:, 2] + .01); y = c.P[:, 1]
        for q in (180, 132, -132, 78, -78): M.groove(c, np.radians((a - q + 180) % 360 - 180) * r, .0022, .0013, .45)
    t = cloth.cloth('coat', tb, 22, [0, .10, .22, .34, .46, .58, .70, .80, .90, 1], 'hips', wool(WOOL, coat_p), dens=1.0); m.add(cloth.fit(t, cloth.TORSO, 3))
    ta = cloth.table(body.arm, .150, .735, lambda a, l: .012 + .020 * np.exp(-((l - .20) / .055) ** 2) * np.cos(np.radians(a)).clip(0) + .004, [cloth.creases(.010, 6, 17, 3, bend(.465, .08, .22)), cloth.creases(.007, 7, 24, 5, bend(.70, .05, .0))])
    def cuffs(c): M.groove(c, c.P[:, 0] - .665, .0022, .0014)
    m.both(cloth.cloth('sleeve', ta, 12, [0, .10, .20, .32, .44, .53, .60, .70, .84, 1], cloth.arm_w, wool(WOOL, cuffs), hem=(0, .005), dens=.9))
    L = [.98, 1.06, 1.15, 1.25, 1.35, 1.44, 1.50]; zc = [-.002, .006, .014, .008, -.012, -.032, -.044]; tw = cloth.facets(L, [(0, y, z) for y, z in zip(L, zc)], [(0, [.132, .124, .134, .155, .175, .161, .138]), (45, [.146, .134, .140, .160, .183, .173, .146]), (-45, [.146, .134, .140, .160, .183, .173, .146]), (90, [.168, .146, .146, .160, .182, .184, .165]), (-90, [.168, .146, .146, .160, .182, .184, .165]), (135, .16), (-135, .16), (180, .15)], 12); f = on(tw, 0, 1.30); A = lambda p: ang(f, p)
    # shirt front, lacquer waistcoat with ring studs
    m.add(slab('shirt', f, A([(-15, 1.27), (15, 1.27), (13, 1.40), (17, 1.492), (-17, 1.492), (-13, 1.40)]), 'spine3', -.003, .006, .002, (.045, .06), paint=[M.base(SHIRT, .62, 0, .05, .05), lambda c: (setattr(c, 'h', c.h + .0012 * np.cos(c.u / .0085 * 2 * np.pi) * (abs(c.u) > .008)), M.groove(c, abs(c.u) - .008, .0016, .001)), lambda c: M.rivet(c, [(0, y) for y in (1.31, 1.35, 1.39, 1.43)], .004, .002, GOLD, 1, .25), M.grime('#2a2030', .7, .8)], dens=.9))
    wc = soften(A([(-3, .972), (0, .990), (3, .972), (26, 1.022), (52, 1.055), (50, 1.18), (34, 1.262), (12, 1.262), (0, 1.232), (-12, 1.262), (-34, 1.262), (-50, 1.18), (-52, 1.055), (-26, 1.022)]), .004, 1)
    def wc_p(c):
        for y in (1.055, 1.105, 1.155): M.groove(c, c.v - y - .22 * abs(c.u), .0018, .0013)
        M.groove(c, c.u, .0016, .0012); M.rivet(c, [(s * .013, y) for s in (-1, 1) for y in (1.03, 1.08, 1.13, 1.18)], .0045, .002, GOLD, 1, .22)
    m.add(slab('waistcoat', f, wc, cloth_w([(.98, {'spine1': .5, 'hips': .5}), (1.07, {'spine1': 1}), (1.17, {'spine2': 1}), (1.26, {'spine3': .6, 'spine2': .4})]), lambda u, v: .0015 + .003 * np.exp(-(u / .02) ** 2), .008, .003, (.05, .055), creases=[[(0, .98), (0, 1.25)]], paint=lacquer(wc_p, rim=.004), dens=1.1))
    # lapels: satin, peaked
    lp = soften(A([(7.5, 1.235), (24, 1.335), (39, 1.405), (28, 1.412), (30, 1.468), (17, 1.500), (12.5, 1.42), (9, 1.33)]), .002, 1)
    m.both(slab('lapel', f, lp, 'spine3', lambda u, v: .008 + .009 * M.sm(0, 1, (u * f.k - 10) / 28), .007, .0025, (.04, .05), paint=satin('#2b1a35', lambda c: M.over(c, 1 - M.sm(.0024, .0032, c.ed), '#8c6a36', .35, .9)), dens=1.0))
    # coat fronts, cut away towards the tails
    fr = soften(A([(46, 1.02), (60, .965), (92, .940), (92, 1.06), (70, 1.16), (44, 1.262), (28, 1.262), (12, 1.232), (18, 1.17), (30, 1.10)]), .006, 1); m.both(slab('front', f, fr, cloth_w([(.96, {'hips': 1}), (1.05, {'spine1': 1}), (1.16, {'spine2': 1}), (1.26, {'spine3': .7, 'spine2': .3})]), .0045, .006, .0028, (.05, .05), paint=wool(WOOL, lambda c: M.groove(c, c.ed - .005, .0011, .0006, .3)), back=False, dens=.9))
    m.add(lathe('clasp', [(.017, 0), (.017, .004), (.013, .007), (.009, .005), (0, .005)], 'spine2', 12, *frame(tw, 11, 1.205, .014), paint=gold(), dens=1.0)); m.add(lathe('clasp2', [(.017, 0), (.017, .004), (.013, .007), (.009, .005), (0, .005)], 'spine2', 12, *frame(tw, -11, 1.205, .014), paint=gold(), dens=1.0))
    # ---------------------------------------------------------- tails
    hp = cloth.facets([.30, .60, .85, .96, 1.04], [(0, y, z) for y, z in ((.30, -.075), (.60, -.06), (.85, -.03), (.96, -.008), (1.04, .0))], [(0, .15), (90, [.16, .165, .172, .170, .152]), (-90, [.16, .165, .172, .170, .152]), (180, [.150, .150, .156, .150, .132]), (135, [.160, .160, .166, .160, .142]), (-135, [.160, .160, .166, .160, .142])], 8); fb = on(hp, 180, .85)
    tail = soften(ang(fb, [(-1, 1.035), (-62, 1.035), (-66, .93), (-52, .70), (-40, .50), (-30, .395), (-19, .375), (-9, .41), (-3, .60), (-1.5, .85)]), .010, 1)
    def tail_w(V):
        W = np.zeros((len(V), 28)); y = V[:, 1]; k = np.where(V[:, 0] > 0, 0, 3); xs = [(1.03, None, 0), (.95, 0, 1), (.83, 0, 1), (.77, 1, 1), (.64, 1, 1), (.58, 2, 1), (.3, 2, 1)]; a = M.sm(1.0, .94, y); b = M.sm(.84, .76, y); d = M.sm(.65, .57, y); r = np.arange(len(V)); W[:, 0] = 1 - a; W[r, 22 + k] = a * (1 - b); W[r, 23 + k] = b * (1 - d); W[r, 24 + k] = d; return W
    def tail_p(c): M.groove(c, c.ed - .006, .0012, .0007, .3); m_ = np.exp(-((c.ed - .012) / .0014) ** 2); M.over(c, m_ * .8, '#8c6a36', .4, .8)
    fold = lambda u, v: .006 + .010 * np.sin(u / .030 + .6) * M.sm(1.0, .45, v); p = slab('tail', fb, tail, tail_w, fold, .007, .0025, (.034, .085), paint=wool(WOOL, tail_p), back=True, dens=.95); m.both(p) if False else m.add(p, p.mirror())
    p.info['swap'] = [(22, 25), (23, 26), (24, 27)]; m.parts[-1] = p.mirror(); m.add(K.boxy('martingale', .13, .026, .006, 'hips', *K.on_wrap(hp, 180, 1.022, .012), .006, .002, wool(SATIN, lambda c: M.rivet(c, [(-.045, 0), (.045, 0)], .0065, .003, GOLD, 1, .25)), dens=.8))
    # ---------------------------------------------------------- lily collar
    a = np.linspace(38, 322, 17); q = np.radians(a); back = (1 - np.cos(q)) / 2; r0 = .080; rows = []
    for k, (r, y) in enumerate([(0, 0), (.30, .35), (.65, .70), (1.0, 1.0)]): R = r0 + r * (.052 + .050 * back) + .004 * k; H = 1.488 + y * (.055 + .155 * back ** .8); rows.append(np.stack([np.sin(q) * R * 1.02, H * np.ones(17), np.cos(q) * R * 1.05 - .036 - .012 * y * back], 1))
    rows = np.array(rows); n = geo.Table(np.concatenate([rows, rows[:, -1:]], 1)).normals[:, :17]; o = rows + .0035 * n; i = rows - .0035 * n; m.add(geo.grid('collar', o, {'spine3': .6, 'neck': .4}, wool(WOOL, lambda c: M.over(c, M.sm(c.v.max() - .010, c.v.max() - .008, c.v), GOLD, .3, 1.0)), closed=False, dens=.9)); fix(m.parts[-1], [0, 1.58, -.036], 1); m.add(geo.grid('collar_in', i, {'spine3': .6, 'neck': .4}, satin(WINE), closed=False, dens=.8)); fix(m.parts[-1], [0, 1.58, -.036], -1)
    e = np.stack([o[-1], i[-1]]); m.add(geo.grid('collar_rim', e, {'spine3': .6, 'neck': .4}, gold(), closed=False, dens=.5)); fix(m.parts[-1], [0, 0, -.036], 0)
    m.add(lathe('neck', [(.068, 0), (.060, .03), (.056, .09)], {'neck': .7, 'head': .3}, 12, K.look([0, 1, -.08], [0, 0, -1]), (0, 1.485, -.026), paint=satin('#0f0c13'), dens=.6))
    # ---------------------------------------------------------- shoulders: pagoda peaks over beetle-wing lames
    from scipy.interpolate import CubicSpline
    kn = np.array([(.066, 1.492), (.120, 1.514), (.175, 1.538), (.226, 1.576), (.268, 1.634)]); tt = np.append(0, np.cumsum(np.linalg.norm(np.diff(kn, axis=0), axis=1))); cs = CubicSpline(tt, kn); Lp = tt[-1]
    def pag(u, v, h):
        u, v, h = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(h, float)); p = cs(v); d = cs(v, 1); d /= np.linalg.norm(d, axis=-1, keepdims=True); n = np.stack([-d[..., 1], d[..., 0]], -1); drop = 3.4 * u * u * (1 - .35 * v / Lp); q = p + n * (h - drop)[..., None]; return np.stack([q[..., 0], q[..., 1], -.058 - u * (1 + .0 * v) + .05 * (v / Lp) * 0 - .012 * v / Lp], -1)
    m.both(slab('peak', pag, soften([(-.060, .012), (.060, .012), (.094, .085), (.086, .150), (.045, Lp - .035), (.006, Lp - .002), (-.006, Lp - .002), (-.045, Lp - .035), (-.086, .150), (-.094, .085)], .006, 1), 'clav_l', lambda u, v: .004 * np.exp(-(u / .010) ** 2), .009, .0035, (.034, .045), creases=[[(0, .02), (0, Lp - .01)]], paint=lacquer(rim=.0045, seed=1), back=True, dens=1.05))
    P = [.145, .18, .22, .27, .33]; sp = cloth.arm_facets(P, [(x, 1.440, -.067) for x in P], [(0, [.074, .090, .094, .086, .072]), (45, [.078, .092, .094, .086, .073]), (-45, [.078, .092, .094, .086, .073]), (90, [.082, .086, .086, .080, .071]), (-90, [.082, .086, .086, .080, .071]), (180, .08)], 6); fp = on(sp, 0, .22)
    q = np.radians(np.arange(0, 180, 20)); wing = lambda x0, x1, w: ang(fp, [(-w, x0), (-w * .55, x0 - .012), (w * .55, x0 - .012), (w, x0)] + [(w * np.cos(t), x0 + (x1 - x0) * np.sin(t) ** .8) for t in q[1:]])
    m.both(slab('wing2', fp, wing(.225, .352, 78), 'uarm_l', lambda u, v: .003 * np.exp(-(u / .012) ** 2), .008, .003, (.05, .05), paint=lacquer(rim=.004, seed=2), dens=1.0)); m.both(slab('wing1', fp, wing(.168, .276, 90), 'uarm_l', lambda u, v: .011 + .004 * np.exp(-(u / .012) ** 2), .009, .0035, (.05, .046), creases=[[(0, .17), (0, .26)]], paint=lacquer(rim=.0045, seed=6), dens=1.05))
    # ---------------------------------------------------------- gauntlet cuffs, gloves
    P = [.60, .66, .72, .75]; cw = cloth.arm_facets(P, [(x, 1.433, -.063) for x in P], [(b, [.062, .055, .048, .050]) for b in range(0, 360, 45)], 10); fc = on(cw, -20, .67); m.both(slab('vambrace', fc, soften(ang(fc, [(-78, .640), (0, .575), (78, .640), (84, .725), (0, .738), (-84, .725)]), .008, 1), 'farm_l', lambda u, v: .003 * np.exp(-(u / .008) ** 2), .007, .0028, (.04, .05), creases=[[(0, .58), (0, .735)]], paint=lacquer(rim=.004, seed=3), dens=1.05))
    m.both(K.fist([*satin(PLUM), lambda c: M.over(c, M.sm(.010, .013, c.P[:, 1] - 1.4408) * M.sm(.055, .06, c.P[:, 0] - .7389) * M.sm(.098, .094, c.P[:, 0] - .7389), LACQ, .10), lambda c: M.groove(c, abs(c.P[:, 0] - .800) + .02 * (c.P[:, 1] < 1.44), .0016, .001)], 260, .94, extra=lambda f: f))
    # ---------------------------------------------------------- shin lacquer
    T_ = [.14, .22, .32, .42, .50]; sn = cloth.facets(T_, [(.092, y, z) for y, z in zip(T_, (-.038, -.048, -.048, -.034, -.006))], [(0, [.070, .072, .084, .092, .086]), (60, [.055, .058, .070, .076, .072]), (-60, [.055, .058, .070, .076, .072]), (180, .08)], 8); fs = on(sn, 0, .32); m.both(slab('greave', fs, soften(ang(fs, [(-52, .22), (0, .15), (52, .22), (62, .40), (0, .520), (-62, .40)]), .012, 1), 'calf_l', lambda u, v: .002 + .005 * np.exp(-(u / .010) ** 2), .008, .003, (.04, .08), creases=[[(0, .16), (0, .51)]], paint=lacquer(rim=.004, seed=4), dens=.95))
    # ---------------------------------------------------------- the face, the halo
    fc = S.rings([(1.562, .034, .050, 0, .040, 2.2), (1.585, .056, .078, 0, .024, 2.2), (1.63, .078, .104, 0, .012, 2.2), (1.69, .090, .120, 0, .004, 2.2), (1.75, .093, .124, 0, -.002, 2.1), (1.80, .083, .110, 0, -.008, 2.1), (1.832, .058, .078, 0, -.012, 2), (1.846, .026, .036, 0, -.014, 2)]); fc = fc.mx().both(S.half([.62, .02, 1], .121 + .034 + .002), .030).emboss(S.box(.0012, .2, .2).at(0, 1.70, .1), .0012, .006)
    fc = fc.cut(S.capsule([-.10, 1.712, .150], [.10, 1.712, .150], .034), .025); rimz = lambda P: P[:, 2] - .012 + .10 * (P[:, 1] - 1.70)
    def face_p(c): d = rimz(c.P); M.over(c, M.sm(-.002, .0, -d) * 1.0, SATIN, .34); M.over(c, 1 - M.sm(.003, .0042, abs(d)), GOLD, .24, 1.0, h=.0015)
    m.sym(geo.solid('face', fc, [-.11, 1.55, -.14], [.11, 1.86, .14], 'head', .003, 560, sym=True, share=False, paint=lacquer(face_p, veins=1.3, seed=7), dens=1.7))
    Mh = K.look([0, .10, 1]); hc = (0, 1.722, -.105); m.add(lathe('halo', [(.148, .004), (.148, -.004), (.158, -.004), (.158, .004), (.153, .0065), (.148, .004)], 'head', 28, Mh, hc, paint=halo, dens=.7, angle=60)); m.add(lathe('halo_rim', [(.158, -.0045), (.166, -.003), (.166, .003), (.158, .0045)], 'head', 28, Mh, hc, paint=gold(), dens=.5, angle=60)); m.add(lathe('halo_back', [(.146, -.0045), (.166, -.0045)], 'head', 28, Mh, hc, paint=gold(), dens=.5)); fix(m.parts[-1], None, 0, (0, 0, -1))
    for s in (-90, 30, 150): z = np.radians(s); m.add(sweep(f'spoke{s}', [np.array(hc) + Mh @ np.array([np.cos(z) * r, np.sin(z) * r, d]) for r, d in ((.050, .035), (.110, .012), (.150, -.002))], .0035, 'head', (0, 0, 1), gold(), dens=.5, sides=4))
    kits(m, f, tw, A, hp, pag, Lp)
    m.tints = [(1, 1, 1), (1.25, .92, 1.0), (.85, .92, 1.25), (1.1, 1.05, .95)]; return m


def seat_w(V):
    W = np.zeros((len(V), 28)); k = M.sm(.97, .84, V[:, 1]) * .5; s = M.sm(-.06, .06, V[:, 0]); t = M.sm(1.0, 1.08, V[:, 1]) * .5; W[:, rig.B['thigh_l']] = k * s; W[:, rig.B['thigh_r']] = k * (1 - s); W[:, rig.B['spine1']] = t; W[:, 0] = 1 - k - t; return W


def fringe(m, pag, Lp):
    """Gold cord hanging off the outer edge of the peaks (kit 3): a pleated strip."""
    n = 17; v = np.linspace(.060, Lp - .020, n); e = np.interp(v, [.06, .085, .150, Lp - .035, Lp], [.082, .092, .084, .043, .02]); z = np.where(np.arange(n) % 2 == 0, .0045, -.0035)
    for s in (1, -1): a = pag(s * e, v, .002 + 0 * v); b = a + np.stack([.010 + z * .6, -.058 + .010 * np.sin(np.arange(n) * 2.1), -s * (.010 + z)], 1); g = geo.grid(f'fringe{s}', np.array([a, (a + b) / 2 + [.004, 0, -s * .004], b]), 'clav_l', gold(lambda c: M.groove(c, (c.u % .008) - .004, .0016, .0012)), closed=False, kit=3, angle=25, dens=.7); fix(g, None, 0, (0, 0, -s)); m.both(g)


def frame(w, a, l, h): return K.on_wrap(w, a, l, h)
def cloth_w(stops): return lambda V: cloth.limb_w(V[:, 1], stops)
def fix(p, c, s, d=None):
    """Face a sheet away from (s = 1) or towards (s = -1) a centre, or up (s = 0) / along d."""
    n = np.cross(p.V[p.F[:, 1]] - p.V[p.F[:, 0]], p.V[p.F[:, 2]] - p.V[p.F[:, 0]]); r = p.V[p.F].mean(1) - (np.array(c, float) if c is not None else 0); r[:, 1] *= 0 if s else 1; v = (n * r).sum() * s if s else (n @ np.array(d if d is not None else [0, 1.0, 0])).sum(); p.F = p.F if v > 0 else p.F[:, ::-1]


def kits(m, f, tw, A, hp, pag, Lp):
    # 1: opera cape over the left shoulder
    sk = S.rings([(1.0, .200, .175, 0, .0, 2.3), (1.25, .205, .185, 0, .0, 2.3), (1.38, .200, .190, 0, -.020, 2.3), (1.46, .170, .165, 0, -.034, 2.2), (1.515, .108, .114, 0, -.028, 2.1), (1.60, .098, .104, 0, -.02, 2)]).add(S.capsule([.10, 1.447, -.066], [.60, 1.435, -.068], .108, .098), .10)
    st = lambda P, a: np.maximum(1.02 + .10 * np.sin(np.radians(a - 90)) ** 2 - P[..., 1], abs(P[..., 0]) - .46); mt = cloth.drape(sk, [0, 1.36, -.03], [0, 1, 0], [0, 0, 1], [1, 0, 0], 30, 165, st, [cloth.flutes(.016, 9, .8, 1, .3, 1.1)]); a = np.linspace(28, 208, 16) / 360; ts = np.array([0, .16, .34, .54, .76, 1]); G = mt.at(a[None], ts[:, None]); N = mt.normal(a[None], ts[:, None]); Q = np.stack(np.broadcast_arrays(a[None], ts[:, None]), -1); W = None
    for nm, h, pt, s in (('cape', .004, wool('#241a2c', lambda c: (M.over(c, M.sm(.965, .975, c.q[:, 1]), '#8c6a36', .4, .8), M.groove(c, c.v * 0 + 1, .001, .001))), 1), ('cape_in', -.004, satin(WINE), -1)):
        p = geo.grid(nm, G + N * h, 'spine3', pt, closed=False, q=Q, nrm=lambda c, s=s: mt.normal(c.q[:, 0], c.q[:, 1]) * s, kit=1, dens=.85 if s > 0 else .5); fn = np.cross(p.V[p.F[:, 1]] - p.V[p.F[:, 0]], p.V[p.F[:, 2]] - p.V[p.F[:, 0]]); nn = mt.normal(p.q[p.F, 0].mean(1), p.q[p.F, 1].mean(1)); p.F = p.F if (fn * nn).sum() * s > 0 else p.F[:, ::-1]; W = body.relax(body.weights(p.V, ('spine2', 'spine3', 'clav_l', 'uarm_l')), p.F, 6, p.V); p.W = W / W.sum(1, keepdims=True); m.add(p)
    # 2: pleated ruff
    n = 44; a = np.arange(n + 1) * 2 * np.pi / n; z = np.where(np.arange(n + 1) % 2 == 0, 1.0, -1.0); rows = [np.stack([np.sin(a) * r, 1.512 + d + z * h, np.cos(a) * r * 1.02 - .030], 1) for r, h, d in ((.074, .006, .0), (.118, .017, .010), (.158, .024, .004))]; m.add(geo.grid('ruff', np.array(rows), {'spine3': .5, 'neck': .5}, [M.base(SHIRT, .66, 0, .06, .05), M.grime('#241a2c', .8, .8, 0, 14)], kit=2, angle=20, dens=.8)); fix(m.parts[-1], None, 0); lo = m.parts[-1]; m.add(geo.grid('ruff_under', np.array(rows)[:, :, :] - [0, .004, 0], {'spine3': .5, 'neck': .5}, [M.base('#4a4056', .8)], kit=2, angle=20, dens=.35)); fix(m.parts[-1], None, 0, (0, -1, 0))
    # 3: sash and fringed epaulettes
    m.add(K.strap('sash', [(-52, 1.49), (-34, 1.41), (-10, 1.31), (18, 1.20), (48, 1.10), (80, 1.03)], .058, .006, 'spine3', wrap=tw.mod(lambda a, l, r: r + .012), paint=satin(WINE, lambda c: M.over(c, 1 - M.sm(.0012, .0022, abs(abs(c.u - .064) - .026)), GOLD, .3, 1)), kit=3, n=9, dens=.8)); p = m.parts[-1]; p.W = body.relax(body.weights(p.V, ('spine1', 'spine2', 'spine3')), p.F, 2, p.V)
    st = [(np.cos(t) * .034, np.sin(t) * .034) for t in np.radians(np.arange(0, 360, 36))]; m.add(slab('star', flat(*frame(tw, 48, 1.10, .020)), st, 'spine1', .005, .005, .002, (.1, .1), paint=gold(lambda c: (M.groove(c, np.hypot(c.u, c.v) - .022, .002, .0015), M.over(c, 1 - M.sm(.011, .0125, np.hypot(c.u, c.v)), WINE, .15, 0))), kit=3)); fringe(m, pag, Lp)
    # 4: hip lacquer and a stole of ring medals
    for s in (1, -1): fh = on(hp.mod(lambda a, l, r: r + .012), 84 * s, .97); m.add(slab(f'hip{s}', fh, soften([(-.058, .965), (-.050, .86), (0, .775), (.050, .86), (.058, .965), (.040, 1.008), (-.040, 1.008)], .010, 1), {'hips': .6, ('thigh_l' if s > 0 else 'thigh_r'): .4}, lambda u, v: .008 + .10 * np.maximum(.95 - v, 0) + .004 * np.exp(-(u / .01) ** 2), .008, .003, (.045, .06), paint=lacquer(rim=.0045, seed=11 + s), kit=4, back=True, dens=.85))
    for i, (x, y) in enumerate([(24, 1.405), (31, 1.375), (38, 1.345)]): m.add(lathe(f'medal{i}', [(.0145, 0), (.0145, .003), (.0115, .005), (.0085, .003), (0, .003)], 'spine3', 10, *frame(tw, x, y, .013), paint=gold(), kit=4, dens=.8))
