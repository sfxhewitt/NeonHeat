"""SLOWBURN itself: going in, being in, coming out."""
from parts import *  # noqa: F401,F403
from nhdsp import *  # noqa: F401,F403
from sfx_guns import finish, layer
from sfx_world import cloud

HALL = dict(t60=[3.0, 3.4, 3.4, 3.2, 2.9, 2.5, 1.9, 1.2, 0.7], tone=[-6, -3, 0, 0, 0, -1, -3, -7, -13], length=2.8, build=0.02, seed=21)
IN = 0.135  # the suck lasts this long; the drop lands when the world has reached its slow speed


@fx('slow.enter', 1, loud=-8.5, stereo=True, maxlen=2.3)
def slow_enter(r, v):
    """Everything is pulled backwards through a keyhole, a 15 ms hole, then the floor drops out."""
    n = N(3.0)
    m = N(IN)
    u = np.linspace(0, 1, m)
    y = np.zeros((2, n))
    # A: the suck. Wide and dull at first, narrow and bright at the end: a room collapsing to a point.
    rise = np.exp((u - 1) * 4.2)
    for ch in range(2):
        a = svf(white(m, r), 280 + 7200 * u ** 2.4, 1.1, 'bp') * rise * 1.55
        a += svf(pink(m, r), 160 + 1500 * u ** 1.6, 1.6, 'bp') * rise * 1.3
        y[ch, :m] += a * (1.0 - 0.25 * u)
    chord = sum(uni('saw', midi(k) * (0.72 + 0.28 * u ** 1.5), m, 5, 20, 1.0, 0, k) for k in (50, 57, 65, 69))
    y[:, :m] += svf(chord, 300 + 5200 * u ** 2, 0.9, 'lp') * rise * 0.40
    y[:, :m] += st(sine(70 + 420 * u ** 2.6, m) * rise * 0.55)
    y[:, :m] *= np.where(u > 0.93, np.clip((1 - u) / 0.07, 0, 1) ** 1.5, 1)
    # B: the drop
    i = m + N(0.012)
    b = n - i
    t = tt(b)
    d = thump(b, 168, 29, 0.21, 0.62, 2.1, att=0.0012, hold=0.05) * 1.5 + blast(b, 0.0100, 1.4) * 0.9 + blast(b, 0.0016) * 0.35
    d += thump(b, 336, 60, 0.18, 0.26, 1.8, att=0.002) * 0.42 + layer(b, r, 90, 420, 0.11, 0.62) + layer(b, r, 420, 2200, 0.030, 0.42)
    y[:, i:] += st(d)
    # the platter being held down: a chord that loses its nerve
    k = 0.10 + 0.90 * np.exp(-t / 0.26)
    brake = sum(uni('saw', midi(q) * k, b, 5, 14, 0.9, 2, q + 9) for q in (50, 57, 62, 65))
    y[:, i:] += ladder(brake, 220 + 5200 * k ** 2, 0.45, 1.3) * dec(b, 0.36, 0.004) * 0.72
    # C: crystal hangs in the air
    for q in range(26):
        f = midi(r.choice([86, 89, 93, 98, 101, 105, 110, 113])) * r.uniform(0.996, 1.004)
        t0 = r.exponential(0.13)
        e = np.clip((t - t0) / 0.05, 0, 1) * np.exp(-np.maximum(t - t0, 0) / r.uniform(0.25, 0.6))
        add(y, sine(f, b, r.random()) * e * r.uniform(0.012, 0.034), IN + 0.012, 1.0, r.uniform(-0.95, 0.95))
    ir = room(**HALL)
    wet = conv(hp(y, 160), ir, 0.40, 0.0, tail=False)
    y = y + wet
    return finish(y, 1.35, 24, push=5, rel=0.07, phone=1.3)


