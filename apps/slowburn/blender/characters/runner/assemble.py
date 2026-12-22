"""Collect every piece of the Runner in the design pose, weight it, and fix the coat chains to the finished cloth."""
import numpy as np

from common import mesh as M, sdf
from common.part import Part, mirrored
from common.rig import Rig
from common import glb
from . import body as bd, coat as ct, coat_cage as cc, gear, hood, limbs, pack, tails, trim
from .zones import Z


def make_rig():
    ts = tails.simulate()
    return bd.CORE.extended(tails.chain_points(ts)), ts


def side_map(rig):
    """index array: bone i -> its mirror image"""
    m = []
    for n in rig.names:
        o = n
        if n.endswith('_l'):
            o = n[:-2] + '_r'
        elif n.endswith('_r'):
            o = n[:-2] + '_l'
        elif n.startswith('coat_') and n[6] in 'lr':
            o = n[:6] + {'l': 'r', 'r': 'l'}[n[6]] + n[7:]
        m.append(rig.index[o])
    return np.array(m)


def hidden(c, yoke_faces, yoke_edge):
    """Coat faces nobody can ever see: well inside the storm yoke, or flat behind the pack."""
    V, F = c['V'], c['F']
    cen = V[F].mean(1)
    d, _ = M.polyline_distance(V, yoke_edge)
    h = np.zeros(len(F), bool)
    h[yoke_faces] = (d[F[yoke_faces]].min(1) > .032)
    q = V - ct.PACK['o']
    x, y = q @ ct.PACK['right'], q @ ct.PACK['up']
    inside = (np.abs(x) < ct.PACK['half'][0] - .030) & (np.abs(y) < ct.PACK['half'][1] - .034) & (V[:, 2] < -.05)
    return h | inside[F].all(1)


