"""The band: drums, basses, keys, guitar, glass, voices, brass, strings. Each function returns audio for one hit or one
phrase. Pitches are MIDI numbers or names ('Bb3'); phrases are strings such as "D3:3 A3 Bb3:3 E3 F3:3 C3 D3:4"."""
from parts import *  # noqa: F401,F403
from nhdsp import *  # noqa: F401,F403

_PC = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}


def note(s):
    if not isinstance(s, str):
        return s
    k = _PC[s[0]]
    i = 1
    while s[i] in '#b':
        k += 1 if s[i] == '#' else -1
        i += 1
    return k + 12 * (int(s[i:]) + 1)


def phrase(s, unit=1, shift=0):
    """'D3:3 A3 .:2 Bb3:4!' -> [(step, length, midi, vel)]. '.' rests, '!' accents, '?' ghosts, '~' ties with a slide."""
    out, t = [], 0
    for w in s.split():
        v = 0.8
        slide = False
        while w[-1] in '!?~':
            if w[-1] == '!':
                v = 1.0
            elif w[-1] == '?':
                v = 0.5
            else:
                slide = True
            w = w[:-1]
        n, _, d = w.partition(':')
        d = float(d) if d else 1
        if n != '.':
            out.append((t * unit, d * unit, note(n) + shift, v, slide))
        t += d
    return out


# ================================================================== drums
def kick(r, f0=49.0, top=300, tp=0.016, slow_=0.055, hold=0.012, tau=0.13, click_=0.5, drive=1.8, dur=0.5, knock=0.5):
    n = N(dur)
    t = tt(n)
    f = f0 + (top - f0) * 0.80 * np.exp(-t / tp) + (top - f0) * 0.20 * np.exp(-t / slow_)
    y = norm(sat(sine(f, n, 0.0) * dec(n, tau, 0.0004, hold), drive, 0.10)) * 0.9
    y = lift(y, 0.35, 90, 150, 520)
    y += thump(n, top * 1.5, 170, 0.010, 0.030, 2.0) * knock * 1.2 + layer_(n, r, 220, 900, 0.014, 0.42) * knock
    y += (bp(white(n, r), 1900, 9000, 1) * dec(n, 0.0032) * 0.85 + blast(n, 0.00030) * 0.9) * click_
    return fade(limit(norm(hp(y, 24, 2)), -1.0, 0.0005, 0.02, gain=3.0), 0, 0.03)


def snare(r, f=188, tone_=0.75, snap=0.9, tail_=0.12, bright=1.0, dur=0.55, room_=0.25, seed=41, crack=0.6):
    n = N(dur)
    y = (sweep(f * 1.7, f, 0.010, n) * dec(n, 0.055) + 0.6 * sweep(f * 2.6, f * 1.74, 0.008, n) * dec(n, 0.034)) * tone_
    nz = white(n, r)
    s = hp(nz, 1700, 2) * (0.75 * dec(n, 0.022) + 0.42 * dec(n, tail_))
    s = peq(s, 5200, 4 * bright, 0.8)
    y = y + s * snap * 0.55 + bp(white(n, r), 800, 2600, 1) * dec(n, 0.018) * crack * 0.9
    y += blast(n, 0.0004) * 0.6
    y = sat(norm(y), 1.7)
    ir = room([0.35, .45, .5, .5, .5, .45, .4, .3, .2], tone=[-14, -8, -2, 0, 0, 0, -1, -3, -7], length=0.5, build=0.002, seed=seed)
    return fade(conv(y, ir, room_, 1.0, tail=False), 0, 0.08)


def clap(r, dur=0.5, room_=0.32, seed=43, f=1450, tight=1.0):
    n = N(dur)
    out = np.zeros((2, n))
    for ch in range(2):
        e = np.zeros(n)
        for k, tm in enumerate((0.0, 0.0098, 0.0205, 0.0322)):
            tm = tm * tight + (r.uniform(-0.0012, 0.0012) if k else 0)
            e += np.where(tt(n) >= tm, np.exp(-(tt(n) - tm) / (0.0042 if k < 3 else 0.060)), 0) * (0.8 if k < 3 else 1.0)
        nz = white(n, r)
        out[ch] = (bp(nz, f * 0.62, f * 2.2, 1) * 1.1 + bp(nz, 3200, 9500, 1) * 0.45) * e
    out = sat(out / np.abs(out).max(), 1.6)
    ir = room([0.4, .5, .6, .7, .75, .7, .6, .4, .3], tone=[-20, -14, -6, 0, 0, 0, -1, -4, -9], length=0.7, build=0.004, seed=seed)
    return fade(conv(out, ir, room_, 1.0, tail=False), 0, 0.1)


