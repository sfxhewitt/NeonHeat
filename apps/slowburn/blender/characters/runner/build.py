"""Build the Runner: public/assets/characters/runner.glb, runner.json and three 2048 maps.

    python3 blender/characters/runner/build.py [--size 2048] [--draft] [--sims] [--fresh-ao]

--sims reruns the cloth (otherwise the cached simulations in /tmp/nh/runner/cache are used, and made when missing).
--draft writes to /tmp/nh/runner/out instead of public/. A full run is about four minutes of CPU: use tools/heavy.sh."""
import argparse
import gc
import hashlib
import os
import pickle
import shutil
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import numpy as np                                                             # noqa: E402
from PIL import Image                                                         # noqa: E402
from scipy.spatial import cKDTree                                             # noqa: E402

from common import mesh as M                                                  # noqa: E402
from common.model import Model, model_ao                                      # noqa: E402
from common.paint import Canvas, Sheet, save_avif, save_webp                                    # noqa: E402
from common.rig import CHARS, Clips                                           # noqa: E402
from runner import assemble as A, body as bd, coat as ct, coat_cage as cc, hood as hd, limbs, lines as LN, paint as PT, tails as tl   # noqa: E402
from runner.zones import Z                                                    # noqa: E402

CACHE = ct.CACHE
OUT = '/tmp/nh/runner/out'


def geometry(rig, parts):
    """Curves and anchors the painter draws with."""
    by = {p.name: p for p in parts}
    c = ct.simulate()
    g = dict(coat=LN.coat_lines(c), tails=LN.tail_lines(tl.simulate()), hood=LN.hood_lines(hd.simulate()))
    f = by['flap'].Q.reshape(-1, 6, 3)
    t = .56
    g['flap'] = dict(light=M.catmull(f[:, 3] * (1 - t) + f[:, 4] * t, 90), left=M.catmull(f[:, 4], 90), right=M.catmull(f[:, 1], 90),
                     snaps=[M.catmull(f[:, 2] * .8 + f[:, 3] * .2, 101)[k] for k in (6, 34, 62, 88)])
    R = np.array(c['rings']['l'])
    V = c['V']
    st = np.array([ct.arm_s(V[r], 'l')[1].mean() for r in R])

    def arm(s, k):
        k0, q = int(k) % 16, k % 1
        col = V[R[:, k0]] * (1 - q) + V[R[:, (k0 + 1) % 16]] * q
        return np.array([np.interp(s, st, col[:, i]) for i in range(3)])
    o = arm(.235, 7.4)
    up = arm(.205, 7.4) - arm(.265, 7.4)
    ax = np.array([np.interp(.235, ct.ARMS['l'][1], ct.ARMS['l'][0][:, i]) for i in range(3)])
    n = o - ax
    g['sleeve_mark'] = (o, np.cross(up, n), up, .080, True)
    L = tl.simulate()['low']

    def blade(key, u, w):
        P = L[key]['V'].reshape(tl.BLADES[key]['nu'] + 1, -1, 3)
        i, j = u * (P.shape[0] - 1), w * (P.shape[1] - 1)
        a, b = int(i), int(j)
        x, y = i - a, j - b
        q = lambda s, r: P[min(a + s, P.shape[0] - 1), min(b + r, P.shape[1] - 1)]
        return (q(0, 0) * (1 - x) + q(1, 0) * x) * (1 - y) + (q(0, 1) * (1 - x) + q(1, 1) * x) * y

    def panel(key, u, w, inside):
        """anchor, reading direction and up of a print on a sail, seen from outside or from the lining side"""
        o = blade(key, u, w)
        up = blade(key, u, max(w - .1, 0)) - blade(key, u, min(w + .1, 1))
        r = blade(key, u - .12, w) - blade(key, u + .12, w)
        n = np.cross(r, up)
        if (np.dot(n, o * np.array([1, 0, 1])) > 0) == inside:
            r = -r
        return o, r, up
    g['tail_mark'] = (*panel('backl', .40, .60, False), .092, False)
    g['care'] = (*panel('sidel', .45, .20, True), .050)
    g['tag'] = by['tag'].frame
    g['yoke_edge'] = by['yoke'].edge
    g['led'] = by['strapkit'].led
    g['hem'] = by['peplum'].hem

    def strap_shadow(c_):
        o = []
        for q in 'lr':
            d, _ = c_.line(c_.on('coat') & (c_.tag['arm'] == 0), ct.HARNESS[q], .05)
            o.append(M.smoothstep(.040, .022, d).astype(np.float32))
        return o
    g['strap_shadow'] = strap_shadow
    return g


