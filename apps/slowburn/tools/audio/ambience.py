"""Places. Every bed is periodic by construction (noise shaped in the frequency domain, events wrapped round the end),
so it loops without a seam. Plus the odd thing that happens in them: thunder, drips, a glass, a cable."""
from parts import *  # noqa: F401,F403
from nhdsp import *  # noqa: F401,F403
from sfx_guns import finish, layer
from sfx_ui import periodic
from sfx_world import bubbles, cloud


def wrap_add(y, x, t, g=1.0, pan=0.0):
    """Add a mono event to a loop; whatever runs past the end comes in at the start."""
    n = y.shape[1]
    i = N(t) % n
    gl, gr = np.cos((pan + 1) * np.pi / 4) * 1.4142 * g, np.sin((pan + 1) * np.pi / 4) * 1.4142 * g
    k = np.arange(i, i + len(x)) % n
    np.add.at(y[0], k, x * gl)
    np.add.at(y[1], k, x * gr)


def slow(n, r, lo, hi, harm=(1, 6)):
    """A wandering control signal that repeats with the loop."""
    t = np.arange(n) / n
    y = sum(np.sin(2 * np.pi * (k * t + r.random())) / k ** 0.6 for k in range(harm[0], harm[1]))
    y = (y - y.min()) / (y.max() - y.min())
    return lo + (hi - lo) * y


def wide(n, r, f1, f2, slope, corr=0.25):
    c = periodic(n, r, f1, f2, slope)
    return np.stack([c * corr + periodic(n, r, f1, f2, slope) * (1 - corr) for _ in range(2)])


def patter(n, r, count, f1, f2, t60, power=3.0):
    """Drops: thousands of tiny strikes, each its own pitch, scattered across the stereo field."""
    t = r.random(count) * n / SR
    f = f1 * (f2 / f1) ** r.random(count)
    a = r.random(count) ** power
    m = n + N(0.4)
    y = modes(m, f, t60 * r.uniform(0.5, 1.6, count), a, t0=t, pan=r.uniform(-0.95, 0.95, count), r=r, att=0.0002, stereo=True)
    out = y[:, :n].copy()
    out[:, :m - n] += y[:, n:]
    return out


@fx('amb.street', 1, pack='street', loud=-26, stereo=True, loop=True)
def street(r, v):
    """Rain on canvas awnings, gutters, a transformer, and the city a few streets off."""
    n = N(11.0)
    t = tt(n)
    y = wide(n, r, 900, 9500, -3.5) * 0.055 * slow(n, r, 0.8, 1.15)
    y += patter(n, r, 5200, 210, 950, 0.035, 3.2) * 0.16  # canvas
    y += patter(n, r, 9000, 1800, 9000, 0.007, 3.0) * 0.12  # asphalt
    for _ in range(26):  # gutters and puddles
        wrap_add(y, bubbles(N(0.25), r, int(r.integers(2, 5)), 0.02, 0.04, 420, 1500, 0.5), r.uniform(0, 11), r.uniform(0.05, 0.16), r.uniform(-0.9, 0.9))
    q = lambda f: np.round(f * 11.0) / 11.0  # noqa: E731
    for k, g in ((1, 1.0), (2, 0.8), (3, 0.55), (4, 0.25), (6, 0.3), (8, 0.12), (12, 0.07)):  # the hum in the alley
        y += np.stack([np.sin(2 * np.pi * q(100 * k + 0.09 * k * s) * t + k * s) for s in (-1, 1)]) * g * 0.030 * (0.8 + 0.2 * np.sin(2 * np.pi * t * 3 / 11.0 + k))
    y += wide(n, r, 45, 220, -5, 0.6) * 0.050 * slow(n, r, 0.5, 1.2, (1, 4))  # traffic, far down
    for tm, f, p in ((2.2, 392, -0.7), (7.6, 330, 0.6)):  # a horn that is somebody else's problem
        m = N(1.6)
        h = sum(osc('saw', f * k, m) for k in (1, 1.189)) * pts(m, [(0, 0), (0.12, 1), (0.8, 0.8), (1.5, 0)], 'cos')
        wrap_add(y, lp(h, 700, 2), tm, 0.012, p)
    return y / np.abs(y).max() * 0.7


