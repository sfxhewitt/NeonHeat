"""Building blocks of the Loft: light lines, screens, organ strips, arches, booths, bottles, rails."""
import math
import numpy as np
from nhkit import geo as G
from nhkit.level import _quad

# The three animated groups, in exactly these colours: the game bakes one brightness per group and tints it.
MAG, VIO, GOLD = 'magenta', '#6c54ff', '#ffb347'
# Steady light.
WARM, AQUA, KEY, STEEL_BLUE = '#ffae6b', '#35dcff', '#cbb8ff', '#7ea2ff'
# Tints. Big surfaces are pale on purpose: they are the canvas the light groups paint.
BONE, LACQUER, INK, NIGHT = '#e9e2ee', '#2a2634', '#131218', '#6c638d'
# Front of house is marble and velvet; bare plaster is kept for backstage. (mat, tint) pairs, used as **WALL.
WALL = dict(mat='marble_white', tint='#ab9fc4')
VELVET = dict(mat='velvet', tint='#ff86bd')
CEILING = dict(mat='velvet', tint='#f0e6ff')
CARPET = dict(mat='carpet', tint='#ff9ad0')
PLUM = '#ded3e8'                                # old plaster behind the scenes


# ------------------------------------------------------------ light
def line(L, pts, col, light=0.0, group=None, intensity=8.0, r=0.009, fx='steady', seg=5, **kw):
    """Built-in light line: cannot be shot out and brings no halo. light = output per metre."""
    return L.neon_tube(pts, col, intensity, r, light, group, fx, back=False, neon=-1, glow=False, seg=seg, **kw)


def tube(L, pts, col, light=0.0, group=None, intensity=10.0, r=0.014, fx='steady', seg=6, **kw):
    """Glass tube that can be shot out; no halo (halos are placed by hand in light.py: the budget is 16)."""
    return L.neon_tube(pts, col, intensity, r, light, group, fx, back=False, glow=False, seg=seg, **kw)


def halo(L, kind, pos, col, light, group=None, dir=None, cone=None, reach=None):
    """Haze round a source, and a glint on polished things. Lights nothing by itself."""
    L._level_light(kind, pos, col, light, group, dir=dir, cone=None if cone is None else math.radians(cone) / 2, reach=reach, volumetric=True, name='halo')


def slot(L, loc, w, col, light, group=None, d=0.07, rot=None, intensity=3.0):
    """Recessed light slot in a soffit, facing down: the honest way to light the space under a gallery."""
    with L.at(loc, rot):
        L.box((0, 0, -0.012), (w + 0.05, d + 0.05, 0.02), mat='brass', bevel=0, collide=None, lm=0.2, shadow=False)
        L.glow_panel((0, 0, -0.016), w, d, col=col, intensity=intensity, light=light, group=group, tilt=90)


def uplight(L, loc, target, col, light, group, angle=52):
    """Lens flush with the floor, throwing light up a column."""
    x, y, z = loc
    L.lathe([(0.115, 0), (0.115, 0.006), (0.08, 0.008)], loc, seg=14, mat='brass', lm=0.1, shadow=False)
    L._emit(G.lathe([(0.08, z + 0.007), (0, z + 0.007)], 14).moved((x, y, 0)), col, 9, group=group)
    L.spot_light((x, y, z + 0.03), target, col, light, angle, group, 0.05, glow=False)


def drape(L, loc, w, h, folds=6, depth=0.07, tint=VELVET['tint'], rot=None):
    """Hanging cloth with straight folds, one sheet, seen from the front."""
    n = folds * 5
    ph = [L.rng.uniform(-0.5, 0.5) for _ in range(folds + 1)]
    p = [((i / n - 0.5) * w, -depth * math.sin(i / n * folds * 2 * math.pi + np.interp(i / n * folds, range(folds + 1), ph))) for i in range(n + 1)]
    with L.at(loc, rot):
        L.sweep(p[::-1], [(0, 0, h), (0, 0, 0)], closed_shape=False, caps=False, smooth=80, up=(0, -1, 0), mat='velvet', tint=tint, lm=0.8)
        L.tube([(-w / 2 - 0.06, 0, h + 0.02), (w / 2 + 0.06, 0, h + 0.02)], 0.018, 6, mat='brass', lm=0.2)


