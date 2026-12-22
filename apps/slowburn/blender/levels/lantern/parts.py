"""Things Lantern Row uses again and again: paper lanterns, cloth, windows, balconies, stall frames, small machines.
Fronts face -y, `loc` works as in nhkit. Everything here is cheaper than the kit's own version because there is so much of it."""
import math
from contextlib import contextmanager
import numpy as np
from nhkit import geo as G, glyphs, mats
from nhkit.mats import color

DARK, STEEL, IRON = '#15171d', '#262a34', '#3a3f4a'
RUST, TEAL, WINE, CREAM, SOOT = '#6b3f2a', '#23484c', '#5e1a28', '#d9cdb8', '#2a2c36'
PAPER, BULB, TUBE = '#ff8a48', '#ffb466', '#d6ecff'
RED = '#ff4a24'
POSTERS = ('poster_seraphine', 'poster_rent', 'poster_drone', 'poster_batteries', 'poster_mercy', 'poster_lantern', 'poster_freshcoat', 'poster_kurogane', 'poster_seraphine_2')


# ---------------------------------------------------------------- the signage atlas, which may still be on its way
def pick(*names):
    """The first of these pictures that exists. Without an atlas any name will do: it previews as a checker."""
    reg = mats.atlas()[0]
    return names[0] if not reg else next((n for n in names if n in reg), None)


def like(prefix):
    """All pictures whose name starts like this."""
    return sorted(n for n in mats.atlas()[0] if n.startswith(prefix))


def size(name, k=1.0):
    reg = mats.atlas()[0].get(name) or {}
    return reg.get('w', .6) * k, reg.get('h', .6) * k


def toned(mat, tint):
    """Read a colour as the paint we want to see and return what the texture must be multiplied by to get there.
    Hue is kept when the texture is darker than the paint."""
    want = color(tint) / np.maximum(mats.table()[mats.index(mat)]['mean'], 1e-3)
    return want / max(1.0, float(want.max()))


def sign(L, name, loc, k=1.0, rot=None, **kw):
    """Light box in its drawn size times k; loc = its centre."""
    n = pick(name)
    if n:
        L.sign_box(n, loc, *size(n, k), rot=rot, **kw)


def screen(L, name, loc, w, rot=None, part=1.0, **kw):
    """Picture that moves, w metres wide in its own proportions. part < 1 shows that much of a long strip."""
    n = pick(name)
    if n:
        (a, b), r = size(n), L.region(n)
        L.screen((r[0], r[1], r[0] + (r[2] - r[0]) * part, r[3]), loc, w, w * b / (a * part), rot=rot, **kw)


def paste(L, names, loc, k=1.0, rot=None, tint='#e6e2de', spin=None, **kw):
    """Poster, sticker or stain."""
    n = pick(*((names,) if isinstance(names, str) else names))
    if n:
        L.decal(n, loc, *size(n, k), rot=rot, tint=tint, spin=L.rng.uniform(-3, 3) if spin is None else spin, **kw)


# ---------------------------------------------------------------- shapes
def boxes(L, items, loc=(0, 0, 0), rot=None, bevel=.0, **kw):
    """Many plain boxes as one part: [(x, y, z, w, d, h)], each standing on (x, y, z)."""
    kw.setdefault('collide', None)
    L.add(G.Geo.join([G.box((w, d, h), bevel).moved((x, y, z + h / 2)) for x, y, z, w, d, h in items]), loc, rot, **kw)


def disc(r, seg=20, inner=0.0):
    """Flat round face (or ring) looking along -y, centred on the origin."""
    a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    c, s = np.cos(a), np.sin(a)
    j = np.arange(seg)
    k = (j + 1) % seg
    if inner:
        v = np.r_[np.c_[c * r, 0 * a, s * r], np.c_[c * inner, 0 * a, s * inner]]
        t = np.r_[np.c_[j, k, k + seg], np.c_[j, k + seg, j + seg]]
    else:
        v = np.r_[np.c_[c * r, 0 * a, s * r], [[0, 0, 0]]]
        t = np.c_[j, k, np.full(seg, seg)]
    n = np.tile((0, -1.0, 0), (len(v), 1))
    return G.Geo(v, n, None, t, n)


