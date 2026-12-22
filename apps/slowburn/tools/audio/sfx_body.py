"""Bodies, boots, coat, bullets going past, and the clockwork of guns being handled."""
from parts import *  # noqa: F401,F403
from nhdsp import *  # noqa: F401,F403
from sfx_guns import finish, layer
from sfx_world import bubbles, cloud, pane_crack

D6, A6, D7, A7 = 1174.66, 1760.0, 2349.32, 3520.0


# ================================================================== hits on people (armour, sparks, no gore)
@fx('hit.armour', 5, loud=-12, maxlen=0.55)
def hit_armour(r, v):
    """Zing. The pitch is fixed on D so the game can climb a scale as hits stack up."""
    n = N(0.7)
    t = tt(n)
    y = blast(n, 0.00016) * 0.7 + blast(n, 0.0010) * 0.6 + layer(n, r, 3500, 15000, 0.005, 0.5) + layer(n, r, 900, 3500, 0.009, 0.5)
    g = 1 + 0.045 * np.exp(-t / 0.010)
    for k, (m, a, d) in enumerate(((1, 0.9, 0.062), (1.4983, 0.55, 0.05), (2.0, 0.6, 0.045), (3.013, 0.4, 0.034), (4.21, 0.32, 0.026), (5.87, 0.2, 0.018))):
        a *= r.uniform(0.6, 1.15)
        y += sine(D6 * m * g * (1 + 0.0012 * k), n, r.random()) * dec(n, d * 1.25, 0.0004) * a * 0.62
    y += crumbs(n, r, 700, 0.055, 5000, 14000, 0.003, 0.0016, 1.6) * 0.8
    y += ring(n, r, 395 * r.uniform(0.95, 1.05), STEEL, 0.07, 0.5, 0.5, 0.05) * 0.4
    y += thump(n, 300, 98, 0.018, 0.030, 1.7) * 0.80 + layer(n, r, 170, 650, 0.026, 0.62)
    return finish(y, 1.4, 60, push=4)


@fx('hit.head', 3, loud=-14, maxlen=0.42)
def hit_head(r, v):
    """The tick you learn to love: two tiny clicks and a bell a fifth wide."""
    n = N(0.5)
    y = click(n, r, 6200, 0.0011) * 0.9 + click(n, r, 7600, 0.0009, 0.027) * 0.6 + blast(n, 0.00014) * 0.6
    for f, a, d in ((D7, 0.75, 0.075), (A7, 0.62, 0.058), (D7 * 2.0, 0.35, 0.035), (D7 * 2.76, 0.2, 0.02)):
        y += sine(f * (1 + 0.02 * np.exp(-tt(n) / 0.006)), n, r.random()) * dec(n, d, 0.0006) * a * 0.5
    y += thump(n, 330, 160, 0.01, 0.022, 1.6) * 0.45
    return finish(y, 1.2, 130, push=3)


@fx('hit.ko', 4, loud=-9.5, maxlen=0.62)
def hit_ko(r, v):
    """Down for good: a cushion the size of a car, and the chrome powering off."""
    n = N(0.9)
    p = r.uniform(0.94, 1.06)
    t = tt(n)
    y = blast(n, 0.0012) * 0.7 + blast(n, 0.0070, 1.5) * 0.8 + thump(n, 230 * p, 45 * p, 0.042, 0.088, 2.0, hold=0.006) * 1.10
    y += layer(n, r, 130, 420, 0.052, 0.92) + layer(n, r, 380, 1900, 0.030, 0.80) + layer(n, r, 2000, 7000, 0.012, 0.42)
    f = 46 + 380 * p * np.exp(-t / 0.13)
    y += ladder(osc('saw', f, n) + osc('square', f * 0.501, n), 340 + 3600 * np.exp(-t / 0.13), 0.55, 1.4) * dec(n, 0.16, 0.010) * 0.80
    y += ring(n, r, 520 * p, STEEL, 0.09, 0.5, 0.5, 0.06, 0.012) * 0.30
    return finish(y, 1.5, 34, push=5, rel=0.03, phone=0.8)


