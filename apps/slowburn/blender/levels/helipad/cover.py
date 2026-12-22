"""What stands about on the pad: blast walls, flight cases, light towers, wind screens. All of it near the rim, six to eight
metres apart; the middle stays empty so that people can be thrown across it."""
import math

from .base import COAL, CX, CY, G, INK, L, PAD, SLATE, STEEL, WHITE, bar, girder, hazard, lattice, lettering, louvre, np, paint, painted_mark, rail

BLACK = paint('#23272f')


def on_pad(deg, r):
    """Polar setting-out from the middle of the pad: degrees anticlockwise from east."""
    return CX + r * math.cos(math.radians(deg)), CY + r * math.sin(math.radians(deg)), PAD


def facing(deg):
    """rot that turns a front (-y) towards the middle of the pad from compass angle deg."""
    return deg - 90


# ---------------------------------------------------------------- blast wall
def blast_wall(loc, w, rot):
    """Leaning deflector plate on buttresses, 1.1 m: the classic."""
    with L.at(loc, rot), L.style(mat='metal_painted', wet=0.6):
        h = 1.1
        sec = [(-0.26, 0), (0.22, 0), (0.22, 0.1), (0.06, h - 0.06), (-0.05, h - 0.06), (-0.17, 0.32), (-0.26, 0.12)]
        to_x = np.array([[0, 0, 1, -w / 2], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
        L.add(G.prism(sec, w, bevel=0.012).transformed(to_x), mat='metal_painted', tint=SLATE, collide=None, grime=0.25)
        L.box((0, 0.005, h - 0.06), (w + 0.04, 0.17, 0.06), tint=STEEL, collide=None, bevel=0.015)
        for i in range(4):
            x = -w / 2 + 0.05 + (w - 0.1) * i / 3
            L.add(G.prism([(0.06, 0), (0.36, 0), (0.36, 0.07), (0.1, h - 0.14), (0.0, h - 0.14)], 0.05, bevel=0.006).transformed(np.array([[0, 0, 1, x - 0.025], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)), tint=STEEL, collide=None, lm=0.4)
        L.neon_tube([(-w / 2 + 0.08, -0.03, h + 0.006), (w / 2 - 0.08, -0.03, h + 0.006)], '#a8f0ff', r=0.010, intensity=9, light=0.55, group=2, back=False)
        with L.at((0, -0.112, 0.44), (-13.5, 0, 0)):
            hazard((0, 0, 0), w - 0.5, 0.26, pitch=0.36)
        L.collider((0, 0.05, 0), (w + 0.04, 0.56, h), surface='metal')
        for x in (-w / 4, w / 4):
            L.cover((x, -0.72, 0), (x, 6))
            L.cover((x, 0.82, 0), (x, -6))


# ---------------------------------------------------------------- flight cases
def case(loc, size, rot=0, words=None, tint=None, latches=True):
    """Black case, aluminium edges, butterfly latches."""
    w, d, h = size
    with L.at(loc, rot), L.style(mat='metal_painted', wet=0.5):
        L.box((0, 0, 0.03), (w - 0.03, d - 0.03, h - 0.045), tint=tint or BLACK, collide=None, bevel=0.012, uv='own', vary=0.06)
        ringp = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
        for z in (0.03, h - 0.045, h * 0.62):
            t = 0.045 if z != h * 0.62 else 0.03
            L.sweep([(-0.02, 0), (0.008, 0), (0.008, t), (-0.02, t)], [(x, y, z) for x, y in ringp], 0.004, mat='metal_brushed', closed=True, up=(0, 0, 1), lm=0.3)
        for x, y in ringp:
            sx, sy = np.sign(x), np.sign(y)
            L.box((x - sx * 0.018, y - sy * 0.018, 0.02), (0.05, 0.05, h - 0.02), mat='metal_brushed', collide=None, bevel=0.012, lm=0.3)
        for x in (-w / 2 + 0.12, w / 2 - 0.12):
            for y in (-d / 2 + 0.12, d / 2 - 0.12):
                L.box((x, y, 0), (0.1, 0.1, 0.035), mat='rubber', collide=None, bevel=0.01, lm=0.2)
        if latches:
            for r in (None, '+y'):
                with L.at((0, 0, 0), r):
                    for x in (-w * 0.27, w * 0.27):
                        L.box((x, -d / 2 - 0.004, h * 0.62 - 0.05), (0.11, 0.016, 0.13), mat='metal_brushed', collide=None, bevel=0.005, lm=0.25, shadow=False)
                    L.box((0, -d / 2 - 0.004, h * 0.3), (0.2, 0.012, 0.13), mat='metal_painted', tint=INK, collide=None, bevel=0.004, lm=0.25, shadow=False)
        for r in ('+x', '-x'):  # short ends: recessed grip, and whose it is
            with L.at((0, 0, 0), r):
                L.box((0, -w / 2 + 0.004, h * 0.30), (0.24, 0.02, 0.15), mat='metal_brushed', collide=None, bevel=0.006, lm=0.25, shadow=False)
                L.box((0, -w / 2 - 0.004, h * 0.30 + 0.05), (0.17, 0.016, 0.04), mat='rubber', collide=None, bevel=0.006, lm=0.2, shadow=False)
                painted_mark((0, -w / 2 + 0.012, h * 0.68 + 0.04), min(0.26, h * 0.2))
        if words:
            lettering(words, (0, -d / 2 + 0.014, h * 0.13), min(0.2, h * 0.16))
        L.collider((0, 0, 0), (w, d, h), surface='metal')


def case_stack(loc, rot, kind):
    with L.at(loc, rot):
        if kind == 0:
            case((-0.75, 0.1, 0), (1.4, 0.9, 1.15), 3, 'AUDIT')
            case((0.72, 0.0, 0), (1.3, 0.85, 1.15), -4, 'WINDOWS 1-200')
            case((-0.5, 0.12, 1.15), (0.9, 0.7, 0.62), 11, 'WINDOWS 201-411')
            wide = 2.9
        elif kind == 1:
            case((-0.8, 0.0, 0), (1.2, 0.9, 1.7), -3, 'THIS WAY UP')
            case((0.42, 0.06, 0), (1.15, 0.85, 1.12), 5, 'OTHER WAY UP')
            case((1.5, -0.1, 0), (0.8, 0.8, 1.12), -9, 'LUNCH')
            wide = 3.1
        else:
            case((-0.68, 0.05, 0), (1.25, 0.9, 1.12), 6, 'PROPERTY OF')
            case((0.66, -0.04, 0), (1.3, 0.9, 1.12), -5, 'SOMEBODY')
            wide = 2.7
        for x in (-wide / 4, wide / 4):
            L.cover((x, -0.92, 0), (x, 6))
            L.cover((x, 0.98, 0), (x, -6))


# ---------------------------------------------------------------- light towers
def flood_head(at, aim, w=0.62, h=0.42, col='cold', intensity=15):
    """One lamp of a bank: finned box, bezel, glowing face. Draws only."""
    at, aim = np.asarray(at, float), np.asarray(aim, float)
    m = np.eye(4)
    m[:3, :3] = G.frame(G.unit(aim - at))
    m[:3, 3] = at
    with L.at(m):
        L.add(G.box((w, h, 0.12), 0.015), mat='metal_painted', tint=COAL, collide=None, lm=0.4)
        for i in range(5):
            L.box((-w / 2 + w * (i + 0.5) / 5, 0, -0.12), (0.012, h * 0.86, 0.07), mat='metal_painted', tint=COAL, collide=None, bevel=0.003, lm=0.2, shadow=False)
        for s in (-1, 1):
            L.box((0, s * (h / 2 - 0.015), 0.06), (w, 0.03, 0.05), mat='metal_brushed', collide=None, bevel=0.006, lm=0.25, shadow=False)
            L.box((s * (w / 2 - 0.015), 0, 0.06), (0.03, h - 0.06, 0.05), mat='metal_brushed', collide=None, bevel=0.006, lm=0.25, shadow=False)
        a, b = w / 2 - 0.035, h / 2 - 0.035
        L._emit(G.Geo(np.array([(-a, -b, 0.068), (a, -b, 0.068), (a, b, 0.068), (-a, b, 0.068)], float), np.tile((0, 0, 1.0), (4, 1)), None, [(0, 1, 2), (0, 2, 3)], np.tile((0, 0, 1.0), (4, 1))), col, intensity)


def light_tower(loc, rot, light=34, aim=(0, -7, 0)):
    """Trailer, telescopic mast, four lamps. Loud in real life; here it hums."""
    with L.at(loc, rot), L.style(mat='metal_painted', wet=0.6):
        body = paint('#b98c1c', 'plaster')
        L.box((0, 0, 0.2), (1.9, 0.95, 0.86), mat='plaster', tint=body, collide=None, bevel=0.04, grime=0.35, wet=0.4)
        L.box((0, 0, 1.06), (1.96, 1.01, 0.05), tint=STEEL, collide=None, bevel=0.015)
        L.box((0, 0, 0.1), (2.0, 0.7, 0.1), tint=COAL, collide=None, bevel=0.01, lm=0.4)
        for r in (None, '+y'):
            with L.at((0, 0, 0), r):
                louvre((-0.45, -0.46, 0.34), 0.8, 0.58, tint=COAL, pitch=0.1, depth=0.05)
                L.box((0.48, -0.482, 0.34), (0.72, 0.02, 0.58), mat='plaster', tint=body, collide=None, bevel=0.006, lm=0.4)
                L.box((0.76, -0.5, 0.58), (0.03, 0.03, 0.12), mat='metal_brushed', collide=None, bevel=0.005, lm=0.2)
                lettering('HIRED BY THE NIGHT', (0.44, -0.493, 0.76), 0.085, col=paint('#1d2129', 'plaster'))
        for s in (-1, 1):  # jacks
            for y in (-0.62, 0.62):
                bar((s * 0.8, 0, 0.15), (s * 1.0, y, 0.15), 0.035, tint=STEEL)
                bar((s * 1.0, y, 0.36), (s * 1.0, y, 0.03), 0.028, 'metal_brushed')
                L.cylinder((s * 1.0, y, 0), 0.085, 0.03, seg=10, tint=COAL, lm=0.3)
        for z0, z1, r in ((1.05, 2.7, 0.085), (2.6, 4.2, 0.062), (4.1, 5.55, 0.045)):
            L.cylinder((0, 0.1, z0), r, z1 - z0, seg=12, mat='metal_brushed', lm=0.4)
        L.tube([(0.1, 0.1, 1.1), (0.14, 0.14, 2.6), (0.1, 0.1, 4.0), (0.05, 0.1, 5.4)], 0.014, 5, mat='rubber', shadow=False)
        bar((-0.95, 0.1, 5.5), (0.95, 0.1, 5.5), 0.035, tint=STEEL)
        a = np.asarray(aim, float)
        for i, x in enumerate((-0.78, -0.27, 0.27, 0.78)):
            flood_head((x, -0.02, 5.5 + (0.0 if i % 2 else 0.03)), a + (x * 2.2, 0, 0), 0.46, 0.4, intensity=17)
        L.spot_light((0, -0.18, 5.5), tuple(a), 'cold', light=light, angle=92, size=0.35, glow=True, reach=15)
        L.lamp('beacon', (0, 0.1, 5.56), 'red', light=3.0, group=1)
        L.collider((0, 0, 0), (2.0, 1.1, 1.12), surface='metal')
        L.collider((0, 0.1, 1.1), (0.24, 0.24, 4.6), surface='metal')
        for x in (-0.5, 0.5):
            L.cover((x, -0.98, 0), (x, 6))
            L.cover((x, 0.98, 0), (x, -6))


# ---------------------------------------------------------------- wind screens
def wind_screen(loc, rot, n=2):
    """Glass on steel feet. It keeps the wind off until the first person goes through it."""
    with L.at(loc, rot), L.style(mat='metal_painted', wet=0.5):
        w, h = 1.42, 1.85
        for i in range(n + 1):
            x = (i - n / 2) * w
            L.box((x, 0, 0), (0.08, 0.1, h + 0.06), tint=STEEL, bevel=0.012)
            L.box((x, 0, 0), (0.16, 0.7, 0.05), tint=COAL, collide=None, bevel=0.012, lm=0.4)
        L.box((0, 0, 0.0), (n * w, 0.07, 0.12), tint=STEEL, collide='box', bevel=0.012)
        L.box((0, 0, h + 0.02), (n * w + 0.1, 0.09, 0.05), tint=STEEL, collide=None, bevel=0.012)
        for i in range(n):
            L.glass(((i - n / 2 + 0.5) * w, 0, 0.12), w - 0.09, h - 0.11)


# ---------------------------------------------------------------- the big one
KEY_AT = np.array([-12.35, 27.4, 13.0])  # held well clear of the platform, or the tower stands in its own light
KEY_TO = np.array([3.4, 15.6, PAD])


def flood_tower():
    """North-west corner, outside the rail: fourteen metres of lattice with a bank of eight, and vanes that cut its beam up."""
    foot = np.array([-13.9, 28.5, PAD - 0.3])
    with L.chunk('tower'), L.style(mat='metal_painted', wet=0.6):
        # bracket off the pad's edge
        for s in (-0.8, 0.8):
            u = np.array([math.cos(math.radians(45)), math.sin(math.radians(45)), 0]) * s
            girder((foot[0] + 1.3 + u[0], foot[1] - 1.3 + u[1], PAD - 0.55), (foot[0] - 0.75 + u[0], foot[1] + 0.75 + u[1], PAD - 0.55), 0.22, 0.42, COAL)
        with L.at(foot, 45):
            L.box((0, 0, 0), (1.9, 1.9, 0.16), mat='metal_plate', tint=paint('#4d5563', 'metal_plate'), collide='box', bevel=0.015)
        top = foot + (0, 0, 11.0)
        lattice(foot + (0, 0, 0.16), top, 1.35, 0.95, 0.06, 9, STEEL)
        L.collider(foot, (1.35, 1.35, 11), 0, surface='metal')
        L.ladder(foot + (0.0, -0.62, 0.2), 10.6, w=0.4, off=0.1, tint=paint('#6f7888'))
        # head
        with L.at(top):
            L.box((0, 0, 0), (1.7, 1.7, 0.07), mat='metal_plate', tint=paint('#4d5563', 'metal_plate'), collide=None, bevel=0.01)
            rail([(-0.8, -0.8, 0.07), (0.8, -0.8, 0.07), (0.8, 0.8, 0.07), (-0.8, 0.8, 0.07), (-0.8, -0.8, 0.07)], 0.95, solid=0, post=1.6)
            for s in (-1, 1):
                L.lamp('beacon', (s * 0.75, 0.75, 1.0), 'red', light=9.0, group=1)
        d = G.unit(KEY_TO - KEY_AT)
        rgt = G.unit(np.cross(d, (0, 0, 1.0)))
        up = np.cross(rgt, d)
        back = KEY_AT - d * 0.55
        for i in range(4):
            for j in range(2):
                q = back + rgt * (i - 1.5) * 0.74 + up * (j - 0.5) * 0.62
                flood_head(q, q + d, 0.68, 0.54, 'white', 26)
        for j in (-1, 0, 1):
            bar(back - d * 0.2 - rgt * 1.6 + up * j * 0.62, back - d * 0.2 + rgt * 1.6 + up * j * 0.62, 0.035, tint=STEEL)
        for i in (-1.55, 1.55):
            bar(back - d * 0.2 + rgt * i - up * 0.75, back - d * 0.2 + rgt * i + up * 0.75, 0.035, tint=STEEL)
        for i in (-0.6, 0.6):
            bar(top + (i * 0.5, 0, 0.1), back - d * 0.2 + rgt * i + (0, 0, 0), 0.04, tint=STEEL)
        # vanes: six thin plates 1.5 m in front of the lamp. They are why the beam comes down in blades.
        c = KEY_AT + d * 1.45
        for i, x in enumerate((-0.98, -0.62, -0.2, 0.17, 0.55, 0.93)):
            tilt = (0.0, 0.05, -0.04, 0.03, -0.05, 0.02)[i]
            a, b = c + rgt * (x + tilt) - up * 0.95, c + rgt * (x - tilt) + up * 0.95
            L.sweep(G.rect(0.045, 0.34), [a, b], 0.004, tint=COAL, up=tuple(d), lm=0.3)
        for s in (-1, 1):
            L.sweep(G.rect(0.05, 0.3), [c - rgt * 1.15 + up * s * 0.95, c + rgt * 1.15 + up * s * 0.95], 0.004, tint=COAL, up=tuple(d), lm=0.3)
            bar(c - rgt * 1.15 + up * s * 0.95, back - rgt * 1.5 + up * s * 0.6, 0.02, tint=STEEL)
            bar(c + rgt * 1.15 + up * s * 0.95, back + rgt * 1.5 + up * s * 0.6, 0.02, tint=STEEL)
    L.key_light(tuple(KEY_AT), tuple(KEY_TO), 'cold', light=820, angle=78, reach=56, shafts=1.0)


def windsock(loc):
    """Every pad has one. This one is having a hard night: it streams the way the rain goes (+x, -y)."""
    with L.at(loc), L.style(mat='metal_painted', wet=0.5):
        L.lathe([(0.16, 0), (0.16, 0.04), (0.07, 0.08), (0.05, 2.4), (0.035, 4.6), (0, 4.62)], seg=10, tint=STEEL, lm=0.4)
        L.lamp('beacon', (0, 0, 4.62), 'red', light=3.0, group=1)
        d = G.unit(np.array([0.92, -0.39, 0.0]))
        L.tube([np.array([0, 0, 4.3]) + d * 0.30 + (np.array([-d[1], d[0], 0]) * math.cos(a) + np.array([0, 0, 1.0]) * math.sin(a)) * 0.27 for a in np.linspace(0, math.tau, 14, endpoint=False)], 0.014, 5, closed=True, mat='metal_brushed', lm=0.2)
        for s in (-1, 1):
            bar((0, 0, 4.3 + s * 0.24), np.array([0, 0, 4.3 + s * 0.26]) + d * 0.30, 0.01, 'metal_brushed', seg=4)
        path = [np.array([0, 0, 4.3]) + d * (0.30 + t * 2.3) + (0, 0, -0.16 * t * t + 0.05 * math.sin(t * 9)) for t in np.linspace(0, 1, 11)]
        rad = [0.27 * (1 - 0.55 * t) * (1 + 0.05 * math.sin(t * 23)) for t in np.linspace(0, 1, 11)]
        for i in range(5):
            j = i * 2
            L.add(G.tube(path[j:j + 3], 1.0, 12, caps=False, scale=rad[j:j + 3]), mat='plaster', tint=paint('#d4561a', 'plaster') if i % 2 == 0 else WHITE, lm=0.4, uv='own')
            L.add(_inside(G.tube(path[j:j + 3], 0.97, 12, caps=False, scale=rad[j:j + 3])), mat='plaster', tint=paint('#6d2c10', 'plaster'), lm=0.2, uv='own', shadow=False)


def _inside(g):
    g.t, g.n = g.t[:, ::-1], -g.n
    return g


def cable_run(points, r=0.028, tint=None):
    """Somebody's extension lead, all the way across the deck."""
    p = G.spline([(*q, PAD + r * 0.8) for q in points], 7)
    L.tube(p, r, 6, mat='rubber', tint=tint, shadow=False, lm=0.3, wet=0.8)


def leads():
    cable_run([(9.9, 21.4), (8.9, 23.1), (9.0, 25.0), (7.3, 26.4), (5.9, 28.4), (4.6, 29.3)], 0.03)
    cable_run([(9.9, 21.1), (8.6, 22.6), (8.3, 25.3), (6.7, 27.2), (5.7, 28.9), (4.4, 29.6)], 0.022, None)
    cable_run([(-9.7, 22.2), (-8.4, 24.3), (-8.8, 26.4), (-6.6, 28.6), (-4.6, 29.2), (-3.6, 30.6)], 0.03)
    cable_run([(9.9, 20.4), (9.2, 18.6), (10.2, 16.8), (9.6, 15.9)], 0.022)
    with L.at((-6.3, 29.9, PAD), 60), L.style(mat='metal_painted', wet=0.5):  # hose reel
        for s in (-1, 1):
            L.lathe([(0.10, 0), (0.42, 0), (0.42, 0.03), (0.10, 0.03)], (0, s * 0.22, 0.46), (90, 0, 0), seg=18, tint=paint('#8c2620'), bevel=0.006, lm=0.3)
            bar((-0.32, s * 0.27, 0.0), (0, s * 0.27, 0.46), 0.022, tint=STEEL)
            bar((0.32, s * 0.27, 0.0), (0, s * 0.27, 0.46), 0.022, tint=STEEL)
        L.lathe([(0.12, 0), (0.33, 0.02), (0.35, 0.10), (0.33, 0.18), (0.35, 0.27), (0.33, 0.36), (0.12, 0.38)], (0, 0.19, 0.46), (90, 0, 0), seg=18, mat='rubber', lm=0.3)
        L.collider((0, 0, 0), (0.86, 0.6, 0.9), surface='metal')


def build():
    with L.chunk('cover'):
        windsock((-10.95, 8.95, PAD - 0.1))
        leads()
        blast_wall((-5.4, 10.0, PAD), 3.0, 14)
        blast_wall((5.4, 10.0, PAD), 3.0, -14)
        case_stack(on_pad(-28, 11.2), facing(-28), 0)
        case_stack(on_pad(40, 11.4), facing(40), 1)
        case_stack(on_pad(208, 11.2), facing(208), 2)
        blast_wall(on_pad(141, 11.0), 2.8, facing(141))
        light_tower(on_pad(3, 10.6), facing(3))
        light_tower(on_pad(172, 10.6), facing(172))
        for s in (-1, 1):
            wind_screen((s * 12.0, 17.4, PAD), 90, 3)
    flood_tower()
