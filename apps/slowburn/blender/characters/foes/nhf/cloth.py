"""Garment surfaces: high-resolution tables over the body wraps with folds, and faceted wraps for armour."""
import numpy as np
from . import body, fast, geo, rig
from .body import Wrap, X, Y, Z
from .geo import cloth


def table(wrap, l0, l1, grow, folds=(), nr=220, nc=256, amp=1.0, shift=None):
    """grow(a, l) -> metres of ease over the wrap; folds: functions (p, a, l, t) -> metres, p = unrolled noise coordinates.
    l0, l1 may be functions of the angle (uneven hems). shift(P, a, l, t) -> P: free deformation before the folds."""
    a = np.arange(nc) * 360.0 / nc; t = np.linspace(0, 1, nr); A, T = np.meshgrid(a, t); e0 = l0(a) if callable(l0) else np.full(nc, float(l0)); e1 = l1(a) if callable(l1) else np.full(nc, float(l1)); Lg = e0 + (e1 - e0) * T
    g = grow(A, Lg) if callable(grow) else np.full(A.shape, float(grow)); P = wrap.P(A, Lg, g); r = float(np.mean(np.linalg.norm(P - wrap.centre(Lg), axis=-1))); q = np.radians(A)
    if shift: P = shift(P, A, Lg, T)
    N = geo.Table(P).normals; p = np.stack([np.cos(q) * r, np.sin(q) * r, Lg], -1).reshape(-1, 3); h = np.zeros(A.shape)
    for f in folds: h += np.asarray(f(p, A.ravel(), Lg.ravel(), T.ravel())).reshape(A.shape)
    return geo.Table(P + N * (h * amp)[..., None])


def win(c, w): return lambda l: np.exp(-((l - c) / w) ** 2)


def creases(amp, around=5.0, along=17.0, seed=0, where=None, sharp=.24, skew=0.0, warp=.55):
    """Broken compression folds: long round the limb, short along it. where(a, l) -> 0..1."""
    def f(p, a, l, t):
        w = fast.noise(p, 7.0, 2, seed + 5) * warp / along * 3; q = p.copy(); q[:, 2] = p[:, 2] + w + skew * np.sin(np.radians(a) + seed) * .05; n = fast.noise(q, [around, around, along], 2, seed, gain=.35); r = np.exp(-(n / sharp) ** 2); m = fast.noise(p, 5.0, 2, seed + 11) * .5 + .62; h = amp * (r - .42) * np.clip(m, .1, 1.3)
        return h * (where(a, l) if where else 1)
    return f


def diamonds(amp, n=5, pitch=.055, seed=0, where=None, k=1.0):
    """Buckled zigzag folds, as in a sleeve pushed up or a trouser stacked on a boot."""
    def f(p, a, l, t):
        w = fast.noise(p, 6.0, 2, seed + 3); w2 = fast.noise(p, 9.0, 2, seed + 8); q = np.radians(a); s = (l + .012 * w2) / pitch * np.pi * 2; g = lambda x: np.exp(-((np.abs((x / (2 * np.pi)) % 1 - .5) * 2) / .42) ** 2 * k)
        h = np.maximum(g(s * .5 + n * .5 * q * 1.0 + 2.2 * w), g(s * .5 - n * .5 * q + 1.7 * w2 + 1.3)); h = amp * (h - .45); return h * (where(a, l) if where else 1)
    return f


def flutes(amp, n, seed=0, grow=1.0, jitter=.7, power=1.4, sharp=1.0):
    """Hanging folds that open towards t = 1 (the hem)."""
    def f(p, a, l, t): q = np.radians(a); w = fast.noise(np.stack([np.cos(q) * 1.3, np.sin(q) * 1.3, l * 1.2], 1), 1.0, 2, seed); s = np.sin(n * q + jitter * 4 * w + seed); s = np.sign(s) * np.abs(s) ** sharp; return amp * t ** power * grow * s * (1 + .5 * w)
    return f


