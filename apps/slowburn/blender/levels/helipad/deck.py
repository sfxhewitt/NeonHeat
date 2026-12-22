"""The plant deck: 22 x 14 m of wet roof between the stair head and the ramp, full of things to hide behind and things to
throw people into. Open edges east, south and north; a cooling tower in the middle keeps the pad a secret until the ramp."""
import math

from .base import COAL, G, INK, L, PALE, SLATE, STEEL, YELLOW, bar, face_plate, girder, hazard, lattice, lettering, louvre, np, paint, rail

X, Y = 11.0, -14.0
PLAT = 3.0  # height of the mast platform


def puddles(x, y, z):
    """Water stands along the walkway, in front of the ramp and in one long hollow to the east."""
    a = math.exp(-((x + 1.0) ** 2 / 14 + (y + 10.5) ** 2 / 5)) + math.exp(-((x - 4.5) ** 2 / 9 + (y + 6.8) ** 2 / 4)) + math.exp(-((x) ** 2 / 10 + (y + 2.2) ** 2 / 2)) + math.exp(-((x + 7) ** 2 / 5 + (y + 12.4) ** 2 / 2.5))
    return min(1.0, 0.74 + 0.4 * a)


def upstand(a, b, h=0.5, top=1.05):
    """Edge of a roof: concrete kerb, metal coping, rail. One plain collider."""
    a, b = np.array([*a, 0.0]), np.array([*b, 0.0])
    d = b - a
    ln = float(np.linalg.norm(d))
    deg = math.degrees(math.atan2(d[1], d[0]))
    with L.at((a + b) / 2, deg):
        L.box((0, 0, 0), (ln, 0.26, h), mat='concrete_panel', tint=paint('#6d7480', 'concrete_panel'), wet=0.6, collide=None, grime=0.4, bevel=0.02)
        L.box((0, 0, h), (ln + 0.02, 0.36, 0.05), mat='metal_painted', tint=STEEL, wet=0.7, collide=None, bevel=0.012)
        L.collider((0, 0, 0), (ln + 0.04, 0.26, top), surface='metal')
    up = (0, 0, h + 0.05)
    rail([a + up, b + up], top - h - 0.05, solid=0, mids=(0.24,), post=1.9)


def shell():
    with L.chunk('deck'), L.style(wet=0.8):
        L.floor((-X, Y), (X, 0), mat='asphalt', tint=(0.92, 0.97, 1.0), wet=puddles, divide=1.9, t=0.4)
        for i in range(1, 9):  # laps in the roofing felt
            L.box((-X + i * 22 / 9, Y / 2, 0), (0.09, 14, 0.005), mat='rubber', collide=None, bevel=0, wet=1, lm=0.4, shadow=False)
        upstand((X - 0.13, -11.2), (X - 0.13, 0))
        upstand((-X + 0.13, Y), (-X + 0.13, 0))
        upstand((-4.35, Y + 0.13), (5.1, Y + 0.13))
        upstand((-X, Y + 0.13), (-9.65, Y + 0.13))
        rail([(-10.74, -0.12, 0), (-3.4, -0.12, 0)], 1.05, toe=True)
        rail([(3.4, -0.12, 0), (10.74, -0.12, 0)], 1.05, toe=True)
        # raised walkway: chequer plate on battens, from the door to the ramp
        for lo, hi, n, ax in (((-7.7, -14.0), (-6.3, -11.0), 2, 1), ((-7.7, -11.0), (0.7, -9.6), 6, 0), ((-0.7, -9.6), (0.7, -1.55), 5, 1)):
            for i in range(n):
                a, b = np.array(lo, float), np.array(hi, float)
                s = (b[ax] - a[ax]) / n
                a[ax], b[ax] = lo[ax] + s * i + 0.008, lo[ax] + s * (i + 1) - 0.008
                L.span((*a, 0.012), (*b, 0.045), 0.006, mat='metal_plate', tint=paint('#59616e', 'metal_plate'), wet=0.9, collide=None, vary=0.10, shadow=False)
        for a, b in (((-7.66, -13.98), (-7.66, -9.64)), ((-6.34, -13.98), (-6.34, -11.04)), ((-7.66, -9.64), (-0.74, -9.64)), ((-6.34, -11.0), (0.66, -10.96)), ((0.66, -10.96), (0.66, -1.6)), ((-0.66, -9.6), (-0.66, -1.6))):
            d = np.subtract(b, a)
            L.box((*(np.add(a, b) / 2), 0.045), (float(np.hypot(*d)), 0.055, 0.003), math.degrees(math.atan2(d[1], d[0])), mat='plaster', tint=YELLOW, collide=None, bevel=0, wet=0.6, lm=0.3, shadow=False)
        # guide lamps let into its edge
        for x, y in ((-7.0, -12.6), (-5.2, -10.3), (-2.6, -10.3), (0, -8.2), (0, -5.6), (0, -3.0)):
            L.lathe([(0.075, 0), (0.075, 0.012), (0.05, 0.014)], (x, y, 0.045), seg=12, mat='metal_brushed', shadow=False, lm=0.2)
            with L.at((x, y, 0)):
                L._ring_light(0.05, 0.058, 0.02, 'cold', 9, 0.35, 2)
                L._emit(G.lathe([(0.05, 0.078), (0.0, 0.082)], 12), 'cold', 9, group=2)
        for x, y in ((3.4, -12.4), (-9.6, -9.9), (6.9, -5.2)):
            L.grate((x, y, 0.004), 0.7, 0.7, bars=7)


