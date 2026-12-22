"""The Auditor: a grey-suited executive strapped into a white and red lifting frame. A square portal of light stands over him, his face is a
ledger of red dashes, and the frame's coolant glows on his back."""
import numpy as np
from nhf import body, cloth, geo, mats as M, rig, sdf as S, shared as K
from nhf.geo import slab, on, ang, flat, soften, lathe, sweep
from nhf.model import Model
from heavy import orient

SUIT, WHITE, RED, STEEL, DARK, INK, SHIRT, TIE = '#26272d', '#c6c9cf', '#a5131f', '#5a5e66', '#1d1f23', '#1a1b1f', '#b9bcc6', '#8d0f1c'


# ------------------------------------------------------------------ painters
def cloth_check(*extra):
    """Dark worsted with a faint ledger check."""
    def chk(c): g = lambda x, p, w: np.exp(-((abs((x / p) % 1 - .5) - .5) * p / w) ** 2); m = np.maximum(g(c.u, .034, .0011), g(c.v, .042, .0011)); M.over(c, m * .5, '#5b5f6b', .6); k = .5 + .5 * np.sin((c.u + 1.4 * c.v) / .0046 * np.pi); c.h += .0001 * k; c.rgb *= (.94 + .1 * k)[:, None]
    return [M.base(SUIT, .66, 0, .08, .05, 16), chk, *extra, M.grime('#0a0a0c', .5, .8, .1), M.wetfilm(.25, .35, .25)]
def white(*extra, seed=0, wear=1.0):
    def chips(c): n = c.n(26, 5, 41 + seed); m = M.sm(.50, .56, c.wear(.007) * .75 + .55 * n) * wear; M.over(c, m, '#2b2d33', .5, .3, h=-.0004); M.over(c, M.sm(.62, .70, c.wear(.006) * .8 + .55 * n) * wear, '#8d9198', .3, 1)
    return [M.base(WHITE, .32, 0, .05, .07, 9), *extra, chips, M.scratches('#6b6e76', .35, .4, .2, 3 + seed, .35), M.grime('#2a2622', .55, .65, .18, 8), M.drips('#3a332c', .40, .35, 60, 3.0, 4), M.wetfilm(.5, .12, .12), M.beads(.0007, 95, .35)]
redp = lambda *e: [M.base(RED, .30, 0, .10, .06), *e, M.edges('#8d9198', .3, 1, .003, .7), M.grime('#14090a', .55, .6, .1), M.wetfilm(.5, .12, .2)]
dark = lambda *e: [M.base(DARK, .44, .6, .12, .10, 18), *e, M.edges('#8f949d', .28, 1, .003, .85), M.scratches('#7b8089', .4, .3, 1, 5, .5), M.grime('#0b0a0b', .6, .7, .1)]
chrome = lambda *e: [M.base('#b7bcc4', .16, 1, .06, .06), *e, M.grime('#15110d', .5, .5)]
hosep = lambda *e: [M.base('#17171a', .5, 0, .1, .08), lambda c: setattr(c, 'h', c.h + .0025 * np.cos(c.v / .011 * 2 * np.pi)), *e, M.grime('#1b1815', .4, .8), M.wetfilm(.5, .15, .2)]
def light(c): M.over(c, np.ones(c.n_), '#ff9aa0', .22, 0, 1.0)
def sqlamp(c): d = M.rect(c, 0, 0, *c.part.info['size'], .004); m = 1 - M.sm(-.0045, -.0015, d); M.over(c, np.ones(c.n_), '#0c0c0e', .4, 0); M.over(c, m, '#ff9aa0', .22, 0, 1.0)
def coolant(c): t = c.v; k = .75 + .25 * np.sin(t * 60 + 3 * c.n(9, 3, 3)) + .3 * c.n(22, 3, 5); M.over(c, np.ones(c.n_), '#ffd9da', .12, 0, 1.0); c.emis *= np.clip(k, .3, 1); r = np.exp(-(((t / .036) % 1 - .5) / .09) ** 2); M.over(c, r, '#101012', .4, .6, 0)
def panel(c, d=.012): M.groove(c, c.ed - d, .0022, .0015)


def beam(name, a, b, w, h, bone, up, paint, cham=.006, dens=.8, ends=True):
    """Straight box beam from a to b: width w across, height h along `up`."""
    c = cham; sec = [(-w / 2 + c, -h / 2), (w / 2 - c, -h / 2), (w / 2, -h / 2 + c), (w / 2, h / 2 - c), (w / 2 - c, h / 2), (-w / 2 + c, h / 2), (-w / 2, h / 2 - c), (-w / 2, -h / 2 + c)]; return sweep(name, np.array([a, b], float), sec, bone, up, paint=paint, dens=dens, angle=40, caps=ends)