def plates(n, r, t, g, f=(480, 1100)):
    return (ring(n, r, r.uniform(*f), WOOD, 0.045, 0.35, 0.5, 0.08, t) * 0.7 + ring(n, r, r.uniform(1100, 2300), STEEL, 0.06, 0.45, 0.5, 0.07, t) * 0.35) * g


@fx('body.fall', 4, loud=-13, maxlen=0.6)
def body_fall(r, v):
    n = N(0.75)
    y = np.zeros(n)
    t = 0.0
    for g in (1.0, 0.62, 0.5, 0.26, 0.14):
        y += thump(n, r.uniform(190, 250), r.uniform(70, 92), 0.018, 0.036, 1.6, 0.0012, t) * 0.85 * g + layer(n, r, 200, 900, 0.030, 0.75, 0.001, t0=t) * g + plates(n, r, t, 0.75 * g)
        t += r.uniform(0.045, 0.10)
    y += layer(n, r, 700, 3800, 0.09, 0.10, 0.02)  # cloth
    return finish(y, 1.4, 50, push=4)


def slam(n, r, p=1.0):
    y = blast(n, 0.0009) * 0.8 + blast(n, 0.0060, 1.5) * 0.9 + thump(n, 230 * p, 56 * p, 0.032, 0.075, 1.9) * 1.25
    y += layer(n, r, 100, 420, 0.045, 0.8) + layer(n, r, 420, 2200, 0.018, 0.55)
    return y + plates(n, r, 0.004, 0.6) + plates(n, r, r.uniform(0.03, 0.06), 0.4) + plates(n, r, r.uniform(0.08, 0.15), 0.25)


@fx('slam.wood', 3, loud=-10, maxlen=0.8)
def slam_wood(r, v):
    n = N(1.0)
    p = r.uniform(0.92, 1.1)
    y = slam(n, r, p) + ring(n, r, 112 * p, WOOD, 0.30, 0.35, 0.55, 0.05) * 1.0 + ring(n, r, 236 * p, WOOD, 0.16, 0.35, 0.55, 0.06, 0.003) * 0.7
    y += crumbs(n, r, 900, 0.10, 700, 4500, 0.01, 0.0035) * 0.9
    for _ in range(3):
        t = r.uniform(0.03, 0.2)
        y += ring(n, r, r.uniform(300, 700), WOOD, 0.06, 0.35, 0.6, 0.08, t) * 0.5 * np.exp(-t / 0.15)
    return finish(y, 1.5, 48, push=4.5, rel=0.025, phone=0.6)


@fx('slam.metal', 3, loud=-10, maxlen=1.15)
def slam_metal(r, v):
    """A shutter or a van door."""
    n = N(1.4)
    p = r.uniform(0.9, 1.12)
    y = slam(n, r, p) + ring(n, r, 92 * p, STEEL, 0.85, 0.30, 0.45, 0.06) * 0.62 + ring(n, r, 262 * p, STEEL, 0.50, 0.35, 0.5, 0.06, 0.002) * 0.52
    t = 0.05
    for _ in range(8):
        y += ring(n, r, r.uniform(380, 1300), STEEL, 0.12, 0.4, 0.5, 0.08, t) * 0.34 * np.exp(-t / 0.22)
        t += r.uniform(0.018, 0.06)
    return finish(y, 1.5, 46, push=4.5, rel=0.025, phone=0.6)


