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


# ---------------------------------------------------------------- the trunk without arms, for straps to lie on
def _torso(p):
    yk = []
    for s, x in (('l', 1), ('r', -1)):
        j = D.joint('uarm_' + s)
        yk.append(sdf.cone((x * 0.070, 1.470, -0.046), j + np.array([-x * 0.012, 0.004, -0.004]), 0.061, 0.034))
    return sdf.smin(bd.torso_field(p), sdf.union(*yk, k=0.02)(p), 0.045)


torso_only = sdf.baked(_torso, (-.36, .86, -.32), (.36, 1.66, .28), .012, blur=.013, grow=.0015)


def ray(p, d, field=None, reach=.6):
    """First hit of the surface from outside point(s) p along d."""
    field = field or torso_only
    p, d = np.atleast_2d(np.asarray(p, float)), np.atleast_2d(np.asarray(d, float))
    d = np.broadcast_to(d / np.linalg.norm(d, axis=1, keepdims=True), p.shape)
    t = np.linspace(0, reach, 240)
    f = np.stack([field(p + d * q) for q in t], 1)
    i = np.where((f < 0).any(1), (f < 0).argmax(1), len(t) - 1)
    lo, hi = t[np.maximum(i - 1, 0)], t[i]
    for _ in range(22):
        c = (lo + hi) / 2
        ins = field(p + d * c[:, None]) < 0
        lo, hi = np.where(ins, lo, c), np.where(ins, c, hi)
    return p + d * hi[:, None]


# ---------------------------------------------------------------- the pack and its harness on the coat
PACK = dict(o=np.array([0, 1.304, -.1590]), tilt=3.0, half=np.array([.140, .170]))
_t = np.radians(PACK['tilt'])
PACK['n'] = np.array([0, np.sin(_t), -np.cos(_t)])      # outwards
PACK['up'] = np.array([0, np.cos(_t), np.sin(_t)])
PACK['right'] = np.array([-1.0, 0, 0])                  # as read from behind


def _harness():
    """Left strap: from the top of the pack over the shoulder, down the chest, under the arm to the pack's lower corner."""
    a = lambda deg: np.array([np.sin(np.radians(deg)), 0, np.cos(np.radians(deg))])
    pts = [ray((.092, 1.462, -.40), (0, 0, 1)), ray((.098, 1.70, -.300), (0, -1, 1.0)), ray((.102, 1.80, -.060), (0, -1, 0)), ray((.106, 1.70, .200), (0, -1, -1.0)),
           ray((.110, 1.420, .40), (0, 0, -1)), ray((.115, 1.350, .40), (0, 0, -1)), ray((.121, 1.285, .40), (0, 0, -1))]
    for y, deg in ((1.225, 58), (1.186, 80), (1.165, 104), (1.156, 128)):
        pts.append(ray(np.array([0, y, -.02]) + a(deg) * .5, -a(deg)))
    P = M.catmull(np.concatenate(pts), 140)
    c = np.array([0, 0, -.02])
    # settle on the surface along the local normal
    for _ in range(4):
        g = sdf.gradient(torso_only, P)
        P = P - (torso_only(P) / np.maximum(np.sum(g * g, 1), .3))[:, None] * g
    return P


HARNESS = {'l': _harness()}
HARNESS['r'] = HARNESS['l'] * np.array([-1, 1, 1])
_hs = np.r_[0, np.cumsum(np.linalg.norm(np.diff(HARNESS['l'], axis=0), axis=1))]
_front = HARNESS['l'][:, 2] > .02
PAD_S = float(_hs[_front][np.argmin(np.abs(HARNESS['l'][_front][:, 1] - 1.292))])   # arc length where padding turns into webbing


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
        """Shoulder straps, waist casing and pack squeeze the cloth: what lies under them is drawn on to an inset line."""
        k = .5 * M.smoothstep(1.036, 1.022, V[:, 1])
        for s in 'lr':
            d, u = M.polyline_distance(V, HARNESS[s])
            w = np.where(u < PAD_S, .024, .011)
            q = .35 * M.smoothstep(w + .009, w, d)
            for a in 'lr':
                q *= np.where(arm_s(V, a)[1] > .085, 0, 1)
            k = np.maximum(k, q)
        n = sdf.gradient(FIELD, V)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        return k, V - n * .0055

    def pack(p, s):
        """The pack is a wall: cloth inside its outline stays in front of it."""
        q = p - PACK['o']
        x, y, z = q @ PACK['right'], q @ PACK['up'], q @ PACK['n']
        m = np.maximum(np.abs(x) - PACK['half'][0] + .004, np.abs(y) - PACK['half'][1] + .004) < 0
        o = np.where(m & (z > 0), z, 0)
        return p - o[:, None] * PACK['n']

    def stage(V, F, rest, steps, bend, rad, damping, start=None):
        cl = C.Cloth(V if start is None else start, F, rest=rest, ease=_ease, bend=bend, shear=.55)
        p = _pins(rest)
        cl.pin(p, rest)
        k, tgt = press(rest)
        cl.goal(k, tgt)
        cl.x += rng.normal(0, .0009, V.shape) * (~p)[:, None] * (start is None)
        X = cl.run(steps, body, thickness=0, damping=damping, gravity=1.6, friction=.35, self_radius=rad, report=steps, ramp=.2, extra=pack)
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
