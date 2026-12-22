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
    n = 18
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


# ---------------------------------------------------------------- storm yoke
YOKE_JB, YOKE_JF, YOKE_R = 2, 3, 3          # rows above the armpit where it ends (back, front), rings down the sleeve


def yoke_part(rig, c, surf, W2):
    """A short storm cape: a second skin over the shoulders, sewn in at the neck, free below, so air gets out under its edge.
    It borrows the coat's own quads there, which is why it bends with the arms exactly as the coat does."""
    from . import coat_cage as cc
    V0, F0 = c['V'], c['F']
    sel, isl = [], []
    k = cc.RA * cc.NC
    for side, cutn, j0 in (('f', cc.NECK_F, cc.RA + YOKE_JF), ('b', cc.NECK_B, cc.RA + YOKE_JB)):
        for j in range(cc.RA, cc.RA + cc.RS):
            for i in range(cc.NF):
                if cc.NECK_I[0] <= i < cc.NECK_I[1] and j >= cc.RA + cc.RS - cutn:
                    continue
                if j >= j0:
                    sel.append(k)
                    isl.append(0 if side == 'b' else (1 if i < cc.NF // 2 else 2))
                k += 1
    R = cc.RS
    for s in 'lr':
        a, _ = c['faces'][s]
        lo, hi = (cc.NS + YOKE_JB, 10 + R - YOKE_JF) if s == 'l' else (cc.NS + YOKE_JF, 10 + R - YOKE_JB)
        for r in range(YOKE_R):
            for q in range(lo, hi):
                sel.append(a + r * 16 + q)
                back = q < 10 if s == 'l' else q >= 10
                isl.append(0 if back else (2 if s == 'l' else 1))
    F = F0[sel]
    isl = np.array(isl)
    V, F, used = M.compact(V0, F)
    Q = V
    e, n = M.edges(F)
    be = e[n == 1]
    nx = {}
    for a, b in be.tolist():
        nx.setdefault(a, []).append(b)
        nx.setdefault(b, []).append(a)
    neck = set(np.nonzero(np.isin(used, c['neck']))[0].tolist())
    # the free edge: one open run from the left front of the neck round both shoulders and the back
    ends = [v for v in nx if v in neck and any(w not in neck for w in nx[v])]
    st = max(ends, key=lambda v: Q[v][0] + Q[v][2])
    run, prev = [st], None
    while True:
        o = [w for w in nx[run[-1]] if w != prev and not (run[-1] in neck and w in neck)]
        if not o:
            break
        prev = run[-1]
        run.append(o[0])
        if o[0] in neck:
            break
    run = np.array(run)
    d, _ = M.polyline_distance(Q, Q[run])
    up = M.smoothstep(.0, .035, np.abs(Q[:, 1] - 1.53))
    h = (.0048 + .0062 * np.exp(-(d / .030) ** 1.5)) * (.45 + .55 * up)
    lv = 2
    S, Fh, _ = M.subdivide(F, len(V), lv)
    C2, _, _ = M.catmull_clark(F, len(V), lv)
    P, N = surf.lift(Q, h)
    Ph, Nh = surf.lift(C2 @ Q, S @ h)
    # its own slow undulation along the free edge
    rng = np.random.default_rng(6)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q[run], axis=0), axis=1))]
    ph = rng.uniform(0, 6.28, 4)
    wav = lambda q: (lambda ds: .0032 * np.exp(-(ds[0] / .032) ** 2) * (np.sin(ds[1] * 41 + ph[0]) + .7 * np.sin(ds[1] * 23 + ph[1])))(M.polyline_distance(q, Q[run]))
    P = P + N * np.maximum(wav(Q), -.0022)[:, None]
    Ph = Ph + Nh * np.maximum(wav(C2 @ Q), -.0022)[:, None]
    m = len(V)
    out = np.gradient(P[run], axis=0)
    out = np.cross(out, N[run])
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
    c0 = P.mean(0)
    if np.sum(out * (P[run] - np.array([0, 1.50, -.02]))) < 0:
        out = -out
    r1 = P[run] - N[run] * .0018 + out * .0018
    r2 = P[run] - N[run] * .0036
    Qi = sdf.project(ct.FIELD, Q[run] - out * .012, 3)          # the underside follows the coat, not a tangent
    r3, _ = surf.lift(Qi, .0002)
    VV = np.concatenate([P, r1, r2, r3])
    E = []
    n1 = len(run)
    for a in range(3):
        A = run if a == 0 else m + (a - 1) * n1 + np.arange(n1)
        B = m + a * n1 + np.arange(n1)
        for i in range(n1 - 1):
            E.append([A[i], A[i + 1], B[i + 1], B[i]])
    E = np.array(E)
    fn = M.face_normals(VV, E[:n1 - 1])
    if np.sum(fn * out[:-1]) < 0:
        E = M.flip(E)
    FF = np.concatenate([F, E])
    # edge strips stay with the piece they hang on
    fe = {}
    for fi, f in enumerate(F.tolist()):
        for a in range(4):
            fe[(min(f[a], f[(a + 1) % 4]), max(f[a], f[(a + 1) % 4]))] = fi
    es = np.array([isl[fe[(min(a, b), max(a, b))]] for a, b in zip(run[:-1], run[1:])])
    I = np.r_[isl, es, es, es]
    zone = np.r_[np.full(len(F), Z.CAPE), np.full(2 * (n1 - 1), Z.CAPE), np.full(n1 - 1, Z.LINING)]
    QQ = np.concatenate([Q, Q[run], Q[run], Q[run]])
    W = surf.carry(Q, W2)
    WW = np.concatenate([W, W[run], W[run], W[run]])
    S2, F2, _ = M.subdivide(FF, len(VV), lv)
    HV = S2 @ VV
    lab = S2 @ np.r_[np.zeros(m), np.ones(3 * n1)]
    from scipy.spatial import cKDTree
    dd, mm = cKDTree(S @ Q).query(S2 @ QQ)
    on = (lab < 1e-9) & (dd < 1e-7)
    HV[on] = Ph[mm[on]]
    p = Part('yoke', VV, FF, zone, WW, I, HV=HV, levels=lv, Q=QQ, tag={'edge': np.r_[np.zeros(m), np.ones(n1), np.full(2 * n1, 2.0)]})
    p.edge, p.faces = Q[run], np.array(sel)
    fine = cKDTree(S @ Q)
    fh = S @ h

    def over(q):
        """How far things that lie on the shoulders must rise to clear the yoke."""
        d_, i = fine.query(q)
        return np.where(d_ < .014, fh[i] + .0012, 0)
    p.over = over
    return p


