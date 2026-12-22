"""Coat body: torso and sleeves, simulated in the design pose under the pressure of belt and courier strap, plus the
surface tools the rest of the kit uses to sit on it (straps, flaps, yoke, piping all follow the finished cloth)."""
import os
import pickle

import numpy as np
from scipy.spatial import cKDTree

from common import cloth as C, mesh as M, sdf
from common.part import Part
from . import body as bd, coat_cage as cc

CACHE = '/tmp/nh/runner/cache'
D = bd.DESIGN
os.makedirs(CACHE, exist_ok=True)
FIELD = sdf.baked(bd.coat_field(), (-.52, .86, -.36), (.52, 1.66, .56), .012, blur=.013, grow=.0015)
ARMS = {s: bd.arm_path(D, s, 160) for s in 'lr'}
TREES = {s: cKDTree(p) for s, (p, _) in ARMS.items()}
ELBOW = float(np.linalg.norm(D.joint('farm_l') - D.joint('uarm_l')))


def arm_s(p, s):
    """distance to the arm's axis, arc length along it from the shoulder joint, local direction"""
    P, sl = ARMS[s]
    d, i = TREES[s].query(p)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    st = sl[i] + np.sum((p - P[i]) * T[i], 1)
    return d, st, T[i]


# ---------------------------------------------------------------- the courier strap's line on the coat
STRAP_N = np.array([0.820, 0.572, 0.070])    # plane through the right shoulder and the left hip
STRAP_N = STRAP_N / np.linalg.norm(STRAP_N)
STRAP_O = np.array([0.0, 1.322, -0.02])


def _torso(p):
    yk = []
    for s, x in (('l', 1), ('r', -1)):
        j = D.joint('uarm_' + s)
        yk.append(sdf.cone((x * 0.070, 1.470, -0.046), j + np.array([-x * 0.012, 0.004, -0.004]), 0.061, 0.034))
    return sdf.smin(bd.torso_field(p), sdf.union(*yk, k=0.02)(p), 0.045)


torso_only = sdf.baked(_torso, (-.36, .86, -.32), (.36, 1.66, .28), .012, blur=.013, grow=.0015)


def plane_loop(o, n, field=torso_only, m=160):
    """Closed curve where a plane cuts a surface."""
    n = np.asarray(n, float) / np.linalg.norm(n)
    a = np.cross(n, [0, 0, 1.0])
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    th = np.linspace(0, 2 * np.pi, m, endpoint=False)
    u = np.cos(th)[:, None] * a + np.sin(th)[:, None] * b
    lo, hi = np.full(m, 0.02), np.full(m, 0.45)
    for _ in range(40):
        c = (lo + hi) / 2
        ins = field(o + u * c[:, None]) < 0
        lo, hi = np.where(ins, c, lo), np.where(ins, hi, c)
    return o + u * ((lo + hi) / 2)[:, None]


STRAP = plane_loop(STRAP_O, STRAP_N)


# ---------------------------------------------------------------- simulation
def _inset(p):
    """How far folds may sink below the design surface: taut chest and back, room in sleeves, elbow and above the belt."""
    d = np.full(len(p), .006)
    d += .009 * M.smoothstep(1.15, 1.06, p[:, 1]) * (np.abs(p[:, 0]) < .2)
    for s in 'lr':
        r, st, _ = arm_s(p, s)
        w = M.smoothstep(.05, .15, st) * (r < .13)
        d = np.where(w > 0, np.maximum(d, .005 + w * (.007 + .009 * np.exp(-((st - ELBOW) / .06) ** 2))), d)
    return d


def _ease(mid, d):
    y = mid[:, 1]
    al = 1 + .038 * M.smoothstep(1.24, 1.08, y) + .010
    ac = 1 + .006 * M.smoothstep(1.2, 1.35, y)
    c2 = d[:, 1] ** 2
    out = np.sqrt(al ** 2 * c2 + ac ** 2 * (1 - c2))
    for s, k in (('l', .108), ('r', .098)):
        r, st, a = arm_s(mid, s)
        w = M.smoothstep(.06, .15, st) * (r < .13)
        el = np.exp(-((st - ELBOW - .015) / .07) ** 2)
        c2 = np.sum(d * a, 1) ** 2
        q = w > 0
        out[q] = np.sqrt((1 + (k + .05 * el) * w) ** 2 * c2 + (1 + .010 * w) ** 2 * (1 - c2))[q]
    return out


def _pins(V):
    p = (V[:, 1] < cc.HEM_Y + .004) | ((V[:, 1] > 1.512) & (np.hypot(V[:, 0], V[:, 2] + .026) < .102))
    for s in 'lr':
        r, st, _ = arm_s(V, s)
        p |= (st > cc.CUFF_S - .010) & (r < .1)
    return p


