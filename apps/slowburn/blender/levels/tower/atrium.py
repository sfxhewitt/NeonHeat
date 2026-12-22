"""The great room: mirror floor, slotted east wall, dark upper walls, coffered ceiling, glass towards the street, eight columns."""
from .grid import *

BASIN = (-W, 5.5, -11.8, 22.5)      # the water at the foot of the west wall: x0, y0, x1, y1


def build(L):
    floor(L)
    east_wall(L)
    west_wall(L)
    north_wall(L)
    ceiling(L)
    ridge_lines(L)
    facade(L)
    columns(L)
    furniture(L)


# ------------------------------------------------------------ floor
def floor(L):
    L.mirrors.append(((-W, -VD, 0.0), (W, D, 0.0)))
    with L.chunk('floor'):
        xs, ys = (-W, -4.9, 4.9, W), (0.0, *CY[:3], ME, D)
        for i in range(3):
            for j in range(len(ys) - 1):
                L.slab((xs[i], ys[j]), (xs[i + 1], ys[j + 1]), 0, 0.3, 0.0, mat='marble_black', vary=0.1, lm=1.15, uv='own')
        for x in (-4.9, 4.9):
            inlay(L, (x, 0.35), (x, ME - 0.4))
        for y in CY[:3]:
            inlay(L, (BASIN[2] + 0.12, y), (W - 0.45, y))
        for x in (-CX, CX):
            for y in CY:
                frame(L, (x, y), 2.5)
        frame(L, (0, landing_y(SLOTS[1], 0)), 4.6)
        frame(L, (0, landing_y(SLOTS[1], 0)), 1.6)
        # black water, level with the floor
        x0, y0, x1, y1 = BASIN
        L.span((x0, y0, -0.05), (x1, y1, 0.008), 0.002, mat='concrete', tint='#3c434d', wet=1.0, lm=1.0, collide=None)
        for a, b in (((x1, y0 - 0.04), (x1 + 0.06, y1 + 0.04)), ((x0, y0 - 0.06), (x1 + 0.06, y0)), ((x0, y1), (x1 + 0.06, y1 + 0.06))):
            L.span((*a, -0.04), (*b, 0.014), 0.004, mat='metal_brushed', collide=None, lm=0.5)


# ------------------------------------------------------------ walls
def cladding(L, x0, x1, rows, t=0.06, gap=0.016, **kw):
    """One upright of large stones on a wall: local x from x0 to x1, joints at the heights in rows."""
    for a, b in zip(rows[:-1], rows[1:]):
        L.box(((x0 + x1) / 2, -t / 2, a + gap / 2), (x1 - x0 - gap, t, b - a - gap), collide=None, uv='own', bevel=0.008, **kw)