def lumps(amp, freq=9, seed=0): return lambda p, a, l, t: amp * fast.noise(p, freq, 3, seed)
def seam(at, w=.004, depth=.0015):
    """Stitched seam line along the length at angle `at`."""
    def f(p, a, l, t): d = (a - at + 180) % 360 - 180; x = np.radians(d) * np.hypot(p[:, 0], p[:, 1]); return -depth * np.exp(-(x / w) ** 2)
    return f


def facets(l, centre, planes, p=18, na=180, e1=Z, e2=X):
    """Wrap with a rounded polygonal section. planes: [(angle, offsets)], offsets = scalar or list at the levels l."""
    l = np.asarray(l, float); ang = np.radians(np.arange(na) * 360 / na); R = np.zeros((len(l), na)); c = np.array([np.asarray(centre(x) if callable(centre) else centre[i], float) for i, x in enumerate(l)])
    for i in range(len(l)):
        s = 0
        for a, off in planes: o = off[i] if np.ndim(off) else off; s = s + np.maximum(np.cos(ang - np.radians(a)), 0) ** p / o ** p
        R[i] = np.minimum(np.maximum(s, 1e-30) ** (-1 / p), 1.35 * max(float(o[i] if np.ndim(o) else o) for _, o in planes))
    return Wrap(l, c, R, e1, e2)


def blend_w(P, wrapbones, smooth, F): return body.weights(P, wrapbones, smooth, F)


def fit(part, bones, smooth=4, extra=None):
    """Skin a cloth part from the body. extra(V, W) -> W may adjust."""
    W = body.weights(part.V, bones); W = body.relax(W, part.F, smooth, part.V)
    if extra: W = extra(part.V, W)
    W = np.maximum(W, 0); part.W = W / W.sum(1, keepdims=True); return part


TORSO = ('hips', 'spine1', 'spine2', 'spine3', 'neck', 'clav_l', 'clav_r')
ARM = ('spine3', 'clav_l', 'uarm_l', 'farm_l', 'hand_l')
LEG = ('hips', 'thigh_l', 'calf_l', 'foot_l')


def limb_w(l, stops):
    """Weights along a limb: stops = [(position, {bone: w})...], smoothly interpolated."""
    W = np.zeros((len(l), 22)); xs = np.array([s[0] for s in stops]); k = np.clip(np.searchsorted(xs, l) - 1, 0, len(xs) - 2); t = np.clip((l - xs[k]) / (xs[k + 1] - xs[k]), 0, 1); t = t * t * (3 - 2 * t)
    M = np.array([[s[1].get(n, 0) for n in rig.NAMES] for s in stops], float); return M[k] * (1 - t)[:, None] + M[k + 1] * t[:, None]


ARM_STOPS = [(.10, {'spine3': .55, 'clav_l': .45}), (.17, {'spine3': .15, 'clav_l': .45, 'uarm_l': .4}), (.25, {'clav_l': .08, 'uarm_l': .92}), (.30, {'uarm_l': 1}), (.41, {'uarm_l': 1}), (.466, {'uarm_l': .5, 'farm_l': .5}), (.52, {'farm_l': 1}), (.70, {'farm_l': 1}), (.75, {'farm_l': .5, 'hand_l': .5}), (.78, {'hand_l': 1})]
LEG_STOPS = [(.04, {'foot_l': 1}), (.10, {'foot_l': .5, 'calf_l': .5}), (.16, {'calf_l': 1}), (.46, {'calf_l': 1}), (.532, {'calf_l': .5, 'thigh_l': .5}), (.60, {'thigh_l': 1}), (.80, {'thigh_l': 1}), (.90, {'thigh_l': .62, 'hips': .38}), (.98, {'thigh_l': .2, 'hips': .8})]
arm_w = lambda V: limb_w(V[:, 0], ARM_STOPS)
leg_w = lambda V: limb_w(V[:, 1], LEG_STOPS)