@fx('slam.glass', 3, loud=-11, maxlen=0.8)
def slam_glass(r, v):
    """It holds, just: the sheet bows, groans and starts to craze."""
    n = N(1.0)
    p = r.uniform(0.92, 1.1)
    t = tt(n)
    y = slam(n, r, p) * 0.9 + pane_crack(n, r, 1.0, 0.35)
    y += sine(142 * p * (1 + 0.10 * np.exp(-t / 0.05)), n) * dec(n, 0.13, 0.002) * (0.75 + 0.25 * np.sin(2 * np.pi * 17 * t)) * 0.75
    y += ring(n, r, 870 * p, GLASS, 0.24, 0.3, 0.5, 0.05) * 0.40 + cloud(r, n, 26, 0.03, 0.14, 2600, 9500, 0.32, 0.10)
    return finish(y, 1.4, 60, push=4)


@fx('slam.concrete', 3, loud=-10, maxlen=0.7)
def slam_concrete(r, v):
    n = N(0.9)
    p = r.uniform(0.92, 1.1)
    y = slam(n, r, p) + layer(n, r, 55, 190, 0.06, 0.7) + ring(n, r, 480 * p, WOOD, 0.045, 0.4, 0.6, 0.08) * 0.5
    y += crumbs(n, r, 1100, 0.15, 800, 5500, 0.015, 0.0035, 2.4) * 1.1 + gas(n, r, 2200, 420, 0.2, 0.15, 0.02) * 0.10
    return finish(y, 1.5, 44, push=4.5, rel=0.025, phone=0.7)


@fx('body.launch', 4, loud=-9.5, maxlen=0.8)
def body_launch(r, v):
    """Banked hits let go: whip crack, then the air closing behind them."""
    n = N(1.0)
    p = r.uniform(0.9, 1.12)
    t = tt(n)
    y = blast(n, 0.00012) * 1.0 + blast(n, 0.0008) * 0.7 + blast(n, 0.0045) * 0.7 + layer(n, r, 2600, 14000, 0.013, 0.72) + layer(n, r, 700, 3000, 0.018, 0.55)
    y += thump(n, 290 * p, 54 * p, 0.034, 0.085, 1.9) * 1.15 + layer(n, r, 100, 400, 0.05, 0.55)
    e = np.clip(t / 0.03, 0, 1) * np.exp(-np.maximum(t - 0.05, 0) / 0.16)
    fc = 330 + 3000 * p * np.exp(-t / 0.17)
    y += svf(white(n, r), fc, 1.5, 'bp') * e * 1.35 + svf(pink(n, r), fc * 0.45, 2.2, 'bp') * e * 1.0
    y += sine(70 + 360 * p * np.exp(-t / 0.16), n) * e * 0.30
    return finish(y, 1.4, 45, push=4.5, rel=0.03)


@fx('body.bowl', 3, loud=-10.5, maxlen=0.62)
def body_bowl(r, v):
    """One flying body meets three standing ones. Ten-pin, more or less."""
    n = N(0.75)
    y = np.zeros(n)
    t = 0.0
    for k in range(6):
        g = (1.0, 0.8, 0.66, 0.5, 0.34, 0.2)[k]
        y += (thump(n, r.uniform(210, 290), r.uniform(85, 120), 0.014, 0.036, 1.7, t0=t) * 0.95 + layer(n, r, 180, 900, 0.018, 0.5, t0=t)) * g
        y += ring(n, r, r.uniform(820, 1500), WOOD, 0.07, 0.25, 0.5, 0.05, t) * 0.85 * g + ring(n, r, r.uniform(1300, 2400), STEEL, 0.09, 0.4, 0.5, 0.06, t + 0.002) * 0.35 * g
        y += click(n, r, 3500, 0.001, t) * 0.4 * g
        t += r.uniform(0.028, 0.085)
    return finish(y, 1.4, 60, push=4.5)


# ================================================================== boots and coat
def heel(n, r, p, t=0.0, g=1.0):
    return (thump(n, 190 * p, 88 * p, 0.007, 0.013, 1.5, t0=t) * 0.8 + click(n, r, 2600 * p, 0.0012, t) * 0.35) * g