def east_wall(L):
    """White stone below, a steel band from the floor up under every slot, and in it three square windows, one above the other."""
    h, q = SLOT_W / 2, SLOT_W
    with L.chunk('shell'):
        ops = [(y, q, q, z) for y in SLOTS for z in SQUARES] + [(31.0, 1.8, 2.5, MZ)]
        L.wall((W, 0), (W, D), H, 0.4, openings=ops, align='right', mat='metal_painted', tint=INK, lm=0.5)
        with L.at((W, 0, 0), '-x'):                          # local x runs south: x = -y
            edges = [0.0] + [e for y in SLOTS for e in (y - h, y + h)] + [21.6, 24.6, 27.4, 30.0]
            low = (0.32, 2.5, 4.68, 6.86)
            for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
                if k % 2 == 1 and k < 10:                    # under and between the windows
                    cladding(L, -b, -a, (0.32, 6.86), t=0.02, mat='metal_brushed', tint='#9aa0aa', uvrot=90, lm=0.6)
                    for z0, z1 in ((7.1, SQUARES[0] - 0.05), (SQUARES[0] + q + 0.05, SQUARES[1] - 0.05), (SQUARES[1] + q + 0.05, SQUARES[2] - 0.05), (SQUARES[2] + q + 0.05, 12.9)):
                        cladding(L, -b, -a, (z0, z1), t=0.03, mat='marble_black', lm=0.5)
                else:
                    r = low if b < 27 else (MZ + 0.32, 6.86)
                    cladding(L, -b, -a, r, mat='marble_white', vary=0.05, lm=0.9)
                    cladding(L, -b, -a, (7.1, 10.0, 12.9), t=0.05, mat='concrete_panel', tint=PALE, vary=0.08, lm=0.5)
            L.box((-9.25, -0.035, 0), (18.5, 0.07, 0.28), mat='metal_brushed', collide=None, lm=0.6)
            L.box((-15.0, -0.05, 6.88), (30.0, 0.1, 0.2), mat='metal_painted', tint=INK, collide=None, lm=0.5)
            for z in ((7.1, 10.0, 12.9), (MZ + 0.32, 6.86)):
                cladding(L, -34, -32, z, t=0.05, mat='concrete_panel' if len(z) > 2 else 'marble_white', tint=PALE if len(z) > 2 else None, lm=0.5)
            cladding(L, -32, -30, (7.1, 10.0, 12.9), t=0.05, mat='concrete_panel', tint=PALE, lm=0.4)
            for a, b in ((-30.0, -26.2), (-34.0, -30.0)):    # the staff room under the landing
                cladding(L, a, b, (0.32, 2.05, 3.78), mat='marble_white', vary=0.05, lm=0.7)
            L.box((-30.1, -0.035, 0), (7.8, 0.07, 0.28), mat='metal_brushed', collide=None, lm=0.4)
        with L.kit() as win:                                 # steel lining and a cross of glazing bars
            for s in (-1, 1):
                L.box((s * (h + 0.018), -0.02, -0.048), (0.06, 0.52, q + 0.096), mat='metal_brushed', collide=None, uvrot=90, lm=0.5)
                L.box((0, -0.02, q / 2 + s * (h + 0.018) - 0.03), (q - 0.024, 0.51, 0.06), mat='metal_brushed', collide=None, lm=0.4)
        for y in SLOTS:
            for z in SQUARES:
                L.place(win, (W, y, z), '-x', chunk='shell')
        niche(L, (W + 0.4, 31.0, MZ), '-x')
    with panes(L):
        for y in SLOTS:
            L.glass_fixed((W + 0.3, y, SQUARES[0]), q, SQUARES[2] + q - SQUARES[0], '-x', collide=False)
    with glow(L):                                            # light rising along the foot of the wall
        line(L, (W - 0.17, 9.3, 0.007), 17.6, '-x', light=0.75, intensity=3.4, w=0.05, tilt=-90)
        line(L, (W - 0.17, 30.1, 0.007), 7.4, '-x', light=0.8, intensity=3.0, w=0.05, tilt=-90)
        line(L, (W - 0.13, 17.0, 7.09), 33.6, '-x', light=1.1, intensity=3.0, w=0.04, tilt=-90)       # on the string course: gives the upper wall and the coffers their shape


def niche(L, loc, rot, a=-0.9, b=0.9, d=1.7, h=2.5):
    """A service lobby behind the wall: where people come from. Origin at the middle of its mouth on the wall's outer face;
    it reaches from a to b behind the wall, so whoever waits round the corner cannot be seen from outside."""
    c, w = (a + b) / 2, b - a
    with L.at(loc, rot):
        o = dict(mat='metal_brushed', tint='#7d838e', lm=0.4)
        for x in (a - 0.06, b + 0.06):
            L.box((x, d / 2, -0.1), (0.12, d, h + 0.2), **o)
        L.box((c, d + 0.06, -0.1), (w + 0.24, 0.12, h + 0.2), **o)
        L.box((c, d / 2, h), (w + 0.22, d, 0.11), **o)
        L.box((c, d / 2, -0.2), (w + 0.22, d, 0.2), mat='rubber', lm=0.4)


