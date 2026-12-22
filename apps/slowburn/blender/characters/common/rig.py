"""The shared 22-bone rig, clip playback and linear blend skinning, in plain numpy.

Everything here works in RUNTIME space (metres, +Y up, facing +Z, the character's left is +X) so a pose looks here
exactly as it will in the game. Use `to_blender` / `to_runtime` at the border with Blender (Z up, facing -Y).

    rig  = Rig.load()                              # 22 core bones from content/rig.json
    rig  = rig.extended(chains, parent='hips')     # plus coat chains, see add_chains
    clip = Clips().pose('Sprint_Loop', t=0.2)      # (hips position, 22 parent-relative quaternions)
    wp, wq = rig.fk(*clip)                         # world transform per bone
    P2 = rig.skin(P, W, wp, wq)                    # W is a dense (verts, bones) weight matrix
    P  = rig.unskin(P2, W, wp, wq)                 # exact inverse: posed shape -> bind pose
"""
import json
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
ANIM = os.path.join(APP, 'public', 'assets', 'anim')
CHARS = os.path.join(APP, 'public', 'assets', 'characters')


def to_blender(p):
    """(x, y, z) runtime -> (x, -z, y) Blender. Works for points and directions."""
    p = np.asarray(p, float)
    return np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)


def to_runtime(p):
    """(x, y, z) Blender -> (x, z, -y) runtime."""
    p = np.asarray(p, float)
    return np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)


# ---------------------------------------------------------------- quaternions, xyzw
def qmul(a, b):
    ax, ay, az, aw = np.moveaxis(np.asarray(a, float), -1, 0)
    bx, by, bz, bw = np.moveaxis(np.asarray(b, float), -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)


def qrot(q, v):
    q = np.asarray(q, float)
    v = np.asarray(v, float)
    u, w = q[..., :3], q[..., 3:]
    t = 2 * np.cross(u, v)
    return v + w * t + np.cross(u, t)


def qinv(q):
    return np.asarray(q, float) * np.array([-1, -1, -1, 1.0])


def qaxis(axis, deg):
    """Rotation of `deg` degrees about `axis`."""
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    h = np.radians(deg) / 2
    return np.append(a * np.sin(h), np.cos(h))


def qmat(q):
    """(..., 4) quaternions -> (..., 3, 3) matrices."""
    x, y, z, w = np.moveaxis(np.asarray(q, float), -1, 0)
    m = np.empty(np.shape(x) + (3, 3))
    m[..., 0, 0] = 1 - 2 * (y * y + z * z); m[..., 0, 1] = 2 * (x * y - z * w); m[..., 0, 2] = 2 * (x * z + y * w)
    m[..., 1, 0] = 2 * (x * y + z * w); m[..., 1, 1] = 1 - 2 * (x * x + z * z); m[..., 1, 2] = 2 * (y * z - x * w)
    m[..., 2, 0] = 2 * (x * z - y * w); m[..., 2, 1] = 2 * (y * z + x * w); m[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return m


def qbetween(a, b):
    """Shortest rotation that turns direction a into direction b."""
    a = np.asarray(a, float) / np.linalg.norm(a)
    b = np.asarray(b, float) / np.linalg.norm(b)
    c, d = np.cross(a, b), float(np.dot(a, b))
    if d < -0.999999:
        o = np.cross(a, [1, 0, 0] if abs(a[0]) < 0.9 else [0, 1, 0])
        return np.append(o / np.linalg.norm(o), 0.0)
    q = np.append(c, 1 + d)
    return q / np.linalg.norm(q)


class Rig:
    """Translation-only bind pose: bone axes are model axes, so the skinning matrix is T(p) R(q) T(-head)."""

    def __init__(self, names, parent, head, tips=None, chains=None, core=22):
        self.names = list(names)
        self.parent = list(parent)
        self.head = np.asarray(head, float)
        self.tips = tips or {}
        self.chains = chains or []
        self.core = core
        self.index = {n: i for i, n in enumerate(self.names)}

    @classmethod
    def load(cls, path=None):
        r = json.load(open(path or os.path.join(APP, 'content', 'rig.json')))
        return cls([b['name'] for b in r['bones']], [b['parent'] for b in r['bones']], [b['head'] for b in r['bones']], r.get('tips'))

    def __len__(self):
        return len(self.names)

    def extended(self, chains, parent='hips'):
        """chains: {name: [(x, y, z), ...]} joint positions from the root down. Bones are called name1, name2, ..."""
        names, par, head = self.names[:], self.parent[:], [h for h in self.head]
        out = [c[:] for c in self.chains]
        for name, pts in chains.items():
            p, c = names.index(parent), []
            for k, h in enumerate(pts):
                names.append(f'{name}{k + 1}')
                par.append(p)
                head.append(np.asarray(h, float))
                p = len(names) - 1
                c.append(names[-1])
            out.append(c)
        return Rig(names, par, np.array(head), self.tips, out, self.core)

    def extras_json(self):
        """The runtime side-car file described in SPEC section 3."""
        return {'extraBones': [{'name': self.names[i], 'parent': self.names[self.parent[i]], 'head': [round(float(v), 5) for v in self.head[i]]}
                               for i in range(self.core, len(self))], 'chains': self.chains}

    # ---- posing
    def rest(self):
        q = np.zeros((len(self), 4))
        q[:, 3] = 1
        return self.head[0].copy(), q

    def fk(self, hips, local):
        """hips position + parent-relative rotations (core bones only is fine: extras then follow rigidly)."""
        n = len(self)
        q = np.zeros((n, 4))
        q[:, 3] = 1
        q[:len(local)] = local
        wp, wq = np.zeros((n, 3)), np.zeros((n, 4))
        for i in range(n):
            p = self.parent[i]
            if p < 0:
                wp[i], wq[i] = hips, q[i]
            else:
                wq[i] = qmul(wq[p], q[i])
                wp[i] = wp[p] + qrot(wq[p], self.head[i] - self.head[p])
        wq /= np.linalg.norm(wq, axis=1, keepdims=True)
        return wp, wq

    def matrices(self, wp, wq):
        """(bones, 3, 4) skinning matrices."""
        R = qmat(wq)
        t = wp - np.einsum('bij,bj->bi', R, self.head)
        return np.concatenate([R, t[:, :, None]], 2)

    def skin(self, P, W, wp, wq):
        M = np.einsum('vb,bij->vij', W, self.matrices(wp, wq))
        return np.einsum('vij,vj->vi', M[:, :, :3], P) + M[:, :, 3]

    def skin_dirs(self, N, W, wp, wq):
        M = np.einsum('vb,bij->vij', W, qmat(wq))
        n = np.einsum('vij,vj->vi', M, N)
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)

    def unskin(self, P, W, wp, wq):
        """Bind-pose positions that `skin` would send to P. This is how a shape simulated in a natural pose gets into the T-pose."""
        M = np.einsum('vb,bij->vij', W, self.matrices(wp, wq))
        return np.linalg.solve(M[:, :, :3], (P - M[:, :, 3])[:, :, None])[:, :, 0]


