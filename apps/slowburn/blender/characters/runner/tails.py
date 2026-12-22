"""The split tails: four long blades (left side, left back, right back, right side) and a short front peplum.

Each blade is a flared pattern piece, simulated so it falls in soft flutes, then given a lining, a rolled edge and seven
chains of three bones. Neighbouring blades share weights at the slits, more so near the belt, so the skirt opens but
never tears."""
import os
import pickle

import numpy as np

from common import cloth as C, mesh as M
from common.part import Part
from . import body as bd
from .coat import CACHE
from .zones import Z

TOP = 1.004
NV = 11
# per blade and side: (front edge angle, back edge angle) at (top, hem); hem height at (front edge, back edge); columns; radial lift.
# The hem sweeps from the right hip down to the left calf: left sails are longer, and every hem is cut hollow like a sail's.
BLADES = {
    'sidel': dict(a0=(25, 41), a1=(121, 114), hem=(.590, .432), nu=11, lift=(.0008, .0)),
    'backl': dict(a0=(112, 118), a1=(179.3, 175.6), hem=(.424, .486), nu=10, lift=(.0036, .004)),
    'sider': dict(a0=(25, 40), a1=(121, 114), hem=(.655, .556), nu=11, lift=(.0008, .0)),
    'backr': dict(a0=(112, 118), a1=(179.3, 175.6), hem=(.548, .516), nu=10, lift=(.0036, .004)),
}
ORDER = ['sidel', 'backl', 'sider', 'backr']
_wx = M.curve([(TOP, .1340), (.95, .164), (.90, .182), (.80, .214), (.70, .240), (.60, .262), (.50, .281), (.42, .294)])
_zf = M.curve([(TOP, .1035), (.95, .130), (.90, .146), (.80, .169), (.70, .188), (.60, .205), (.50, .220), (.42, .231)])
_zb = M.curve([(TOP, -.1150), (.95, -.150), (.90, -.170), (.80, -.205), (.70, -.232), (.60, -.255), (.50, -.275), (.42, -.289)])


def ring_point(ang, y, lift=0.0):
    a = np.radians(ang)
    w, f, b = _wx(y) + lift, _zf(y) + lift, _zb(y) - lift
    n = 2.15
    c, s = np.cos(a), np.sin(a)
    k = (np.abs(s) ** n + np.abs(c) ** n) ** (-1 / n)
    zc, d = (f + b) / 2, (f - b) / 2
    return np.stack([w * s * k, y, zc + d * c * k], -1)


def blade_grid(key):
    """Pattern grid of one blade: V (nu+1)*(nv+1), u from the front edge to the back edge, v from waist to hem."""
    b = BLADES[key]
    nu, nv = b['nu'], NV
    u = np.linspace(0, 1, nu + 1)
    v = np.linspace(0, 1, nv + 1)
    U, W = np.meshgrid(u, v, indexing='ij')
    e = W ** .8
    A0, A1 = b['a0'][0] + (b['a0'][1] - b['a0'][0]) * e, b['a1'][0] + (b['a1'][1] - b['a1'][0]) * e
    h = b['hem'][0] + (b['hem'][1] - b['hem'][0]) * U + .026 * np.sin(np.pi * U) ** .8
    h = h + .012 * np.maximum(0, 1 - U / .09) ** 2 + .012 * np.maximum(0, 1 - (1 - U) / .09) ** 2
    y = TOP + (h - TOP) * W
    t = M.smoothstep(0, .5, W)
    P = ring_point(A0 + (A1 - A0) * U, y, b['lift'][0] * (1 - t) + b['lift'][1] * t)
    right = key.endswith('r')
    if right:
        P = P * np.array([-1, 1, 1])
    F = M.grid(nu + 1, nv + 1, flip=right)
    return P.reshape(-1, 3), M.flip(F), U.ravel(), W.ravel()