def coat_part(rig, c, W2, drop=None, under=None):
    F0 = c['F']
    V0 = c['V']
    S, F, par = M.subdivide(F0, len(V0), 2)
    V = M.fit_coarse(S, c['X2'], V0, F0, reg=.006)
    X2 = c['X2']
    if under is not None:                                   # folds must never rise through the yoke that lies on them
        i, P, N, _, gap = under
        push = np.zeros_like(V)
        push[i] = -N * np.maximum(np.sum((V[i] - P) * N, 1) + gap, 0)[:, None]
        V, X2 = V + push, X2 + S @ push
    # pattern pieces: front, back, two sleeves; cut at the side seams, the shoulder ridge, the armholes and under the arm
    a, b = c['faces']['body']
    isl = np.zeros(len(F0), int)
    nring = cc.RA * cc.NC
    col = np.arange(nring) % cc.NC
    isl[:nring] = np.where(col < cc.NF, 0, np.where(col < cc.NF + cc.NS // 2, 0, np.where(col < cc.NF + cc.NS + cc.NB + cc.NS // 2, 1, 0)))
    nf = sum(1 for j in range(cc.RA, cc.RA + cc.RS) for i in range(cc.NF) if not (cc.NECK_I[0] <= i < cc.NECK_I[1] and j >= cc.RA + cc.RS - cc.NECK_F))
    isl[nring:nring + nf] = 0
    isl[nring + nf:b] = 1
    for k, s in enumerate('lr'):
        a, b = c['faces'][s]
        isl[a:b] = 2 + k
    # open the sleeve tubes along the underarm line by duplicating that column
    F, V, extra = F0.copy(), V, []
    dup = {}
    for s in 'lr':
        a, b = c['faces'][s]
        rings = np.array(c['rings'][s])                  # (SR + 1, 16)
        col = rings[:, cc.NS // 2]
        k = (np.arange(b - a)) % 16
        fs = a + np.nonzero(k == cc.NS // 2)[0]          # faces that start at the seam column take the copies
        for v in col:
            dup[int(v)] = len(V0) + len(extra)
            extra.append(int(v))
        for f in fs:
            F[f] = [dup.get(v, v) if v in set(col.tolist()) else v for v in F[f].tolist()]
    src = np.r_[np.arange(len(V0)), np.array(extra, int)]
    W = ct.coat_weights(V0, F0, rig, 9)
    if under is not None:                                   # and it must bend exactly as the yoke does; the next ring out goes half way
        i, Wy = under[0], under[3]
        E, _ = M.edges(F0)
        E = np.concatenate([E, E[:, ::-1]])
        inn = np.zeros(len(V0), bool)
        inn[i] = True
        W[i] = Wy
        E = E[~inn[E[:, 0]] & inn[E[:, 1]]]
        for v in np.unique(E[:, 0]):
            W[v] = .6 * W[v] + .4 * W[E[E[:, 0] == v, 1]].mean(0)
    # finer weights straight from the high-poly diffusion
    zone = np.zeros(len(F0), int)
    # stretch gussets: the side strips of the trunk run straight into the underside of the sleeves
    ring = np.arange(nring) % cc.NC
    zone[:nring][((ring >= cc.NF) & (ring < cc.NF + cc.NS)) | (ring >= cc.NF + cc.NS + cc.NB)] = Z.SHELL2
    for s in 'lr':
        a, b = c['faces'][s]
        zone[a:b][(np.arange(b - a) % 16) < cc.NS] = Z.SHELL2
    if drop is not None:
        F, zone, isl = F[~drop], zone[~drop], isl[~drop]
    p = Part('coat', V[src], F, zone, W[src], isl, HV=None, levels=2, Q=V0[src])
    S3, F3, _ = M.subdivide(F, len(src), 2)
    from scipy.spatial import cKDTree
    d, m = cKDTree(S @ np.c_[V0]).query(S3 @ V0[src])
    p.HV = X2[m]
    assert d.max() < 1e-7
    # arm coordinates for the painter: along the sleeve, angle round it (0 = shoulder line)
    st = np.zeros(len(src))
    an = np.zeros(len(src))
    sd = np.zeros(len(src))
    for s, x in (('l', 1), ('r', -1)):
        rings = np.array(c['rings'][s])
        q = {int(v): (r, k) for r in range(rings.shape[0]) for k, v in enumerate(rings[r])}
        _, sl, _ = ct.arm_s(V0, s)
        for i, v in enumerate(src):
            if int(v) in q:
                r, k = q[int(v)]
                st[i] = sl[v] if r else max(sl[v], .03)
                sd[i] = x
                kk = k + (16 if i >= len(V0) and k == cc.NS // 2 else 0)
                an[i] = (kk - 10) / 16 if s == 'l' else (kk - 10) / 16
    p.tag = {'arm_s': st, 'arm_a': an, 'arm': sd}
    p.grain = np.where(sd != 0, st * 1.0, -V0[src][:, 1])
    return p


def bolder(X, F, k, it=34):
    """Exaggerate folds: what the smoothed cloth leaves out is pushed further out. They have to read from three metres on a phone."""
    S = M.smooth(X, F, it, .5)
    return S + (X - S) * k


def parts(verbose=True):
    rig, ts = make_rig()
    c = dict(ct.simulate())
    c['X2'] = bolder(c['X2'], c['F2'], 1.55)
    W2 = ct.coat_weights(c['V2'], c['F2'], rig, 60)
    surf = ct.Surface(c['V2'], c['X2'], c['F2'])
    hs = dict(hood.simulate())
    hs['X'] = bolder(hs['X'], hs['Fh'], 1.45, 24)
    soft = ct.Surface(c['V2'], c['X2'], c['F2'], soften=26)
    yo = trim.yoke_part(rig, c, soft, W2)
    out = [coat_part(rig, c, W2, hidden(c, yo.faces, yo.edge), yo.under)]
    out += tails.parts(rig, ts)
    out += trim.peplum_part(rig)
    ho = hood.hood_part(rig, hs)
    out += [ho, hood.peak_part(rig, ho), hood.visor_part(rig), hood.gaiter_part(rig), hood.collar_part(rig, ct.FIELD)]
    out += [yo, trim.cuff_part(rig, 'l'), trim.cuff_part(rig, 'r'), trim.flap_part(rig, surf, W2)]
    out += gear.waist_parts(rig, surf)
    mm = side_map(rig)
    hr = gear.holster_part(rig)
    hl = mirrored(hr, 'holster_l', mm)
    out += [hr, hl]
    out += pack.parts(rig, surf)
    out += pack.straps(rig, surf, W2, yo.over)
    out += gear.hood_kit(rig, hs)
    out += [limbs.trousers_part(rig, limbs.trousers_sim())]
    bl = limbs.boot_parts(rig)
    out += bl + [mirrored(p, p.name[:-1] + 'r', mm) for p in bl]
    h = limbs.hand_part(rig)
    # hands are modelled in the T-pose: move them into the design pose with their weights
    hsrc = h.src
    M3 = bd.DESIGN
    core = Rig(rig.names, rig.parent, rig.head)
    wp, wq = rig.fk(*bd.design_pose())
    q = mirrored(h, 'hand_r', mm)
    q.src = dict(V=hsrc['V'] * np.array([-1, 1, 1]), N=hsrc['N'] * np.array([-1, 1, 1]), lab=hsrc['lab'])
    for p in (h, q):
        p.VT = p.V.copy()
        p.V = rig.skin(p.V, p.W, wp, wq)
        p.Q = p.VT.copy()
        p.N = None
        out.append(p)
    for p in out:
        assert p.W.shape == (len(p.V), len(rig)), (p.name, p.W.shape)
        assert np.isfinite(p.V).all(), p.name
        J, w = glb.top4(p.W)
        p.W = glb.dense_weights(J.astype(int), w / 255.0, len(rig))
    if verbose:
        t = {p.name: p.tri_count() for p in out}
        print('triangles', sum(t.values()), t)
    return rig, out


COL = {Z.SHELL: (.78, .78, .8), Z.SHELL2: (.6, .62, .66), Z.LINING: (.09, .09, .13), Z.EDGE: (.1, .8, .9), Z.WEB: (.05, .05, .06), Z.PLASTIC: (.09, .09, .11),
       Z.TROUSER: (.10, .10, .15), Z.KNEE: (.14, .14, .18), Z.BOOT: (.07, .07, .09), Z.RUBBER: (.04, .04, .05), Z.GLOVE: (.08, .08, .11), Z.GLOVE2: (.2, .2, .24),
       Z.VISOR: (.02, .02, .03), Z.PAPER: (.62, .48, .30), Z.LIGHT: (.1, .95, 1), Z.GAITER: (.04, .04, .05), Z.METAL: (.3, .3, .33), Z.CORD: (.2, .2, .22), Z.POUCH: (.12, .12, .15),
       Z.BRIM: (.72, .72, .76), Z.COLLAR: (.72, .73, .78), Z.CUFF: (.76, .76, .8), Z.FLAP: (.8, .8, .82), Z.PACKW: (.82, .82, .85), Z.PACKG: (.09, .09, .11), Z.PEAK: (.3, .42, .47), Z.PEAKE: (.1, .95, 1), Z.CAPE: (.8, .8, .83),
       Z.WAIST: (.66, .67, .72), Z.MESH: (.04, .04, .05)}