@fx('amb.club', 1, pack='club', loud=-29, stereo=True, loop=True)
def club(r, v):
    """Inside the Loft with nobody dancing: amplifiers idling, fridges, cooling, light fittings trembling."""
    L = 9.0
    n = N(L)
    t = tt(n)
    q = lambda f: np.round(f * L) / L  # noqa: E731
    y = wide(n, r, 120, 2600, -4.5) * 0.050 * slow(n, r, 0.8, 1.1) + wide(n, r, 3500, 12000, -2) * 0.010
    for f, g in ((50, 0.6), (100, 1.0), (150, 0.5), (200, 0.35), (300, 0.3), (450, 0.10)):
        y += np.stack([np.sin(2 * np.pi * q(f + s * 0.11) * t + f * s) for s in (-1, 1)]) * g * 0.032
    for k, f in enumerate((1568, 2093, 2637)):  # lasers whisper
        y[k % 2] += np.sin(2 * np.pi * q(f) * t) * 0.0035 * np.clip(np.sin(2 * np.pi * (k + 1) * t / L + k), 0, 1)
    for _ in range(7):
        c = cloud(r, N(0.6), int(r.integers(3, 8)), 0.0, 0.05, 2400, 7000, 0.5, 0.16)
        wrap_add(y, c, r.uniform(0, L), r.uniform(0.02, 0.05), r.uniform(-0.9, 0.9))
    return y / np.abs(y).max() * 0.7


@fx('amb.queue', 1, pack='club', loud=-29, stereo=True, loop=True)
def queue(r, v):
    """The lobby side of the doors: a wall between you and a very loud room. Air, door seals buzzing, murmur."""
    L = 7.0
    n = N(L)
    y = wide(n, r, 70, 420, -5, 0.5) * 0.09 * slow(n, r, 0.6, 1.1)
    for i in range(16):  # murmur: voices with the words taken off
        m = N(r.uniform(0.5, 1.3))
        f = r.choice([112, 128, 146, 175, 196, 220]) * r.uniform(0.95, 1.06) * (1 + 0.06 * np.sin(2 * np.pi * r.uniform(1.5, 3.5) * tt(m) + i))
        syl = np.clip(np.sin(2 * np.pi * r.uniform(3.2, 4.8) * tt(m)), 0, 1) ** 0.7 * np.sin(np.pi * np.arange(m) / m)
        vs = [(k * 0.17, r.choice(['ah', 'oh', 'eh', 'mm', 'oo'])) for k in range(9)]
        s = singer(m, f, syl, vs, 0.9, 0.12, 100 + i)
        wrap_add(y, lp(s, 900, 2), r.uniform(0, L), 0.050, r.uniform(-0.8, 0.8))
    return y / np.abs(y).max() * 0.7


@fx('amb.hall', 1, pack='hall', loud=-27, stereo=True, loop=True)
def hall(r, v):
    """Three storeys of marble breathing, and a wall of water that never stops being expensive."""
    L = 10.0
    n = N(L)
    t = tt(n)
    q = lambda f: np.round(f * L) / L  # noqa: E731
    y = wide(n, r, 60, 700, -5, 0.4) * 0.055 * slow(n, r, 0.75, 1.1)
    w = wide(n, r, 900, 9000, -4.0, 0.2) * 0.060
    y += w * np.stack([slow(n, r, 0.85, 1.1, (3, 14)) for _ in range(2)])
    y += patter(n, r, 7000, 900, 5200, 0.010, 2.6) * 0.085
    for _ in range(46):
        wrap_add(y, bubbles(N(0.2), r, int(r.integers(2, 6)), 0.02, 0.04, 600, 2300, 0.5), r.uniform(0, L), r.uniform(0.03, 0.09), r.uniform(-0.9, 0.9))
    for f, g in ((110.0, 0.9), (164.8, 0.5), (220.0, 0.4), (329.6, 0.22)):  # the room's own chord, from the air handling
        y += np.stack([np.sin(2 * np.pi * q(f + s * 0.07) * t + f + s) for s in (-1, 1)]) * g * 0.011 * (0.7 + 0.3 * np.sin(2 * np.pi * 2 * t / L + f))
    return y / np.abs(y).max() * 0.7