def flutes(kind, side, u, w):
    """Outward offset of the cut: each sail bellies out and carries one or two broad folds, never the same on both sides."""
    g = M.smoothstep(.08, .85, w)
    q = 1 if side == 'l' else -1
    if kind == 'back':
        c = .50 + .06 * q - .05 * w
        d = .030 * np.exp(-((u - c) / .22) ** 2) - .012 * np.exp(-((u - c - .34) / .12) ** 2) - .011 * np.exp(-((u - c + .35) / .12) ** 2)
        d = d + .009 * M.smoothstep(.14, 0, u) + .008 * M.smoothstep(.88, 1, u)
    else:
        c = .30 - .04 * q + .05 * w
        d = .024 * np.exp(-((u - c) / .15) ** 2) - .014 * np.exp(-((u - c - .23) / .11) ** 2) + .021 * np.exp(-((u - c - .46) / .15) ** 2)
        d = d + .010 * M.smoothstep(.12, 0, u) - .004 * M.smoothstep(.9, 1, u)
    # little gathers where the waist casing bites
    t = np.exp(-((w - .075) / .06) ** 2)
    return 1.55 * g * d + t * (.0022 * np.sin(u * 31 + 2 * q) + .0016 * np.sin(u * 17 + q)) * M.smoothstep(.0, .04, w)


def simulate(fresh=False):
    fn = CACHE + '/tails.pkl'
    if os.path.exists(fn) and not fresh:
        return pickle.load(open(fn, 'rb'))
    form = bd.fit_body(bd.REST, grow=.022, arms=False, head=False)
    body = C.GridSDF(form, (-.35, .10, -.40), (.35, 1.10, .35), .010)
    rng = np.random.default_rng(5)
    parts, low, fl = [], {}, []
    for key in ORDER:
        V, F, U, W = blade_grid(key)
        n = np.stack([V[:, 0], 0 * V[:, 0], V[:, 2] + .006], 1)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        low[key] = dict(V=V, F=F, U=U, W=W)
        parts.append((V + n * flutes(key[:-1], key[-1], U, W)[:, None], F))
    V, F, off = M.merge(*parts)
    Q = np.concatenate([low[k]['V'] for k in low])
    lw = np.concatenate([low[k]['W'] for k in low])
    S2, F2, _ = M.subdivide(F, len(V), 2)
    C2, _, _ = M.catmull_clark(F, len(V), 2)
    # exact flutes on the fine mesh too, so the folds are round instead of faceted
    R = C2 @ V
    w = S2 @ lw
    y = R[:, 1]

    def ease(mid, d):
        c2 = d[:, 1] ** 2
        return np.sqrt(1.012 ** 2 * c2 + 1.004 ** 2 * (1 - c2))
    cl = C.Cloth(R, F2, ease=ease, bend=.55, shear=.4, curl=1.0)
    cl.pin(w < .045, R)
    cl.goal(np.where(w < .16, .05, .012), R)
    cl.x += rng.normal(0, .0005, R.shape) * (w > .035)[:, None]
    X2 = cl.run(320, body, thickness=0, damping=5, gravity=3.0, friction=.2, self_radius=.008, report=320, ramp=.1)
    X2 = M.smooth(X2, F2, 2, .4)
    out = dict(low=low, V=V, Q=Q, F=F, S2=S2, F2=F2, X2=X2, off=off, w=lw)
    pickle.dump(out, open(fn, 'wb'))
    return out


# ---------------------------------------------------------------- chains and weights
# where each chain runs, as a coordinate along the skirt: the side blade is 0..1, the back blade 1..2
CHAIN_S = {'f': .14, 's': .72, 'b': 1.36, 'c': 1.97}


