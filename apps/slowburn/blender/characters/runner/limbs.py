"""Trousers (simulated with bent knees), boots (lofted, with a lugged sole) and gloved fists closed round a pistol grip."""
import os
import pickle

import numpy as np

from common import cloth as C, mesh as M, sdf
from common.part import Part, chamfer_box, place, merged
from common.rig import qaxis
from . import body as bd
from .coat import CACHE
from .gear import hard, ribbon
from .zones import Z

NH, LEG_ROWS = 24, 15
KNEE_Y, BOOT_Y = .5318, .375


# ---------------------------------------------------------------- trousers
def _leg_field(grow=.0):
    b = bd.fit_body(bd.REST, grow=.011 + grow, arms=False, head=False)
    # slim cut: ease the calf in, keep a little room at the knee
    return b


def trouser_cage():
    P, F = [], []
    add = lambda p: (P.append(np.asarray(p, float)), len(P) - 1)[1]
    hy = [1.030, .985, .935, .885, .840]
    hips = [[None] * NH for _ in hy]
    for r, y in enumerate(hy):
        for c in range(NH):
            a = 2 * np.pi * c / NH
            hips[r][c] = add((.160 * np.sin(a), y, -.010 + .125 * np.cos(a)))
    for r in range(len(hy) - 1):
        for c in range(NH):
            F.append([hips[r][c], hips[r][(c + 1) % NH], hips[r + 1][(c + 1) % NH], hips[r + 1][c]])
    bridge = [add((0, .800 - .006 * np.sin(np.pi * k / 4), .055 - .125 * k / 4)) for k in (1, 2, 3)]
    legs = {}
    ys = np.r_[np.linspace(.800, .610, 6)[0:], np.linspace(.575, .490, 4), np.linspace(.450, .330, LEG_ROWS - 10)]
    for s, x in (('l', 1), ('r', -1)):
        if s == 'l':
            top = [hips[-1][c] for c in range(NH // 2 + 1)] + bridge[::-1]
        else:
            top = [hips[-1][(NH // 2 + c) % NH] for c in range(NH // 2 + 1)] + bridge
        prev = top
        K = len(top)
        rings = [top]
        for y in ys:
            row = []
            for k in range(K):
                p = P[top[k]]
                a = np.arctan2(p[0] - x * .089, p[2] + .005)
                row.append(add((x * .089 + .075 * np.sin(a), y, -.005 + .075 * np.cos(a))))
            for k in range(K):
                k2 = (k + 1) % K
                F.append([prev[k], prev[k2], row[k2], row[k]])
            prev = row
            rings.append(row)
        legs[s] = rings
    V, F = np.array(P), np.array(F)
    f = _leg_field()
    fn = M.face_normals(V, F)
    c = V[F].mean(1)
    ax = np.stack([np.where(c[:, 1] > .82, 0, np.sign(c[:, 0]) * .089), c[:, 1], np.full(len(c), -.008)], 1)
    bad = np.sum(fn * (c - ax), 1) < 0
    if bad.mean() > .5:
        F = F[:, ::-1]
    rows = {}
    for r, y in enumerate(hy):
        rows[y] = hips[r]
    fixy = np.full(len(V), np.nan)
    for r, y in enumerate(hy[:1]):
        fixy[hips[r]] = y
    for s in 'lr':
        fixy[legs[s][-1]] = ys[-1]

    def onto(X):
        X = sdf.project(f, X, 2)
        q = ~np.isnan(fixy)
        X[q, 1] = fixy[q]
        X[bridge, 0] = 0
        X[[hips[r][0] for r in range(len(hy))], 0] = 0
        X[[hips[r][NH // 2] for r in range(len(hy))], 0] = 0
        return X
    V = M.relax_on(onto, V, F, 90, .5)
    # rows back to their heights (keeps loops at the knee)
    return dict(V=V, F=F, hips=hips, legs=legs, bridge=bridge, ys=ys)


def leg_weights(P, rig):
    B = rig.index
    W = np.zeros((len(P), len(rig)))
    y = P[:, 1]
    sl = M.smoothstep(-.035, .035, P[:, 0])
    t = M.smoothstep(.965, .800, y)
    t = t * (1 - .35 * np.exp(-(P[:, 0] / .035) ** 2) * M.smoothstep(.70, .80, y))
    c = M.smoothstep(KNEE_Y + .058, KNEE_Y - .052, y)
    W[:, B['hips']] = 1 - t
    for s, k in (('l', sl), ('r', 1 - sl)):
        W[:, B['thigh_' + s]] = t * k * (1 - c)
        W[:, B['calf_' + s]] = t * k * c
    return W / W.sum(1, keepdims=True)


def bent_legs(hip=16, knee=34):
    q = np.zeros((22, 4))
    q[:, 3] = 1
    B = bd.B
    for s, k in (('l', 1.0), ('r', .85)):
        q[B['thigh_' + s]] = qaxis((1, 0, 0), -hip * k)
        q[B['calf_' + s]] = qaxis((1, 0, 0), knee * k)
    return bd.CORE.fk(bd.H[0].copy(), q)


def trousers_sim(fresh=False):
    fn = CACHE + '/trousers.pkl'
    if os.path.exists(fn) and not fresh:
        return pickle.load(open(fn, 'rb'))
    c = trouser_cage()
    V0, F0 = c['V'], c['F']
    pose = bent_legs()
    W0 = leg_weights(V0, bd.CORE)
    f = _leg_field()
    rng = np.random.default_rng(17)
    X = None
    posed = bd.Pose.__new__(bd.Pose)
    posed.rig, (posed.p, posed.q) = bd.CORE, pose
    from common.rig import qmat
    posed.R = qmat(posed.q)
    inner = bd.fit_body(posed, grow=.0035, arms=False, head=False)
    col = C.GridSDF(inner, (-.30, .10, -.40), (.30, 1.10, .40), .010)
    for lv, steps, bend, rad in ((1, 700, .45, .010), (2, 420, .35, .0055)):
        S, Fh, _ = M.catmull_clark(F0, len(V0), lv)
        R0 = sdf.project(f, S @ V0, 1)
        W = leg_weights(R0, bd.CORE)
        R = bd.CORE.skin(R0, W, *pose)
        y0 = R0[:, 1]
        from scipy.spatial import cKDTree
        t = cKDTree(R)

        def ease(mid, d):
            _, i = t.query(mid)
            y = y0[i]
            al = 1.015 + .075 * np.exp(-((y - KNEE_Y) / .085) ** 2) + .070 * M.smoothstep(.47, .39, y) + .030 * M.smoothstep(.76, .86, y)
            c2 = d[:, 1] ** 2
            return np.sqrt(al ** 2 * c2 + 1.015 ** 2 * (1 - c2))
        cl = C.Cloth(R if X is None else S2 @ X, Fh, rest=R, ease=ease, bend=bend, shear=.5)
        pin = (y0 > 1.02) | (y0 < .338)
        cl.pin(pin, R)
        cl.goal(.0025, R)
        if X is None:
            cl.x += rng.normal(0, .0008, R.shape) * (~pin)[:, None]
        X = cl.run(steps, col, thickness=0, damping=4, gravity=4, friction=.35, self_radius=rad, report=steps, ramp=.1)
        S2, _, _ = M.catmull_clark(Fh, len(X), 1)
    X = np.where(pin[:, None], X, M.smooth(X, Fh, 2, .4))
    XT = bd.CORE.unskin(X, W, *pose)
    out = dict(cage=c, X=XT, R=R0, Fh=Fh)
    pickle.dump(out, open(fn, 'wb'))
    return out


def trousers_part(rig, sim):
    c = sim['cage']
    V0, F0 = c['V'], c['F']
    S, F, par = M.subdivide(F0, len(V0), 2)
    V = M.fit_coarse(S, sim['X'], V0, F0, reg=.01)
    X = sim['X'].copy()
    for A in (V, X):                                      # the top ducks in under the coat
        k = 1 - .16 * M.smoothstep(.945, 1.010, A[:, 1])
        A[:, 0] *= k
        A[:, 2] = -.008 + (A[:, 2] + .008) * k
        A[:, 1] -= .022 * M.smoothstep(.99, 1.03, A[:, 1])
    # pattern pieces: each leg front and back, split at outseam and inseam and down the centre
    nh = 4 * NH
    fi = np.arange(len(F0))
    isl = np.empty(len(F0), int)
    col = fi[:nh] % NH
    isl[:nh] = np.where(col < NH // 4, 0, np.where(col < NH // 2, 1, np.where(col < 3 * NH // 4, 3, 2)))
    K = NH // 2 + 4
    nl = (len(F0) - nh) // 2
    for s, b in ((0, nh), (1, nh + nl)):
        k = np.arange(nl) % K
        # left ring: front centre .. outseam (NH/4) .. back centre (NH/2), then the bridge back to front
        if s == 0:
            isl[b:b + nl] = np.where((k < NH // 4) | (k >= K - 2), 0, 1)
        else:
            isl[b:b + nl] = np.where((k >= NH // 4) & (k < K - 2), 2, 3)
    # right-hand top quadrants: back right joins the right back piece (3), front right joins the front (2)
    W = leg_weights(V0, rig)
    return Part('trousers', V, F0, Z.TROUSER, W, isl, HV=X, levels=2, Q=V0, tag={}, density=.80)


# ---------------------------------------------------------------- boots
def boot_parts(rig, x=1):
    """Left boot (mirrored for the right). Rings follow the leg down, fan round the ankle and run out along the foot."""
    s = 'l'
    K = 18
    # top (y, z), bottom (y, z), half width, x shift, squareness
    R = [((.3800, .0370), (.3920, -.0960), .0635, 0, 2.1), ((.3480, .0370), (.3540, -.0985), .0630, 0, 2.1), ((.3000, .0325), (.3020, -.1010), .0605, 0, 2.1),
         ((.2400, .0260), (.2380, -.0960), .0550, 0, 2.1), ((.1880, .0215), (.1780, -.0850), .0480, 0, 2.1), ((.1480, .0230), (.1260, -.0820), .0445, 0, 2.15),
         ((.1260, .0360), (.0820, -.0960), .0455, .0005, 2.2), ((.1110, .0550), (.0440, -.1010), .0465, .0015, 2.3), ((.0990, .0790), (.0380, -.0420), .0465, .0030, 2.4),
         ((.0905, .1060), (.0370, .0330), .0500, .0045, 2.5), ((.0850, .1340), (.0370, .0930), .0535, .0050, 2.6), ((.0810, .1620), (.0375, .1400), .0535, .0040, 2.7),
         ((.0740, .1880), (.0380, .1780), .0470, .0010, 2.6), ((.0600, .2080), (.0400, .2050), .0320, -.0020, 2.3)]
    th = np.linspace(0, 2 * np.pi, K, endpoint=False)   # 0 = top / front, quarter = outside (+x)
    P = []
    for (ty, tz), (by, bz), a, dx, n in R:
        t, b = np.array([ty, tz]), np.array([by, bz])
        c, h = (t + b) / 2, (t - b) / 2
        k = (np.abs(np.sin(th)) ** n + np.abs(np.cos(th)) ** n) ** (-1 / n)
        q = c[None] + (np.cos(th) * k)[:, None] * h[None]
        # flatter towards the sole: widest line sits low on the foot
        w = a * np.sin(th) * k
        P.append(np.stack([.089 + dx + w, q[:, 0], q[:, 1]], 1))
    P = np.stack(P, 1)                                   # (K, rows, 3)
    m = P.shape[1]
    V = P.reshape(-1, 3)
    F = M.grid(K, m, closed_u=True)
    cen = P.mean(0)
    fn = M.face_normals(V, F)
    j = np.tile(np.arange(m - 1), K)
    if np.sum(fn * (V[F].mean(1) - (cen[j] + cen[j + 1]) / 2)) < 0:
        F = M.flip(F)
        fl = True
    # inner lip at the top, toe cap
    lip = np.stack([.089 + (P[:, 0, 0] - .089) * .86, P[:, 0, 1] - .014, -.028 + (P[:, 0, 2] + .028) * .86], 1)
    n0 = len(V)
    V = np.concatenate([V, lip])
    L = np.array([[i * m, ((i + 1) % K) * m, n0 + (i + 1) % K, n0 + i] for i in range(K)])
    if np.sum(M.face_normals(V, L)[:, 1]) < 0:
        L = M.flip(L)
    T = M.fan([i * m + m - 1 for i in range(K)])
    if M.face_normals(V, T)[:, 2].sum() < 0:
        T = M.flip(T)
    F = np.concatenate([F, L, T])
    zone = np.full(len(F), Z.BOOT)
    y, z = V[:, 1], V[:, 2]
    W = np.zeros((len(V), len(rig)))
    B = rig.index
    toe = M.smoothstep(.085, .145, z) * M.smoothstep(.14, .10, y)
    calf = M.smoothstep(.115, .235, y + .15 * np.clip(z - .0, 0, .1))
    W[:, B['toe_' + s]] = toe
    W[:, B['calf_' + s]] = calf * (1 - toe)
    W[:, B['foot_' + s]] = (1 - calf) * (1 - toe)
    u = np.r_[np.repeat(th / (2 * np.pi), m), th / (2 * np.pi)]
    v = np.r_[np.tile(np.linspace(0, 1, m), K), np.full(K, -.03)]
    # seam up the back / under the foot
    nf = K * (m - 1)
    F2, V2, W2, tag = _open(F, V, W, {'u': u, 'v': v}, K, m, K // 2, n0)
    up = Part('boot_l', V2, F2, zone, W2, np.r_[np.zeros(nf + K, int), np.ones(len(T), int)], levels=2, curved=True, tag=tag, density=.88)
    # ---- sole
    O = np.array([(0, -.1200), (.0300, -.1130), (.0465, -.0890), (.0490, -.0500), (.0465, -.0100), (.0480, .0300), (.0560, .0720), (.0610, .1120), (.0585, .1520), (.0460, .1880),
                  (.0240, .2120), (-.0040, .2200), (-.0280, .2100), (-.0440, .1840), (-.0520, .1480), (-.0530, .1080), (-.0490, .0680), (-.0415, .0250), (-.0385, -.0150), (-.0420, -.0520), (-.0430, -.0890), (-.0290, -.1130)])
    O = O + np.array([.001, 0])
    n = len(O)
    a, b = np.roll(O, 1, 0), np.roll(O, -1, 0)
    t = b - a
    N2 = np.stack([-t[:, 1], t[:, 0]], 1) / np.linalg.norm(t, axis=1, keepdims=True)
    if np.sum(N2 * (O - O.mean(0))) < 0:
        N2 = -N2
    toeup = .016 * np.clip((O[:, 1] - .125) / .095, 0, 1) ** 2
    heel = .008 * np.clip((-.085 - O[:, 1]) / .035, 0, 1) ** 2
    arch = .0125 * np.clip(1 - np.abs(O[:, 1] + .012) / .040, 0, 1) ** .6      # heel block and forefoot are separate
    # (outward, height): welt, side, light groove, lug wall, ground edge
    sec = [(-.0060, .0480), (.0018, .0455), (.0026, .0350), (-.0008, .0330), (-.0008, .0265), (.0030, .0245), (.0048, .0070), (-.0030, .0000)]
    rows = []
    for o, h in sec:
        q = O + N2 * o
        k = 1.0 if h < .03 else .75
        hh = h + arch * np.clip(1 - h / .024, 0, 1)
        rows.append(np.stack([.089 + q[:, 0], hh + toeup * (1 if h < .035 else .8) + heel * (1 - h / .048), q[:, 1]], 1))
    Vs = np.concatenate(rows)
    ms = len(sec)
    Fs = np.array([[r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n, (r + 1) * n + i] for r in range(ms - 1) for i in range(n)])
    fnn = M.face_normals(Vs, Fs)
    ctr = Vs[Fs].mean(1) - np.array([.089, .02, 0])
    out = np.repeat(np.c_[N2[:, 0], np.zeros(n), N2[:, 1]][None], ms - 1, 0).reshape(-1, 3)
    if np.sum(fnn * out) < 0:
        Fs = M.flip(Fs)
    base = (ms - 1) * n
    Bt = M.fan([base + i for i in range(n)])
    if M.face_normals(Vs, Bt)[:, 1].sum() > 0:
        Bt = M.flip(Bt)
    Fz = np.concatenate([Fs, Bt])
    r = np.repeat(np.arange(ms - 1), n)
    zone = np.r_[np.where(r == 3, Z.EDGE, Z.RUBBER), np.full(len(Bt), Z.RUBBER)]
    W = np.zeros((len(Vs), len(rig)))
    toe = M.smoothstep(.090, .140, Vs[:, 2])
    W[:, B['toe_l']] = toe
    W[:, B['foot_l']] = 1 - toe
    isl = np.r_[np.where(np.tile(np.arange(n), ms - 1) < n // 2, 0, 1), np.full(len(Bt), 2)]
    sole = Part('sole_l', Vs, Fz, zone, W, isl, N=M.normals(Vs, Fz), tag={'v': np.repeat(np.linspace(0, 1, ms), n), 'u': np.tile(np.arange(n) / n, ms)}, density=.80)
    # ---- ankle strap, buckle, heel tab
    kit = []
    ring = 5
    pts, nn = P[:, ring] * .55 + P[:, ring - 1] * .45, None
    cc = pts.mean(0)
    nn = pts - cc
    nn[:, 1] *= .2
    nn /= np.linalg.norm(nn, axis=1, keepdims=True)
    pts = pts + nn * .0015
    P2, N3 = np.vstack([pts, pts[:1]]), np.vstack([nn, nn[:1]])
    Vb, Fb, uu, vv = ribbon(P2, N3, .024, .0040)
    wb = np.zeros((len(Vb), len(rig)))
    wb[:, B['calf_l']], wb[:, B['foot_l']] = .45, .55
    kit.append(hard('k', Vb, Fb, Z.WEB, rig, wb))
    i = 3                                               # outside front
    p = pts[i] + nn[i] * .0062
    tt = pts[i + 1] - pts[i - 1]
    Vc, Fc = chamfer_box((.0125, .0150, .0042), .0020, open_back=True)
    kit.append(hard('k', place(Vc, p, x=tt, z=nn[i]), Fc, Z.PLASTIC, rig, np.tile(wb[0], (len(Vc), 1))))
    Vc, Fc = chamfer_box((.0110, .0260, .0030), .0018, open_back=True)
    wt = np.zeros(len(rig))
    wt[B['calf_l']] = 1
    kit.append(hard('k', place(Vc, (.089, .3750, -.1010), x=(-1, 0, 0), y=(0, 1, -.06)), Fc, Z.WEB, rig, np.tile(wt, (len(Vc), 1))))
    k = merged('bootkit_l', kit)
    k.density = .7
    return [up, sole, k]


def _open(F, V, W, tag, K, m, at, lip0):
    col = np.r_[np.arange(m) + at * m, lip0 + at]
    new = len(V) + np.arange(len(col))
    mp = dict(zip(col.tolist(), new.tolist()))
    F = F.copy()
    i = np.repeat(np.arange(K), m - 1)
    faces = np.r_[np.nonzero(i == at - 1)[0], K * (m - 1) + at - 1]
    for f in faces:
        F[f] = [mp.get(v, v) for v in F[f].tolist()]
    V, W = np.concatenate([V, V[col]]), np.concatenate([W, W[col]])
    tag = {k: np.concatenate([a, a[col]]) for k, a in tag.items()}
    u = tag['u']
    q = np.arange(len(u)) >= new[0]
    lo = (u < at / K - 1e-9) & ~q
    u = np.where(lo, u + 1, u)
    u[q] = at / K + 1
    tag['u'] = u
    return F, V, W, tag


# ---------------------------------------------------------------- hands
RAKE = np.tan(np.radians(14))
GRIP = np.array([.086, -.032, .012])


def hand_field():
    """Left fist in hand space: u along the hand, v towards the back of it, w towards the thumb. Returns named fields."""
    ru = lambda w: RAKE * (w - GRIP[2])
    fing = {}
    for n, w, r, k in (('middle', .0130, .0092, 1.0), ('ring', -.0075, .0088, .985), ('little', -.0265, .0078, .93)):
        o = ru(w)
        fing[n] = ([(.0960 + o, .0050 - (.0035 if n == 'little' else 0), w), (.1238 * k + o + (.0 if k == 1 else .001), -.0245, w * 1.0), (.1130 * k + o, -.0525, w), (.0900 + o, -.0585, w - .001)], r)
    o = ru(.034)
    fing['index'] = ([(.0985 + o * .7, .0060, .0335), (.1330 + o * .5, -.0110, .0410), (.1405, -.0350, .0465), (.1290, -.0520, .0480)], .0088)
    fing['thumb'] = ([(.0230, -.0060, .0270), (.0560, -.0230, .0510), (.0850, -.0540, .0540), (.1110, -.0590, .0490)], .0104)
    inner, outer = [], []
    for n, (p, r) in fing.items():
        p = np.array(p)
        inner.append(sdf.tube(p, [r * 1.0, r * 1.02, r * .96, r * .84]))
        inner.append(sdf.sphere(p[1], r * 1.10))
        inner.append(sdf.sphere(p[2], r * 1.03))
        f = .62 if n != 'thumb' else .40
        a = p[0] if n != 'thumb' else p[1]
        e = p[1] if n != 'thumb' else p[2]
        q = a + (e - a) * f
        rr = r + .0020
        cone_ = sdf.tube([p[0], a, q] if n == 'thumb' else [a, q], [rr * 1.12, rr * 1.08, rr] if n == 'thumb' else [rr * 1.06, rr])
        d = (e - a) / np.linalg.norm(e - a)
        outer.append(sdf.inter(cone_, sdf.plane(q, d), k=.0008))
        # rolled hem of the cut finger
        outer.append(sdf.torus(q - d * .0012, d, r + .0010, .0014))
    inner = sdf.union(*inner, k=.0022)
    palm = sdf.union(
        sdf.box((.0560, -.0005, .0010), (.0440, .0150, .0385), r=.0125),
        sdf.ellipsoid((.0360, -.0120, .0240), (.0290, .0150, .0170)),
        sdf.ellipsoid((.0420, -.0130, -.0220), (.0360, .0125, .0160)),
        sdf.tube([(.0920, .0030, .0310), (.0960, .0050, .0100), (.0920, .0035, -.0110), (.0850, .0000, -.0280)], [.0125, .0132, .0125, .0110]), k=.012)
    wrist = sdf.union(sdf.cone((-.0720, .0, 0), (.0100, -.0005, 0), .0340, .0305, squash=(1.12, .88), up=(0, 1, 0)), palm, k=.018)
    glove = sdf.union(wrist, *outer, k=.0035)
    grip = sdf.box(GRIP + np.array([0, 0, -.005]), (.0245, .0142, .0600), axes=[[np.cos(np.radians(14)), 0, -np.sin(np.radians(14))], [0, 1, 0], [np.sin(np.radians(14)), 0, np.cos(np.radians(14))]], r=.011)
    glove = sdf.cut(glove, grip, k=.003)
    # knuckle guard and back plate, strap
    kn = []
    for (p, r), w in ((fing['index'], 0), (fing['middle'], 0), (fing['ring'], 0), (fing['little'], 0)):
        p = np.array(p)
        kn.append(sdf.ellipsoid(p[0] + np.array([-.0015, .0088, 0]), (.0118, .0060, .0088)))
    guard = sdf.union(*kn, sdf.box((.0830, .0125, .0020), (.0085, .0042, .0330), r=.0035), k=.004)
    plate = sdf.inter(sdf.box((.0470, .0120, .0030), (.0210, .0070, .0215), r=.0050), sdf.offset(wrist, .0032), k=.0015)
    strap = sdf.inter(sdf.offset(wrist, .0030), sdf.plane((.0190, 0, 0), (1, 0, 0)), sdf.plane((-.0060, 0, 0), (-1, 0, 0)), k=.0015)
    cuff = sdf.inter(sdf.offset(wrist, .0018), sdf.plane((-.0120, 0, 0), (1, 0, 0)), k=.001)
    return dict(inner=inner, glove=sdf.union(glove, cuff, k=.001), guard=guard, plate=plate, strap=strap, fing=fing)


def hand_part(rig, target=820, fresh=False):
    fn = CACHE + '/hand.pkl'
    if os.path.exists(fn) and not fresh:
        d = pickle.load(open(fn, 'rb'))
    else:
        f = hand_field()
        everything = lambda p: np.min([f[k](p) for k in ('inner', 'glove', 'guard', 'plate', 'strap')], axis=0)
        end = sdf.plane((-.0660, 0, 0), (-1, 0, 0))
        HV, HF = sdf.mesh(sdf.inter(everything, end), (-.070, -.080, -.055), (.160, .032, .075), .00135)
        import bpy
        me = bpy.data.meshes.new('h')
        me.from_pydata(HV.tolist(), [], HF.tolist())
        ob = bpy.data.objects.new('h', me)
        bpy.context.scene.collection.objects.link(ob)
        # a gently smoothed copy decimates into better triangles than raw marching cubes
        s = ob.modifiers.new('s', 'SMOOTH')
        s.factor, s.iterations = .5, 4
        m = ob.modifiers.new('d', 'DECIMATE')
        m.ratio = target / len(HF)
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        V = np.array([v.co[:] for v in ev.vertices])
        F = M.quads([p.vertices[:] for p in ev.polygons])
        bpy.data.objects.remove(ob, do_unlink=True)
        g = sdf.gradient(everything, HV, 4e-4)
        HN = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
        lab = np.stack([f[k](HV) for k in ('inner', 'glove', 'guard', 'plate', 'strap')], 1).argmin(1)
        d = dict(V=V, F=F, HV=HV, HF=HF, HN=HN, lab=lab)
        pickle.dump(d, open(fn, 'wb'))
    W0 = bd.H[bd.B['hand_l']]
    to = lambda p: W0 + p                                # hand space axes are the model's in the T-pose
    V = to(d['V'])
    F = d['F']
    # faces at the open wrist end go: they sit deep in the cuff
    c = d['V'][np.where(F < 0, F[:, :1], F)].mean(1)
    fn_ = M.face_normals(d['V'], F)
    keep = ~((c[:, 0] < -.0645) & (np.abs(fn_[:, 0]) > .8 * np.linalg.norm(fn_, axis=1)))
    F = F[keep]
    V, F, _ = M.compact(V, F)
    W = np.zeros((len(V), len(rig)))
    t = M.smoothstep(-.050, .004, V[:, 0] - W0[0])
    W[:, rig.index['hand_l']] = t
    W[:, rig.index['farm_l']] = 1 - t
    from common.uv import auto_charts
    p = Part('hand_l', V, F, Z.GLOVE, W, auto_charts(V, F, 72), density=1.15)
    p.tag = {}
    p.src = dict(V=to(d['HV']), N=d['HN'], lab=d['lab'])
    p.pose_bone = 'hand_l'
    return p
