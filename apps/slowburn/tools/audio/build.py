"""Builds everything under public/assets/audio: sprites (AAC in .m4a), scores and the index.

  python3 build.py             all of it
  python3 build.py sfx         effects and ambiences only
  python3 build.py choir ...   only these tracks (and the shared music kit)
  python3 build.py core ui     only these effect packs

Each sprite starts with a sync click. AAC decoders pad the start of a file differently (0, 1024, 2112... samples); the
game finds the click and shifts every clip by what it measures, so cuts are sample-exact on any phone.
"""
import json
import os
import subprocess
import sys
import time

import numpy as np

import nhdsp
from look import REG, render
from mix import STEMS, report
from nhdsp import N, OUT, SR, db, lmax, todb, wav
from track import make

APP = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DEST = os.path.join(APP, 'public', 'assets', 'audio')
GAP, MARK = 1200, 2400
CEIL = db(-1.6)
TRACKS = ('title', 'lantern', 'choir', 'tower', 'helipad')
# kbit/s per sprite: transients and hooks get the bits, rain and drones do not need them
# (nominal: ffmpeg lands 15 to 25% above it on material like this, so 62 is a true 80 or so).
RATE = {'ui': 64, 'ui.s': 88, 'core': 62, 'more': 62, 'core.s': 96, 'hold': 56, 'street': 60, 'club': 52, 'hall': 58, 'roof': 60, 'roof.s': 66, 'foes': 62}
MRATE = {'m': 66, 's': 104, 'd': 60}  # title and lantern: they are the first download
MRATE_LATER = {'m': 84, 's': 128, 'd': 72}
# Takes that must be there before the first shot; the rest ("more") arrive while level one is already being played.
FIRST = {'gun.twins': 4, 'gun.hornet': 4, 'gun.loudhailer': 3, 'gun.longshot': 1, 'gun.shunt': 1, 'gun.slow': 2, 'boom.shunt': 1, 'boom.far': 1, 'boom.near': 2, 'glass.small': 3, 'glass.mid': 2,
         'glass.big': 1, 'miss.slow': 2, 'miss.fast': 3, 'hit.armour': 4, 'hit.marble': 1, 'step.marble': 1, 'ricochet': 2, 'neon.burst': 1, 'body.launch': 2, 'alert.choir': 0, 'slow.heart': 2, 'slow.breath': 2,
         'hero.hurt': 2, 'break.stone': 1}
LEVELS = {
    'title': ['ui', 'ui.s', 'kit', 'title'], 'lantern': ['core', 'core.s', 'hold', 'street', 'kit', 'lantern'], 'choir': ['core', 'core.s', 'hold', 'more', 'club', 'kit', 'choir'],
    'tower': ['core', 'core.s', 'hold', 'more', 'foes', 'hall', 'kit', 'tower'], 'helipad': ['core', 'core.s', 'hold', 'more', 'foes', 'roof', 'roof.s', 'kit', 'helipad'],
}
LATER = ['more', 'foes']  # fetched in the background after any level has started