def hat(r, tau=0.020, f=1.0, dur=0.12, metal=0.7, air=0.8, hpf=6800):
    n = N(dur)
    m = 46
    fr = 3600 * f * (15500 / 3600) ** (r.random(m) ** 0.8)
    y = modes(n, fr, tau * 6.9 * r.uniform(0.6, 1.3, m), r.uniform(0.3, 1, m) / 7, r=r) * metal
    y += hp(white(n, r), hpf, 2) * dec(n, tau) * 0.34 * air
    y += click(n, r, 8500, 0.0008) * 0.25
    return fade(norm(hp(y, hpf * 0.72, 2)), 0, min(0.03, dur * 0.3))


def ride(r, dur=0.9, tau=0.32):
    n = N(dur)
    m = 110
    fr = 900 * (15000 / 900) ** (r.random(m) ** 0.72)
    y = modes(n, fr, tau * 6.9 * r.uniform(0.3, 1.2, m) * (2500 / fr) ** 0.25, r.uniform(0.2, 1, m) / 9, r=r)
    y += ring(n, r, 2950, SHELLS, 0.5, 0.2, 0.3, 0.02) * 0.35 + click(n, r, 6800, 0.0012) * 0.5
    y += hp(white(n, r), 7500, 2) * dec(n, tau * 0.7) * 0.10
    return fade(norm(hp(y, 2400, 2)), 0, 0.2)


def crash(r, dur=2.8, tau=0.75, dark=0.0):
    n = N(dur)
    t = tt(n)
    out = np.zeros((2, n))
    m = 240
    fr = 380 * (15500 / 380) ** (r.random(m) ** 0.62)
    for ch in range(2):
        y = modes(n, fr * r.uniform(0.999, 1.001, m), tau * 5 * r.uniform(0.4, 1.3, m) * (2200 / fr) ** 0.35, r.uniform(0.2, 1, m) / 10, r=r, att=0.002)
        nz = hp(white(n, r), 3500, 1) * (0.30 * np.exp(-t / 0.05) + 0.16 * np.clip(t / 0.02, 0, 1) * np.exp(-t / (tau * 0.62)))
        out[ch] = y + nz
    out = shelf(hp(out, 320, 2), 7000, -8 * dark)
    return fade(out / np.abs(out).max(), 0, 0.7)


def shaker(r, dur=0.10, f=1.0):
    n = N(dur)
    e = pts(n, [(0, 0), (0.018, 1), (0.034, 0.55), (dur, 0)], 'cos')
    y = bp(white(n, r), 4800 * f, 12500, 1) * e + crumbs(n, r, 1600, 0.02, 5200, 12000, 0.004, 0.0012, 1.6) * 0.5
    return norm(y)


def rim(r, f=1720, dur=0.12):
    n = N(dur)
    return norm(ring(n, r, f, WOOD, 0.028, 0.35, 0.5, 0.02) + ring(n, r, 460, WOOD, 0.03, 0.4, 0.5, 0.02) * 0.6 + click(n, r, 4200, 0.0009) * 0.5)


def tom(r, f=92, dur=0.7, tau=0.17, room_=0.3):
    n = N(dur)
    y = lift(thump(n, f * 2.4, f, 0.030, tau, 1.9, hold=0.008), 0.5, 140, 160, 700) + layer_(n, r, 250, 2600, 0.016, 0.55) + ring(n, r, f * 1.6, WOOD, 0.14, 0.5, 0.5, 0.02) * 0.5
    ir = room([0.7, .8, .8, .7, .6, .5, .4, .3, .2], tone=[-12, -6, 0, 0, -1, -3, -6, -10, -16], length=0.8, build=0.003, seed=47)
    return fade(conv(norm(y), ir, room_, 1.0, tail=False), 0, 0.15)


