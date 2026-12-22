"""What every part of the roof shares: the Level, the setting-out, the paint chart and a few builders nhkit does not have.

Setting-out (metres, +y = north = the way the Runner goes):
    stair head   x -9.4 .. -4.6   y -19.2 .. -14     z 0
    plant deck   x -11 .. 11      y -14 .. 0         z 0
    ramp         x -3 .. 3        y -1 .. 6          z 0 -> 1.6, over a drop
    pad          octagon, 28 m across flats, middle (0, 20), z 1.6; apron to y 38
    sign         y 46, letters z 6.4 .. 13.6, on the roof of the next block
"""
import math

import numpy as np
from nhkit import Level
from nhkit import geo as G, glyphs, mats
from nhkit.mats import color

PAD = 1.6
CX, CY, R = 0.0, 20.0, 14.0  # middle of the pad and its apothem
APRON = 38.0                 # north edge of the parking apron
SIDE = 2 * R * math.tan(math.pi / 8)  # length of one side of the octagon



def paint(col, mat='metal_painted', k=1.0):
    """Tint that makes a material come out as this colour on average (the textures are mid grey, so plain tints end up black)."""
    return tuple(float(x) for x in np.clip(color(col) * k / mats.table()[mats.index(mat)]['mean'], 0, 1))


# paint chart: everything on this roof was ordered by one very tidy company
INK, COAL, STEEL, SLATE, PALE = (paint(c) for c in ('#1d2129', '#2b303b', '#434b5a', '#667082', '#98a1b0'))
WHITE, YELLOW, BLOOD, NET = (paint(c, 'plaster') for c in ('#cdd3dc', '#c4951b', '#9c1a26', '#b5601c'))  # these four go on 'plaster', the only pale matt layer

L = Level('helipad', 'Helipad', 'Weather permitting. It is not.', bounds=((-16.8, -19.6, 0), (16.8, 38.8, 11.85)), seed=11, ambience='roof', exposure=1.0)


# ---------------------------------------------------------------- polygons
def octagon(a, cx=CX, cy=CY):
    """Corners of the pad outline at apothem a, anticlockwise from the east side's lower end."""
    r = a / math.cos(math.pi / 8)
    return [(cx + r * math.cos(math.radians(k * 45 - 22.5)), cy + r * math.sin(math.radians(k * 45 - 22.5))) for k in range(8)]


def side(k, a=R):
    """End points of side k (0 = east, 1 = north-east, ... anticlockwise) and its outward normal."""
    p = octagon(a)
    n = math.radians(k * 45)
    return np.array(p[k]), np.array(p[(k + 1) % 8]), np.array([math.cos(n), math.sin(n)])


def clip(poly, planes):
    """Convex polygon cut by half-planes (nx, ny, d): keeps n.p <= d."""
    p = [np.asarray(q, float) for q in poly]
    for nx, ny, d in planes:
        n, out = np.array([nx, ny]), []
        for i, a in enumerate(p):
            b = p[(i + 1) % len(p)]
            da, db = a @ n - d, b @ n - d
            if da <= 1e-9:
                out.append(a)
            if (da < -1e-9 and db > 1e-9) or (da > 1e-9 and db < -1e-9):
                out.append(a + (b - a) * (da / (da - db)))
        p = out
        if len(p) < 3:
            return []
    return p


def oct_planes(a):
    return [(math.cos(math.radians(k * 45)), math.sin(math.radians(k * 45)), a + CX * math.cos(math.radians(k * 45)) + CY * math.sin(math.radians(k * 45))) for k in range(8)]


def plate(outline, top, t, bevel=0.004, **kw):
    """Flat piece of any outline with its upper face at `top`."""
    return L.prism([tuple(p) for p in outline], t, (0, 0, top - t), bevel=bevel, **kw)