def disc(name, c, ax, r, h, bone, paint, seg=14, dens=.8, **k): return lathe(name, [(r, -h / 2), (r, h / 2 - .006), (r - .006, h / 2), (r * .62, h / 2), (r * .58, h / 2 - .006), (r * .28, h / 2 - .006), (r * .24, h / 2 + .004), (0, h / 2 + .004)], bone, seg, K.look(ax, (0, 0, 1) if abs(np.asarray(ax, float)[2]) < .9 else (0, 1, 0)), c, paint=paint, dens=dens, **k)
def piston(m, name, a, b, r, bone, both=True, split=.55):
    a, b = np.array(a, float), np.array(b, float); c = a + (b - a) * split; up = (0, 1, 0) if abs((b - a)[1]) < .7 * np.linalg.norm(b - a) else (0, 0, 1); p = [sweep(name + 'c', [a, c], r, bone, up, paint=dark(), sides=7, dens=.6), sweep(name + 'r', [c, b], r * .55, bone, up, paint=chrome(), sides=6, dens=.5, caps=False)]; (m.both if both else m.add)(*p)


def build():
    m = Model('boss', 2048); bend = lambda l0, w, b=.25: (lambda a, l: b + (1 - b) * np.exp(-((l - l0) / w) ** 2)); lw = lambda st: (lambda V: cloth.limb_w(V[:, 1], st))
    # ---------------------------------------------------------- the man: suit, shirt, tie
    tb = cloth.table(body.torso, 1.510, .800, lambda a, l: .018 + .008 * np.exp(-((l - 1.33) / .09) ** 2) + .022 * M.sm(1.0, .82, l), [cloth.creases(.008, 4, 12, 2, lambda a, l: .3 + .7 * np.exp(-((l - 1.08) / .07) ** 2)), cloth.flutes(.006, 5, 1, 1, .4, 2)])
    def jk(c):
        a = (c.q[:, 0] * 360 + 180) % 360 - 180; r = np.hypot(c.P[:, 0], c.P[:, 2]); x = np.radians(a - 5) * r; M.groove(c, x + 9 * (c.P[:, 1] > 1.18), .0022, .002)
        for q in (180, 80, -80): M.groove(c, np.radians((a - q + 180) % 360 - 180) * r, .002, .0012, .4)
        for s in (-1, 1): M.groove(c, np.maximum(abs(np.radians(a - s * 40) * r) - .062, abs(c.P[:, 1] - .955) - .0), .002, .0016)
    j = cloth.cloth('jacket', tb, 20, [0, .12, .26, .40, .54, .68, .84, 1], 'hips', cloth_check(jk), hem=(0, .006), dens=.85); m.add(cloth.fit(j, cloth.TORSO, 3, lambda P, W: hem_w(P, W)))
    ta = cloth.table(body.arm, .150, .730, lambda a, l: .016, [cloth.creases(.010, 6, 17, 3, bend(.465, .08, .25))]); m.both(cloth.cloth('sleeve', ta, 11, [0, .12, .26, .42, .53, .61, .74, 1], cloth.arm_w, cloth_check(), dens=.6))
    tl = cloth.table(body.leg, .10, .960, lambda a, l: .016 + .010 * M.sm(.45, .15, l), [cloth.creases(.010, 4, 14, 6, bend(.52, .10, .3))]); m.both(cloth.cloth('trousers', tl, 12, [0, .10, .24, .38, .47, .54, .64, .82, 1], cloth.leg_w, cloth_check(), dens=.65)); m.add(geo.solid('crotch', S.ellipsoid(.108, .055, .082).at(0, .905, -.004), [-.13, .78, -.12], [.13, .98, .12], 'hips', .006, 60, paint=cloth_check(), dens=.4))
    L = [.98, 1.06, 1.15, 1.25, 1.35, 1.44, 1.50]; zc = [-.002, .006, .014, .008, -.012, -.032, -.044]; tw = cloth.facets(L, [(0, y, z) for y, z in zip(L, zc)], [(0, [.134, .128, .134, .150, .170, .156, .130]), (45, [.150, .138, .142, .158, .180, .170, .144]), (-45, [.150, .138, .142, .158, .180, .170, .144]), (90, .165), (-90, .165), (135, .16), (-135, .16), (180, .15)], 10); f = on(tw, 0, 1.30); A = lambda p: ang(f, p)
    m.add(slab('shirt', f, A([(-14, 1.20), (14, 1.20), (15, 1.40), (17, 1.495), (-17, 1.495), (-15, 1.40)]), 'spine3', -.005, .006, .002, (.05, .08), paint=[M.base(SHIRT, .6, 0, .05, .05), M.grime('#23242a', .7, .8)], dens=.7)); m.add(slab('tie', f, A([(-2.2, 1.488), (2.2, 1.488), (3.1, 1.470), (2.0, 1.448), (4.6, 1.21), (0, 1.165), (-4.6, 1.21), (-2.0, 1.448), (-3.1, 1.470)]), 'spine3', lambda u, v: .004 + .007 * M.sm(1.440, 1.462, v), .006, .002, (.05, .06), paint=[M.base(TIE, .34, 0, .08, .05), lambda c: M.over(c, (((c.u * .7 + c.v) / .022) % 1 < .12) * .4, '#b98a8e', .4), M.grime('#14060a', .5, .6)], dens=.9))
    m.both(slab('lapel', f, soften(A([(5, 1.195), (20, 1.31), (36, 1.40), (27, 1.41), (30, 1.462), (16, 1.505), (13, 1.42), (9, 1.30)]), .002, 1), 'spine3', lambda u, v: .005 + .008 * M.sm(0, 1, (u * f.k - 8) / 28), .006, .0025, (.05, .06), paint=cloth_check(lambda c: M.groove(c, c.ed - .004, .001, .0006, .3)), dens=.8))
    m.add(lathe('shirtcollar', [(.074, 0), (.069, .030), (.064, .058), (.060, .060), (.060, .030)], {'neck': .6, 'spine3': .4}, 14, K.look([0, 1, .12], [0, 0, -1]), (0, 1.475, -.026), paint=[M.base(SHIRT, .6, 0, .05, .05), M.grime('#23242a', .6, .8)], dens=.6)); m.both(K.fist([M.base('#141416', .40, 0, .12, .08), M.edges('#3b3c42', .5, 0, .003, .5), M.grime('#0a0a0b', .5, .6)], 240, 1.0, dens=.8))
    head(m); harness(m, f, tw); arms(m); legs(m); pack(m)
    return m


