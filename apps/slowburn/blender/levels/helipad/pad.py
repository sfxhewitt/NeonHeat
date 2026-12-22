"""The ramp, the gate and the landing pad: 28 m of black deck in the rain, a rail to fold over, a net to land in, a long way down."""
import math

from .base import APRON, COAL, CX, CY, G, INK, L, NET, PAD, PALE, R, SLATE, STEEL, WHITE, YELLOW, bar, clip, girder, hazard, lettering, louvre, np, oct_planes, octagon, paint, paint_on, plate, rail, side

RW, RY0, RY1 = 3.0, -1.0, 6.0  # half width of the ramp, foot and head
RAIL = 1.0
STAIR = (21.2, 22.8)  # gap in the east and west rails for the crew stairs


# ---------------------------------------------------------------- up
def ramp():
    ln, k = RY1 - RY0, PAD / (RY1 - RY0)
    deg = math.degrees(math.atan(k))
    z = lambda y: (y - RY0) * k
    to_x = np.array([[0, 0, 1, -RW], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
    with L.chunk('ramp'), L.style(mat='metal_painted', wet=0.8):
        L.add(G.prism([(RY0, 0), (0.1, -0.05), (RY1, PAD - 0.34), (RY1, PAD)], 2 * RW, bevel=0).transformed(to_x), mat='metal_plate', tint=paint('#474e5b', 'metal_plate'), wet=1, collide='hull', lm=1.0)
        for s in (-1, 1):
            # stringers, kerbs, and the light line that pulls you up
            L.sweep([(-0.09, -0.42), (0.09, -0.42), (0.09, 0.17), (-0.09, 0.17)], [(s * (RW + 0.09), 0.05, z(0.05)), (s * (RW + 0.09), RY1, PAD)], 0.012, tint=STEEL, up=(0, 0, 1))
            L.sweep([(-0.09, 0.0), (0.09, 0.0), (0.09, 0.17), (-0.09, 0.17)], [(s * (RW + 0.09), RY0, 0), (s * (RW + 0.09), 0.05, z(0.05))], 0.012, tint=STEEL, up=(0, 0, 1))
            rail([(s * (RW + 0.09), -0.1, z(-0.1) + 0.17), (s * (RW + 0.09), RY1 - 0.1, PAD + 0.17)], 0.92, mids=(0.45,))
            a, b = np.array([s * (RW - 0.012), RY0 + 0.05, 0.13]), np.array([s * (RW - 0.012), RY1, PAD + 0.12])
            L.neon_tube([a, b], 'cold', intensity=10, r=0.016, light=1.5, group=2, back=False)
        # painted arrows and treads
        for i in range(12):
            y = RY0 + 0.45 + i * 0.56
            L.box((0, y, z(y) + 0.001), (2 * RW - 0.5, 0.05, 0.012), (deg, 0, 0), mat='rubber', collide=None, bevel=0, wet=0.6, lm=0.3, shadow=False)
        for i in range(3):
            y = 0.7 + i * 1.7
            with L.at((0, y, z(y) + 0.004), (deg - 90, 0, 0)):
                w = 1.5 - 0.1 * i
                for s in (-1, 1):
                    q = [(0, 0.0), (s * w, -0.75), (s * w, -0.42), (0, 0.33)]
                    paint_on([(q, [])], tint=YELLOW, wet=0.7)
        # what carries it: two girders over the drop
        for x in (-2.2, 0, 2.2):
            L.sweep(G.rect(0.22, 0.4), [(x, 0.1, z(0.1) - 0.34), (x, RY1, PAD - 0.6)], 0.01, tint=COAL, up=(0, 0, 1), lm=0.3)


def gate():
    """Closed until the plant deck is quiet, closed again while the Auditor works. It sinks into the deck."""
    with L.chunk('ramp'), L.style(mat='metal_painted', wet=0.7):
        for s in (-1, 1):
            with L.at((s * (RW + 0.36), -1.3, 0)):
                L.box((0, 0, 0), (0.42, 0.46, 1.62), tint=COAL, bevel=0.03)
                L.box((0, 0, 1.62), (0.48, 0.52, 0.07), tint=STEEL, collide=None, bevel=0.015)
                for r in (None, '+y'):
                    with L.at((0, 0, 0), r):
                        hazard((0, -0.232, 0.12), 0.36, 0.9, pitch=0.24)
                L.lamp('beacon', (0, 0, 1.69), 'red', light=3.0, group=1)
        L.box((0, -1.3, 0.0), (2 * RW + 0.3, 0.3, 0.012), mat='metal_brushed', collide=None, bevel=0.003, shadow=False)
        L.box((0, -1.3, 0.004), (2 * RW + 0.24, 0.22, 0.011), mat='rubber', collide=None, bevel=0, shadow=False, lm=0.3)
    w, h = 2 * RW + 0.2, 1.5
    with L.gate('pad', (0, -1.3, 0), (w, 0.16, h), (0, 0, -h - 0.06), start='closed'), L.style(mat='metal_painted', wet=0.6, chunk='ramp'):
        L.box((0, 0, 0), (w, 0.12, h), tint=COAL, collide=None, bevel=0.02)
        for r in (None, '+y'):
            with L.at((0, 0, 0), r):
                hazard((0, -0.064, h - 0.42), w - 0.24, 0.3, pitch=0.42)
                for i in range(4):
                    L.box((-w / 2 + w * (i + 0.5) / 4, -0.07, 0.12), (w / 4 - 0.12, 0.03, h - 0.66), tint=SLATE, collide=None, bevel=0.012)
                lettering('PAD CLOSED', (-1.6, -0.09, 0.42), 0.36)
                lettering('IT IS NOT PERSONAL', (1.6, -0.09, 0.47), 0.22)
        L._emit(G.box((w - 0.1, 0.03, 0.03), 0).moved((0, 0, h + 0.012)), 'red', 10)


# ---------------------------------------------------------------- the deck itself
def surface():
    inner = 12.7
    with L.chunk('pad'), L.style(wet=1.0):
        L.mirrors.append((np.array([-R, CY - R, PAD]), np.array([R, APRON, PAD])))
        # one solid body under everything
        L.prism(octagon(R), 0.4, (0, 0, PAD - 0.45), bevel=0, mat='metal_painted', tint=INK, lm=0.1, collide=None)
        L.hull([(x, y, z) for x, y in octagon(R) for z in (PAD - 0.4, PAD)], 'metal')
        # landing area: 3 m sheets of black non-slip, each a shade different
        n = 9
        s = 2 * inner / n
        for i in range(n):
            for j in range(n):
                x, y = -inner + i * s, CY - inner + j * s
                q = clip([(x + 0.006, y + 0.006), (x + s - 0.006, y + 0.006), (x + s - 0.006, y + s - 0.006), (x + 0.006, y + s - 0.006)], oct_planes(inner - 0.006))
                if len(q) > 2:
                    plate(q, PAD, 0.05, 0.004, mat='asphalt', tint=(0.86, 0.92, 1.0), vary=0.10, lm=1.1, shadow=False)
        # border of tread plate, eight boards mitred at the corners
        a, b = octagon(inner), octagon(R - 0.02)
        for k in range(8):
            k1 = (k + 1) % 8
            plate([a[k], b[k], b[k1], a[k1]], PAD, 0.05, 0.004, mat='metal_plate', tint=paint('#3f4652', 'metal_plate'), vary=0.05, lm=1.0, shadow=False)
        paintwork(inner)
        # tie-down points and slot drains
        for r, m in ((4.6, 4), (8.9, 8)):
            for i in range(m):
                t = math.radians(360 / m * (i + 0.5))
                L.lathe([(0.15, 0), (0.15, 0.006), (0.11, 0.008), (0.10, 0.002), (0, 0.002)], (r * math.cos(t), CY + r * math.sin(t), PAD), seg=14, mat='metal_brushed', shadow=False, lm=0.3)
        for x in (-11.0, 11.0):
            for y in (15.2, 24.8):
                L.grate((x, y, PAD + 0.004), 0.3, 1.5, bars=4)


def ring(r0, r1, top, a0=0, a1=360, n=64, **kw):
    """Painted band."""
    m = max(2, round(n * (a1 - a0) / 360))
    for part in range(4 if a1 - a0 == 360 else 1):  # quarters, so that no outline has to close on itself
        q0, q1 = (a0 + part * 90, a0 + part * 90 + 90) if a1 - a0 == 360 else (a0, a1)
        k = m // 4 if a1 - a0 == 360 else m
        t = np.radians(np.linspace(q0, q1, k + 1))
        out = [(CX + r1 * math.cos(x), CY + r1 * math.sin(x)) for x in t] + [(CX + r0 * math.cos(x), CY + r0 * math.sin(x)) for x in t[::-1]]
        plate(out, top, 0.004, 0, mat='plaster', shadow=False, lm=0.4, **kw)


def paintwork(inner):
    """A pad for people who own the building: their square in the middle, the rest of us round the edge."""
    z = PAD + 0.0035
    red = paint('#a31b26', 'plaster')
    ring(7.0, 7.42, z, tint=WHITE, wet=0.8)
    # the square mark, broken at the corners where wheels have been
    s, w = 3.5, 0.62
    for k in range(4):
        with L.at((CX, CY, 0), 90 * k):
            plate([(-s, -s), (s - w - 0.12, -s), (s - w - 0.12, -s + w), (-s, -s + w)], z, 0.004, 0, mat='plaster', tint=red, shadow=False, lm=0.4, wet=0.8)
    for x in (-1.05, 1.05):
        plate([(x - 0.3, CY - 1.9), (x + 0.3, CY - 1.9), (x + 0.3, CY + 1.9), (x - 0.3, CY + 1.9)], z, 0.004, 0, mat='plaster', tint=WHITE, shadow=False, lm=0.4, wet=0.8)
    plate([(-0.75, CY - 0.3), (0.75, CY - 0.3), (0.75, CY + 0.3), (-0.75, CY + 0.3)], z, 0.004, 0, mat='plaster', tint=WHITE, shadow=False, lm=0.4, wet=0.8)
    # edge line, words along it, numbers in the corners
    a, b = octagon(inner - 0.35), octagon(inner - 0.62)
    for k in range(8):
        k1 = (k + 1) % 8
        plate([b[k], a[k], a[k1], b[k1]], z, 0.004, 0, mat='plaster', tint=YELLOW, shadow=False, lm=0.4, wet=0.8)
    # the tops of the letters point away from the middle, except at the ramp, where people come in
    for k, turn, t in ((6, 0, 'BY APPOINTMENT ONLY'), (2, 0, '7 TONNES. NO EXCEPTIONS.'), (0, -90, 'MIND THE EDGE'), (4, 90, 'MIND THE EDGE')):
        n = math.radians(k * 45)
        r = inner - (1.5 if k == 6 else 1.9)
        lettering(t, (CX + r * math.cos(n), CY + r * math.sin(n), PAD), 0.62, (-90, 0, turn), wet=0.8, col=WHITE)


def fascia():
    """The edge you see from below: deep channel, stencils, light under the lip."""
    with L.chunk('rim'), L.style(mat='metal_painted', wet=0.6):
        p = octagon(R)
        path = [(x, y, PAD) for x, y in p][::-1]  # clockwise: the shape's +x points outwards... to the left of travel it would be inside
        L.sweep([(-0.02, 0.012), (0.10, 0.012), (0.10, -0.12), (0.05, -0.16), (0.05, -0.42), (0.10, -0.46), (0.10, -0.56), (-0.02, -0.56)], [(x, y, PAD) for x, y in p], 0.012, tint=STEEL, up=(0, 0, 1), closed=True, lm=0.6)
        for k in range(8):
            a, b, n = side(k, R + 0.06)
            u = (b - a) / np.linalg.norm(b - a)
            m = (a + b) / 2
            deg = math.degrees(math.atan2(u[1], u[0]))
            for i in range(-3, 4):
                L.box((*(m + u * i * 1.62), PAD - 0.43), (0.09, 0.07, 0.3), deg, tint=COAL, collide=None, bevel=0.008, lm=0.3)
            with L.at((*m, PAD - 0.36), deg):
                if k in (5, 7):
                    lettering('KUROGANE HELIDECK 7', (0, -0.002, -0.02), 0.2, col=paint('#a31b26', 'plaster'))
        # girders below, seen from the ramp and through the net
        for x in (-5.2, 5.2):
            girder((x, 0.3, PAD - 0.95), (x, 31.5, PAD - 0.95), 0.5, 0.75, COAL, lm=0.2)
            girder((x, 0.3, -13.0), (x, 17.0, PAD - 1.2), 0.42, 0.42, COAL, lm=0.2)
        for y in (6.6, 13.3, 20, 26.7):
            half = min(R, (R / math.cos(math.pi / 8)) * 0.9 if abs(y - CY) < 7 else 9.5)
            girder((-half, y, PAD - 0.7), (half, y, PAD - 0.7), 0.3, 0.45, COAL, lm=0.2)
        for y0, y1 in ((0.3, 6.6), (6.6, 13.3)):
            bar((-5.2, y0, PAD - 1.0), (5.2, y1, PAD - 1.0), 0.07, tint=COAL, lm=0.2)
            bar((5.2, y0, PAD - 1.0), (-5.2, y1, PAD - 1.0), 0.07, tint=COAL, lm=0.2)
        del path


def edge_runs():
    """Stretches of rail round the pad: (points...). The gaps are the ramp, the crew stairs and the apron."""
    a = R - 0.14
    p = [np.array([x, y, PAD]) for x, y in octagon(a)]
    e0, e1 = (np.array([a, STAIR[0], PAD]), np.array([a, STAIR[1], PAD]))
    w0, w1 = (np.array([-a, STAIR[0], PAD]), np.array([-a, STAIR[1], PAD]))
    x = R * math.tan(math.pi / 8) - 0.14
    yn = APRON - 0.14
    return [
        [(RW + 0.1, CY - a, PAD), p[7], p[0], e0],
        [e1, p[1], p[2], (x, CY + a, PAD), (x, yn, PAD), (-x, yn, PAD), (-x, CY + a, PAD), p[3], p[4], w1],
        [w0, p[5], p[6], (-RW - 0.1, CY - a, PAD)],
    ]


def rim():
    with L.chunk('rim'), L.style(mat='metal_painted', wet=0.6):
        for run in edge_runs():
            rail(run, RAIL, toe=False)
        # lamps let into the border, and a continuous line in the lip that does the actual lighting
        for k in range(8):
            a, b, n = side(k, R - 0.62)
            u = (b - a) / np.linalg.norm(b - a)
            ln = float(np.linalg.norm(b - a))
            for i in range(6):
                q = a + u * ln * (i + 0.5) / 6
                if (k == 6 and abs(q[0]) < RW) or (k in (0, 4) and STAIR[0] - 0.1 < q[1] < STAIR[1] + 0.1) or k == 2:
                    continue
                L.lathe([(0.13, 0), (0.13, 0.018), (0.085, 0.03)], (*q, PAD), seg=12, mat='metal_brushed', shadow=False, lm=0.3)
                with L.at((*q, PAD)):
                    L._emit(G.lathe([(0.085, 0.03), (0.06, 0.05), (0, 0.055)], 12), '#c8f6ff', 14, group=2)
            a, b, n = side(k, R - 0.30)
            a3, b3 = np.array([*(a + u * 0.15), PAD + 0.035]), np.array([*(b - u * 0.15), PAD + 0.035])
            parts = [(a3, b3)]
            if k == 6:
                parts = [(a3, np.array([-RW - 0.25, a3[1], a3[2]])), (np.array([RW + 0.25, a3[1], a3[2]]), b3)]
            elif k == 0:
                parts = [(a3, np.array([a3[0], STAIR[0] - 0.1, a3[2]])), (np.array([a3[0], STAIR[1] + 0.1, a3[2]]), b3)]
            elif k == 4:
                parts = [(a3, np.array([a3[0], STAIR[1] + 0.1, a3[2]])), (np.array([a3[0], STAIR[0] - 0.1, a3[2]]), b3)]
            elif k == 2:
                parts = []
            for p, q in parts:
                L.sweep([(-0.05, 0), (0.05, 0), (0.05, 0.05), (0.03, 0.05), (0.03, 0.016), (-0.03, 0.016), (-0.03, 0.05), (-0.05, 0.05)], [p - (0, 0, 0.035), q - (0, 0, 0.035)], 0, tint=STEEL, up=(0, 0, 1), lm=0.4, shadow=False)
                L.neon_tube([p, q], '#a8f0ff', intensity=8, r=0.012, light=0.75, group=2, back=False, glow=True)


# ---------------------------------------------------------------- the net
def net():
    """Outriggers every 1.9 m and a rope net between them: people do get thrown off here, the insurers insisted."""
    with L.chunk('rim'), L.style(mat='metal_painted', wet=0.5, lm=0.3):
        w, z0, z1 = 1.75, PAD - 0.62, PAD - 0.34
        for k in (0, 1, 3, 4, 5, 6, 7):
            a, b, n = side(k, R + 0.1)
            u = (b - a) / np.linalg.norm(b - a)
            spans = [(a, b)]
            if k == 6:
                spans = [(a, np.array([-RW - 0.35, a[1]])), (np.array([RW + 0.35, a[1]]), b)]
            if k == 0:
                spans = [(np.array([a[0], STAIR[1] + 0.3]), b)]
            if k == 4:
                spans = [(a, np.array([a[0], STAIR[1] + 0.3]))]
            for p, q in spans:
                ln = float(np.linalg.norm(q - p))
                if ln < 1.2:
                    continue
                at = lambda s, t: np.array([*(p + u * s + n * w * t), z0 + (z1 - z0) * t])
                m = max(1, round(ln / 1.93))
                for i in range(m + 1):
                    s = ln * i / m
                    bar(at(s, -0.03), at(s, 1.0), 0.035, tint=STEEL)
                    bar(at(s, 0.55), at(s, 0) - (0, 0, 0.45), 0.02, tint=STEEL, seg=5)
                bar(at(0, 1), at(ln, 1), 0.035, tint=YELLOW, mat='plaster')
                rope = dict(mat='plaster', tint=NET, shadow=False, lm=0.15, caps=False, seg=3)
                for t in (0.08, 0.26, 0.44, 0.62, 0.80):
                    bar(at(0, t) + (0, 0, 0.03), at(ln, t) + (0, 0, 0.03), 0.011, **rope)
                g = max(2, round(ln / 0.34))
                for i in range(g):
                    s = ln * (i + 0.5) / g
                    bar(at(s, 0.0) + (0, 0, 0.035), at(s, 1.0) + (0, 0, 0.035), 0.011, **rope)
                c = at(ln / 2, 0.5)
                L.collider(c - (0, 0, 0.08), (ln, w, 0.14), (math.degrees(math.atan2(z1 - z0, w)) * -1, 0, math.degrees(math.atan2(u[1], u[0]))), 'fabric')


def crew_stairs():
    """East and west: steps down to the crew's landing. Trouble comes up here."""
    n, rise, run_ = 15, 2.6 / 15, 0.25
    y1 = STAIR[0]
    y0 = y1 - n * run_
    low = PAD - 2.6
    with L.chunk('rim'):
        with L.mirror(x=0), L.style(mat='metal_painted', wet=0.6, lm=0.6):
            x = R + 0.14 + 0.76
            L.slab((R + 0.08, STAIR[0] - 0.02), (R + 1.66, STAIR[1] + 0.12), PAD, 0.1, mat='metal_plate', tint=paint('#4d5563', 'metal_plate'), bevel=0.006)
            L.stairs((x, y0, low), 1.44, n, rise, run_, style='metal', tint=STEEL, nosing=None)
            L.slab((R + 0.08, 14.7), (R + 1.66, y0 + 0.02), low, 0.1, mat='metal_plate', tint=paint('#4d5563', 'metal_plate'), bevel=0.006)
            out = x + 0.78
            rail([(R + 0.1, STAIR[1] + 0.08, PAD), (out, STAIR[1] + 0.08, PAD), (out, y1, PAD), (out, y0, low + rise), (out, y0 - 0.05, low), (out, 14.74, low), (R + 0.1, 14.74, low)], 1.08, toe=False)
            # the cabin slung under the pad, with a door nobody can open from this side
            L.span((R - 2.2, 14.6, low - 0.1), (R + 0.02, y1 - 0.2, PAD - 0.46), 0.02, tint=SLATE, grime=0.3, wet=0.4)
            with L.at((R + 0.02, 15.7, low), '+x'):
                L.door((0, 0, 0), 0.95, 2.0, tint=paint('#7c2a22'), frame_tint=COAL, lamp='red')
            with L.at((R + 0.02, 18.6, low), '+x'):
                louvre((0, 0, 0.8), 1.3, 0.8, tint=STEEL)
            for y in (15.0, y0, STAIR[1] - 0.1):
                bar((out, y, (low if y < y0 + 0.1 else PAD) - 0.08), (R + 0.0, y, (low if y < y0 + 0.1 else PAD) - 1.1), 0.035, tint=STEEL)
            # bollard lamps mark the gap in the rail
            for y in (STAIR[0] - 0.28, STAIR[1] + 0.28):
                L.bollard((R - 0.42, y, PAD), 1.02, 0.07, light='amber', tint=COAL)


def apron():
    """The bit of deck the aircraft hangs off."""
    x = R * math.tan(math.pi / 8)
    with L.chunk('pad'), L.style(wet=1.0):
        y0 = CY + R
        L.span((-x, y0 - 0.02, PAD - 0.45), (x, APRON, PAD - 0.05), 0, mat='metal_painted', tint=INK, lm=0.1, collide=None)
        L.collider((0, (y0 + APRON) / 2, PAD - 0.4), (2 * x, APRON - y0 + 0.1, 0.4), surface='metal')
        for i in range(4):
            w = 2 * x / 4
            L.span((-x + i * w + 0.006, y0 - 0.012, PAD - 0.05), (-x + (i + 1) * w - 0.006, APRON, PAD), 0.004, mat='metal_plate', tint=paint('#3f4652', 'metal_plate'), vary=0.06, collide=None, shadow=False)
        L.span((-x - 0.08, y0, PAD - 0.56), (-x, APRON + 0.08, PAD + 0.012), 0.01, mat='metal_painted', tint=STEEL, collide=None)
        L.span((x, y0, PAD - 0.56), (x + 0.08, APRON + 0.08, PAD + 0.012), 0.01, mat='metal_painted', tint=STEEL, collide=None)
        L.span((-x, APRON, PAD - 0.56), (x, APRON + 0.08, PAD + 0.012), 0.01, mat='metal_painted', tint=STEEL, collide=None)


def build():
    ramp()
    gate()
    surface()
    fascia()
    rim()
    net()
    crew_stairs()
    apron()
