"""Reusable pieces of impact, gunfire and debris. Every effect in sfx_*.py is a stack of these."""
from nhdsp import *  # noqa: F401,F403
from nhdsp import N, SR, bp, dec, dust, hp, lp, modes, np, pink, rng, sat, sine, svf, sweep, tt, white

REG = {}


def fx(name, n=4, pack='core', loud=-12.0, peak=-1.5, stereo=False, loop=False, tail=-60.0, maxlen=None):
    """Registers an effect. loud = K-weighted loudness of its loudest 50 ms after build (peak permitting)."""
    def wrap(fn):
        REG[name] = dict(fn=fn, n=n, pack=pack, loud=loud, peak=peak, stereo=stereo, loop=loop, tail=tail, maxlen=maxlen)
        return fn
    return wrap


def blast(n, T, b=1.3, t0=0.0):
    """Friedlander wave: the pressure trace of a real explosion. T = length of the positive phase, seconds."""
    t = tt(n) - t0
    return np.where(t >= 0, (1 - t / T) * np.exp(-b * np.maximum(t, 0) / T), 0.0)


def burst(n, r, f1, f2, tau, att=0.0, t0=0.0, o=2):
    y = bp(white(n, r), f1, f2, o) * _shift(dec(n, tau, att), t0)
    return y / 0.6


def _shift(e, t0):
    k = N(t0)
    if k <= 0:
        return e
    return np.concatenate([np.zeros(k), e[:-k]]) if k < len(e) else np.zeros(len(e))


def gas(n, r, fa, fb, tf, ta, att=0.0, q=0.75, t0=0.0, slope=0.0):
    """Noise through a closing low-pass: propellant, dust, air."""
    x = white(n, r) if slope == 0 else pink(n, r, slope)
    return svf(x, fb + (fa - fb) * np.exp(-tt(n) / tf), q, 'lp') * _shift(dec(n, ta, att), t0)


def thump(n, f0, f1, tp, ta, drive=1.6, att=0.0006, t0=0.0, hold=0.0, ph=0.0):
    """Falling sine through soft clipping: punch you can hear on a small speaker because of its harmonics."""
    m = max(8, n - N(t0))
    y = sat(sweep(f0, f1, tp, m, ph) * dec(m, ta, att, hold), drive, bias=0.12)
    return np.concatenate([np.zeros(N(t0)), y])[:n]


STEEL = np.array([1, 1.52, 1.98, 2.44, 3.01, 3.62, 4.27, 5.05, 5.9, 6.83, 7.9, 9.3])
BAR = np.array([1, 2.756, 5.404, 8.933, 13.34])
WOOD = np.array([1, 1.42, 1.86, 2.37, 2.92, 3.71, 4.6, 5.8])
GLASS = np.array([1, 1.71, 2.32, 3.05, 4.25, 5.4, 6.63, 8.2])
SHELLS = np.array([1, 1.63, 2.21, 2.98, 3.9])


def ring(n, r, f, ratios=STEEL, t60=0.3, slope=0.8, damp=0.6, jit=0.03, t0=0.0, att=0.0, m=None):
    """Struck object: partials at f*ratios, louder low, dying faster high."""
    ra = ratios[:m] if m else ratios
    fr = f * ra * (1 + jit * r.uniform(-1, 1, len(ra)))
    a = ra ** -slope * r.uniform(0.6, 1.0, len(ra))
    return modes(n, fr, t60 * ra ** -damp, a, t0=t0, r=r, att=att)


def click(n, r, f=3000, tau=0.0015, t0=0.0):
    y = bp(white(n, r), f * 0.5, min(f * 2.2, 21000), 1) * _shift(dec(n, tau), t0)
    return y * 1.6


def clack(n, r, f=2600, t60=0.045, t0=0.0, g=1.0, heavy=0.0):
    """A small steel part hitting another."""
    y = ring(n, r, f, STEEL, t60, 0.55, 0.5, 0.05, t0) * 0.8 + click(n, r, f * 1.5, 0.0012, t0) * 0.9
    if heavy:
        y = y + thump(n, 260, 150, 0.01, 0.018, 1.5, t0=t0) * heavy
    return y * g


def crumbs(n, r, rate0, tau, f1, f2, t0=0.0, ring_=0.003, power=2.5, soft=0.35):
    """Falling grit. Every grain is its own little resonator (random pitch, a few ms of ring), arrivals thin out with
    tau, and sizes follow a steep power law: a wash of tiny ones, a handful you notice."""
    m = max(3, int(rate0 * tau * 1.6))
    t = t0 + r.exponential(tau, m)
    f = f1 * (f2 / f1) ** r.random(m)
    a = r.random(m) ** (power * 1.5) * np.exp(-(t - t0) / (tau * 2.5)) * (f1 / f) ** 0.3
    keep = t < n / SR - 0.004
    t, f, a = t[keep], f[keep], a[keep]
    k = len(t)
    if not k:
        return np.zeros(n)
    d = ring_ * 6.9 * r.uniform(0.5, 1.6, k)
    y = modes(n, np.r_[f, f * r.uniform(1.35, 1.9, k)], np.r_[d, d * 0.6], np.r_[a, a * 0.6], t0=np.r_[t, t], r=r, att=0.00012)
    # the dust between the grains
    e = _shift(dec(n, tau * 0.8, 0.003), t0)
    y += bp(white(n, r), f1, min(f2 * 1.3, 20000), 1) * e * 0.035 * soft / 0.35
    return y * 0.8


def tail(n, r, tau, f0, f1, tf, t0=0.004, att=0.006, slope=-2.0):
    """Diffuse air after a bang: dark noise getting darker."""
    x = pink(n, r, slope)
    return svf(x, f1 + (f0 - f1) * np.exp(-tt(n) / tf), 0.7, 'lp') * _shift(dec(n, tau, att), t0)


def taps(x, r, times, gains, lpf=5000):
    """Early reflections: a few filtered copies."""
    y = x.copy()
    d = lp(x, lpf, 1)
    for t, g in zip(times, gains):
        k = N(t)
        if k < len(x):
            y[k:] += d[:len(x) - k] * g * (1 if r.random() < 0.5 else -1)
    return y


def norm(x, p=1.0):
    return x / (np.abs(x).max() + 1e-12) * p


def tone(n, f, a, att=0.0):
    return sine(f, n) * a


__all__ = [k for k in dir() if not k.startswith('__')]
