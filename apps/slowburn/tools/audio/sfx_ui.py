"""Interface, stings, pickups, and the machines: drones, the sniper's charge, the Auditor.
Everything pitched sits in D minor and quotes the Runner's motif: D . . A Bb . . E F . . C D (up a fifth, a sigh,
down a tritone, a sigh, home)."""
from parts import *  # noqa: F401,F403
from nhdsp import *  # noqa: F401,F403
from sfx_guns import finish, layer
from sfx_world import cloud

PLATE = dict(t60=[1.0, 1.3, 1.6, 1.7, 1.7, 1.6, 1.3, .9, .6], tone=[-10, -6, -2, 0, 0, 0, -1, -4, -8], length=1.6, build=0.004, seed=31)
MOTIF = ((0, 62), (3, 69), (4, 70), (7, 64), (8, 65), (11, 60), (12, 62))


def bell(n, f, r, d=0.35, bright=1.0, t0=0.0):
    """Two-operator glass: soft strike, clean ring."""
    m = n - N(t0)
    t = tt(m)
    y = np.sin(2 * np.pi * f * t + 1.5 * bright * np.exp(-t / (0.16 * d + 0.01)) * np.sin(2 * np.pi * f * 3.5007 * t))
    y = y * dec(m, d, 0.0012) + 0.30 * np.sin(2 * np.pi * f * 2.003 * t) * dec(m, d * 0.5, 0.001) + 0.12 * bright * np.sin(2 * np.pi * f * 5.41 * t) * dec(m, d * 0.16)
    return np.concatenate([np.zeros(N(t0)), y])


def space(y, wet=0.25, p=PLATE):
    return conv(y, room(**p), wet, 1.0, tail=False)


@fx('ui.tap', 2, pack='ui', loud=-24, maxlen=0.12)
def ui_tap(r, v):
    n = N(0.16)
    y = click(n, r, 4200, 0.0012) * 0.35 + bell(n, 1174.66 * (1 + 0.122 * v), r, 0.022, 0.8) * 0.8 + thump(n, 300, 180, 0.006, 0.012, 1.3) * 0.5
    return finish(y, 1.0, 150)


@fx('ui.back', 1, pack='ui', loud=-24, maxlen=0.2)
def ui_back(r, v):
    n = N(0.24)
    y = bell(n, 880, r, 0.028, 0.6) * 0.8 + bell(n, 587.33, r, 0.040, 0.6, 0.055) + click(n, r, 3000, 0.0012) * 0.25
    return finish(y, 1.0, 150)


@fx('ui.tick', 1, pack='ui', loud=-29, maxlen=0.05)
def ui_tick(r, v):
    n = N(0.07)
    return finish(click(n, r, 5200, 0.0010) * 0.6 + sine(2349, n) * dec(n, 0.006, 0.0004) * 0.5, 1.0, 400)


@fx('ui.denied', 1, pack='ui', loud=-20, maxlen=0.32)
def ui_denied(r, v):
    n = N(0.4)
    y = np.zeros(n)
    for t0, f in ((0.0, 116.54), (0.115, 110.0)):
        m = n - N(t0)
        b = (osc('square', f, m) + 0.6 * osc('saw', f * 2.01, m)) * dec(m, 0.045, 0.002, 0.03)
        y += np.concatenate([np.zeros(N(t0)), ladder(b, 500 + 1100 * dec(m, 0.03), 0.4, 1.5)])
    return finish(y, 1.4, 90)


@fx('ui.card', 2, pack='ui', loud=-20, maxlen=0.6)
def ui_card(r, v):
    """A card turning over: flick, air, one glass note."""
    n = N(0.8)
    t = tt(n)
    e = pts(n, [(0, 0), (0.06, 1), (0.22, 0)], 'cos')
    y = svf(white(n, r), 900 + 5200 * np.clip(t / 0.12, 0, 1), 1.6, 'bp') * e * 0.55 + click(n, r, 3800, 0.0015, 0.115) * 0.6
    y += bell(n, 587.33 * (1.0 if v == 0 else 1.1892), r, 0.20, 0.9, 0.115) * 0.5 + bell(n, 880 * (1.0 if v == 0 else 1.1892), r, 0.16, 0.7, 0.140) * 0.35
    return finish(mono(space(y, 0.22)), 1.1, 160)


