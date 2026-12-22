"""Guns. Layers: blast wave (transient), air and crack (first 30 ms), chest and body (first 100 ms, noise so they never
ring like a drum), a short falling punch, mechanism, reflections, tail. Each layer is clipped on its own so the sum keeps
its shape: a hard edge, then weight, then air.
Personalities: Twins crisp and paired, Hornet a buzzing stitch, Loudhailer a door leaving its frame, Longshot a rail
tearing the air, Shunt a mortar that inhales. Enemy guns bark in the middle so yours always read in front."""
from parts import *  # noqa: F401,F403
from nhdsp import *  # noqa: F401,F403


def layer(n, r, f1, f2, tau, g, att=0.0, dirt=1.4, t0=0.0, o=2):
    """Band of noise at a known level, clipped before its envelope so it is dense rather than spiky."""
    y = bp(white(n + 2400, r), f1, f2, o)[2400:]
    y = np.tanh(y / np.std(y) * dirt) / np.tanh(dirt)
    return y * _sh(dec(n, tau, att), t0) * g


def _sh(e, t0):
    k = N(t0)
    return np.concatenate([np.zeros(k), e[:len(e) - k]]) if k else e


def bang(r, n, p=1.0, T=(0.00025, 0.0010, 0.0030), tg=(0.8, 0.7, 0.5), air=(5500, 16000, 0.004, 0.3), crack=(1300, 6500, 0.010, 0.5),
         chest=(300, 1200, 0.018, 0.42), body=(95, 330, 0.028, 0.5), drop=(320, 85, 0.024, 0.036, 0.85), ref=((0.0072, 0.0131, 0.0217), (0.16, 0.12, 0.08), 4200),
         tl=(0.10, 3600, 480, 0.06, 0.07)):
    y = sum(g * blast(n, t / p, 1.4) for t, g in zip(T, tg))
    y += layer(n, r, *air) + layer(n, r, *crack) + layer(n, r, *chest) + layer(n, r, *body, att=0.0012)
    f0, f1, tp, ta, g = drop
    y += thump(n, f0 * p, f1 * p, tp, ta, 1.5) * g
    y = taps(y, r, *ref)
    y += tail(n, r, tl[0], tl[1], tl[2], tl[3], 0.003, 0.004) * tl[4] * 2.2
    return y


def finish(x, drive=1.3, lo=45, ceil=-1.5, push=0.0, rel=0.018, eq=(), phone=0.0):
    x = norm(x)
    if phone:
        x = norm(lift(x, phone))
    x = sat(x, drive, 0.06) if drive else x
    x = hp(x, lo, 2)
    for e in eq:
        x = shelf(x, e[1], e[2], e[0] == 'hi') if e[0] in ('hi', 'lo') else peq(x, e[1], e[2], e[3])
    return limit(norm(x), ceil, 0.0006, rel, gain=push)


@fx('gun.twins', 6, loud=-10, maxlen=0.42)
def twins(r, v):
    """Even variants are the left pistol, odd the right: a hair higher and brighter, so a volley walks tick-tock."""
    n = N(0.5)
    p = (1.0 if v % 2 == 0 else 1.11) * r.uniform(0.985, 1.015)
    y = bang(r, n, p, T=(0.00022, 0.0010, 0.0029), tg=(0.95, 0.7, 0.45), air=(6000, 17000, 0.0055, 0.44), crack=(1500 * p, 7500, 0.0125, 0.74),
             chest=(330 * p, 1300 * p, 0.019, 0.60), body=(115 * p, 340 * p, 0.024, 0.46), drop=(400, 104, 0.020, 0.028, 0.86))
    # the reflex-chip "zip": a quick falling partial that makes it a Vey City gun, not a film prop
    y += sine(620 * p + 2900 * p * np.exp(-tt(n) / 0.011), n) * dec(n, 0.018, 0.0008) * 0.22
    y += clack(n, r, 3900 * p, 0.03, 0.036 + r.uniform(0, 0.004), 0.10) + clack(n, r, 3100 * p, 0.035, 0.066 + r.uniform(0, 0.006), 0.10)
    return finish(y, 1.4, 60, push=4.5, eq=(('pk', 480, -2.5, 1.2), ('pk', 3400, 1.5, 0.9)))


