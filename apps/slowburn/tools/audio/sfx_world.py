"""Things that break, land, ring and blow up."""
from parts import *  # noqa: F401,F403
from nhdsp import *  # noqa: F401,F403
from sfx_guns import finish, layer


# ================================================================== glass
def shard(r, n, t0, f, amp, t60, pan=0.0, k=4):
    """One splinter hitting something: a handful of clear partials, no two alike."""
    ra = np.array([1, 1.71, 2.32, 3.05, 4.25])[:k] * (1 + 0.05 * r.uniform(-1, 1, k))
    a = amp * np.array([1, 0.7, 0.5, 0.32, 0.2])[:k] * r.uniform(0.4, 1.0, k)
    return dict(t0=np.full(k, t0), f=f * ra, d=t60 * ra ** -0.75, a=a, pan=np.full(k, pan))


def shards(r, n, events):
    """Sum a cloud of splinters. events: [(t, f, amp, t60, pan)]."""
    S = [shard(r, n, *e[:1], *e[1:4], pan=e[4] if len(e) > 4 else 0.0) for e in events]
    if not S:
        return np.zeros(n)
    c = {k: np.concatenate([s[k] for s in S]) for k in S[0]}
    return modes(n, c['f'], c['d'], c['a'], t0=c['t0'], pan=c['pan'], r=r)


def cloud(r, n, count, t0, tau, f1, f2, a, t60, late=0.0, amp_tau=0.35, power=1.6):
    """Random splinters: arrival times thin out with tau; pieces that fall later are smaller and higher."""
    ev = []
    for _ in range(count):
        t = t0 + r.exponential(tau)
        u = r.random()
        f = f1 * (f2 / f1) ** (u ** 0.8)
        g = a * r.random() ** power * np.exp(-t / amp_tau) * (f1 / f) ** 0.25
        ev.append((t, f * (1 + late * t), g, t60 * r.uniform(0.5, 1.5) * (f1 / f) ** 0.35))
        # a splinter bounces once or twice
        if r.random() < 0.35:
            d = r.uniform(0.03, 0.11)
            ev.append((t + d, f * r.uniform(1.0, 1.02), g * 0.45, t60 * 0.8))
            if r.random() < 0.5:
                ev.append((t + d * 1.62, f * r.uniform(1.0, 1.02), g * 0.22, t60 * 0.7))
    return shards(r, n, [e for e in ev if e[0] < n / SR - 0.01])


def pane_crack(n, r, p=1.0, g=1.0):
    """The instant it goes: tensile snap, plate flexing, air."""
    y = blast(n, 0.00016) * 0.9 + blast(n, 0.0007) * 0.5
    y += layer(n, r, 5000, 17000, 0.010, 0.62) + layer(n, r, 1800, 7000, 0.018, 0.60)
    y += layer(n, r, 300, 1500, 0.026, 0.55) + thump(n, 400 * p, 165 * p, 0.014, 0.032, 1.6) * 0.70
    y += ring(n, r, 620 * p, GLASS, 0.10, 0.4, 0.4, 0.06) * 0.5
    return y * g


@fx('glass.crack', 4, loud=-15, maxlen=0.42)
def glass_crack(r, v):
    """A hole and a spider web: snap, then three or four little creaks as it runs."""
    n = N(0.5)
    y = pane_crack(n, r, r.uniform(1.1, 1.4)) * 0.9
    y *= dec(n, 0.05, 0, 0.004) * 0.6 + 0.4
    t = 0.018
    for _ in range(int(r.integers(4, 7))):
        t += r.uniform(0.012, 0.045)
        y += (click(n, r, r.uniform(4500, 8000), 0.0012, t) * 0.55 + ring(n, r, r.uniform(1500, 3200), GLASS, 0.07, 0.3, 0.5, 0.05, t) * 0.32) * np.exp(-t / 0.12)
    y += cloud(r, n, 14, 0.02, 0.09, 3200, 9500, 0.30, 0.10)
    return finish(y, 1.2, 160, push=2.5)