@fx('ui.upgrade', 1, pack='ui', loud=-15, stereo=True, maxlen=1.7)
def ui_upgrade(r, v):
    """The motif, twice as fast as you can hum it, going up into light."""
    n = N(2.2)
    y = np.zeros((2, n))
    for i, (s, m) in enumerate(MOTIF):
        add(y, bell(N(1.0), midi(m + 12), r, 0.22 + 0.02 * i, 1.1), s * 0.042, 0.55, (-1) ** i * 0.45)
        add(y, bell(N(1.0), midi(m + 24), r, 0.14, 0.8), s * 0.042 + 0.012, 0.22, -(-1) ** i * 0.7)
    t = tt(n)
    pad = sum(uni('saw', midi(k), n, 5, 12, 1.0, 2, k) for k in (50, 57, 62, 65, 69))
    y += svf(pad, 300 + 3800 * np.clip(t / 0.5, 0, 1) * np.exp(-np.maximum(t - 0.5, 0) / 0.35), 0.8, 'lp') * pts(n, [(0, 0), (0.5, 1), (0.7, 0.8), (1.7, 0)]) * 0.14
    y += st(thump(n, 150, 55, 0.05, 0.16, 1.7, t0=0.504) * 0.8)
    for ch in range(2):
        y[ch] += cloud(r, n, 30, 0.50, 0.22, 3000, 10000, 0.10, 0.2)
    return finish(space(y, 0.35), 1.2, 45, push=2)


@fx('ui.start', 1, pack='ui', loud=-10, stereo=True, maxlen=2.4)
def ui_start(r, v):
    n = N(3.0)
    t = tt(n)
    y = st(blast(n, 0.004) * 0.6 + thump(n, 180, 36, 0.09, 0.36, 2.0, hold=0.02) * 1.35 + layer(n, r, 200, 1500, 0.04, 0.5) + layer(n, r, 2500, 9000, 0.02, 0.3))
    pad = sum(uni('saw', midi(k), n, 7, 15, 1.0, 2, k) for k in (38, 50, 57, 62, 64, 65))
    y += ladder(pad, 260 + 5200 * np.exp(-t / 0.42), 0.35, 1.3) * dec(n, 0.62, 0.003) * 0.42
    for i, (s, m) in enumerate(MOTIF[:3]):
        add(y, bell(N(1.6), midi(m + 12), r, 0.5, 1.2), s * 0.11, 0.42, (-1) ** i * 0.5)
    for ch in range(2):
        y[ch] += svf(white(n, r), 800 + 7000 * np.exp(-t / 0.3), 0.8, 'bp') * dec(n, 0.35, 0.002) * 0.16
    return finish(space(y, 0.42), 1.4, 30, push=3.5, rel=0.08, phone=1.0)


# ================================================================== pickups and score
@fx('style.ping', 1, loud=-19, maxlen=0.5)
def style_ping(r, v):
    n = N(0.6)
    return finish(bell(n, 1174.66, r, 0.12, 1.3) + bell(n, 1760, r, 0.09, 1.0, 0.004) * 0.5 + click(n, r, 6500, 0.0009) * 0.35, 1.1, 300)


@fx('pickup.health', 1, loud=-15, maxlen=0.95)
def pickup_health(r, v):
    n = N(1.2)
    t = tt(n)
    y = sum(bell(n, midi(m), r, 0.24, 0.7, t0) * g for m, t0, g in ((65, 0.0, 0.7), (69, 0.075, 0.8), (77, 0.15, 0.8), (81, 0.225, 0.5)))
    y += svf(white(n, r), 700 + 2600 * np.clip(t / 0.3, 0, 1), 2.2, 'bp') * pts(n, [(0, 0), (0.25, 1), (0.7, 0)], 'cos') * 0.35 + thump(n, 210, 110, 0.03, 0.05, 1.5) * 0.7
    return finish(mono(space(y, 0.25)), 1.2, 90)