def turn(L, pts, loc=(0, 0, 0), rot=None, seg=20, smooth=60, **kw):
    """Like L.lathe, for shapes whose profile should look round as well."""
    return L.add(G.lathe(pts, seg, 0, smooth), loc, rot, **kw)


def ring(L, loc, r, w=.05, d=.08, seg=24, **kw):
    """Round frame on a wall."""
    kw.setdefault('lm', .5)
    L.add(G.lathe([(r - w, 0), (r - w, d), (r, d), (r, 0)][::-1], seg, .006).moved(rot=(90, 0, 0)), loc, **kw)


def glow_disc(L, loc, r, col, intensity=2.0, light=None, group=None, seg=20):
    with L.at(loc):
        g = disc(r, seg)
        g.uv = g.v[:, [0, 2]] / (2 * r) + .5
        L._emit(g, col, intensity, group=group, uv=g.uv)
        li = math.pi * r * r * intensity / math.pi if light is None else light
        L._shine(disc(r, 8).moved((0, -.012, 0)), col, li, group, None)
        L._level_light('point', (0, -.1, 0), col, li, group, volumetric=False, name='disc')


def _simple(p, tol):
    """Drop outline points that change its shape by less than tol."""
    p = [np.asarray(q, float) for q in p]
    i = 0
    while len(p) > 4 and i < len(p):
        a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]
        d = c - a
        if abs(d[0] * (b - a)[1] - d[1] * (b - a)[0]) < tol * max(np.linalg.norm(d), 1e-9):
            p.pop(i)
        else:
            i += 1
    return np.array(p)


def letters(L, text, loc, height=.3, rot=None, font='sans', depth=.03, spacing=.03, **kw):
    """Cut-out letters with square edges: a third of the triangles of L.text. Front at loc, facing -y, centred."""
    loops, w = glyphs.outlines(text, font, height, spacing, 3)
    g = G.Geo.join([G.prism(_simple(o, height * .008), depth, [_simple(h, height * .008) for h in hs], 0, 30, caps='top') for o, hs in loops])
    m = np.eye(4)
    m[:3, :3] = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
    kw.setdefault('lm', .4)
    kw.setdefault('mat', 'metal_painted')
    p = L.add(g.transformed(m), loc, rot, shadow=False, **kw)
    p.upright = L._m @ G.matrix(loc, {'-y': 0, '+x': 90, '+y': 180, '-x': -90}[rot] if isinstance(rot, str) else rot)
    return w


def bottle(L, loc, h=.26, tint=None, seg=6, glow=0.0, group=None):
    """Cheap bottle; glow > 0 makes the drink shine."""
    u = L.rng
    r = h * u.uniform(.12, .16)
    prof = [(r, 0), (r, h * .56), (r * .4, h * .76), (r * .38, h), (0, h)]
    if glow:
        with L.at(loc):
            L._emit(G.lathe(prof[:3], seg, 0, 60), tint, glow, group=group)
        L.lathe([(r * .42, h * .74), (r * .42, h), (0, h)], loc, seg=5, mat='brass', shadow=False, lm=.15)
    else:
        t = tint or u.choice(('#3f6b4a', '#7a4a1c', '#2b3b57', '#6f7f86', '#5c1f2a', '#8a7a3a'))
        L.lathe(prof, loc, seg=seg, mat='marble_black', tint=np.clip(color(t) * 6 + .1, 0, 1), shadow=False, lm=.2)