def arm_facets(l, centre, planes, p=18, na=180): return facets(l, centre, planes, p, na, Y, Z)


def drape(f, C, axis, e1, e2, phi0, phi1, stop=None, folds=(), nr=150, nc=192, reach=.75):
    """Cloth laid over a solid: rays leave C at polar angle phi (degrees from `axis`) and azimuth a (from e1 towards e2); the outer skin
    of f is followed from phi0 to phi1, cut where stop(P, a) turns positive, and resampled evenly. Rows run from phi0 (t = 0) to the cut (t = 1)."""
    C, axis, e1, e2 = (np.asarray(v, float) for v in (C, axis, e1, e2)); a = np.arange(nc) * 360.0 / nc; k = 220; lo = phi0(a) if callable(phi0) else np.full(nc, float(phi0)); hi = phi1(a) if callable(phi1) else np.full(nc, float(phi1)); ph = np.radians(lo + (hi - lo) * np.linspace(0, 1, k)[:, None]); q = np.radians(a)[None]
    D = np.cos(ph)[..., None] * axis + np.sin(ph)[..., None] * (np.cos(q)[..., None] * e1 + np.sin(q)[..., None] * e2); r = np.full(D.shape[:2], reach)
    for _ in range(70): r = np.maximum(r - .85 * f((C + D * r[..., None]).reshape(-1, 3)).reshape(r.shape), .01)
    P = C + D * r[..., None]; T = np.zeros((nr, nc, 3)); s = stop(P, np.broadcast_to(a[None], r.shape)) if stop else None
    for j in range(nc):
        n = k - 1.0
        if s is not None:
            i = np.where(s[:, j] > 0)[0]
            if len(i) and i[0] > 0: i = i[0]; n = i - 1 + s[i - 1, j] / (s[i - 1, j] - s[i, j])
        x = np.linspace(0, n, k); c = np.stack([np.interp(x, np.arange(k), P[:, j, m]) for m in range(3)], 1); L = np.append(0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))); T[:, j] = np.stack([np.interp(np.linspace(0, L[-1], nr), L, c[:, m]) for m in range(3)], 1)
    from scipy.ndimage import gaussian_filter1d
    T = gaussian_filter1d(gaussian_filter1d(T, 1.6, axis=1, mode='wrap'), 1.5, axis=0, mode='nearest'); t = np.linspace(0, 1, nr); A, TT = np.meshgrid(a, t); Tb = geo.Table(T); N = Tb.normals; rad = .16; p = np.stack([np.cos(np.radians(A)) * rad, np.sin(np.radians(A)) * rad, TT * .35], -1).reshape(-1, 3); h = np.zeros(A.shape)
    for g in folds: h += np.asarray(g(p, A.ravel(), TT.ravel() * .35, TT.ravel())).reshape(A.shape)
    return geo.Table(T + N * h[..., None])


def ring_shell(name, rows, bone, na=24, th=.012, n=2.5, paint=None, front=None, closed=True, a0=0.0, a1=360.0, kit=0, dens=1.0, angle=40, **kw):
    """Collars and cuffs: rows = [(y, half_x, half_z, centre_z)] outside from bottom to top; the inside follows th behind, rim joined.
    front(a) -> 0..1 pulls the top rows down by front_drop metres (kw) for an open throat."""
    drop = kw.pop('front_drop', 0.0); a = np.linspace(a0, a1, na + 1); q = np.radians(a); c, s = np.cos(q), np.sin(q); k = (np.abs(s) ** n + np.abs(c) ** n) ** (-1 / n); R = np.array(rows, float); out = []
    for j, (y, hx, hz, cz) in enumerate(R): f = (j / (len(R) - 1)) * drop * (front(a) if front else 0); out.append(np.stack([s * k * hx, y - f * np.ones(na + 1), c * k * hz + cz], 1))
    out = np.array(out); inn = []
    for j, (y, hx, hz, cz) in enumerate(R): f = (j / (len(R) - 1)) * drop * (front(a) if front else 0); inn.append(np.stack([s * k * (hx - th), y - f * np.ones(na + 1), c * k * (hz - th) + cz], 1))
    G = np.concatenate([out, np.array(inn)[::-1]]); p = geo.grid(name, G, bone, paint, kit=kit, dens=dens, angle=angle, **kw); m = np.arange(len(p.F)) // 1; nn = np.cross(p.V[p.F[:, 1]] - p.V[p.F[:, 0]], p.V[p.F[:, 2]] - p.V[p.F[:, 0]]); cen = p.V[p.F].mean(1); r = cen - [0, 0, R[:, 3].mean()]; r[:, 1] = 0; o = np.array([p.V[f].mean(0) for f in p.F]); outer = (p.F.max(1) < len(R) * (na + 1)); p.F = p.F if (nn * r).sum(1)[outer].sum() > 0 else p.F[:, ::-1]; return p