def hem_w(P, W):
    k = M.sm(.96, .84, P[:, 1])[:, None]; s = M.sm(-.06, .06, P[:, 0]); T = np.zeros_like(W); T[:, 0] = .55; T[:, rig.B['thigh_l']] = .45 * s; T[:, rig.B['thigh_r']] = .45 * (1 - s); return W * (1 - k) + T * k


def head(m):
    h = S.rings([(1.555, .058, .070, 0, .010, 2.2), (1.60, .078, .100, 0, .006, 2.3), (1.68, .092, .116, 0, .0, 2.3), (1.76, .092, .116, 0, -.006, 2.2), (1.815, .072, .092, 0, -.012, 2.1), (1.842, .036, .050, 0, -.014, 2)]).add(S.cyl(.060, .05, .01).at(0, 1.565, -.012), .02); m.sym(geo.solid('hood', h, [-.11, 1.51, -.15], [.11, 1.86, .14], 'head', .005, 200, sym=True, share=True, paint=[M.base('#101114', .30, 0, .1, .06), lambda c: M.groove(c, abs(c.P[:, 0]) - .001, .002, .0014), lambda c: M.groove(c, c.P[:, 2] + .01, .002, .0012), M.grime('#060607', .4, .6)], dens=.7))
    q = geo.curved(.24, K.look([0, .02, 1]), (0, 1.690, .128)); W, H = .172, .232; o = soften([(-W / 2, -H / 2), (W / 2, -H / 2), (W / 2, H / 2), (-W / 2, H / 2)], .012, 1); IW, IH = .138, .196; ins = lambda u, v: np.maximum(abs(np.asarray(u)) - IW / 2, abs(np.asarray(v)) - IH / 2)
    def face(c):
        d = np.maximum(abs(c.u) - IW / 2, abs(c.v) - IH / 2); M.over(c, d < 0, '#07070a', .08, 0); cols, rows = 5, 9; cw, rh = IW / (cols + .6), IH / (rows + .4); U = (c.u + IW / 2 - .3 * cw) / cw; V_ = (c.v + IH / 2 - .2 * rh) / rh; i, j = np.floor(U), np.floor(V_); fu, fv = U - i, V_ - j; ok = (i >= 0) & (i < cols) & (j >= 0) & (j < rows)
        t = np.array([[1, 0, 1, 1, 1], [1, 1, 0, 1, 0], [1, 1, 1, 0, 1], [1, 0, 1, 1, 0], [1, 1, 1, 1, 1], [1, 0, 0, 1, 1], [1, 1, 0, 1, 1], [1, 1, 1, 0, 0], [1, 0, 1, 1, 1]]); wv = np.array([.42, .9, .7, .9, .55]); ii, jj = i.clip(0, cols - 1).astype(int), j.clip(0, rows - 1).astype(int); lit = ok & (t[jj, ii] > 0); e = 1 - M.sm(-.0016, .0004, np.maximum(abs(fu - .5) - wv[ii] * .42, 0) * cw + np.maximum(abs(fv - .5) - .26, 0) * rh - .0006); M.over(c, lit * e, '#ff9aa0', .2, 0, 1.0); M.over(c, ok * (1 - lit) * e * .8, '#3a0a0e', .2, 0, .06); M.over(c, (d < 0) * np.exp(-((abs(fv - .5) - .5) * rh / .0010) ** 2) * .8, '#24262c', .3, 0); M.groove(c, d - .001, .0022, .0018)
    m.add(slab('face', q, o, 'head', lambda u, v: .012 - .007 * M.sm(.002, -.002, ins(u, v)), .026, .005, (.045, .06), paint=white(face, wear=.5), back=False, dens=1.75)); m.both(K.boxy('temple', .052, .070, .018, 'head', K.look([1, 0, .05]), (.092, 1.700, .050), .008, .004, white(lambda c: M.groove(c, M.rect(c, 0, 0, .030, .046, .004), .0018, .0012), seed=2), dens=1.0)); m.both(K.boxy('jawclamp', .060, .020, .014, 'head', K.look([.75, -.2, .6]), (.076, 1.580, .092), .005, .003, dark(), dens=.8))


