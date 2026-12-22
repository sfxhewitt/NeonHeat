"""Synthesis toolkit for the Slowburn sound tools: thin wrappers over dsp.c plus the vector-friendly half in numpy.

Signals are float64. Mono = (n,), stereo = (2, n). Times in seconds, frequencies in Hz, 48 kHz throughout.
"""
import ctypes
import hashlib
import os
import subprocess

for _v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_v, '1')
import numpy as np  # noqa: E402
from scipy import signal  # noqa: E402

SR = 48000
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get('NH_AUDIO_TMP', '/tmp/nh/audio')
os.makedirs(OUT, exist_ok=True)


def _lib():
    src = os.path.join(HERE, 'dsp.c')
    tag = hashlib.sha1(open(src, 'rb').read()).hexdigest()[:12]
    so = f'{OUT}/libnhdsp-{tag}.so'
    if not os.path.exists(so):
        subprocess.check_call(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-o', so + '.tmp', src, '-lm'])
        os.replace(so + '.tmp', so)
    return ctypes.CDLL(so)


C = _lib()
_D = ctypes.c_double
_I = ctypes.c_int
_U = ctypes.c_uint64


def _p(a):
    return a.ctypes.data_as(ctypes.POINTER(_D))


def _arr(v, n):
    a = np.asarray(v, dtype=np.float64)
    if a.ndim == 0:
        return np.full(n, float(a))
    if len(a) != n:
        a = np.pad(a[:n], (0, max(0, n - len(a))), mode='edge')
    return np.ascontiguousarray(a)


# ------------------------------------------------------------------ basics
def N(s):
    return int(round(s * SR))


def tt(n):
    return np.arange(n) / SR


def db(x):
    return 10.0 ** (x / 20.0)


def todb(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-12))


def rng(*key):
    h = hashlib.sha256('/'.join(str(k) for k in key).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], 'little'))


def midi(m):
    return 440.0 * 2.0 ** ((np.asarray(m, float) - 69) / 12)


def st(x):
    """Mono to stereo."""
    return np.stack([x, x]) if x.ndim == 1 else x


def mono(x):
    return x if x.ndim == 1 else 0.5 * (x[0] + x[1])


def fit(x, n):
    if x.shape[-1] >= n:
        return x[..., :n].copy()
    pad = [(0, 0)] * (x.ndim - 1) + [(0, n - x.shape[-1])]
    return np.pad(x, pad)


def add(dst, x, t=0.0, g=1.0, pan=None):
    """Mix x into dst at time t (clipped to dst)."""
    i = int(round(t * SR))
    if i < 0:
        x = x[..., -i:]
        i = 0
    n = min(x.shape[-1], dst.shape[-1] - i)
    if n <= 0:
        return dst
    if dst.ndim == 2 and x.ndim == 1:
        p = 0.0 if pan is None else pan
        dst[0, i:i + n] += x[:n] * g * np.cos((p + 1) * np.pi / 4) * 1.4142
        dst[1, i:i + n] += x[:n] * g * np.sin((p + 1) * np.pi / 4) * 1.4142
    elif dst.ndim == 2:
        gl = gr = g
        if pan is not None:
            gl, gr = g * min(1, 1 - pan), g * min(1, 1 + pan)
        dst[0, i:i + n] += x[0, :n] * gl
        dst[1, i:i + n] += x[1, :n] * gr
    else:
        dst[i:i + n] += mono(x)[:n] * g
    return dst


# ------------------------------------------------------------------ envelopes
def dec(n, tau, att=0.0, hold=0.0):
    """Exponential decay (time constant tau) after a raised-cosine attack and a hold."""
    t = tt(n) - att - hold
    e = np.exp(-np.maximum(t, 0) / tau)
    if att > 0:
        a = np.clip(tt(n) / att, 0, 1)
        e *= 0.5 - 0.5 * np.cos(np.pi * a)
    return e


def pts(n, points, curve='lin'):
    """Breakpoints [(t, v), ...]; 'exp' interpolates in the log domain, 'cos' eases."""
    t = tt(n)
    xs = np.array([p[0] for p in points], float)
    ys = np.array([p[1] for p in points], float)
    if curve == 'exp':
        return np.exp(np.interp(t, xs, np.log(np.maximum(ys, 1e-9))))
    if curve == 'cos':
        i = np.clip(np.searchsorted(xs, t, side='right') - 1, 0, len(xs) - 2)
        f = np.clip((t - xs[i]) / np.maximum(xs[i + 1] - xs[i], 1e-9), 0, 1)
        f = f * f * (3 - 2 * f)
        return ys[i] + (ys[i + 1] - ys[i]) * f
    return np.interp(t, xs, ys)