def shatter(r, n, size, count, burst_count, f1, f2, t60, tau, floor, p=1.0):
    """size 0..1. Three acts: the snap, the sheet coming down, the tinkle."""
    y = pane_crack(n, r, p, 1.0)
    # act two: dense bed, the roar of hundreds of pieces rubbing past each other
    t = tt(n)
    bed_env = np.clip(t / 0.006, 0, 1) * np.exp(-t / (0.05 + 0.16 * size))
    grain = 0.35 + 0.65 * np.clip(lp(np.abs(white(n, r)), 90, 1) / 0.8, 0, 2) ** 2
    y += bp(white(n, r), 3000, 15000, 2) / 0.6 * bed_env * grain * (0.20 + 0.10 * size)
    y += bp(white(n, r), 1200, 5000, 1) / 0.5 * bed_env * grain * (0.07 + 0.10 * size)
    y += cloud(r, n, burst_count, 0.002, 0.03 + 0.05 * size, f1, f2, 0.55, t60 * 0.7, amp_tau=0.25)
    # act three: pieces reach the floor
    y += cloud(r, n, count, floor, tau, f1 * 1.15, f2 * 1.1, 0.50, t60, late=0.12, amp_tau=0.42 + 0.5 * size, power=2.1)
    if size > 0.3:  # slabs
        ev = [(floor * r.uniform(0.7, 1.5) + i * r.uniform(0.02, 0.09), r.uniform(700, 1500), r.uniform(0.25, 0.6) * size, r.uniform(0.09, 0.2)) for i in range(int(3 + 7 * size))]
        y += shards(r, n, ev)
        k = ev[0][0]
        y += thump(n, 210, 95, 0.02, 0.05, 1.6, t0=k) * 0.35 * size
    return y


@fx('glass.small', 4, loud=-13, maxlen=0.85)
def glass_small(r, v):
    n = N(1.0)
    y = shatter(r, n, 0.1, 46, 40, 2600, 10500, 0.11, 0.17, 0.10, r.uniform(1.2, 1.5))
    return finish(y, 1.15, 180, push=3)


@fx('glass.mid', 4, loud=-11, maxlen=1.35)
def glass_mid(r, v):
    n = N(1.8)
    y = shatter(r, n, 0.5, 120, 110, 1900, 10500, 0.15, 0.32, 0.19, r.uniform(0.95, 1.15))
    return finish(y, 1.2, 110, push=4)


@fx('glass.big', 3, loud=-9, maxlen=2.1)
def glass_big(r, v):
    """A shop window: the frame booms, sheets drop, and it goes on ringing after you have left."""
    n = N(3.0)
    y = shatter(r, n, 1.0, 230, 220, 1500, 11000, 0.19, 0.52, 0.27, r.uniform(0.8, 0.95))
    y += thump(n, 190, 62, 0.03, 0.11, 1.8) * 0.9
    k = N(r.uniform(0.045, 0.07))
    y[k:] += pane_crack(n, r, 0.9, 0.55)[:n - k]
    y += layer(n, r, 200, 1000, 0.075, 0.62)
    return finish(y, 1.3, 60, push=4.5, rel=0.03, phone=0.5)


# ================================================================== bullet impacts by surface
def chip(n, r, T, crack, thud, g_thud, crumb, eq_push=3.0, extra=None, lo=90, drive=1.3):
    y = blast(n, T) * 0.8 + blast(n, T * 3.5) * 0.5
    y += layer(n, r, crack[0], crack[1], crack[2], crack[3])
    y += thump(n, thud[0], thud[1], 0.010, thud[2], 1.6) * g_thud
    y += crumbs(n, r, crumb[0], crumb[1], crumb[2], crumb[3], 0.006, crumb[4], 2.2) * crumb[5]
    if extra is not None:
        y += extra
    return finish(y, drive, lo, push=eq_push)