def harness(m, f, tw):
    # restraint bars over the shoulders to a square lock on the chest
    bar = geo.smooth_path([(.150, 1.500, -.215), (.152, 1.575, -.170), (.150, 1.598, -.080), (.146, 1.570, .035), (.134, 1.480, .128), (.112, 1.360, .182), (.076, 1.262, .196)], 11); w, h, c = .056, .030, .006; sec = [(-w / 2 + c, -h / 2), (w / 2 - c, -h / 2), (w / 2, -h / 2 + c), (w / 2, h / 2 - c), (w / 2 - c, h / 2), (-w / 2 + c, h / 2), (-w / 2, h / 2 - c), (-w / 2, -h / 2 + c)]
    m.both(sweep('bar', bar, sec, 'spine3', (0, 0, -1), white(lambda c: (M.groove(c, abs(c.v - .30) - .10, .0024, .0018), M.over(c, 1 - M.sm(-.0008, .0008, abs(c.v - .30) - .085), RED, .32, 0)), seed=1), caps=True, angle=40, dens=.9)); m.add(K.boxy('lock', .150, .120, .034, 'spine3', *K.on_wrap(tw, 0, 1.245, .022), .014, .006, white(lambda c: (panel(c, .011), M.hexbolt(c, [(s * .058, t * .043) for s in (-1, 1) for t in (-1, 1)], .006, .0022)), seed=3), dens=1.0)); m.add(K.boxy('locklamp', .058, .058, .010, 'spine3', *K.on_wrap(tw, 0, 1.245, .056), .004, .003, [sqlamp], size=(.058, .058), dens=1.0))
    # pelvis ring
    hw = cloth.facets([.90, .96, 1.02], [(0, .90, -.006), (0, .96, -.004), (0, 1.02, 0)], [(0, .172), (45, .186), (-45, .186), (90, .206), (-90, .206), (135, .190), (-135, .190), (180, .180)], 30); A_ = np.linspace(-180, 180, 25); G = np.stack([hw.P(A_, np.full(25, y), h) for y, h in ((.935, -.012), (.935, .014), (.943, .022), (.997, .022), (1.005, .014), (1.005, -.012))]); p = geo.grid('ring', G, 'hips', white(lambda c: ([M.groove(c, c.u - x, .0024, .002) for x in np.arange(.10, 1.3, .16)], M.over(c, 1 - M.sm(-.0008, .0008, abs(c.v - .072) - .007), RED, .32, 0)), seed=5), angle=35, dens=.8); p.F = orient(p, [0, .96, 0], 1); m.add(p)
    m.add(K.boxy('clasp', .100, .086, .022, 'hips', *K.on_wrap(hw, 0, .966, .016), .010, .005, dark(lambda c: (M.groove(c, M.rect(c, 0, 0, .064, .050, .005), .0022, .0016), M.hexbolt(c, [(0, 0)], .010, .003))), dens=.8))
    # segmented spine
    for i, (y, bone, w) in enumerate([(1.035, 'spine1', .100), (1.105, 'spine1', .108), (1.180, 'spine2', .112), (1.255, 'spine2', .116)]): m.add(K.boxy(f'vert{i}', w, .060, .060, 'spine1' if i < 2 else 'spine2', K.look([0, 0, -1]), (0, y, -.118 - .006 * i), .010, .006, white(lambda c: M.groove(c, abs(c.u) - .026, .002, .0014), seed=6 + i), dens=.6))
    m.add(sweep('spinecore', [(0, .96, -.150), (0, 1.12, -.150), (0, 1.30, -.170), (0, 1.48, -.190)], .026, lw_spine, (0, 0, 1), dark(), sides=7, dens=.4, caps=False))
    # gantry beam and the portal
    m.add(beam('gantry', (-.330, 1.560, -.215), (.330, 1.560, -.215), .070, .078, 'spine3', (0, 1, 0), white(lambda c: [M.groove(c, c.v - x, .0024, .002) for x in (.12, .24, .42, .54)], seed=11), .010))
    zt = lambda y: -.238 + (y - 1.56) * .13; X0, Y0, Y1 = .420, 1.470, 2.315; bx = lambda *a, **k: beam(*a, **k)
    pt = lambda c: ([M.groove(c, c.v - x, .0024, .002) for x in (.10, .34, .58, .78)], M.over(c, 1 - M.sm(-.001, .001, abs(c.v - .46) - .06), RED, .32, 0), M.text(c, 'SWL 900', .16, .22, .022, INK, 90, 'mono', .4))
    m.both(unique=True, *[bx('post', (X0, Y0, zt(Y0)), (X0, Y1 + .034, zt(Y1)), .062, .070, 'spine3', (1, 0, 0), white(pt, seed=12), .010)]); m.add(bx('lintel', (-X0 + .03, Y1, zt(Y1)), (X0 - .03, Y1, zt(Y1)), .070, .068, 'spine3', (0, 1, 0), white(lambda c: ([M.groove(c, c.v - x, .0024, .002) for x in (.12, .27, .51, .66)], M.over(c, 1 - M.sm(-.001, .001, abs(c.v - .39) - .075), RED, .32, 0)), seed=13), .010)); m.add(bx('crossbar', (-X0 + .02, 1.505, zt(1.5) - .004), (X0 - .02, 1.505, zt(1.5) - .004), .050, .056, 'spine3', (0, 1, 0), dark(), .008, dens=.5))
    e = .044; m.both(K.boxy('stripV', .014, .585, .008, 'spine3', K.look([-1, 0, .75], (0, 1, .13)), (X0 - e + .010, 1.945, zt(1.945) + .028), 0, .002, [light], dens=.7)); m.add(K.boxy('stripH', 2 * X0 - .20, .014, .008, 'spine3', K.look([0, -1, .75], (0, 0, 1)), (0, Y1 - e + .010, zt(Y1) + .026), 0, .002, [light], dens=.7))
    # gussets, braces, and the hoist that hangs over his head like a sword
    m.both(slab('gusset', flat(np.eye(3), (X0 - .012, Y1 + .010, zt(Y1) + .018)), [(-.175, -.030), (-.030, -.185), (.010, -.185), (.010, .010), (-.175, .010)], 'spine3', .012, .024, .004, (.3, .3), paint=dark(lambda c: M.hexbolt(c, [(-.022, -.022), (-.125, -.012), (-.012, -.130)], .010, .0035)), back=True, dens=.7)); m.both(sweep('stay', [(X0 - .02, 1.900, zt(1.9) - .03), (.300, 1.700, -.262), (.200, 1.575, -.245)], .015, 'spine3', (0, 0, 1), dark(), sides=6, dens=.5, caps=False))
    m.add(K.boxy('hoist', .150, .086, .104, 'spine3', K.look([0, 0, 1]), (0, Y1 - .006, zt(Y1) - .052), .014, .008, redp(lambda c: (M.groove(c, M.rect(c, 0, 0, .110, .050, .006), .002, .0016), M.hexbolt(c, [(-.062, 0), (.062, 0)], .007, .003))), back=True, dens=.7)); m.add(K.boxy('hoistlamp', .044, .044, .010, 'spine3', K.look([0, -.1, 1]), (0, Y1 - .006, zt(Y1) + .050), .003, .0025, [sqlamp], size=(.044, .044), dens=.9)); m.add(sweep('cable', [(0, Y1 - .045, zt(Y1)), (0, 2.120, zt(2.12) + .01)], .0045, 'spine3', (0, 0, 1), chrome(), sides=4, caps=False, dens=.3)); m.add(lathe('hookblock', [(0, -.030), (.018, -.026), (.024, -.010), (.024, .014), (.014, .026), (0, .026)], 'spine3', 9, K.look([0, 1, 0], [0, 0, 1]), (0, 2.100, zt(2.1) + .008), paint=redp(), dens=.6)); hk = [np.array([np.cos(t) * .026 - .0, np.sin(t) * .026, 0]) + [0, 2.036, zt(2.1) + .008] for t in np.radians([90, 40, -20, -80, -140, -200])]; m.add(sweep('hook', hk, .0075, 'spine3', (0, 0, 1), chrome(), scale=[1, 1.1, 1.2, 1.2, 1, .5], sides=5, dens=.4))
    m.both(bx('bracket', (X0 - .02, 1.640, zt(1.64) + .02), (.372, 1.640, -.215), .060, .040, 'spine3', (0, 1, 0), dark(), .006, dens=.4))