def sculpt_detail(cv, rig, parts, geo, pose):
    """Hands: normals and glove regions come from the dense sculpt, by closest point."""
    geo['hand_label'] = np.full(cv.n, -1, np.int16)
    if not cv.on('hand_l').any():
        return
    p = next(q for q in parts if q.name == 'hand_l')
    s = p.src
    W0 = bd.H[bd.B['hand_l']]
    t = M.smoothstep(-.050, .004, s['V'][:, 0] - W0[0])
    W = np.zeros((len(t), len(rig)))
    W[:, rig.index['hand_l']], W[:, rig.index['farm_l']] = t, 1 - t
    V = rig.skin(s['V'], W, *pose)
    N = rig.skin_dirs(s['N'], W, *pose)
    sel = np.nonzero(cv.on('hand_l'))[0]
    X, Nl = cv.P[sel], cv.Nl[sel]
    d, i = cKDTree(V).query(X, k=8)
    w = np.exp(-(d / .0011) ** 2) + 1e-6 / (d + 1e-5)
    w = w * np.clip(np.einsum('nkj,nj->nk', N[i], Nl) + .15, 1e-4, None)
    n = np.einsum('nk,nkj->nj', w, N[i])
    cv.N[sel] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    lab = np.full(cv.n, -1, np.int16)
    lab[sel] = s['lab'][i[np.arange(len(sel)), w.argmax(1)]]
    geo['hand_label'] = lab


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--size', type=int, default=2048)
    a.add_argument('--draft', action='store_true')
    a.add_argument('--sims', action='store_true')
    a.add_argument('--out', default=OUT, help='where drafts and the uncompressed maps go')
    a.add_argument('--fresh-ao', action='store_true')
    a.add_argument('--no-ao', action='store_true')
    a.add_argument('--repack', action='store_true', help='maps already in --out are final: only export the mesh, encode and publish')
    a.add_argument('--keep-ao', action='store_true', help='reuse the last occlusion bake after small changes')
    a.add_argument('--quality', type=int, nargs=2, default=(80, 82), help='AVIF quality of albedo and normals')
    o = a.parse_args()
    t0 = time.time()
    say = lambda *x: print(f'[{time.time() - t0:6.1f}s]', *x, flush=True)
    if o.sims:
        for f in (ct.simulate, tl.simulate, hd.simulate, limbs.trousers_sim):
            f(fresh=True)
        say('cloth done')
    rig, parts = A.parts()
    pose = rig.fk(*bd.design_pose())
    m = Model(rig, parts, pose)
    for p in parts:
        if p.zone.min() == Z.LINING or (p.name.startswith(('tail', 'peplum', 'hood'))):
            p.zone_density = {Z.LINING: .40}
    ppm, fill = m.unwrap(o.size, margin=5)
    say(f'packed: {ppm:.0f} px per metre, {fill * 100:.0f}% used')
    m.finish()
    say(f'{len(m.T)} triangles, {len(m.P)} vertices, tangent splits {m.tangent_split * 100:.2f}%')
    if o.repack:
        return publish(o, m, *(np.asarray(Image.open(f'{o.out}/runner_{n}.png')) for n in ('albedo', 'nrm', 'mask')), say)
    d = m.dense()
    key = hashlib.md5(np.round(d['V'], 5).tobytes() + np.round(d['W'], 3).tobytes()).hexdigest()[:12]
    fn = f'{CACHE}/ao.npz'
    if os.path.exists(f'{CACHE}/ao_{key}.npy'):
        np.savez(fn, key=key, V=d['V'], ao=np.load(f'{CACHE}/ao_{key}.npy'))
        os.remove(f'{CACHE}/ao_{key}.npy')
    old = np.load(fn) if os.path.exists(fn) else None
    if o.no_ao:
        d['ao'] = np.ones(len(d['V']))
    elif old is not None and str(old['key']) == key and not o.fresh_ao:
        d['ao'] = old['ao']
    elif old is not None and o.keep_ao:
        # small changes: carry the last bake over to the new surface
        dd, i = cKDTree(old['V']).query(d['V'], k=4)
        w = 1 / (dd + 5e-4) ** 2
        d['ao'] = np.sum(old['ao'][i] * w, 1) / w.sum(1)
        say('occlusion carried over from the last bake')
    else:
        rest = rig.fk(*bd.CORE.rest())
        run = rig.fk(*Clips().pose('Jog_Fwd_Loop', u=.25))
        d['ao'] = model_ao(m, [(m.wp, m.wq, .5), (*rest, .2), (*run, .3)], 24, .34)
        np.savez(fn, key=key, V=d['V'], ao=d['ao'])
    say('occlusion', np.percentile(d['ao'], [5, 50, 95]).round(2))
    geo = geometry(rig, parts)
    sheet = Sheet(o.size)
    names = [p.name for p in parts if not p.share]
    first = [n for n in names if n in ('coat', 'yoke', 'collar', 'flap', 'waist') or n.startswith('cuff')]
    second = [n for n in names if n.startswith(('tail', 'peplum', 'hood', 'peak', 'visor', 'gaiter'))]
    groups = [first, second, [n for n in names if n not in first and n not in second]]
    seen = 0
    for g in groups:
        cv = Canvas(m, d, o.size, keep=('gx', 'gy', 'u', 'v', 'edge', 'arm'), only=set(g))
        seen += cv.n
        sculpt_detail(cv, rig, parts, geo, pose)
        PT.paint(cv, geo)
        sheet.add(cv)
        del cv
        gc.collect()
        say(f'painted {len(g)} parts')
    del d
    say(f'{seen / 1e6:.2f} M texels painted')
    al, nr, mk = sheet.maps()
    del sheet
    publish(o, m, al, nr, mk, say)