def clank(r, f=640, dur=0.5, t60=0.35):
    """Something industrial, tuned."""
    n = N(dur)
    y = ring(n, r, f, np.array([1, 1.483, 1.932, 2.546, 2.630, 3.897, 5.4]), t60, 0.3, 0.6, 0.004) + click(n, r, 5200, 0.0012) * 0.6 + bp(white(n, r), 1800, 6500) * dec(n, 0.012) * 0.6
    return norm(sat(norm(y), 1.5))


# ================================================================== movement and noise
def riser(r, dur, f0=300, f1=9000, tone_=None, trem=None):
    n = N(dur)
    u = np.linspace(0, 1, n)
    out = np.stack([svf(white(n, r), f0 * (f1 / f0) ** (u ** 1.3), 1.6 + 1.6 * u, 'bp') for _ in range(2)]) * (0.05 + 0.95 * u ** 2.2) * 0.9
    if tone_:
        f = midi(note(tone_)) * 2 ** (u ** 1.6)
        s = uni('saw', f, n, 7, 18, 1.0, 3, 5)
        out += svf(s, 300 + 6500 * u ** 2, 1.1, 'lp') * u ** 2 * 0.28
    if trem is not None:
        out *= 0.55 + 0.45 * np.sign(np.sin(2 * np.pi * np.cumsum(trem[0] * (trem[1] / trem[0]) ** u) / SR))
        out = lp(out, 9000, 1)
    out = hp(out, 180, 2)
    return fade(out / np.abs(out).max(), 0.02, 0.004)


def downer(r, dur=2.2):
    n = N(dur)
    t = tt(n)
    out = np.stack([svf(white(n, r), 260 + 8200 * np.exp(-t / (dur * 0.2)), 1.3, 'bp') * dec(n, dur * 0.26, 0.002) for _ in range(2)])
    out += st(sine(40 + 300 * np.exp(-t / 0.35), n) * dec(n, dur * 0.2, 0.004) * 0.35)
    return fade(out / np.abs(out).max(), 0, dur * 0.3)


def boomer(r, f=37, dur=2.6):
    """Low hit under a downbeat: felt more than heard."""
    n = N(dur)
    y = thump(n, f * 4.6, f, 0.05, 0.42, 1.9, hold=0.02) * 1.2 + layer_(n, r, 60, 400, 0.10, 0.6) + layer_(n, r, 400, 2600, 0.03, 0.35)
    ir = room([2.0, 2.2, 2.0, 1.7, 1.3, .9, .6, .4, .3], tone=[-6, -3, 0, 0, -3, -6, -10, -16, -24], length=2.0, build=0.01, seed=51)
    y = conv(lift(norm(y), 0.6), ir, 0.45, 1.0, tail=False)
    return fade(limit(y / np.abs(y).max(), -1, gain=3, rel=0.06), 0, 0.8)


def layer_(n, r, f1, f2, tau, g, att=0.0005):
    y = bp(white(n + 2400, r), f1, f2, 2)[2400:]
    return np.tanh(y / np.std(y) * 1.4) / np.tanh(1.4) * dec(n, tau, att) * g


# ================================================================== phrases: helpers
def glide(n, seq, step, port=0.03, sl=0.09):
    """Pitch line in MIDI for a mono phrase. seq from phrase(); step = seconds per 16th."""
    f = np.full(n, float(seq[0][2]))
    prev = seq[0][2]
    for s, d, m, v, slide in seq:
        i = N(s * step)
        if i >= n:
            break
        g = sl if slide else port
        t = tt(n - i)
        f[i:] = m + (prev - m) * np.exp(-t / max(g / 3, 1e-4))
        prev = m
    return f