@fx('pickup.burn', 1, loud=-15, maxlen=1.0)
def pickup_burn(r, v):
    n = N(1.2)
    t = tt(n)
    f = pts(n, [(0, 73.4), (0.34, 587.3), (1.2, 587.3)], 'exp')
    y = ladder(osc('saw', f, n) + osc('saw', f * 1.006, n), 300 + 5200 * np.clip(t / 0.34, 0, 1) ** 2 * np.exp(-np.maximum(t - 0.34, 0) / 0.12), 0.5, 1.3) * pts(n, [(0, 0.1), (0.34, 1), (0.8, 0)]) * 0.6
    y += cloud(r, n, 40, 0.32, 0.12, 2600, 9500, 0.5, 0.16) + bell(n, 1174.66, r, 0.2, 1.4, 0.335) * 0.55 + thump(n, 180, 70, 0.03, 0.08, 1.7, t0=0.335) * 0.8
    return finish(mono(space(y, 0.2)), 1.3, 60, push=2)


@fx('pickup.weapon', 1, loud=-13, maxlen=0.75)
def pickup_weapon(r, v):
    n = N(0.95)
    t = tt(n)
    y = clack(n, r, 1500, 0.06, 0.0, 0.8, 1.2) + clack(n, r, 1250, 0.07, 0.115, 1.0, 1.4) + clack(n, r, 2900, 0.035, 0.122, 0.6)
    m = n - N(0.115)
    g = osc('saw', 73.42, m) + osc('saw', 110.0, m) + 0.6 * osc('saw', 146.83, m)
    y[N(0.115):] += ladder(g, 220 + 3400 * np.exp(-tt(m) / 0.09), 0.5, 1.6) * dec(m, 0.17, 0.002) * 0.55
    del t
    return finish(y, 1.4, 60, push=2.5)


@fx('sting.start', 1, loud=-9, stereo=True, maxlen=1.8)
def sting_start(r, v):
    """Fight: a breath backwards, then a fist on a table."""
    n = N(2.7)
    h = 0.20
    m = N(h)
    u = np.linspace(0, 1, m)
    y = np.zeros((2, n))
    for ch in range(2):
        y[ch, :m] += svf(white(m, r), 400 + 6000 * u ** 2, 1.0, 'bp') * np.exp((u - 1) * 4.5) * 1.0
    b = n - m
    t = tt(b)
    y[:, m:] += st(blast(b, 0.0035) * 0.8 + thump(b, 200, 37, 0.055, 0.26, 2.2, hold=0.015) * 1.5 + layer(b, r, 160, 900, 0.05, 0.9) + layer(b, r, 1500, 7000, 0.022, 0.5))
    br = sum(uni('saw', midi(k) * (1 - 0.012 * np.exp(-t / 0.05)), b, 7, 16, 1.0, 3, k) * g for k, g in ((38, 1.0), (45, 0.8), (50, 0.8), (57, 0.5), (58, 0.45)))
    y[:, m:] += sat(ladder(br, 240 + 4600 * np.exp(-t / 0.24), 0.35, 1.6), 1.6) * dec(b, 0.40, 0.006) * 0.95
    return finish(space(y, 0.34), 1.5, 30, push=4, rel=0.07, phone=0.9)


@fx('sting.clear', 1, loud=-13, stereo=True, maxlen=2.6)
def sting_clear(r, v):
    """Second half of the motif, and it goes home."""
    n = N(3.6)
    y = np.zeros((2, n))
    for i, (s, m) in enumerate(((0, 64), (1, 65), (4, 60), (5, 62))):
        add(y, bell(N(2.4), midi(m + 12), r, 0.75, 1.0), s * 0.13, 0.5, (-1) ** i * 0.35)
        add(y, bell(N(2.4), midi(m), r, 0.65, 0.6), s * 0.13, 0.4, -(-1) ** i * 0.35)
    k = 0.65
    b = n - N(k)
    t = tt(b)
    pad = sum(uni('saw', midi(q), b, 7, 12, 1.0, 2, q) for q in (38, 50, 57, 62, 64, 69))
    y[:, N(k):] += svf(pad, 260 + 2600 * np.exp(-t / 0.7), 0.7, 'lp') * dec(b, 0.85, 0.03) * 0.30
    y[:, N(k):] += st(thump(b, 130, 37, 0.09, 0.42, 1.8, hold=0.02) * 1.0)
    return finish(space(y, 0.42), 1.25, 30, push=2, rel=0.08, phone=0.8)