def adsr(n, a, d, s, r, gate):
    """Gate in seconds. Exponential decay and release."""
    t = tt(n)
    e = np.where(t < a, np.clip(t / max(a, 1e-6), 0, 1) ** 0.7, s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    ig = min(N(gate), n - 1)
    rel = e[ig] * np.exp(-(t - gate) / max(r, 1e-4))
    return np.where(t < gate, e, rel)


def fade(x, a=0.0, b=0.0):
    """Short raised-cosine fades at the ends."""
    y = x.copy()
    na, nb = N(a), N(b)
    if na > 1:
        y[..., :na] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(na) / na)
    if nb > 1:
        y[..., -nb:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(nb) / nb)
    return y


# ------------------------------------------------------------------ fixed filters
def _sos(kind, f, o):
    ny = SR / 2 * 0.985
    f = np.clip(f, 5, ny)
    return signal.butter(o, f, kind, fs=SR, output='sos')


def lp(x, f, o=2):
    return signal.sosfilt(_sos('lowpass', f, o), x)


def hp(x, f, o=2):
    return signal.sosfilt(_sos('highpass', f, o), x)


def bp(x, f1, f2, o=2):
    return signal.sosfilt(_sos('bandpass', [f1, f2], o), x)


def _bq(x, b0, b1, b2, a0, a1, a2):
    return signal.lfilter([b0 / a0, b1 / a0, b2 / a0], [1, a1 / a0, a2 / a0], x)


def peq(x, f, g, q=1.0):
    A, w = 10 ** (g / 40), 2 * np.pi * f / SR
    al, c = np.sin(w) / (2 * q), np.cos(w)
    return _bq(x, 1 + al * A, -2 * c, 1 - al * A, 1 + al / A, -2 * c, 1 - al / A)


def shelf(x, f, g, hi=True, s=0.8):
    A, w = 10 ** (g / 40), 2 * np.pi * f / SR
    c, al = np.cos(w), np.sin(w) / 2 * np.sqrt((A + 1 / A) * (1 / s - 1) + 2)
    r = 2 * np.sqrt(A) * al
    k = 1 if hi else -1
    return _bq(x, A * ((A + 1) + k * (A - 1) * c + r), -2 * k * A * ((A - 1) + k * (A + 1) * c), A * ((A + 1) + k * (A - 1) * c - r),
               (A + 1) - k * (A - 1) * c + r, 2 * k * ((A - 1) - k * (A + 1) * c), (A + 1) - k * (A - 1) * c - r)


# ------------------------------------------------------------------ moving filters
def _each(x, fn):
    return fn(x) if x.ndim == 1 else np.stack([fn(np.ascontiguousarray(c)) for c in x])


def svf(x, fc, q=0.707, mode='lp'):
    m = {'lp': 0, 'bp': 1, 'hp': 2, 'notch': 3}[mode]
    n = x.shape[-1]
    fa, qa = _arr(fc, n), _arr(q, n)

    def run(c):
        c = np.ascontiguousarray(c, dtype=np.float64)
        y = np.empty(n)
        C.svf(_p(c), _p(y), n, _p(fa), _p(qa), m, _D(SR))
        return y
    return _each(x, run)


def ladder(x, fc, res=0.3, drive=1.0):
    n = x.shape[-1]
    fa, ra = _arr(fc, n), _arr(res, n)

    def run(c):
        c = np.ascontiguousarray(c, dtype=np.float64)
        y = np.empty(n)
        C.ladder(_p(c), _p(y), n, _p(fa), _p(ra), _D(drive), _D(SR))
        return y
    return _each(x, run)


# ------------------------------------------------------------------ colour
def sat(x, drive=1.0, bias=0.0, os_=4):
    """Oversampled tanh with make-up so a full-scale input stays near full scale."""
    u = signal.resample_poly(x, os_, 1, axis=-1) if os_ > 1 else x
    y = np.tanh(u * drive + bias) - np.tanh(bias)
    y /= np.tanh(drive) if drive > 0.05 else drive
    return signal.resample_poly(y, 1, os_, axis=-1)[..., :x.shape[-1]] if os_ > 1 else y


