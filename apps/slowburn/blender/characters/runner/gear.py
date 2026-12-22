"""Harness and courier kit. Hard pieces are chamfered boxes and extrusions with area-weighted normals; webbing follows the
simulated coat through `Surface.lift`, so it always lies on the cloth it was simulated squeezing."""
import numpy as np

from common import mesh as M
from common.part import Part, chamfer_box, bevel_box, drop_back, place, merged
from . import body as bd, coat as ct, tails as tl
from .zones import Z


def _rigid(V, rig, bones):
    """bones: name or {name: weight}"""
    W = np.zeros((len(V), len(rig)))
    for b, w in (bones.items() if isinstance(bones, dict) else [(bones, 1.0)]):
        W[:, rig.index[b]] = w
    return W


def hard(name, V, F, zone, rig, bones, density=1.0, isl=0, **tag):
    return Part(name, V, F, zone, _rigid(V, rig, bones) if not isinstance(bones, np.ndarray) else bones, isl, N=M.normals(V, F), density=density, tag=tag)


def extrude(outline, depth, chamfer=.002, back=False):
    """Flat plate from a 2D outline (counter-clockwise, x right, y up), facing +z, chamfered front edge. z runs 0..depth."""
    P = np.asarray(outline, float)
    n = len(P)
    c = P.mean(0)
    # inset by the chamfer along the corner bisectors
    a, b = np.roll(P, 1, 0), np.roll(P, -1, 0)
    e0, e1 = P - a, b - P
    n0 = np.stack([e0[:, 1], -e0[:, 0]], 1) / np.linalg.norm(e0, axis=1, keepdims=True)
    n1 = np.stack([e1[:, 1], -e1[:, 0]], 1) / np.linalg.norm(e1, axis=1, keepdims=True)
    m = n0 + n1
    m /= np.maximum(np.sum(m * n0, 1, keepdims=True), .3)
    In = P - m * chamfer
    V = np.concatenate([np.c_[P, np.zeros(n)], np.c_[P, np.full(n, depth - chamfer)], np.c_[In, np.full(n, depth)]])
    F = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [[n + i, n + (i + 1) % n, 2 * n + (i + 1) % n, 2 * n + i] for i in range(n)]
    F = np.concatenate([np.array(F), M.fan([2 * n + i for i in range(n)])])
    if back:
        F = np.concatenate([F, M.fan(list(range(n))[::-1])])
    return V, F