@fx('step.hard', 5, loud=-22, maxlen=0.2)
def step_hard(r, v):
    n = N(0.26)
    p = r.uniform(0.88, 1.14)
    y = heel(n, r, p) + layer(n, r, 350, 2200, 0.007, 0.5) + ring(n, r, 640 * p, WOOD, 0.02, 0.4, 0.5, 0.1) * 0.3
    y += layer(n, r, 900, 4200, 0.010, 0.26, 0.004, t0=r.uniform(0.045, 0.06)) + crumbs(n, r, 420, 0.04, 1500, 6500, 0.01, 0.0022) * 0.7
    return finish(y, 1.2, 75)


@fx('step.wet', 5, loud=-24, maxlen=0.26)
def step_wet(r, v):
    """Laid over any outdoor step when it rains."""
    n = N(0.32)
    y = layer(n, r, 700, 5200, 0.016, 0.42, 0.005) + layer(n, r, 3000, 12000, 0.035, 0.22, 0.012, t0=0.008) + bubbles(n, r, 7, 0.02, 0.035, 500, 1900, 0.32)
    y += layer(n, r, 1200, 7000, 0.018, 0.2, 0.006, t0=r.uniform(0.05, 0.08))
    return finish(y, 1.1, 180)


@fx('step.metal', 4, loud=-21, maxlen=0.3)
def step_metal(r, v):
    n = N(0.4)
    p = r.uniform(0.9, 1.12)
    y = heel(n, r, p) * 0.8 + ring(n, r, 236 * p, STEEL, 0.20, 0.3, 0.5, 0.08) * 0.55 + ring(n, r, 690 * p, STEEL, 0.09, 0.35, 0.5, 0.08, 0.002) * 0.35
    return finish(y + layer(n, r, 1200, 5500, 0.006, 0.3), 1.2, 85)


@fx('step.wood', 4, loud=-22, maxlen=0.22)
def step_wood(r, v):
    n = N(0.3)
    p = r.uniform(0.88, 1.14)
    y = heel(n, r, p) + ring(n, r, 128 * p, WOOD, 0.09, 0.35, 0.55, 0.06) * 0.9 + ring(n, r, 410 * p, WOOD, 0.04, 0.4, 0.5, 0.08, 0.001) * 0.4
    return finish(y + layer(n, r, 700, 3600, 0.007, 0.28), 1.2, 70)


@fx('step.marble', 5, loud=-21, maxlen=0.24)
def step_marble(r, v):
    n = N(0.3)
    p = r.uniform(0.9, 1.12)
    y = heel(n, r, p) * 0.85 + ring(n, r, 1480 * p, GLASS, 0.028, 0.3, 0.5, 0.07, m=5) * 0.45 + click(n, r, 4200 * p, 0.0014) * 0.45
    t = r.uniform(0.05, 0.065)
    y += click(n, r, 3300 * p, 0.0014, t) * 0.25 + ring(n, r, 1200 * p, GLASS, 0.022, 0.4, 0.5, 0.07, t, m=4) * 0.2 + layer(n, r, 1800, 7000, 0.02, 0.05, 0.01, t0=t)
    return finish(y, 1.15, 90)


@fx('step.soft', 4, loud=-25, maxlen=0.2)
def step_soft(r, v):
    n = N(0.26)
    p = r.uniform(0.88, 1.12)
    y = thump(n, 150 * p, 74 * p, 0.012, 0.022, 1.4, 0.002) * 0.8 + layer(n, r, 160, 900, 0.014, 0.4, 0.003) + layer(n, r, 900, 3800, 0.022, 0.10, 0.008)
    return finish(y, 1.1, 60)


