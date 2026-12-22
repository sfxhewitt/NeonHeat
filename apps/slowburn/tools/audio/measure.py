"""Judges a fight rendered by fight.mjs: what comes out of the speakers, not what we hoped went in.

  python3 measure.py lantern [--picture out.png]
"""
import json
import os
import sys

from mix import BANDS3, versus, width
from nhdsp import OUT, SR, N, bp, hp, lufs, mono, np, todb, truepeak


def load(level, part):
    p = f'{OUT}/fight.{level}.{part}.f32'
    return np.fromfile(p, np.float32).reshape(-1, 2).T.astype(float) if os.path.exists(p) else None


def rms(x):
    return float(np.sqrt(np.mean(x ** 2)) + 1e-12)


def main(level, pic=None):
    x = load(level, 'mix')
    meta = json.load(open(f'{OUT}/fight.{level}.json'))
    print(f'== fight in {level}: {x.shape[1] / SR:.1f} s   {lufs(x):.1f} LUFS   true peak {truepeak(x):.2f} dB   samples over 0.99: {int((np.abs(x) > 0.99).sum())}')
    parts = (('calm', 0.5, 4), ('gunfight', 4.6, 10), ('slowburn', 10.4, 15), ('landing', 15, 16.2), ('shotgun', 16.3, 23), ('slow two', 23.3, 27), ('last down', 34.2, 36.4), ('after', 37, 40))
    print('   ' + '  '.join(f'{n} {lufs(x[:, N(a):N(b)]):.1f}' for n, a, b in parts))
    w, c = width(x)
    print(f'   side/mid: lows {w[0]:.0f} dB, middle {w[1]:.0f}, highs {w[2]:.0f}; correlation {c:.2f}')
    v = versus(x)
    print('   against target: ' + ' '.join(f'{int(b) if b >= 100 else b:g}:{d:+.0f}' for b, d in zip(BANDS3, v)))
    ph = hp(x, 190, 3)
    print(f'   on a phone speaker (nothing below 190 Hz): {lufs(ph):.1f} LUFS')
    m, s = load(level, 'music'), load(level, 'sfx')
    if m is not None and s is not None:
        print(f'   music alone {lufs(m):.1f} LUFS, effects alone {lufs(s):.1f} LUFS')
        # At each of your shots: how far does the gun stand above the music in the bands that make it a gun?
        out = []
        for t in meta['marks']:
            i = N(t)
            if i + 2400 > x.shape[1]:
                continue
            out.append([todb(rms(bp(mono(s)[max(0, i - 2400):i + 2880], a, b)[2400:]) / rms(bp(mono(m)[max(0, i - 2400):i + 2880], a, b)[2400:])) for a, b in ((120, 280), (600, 2000), (2000, 5500))])
        o = np.array(out)
        print(f'   {len(o)} shots over the music, 60 ms after each: body {np.median(o[:, 0]):+.0f} dB (worst tenth {np.percentile(o[:, 0], 10):+.0f}), middle {np.median(o[:, 1]):+.0f} ({np.percentile(o[:, 1], 10):+.0f}), crack {np.median(o[:, 2]):+.0f} ({np.percentile(o[:, 2], 10):+.0f})')
        # Does the light flash when the drum hits? Onsets of the music's lows and its snare range against the beat value.
        e = np.array([rms(bp(mono(m), 40, 110)[k:k + 480]) for k in range(0, m.shape[1] - 480, 480)])
        rise = np.where((e[2:] > 2.2 * e[:-2] + 1e-4) & (e[2:] > 0.3 * e.max()))[0] + 1
        on = [r for k, r in enumerate(rise) if k == 0 or r - rise[k - 1] > 6]
        b = np.array(meta['beat'])
        jump = np.where(np.diff(b) > 0.25)[0] + 1
        if len(on) and len(jump):
            d = np.array([min(abs(j / 60 - r / 100) for j in jump) for r in on if 4.5 < r / 100 < 34])
            print(f'   beat: {len(jump)} flashes; median distance from a heard kick to the nearest flash {np.median(d) * 1000:.0f} ms, 90% within {np.percentile(d, 90) * 1000:.0f} ms')
    # the landing itself
    i = N(15.0)
    seg = [todb(rms(x[:, i + N(k / 100):i + N(k / 100 + 0.01)])) for k in range(-4, 24)]
    print('   10 ms levels round the snap (freeze starts at 0): ' + ' '.join(f'{q:.0f}' for q in seg))
    if pic:
        from PIL import Image
        from scope import panel
        rows = [panel(x, f'{level} fight', 1500, 320, x.shape[1] / SR), panel(x[:, N(9.5):N(16.5)], 'in and out of Slowburn, 9.5 to 16.5 s', 1500, 320, 7.0)]
        im = Image.new('RGB', (1500, 648))
        for k, r in enumerate(rows):
            im.paste(r, (0, k * 324))
        im.save(pic)



if __name__ == '__main__':
    a = sys.argv[1:]
    p = a[a.index('--picture') + 1] if '--picture' in a else None
    for lv in [q for q in a if not q.startswith('--') and q != p]:
        main(lv, p)