lw_spine = lambda V: cloth.limb_w(V[:, 1], [(.93, {'hips': 1}), (1.03, {'spine1': 1}), (1.12, {'spine1': 1}), (1.20, {'spine2': 1}), (1.28, {'spine2': 1}), (1.36, {'spine3': 1}), (1.6, {'spine3': 1})])


def arms(m):
    # shoulder housings ride on the collar bones
    hs = S.chbox(.128, .140, .160, .034).at(.362, 1.625, -.070).both(S.half([.85, .5, 0], .85 * .362 + .5 * 1.625 + .168), .006); hs = hs.cut(S.box(.090, .040, .02, .006).at(.362, 1.660, .098), .004).cut(S.box(.02, .070, .085, .006).at(.496, 1.610, -.070), .004).cut(S.box(.07, .02, .09, .006).at(.340, 1.772, -.070), .004)
    def hp(c):
        P = c.P; x, y, z = P.T; fr = (c.N[:, 2] > .6); M.over(c, fr * (z < .086) * (abs(x - .362) < .092) * (abs(y - 1.66) < .042), '#0a0a0c', .7, 0)
        for i in range(5): q = np.maximum(abs(y - (1.632 + i * .014)) - .0035, abs(x - .362) - .080); M.over(c, fr * (z < .09) * (1 - M.sm(-.0006, .0006, q)), '#7b8089', .35, 1, h=.003)
        sd = c.N[:, 0] > .6; M.over(c, sd * (x < .484) * (x > .40) * (abs(y - 1.61) < .072) * (abs(z + .07) < .087), RED, .3, 0); c.u, c.v = -z, y; M.over(c, sd * M.stamp(c, M.glyphs('A2' if c.flip else 'A1'), .070, 1.610, .080) * (x < .484), '#e6e8ec', .4); M.over(c, (c.N[:, 1] > .6) * (y < 1.758) * (abs(z + .07) < .092) * (abs(x - .34) < .072), '#15161a', .5, .4); M.groove(c, y - 1.535, .0024, .0018); M.groove(c, abs(z + .070) - .118, .0024, .0016)
    m.both(unique=True, *[geo.solid('housing', hs, [.21, 1.46, -.26], [.52, 1.80, .12], 'clav_l', .0042, 330, paint=white(hp, seed=20), dens=1.0, maxdev=50)]); m.both(K.boxy('houselamp', .050, .050, .012, 'clav_l', K.look([0, 0, 1]), (.362, 1.565, .086), .004, .003, [sqlamp], size=(.050, .050), dens=.9)); m.both(beam('stub', (.215, 1.565, -.200), (.290, 1.590, -.130), .070, .070, 'clav_l', (0, 1, 0), dark(), .008, dens=.4))
    # upper arm: twin rails with a ram between; elbow clevis; the great forearm
    for s in (-1, 1): m.both(beam(f'rail{s}', (.215, 1.548, -.066 + s * .058), (.470, 1.548, -.066 + s * .058), .030, .040, 'uarm_l', (0, 1, 0), white(lambda c: M.groove(c, abs(c.v - .12) - .06, .0022, .0016), seed=22 + s), .006, .7))
    piston(m, 'ram', (.235, 1.560, -.066), (.455, 1.560, -.066), .019, 'uarm_l'); m.both(disc('elbowT', (.466, 1.552, -.066), (0, 1, 0), .068, .058, 'farm_l', dark(lambda c: M.hexbolt(c, [], .01)), dens=.8)); m.both(disc('elbowB', (.466, 1.338, -.066), (0, -1, 0), .056, .040, 'farm_l', dark(), 12, .6)); m.both(K.strap('armband', [(30, .335), (100, .335), (180, .335), (260, .335), (330, .335)], .046, .006, 'uarm_l', wrap=body.arm.mod(lambda a, l, r: r + .022), paint=hosep(), n=8, dens=.5))
    fr = S.prism([(.468, -.050), (.500, -.098), (.700, -.112), (.790, -.090), (.790, .070), (.735, .118), (.560, .118), (.500, .090), (.468, .050)], .108, 0, 'z', .030).at(0, 1.436, -.066); fr = fr - S.cyl(.066, .20, 0, 'x').at(.80, 1.425, -.060); fr = fr.cut(S.box(.075, .012, .064, .004).at(.625, 1.562, -.066), .003).groove(S.half([1, 0, 0], .700), .0018, .004).groove(S.half([1, 0, 0], .545), .0018, .004)
    def gp(c):
        x, y, z = c.P.T; M.over(c, M.sm(1.352, 1.348, y), DARK, .5, .5); up = c.N[:, 1] > .7; M.over(c, up * (y < 1.5535) * (abs(x - .625) < .076) * (abs(z + .066) < .065), RED, .3, 0); c.u, c.v = x, -z; M.over(c, up * M.stamp(c, M.glyphs('AUDIT', space=10), .625, .066, .036) * (y < 1.5535), '#e6e8ec', .4)
        for s in (-1, 1): M.over(c, (abs(c.N[:, 2]) > .7) * (1 - M.sm(-.0008, .0008, np.maximum(abs(y - 1.470) - .008, abs(x - .62) - .070))), RED, .32, 0)
        for i in range(5): q = np.maximum(abs(x - (.585 + i * .016)) - .0036, abs(y - 1.400) - .022); M.over(c, (abs(c.N[:, 2]) > .7) * (1 - M.sm(-.0006, .0006, q)), '#060607', .8, 0, h=-.003)
    m.both(unique=True, *[geo.solid('gauntlet', fr, [.45, 1.30, -.19], [.81, 1.58, .06], 'farm_l', .0044, 330, paint=white(gp, seed=30), dens=.95, maxdev=50)]); m.both(K.boxy('gauntlamp', .034, .034, .010, 'farm_l', K.look([0, 1, 0], (0, 0, -1)), (.752, 1.545, -.066), .003, .0025, [sqlamp], size=(.034, .034), dens=.9))
    for i, z in enumerate((-.120, -.062, -.004)): # iron fingers folded over the fist
        a = [np.array([.782, 1.522, z]), np.array([.868, 1.528, z]), np.array([.932, 1.478, z]), np.array([.922, 1.398, z])]
        for k in range(3): u = a[k + 1] - a[k]; n = np.array([-u[1], u[0], 0]) / np.linalg.norm(u); w = .040 - .004 * k; m.both(beam(f'claw{i}{k}', a[k] - u * .06, a[k + 1] + u * .10, w, .036 - .004 * k, 'hand_l', n, white(seed=40 + i) if k != 1 else dark(), .006, .55))
    m.both(sweep('armhose', geo.smooth_path([(.300, 1.505, -.150), (.380, 1.480, -.190), (.460, 1.470, -.200), (.540, 1.470, -.170)], 7), .013, lambda V: cloth.limb_w(V[:, 0], [(.25, {'uarm_l': 1}), (.43, {'uarm_l': 1}), (.50, {'farm_l': 1}), (.6, {'farm_l': 1})]), (0, 1, 0), hosep(), sides=6, caps=False, dens=.45))