@fx('coat', 4, loud=-20, maxlen=0.6)
def coat(r, v):
    """Wet rain coat snapping in the slipstream."""
    n = N(0.7)
    y = np.zeros(n)
    t = 0.01
    k = 0
    while t < 0.5:
        g = np.sin(np.pi * min(1, (t + 0.06) / 0.56)) * r.uniform(0.55, 1.0)
        f = r.uniform(0.8, 1.3)
        y += (layer(n, r, 260 * f, 1500 * f, 0.013, 0.7, 0.006, t0=t) + layer(n, r, 1500 * f, 6500, 0.006, 0.30, 0.003, t0=t + 0.004) + thump(n, 170 * f, 105 * f, 0.01, 0.014, 1.3, 0.004, t) * 0.5) * g
        t += r.uniform(0.032, 0.062) * (1 + 0.04 * k)
        k += 1
    y += layer(n, r, 300, 2600, 0.2, 0.10, 0.12)
    return finish(y, 1.2, 90, push=2)


@fx('dive', 3, loud=-15, maxlen=0.85)
def dive(r, v):
    """Take-off: boots, then a long breath of air with the coat in it."""
    n = N(1.1)
    p = r.uniform(0.92, 1.1)
    t = tt(n)
    e = pts(n, [(0, 0.0), (0.05, 0.35), (0.20, 1.0), (0.42, 0.55), (0.95, 0.0)], 'cos')
    fc = pts(n, [(0, 320), (0.20, 1500 * p), (0.5, 620), (1.0, 260)], 'exp')
    y = svf(white(n, r), fc, 1.3, 'bp') * e * 1.1 + svf(pink(n, r), fc * 0.38, 1.8, 'bp') * e * 1.2
    y *= 1 + 0.28 * np.sin(2 * np.pi * (19 - 8 * t) * t + r.uniform(0, 6))
    y += sine(74 + 90 * np.exp(-((t - 0.18) / 0.12) ** 2), n) * e * 0.42
    y += thump(n, 200, 84, 0.012, 0.03, 1.5) * 0.7 + layer(n, r, 500, 3200, 0.02, 0.25, 0.003)
    return finish(y, 1.2, 60, push=2.5, rel=0.05)


@fx('land', 3, loud=-13, maxlen=0.75)
def land(r, v):
    """Shoulder down, then the slide."""
    n = N(0.9)
    y = thump(n, 185, 58, 0.022, 0.06, 1.8) * 1.0 + layer(n, r, 120, 600, 0.03, 0.55) + layer(n, r, 700, 3200, 0.014, 0.35) + plates(n, r, 0.02, 0.3)
    t = tt(n)
    e = np.clip((t - 0.03) / 0.05, 0, 1) * np.exp(-np.maximum(t - 0.08, 0) / 0.15)
    rough = 0.45 + 0.55 * np.clip(np.abs(lp(white(n, r), 65, 1)) * 14, 0, 1.6)
    y += (bp(white(n, r), 480, 4200, 1) * 0.55 + bp(white(n, r), 2500, 9000, 1) * 0.18) * e * rough
    return finish(y, 1.3, 50, push=3, rel=0.03, phone=0.6)


# ================================================================== bullets that miss
@fx('miss.fast', 5, loud=-15, maxlen=0.26)
def miss_fast(r, v):
    n = N(0.32)
    p = r.uniform(0.85, 1.2)
    t = tt(n)
    e = np.where(t < 0.018, (t / 0.018) ** 2, np.exp(-(t - 0.018) / 0.036))
    fc = 900 * p + 6200 * p / (1 + np.exp((t - 0.026) / 0.009))
    y = svf(white(n, r), fc, 2.6, 'bp') * e * 1.3 + layer(n, r, 5000, 15000, 0.0016, 0.7, t0=0.014) + blast(n, 0.0002, t0=0.0165) * 0.7
    y += sine(fc * 0.35, n) * e * 0.22 + layer(n, r, 300, 1100, 0.03, 0.22, 0.008, t0=0.012)
    return finish(y, 1.3, 170, push=2.5)