def fruit(L, loc, w, d, col, r=.045, seed=None):
    """A heap of round things in a shallow tray, tipped towards the customer."""
    u = L.rng.uniform
    nx, ny = max(2, int(w / (r * 2.15))), max(2, int(d / (r * 2.0)))
    dome = G.lathe([(r, 0), (r * .8, r * .62), (r * .34, r * .95), (0, r)], 6, 0, 80)
    g = []
    for j in range(ny):
        for i in range(nx):
            x, y = -w / 2 + (i + .5 + (j % 2) * .3) * w / (nx + .3), -d / 2 + (j + .5) * d / ny
            g.append(dome.moved((x, y, u(0, .5) * r + .02 * math.sin(3 * x + j)), (u(-14, 14), u(-14, 14), u(0, 60)), u(.9, 1.12)))
    L.add(G.Geo.join(g), loc, mat='marble_white', tint=col, vary=.12, wet=.6, shadow=False, lm=.25)


# ---------------------------------------------------------------- light
def lantern(L, loc, k=1.0, light=1.6, drop=.14, wrap=None, col='#ff9a4c', intensity=2.6, group=None, seg=12, rows=7, glow=False, tassel=True, sway=0.0):
    """Paper lantern hanging from loc. wrap = a picture from the atlas to print round it."""
    n = pick(wrap) if wrap and mats.atlas()[0] else None
    with L.at(loc, (sway, 0, L.rng.uniform(0, 360) if not n else 0)):
        r, h = .2 * k, .42 * k
        z0 = -drop - h
        if drop > .03:
            L.tube([(0, 0, 0), (0, 0, -drop)], .006, 4, caps=False, mat='rubber', shadow=False, lm=.12)
        t = np.linspace(0, 1, rows + 1)
        prof = np.c_[r * (.6 + .4 * np.sin(np.pi * (.06 + .88 * t))), z0 + h * t]
        nid = L.new_neon()
        g = G.lathe(prof, seg, 0, 80)
        q = np.clip((g.v[:, 2] - z0) / h, 0, 1)
        glow_ = .22 + .78 * np.sin(np.pi * np.clip(q * .92 + .02, 0, 1)) ** 1.5
        g.c[:, :3] *= np.c_[glow_, glow_ ** 1.7, glow_ ** 2.4]
        if n:
            u0, v0, u1, v1 = L.region(n)
            uv = np.c_[u0 + g.uv[:, 0] / g.uv[:, 0].max() * (u1 - u0), v1 - (g.v[:, 2] - z0) / h * (v1 - v0)]
            L._emit(g, 'white', intensity * 1.15, 'screen', group, nid, uv=uv)
        else:
            L._emit(g, col, intensity, group=group, neon=nid)
        L._shine(G.lathe([(r * .7, z0), (r, z0 + h / 2), (r * .7, z0 + h)], 5), PAPER, light, group, 2 * r * h, nid)
        L._level_light('point', (0, 0, z0 + h / 2), PAPER, light, group, name='lantern', volumetric=glow, neon=nid)
        o = dict(mat='wood_dark', tint='#5a4a44', lm=.2, shadow=False)
        L.lathe([(r * .64, z0 + h - .01), (r * .64, z0 + h + .02 * k), (0, z0 + h + .02 * k)], seg=8, **o)
        L.lathe([(0, z0 - .015 * k), (r * .64, z0 - .015 * k), (r * .64, z0 + .012)], seg=8, **o)
        if tassel:
            L.tube([(0, 0, z0), (0, 0, z0 - .17 * k)], .013 * k, 4, scale=[1, .45], mat='velvet', tint='#8c1c22', shadow=False, lm=.12)


def halo(L, a, b, col, light, group=None, name='string'):
    """One soft glow in the haze for a whole row of small lamps. It bakes nothing."""
    a, b = G.vec(a), G.vec(b)
    L._level_light('tube', (a + b) / 2, col, light, group, dir=(b - a) / 2, name=name)