@fx('gun.hornet', 6, loud=-11.5, maxlen=0.24)
def hornet(r, v):
    n = N(0.32)
    p = [1.0, 1.035, 0.975, 1.02, 0.96, 1.05][v % 6]
    y = bang(r, n, p, T=(0.00018, 0.0008, 0.0021), tg=(0.9, 0.7, 0.4), air=(6500, 17000, 0.0040, 0.38), crack=(1900, 7500, 0.0088, 0.62),
             chest=(420, 1500, 0.011, 0.42), body=(135, 420, 0.016, 0.50), drop=(470, 145, 0.013, 0.019, 0.85), ref=((0.0061, 0.0118), (0.14, 0.09), 4500),
             tl=(0.055, 3500, 700, 0.04, 0.05))
    # the sting: a nasal reed at a fixed pitch, so fifteen a second fuse into one angry note
    b = osc('saw', 233 * p, n, r.random()) * dec(n, 0.019, 0.0015)
    y += peq(bp(b, 700, 3600, 1), 1500, 9, 2.0) * 0.42
    y += clack(n, r, 4600 * p, 0.018, 0.027 + r.uniform(0, 0.003), 0.14)
    return finish(y, 1.5, 90, push=4, eq=(('pk', 520, -2, 1.2), ('pk', 3000, 1.5, 0.8)))


@fx('gun.loudhailer', 4, loud=-6.5, maxlen=0.85)
def loudhailer(r, v):
    """Boot, hinge, splinters, and then the pump."""
    n = N(1.0)
    p = r.uniform(0.96, 1.05)
    y = bang(r, n, p, T=(0.0003, 0.0015, 0.0055), tg=(0.8, 0.9, 0.9), air=(5000, 15000, 0.012, 0.52), crack=(1100, 6500, 0.030, 0.98),
             chest=(260, 1000, 0.050, 0.95), body=(85, 280, 0.055, 0.78), drop=(290, 52, 0.040, 0.066, 1.12),
             ref=((0.0093, 0.0174, 0.0289, 0.043), (0.26, 0.2, 0.15, 0.1), 3200), tl=(0.15, 3400, 300, 0.09, 0.14))
    # the door: hollow panel, frame splitting, hinges
    d = ring(n, r, 172 * p, WOOD, 0.20, 0.6, 0.55, 0.05, 0.002) * 0.85 + ring(n, r, 410 * p, WOOD, 0.10, 0.5, 0.6, 0.06, 0.007) * 0.6
    d += crumbs(n, r, 2600, 0.07, 1100, 5200, 0.012, 0.0030, 2.6) * np.exp(-tt(n) / 0.09) * 0.62
    d += ring(n, r, 1150 * p, STEEL, 0.16, 0.6, 0.6, 0.06, 0.021, m=7) * 0.16
    y = finish(y + d, 1.7, 40, push=6, rel=0.03, phone=0.5, eq=(('pk', 430, -2.5, 1.0), ('pk', 2600, 1.5, 0.8)))
    # chk-chk
    t1, t2 = 0.335 + r.uniform(-0.01, 0.01), 0.455 + r.uniform(-0.01, 0.01)
    k = clack(n, r, 1500 * p, 0.05, t1, 1.0, 0.8) + clack(n, r, 2300, 0.03, t1 + 0.016, 0.6)
    k += burst(n, r, 1400, 5200, 0.018, 0.012, t1 + 0.02) * 0.10
    k += clack(n, r, 1240 * p, 0.06, t2, 1.15, 1.1) + clack(n, r, 1900, 0.035, t2 + 0.012, 0.7)
    return y + norm(sat(k, 1.6), 0.24)


@fx('gun.longshot', 4, loud=-7.5, maxlen=1.05)
def longshot(r, v):
    n = N(1.4)
    p = r.uniform(0.97, 1.04)
    t = tt(n)
    y = bang(r, n, p, T=(0.00010, 0.00045, 0.0028), tg=(1.2, 0.8, 0.7), air=(6000, 18000, 0.012, 0.55), crack=(1800, 9000, 0.020, 0.60),
             chest=(300, 1300, 0.034, 0.62), body=(90, 300, 0.050, 0.66), drop=(320, 46, 0.040, 0.080, 1.05),
             ref=((0.011, 0.023, 0.041, 0.067), (0.2, 0.17, 0.14, 0.1), 3800), tl=(0.28, 4400, 340, 0.16, 0.11))
    # the slug tearing the air away from you
    y += svf(white(n, r), 650 + 8800 * np.exp(-t / 0.085), 1.6, 'bp') * dec(n, 0.13, 0.002) * 1.15
    # rail resonance: inharmonic partials sliding down together
    f = 300 * p + 3400 * p * np.exp(-t / 0.046)
    res = sum(g * sine(f * k, n, r.random()) for k, g in ((1, 1.0), (1.414, 0.55), (2.76, 0.32)))
    y += fold(res * dec(n, 0.075, 0.001) * 0.5, 1.6) * 0.50
    y += ring(n, r, 587.3 * p, BAR, 1.0, 0.7, 0.5, 0.004) * 0.10
    y = finish(y, 1.5, 36, push=5, rel=0.03, eq=(('pk', 450, -2, 1.0), ('pk', 3000, 1.5, 0.8)))
    # capacitors refilling
    m = N(0.5)
    w = sine(pts(m, [(0, 310), (0.36, 1240), (0.5, 1244)], 'exp'), m) + 0.4 * sine(pts(m, [(0, 621), (0.36, 2490), (0.5, 2488)], 'exp'), m)
    w *= pts(m, [(0, 0), (0.1, 0.35), (0.34, 1), (0.37, 0.5), (0.5, 0)])
    add(y, w, 0.42, 0.016)
    add(y, clack(N(0.12), r, 2100, 0.05, 0, 1, 0.5), 0.785, 0.09)
    return y