@fx('alert.rustmouth', 2, loud=-19, maxlen=0.36)
def alert_rust(r, v):
    """A bark through a broken handset."""
    n = N(0.42)
    t = tt(n)
    f = (190 + 60 * v) * (1 + 0.5 * np.exp(-((t - 0.07) / 0.05) ** 2))
    y = singer(n, f, pts(n, [(0, 0), (0.02, 1), (0.16, 0.8), (0.24, 0)]), [(0, 'oh'), (0.10, 'eh'), (0.24, 'ah')], 0.85, 0.3, 5 + v, 1.0)
    y = bp(sat(norm(y), 5), 500, 3200, 2) + layer(n, r, 1500, 5000, 0.012, 0.3, t0=0.25)
    return finish(y, 1.6, 300)


@fx('alert.choir', 2, loud=-19, maxlen=0.5)
def alert_choir(r, v):
    n = N(0.6)
    y = np.zeros(n)
    for i, m in enumerate((69, 70, 76) if v == 0 else (65, 69, 71)):
        y += singer(n, midi(m) * (1 - 0.03 * np.exp(-tt(n) / 0.03)), pts(n, [(0, 0), (0.03, 1), (0.15, 0.7), (0.42, 0)]), [(0, 'ah'), (0.4, 'oh')], 1.12, 0.12, 40 + i + 9 * v)
    return finish(mono(space(norm(y), 0.4)), 1.2, 250)


@fx('alert.kurogane', 2, pack='foes', loud=-20, maxlen=0.32)
def alert_kuro(r, v):
    n = N(0.4)
    y = layer(n, r, 1200, 4200, 0.02, 0.35) + layer(n, r, 1200, 4200, 0.012, 0.3, t0=0.22)
    for t0, f in ((0.035, 1396.9), (0.095, 1396.9), (0.155, 1864.7 if v else 1318.5)):
        m = N(0.04)
        add(y, osc('square', f, m) * pts(m, [(0, 0), (0.002, 1), (0.036, 1), (0.04, 0)]), t0, 0.4)
    return finish(bp(y, 600, 5000, 1), 1.4, 400)


@fx('story.blip', 2, loud=-23, maxlen=0.3)
def story_blip(r, v):
    """The line to Litany opens."""
    n = N(0.36)
    y = layer(n, r, 900, 3800, 0.022, 0.4, 0.003) + bell(n, 880 if v == 0 else 1046.5, r, 0.05, 0.5, 0.05) * 0.5 + bell(n, 1174.66, r, 0.06, 0.5, 0.115) * 0.5
    return finish(y, 1.2, 350)


@fx('gate.open', 1, loud=-15, maxlen=1.35)
def gate_open(r, v):
    n = N(1.6)
    t = tt(n)
    y = clack(n, r, 620, 0.16, 0.0, 0.9, 1.4) + clack(n, r, 900, 0.10, 0.06, 0.5, 0.5)
    e = pts(n, [(0.0, 0), (0.12, 0), (0.25, 1), (0.9, 0.9), (1.05, 0)])
    f = 64 + 44 * np.clip((t - 0.1) / 0.3, 0, 1) - 20 * np.clip((t - 0.85) / 0.2, 0, 1)
    y += (svf(osc('saw', f, n) + 0.5 * osc('square', f * 2.99, n), 1300, 1.2, 'lp') * 0.35 + bp(white(n, r), 400, 3800, 1) * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(f * 0.5) / SR)) * 0.22) * e
    y += thump(n, 170, 62, 0.03, 0.09, 1.7, t0=1.03) * 1.0 + clack(n, r, 520, 0.18, 1.03, 0.8, 0.6)
    return finish(y, 1.4, 50, push=2)


@fx('gate.shut', 1, loud=-12, maxlen=0.95)
def gate_shut(r, v):
    n = N(1.2)
    t = tt(n)
    e = pts(n, [(0, 0), (0.05, 0.6), (0.2, 1), (0.215, 0)])
    y = bp(white(n, r), 350, 3500, 1) * e * 0.3 + sine(60 + 160 * t, n) * e * 0.3
    k = 0.215
    y += thump(n, 210, 46, 0.035, 0.12, 2.0, t0=k) * 1.4 + ring(n, r, 138, STEEL, 0.6, 0.35, 0.5, 0.06, k) * 0.6 + layer(n, r, 300, 2800, 0.03, 0.7, t0=k) + clack(n, r, 1100, 0.08, k + 0.09, 0.5, 0.8)
    return finish(y, 1.5, 42, push=3.5, phone=0.8)


