"""Storm hood, visor-mask, gaiter and rolled collar.

The hood is one quad grid: u runs from the left neck edge over the crown to the right, v from the brim back to the nape.
Seams of the centre gusset follow two u-lines, so piping and UVs line up."""
import os
import pickle

import numpy as np
from scipy.interpolate import CubicSpline

from common import cloth as C, mesh as M, sdf
from common.part import Part
from .coat import CACHE
from .zones import Z

NU, NV, NIN = 30, 14, 5
GUSSET = 3                       # half width of the centre panel in columns


def _key(pts):
    p = np.array(pts, float)
    return CubicSpline(p[:, 0], p[:, 1:], bc_type='natural')


# (v, y, z) in the mid plane: brim peak, crown, back of the head, nape
APEX = _key([(0, 1.829, .152), (.08, 1.840, .118), (.20, 1.8465, .055), (.32, 1.8465, -.010), (.43, 1.839, -.075), (.52, 1.812, -.122),
             (.61, 1.760, -.150), (.70, 1.704, -.161), (.79, 1.646, -.162), (.87, 1.592, -.151), (.94, 1.548, -.131), (1, 1.516, -.117)])
# (v, x, y, z) widest line
SIDE = _key([(0, .0980, 1.700, .1360), (.12, .1060, 1.706, .0980), (.28, .1160, 1.712, .0420), (.43, .1195, 1.712, -.0140), (.60, .1150, 1.690, -.0620),
             (.78, .1000, 1.622, -.0880), (.91, .0890, 1.556, -.0870), (1, .0850, 1.518, -.0830)])
SQUARE = M.curve([(0, 2.5), (.10, 3.0), (.45, 3.1), (.62, 2.5), (.80, 2.0), (1, 2.0)])      # how boxy the crown is


# (v, x, y, z) lower edge, tucked into the collar
FOOT = _key([(0, .0420, 1.5300, .1040), (.25, .0760, 1.5240, .0680), (.5, .0930, 1.5200, .0180), (.75, .0970, 1.5160, -.0260), (1, .0940, 1.5150, -.0540)])
CINCH = (.30, .69)               # u, v of the two ends of the volume adjuster at the back of the hood


def surface(u, v, sink=0.0):
    """u -1..1 (left foot .. crown .. right foot is x > 0 for u < 0), v 0..1. sink moves inwards (for the lining)."""
    u, v = np.atleast_1d(u).astype(float), np.atleast_1d(v).astype(float)
    ap, sd, ft = APEX(v), SIDE(v), FOOT(v)
    out = np.empty(u.shape + (3,))
    k = np.array([0, .15, .31, .43, .54, .67, .80, 1.0])  # position of the control points from foot to crown
    for i in range(len(u)):
        S, F = sd[i], ft[i]
        A = np.array([0, *ap[i]])
        e = 2 / SQUARE(v[i])
        q = lambda t: np.array([S[0] * np.cos(t) ** e, S[1] + (A[1] - S[1]) * np.sin(t) ** e, S[2] + (A[2] - S[2]) * np.sin(t) ** e])
        low = lambda t: np.array([F[0] + (S[0] - F[0]) * np.sin(t * np.pi / 2) ** 1.35, F[1] + (S[1] - F[1]) * t, F[2] + (S[2] - F[2]) * t ** 1.1])
        P = np.array([F, low(.36), low(.76), S, q(.36), q(.78), q(1.12), A])
        P2 = np.vstack([P, (P[:-1] * np.array([-1, 1, 1]))[::-1]])
        t = np.r_[k, 2 - k[:-1][::-1]] - 1
        out[i] = CubicSpline(t, P2)(np.clip(u[i], -1, 1))
    return out


def _resample_u(P):
    """Even spacing across, so quads stay square."""
    n, m = P.shape[:2]
    Q = P.copy()
    for j in range(m):
        Q[:, j] = M.resample(P[:, j], n)
    return Q


def grid(nu=NU, nv=NV):
    u = np.linspace(-1, 1, 8 * nu + 1)
    v = np.linspace(0, 1, nv + 1)
    P = np.stack([surface(u, np.full(len(u), w)) for w in v], 1)
    R = np.stack([M.resample(P[:, j], nu + 1) for j in range(nv + 1)], 1)
    return R  # (nu+1, nv+1, 3)