def string(L, a, b, n=5, sag=.45, k=.95, light=2.0, wraps=True, glow=True, first=0):
    """Lanterns on a wire across the street."""
    a, b = G.vec(a), G.vec(b)
    p = G.hang(a, b, sag, 24)
    L.cable(a, b, sag, .009, seg=4, n=12)
    names = ('lantern_lamp', None, 'lantern_wave', None, 'lantern_night', None)
    for i in range(n):
        f = (i + .5) / n * 24
        j = int(f)
        q = p[j] + (p[j + 1] - p[j]) * (f - j)
        lantern(L, q, k * L.rng.uniform(.88, 1.12), light, .1, names[(i + first) % 6] if wraps else None, intensity=L.rng.uniform(2.2, 3.0), sway=L.rng.uniform(-5, 5))
    if glow:
        halo(L, p[3] - (0, 0, .35), p[21] - (0, 0, .35), PAPER, light * n * .7)


def bulb(L, loc, drop=.4, light=1.8, col=BULB):
    L.lamp('bulb', loc, col, light, 15, drop=drop, glow=False)


# ---------------------------------------------------------------- cloth
def cloth(L, loc, w, h, rot=None, tint='#b8b2a6', wave=.04, nu=4, nv=2, mat='plaster', wet=.4, **kw):
    """Hanging piece of cloth, loc = middle of its top edge."""
    ph = L.rng.uniform(0, 6)
    kw.setdefault('lm', .4)
    with L.at(loc, rot):
        L.sheet(lambda u, v: ((u - .5) * w * (1 - .05 * v), wave * math.sin(u * 7 + ph) * (.25 + v), -h * v), nu, nv, .004, mat=mat, tint=tint, wet=wet, **kw)


WASH = (('#c9ccd6', .62, .8), ('#8a2a36', .5, .62), ('#c9ccd6', .9, 1.15), ('#2d5a66', .55, .7), ('#d8b34a', .46, .56), ('#6a6f86', .5, .95), ('#b8536a', .4, .5))


def washing(L, a, b, n=5, sag=.12, first=0):
    """A line of washing that will not dry tonight."""
    a, b = G.vec(a), G.vec(b)
    L.cable(a, b, sag, .006, seg=4, n=8)
    p = G.hang(a, b, sag, 24)
    deg = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    for i in range(n):
        t, w, h = WASH[(i + first) % len(WASH)]
        cloth(L, p[int((i + .5) / n * 24)] - (0, 0, .01), w, h, deg, t)


def curtain(L, loc, w, h, n=3, tint=WINE, rot=None):
    """Short split door curtain on a rail: walk through it. loc = middle of the rail."""
    with L.at(loc, rot):
        L.tube([(-w / 2, 0, .02), (w / 2, 0, .02)], .014, 5, mat='wood_dark', lm=.2)
        for i in range(n):
            cloth(L, (-w / 2 + w * (i + .5) / n, 0, 0), w / n - .03, h * L.rng.uniform(.96, 1.04), None, tint, .025, 3, 2, wet=.2)


# ---------------------------------------------------------------- facades
def win(L, loc, w=1.2, h=1.3, lit=None, i=1.3, cols=2, rows=1, sill=True, blind=0.0, group=None, light=None, frame=DARK, who=None):
    """Window on a solid wall. lit = colour of the room behind; blind 0..1 = how far it is pulled down; who = 'cat', 'plant' or 'person' in it."""
    with L.at(loc):
        L.window((0, 0, 0), w, h, cols=cols, rows=rows, glass='lit' if lit else 'dark', glow=lit or 'warm', intensity=i, light=light, sill=sill, tint=frame, group=group)
        if lit and blind:
            boxes(L, [(0, -.045, h - .055 - blind * (h - .11), w - .12, .008, blind * (h - .11))], mat='plaster', tint='#54483c', lm=.2, shadow=False)
        if lit and who:
            o = dict(mat='rubber', lm=.15, shadow=False)
            y = -.052
            if who == 'cat':
                with L.at((w * .22, y, .055), (90, 0, 0)):
                    L.add(G.prism([(-.12, 0), (.1, 0), (.12, .1), (.06, .22), (.075, .33), (.03, .29), (-.02, .29), (-.055, .34), (-.05, .2), (-.12, .1)], .006, bevel=0), **o)
            elif who == 'person':
                with L.at((-w * .2, y, .055), (90, 0, 0)):
                    L.add(G.prism([(-.24, 0), (.24, 0), (.23, .34), (.12, .46), (.07, .48), (.1, .6), (.06, .72), (-.03, .74), (-.1, .66), (-.08, .5), (-.14, .45), (-.24, .33)], .006, bevel=0), **o)
            else:
                for x in (-w * .3, w * .28):
                    for a in (-32, -8, 14, 36):
                        L.add(G.box((.03, .006, .34), 0).moved((0, 0, .17)), (x, y, .13), (0, a, 0), **o)
                    boxes(L, [(x, y, .055, .13, .02, .1)], **o)


