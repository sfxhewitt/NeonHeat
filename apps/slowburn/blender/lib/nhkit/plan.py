"""Annotated floor plan, drawn from the gameplay data: what physics and the AI will see."""
import math
import os
import numpy as np
from . import geo as G

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'


def corners(b):
    s = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    return (s * b.h) @ b.r.T + b.c


def _flat_hull(p):
    from scipy.spatial import ConvexHull
    p = np.unique(np.round(p[:, :2], 4), axis=0)
    try:
        return p[ConvexHull(p).vertices]
    except Exception:
        return p


def draw(level, out, scale=None, cut=None):
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    st = level.store
    lo, hi = level.bounds[0][:2] - 1.5, level.bounds[1][:2] + 1.5
    size = hi - lo
    k = scale or float(np.clip(1500 / size.max(), 14, 60))
    W, H = int(size[0] * k), int(size[1] * k)
    im = Image.new('RGB', (W, H + 78), (13, 14, 24))  # only RGB images blend what is drawn on them
    f1 = ImageFont.truetype(FONT, 13)
    f0 = ImageFont.truetype(FONT, 11)
    P = lambda p: (float((p[0] - lo[0]) * k), float((hi[1] - p[1]) * k))
    d = ImageDraw.Draw(im, 'RGBA')
    for x in range(math.ceil(lo[0]), int(hi[0]) + 1):
        d.line([P((x, lo[1])), P((x, hi[1]))], fill=(255, 255, 255, 34 if x % 5 == 0 else 12))
        if x % 5 == 0:
            d.text((P((x, 0))[0] + 2, 2), str(x), fill=(255, 255, 255, 120), font=f0)
    for y in range(math.ceil(lo[1]), int(hi[1]) + 1):
        d.line([P((lo[0], y)), P((hi[0], y))], fill=(255, 255, 255, 34 if y % 5 == 0 else 12))
        if y % 5 == 0:
            d.text((2, P((0, y))[1] + 1), str(y), fill=(255, 255, 255, 120), font=f0)
    cut = cut if cut is not None else 1e9
    shapes = [(corners(b), 'box') for b in st.boxes] + [(np.asarray(h.p), 'hull') for h in st.hulls]
    shapes = [(p, t, p[:, 2].min(), p[:, 2].max()) for p, t in shapes]
    for p, t, z0, z1 in sorted(shapes, key=lambda s: s[3]):
        if z0 > cut:
            continue
        # colour by how a player meets it: floor, step, low cover, wall, overhead
        c = (38, 42, 60, 255) if z1 < 0.06 else (70, 92, 90, 255) if z1 < 0.5 else (196, 132, 60, 255) if z1 < 1.5 and z0 < 0.6 else (120, 126, 160, 255) if z0 < 1.0 else (90, 110, 190, 60)
        poly = [P(q) for q in _flat_hull(p)]
        if len(poly) > 2:
            d.polygon(poly, fill=c if z0 < 1.9 or z1 < 0.06 else (90, 110, 190, 22), outline=(200, 210, 255, 90 if z0 < 1.9 else 45))
            if t == 'hull' and z1 > 0.3 and z0 < 1:
                a, b = p[p[:, 2].argmin()], p[p[:, 2].argmax()]
                d.line([P(a), P(b)], fill=(140, 255, 190, 180), width=2)
    for a, b in level.mirrors:
        d.rectangle([P((min(a[0], b[0]), max(a[1], b[1]))), P((max(a[0], b[0]), min(a[1], b[1])))], outline=(80, 160, 255, 160), width=2)
    for g in st.panes:
        x = g.r[:, 0] * g.size[0] / 2
        d.line([P(g.pos - x), P(g.pos + x)], fill=(120, 240, 255, 255), width=3)
    for g in level.gates:
        poly = [P(q) for q in _flat_hull(corners(g['box']))]
        d.polygon(poly, fill=(255, 60, 80, 120), outline=(255, 90, 100, 255))
        d.text(P(g['box'].c), f"gate {g['id']}", fill=(255, 140, 150, 255), font=f0)
    for e in level.encounters:
        a, b = e['lo'], e['hi']
        box = [P((a[0], b[1])), P((b[0], a[1]))]
        d.rectangle(box, outline=(255, 220, 60, 200), width=2)
        d.text((box[0][0] + 6, box[0][1] + 16), f"{e['id']}: {e['title']} ({sum(len(w['enemies']) for w in e['waves'])} foes, {len(e['waves'])} waves)", fill=(255, 225, 90, 255), font=f1)
        c = e['checkpoint']
        q = P(c)
        d.ellipse([q[0] - 5, q[1] - 5, q[0] + 5, q[1] + 5], outline=(120, 255, 160, 255), width=2)
        d.text((q[0] + 7, q[1] - 14), 'checkpoint', fill=(120, 255, 160, 220), font=f0)
    # sight lines from every spawn at eye height towards the encounter's middle; red where something is in the way
    block = [(p, z0, z1) for p, t, z0, z1 in shapes if z1 > 1.4]
    pos = {s.id: s for s in st.spawns}
    for e in level.encounters:
        mid = np.array([*((e['lo'] + e['hi'])[:2] / 2), 0])
        for sid in sorted({x['spawn'] for w in e['waves'] for x in w['enemies']}):
            s = pos.get(sid)
            if s is not None:
                hit = _clear(level, s.pos + (0, 0, 1.5), np.array([mid[0], mid[1], s.pos[2] * 0 + 1.3]))
                q = s.pos + (mid - s.pos) * hit
                d.line([P(s.pos), P(q)], fill=(120, 255, 140, 60), width=1)
                if hit < 0.999:
                    x, y = P(q)
                    d.line([(x - 3, y - 3), (x + 3, y + 3)], fill=(255, 90, 90, 160)), d.line([(x - 3, y + 3), (x + 3, y - 3)], fill=(255, 90, 90, 160))

    def dart(s, c, r=0.32):
        v = np.asarray(s.dir, float)
        n = np.array([-v[1], v[0], 0])
        d.polygon([P(s.pos + v * r), P(s.pos - v * r * 0.6 + n * r * 0.55), P(s.pos - v * r * 0.6 - n * r * 0.55)], fill=c)

    for c in st.covers:
        dart(c, (90, 220, 255, 230) if c.height == 'low' else (60, 130, 255, 230), 0.22)
    for s in st.spawns:
        dart(s, (255, 70, 90, 255))
        x, y = P(s.pos)
        d.text((x + 6, y - 6), f'{s.id}' + (f' z{s.pos[2]:.1f}' if s.pos[2] > 0.3 else ''), fill=(255, 150, 160, 255), font=f0)
    for p in st.pickups:
        x, y = P(p.pos)
        d.rectangle([x - 4, y - 4, x + 4, y + 4], fill=(120, 255, 120, 255))
        d.text((x + 6, y - 6), p.kind, fill=(150, 255, 150, 255), font=f0)
    for p in st.props:
        x, y = P(p.pos)
        d.rectangle([x - 0.18 * k, y - 0.18 * k, x + 0.18 * k, y + 0.18 * k], outline=(230, 200, 150, 230))
        d.text((x - 0.16 * k, y - 6), p.type[:3], fill=(230, 200, 150, 230), font=f0)
    if level.start_at:
        dart(level.start_at, (240, 240, 255, 255), 0.45)
        d.text(P(level.start_at.pos + (0.4, 0, 0)), 'START', fill=(255, 255, 255, 255), font=f1)
    if level.exit_at:
        x, y = P(level.exit_at.pos)
        r = level.exit_at.radius * k
        d.ellipse([x - r, y - r, x + r, y + r], outline=(120, 255, 160, 255), width=2)
        d.text((x - 14, y - 7), 'EXIT', fill=(120, 255, 160, 255), font=f1)
    for n, v in level.views.items():
        x, y = P(v['cam'])
        t = P(v['cam'] + G.unit(v['target'] - v['cam']) * 1.2)
        d.line([(x, y), t], fill=(255, 120, 255, 180), width=2)
        d.text((x + 3, y + 3), n, fill=(255, 150, 255, 200), font=f0)
    for L in st.lights:
        x, y = P(L.pos)
        c = tuple(int(255 * min(1, v ** 0.45)) for v in L.color)
        d.ellipse([x - 2.5, y - 2.5, x + 2.5, y + 2.5], fill=(*c, 255))
    y = H + 8
    d.rectangle([0, H, W, H + 78], fill=(8, 9, 16, 255))
    x = 10
    for c, t in (((38, 42, 60), 'floor'), ((70, 92, 90), 'step'), ((196, 132, 60), 'low (cover height)'), ((120, 126, 160), 'wall / high'), ((90, 110, 190), 'overhead'), ((90, 220, 255), 'low cover point'), ((60, 130, 255), 'high cover point'), ((255, 70, 90), 'spawn'), ((255, 220, 60), 'trigger'), ((120, 240, 255), 'glass'), ((80, 160, 255), 'mirror floor')):
        tw = 24 + d.textlength(t, font=f0) + 12
        if x + tw > W:
            x, y = 10, y + 18
        d.rectangle([x, y + 2, x + 12, y + 13], fill=(*c, 255))
        d.text((x + 17, y), t, fill=(220, 220, 235, 255), font=f0)
        x += tw
    n = len(st.boxes) + len(st.hulls)
    d.text((10, H + 58), f'{level.title}: {size[0] - 3:.0f} x {size[1] - 3:.0f} m, {n} colliders, {len(st.covers)} covers, {len(st.spawns)} spawns, {len(st.props)} props, {len(st.panes)} panes, {len(st.lights)} lights. Grid 1 m, bold 5 m.', fill=(200, 200, 220, 255), font=f0)
    im.save(out)
    return out


def _clear(level, a, b):
    """Fraction of the straight line a -> b before a solid (0..1)."""
    d = b - a
    best = 1.0
    for x in level.store.boxes:
        o, v = (a - x.c) @ x.r, d @ x.r
        with np.errstate(divide='ignore', invalid='ignore'):
            t0, t1 = (-x.h - o) / v, (x.h - o) / v
        n, f = np.nanmax(np.minimum(t0, t1)), np.nanmin(np.maximum(t0, t1))
        if n <= f and f > 0 and n < best:
            best = max(n, 0.0)
    return best
