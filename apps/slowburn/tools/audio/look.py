"""python3 look.py <prefix> [out.png] [cols]: render the matching effects, print their numbers and draw them."""
import sys

import importlib

import nhdsp
from nhdsp import N, SR, fade, np, rng, todb
from parts import REG
from scope import describe, sheet

for m in ('sfx_guns', 'sfx_world', 'sfx_body', 'sfx_ui', 'sfx_slow', 'ambience'):
    try:
        importlib.import_module(m)
    except ModuleNotFoundError as e:
        if m not in str(e):
            raise


def trim(x, floor, maxlen):
    m = np.abs(x) if x.ndim == 1 else np.abs(x).max(axis=0)
    k = 240
    e = np.array([m[i:i + k].max() for i in range(0, len(m), k)])
    hot = np.where(todb(e / (e.max() + 1e-12)) > floor)[0]
    n = min(len(m), (hot[-1] + 1) * k)
    if maxlen:
        n = min(n, N(maxlen))
    return fade(x[..., :n], 0, min(0.12, n / SR * 0.35))


def render(name, v):
    d = REG[name]
    x = d['fn'](rng(name, v), v)
    if not d['loop']:
        x = trim(x, d['tail'], d['maxlen'])
    if not np.all(np.isfinite(x)):
        raise ValueError(f'{name} {v}: not finite')
    L = nhdsp.lmax(x)
    g = d['loud'] - L
    pk = nhdsp.truepeak(x)
    g = min(g, d['peak'] - pk)
    return x * nhdsp.db(g)


if __name__ == '__main__':
    pre = sys.argv[1].split(',')
    out = sys.argv[2] if len(sys.argv) > 2 else f'{nhdsp.OUT}/look.png'
    cols = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    every = '-a' in sys.argv
    items = []
    for k in REG:
        if any(k.startswith(p) for p in pre):
            for v in range(REG[k]['n'] if every else 1):
                x = render(k, v)
                items.append((f'{k}.{v}', x))
                print(describe(f'{k}.{v}', x))
    sheet(out, items, cols)