@fx('slow.gasp', 1, loud=-13.5, stereo=True, maxlen=0.24)
def slow_gasp(r, v):
    """The breath in through the teeth. The game freezes for 75 ms before time lands: this fills it, rising all the way,
    and the crack cuts it off."""
    n = N(0.24)
    t = tt(n)
    u = np.clip(t / 0.085, 0, 1)
    e = (0.10 + 0.90 * u ** 1.7) * np.clip(t / 0.004, 0, 1) * np.exp(-np.maximum(t - 0.10, 0) / 0.035)
    y = np.zeros((2, n))
    for ch in range(2):
        h = white(n, r)
        y[ch] += (svf(h, 900 + 1100 * u, 3.2, 'bp') * 0.8 + svf(h, 2300 + 1200 * u, 4.0, 'bp') * 1.1 + svf(h, 3700 + 1900 * u, 3.0, 'bp') * 1.1 + svf(h, 7200 + 3200 * u, 1.4, 'bp') * 0.8) * e
    y += st((sine(90 + 900 * u ** 1.6, n) * 0.55 + osc('saw', 80 + 860 * u ** 1.6, n) * 0.18) * e * u)
    rise = sum(uni('saw', midi(q) * (0.5 + 0.5 * u ** 1.2), n, 5, 18, 1.0, 0, q) for q in (62, 69, 74, 77))
    y += svf(rise, 600 + 9000 * u ** 1.5, 1.0, 'lp') * e * 0.34
    return finish(y, 1.2, 140, push=2)


@fx('slow.crack', 1, loud=-6.0, stereo=True, maxlen=1.8)
def slow_crack(r, v):
    """The world lands on you all at once. First millisecond: a whip. First tenth: a door, a drum and a window."""
    b = N(2.2)
    t = tt(b)
    y = np.zeros((2, b))
    c = blast(b, 0.00010) * 1.5 + blast(b, 0.0005) * 1.0 + blast(b, 0.0028) * 0.9 + blast(b, 0.0090, 1.5) * 1.0
    c += layer(b, r, 3500, 17000, 0.014, 1.05) + layer(b, r, 1200, 5200, 0.026, 0.95) + layer(b, r, 260, 1100, 0.050, 1.0) + layer(b, r, 80, 270, 0.070, 0.85)
    c += thump(b, 280, 47, 0.045, 0.120, 2.1, hold=0.008) * 1.4
    y += st(c)
    # more cracks a few milliseconds apart, left and right: too much landing at once to count
    for tm, pan, g in ((0.013, -0.7, 0.6), (0.024, 0.75, 0.55), (0.041, -0.35, 0.4), (0.058, 0.4, 0.3), (0.083, -0.6, 0.2)):
        k = b - N(tm)
        q = blast(k, 0.0003) * 0.8 + layer(k, r, 1500, 9000, 0.014, 0.8) + thump(k, 320, 120, 0.014, 0.03, 1.6) * 0.6
        add(y, q, tm, g, pan)
    for ch in range(2):
        y[ch] += cloud(r, b, 60, 0.01, 0.20, 2600, 11000, 0.34, 0.13, amp_tau=0.35)
        y[ch] += svf(white(b, r), 1500 + 9000 * np.exp(-t / 0.16), 0.7, 'lp') * dec(b, 0.20, 0.001) * 0.24
    ir = room(t60=[1.0, 1.3, 1.5, 1.5, 1.4, 1.2, 1.0, .7, .5], tone=[-6, -3, -1, 0, 0, -1, -2, -5, -9], length=1.4, build=0.006, seed=23)
    y += conv(hp(y, 180), ir, 0.30, 0.0, tail=False)
    return finish(y, 1.5, 30, push=5.5, rel=0.045, phone=0.9)