def encode(name, clips, kbps):
    """clips: [(clip name, mono or stereo array)]. Writes <name>.m4a, returns its index entry."""
    ch = 2 if any(x.ndim == 2 for _, x in clips) else 1
    pos = MARK * 4  # a long guard, so padding can never push the first clip into the search for the click
    table, parts = {}, []
    for nm, x in clips:
        table.setdefault(nm, []).append([pos, int(x.shape[-1])])
        parts.append((pos, x))
        pos += x.shape[-1] + GAP
        pos += (-pos) % 64
    y = np.zeros((ch, pos + 4096))
    y[:, MARK - 2:MARK + 3] = np.array([0.22, 0.65, 0.9, 0.65, 0.22])
    for p, x in parts:
        y[:, p:p + x.shape[-1]] += x
    os.makedirs(DEST, exist_ok=True)
    tmp = f'{OUT}/pack-{name}.wav'
    wav(tmp, y if ch == 2 else y[0])
    out = f'{OUT}/{name}.m4a'  # built aside, then moved into place whole: the dev server is reading these
    subprocess.check_call(['ffmpeg', '-v', 'error', '-y', '-i', tmp, '-c:a', 'aac', '-b:a', f'{kbps}k', '-ac', str(ch), '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:a', '+bitexact', '-movflags', '+faststart', out])
    z = decode(out, ch)
    m = click(z[0])
    # How faithful is it? Level error and signal-to-error ratio over the clips.
    err = sig = 0.0
    for p, x in parts:
        a = y[:, p:p + x.shape[-1]]
        b = z[:, p + m - MARK:p + m - MARK + x.shape[-1]]
        k = min(a.shape[1], b.shape[1])
        err += np.sum((a[:, :k] - b[:, :k]) ** 2)
        sig += np.sum(a[:, :k] ** 2)
    size = os.path.getsize(out)
    os.replace(out, f'{DEST}/{name}.m4a')
    print(f'   {name:12s} {ch}ch {kbps:3d}k  {len(clips):3d} clips {y.shape[1] / SR:6.1f} s  {size / 1024:6.0f} kB  click at {m} (wrote {MARK})  SNR {10 * np.log10(sig / err):4.1f} dB  peak {todb(np.abs(z).max()):5.1f}')
    return dict(file=f'{name}.m4a', bytes=size, channels=ch, marker=MARK, clips=table)


def click(x):
    """First thing over 0.3, then the top of it: the same rule as findClick in src/audio/bank.ts."""
    i = int(np.argmax(np.abs(x) > 0.3))
    return i + int(np.argmax(np.abs(x[i:i + 48])))


def decode(path, ch):
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', str(ch), '-ar', str(SR), '-'])
    return np.frombuffer(raw, np.float32).reshape(-1, ch).T.astype(float)


def build_sfx(index, only=None):
    """only: names from RATE without the stereo suffix (core and more are one render, so they go together)."""
    groups = {}
    index.setdefault('loud', {})
    for name, d in REG.items():
        if only and d['pack'] not in only:
            continue
        for v in range(d['n']):
            x = render(name, v)
            if v == 0:
                index['loud'][name] = round(lmax(x), 1)
            p = d['pack'] + ('.s' if x.ndim == 2 and d['pack'] not in ('street', 'club', 'hall', 'hold') else '')
            if p == 'core' and v >= FIRST.get(name, 3 if d['n'] >= 4 else 2):
                p = 'more'
            groups.setdefault(p, []).append((name, x))
    for p, clips in groups.items():
        index['packs'][p] = encode(p, clips, RATE[p])
    index['loops'] = [k for k, d in REG.items() if d['loop']]
    index['later'] = LATER


def kind(c):
    return 'm' if c['x'].ndim == 1 else 'd' if c['dark'] else 's'


