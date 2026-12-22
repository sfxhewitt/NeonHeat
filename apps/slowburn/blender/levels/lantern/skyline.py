"""The rest of Vey City, made of forty boxes and some faith. One tower belongs to Kurogane, and you can see it from everywhere."""
import numpy as np
from nhkit import geo as G
from . import parts as P

# (x, y, width, depth, height, window colour, share of windows lit)
TOWERS = ((-26, 82, 15, 12, 30, '#ffc98a', .3), (-13.5, 92, 10, 10, 41, '#9fc4ff', .22), (15, 86, 12, 12, 27, '#ffc98a', .32), (27, 98, 14, 12, 44, '#9fe8ff', .2), (41, 84, 14, 14, 33, '#ffc98a', .25),
          (-43, 96, 16, 14, 38, '#ffd9b0', .22), (6.5, 108, 9, 9, 34, '#ffb0e8', .22), (-24, -48, 16, 12, 31, '#ffc98a', .3), (-6, -56, 11, 10, 42, '#9fc4ff', .24), (12, -46, 13, 12, 28, '#ffc98a', .3), (29, -58, 14, 12, 38, '#9fe8ff', .2),
          (-38, 30, 12, 16, 27, '#ffc98a', .25), (-34, 56, 12, 14, 31, '#9fc4ff', .22), (37, 22, 12, 16, 29, '#ffc98a', .25), (36, 58, 12, 14, 34, '#ffd9b0', .22))


def build(L):
    rng = np.random.default_rng(5)
    with L.chunk('far'):
        lights = {}
        for x, y, w, d, h, col, share in TOWERS:
            L.box((x, y, -2), (w, d, h + 2), mat='concrete', tint='#3a3f52', bevel=0, collide=None, lm=.02)
            L.box((x + w * .1, y, h), (w * .5, d * .5, 2.6), mat='concrete', tint='#3a3f52', bevel=0, collide=None, lm=.02)
            faces = []
            if y > 40 or y < 0:
                faces.append((0, -1 if y > 0 else 1, w))
            if abs(x) > 11:
                faces.append((-1 if x > 0 else 1, 0, d))
            for nx, ny, span in faces:
                for z in np.arange(9.0, h - 1.5, 1.9):
                    for s in np.arange(-span / 2 + 1.0, span / 2 - .8, 1.55):
                        if rng.random() < share:
                            ww, hh = 1.0, .85
                            c = np.array([x + nx * (w / 2 + .06) + (0 if nx else s), y + ny * (d / 2 + .06) + (0 if ny else s), z])
                            u = np.array([-ny, nx, 0.0]) * ww / 2
                            v = np.array([0, 0, hh / 2])
                            lights.setdefault(col, []).append(np.array([c - u - v, c + u - v, c + u + v, c - u + v]))
        for col, q in lights.items():
            v = np.concatenate(q)
            i = np.arange(len(q))[:, None] * 4
            n = np.repeat([np.cross(a[1] - a[0], a[3] - a[0]) for a in q], 4, 0)
            L._emit(G.Geo(v, G.unit(n), None, np.concatenate([i + (0, 1, 2), i + (0, 2, 3)]), G.unit(n)), col, 1.15)
        kurogane(L)


def kurogane(L):
    """Black, square, taller than everything, one red eye."""
    x, y, w, h = -7.5, 124, 17, 56
    L.box((x, y, -2), (w, w, h + 2), mat='marble_black', tint='#8088a8', bevel=0, collide=None, lm=.02)
    L.box((x, y, h), (w * .62, w * .62, 4), mat='marble_black', tint='#8088a8', bevel=0, collide=None, lm=.02)
    f = y - w / 2 - .15
    quad = lambda cx, cz, a, b: G.Geo([(cx - a, f, cz - b), (cx + a, f, cz - b), (cx + a, f, cz + b), (cx - a, f, cz + b)], np.tile((0, -1.0, 0), (4, 1)), None, [(0, 1, 2), (0, 2, 3)], np.tile((0, -1.0, 0), (4, 1)))
    s, t, z = 4.4, .8, h - 7.2
    mark = [quad(x, z + s * .62, s, s * .38), quad(x, z - s * .62, s, s * .38), quad(x - s * .86, z, s * .14, s * .24), quad(x + s * .86, z, s * .14, s * .24), quad(x + s * .3, z, s * .2, s * .24)]
    L._emit(G.Geo.join(mark), 'red', 7.0)
    L._emit(G.Geo.join([quad(x - w / 2 + .3, h / 2 + 4, .14, h / 2 - 5), quad(x + w / 2 - .3, h / 2 + 4, .14, h / 2 - 5)]), 'red', 2.6)
    rng = np.random.default_rng(9)
    L._emit(G.Geo.join([quad(x + a, b, .55, .4) for b in np.arange(10, h - 14, 2.1) for a in np.arange(-w / 2 + 1.6, w / 2 - 1.2, 1.7) if rng.random() < .13]), '#dfe8ff', 1.3)
    L._emit(G.sphere(.5, 8).moved((x, y, h + 4.6)), 'red', 14, 'pulse')
    L.tube([(x, y, h + 4), (x, y, h + 11)], .16, 5, mat='metal_brushed', lm=.02)