def west_wall(L):
    with L.chunk('shell'):
        L.wall((-W, D), (-W, 0), H, 0.4, openings=[(D - 28.0, 1.8, 2.5, MZ)], align='right', mat='metal_painted', tint=INK, lm=0.5)
        with L.at((-W, 0, 0), '+x'):                         # local x runs north: x = y
            for a, b in ((0.0, 2.7), (2.7, 5.2), (22.8, 26.0)):
                cladding(L, a, b, (0.32, 2.5, 4.68, 6.86) if b < 26 else (0.32, 2.5, 3.7), mat='marble_white', vary=0.05, lm=0.8)
                cladding(L, a, b, (7.1, 10.0, 12.9), t=0.05, mat='concrete_panel', tint=PALE, vary=0.08, lm=0.4)
            for k in range(7):
                a = 5.5 + 17 * k / 7
                cladding(L, a, a + 17 / 7, (10.35, 12.9), t=0.05, mat='concrete_panel', tint=PALE, vary=0.08, lm=0.4)
            for a, b in ((26.0, 27.1), (28.9, 31.4), (31.4, 34.0)):
                cladding(L, a, b, (7.4, 10.0, 12.9), t=0.05, mat='concrete_panel', tint=PALE, vary=0.08, lm=0.4)
            for a, b in ((26.2, 28.8), (28.8, 31.4), (31.4, 33.94)):       # under the balcony
                cladding(L, a, b, (0.32, 2.05, 3.78), mat='marble_white', vary=0.05, lm=0.8)
            L.box((30.1, -0.035, 0), (7.8, 0.07, 0.28), mat='metal_brushed', collide=None, lm=0.5)
            L.box((2.6, -0.035, 0), (5.2, 0.07, 0.28), mat='metal_brushed', collide=None, lm=0.6)
            L.box((24.4, -0.035, 0), (3.2, 0.07, 0.28), mat='metal_brushed', collide=None, lm=0.6)
        niche(L, (-W - 0.4, 28.0, MZ), '+x', b=3.4)
    with L.chunk('shell'):                                   # who is where, for people who were invited
        with L.at((-W + 0.06, 24.4, 1.62), '+x'):
            L.box((0, -0.03, -0.92), (1.14, 0.06, 1.7), mat='metal_painted', tint=INK, collide=None, bevel=0.012, lm=0.5)
            L.screen(region('directory'), (0, -0.075, 0), 0.95, 1.488, intensity=1.1, light=0.7, frame=0)


def north_wall(L):
    """Everything black, so that one thing is not."""
    with L.chunk('shell'):
        L.wall((-W, D), (W, D), H, 1.0, openings=[(W, PW, PH + 0.06, MZ - 0.06)], align='left', mat='metal_painted', tint=INK, lm=0.4)
        with L.at((0, D, 0)):
            n = 8
            for k in range(n):
                a = -W + 2 * W * k / n
                cladding(L, a, a + 2 * W / n, (7.4, 9.25, 11.1, 12.9), t=0.05, mat='marble_black', vary=0.1, lm=0.7)
            for k in range(n):                                # the wall under the mezzanine is the white backdrop of every fight at the desk
                a = -W + 2 * W * k / n
                cladding(L, a, a + 2 * W / n, (0.32, 2.05, 3.8), mat='marble_white', vary=0.05, lm=0.7)
            L.box((0, -0.035, 0), (2 * W - 0.1, 0.07, 0.28), mat='metal_brushed', collide=None, lm=0.5)
    # the mark: one plain red square
    with L.chunk('shell'):
        with L.at((0, D, 9.9)):
            L.box((0, -0.24, -1.5), (3.0, 0.12, 3.0), mat='metal_painted', tint=INK, collide=None, lm=0.5)
            L.box((0, -0.1, -1.2), (2.4, 0.2, 2.4), mat='metal_painted', tint=INK, collide=None, lm=0.2)
    with glow(L, 'glow_far'):
        with L.at((0, D, 9.9)):
            L.glow_panel((0, -0.305, 0), 2.94, 2.94, col=RED, intensity=4.2, light=12, group=0, glow=True)
            L.area_light((0, -0.17, 0), (3.6, 3.6), '+y', col=RED, light=4.0, group=0)
    with glow(L):
        line(L, (0.0, D - 0.17, 0.007), 25.2, light=0.9, intensity=3.2, w=0.05, tilt=-90)
        line(L, (-W + 0.17, 30.1, 0.007), 7.4, '+x', light=0.9, intensity=3.2, w=0.05, tilt=-90)
        line(L, (-W + 0.17, 2.6, 0.007), 4.8, '+x', light=0.75, intensity=3.2, w=0.05, tilt=-90)
        line(L, (-W + 0.17, 24.4, 0.007), 2.9, '+x', light=0.75, intensity=3.2, w=0.05, tilt=-90)
        for s in (-1, 1):                                    # from the lids of the meeting rooms up the black wall, stopping short of the mark
            line(L, (s * 8.0, D - 0.3, 7.33), 9.0, light=0.7, intensity=2.6, w=0.05, tilt=-90)