def ribbon(P, N, width, thick, taper=None, closed=False, bevel=.0022):
    """Webbing: flat band with bevelled edges along P with surface normals N. taper: per-point width multiplier."""
    sec = [(-.5, 0), (-.5 + bevel / width, 1), (.5 - bevel / width, 1), (.5, 0)]
    T, S, U = M.frames(P, N, closed)
    k = np.ones(len(P)) if taper is None else np.asarray(taper)
    V = np.stack([P + S * (a * width * k)[:, None] + U * (h * thick) for a, h in sec], 1).reshape(-1, 3)
    F = M.grid(len(P), len(sec), closed_u=closed)
    fn = M.face_normals(V, F)
    if np.sum(fn * np.repeat(U[:len(F) // (len(sec) - 1)], len(sec) - 1, 0)) < 0:
        F = M.flip(F)
    u = np.tile([0, .06, .94, 1], len(P))
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    return V, F, u, np.repeat(d, len(sec))


# ---------------------------------------------------------------- waist casing and hip harness
BELT_Y = 1.016


def _oval(th, y, lift):
    P = np.array([tl.ring_point(a, max(h, .43), lift) for a, h in zip(th, y)])
    P[:, 1] = y
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T[:, 1] = 0
    N = np.cross(T, [0, 1, 0])
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    N *= np.sign(np.sum(N * (P - P.mean(0)), 1, keepdims=True))
    return P, N


def waist_parts(rig, surf):
    """No belt: the coat is drawn in by a cord casing of its own cloth, and a thin webbing harness slung over the hips
    carries two holsters behind."""
    out, kit = [], []
    B = {'hips': .55, 'spine1': .45}
    n = 36
    th = np.linspace(0, 360, n, endpoint=False) + 176.0
    P, N = _oval(th, np.full(n, 1.0045), .0)
    P2, N2 = np.vstack([P, P[:1]]), np.vstack([N, N[:1]])
    # a flat casing whose top edge dives into the coat above and whose lower edge sits on the sails
    sec = np.array([(-.0205, .0030), (-.0165, .0072), (.0150, .0066), (.0225, -.0070)])
    V = np.stack([P2 + np.array([0, 1.0, 0]) * a + N2 * h for a, h in sec], 1).reshape(-1, 3)
    F = M.grid(n + 1, 4)
    if np.sum(M.face_normals(V, F) * np.repeat(N2[:-1], 3, 0)) < 0:
        F = M.flip(F)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P2, axis=0), axis=1))]
    out.append(hard('waist', V, F, Z.WAIST, rig, B, u=np.tile([0, .1, .85, 1], n + 1), v=np.repeat(d, 4)))
    # the harness dips from the small of the back towards the front
    a = np.radians(th)
    y = .9905 - .0185 * np.cos(a) - .004 * np.cos(2 * a)
    P, N = _oval(th, y, 0)
    P3, _ = _oval(th, np.minimum(y, 1.004), .0088)
    P = P3
    P[:, 1] = y
    P2, N2 = np.vstack([P, P[:1]]), np.vstack([N, N[:1]])
    V, F, u, v = ribbon(P2, N2, .0230, .0026)
    out.append(hard('hipweb', V, F, Z.WEB, rig, {'hips': .8, 'spine1': .2}, u=u, v=v, density=.85))
    # flat magnetic clip at the left hip bone, load bars at the sides
    for ang, half in ((41, (.0170, .0135, .0036)), (96, (.0060, .0150, .0034)), (-52, (.0060, .0150, .0034)), (-104, (.0060, .0150, .0034))):
        i = np.argmin(np.abs((th - ang + 180) % 360 - 180))
        V, F = chamfer_box(half, .0018, open_back=True)
        kit.append(hard('b', place(V, P[i] + N[i] * .0050, x=P[(i + 1) % n] - P[i - 1], y=(0, 1, 0)), F, Z.PLASTIC, rig, B))
    # lumbar plate: a small winged shield both holsters bolt to
    o = np.array([(-.044, .008), (-.030, -.020), (-.010, -.027), (.010, -.027), (.030, -.020), (.044, .008), (.034, .025), (.012, .031), (-.012, .031), (-.034, .025)])
    V, F = extrude(o, .0100, .0028)
    V[:, 2] -= 2.4 * V[:, 0] ** 2
    zb = tl.ring_point(180, 1.004, .0080)[2]
    kit.append(hard('b', place(V, (0, BELT_Y + .002, zb - .0045), x=(-1, 0, 0), y=(0, 1, 0)), F, Z.PLASTIC, rig, B))
    V, F = extrude(np.array([(-.0150, 0), (0, -.0190), (.0150, 0), (0, .0190)]), .0036, .0012)
    kit.append(hard('b', place(V, (0, BELT_Y + .003, zb - .0140), x=(-1, 0, 0), y=(0, 1, 0)), F, Z.METAL, rig, B))
    # two risers tie the harness to the pack
    from .pack import HY, world
    for x in (1, -1):
        top = world(np.array([[-x * .060, -HY + .012, .008]]))[0]
        ys = np.linspace(1.040, 1.128, 5)
        xs = np.interp(ys, [1.040, 1.14], [.030, .058]) * x
        Q = ct.ray(np.c_[xs, ys, np.full(5, -.45)], (0, 0, 1))
        P, N = surf.lift(Q, .0045)
        P = np.vstack([[(x * .026, BELT_Y + .012, zb - .0060)], P, [top]])
        N = np.vstack([[(0, 0, -1.0)], N, [(0, 0, -1.0)]])
        for _ in range(3):
            P[1:-1] += .5 * ((P[:-2] + P[2:]) / 2 - P[1:-1])
        w = np.linspace(0, 1, len(P))[:, None]
        w0, w1 = np.zeros((1, len(rig))), np.zeros((1, len(rig)))
        w0[0, rig.index['hips']], w0[0, rig.index['spine1']] = .55, .45
        w1[0, rig.index['spine3']], w1[0, rig.index['spine2']] = .72, .28
        V, F, u, v = ribbon(P, N, .0190, .0024)
        out.append(hard(f'riser{"l" if x > 0 else "r"}', V, F, Z.WEB, rig, np.repeat(w0 * (1 - w) + w1 * w, 4, 0), u=u, v=v, density=.8))
    out.append(merged('hipkit', kit))
    return out


