"""Garment trim that sits on the finished coat: folded cuffs, the asymmetric storm flap and the cropped front hem."""
import numpy as np

from common import mesh as M, sdf
from common.part import Part
from . import body as bd, coat as ct, tails as tl
from .zones import Z

D = bd.DESIGN


def _one(n, rig, bone):
    W = np.zeros((n, len(rig)))
    W[:, rig.index[bone]] = 1
    return W


# ---------------------------------------------------------------- cuffs
def cuff_part(rig, s):
    """Turned-back cuff: comes out of the sleeve, folds over a thick edge and flares back up the forearm, with a split."""
    x = 1 if s == 'l' else -1
    n = 20
    P, sl = ct.ARMS[s]
    at = lambda v: np.array([np.interp(v, sl, P[:, k]) for k in range(3)])
    d = D.bone_dir('farm_' + s, (x, 0, 0))
    up = np.array([x * .5, 1.0, 0])
    up = up - up @ d * d
    up /= np.linalg.norm(up)
    b = np.cross(d, up)
    # (distance along the arm, radius): free edge, outside, fold, inside
    sec = [(.4385, .0565), (.4340, .0605), (.4375, .0640), (.4600, .0618), (.4900, .0588), (.5140, .0570), (.5200, .0535), (.5150, .0490), (.4980, .0455), (.4880, .0300)]
    rng = np.random.default_rng(21 if s == 'l' else 22)
    ph = rng.uniform(0, 6.28, 6)
    # the split runs down the little-finger side; its edges spread a touch
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    V = np.empty((n, len(sec), 3))
    for i, a in enumerate(th):
        for q, (t, r) in enumerate(sec):
            f = np.clip((.514 - t) / .08, 0, 1)
            wob = .0022 * f * (np.sin(3 * a + ph[0]) + .7 * np.sin(5 * a + ph[1])) + .0007 * np.sin(9 * a + ph[2])
            tt = t + .0035 * f * np.sin(2 * a + ph[3]) - (.0030 if q in (0, 1, 2) else 0) * np.cos(a + ph[4])
            sag = .0035 * (1 - np.cos(a)) / 2
            V[i, q] = at(tt) + (np.cos(a) * up + np.sin(a) * b) * (r + wob) - np.array([0, 1, 0]) * sag
    V = V.reshape(-1, 3)
    m = len(sec)
    F = M.grid(n, m, closed_u=True)
    ax = np.repeat(np.array([at(.476) + (np.cos(a) * up + np.sin(a) * b) * .0575 for a in th]), m, 0)
    fn = M.face_normals(V, F)
    if np.sum(fn * (V[F].mean(1) - ax[F].mean(1))) < 0:
        F = M.flip(F)
    j = np.tile(np.arange(m - 1), n)
    zone = np.where(j >= m - 3, Z.LINING, Z.CUFF)
    # seam of the unwrap under the arm
    W = _one(len(V), rig, 'farm_' + s)
    F, V, W, tag = _cut_ring(F, V, W, n, m, n // 2, {'u': np.repeat(th / (2 * np.pi), m), 'v': np.tile(np.linspace(0, 1, m), n)})
    return Part('cuff_' + s, V, F, zone, W, 0, levels=2, curved=True, tag=tag)


def _cut_ring(F, V, W, n, m, at, tag):
    """Open a closed (n, m) tube along ring `at` so it unrolls flat: duplicate that column for the faces before it."""
    col = np.arange(m) + at * m
    new = np.arange(m) + len(V)
    F = F.copy()
    i = np.repeat(np.arange(n), m - 1)
    prev = i == (at - 1) % n
    mp = dict(zip(col.tolist(), new.tolist()))
    for f in np.nonzero(prev)[0]:
        F[f] = [mp.get(v, v) for v in F[f].tolist()]
    V = np.concatenate([V, V[col]])
    W = np.concatenate([W, W[col]])
    tag = {k: np.concatenate([a, a[col]]) for k, a in tag.items()}
    if 'u' in tag:
        u = tag['u'].copy()
        u[u < at / n - 1e-9] += 1
        u[new] = at / n + 1
        tag['u'] = u
    return F, V, W, tag


# ---------------------------------------------------------------- storm flap
FLAP_LINE = np.array([(.052, 1.500), (.044, 1.440), (.030, 1.360), (.012, 1.270), (-.008, 1.180), (-.026, 1.100), (-.036, 1.040), (-.041, 1.000)])


def on_front(xy, field):
    """Front points (x, y) dropped on to a surface from the front."""
    xy = np.asarray(xy, float)
    lo, hi = np.full(len(xy), -.02), np.full(len(xy), .30)
    for _ in range(40):
        c = (lo + hi) / 2
        ins = field(np.c_[xy, c]) < 0
        lo, hi = np.where(ins, c, lo), np.where(ins, hi, c)
    return np.c_[xy, (lo + hi) / 2]


def flap_part(rig, surf, W2):
    """The asymmetric closure: a stiff strip from the left collarbone to the right hip that carries the front light line."""
    n = 18
    L = M.catmull(FLAP_LINE, n + 1)
    T = np.gradient(L, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    S = np.c_[-T[:, 1], T[:, 0]]      # points to the character's left
    S = np.where(S[:, :1] < 0, -S, S)
    prof = [(-.0300, -.0015), (-.0290, .0048), (-.0120, .0062), (.0110, .0060), (.0270, .0040), (.0285, -.0015)]
    V, Q = [], []
    for a, h in prof:
        q = on_front(L + S * a, ct.torso_only)
        p, _ = surf.lift(q, h)
        V.append(p)
        Q.append(q)
    V = np.stack(V, 1).reshape(-1, 3)
    Q = np.stack(Q, 1).reshape(-1, 3)
    F = M.grid(n + 1, len(prof))
    F = M.orient(V, F, (0, 1.25, -.1))
    W = surf.carry(Q, W2)
    return Part('flap', V, F, Z.FLAP, W, 0, levels=2, curved=True, Q=Q, tag={'u': np.tile(np.linspace(0, 1, len(prof)), n + 1), 'v': np.repeat(np.linspace(0, 1, n + 1), len(prof))})


# ---------------------------------------------------------------- front hem
def peplum_part(rig):
    """What is left of the coat front below the belt: two short overlapping points."""
    out = []
    for k, (a0, a1, h0, h1, lift) in enumerate([(-34, 8, .912, .886, .0062), (-3, 34, .905, .925, .0010)]):
        nu, nv = 5, 3
        U, W = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing='ij')
        hem = h0 + (h1 - h0) * U - .006 * np.sin(np.pi * U) + .016 * np.maximum(0, 1 - (1 - U if k == 0 else U) / .22) ** 2
        y = tl.TOP + (hem - tl.TOP) * W
        P = tl.ring_point(a0 + (a1 - a0) * U, y, lift + .004 * W * np.sin(U * 5 + k))
        V = P.reshape(-1, 3)
        F = M.orient(V, M.grid(nu + 1, nv + 1), (0, .95, -.05))
        n = M.normals(V, F)
        In = V - n * .0042
        g = lambda i, j: i * (nv + 1) + j
        loop = [g(0, j) for j in range(nv + 1)] + [g(i, nv) for i in range(1, nu + 1)] + [g(nu, j) for j in range(nv - 1, -1, -1)]
        m = len(V)
        E = np.array([[loop[q], loop[q + 1], loop[q + 1] + m, loop[q] + m] for q in range(len(loop) - 1)])
        VV = np.concatenate([V, In])
        c = V.mean(0)
        if np.sum(M.face_normals(VV, E) * (VV[E].mean(1) - c)) < 0:
            E = M.flip(E)
        FF = np.concatenate([F, E, M.flip(F) + m])
        zone = np.r_[np.full(len(F) + len(E), Z.SHELL), np.full(len(F), Z.LINING)]
        out.append(Part(f'peplum{k}', VV, FF, zone, _one(len(VV), rig, 'hips'), np.r_[np.zeros(len(F) + len(E), int), np.ones(len(F), int)], levels=2,
                        tag={'u': np.tile(U.ravel(), 2), 'v': np.tile(W.ravel(), 2)}))
    return out