@fx('hit.concrete', 4, loud=-14, maxlen=0.34)
def hit_concrete(r, v):
    n = N(0.4)
    p = r.uniform(0.9, 1.12)
    e = layer(n, r, 300 * p, 1100 * p, 0.014, 0.5) + ring(n, r, 510 * p, WOOD, 0.04, 0.5, 0.7, 0.08) * 0.4
    e += gas(n, r, 3800, 700, 0.06, 0.07, 0.006) * 0.10
    return chip(n, r, 0.0003, (1200, 7000, 0.010, 0.62), (300 * p, 120 * p, 0.026), 0.75, (1500, 0.09, 1600, 9000, 0.0018, 0.8), extra=e)


@fx('hit.marble', 4, loud=-14, maxlen=0.4)
def hit_marble(r, v):
    n = N(0.5)
    p = r.uniform(0.9, 1.12)
    e = ring(n, r, 1750 * p, GLASS, 0.075, 0.35, 0.5, 0.06, m=5) * 0.55 + layer(n, r, 500, 1800, 0.010, 0.45)
    e += cloud(r, n, 16, 0.03, 0.10, 2600, 8000, 0.28, 0.035)
    return chip(n, r, 0.0002, (2200, 11000, 0.008, 0.62), (340 * p, 150 * p, 0.022), 0.6, (1300, 0.10, 2500, 12000, 0.0012, 0.7), extra=e)


@fx('hit.metal', 5, loud=-14, maxlen=0.55)
def hit_metal(r, v):
    n = N(0.7)
    p = [1.0, 1.24, 0.82, 1.43, 0.68][v % 5] * r.uniform(0.97, 1.03)
    e = ring(n, r, 560 * p, STEEL, 0.42, 0.35, 0.55, 0.05) * 0.62
    e += crumbs(n, r, 1200, 0.05, 5000, 15000, 0.004, 0.0010, 2.0) * 0.45  # sparks
    return chip(n, r, 0.0002, (2500, 12000, 0.006, 0.55), (330 * p, 165 * p, 0.024), 0.7, (300, 0.05, 3000, 9000, 0.001, 0.2), extra=e)


@fx('hit.wood', 4, loud=-14, maxlen=0.28)
def hit_wood(r, v):
    n = N(0.34)
    p = r.uniform(0.85, 1.2)
    e = ring(n, r, 285 * p, WOOD, 0.085, 0.45, 0.6, 0.06) * 0.95 + ring(n, r, 730 * p, WOOD, 0.045, 0.4, 0.6, 0.06) * 0.5
    return chip(n, r, 0.0004, (900, 4800, 0.009, 0.52), (260 * p, 125 * p, 0.020), 0.7, (1600, 0.045, 1300, 6000, 0.0022, 0.8), extra=e)


@fx('hit.glass', 3, loud=-15, maxlen=0.3)
def hit_glass(r, v):
    n = N(0.36)
    e = ring(n, r, r.uniform(1900, 2700), GLASS, 0.12, 0.3, 0.5, 0.05) * 0.5 + cloud(r, n, 14, 0.008, 0.05, 3400, 10500, 0.4, 0.07)
    return chip(n, r, 0.00014, (3500, 15000, 0.006, 0.6), (420, 210, 0.014), 0.4, (900, 0.05, 4000, 14000, 0.001, 0.5), extra=e, lo=200)


@fx('hit.plastic', 3, loud=-15, maxlen=0.24)
def hit_plastic(r, v):
    n = N(0.3)
    p = r.uniform(0.85, 1.2)
    e = ring(n, r, 430 * p, WOOD, 0.055, 0.25, 0.4, 0.07) * 0.9 + ring(n, r, 1450 * p, WOOD, 0.03, 0.3, 0.4, 0.07) * 0.5
    return chip(n, r, 0.0003, (1300, 7000, 0.006, 0.45), (290 * p, 170 * p, 0.018), 0.45, (700, 0.04, 2000, 8000, 0.0016, 0.5), extra=e)


