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


# ---------------------------------------------------------------- belt unit
BELT_Y = 1.016


def belt_ring(n=44):
    th = np.linspace(0, 360, n, endpoint=False) + 14.0
    y = BELT_Y + .004 * np.cos(np.radians(th))
    P = np.array([tl.ring_point(a, 1.004, .0055) for a in th])
    P[:, 1] = y
    N = np.stack([np.sin(np.radians(th)), 0 * th, np.cos(np.radians(th))], 1)
    # true normals of the oval
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    N = np.cross(T, [0, 1, 0])
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    N *= np.sign(np.sum(N * (P - P.mean(0)), 1, keepdims=True))
    return P, N


def belt_parts(rig):
    out = []
    P, N = belt_ring()
    P2, N2 = np.vstack([P, P[:1]]), np.vstack([N, N[:1]])
    V, F, u, v = ribbon(P2, N2, .046, .0062)
    B = {'hips': .55, 'spine1': .45}
    out.append(hard('belt', V, F, Z.WEB, rig, B, u=u, v=v))
    # front buckle, set to the right of centre: frame, tongue, release bar
    q = tl.ring_point(-11, 1.004, .0055)
    q[1] = BELT_Y + .002
    n = np.array([np.sin(np.radians(-9)), 0, np.cos(np.radians(-9))])
    x = np.cross([0, 1, 0], n)
    pieces = []
    for half, c, r in (((.0290, .0285, .0052), (0, 0, .0088), .0024), ((.0125, .0205, .0040), (-.0040, 0, .0150), .0020), ((.0040, .0205, .0034), (.0185, 0, .0145), .0016)):
        V, F = chamfer_box(half, r, open_back=True)
        pieces.append(hard('b', place(V, q + x * c[0] + n * c[2], x=x, y=(0, 1, 0)), F, Z.PLASTIC, rig, B))
    # side adjusters
    for a in (74, -78):
        p = tl.ring_point(a, 1.004, .0055)
        p[1] = BELT_Y
        nn = np.array([np.sin(np.radians(a)), 0, np.cos(np.radians(a))])
        V, F = chamfer_box((.0110, .0275, .0050), .0020, open_back=True)
        pieces.append(hard('b', place(V, p + nn * .0080, x=np.cross([0, 1, 0], nn), y=(0, 1, 0)), F, Z.PLASTIC, rig, B))
    # lumbar plate: a shallow winged shield that carries the holsters
    o = np.array([(-.056, .010), (-.040, -.022), (-.012, -.031), (.012, -.031), (.040, -.022), (.056, .010), (.046, .030), (.016, .037), (-.016, .037), (-.046, .030)])
    V, F = extrude(o, .0120, .0032)
    V[:, 2] -= 2.4 * V[:, 0] ** 2      # wrap round the back
    zb = tl.ring_point(180, 1.004, .0055)[2]
    pieces.append(hard('b', place(V, (0, BELT_Y + .004, zb - .0030), x=(-1, 0, 0), y=(0, 1, 0)), F, Z.PLASTIC, rig, B))
    V, F = extrude(np.array([(-.020, .000), (0, -.014), (.020, .000), (0, .014)]), .0045, .0014)
    pieces.append(hard('b', place(V, (0, BELT_Y + .006, zb - .0145), x=(-1, 0, 0), y=(0, 1, 0)), F, Z.METAL, rig, B))
    out.append(merged('beltkit', pieces))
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
    h.V = place(h.V, (-.0905, BELT_Y + .010, -.1405), y=y, z=z)
    h.N = M.normals(h.V, h.F)
    h.Q = h.V.copy()
    h.W = _rigid(h.V, rig, {'hips': .55, 'spine1': .45})
    return h


# ---------------------------------------------------------------- courier strap
HUB_T = None


def strap_path(surf, n=60, h=.0012):
    """The strap line lifted on to the finished cloth, starting at the hub on the spine and going up over the right shoulder."""
    Q = ct.STRAP
    # start where the loop crosses x = 0 on the back
    back = Q[:, 2] < -.05
    i = np.argmin(np.where(back, np.abs(Q[:, 0]), 9))
    Q = np.roll(Q, -i, 0)
    if Q[8, 0] > 0:
        Q = np.roll(Q[::-1], 1, 0)
    Q = M.resample(Q, n, closed=True)
    P, N = surf.lift(Q, 0.0)
    # webbing is stiffer than cloth: smooth the ride
    for _ in range(6):
        P = P + .5 * ((np.roll(P, 1, 0) + np.roll(P, -1, 0)) / 2 - P)
        N = N + .5 * ((np.roll(N, 1, 0) + np.roll(N, -1, 0)) / 2 - N)
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    # never below the cloth
    P0, _ = surf.lift(Q, 0.0, exact=True)
    d = np.sum((P0 - P) * N, 1)
    d = np.convolve(np.r_[d[-3:], d, d[:3]], np.ones(7) / 7, 'valid')
    return Q, P + N * (np.maximum(d, 0) + h)[:, None], N