HOLSTER_ANGLE = 27


def holster_part(rig):
    """The right one (x < 0): a slim moulded shell lying across the small of the back, mouth up and out, muzzle to the spine."""
    # local frame: +y towards the mouth, +x across the shell, +z out from the back
    ys = np.array([-.082, -.074, -.030, .030, .066, .072])
    wx = np.array([.0190, .0235, .0285, .0330, .0360, .0360])
    wz = np.array([.0110, .0140, .0155, .0170, .0180, .0180])
    ox = np.array([.0060, .0050, .0020, .0000, .0000, .0000])
    r = np.array([.30, .30, .32, .32, .32, .32])
    ring = []
    for y, a, b, o, c in zip(ys, wx, wz, ox, r):
        k = b * c * 1.6
        pts = [(a, -b + k), (a, b - k), (a - k, b), (-a + k, b), (-a, b - k), (-a, -b + k), (-a + k, -b), (a - k, -b)]
        ring.append([(p + o, y + (.010 * (-p / a) if y > .06 else 0), z) for p, z in pts])
    # mouth: thickness, then down inside
    for t, dy in ((.0032, .0005), (.0036, -.050)):
        ring.append([(x * (1 - t / .036), y + dy, z * (1 - t / .018)) for x, y, z in ring[5]])
    R = np.array(ring)
    m = 8
    V = R.reshape(-1, 3)
    F = M.grid(len(R), m, closed_v=True)
    F = np.concatenate([F, M.fan(list(range(m))), M.fan([(len(R) - 1) * m + q for q in range(m)])])
    # orientation by hand: outside shell outwards, inside inwards
    c = np.array([.002, 0, 0])
    fn = M.face_normals(V, F)
    ctr = V[np.where(F < 0, F[:, :1], F)].mean(1)
    want = np.where((np.arange(len(F)) < 5 * m)[:, None], (ctr - c) * np.array([1, 0, 1]), 0)
    want[5 * m:6 * m] = [0, 1, 0]
    want[6 * m:7 * m] = -(ctr[6 * m:7 * m] - c) * np.array([1, 0, 1])
    k0 = 7 * m
    nb = len(M.fan(list(range(m))))
    want[k0:k0 + nb] = [0, -1, 0]
    want[k0 + nb:] = [0, 1, 0]
    bad = np.sum(fn * want, 1) < 0
    F[bad] = M.flip(F[bad])
    k = np.arange(len(F))
    isl = np.where((k < 5 * m) | ((k >= k0) & (k < k0 + nb)), 0, 1)
    keep = ~((k < 5 * m) & (k % m == 6))
    N = M.normals(V, F)
    F, isl = F[keep], isl[keep]
    pieces = [Part('h', V, F, Z.PLASTIC, np.zeros((len(V), len(rig))), isl, N=N, tag={'v': (V[:, 1] + .082) / .154})]
    # retention strap across the shell, thumb-break tab, and a spine rib
    for half, cc in (((.0375, .0075, .0010), (0, .036, .0180)), ((.0060, .0130, .0028), (-.0365, .062, .0050)), ((.0035, .046, .0022), (.012, -.020, .0162))):
        Vb, Fb = chamfer_box(half, .0014, open_back=True)
        z = Z.WEB if half[0] > .03 else Z.PLASTIC
        pieces.append(Part('h', Vb + np.array(cc), Fb, z, np.zeros((len(Vb), len(rig))), N=M.normals(Vb, Fb)))
    h = merged('holster_r', pieces)
    a = np.radians(90 - HOLSTER_ANGLE)
    y = np.array([-np.sin(a), np.cos(a), 0.0])
    z = np.array([-.42, 0, -1.0])            # follow the curve of the back
    z /= np.linalg.norm(z)
    y = y - y @ z * z
    h.V = place(h.V, (-.0890, BELT_Y + .010, -.1375), y=y, z=z)
    h.N = M.normals(h.V, h.F)
    h.Q = h.V.copy()
    h.W = _rigid(h.V, rig, {'hips': .55, 'spine1': .45})
    return h