@fx('hit.soft', 3, loud=-16, maxlen=0.24)
def hit_soft(r, v):
    n = N(0.3)
    p = r.uniform(0.9, 1.15)
    y = layer(n, r, 140, 900, 0.022, 0.6, att=0.0015) + layer(n, r, 900, 3500, 0.010, 0.25, att=0.001) + thump(n, 210 * p, 88 * p, 0.018, 0.04, 1.6, att=0.0015) * 0.9
    y += gas(n, r, 3000, 600, 0.05, 0.05, 0.008) * 0.12
    return finish(y, 1.3, 60, push=2)


def bubbles(n, r, count, t0, spread, f1, f2, g):
    """Water: each bubble is a sine that rises as it shrinks."""
    y = np.zeros(n)
    for _ in range(count):
        t = t0 + abs(r.normal(0, spread))
        m = N(r.uniform(0.02, 0.06))
        f = f1 * (f2 / f1) ** r.random()
        e = dec(m, m / SR / 3.5, 0.0015)
        add(y, sine(f * (1 + 1.1 * (tt(m) / (m / SR)) ** 1.5), m, r.random()) * e, t, g * r.uniform(0.3, 1.0))
    return y


@fx('hit.water', 3, loud=-15, maxlen=0.45)
def hit_water(r, v):
    n = N(0.6)
    y = blast(n, 0.0006) * 0.4 + layer(n, r, 700, 5000, 0.018, 0.45, att=0.002) + layer(n, r, 3500, 13000, 0.07, 0.20, att=0.010)
    y += bubbles(n, r, 11, 0.012, 0.07, 380, 1700, 0.42) + thump(n, 240, 105, 0.02, 0.035, 1.5) * 0.5
    y += crumbs(n, r, 900, 0.10, 3000, 11000, 0.05, 0.0012) * 0.35
    return finish(y, 1.2, 110, push=2.5)


@fx('ricochet', 4, loud=-19, maxlen=0.6)
def ricochet(r, v):
    """The bullet that got away: a tumbling whine sliding down as it leaves."""
    n = N(0.7)
    t = tt(n)
    f0 = [2900, 2300, 3500, 1900][v % 4]
    f = f0 * (0.52 + 0.48 * np.exp(-t / 0.20)) * (1 + 0.012 * np.sin(2 * np.pi * 31 * t * (1 - 0.4 * t)))
    am = 0.62 + 0.38 * np.sin(2 * np.pi * (48 - 30 * t) * t)
    y = (sine(f, n) + 0.4 * sine(f * 2.01, n) + 0.25 * sine(f * 1.503, n)) * am * dec(n, 0.14, 0.004)
    y += svf(white(n, r), f, 9, 'bp') * dec(n, 0.12, 0.004) * 1.1
    return finish(y, 1.2, 400)


@fx('shell.hard', 4, loud=-21, maxlen=0.5)
def shell_hard(r, v):
    """Brass on stone: clink, skip, skip, roll."""
    n = N(0.6)
    y = np.zeros(n)
    f = r.uniform(3300, 4600)
    t, gap, g = 0.0, r.uniform(0.10, 0.15), 1.0
    for _ in range(6):
        y += ring(n, r, f * r.uniform(0.98, 1.03), SHELLS, 0.075, 0.25, 0.5, 0.02, t) * g + click(n, r, 7000, 0.0007, t) * 0.3 * g
        t += gap
        gap *= r.uniform(0.52, 0.72)
        g *= r.uniform(0.5, 0.72)
    return finish(y, 1.0, 900)