# ---------------------------------------------------------------- machinery
def drum(loc, r, h, tint, blades=6):
    """Fan stack on top of a cooler, looking straight up."""
    with L.at(loc):
        L.lathe([(r * 1.06, 0), (r * 1.02, h * 0.5), (r * 1.12, h), (r * 1.03, h), (r * 0.95, h * 0.5), (r * 0.98, 0.06)], seg=24, bevel=0.012, mat='metal_painted', tint=tint, wet=0.6)
        L.cylinder((0, 0, h * 0.25), r * 0.17, h * 0.4, seg=12, tint=COAL, lm=0.3)
        for i in range(blades):
            with L.at((0, 0, h * 0.5), i * 360 / blades + 9):
                L.add(G.box((r * 0.8, r * 0.34, 0.012), 0.003), (r * 0.55, 0, 0), (20, 0, 0), mat='metal_painted', tint=SLATE, lm=0.3)
        for q in (0.36, 0.68, 0.99):
            L.tube([(math.cos(a) * r * q, math.sin(a) * r * q, h + 0.012) for a in np.linspace(0, math.tau, 22, endpoint=False)], 0.008, 4, closed=True, mat='metal_brushed', lm=0.2, shadow=False)
        for a in (0, 45, 90, 135):
            c, s = math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r
            L.tube([(-c, -s, h + 0.012), (c, s, h + 0.012)], 0.008, 4, mat='metal_brushed', lm=0.2, shadow=False)


def cooling_tower():
    """The big one. It is in the way on purpose."""
    with L.at((-5.6, -6.9, 0)), L.style(mat='metal_painted', wet=0.5):
        w, d, h = 5.2, 2.6, 3.45
        L.box((0, 0, 0), (w + 0.12, d + 0.12, 0.16), mat='concrete', tint=paint('#6d7480', 'concrete'), collide=None, bevel=0.02)
        L.box((0, 0, 0.16), (w - 0.16, d - 0.16, h - 0.2), tint=INK, collide=None, lm=0.3)
        L.collider((0, 0, 0), (w, d, h + 0.1), surface='metal')
        for x in (-w / 2 + 0.07, 0, w / 2 - 0.07):
            for y in (-d / 2 + 0.07, d / 2 - 0.07):
                L.box((x, y, 0.16), (0.14, 0.14, h - 0.28), tint=STEEL, collide=None, bevel=0.012)
        L.box((0, 0, h - 0.12), (w + 0.1, d + 0.1, 0.16), tint=STEEL, collide=None, bevel=0.02, wet=0.8)
        for r in (None, '+y'):
            with L.at((0, 0, 0), r):
                for i, x in enumerate((-w / 4, w / 4)):
                    if r is None and i == 1:  # an access hatch instead of a louvre
                        L.panels((x, -d / 2 + 0.02, 0.2), w / 2 - 0.16, h - 0.36, cols=2, rows=2, t=0.05, mat='metal_painted', tint=SLATE, bolts=True, gap=0.03)
                        continue
                    louvre((x, -d / 2 + 0.05, 0.2), w / 2 - 0.16, h - 0.36, tint=SLATE, pitch=0.15)
        for r in ('+x', '-x'):
            with L.at((0, 0, 0), r):
                louvre((0, -w / 2 + 0.05, 0.9), d - 0.2, h - 1.1, tint=SLATE, pitch=0.15)
                L.box((0, -w / 2 + 0.03, 0.2), (d - 0.2, 0.06, 0.66), tint=COAL, collide=None)
        for x in (-w / 4, w / 4):
            drum((x, 0, h + 0.04), 0.98, 0.62, STEEL)
        # exhaust riser on its east end: taller than anything else on this deck
        with L.at((w / 2 + 0.62, 0.05, 0)):
            L.box((0, 0, 0), (1.12, 1.5, 0.16), mat='concrete', tint=paint('#6d7480', 'concrete'), collide=None, bevel=0.02)
            L.box((0, 0, 0.16), (0.98, 1.36, 5.0), mat='corrugated', tint=paint('#6d7684', 'corrugated'), collide=None, bevel=0.015, grime=0.3)
            L.collider((0, 0, 0), (1.0, 1.4, 5.2), surface='metal')
            for z in (0.5, 1.75, 3.0, 4.25, 5.06):
                L.box((0, 0, z), (1.06, 1.44, 0.07), tint=STEEL, collide=None, bevel=0.01)
            L.box((0, 0, 5.2), (1.3, 1.7, 0.10), tint=COAL, collide=None, bevel=0.02)
            for x in (-0.42, 0.42):
                for y in (-0.6, 0.6):
                    L.box((x, y, 5.12), (0.06, 0.06, 0.4), tint=STEEL, collide=None, bevel=0.006)
            L.box((0, 0, 5.5), (1.5, 1.9, 0.06), tint=STEEL, collide=None, bevel=0.015, wet=0.9)
            lettering('STEAM', (0, -0.72, 2.1), 0.3, rot=None)
            lettering('IT IS NOT MIST', (0, -0.72, 1.92), 0.1)
            L.lamp('beacon', (0, 0, 5.56), 'red', light=6.0, group=1)
        # the face you meet first
        lettering('COOLING 1', (1.28, -d / 2 - 0.036, 1.86), 0.42)
        lettering('IF IT STOPS, RUN', (1.28, -d / 2 - 0.036, 1.62), 0.13)
        hazard((0, -d / 2 - 0.062, 0.02), w + 0.1, 0.12, pitch=0.26)
        L.lamp('bulkhead', (0, -d / 2 - 0.02, 2.55), 'amber', light=2.6)
        L.fuse_box((2.05, -d / 2 - 0.03, 1.0), 0.42, 0.6, tint=PALE, cables=2)
        with L.at((-w / 2, 0, 0), '-x'):
            L.pipe([(-0.7, -0.2, 0.1), (-0.7, -0.2, 2.75)], 0.09, tint=PALE)
            L.conduit([(0.5, -0.02, 0.2), (0.5, -0.02, 2.4), (0.0, -0.02, 2.4)])