def publish(o, m, al, nr, mk, say):
    tmp = o.out
    out = tmp if o.draft else CHARS
    os.makedirs(out, exist_ok=True)
    os.makedirs(tmp, exist_ok=True)
    for n, im in (('albedo', al), ('nrm', nr), ('mask', mk)):
        Image.fromarray(im).save(f'{tmp}/runner_{n}.png', compress_level=1)
    size = 0
    if o.draft:
        size = m.export(f'{tmp}/runner.glb')
    else:
        # encode beside the drafts, then swap the whole set in at once: other people are always looking at these files
        stage = f'{tmp}/ship'
        os.makedirs(stage, exist_ok=True)
        for n, im, q in zip(('albedo', 'nrm'), (al, nr), o.quality):
            b = save_avif(f'{stage}/runner_{n}.avif', im, q, 6)
            size += b
            say(f'runner_{n}.avif {b / 1024:.0f} KB')
        mk = mk.copy()
        mk[..., 2] = np.clip((mk[..., 2].astype(int) + 4) // 8 * 8, 0, 255)      # five bits of occlusion are plenty
        b = save_webp(f'{stage}/runner_mask.webp', mk)
        size += b
        say(f'runner_mask.webp {b / 1024:.0f} KB')
        size += m.export(f'{stage}/runner.glb', {'textures': {'mask': 'runner_mask.webp'}})
        for f in sorted(os.listdir(stage), key=lambda f: f.endswith('.json')):
            shutil.copy(f'{stage}/{f}', f'{out}/.{f}.new')
        for f in sorted(os.listdir(stage), key=lambda f: f.endswith('.json')):
            os.replace(f'{out}/.{f}.new', f'{out}/{f}')
        m.export(f'{tmp}/runner.glb')
    import resource
    say(f'total {size / 1e6:.2f} MB -> {out}; peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.1f} GB, CPU {time.process_time():.0f} s')


if __name__ == '__main__':
    main()