@fx('shell.metal', 3, loud=-20, maxlen=0.5)
def shell_metal(r, v):
    n = N(0.6)
    y = np.zeros(n)
    f, b = r.uniform(3000, 4200), r.uniform(700, 1100)
    t, gap, g = 0.0, r.uniform(0.09, 0.14), 1.0
    for _ in range(5):
        y += ring(n, r, f, SHELLS, 0.10, 0.25, 0.5, 0.02, t) * g + ring(n, r, b, STEEL, 0.16, 0.3, 0.5, 0.05, t) * 0.4 * g
        t += gap
        gap *= r.uniform(0.5, 0.7)
        g *= r.uniform(0.45, 0.7)
    return finish(y, 1.0, 500)


@fx('shell.soft', 3, loud=-24, maxlen=0.3)
def shell_soft(r, v):
    n = N(0.36)
    y = np.zeros(n)
    f = r.uniform(2700, 3600)
    t, g = 0.0, 1.0
    for _ in range(3):
        y += ring(n, r, f, SHELLS, 0.022, 0.4, 0.5, 0.03, t) * g + ring(n, r, 420, WOOD, 0.03, 0.4, 0.5, 0.05, t) * 0.7 * g
        t += r.uniform(0.05, 0.10)
        g *= 0.45
    return finish(y, 1.0, 250)


# ================================================================== breaking props
@fx('break.wood', 3, loud=-12, maxlen=0.85)
def break_wood(r, v):
    n = N(1.0)
    p = r.uniform(0.88, 1.12)
    y = blast(n, 0.0005) * 0.7 + blast(n, 0.0025) * 0.6 + thump(n, 240 * p, 78 * p, 0.022, 0.06, 1.7) * 0.9
    y += layer(n, r, 700, 5000, 0.022, 0.65) + ring(n, r, 165 * p, WOOD, 0.16, 0.45, 0.6, 0.06) * 0.8
    t = 0.0
    for k in range(int(r.integers(7, 11))):  # fibres letting go, then planks landing
        t += r.exponential(0.028 + 0.012 * k)
        g = np.exp(-t / 0.28) * r.uniform(0.4, 1.0)
        y += (ring(n, r, r.uniform(260, 900), WOOD, 0.055, 0.35, 0.6, 0.08, t) * 0.75 + burst(n, r, 1500, 6000, 0.004, 0, t) * 0.4) * g
    y += crumbs(n, r, 2600, 0.12, 1200, 6500, 0.004, 0.0024, 2.4) * 0.75
    return finish(y, 1.4, 60, push=4)


@fx('break.plastic', 3, loud=-14, maxlen=0.55)
def break_plastic(r, v):
    n = N(0.7)
    y = blast(n, 0.0003) * 0.6 + layer(n, r, 1200, 8000, 0.012, 0.6) + thump(n, 300, 140, 0.014, 0.03, 1.6) * 0.6
    t = 0.0
    for _ in range(9):
        y += ring(n, r, r.uniform(500, 1700), WOOD, 0.045, 0.2, 0.4, 0.09, t) * 0.7 * np.exp(-t / 0.2) * r.uniform(0.4, 1)
        t += r.exponential(0.038)
    y += crumbs(n, r, 1500, 0.09, 2200, 9500, 0.003, 0.0016) * 0.6
    return finish(y, 1.3, 120, push=3)


@fx('break.metal', 3, loud=-12, maxlen=0.95)
def break_metal(r, v):
    n = N(1.2)
    p = r.uniform(0.85, 1.15)
    y = blast(n, 0.0004) * 0.7 + layer(n, r, 1500, 9000, 0.014, 0.6) + thump(n, 260 * p, 90 * p, 0.02, 0.06, 1.8) * 0.85
    y += ring(n, r, 205 * p, STEEL, 0.55, 0.35, 0.5, 0.07) * 0.75
    t = 0.05
    for k in range(6):
        t += r.uniform(0.03, 0.12)
        y += ring(n, r, r.uniform(420, 1500), STEEL, 0.24, 0.35, 0.55, 0.06, t) * 0.5 * np.exp(-t / 0.35) * r.uniform(0.5, 1) + click(n, r, 5000, 0.001, t) * 0.25
    return finish(y, 1.4, 65, push=4)