def simulate(fresh=False):
    fn = CACHE + '/hood.pkl'
    if os.path.exists(fn) and not fresh:
        return pickle.load(open(fn, 'rb'))
    P = grid()
    V = P.reshape(-1, 3)
    F = M.grid(NU + 1, NV + 1)
    F = M.orient(V, F, (0, 1.70, -.01))
    U, W = np.meshgrid(np.linspace(-1, 1, NU + 1), np.linspace(0, 1, NV + 1), indexing='ij')
    U, W = U.ravel(), W.ravel()
    head = C.GridSDF(sdf.union(sdf.ellipsoid((0, 1.700, -.012), (.094, .126, .112)), sdf.cone((0, 1.52, -.03), (0, 1.66, -.03), .078, .088), k=.03),
                     (-.2, 1.45, -.25), (.2, 1.95, .25), .010)
    rng = np.random.default_rng(3)
    X = None
    for lv, steps, bend, rad in ((1, 700, .75, .010), (2, 450, .65, .0055)):
        S, Fh, _ = M.catmull_clark(F, len(V), lv)
        R = S @ V
        u, w = S @ U, S @ W
        from scipy.spatial import cKDTree
        t = cKDTree(R)

        def ease(mid, d):
            _, i = t.query(mid)
            nape = M.smoothstep(.55, .85, w[i])
            side = M.smoothstep(.45, .85, np.abs(u[i]))
            c2 = d[:, 1] ** 2
            al = 1.004 + .034 * nape * (1 - .3 * side) * (1 + .5 * np.sin(3.1 * u[i] + .9)) + .010 * side
            ac = 1.002 + .010 * nape
            return np.sqrt(al ** 2 * c2 + ac ** 2 * (1 - c2))
        cl = C.Cloth(R if X is None else S2 @ X, Fh, rest=R, ease=ease, bend=bend, shear=.5, curl=.6)
        pin = (w > .985) | (np.abs(u) > .985)
        cl.pin(pin, R)
        stiff = .30 * M.smoothstep(.10, .02, w) + .010 * M.smoothstep(.62, .30, w) + .0022 + .12 * M.smoothstep(.885, .94, w) + .08 * M.smoothstep(.86, .95, np.abs(u))
        cl.goal(stiff, R)
        # the adjuster draws the gusset seams together, which throws folds up over the crown and down to the nape
        e = np.hypot((np.abs(u) - CINCH[0]) * 1.5, (w - CINCH[1]) * 1.2)
        T = R * np.array([.74, 1, 1]) + np.array([0, 0, .0045])
        cl.goal(.35 * M.smoothstep(.060, .030, e), T)
        if X is None:
            # lead the nape into slanting, lopsided gathers: symmetric ones read as a face
            nr = M.normals(R, Fh)
            zone = M.smoothstep(.58, .74, w) * M.smoothstep(.97, .90, w)
            wave = np.sin(w * 46 + u * 5.2 + .6) + .6 * np.sin(w * 31 - u * 9.5 + 2.1) + .5 * np.sin(u * 17 + 4.0 + 9 * w)
            cl.x += (nr * (zone * wave * .0022)[:, None] + rng.normal(0, .0007, R.shape)) * (~pin)[:, None]
        X = cl.run(steps, head, thickness=.004, damping=4, gravity=4.0, friction=.3, self_radius=rad, report=steps, ramp=.1)
        S2, _, _ = M.catmull_clark(Fh, len(X), 1)
    X = np.where(pin[:, None], X, M.smooth(X, Fh, 2, .4))
    out = dict(V=V, F=F, U=U, W=W, S=M.subdivide(F, len(V), 2)[0], R=R, X=X, Fh=Fh)
    pickle.dump(out, open(fn, 'wb'))
    return out


def head_weights(P, rig, lo=1.545, hi=1.66):
    """Head above, neck and top of the chest below; the back of the hood lets go a little earlier than the front."""
    W = np.zeros((len(P), len(rig)))
    B = rig.index
    y = P[:, 1] + .10 * np.clip(P[:, 2] + .02, -.12, .12)
    h = M.smoothstep(lo, hi, y)
    n = (1 - h) * M.smoothstep(1.50, 1.575, y)
    W[:, B['head']] = h
    W[:, B['neck']] = n
    W[:, B['spine3']] = 1 - h - n
    return W