def gates(n, seq, step, a=0.004, d=0.2, s=0.7, r=0.04, legato=0.92):
    """Amplitude line for a mono phrase, and an accent line with the last note's velocity."""
    e = np.zeros(n)
    acc = np.zeros(n)
    for q, (s0, dur, m, v, slide) in enumerate(seq):
        i = N(s0 * step)
        L = dur * step * (1.0 if q + 1 < len(seq) and seq[q + 1][4] and seq[q + 1][0] == s0 + dur else legato)
        k = min(n - i, N(L + r * 7))
        if k <= 0:
            continue
        x = adsr(k, a, d, s, r, L) * v
        if slide and i > 0:
            x = np.maximum(x, x.max() * 0.85 * (tt(k) < L))
        e[i:i + k] = np.maximum(e[i:i + k], x)
        acc[i:i + k] = v
    return lp(e, 900, 1), acc


def fenv(n, seq, step, d=0.12, a=0.002, accent=1.0):
    """Filter envelope retriggered on every note that is not a slide."""
    e = np.zeros(n)
    for s0, dur, m, v, slide in seq:
        if slide:
            continue
        i = N(s0 * step)
        if i >= n:
            continue
        x = dec(n - i, d * (0.7 + 0.6 * v), a) * (v ** accent)
        e[i:] = np.maximum(e[i:] * np.clip(1 - tt(n - i) / 0.003, 0, 1), x)
    return e


# ================================================================== basses
def bass(n, seq, step, wave='saw', cut=(140, 1400), res=0.35, fd=0.12, drive=1.6, sub=0.8, a=0.003, d=0.25, s=0.6, r=0.03, growl=0.0, seed=1, legato=0.9, port=0.018, ph=1.0):
    """Mono synth bass: two oscillators into a driven ladder, a clean sine underneath, then harmonics for small speakers."""
    m = glide(n, seq, step, port)
    hz = midi(m)
    e, acc = gates(n, seq, step, a, d, s, r, legato)
    fe = fenv(n, seq, step, fd)
    x = osc(wave, hz, n) + 0.7 * osc(wave, hz * 1.0046, n, 0.37) + 0.35 * osc('square', hz * 0.5, n, 0.2)
    if growl:
        x = x * (1 + growl * np.sin(2 * np.pi * np.cumsum(hz * 0.5) / SR))
    y = ladder(x * 0.55, cut[0] + (cut[1] - cut[0]) * fe * (0.55 + 0.45 * acc), res, drive) * e
    y = sat(y * 1.5, 1.8)
    y = peq(hp(y, 95, 2), 900, 3, 0.7) * 1.05 + np.sin(2 * np.pi * np.cumsum(hz) / SR) * e * sub * 0.85
    return lift(y, 0.45 * ph, 110, 190, 1000)


def reese(n, seq, step, cut=600, res=0.25, seed=3, cents=22, drive=2.0, lfo=None, sub=0.7, legato=0.98, r=0.05):
    """Beating saws: the storm bass. Returns stereo above 150 Hz, mono below."""
    hz = midi(glide(n, seq, step, 0.05))
    e, acc = gates(n, seq, step, 0.008, 0.6, 0.85, r, legato)
    x = uni('saw', hz, n, 5, cents, 0.8, 4, seed)
    c = _arr_(cut, n)
    if lfo is not None:
        c = c * lfo
    y = ladder(sat(x, 1.4), c, res, drive) * e
    y = sat(y, 1.6)
    lo = lp(mono(y), 150, 2)
    y = hp(y, 150, 2)
    return peq(y, 900, 3, 0.6) * 1.7 + st(lo * 0.4 + np.sin(2 * np.pi * np.cumsum(hz) / SR) * e * sub * 0.62)


def _arr_(v, n):
    v = np.asarray(v, float)
    return np.full(n, float(v)) if v.ndim == 0 else v[:n]