# ------------------------------------------------------------ ceiling
def ceiling(L):
    with L.chunk('shell'), L.style(lm=0.45):
        L.slab((-W - 0.4, -0.4), (W + 0.4, D + 1.0), H + 0.4, 0.4, mat='concrete', tint='#b4bac6')
        for x in (-CX, CX):
            L.box((x, D / 2, H - 0.8), (0.9, D, 0.8), mat='metal_painted', tint='#9aa1ae', collide=None, bevel=0.02)
        for y in CY:
            L.box((0, y, H - 0.7), (2 * W, 0.7, 0.7), mat='metal_painted', tint='#9aa1ae', collide=None, bevel=0.02)
        for y in (0.2 + 0.0, 7.75, 15.25, 22.75, 30.4):
            L.box((0, y, H - 0.32), (2 * W, 0.16, 0.32), mat='metal_painted', tint=INK, collide=None)
        for x in (-9.75, -3.25, 0.0, 3.25, 9.75):
            L.box((x, D / 2, H - 0.3), (0.16, D, 0.3), mat='metal_painted', tint=INK, collide=None)


# ------------------------------------------------------------ the glass towards the street
def ridge_lines(L):
    """Two hair lines of light under the long beams, street to far wall: they lead to the mark and lift the floor below."""
    with glow(L, 'glow_far'):
        for x in (-CX, CX):
            for a, b in zip((0.6, CY[0] + 0.4, CY[1] + 0.4, CY[2] + 0.4), (CY[0] - 0.4, CY[1] - 0.4, CY[2] - 0.4, CY[3] - 0.4)):
                line(L, (x, (a + b) / 2, H - 0.806), b - a, 90, light=1.3, intensity=3.2, w=0.05)


def facade(L):
    fins = [-W + 2.0 * k for k in range(14)]
    top = 4.75
    with L.chunk('south'):
        o = dict(mat='metal_painted', tint=MID, collide=None, lm=0.5)
        for x in fins:
            z = 0.0 if abs(x) > VW + 0.01 else top
            xx = min(max(x, -W + 0.04), W - 0.04)
            L.box((xx, 0.18, z), (0.07, 0.42, H - z), bevel=0.012, **o)
        for a, b, z in ((-W, -VW - 0.3, MZ), (VW + 0.3, W, MZ), (-W, W, 8.7)):
            L.span((a, 0.0, z), (b, 0.24, z + 0.09), **o)
        for a, b in ((-W, -VW - 0.3), (VW + 0.3, W)):
            L.span((a, 0.0, 0), (b, 0.2, 0.12), mat='metal_brushed', collide=None, lm=0.5)
        for s in (-1, 1):                                    # the side walls run on into the street: they frame the city, and the eastern one
            L.box((s * (W + 0.2), -2.75, 0), (0.42, 5.5, H + 0.37), mat='marble_black', bevel=0.02, lm=0.35)     # keeps the searchlight out of the facade
        # the mouth of the vestibule: a black stone frame
        for s in (-1, 1):
            L.box((s * (VW + 0.15), -0.02, 0), (0.33, 0.64, top), mat='marble_black', bevel=0.02)
        L.box((0, -0.02, VH), (2 * VW, 0.64, top - VH), mat='marble_black', bevel=0.02)
    with panes(L):
        for a, b in ((-W, -VW - 0.3), (VW + 0.3, W)):
            L.glass_fixed(((a + b) / 2, 0.02, 0.0), b - a, top, '+y')
        L.glass_fixed((0, 0.02, top), 2 * W, H - top, '+y')
    # the city, coming in cold through all that glass
    L.area_light((0, -0.5, (top + H) / 2), (2 * W, H - top), '+y', col=CITY, light=290, group=1)
    for s in (-1, 1):
        L.area_light((s * 10.15, -0.5, 2.3), (5.6, 4.4), '+y', col=CITY, light=48, group=1)


