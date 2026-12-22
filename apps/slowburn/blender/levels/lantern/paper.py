"""Paper, paint, stickers and dirt: a skin of flat pictures over everything, two triangles each. Runs last."""
import math
from . import parts as P
from .ground import PAVE
from .gate import CX, X0, X1

G = 'grime_'
INK = '#ffffff'


class Wall:
    """Pictures on one wall. (x, z) are metres along it and up it; x = 0 at its middle."""

    def __init__(self, L, loc, rot, off=.006):
        self.L, self.loc, self.rot, self.off = L, loc, rot, off

    def __call__(self, name, x, z, k=1.0, off=None, tint=None, alpha=1.0, spin=None):
        dirt = name.startswith((G, 'graf', 'stencil'))
        with self.L.at(self.loc, self.rot):
            P.paste(self.L, name, (x, -(self.off if off is None else off), z), k, tint=tint or (INK if not dirt else '#d8d8de'), alpha=alpha * (.85 if name.startswith(G) else 1), spin=(0 if dirt and name != 'grime_stain' else self.L.rng.uniform(-2.5, 2.5)) if spin is None else spin)

    def run(self, items):
        for i in items:
            self(*i)

    def feet(self, x0, x1, z=.34, step=2.5, names=('grime_foot', 'grime_moss', 'grime_foot', 'grime_scuffs')):
        """Splash zone along the bottom of the wall."""
        n = max(1, round((x1 - x0) / step))
        for i in range(n):
            q = names[(i + int(abs(x0))) % len(names)]
            h = P.size(q)[1]
            self(q, x0 + (x1 - x0) * (i + .5) / n, h / 2 + .02 + (z - .34), (x1 - x0) / n / P.size(q)[0] * .98, spin=0)


def floor(L, name, x, y, z=.004, k=1.0, a=0.0, alpha=1.0, tint=INK):
    P.paste(L, name, (x, y, z), k, floor=True, spin=a, alpha=alpha, tint=tint)


def alley(L):
    with L.chunk('alley'):
        w = Wall(L, (.9, -7.5, 0), '+x')
        w.feet(-7.4, 7.4)
        w.run([('poster_rent', 1.05, 1.68, 1.05), ('poster_drone', 1.8, 1.6, 1.1), ('poster_seraphine_2', 2.55, 1.72, 1.05), ('poster_scraps', 2.2, .95, 1.1), ('graf_hounds', 4.75, 1.9, .95), ('sticker_sheet', -4.75, 1.45, .9), ('stencil_nobills', 6.35, 2.2, 1.0),
               ('grime_drips', -2.2, 3.05, 1.2), ('grime_run', 5.2, 3.15, 1.2), ('grime_rust', -1.35, 2.4, 1.0), ('grime_soot', -2.4, 1.35, .9), ('grime_crack', -3.9, 3.35, 1.1), ('grime_drips', 1.6, 4.0, 1.3), ('grime_stain', -6.6, 3.3, 1.3), ('sticker_rust', -5.18, 1.62, 1.6), ('label_voltage', -3.6, 1.75, .8, .17)])
        w = Wall(L, (4.5, -7.5, 0), '-x')
        w.feet(-7.4, -1.6)
        w.feet(4.0, 7.4)
        w.run([('poster_wall', -2.5, 1.62, 1.15), ('poster_batteries', -3.95, 1.65, 1.0), ('poster_mercy', -6.2, 1.6, 1.0), ('graf_slogan', 5.45, 1.75, 1.05), ('grime_drips', 1.2, 4.4, 1.3), ('grime_run', -5.0, 3.7, 1.3), ('grime_run', 1.35, 3.4, 1.0), ('grime_stain', 4.6, 3.8, 1.4), ('grime_seam', -1.2, 4.6, 1.3), ('stencil_keepclear', 2.7, 3.55, .42),
               ('sticker_sheet', 4.15, 1.35, .7), ('label_gas', -4.6, 1.5, 1.1), ('sticker_smile', -.4, 1.5, 1.3, .15), ('sticker_static', -.55, 1.72, 1.4, .15)])
        floor(L, 'stencil_keepclear', 3.3, -10.2, k=1.0, a=90, alpha=.8)
        floor(L, 'grime_gum', 2.2, -9.0, k=1.2)
        floor(L, 'grime_gum', 3.0, -1.2, k=1.3)
        floor(L, 'arrow_paint', 2.6, -13.0, k=.9, alpha=.7)