# ---------------------------------------------------------------- hood hardware
def hood_kit(rig, sim):
    """Volume adjuster at the back of the hood and two cord ends at the chin."""
    X, U, W = sim['X'], sim['S'] @ sim['U'], sim['S'] @ sim['W']
    F = sim['Fh']
    Xs = M.smooth(X, F, 10, .5)
    N = M.normals(Xs, F)
    from scipy.spatial import cKDTree
    tree = cKDTree(np.c_[U * 1.0, W])

    def at(u, v, h):
        _, i = tree.query(np.c_[np.atleast_1d(u), np.atleast_1d(v)], k=4)
        return (Xs[i].mean(1) + N[i].mean(1) * h), N[i].mean(1)
    head = _rigid(np.zeros((1, 3)), rig, 'head')[0]
    kit = []
    from .hood import CINCH
    one = lambda V: np.tile(head, (len(V), 1))
    # drawcord across the back between the two seams, gathered by a barrel toggle that sits against the right-hand one.
    # (Centred, with an eyelet either side, it looks like a face.)
    n = 11
    u = np.linspace(-CINCH[0] - .012, CINCH[0] + .012, n)
    P, Nn = at(u, np.full(n, CINCH[1]), .0030)
    sag = 1 - (u / u[-1]) ** 2
    P[:, 1] = P[:, 1].mean() - .0065 * sag + .0035 * (u / u[-1])
    c = np.polynomial.polynomial.polyfit(P[:, 0], P[:, 2], 2)
    P[:, 2] = np.minimum(np.polynomial.polynomial.polyval(P[:, 0], c) - .0008, P[:, 2] + .001)
    P[0] -= Nn[0] * .0065
    P[-1] -= Nn[-1] * .0065                                 # both ends dive into the seams
    V, Fc, _, _ = ribbon(P, Nn, .0042, .0036, bevel=.0013)
    kit.append(hard('k', V, Fc, Z.CORD, rig, one(V)))
    i = int(np.argmin(np.abs(P[:, 0] + .0215)))              # as seen from behind: right of the middle
    nn = Nn[i] * np.array([.6, .3, 1])
    m = P[i] + nn / np.linalg.norm(nn) * .0050 + np.array([0, -.003, 0])
    ax = dict(y=(.10, 1, 0), z=nn)
    for half, o, r in (((.0080, .0120, .0066), (0, 0, 0), .0032), ((.0056, .0028, .0048), (0, .0138, 0), .0013)):
        V, F3 = chamfer_box(half, r, open_back=True)
        kit.append(hard('k', place(V + np.array(o), m, **ax), F3, Z.PLASTIC, rig, one(V)))
    for x, L in ((1, .050), (-1, .041)):
        q = M.catmull([m + np.array([x * .0028, -.009, 0]), m + np.array([x * .0050 - .002, -.009 - L * .5, -.0045]), m + np.array([x * .0030 - .006, -.009 - L, -.0030])], 5)
        V, Fc, _, _ = ribbon(q, (0, 0, -1.0), .0034, .0030, bevel=.0011)
        kit.append(hard('k', V, Fc, Z.CORD, rig, one(V)))
        V, F3 = chamfer_box((.0032, .0070, .0034), .0012, open_back=True)
        kit.append(hard('k', place(V, q[-1], x=(-1, 0, 0), y=(0, 1, 0)), F3, Z.PLASTIC, rig, one(V)))
    out = []
    # cord ends
    for x in (1, -1):
        p, n0 = at(-x * .93, .035, .0030)
        p, n0 = p[0], n0[0]
        a = p
        b = p + np.array([x * .004, -.052, .012])
        cpts = M.catmull([a, (a + b) / 2 + np.array([x * .003, 0, .008]), b], 6)
        V, Fc = M.sweep(cpts, n0, [(-.0015, -.0011), (.0015, -.0011), (0, .0017)])
        nb = {'spine3': .7, 'neck': .3}
        w0, w1 = head, _rigid(np.zeros((1, 3)), rig, nb)[0]
        t = np.repeat(np.linspace(0, 1, 6), 3)[:, None]
        Wc = w0 * (1 - t) + w1 * t
        kit.append(hard('k', V, Fc, Z.CORD, rig, Wc, isl=(np.arange(len(Fc)) % 3) // 2))
        V, Ft = chamfer_box((.0058, .0110, .0050), .0022)
        fz = M.face_normals(V, Ft)[:, 2]
        kit.append(hard('k', place(V, b + np.array([0, .002, 0]), x=(1, 0, 0), y=(-x * .08, 1, -.2)), Ft, Z.PLASTIC, rig, np.tile(w1, (len(V), 1)), isl=(fz < -1e-9).astype(int)))
    out.append(merged('hoodkit', kit))
    return out