@fx('miss.slow', 4, loud=-14, maxlen=1.15)
def miss_slow(r, v):
    """In Slowburn a round takes a second and a half to go past. You hear it spin."""
    n = N(1.5)
    p = [1.0, 0.86, 1.14, 0.94][v % 4]
    t = tt(n)
    c = 0.46
    d = np.sqrt(0.05 + ((t - c) * 2.2) ** 2)  # distance along the fly-by
    dop = 1 - 0.30 * np.tanh((t - c) / 0.15)
    e = (0.22 / d) ** 1.35 * np.clip(t / 0.08, 0, 1) * np.clip((1.45 - t) / 0.35, 0, 1)
    spin = 0.55 + 0.45 * np.sin(2 * np.pi * np.cumsum(34 * dop) / SR)
    f = 150 * p * dop
    y = (osc('saw', f, n) * 0.4 + osc('saw', f * 1.007, n) * 0.4 + sine(f * 0.5, n) * 0.8) * spin
    y = svf(y, 500 + 2600 * e, 1.6, 'lp') * e * 0.75
    y += svf(white(n, r), 1250 * p * dop, 3.0, 'bp') * e * spin * 1.4 + svf(white(n, r), 4200 * dop, 1.6, 'bp') * e ** 1.6 * 0.6
    y += sine(2350 * p * dop, n) * e ** 2 * spin * 0.10
    return finish(y, 1.3, 55, push=2.5, rel=0.08)


# ================================================================== the Runner
@fx('hero.hurt', 4, loud=-11, maxlen=0.5)
def hero_hurt(r, v):
    n = N(0.6)
    t = tt(n)
    y = blast(n, 0.0010) * 0.8 + thump(n, 290, 78, 0.022, 0.046, 1.9) * 1.0 + layer(n, r, 200, 900, 0.040, 1.0) + layer(n, r, 900, 4200, 0.018, 0.62)
    # the chip stutters
    g = np.repeat(r.random(40) > 0.45, N(0.011))[:n].astype(float)
    g = fit(g, n) * np.exp(-t / 0.10)
    y += crush(bp(white(n, r), 900, 5200) * 0.8, 5, 9) * g * 0.36 + osc('square', 440 * 2 ** (np.repeat(r.integers(-9, 9, 60), N(0.011))[:n] / 12.0), n) * g * 0.14
    return finish(y, 1.5, 55, push=4)


@fx('hero.down', 1, loud=-10, maxlen=2.2, stereo=True)
def hero_down(r, v):
    """Lights out: the whole world winds down to nothing."""
    n = N(3.0)
    t = tt(n)
    k = np.exp(-t / 0.62)
    y = np.zeros((2, n))
    for m, g in ((38, 0.5), (50, 0.5), (57, 0.35), (58, 0.3), (65, 0.22)):
        y += uni('saw', midi(m) * (0.06 + 0.94 * k), n, 5, 16, 0.9, 3, m) * g * 0.5
    y = ladder(y, 180 + 4200 * k, 0.35, 1.2) * dec(n, 0.75, 0.004) * 0.8
    y += st(thump(n, 170, 28, 0.16, 0.45, 2.0, hold=0.02) * 1.3 + blast(n, 0.006) * 0.7 + layer(n, r, 300, 2500, 0.05, 0.6))
    y += np.stack([svf(white(n, r), 260 + 5000 * k, 1.2, 'bp') * dec(n, 0.6, 0.02) * 0.30 for _ in range(2)])
    ir = room([2.0, 2.4, 2.4, 2.2, 1.8, 1.3, .9, .5, .3], tone=[-4, -2, 0, 0, -1, -4, -8, -14, -20], length=2.2, build=0.02, seed=15)
    y = conv(y, ir, 0.45, 1.0, tail=False)
    return finish(y, 1.4, 28, push=4, rel=0.1, phone=1.0)


