"""The arranger: a sampler, a grid and a mixing desk. A track is a set of clips (single notes, drum hits, a few phrases)
played by layers on a sample-exact grid at any pitch and length; layers belong to one of three stems. The game rebuilds
exactly the same three stems from the same JSON at load (src/audio/assemble.ts mirrors render_layer below), so a
two-minute track ships as well under a minute of audio, and because tails wrap round the end the loop has no seam."""
from nhdsp import *  # noqa: F401,F403
import ctypes

from nhdsp import C, N, SR, _D, _p, bp, db, lp, lufs, mono, np, peq, rng, shelf, st, svf, todb, truepeak, warp
from band import note, phrase

FP = ctypes.POINTER(ctypes.c_float)
STEMS = ('bed', 'drive', 'peak')
VEL = {'X': 1.0, 'x': 0.78, 'o': 0.52, '-': 0.32, '.': 0}


class Inst:
    """Notes recorded every few semitones; anything between is played by bending the nearest one."""
    def __init__(s, name, clips, slide=None, legato=0.12):
        s.name, s.clips, s.slide, s.legato = name, clips, slide or {}, legato  # {midi: clip}

    def pick(s, m, slide=False):
        c = s.slide if slide and s.slide else s.clips
        root = min(c, key=lambda k: (abs(k - m), k))
        return c[root], m - root