# ================================================================== keys, glass, guitar
def ep(n, chord, dur, r, vel=0.8, tine=1.0):
    """Electric piano: two FM pairs and a little hammer."""
    t = tt(n)
    y = np.zeros((2, n))
    for i, c in enumerate(chord):
        f = midi(note(c)) * r.uniform(0.9992, 1.0008)
        d = 1.5 * (220 / f) ** 0.4
        e = adsr(n, 0.002, d, 0.02, 0.09, dur) * vel
        b = np.sin(2 * np.pi * f * t + (0.55 + 0.9 * vel) * np.exp(-t / 0.7) * np.sin(2 * np.pi * f * t))
        ti = np.sin(2 * np.pi * f * 1.001 * t + 1.1 * tine * vel * np.exp(-t / 0.13) * np.sin(2 * np.pi * f * 14 * t)) * 0.6
        s = (b + ti) * e + thump(n, 200, 110, 0.01, 0.014, 1.2) * 0.05
        add(y, s, 0, 0.30, (i / max(1, len(chord) - 1) - 0.5) * 0.7)
    return y


def glass(n, f, r, d=0.35, bright=1.0):
    """Struck crystal: near-harmonic partials, a wet fingertip at the start."""
    t = tt(n)
    y = np.zeros(n)
    for k, a, q in ((1, 1.0, 1.0), (2.003, 0.42, 0.7), (3.01, 0.22 * bright, 0.45), (4.18, 0.20 * bright, 0.30), (5.43, 0.12 * bright, 0.22), (6.8, 0.08 * bright, 0.16)):
        if f * k < 18000:
            y += np.sin(2 * np.pi * f * k * t + r.uniform(0, 6.28)) * a * dec(n, d * q, 0.0008)
    return y + click(n, r, min(9000, f * 4), 0.0009) * 0.16 * bright


_SPRING = {}


def spring_ir(length=1.6, seed=61):
    """A spring tank: every pass through the coil smears highs behind lows and comes back a little duller."""
    if seed in _SPRING:
        return _SPRING[seed]
    r = rng('spring', seed)
    n = N(length)
    out = np.zeros((2, n))
    for ch in range(2):
        for (T, g0) in ((0.0331, 1.0), (0.0412, 0.8), (0.0375, 0.7)):
            T = T * (1 + 0.012 * (ch - 0.5)) * 1.12
            k = 1
            while k * T < length - 0.06:
                m = N(0.055)
                u = tt(m)
                # chirp: 4.2 kHz falling to 300 Hz, longer with each pass
                w = min(0.052, 0.006 + 0.0035 * k)
                f = 300 + 3900 * np.exp(-u / (w * 0.45))
                c = np.sin(2 * np.pi * np.cumsum(f) / SR + r.uniform(0, 6)) * np.exp(-u / w) * np.clip(u / 0.0008, 0, 1)
                add(out[ch], c, k * T, g0 * 0.76 ** k * (-1) ** k)
                k += 1
    out = lp(hp(out, 180, 2), 4300, 2)
    out /= np.sqrt(np.sum(out ** 2) / 2)
    _SPRING[seed] = out
    return out


def guitar(n, seq, step, r, bright=0.86, t60=3.4, trem=(5.6, 0.45), spring=0.5, drive=1.6, pick=0.10, vib=0.10, slap=None):
    """Baritone, low action, tank full: twang with rain on it."""
    y = np.zeros(n)
    for q, (s0, dur, m, v, slide) in enumerate(seq):
        i = N(s0 * step)
        L = min(n - i, N(dur * step + 0.5))
        if L <= 200:
            continue
        t = tt(L)
        bend = -0.55 * np.exp(-t / 0.045) if slide else 0.05 * np.exp(-t / 0.02)
        hz = midi(m + bend + vib * np.clip((t - 0.18) / 0.3, 0, 1) * np.sin(2 * np.pi * 5.1 * t))
        x = pluck(L, hz, bright, t60, pick, 0.17, 0.18, 0.16 + 0.22 * v, int(r.integers(1, 1 << 30)))
        x *= adsr(L, 0.0005, 9, 0.9, 0.035, dur * step * 0.98) * v
        y[i:i + L] += x
    y = lp(y, 1500, 1) * 1.6 + y * 0.35
    y = sat(norm(y), drive, 0.12)
    y = peq(peq(peq(lp(hp(y, 75, 2), 4600, 2), 2100, 3, 1.1), 160, 4, 0.8), 480, -1.5, 1.0)
    t = tt(n)
    if trem:
        y = y * (1 - trem[1] * (0.5 - 0.5 * np.sin(2 * np.pi * trem[0] * t)) ** 1.3)
    out = st(y)
    if slap:
        out = out + echo(y, slap, slap * 1.03, 0.22, 0.6, 3200, 250, tail=0)[:, :n] * 0.35
    return out + conv(y, spring_ir(), spring * 0.55, 0.0, tail=False)


