"""The courier pack: a slim hard shell worn high on the back. The player looks at it all game.

The lid is cut like a stone: four big shallow planes fall away from a raised diamond, so key, rim and neon each find their
own facet. Graphite tray and corner guards, a groove of light down each side, two compression straps, the parcel tag.

Everything is built in pack space (x right and y up as read from behind, z out from the back, metres) and placed on the coat."""
import numpy as np

from common import mesh as M
from common.part import Part, chamfer_box, merged, place
from . import coat as ct
from .gear import extrude, hard, ribbon
from .zones import Z

HX, HY = ct.PACK['half']
RC = .050                                   # corner radius
SEG = 4                                     # segments per corner
DIA = (.047, .060)                          # raised diamond, half width and height
CRY = (.0300, .0385)                        # the light in it
STRAP_Y = (.092, -.092)
# (inset, height): tray, groove, lid wall, bevel; facets start after the last row
TRAY = [(.0120, .0000), (.0030, .0040), (.0000, .0120), (.0000, .0360), (.0036, .0378)]
GROOVE = [(.0036, .0378), (.0036, .0424)]
LID = [(.0036, .0424), (-.0008, .0440), (.0000, .0640), (.0050, .0760), (.0150, .0812), (.0230, .0826)]
RIDGE = .0056                               # how much higher the middle of each side is than the corners
TOP_Z = .0995


def outline(inset):
    """Rounded square as 4 * (SEG + 1) + 4 points, clockwise from the top middle, as seen from behind."""
    hx, hy, r = HX - inset, HY - inset, max(RC - inset, .004)
    pts = [(0, hy)]
    for cx, cy, a0, mid in ((hx - r, hy - r, 90, (hx, 0)), (hx - r, -hy + r, 0, (0, -hy)), (-hx + r, -hy + r, -90, (-hx, 0)), (-hx + r, hy - r, 180, None)):
        for k in range(SEG + 1):
            a = np.radians(a0 - 90 * k / SEG)
            pts.append((cx + r * np.cos(a), cy + r * np.sin(a)))
        if mid:
            pts.append(mid)
    return np.array(pts)


N = len(outline(0))
Q4 = N // 4                                  # points per quadrant
MID = [0, Q4, 2 * Q4, 3 * Q4]                # indices of the side middles


def _ridge(k):
    """1 at the side middles, 0 at the corners."""
    d = min(k % Q4, Q4 - k % Q4) / (Q4 / 2)
    return 1 - d


def world(P):
    p = ct.PACK
    return p['o'] + P[:, :1] * p['right'] + P[:, 1:2] * p['up'] + P[:, 2:3] * p['n']


def world_dir(d):
    p = ct.PACK
    return np.asarray(d, float) @ np.stack([p['right'], p['up'], p['n']])