def tank(loc, r, h, tint, words, sub):
    with L.at(loc), L.style(mat='metal_painted', wet=0.55):
        L.lathe([(r + 0.08, 0), (r + 0.08, 0.14), (r, 0.18), (r, h * 0.33), (r + 0.03, h * 0.33 + 0.03), (r, h * 0.33 + 0.06), (r, h * 0.66), (r + 0.03, h * 0.66 + 0.03), (r, h * 0.66 + 0.06),
                 (r, h - 0.2), (r * 0.94, h - 0.06), (r * 0.7, h + 0.1), (r * 0.3, h + 0.18), (0, h + 0.2)], seg=28, bevel=0.01, tint=tint, collide=None)
        L.hull([(math.cos(a) * (r + 0.04), math.sin(a) * (r + 0.04), z) for a in np.radians(np.arange(0, 360, 36)) for z in (0, h + 0.1)], 'metal')
        L.lathe([(0.24, 0), (0.24, 0.1), (0.2, 0.14), (0, 0.14)], (0.3, 0.1, h + 0.12), seg=14, bevel=0.01, tint=STEEL, lm=0.3)
        with L.at((0, 0, 0), '-x'):  # writing wrapped by hand: one letter at a time round the barrel
            for text, z, k in ((words, h * 0.44, 0.34), (sub, h * 0.36, 0.11)):
                span = len(text) * k * 0.62
                for i, ch in enumerate(text):
                    if ch == ' ':
                        continue
                    a = ((i + 0.5) / len(text) - 0.5) * span / r
                    lettering(ch, (math.sin(a) * (r + 0.001), -math.cos(a) * (r + 0.001), z), k, math.degrees(a))


def fat_duct():
    """Low cover, the long way: supply air on short legs."""
    with L.at((3.9, -9.7, 0)), L.style(wet=0.5):
        ln = 4.4
        L.duct([(-ln / 2, 0, 0.66), (ln / 2, 0, 0.66)], 1.0, 0.84, tint=paint('#7f8794', 'corrugated'), step=1.08)
        L.collider((0, 0, 0), (ln, 1.0, 1.1), surface='metal')
        for s in (-1, 1):
            L.box((s * (ln / 2 + 0.02), 0, 0.2), (0.06, 1.12, 0.94), mat='metal_painted', tint=STEEL, collide=None, bevel=0.012)
            for x in (0.7, 1.75):
                L.box((s * x, 0, 0), (0.08, 0.92, 0.25), mat='metal_painted', tint=COAL, collide=None, bevel=0.01, lm=0.4)
        with L.at((-ln / 2 - 0.05, 0, 0.24), '-x'):
            louvre((0, 0, 0), 0.96, 0.8, tint=SLATE, pitch=0.12)
        hazard((0, -0.505, 0.86), 1.9, 0.14, pitch=0.22)
        lettering('LOW DUCT. LOWER YOUR HEAD.', (0.0, -0.508, 0.58), 0.12)
        for x in (-1.2, 1.2):
            L.cover((x, 0.95, 0), (x, -6))
            L.cover((x, -0.95, 0), (x, 6))