def pad(n, chord, dur, cut=900, res=0.8, voices=7, cents=16, wave='saw', a=0.8, r=1.2, seed=1, move=0.35, rate=0.11, sub=0.0):
    """Wide, slow, warm. chord: list of names."""
    y = np.zeros((2, n))
    for i, c in enumerate(chord):
        y += uni(wave, midi(note(c)), n, voices, cents, 1.0, 3, seed * 31 + i) * 0.4
    t = tt(n)
    c = _arr_(cut, n) * (1 + move * np.sin(2 * np.pi * rate * t + seed))
    y = np.stack([svf(y[0], c, res, 'lp'), svf(y[1], c * 1.06, res, 'lp')])
    if sub:
        y += st(sine(midi(note(chord[0])), n) * sub)
    e = np.clip(t / a, 0, 1) ** 1.4 * np.where(t < dur, 1, np.exp(-(t - dur) / (r / 3)))
    return y * e


# ================================================================== voices
def choir(n, parts, step, vowels, singers=9, seed=1, breath=0.07, vib=0.24, port=0.075, a=0.05, rel=0.10, legato=0.97, spread=1.0, tight=0.022):
    """parts: [(phrase, scale, gain, pan_centre)]. Every singer has their own timing, tuning, vibrato and place to stand."""
    out = np.zeros((2, n))
    t = tt(n)
    for p, (seq, scale, g, pc) in enumerate(parts):
        for k in range(singers):
            r = rng('singer', seed, p, k)
            late = r.uniform(0, tight)
            m = glide(n, seq, step, port * r.uniform(0.7, 1.4), port * 1.6)
            e, _ = gates(n, seq, step, a * r.uniform(0.7, 1.5), 0.6, 0.86, rel * r.uniform(0.7, 1.3), legato)
            on = np.zeros(n)  # vibrato grows inside each note
            for s0, dur, mm, v, sl in seq:
                i = N(s0 * step)
                if i < n:
                    on[i:] = np.clip((tt(n - i) - 0.16) / 0.5, 0, 1)
            vr = r.uniform(4.9, 6.1)
            det = r.normal(0, 0.055) + 0.03 * np.sin(2 * np.pi * r.uniform(0.2, 0.6) * t + r.uniform(0, 6))
            f = midi(m + det + vib * r.uniform(0.6, 1.3) * on * np.sin(2 * np.pi * vr * t + r.uniform(0, 6)))
            s = singer(n, f, e, vowels, scale * r.uniform(0.97, 1.03), breath, seed * 1000 + p * 50 + k, 0.95)
            d = N(late)
            s = np.concatenate([np.zeros(d), s[:n - d]])
            pan = np.clip(pc + spread * (2 * (k + 0.5) / singers - 1) * (1 if k % 2 else -1), -1, 1)
            add(out, s, 0, g / np.sqrt(singers) * 0.5, pan)
    out = shelf(peq(peq(hp(out, 110, 2), 3000, 11.0, 0.7), 1230, -3.5, 1.3), 5200, 6.0)
    # five formants end at 5 kHz; people do not. Breath and a little edge above it, moving with the voices.
    e = lp(np.abs(mono(out)), 14, 1)
    r = rng('air', seed)
    for ch in range(2):
        out[ch] += bp(white(n, r), 4200, 12500, 1) * e * 0.30 * (breath / 0.07) + hp(np.tanh(hp(out[ch], 1400, 2) / (e.max() + 1e-9) * 3) * e.max(), 4600, 2) * 0.30
    return out