def lid_height(x, y):
    """Height of the finished lid under a point (for straps and buckles)."""
    x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
    out = np.empty(len(x))
    fr = outline(LID[-1][0])
    zf = np.array([LID[-1][1] + RIDGE * (_ridge(k) - .5) for k in range(N)])
    for i, (a, b) in enumerate(zip(np.abs(x), np.abs(y))):
        # where along its profile is this point: walk the insets of the rounded square
        def inside(ins):
            hx, hy, r = HX - ins, HY - ins, max(RC - ins, .004)
            q = np.array([a - hx + r, b - hy + r])
            return np.linalg.norm(np.maximum(q, 0)) + min(q.max(), 0) - r
        if inside(LID[-1][0]) >= 0:
            ins = np.array([l[0] for l in LID[2:]])
            h = np.array([l[1] for l in LID[2:]])
            v = np.array([inside(t) for t in ins])
            out[i] = np.interp(0, v, h) if v.max() > 0 else h[-1]
            if v[0] > 0:
                out[i] = h[0]
        else:
            # facet plane of this quadrant: through the two diamond vertices and the corner of the frame
            A, B, C = np.array([DIA[0], 0, TOP_Z]), np.array([0, DIA[1], TOP_Z]), np.array([*fr[1 + SEG // 2 + 0][:2], zf[1 + SEG // 2]])
            C = np.array([abs(C[0]), abs(C[1]), C[2]])
            n = np.cross(B - A, C - A)
            z = A[2] - (n[0] * (a - A[0]) + n[1] * (b - A[1])) / n[2]
            out[i] = min(z, TOP_Z)
    return out


def parts(rig, surf):
    W1 = np.zeros(len(rig))
    W1[rig.index['spine3']], W1[rig.index['spine2']] = .72, .28
    wt = lambda n: np.tile(W1, (n, 1))
    out = []

    def add(name, P, F, zone, density=1.0, isl=0, uv0=None, N_=None, **tag):
        V = world(P)
        p = Part(name, V, F, zone, wt(len(V)), isl, N=M.normals(V, np.asarray(F)) if N_ is None else N_, density=density, tag=tag)
        if uv0 is not None:
            p.uv0 = uv0
        out.append(p)
        return p

    # ---- tray and groove: one closed band, cut at the bottom middle so it unrolls to a strip
    rows = TRAY + GROOVE[1:]
    ring = np.r_[np.arange(2 * Q4, N), np.arange(0, 2 * Q4 + 1)]       # from bottom middle round to bottom middle
    m = len(ring)
    P = np.array([[(*outline(d)[k], h) for d, h in rows] for k in ring])
    Pf = P.reshape(-1, 3)
    F = M.grid(m, len(rows))
    fn = M.face_normals(Pf, F)
    c = Pf[F].mean(1)
    if np.sum(fn[:, :2] * c[:, :2]) < 0:
        F = M.flip(F)
    per = np.r_[0, np.cumsum(np.linalg.norm(np.diff(outline(0)[ring], axis=0), axis=1))]
    L = np.r_[0, np.cumsum([np.hypot(rows[i + 1][0] - rows[i][0], rows[i + 1][1] - rows[i][1]) for i in range(len(rows) - 1)])]
    uv = np.stack([np.repeat(per, len(rows)), -np.tile(L, m)], 1)
    j = np.tile(np.arange(len(rows) - 1), m - 1)
    # weld normals across the cut
    Nn = M.normals(world(Pf), F)
    Nn[:len(rows)] = Nn[-len(rows):] = (lambda a: a / np.linalg.norm(a, axis=1, keepdims=True))(Nn[:len(rows)] + Nn[-len(rows):])
    add('pack_tray', Pf, F, np.where(j == len(rows) - 2, Z.EDGE, Z.PACKG), .85, 0, (F, np.arange(len(Pf)), uv), Nn, s=np.repeat(per / per[-1], len(rows)), v=np.tile(np.linspace(0, 1, len(rows)), m))

    # ---- lid: four quadrants with their own normals, so the facets meet in crisp lines, unwrapped as one flat piece
    Vs, Fs, UVs, off = [], [], [], 0
    lr = LID
    ln = np.r_[0, np.cumsum([np.hypot(lr[i + 1][0] - lr[i][0], lr[i + 1][1] - lr[i][1]) for i in range(len(lr) - 1)])]
    grow = ln[-1] - ln                                     # flat distance outside the frame line
    dv = np.array([(0, DIA[1]), (DIA[0], 0), (0, -DIA[1]), (-DIA[0], 0)])
    nr = len(lr)
    for q in range(4):
        ks = [(q * Q4 + i) % N for i in range(Q4 + 1)]
        g, u2 = [], []
        for i, k in enumerate(ks):
            col, cu = [], []
            for r, (d, h) in enumerate(lr):
                e = max(0.0, (r - 2) / (nr - 3))
                col.append((*outline(d)[k], h + RIDGE * (_ridge(k) - .5) * e))
                # unfolded outline: same shape pushed out by the length of the wall
                o = outline(LID[-1][0])[k]
                n = outline(LID[-1][0] - .01)[k] - o
                cu.append(o + n / .01 * grow[r])
            t = i / Q4
            a = dv[q] * (1 - t) + dv[(q + 1) % 4] * t
            col.append((*a, TOP_Z))
            cu.append(a)
            g.append(col)
            u2.append(cu)
        G = np.array(g)
        nn = G.shape[1]
        Vs.append(G.reshape(-1, 3))
        UVs.append(np.array(u2).reshape(-1, 2))
        f = M.grid(Q4 + 1, nn)
        Fs.append(f + off)
        off += (Q4 + 1) * nn
    P, F, uv = np.concatenate(Vs), np.concatenate(Fs), np.concatenate(UVs)
    fn = M.face_normals(P, F)
    if fn[:, 2].sum() < 0:
        F = M.flip(F)
    uv = uv * np.array([1, -1])                            # v grows downwards
    lid = add('pack_lid', P, F, Z.PACKW, 1.18, 0, (F, np.arange(len(P)), uv))
    # share wall normals between quadrants (only the facets are meant to break)
    nn = nr + 1
    Nn = lid.N.copy()
    for q in range(4):
        a = q * (Q4 + 1) * nn + Q4 * nn
        b = ((q + 1) % 4) * (Q4 + 1) * nn
        for r in range(nr - 2):
            v = Nn[a + r] + Nn[b + r]
            Nn[a + r] = Nn[b + r] = v / np.linalg.norm(v)
    lid.N = Nn

    # ---- bezel and crystal
    kit = []
    ring = lambda k, z: [(0, DIA[1] * k, z), (DIA[0] * k, 0, z), (0, -DIA[1] * k, z), (-DIA[0] * k, 0, z)]
    cr = lambda k, z: [(0, CRY[1] * k, z), (CRY[0] * k, 0, z), (0, -CRY[1] * k, z), (-CRY[0] * k, 0, z)]
    rows = [ring(1.0, TOP_Z - .0004), ring(.985, TOP_Z + .0030), ring(.90, TOP_Z + .0042), cr(1.10, TOP_Z + .0040), cr(1.0, TOP_Z + .0010)]
    P = np.array(rows).reshape(-1, 3)
    F = np.array([[r * 4 + i, r * 4 + (i + 1) % 4, (r + 1) * 4 + (i + 1) % 4, (r + 1) * 4 + i] for r in range(4) for i in range(4)])
    if M.face_normals(P, F)[:, 2].sum() < 0:
        F = M.flip(F)
    # hard edges: every facet gets its own corners
    P2, F2 = _split(P, F)
    add('pack_bezel', P2, F2, Z.PACKG, 1.1, np.repeat(np.arange(4), 4)[np.argsort(np.argsort(np.tile(np.arange(4), 4), kind='stable'), kind='stable')] * 0 + np.tile(np.arange(4), 4))
    P = np.array(cr(1.0, TOP_Z + .0010) + cr(.62, TOP_Z + .0068) + [(0, 0, TOP_Z + .0072)])
    F = [[i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i] for i in range(4)] + [[4 + i, 4 + (i + 1) % 4, 8, -1] for i in range(4)]
    F = np.array(F)
    if M.face_normals(P, F)[:, 2].sum() < 0:
        F = M.flip(F)
    P2, F2 = _split(P, F[:4])
    P3, F3 = _split(P, F[4:])
    V, F, _ = M.merge((P2, F2), (P3, F3))
    d = add('diamond', V, F, Z.LIGHT, 1.4, 0)
    d.uv0 = (F, np.arange(len(V)), V[:, :2] * np.array([1.12, -1.12]))

    # ---- compression straps and cam buckles
    for i, y in enumerate(STRAP_Y):
        xs = np.r_[-HX - .0002, -HX - .0002, -HX + .0040, -HX + .0150, -HX + .030, -.070, -.030, 0, .030, .070, HX - .030, HX - .0150, HX - .0040, HX + .0002, HX + .0002]
        zs = lid_height(np.clip(np.abs(xs), 0, HX - .0001), np.full(len(xs), y))
        zs[[0, -1]] = .020
        zs[[1, -2]] = .0635
        zs[[2, -3]] = .0755
        P = np.c_[xs, np.full(len(xs), y), zs]
        T = np.gradient(P, axis=0)
        Nn = np.c_[-T[:, 2], np.zeros(len(P)), T[:, 0]]
        Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
        Nn[0], Nn[-1] = (-1, 0, 0), (1, 0, 0)
        V, F, u, v = ribbon(P + Nn * .0006, Nn, .0235, .0026, bevel=.0018)
        add(f'pack_strap{i}', V, F, Z.WEB, .95, 0, u=u, v=v)
        bx = .088 if i == 0 else -.088
        zb = float(lid_height([bx], [y])[0])
        tx = np.array([1, 0, (lid_height([bx + .01], [y])[0] - lid_height([bx - .01], [y])[0]) / .02])
        nz = np.array([-tx[2], 0, 1.0])
        for half, c, r in (((.0165, .0155, .0040), (0, 0, .0040), .0022), ((.0070, .0150, .0030), (-.0050 * np.sign(bx), 0, .0092), .0018)):
            V, F = chamfer_box(half, r, open_back=True)
            V = place(V + np.array(c), (bx, y, zb), x=tx, z=nz)
            kit.append((V, F, Z.PLASTIC))
    # grab loop on top
    P = M.catmull([(-.040, HY - .006, .018), (-.033, HY + .012, .018), (-.014, HY + .0195, .018), (.014, HY + .0195, .018), (.033, HY + .012, .018), (.040, HY - .006, .018)], 9)
    T = np.gradient(P, axis=0)
    Nn = np.c_[-T[:, 1], T[:, 0], np.zeros(len(P))]
    V, F, u, v = ribbon(P, Nn, .0200, .0038, bevel=.0016)
    kit.append((V, F, Z.WEB))
    V2, F2, _, _ = ribbon(P, -Nn, .0200, .0002, bevel=.0016)
    kit.append((V2, F2, Z.WEB))
    # back pad: soft foam between shell and coat
    o = outline(.016)[::2]
    P = np.concatenate([np.c_[o, np.full(len(o), .0010)], np.c_[o * .985, np.full(len(o), -.0150)]])
    n = len(o)
    F = np.array([[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)])
    if np.sum(M.face_normals(P, F)[:, :2] * P[F].mean(1)[:, :2]) < 0:
        F = M.flip(F)
    kit.append((P, F, Z.MESH))
    ps = []
    for k, (V, F, zone) in enumerate(kit):
        Vw = world(V)
        isl = 0 if zone != Z.MESH else (np.arange(len(F)) >= len(F) // 2).astype(int)
        ps.append(Part('k', Vw, F, zone, wt(len(Vw)), isl, N=M.normals(Vw, np.asarray(F))))
    pk = merged('packkit', ps)
    pk.density = .8
    out.append(pk)

    # ---- the parcel tag, looped round the lower strap on the left
    out += tag(rig, W1)
    return out


def _split(P, F):
    """Every face its own vertices: flat shaded, sharp edged."""
    v, f = [], []
    for q in np.asarray(F).tolist():
        q = [i for i in q if i >= 0]
        b = len(v)
        v += [P[i] for i in q]
        f.append([b + i for i in range(len(q))] + [-1] * (4 - len(q)))
    return np.array(v), np.array(f)


TAG = dict(o=np.array([-.0800, -.1480]), tilt=5.0)


def tag(rig, w):
    """Card of 53 x 88 mm with clipped corners, hung from the strap with twine; it lies on the lid and dips over its edge."""
    a = np.radians(TAG['tilt'])
    r, u = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
    ys = np.array([-.0440, -.0200, .0050, .0290, .0440])
    hw = np.array([.0265, .0265, .0265, .0265, .0150])
    P = []
    for y, h in zip(ys, hw):
        for sx in (-1, 0, 1):
            q = TAG['o'] + r * h * sx + u * y
            z = lid_height([q[0]], [max(q[1], -HY + .02)])[0] + .0042 + .0035 * (.044 - y) / .088 + .0022 * abs(sx) * (1 if sx > 0 else .4)
            P.append((*q, z))
    P = np.array(P)
    F = np.array([[i * 3 + j, i * 3 + j + 1, (i + 1) * 3 + j + 1, (i + 1) * 3 + j] for i in range(4) for j in range(2)])
    if M.face_normals(P, F)[:, 2].sum() < 0:
        F = M.flip(F)
    # thickness: a skirt round the card
    b = [0, 1, 2, 5, 8, 11, 14, 13, 12, 9, 6, 3]
    n = len(P)
    P2 = np.concatenate([P, P[b] - np.array([0, 0, .0013])])
    S = np.array([[b[i], b[(i + 1) % 12], n + (i + 1) % 12, n + i] for i in range(12)])
    c = P.mean(0)
    fn = M.face_normals(P2, S)
    if np.sum(fn[:, :2] * (P2[S].mean(1) - c)[:, :2]) < 0:
        S = M.flip(S)
    V = world(P2)
    FF = np.concatenate([F, S])
    # flat face, sharp rim
    Nn = np.concatenate([np.tile(world_dir([[0, 0, 1.0]]), (n, 1)), world_dir(np.c_[(P2[n:] - c)[:, :2] * 30, np.zeros(12)])])
    Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
    W = lambda k: np.tile(w, (k, 1))
    t = Part('tag', V, FF, Z.PAPER, W(len(V)), 0, N=Nn, density=2.0)
    o3 = lambda x, y, z: np.array([[*(TAG['o'] + r * x + u * y), z]])
    zc = lid_height([TAG['o'][0]], [TAG['o'][1]])[0]
    t.frame = (world(o3(0, 0, zc + .005))[0], world_dir([[r[0], r[1], 0]])[0], world_dir([[u[0], u[1], 0]])[0], .053)
    top = TAG['o'] + u * .0335
    sy = STRAP_Y[1]
    zt = lid_height([top[0]], [top[1]])[0]
    zs = lid_height([top[0]], [sy])[0]
    c = M.catmull([(top[0] - .007, sy + .0130, zs + .0015), (top[0] - .008, sy, zs + .0052), (top[0] - .004, sy - .014, zs + .0070), (top[0], top[1], zt + .0072),
                   (top[0] + .004, sy - .013, zs + .0072), (top[0] + .008, sy, zs + .0052), (top[0] + .007, sy + .0130, zs + .0015)], 13)
    Vc, Fc = M.sweep(c, (0, 0, 1), [(-.0011, -.0011), (.0011, -.0011), (.0011, .0011), (-.0011, .0011)])
    Vc = world(Vc)
    s = Part('string', Vc, Fc, Z.CORD, W(len(Vc)), (np.arange(len(Fc)) % 4) // 2, N=M.normals(Vc, Fc), density=.5)
    return [t, s]


# ---------------------------------------------------------------- shoulder straps
def straps(rig, surf, W2, over):
    """Padded over the shoulders, webbing under the arms, and a flat clip across the breastbone.
    over(Q) = how far the storm yoke lifts them off the coat at design points Q."""
    out, kit = [], []
    for s in 'lr':
        H = ct.HARNESS[s]
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(H, axis=0), axis=1))]
        at = lambda v: np.stack([np.interp(v, L, H[:, k]) for k in range(3)], 1)

        def ride(Q, h, it=5, half=.010):
            """Lie on the folds, not in them: the highest cloth under the strap's width carries it."""
            P, N = surf.lift(Q, 0.0)
            T = np.gradient(Q, axis=0)
            S = np.cross(N, T)
            S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-9)
            d = np.zeros(len(Q))
            for o in (-1, -.5, 0, .5, 1):
                q = Q + S * half * o
                P0, _ = surf.lift(q, 0.0, exact=True)
                P1, _ = surf.lift(q, 0.0)
                d = np.maximum(d, np.sum((P0 - P1) * N, 1))
            d = np.max(np.stack([np.roll(np.pad(d, 1, mode='edge'), k_)[1:-1] for k_ in (-1, 0, 1)]), 0) + over(Q)
            k = np.ones(5) / 5
            d = np.convolve(np.pad(d, 2, mode='edge'), k, 'valid')
            P = P + N * (d + h)[:, None]
            for _ in range(it):
                P[1:-1] += .5 * ((P[:-2] + P[2:]) / 2 - P[1:-1])
                N[1:-1] += .5 * ((N[:-2] + N[2:]) / 2 - N[1:-1])
            return P, N / np.linalg.norm(N, axis=1, keepdims=True)
        v = np.linspace(-.012, ct.PAD_S, 20)
        Q = at(np.maximum(v, 0))
        P, N = ride(Q, .0015, half=.020)
        # the top end runs in under the pack
        P[0] = P[1] + (P[1] - P[2]) * .8
        W = surf.carry(Q, W2)
        # towards the pack the strap must follow the pack, not the shoulder
        kpk = M.smoothstep(.060, .0, v)[:, None]
        Wp = np.zeros((1, len(rig)))
        Wp[0, rig.index['spine3']], Wp[0, rig.index['spine2']] = .72, .28
        W = W * (1 - kpk) + Wp * kpk
        wd = .036 + .014 * M.smoothstep(.02, .10, v) * M.smoothstep(ct.PAD_S + .002, ct.PAD_S - .08, v)
        V, F, u, vv = ribbon(P, N, 1.0, .0095, taper=wd, bevel=.17)
        out.append(Part('pad_' + s, V, F, Z.WEB, np.repeat(W, 4, 0), 0, N=M.normals(V, F), density=.95, tag={'u': u, 'v': vv, 'pad': np.ones(len(V))}))
        v = np.linspace(ct.PAD_S - .018, L[-1], 15)
        Q = at(v)
        P, N = ride(Q, .0022)
        P[0] += N[0] * .0045
        W = surf.carry(Q, W2)
        k2 = M.smoothstep(L[-1] - .07, L[-1], v)[:, None]
        W = W * (1 - k2) + Wp * k2
        V, F, u, vv = ribbon(P, N, .0230, .0026)
        out.append(Part('web_' + s, V, F, Z.WEB, np.repeat(W, 4, 0), 0, N=M.normals(V, F), density=.8, tag={'u': u, 'v': vv}))
        # ladder lock where pad meets webbing
        i = 1
        t = P[i + 1] - P[i - 1]
        Vb, Fb = chamfer_box((.0165, .0130, .0042), .0020, open_back=True)
        kit.append(hard('k', place(Vb, P[i] + N[i] * .0050, y=t, z=N[i]), Fb, Z.PLASTIC, rig, np.tile(W[i], (len(Vb), 1))))
        if s == 'l':
            # the voice in the ear: a small comm unit clipped high on the left strap
            v0 = np.array([ct.PAD_S - .115])
            q, n0 = ride(np.repeat(at(v0), 5, 0), .0100, 0)
            led = q[2] + n0[2] * .0125
            w0 = surf.carry(at(v0), W2)[0]
            dn = (at(v0 + .02) - at(v0 - .02))[0]
            for half, c, r in (((.0165, .0265, .0070), (0, 0, .0055), .0040), ((.0050, .0030, .0030), (.0065, .0265, .0060), .0014)):
                Vb, Fb = chamfer_box(half, r, open_back=True)
                kit.append(hard('k', place(Vb + np.array(c), q[2], y=-dn, z=n0[2]), Fb, Z.PLASTIC, rig, np.tile(w0, (len(Vb), 1))))
    # sternum strap: across the closure, with a flat magnetic clip left of centre
    y = 1.362
    x = np.linspace(-.098, .098, 11)
    Q = ct.ray(np.c_[x, np.full(11, y), np.full(11, .4)], (0, 0, -1))
    P, N = surf.lift(Q, .0085)
    for _ in range(8):
        P[1:-1] += .5 * ((P[:-2] + P[2:]) / 2 - P[1:-1])
    P[:, 2] = np.maximum(P[:, 2], surf.lift(Q, .0072)[0][:, 2])
    W = surf.carry(Q, W2)
    V, F, u, vv = ribbon(P, N, .0170, .0024, bevel=.0016)
    out.append(Part('sternum', V, F, Z.WEB, np.repeat(W, 4, 0), 0, N=M.normals(V, F), density=.9, tag={'u': u, 'v': vv}))
    i = 7
    for half, c, r in (((.0170, .0120, .0034), (0, 0, .0050), .0018), ((.0055, .0085, .0020), (.0040, 0, .0092), .0012)):
        Vb, Fb = chamfer_box(half, r, open_back=True)
        kit.append(hard('k', place(Vb + np.array(c), P[i], x=P[i + 1] - P[i - 1], z=N[i]), Fb, Z.PLASTIC, rig, np.tile(W[i], (len(Vb), 1))))
    k = merged('strapkit', kit)
    k.density = .9
    k.led = led
    out.append(k)
    return out