@fx('amb.roof', 1, pack='roof', loud=-23, stereo=True, loop=True)
def roof(r, v):
    """Sixty floors up in a storm: gusts, rain in sheets, stays and aerials singing."""
    L = 12.0
    n = N(L)
    gust = slow(n, r, 0.35, 1.0, (1, 5))
    g2 = np.roll(gust, N(0.35))
    x = np.stack([periodic(n, r, 60, 6000, -3) for _ in range(2)])
    y = np.zeros((2, n))
    for ch, g in enumerate((gust, g2)):
        three = np.tile(x[ch], 2)
        gg = np.tile(g, 2)
        w = svf(three, 170 + 520 * gg ** 1.5, 1.8, 'bp') * gg ** 1.3 * 1.2 + svf(three, 480 + 900 * gg ** 2, 3.4, 'bp') * gg ** 2.2 * 0.8
        y[ch] = w[n:] * 0.36
        s = periodic(n, r, 1400, 11000, -2.5)
        y[ch] += s * (0.35 + 0.65 * g ** 1.5) * 0.095
    y += patter(n, r, 9000, 1300, 8000, 0.007, 2.8) * 0.16
    y += wide(n, r, 28, 110, -4, 0.7) * 0.10 * slow(n, r, 0.4, 1.1, (1, 4))
    t = tt(n)
    for k, f in enumerate((612.0, 868.0, 1247.0)):  # stays
        am = np.clip(np.roll(gust, N(0.9 * k)) - 0.62, 0, 1) * 2.4
        ph = 2 * np.pi * f * t + 1.6 * np.sin(2 * np.pi * 4 * t / L + k)
        f_ok = np.round(f * L) / L
        ph = 2 * np.pi * f_ok * t + 1.6 * np.sin(2 * np.pi * 4 * t / L + k)
        y[k % 2] += np.sin(ph) * am ** 2 * 0.020
        y[(k + 1) % 2] += np.sin(ph + 0.8) * am ** 2 * 0.010
    return y / np.abs(y).max() * 0.7


@fx('thunder', 3, pack='roof', loud=-11, maxlen=4.0)
def thunder(r, v):
    """v0 overhead: rip then collapse. v1 close. v2 across the bay."""
    n = N(5.2)
    t = tt(n)
    near = (1.0, 0.6, 0.12)[v % 3]
    y = np.zeros(n)
    k = 0.0
    for i in range(int(8 + 16 * near)):  # the channel is kilometres long: its cracks arrive in a straggle
        g = r.uniform(0.3, 1.0) * np.exp(-k / 0.5)
        T = r.uniform(0.0012, 0.006) * (2.4 - near)
        y += (blast(n, T, 1.4, k) * 0.9 + blast(n, T * 3.5, 1.5, k) * 0.7) * g
        if near > 0.3:
            y += layer(n, r, 1200, 9000, 0.022, 0.40 * near, t0=k) * g
        k += r.exponential(0.028 + 0.02 * i / 4)
    e = np.interp(t, np.sort(np.r_[0, r.uniform(0.2, 4.4, 11), 5.2]), np.r_[0.9, r.uniform(0.25, 1.0, 11), 0.0]) * np.exp(-t / 1.9) * np.clip(t / (0.02 + 0.3 * (1 - near)), 0, 1)
    e = lp(e, 6, 1)
    y += svf(pink(n, r, -3.5), 130 + 1500 * near * np.exp(-t / 0.5) + 220 * e, 0.7, 'lp') * e * 1.3
    y += layer(n, r, 32, 95, 1.3, 0.65, 0.05) * np.clip(e * 1.6, 0, 1.2)
    return finish(y, 1.7, 28, push=5, rel=0.12, phone=0.8)


@fx('drip', 4, loud=-25, maxlen=0.3)
def drip(r, v):
    n = N(0.36)
    f = (680, 910, 540, 1180)[v % 4]
    y = bubbles(n, r, 1, 0.006, 0.0, f, f * 1.01, 1.0) + click(n, r, 3800, 0.0008) * 0.18 + bubbles(n, r, 2, 0.05, 0.02, f * 1.4, f * 2.2, 0.3)
    return finish(y, 1.0, 250)


@fx('creak', 3, pack='roof', loud=-21, maxlen=0.9)
def creak(r, v):
    """Steel complaining in the wind."""
    n = N(1.1)
    t = tt(n)
    f0 = (310, 420, 255)[v % 3]
    f = f0 * (1 + 0.10 * np.sin(2 * np.pi * 1.7 * t + v) + 0.02 * lp(white(n, r), 20, 1) * 20)
    st_ = (np.sin(2 * np.pi * np.cumsum(38 + 26 * np.sin(2 * np.pi * 1.1 * t + v)) / SR) > 0.35).astype(float)
    e = np.sin(np.pi * np.clip(t / 0.85, 0, 1)) ** 1.5
    x = lp(st_, 2500, 1) * osc('saw', f, n)
    y = sum(svf(x, f0 * k, 14, 'bp') * g for k, g in ((1.0, 1.0), (2.31, 0.9), (3.87, 0.7), (5.6, 0.5))) * e
    return finish(y, 1.5, 180)