@fx('slow.hold', 1, pack='hold', loud=-27, stereo=True, loop=True)
def slow_hold(r, v):
    """Five seconds of held breath: glass partials beating against each other over a very low note. Every partial fits
    the loop a whole number of times, so there is no seam to hide."""
    L = 5.5
    n = N(L)
    t = tt(n)
    q = lambda f: np.round(f * L) / L  # noqa: E731
    y = np.zeros((2, n))
    for k in range(40):
        f = midi(r.choice([86, 88, 89, 93, 95, 98, 100, 101, 105, 107, 110, 113, 117])) * r.uniform(0.997, 1.003)
        c = int(r.integers(1, 5))
        am = np.clip(np.sin(2 * np.pi * c * t / L + r.uniform(0, 6.28)), 0, 1) ** 2.2
        am *= 0.8 + 0.2 * np.sin(2 * np.pi * q(r.uniform(3, 7)) * t)
        g = (2000 / f) ** 0.7 * r.uniform(0.3, 1.0)
        p = r.uniform(-1, 1)
        s = np.sin(2 * np.pi * q(f) * t + r.uniform(0, 6.28)) * am * g
        y[0] += s * np.cos((p + 1) * np.pi / 4)
        y[1] += s * np.sin((p + 1) * np.pi / 4)
    y *= 0.115
    for f, g in ((73.4, 0.13), (110.0, 0.09), (146.8, 0.08), (174.6, 0.05), (220.0, 0.035)):
        for ch in range(2):
            y[ch] += np.sin(2 * np.pi * q(f + 0.13 * (ch * 2 - 1)) * t + ch) * g * (0.72 + 0.28 * np.sin(2 * np.pi * 2 * t / L + ch)) * 0.55
    # air: noise built in the frequency domain, so it is periodic by construction
    fr = np.fft.rfftfreq(n, 1 / SR)
    for ch in range(2):
        sp = np.exp(1j * r.uniform(0, 2 * np.pi, len(fr))) * (np.exp(-((np.log2(np.maximum(fr, 20) / 6200)) / 0.8) ** 2) + 0.35 * np.exp(-((np.log2(np.maximum(fr, 20) / 520)) / 0.7) ** 2))
        a = np.fft.irfft(sp, n)
        y[ch] += a / a.std() * 0.018 * (0.65 + 0.35 * np.sin(2 * np.pi * t / L + ch * 1.7))
    return y / np.abs(y).max() * 0.5


@fx('slow.heart', 2, loud=-14, maxlen=0.75)
def slow_heart(r, v):
    """Lub-dub from the inside. The second harmonic carries it on a phone."""
    n = N(0.9)
    y = np.zeros(n)
    for t0, g, p in ((0.0, 1.0, 1.0), (0.235, 0.72, 1.16)):
        y += thump(n, 128 * p, 45 * p, 0.032, 0.056, 2.4, 0.006, t0) * g * 0.95 + thump(n, 290 * p, 142 * p, 0.03, 0.042, 1.8, 0.005, t0) * g * 0.85
        y += layer(n, r, 150, 520, 0.034, 0.42, 0.007, t0=t0) * g + layer(n, r, 500, 1600, 0.010, 0.06, 0.004, t0=t0) * g
    return finish(y * (1 + 0.03 * v), 1.5, 36, push=2.5, rel=0.06, phone=1.0)


@fx('slow.breath', 2, loud=-23, maxlen=1.35)
def slow_breath(r, v):
    """v0 in, v1 out: close, unhurried, behind the teeth."""
    n = N(1.5)
    t = tt(n)
    if v == 0:
        e = pts(n, [(0, 0), (0.15, 0.25), (0.75, 1.0), (0.98, 0.25), (1.15, 0)], 'cos')
        fs = ((750, 3.0, 0.7), (1500 + 350 * t, 3.5, 1.0), (2700 + 300 * t, 4, 0.8), (5200, 1.6, 0.45))
    else:
        e = pts(n, [(0, 0), (0.10, 1.0), (0.45, 0.55), (1.35, 0)], 'cos')
        fs = ((620 - 90 * t, 3.0, 1.0), (1150 - 160 * t, 3.5, 0.9), (2450, 4, 0.45), (4600, 1.6, 0.25))
    w = white(n, r) * (0.8 + 0.2 * np.clip(lp(white(n, r), 24, 1) * 18, -1, 1))
    y = sum(svf(w, f, q, 'bp') * g for f, q, g in fs) * e
    return finish(y, 1.0, 220)