def ac(L, loc, w=.8, h=.56, d=.3, tint='#9aa0a4', drip=1.0):
    """Outdoor air-conditioner on a wall, light version; loc = middle of its underside."""
    with L.at(loc):
        L.box((0, -d / 2 - .06, 0), (w, d, h), mat='metal_painted', tint=tint, wet=.4, bevel=.02, vary=.1, grime=.0, lm=.5)
        with L.at((-w * .13, -d - .062, h * .5)):
            L.add(disc(h * .41, 14), mat='rubber', lm=.3, shadow=False)
            ring(L, (0, 0, 0), h * .44, .03, .012, 14, mat='metal_painted', tint=tint, shadow=False)
            for a in (0, 60, 120):
                L.add(G.box((h * .8, .006, .012), 0), (0, -.008, 0), (0, a, 0), mat='metal_painted', tint=tint, shadow=False, lm=.15)
        boxes(L, [(x, -d / 2 - .03, -.04, .04, d + .06, .04) for x in (-w * .34, w * .34)], mat='metal_brushed', lm=.3)
        if drip:
            L.tube([(w / 2, -.14, h * .3), (w / 2 + .08, -.14, h * .3), (w / 2 + .08, -.03, h * .1), (w / 2 + .08, -.03, -drip)], .018, 5, elbow=.05, mat='rubber', tint='#c8c8c4', shadow=False, lm=.3)


def rail(L, pts, h=.95, gap=.14, mat='metal_painted', tint=STEEL, r=.02):
    """Light iron railing without a collider."""
    p = [G.vec(q) for q in pts]
    up = np.array([0, 0, 1.0])
    L.tube([q + up * h for q in p], r, 6, mat=mat, tint=tint, lm=.3)
    L.tube([q + up * .08 for q in p], r * .7, 4, mat=mat, tint=tint, lm=.2, shadow=False)
    bars = []
    for a, b in zip(p[:-1], p[1:]):
        n = max(1, round(float(np.linalg.norm(b - a)) / gap))
        bars += [(*(a + (b - a) * i / n + up * .02), .014 if i % 8 else .03, .014 if i % 8 else .03, h - .03) for i in range(n + 1)]
    boxes(L, bars, mat=mat, tint=tint, lm=.2)


def balcony(L, loc, w=2.4, d=.85, rust=STEEL, wash=0, plant=True, first=0):
    """Iron balcony; loc = on the wall, at its floor."""
    with L.at(loc):
        L.box((0, -d / 2, -.13), (w, d, .13), mat='concrete', tint='#7d8089', wet=.5, lm=.6)
        boxes(L, [(x, -d * .4, -.3, .06, d * .7, .18) for x in (-w * .38, w * .38)], bevel=.008, mat='metal_painted', tint=rust, lm=.3)
        rail(L, [(-w / 2 + .03, 0, 0), (-w / 2 + .03, -d + .03, 0), (w / 2 - .03, -d + .03, 0), (w / 2 - .03, 0, 0)], tint=rust)
        if wash:
            washing(L, (-w / 2 + .05, -d - .02, 1.02), (w / 2 - .05, -d - .02, 1.02), wash, .05, first)
        if plant:
            with L.at((w * .3, -d * .5, 0)):
                L.cylinder((0, 0, 0), .13, .24, seg=8, r2=.16, mat='brick', lm=.2)
                for i in range(7):
                    a = i * .9
                    L.add(G.sweep([(-.02, 0), (0, .004), (.02, 0), (0, -.004)], [(math.cos(a) * q * .3, math.sin(a) * q * .3, .22 + .5 * q * (1 - .4 * q)) for q in (0, .5, 1)], scale=[1, .9, .1], caps=False), mat='plaster', tint='#1f4a2c', vary=.3, shadow=False, lm=.15)