# ---------------------------------------------------------------- things that only glow
def quads(v, rgb, intensity, fx=0, group=None, uv=None, chunk=None, normals=None):
    """Loose glowing rectangles in one go. v (n, 4, 3), anticlockwise from the front; rgb (n, 3) or (n, 4, 3) linear; intensity (n,) or (n, 4)."""
    v = np.asarray(v, float).reshape(-1, 4, 3)
    n = len(v)
    if not n:
        return None
    rgb = np.asarray(rgb, float)
    rgb = np.broadcast_to(rgb if rgb.ndim == 3 else rgb.reshape(-1, 1, 3), (n, 4, 3)).reshape(-1, 3)
    it = np.asarray(intensity, float)
    it = np.broadcast_to(it if it.ndim == 2 else it.reshape(-1, 1), (n, 4)).reshape(-1)
    if normals is None:
        nn = G.unit(np.cross(v[:, 1] - v[:, 0], v[:, 3] - v[:, 0]))
    else:
        nn = np.asarray(normals, float)
    nn = np.repeat(nn, 4, 0)
    i = np.arange(n)[:, None] * 4
    t = np.concatenate([i + (0, 1, 2), i + (0, 2, 3)])
    if uv is None:
        uv = np.tile([(0, 0), (1, 0), (1, 1), (0, 1)], (n, 1))
    g = G.Geo(v.reshape(-1, 3), nn, np.asarray(uv, float).reshape(-1, 2), t, nn)
    with L.style(chunk=chunk) if chunk else L.style():
        p = L._emit(g, (1, 1, 1), 1.0, fx, group)
    p.geo.c = np.c_[np.clip(rgb, 0, 1), np.clip(it / 32, 0, 1)]
    return p


def wall_quad(o, u, w, h, up=(0, 0, 1)):
    """Corners of a rectangle standing on o (its lower left corner seen from the front), running along unit u."""
    o, u, up = np.asarray(o, float), np.asarray(u, float), np.asarray(up, float)
    return np.array([o, o + u * w, o + u * w + up * h, o + up * h])


def glow_strip(a, b, w, up, col, intensity, **kw):
    """Thin flat light line from a to b, w wide along `up`."""
    a, b, up = np.asarray(a, float), np.asarray(b, float), np.asarray(up, float) * w / 2
    return quads([[a - up, b - up, b + up, a + up]], color(col)[None], [intensity], **kw)