def column(L, loc, h, d=0.54):
    """White fluted column with brass foot and head: every colour in the room lands on it."""
    r, k = d / 2, 16
    a = np.linspace(0, 2 * math.pi, k * 3, endpoint=False)
    rr = np.where(np.arange(k * 3) % 3 == 0, r, r * 0.945)
    with L.at(loc):
        L.add(G.prism(np.c_[np.cos(a) * rr, np.sin(a) * rr], h, bevel=0, smooth=55, caps='top'), mat='marble_white', tint=BONE, lm=1.2)
        L.collider((0, 0, 0), (d * 0.9, d * 0.9, h), surface='marble')
        for up in (1, -1):
            q = [(r + 0.09, 0), (r + 0.09, 0.12), (r + 0.045, 0.16), (r + 0.06, 0.2), (r + 0.005, 0.25)]
            L.lathe(q if up > 0 else [(x, h - z) for x, z in q[::-1]], seg=20, bevel=0, mat='brass', lm=0.6)


def floor_line(L, a, b, w, col, light=0.0, group=None, intensity=5.0, z=0.006, fx='steady'):
    """Light set flush into the floor between two points."""
    a, b = G.vec(a), G.vec(b)
    d = b - a
    ln = float(np.linalg.norm(d))
    with L.at((a + b) / 2 + (0, 0, z), math.degrees(math.atan2(d[1], d[0]))), L.at((0, 0, 0), (-90, 0, 0)):
        g = _quad(ln, w)
        L._emit(g, col, intensity, fx, group, uv=np.array([(0, 0), (ln, 0), (ln, 1), (0, 1)], float))
        if light:
            L._shine(g.moved((0, -0.012, 0)), col, light * ln, group, ln * w)


def inlay(L, r0, r1, loc, n=48, mat='brass'):
    """Metal ring set into a floor, 3 mm proud."""
    L.lathe([(r1, 0), (r1, 0.003), (r0, 0.003)], loc, seg=n, mat=mat, lm=0.3, shadow=False)


def ring(r, n=48, z=0.0, phase=0.0):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False) + math.radians(phase)
    return [(math.cos(t) * r, math.sin(t) * r, z) for t in a]


def fan(pts):
    """Convex outline of (x, z) as a face looking towards -y, metres as uv."""
    p = np.asarray(pts, float)
    v = np.concatenate([[p.mean(0)], p])
    n = len(p)
    nn = np.tile((0, -1.0, 0), (n + 1, 1))
    t = [(0, i + 1, (i + 1) % n + 1) for i in range(n)]
    return G.Geo(np.c_[v[:, 0], np.zeros(n + 1), v[:, 1]], nn, v, t, nn)


def pane_of_light(L, outline, col, intensity, light=0.0, group=None, loc=(0, 0, 0), fx='steady'):
    """Glowing sheet of any convex shape, facing -y."""
    g = fan(outline).moved(loc)
    L._emit(g, col, intensity, fx, group, uv=g.uv)
    if light:
        area = 0.5 * float(np.linalg.norm(g.face_normals(), axis=1).sum())
        L._shine(g.moved((0, -0.02, 0)), col, light, group, area)


def region(L, *names):
    """First of these atlas pictures that exists (any name does while there is no atlas)."""
    from nhkit import mats
    reg = mats.atlas()[0]
    for n in names:
        if n in reg or not reg:
            return n
    kinds = [k for k, v in reg.items() if v.get('kind') == 'screen'] or list(reg)
    return sorted(kinds)[0]


def disc_screen(L, name, loc, r, intensity=3.0, light=20.0, group=None, col='white', tint_light=None, seg=48, crop=None):
    """Round screen: part of an atlas picture on a disc, facing -y. crop = (x, y, radius) in atlas pixels inside the picture; default its middle."""
    u0, v0, u1, v1 = L.region(name)
    cu, cv, s = (u0 + u1) / 2, (v0 + v1) / 2, min(u1 - u0, v1 - v0) / 2 * 0.985
    if crop:
        cu, cv, s = u0 + crop[0] / 2048, v0 + crop[1] / 2048, crop[2] / 2048
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    g = fan(np.c_[np.cos(a), np.sin(a)] * r).moved(loc)
    uv = np.concatenate([[(cu, cv)], np.c_[cu + np.cos(a) * s, cv - np.sin(a) * s]])
    L._emit(g, col, intensity, 'screen', group, uv=uv)
    L._shine(g.moved((0, -0.03, 0)), tint_light or col, light, group, 0.5 * float(np.linalg.norm(g.face_normals(), axis=1).sum()))