# ---------------------------------------------------------------- front hem
def peplum_part(rig):
    """What is left of the coat front below the waist: one short hem cut to an off-centre point."""
    nu, nv = 8, 3
    A = np.array([-36, -26, -15, -7, 1, 9, 18, 27, 36.0])
    hem = np.interp(A, [-36, -7, 36], [.902, .868, .930])
    U, W = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing='ij')
    y = tl.TOP + (hem[:, None] - tl.TOP) * W
    P = tl.ring_point(np.repeat(A[:, None], nv + 1, 1), y, -.0005 + .0035 * W * np.sin(U * 7 + .6))
    V = P.reshape(-1, 3)
    F = M.orient(V, M.grid(nu + 1, nv + 1), (0, .95, -.05))
    n = M.normals(V, F)
    In = V - n * .0042
    g = lambda i, j: i * (nv + 1) + j
    loop = [g(0, j) for j in range(nv + 1)] + [g(i, nv) for i in range(1, nu + 1)] + [g(nu, j) for j in range(nv - 1, -1, -1)]
    m = len(V)
    E = np.array([[loop[q], loop[q + 1], loop[q + 1] + m, loop[q] + m] for q in range(len(loop) - 1)])
    VV = np.concatenate([V, In])
    if np.sum(M.face_normals(VV, E) * (VV[E].mean(1) - V.mean(0))) < 0:
        E = M.flip(E)
    FF = np.concatenate([F, E, M.flip(F) + m])
    zone = np.r_[np.full(len(F) + len(E), Z.SHELL), np.full(len(F), Z.LINING)]
    p = Part('peplum', VV, FF, zone, _one(len(VV), rig, 'hips'), np.r_[np.zeros(len(F) + len(E), int), np.ones(len(F), int)], levels=2,
             tag={'u': np.tile(U.ravel(), 2), 'v': np.tile(W.ravel(), 2)})
    p.hem = P[:, -1]
    return [p]