def lift(x, amt=0.5, f=125, lo=150, hi=720):
    """Bass you can hear on a phone: rebuild the lows as harmonics a small speaker can play, following their envelope."""
    def run(c):
        b = lp(c, f, 2)
        e = np.maximum(signal.lfilter([0.004], [1, -0.996], np.abs(b)), 1e-6)
        k = np.tanh(5.0 * (b / e - 0.35))  # near-square and lopsided: odd and even harmonics up to the tenth and beyond
        return c + bp(k * e, lo, hi, 2) * 1.5 * amt
    return _each(x, run)


def fold(x, drive=1.0, os_=4):
    """Sine wave-folder: metallic, angry harmonics."""
    u = signal.resample_poly(x, os_, 1, axis=-1)
    y = np.sin(u * drive * np.pi / 2)
    return signal.resample_poly(y, 1, os_, axis=-1)[..., :x.shape[-1]]


def crush(x, bits=8, hold=1):
    q = 2 ** (bits - 1)
    y = np.round(x * q) / q
    if hold > 1:
        i = (np.arange(x.shape[-1]) // hold) * hold
        y = y[..., i]
    return y


# ------------------------------------------------------------------ tables
_TABS = {}
WT_SIZE, WT_LEVELS = 2048, 10


def table(name, harm=None, phase=None):
    """Band-limited wavetable set. harm: amplitudes of harmonics 1.. (len <= 512)."""
    if name in _TABS:
        return _TABS[name]
    k = np.arange(1, WT_SIZE // 4 + 1)
    if harm is None:
        if name == 'saw':
            a, ph = 1.0 / k, np.zeros(len(k))
        elif name == 'square':
            a, ph = np.where(k % 2, 1.0 / k, 0), np.zeros(len(k))
        elif name == 'tri':
            a, ph = np.where(k % 2, 1.0 / k ** 2, 0), np.where((k // 2) % 2, np.pi, 0)
        elif name == 'sine':
            a, ph = np.where(k == 1, 1.0, 0), np.zeros(len(k))
        elif name.startswith('pulse'):
            w = float(name[5:]) / 100
            a, ph = np.abs(np.sin(np.pi * k * w)) / k, np.pi * k * w + np.pi / 2 * (1 - np.sign(np.sin(np.pi * k * w)))
        else:
            raise KeyError(name)
    else:
        a = np.zeros(len(k))
        a[:len(harm)] = harm
        ph = np.zeros(len(k)) if phase is None else np.resize(phase, len(k))
    tabs = np.zeros((WT_LEVELS, WT_SIZE + 1))
    for lev in range(WT_LEVELS):
        m = (WT_SIZE // 4) >> lev
        if m < 1:
            m = 1
        sp = np.zeros(WT_SIZE // 2 + 1, complex)
        sp[1:m + 1] = a[:m] * np.exp(1j * (ph[:m] - np.pi / 2)) * WT_SIZE / 2
        # A soft shoulder on the last harmonics avoids Gibbs ringing.
        w = np.ones(m)
        e = max(1, m // 4)
        w[-e:] = np.cos(np.linspace(0, np.pi / 2, e + 1)[:-1]) ** 0.5 if m > 4 else 1
        sp[1:m + 1] *= w
        y = np.fft.irfft(sp, WT_SIZE)
        tabs[lev, :-1] = y
        tabs[lev, -1] = y[0]
    tabs /= np.max(np.abs(tabs[0]))
    _TABS[name] = np.ascontiguousarray(tabs)
    return _TABS[name]


def osc(name, hz, n, ph=0.0):
    tab = table(name) if isinstance(name, str) else name
    y = np.zeros(n)
    f = _arr(hz, n)
    C.wt(_p(y), n, _p(f), _p(tab), WT_LEVELS, WT_SIZE, _D(ph), _D(SR))
    return y


def uni(name, hz, n, voices=7, cents=14, width=0.9, drift=2.0, seed=1):
    tab = table(name) if isinstance(name, str) else name
    L, R = np.zeros(n), np.zeros(n)
    f = _arr(hz, n)
    C.uni(_p(L), _p(R), n, _p(f), _p(tab), WT_LEVELS, WT_SIZE, voices, _D(cents), _D(width), _D(drift), _U(seed), _D(SR))
    return np.stack([L, R])


def sine(hz, n, ph=0.0):
    f = _arr(hz, n)
    p = np.concatenate([[0], np.cumsum(f)[:-1]]) / SR
    return np.sin(2 * np.pi * (p + ph))


def sweep(f0, f1, tau, n, ph=0.0):
    """Sine falling exponentially from f0 to f1 with time constant tau: every kick and thump starts here."""
    return sine(f1 + (f0 - f1) * np.exp(-tt(n) / tau), n, ph)


# ------------------------------------------------------------------ noise
def white(n, r):
    return r.standard_normal(n)


def pink(n, r, slope=-3.0):
    """Noise with a spectral slope in dB per octave."""
    m = max(n, 256)
    sp = np.fft.rfft(r.standard_normal(m))
    f = np.fft.rfftfreq(m, 1 / SR)
    f[0] = f[1]
    sp *= (np.maximum(f, 20) / 1000) ** (slope / 6.0206)
    y = np.fft.irfft(sp, m)[:n]
    return y / (np.std(y) + 1e-12)


def dust(n, r, rate, amp=1.0, power=2.0):
    """Sparse random impulses; rate per second (scalar or curve). Amplitudes follow a power law."""
    p = _arr(rate, n) / SR
    hit = r.random(n) < p
    y = np.zeros(n)
    m = int(hit.sum())
    y[hit] = amp * r.random(m) ** power * np.where(r.random(m) < 0.5, -1, 1)
    return y


# ------------------------------------------------------------------ resonators
def modes(n, f, d60, a, t0=0.0, pan=0.0, ph=None, att=0.0, r=None, stereo=False):
    f = np.atleast_1d(np.asarray(f, float))
    m = len(f)
    full = lambda v: np.ascontiguousarray(np.broadcast_to(np.asarray(v, float), (m,)).copy())  # noqa: E731
    if ph is None:
        ph = (r.random(m) * 2 * np.pi) if r is not None else np.zeros(m)
    L, R = np.zeros(n), np.zeros(n)
    fa, da, aa, ta, pa, pn = np.ascontiguousarray(f), full(d60), full(a), full(t0), full(ph), full(pan)
    C.modes(_p(L), _p(R), n, m, _p(ta), _p(fa), _p(da), _p(aa), _p(pa), _p(pn), _D(att), _D(SR))
    return np.stack([L, R]) if stereo else 0.5 * (L + R)


def pluck(n, hz, bright=0.8, t60=3.0, pick=0.13, pickup=0.2, stiff=0.1, hard=0.6, seed=1):
    y = np.zeros(n)
    f = _arr(hz, n)
    C.pluck(_p(y), n, _p(f), _D(bright), _D(t60), _D(pick), _D(pickup), _D(stiff), _D(hard), _U(seed), _D(SR))
    return y


VOWELS = {  # formant centres and bandwidths, alto-ish; scaled per part
    'ah': ([800, 1150, 2800, 3500, 4950], [80, 90, 120, 130, 140]),
    'oh': ([450, 800, 2830, 3500, 4950], [70, 80, 100, 130, 135]),
    'oo': ([325, 700, 2530, 3500, 4950], [50, 60, 170, 180, 200]),
    'eh': ([400, 1600, 2700, 3300, 4950], [60, 80, 120, 150, 200]),
    'mm': ([250, 900, 2200, 3200, 4600], [60, 200, 300, 350, 400]),
    'ee': ([350, 1700, 2700, 3700, 4950], [50, 100, 120, 150, 200]),
}


def singer(n, hz, amp, vowels, scale=1.0, breath=0.05, seed=1, tilt=1.25):
    """vowels: [(t, 'ah'), ...]. One voice; stack many for a choir."""
    k = np.arange(1, WT_SIZE // 4 + 1)
    tab = table(f'glottis{tilt}', 1.0 / k ** tilt, phase=np.pi * 0.37 * k ** 0.5)
    y = np.zeros(n)
    step = 240
    nk = n // step + 2
    tk = np.arange(nk) * step / SR
    F, B = np.empty((nk, 5)), np.empty((nk, 5))
    ts = [v[0] for v in vowels]
    for j in range(5):
        F[:, j] = np.interp(tk, ts, [VOWELS[v[1]][0][j] for v in vowels]) * scale
        B[:, j] = np.interp(tk, ts, [VOWELS[v[1]][1][j] for v in vowels])
    F, B = np.ascontiguousarray(F), np.ascontiguousarray(B)
    f, a = _arr(hz, n), _arr(amp, n)
    C.singer(_p(y), n, _p(f), _p(a), _p(F), _p(B), nk, _D(step), _D(breath), _p(tab), WT_LEVELS, WT_SIZE, _U(seed), _D(SR))
    return y


# ------------------------------------------------------------------ dynamics
def compress(x, thr=-18, ratio=3, att=0.01, rel=0.12, knee=6, makeup=0.0, key=None, hpkey=0):
    k = x if key is None else key
    k = np.max(np.abs(k), axis=0) if k.ndim == 2 else np.abs(k)
    if hpkey:
        kk = x if key is None else key
        kk = hp(kk, hpkey)
        k = np.max(np.abs(kk), axis=0) if kk.ndim == 2 else np.abs(kk)
    k = np.ascontiguousarray(k)
    g = np.empty(len(k))
    C.comp(_p(k), _p(g), len(k), _D(thr), _D(ratio), _D(att), _D(rel), _D(knee), _D(SR))
    return x * g * db(makeup)


def tpk(x, os_=4):
    """Per-sample true-peak estimate."""
    y = np.abs(signal.resample_poly(x, os_, 1, axis=-1))
    if y.ndim == 2:
        y = y.max(axis=0)
    n = x.shape[-1]
    return y[:n * os_].reshape(n, os_).max(axis=1)


def limit(x, ceil=-1.0, look=0.0015, rel=0.06, gain=0.0):
    x = x * db(gain)
    pk = np.ascontiguousarray(tpk(x))
    n = len(pk)
    g = np.empty(n)
    C.limgain(_p(pk), _p(g), n, _D(db(ceil)), _D(look), _D(rel), _D(SR))
    return x * g


# ------------------------------------------------------------------ space
def conv(x, ir, wet=1.0, dry=0.0, tail=True):
    """Convolve mono/stereo with a stereo IR. Output is stereo, as long as x + tail."""
    X = st(x)
    n = X.shape[-1] + (ir.shape[-1] if tail else 0)
    y = np.stack([signal.oaconvolve(X[c], ir[c]) for c in (0, 1)])
    y = fit(y, n) * wet
    y[:, :X.shape[-1]] += X * dry
    return y


BANDS = np.array([63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000], float)


def room(t60, length=None, tone=None, pre=0.0, build=0.004, early=(), width=1.0, seed=7, density=None):
    """A designed impulse response. t60, tone: nine values for the octave bands 63 Hz..16 kHz (seconds, dB).
    early: [(t, gain, pan, lowpass)]. Unit energy, so wet levels are comparable between rooms."""
    t60 = np.broadcast_to(np.asarray(t60, float), (9,))
    tone = np.zeros(9) if tone is None else np.asarray(tone, float)
    n = N(length or float(np.max(t60)) * 0.95)
    r = rng('room', seed)
    t = tt(n)
    out = np.zeros((2, n))
    c0 = r.standard_normal(n)
    for ch in range(2):
        nz = c0 * np.sqrt(1 - width) + r.standard_normal(n) * np.sqrt(width)
        if density is not None:  # velvet-ish onset for hard rooms
            nz *= (r.random(n) < np.clip(density * (0.15 + t / 0.05), 0, 1))
        for b in range(9):
            lo, hi = BANDS[b] / 2 ** 0.5, min(BANDS[b] * 2 ** 0.5, SR * 0.49)
            y = nz if b in () else bp(nz, max(lo, 22), hi, 2)
            out[ch] += y * db(tone[b]) * np.exp(-6.908 * t / t60[b])
        if build > 0:
            out[ch] *= 1 - np.exp(-t / build)
    e = np.sqrt(np.sum(out ** 2) / 2)
    out /= e
    p = N(pre)
    ir = np.zeros((2, n + p))
    ir[:, p:] = out
    for (te, g, pan, f) in early:
        k = np.zeros(400)
        k[0] = 1.0
        k = lp(k, f, 1)
        k = k / np.sqrt(np.sum(k ** 2))
        add(ir, k, te, g, pan)
    return ir


def fdn(x, size=1.0, t60=2.0, hf=0.4, xover=2500, mod=6.0, seed=3, tail=None):
    X = st(x)
    n = X.shape[-1] + N(t60 * 1.1 if tail is None else tail)
    X = np.ascontiguousarray(fit(X, n))
    L, R = np.empty(n), np.empty(n)
    C.fdn(_p(X[0].copy()), _p(X[1].copy()), _p(L), _p(R), n, _D(size), _D(t60), _D(hf), _D(xover), _D(mod), _U(seed), _D(SR))
    return np.stack([L, R])


def echo(x, dl, dr=None, fb=0.45, cross=1.0, lpf=5000, hpf=200, tail=2.0):
    X = st(x)
    n = X.shape[-1] + N(tail)
    X = fit(X, n)
    a, b = np.ascontiguousarray(X[0]), np.ascontiguousarray(X[1])
    L, R = np.empty(n), np.empty(n)
    C.echo(_p(a), _p(b), _p(L), _p(R), n, N(dl), N(dr or dl), _D(fb), _D(cross), _D(lpf), _D(hpf), _D(SR))
    return np.stack([L, R])


def warp(x, p):
    p = np.ascontiguousarray(p, dtype=np.float64)

    def run(c):
        c = np.ascontiguousarray(c, dtype=np.float64)
        y = np.empty(len(p))
        C.warp(_p(c), len(c), _p(p), _p(y), len(p))
        return y
    return _each(x, run)


def speed(x, rate):
    """Tape speed: rate per output sample."""
    p = np.cumsum(rate) - rate[0]
    return warp(x, p[p < x.shape[-1] - 1])


def chorus(x, depth=0.004, rate=0.6, base=0.012, mix=0.5, seed=0):
    X = st(x)
    n = X.shape[-1]
    t = tt(n)
    out = X * (1 - 0.3 * mix)
    for ch in range(2):
        for v in range(2):
            d = base * (1 + 0.31 * v) + depth * np.sin(2 * np.pi * (rate * (1 + 0.27 * v) * t + 0.25 * ch + 0.5 * v + 0.13 * seed))
            out[ch] += mix * 0.6 * warp(X[ch], np.arange(n) - d * SR)
    return out


def widen(x, amount=0.5, f=300):
    """Haas-free widening: decorrelated side from an all-pass-ish short room, bass kept in the middle."""
    X = st(x)
    ir = room([0.05] * 9, length=0.04, width=1.0, seed=91, build=0.0005)
    s = conv(mono(X), ir, tail=False)
    side = hp(0.5 * (s[0] - s[1]), f)
    side *= amount * (np.std(mono(X)) / (np.std(side) + 1e-12))
    return np.stack([X[0] + side, X[1] - side])


# ------------------------------------------------------------------ meters
_K1 = ([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585])
_K2 = ([1.0, -2.0, 1.0], [1, -1.99004745483398, 0.99007225036621])


def kweight(x):
    return signal.lfilter(*_K2, signal.lfilter(*_K1, x))


def _blocks(x, win, hop):
    """K-weighted mean power of overlapping windows."""
    k = max(1, int(round(win / hop)))
    h = N(win / k)
    X = st(x).astype(np.float32) if x.ndim == 1 else np.ascontiguousarray(x, dtype=np.float32)
    n = X.shape[1]
    m = max(1, (n + h - 1) // h)
    e = np.empty(m)
    fp = ctypes.POINTER(ctypes.c_float)
    C.kenergy(X[0].ctypes.data_as(fp), None if x.ndim == 1 else X[1].ctypes.data_as(fp), n, h, _p(e), m)
    if m < k:
        return np.array([e.sum() / (k * h)])
    c = np.concatenate([[0], np.cumsum(e)])
    return (c[k:] - c[:-k]) / (k * h)


def lufs(x):
    """Integrated loudness, BS.1770-4 with both gates."""
    b = _blocks(x, 0.4, 0.1)
    L = -0.691 + 10 * np.log10(np.maximum(b, 1e-15))
    g = b[L > -70]
    if not len(g):
        return -99.0
    rel = -0.691 + 10 * np.log10(np.mean(g)) - 10
    g = b[(L > -70) & (L > rel)]
    return float(-0.691 + 10 * np.log10(np.mean(g)))


def lmax(x, win=0.05):
    """Loudest K-weighted window: how loud a one-shot feels."""
    b = _blocks(x, win, win / 8)
    return float(-0.691 + 10 * np.log10(np.maximum(b, 1e-15).max()))


def truepeak(x):
    """Worst inter-sample peak, dBTP. Long signals in pieces, to stay small in memory."""
    n = x.shape[-1]
    k = SR * 10
    if n <= k:
        return float(todb(tpk(x, 8).max()))
    return float(todb(max(tpk(x[..., max(0, i - 64):i + k], 4).max() for i in range(0, n, k))))


def wav(path, x):
    from scipy.io import wavfile
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    wavfile.write(path, SR, np.asarray(x, dtype=np.float32).T)


def readwav(path):
    from scipy.io import wavfile
    sr, d = wavfile.read(path)
    if d.dtype.kind == 'i':
        d = d / float(np.iinfo(d.dtype).max)
    return d.T.astype(np.float64)