def trousers(name, paint, grow, folds=(), yw=1.03, yc=.868, y0=.10, na=14, rows=None, bones=22, drop=.13, dens=1.0, hem=.0, **kw):
    """One leg of a pair of trousers with the seat built in: columns run from the front seam round the outside to the back seam (s < SP), then
    along the crotch. Add it together with its mirror; the two halves share the centre seam. grow(s, y), folds as in table()."""
    SP = .70; nr, nc = 260, 240; s = np.arange(nc) / nc; ys = np.linspace(yw, y0, nr); Sg, Yg = np.meshgrid(s, ys); T, L = body.torso, body.leg; g = grow(Sg, Yg) if callable(grow) else np.full(Sg.shape, float(grow)); out = Sg <= SP; sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    A = 180 * np.minimum(Sg / SP, 1.0); Pt = T.P(A, np.maximum(Yg, yc - .03), g); Pt[..., 0] *= np.clip(Sg / SP * 14, 0, 1) * np.clip((SP - Sg) / SP * 14, 0, 1) * out + ~out * 0 if False else 1.0; q = np.clip((Sg - SP) / (1 - SP), 0, 1); gc = g[:, :1]; f0, b0 = T.P(np.zeros(1), np.full(1, yc), float(np.mean(gc)))[0], T.P(np.full(1, 180.0), np.full(1, yc), float(np.mean(gc)))[0]
    Cr = np.stack([0 * q, yc - .022 * np.sin(np.pi * q), b0[2] + (f0[2] - b0[2]) * q], -1); top = np.where(out[..., None], Pt, Cr); top[..., 1] = np.where(out, np.maximum(Yg, yc - .03), np.minimum(Cr[..., 1], Yg + .02)); top[..., 1] = np.where(Yg < yc, Yg - np.where(out, 0, .0) + np.where(out, 0, 0), top[..., 1])
    ph = np.where(out, -38 + 256 * Sg / SP, 218 + 104 * q); Lp = L.P(ph, np.clip(Yg, .07, .93), g); Lp[..., 1] = Yg; Lp[..., 0] = np.maximum(Lp[..., 0], .004); w = sm(yc + .012, yc - drop, Yg); P = top * (1 - w)[..., None] + Lp * w[..., None]; up = Yg >= yc
    P = np.where((up & ~out)[..., None], Cr, P); P[..., 0] = np.where(up & out & ((Sg < 1e-6) | (abs(Sg - SP) < 1e-6)), 0, P[..., 0])
    M = P.copy()  # for normals: above the crotch the hidden columns continue as a mirror image, so the centre seams stay smooth
    k = int(round(SP * nc)); inn = np.arange(k + 1, nc); half = (k + nc) // 2; src = np.where(inn < half, 2 * k - inn, nc - inn); r = ys >= yc; M[np.ix_(r, inn)] = P[np.ix_(r, src)] * [-1, 1, 1]; Tn = geo.Table(M); N = Tn.normals; qa = 2 * np.pi * Sg; p = np.stack([np.cos(qa) * .09, np.sin(qa) * .09, Yg], -1).reshape(-1, 3); h = np.zeros(Sg.shape); aa = np.where(out, -38 + 256 * Sg / SP, 218 + 104 * q)
    for f in folds: h += np.asarray(f(p, aa.ravel(), Yg.ravel(), ((yw - Yg) / (yw - y0)).ravel())).reshape(Sg.shape)
    e = np.minimum(np.minimum(abs(Sg), abs(1 - Sg)), abs(Sg - SP)); e = np.where(up, np.clip(e * 16, 0, 1), 1.0); D = N * (h * e)[..., None]; T1 = geo.Table(P + D); T2 = M + D; T2[np.ix_(r, inn)] = (P + D)[np.ix_(r, src)] * [-1, 1, 1]; T1._n = geo.Table(T2).normals
    rows = rows or [yw, .97, .92, yc + .001, .835, .79, .72, .64, .575, .53, .485, .41, .30, .19, y0]; ts = [(yw - y) / (yw - y0) for y in rows]; no = na - 4; cols = np.concatenate([np.linspace(0, SP, no + 1), np.linspace(SP, 1, 5)[1:]]); A = cols[None]; t = np.array(ts)[:, None]; c = np.minimum(cols, 1 - 1e-9); G = T1.at(c[None], t); G[:, -1] = np.where(np.array(rows)[:, None] > yc, G[:, -1], G[:, 0]); G[np.array(rows) > yc, 0, 0] = 0; G[np.array(rows) > yc, no, 0] = 0
    for i, y in enumerate(rows):
        if y > yc: G[i, no + 1:] = T1.at(np.minimum(cols[no + 1:], 1 - 1e-9), np.full(4, (yw - (yc + .0005)) / (yw - y0))); G[i, -1] = G[[j for j, v in enumerate(rows) if v > yc][-1], 0]; G[i, no + 1:, 0] = 0
    Q = np.stack(np.broadcast_arrays(A, t), -1).copy(); n = lambda c: T1.normal(np.minimum(c.q[:, 0], 1 - 1e-6), c.q[:, 1])
    if hem: d = np.array([0, hem, 0]); G = np.concatenate([G, G[-1:] + (T.centre(np.array(1.0)) * 0 + L.centre(np.array(y0)) - G[-1:]) * [.09, 0, .09] + d * .2, G[-1:] + (L.centre(np.array(y0)) - G[-1:]) * [.12, 0, .12] + d]); Q = np.concatenate([Q, Q[-1:], Q[-1:]])
    pt = geo.grid(name, G, 'hips', paint, dens=dens, nrm=n, q=Q, angle=80, **kw); fn = np.cross(pt.V[pt.F[:, 1]] - pt.V[pt.F[:, 0]], pt.V[pt.F[:, 2]] - pt.V[pt.F[:, 0]]); nn = n(type('c', (), {'q': pt.q[pt.F].mean(1)})); pt.F = pt.F if (fn * nn).sum() > 0 else pt.F[:, ::-1]
    x, y = pt.V[:, 0], pt.V[:, 1]; W = np.zeros((len(x), bones)); th = sm(.985, .800, y); l = .5 + .5 * sm(0, .055, x); B_ = rig.B; kn = np.clip((.60 - y) / .135, 0, 1); kn = kn * kn * (3 - 2 * kn); ft = np.clip((.15 - y) / .09, 0, 1) * .22; W[:, 0] = 1 - th; W[:, B_['thigh_l']] = th * l * (1 - kn); W[:, B_['thigh_r']] = th * (1 - l); W[:, B_['calf_l']] = th * l * kn * (1 - ft); W[:, B_['foot_l']] = th * l * kn * ft; sp = sm(1.0, 1.10, y) * .5; W *= (1 - sp)[:, None]; W[:, B_['spine1']] += sp; pt.W = W; return pt