def eq(L, loc, w, h, k=0, bars=1, rot=None, col=MAG, intensity=5.0, group=0, light=0.0):
    """Strip of dancing bars; k = number of its first bar, so that neighbours dance differently."""
    with L.at(loc, rot):
        g = _quad(w, h)
        L._emit(g, col, intensity, 'equaliser', group, uv=np.array([(k, 0), (k + bars, 0), (k + bars, 1), (k, 1)], float))
        if light:
            L._shine(g.moved((0, -0.02, 0)), col, light, group, w * h)


def led(L, cells, org, z, col, intensity, group, light):
    """Dance floor tiles (1 m, fx 4). cells = [(i, j)], org = corner of tile (0, 0): the pattern runs on across groups."""
    v, uv, t = [], [], []
    for i, j in cells:
        b = len(v)
        for a, c in ((0, 0), (1, 0), (1, 1), (0, 1)):
            v.append((org[0] + i + a, org[1] + j + c, z)), uv.append((i + a, j + c))
        t += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    n = np.tile((0, 0, 1.0), (len(v), 1))
    g = G.Geo(v, n, uv, t, n)
    L._emit(g, col, intensity, 'led', group, uv=uv)
    L._shine(g.moved((0, 0, 0.012)), col, light, group, float(len(cells)))


def oval(rx, rz, n=40, cz=0.0, y=0.0):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return [(math.cos(t) * rx, y, cz + math.sin(t) * rz) for t in a]


def annulus(L, outer, inner, y, cz, col, intensity, group=None, light=0.0, n=44):
    """Flat glowing ring between two ovals (rx, rz), facing -y."""
    o, i = np.array(oval(*outer, n, cz, y)), np.array(oval(*inner, n, cz, y))
    k = np.arange(n)
    j = (k + 1) % n
    t = np.concatenate([np.stack([k + n, k, j], 1), np.stack([k + n, j, j + n], 1)])
    g = G.Geo(np.concatenate([o, i]), np.tile((0, -1.0, 0), (2 * n, 1)), np.zeros((2 * n, 2)), t)
    L._emit(g, col, intensity, 'steady', group, uv=np.zeros((2 * n, 2)))
    if light:
        L._shine(g.moved((0, -0.03, 0)), col, light, group, 0.5 * float(np.linalg.norm(g.face_normals(), axis=1).sum()))


# ------------------------------------------------------------ shapes
def arch_path(w, h, n=14):
    """Round arch from the left foot over the top to the right one, as (x, z). Its picture in the floor closes it to an oval."""
    r = w / 2
    a = np.linspace(math.pi, 0, n + 1)
    return np.concatenate([[(-r, 0)], np.c_[np.cos(a) * r, h - r + np.sin(a) * r], [(r, 0)]])


def gothic(w, h, spring, n=8):
    """Pointed arch, anticlockwise from the lower left; spring = height where the curves start."""
    r = ((h - spring) ** 2 + (w / 2) ** 2) / w
    c = w / 2 - r
    a1 = math.acos(np.clip(-c / r, -1, 1))
    right = [(c + r * math.cos(t), spring + r * math.sin(t)) for t in np.linspace(0, a1, n)]
    return [(-w / 2, 0), (w / 2, 0), *right, *[(-x, z) for x, z in right[::-1][1:]]]


def wall_path(p):
    return [(x, 0.0, z) for x, z in p]


def box_rail(L, a, b, z=1.0, s=0.075):
    """Collider of a handrail only: people can dive or be thrown underneath."""
    a, b = G.vec(a), G.vec(b)
    d = b - a
    L.collider((a + b) / 2 + (0, 0, z), (float(np.linalg.norm(d[:2])), s, s), math.degrees(math.atan2(d[1], d[0])), 'metal')