def chain_points(sim):
    """Joint positions on the finished cloth (middle of its thickness), mirrored exactly left to right."""
    S, X = sim['S2'], sim['X2']
    off, pts, lr = 0, {}, {}
    col = {}
    for key, L in sim['low'].items():
        n = len(L['V'])
        rows = np.asarray(abs(S[:, off:off + n]).sum(1)).ravel() > 1e-9
        A = S[np.nonzero(rows)[0]][:, off:off + n]
        col[key] = (A @ L['U'] + (1 if key.startswith('back') else 0), X[rows])
        off += n

    def at(key, s0, y0, half=.05):
        s, P = col[key]
        for k in (1, 2, 4):
            q = (np.abs(s - s0) < half * k) & (np.abs(P[:, 1] - y0) < .02 * k)
            if q.sum() > 4:
                p = P[q].mean(0)
                p[1] = y0
                return p
        raise ValueError((key, s0, y0))
    fl = np.array([-1, 1, 1.0])
    for c, kind in (('f', 'side'), ('s', 'side'), ('b', 'back'), ('c', 'back')):
        L, R = [], []
        for y in bd.CHAIN_Y:
            ps = []
            for sd, f_ in (('l', np.ones(3)), ('r', fl)):
                try:
                    ps.append(at(kind + sd, CHAIN_S[c], y) * f_)
                except ValueError:       # the shorter side has no cloth at this height
                    pass
            m = np.mean(ps, 0)
            m[[0, 2]] *= 1 - .0025 / np.hypot(m[0], m[2])
            L.append(m)
            R.append(m * fl)
        if c == 'c':
            pts['bc'] = [m * np.array([0, 1, 1]) for m in L]
        else:
            pts[c + 'l'], pts[c + 'r'] = L, R
    return {'coat_' + n: pts[n] for n in bd.CHAIN_ORDER}


def tail_weights(Q, u, w, rig, kind, side):
    """Q pattern positions, u across and w down the blade."""
    W = np.zeros((len(Q), len(rig)))
    B = rig.index
    s = np.clip(u, 0, 1) + (1 if kind == 'back' else 0)
    ks = [('f' + side, CHAIN_S['f']), ('s' + side, CHAIN_S['s']), ('b' + side, CHAIN_S['b']), ('bc', CHAIN_S['c'])]
    A = np.zeros((len(Q), 4))
    for i in range(3):
        x0, x1 = ks[i][1], ks[i + 1][1]
        t = np.clip((s - x0) / (x1 - x0), 0, 1)
        t = .5 * t + .5 * t * t * (3 - 2 * t)
        q = (s >= x0) & (s < x1)
        A[q, i], A[q, i + 1] = 1 - t[q], t[q]
    A[s < ks[0][1], 0] = 1
    A[s >= ks[3][1], 3] = 1
    # near the belt both sides of a slit carry the same weights; lower down each blade leans towards its own chain
    low = M.smoothstep(.10, .55, w)
    if kind == 'side':
        k = .60 * low
        A[:, 1] += A[:, 2] * k
        A[:, 2] *= 1 - k
    else:
        k = .60 * low
        A[:, 2] += A[:, 1] * k
        A[:, 1] *= 1 - k
        k = .28 * low
        A[:, 2] += A[:, 3] * k
        A[:, 3] *= 1 - k
    y = Q[:, 1]
    h = M.smoothstep(.880, .968, y)
    y1, y2 = bd.CHAIN_Y[1], bd.CHAIN_Y[2]
    s2, s3 = 1 - M.smoothstep(y1 - .058, y1 + .058, y), 1 - M.smoothstep(y2 - .055, y2 + .055, y)
    seg = [(1 - h) * (1 - s2), (1 - h) * s2 * (1 - s3), (1 - h) * s2 * s3]
    W[:, B['hips']] = h
    for i, (n, _) in enumerate(ks):
        for k in range(3):
            W[:, B[f'coat_{n}{k + 1}']] += A[:, i] * seg[k]
    return W / W.sum(1, keepdims=True)