# ------------------------------------------------------------ columns
def columns(L):
    """Four stones to a course, held off a dark core: the corners are shadow with one bright steel bead in it."""
    n, z0, top = 9, 0.3, H - 0.8
    ph = (top - 0.1 - z0) / n
    with L.kit() as col:
        L.box((0, 0, 0), (1.26, 1.26, 0.1), mat='metal_painted', tint=INK, collide=None, bevel=0.01, lm=0.5)
        L.box((0, 0, 0.1), (CS, CS, 0.17), mat='metal_brushed', collide=None, bevel=0.018, lm=0.8)
        L.box((0, 0, 0.27), (1.34, 1.34, top - 0.27), mat='metal_painted', tint=INK, collide=None, bevel=0.01, lm=0.35)
        for r in (0, 90, 180, 270):
            with L.at((0, 0, 0), r):
                for i in range(n):
                    L.box((0, -0.71, z0 + ph * i + 0.008), (1.2, 0.08, ph - 0.016), mat='marble_white', vary=0.045, uv='own', collide=None, bevel=0.01, lm=1.0 if i < 4 else 0.5)
                L.tube([(0.684, -0.684, 0.27), (0.684, -0.684, top)], 0.02, 6, caps=False, mat='metal_brushed', lm=0.3)
        L.collider((0, 0, 0), (CS, CS, H), surface='marble')
    with L.chunk('columns'):
        for x in (-CX, CX):
            for y in CY:
                L.place(col, (x, y, 0), chunk='columns')
    with glow(L):                                            # they stand on a line of light
        for x in (-CX, CX):
            for y in CY:
                for r in (0, 90, 180, 270):
                    with L.at((x, y, 0), r):
                        L.glow_panel((0, -0.633, 0.05), 1.22, 0.05, col=COLD, intensity=3.0, light=0.5)
    for x in (-CX, CX):
        for y in CY[:3]:
            for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                if x > 0 and y == CY[2] and dx > 0:          # the stair is there
                    continue
                L.cover((x + dx * 1.2, y + dy * 1.2, 0), (x - dx * 9, y - dy * 9), 'high')
        L.cover((x, CY[3] - 1.2, 0), (x, 40), 'high')
        L.cover((x, CY[3] + 1.2, 0), (x, 0), 'high')
        L.cover((x, CY[3] + 1.2, MZ), (x, 0), 'high')
        s = 1 if x > 0 else -1
        L.cover((x + s * 1.2, CY[3] + 0.3, MZ), (x - s * 9, CY[3] + 0.3), 'high')
        L.cover((x - s * 1.2, CY[3] + 0.3, MZ), (x + s * 9, CY[3] + 0.3), 'high')


# ------------------------------------------------------------ things to hide behind and fly into
def trough(L, loc, w=3.0, rot=None, leaves=30):
    """Low wall of white stone with something green in it: cover from both sides."""
    with L.at(loc, rot):
        d, h = 0.66, 0.98
        L.box((0, 0, 0), (w - 0.1, d - 0.1, 0.08), mat='metal_painted', tint=INK, collide=None, lm=0.5)
        n = max(1, round(w / 1.5))
        for i in range(n):
            L.box((-w / 2 + w * (i + 0.5) / n, 0, 0.08), (w / n - 0.012, d, h - 0.08), mat='marble_white', vary=0.05, uv='own', collide=None, bevel=0.014)
        L.box((0, 0, h - 0.012), (w - 0.14, d - 0.14, 0.02), mat='gravel', tint='#5a5148', collide=None, bevel=0, lm=0.4)
        for s in (-1, 1):
            L.box((0, s * (d / 2 - 0.035), h), (w - 0.012, 0.07, 0.035), mat='metal_brushed', collide=None, bevel=0.006, lm=0.6)
            L.box((s * (w / 2 - 0.041), 0, h), (0.07, d - 0.14, 0.035), mat='metal_brushed', collide=None, bevel=0.006, lm=0.4)
        blades(L, w - 0.3, d - 0.3, h, leaves)
        with glow(L):                                        # a line of light under the stone, both sides
            for r in (0, 180):
                with L.at((0, 0, 0), r):
                    L.glow_panel((0, -(d - 0.1) / 2 - 0.004, 0.045), w - 0.2, 0.035, col=COLD, intensity=3.0, light=0.45 * w)
        L.collider((0, 0, 0), (w, d, h + 0.08), surface='marble')
        for x in ((-w / 4, w / 4) if w > 2.4 else (0,)):
            for s in (-1, 1):
                L.cover((x, s * (d / 2 + 0.42), 0), (x, -s * 6))


