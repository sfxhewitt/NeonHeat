"""Topology of the coat body: one clean quad mesh for torso and both sleeves, relaxed on to the design surface.

Columns run front (right to left), left side, back (left to right), right side. The side strips stop at the armpit; the
front and back panels carry on to a shared shoulder ridge, which leaves a hole for each sleeve tube."""
import numpy as np

from common import mesh as M, sdf
from . import body as bd

NF, NB, NS = 12, 12, 4        # quads across front, back, each side strip
RA, RS = 9, 6                 # rows below the armpit, rows from armpit to shoulder ridge
NC = NF + NB + 2 * NS         # columns round the body
SR = 17                       # sleeve rows
HEM_Y = 0.992                 # lower edge of the torso piece, hidden by the belt
NECK_I = (4, 8)
NECK_F, NECK_B = 3, 2         # rows missing at the neckline, front and back
CUFF_S = 0.505                # sleeve length along the arm from the shoulder joint


def build(field, pose=bd.DESIGN, relax=60):
    ids, P = {}, []

    def vid(key, pos):
        if key not in ids:
            ids[key] = len(P)
            P.append(pos)
        return ids[key]
    ang = np.radians(np.r_[np.linspace(-60, 60, NF + 1)[:-1], np.linspace(60, 116, NS + 1)[:-1], np.linspace(116, 244, NB + 1)[:-1], np.linspace(244, 300, NS + 1)[:-1]])
    ys = np.linspace(HEM_Y, 1.335, RA + 1)

    def ring(c, j):
        c %= NC
        a, y = ang[c], ys[j]
        w, f, b = bd._w(y), bd._f(y), bd._b(y)
        return vid(('r', c, j), (w * 1.05 * np.sin(a), y, (f + b) / 2 + (f - b) / 2 * np.cos(a)))

    def panel(side, i, j):
        """side f/b, i across from the right (-X) to the left (+X), j rows."""
        if j <= RA:
            return ring(i if side == 'f' else NF + NS + (NB - i), j)
        t = (j - RA) / RS
        x = np.linspace(-1, 1, NF + 1)[i]
        xe = 0.168 + 0.045 * t
        if j == RA + RS:
            return vid(('s', i), (x * xe, 1.505, -0.045))
        z = 0.120 * np.cos(t * np.pi / 2) - 0.045 * np.sin(t * np.pi / 2) if side == 'f' else -0.175 * np.cos(t * np.pi / 2) - 0.045 * np.sin(t * np.pi / 2)
        return vid((side, i, j), (x * xe, 1.335 + 0.17 * np.sin(t * np.pi / 2), z))
    F = []
    for j in range(RA):
        for c in range(NC):
            F.append([ring(c, j), ring(c + 1, j), ring(c + 1, j + 1), ring(c, j + 1)])
    for side, cutn in (('f', NECK_F), ('b', NECK_B)):
        for j in range(RA, RA + RS):
            for i in range(NF):
                if NECK_I[0] <= i < NECK_I[1] and j >= RA + RS - cutn:
                    continue
                q = [panel(side, i, j), panel(side, i + 1, j), panel(side, i + 1, j + 1), panel(side, i, j + 1)]
                F.append(q if side == 'f' else q[::-1])
    nbody = len(F)
    holes = {}
    up_b = [('b', NB, j) for j in range(RA + 1, RA + RS)]
    dn_f = [('f', NF, j) for j in range(RA + RS - 1, RA, -1)]
    holes['l'] = [ids[('r', NF + k, RA)] for k in range(NS + 1)] + [ids[k] for k in up_b] + [ids[('s', NF)]] + [ids[k] for k in dn_f]
    up_f = [('f', 0, j) for j in range(RA + 1, RA + RS)]
    dn_b = [('b', 0, j) for j in range(RA + RS - 1, RA, -1)]
    holes['r'] = [ids[('r', (NF + NS + NB + k) % NC, RA)] for k in range(NS + 1)] + [ids[k] for k in up_f] + [ids[('s', 0)]] + [ids[k] for k in dn_b]
    P = [np.asarray(p, float) for p in P]
    grid_param = {}
    sleeve_rings = {}
    for s, hole in holes.items():
        path, sl = bd.arm_path(pose, s, 200)
        x = 1 if s == 'l' else -1
        K = len(hole)
        start = 0.055
        stations = start + (CUFF_S - start) * np.linspace(0, 1, SR + 1)[1:]
        prev = hole
        hp = np.array([P[i] for i in hole])
        ref0 = None
        rings = [hole]
        for m, st in enumerate(stations):
            c = np.array([np.interp(st, sl, path[:, k]) for k in range(3)])
            d = np.array([np.interp(st + .02, sl, path[:, k]) for k in range(3)]) - np.array([np.interp(st - .02, sl, path[:, k]) for k in range(3)])
            d /= np.linalg.norm(d)
            r = np.array([x * 1.0, 0.9, 0.0]) if ref0 is None else ref0
            r = r - (r @ d) * d
            r /= np.linalg.norm(r)
            ref0 = r
            b = np.cross(d, r)
            if m == 0:
                q = hp - c
                a = np.arctan2(q @ b, q @ r)
                a = np.unwrap(a)
                if abs(abs(a[-1] - a[0]) - 2 * np.pi * (K - 1) / K) > 2.0:
                    a = a[0] + np.sign(a[K // 2] - a[0]) * np.arange(K) * 2 * np.pi / K
                sg = np.sign(a[-1] - a[0])
                even = np.arange(K) * sg * 2 * np.pi / K
                even += np.mean(a - even)
                phi = a
            w = np.clip((m + 1) / 5, 0, 1)
            ph = phi * (1 - w) + even * w
            rad = bd.SLEEVE_R(st)
            ringp = c + rad * (np.cos(ph)[:, None] * r + np.sin(ph)[:, None] * b)
            row = []
            for k in range(K):
                row.append(len(P))
                P.append(ringp[k])
            for k in range(K):
                k2 = (k + 1) % K
                q = [prev[k], prev[k2], row[k2], row[k]]
                F.append(q)
            prev = row
            rings.append(row)
        sleeve_rings[s] = rings
    V = np.array(P)
    F = np.array(F)
    # orientation: outward along the field gradient
    fn = M.face_normals(V, F)
    g = sdf.gradient(field, V[F].mean(1))
    bad = np.sum(fn * g, 1) < 0
    # sleeves are built with a consistent winding each, so flip whole pieces, never single faces
    for a, b in ((0, nbody), (nbody, nbody + 16 * SR), (nbody + 16 * SR, len(F))):
        if bad[a:b].mean() > 0.5:
            F[a:b] = F[a:b, ::-1]
    hem = np.array([ids[('r', c, 0)] for c in range(NC)])
    neck = np.nonzero(M.boundary(F, len(V)))[0]
    cuffs = np.concatenate([sleeve_rings[s][-1] for s in 'lr'])
    neck = np.setdiff1d(neck, np.r_[hem, cuffs])
    planes = []
    for s in 'lr':
        c = V[sleeve_rings[s][-1]].mean(0)
        d = pose.bone_dir('farm_' + s, (1 if s == 'l' else -1, 0, 0))
        planes.append((np.array(sleeve_rings[s][-1]), c, d))
    neck_xz = None

    def onto(X):
        X = sdf.project(field, X, 2)
        X[hem, 1] = HEM_Y
        for ix, c, d in planes:
            X[ix] -= ((X[ix] - c) @ d)[:, None] * d
        # neckline: an oval, higher at the back
        q = X[neck] - np.array([0, 0, -0.026])
        r = np.sqrt((q[:, 0] / 1.0) ** 2 + (q[:, 2] / 1.06) ** 2)
        X[neck, 0] = q[:, 0] / r * 0.090
        X[neck, 2] = -0.026 + q[:, 2] / r * 0.090
        X[neck, 1] = 1.532 - 0.10 * (X[neck, 2] + 0.03)
        return X
    V = M.relax_on(onto, V, F, relax, 0.6)
    faces = {'body': (0, nbody), 'l': (nbody, nbody + 16 * SR), 'r': (nbody + 16 * SR, nbody + 32 * SR)}
    return dict(V=V, F=F, ids=ids, hem=hem, neck=neck, cuffs=cuffs, rings=sleeve_rings, faces=faces, holes=holes)