def street(L):
    with L.chunk('row_l'):
        w = Wall(L, (-5.5, 3.6, 0), '+x')
        w.feet(-3.55, -.1), w.feet(1.0, 3.55)
        w.run([('poster_rent', 1.22, 1.78, 1.0, .006), ('grime_drips', 2.2, 3.3, 1.0), ('grime_run', -3.2, 2.9, 1.1), ('grime_stain', 1.1, 5.9, 1.2), ('grime_drips', -2.4, 7.0, 1.0), ('sign_open', -.14, 1.55, .7, .02)])
        w = Wall(L, (-5.34, 9.2, 0), '+x')
        w.run([('grime_drips', 1.0, 4.15, 1.0), ('grime_run', -.18, 2.6, .8), ('grime_stain', -1.0, 6.5, 1.1), ('grime_foot', .8, .36, .95)])
        w = Wall(L, (-5.5, 12.7, 0), '+x')
        w.run([('poster_kurogane', -1.16, 1.72, .95), ('grime_run', 1.22, 3.1, 1.0), ('grime_drips', -.9, 3.3, .8), ('grime_foot', -1.15, .34, .28), ('notice_visitors', 1.24, 1.7, .62)])
        w = Wall(L, (-5.5, 27.5, 0), '+x')
        w.feet(.9, 3.65)
        w.run([('poster_mercy', 1.16, 1.75, 1.0), ('grime_drips', 2.4, 3.3, 1.1), ('grime_run', -3.45, 3.0, .9), ('grime_stain', 1.0, 6.4, 1.3), ('label_fingers', -.2, 1.6, .9, .16), ('grime_drips', -1.2, 6.5, 1.2)])
        w = Wall(L, (-5.5, 32.6, 0), '+x')
        w.run([('poster_freshcoat', .98, 1.75, .9), ('grime_run', -1.25, 2.9, 1.0), ('sticker_sheet', .95, 1.15, .8), ('grime_foot', 1.0, .34, .32)])
        w = Wall(L, (-2.45, 0, 0), '+y')
        w.feet(-3.0, 3.0)
        w.run([('poster_wall', -2.25, 2.35, .85), ('poster_kurogane', -.32, 1.8, 1.0), ('graf_rust', .15, 3.25, 1.1), ('grime_drips', 1.6, 3.4, 1.3), ('grime_stain', -1.6, 3.2, 1.0), ('way_out', -2.55, 3.35, .8)])
    with L.chunk('row_r'):
        w = Wall(L, (5.5, 3.9, 0), '-x')
        w.feet(-3.85, -.7)
        w.run([('poster_mercy', -1.02, 1.7, .95), ('poster_scraps', -1.02, 1.0, .85), ('grime_drips', -2.4, 3.3, 1.2), ('grime_rust', .1, 3.3, .8), ('grime_stain', -1.6, 6.9, 1.2), ('sticker_sheet', 3.55, 1.5, .8), ('grime_run', -3.6, 3.0, 1.1)])
        w = Wall(L, (5.44, 9.7, 0), '-x')
        w.run([('grime_run', -1.72, 2.8, .9), ('grime_drips', .3, 3.9, 1.0), ('label_fingers', 1.32, 1.15, .9, -.18), ('grime_foot', 1.78, .34, .1)])
        w = Wall(L, (5.5, 13.5, 0), '-x')
        w.run([('poster_seraphine', -1.5, 1.72, .98), ('poster_seraphine', 1.52, 1.72, .98), ('poster_batteries', -1.5, 2.6, .8), ('sticker_sheet', 1.52, 1.0, .75)])
        w = Wall(L, (5.5, 22.6, 0), '-x')
        w.feet(-3.7, 3.7)
        w.run([('poster_wall', 2.75, 1.8, .82, .05), ('poster_seraphine', -2.95, 2.4, 1.1, .05), ('poster_lantern', -2.3, 2.45, 1.05, .05), ('graf_vesper', .5, .78, 1.1), ('graf_saints', -1.35, 4.6, .8), ('grime_drips', -.4, 3.4, 1.3), ('grime_run', 1.1, 3.0, 1.0), ('grime_stain', 1.4, 5.4, 1.4), ('grime_rust', -3.4, 2.1, 1.1, .006), ('label_voltage', 1.72, 1.7, .9, .175), ('grime_impact', .7, 1.9, .9), ('grime_crack', -.9, 1.2, .9)])
        w = Wall(L, (5.45, 28.7, 0), '-x')
        w.run([('grime_run', 2.0, 2.6, 1.0), ('grime_drips', -.4, 3.9, 1.0), ('grime_stain', .3, 6.2, 1.3), ('poster_lantern', 1.98, 1.7, .8)])
        w = Wall(L, (5.5, 32.5, 0), '-x')
        w.run([('poster_kurogane', -1.08, 1.7, 1.0), ('grime_drips', .2, 3.3, 1.0), ('graf_rust', 1.28, 1.6, .5)])
        w = Wall(L, (10.8, 18.7, 0), '-x')
        w.feet(-3.2, 3.2)
        w.run([('graf_hounds', -.3, 2.0, 1.15), ('grime_run', 3.0, 3.2, 1.2), ('poster_drone', 2.75, 1.7, 1.1), ('grime_stain', .4, 4.6, 1.4)])
        w = Wall(L, (6.9, 18.8, 0), None)
        w.run([('poster_wall', .1, 1.75, .9), ('grime_foot', .1, .36, .95), ('grime_run', -.7, 3.2, 1.1)])
    with L.chunk('ground'):
        for x, y, a in ((.15, 3.1, 0), (.15, 26.0, 0)):
            floor(L, 'arrow_paint', x, y, k=1.05, a=a, alpha=.62)
        for x, y, k, n, a in ((2.2, 5.6, 1.3, 'grime_gum', 0), (-2.4, 7.6, 1.2, 'grime_gum', 40), (2.6, 17.4, 1.4, 'grime_gum', 90), (-1.0, 23.6, 1.3, 'grime_gum', 10), (-3.0, 16.6, 1.1, 'grime_puddle', 0), (1.0, 12.4, 1.2, 'grime_puddle', 60), (2.0, 32.4, 1.0, 'stencil_keepclear', 0)):
            floor(L, n, x, y, k=k, a=a, alpha=.75)