def strap_parts(rig, surf, W2):
    Q, P, N = strap_path(surf)
    W = surf.carry(Q, W2)
    n = len(P)
    # padded, wider section over the shoulder
    y = Q[:, 1]
    pad = M.smoothstep(1.415, 1.455, y)
    P2, N2, W_ = np.vstack([P, P[:1]]), np.vstack([N, N[:1]]), np.vstack([W, W[:1]])
    k = np.r_[1 + .32 * pad, 1 + .32 * pad[0]]
    V, F, u, v = ribbon(P2, N2, .041, .0058, taper=k)
    V += np.repeat(N2 * (np.r_[pad, pad[0]] * .0030)[:, None], 4, 0) * np.tile([0, 1, 1, 0], n + 1)[:, None]
    out = [hard('strap', V, F, Z.WEB, rig, np.repeat(W_, 4, 0), u=u, v=v, pad=np.repeat(np.r_[pad, pad[0]], 4))]
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)

    def seat(i, h):
        return P[i] + N[i] * h, T[i], N[i], W[i]
    # hub between the shoulder blades: a dark diamond plate, square to the spine, with the light set in it
    p, _, nn, w = seat(0, .0058)
    nn = nn + np.array([0, 0, 0])
    nn = np.array([0, nn[1], nn[2]])
    nn /= np.linalg.norm(nn)
    p = p * np.array([0, 1, 1])
    w = w.copy()
    kit = []
    V, F = extrude(np.array([(0, -.052), (.0400, 0), (0, .052), (-.0400, 0)]) * 1.0, .0085, .0030)
    V = place(V, p - nn * .0030, y=(0, 1, 0), z=nn)
    kit.append(hard('k', V, F, Z.PLASTIC, rig, np.tile(w, (len(V), 1))))
    out.append(('hub', p, nn, w))
    V, F = extrude(np.array([(0, -.0300), (.0225, 0), (0, .0300), (-.0225, 0)]), .0042, .0030)
    V = place(V, p + nn * .0053, y=(0, 1, 0), z=nn)
    dia = hard('diamond', V, F, Z.LIGHT, rig, np.tile(w, (len(V), 1)))
    # cam buckle on the chest, ladder lock low on the back
    front = np.nonzero(Q[:, 2] > .06)[0]
    i = front[np.argmin(np.abs(Q[front, 1] - 1.345))]
    p, t, nn, w = seat(i, .0058)
    for half, c, r in (((.0255, .0165, .0050), (0, 0, .0040), .0022), ((.0205, .0070, .0036), (0, .0035, .0105), .0018)):
        V, F = chamfer_box(half, r, open_back=True)
        kit.append(hard('k', place(V, p + t * c[1] + nn * c[2], y=t, z=nn), F, Z.PLASTIC, rig, np.tile(w, (len(V), 1))))
    bk = np.nonzero((Q[:, 2] < -.05) & (Q[:, 0] > .03))[0]
    i = bk[np.argmin(np.abs(Q[bk, 1] - 1.145))]
    p, t, nn, w = seat(i, .0058)
    V, F = chamfer_box((.0250, .0105, .0036), .0018, open_back=True)
    kit.append(hard('k', place(V, p + nn * .0026, y=t, z=nn), F, Z.PLASTIC, rig, np.tile(w, (len(V), 1))))
    out.append(merged('strapkit', kit))
    out.append(dia)
    # paper parcel tag, tied to the strap below the hub, hanging on the left of the back
    i = bk[np.argmin(np.abs(Q[bk, 1] - 1.222))]
    p, t, nn, w = seat(i, .0058)
    out += tag_parts(rig, surf, p, nn, w)
    # slim pouch on the front of the strap, above the left hip
    i = front[np.argmin(np.abs(Q[front, 1] - 1.135))]
    p, t, nn, w = seat(i, .0050)
    out.append(pouch_part(rig, p, t, nn, w))
    return [o for o in out if not isinstance(o, tuple)]