def condenser(loc, rot=0, words='A'):
    with L.at(loc, rot), L.style(mat='metal_painted', wet=0.6):
        w, d, h = 1.5, 1.05, 1.12
        t = paint('#8b929d')
        L.box((0, 0, 0.08), (w, d, h - 0.12), tint=t, bevel=0.025, collide=None)
        L.collider((0, 0, 0), (w, d, h), surface='metal')
        for x in (-0.55, 0.55):
            L.box((x, 0, 0), (0.1, d + 0.06, 0.09), tint=COAL, collide=None, bevel=0.01, lm=0.4)
        L.box((0, 0, h - 0.05), (w + 0.05, d + 0.05, 0.05), tint=SLATE, collide=None, bevel=0.012)
        for s in (-0.37, 0.37):
            with L.at((s, 0, h)):
                L.lathe([(0.34, 0), (0.34, 0.05), (0.30, 0.05), (0.29, 0.005)], seg=18, bevel=0.006, tint=COAL, lm=0.4)
                L.cylinder((0, 0, 0.0), 0.29, 0.006, seg=18, bevel=0, mat='rubber', lm=0.3)
                for a in range(4):
                    L.add(G.box((0.5, 0.11, 0.006), 0.001), (0, 0, 0.02), (0, 0, a * 45 + 10), tint=STEEL, lm=0.2, shadow=False)
                for q in (0.12, 0.22):
                    L.tube([(math.cos(a) * q, math.sin(a) * q, 0.05) for a in np.linspace(0, math.tau, 14, endpoint=False)], 0.006, 4, closed=True, mat='metal_brushed', lm=0.2, shadow=False)
        for r in (None, '+y'):
            with L.at((0, 0, 0), r):
                louvre((-0.26, -d / 2 + 0.03, 0.16), 0.86, 0.8, tint=SLATE, pitch=0.1)
                L.box((0.46, -d / 2 - 0.012, 0.2), (0.46, 0.03, 0.74), tint=t, collide=None, bevel=0.008)
                lettering(words, (0.46, -d / 2 - 0.028, 0.5), 0.3, col=paint('#20242c', 'plaster'))
        L.glow_panel((0.62, -d / 2 - 0.03, 0.88), 0.05, 0.03, col='acid', intensity=6, light=0.01)
        for s in (-1, 1):
            L.cover((0, s * (d / 2 + 0.42), 0), (0, -s * 6))


def manifold():
    """Pipes and valves on a frame: the first thing to get behind."""
    with L.at((-3.2, -12.1, 0), 90), L.style(mat='metal_painted', wet=0.6):
        w = 2.4
        for x in (-w / 2, 0, w / 2):
            L.box((x, 0, 0), (0.1, 0.34, 1.05), tint=STEEL, collide=None, bevel=0.012)
        for z in (0.18, 0.98):
            L.box((0, 0, z), (w + 0.1, 0.12, 0.09), tint=STEEL, collide=None, bevel=0.012)
        red, grn = paint('#8c2620'), paint('#2f5c52')
        L.pipe([(-w / 2 - 0.05, -0.02, 0.44), (w / 2 + 0.05, -0.02, 0.44)], 0.13, tint=red, clips=0)
        L.pipe([(-w / 2 - 0.05, 0.02, 0.76), (w / 2 + 0.05, 0.02, 0.76)], 0.11, tint=grn, clips=0)
        for x, z, t in ((-0.72, 0.44, red), (0.15, 0.76, grn), (0.82, 0.44, red)):
            for s in (-1, 1):
                L.cylinder((x, s * 0.12, z), 0.05, 0.12, (90 if s < 0 else -90, 0, 0), seg=8, tint=t, lm=0.3)
                L.tube([(x + math.cos(a) * 0.12, s * 0.25, z + math.sin(a) * 0.12) for a in np.linspace(0, math.tau, 12, endpoint=False)], 0.014, 5, closed=True, tint=YELLOW, mat='plaster', lm=0.3)
                bar((x - 0.12, s * 0.25, z), (x + 0.12, s * 0.25, z), 0.01, tint=YELLOW, mat='plaster', lm=0.3)
        L.box((0, 0, 0.13), (w - 0.1, 0.05, 0.86), mat='metal_plate', tint=paint('#4a515d', 'metal_plate'), collide=None, bevel=0.004)
        L.collider((0, 0, 0), (w + 0.12, 0.36, 1.1), surface='metal')
        for s in (-1, 1):
            for x in (-0.6, 0.6):
                L.cover((x, s * 0.6, 0), (x, -s * 6))


def switchgear():
    """Tall cover between the open floor and the tanks."""
    with L.at((5.9, -6.6, 0), 90), L.style(mat='metal_painted', wet=0.5):
        L.box((0, 0, 0), (1.9, 0.72, 0.12), mat='concrete', tint=paint('#6d7480', 'concrete'), collide=None, bevel=0.015)
        for i, x in enumerate((-0.6, 0, 0.6)):
            L.box((x, 0, 0.12), (0.58, 0.6, 1.95), tint=paint('#5b6674'), vary=0.06, collide=None, bevel=0.015, grime=0.3)
            for s, r in ((-1, None), (1, '+y')):
                with L.at((x, 0, 0), r):
                    L.box((0, -0.31, 0.2), (0.5, 0.02, 1.76), tint=paint('#667182'), collide=None, bevel=0.006)
                    L.box((0.19, -0.33, 1.0), (0.035, 0.03, 0.18), mat='metal_brushed', collide=None, bevel=0.006, lm=0.2)
                    L.vent((0, -0.32, 0.42), 0.36, 0.22, tint=COAL)
                    L.glow_panel((-0.12 + 0.06 * i, -0.332, 1.72), 0.14, 0.05, col=('acid', 'cyan', 'red')[i], intensity=5, light=0.03, fx='flicker' if i == 1 else 'steady')
        L.box((0, 0, 2.07), (1.98, 0.8, 0.06), tint=STEEL, collide=None, bevel=0.012, wet=0.8)
        L.collider((0, 0, 0), (1.9, 0.72, 2.12), surface='metal')
        with L.at((-0.6, -0.335, 1.42)):
            face_plate([(-0.09, -0.08), (0.09, -0.08), (0, 0.09)], 0.004, 0, mat='plaster', tint=YELLOW, lm=0.2)
        for s in (-1, 1):
            L.cover((0, s * 0.8, 0), (0, -s * 6), 'high')