def legs(m):
    for s in (0,):
        m.both(disc('hip', (.232, .930, -.004), (1, 0, 0), .066, .050, 'thigh_l', dark(), 14, .7)); m.both(beam('femur', (.232, .915, -.004), (.200, .545, .004), .060, .036, 'thigh_l', (1, 0, 0), white(lambda c: (M.groove(c, abs(c.v - .19) - .10, .0024, .0018), M.over(c, 1 - M.sm(-.001, .001, abs(c.v - .19) - .045), RED, .32, 0)), seed=50), .008, .8)); m.both(disc('kneeD', (.200, .532, .0), (1, 0, 0), .062, .052, 'calf_l', dark(), 14, .7)); m.both(beam('tibia', (.200, .520, -.004), (.176, .110, -.034), .054, .034, 'calf_l', (1, 0, 0), white(lambda c: M.groove(c, abs(c.v - .2) - .12, .0024, .0018), seed=51), .008, .8))
        piston(m, 'thighram', (.250, .860, .050), (.222, .585, .058), .015, 'thigh_l'); piston(m, 'calfram', (.216, .480, -.058), (.190, .170, -.086), .014, 'calf_l')
    for y, b, e in ((.780, 'thigh_l', .022), (.640, 'thigh_l', .024), (.330, 'calf_l', .024)): m.both(K.strap(f'band{y}', [(10, y), (90, y), (170, y), (250, y), (330, y), (370, y)], .040, .006, b, wrap=body.leg.mod(lambda a, l, r: r + e), paint=hosep(), n=10, dens=.45))
    T_ = [.14, .22, .32, .42, .50]; sn = cloth.facets(T_, [(.093, y, z) for y, z in zip(T_, (-.03, -.044, -.044, -.032, -.012))], [(0, [.090, .092, .102, .110, .108]), (50, [.082, .084, .092, .100, .098]), (-50, [.082, .084, .092, .100, .098]), (110, .11), (-110, .11), (180, .11)], 26); fs = on(sn, 0, .30); m.both(slab('shin', fs, soften(ang(fs, [(-50, .175), (-22, .15), (22, .15), (50, .175), (58, .36), (40, .470), (-40, .470), (-58, .36)]), .010, 1), 'calf_l', .004, .013, .005, (.06, .09), creases=[ang(fs, [(-25, .1), (-25, .5)]), ang(fs, [(25, .1), (25, .5)])], paint=white(lambda c: (panel(c, .011), M.over(c, 1 - M.sm(-.0008, .0008, M.rect(c, 0, .33, .014, .16, .002)), RED, .32, 0), M.hexbolt(c, [(s * .055, .42) for s in (-1, 1)], .006, .0022)), seed=52), dens=.9)); kn = (S.chbox(.050, .056, .034, .016) & S.sphere(.080).scale(.9, 1, .75)).at(.093, .535, .074); m.both(geo.solid('kneecap', kn, [.03, .46, .03], [.16, .61, .125], {'calf_l': .5, 'thigh_l': .5}, .0038, 80, paint=dark(), dens=.7))
    ft = S.prism([(-.072, -.140), (.072, -.140), (.080, .10), (.070, .215), (-.050, .215), (-.066, .10)], .020, .003, 'y').at(.094, .021, 0) | S.chbox(.058, .034, .070, .014).at(.096, .066, .120).both(S.half([0, .82, .57], .165), .003) | S.chbox(.050, .042, .040, .012).at(.094, .078, -.084); up = S.rings([(.03, .046, .10, 0, .02, 2.3), (.08, .042, .078, 0, -.006, 2.2), (.13, .046, .056, 0, -.032, 2.1), (.20, .046, .058, 0, -.046, 2)]).at(.090, 0, 0)
    for z in (-.09, -.04, .01, .06, .11, .16): ft = ft.cut(S.box(.2, .008, .007).at(.09, 0, z), .002)
    def fp(c): x, y, z = c.P.T; M.over(c, M.sm(.040, .043, y) * (abs(z - .12) < .09) * (z > .045), WHITE, .32, 0); M.over(c, M.sm(.040, .043, y) * (z < -.04) * (y < .125), RED, .32, 0); M.over(c, (y > .13) * 1.0, '#111215', .35, 0)
    p = geo.solid('footplate', ft | up, [-.02, -.004, -.17], [.20, .20, .235], 'foot_l', .0042, 330, paint=dark(fp), dens=.85, maxdev=50); z, y = p.V[:, 2], p.V[:, 1]; t = M.sm(.075, .135, z) * (y < .12); k = M.sm(.10, .18, y); W = np.zeros((len(z), 22)); W[:, rig.B['toe_l']] = t * (1 - k); W[:, rig.B['calf_l']] = k; W[:, rig.B['foot_l']] = 1 - W.sum(1); p.W = W; m.both(p)


