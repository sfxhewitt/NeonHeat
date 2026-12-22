"""KUROGANE in letters seven metres tall, on the roof of the next block, lit from behind and from within. You can read it from
the harbour. One of the letters is not well."""
import math

import numpy as np
from nhkit import glyphs
from nhkit.level import _thin

from . import city
from .base import COAL, G, L, STEEL, bar, color, girder, lattice, lit_mark, mats, paint, quads

Y, Z, H, WIDE = 48.0, 6.7, 6.4, 37.4
BLOCK = 4.7  # roof of the building it stands on


def inset(loop, d, hole=False):
    """Outline moved inwards by d."""
    lp = np.asarray(loop, float)
    if (G._area(lp) > 0) == hole:
        lp = lp[::-1]
    p, _, i, _, _ = G.profile(lp, True, 0, 60)
    q = p - i * d
    keep = np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-4
    return q[keep]


def letter(outer, holes, fx, nid):
    slim = lambda q: _thin(np.c_[np.r_[q, q[:1]], np.zeros(len(q) + 1)], 0.10, True)[:-1, :2]
    outer, holes = slim(outer), [slim(h) for h in holes]
    to = np.array([[1, 0, 0, 0], [0, 0, -1, Y], [0, 1, 0, Z], [0, 0, 0, 1]], float)
    L.add(G.prism(outer, 0.55, holes, 0.03).transformed(to), mat='metal_painted', tint=COAL, collide=None, lm=0.12, wet=0.6)
    p, t = G._tess([inset(outer, 0.13), *[inset(h, 0.13, True) for h in holes]])
    v = np.c_[p[:, 0], np.full(len(p), Y - 0.57), p[:, 1] + Z]
    n = np.tile((0, -1.0, 0), (len(p), 1))
    face = L._emit(G.Geo(v, n, None, t, n), 'red', 3.4, fx, None, nid)
    k = np.clip((p[:, 1] / H), 0, 1)
    face.geo.c[:, 3] = (2.5 + 1.5 * k) / 32
    lo, hi = p.min(0), p.max(0)
    w, h = hi - lo
    c = (lo + hi) / 2
    # what it throws on us, and on the slats behind it
    from nhkit.level import _quad
    L._shine(_quad(w * 0.8, h * 0.8).moved((c[0], Y - 0.75, c[1] + Z)), 'red', 27.0, None, w * h * 0.64, nid)
    L._shine(_quad(w * 0.9, h * 0.9).moved((c[0], Y + 0.12, c[1] + Z), 180), 'red', 5.0, None, w * h * 0.81, nid)


def ticker(x0, x1, y, z, h):
    """The news, forty metres of it, along the edge of the roof."""
    if 'ticker' not in mats.atlas()[0]:
        return
    u0, v0, u1, v1 = L.region('ticker')
    one = h * 16.0  # metres of one full turn of the message
    x, vs, uvs = x0, [], []
    while x < x1 - 0.01:
        e = min(x + one, x1)
        f = u0 + (u1 - u0) * (e - x) / one
        vs.append([(x, y, z), (e, y, z), (e, y, z + h), (x, y, z + h)])
        uvs += [(u0, v1), (f, v1), (f, v0), (u0, v0)]
        x = e
    quads(vs, (1, 1, 1), [2.6] * len(vs), 7, None, uvs)
    L.span((x0 - 0.15, y + 0.005, z - 0.12), (x1 + 0.15, y + 0.14, z + h + 0.12), 0.02, tint=COAL, collide=None)