def pipe_bridge():
    """Overhead: two mains and a cable tray cross the deck from the cooler to the tanks."""
    with L.style(mat='metal_painted', wet=0.4, lm=0.45):
        z = 3.55
        L.pipe([(-1.9, -7.3, z), (8.0, -7.3, z), (8.0, -7.3, 2.2), (8.3, -7.0, 2.2)], 0.15, tint=paint('#8c2620'), clips=2.4)
        L.pipe([(-1.9, -6.7, z), (8.4, -6.7, z), (8.4, -6.7, 2.9)], 0.12, tint=PALE, clips=2.4)
        for x in (2.6, 7.4):
            for y in (-7.75, -6.35):
                L.column((x, y, 0), z - 0.22, 0.15, 'steel', mat='metal_painted', tint=STEEL, trim_mat='metal_painted', trim_tint=COAL)
            girder((x, -8.0, z - 0.2), (x, -6.1, z - 0.2), 0.12, 0.16, STEEL)
            bar((x, -7.75, z - 0.9), (x, -7.1, z - 0.25), 0.025, tint=STEEL)
            bar((x, -6.35, z - 0.9), (x, -7.0, z - 0.25), 0.025, tint=STEEL)
        L.sweep([(-0.2, 0), (0.2, 0), (0.2, 0.08), (0.185, 0.08), (0.185, 0.012), (-0.185, 0.012), (-0.185, 0.08), (-0.2, 0.08)], [(-1.8, -7.95, z - 0.1), (7.6, -7.95, z - 0.1)], 0, tint=SLATE, up=(0, 0, 1))
        L.cables((-1.8, -7.95, z - 0.04), (7.6, -7.95, z - 0.04), 5, spread=0.12, sag=0.03)
        for x in (0.7, 5.2):  # lamps under the bridge: the only soft light on this deck
            L.lamp('tube', (x, -7.05, z - 0.2), 'cold', light=1.5, size=1.6, intensity=8, fx='flicker' if x > 5 else 'steady')


# ---------------------------------------------------------------- rooms on the roof
def riser_room():
    """South-east: a louvred box with a dark doorway. They keep the night shift in here."""
    x0, x1, y0, y1, h = 5.2, 11.0, -14.0, -11.3, 2.85
    with L.style(wet=0.45, grime=0.4, lm=0.6):
        o = dict(mat='corrugated', tint=paint('#525b69', 'corrugated'), bevel=0.008)
        L.wall((x0, y1), (x1, y1), h, 0.14, align='right', openings=[(2.0, 1.7, 2.25)], **o)
        L.wall((x0, y0), (x0, y1), h, 0.14, align='right', **o)
        L.wall((x1, y0), (x1, y1), h, 0.14, align='left', **o)
        L.wall((x0, y0), (x1, y0), h, 0.14, align='left', **o)
        L.slab((x0 - 0.15, y0 - 0.1), (x1 + 0.15, y1 + 0.3), h + 0.16, 0.16, mat='metal_painted', tint=STEEL, wet=0.8, bevel=0.02)
        with L.at((x0 + 2.0, y1, 0), '+y'), L.style(grime=0, mat='metal_painted'):
            for s in (-1, 1):
                L.box((s * 0.91, -0.03, 0), (0.12, 0.12, 2.3), tint=STEEL, collide=None, bevel=0.012)
            L.box((0, -0.03, 2.25), (1.94, 0.12, 0.12), tint=STEEL, collide=None, bevel=0.012)
            L.lamp('bulkhead', (0, -0.02, 2.56), 'red', light=2.4, group=None)
            lettering('NIGHT SHIFT', (-1.95, -0.006, 1.7), 0.26)
            lettering('KNOCK FIRST', (-1.95, -0.006, 1.5), 0.12)
            hazard((0, -0.12, 0.006), 1.7, 0.2, (-90, 0, 0), 0.24)
        with L.style(mat='metal_painted', grime=0):
            with L.at((x0, -12.7, 0), '-x'):
                louvre((0, 0, 1.2), 1.7, 1.2, tint=SLATE)
            for x in (6.6, 9.4):
                L.lathe([(0.22, 0), (0.22, 0.4), (0.38, 0.46), (0.38, 0.56), (0.14, 0.72), (0, 0.72)], (x, -12.7, h + 0.16), seg=16, bevel=0.01, tint=PALE, lm=0.5)
            L.box((10.86, -12.6, 0.0), (0.1, 2.3, 2.6), tint=COAL, collide=None, lm=0.3)
            L.lamp('bulkhead', (8.1, -13.86, 2.2), 'red', light=0.9, rot='+y')
            dish((9.9, -13.2, h + 0.16), 0.75, 200, 28)
            dish((8.2, -13.5, h + 0.16), 0.5, 150, 40)