def bar(L):
    from .bar import D, HC, HX, frame
    loc, rot = frame()
    with L.chunk('bar'), L.at(loc, rot):
        s = Wall(L, (-HX, 3.5, 0), '+x')
        s.run([('poster_batteries', -.55, 1.78, 1.0), ('poster_seraphine', .2, 1.75, 1.0), ('sign_open', -2.4, 1.6, .7), ('grime_stain', 1.2, 2.5, .8)])
        n = Wall(L, (HX, 3.5, 0), '-x')
        n.run([('poster_mercy', -1.2, 1.75, 1.0), ('poster_lantern', -1.95, 1.8, 1.0), ('grime_drips', .4, 2.95, .8)])
        b = Wall(L, (0, D, 0), None)
        b.run([('notice_floor', 3.72, 1.6, .8, -.1), ('grime_soot', -.2, 3.0, 1.0, .06)])
        for i, x in enumerate((-2.0, -1.1, -.15, .75, 1.7, 2.6)):
            L.prop('noodle_stool', (x, 2.5 + .06 * (-1) ** i, PAVE), 13 * i)
        for x, y in ((-1.7, 3.36), (-.6, 3.4), (1.2, 3.34), (2.25, 3.4)):
            L.prop('bowl', (x, y, PAVE + 1.05), 40 * x)
        for x, y in ((-1.95, 3.42), (-.36, 3.3), (.35, 3.42), (1.45, 3.45), (2.9, 3.4)):
            L.prop('bottle', (x, y, PAVE + 1.05), 70 * x)
        o = Wall(L, (0, 0, 0), None)
        o.run([('grime_drips', -.2, 5.3, 1.4), ('grime_run', 3.3, 5.6, 1.4), ('grime_stain', -4.0, 7.9, 1.5), ('grime_soot', 4.1, 8.4, .9)])