# ================================================================== brass and strings
def brass(n, seq, step, r, a=0.09, cut=(260, 5600), swell=0.0, growl=0.10, voices=6, cents=11, drive=1.7, seed=5, legato=0.96, width=0.8):
    """Section horns: the louder the brighter, a scoop into every note, a rasp when pushed."""
    out = np.zeros((2, n))
    for q, (s0, dur, m, v, slide) in enumerate(seq):
        i = N(s0 * step)
        L = min(n - i, N(dur * step + 0.6))
        if L <= 0:
            continue
        t = tt(L)
        D = dur * step * legato
        e = np.clip(t / a, 0, 1) ** 1.2 * (1 - swell + swell * np.clip(t / max(D, 0.05), 0, 1) ** 1.8)
        e *= np.where(t < D, 1, np.exp(-(t - D) / 0.07))
        hz = midi(m - 0.35 * np.exp(-t / 0.045) + 0.06 * np.clip((t - 0.3) / 0.4, 0, 1) * np.sin(2 * np.pi * 5.3 * t))
        x = uni('saw', hz, L, voices, cents, width, 3, seed * 100 + q) + st(osc('pulse32', hz, L) * 0.35)
        x *= 1 + growl * v * e * np.sin(2 * np.pi * 33 * t)
        bright = (e * v) ** 1.5
        x = ladder(x * 0.6, cut[0] + (cut[1] - cut[0]) * bright, 0.18, drive)
        add(out, x * e * v, s0 * step, 1.0)
    out = peq(peq(out, 520, 3, 1.2), 1250, 3, 1.3)
    return sat(out, 1.3)


def strings(n, seq, step, r, d=0.10, cut=4200, voices=7, a=0.006, seed=9, sus=0.0, legato=0.6):
    """Short bows."""
    out = np.zeros((2, n))
    for q, (s0, dur, m, v, slide) in enumerate(seq):
        i = N(s0 * step)
        L = min(n - i, N(dur * step + 0.35))
        if L <= 0:
            continue
        e = adsr(L, a, d, sus, 0.05, dur * step * legato) * v
        x = uni('saw', midi(m) * (1 + 0.004 * np.exp(-tt(L) / 0.012)), L, voices, 13, 0.9, 5, seed * 77 + q)
        x = svf(x, cut * (0.45 + 0.55 * e / (v + 1e-9)) * (0.6 + 0.5 * v), 0.8, 'lp') * e
        x += st(bp(white(L, r), 1800, 6500, 1) * dec(L, 0.012, 0.002) * 0.12 * v)
        add(out, x, s0 * step, 0.7)
    return peq(peq(hp(out, 140, 2), 310, 2, 1.2), 2700, 3, 1.0)


# ================================================================== rooms for the band
IR = {}


def verb(name):
    if name not in IR:
        d = {
            'plate': dict(t60=[1.2, 1.6, 2.0, 2.1, 2.0, 1.8, 1.5, 1.0, .6], tone=[-16, -9, -3, 0, 0, 0, -1, -4, -9], length=2.0, build=0.004, seed=71, pre=0.012),
            'hall': dict(t60=[2.4, 3.0, 3.3, 3.2, 2.9, 2.4, 1.7, 1.0, .6], tone=[-16, -8, -2, 0, 0, -1, -3, -7, -14], length=3.0, build=0.03, seed=72, pre=0.02),
            'big': dict(t60=[3.6, 4.6, 5.0, 4.8, 4.2, 3.4, 2.3, 1.3, .7], tone=[-18, -9, -2, 0, 0, -1, -4, -9, -16], length=4.4, build=0.05, seed=73, pre=0.02),
            'club': dict(t60=[0.7, .8, .8, .7, .7, .65, .55, .4, .3], tone=[-14, -8, -2, 0, 0, 0, -1, -4, -8], length=0.8, build=0.003, seed=74, pre=0.006),
            'ice': dict(t60=[1.0, 1.4, 2.0, 2.6, 3.2, 3.4, 3.0, 2.2, 1.4], tone=[-24, -16, -8, -3, 0, 1, 1, 0, -3], length=3.2, build=0.015, seed=75, pre=0.015),
        }[name]
        IR[name] = room(**d)
    return IR[name]


def wet(x, name, amt, tail=0.0):
    """Send to a room; keep `tail` seconds of ring after the phrase."""
    X = st(x)
    y = conv(X, verb(name), amt, 1.0)
    return y[:, :X.shape[-1] + N(tail)]
