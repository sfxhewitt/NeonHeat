"""Every seam, light line and panel edge of the coat as a curve on the un-wrinkled garment."""
import numpy as np

from common import mesh as M
from . import body as bd, coat as ct, coat_cage as cc, hood as hd, tails as tl
from .trim import FLAP_LINE, on_front

# half width of the back panel by height: a tall kite from the nape, widest across the shoulder blades, closing at the belt
KITE = [(1.520, .026), (1.480, .043), (1.430, .073), (1.385, .097), (1.335, .1075), (1.280, .1000), (1.210, .0770), (1.130, .0470), (1.070, .0260), (1.030, .0125), (.995, .0050)]
_kx = M.curve([(a, b) for a, b in KITE])


def on_back(xy, field=ct.FIELD):
    xy = np.asarray(xy, float)
    lo, hi = np.full(len(xy), .0), np.full(len(xy), .30)
    for _ in range(40):
        c = (lo + hi) / 2
        ins = field(np.c_[xy, -c]) < 0
        lo, hi = np.where(ins, c, lo), np.where(ins, hi, c)
    return np.c_[xy, -(lo + hi) / 2]


def coat_lines(c):
    V, ids, R = c['V'], c['ids'], c['rings']
    out = {}
    y = np.linspace(1.515, .996, 60)
    for s, x in (('l', 1), ('r', -1)):
        out['kite_' + s] = on_back(np.c_[x * _kx(y), y])
        i = range(cc.NECK_I[1], cc.NF + 1) if s == 'l' else range(cc.NECK_I[0], -1, -1)
        ridge = [ids[('s', k)] for k in i]
        rg = np.array(R[s])
        out['top_' + s] = M.catmull(V[ridge + rg[1:, 10].tolist()], 90)
        out['ridge_' + s] = M.catmull(V[ridge + rg[1:4, 10].tolist()], 60)
        out['armhole_' + s] = M.catmull(V[rg[5]], 80, closed=True)
        out['wrist_' + s] = M.catmull(V[rg[12]], 80, closed=True)
        for n, k, col in (('gus_f_' + s, 0, None), ('gus_b_' + s, cc.NS, None)):
            c0 = {('l', 0): cc.NF, ('l', cc.NS): cc.NF + cc.NS, ('r', 0): cc.NF + cc.NS + cc.NB, ('r', cc.NS): 0}[(s, k)]
            body = [ids[('r', c0, j)] for j in range(cc.RA + 1)]
            out[n] = M.catmull(V[body + rg[1:, k].tolist()], 110)
        # three darts gathered at the point of the elbow
        st = np.array([ct.arm_s(V[rg[r]], s)[1].mean() for r in range(len(rg))])
        d = []
        for ds, k1 in ((-.030, 8.1), (.004, 8.7), (.038, 8.1)):
            pts = []
            for kk in np.linspace(cc.NS, k1, 9):
                t = (kk - cc.NS) / (k1 - cc.NS)
                sv = ct.ELBOW + .012 + ds * (1 - .45 * t)
                k0 = int(kk)
                f = kk - k0
                col = V[rg[:, k0 % 16]] * (1 - f) + V[rg[:, (k0 + 1) % 16]] * f
                pts.append([np.interp(sv, st, col[:, q]) for q in range(3)])
            d.append(np.array(pts))
        out['darts_' + s] = d
    out['chest_zip'] = on_front(np.c_[np.linspace(.072, .138, 20), np.linspace(1.335, 1.405, 20)], ct.FIELD)
    out['hand_zip'] = on_front(np.c_[np.linspace(-.066, -.118, 20), np.linspace(1.165, 1.075, 20)], ct.FIELD)
    return out


def below_edge(Q, edge):
    """Signed distance past the free edge of the yoke, measured down the coat: + below it, - under the yoke."""
    from scipy.spatial import cKDTree
    e = M.resample(edge, 400)
    t = np.gradient(e, axis=0)
    c = np.array([0, 1.50, -.03])
    d, i = cKDTree(e).query(Q, distance_upper_bound=.05)
    ok = np.isfinite(d)
    out = np.full(len(Q), 9.0)
    i = np.clip(i, 0, len(e) - 1)
    # away from the neck, square to the edge
    a = e[i] - c
    tt = t[i] / np.maximum(np.linalg.norm(t[i], axis=1, keepdims=True), 1e-9)
    a = a - np.sum(a * tt, 1, keepdims=True) * tt
    s = np.sign(np.sum((Q - e[i]) * a, 1))
    out[ok] = (d * s)[ok]
    return out


def tail_lines(ts):
    out = {}
    for key, L in ts['low'].items():
        nu = tl.BLADES[key]['nu'] + 1
        P = L['V'].reshape(nu, -1, 3)
        f = lambda a: M.catmull(a, 80)
        out[key] = dict(front=f(P[0]), back=f(P[-1]), hem=f(P[:, -1]), top=f(P[:, 0]),
                        seam=f(np.array([(P[int(np.floor(.56 * (nu - 1))), j] * (1 - (.56 * (nu - 1)) % 1) + P[int(np.floor(.56 * (nu - 1))) + 1, j] * ((.56 * (nu - 1)) % 1)) for j in range(P.shape[1])])))
    return out


def hood_lines(sim):
    P = sim['V'].reshape(hd.NU + 1, hd.NV + 1, 3)
    m = hd.NU // 2
    f = lambda a, n=90: M.catmull(a, n)
    q = lambda j: P[:, int(j)] * (1 - j % 1) + P[:, min(int(j) + 1, hd.NV)] * (j % 1)
    return dict(gus_l=f(P[m - hd.GUSSET]), gus_r=f(P[m + hd.GUSSET]), brim=f(P[:, 0], 160), band=f(q(1.05), 160), band2=f(q(.40), 160),
                cheek_l=f(np.array([P[6, j] for j in range(1, hd.NV + 1)])), cheek_r=f(np.array([P[hd.NU - 6, j] for j in range(1, hd.NV + 1)])))