def dish(loc, r, turn, tilt=30, tint=None):
    """Satellite dish on a stub mast; faces `turn` degrees round from -y."""
    with L.at(loc, turn), L.style(mat='metal_painted', tint=tint or PALE, wet=0.5, lm=0.5):
        bar((0, 0, 0), (0, 0, r * 1.05), 0.03, tint=STEEL)
        with L.at((0, -0.06, r * 1.1), (90 - tilt, 0, 0)):
            pts = [(r * q, r * 0.28 * q * q) for q in (0.05, 0.3, 0.55, 0.8, 1.0)]
            L.lathe([(0, -0.02)] + [(a, b - 0.02) for a, b in pts] + [(a * 0.985, b + 0.004) for a, b in pts[::-1]] + [(0, 0.004)], seg=20)
            for a in (90, 210, 330):
                bar((math.cos(math.radians(a)) * r * 0.9, math.sin(math.radians(a)) * r * 0.9, r * 0.24), (0, 0, r * 0.72), 0.008, tint=STEEL, seg=4)
            L.cylinder((0, 0, r * 0.68), r * 0.07, r * 0.14, seg=8, tint=COAL)


def booth():
    """North-east: pad control. Heated, glazed, about to be neither."""
    x0, x1, y0, y1, sill, head, h = 6.4, 10.62, -3.75, -0.55, 0.92, 2.35, 2.72
    with L.style(mat='metal_painted', wet=0.4, lm=0.7):
        t = paint('#535d6c')
        # low walls, posts and head beam; glass between
        L.span((x0, y0, 0), (x1, y0 + 0.14, sill), 0.012, tint=t, grime=0.4)
        L.span((x0, y0 + 0.14, 0), (x0 + 0.14, y0 + 1.6, sill), 0.012, tint=t, grime=0.4)
        L.span((x1 - 0.14, y0 + 0.14, 0), (x1, y1, head), 0.012, tint=t)
        L.span((x0, y1 - 0.14, 0), (x1 - 0.14, y1, head), 0.012, tint=t)
        for a, b in (((x0, y0), (x1, y0 + 0.16)), ((x0, y0 + 0.16), (x0 + 0.16, y1 - 0.14))):
            L.span((*a, head), (*b, h), 0.012, tint=STEEL)
        for x in (x0 + 0.05, x0 + 1.42, x0 + 2.8, x1 - 0.05):
            L.box((x, y0 + 0.07, sill), (0.1, 0.12, head - sill), tint=STEEL, bevel=0.01)
        L.box((x0 + 0.07, y0 + 1.6, 0), (0.14, 0.12, head), tint=STEEL, bevel=0.01)
        L.box((x0 + 0.07, y1 - 0.1, 0), (0.14, 0.14, head), tint=STEEL, bevel=0.01)
        L.box(((x0 + x1) / 2, y0 + 0.02, sill), (x1 - x0 + 0.06, 0.24, 0.04), mat='metal_brushed', collide=None, bevel=0.01)
        for i in range(3):
            L.glass((x0 + 0.735 + i * 1.38, y0 + 0.07, sill + 0.04), 1.26, head - sill - 0.05)
        L.glass((x0 + 0.07, y0 + 0.88, sill + 0.02), 1.3, head - sill - 0.03, '-x')
        # roof, tilted like a control tower's hat
        L.slab((x0 - 0.35, y0 - 0.4), (x1 + 0.2, y1 + 0.2), h + 0.16, 0.16, tint=COAL, wet=0.9, bevel=0.03)
        L.box(((x0 + x1) / 2, y0 - 0.41, h + 0.02), (x1 - x0 + 0.5, 0.03, 0.12), mat='metal_brushed', collide=None, bevel=0.006)
        L.neon_tube([(x0 - 0.3, y0 - 0.44, h + 0.0), (x1 + 0.15, y0 - 0.44, h + 0.0)], 'red', light=0.55, r=0.012, back=False)
        L.lamp('beacon', (x1 - 0.3, y1 - 0.3, h + 0.16), 'red', light=4.0, group=1)
        dish((x0 + 0.7, y1 - 0.5, h + 0.16), 0.55, 30, 35)
        for i, x in enumerate((7.9, 8.5, 9.1)):
            bar((x, y1 - 0.4, h + 0.16), (x, y1 - 0.4, h + 1.5 + 0.5 * i), 0.012, 'metal_brushed', seg=5)
        # inside
        L.slab((x0 + 0.14, y0 + 0.14), (x1 - 0.14, y1 - 0.14), 0.02, 0.02, mat='rubber', collide=None, bevel=0)
        L.box((8.55, y0 + 0.48, 0.0), (3.7, 0.6, 0.78), mat='metal_painted', tint=COAL, bevel=0.015)
        L.box((8.55, y0 + 0.5, 0.78), (3.8, 0.68, 0.045), mat='wood_dark', collide=None)
        with L.at((8.6, y1 - 0.14, 0)):
            for x, w, ht in ((-1.1, 1.0, 0.58), (0.05, 1.0, 0.58), (1.15, 0.9, 0.58)):
                screen_wall(x, 1.62, w, ht)
        for x in (7.5, 8.6, 9.7):
            L.box((x, y0 + 0.46, 0.825), (0.5, 0.18, 0.03), tint=INK, collide=None, bevel=0.006, lm=0.4)
            for j in range(4):
                L.glow_panel((x - 0.15 + j * 0.1, y0 + 0.46, 0.858), 0.035, 0.035, col=('red', 'amber', 'cyan', 'acid')[(j + int(x)) % 4], intensity=4, light=0, tilt=-90)
        L.lamp('pendant', (7.7, -2.0, h), 'warm', light=3.2, drop=0.35, size=0.8)
        L.lamp('pendant', (9.4, -2.0, h), 'warm', light=3.2, drop=0.35, size=0.8)
        with L.at((x0, 0, 0), '-x'):
            lettering('PAD CONTROL', (2.95, -0.004, 0.42), 0.22)
        L.cover((8.4, y0 - 0.6, 0), (8.4, 4), 'low')
        L.cover((7.4, y0 + 1.2, 0), (7.4, -9), 'low')