def simulate(fresh=False):
    os.makedirs(CACHE, exist_ok=True)
    fn = CACHE + '/coat.pkl'
    if os.path.exists(fn) and not fresh:
        return pickle.load(open(fn, 'rb'))
    c = cc.build(FIELD, relax=120)
    V0, F0 = c['V'], c['F']
    form = lambda p: FIELD(p) + _inset(p)  # an inner form, not the body: the design surface already clears it
    body = C.GridSDF(form, (-.6, .85, -.4), (.6, 1.70, .6), .010)
    rng = np.random.default_rng(11)

    def press(V):
        """Belt and strap squeeze the cloth: pull what lies under them on to an inset line."""
        d, _ = M.polyline_distance(V, np.vstack([STRAP, STRAP[:1]]))
        r = np.minimum(arm_s(V, 'l')[1], 9)
        k = .35 * M.smoothstep(.026, .017, d)
        for s in 'lr':
            k *= np.where(arm_s(V, s)[1] > .075, 0, 1)
        belt = .5 * M.smoothstep(1.052, 1.036, V[:, 1])
        n = sdf.gradient(FIELD, V)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        return np.maximum(k, belt), V - n * .0055

    def stage(V, F, rest, steps, bend, rad, damping, start=None):
        cl = C.Cloth(V if start is None else start, F, rest=rest, ease=_ease, bend=bend, shear=.55)
        p = _pins(rest)
        cl.pin(p, rest)
        k, tgt = press(rest)
        cl.goal(k, tgt)
        cl.x += rng.normal(0, .0009, V.shape) * (~p)[:, None] * (start is None)
        X = cl.run(steps, body, thickness=0, damping=damping, gravity=1.6, friction=.35, self_radius=rad, report=steps, ramp=.2)
        return X, p
    S1, F1, _ = M.catmull_clark(F0, len(V0), 1)
    V1 = sdf.project(FIELD, S1 @ V0, 1)
    X1, _ = stage(V1, F1, V1, 1000, .60, .012, 4)
    S2, F2, _ = M.catmull_clark(F1, len(V1), 1)
    V2 = sdf.project(FIELD, S2 @ V1, 1)
    X2, p2 = stage(V2, F2, V2, 600, .50, .0065, 7, S2 @ X1)
    X2 = np.where(p2[:, None], X2, M.smooth(X2, F2, 2, .4))
    c.update(V2=V2, X2=X2, F2=F2)
    pickle.dump(c, open(fn, 'wb'))
    return c


# ---------------------------------------------------------------- surface tools
class Surface:
    """The finished cloth as a place to put things: maps design-surface points to the simulated surface."""

    def __init__(self, V, X, F, soften=12):
        self.T = M.tris(F)
        self.V, self.X = V, X
        self.Xs = M.smooth(X, F, soften, .5)
        self.N = M.normals(self.Xs, F)
        self.Nd = M.normals(V, F)
        self.tree = cKDTree(V[self.T].mean(1))

    def locate(self, Q, k=12):
        """closest design-surface triangle and barycentrics for each point"""
        _, c = self.tree.query(Q, k=k)
        best = np.full(len(Q), 1e9)
        bt, bb = np.zeros(len(Q), int), np.zeros((len(Q), 3))
        for j in range(k):
            t = c[:, j]
            a, b, d = (self.V[self.T[t, i]] for i in range(3))
            ab, ac, ap = b - a, d - a, Q - a
            d00, d01, d11 = np.sum(ab * ab, 1), np.sum(ab * ac, 1), np.sum(ac * ac, 1)
            d20, d21 = np.sum(ap * ab, 1), np.sum(ap * ac, 1)
            den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
            v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
            v, w = np.clip(v, 0, 1), np.clip(w, 0, 1)
            s = np.maximum(v + w, 1)
            v, w = v / s, w / s
            q = a + v[:, None] * ab + w[:, None] * ac
            e = np.linalg.norm(Q - q, axis=1)
            m = e < best
            best[m], bt[m] = e[m], t[m]
            bb[m] = np.stack([1 - v - w, v, w], 1)[m]
        return bt, bb

    def lift(self, Q, h, exact=False):
        """Points at height h above the (softened) simulated cloth, plus the normals there."""
        t, b = self.locate(Q)
        X = self.X if exact else self.Xs
        P = np.einsum('nk,nkj->nj', b, X[self.T[t]])
        N = np.einsum('nk,nkj->nj', b, self.N[self.T[t]])
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        return P + N * np.reshape(h, (-1, 1)) if np.ndim(h) else P + N * h, N

    def carry(self, Q, A):
        """Interpolate a per-vertex array of the fine mesh at design points (weights, for instance)."""
        t, b = self.locate(Q)
        return np.einsum('nk,nkj->nj', b, A[self.T[t]])


# ---------------------------------------------------------------- weights
def spine_weights(y, rig, soft=.055):
    """Hips to neck by height, for anything wrapped round the trunk."""
    W = np.zeros((len(y), len(rig)))
    J = [1.0505, 1.1736, 1.3148]
    s = [M.smoothstep(j - soft, j + soft, y) for j in J]
    W[:, 0], W[:, 1], W[:, 2], W[:, 3] = 1 - s[0], s[0] - s[1], s[1] - s[2], s[2]
    W = np.maximum(W, 0)
    return W / W.sum(1, keepdims=True)


def coat_weights(V, F, rig, it=26):
    W = spine_weights(V[:, 1], rig)
    B = rig.index
    for s, x in (('l', 1), ('r', -1)):
        r, st, _ = arm_s(V, s)
        side = V[:, 0] * x > 0.02
        # hard labels first, then let the mesh diffuse them: seams follow the cloth instead of space
        arm = side & (r < .125) & (st > .028) & ((st > .085) | (V[:, 1] > 1.385) | (np.abs(V[:, 0]) > .205))
        cl = side & ~arm & (V[:, 1] > 1.425) & (np.abs(V[:, 0]) > .085)
        W[cl] = 0
        W[cl, B['clav_' + s]] = 1
        f = M.smoothstep(ELBOW - .035, ELBOW + .035, st)
        W[arm] = 0
        W[arm, B['uarm_' + s]] = (1 - f)[arm]
        W[arm, B['farm_' + s]] = f[arm]
    W = M.smooth(W, F, it, .5, edge_slide=False)
    W[W < .004] = 0
    return W / W.sum(1, keepdims=True)