def downpipe(L, x, h, r=.05, tint=RUST, z0=.0, out=.09):
    """Rainwater pipe down a facade, with its hopper and shoe."""
    L.pipe([(x, -out - .1, z0 + .14), (x, -out, z0 + .26), (x, -out, h)], r, tint=tint, clips=2.2, flanges=False, seg=8, elbow=.05)
    L.box((x, -out - .02, h), (.24, .2, .22), mat='metal_painted', tint=tint, collide=None, lm=.3)


# ---------------------------------------------------------------- street furniture
@contextmanager
def stall(L, loc, rot=None, w=2.4, d=1.25, stripes=('#8a1d2c', '#d9cdb8'), high=2.7):
    """Market stall frame with an awning. loc = middle of its back, on the ground. Inside: local axes, customers at -y."""
    with L.at(loc, rot):
        o = dict(mat='metal_painted', tint=STEEL, lm=.35, wet=.4)
        boxes(L, [(x, -d, 0, .045, .045, high - .36) for x in (-w / 2, w / 2)] + [(x, -.06, 0, .045, .045, high) for x in (-w / 2, w / 2)] +
              [(x, -d / 2, high - .5, .035, d, .035) for x in (-w / 2, w / 2)] + [(0, -d, high - .42, w, .035, .035)], bevel=.006, **o)
        L.awning((0, -.02, high), w + .35, d + .42, .42, stripes=stripes, stripe=.33, mat='plaster')
        y1, z1 = -(d + .46), high - .42
        L.hull([(x, y, z + s) for x in (-w / 2 - .17, w / 2 + .17) for y, z in ((-.02, high), (y1, z1)) for s in (-.05, .0)], 'fabric')
        yield L


def table(L, w, d=.8, h=.92, y=-.72, skirt='#4a1722', cover=True):
    """Trestle table with a cloth to the ground: low cover."""
    L.box((0, y, h - .04), (w, d, .04), mat='wood_dark', collide=None, wet=.3)
    k = max(6, int(w / .16))
    L.sheet(lambda u, v: ((u - .5) * (w - .04), y - d / 2 + .015 - .016 * math.sin(u * k * 2.1) * v - .02 * v, (h - .03) * (1 - v) + .015), k, 1, .004, mat='plaster', tint=skirt, wet=.35, lm=.7)
    for x, r in ((-w / 2 + .02, 1), (w / 2 - .02, -1)):
        L.sheet(lambda u, v: (x - r * .02 * v, y + (u - .5) * (d - .04) * r, (h - .03) * (1 - v) + .015), 3, 1, .004, mat='plaster', tint=skirt, wet=.35, lm=.6)
    L.collider((0, y, 0), (w, d, max(h, 1.05)), surface='wood')
    if cover:
        for x, t in ((-w / 2 - .45, 5), (w / 2 + .45, -5)):
            L.cover((x, y, 0), (x + t, y))


def tray(L, loc, w=.56, d=.44, col=None, h=.12, tilt=14, r=.045):
    """Wooden tray, full of something round when col is given."""
    with L.at(loc, (tilt, 0, 0)):
        L.box((0, 0, 0), (w, d, .02), mat='wood_dark', collide=None, bevel=0, lm=.25)
        boxes(L, [(0, s * (d / 2 - .01), 0, w, .02, h) for s in (-1, 1)] + [(s * (w / 2 - .01), 0, 0, .02, d - .04, h) for s in (-1, 1)], mat='wood_dark', tint='#cdbba6', lm=.3)
        if col:
            fruit(L, (0, 0, h * .55), w - .05, d - .05, col, r)