def pack(m):
    """The weak spot: three bright cylinders in an open cradle."""
    M_ = K.look([0, 0, -1]); m.add(K.boxy('cradle', .330, .400, .070, 'spine3', M_, (0, 1.330, -.222), .030, .010, white(lambda c: (panel(c, .014), M.hexbolt(c, [(s * .140, t * .172) for s in (-1, 1) for t in (-1, 1)], .008, .003)), seed=60), dens=.7))
    for i, x in enumerate((-.090, 0, .090)):
        zc = -.338 - .012 * (i == 1); m.add(lathe(f'cell{i}', [(.040, -.135), (.040, .135)], 'spine3', 11, K.look([0, 1, 0], [0, 0, 1]), (x, 1.330, zc), paint=coolant, dens=.8))
        for sg in (1, -1): m.add(lathe(f'ccap{i}{sg}', [(.045, 0), (.048, .005), (.048, .026), (.036, .040), (.014, .044), (0, .044)], 'spine3', 11, K.look([0, sg, 0], [0, 0, 1]), (x, 1.330 + sg * .132, zc), paint=dark(), dens=.5))
    for y in (1.255, 1.405): m.add(beam(f'rib{y}', (-.168, y, -.345), (.168, y, -.345), .024, .020, 'spine3', (0, 1, 0), redp(), .004, .6))
    for s in (1, -1): m.add(beam(f'side{s}', (s * .168, 1.170, -.300), (s * .168, 1.490, -.300), .110, .022, 'spine3', (1, 0, 0), white(lambda c: [M.groove(c, c.v - y, .0022, .0018) for y in (.08, .16, .24)], seed=62 + s), .005, .6))
    for i in range(5): m.both(K.boxy(f'fin{i}', .072, .010, .100, 'spine3', K.look([1, 0, -.25]), (.176, 1.215 + i * .058, -.255), 0, .002, dark(), dens=.4))
    for s in (1, -1): m.add(sweep(f'hose{s}', geo.smooth_path([(s * .090, 1.500, -.335), (s * .110, 1.585, -.330), (s * .185, 1.640, -.285), (s * .250, 1.640, -.200)], 7), .016, 'spine3', (0, 0, 1), hosep(), sides=6, caps=False, dens=.5)); m.add(sweep(f'cable{s}', geo.smooth_path([(s * .120, 1.150, -.290), (s * .150, 1.060, -.250), (s * .170, 1.000, -.190)], 6), .011, lw_spine, (0, 0, 1), hosep(), sides=5, caps=False, dens=.4))