def screen_wall(x, z, w, h):
    """Radar, weather, and the canteen menu: drawn with light instead of pictures."""
    with L.at((x, -0.03, z)):
        L.box((0, 0.0, -h / 2 - 0.03), (w + 0.06, 0.05, h + 0.06), tint=INK, collide=None, bevel=0.008, lm=0.3)
        L.glow_panel((0, -0.03, 0), w, h, col='#0b4a66', intensity=1.1, light=0.5)
        for i in range(5):
            L._emit(G.box((w * (0.25 + 0.6 * ((i * 37) % 10) / 10), 0.002, 0.018), 0).moved((-w * 0.05, -0.034, h * (0.34 - 0.16 * i))), 'cyan', 5)


def mast():
    """North-west: a lattice mast on a platform. The best view on the roof, and somebody with a rifle likes it."""
    x0, x1, y0, y1 = -10.86, -7.9, -3.7, -0.5
    with L.style(mat='metal_painted', wet=0.6):
        L.slab((x0, y0), (x1, y1), PLAT, 0.09, mat='metal_plate', tint=paint('#4d5563', 'metal_plate'), bevel=0.008)
        for y in (y0 + 0.06, y1 - 0.06):
            girder((x0, y, PLAT - 0.2), (x1, y, PLAT - 0.2), 0.1, 0.22, STEEL)
        for x in (x0 + 0.05, (x0 + x1) / 2, x1 - 0.05):
            girder((x, y0, PLAT - 0.18), (x, y1, PLAT - 0.18), 0.1, 0.18, STEEL)
        for x in (x0 + 0.1, x1 - 0.1):
            for y in (y0 + 0.1, y1 - 0.1):
                L.column((x, y, 0), PLAT - 0.3, 0.16, 'steel', mat='metal_painted', tint=STEEL, trim_mat='metal_painted', trim_tint=COAL)
        for a, b in (((x1 - 0.1, y0 + 0.1), (x1 - 0.1, y1 - 0.1)), ((x0 + 0.1, y1 - 0.1), (x1 - 0.1, y1 - 0.1))):
            bar((*a, 0.3), (*b, PLAT - 0.35), 0.02, tint=STEEL)
            bar((*a, PLAT - 0.35), (*b, 0.3), 0.02, tint=STEEL)
        L.stairs((x0 + 0.7, y0 - 17 * 0.277, 0), 1.3, 17, PLAT / 17, 0.277, style='metal', tint=STEEL, nosing=None)
        for x in (x0 + 0.02, x0 + 1.36):  # both sides: the parapet on the left stops at waist height, the stairs do not
            rail([(x, y0 - 17 * 0.277 + 0.1, PLAT / 17), (x, y0 - 0.1, PLAT)], 1.05, solid=0.1)
        rail([(x0 + 1.4, y0 + 0.05, PLAT), (x1 - 0.05, y0 + 0.05, PLAT), (x1 - 0.05, y1 - 0.05, PLAT), (x0 + 0.05, y1 - 0.05, PLAT), (x0 + 0.05, y0 + 0.05, PLAT)], 1.05, toe=True)
        L.cover((x1 - 0.75, y0 + 0.75, PLAT), (0, -9), 'low')
        L.cover((x1 - 0.7, y0 + 1.7, PLAT), (4, -4), 'low')
        # the mast itself
        foot, top = np.array([x0 + 0.62, y1 - 0.62, PLAT]), np.array([x0 + 0.62, y1 - 0.62, 12.6])
        lattice(foot, top, 0.7, 0.34, 0.035, 11, STEEL)
        L.collider(foot, (0.7, 0.7, 2.4), surface='metal')
        L.ladder(foot + (0.0, -0.36, 0), 9.2, w=0.34, off=0.1, tint=paint('#6f7888'))
        bar(top, top + (0, 0, 2.6), 0.022, 'metal_brushed')
        for z, k in ((5.9, 0.36), (9.1, 0.28), (12.6, 0.2)):
            for s in (-1, 1):
                L.lamp('beacon', (foot[0] + s * (k + 0.12), foot[1] - 0.1, z), 'red', light=7.0 if z < 7 else 3.5, group=1)
                bar((foot[0], foot[1] - 0.1, z - 0.02), (foot[0] + s * (k + 0.2), foot[1] - 0.1, z - 0.02), 0.02, tint=STEEL)
        with L.at((foot[0] + 0.25, foot[1] - 0.3, 7.2)):
            dish((0, 0, 0), 0.6, 25, 12)
        with L.at((foot[0] - 0.1, foot[1] - 0.3, 10.2)):
            dish((0, 0, 0), 0.45, -30, 8)
        for i, a in enumerate((20, 140, 260)):  # panel aerials
            with L.at((foot[0], foot[1], 8.2), a):
                L.box((0, -0.5, 0), (0.2, 0.1, 1.5), tint=PALE, collide=None, bevel=0.03, lm=0.4)
                bar((0, -0.2, 0.4), (0, -0.46, 0.4), 0.018, tint=STEEL)
                bar((0, -0.2, 1.1), (0, -0.46, 1.1), 0.018, tint=STEEL)
        for q in ((-3.3, -0.4, 0.6), (-10.85, -13.6, 0.6), (-8.2, -0.3, 1.0)):
            L.cable(top - (0, 0, 0.6), q, 0.35, 0.008, n=8, mat='metal_brushed')
        for x, w in ((-10.05, 0.85), (-9.2, 0.8)):
            L.box((x, y1 - 0.38, PLAT), (w, 0.55, 1.75), tint=paint('#4c5665'), vary=0.08, bevel=0.02, grime=0.2)
            with L.at((x, y1 - 0.655, PLAT)):
                L.vent((0, 0, 1.4), w * 0.7, 0.3, tint=COAL)
                L.glow_panel((-0.12, -0.006, 1.05), 0.2, 0.05, col='cyan' if x < -9.5 else 'red', intensity=4, light=0.05)
        # cabinets underneath: what the guards wait behind
        for i, y in enumerate((-3.1, -2.45, -1.8)):
            L.box((x1 - 0.36, y, 0), (0.55, 0.6, 1.95), tint=paint('#4c5665'), vary=0.08, bevel=0.015, grime=0.3)
            with L.at((x1 - 0.085, y, 0), '+x'):
                L.vent((0, 0, 1.55), 0.4, 0.3, tint=COAL)
                L.box((0.2, -0.012, 0.9), (0.03, 0.024, 0.2), mat='metal_brushed', collide=None, bevel=0.006, lm=0.2)
                L.glow_panel((-0.12, -0.006, 1.2), 0.2, 0.05, col=('acid', 'red', 'cyan')[i], intensity=4, light=0.05)