def glass_rail(L, a, b, panes=1, h=1.05, post=True, cap='brass'):
    """Handrail over breakable glass. The glass goes, the handrail stays: bodies fold over it or slide out under it."""
    a, b = G.vec(a), G.vec(b)
    d = b - a
    ln = float(np.linalg.norm(d))
    deg = math.degrees(math.atan2(d[1], d[0]))
    up = np.array([0, 0, 1.0])
    L.tube([a + up * h, b + up * h], 0.03, 10, mat=cap, lm=0.5)
    L.box((a + b) / 2, (ln, 0.07, 0.09), deg, mat=cap, bevel=0.008, lm=0.5, collide='box')
    box_rail(L, a, b, h - 0.06)
    for i in range(panes + 1):
        if post or 0 < i < panes:
            q = a + d * i / panes
            L.box(q, (0.05, 0.05, h - 0.02), deg, mat=cap, bevel=0.006, lm=0.4, collide='box')
    for i in range(panes):
        c = a + d * (i + 0.5) / panes
        L.glass(c + up * 0.1, ln / panes - 0.09, h - 0.2, deg, 'rail', tint=(0.86, 0.78, 1.0))


def slat_rail(L, a, b, h=1.05, step=0.16, z=0.0, cap='brass', solid=False):
    """Brass rail with flat uprights: everywhere the glass is not."""
    a, b = G.vec(a), G.vec(b)
    d = b - a
    ln = float(np.linalg.norm(d[:2]))
    deg = math.degrees(math.atan2(d[1], d[0]))
    up = np.array([0, 0, 1.0])
    L.tube([a + up * h, b + up * h], 0.03, 10, mat=cap, lm=0.5)
    L.tube([a + up * 0.1, b + up * 0.1], 0.014, 6, mat=cap, lm=0.3)
    n = max(1, round(ln / step))
    for i in range(n + 1):
        q = a + d * i / n
        post = i % 7 == 0 or i == n
        L.box(q, (0.045 if post else 0.012, 0.045 if post else 0.035, h - 0.02), deg, mat=cap if post else 'metal_painted', tint=None if post else INK, bevel=0.005 if post else 0, collide=None, lm=0.2)
    if abs(d[2]) < 0.05:
        L.collider((a + b) / 2, (ln + 0.04, 0.06, h), deg, 'metal')
    else:
        s = np.array([-d[1], d[0], 0]) / max(ln, 1e-6) * 0.03
        L.hull([q + k + up * z_ for q in (a, b) for k in (s, -s) for z_ in (0, h)], 'metal')


def ledge(L, loc, w, rot=None, h=1.08, col=MAG, group=0, light=0.5, mat='metal_painted', tint=NIGHT, cover=True, d=0.3):
    """Leaning rail for drinks: thin wall, stone top, light under the lip on both sides. Low cover."""
    with L.at(loc, rot):
        L.box((0, 0, 0.09), (w - 0.06, d - 0.08, h - 0.14), mat=mat, tint=tint, bevel=0.012, collide=None)
        L.box((0, 0, 0), (w - 0.1, d - 0.16, 0.09), mat='rubber', bevel=0, collide=None, lm=0.2)
        L.box((0, 0, h - 0.05), (w, d + 0.06, 0.05), mat='marble_black', bevel=0.014, collide=None)
        n = max(2, round(w / 0.75))
        for s in (-1, 1):
            for i in range(n):  # upholstered panels
                x = -w / 2 + 0.06 + (w - 0.12) * (i + 0.5) / n
                L.box((x, s * (d / 2 - 0.035), 0.16), ((w - 0.12) / n - 0.03, 0.03, h - 0.34), **VELVET, vary=0.08, bevel=0.012, collide=None, lm=0.7)
            line(L, [(-w / 2 + 0.05, s * (d / 2 + 0.005), h - 0.065), (w / 2 - 0.05, s * (d / 2 + 0.005), h - 0.065)], col, light, group, 7, 0.008)
            L.tube([(-w / 2 + 0.03, s * (d / 2 + 0.02), 0.2), (w / 2 - 0.03, s * (d / 2 + 0.02), 0.2)], 0.016, 6, mat='brass', lm=0.3)
        L.collider((0, 0, 0), (w, d, h), surface='wood')
        if cover:
            k = max(1, round(w / 1.6))
            for i in range(k):
                x = -w / 2 + w * (i + 0.5) / k
                for s in (-1, 1):
                    L.cover((x, s * (d / 2 + 0.42), 0), (x, -s * 6))