def tube_light(a, b, col, per_metre, group=None, glow=False, r=0.02, reach=None):
    """Baked light of a line lamp whose visible part is drawn some other way."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ln = float(np.linalg.norm(b - a))
    L._shine(G.tube([a, b], r, 4, caps=False), col, per_metre * ln, group, 2 * r * ln)
    L._level_light('tube', (a + b) / 2, col, per_metre * ln, group, dir=(b - a) / 2, reach=reach, volumetric=glow, name='line')


# ---------------------------------------------------------------- small builders, all facing -y like nhkit's
TO_WALL = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)  # an outline drawn as (x, z), pushed out towards -y


def face_plate(outline, t, bevel=0.004, holes=(), **kw):
    """Outline in (x, z) as a plate on the wall y = 0, t thick, front towards -y."""
    kw.setdefault('collide', None)
    return L.add(G.prism(outline, t, holes, bevel).transformed(TO_WALL), **kw)


def louvre(loc, w, h, rot=None, pitch=0.13, depth=0.07, frame=0.05, mat='metal_painted', tint=None, **kw):
    """Weather louvre: one folded sheet and a frame. loc = middle of its foot."""
    n = max(2, round((h - 2 * frame) / pitch))
    p = (h - 2 * frame) / n
    pts = [(0.0, frame)]
    for i in range(n):
        z = frame + i * p
        pts += [(-depth, z + p * 0.04), (-depth, z + p * 0.16), (-0.012, z + p * 0.98)]
    pts += [(0.0, h - frame)]
    to_x = np.array([[0, 0, 1, -(w / 2 - frame)], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
    with L.at(loc, rot):
        L.add(G.prism(pts, w - 2 * frame, bevel=0, smooth=20).transformed(to_x), mat=mat, tint=tint, collide=None, lm=0.5, **kw)
        for z in (0, h - frame):
            L.box((0, -depth / 2 - 0.01, z), (w, depth + 0.03, frame), mat=mat, tint=tint, collide=None, bevel=0.006, lm=0.5, **kw)
        for x in (-w / 2 + frame / 2, w / 2 - frame / 2):
            L.box((x, -depth / 2 - 0.01, frame), (frame, depth + 0.03, h - 2 * frame), mat=mat, tint=tint, collide=None, bevel=0.006, lm=0.5, **kw)


def paint_on(loops, loc=(0, 0, 0), rot=None, off=0.004, **kw):
    """Flat paint facing -y: outlines in (x, z), each with its holes, no thickness, `off` proud of the wall."""
    gs = []
    for outer, holes in loops:
        ls = [np.asarray(q, float) for q in (outer, *holes)]
        p, t = G._tess(ls)
        n = np.tile((0, -1.0, 0), (len(p), 1))
        gs.append(G.Geo(np.c_[p[:, 0], np.full(len(p), -off), p[:, 1]], n, None, t, n))
    kw = {'mat': 'plaster', 'lm': 0.3, 'shadow': False, 'collide': None, **kw}
    return L.add(G.Geo.join(gs), loc, rot, **kw)


def hazard(loc, w, h, rot=None, pitch=0.34, cols=None, t=0.004, lm=0.4, **kw):
    """Diagonal stripes on a wall; loc = middle of the foot. On the floor: rot=(-90, 0, turn)."""
    a, b = cols or (YELLOW, paint('#1d2129', 'plaster'))
    n = int(math.ceil((w + h) / pitch)) + 1
    sets = ([], [])
    for i in range(n):
        x = -w / 2 - h + i * pitch
        q = clip([(x, 0), (x + pitch, 0), (x + pitch + h, h), (x + h, h)], [(1, 0, w / 2), (-1, 0, w / 2)])
        if len(q) > 2:
            sets[i % 2].append((q, []))
    for q, c in zip(sets, (b, a)):
        if q:
            paint_on(q, loc, rot, t, tint=c, lm=lm, **kw)


def notice(region, loc, w=None, rot=None, plate=True, spin=0.0, **kw):
    """Printed notice from the signage atlas, at its true size unless w says otherwise, on a thin metal backing."""
    r = mats.atlas()[0].get(region)
    if r is None:
        return None
    k = (w or r.get('w', 1.0)) / r.get('w', 1.0)
    w, h = r.get('w', 1.0) * k, r.get('h', 0.5) * k
    with L.at(loc, rot):
        if plate:
            L.box((0, -0.006, -h / 2 + 0.004), (w - 0.008, 0.012, h - 0.008), mat='metal_brushed', collide=None, bevel=0.003, shadow=False, lm=0.2)
        L.decal(region, (0, -0.013 if plate else 0, 0), w, h, spin=spin, **kw)
    return w, h


def lettering(text, loc, height, rot=None, col=None, font='sans', depth=0.004, spacing=0.02, **kw):
    """Stencil paint, centred on loc, baseline at its height. Floor: rot=(-90, 0, turn)."""
    loops, w = glyphs.outlines(text, font, height, spacing, 3)
    p = paint_on(loops, loc, rot, depth, tint=col or WHITE, **kw)
    p.upright = L._m @ G.matrix(loc, rot)  # stays readable when a kit is mirrored
    return p


# the company's mark: a red square looking at you through a slot. Rectangles (x0, z0, x1, z1) in a unit square.
MARK_RED = [(0, 0, 1, 0.40), (0, 0.60, 1, 1), (0, 0.40, 0.14, 0.60), (0.86, 0.40, 1, 0.60), (0.55, 0.40, 0.605, 0.60), (0.685, 0.40, 0.755, 0.60), (0.605, 0.40, 0.685, 0.46), (0.605, 0.54, 0.685, 0.60)]
MARK_EYE = (0.605, 0.46, 0.685, 0.54)
MARK_SLOT = [(0.14, 0.40, 0.55, 0.60), (0.755, 0.40, 0.86, 0.60)]


def mark_rects(s, rects):
    return [[(a * s - s / 2, b * s), (c * s - s / 2, b * s), (c * s - s / 2, d * s), (a * s - s / 2, d * s)] for a, b, c, d in rects]


def painted_mark(loc, s, rot=None, **kw):
    """The mark as paint, standing on loc."""
    paint_on([(q, []) for q in mark_rects(s, MARK_RED)], loc, rot, tint=paint('#b01c28', 'plaster'), **kw)
    paint_on([(q, []) for q in mark_rects(s, [MARK_EYE])], loc, rot, tint=WHITE, **kw)


def lit_mark(y, z, s, x=0.0, red=3.6, eye=6.0, group=None, neon=-1):
    """The mark in light, facing -y in the current frame."""
    f = lambda rs: np.array([[(x + a, y, z + b) for a, b in q] for q in mark_rects(s, rs)])
    up = L._m
    for v, c, k in ((f(MARK_RED), color('red'), red), (f([MARK_EYE]), np.ones(3), eye)):
        w = v @ up[:3, :3].T + up[:3, 3]
        with L.at(np.linalg.inv(up)):
            p = quads(w, c, [k] * len(w), 0, group)
            p.neon = neon


def bar(a, b, r=0.03, mat='metal_painted', tint=None, seg=6, **kw):
    kw.setdefault('lm', 0.4)
    return L.tube([a, b], r, seg, mat=mat, tint=tint, **kw)


def girder(a, b, w, h, tint=None, mat='metal_painted', up=(0, 0, 1), bevel=0.012, **kw):
    """Box section between two points, centred on the line."""
    kw.setdefault('lm', 0.5)
    return L.sweep(G.rect(w, h), [a, b], bevel, mat=mat, tint=tint, up=up, **kw)


def lattice(foot, top, w0, w1, r=0.045, bays=8, tint=None, brace=0.6, **kw):
    """Square lattice mast standing up: four legs, rings and zigzags."""
    foot, top = np.asarray(foot, float), np.asarray(top, float)
    at = lambda f, i, j: foot + (top - foot) * f + np.array([i, j, 0]) * ((w0 + (w1 - w0) * f) / 2)
    cs = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for c in cs:
        bar(at(0, *c), at(1, *c), r, tint=tint, **kw)
    for b in range(bays):
        f0, f1 = b / bays, (b + 1) / bays
        for k in range(4):
            p, q = cs[k], cs[(k + 1) % 4]
            if b:
                bar(at(f0, *p), at(f0, *q), r * brace, tint=tint, seg=4, **kw)
            bar(at(f0, *(p if b % 2 else q)), at(f1, *(q if b % 2 else p)), r * brace, tint=tint, seg=4, **kw)
    for k in range(4):
        bar(at(1, *cs[k]), at(1, *cs[(k + 1) % 4]), r * brace, tint=tint, seg=4, **kw)


def rail(points, h=1.0, post=1.9, tint=None, mids=(0.12, 0.55), r=0.026, solid=0.14, cap=None, toe=False, mat='metal_painted'):
    """Our house railing: thick enough to fold over, thin enough to see a city through. solid = thickness of its collider."""
    p = np.array([G.vec(q) for q in points])
    up = np.array([0, 0, 1.0])
    o = dict(mat=mat, tint=tint or STEEL, lm=0.4)
    L.tube(p + up * h, r * 1.3, 8, **(o if cap is None else {**o, 'mat': cap, 'tint': None}))
    for z in mids:
        L.tube(p + up * z, r * 0.62, 5, **o)
    for a, b in zip(p[:-1], p[1:]):
        d = b - a
        ln, flat = float(np.linalg.norm(d)), math.hypot(d[0], d[1])
        deg = math.degrees(math.atan2(d[1], d[0]))
        k = max(1, round(ln / post))
        for i in range(k + 1):
            q = a + d * i / k
            L.box(q, (0.05, 0.05, h - r), deg, collide=None, bevel=0.007, **o)
            L.box(q, (0.13, 0.13, 0.016), deg, collide=None, bevel=0.004, **{**o, 'lm': 0.25})
        if toe:
            L.sweep([(-0.012, 0.0), (0.012, 0.0), (0.012, 0.14), (-0.012, 0.14)], [a, b], 0, up=(0, 0, 1), **o)
        if solid:
            if abs(d[2]) < 0.05:
                L.collider((a + b) / 2, (flat + 0.05, solid, h), deg, 'metal')
            else:
                n = np.array([-d[1], d[0], 0]) / max(flat, 1e-6) * solid / 2
                L.hull([q + s + up * z for q in (a, b) for s in (n, -n) for z in (0, h)], 'metal')