def clutter():
    with L.style(mat='metal_painted', wet=0.6):
        for x, y, h in ((-9.9, -11.9, 0.9), (3.2, -13.3, 0.75), (10.2, -4.4, 0.9)):  # goose-neck vents, tight to the edges
            L.tube([(x, y, 0), (x, y, h), (x + 0.32, y, h), (x + 0.32, y, h - 0.24)], 0.1, 10, elbow=0.16, tint=PALE, collide=None)
            L.collider((x + 0.1, y, 0), (0.5, 0.3, 1.1), surface='metal')
        L.conduit([(-4.3, -13.7, 0.4), (0.4, -13.7, 0.4), (0.4, -13.7, 0.4)], 0.02)
        for x in (-2.6, 1.4):
            L.lamp('bulkhead', (x, -13.72, 0.32), 'amber', light=0.7, rot='+y')
        for y in (-10.6, -5.4):
            L.lamp('bulkhead', (-10.72, y, 0.32), 'amber', light=0.7, rot='+x')


def build():
    shell()
    with L.chunk('plant'):
        cooling_tower()
        tank((9.35, -6.35, 0), 1.08, 2.7, paint('#6b7687'), 'WATER', 'MOSTLY')
        tank((9.35, -9.15, 0), 1.08, 2.7, paint('#6b7687'), 'FOAM', 'NOT THE FUN SORT')
        fat_duct()
        condenser((-2.5, -4.1, 0), 0, 'B2')
        condenser((2.7, -4.1, 0), 0, 'B3')
        manifold()
        switchgear()
        pipe_bridge()
        clutter()
    with L.chunk('rooms'):
        riser_room()
        booth()
        mast()