@fx('break.card', 3, loud=-16, maxlen=0.42)
def break_card(r, v):
    n = N(0.5)
    y = layer(n, r, 220, 1400, 0.030, 0.7, att=0.001) + thump(n, 210, 110, 0.016, 0.035, 1.5) * 0.8
    y += crumbs(n, r, 1500, 0.09, 900, 5200, 0.002, 0.0030, 1.6) * 0.9 + layer(n, r, 2500, 8000, 0.05, 0.12, att=0.01)
    return finish(y, 1.2, 80, push=2)


@fx('break.stone', 3, loud=-12, maxlen=0.8)
def break_stone(r, v):
    n = N(1.1)
    p = r.uniform(0.9, 1.1)
    y = blast(n, 0.0005) * 0.8 + blast(n, 0.004) * 0.7 + thump(n, 190 * p, 62 * p, 0.03, 0.08, 1.9) * 1.0
    y += layer(n, r, 600, 5000, 0.028, 0.7) + layer(n, r, 180, 700, 0.05, 0.5)
    y += crumbs(n, r, 1700, 0.20, 700, 5500, 0.02, 0.0034, 2.6) * 1.0
    for _ in range(6):
        t = 0.09 + r.exponential(0.14)
        y += (ring(n, r, r.uniform(450, 1500), WOOD, 0.03, 0.4, 0.5, 0.1, t) + thump(n, 190, 110, 0.01, 0.02, 1.4, t0=t) * 0.7) * 0.5 * np.exp(-t / 0.4)
    y += gas(n, r, 2600, 500, 0.25, 0.22, 0.03) * 0.10
    return finish(y, 1.4, 48, push=4)


@fx('neon.burst', 3, loud=-13, maxlen=1.0)
def neon_burst(r, v):
    """Tube goes: pop, a shower of thin glass, and the transformer arcing itself quiet."""
    n = N(1.3)
    t = tt(n)
    y = blast(n, 0.0005) * 0.9 + blast(n, 0.0022) * 0.5 + layer(n, r, 3000, 15000, 0.012, 0.6) + thump(n, 420, 170, 0.012, 0.035, 1.6) * 0.6
    y += cloud(r, n, 60, 0.01, 0.14, 3400, 12000, 0.42, 0.10, amp_tau=0.3)
    gate = np.zeros(n)
    k = 0.02
    while k < 0.95:
        d = r.uniform(0.012, 0.07)
        i = N(k)
        gate[i:i + N(d)] = r.uniform(0.4, 1.0)
        k += d + r.exponential(0.05) + 0.05 * k
    gate = lp(gate, 400, 1) * np.exp(-t / 0.42)
    buzz = np.sign(np.sin(2 * np.pi * 100 * t)) * 0.5 + osc('saw', 100, n) + 0.4 * osc('saw', 200, n)
    y += bp(sat(buzz * (1 + 0.6 * white(n, r)), 1.6), 350, 6500, 1) * gate * 0.42
    y += crumbs(n, r, 1600, 0.35, 5000, 15000, 0.01, 0.0009, 2.0) * gate * 1.6
    return finish(y, 1.3, 130, push=3)