def blades(L, w, d, z, n, lo=0.22, hi=0.5):
    """Upright sword leaves, in clumps."""
    u = L.rng.uniform
    for i in range(n):
        x, y = -w / 2 + w * (i + u(0.1, 0.9)) / n, u(-d / 2, d / 2)
        ln, lean, a = u(lo, hi), u(0.04, 0.22), u(0, 6.28)
        p = [(x + math.cos(a) * lean * t * t, y + math.sin(a) * lean * t * t, z + ln * t) for t in (0, 0.5, 1)]
        L.sweep([(-0.03, 0), (0, 0.007), (0.03, 0), (0, -0.007)], p, scale=[0.75, 1, 0.1], caps=False, mat='plaster', tint='#24503a', vary=0.35, shadow=False, lm=0.2, spin=u(0, 90))


def bench(L, loc, w=2.4, rot=None):
    """Black leather on a steel blade."""
    with L.at(loc, rot):
        L.box((0, 0, 0.33), (w, 0.56, 0.1), mat='leather', tint='#b9bcc6', collide=None, bevel=0.03)
        L.box((0, 0, 0.29), (w - 0.06, 0.5, 0.04), mat='metal_brushed', collide=None, bevel=0.008, lm=0.4)
        for s in (-1, 1):
            L.box((s * (w / 2 - 0.35), 0, 0), (0.05, 0.42, 0.29), mat='metal_brushed', collide=None, uvrot=90, lm=0.4)
        L.collider((0, 0, 0), (w, 0.56, 0.43), surface='fabric')


def screen_stand(L, loc, rot, id, w=2.7, h=2.4):
    """Freestanding sheet of glass in a steel foot: there to be gone through."""
    with L.at(loc, rot):
        L.box((0, 0, 0), (w + 0.12, 0.2, 0.07), mat='metal_brushed', collide=None, bevel=0.01, lm=0.6)
        for s in (-1, 1):
            L.box((s * (w / 2 + 0.03), 0, 0.07), (0.035, 0.09, 0.55), mat='metal_brushed', collide=None, bevel=0.006, uvrot=90, lm=0.4)
        L.glass((0, 0, 0.07), w, h, id=id)


def furniture(L):
    y1, y3 = 7.75, 15.25                                     # middles of the first two bays: a shaft passes over each
    with L.chunk('desk'):
        for i, (x, y) in enumerate(((-CX, y1), (CX, y1), (-CX, y3), (CX, y3))):
            screen_stand(L, (x, y, 0), '+x', f'screen{i + 1}')
        trough(L, (-3.35, 14.1, 0))
        trough(L, (3.35, 14.1, 0))
        trough(L, (10.0, 13.6, 0), 2.4, leaves=24)
        trough(L, (-9.6, 19.0, 0), 2.4, leaves=24)
        trough(L, (10.0, 5.4, 0), 2.4, leaves=24)
        trough(L, (-9.6, 4.6, 0), 2.4, leaves=24)
        for y in (8.6, 14.0):
            bench(L, (-9.9, y, 0), 2.4, '+x')
    L.prop('sculpture', (0, landing_y(SLOTS[1], 0), 0), 200)
