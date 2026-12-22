"""Kurogane watch drone: a flat armoured hull on four ducted fans, one red eye, a gun slung underneath. Rigid; node `eye` and `muzzle` empties."""
import numpy as np
from nhf import geo, mats as M, sdf as S, shared as K
from nhf.geo import slab, flat, soften, lathe, sweep
from nhf.model import Model
import guard as G

FAN = [(.285, .012, .205), (.285, .012, -.205)]


def build():
    m = Model('drone', 1024); m.static = True; m.anchor = {'eye': (0, -.004, .262), 'muzzle': (0, -.150, .372)}; B = 'hips'
    hull = S.rings([(-.215, .060, .040, 0, .004, 3.2), (-.17, .105, .062, 0, .004, 3.4), (-.05, .128, .078, 0, .004, 3.6), (.08, .122, .076, 0, .002, 3.6), (.17, .098, .066, 0, -.002, 3.2), (.215, .072, .056, 0, -.004, 2.8)], 'z'); hull = hull.both(S.half([0, 1, .28], .078), .004).both(S.half([.62, .78, 0], .118).mx(), .004); hull = hull.add(S.chbox(.050, .020, .085, .012).at(0, .074, -.070), .004).cut(S.cyl(.060, .05, 0, 'z').at(0, -.004, .238), .004)
    for s in (0,): hull = hull.cut(S.box(.012, .018, .055, .003).at(.128, .012, -.02).mx(), .003).groove(S.half([0, 0, 1], .098), .0014, .003).groove(S.half([0, 0, 1], -.120), .0014, .003)
    def hp(c):
        x, y, z = c.P.T; sd = abs(c.N[:, 0]) > .5; M.over(c, sd * (abs(x) < .1205) * (abs(y - .012) < .0185) * (abs(z + .02) < .056), '#060607', .7, 0); c.u, c.v = x, -z; M.over(c, (c.N[:, 1] > .7) * M.stamp(c, M.glyphs('D-3'), 0, .072, .040), G.INK, .5); M.over(c, (c.N[:, 1] > .5) * (1 - M.sm(-.0008, .0008, abs(x) - .006)) * (z > .02) * (z < .19), G.RED, .4, 0)
    m.sym(geo.solid('hull', hull, [-.15, -.10, -.24], [.15, .12, .24], B, .0036, 520, sym=True, share=False, paint=G.armour(hp), dens=1.15))
    m.add(lathe('eyering', [(.058, -.024), (.062, .012), (.056, .020), (.047, .012), (.045, -.004)], B, 18, K.look([0, 0, 1]), (0, -.004, .216), paint=G.gun(), dens=1.1)); m.add(lathe('lens', [(.046, .0), (.038, .016), (.022, .026), (0, .030)], B, 16, K.look([0, 0, 1]), (0, -.004, .208), paint=[lens], dens=1.4))
    for i, (x, y, z) in enumerate(FAN):
        prof = [(.136, -.026), (.132, .0), (.136, .024), (.144, .030), (.153, .024), (.157, .0), (.153, -.022), (.145, -.028), (.136, -.026)]; Mu = K.look([0, 1, 0], [0, 0, 1])
        def rp(c): M.groove(c, c.v - .098, .0016, .001); a = c.q[:, 0] % 90; M.over(c, (abs(c.v - .080) < .010) * (abs(a - 45) < 16), G.RED, .4, 0); M.groove(c, (c.q[:, 0] % 45 - 22.5) * .0026, .0014, .001)
        m.both(lathe(f'duct{i}', prof, B, 20, Mu, (x, y, z), paint=G.armour(rp), dens=.8, angle=50)); m.both(lathe(f'hub{i}', [(0, -.030), (.022, -.030), (.028, -.020), (.028, .010), (.020, .024), (0, .028)], B, 9, Mu, (x, y, z), paint=G.gun(), dens=.6))
        for k in range(3): t = np.radians(k * 120 + 40 * (1 if i else -1) + 90); d = np.array([np.cos(t), 0, np.sin(t)]); c = np.array([x, y - .012, z]); m.both(sweep(f'vane{i}{k}', [c + d * .024, c + d * .136], [(-.002, -.014), (.002, -.014), (.004, .0), (.002, .014), (-.002, .014), (-.004, .0)], B, (0, 1, .35), paint=G.gun(), dens=.5, caps=False))
        a, b = np.array([.095, .010, z * .62]), np.array([x - .118 * .82, y, z - np.sign(z) * .118 * .57]); m.both(sweep(f'arm{i}', [a, b], [(-.030, -.012), (.030, -.012), (.034, 0), (.030, .012), (-.030, .012), (-.034, 0)], B, (0, 1, 0), paint=G.armour(), dens=.7, caps=False))
        m.both(K.boxy(f'navlamp{i}', .020, .014, .006, B, K.look([.72, 0, np.sign(z) * .69]), (x + .156 * .72, y, z + np.sign(z) * .156 * .69), .002, .0015, [G.lamp], size=(.020, .014), dens=.9))
    # gun, mount, skids, aerials
    m.add(K.boxy('mount', .060, .070, .050, B, K.look([0, -1, 0], (0, 0, 1)), (0, -.066, .030), .010, .005, G.gun(), dens=.7)); rc = S.chbox(.026, .032, .105, .008).at(0, -.150, .055) | S.chbox(.020, .044, .030, .006).at(0, -.162, -.020) ; m.add(geo.solid('receiver', rc, [-.04, -.22, -.07], [.04, -.10, .18], B, .003, 110, paint=G.armour(lambda c: M.groove(c, c.P[:, 2] - .06, .0016, .0012)), dens=.9)); m.add(lathe('barrel', [(.0125, 0), (.0125, .150), (.019, .155), (.019, .205), (.014, .212), (.009, .212), (.009, .190)], B, 9, K.look([0, 0, 1]), (0, -.150, .155), paint=G.gun(lambda c: [M.over(c, 1 - M.sm(-.0008, .0008, abs(c.v - x) - .0035), '#060607', .7, 0) for x in (.165, .178, .191)]), dens=.8)); m.add(K.boxy('magbox', .050, .062, .040, B, K.look([1, 0, 0]), (.024, -.158, .030), .006, .004, G.armour(lambda c: M.text(c, '40', 0, 0, .020, G.INK)), dens=.8)); m.add(lathe('sight', [(.010, 0), (.010, .030), (0, .030)], B, 7, K.look([0, 0, 1]), (-.030, -.125, .105), paint=G.gun(), dens=.6))
    m.both(sweep('skid', geo.smooth_path([(.085, -.060, .070), (.108, -.140, .062), (.112, -.195, .030), (.112, -.200, -.060), (.108, -.150, -.100), (.085, -.060, -.105)], 9), .0062, B, (1, 0, 0), G.rubber(), sides=5, caps=False, dens=.5)); m.both(sweep('aerial', [(.045, .080, -.140), (.060, .190, -.215)], .0028, B, (1, 0, 0), G.rubber(), sides=4, dens=.4)); m.add(K.boxy('battery', .092, .056, .040, B, K.look([0, 0, -1]), (0, .006, -.208), .008, .005, G.armour(lambda c: [M.over(c, 1 - M.sm(-.0006, .0006, M.rect(c, -.024 + .016 * k, .006, .010, .010, .001)), '#ff5058', .3, 0, .7) for k in range(4)]), dens=.9))
    return m


def lens(c): r = np.hypot(c.P[:, 0], c.P[:, 1] + .004); M.over(c, np.ones(c.n_), '#160306', .06, 0); M.over(c, 1 - M.sm(.026, .029, r), '#ff9aa0', .1, 0, 1.0); M.over(c, np.exp(-((r - .034) / .0022) ** 2), '#ff5058', .1, 0, .5); M.over(c, np.exp(-((r - .0145) / .0014) ** 2) * .5, None, None, None, .5)