# ================================================================== machines
def periodic(n, r, f1, f2, slope=0.0):
    """Band noise that repeats exactly every n samples."""
    fr = np.fft.rfftfreq(n, 1 / SR)
    a = 1 / (1 + (f1 / np.maximum(fr, 1)) ** 4) / (1 + (fr / f2) ** 4) * (np.maximum(fr, 20) / 1000) ** (slope / 6.02)
    y = np.fft.irfft(a * np.exp(1j * r.uniform(0, 2 * np.pi, len(fr))), n)
    return y / y.std()


@fx('drone.loop', 1, pack='foes', loud=-20, loop=True)
def drone_loop(r, v):
    """Four rotors that never quite agree. 1.6 s, seamless."""
    L = 1.6
    n = N(L)
    t = tt(n)
    q = lambda f: np.round(f * L) / L  # noqa: E731
    y = np.zeros(n)
    for f in (176.0, 181.9, 189.4, 194.4):
        vib = 0.25 * np.sin(2 * np.pi * q(r.uniform(1, 4)) * t + r.uniform(0, 6))
        ph = 2 * np.pi * q(f) * t + vib
        for k in range(1, 26):
            y += np.sin(k * ph + r.uniform(0, 6.28)) * (k ** -0.75) * (1.6 if k in (2, 4, 6) else 1.0) * 0.12
    y = np.tile(y, 3)
    y = peq(peq(hp(y, 130), 780, 7, 1.6), 2600, 5, 1.4)[n:2 * n]
    y += periodic(n, r, 1200, 7000) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * q(92) * t))) * 0.30
    return norm(np.tanh(y * 0.9), 0.6)


@fx('sniper.loop', 1, pack='foes', loud=-20, loop=True)
def sniper_loop(r, v):
    """The charge. The game bends its speed from 0.6 to 1.7 as the shot comes."""
    L = 1.0
    n = N(L)
    t = tt(n)
    y = np.zeros(n)
    for k, g in ((1, 1.0), (2, 0.45), (3, 0.30), (5, 0.16), (7, 0.10)):
        y += (np.sin(2 * np.pi * 740 * k * t) + np.sin(2 * np.pi * (740 * k + 6 * k) * t + 1)) * g * 0.4
    y *= 0.72 + 0.28 * np.sin(2 * np.pi * 14 * t)
    return norm(y + periodic(n, r, 2500, 9000) * 0.10 + np.sin(2 * np.pi * 185 * t) * 0.35, 0.6)


@fx('sniper.lock', 1, pack='foes', loud=-15, maxlen=0.3)
def sniper_lock(r, v):
    n = N(0.36)
    y = sum(osc('tri', f, n) * dec(n, 0.05, 0.001) * g for f, g in ((1480, 1.0), (2217, 0.6))) + click(n, r, 5000, 0.001) * 0.5
    y[N(0.055):] += (osc('tri', 1975.5, n) * dec(n, 0.07, 0.001))[:n - N(0.055)] * 0.9
    return finish(y, 1.3, 400)


@fx('boss.servo', 4, pack='roof', loud=-16, maxlen=0.75)
def boss_servo(r, v):
    n = N(0.9)
    t = tt(n)
    a, b, c = [(150, 420, 230), (240, 120, 300), (180, 520, 140), (310, 160, 210)][v % 4]
    f = pts(n, [(0, a), (0.18, b), (0.42, c), (0.9, c * 0.8)], 'exp') * (1 + 0.006 * np.sin(2 * np.pi * 27 * t))
    e = pts(n, [(0, 0), (0.03, 1), (0.36, 0.8), (0.48, 0)])
    y = (osc('saw', f, n) + 0.7 * osc('saw', f * 1.5, n) + 0.5 * osc('square', f * 4.02, n)) * e
    y = peq(bp(y, 220, 5200, 1), 1700, 6, 1.5) * 0.55 + svf(white(n, r), f * 6, 5, 'bp') * e * 0.9
    y += clack(n, r, 760, 0.12, 0.0, 0.7, 1.1) + clack(n, r, 560, 0.16, 0.45, 1.0, 1.6) + hp(gas(n, r, 9000, 2500, 0.1, 0.07, 0.01, t0=0.47), 1500) * 0.35
    return finish(y, 1.5, 70, push=3)


