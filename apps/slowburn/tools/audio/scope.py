"""Looking at sound: contact sheets of spectrograms with waveforms, and one line of numbers per sound.

  python3 scope.py out.png a.wav b.wav ...        (or import sheet / describe)
"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from nhdsp import SR, N, hp, lmax, lp, mono, readwav, todb, truepeak
from scipy import signal

FONT = ImageFont.load_default()


def _cmap():
    stops = np.array([[0, 0, 0], [22, 10, 60], [90, 20, 120], [190, 40, 110], [245, 110, 50], [255, 210, 80], [255, 255, 235]], float)
    x = np.linspace(0, 1, 256)
    xs = np.linspace(0, 1, len(stops))
    return np.stack([np.interp(x, xs, stops[:, c]) for c in range(3)], 1).astype(np.uint8)


CMAP = _cmap()


def spectro(x, w, h, fmin=30, fmax=20000, rng_db=84, dur=None):
    """Log-frequency spectrogram that mixes a long and a short window: fine lows, sharp highs."""
    x = mono(x)
    dur = dur or len(x) / SR
    n = N(dur)
    x = np.pad(x[:n], (0, max(0, n - len(x))))
    img = np.full((h, w), -200.0)
    fy = fmin * (fmax / fmin) ** (1 - (np.arange(h) + 0.5) / h)
    for win, lo, hi in ((8192, 0, 160), (2048, 160, 1200), (512, 1200, 1e9)):
        hop = max(1, n // w)
        pad = np.pad(x, (win // 2, win))
        idx = np.linspace(0, n - 1, w).astype(int)
        wd = np.hanning(win)
        fr = np.stack([pad[i:i + win] * wd for i in idx])
        S = np.abs(np.fft.rfft(fr, axis=1)) / (wd.sum() / 2)
        # Constant-Q-ish: scale so white noise reads level per third octave.
        rows = np.where((fy >= lo) & (fy < hi))[0]
        for r in rows:
            b0, b1 = fy[r] / 1.03, fy[r] * 1.03
            i0 = int(b0 / SR * win)
            i1 = max(i0 + 1, int(np.ceil(b1 / SR * win)))
            img[r] = 20 * np.log10(np.sqrt((S[:, i0:i1] ** 2).max(axis=1)) + 1e-12)
        del hop
    top = img.max()
    v = np.clip((img - (top - rng_db)) / rng_db, 0, 1)
    return CMAP[(v * 255).astype(np.uint8)]


def panel(x, name, w=300, h=190, dur=None):
    im = Image.new('RGB', (w, h), (8, 8, 14))
    d = ImageDraw.Draw(im)
    wh = 44
    m = mono(x)
    dur = dur or len(m) / SR
    n = N(dur)
    m = np.pad(m[:n], (0, max(0, n - len(m))))
    e = np.linspace(0, n, w + 1).astype(int)
    pk = max(1e-6, np.abs(m).max())
    for i in range(w):
        s = m[e[i]:max(e[i] + 1, e[i + 1])] / pk
        r = np.sqrt(np.mean(s ** 2))
        d.line([(i, 14 + wh / 2 - s.max() * wh / 2), (i, 14 + wh / 2 - s.min() * wh / 2)], fill=(70, 110, 150))
        d.line([(i, 14 + wh / 2 - r * wh / 2), (i, 14 + wh / 2 + r * wh / 2)], fill=(120, 220, 255))
    sh = h - 14 - wh - 2
    im.paste(Image.fromarray(spectro(x, w, sh, dur=dur)), (0, 14 + wh + 2))
    for f in (100, 1000, 10000):
        y = 14 + wh + 2 + sh * (1 - np.log(f / 30) / np.log(20000 / 30))
        d.line([(0, y), (5, y)], fill=(255, 255, 255))
        d.text((7, y - 6), {100: '100', 1000: '1k', 10000: '10k'}[f], fill=(200, 200, 200), font=FONT)
    d.text((3, 1), f'{name}  {dur:.2f}s  pk {todb(np.abs(x).max()):.1f}  L {lmax(x):.1f}', fill=(255, 255, 255), font=FONT)
    return im


def sheet(path, items, cols=4, w=300, h=190, dur=None):
    """items: [(name, x), ...]"""
    rows = (len(items) + cols - 1) // cols
    im = Image.new('RGB', (cols * (w + 4), rows * (h + 4)), (30, 30, 40))
    for i, (name, x) in enumerate(items):
        im.paste(panel(x, name, w, h, dur), ((i % cols) * (w + 4), (i // cols) * (h + 4)))
    im.save(path)
    return path


REG = [('sub', 20, 60), ('low', 60, 120), ('body', 120, 280), ('lomid', 280, 600), ('mid', 600, 2000), ('pres', 2000, 5500), ('air', 5500, 16000)]


def regions(x):
    """Energy share by region in dB relative to the total."""
    X = x if x.ndim == 2 else x[None]
    P = 0
    for c in X:
        f, p = signal.welch(c, SR, nperseg=min(16384, len(c)), scaling='spectrum') if len(c) > 16384 else (np.fft.rfftfreq(16384, 1 / SR), np.abs(np.fft.rfft(c, 16384)) ** 2)
        P = P + p
    tot = P.sum()
    return {n: float(10 * np.log10(P[(f >= a) & (f < b)].sum() / tot + 1e-12)) for n, a, b in REG}


def describe(name, x):
    m = mono(x)
    e = np.sqrt(np.maximum(signal.lfilter([0.02], [1, -0.98], m ** 2), 1e-14))
    p = int(np.argmax(np.abs(m)))
    pk = np.abs(m[p])
    rise = np.argmax(np.abs(m) > 0.5 * pk)
    env = np.array([np.sqrt(np.mean(m[i:i + 240] ** 2)) for i in range(0, max(1, len(m) - 240), 120)])
    ip = int(np.argmax(env))
    after = todb(env[ip:] / env[ip])

    def t(d):
        k = np.where(after < -d)[0]
        return (k[0] * 120 / SR * 1000) if len(k) else float('nan')
    r = regions(x)
    phone = hp(x, 190, 3)
    del e
    return (f'{name:18s} len {len(m) / SR:4.2f} pk {todb(np.abs(x).max()):5.1f} tp {truepeak(x):5.1f} L50 {lmax(x):6.1f} phoneL {lmax(phone):6.1f} crest {todb(pk / (env[ip] + 1e-12)):4.1f}'
            f' rise {rise / SR * 1000:5.1f}ms -10dB {t(10):4.0f} -20dB {t(20):4.0f} -40dB {t(40):5.0f}ms | ' + ' '.join(f'{k} {v:5.1f}' for k, v in r.items()))


if __name__ == '__main__':
    its = [(p.split('/')[-1][:-4], readwav(p)) for p in sys.argv[2:]]
    sheet(sys.argv[1], its)
    for n_, x_ in its:
        print(describe(n_, x_))
    del lp