@fx('gun.shunt', 3, loud=-9, maxlen=0.8)
def shunt(r, v):
    n = N(1.0)
    p = r.uniform(0.95, 1.06)
    t = tt(n)
    y = bang(r, n, p, T=(0.0006, 0.0022, 0.0075), tg=(0.35, 0.6, 1.0), air=(4500, 12000, 0.010, 0.10), crack=(900, 4500, 0.022, 0.42),
             chest=(240, 900, 0.050, 0.74), body=(70, 240, 0.070, 0.80), drop=(230, 48, 0.055, 0.105, 1.2),
             ref=((0.010, 0.021, 0.036), (0.22, 0.17, 0.12), 2600), tl=(0.17, 2400, 240, 0.12, 0.12))
    # tube: noise into harmonics of an open pipe that relaxes in pitch
    nz = gas(n, r, 5200, 600, 0.03, 0.06)
    f = 118 * p * (1 + 0.8 * np.exp(-t / 0.03))
    tube = sum(svf(nz, f * k, 9, 'bp') * g for k, g in ((1, 0.8), (2, 1.0), (3, 0.9), (5, 0.6), (7, 0.4)))
    y += tube * 2.6
    y += sine(260 + 1300 * np.exp(-t / 0.035), n) * dec(n, 0.045, 0.004) * 0.35
    y += hp(gas(n, r, 9000, 2600, 0.12, 0.11, 0.02), 1800) * 0.16
    y += clack(n, r, 1300, 0.05, 0.0, 0.3) + clack(n, r, 1750, 0.05, 0.17, 0.16, 0.5)
    return finish(y, 1.5, 38, push=5, rel=0.03, phone=0.7, eq=(('pk', 1200, 1.5, 0.7),))


@fx('gun.slow', 3, loud=-11, maxlen=1.4)
def slow_layer(r, v):
    """Laid under any hero shot in Slowburn: huge, round, no edges."""
    n = N(2.0)
    p = [1.0, 0.94, 1.07][v % 3]
    t = tt(n)
    y = thump(n, 150 * p, 34 * p, 0.16, 0.30, 1.6, att=0.010, hold=0.02) * 1.1
    y += layer(n, r, 90, 300, 0.16, 0.42, att=0.012) + layer(n, r, 260, 900, 0.12, 0.26, att=0.012)
    y += svf(white(n, r), 260 + 2600 * np.exp(-t / 0.14), 1.1, 'bp') * dec(n, 0.26, 0.018) * 0.42
    ir = room([1.2, 1.6, 1.8, 1.7, 1.4, 1.0, .6, .4, .3], tone=[-4, -1, 0, 0, -2, -5, -10, -16, -24], length=1.6, build=0.03, seed=5)
    y = mono(conv(y, ir, 0.5, 1.0, tail=False))
    return finish(y, 1.3, 34, push=3, rel=0.08, phone=1.8)


# -------------------------------------------------------------- the other side
@fx('foe.smg', 5, loud=-12, maxlen=0.30)
def foe_smg(r, v):
    n = N(0.36)
    p = r.uniform(0.94, 1.07)
    y = bang(r, n, p, T=(0.0004, 0.0013, 0.0024), tg=(0.5, 0.9, 0.4), air=(4500, 9000, 0.004, 0.10), crack=(900, 3800, 0.012, 0.60),
             chest=(330, 1100, 0.020, 0.62), body=(160, 420, 0.024, 0.45), drop=(520, 190, 0.014, 0.024, 0.7),
             ref=((0.0083, 0.0162, 0.027), (0.25, 0.2, 0.13), 3000), tl=(0.075, 2400, 500, 0.05, 0.08))
    return finish(y, 1.6, 130, push=4, eq=(('hi', 6500, -6),))