def sacks(L, loc, rot=None, cols=3, rows=3, w=.74, d=.5, h=.34, tint='#a8957a', cover=True):
    """Rice sacks piled into a low wall."""
    with L.at(loc, rot):
        u = L.rng.uniform
        for j in range(rows):
            n = cols if j % 2 == 0 else cols - 1
            for i in range(n):
                x = (i - (n - 1) / 2) * w * .97
                L.add(G.box((w, d, h * 1.06), .1).moved((0, 0, h * .53)), (x + u(-.02, .02), u(-.03, .03), j * h * .96), (u(-2, 2), u(-3, 3), u(-6, 6)), mat='carpet', tint=tint, vary=.14, wet=.5, lm=.5, uv='own')
        W, H = cols * w * .97, rows * h * .97
        L.collider((0, 0, 0), (W, d, H), surface='fabric')
        if cover:
            for s in (-1, 1):
                L.cover((0, s * (d / 2 + .4), 0), (0, -s * 5))


def trough(L, loc, rot=None, w=2.2, d=.5, h=.78, mat='concrete', tint='#8b8e98', leaf='#2a5a38', light=None, group=None, n=22):
    """Stone planter with bamboo-like leaves: 1.05 m of cover."""
    with L.at(loc, rot):
        L.box((0, 0, 0), (w, d, h), mat=mat, tint=tint, wet=.6, bevel=.025, grime=.45, collide=None)
        L.box((0, 0, h - .06), (w + .07, d + .07, .08), mat=mat, tint=tint, wet=.6, bevel=.02, collide=None, lm=.7)
        L.box((0, 0, h), (w - .1, d - .1, .025), mat='gravel', tint='#4a3a2c', collide=None, bevel=0, lm=.4)
        L.collider((0, 0, 0), (w + .05, d + .05, 1.05))
        u = L.rng.uniform
        for _ in range(n):
            x, y, a, ln, lean = u(-w / 2 + .1, w / 2 - .1), u(-d / 2 + .1, d / 2 - .1), u(0, 6.28), u(.35, .75), u(.1, .55)
            L.add(G.sweep([(-.024, 0), (0, .005), (.024, 0), (0, -.005)], [(x + math.cos(a) * lean * ln * q * q, y + math.sin(a) * lean * ln * q * q, h + ln * q * (1 - .3 * lean * q)) for q in (0, .55, 1)], scale=[.9, 1, .08], caps=False), mat='plaster', tint=leaf, vary=.35, wet=.7, shadow=False, lm=.15)
        if light:
            for s in (-1, 1):
                L.neon_tube([(-w / 2 + .1, s * (d / 2 + .045), h - .1), (w / 2 - .1, s * (d / 2 + .045), h - .1)], light, r=.007, intensity=8, light=.4, back=False, group=group, glow=False)
        for s in (-1, 1):
            for x in ((-w * .25, w * .25) if w > 1.8 else (0,)):
                L.cover((x, s * (d / 2 + .42), 0), (x, -s * 5))


def crates(L, spots, z=0.0):
    """Loose wooden crates (props): [(x, y, level, degrees)]."""
    for x, y, k, a in spots:
        L.prop('crate', (x, y, z + k * .7), a)