def podium(L, loc, r=0.52, h=1.05, col=VIO, group=1, light=0.9):
    """Round light plinth for a dancer. Low cover, and something to be folded over."""
    with L.at(loc):
        L.lathe([(r * 0.9, 0), (r * 0.9, 0.08), (r, 0.12), (r, h - 0.1), (r * 1.06, h - 0.07), (r * 1.06, h - 0.02), (r, h), (0, h)], seg=20, bevel=0.012, mat='metal_painted', tint=LACQUER)
        for k in range(10):
            a = math.tau * k / 10
            c, s = math.cos(a) * (r + 0.006), math.sin(a) * (r + 0.006)
            line(L, [(c, s, 0.18), (c, s, h - 0.16)], col, light / 10 / 0.7, group, 6, 0.008, seg=4)
        L.lathe([(r * 1.075, h - 0.058), (r * 1.075, h - 0.03)], seg=20, mat='brass', lm=0.3)
        L.collider((0, 0, 0), (r * 1.75, r * 1.75, h), surface='metal')


def banquette(L, w, d, h=1.14, mat='velvet', tint=VELVET['tint']):
    """U-shaped seat open towards -y, its back on the line y = 0."""
    p = G.fillet([(-w / 2 + 0.3, -d, 0), (-w / 2 + 0.3, -0.3, 0), (w / 2 - 0.3, -0.3, 0), (w / 2 - 0.3, -d, 0)], 0.42, 5)
    seat = [(-0.12, 0.1), (0.27, 0.1), (0.31, 0.38), (0.27, 0.46), (-0.12, 0.45)]
    back = [(-0.29, 0.02), (-0.12, 0.02), (-0.11, 0.42), (-0.155, h - 0.05), (-0.19, h), (-0.26, h), (-0.29, h - 0.05)]
    L.sweep(seat, p, 0.03, mat=mat, tint=tint, up=(0, 0, 1))
    L.sweep(back, p, 0.02, mat=mat, tint=tint, up=(0, 0, 1))
    L.sweep([(-0.1, 0), (0.22, 0), (0.22, 0.1), (-0.1, 0.1)], p, 0, mat='rubber', up=(0, 0, 1), lm=0.3)
    q = p.copy()
    q[:, 2] = h + 0.006
    # brass piping along the top of the back, over the middle of the padding
    n = np.zeros_like(q)
    dd = np.gradient(q, axis=0)
    n[:, 0], n[:, 1] = dd[:, 1], -dd[:, 0]
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    L.tube(q - n * 0.225, 0.014, 6, mat='brass', lm=0.3)
    L.collider((0, -0.15, 0), (w, 0.3, h), surface='fabric')
    for s in (-1, 1):
        L.collider((s * (w / 2 - 0.1), -d / 2 - 0.15, 0), (0.2, d - 0.3, h), surface='fabric')
        L.collider((s * (w / 2 - 0.4), -d / 2 - 0.15, 0), (0.42, d - 0.3, 0.46), surface='fabric')
    L.collider((0, -0.45, 0), (w - 1.2, 0.34, 0.46), surface='fabric')


# ------------------------------------------------------------ bottles
_SHAPES = {
    'tall': [(1, 0), (1, .58), (.36, .76), (.36, 1), (0, 1)],
    'square': [(1.1, 0), (1.1, .62), (.36, .7), (.36, 1), (0, 1)],
    'round': [(.75, 0), (1.3, .2), (1.25, .38), (.4, .62), (.36, 1), (0, 1)],
    'slim': [(.76, 0), (.76, .66), (.32, .84), (.32, 1), (0, 1)],
}


def bottles(L, spots, colour, group=2, intensity=2.2, seg=6):
    """Backlit bottles as one glowing mesh. spots = [(x, y, z, height)] with y towards the wall; colour(x, z) -> linear rgb.
    Liquid glows, the empty shoulder is dimmer, caps are dark: stained glass that happens to be drinkable."""
    rng = L.rng
    tpl = {}
    for k, prof in _SHAPES.items():
        g = G.lathe(prof, 4 if k == 'square' else seg, 0, 80)
        tpl[k] = g
    out = []
    for x, y, z, h in spots:
        k = rng.choice(('tall', 'tall', 'square', 'round', 'slim'))
        g = tpl[k]
        r = h * rng.uniform(0.115, 0.15)
        a = rng.uniform(0, 1.5)
        c, s = math.cos(a), math.sin(a)
        v = g.v * (r, r, h)
        v = np.c_[v[:, 0] * c - v[:, 1] * s + x, v[:, 0] * s + v[:, 1] * c + y, v[:, 2] + z]
        n = np.c_[g.n[:, 0] * c - g.n[:, 1] * s, g.n[:, 0] * s + g.n[:, 1] * c, g.n[:, 2]]
        f = g.v[:, 2]
        fill = rng.uniform(0.2, 0.62)
        lum = np.where(f <= fill + 0.02, 1.0, 0.42) * np.where(f > 0.9, 0.12, 1.0) * np.where(f < 0.02, 0.5, 1.0)
        rgb = np.asarray(colour(x, z), float) * rng.uniform(0.6, 1.0)
        col = np.c_[np.clip(rgb * lum[:, None], 0, 1), np.ones(len(f))]
        out.append(G.Geo(v, n, g.uv, g.t, None, col))
    L._emit(G.Geo.join(out), 'white', intensity, group=group)