def build():
    from nhkit.level import _quad
    with L.chunk('sign'), L.style(mat='metal_painted', wet=0.5, lm=0.12, shadow=False):
        loops, width = glyphs.outlines('KUROGANE', 'black', H, 0.05, 4)
        k, x_mid = WIDE / width, 3.3  # room for the mark on its left
        for i, (o, hs) in enumerate(loops):
            letter(o * (k, 1) + (x_mid, 0), [h * (k, 1) + (x_mid, 0) for h in hs], 1 if i == 6 else 0, L.new_neon())
        x0, x1 = x_mid - WIDE / 2, x_mid + WIDE / 2
        s = 5.2
        sx, sz = x0 - 1.5 - s / 2, Z + (H - s) / 2
        nid = L.new_neon()
        L.box((sx, Y - 0.27, sz), (s, 0.55, s), tint=COAL, collide=None, bevel=0.03)
        with L.at((sx, 0, 0)):
            lit_mark(Y - 0.56, sz + 0.1, s - 0.2, red=3.4, eye=9.0, neon=nid)
        L._shine(_quad(s, s).moved((sx, Y - 0.75, sz + s / 2)), 'red', 24.0, None, s * s, nid)
        L._shine(_quad(s, s).moved((sx, Y + 0.12, sz + s / 2), 180), 'red', 5.0, None, s * s, nid)
        left = sx - s / 2
        # slats behind, posts, stays, roof edge
        for i in range(13):
            z = Z - 0.5 + i * (H + 1.1) / 12
            L.sweep(G.rect(0.05, 0.2), [(left - 0.8, Y + 0.95, z), (x1 + 0.8, Y + 0.95, z)], 0, tint=paint('#8b929d'), up=(0, 0.45, 1))
        n = 9
        for i in range(n + 1):
            x = left - 0.6 + (x1 - left + 1.2) * i / n
            girder((x, Y + 0.6, BLOCK), (x, Y + 0.6, Z + H + 0.7), 0.24, 0.24, STEEL, up=(0, 1, 0), bevel=0)
            bar((x, Y + 0.7, Z + H * 0.75), (x, Y + 4.6, BLOCK), 0.09, tint=STEEL, seg=5)
        for z in (Z - 0.35, Z + H + 0.35):
            girder((left - 0.8, Y + 0.45, z), (x1 + 0.8, Y + 0.45, z), 0.2, 0.3, STEEL, bevel=0)
        L.span((-23, Y - 1.5, BLOCK - 1.1), (23, Y - 0.9, BLOCK + 0.5), 0.04, mat='concrete', tint=paint('#4a515d', 'concrete'), collide=None, wet=0.6)
        L.span((-22.6, Y - 0.9, BLOCK - 0.3), (22.6, Y + 9, BLOCK), 0, mat='concrete', tint=paint('#3a414d', 'concrete'), collide=None, wet=1)
        for s_, x in ((-1, left - 0.7), (1, x1 + 0.7)):
            lattice((x, Y + 0.6, BLOCK), (x, Y + 0.6, Z + H + 3.4), 1.0, 0.7, 0.07, 9, STEEL)
            L.lamp('beacon', (x, Y + 0.6, Z + H + 3.4), 'red', light=30.0, group=1, size=1)
            quads([[(x - 0.45, Y + 0.1, Z + H + 3.6), (x + 0.45, Y + 0.1, Z + H + 3.6), (x + 0.45, Y + 0.1, Z + H + 4.3), (x - 0.45, Y + 0.1, Z + H + 4.3)]], color('red'), [16.0], 2, 1)
        ticker(-22.0, 22.0, Y - 1.53, BLOCK - 0.95, 1.3)
        for x in (-15, -6.5, 7, 16):  # rooftop plant between the feet
            L.box((x, Y + 4.5, BLOCK), (3.2, 2.2, 1.9), tint=STEEL, collide=None, bevel=0.05)
        # its glow in the air: a long red tube of haze, wide enough to stain the clouds
        L._level_light('tube', ((left + x1) / 2, Y - 0.8, Z + H * 0.55), 'red', 230.0, None, dir=((x1 - left) / 2, 0, 0), reach=46, name='sign')
    city.Tower(0, Y + 9.0, 45, 20, BLOCK - 1.0, near=3, mode='office', tone=city.COOL, lit=0.30)