def square(L):
    with L.chunk('walls'):
        w = Wall(L, (-11, 38.3, 0), '+x')
        w.feet(-1.6, 4.2)
        w.run([('graf_saints', -.55, 1.9, 1.1), ('poster_wall', .15, 1.65, .85), ('poster_rent', 3.75, 1.7, 1.05), ('grime_drips', -.6, 3.4, 1.4), ('grime_run', 3.6, 3.2, 1.3), ('grime_stain', .3, 5.9, 1.6), ('grime_moss', -3.95, .33, .4)])
        w = Wall(L, (-11, 47.8, 0), '+x')
        w.run([('graf_slogan', -1.7, 1.55, 1.2), ('grime_run', -3.2, 2.7, 1.4), ('grime_drips', .4, 4.1, 1.4), ('grime_seam', 3.0, 4.0, 1.5), ('grime_stain', -2.3, 6.4, 1.6), ('poster_freshcoat', 3.35, 1.7, .9)])
        w = Wall(L, (11, 38.3, 0), '-x')
        w.run([('poster_freshcoat', .85, 1.75, 1.0), ('poster_mercy', .1, 1.75, 1.0), ('grime_drips', 2.8, 3.9, 1.2), ('grime_run', 4.12, 3.0, 1.2), ('grime_stain', -1.4, 6.3, 1.5), ('grime_run', -1.8, 4.6, 1.3)])
        w = Wall(L, (11, 47.8, 0), '-x')
        w.run([('poster_kurogane', -1.65, 1.75, 1.05), ('grime_drips', -3.4, 3.4, 1.1), ('grime_run', 1.0, 3.1, 1.2), ('graf_rust', 1.55, 1.75, 1.0), ('grime_foot', -3.4, .35, 1.2)])
        w = Wall(L, (-8.4, 34, 0), '+y')
        w.feet(-2.5, 2.5)
        w.run([('poster_rent', -1.65, 1.75, 1.05), ('poster_lantern', 1.05, 1.8, 1.05), ('grime_drips', .3, 3.4, 1.3), ('grime_run', 2.2, 3.0, 1.2)])
        w = Wall(L, (8.4, 34, 0), '+y')
        w.feet(-2.5, 2.5)
        w.run([('poster_wall', -1.9, 1.7, .85), ('grime_stain', 1.7, 3.6, 1.3), ('grime_drips', -.2, 3.9, 1.1)])
        w = Wall(L, (-5.95, 53, 0), None)
        w.feet(-.8, 5.0)
        w.run([('poster_rent', .35, 1.75, 1.05), ('poster_wall', -3.75, 2.0, 1.0), ('directory', 4.5, 1.9, .62), ('grime_drips', -2.0, 3.6, 1.4), ('grime_run', 3.9, 3.3, 1.3), ('grime_stain', 1.0, 6.4, 1.5), ('graf_hounds', -4.0, 3.9, .8)])
    with L.chunk('ground'):
        for x, y, k, n, a in ((2.8, 36.0, 1.5, 'grime_gum', 30), (-.4, 47.0, 1.5, 'grime_gum', 80), (5.6, 43.6, 1.4, 'grime_gum', 0), (3.5, 51.6, 1.2, 'stencil_keepclear', 0), (3.5, 49.4, 1.0, 'arrow_paint', 0)):
            floor(L, n, x, y, k=k, a=a, alpha=.7)


def station(L):
    with L.chunk('gate'):
        w = Wall(L, (X0, 57.6, 0), '+x')
        w.run([('poster_kurogane', -3.35, 2.4, 1.3), ('poster_seraphine', .85, 2.4, 1.3), ('grime_drips', -1.7, 5.0, 1.4), ('grime_run', .1, 4.6, 1.3)])
        w = Wall(L, (X1, 57.6, 0), '-x')
        w.run([('poster_kurogane', 3.35, 2.4, 1.3), ('poster_drone', -.85, 2.3, 1.6), ('grime_drips', 1.9, 5.0, 1.4), ('grime_run', -.2, 4.6, 1.3)])
        w = Wall(L, (CX, 53, 0), None)
        w.run([('grime_run', -3.55, 5.6, 1.3), ('grime_drips', 3.4, 6.2, .9), ('grime_seam', 0, 7.25, 1.4), ('grime_drips', -2.6, 9.6, 1.1)])
        for i in range(3):
            floor(L, 'floor_hazard', X0 + .5 + 2.0 + i * 4.0, 61.55, k=1.0)
        floor(L, 'grime_gum', 2.0, 56.6, k=1.3)
        floor(L, 'arrow_paint', 3.5, 55.4, k=.9, alpha=.6)
        P.sign(L, 'way_out', (CX, 58.42, 3.45), 1.1, depth=.12, intensity=2.6, light=.7, tint_light='green')


def build(L):
    alley(L)
    street(L)
    bar(L)
    square(L)
    station(L)
    for x, y, a in ((1.35, -3.0, 10), (1.42, -2.2, -14)):
        L.prop('cardbox', (x, y, 0), a)
    L.prop('trash_bag', (4.1, -5.92, 0), 40)
    L.prop('trash_bag', (3.48, -5.55, 0), 190)
