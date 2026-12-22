"""Everything 4.2 m up: the grand stair, the gallery with its glass edge, and three meeting rooms you can see straight through."""
import numpy as np
from nhkit import geo as G
from .grid import *
from .atrium import cladding
from .desk import ribs

GX = (7.0, 7.5)                     # the solid end wall of room A: the gallery gate slides into it
ROOMS = {'A': (HALL, GX[0]), 'B': (-7.0, -HALL), 'C': (-W, -7.0)}
NAMES = {'A': 'CANDOUR', 'B': 'RESTRAINT', 'C': 'HINDSIGHT'}


def build(L):
    stair(L)
    deck(L)
    edge(L)
    rooms(L)
    portal(L)


# ------------------------------------------------------------ stair
def stair(L):
    x0, x1 = STAIR                                           # x1 is where the wall-side parapet begins
    xc, w = (x0 + x1) / 2, x1 - x0
    with L.chunk('mezz'):
        L.stairs((xc, SFOOT, 0), w, STEPS, RISE, RUN, mat='marble_white', nosing=None, lm=0.9)
        for k in range(STEPS):                               # a dark line at the lip of every tread: the flight reads as a scale
            L.box((xc, SFOOT + k * RUN + 0.045, (k + 1) * RISE - 0.002), (w - 0.04, 0.05, 0.006), mat='metal_painted', tint=INK, collide=None, bevel=0.002, shadow=False, lm=0.4)
        # solid balustrade towards the nave, cut from one block, with a steel handrail let into it
        up = 1.0
        side = [(SFOOT - 0.35, 0), (ME - 0.2, 0), (ME - 0.2, MZ + up), (SFOOT - 0.02, up + RISE * 0.5), (SFOOT - 0.35, up + RISE * 0.5)]
        for a, b, m in ((CX + CS / 2 + 0.01, x0, 'marble_white'), (x1, W - 0.05, 'marble_white')):
            t = b - a
            pts = side                                       # one each side: nobody ends up flush against the wall with the camera
            m4 = np.array([[0, 0, 1, a], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
            L.add(G.prism(pts, t, bevel=0.012).transformed(m4), mat=m, collide='hull', surface='marble', lm=1.0)
        for xm in ((CX + CS / 2 + x0) / 2, (x1 + W - 0.05) / 2):
            L.tube([(xm, SFOOT - 0.3, up + RISE * 0.5 + 0.02), (xm, SFOOT, up + RISE * 0.5 + 0.02), (xm, ME - 0.22, MZ + up + 0.015)], 0.045, 8, mat='metal_brushed', lm=0.5)
    with glow(L):                                            # light let into both parapets, running up with the steps
        ln, tilt = math.hypot(RUN * STEPS, RISE * STEPS), math.degrees(math.atan2(RISE, RUN))
        for x, r, s in ((x1 - 0.004, '-x', 1), (x0 + 0.004, '+x', -1)):
            for i in range(3):
                f = (i + 0.5) / 3
                with L.at((x, SFOOT + 0.3 + (RUN * STEPS - 0.7) * f, 0.42 + (RISE * STEPS - 0.39) * f), r):
                    with L.at((0, 0, 0), (0, s * tilt, 0)):
                        L.glow_panel((0, 0, 0), ln / 3 - 0.35, 0.045, col=COLD, intensity=3.8, light=2.0)


# ------------------------------------------------------------ deck
def deck(L):
    with L.chunk('mezz'):
        L.mirrors.append(((-W, ME, MZ), (W, LY1, MZ)))
        L.slab((-W, ME), (W, D), MZ - 0.02, 0.33, mat='concrete', tint='#6d737e', bevel=0.01, lm=0.8)
        for a, b in ((-W, -4.0), (-4.0, 4.0), (4.0, W)):     # black stone on top, white line along the edge
            L.span((a, ME + 0.02, MZ - 0.02), (b, D - 0.02 if a == -4.0 else D - 0.02, MZ), 0.002, mat='marble_black', vary=0.1, collide=None, uv='own', lm=1.1)
        inlay(L, (-W + 0.2, ME + 0.5, MZ), (W - 0.2, ME + 0.5, MZ))
        inlay(L, (-W + 0.2, RY - 0.42, MZ), (6.6, RY - 0.42, MZ))
        # the edge everyone sees from below: one steel band, one shadow, one white band
        for a, b in ((-W, -CX - CS / 2), (-CX + CS / 2, CX - CS / 2)):
            L.span((a, ME - 0.06, MZ - 0.2), (b, ME + 0.04, MZ + 0.002), 0.01, mat='metal_brushed', collide=None, lm=0.8)
            L.span((a, ME - 0.02, MZ - 0.52), (b, ME + 0.1, MZ - 0.23), 0.01, mat='marble_white', collide=None, lm=0.8)
        # soffit
        L.span((-W, ME + 0.1, MZ - 0.41), (W, D, MZ - 0.35), 0.006, mat='metal_painted', tint=MID, collide=None, lm=0.7)
        for x in (-10.4, -5.0, 0.0, 5.0, 10.4):
            for y in (28.4, 31.6):
                L.box((x, y, MZ - 0.425), (0.5, 0.5, 0.02), mat='metal_brushed', collide=None, bevel=0.006, lm=0.3)
    with glow(L):
        for x in (-10.4, -5.0, 0.0, 5.0, 10.4):
            for y in (28.4, 31.6):
                L.glow_panel((x, y, MZ - 0.428), 0.36, 0.36, tilt=90, col=COLD, intensity=4.0, light=6.5)
    with L.chunk('mezz'):                                    # frames of the two service doors
        for s, y in ((-1, 28.0), (1, 31.0)):
            with L.at((s * W, y, MZ), '-x' if s > 0 else '+x'):
                for x in (-0.95, 0.95):
                    L.box((x, -0.05, 0), (0.12, 0.2, 2.56), mat='metal_brushed', collide=None, uvrot=90, lm=0.5)
                L.box((0, -0.05, 2.5), (2.02, 0.2, 0.12), mat='metal_brushed', collide=None, lm=0.5)
        L.span((W - 0.07, ME, MZ), (W, 30.0, MZ + 0.26), mat='metal_brushed', collide=None, lm=0.4)
        L.span((W - 0.07, 32.0, MZ), (W, D, MZ + 0.26), mat='metal_brushed', collide=None, lm=0.4)
        L.span((-W, ME, MZ), (-W + 0.07, 27.0, MZ + 0.26), mat='metal_brushed', collide=None, lm=0.4)
        with L.at((-W, 0, 0), '+x'):
            cladding(L, 26.05, 27.0, (MZ + 0.3, 7.2), mat='marble_white', lm=0.7)


def edge(L):
    """Frameless glass, 1.05 m high, in a steel shoe. The middle bay breaks; the side bay is only for leaning on."""
    y = ME + 0.09
    with L.chunk('mezz'):
        for a, b in ((-W, -CX - CS / 2), (-CX + CS / 2, CX - CS / 2)):
            L.span((a, y - 0.05, MZ), (b, y + 0.05, MZ + 0.12), 0.01, mat='metal_brushed', surface='metal', lm=0.6)
        L.tube([(-W + 0.02, y, MZ + 1.06), (-CX - CS / 2, y, MZ + 1.06)], 0.02, 8, mat='metal_brushed', lm=0.4)
    n, a, b = 4, -CX + CS / 2 + 0.03, CX - CS / 2 - 0.03
    for i in range(n):
        w = (b - a) / n
        L.glass((a + w * (i + 0.5), y, MZ + 0.12), w - 0.03, 0.95, kind='rail', id=f'rail{i + 1}')
    with panes(L):
        L.glass_fixed(((-W - CX - CS / 2) / 2, y, MZ + 0.12), W - CX - CS / 2 - 0.04, 0.93)
    L.collider(((-W - CX - CS / 2) / 2, y, MZ), (W - CX - CS / 2, 0.08, 1.08), surface='glass')


# ------------------------------------------------------------ meeting rooms
def rooms(L):
    z1 = MZ + RH
    x0, x1 = GX
    with L.chunk('rooms'):                                   # end wall of A, thick enough to swallow the gate
        L.span((x0, RY, MZ), (x1, D, z1 + 0.24), 0.02, mat='marble_white', lm=0.9)
        L.span((x0 - 0.02, RY - 0.03, MZ), (x1 + 0.02, D, MZ + 0.1), 0.006, mat='metal_brushed', collide=None, lm=0.4)
        L.text('MEETING ROOMS', (x1, 31.7, MZ + 0.95), 0.24, '+x', mat='metal_painted', tint=INK, depth=0.02)
        L.span((-7.06, RY, MZ), (-6.94, D, z1), 0.01, mat='plaster', lm=0.7)     # between B and C
    for k, (a, b) in ROOMS.items():
        room(L, k, a, b)
    # A and B: door beside the end, one great pane, and another towards the hall. C: two panes and a door between.
    front(L, 'A', [(HALL + 0.09, 5.22, 'roomA1')], posts=(HALL + 0.045, 5.27, 6.93))
    front(L, 'B', [(-5.22, -HALL - 0.09, 'roomB1')], posts=(-HALL - 0.045, -5.27, -6.93))
    front(L, 'C', [(-W + 0.12, -11.02, 'roomC1'), (-9.18, -7.1, 'roomC2')], posts=(-W + 0.05, -10.97, -9.23, -7.05))
    for s, id in ((1, 'roomA2'), (-1, 'roomB2')):
        x = s * (HALL + 0.045)
        with L.chunk('rooms'):
            L.span((x - 0.045, RY + 0.05, MZ), (x + 0.045, 32.62, MZ + 0.05), 0.006, mat='metal_brushed', collide=None, lm=0.5)
            L.span((x - 0.045, 32.62, MZ), (x + 0.045, D, z1), 0.01, mat='metal_brushed', lm=0.7, uvrot=90)
        L.glass((x, (RY + 0.05 + 32.6) / 2, MZ + 0.05), 32.6 - RY - 0.1, RH - 0.06, '+x', id=id)
    gallery_light(L)
    for x in (4.9, -4.9):
        L.cover((x, 28.0, MZ), (x, 0))


def gallery_light(L):
    """A cool line under the steel edge of the rooms: the gallery floor, the rail and whoever stands there."""
    with glow(L):
        for a, b in ((-W + 0.3, -HALL - 0.2), (HALL + 0.2, 6.9)):
            n = 2 if b - a > 6 else 1
            for i in range(n):
                line(L, (a + (b - a) * (i + 0.5) / n, RY - 0.085, MZ + RH - 0.036), (b - a) / n - 0.06, light=1.9, intensity=5.0, w=0.04)
        for x in (9.0, 11.4):
            L.spot_light((x, 33.6, MZ + 4.6), (x, 28.0, MZ), COLD, 24, 74, glow=False, reach=9)
            with L.at((x, D - 0.06, MZ + 4.6)):
                L.glow_panel((0, -0.012, 0), 0.34, 0.34, col=COLD, intensity=4.0, light=0.0)
        # up here, too, light rises along the white stone: the end wall at the top of the stair, the two jambs of the portal
        line(L, (GX[1] + 0.13, (RY + D) / 2, MZ + 0.007), D - RY - 0.3, '+x', light=1.0, intensity=3.2, w=0.05, tilt=-90)
        line(L, ((GX[0] + GX[1]) / 2, (CY[3] + CS / 2 + RY) / 2, MZ + 2.714), RY - CY[3] - CS / 2 - 0.2, '+x', light=0.55, intensity=3.5, w=0.05)
        line(L, (W - 0.17, 28.1, MZ + 0.007), 3.4, '-x', light=1.1, intensity=3.2, w=0.05, tilt=-90)
        for s in (-1, 1):
            line(L, (s * (PW / 2 + 0.33), D - 0.2, MZ + 0.007), 0.5, light=1.6, intensity=3.2, w=0.05, tilt=-90)


def front(L, k, sheets, posts):
    z1 = MZ + RH
    with L.chunk('rooms'):
        for x in posts:
            L.box((x, RY, MZ), (0.07, 0.07, RH), mat='metal_brushed', bevel=0.008, uvrot=90, lm=0.5)
        for a, b, _ in sheets:
            L.span((a, RY - 0.035, MZ), (b, RY + 0.035, MZ + 0.05), 0.006, mat='metal_brushed', collide=None, lm=0.5)
    for a, b, id in sheets:
        L.glass(((a + b) / 2, RY, MZ + 0.05), b - a, RH - 0.06, id=id)


def room(L, k, a, b):
    z0, z1 = MZ, MZ + RH
    xc, w, y = (a + b) / 2, b - a, (RY + D) / 2 - 0.1
    hall = {'A': a, 'B': b}.get(k)
    lo, hi = a + (0.06 if k != 'C' else 0), b - (0.0 if k == 'C' else 0.06)
    with L.chunk('rooms'):
        L.span((a + 0.1, RY + 0.06, z0 - 0.01), (b - 0.1, D - 0.02, z0 + 0.014), 0.003, mat='carpet', tint='#c3c8d2', collide=None, lm=0.9)
        # lid: white below, a steel edge outside
        L.span((a, RY - 0.03, z1), (b, D, z1 + 0.2), 0.008, mat='plaster', lm=0.7)
        L.span((a, RY - 0.13, z1 - 0.03), (b, RY - 0.04, z1 + 0.24), 0.01, mat='metal_brushed', collide=None, lm=0.8)
        if hall is not None:
            s = 1 if hall > 0 else -1
            L.span((hall - s * 0.1, RY - 0.13, z1 - 0.03), (hall - s * 0.01, D - 0.08, z1 + 0.24), 0.01, mat='metal_brushed', collide=None, lm=0.8)
        with L.at((xc, D - 0.07, z0)):
            ribs(L, w - 0.3, RH, lm=0.8, tint='#ffeedd')
        L.text(NAMES[k], ({'A': 6.1, 'B': -6.1, 'C': -10.1}[k], RY - 0.142, z1 + 0.045), 0.13, mat='metal_painted', tint=INK, depth=0.012)
        for q in (-1, 1):                                    # steel edge round the luminous ceiling
            L.box((xc, y + q * 0.775, z1 - 0.035), (w - 1.2, 0.05, 0.035), mat='metal_brushed', collide=None, bevel=0.006, lm=0.4)
            L.box((xc + q * (w - 1.3 + 0.05) / 2, y, z1 - 0.035), (0.05, 1.5, 0.035), mat='metal_brushed', collide=None, bevel=0.006, lm=0.3)
        if k == 'C':                                         # the boardroom gets stone on its outer wall
            with L.at((-W, 0, 0), '+x'):
                cladding(L, RY + 0.08, D - 0.14, (z0 + 0.02, z1 - 0.02), t=0.05, mat='marble_white', lm=0.8)
    # screen on the ribs
    with L.chunk('rooms'):
        pic, sw, sh = {'A': ('screen_noticed', 1.9, 1.07), 'B': ('screen_face', 0.92, 1.25), 'C': ('screen_noticed', 1.9, 1.07)}[k]
        L.screen(region(pic), (xc, D - 0.22, z0 + 1.6), sw, sh, intensity=1.7, light=0.6)
    with glow(L):
        # a whole ceiling of light: the hall looks up into these rooms, so this is what makes them lanterns
        L.glow_panel((xc, y, z1 - 0.022), w - 1.3, 1.5, tilt=90, col=WARM, intensity=1.9, light=3.8 * (w - 1.3), group=2, glow=True)
        line(L, (xc, D - 0.2, z1 - 0.012), w - 0.5, col=WARM, light=1.5, intensity=4.5, w=0.05, group=2)
    n = 1 if w < 4 else 2
    for i in range(n):
        x = xc + (i - (n - 1) / 2) * 1.62
        L.prop('table_long', (x, y, z0 + 0.014))
        for s in (-1, 1):
            L.prop('chair', (x + s * 0.06 - 0.02, y + s * 0.78, z0 + 0.014), 180 if s < 0 else 0)
    L.prop('chair', (xc + (n * 0.81 + 0.5), y, z0 + 0.014), -90)


# ------------------------------------------------------------ the way to the lifts
def portal(L):
    z = MZ
    with L.chunk('mezz'):
        with L.at((0, D, z)):                                # steel lining right through the metre-thick wall
            for s in (-1, 1):
                L.box((s * (PW / 2 + 0.02), 0.47, 0), (0.09, 1.16, PH), mat='metal_brushed', uvrot=90, collide=None, lm=0.8)
            L.box((0, 0.47, PH - 0.04), (PW, 1.16, 0.09), mat='metal_brushed', collide=None, lm=0.7)
            L.box((0, 0.5, -0.2), (PW, 1.06, 0.196), mat='marble_black', collide='box', bevel=0.002, lm=0.8)
            for s in (-1, 1):
                L.box((s * (PW / 2 + 0.33), -0.05, 0), (0.55, 0.1, PH + 0.42), mat='marble_white', collide=None, bevel=0.012, lm=0.8)
            L.box((0, -0.05, PH + 0.02), (PW + 0.1, 0.1, 0.4), mat='marble_white', collide=None, bevel=0.012, lm=0.8)
            L.text('LIFTS', (0, -0.098, PH + 0.1), 0.2, mat='metal_brushed', depth=0.02)
    with glow(L):
        line(L, (0, D + 0.3, z + PH - 0.052), PW - 0.3, col=COLD, light=0.5, intensity=4.0, w=0.05)
    for s, id in ((-1, 'g_lobby_w'), (1, 'g_lobby_e')):      # two steel leaves; they part when the gallery is clear
        with L.gate(id, (s * PW / 4, D + 0.55, z), (PW / 2, 0.12, PH - 0.05), (s * (PW / 2 - 0.02), 0, 0), start='closed'):
            leaf(L, PW / 2 - 0.006, PH - 0.05)
    # the gallery gate: a grille between column and room, it slides into the end wall
    y0 = CY[3] + CS / 2
    with L.gate('g_gallery', (GX[0] + 0.25, (y0 + RY) / 2, z), (0.12, RY - y0, 2.7), (0, RY - y0 + 0.02, 0), start='closed'):
        d = RY - y0
        for zz in (0.03, 1.02, 2.62):
            L.box((0, 0, zz), (0.07, d - 0.02, 0.08), mat='metal_brushed', bevel=0.01)
        k = 15
        for i in range(k):
            L.box((0, -d / 2 + 0.05 + (d - 0.1) * i / (k - 1), 0.03), (0.035, 0.05, 2.66), mat='metal_brushed', bevel=0.008, uvrot=90)
    with L.chunk('mezz'):                                    # and what it hangs from
        L.span((GX[0] + 0.05, y0, z + 2.72), (GX[1] - 0.05, RY, z + 3.09), 0.012, mat='metal_brushed', lm=0.6)
        L.span((GX[0] + 0.1, y0, z - 0.01), (GX[1] - 0.1, RY, z + 0.012), 0.004, mat='metal_plate', collide=None, lm=0.4)


def leaf(L, w, h):
    """Brushed steel door leaf with a shadow line."""
    L.box((0, 0, 0.02), (w, 0.07, h - 0.02), mat='metal_brushed', bevel=0.008, uvrot=90)
    for s in (-1, 1):
        L.box((0, s * 0.04, 0.12), (w - 0.16, 0.014, h - 0.24), mat='metal_brushed', tint='#b9bec8', bevel=0.004, uvrot=90)