def hood_part(rig, sim):
    """Outer shell with a thick stiffened brim turning into a dark inner lining."""
    lv = 2
    V0, F0 = sim['V'], sim['F']
    n = len(V0)
    V = M.fit_coarse(sim['S'], sim['X'], V0, F0, reg=.01)
    nv1 = NV + 1
    g = lambda i, j: i * nv1 + j
    N = M.normals(V, F0)
    outer = V.reshape(NU + 1, nv1, 3)
    No = N.reshape(NU + 1, nv1, 3)
    # brim: roll forward and turn in
    fwd = outer[:, 0] - outer[:, 1]
    fwd /= np.linalg.norm(fwd, axis=1, keepdims=True)
    r0 = outer[:, 0] + fwd * .0058 - No[:, 0] * .0040
    r1 = outer[:, 0] + fwd * .0040 - No[:, 0] * .0118
    rows = [r0, r1]
    P = sim['V'].reshape(NU + 1, nv1, 3)
    for k in range(1, NIN + 1):
        w = [.05, .16, .30, .44, .56][k - 1] * NV
        j = int(w)
        t = w - j
        o = outer[:, j] * (1 - t) + outer[:, j + 1] * t
        nn = No[:, j] * (1 - t) + No[:, j + 1] * t
        rows.append(o - nn * (.0130 + .003 * k))
    add = np.concatenate(rows)
    Vv = np.concatenate([V, add])
    m = NU + 1
    ring = lambda k: [g(i, 0) for i in range(m)] if k == 0 else [n + (k - 1) * m + i for i in range(m)]
    E = []
    for k in range(len(rows)):
        a, b = ring(k), ring(k + 1)
        for i in range(m - 1):
            E.append([a[i], a[i + 1], b[i + 1], b[i]])
    E = np.array(E)
    q = Vv[E[:NU]].mean(1)
    fn = M.face_normals(Vv, E[:NU])
    if np.sum(fn * np.array([0, 0, 1.0])) < 0:
        E = M.flip(E)
    F = np.concatenate([F0, E])
    zone = np.r_[np.full(len(F0), Z.SHELL), np.full(2 * NU, Z.BRIM), np.full(len(E) - 2 * NU, Z.LINING)]
    # panels: gusset and two sides are separate pattern pieces; the lining is one
    ci = np.repeat(np.arange(NU), NV)
    side = np.where(ci < NU // 2 - GUSSET, 0, np.where(ci >= NU // 2 + GUSSET, 1, 2))
    # F0 may have been flipped but keeps its order: faces run (i, j)
    ei = np.tile(np.arange(NU), len(rows))
    es = np.where(ei < NU // 2 - GUSSET, 0, np.where(ei >= NU // 2 + GUSSET, 1, 2))
    isl = np.r_[side, es[:2 * NU], np.full(len(E) - 2 * NU, 3)]
    U = np.r_[sim['U'], np.tile(np.linspace(-1, 1, m), len(rows))]
    W = np.r_[sim['W'], np.repeat([-.02, -.035] + [.05, .16, .30, .44, .56], m)]
    base = np.concatenate([sim['V'], np.concatenate([P[:, 0], P[:, 0]] + [P[:, 1]] * NIN)])
    S3, F3, par = M.subdivide(F, len(Vv), lv)
    HV = S3 @ Vv
    # the simulated surface drives every outer vertex
    from scipy.spatial import cKDTree
    So = sim['S']
    d, mm = cKDTree(So @ np.c_[sim['U'], sim['W']]).query(S3 @ np.c_[U, W])
    lab = S3 @ np.r_[np.zeros(n), np.ones(len(add))]
    on = (lab < 1e-9) & (d < 1e-7)
    HV[on] = sim['X'][mm[on]]
    Wt = head_weights(np.concatenate([sim['V'], add]), rig)
    return Part('hood', Vv, F, zone, Wt, isl, HV=HV, levels=lv, Q=base, tag={'u': U, 'v': W, 'inner': np.r_[np.zeros(n), np.ones(len(add))]})


def peak_part(rig, hood):
    """A short stiff rain peak of smoked acrylic, bonded into the brim: the front edge carries the light."""
    G = hood.V[:(NU + 1) * (NV + 1)].reshape(NU + 1, NV + 1, 3)
    N = M.normals(hood.V, hood.F)[:(NU + 1) * (NV + 1)].reshape(NU + 1, NV + 1, 3)
    k = 7
    ix = np.arange(NU // 2 - k, NU // 2 + k + 1)
    B, Nn = G[ix, 0] - N[ix, 0] * .0050, N[ix, 0]
    u = np.linspace(-1, 1, len(ix))
    L = .0560 * (1 - np.abs(u) ** 2.4) ** .55 + .0015
    d = np.stack([.10 * u * -np.sign(B[0, 0] - B[-1, 0]) * -1, np.full(len(u), -.20), np.ones(len(u))], 1)
    d[:, 0] = np.sign(B[:, 0]) * np.abs(u) * .10
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    T = np.gradient(B, axis=0)
    n = np.cross(d, T)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    n *= np.sign(np.sum(n * Nn, 1, keepdims=True))
    th = .0030
    # a slight roll-down of the front third keeps it from looking like a flat card
    ro = lambda t: -n * (.0060 * np.clip(t - .55, 0, 1) ** 1.5)[:, None] if np.ndim(t) else -n * (.0060 * max(t - .55, 0) ** 1.5)
    row = lambda t, o: B + d * (-.012 + t * (L + .012))[:, None] + ro(t) + n * o
    rows = [row(0, th / 2), row(.55, th / 2), row(.96, th / 2), row(1.0, th * .28), row(1.0, -th * .28), row(.96, -th / 2), row(0, -th / 2)]
    P = np.stack(rows, 1)
    m = len(rows)
    V = P.reshape(-1, 3)
    F = M.grid(len(ix), m)
    fn = M.face_normals(V, F)
    j = np.tile(np.arange(m - 1), len(ix) - 1)
    if np.sum(fn[j < 2] * np.repeat((n[1:] + n[:-1]), 2, 0)) < 0:
        F = M.flip(F)
    zone = np.where((j >= 2) & (j <= 4), Z.PEAKE, Z.PEAK)
    W = np.zeros((len(V), len(rig)))
    W[:, rig.index['head']] = 1
    nn = M.normals(V, F)
    return Part('peak', V, F, zone, W, np.where(j <= 3, 0, 1), N=nn, density=1.1, tag={'u': np.repeat(u, m), 'v': np.tile([0, .55, .96, 1, 1, .96, 0], len(ix))})


# ---------------------------------------------------------------- the face that is not there
def visor_part(rig):
    """One smooth shield, forehead to chin, with a gasket that disappears into the hood."""
    nu, nv = 12, 10
    a = np.radians(np.linspace(-82, 82, nu + 1))
    t = np.linspace(0, 1, nv + 1)
    A, T = np.meshgrid(a, t, indexing='ij')
    y = 1.574 + (1.815 - 1.574) * T
    # half width and front depth by height: long, slightly pinched towards the chin
    w = M.curve([(1.574, .043), (1.60, .058), (1.64, .0725), (1.69, .0815), (1.74, .0835), (1.79, .0770), (1.815, .068)])(y)
    f = M.curve([(1.574, .066), (1.60, .084), (1.64, .0960), (1.69, .1010), (1.74, .0985), (1.79, .0830), (1.815, .068)])(y)
    k = (np.abs(np.sin(A)) ** 2.35 + np.abs(np.cos(A)) ** 2.35) ** (-1 / 2.35)
    P = np.stack([w * np.sin(A) * k, y, -.006 + f * np.cos(A) * k], -1)
    # soft keel down the middle catches a vertical highlight
    P[..., 2] += .0022 * np.exp(-(P[..., 0] / .010) ** 2)
    V = P.reshape(-1, 3)
    F = M.orient(V, M.grid(nu + 1, nv + 1), (0, 1.70, -.05))
    W = np.zeros((len(V), len(rig)))
    W[:, rig.index['head']] = 1
    return Part('visor', V, F, Z.VISOR, W, 0, levels=2, curved=True, density=1.35, tag={'u': (A / a[-1]).ravel(), 'v': T.ravel()})


def gaiter_part(rig):
    """Dark tube that closes the gap between mask, hood and collar."""
    n, m = 16, 4
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rows = [(1.500, .074, .078, -.082), (1.545, .074, .080, -.080), (1.585, .070, .080, -.072), (1.640, .072, .076, -.070)]
    P = np.array([[(w * np.sin(t), y, ((f + b) / 2) + (f - b) / 2 * np.cos(t)) for (y, w, f, b) in rows] for t in th])
    V = P.reshape(-1, 3)
    F = M.orient(V, M.grid(n, m, closed_u=True), (0, 1.57, 0))
    return Part('gaiter', V, F, Z.GAITER, head_weights(V, rig, 1.54, 1.63), (np.arange(len(F)) // (m - 1)) // (n // 2), levels=1, curved=True, density=.35)


# ---------------------------------------------------------------- collar
def collar_part(rig, field):
    """A small turned-down collar: up inside, over the roll and down to a free edge that floats just off the shoulders.
    `field` is the coat's design surface; the end laps across the throat to the left of centre."""
    n = 30
    t0, t1 = 24, 24 + 378
    th = np.linspace(t0, t1, n + 1)
    s = np.linspace(0, 1, n + 1)
    lap = M.smoothstep(.935, .985, s)
    # (radius offset, height above the free edge): underside, edge, outer fall, roll, inside
    sec = np.array([(.0085, .0045), (.0205, -.0010), (.0225, .0050), (.0185, .0205), (.0110, .0345), (.0020, .0405), (-.0065, .0360), (-.0105, .0180), (-.0105, -.0020)])
    m = len(sec)
    rng = np.random.default_rng(12)
    ph = rng.uniform(0, 6.28, 8)
    c0 = np.array([0, 0, -.022])
    rows = []
    for i, a in enumerate(np.radians(th)):
        ca, sa = np.cos(a), np.sin(a)
        rx, rz = .1060, (.1110 if ca > 0 else .1090)
        out = np.array([sa, 0, ca])
        r0 = 1 / np.sqrt((sa / rx) ** 2 + (ca / rz) ** 2)
        # stand on the coat: height of the design surface under the free edge
        e = c0 + out * (r0 + .021)
        ys = np.linspace(1.44, 1.56, 61)
        f = field(np.stack([np.full(61, e[0]), ys, np.full(61, e[2])], 1))
        y0 = ys[np.nonzero(f < 0)[0][-1]] if (f < 0).any() else 1.50
        back = .5 - .5 * ca
        dg = (np.degrees(a) + 180) % 360 - 180
        dip = np.exp(-((dg - 14) / 30) ** 2)
        rows.append((out, r0, y0, back, dip))
    y0 = np.array([r[2] for r in rows])
    y0 = np.convolve(np.pad(y0, 3, mode='edge'), np.ones(7) / 7, 'valid')
    P = np.empty((n + 1, m, 3))
    for i, a in enumerate(np.radians(th)):
        out, r0, _, back, dip = rows[i]
        k = 1 + .22 * back - .16 * dip
        base = c0 + out * r0 + np.array([0, y0[i] + .0050, 0])
        for q, (r, h) in enumerate(sec):
            amp = [.8, 1.2, 1.1, .9, .6, .35, .2, .1, 0][q]
            wob = .0024 * amp * (np.sin(a * 5 + ph[0] + .5 * q) * (.6 + .4 * np.sin(a * 2 + ph[1])) + .6 * np.sin(a * 11 + ph[2] - .35 * q) * np.sin(a * 3 + ph[3]))
            top = 1.500 + .010 * back - .004 * dip  # keep the roll itself level round the neck
            y = base[1] + h * k
            if q >= 3:
                t = [0, 0, 0, .35, .8, 1, 1, 1, 1][q]
                y = y * (1 - t) + (top + h * k + .002) * t
            P[i, q] = (c0[0] + out[0] * (r0 + r + .0075 * lap[i] + wob), y + .7 * wob, c0[2] + out[2] * (r0 + r + .0075 * lap[i] + wob))
    V = P.reshape(-1, 3)
    F = M.grid(n + 1, m)
    axis = P[:, 2:7].mean(1)
    fn = M.face_normals(V, F)
    ctr = V[F].mean(1) - np.repeat((axis[:-1] + axis[1:]) / 2, m - 1, 0)
    if np.sum(fn * ctr) < 0:
        F = M.flip(F)
    cf = np.concatenate([M.fan([q for q in range(m)]), M.fan([n * m + q for q in range(m)])])
    cn = M.face_normals(V, cf)
    d0, d1 = P[0].mean(0) - P[1].mean(0), P[n].mean(0) - P[n - 1].mean(0)
    for k in range(len(cf)):
        if cn[k] @ (d0 if k < len(cf) // 2 else d1) < 0:
            cf[k] = M.flip(cf[k:k + 1])[0]
    F = np.concatenate([F, cf])
    W = np.zeros((len(V), len(rig)))
    w = .30 * np.tile(np.array([0, 0, .1, .3, .7, 1, 1, 1, 1.0]), n + 1)
    W[:, rig.index['neck']] = w
    W[:, rig.index['spine3']] = 1 - w
    return Part('collar', V, F, Z.COLLAR, W, np.r_[np.zeros(n * (m - 1), int), np.ones(len(cf), int)], levels=2, curved=True,
                tag={'u': np.repeat(s, m), 'v': np.tile(np.linspace(0, 1, m), n + 1)})