def score(tr, packs, scale):
    names = [c for c in tr.clips if any(e[0] == c for L in tr.layers for e in L.ev)]
    ix = {c: i for i, c in enumerate(names)}
    layers = []
    for L in tr.layers:
        ev = sorted(L.ev, key=lambda e: (e[1], ix[e[0]]))
        d = dict(name=L.name, stem=STEMS.index(L.stem), gain=round(L.g * tr.gain, 5), rel=N(L.rel))
        if L.duck:
            d['duck'] = L.duck
        if L.lp:
            d['lp'] = [[round(a, 2), int(b)] for a, b in L.lp]
        if L.auto:
            d['auto'] = [list(p) for p in L.auto]
        pos = [e[1] for e in ev]
        d['c'] = [ix[e[0]] for e in ev]
        d['p'] = [int(b - a) // 8 for a, b in zip([0] + pos[:-1], pos)]  # units: see ScoreLayer in src/audio/types.ts
        d['g'] = [int(round(e[2] * 200 / scale[e[0]])) for e in ev]
        for key, col in (('n', [int(round(e[3] * 10)) for e in ev]), ('l', [int(e[4]) // 32 for e in ev]), ('s', [int(round(e[5])) for e in ev]), ('o', [int(e[6]) // 32 for e in ev])):
            if any(col):
                d[key] = col
        layers.append(d)
    pul = {}
    for p, v in tr.pulses:
        pul[p % tr.n] = max(pul.get(p % tr.n, 0), v)
    return dict(id=tr.id, bpm=round(tr.bpm, 5), step=tr.step, bars=tr.bars, length=tr.n, clips=[dict(name=c, pack=packs[c]) for c in names], layers=layers,
                kicks=[q for p, v in sorted(tr.kicks) for q in (int(p % tr.n), int(round(v * 100)))], release=N(tr.release),
                pulses=[q for p in sorted(pul) for q in (int(p), int(round(pul[p] * 100)))], sections=[list(x) for x in tr.sections], ceiling=round(db(tr.meta.get('ceil', -2.3)), 5))


def put(name, data):
    with open(f'{OUT}/{name}', 'w') as h:
        json.dump(data, h, separators=(',', ':'))
    os.replace(f'{OUT}/{name}', f'{DEST}/{name}')


def build_music(index, which):
    kit_done = False
    for name in which:
        tr = make(name)
        tr.balance()
        report(tr, True)
        for k in STEMS:
            wav(f'{OUT}/{name}.{k}.wav', tr.stems[k])
        wav(f'{OUT}/{name}.wav', tr.full)
        used = {e[0] for L in tr.layers for e in L.ev}
        shared = getattr(tr, 'shared', set())
        packs, scale, groups = {}, {}, {}
        for c, d in tr.clips.items():
            if c not in used and c not in shared:
                continue
            k = CEIL / np.abs(d['x']).max()
            scale[c] = k
            p = ('kit' if d['x'].ndim == 2 else 'kit.m') if c in shared else f'{name}.{kind(d)}'
            packs[c] = p
            groups.setdefault(p, []).append((c, d['x'] * k))
        for p, clips in groups.items():
            if p.startswith('kit'):
                if kit_done:
                    continue
                index['packs'][p] = encode(p, clips, 72 if p == 'kit' else 56)
            else:
                index['packs'][p] = encode(p, clips, (MRATE if name in ('title', 'lantern') else MRATE_LATER)[p[-1]])
        kit_done = True
        f = f'{name}.score.json'
        put(f, score(tr, packs, scale))
        index['scores'][name] = f


def main(argv):
    t0 = time.time()
    path = f'{DEST}/index.json'
    index = json.load(open(path)) if os.path.exists(path) else dict(v=1, rate=SR, packs={}, levels={}, scores={}, loops=[])
    what = argv or ['sfx', *TRACKS]
    only = [w for w in what if w in {d['pack'] for d in REG.values()}]
    if 'sfx' in what or only:
        build_sfx(index, only)
    tracks = [t for t in TRACKS if t in what]
    if tracks:
        build_music(index, tracks)
    for lv, ps in LEVELS.items():
        out = []
        for p in ps:
            out += [q for q in index['packs'] if q == p or (p in TRACKS and q.startswith(p + '.')) or (p == 'kit' and q == 'kit.m')]
        index['levels'][lv] = out
    put('index.json', index)
    size = lambda ps: sum(index['packs'][p]['bytes'] for p in ps)  # noqa: E731
    tot = sum(os.path.getsize(f'{DEST}/{f}') for f in os.listdir(DEST))
    first = size(set(index['levels'].get('title', [])) | set(index['levels'].get('lantern', []))) + sum(os.path.getsize(f'{DEST}/{f}') for f in ('index.json', 'title.score.json', 'lantern.score.json') if os.path.exists(f'{DEST}/{f}'))
    print(f'total {tot / 1024:.0f} kB, first play {first / 1024:.0f} kB, ' + ', '.join(f'{k} {size(v) / 1024:.0f}' for k, v in index['levels'].items()) + f'  ({time.time() - t0:.0f} s)')


if __name__ == '__main__':
    main(sys.argv[1:])