class Clips:
    """The baked clip bank (public/assets/anim/clips.*)."""

    def __init__(self, folder=ANIM):
        self.info = json.load(open(os.path.join(folder, 'clips.json')))
        self.blob = open(os.path.join(folder, 'clips.bin'), 'rb').read()
        self.by_name = {c['name']: c for c in self.info['clips']}

    def names(self):
        return list(self.by_name)

    def frame(self, name, f):
        c = self.by_name[name]
        n = c['frames']
        f = int(np.clip(f if f >= 0 else n + f, 0, n - 1))
        hips = np.frombuffer(self.blob, '<f4', 3, c['off'] + f * 12).astype(float)
        q = np.frombuffer(self.blob, '<i2', 88, c['off'] + n * 12 + f * 176).astype(float).reshape(22, 4) / 32767
        return hips, q / np.linalg.norm(q, axis=1, keepdims=True)

    def pose(self, name, t=None, u=None):
        """At t seconds, or at fraction u of the clip."""
        c = self.by_name[name]
        return self.frame(name, round((c['frames'] - 1) * u) if u is not None else round((t or 0) * c['fps']))


def blend(a, b, t):
    """Blend two (hips, local rotations) poses."""
    qa, qb = a[1], np.where(np.sum(a[1] * b[1], 1, keepdims=True) < 0, -b[1], b[1])
    q = qa * (1 - t) + qb * t
    return a[0] * (1 - t) + b[0] * t, q / np.linalg.norm(q, axis=1, keepdims=True)


def stream(rig, wp, wq, wind=(0, 0, 0), gravity=1.0, stiff=0.35, curl=0.0, legs=True, spread=0.0):
    """Quasi-static coat for still tests: turns every chain towards gravity plus `wind` (world direction, 1 = as strong as
    gravity) while keeping some of its cut, then pushes it out of the legs. Returns new (wp, wq)."""
    wp, wq = wp.copy(), wq.copy()
    g = np.array([0, -gravity, 0.0]) + np.asarray(wind, float)
    hq = wq[0]
    caps = []
    if legs:
        for s in 'lr':
            a, b, c = (wp[rig.index[n + s]] for n in ('thigh_', 'calf_', 'foot_'))
            caps += [(a, b, .098, .070), (b, c, .075, .062)]
    for ch in rig.chains:
        ids = [rig.index[n] for n in ch]
        rest = [rig.head[i] for i in ids]
        last = rest[-1] + (rest[-1] - rest[-2]) * .85
        pts = rest + [last]
        wp[ids[0]] = wp[0] + qrot(hq, rest[0] - rig.head[0])
        cen = qrot(hq, np.array([rest[0][0], 0, rest[0][2]]) - np.array([0, 0, rig.head[0][2]]))
        out = cen / max(np.linalg.norm(cen), 1e-6)
        p = wp[ids[0]]
        for k, i in enumerate(ids):
            d0 = pts[k + 1] - pts[k]
            L = np.linalg.norm(d0)
            dr = qrot(hq, d0 / L)
            w = stiff * (1 - .25 * k)
            d = dr * w + g / max(np.linalg.norm(g), 1e-6) * (1 - w) + out * spread
            if curl:
                d = d + np.array([0, 1.0, 0]) * curl * k * .5
            d /= np.linalg.norm(d)
            q = p + d * L
            for _ in range(3):
                for a, b, ra, rb in caps:
                    ab = b - a
                    t = np.clip(np.dot(q - a, ab) / np.dot(ab, ab), 0, 1)
                    e = q - (a + t * ab)
                    r = ra + (rb - ra) * t
                    n = np.linalg.norm(e)
                    if n < r:
                        # leave on the chain's own side of the leg
                        side = e / max(n, 1e-6) + out * .6
                        q = a + t * ab + side / np.linalg.norm(side) * r
                d = q - p
                q = p + d / np.linalg.norm(d) * L
            dw = (q - p) / L
            wq[i] = qmul(qbetween(dr, dw), hq)
            wp[i] = p
            p = q
    return wp, wq