def parts(rig, sim):
    """Low-poly blades with lining and rolled edge, as Parts carrying their simulated high-poly."""
    out = []
    lv = 2
    off = 0
    nf = 0
    X, F2, S2 = sim['X2'], sim['F2'], sim['S2']
    Vfit = M.fit_coarse(S2, X, sim['V'], sim['F'], reg=.01)
    for key, L in sim['low'].items():
        kind, side = key[:-1], key[-1]
        n = len(L['V'])
        nu = BLADES[key]['nu'] + 1
        nv = NV + 1
        V = Vfit[off:off + n]
        F = L['F']
        S, Fh, _ = M.subdivide(F, n, lv)
        # this blade's vertices in the merged fine mesh, by matching the subdivision rows
        sel = sim.setdefault('_sel', {})
        rows = np.asarray(abs(S2[:, off:off + n]).sum(1)).ravel() > 1e-9
        idx = np.nonzero(rows)[0]
        A, Bm = S2[idx][:, off:off + n], S
        # same construction order inside each block: originals, then edges, then faces, level by level; match by position
        from scipy.spatial import cKDTree
        d, m = cKDTree(A @ L['V']).query(Bm @ L['V'])
        assert d.max() < 1e-9
        H = X[idx[m]]
        nl = M.normals(V, F)
        nh = M.normals(H, Fh)
        g = lambda i, j: i * nv + j
        th = .0050
        lin = n                                    # lining vertices follow the outer ones
        U, w = L['U'], L['W']
        inner = V - nl * (th * (1 - .55 * M.smoothstep(.08, 0, w)))[:, None]
        # rolled edge: a middle row bulging sideways out of the slab
        loop = [g(0, j) for j in range(nv)] + [g(i, nv - 1) for i in range(1, nu)] + [g(nu - 1, j) for j in range(nv - 2, -1, -1)]
        lp = np.array(loop)
        T = np.gradient(V[lp], axis=0)
        T[nv - 1] = T[nv - 2] + T[nv]
        T[nv + nu - 2] = T[nv + nu - 3] + T[nv + nu - 1]
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        sidev = np.cross(T, nl[lp])
        c = V.reshape(nu, nv, 3)[nu // 2].mean(0)
        if np.sum((V[lp] - c) * sidev) < 0:
            sidev = -sidev
        mid = V[lp] - nl[lp] * th * .5 + sidev * .0028
        Vv = np.concatenate([V, inner, mid])
        k0 = 2 * n
        E = []
        for q in range(len(lp) - 1):
            a, b = loop[q], loop[q + 1]
            E.append([a, b, k0 + q + 1, k0 + q])
            E.append([k0 + q, k0 + q + 1, lin + b, lin + a])
        E = np.array(E)
        # wind the edge strip like the outer face it touches
        en = M.face_normals(Vv, E)
        ec = np.repeat(sidev[:-1], 2, 0)
        if np.sum(en * ec) < 0:
            E = M.flip(E)
        Fi = M.flip(F) + lin
        FF = np.concatenate([F, E, Fi])
        zone = np.r_[np.full(len(F), Z.SHELL), np.full(len(E), Z.EDGE), np.full(len(Fi), Z.LINING)]
        isl = np.r_[np.zeros(len(F) + len(E), int), np.ones(len(Fi), int)]
        Q = np.concatenate([L['V'], L['V'], L['V'][lp]])
        ww = np.r_[w, w, w[lp]]
        uu = np.r_[U, U, U[lp]]
        W = tail_weights(Q, uu, ww, rig, kind, side)
        # high-poly: simulated outside, its offset as the lining, edges interpolated
        S3, F3, par3 = M.subdivide(FF, len(Vv), lv)
        HV = S3 @ Vv
        lab = S3 @ np.r_[np.zeros(n), np.ones(n), np.full(len(lp), .5)]
        base = S3 @ Q
        dd, mm = cKDTree(S @ L['V']).query(base)
        on = dd < 1e-7
        HV = np.where(on[:, None], H[mm] - nh[mm] * (th * lab)[:, None], HV)
        e = np.abs(lab - .5) < .499
        P = Part(f'tail_{kind}_{side}', Vv, FF, zone, W, isl, HV=HV, levels=lv, Q=Q, tag={'u': uu, 'v': ww, 'edge': np.r_[np.zeros(2 * n), np.ones(len(lp))]})
        P.tag['blade'] = np.full(len(Vv), {'side': 0, 'back': 1}[kind] + (2 if side == 'r' else 0), float)
        out.append(P)
        off += n
    return out