class Layer:
    def __init__(s, tr, stem, name, loud, duck=0.0, lp=None, gain=None, rel=0.05, crest=19.0):
        s.tr, s.stem, s.name, s.loud, s.duck, s.lp, s.auto, s.rel, s.crest = tr, stem, name, loud, duck, lp, gain, rel, crest
        s.ev = []  # clip, sample position, gain, pan, length in samples (0 = whole), semitones, start offset in samples
        s.g = 1.0

    def at(s, clip, bar, step=0.0, g=1.0, pan=0.0, len_=0.0, semi=0.0, off=0.0):
        p = s.tr.pos(bar, step) % s.tr.n
        # quantised to what the score file can hold (0.17 ms, 0.7 ms, 0.5%, a tenth of the stereo field)
        s.ev.append((clip, int(p) // 8 * 8, max(1, round(g * 200)) / 200, round(pan * 10) / 10, int(round(len_ * s.tr.step)) // 32 * 32, round(semi), int(off * SR) // 32 * 32))
        return s

    def play(s, inst, text, bar, unit=1, step=0.0, g=1.0, pan=0.0, leg=0.96, shift=0, echo=(), human=0.04, strum=0.0, vel=1.0):
        """Play a phrase (or several notes at once, 'A3+C4+E4:4') on an instrument. echo: [(steps later, gain, pan)]."""
        r = s.tr.r
        t = 0.0
        for w in text.split():
            mark = ''
            while w[-1] in '!?~':
                mark += w[-1]
                w = w[:-1]
            nn, _, d = w.partition(':')
            d = float(d) if d else 1.0
            if nn != '.':
                v = (1.0 if '!' in mark else 0.5 if '?' in mark else 0.78) ** vel
                q = t * unit + step
                sw = s.tr.swing if (abs(q - round(q)) < 1e-6 and int(round(q)) % 2) else 0.0
                for i, x in enumerate(nn.split('+')):
                    c, semi = inst.pick(note(x) + shift, '~' in mark)
                    gg = g * v * (1 + r.normal(0, human))
                    off = inst.legato if '~' in mark and not inst.slide else 0.0
                    pos = max(0, q + sw + i * strum + r.normal(0, 0.012) * (human > 0))
                    s.at(c, bar, pos, gg, pan if not callable(pan) else pan(len(s.ev)), d * unit * leg, semi, off)
                    for de, ge, pe in echo:
                        s.at(c, bar, pos + de, gg * ge, pe, d * unit * leg, semi, off)
            t += d
        return s

    def pat(s, clips, bars, pattern, g=1.0, pan=0.0, swing=None, human=0.05, late=0.0, semi=0.0):
        """pattern: any multiple of 16 characters (X x o - .), repeated over `bars` (an iterable). clips: name or list (round robin)."""
        cl = [clips] if isinstance(clips, str) else clips
        sw = s.tr.swing if swing is None else swing
        L = len(pattern) // 16
        k = 0
        for i, b in enumerate(bars):
            row = pattern[(i % L) * 16:(i % L) * 16 + 16]
            for q, ch in enumerate(row):
                v = VEL[ch]
                if not v:
                    continue
                r = s.tr.r
                off = (sw if q % 2 else 0) + late + r.normal(0, 0.010) * (human > 0)
                s.at(cl[k % len(cl)], b, max(0, q + off), g * v ** 1.25 * (1 + r.normal(0, human)), pan if not callable(pan) else pan(k), 0, semi)
                k += 1
        return s


class Track:
    def __init__(s, id_, bpm, bars, swing=0.0, target=-14.0):
        s.id, s.bars, s.swing, s.target = id_, bars, swing, target
        s.step = int(round(60.0 / bpm * SR / 4))
        s.bpm = 60.0 / (s.step * 4 / SR)
        s.sec = s.step / SR
        s.n = s.step * 16 * bars
        s.clips, s.layers, s.kicks, s.sections, s.pulses = {}, [], [], [], []
        s.release = 0.24
        s.r = rng('track', id_)
        s.stem_gain = {k: 1.0 for k in STEMS}
        s.meta = {}

    def pos(s, bar, step=0.0):
        return (bar * 16 + step) * s.step

    def clip(s, name, x, dark=False):
        x = np.asarray(x, float)
        s.clips[name] = dict(x=x, dark=dark)
        return name

    def layer(s, stem, name, loud, **k):
        L = Layer(s, stem, name, loud, **k)
        s.layers.append(L)
        return L

    def section(s, name, bar):
        s.sections.append((bar, name))

    def inst(s, name, notes, fn, slide=None, legato=0.12, dark=False):
        """Record an instrument: fn(midi) -> audio, at the given notes."""
        def rec(ns, f, tag):
            out = {}
            for x in ns:
                m = note(x)
                out[m] = s.clip(f'{name}{tag}{m}', f(m), dark)
            return out
        return Inst(name, rec(notes, fn, '.'), rec(slide[0], slide[1], '~') if slide else None, legato)

    def duck_from(s, layer, g=1.0):
        for e in layer.ev:
            s.kicks.append((e[1], min(1.0, e[2] * g)))

    def pulse_from(s, layer, g=1.0, least=0.35):
        for e in layer.ev:
            if e[2] * g >= least:
                s.pulses.append((e[1], min(1.0, e[2] * g)))

    # ---- rendering (mirrors src/audio/assemble.ts block for block)
    def duck_curve(s):
        nb = (s.n + 31) // 32
        c = np.zeros(nb + 1)
        a, h, rel = N(0.004), N(0.045), N(s.release)
        for p, v in s.kicks:
            v = round(v * 100) / 100
            b = np.arange(-(-p // 32), (p + a + h + rel - 1) // 32 + 1)
            t = b * 32 - p
            w = np.where(t < a, t / a, np.where(t < a + h, 1.0, 0.5 + 0.5 * np.cos(np.pi * (t - a - h) / rel)))
            np.maximum.at(c, b % nb, w * v)
        c[nb] = c[0]
        return c

    def auto_curve(s, pts_, log=False):
        """[(bar, value), ...] over the whole track, one value per 32 samples."""
        nb = (s.n + 31) // 32
        x = np.arange(nb + 1) / nb * s.bars
        xs = [p[0] for p in pts_]
        ys = [p[1] for p in pts_]
        return np.exp(np.interp(x, xs, np.log(ys))) if log else np.interp(x, xs, ys)

    def render_layer(s, L):
        y = np.zeros((2, s.n), np.float32)
        l, r = y[0].ctypes.data_as(FP), y[1].ctypes.data_as(FP)
        rel = N(L.rel)
        cache = {}
        for c, p, v, pan, ln, semi, off in L.ev:
            if c not in cache:
                x = np.ascontiguousarray(s.clips[c]['x'], dtype=np.float64)
                cache[c] = (x, _p(x) if x.ndim == 1 else _p(x[0]), _p(x) if x.ndim == 1 else _p(x[1]), x.shape[-1])
            x, a, b, m = cache[c]
            C.lay(l, r, s.n, a, b, m, p, _D(v * min(1, 1 - pan)), _D(v * min(1, 1 + pan)), ln, _D(semi), off, rel)
        if L.lp or L.auto or L.duck:
            lp_ = s.auto_curve(L.lp, True) if L.lp else None
            g = (s.auto_curve(L.auto) if L.auto else 1.0) * (1 - L.duck * s.duck)
            g = np.ascontiguousarray(g)
            C.strip(l, r, s.n, _p(lp_) if lp_ is not None else None, _p(g), _D(SR))
        return y

    def equalise(s, bands):
        """Master EQ, baked into every clip: filters are linear, so it is the same as filtering the sum, for free at run time.
        bands: ('pk', hz, dB, q) | ('lo', hz, dB) | ('hi', hz, dB) | ('lp', hz, order)"""
        for name, c in s.clips.items():
            if name in getattr(s, 'shared', ()):
                continue
            x = c['x']
            for b in bands:
                x = peq(x, b[1], b[2], b[3]) if b[0] == 'pk' else lp(x, b[1], b[2]) if b[0] == 'lp' else shelf(x, b[1], b[2], b[0] == 'hi')
            c['x'] = x

    def balance(s):
        """Set every layer's gain so its own loudness (gated, so rests do not count) meets its target."""
        s.duck = s.duck_curve()
        raw = {k: np.zeros((2, s.n), np.float32) for k in STEMS}
        for L in s.layers:
            y = s.render_layer(L)
            # sparse clicks measure quieter than they sound: never let a layer peak more than `crest` above its target
            pk = float(np.abs(y).max())
            L.g = db(min(L.loud - lufs(y), L.loud + L.crest - todb(pk)))
            L.pk = float(todb(pk * L.g))
            raw[L.stem] += y * np.float32(L.g)
        s.master(raw)

    def master(s, raw):
        """Bring the full mix to its loudness through the limiter all three stems share."""
        ceil_ = db(s.meta.get('ceil', -2.3))
        s.gain = db(s.target - lufs(sum(raw.values())))
        C.limit_together.restype = ctypes.c_double
        for _ in range(3):
            stems = {k: raw[k] * np.float32(s.gain) for k in STEMS}
            ptr = (FP * 6)(*[stems[k][c].ctypes.data_as(FP) for k in STEMS for c in (0, 1)])
            s.gr = np.empty((s.n + 63) // 64)
            C.limit_together(ptr, 6, s.n, _D(ceil_), _p(s.gr))
            full = sum(stems.values())
            L = lufs(full)
            if abs(L - s.target) < 0.05:
                break
            s.gain *= db(s.target - L)
        s.stems, s.full, s.loudness = stems, full, L


# ------------------------------------------------------------------ judging a mix without ears
BANDS3 = np.array([31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000])
# Third-octave shape of loud, dark electronic masters: flat to 90 Hz, then a steady fall, steeper above 10 kHz.
TARGET3 = np.array([-7, -2, 0, 0.5, 0, -1, -2.3, -3.8, -5, -6, -7, -7.6, -8.2, -8.8, -9.4, -10, -10.6, -11.2, -11.8, -12.4, -13, -13.8, -14.8, -15.8, -17, -18.6, -21, -25.5])


def third(x):
    from scipy import signal
    X = st(x)
    P = 0
    for c in X:
        f, p = signal.welch(c, SR, nperseg=16384, noverlap=0)
        P = P + p
    return np.array([10 * np.log10(np.trapezoid(P[(f >= b / 2 ** (1 / 6)) & (f < b * 2 ** (1 / 6))], f[(f >= b / 2 ** (1 / 6)) & (f < b * 2 ** (1 / 6))]) + 1e-15) for b in BANDS3])


def versus(x):
    """Third-octave deviation from the target, level-matched over 60 Hz..8 kHz."""
    b = third(x)
    k = (BANDS3 >= 60) & (BANDS3 <= 8000)
    return b - TARGET3 - np.mean((b - TARGET3)[k])


def width(x):
    """Side/mid ratio in dB below 120 Hz, 120..1000, 1000..8000, and the overall correlation."""
    from scipy import signal
    m, s = 0.5 * (x[0] + x[1]), 0.5 * (x[0] - x[1])
    f, pm = signal.welch(m, SR, nperseg=8192, noverlap=0)
    f, ps = signal.welch(s, SR, nperseg=8192, noverlap=0)
    out = []
    for a, b in ((25, 120), (120, 1000), (1000, 8000)):
        k = (f >= a) & (f < b)
        out.append(float(10 * np.log10((ps[k].sum() + 1e-20) / (pm[k].sum() + 1e-20))))
    c = float(np.mean(x[0] * x[1]) / np.sqrt(np.mean(x[0] ** 2) * np.mean(x[1] ** 2) + 1e-20))
    return out, c


def report(tr, brief=False):
    print(f'== {tr.id}  {tr.bpm:.3f} bpm  {tr.bars} bars  {tr.n / SR:.1f} s   clips {sum(c["x"].shape[-1] for c in tr.clips.values()) / SR:.1f} s')
    if not brief:
        for L in tr.layers:
            print(f'   {L.stem:5s} {L.name:10s} {len(L.ev):4d} ev  L {L.loud + todb(tr.gain):6.1f}  pk {L.pk + todb(tr.gain):5.1f}')
    for nm, x in (('bed', tr.stems['bed']), ('bed+drive', tr.stems['bed'] + tr.stems['drive']), ('full', tr.full)):
        w, c = width(x)
        print(f'   {nm:10s} {lufs(x):6.1f} LUFS  tp {truepeak(x):5.1f}  crest {todb(np.abs(x).max() / np.sqrt(np.mean(x ** 2))):4.1f}  S/M {w[0]:5.1f} {w[1]:5.1f} {w[2]:5.1f}  corr {c:4.2f}')
    print(f'   limiter: max {todb(tr.gr.min()):.1f} dB, mean {todb(np.mean(tr.gr)):.2f} dB')
    v = versus(tr.full)
    print('   vs target: ' + ' '.join(f'{int(b) if b >= 100 else b:g}:{d:+.0f}' for b, d in zip(BANDS3, v)))


def picture(tr, path, w=1500):
    """Whole-track view: spectrogram of the full mix, then the level of each stem, with section names."""
    from PIL import Image, ImageDraw
    from scope import FONT, spectro
    h = 250
    im = Image.new('RGB', (w, h + 14 + 3 * 52), (8, 8, 14))
    im.paste(Image.fromarray(spectro(tr.full, w, h, dur=tr.n / SR)), (0, 14))
    d = ImageDraw.Draw(im)
    for i, k in enumerate(STEMS):
        x = mono(tr.stems[k])
        e = np.linspace(0, tr.n, w + 1).astype(int)
        y0 = h + 14 + i * 52 + 26
        for c in range(w):
            sg = x[e[c]:e[c + 1]]
            d.line([(c, y0 - sg.max() * 26), (c, y0 - sg.min() * 26)], fill=((90, 170, 255), (255, 120, 90), (255, 90, 220))[i])
        d.text((3, y0 - 25), k, fill=(255, 255, 255), font=FONT)
    for b, nme in tr.sections:
        x = int(b / tr.bars * w)
        d.line([(x, 0), (x, im.size[1])], fill=(120, 120, 140))
        d.text((x + 3, 1), f'{nme} {b}', fill=(255, 255, 255), font=FONT)
    for f in (100, 1000, 10000):
        y = 14 + h * (1 - np.log(f / 30) / np.log(20000 / 30))
        d.text((2, y - 6), {100: '100', 1000: '1k', 10000: '10k'}[f], fill=(220, 220, 220), font=FONT)
    im.save(path)