# ================================================================== handling guns (sequenced by the game per weapon)
@fx('mech.out', 3, loud=-19, maxlen=0.24)
def mech_out(r, v):
    """Magazine release and draw."""
    n = N(0.3)
    p = r.uniform(0.92, 1.1)
    y = clack(n, r, 2900 * p, 0.03) * 0.8 + clack(n, r, 1900 * p, 0.05, 0.055, 1.0, 0.4)
    t = tt(n)
    y += bp(white(n, r), 1600, 6500, 1) * np.clip((t - 0.06) / 0.02, 0, 1) * np.exp(-np.maximum(t - 0.08, 0) / 0.03) * 0.22 * (0.6 + 0.4 * np.sin(2 * np.pi * 95 * t))
    return finish(y, 1.2, 180)


@fx('mech.in', 3, loud=-16, maxlen=0.24)
def mech_in(r, v):
    """Magazine seated: slide, chunk."""
    n = N(0.32)
    p = r.uniform(0.92, 1.1)
    t = tt(n)
    y = bp(white(n, r), 1400, 5200, 1) * np.clip(t / 0.02, 0, 1) * (t < 0.052) * 0.20
    y += clack(n, r, 1500 * p, 0.06, 0.052, 1.0, 1.5) + clack(n, r, 2700 * p, 0.03, 0.060, 0.6) + ring(n, r, 330 * p, WOOD, 0.05, 0.4, 0.5, 0.06, 0.052) * 0.8
    return finish(y, 1.3, 120, push=2)


@fx('mech.rack', 3, loud=-15, maxlen=0.3)
def mech_rack(r, v):
    """Slide back, slide home."""
    n = N(0.4)
    p = r.uniform(0.92, 1.1)
    t = tt(n)
    y = clack(n, r, 1850 * p, 0.05, 0.0, 0.8, 0.8) + bp(white(n, r), 1500, 6000, 1) * np.clip((t - 0.01) / 0.02, 0, 1) * (t < 0.085) * 0.16
    y += clack(n, r, 1400 * p, 0.07, 0.098, 1.1, 1.4) + clack(n, r, 3100 * p, 0.035, 0.104, 0.7)
    return finish(y, 1.3, 130, push=2)


@fx('mech.shell', 3, loud=-18, maxlen=0.2)
def mech_shell(r, v):
    """A cartridge thumbed into a tube."""
    n = N(0.26)
    p = r.uniform(0.92, 1.1)
    y = ring(n, r, 900 * p, WOOD, 0.03, 0.4, 0.5, 0.06) * 0.6 + clack(n, r, 2300 * p, 0.03, 0.045, 1.0, 0.7) + ring(n, r, 520 * p, WOOD, 0.04, 0.4, 0.5, 0.06, 0.045) * 0.7
    return finish(y, 1.2, 150)


@fx('mech.dry', 3, loud=-19, maxlen=0.14)
def mech_dry(r, v):
    n = N(0.2)
    y = clack(n, r, r.uniform(2900, 3500), 0.022, 0.0, 0.5) + clack(n, r, r.uniform(2000, 2400), 0.03, 0.021, 1.0, 0.7)
    return finish(y, 1.2, 200)


@fx('mech.power', 2, loud=-19, maxlen=0.55)
def mech_power(r, v):
    """A cell taking charge: Longshot, Shunt, and the drones when they wake."""
    n = N(0.7)
    f = pts(n, [(0, 240), (0.32, 880 * (1 + 0.12 * v)), (0.7, 884 * (1 + 0.12 * v))], 'exp')
    e = pts(n, [(0, 0), (0.05, 0.4), (0.30, 1), (0.36, 0.45), (0.7, 0)])
    y = (sine(f, n) + 0.35 * sine(f * 2.004, n) + 0.2 * osc('saw', f, n)) * e * 0.6 + svf(white(n, r), f * 3, 6, 'bp') * e * 0.5
    return finish(y + clack(n, r, 2600, 0.03, 0.325, 0.35), 1.2, 180)