def rope(L, a, b, sag=0.22, tint='#c2305a'):
    """Velvet rope between two hooks."""
    L.tube(G.hang(a, b, sag, 8), 0.021, 6, mat='plaster', tint=tint, shadow=False, lm=0.3)


def head(L, loc, target, col, group=None, intensity=16.0, size=1.0):
    """Moving-head lamp hanging from the rig, aimed. The beam itself comes from light.py."""
    with L.at(loc):
        L.box((0, 0, -0.1), (0.26 * size, 0.18 * size, 0.1), mat='metal_painted', tint=INK, collide=None, bevel=0.01, lm=0.2)
        for s in (-1, 1):
            L.box((s * 0.15 * size, 0, -0.4 * size), (0.035, 0.09, 0.32 * size), mat='metal_painted', tint=INK, collide=None, bevel=0.006, lm=0.2)
        d = G.unit(G.vec(target) - L.world((0, 0, -0.36 * size)))
        m = np.eye(4)
        m[:3, :3] = G.frame(d)
        m[:3, 3] = (0, 0, -0.36 * size)
        with L.at(m):
            r = 0.105 * size
            L.lathe([(0, -0.17), (r * 0.8, -0.17), (r, -0.1), (r, 0.12), (r * 1.1, 0.13), (r * 1.1, 0.18), (r * 0.9, 0.18)], seg=12, bevel=0.004, mat='metal_painted', tint=INK, lm=0.2)
            L._emit(G.lathe([(r * 0.92, 0.165), (0, 0.17)], 12), col, intensity, group=group)


def planter(L, loc, w=1.7, d=0.42, h=1.12, rot=None, tint=NIGHT, col=None, group=None, cover=True):
    """Tall lacquered trough with black reeds: low cover on the gallery."""
    with L.at(loc, rot):
        L.box((0, 0, 0.05), (w, d, h - 0.37), mat='metal_painted', tint=tint, bevel=0.018, collide=None)
        L.box((0, 0, 0), (w - 0.08, d - 0.08, 0.05), mat='brass', bevel=0, collide=None, lm=0.3)
        L.box((0, 0, h - 0.33), (w + 0.03, d + 0.03, 0.03), mat='brass', bevel=0.006, collide=None, lm=0.4)
        u = L.rng.uniform
        for i in range(int(w * 9)):
            x, y = -w / 2 + 0.06 + (w - 0.12) * i / (w * 9), u(-d / 2 + 0.07, d / 2 - 0.07)
            hh, lx, ly = u(0.28, 0.62), u(-0.12, 0.12), u(-0.1, 0.1)
            L.add(G.sweep([(-0.016, 0), (0, 0.004), (0.016, 0), (0, -0.004)], [(x, y, h - 0.32), (x + lx * 0.4, y + ly * 0.4, h - 0.32 + hh * 0.55), (x + lx, y + ly, h - 0.32 + hh)], scale=[1, 0.9, 0.12], caps=False), mat='plaster', tint='#3d6f63', vary=0.3, shadow=False, lm=0.2)
        if col:
            for s in (-1, 1):
                line(L, [(-w / 2 + 0.04, s * (d / 2 + 0.008), 0.028), (w / 2 - 0.04, s * (d / 2 + 0.008), 0.028)], col, 0.35, group, 6, 0.007)
        L.collider((0, 0, 0), (w, d, h), surface='wood')
        if cover:
            for x in ((0,) if w < 2 else (-w / 4, w / 4)):
                for s in (-1, 1):
                    L.cover((x, s * (d / 2 + 0.42), 0), (x, -s * 6))