def vending(L, loc, rot=None, col='cyan', group=None, light=2.2, tint='#1d3f6a'):
    """Drinks machine: rows of cans in front of a bright panel."""
    with L.at(loc, rot):
        L.box((0, -.38, .06), (.98, .76, 1.8), mat='metal_painted', tint=tint, bevel=.02, wet=.3, collide=None)
        L.box((0, -.38, 0), (.9, .66, .07), mat='rubber', collide=None, bevel=0, lm=.2)
        L.collider((0, -.38, 0), (.98, .76, 1.86), surface='metal')
        L.glow_panel((-.1, -.775, 1.25), .66, .96, col=col, intensity=2.6, light=light, group=group)
        for j in range(3):
            z = .84 + j * .31
            L.box((-.1, -.83, z - .03), (.7, .1, .025), mat='metal_painted', tint='#c8ccd2', collide=None, bevel=0, lm=.2)
            for i in range(6):
                L.cylinder((-.375 + i * .11, -.83, z), .034, .15, seg=7, bevel=0, mat='metal_painted', tint=('#d84a3a', '#e8c23a', '#f0f0ee', '#2f8f6a', '#8a3bc8', '#e88a2a')[(i * 2 + j) % 6], shadow=False, lm=.12)
        for x in (-.45, .26):
            L.box((x, -.79, .73), (.04, .06, 1.06), mat='metal_painted', tint='#c8ccd2', collide=None, bevel=.006, lm=.3)
        L.box((-.1, -.79, 1.76), (.75, .06, .05), mat='metal_painted', tint='#c8ccd2', collide=None, bevel=.006, lm=.3)
        L.box((-.1, -.77, .22), (.6, .03, .26), mat='rubber', collide=None, bevel=.008, lm=.3)
        L.box((.375, -.77, 1.0), (.14, .02, .5), mat='rubber', collide=None, bevel=.004, lm=.3)
        L.glow_panel((.375, -.785, 1.4), .1, .06, col='green', intensity=4, light=.02)


def can(L, loc, r=.3, h=.42, tint=None, mat='metal_brushed', lid=True, seg=16):
    """Big cooking pot."""
    L.lathe([(r * .9, 0), (r, .03), (r, h - .03), (r * 1.06, h - .01), (r * 1.06, h + .01), (r * .96, h + .01), (r * .96, h - .06), (0, h - .06)] if not lid else [(r * .9, 0), (r, .03), (r, h - .03), (r * 1.06, h), (r * 1.02, h + .03), (r * .4, h + .09), (0, h + .1)], loc, seg=seg, mat=mat, tint=tint, lm=.4)
    for s in (-1, 1):
        L.box((loc[0] + s * (r + .035), loc[1], loc[2] + h * .72), (.07, .12, .025), mat='rubber', collide=None, bevel=.006, lm=.15, shadow=False)


def bicycle_wheel(L, loc, r=.3, w=.09, rot=(0, 90, 0), spokes=6):
    with L.at(loc, rot):
        L.lathe([(r * .66, -w * .3), (r * .8, -w / 2), (r * .96, -w / 2), (r, -w * .28), (r, w * .28), (r * .96, w / 2), (r * .8, w / 2), (r * .66, w * .3)], seg=20, mat='rubber', wet=.5, lm=.4)
        for z in (-w * .32, w * .32):
            L.lathe([(0, z - .008), (r * .7, z - .008), (r * .7, z + .008), (0, z + .008)], seg=14, mat='metal_brushed', lm=.3, shadow=False)
        L.cylinder((0, 0, -w * .62), .05, w * 1.24, seg=8, mat='metal_painted', tint=DARK, lm=.2)


def _q(w, h):
    from nhkit.level import _quad
    return _quad(w, h)


def glow_disc_up(L, loc, r, col, intensity=2.0, light=.1, group=None, seg=16):
    """Glowing disc facing the ceiling: burners, pools of light."""
    with L.at(loc, (-90, 0, 0)):
        glow_disc(L, (0, 0, 0), r, col, intensity, light, group, seg)


def neon_word(L, text, loc, h, col, rot=None, weak=(), **kw):
    """Neon lettering in which every letter is its own tube: shoot them out one by one. weak = indices that flicker by themselves."""
    ws = [0.45 * h if c == ' ' else glyphs.stroke_text(c, h)[1] for c in text]
    x = -(sum(ws) + .2 * h * (len(text) - 1)) / 2
    with L.at(loc, rot):
        for i, (c, w) in enumerate(zip(text, ws)):
            if c != ' ':
                L.neon_text(c, (x + w / 2, 0, 0), h, col, **{**kw, 'fx': 'flicker' if i in weak else 'steady'})
            x += w + .2 * h
    return -x * 2