@fx('foe.shotgun', 3, loud=-10.5, maxlen=0.6)
def foe_shotgun(r, v):
    n = N(0.7)
    p = r.uniform(0.94, 1.06)
    y = bang(r, n, p, T=(0.0006, 0.0020, 0.0045), tg=(0.5, 0.9, 0.7), air=(4000, 9000, 0.006, 0.10), crack=(700, 3400, 0.022, 0.55),
             chest=(230, 950, 0.040, 0.65), body=(90, 280, 0.045, 0.65), drop=(300, 78, 0.026, 0.045, 0.9),
             ref=((0.0107, 0.021, 0.035), (0.28, 0.22, 0.15), 2500), tl=(0.13, 2300, 320, 0.08, 0.13))
    return finish(y, 1.6, 70, push=4.5, rel=0.025, eq=(('hi', 6000, -5),))


@fx('foe.rifle', 3, pack='foes', loud=-9, maxlen=1.0)
def foe_rifle(r, v):
    """Sniper: a cold crack, a gap, and the building answering."""
    n = N(1.3)
    p = r.uniform(0.96, 1.05)
    y = bang(r, n, p, T=(0.00012, 0.0008, 0.0020), tg=(1.1, 0.8, 0.4), air=(5500, 15000, 0.008, 0.40), crack=(1700, 7000, 0.017, 0.62),
             chest=(350, 1400, 0.024, 0.42), body=(110, 340, 0.034, 0.50), drop=(380, 80, 0.022, 0.040, 0.85), tl=(0.26, 3200, 340, 0.2, 0.07))
    dry = y.copy()
    for tm, g in ((0.093, 0.34), (0.171, 0.26), (0.262, 0.19), (0.39, 0.12)):
        k = N(tm)
        y[k:] += lp(dry, 3600 - 5200 * tm, 2)[:n - k] * g
    return finish(y, 1.4, 60, push=4.5, eq=(('pk', 3600, 2, 0.9),))


@fx('foe.cannon', 4, pack='foes', loud=-9.5, maxlen=0.55)
def foe_cannon(r, v):
    n = N(0.7)
    p = r.uniform(0.94, 1.06)
    y = bang(r, n, p, T=(0.0005, 0.0020, 0.0050), tg=(0.55, 0.8, 0.8), air=(4000, 10000, 0.006, 0.12), crack=(800, 4200, 0.024, 0.66),
             chest=(240, 900, 0.044, 0.80), body=(80, 260, 0.046, 0.72), drop=(280, 62, 0.030, 0.050, 0.95),
             ref=((0.012, 0.025, 0.04), (0.25, 0.2, 0.14), 2400), tl=(0.12, 1900, 260, 0.08, 0.12))
    y += clack(n, r, 1200 * p, 0.07, 0.055, 0.22, 0.6)
    return finish(y, 1.6, 48, push=5, rel=0.025, eq=(('hi', 6500, -4),))


@fx('foe.drone', 3, pack='foes', loud=-13, maxlen=0.30)
def foe_drone(r, v):
    n = N(0.36)
    p = r.uniform(0.93, 1.08)
    t = tt(n)
    f = 420 * p + 2500 * p * np.exp(-t / 0.026)
    y = fold(sine(f, n) * dec(n, 0.034, 0.0006), 2.2) * 0.8
    y += sine(f * 1.503, n) * dec(n, 0.024) * 0.4
    y += layer(n, r, 3000, 12000, 0.006, 0.35) + layer(n, r, 180, 600, 0.02, 0.35) + blast(n, 0.0008) * 0.4
    y += crumbs(n, r, 900, 0.05, 3500, 11000, 0.01, 0.0015) * 0.4
    return finish(taps(y, r, (0.009, 0.019), (0.22, 0.14), 4000), 1.2, 110, push=2)


@fx('foe.minigun', 6, pack='roof', loud=-11.5, maxlen=0.26)
def foe_minigun(r, v):
    """One round of a stream at 30 a second or so; the barrel cluster rings on a fixed pitch."""
    n = N(0.32)
    p = [1.0, 1.03, 0.97, 1.05, 0.98, 1.01][v % 6]
    y = bang(r, n, p, T=(0.00035, 0.0012, 0.0030), tg=(0.6, 0.8, 0.6), air=(5000, 12000, 0.0035, 0.18), crack=(1000, 4800, 0.010, 0.55),
             chest=(280, 1100, 0.017, 0.52), body=(90, 300, 0.024, 0.62), drop=(360, 88, 0.018, 0.028, 0.95), ref=((0.0081, 0.0169), (0.2, 0.14), 3000),
             tl=(0.06, 2300, 350, 0.05, 0.08))
    y += ring(n, r, 740, STEEL, 0.09, 0.6, 0.5, 0.004) * 0.22
    return finish(y, 1.5, 58, push=4)