def tag_parts(rig, surf, p, nn, w):
    out = []
    dn = np.array([.10, -1, 0.0])
    top = p + dn / np.linalg.norm(dn) * .030
    q, n1 = surf.lift(top[None] - nn * .006, .0085)
    bot = q[0] + dn / np.linalg.norm(dn) * .088
    b, n2 = surf.lift(bot[None], .0125)
    y = q[0] - b[0]
    y /= np.linalg.norm(y)
    z = n1[0] + n2[0]
    # card with clipped top corners and a slight curl
    o = np.array([(-.0265, -.0440), (.0265, -.0440), (.0265, .0290), (.0150, .0440), (-.0150, .0440), (-.0265, .0290)])
    V, F = extrude(o, .0014, .0004, back=False)
    V[:, 2] += .9 * (V[:, 1] - .044) ** 2 * .55 + .004 * (V[:, 0] / .0265) * (V[:, 1] / .044 - 1) * -.25
    V = place(V, (q[0] + b[0]) / 2, y=y, z=z)
    W = np.tile(w, (len(V), 1))
    n = len(o)
    out.append(hard('tag', V, F, Z.PAPER, rig, W, density=1.9))
    # loop of cord
    c = M.catmull([p + np.array([-.010, .004, 0]) + nn * .003, p + np.array([-.004, -.012, 0]) + nn * .010, q[0] - y * .006 + z / np.linalg.norm(z) * .0035,
                   p + np.array([.012, -.010, 0]) + nn * .011, p + np.array([.012, .006, 0]) + nn * .003], 9)
    V, F = M.sweep(c, z, [(-.0012, -.0012), (.0012, -.0012), (.0012, .0012), (-.0012, .0012)])
    out.append(hard('string', V, F, Z.CORD, rig, np.tile(w, (len(V), 1)), density=.5, isl=(np.arange(len(F)) % 4) // 2))
    return out


def pouch_part(rig, p, t, nn, w):
    y = np.array([0, 1, 0]) + .35 * (t if t[1] > 0 else -t)
    kit = []
    V, F = drop_back(*bevel_box((.044, .058, .0140), .0085, 0), -.2)
    V[:, 2] += -.006 * (V[:, 0] / .044) ** 2 + .003 * (V[:, 1] / .058)
    c = p + nn * .0135
    P0 = Part('p', place(V, c, y=y, z=nn), F, Z.POUCH, np.tile(w, (len(V), 1)), 0)
    P0.N = M.normals(P0.V, P0.F)
    kit.append(P0)
    V, F = chamfer_box((.0465, .0230, .0040), .0024, open_back=True)
    kit.append(hard('p', place(V + np.array([0, .038, .0135]), c, y=y, z=nn), F, Z.POUCH, rig, np.tile(w, (len(V), 1))))
    V, F = chamfer_box((.0085, .0110, .0030), .0014, open_back=True)
    kit.append(hard('p', place(V + np.array([0, .0170, .0190]), c, y=y, z=nn), F, Z.PLASTIC, rig, np.tile(w, (len(V), 1))))
    return merged('pouch', kit)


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
    u = np.linspace(-CINCH[0] - .055, CINCH[0] + .055, 9)
    P, Nn = at(u, np.full(9, CINCH[1]), .0050)
    # pulled straight between its ends
    s = np.linspace(-1, 1, 9)
    Pl = P.copy()
    Pl[:, 1] = P[:, 1].mean()
    c = np.polynomial.polynomial.polyfit(P[:, 0], P[:, 2], 2)
    Pl[:, 2] = np.minimum(np.polynomial.polynomial.polyval(P[:, 0], c) - .0015, P[:, 2] + .001)
    V, F2, uu, vv = ribbon(Pl, Nn, .0165, .0030)
    out = [hard('cinch', V, F2, Z.WEB, rig, np.tile(head, (len(V), 1)), u=uu, v=vv)]
    m = np.array([0.012, Pl[4, 1], np.interp(.012, np.sort(Pl[:, 0]), Pl[np.argsort(Pl[:, 0]), 2])])
    for half, c, r in (((.0120, .0125, .0040), (0, 0, -.0060), .0022), ((.0050, .0060, .0030), (0, .0125, -.0055), .0016)):
        V, F3 = chamfer_box(half, r)
        V, F3 = drop_back(V * np.array([1, 1, 1]), F3)
        kit.append(hard('k', place(V, m + np.array([c[0], c[1], c[2]]), x=(-1, 0, 0), y=(0, 1, 0)), F3, Z.PLASTIC, rig, np.tile(head, (len(V), 1))))
    # cord ends
    for x in (1, -1):
        p, n0 = at(-x * .93, .035, .0030)
        p, n0 = p[0], n0[0]
        a = p
        b = p + np.array([x * .004, -.052, .012])
        cpts = M.catmull([a, (a + b) / 2 + np.array([x * .003, 0, .008]), b], 6)
        V, Fc = M.sweep(cpts, n0, [(-.0014, -.0014), (.0014, -.0014), (.0014, .0014), (-.0014, .0014)])
        nb = {'spine3': .7, 'neck': .3}
        w0, w1 = head, _rigid(np.zeros((1, 3)), rig, nb)[0]
        t = np.repeat(np.linspace(0, 1, 6), 4)[:, None]
        Wc = w0 * (1 - t) + w1 * t
        kit.append(hard('k', V, Fc, Z.CORD, rig, Wc, isl=(np.arange(len(Fc)) % 4) // 2))
        V, Ft = chamfer_box((.0058, .0110, .0050), .0022)
        fz = M.face_normals(V, Ft)[:, 2]
        kit.append(hard('k', place(V, b + np.array([0, .002, 0]), x=(1, 0, 0), y=(-x * .08, 1, -.2)), Ft, Z.PLASTIC, rig, np.tile(w1, (len(V), 1)), isl=(fz < -1e-9).astype(int)))
    out.append(merged('hoodkit', kit))
    return out