@fx('boss.step', 3, pack='roof', loud=-9, maxlen=0.85)
def boss_step(r, v):
    n = N(1.0)
    p = r.uniform(0.94, 1.07)
    y = blast(n, 0.006, 1.5) * 1.0 + thump(n, 155 * p, 36 * p, 0.04, 0.13, 2.1, hold=0.01) * 1.5 + layer(n, r, 110, 520, 0.05, 0.9) + layer(n, r, 520, 2600, 0.02, 0.55)
    y += ring(n, r, 118 * p, STEEL, 0.5, 0.35, 0.5, 0.06) * 0.5 + ring(n, r, 505 * p, STEEL, 0.22, 0.4, 0.5, 0.06, 0.004) * 0.4
    y += hp(gas(n, r, 7000, 1800, 0.14, 0.10, 0.03, t0=0.10), 1200) * 0.30 + clack(n, r, 900, 0.1, 0.09, 0.35, 0.5)
    return finish(y, 1.6, 32, push=5, rel=0.03, phone=0.9)


@fx('boss.spin', 1, pack='roof', loud=-18, loop=True)
def boss_spin(r, v):
    """Barrels turning. 1.2 s, seamless; the game bends the speed for spin-up and spin-down."""
    L = 1.2
    n = N(L)
    t = tt(n)
    q = lambda f: np.round(f * L) / L  # noqa: E731
    y = sum(np.sin(2 * np.pi * q(105) * k * t + k * k) * k ** -0.6 for k in range(1, 34)) * 0.25
    y *= 0.7 + 0.3 * np.sin(2 * np.pi * q(17.5) * t)
    y = np.tile(y, 3)
    y = peq(bp(y, 120, 4800, 1), 1250, 7, 1.6)[n:2 * n]
    y += periodic(n, r, 1500, 8000) * (0.35 + 0.65 * (np.sin(2 * np.pi * q(105) * t) > 0.6)) * 0.35
    return norm(np.tanh(y), 0.6)


@fx('boss.phase', 1, pack='roof', loud=-7.5, stereo=True, maxlen=2.9)
def boss_phase(r, v):
    """The Auditor revises its estimate of you."""
    n = N(3.4)
    h = 0.55
    m = N(h)
    u = np.linspace(0, 1, m)
    y = np.zeros((2, n))
    f = 48 + 300 * u ** 2
    y[:, :m] += st((osc('saw', f, m) + osc('saw', f * 1.503, m)) * u ** 1.5 * 0.35) + st(svf(white(m, r), f * 9, 3, 'bp') * u ** 2 * 0.9)
    b = n - m
    t = tt(b)
    y[:, m:] += st(blast(b, 0.005) * 0.9 + thump(b, 180, 31, 0.08, 0.36, 2.2, hold=0.02) * 1.6 + layer(b, r, 140, 900, 0.07, 0.9) + layer(b, r, 1500, 8000, 0.03, 0.5) + ring(b, r, 96, STEEL, 1.1, 0.35, 0.45, 0.05) * 0.5)
    w = sum(uni('saw', midi(k) * (1 - 0.03 * np.exp(-t / 0.09)), b, 7, 22, 1.0, 5, k) * g for k, g in ((26, 1.0), (33, 0.8), (38, 0.9), (44, 0.6), (45, 0.5), (50, 0.5)))
    w = sat(w * (0.8 + 0.2 * np.sin(2 * np.pi * 31 * t)), 2.4)
    y[:, m:] += ladder(w, 240 + 2600 * np.clip(t / 0.08, 0, 1) * np.exp(-t / 0.5), 0.4, 1.5) * dec(b, 0.7, 0.03) * 1.15
    return finish(space(y, 0.34), 1.6, 26, push=5, rel=0.08, phone=0.9)