# ================================================================== explosions
@fx('boom.near', 3, loud=-6, maxlen=1.7)
def boom_near(r, v):
    n = N(2.5)
    p = r.uniform(0.93, 1.08)
    t = tt(n)
    y = blast(n, 0.0004) * 0.8 + blast(n, 0.0030) * 1.0 + blast(n, 0.0140, 1.5) * 1.1
    y += layer(n, r, 1500, 9000, 0.045, 0.62) + layer(n, r, 260, 1300, 0.11, 0.90) + layer(n, r, 70, 260, 0.17, 1.0)
    y += thump(n, 190 * p, 31 * p, 0.10, 0.24, 1.9, hold=0.02) * 1.5
    # fireball: slow turbulence opening and closing the filter
    turb = 1 + 0.55 * np.clip(lp(white(n, r), 9, 1) * 26, -1, 1.4)
    y += svf(pink(n, r, -3), np.maximum(180, (3600 * np.exp(-t / 0.28) + 240) * turb), 0.8, 'lp') * dec(n, 0.46, 0.012) * 0.62
    y += crumbs(n, r, 420, 0.42, 500, 6000, 0.14, 0.0045, 2.4) * 0.7
    for _ in range(9):
        k = 0.22 + r.exponential(0.32)
        y += ring(n, r, r.uniform(500, 2400), STEEL if r.random() < 0.6 else WOOD, 0.12, 0.35, 0.5, 0.08, k) * 0.20 * np.exp(-k / 0.6)
    return finish(y, 1.9, 26, push=6, rel=0.06, phone=0.8)


@fx('boom.far', 2, loud=-13, maxlen=1.6)
def boom_far(r, v):
    n = N(2.4)
    p = r.uniform(0.9, 1.1)
    t = tt(n)
    y = thump(n, 105 * p, 34 * p, 0.10, 0.30, 1.7, att=0.012) * 1.2 + layer(n, r, 90, 420, 0.20, 0.8, att=0.010) + layer(n, r, 400, 1300, 0.08, 0.35, att=0.008)
    y += svf(pink(n, r, -3), 1400 * np.exp(-t / 0.5) + 160, 0.7, 'lp') * dec(n, 0.6, 0.05) * 0.5
    for k, g in ((0.19, 0.3), (0.34, 0.22), (0.53, 0.15)):
        i = N(k)
        y[i:] += lp(y, 700, 1)[:n - i] * g
    return finish(y, 1.4, 30, push=3, rel=0.08, phone=0.8)


@fx('boom.shunt', 3, loud=-6, maxlen=1.75)
def boom_shunt(r, v):
    """Implode, then boom: 65 ms of the room being sucked into a point, then everything leaving at once. Short, because
    the bodies are already flying when this starts."""
    n = N(2.5)
    p = r.uniform(0.94, 1.07)
    d = 0.065
    t = tt(n)
    m = N(d)
    u = np.linspace(0, 1, m)
    s = svf(white(m, r), 260 + 6500 * u ** 3, 1.3, 'bp') * u ** 2.6 * 1.6 + sine(90 + 720 * u ** 2.2, m) * u ** 2.2 * 0.75
    s += osc('saw', 60 + 300 * u ** 2, m) * u ** 3 * 0.25
    s *= np.where(u > 0.955, np.clip((1 - u) / 0.045, 0, 1), 1)
    y = np.zeros(n)
    y[:m] += s
    b = n - m
    z = blast(b, 0.0004) * 0.6 + blast(b, 0.0050) * 1.0 + blast(b, 0.0200, 1.5) * 1.1
    z += thump(b, 165 * p, 27 * p, 0.13, 0.34, 2.0, hold=0.03) * 1.7
    z += layer(b, r, 900, 5200, 0.040, 0.52) + layer(b, r, 220, 1000, 0.12, 0.85) + layer(b, r, 60, 230, 0.20, 0.95)
    # pressure ring: a resonance that rolls down like a struck tank
    f = 72 * p * (1 + 2.2 * np.exp(-tt(b) / 0.09))
    z += fold(sine(f * 3.01, b) * dec(b, 0.22, 0.003) * 0.6, 1.5) * 0.42
    z += svf(pink(b, r, -3), 2300 * np.exp(-tt(b) / 0.3) + 200, 0.8, 'lp') * dec(b, 0.5, 0.02) * 0.42
    z += crumbs(b, r, 700, 0.4, 900, 6000, 0.12, 0.003, 3.0) * 0.7
    y[m:] += z
    return finish(y, 1.9, 24, push=6, rel=0.06, phone=0.9)
