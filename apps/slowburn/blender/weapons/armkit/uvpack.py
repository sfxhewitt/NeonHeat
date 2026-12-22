"""Packs the master islands of many models into one square atlas, keeping relative texel density.
Bitmask first-fit packer (native.c): big islands first, small ones drop into the gaps. Cached on the geometry."""
import hashlib
import os
import pickle
import numpy as np
from . import native

CACHE = f'{native.SCRATCH}/cache'


def pack(builds, size, margin_px=4, key='atlas', cell=2):
    """builds: Model.build() dicts. Adds build['uv'] (nt,3,2) in 0..1, v up. Returns (uv per metre at density 1, fill)."""
    h = hashlib.sha1()
    for b in builds:
        for k in ('U', 'isl', 'slave', 'dens'):
            h.update(np.ascontiguousarray(np.round(b[k].astype(float), 7)).tobytes())
    h.update(f'{size} {margin_px} {cell} v7'.encode())
    path = f'{CACHE}/{key}_{h.hexdigest()[:16]}.pkl'
    if os.path.exists(path):
        res = pickle.load(open(path, 'rb'))
    else:
        res = _run(builds, size, margin_px, cell, f'{CACHE}/{key}_{size}_{cell}.last')
        os.makedirs(CACHE, exist_ok=True); pickle.dump(res, open(path, 'wb'))
    aff, scale, fill = res
    for b, A in zip(builds, aff):
        a = A[b['isl']]
        b['uv'] = np.einsum('nij,nkj->nki', a[:, :, :2], b['U']) + a[:, None, :, 2]
    print(f'atlas {key}: {sum(len(b["dens"]) for b in builds)} islands, fill {fill:.2f}, {scale * size:.0f} px/m at density 1')
    return scale, fill


def _run(builds, size, margin_px, cell, memo):
    isl = []                                             # triangles per island, metres x density
    for b in builds:
        U = b['U'] * b['dens'][b['isl']][:, None, None]
        m = ~b['slave']; order = np.argsort(b['isl'][m], kind='stable'); ids = b['isl'][m][order]; UU = U[m][order]
        st = np.searchsorted(ids, np.arange(len(b['dens']) + 1))
        isl += [UU[st[i]:st[i + 1]] if st[i + 1] > st[i] else np.zeros((1, 3, 2)) for i in range(len(b['dens']))]     # islands of slivers only: a dot
    lo = np.array([t.reshape(-1, 2).min(0) for t in isl]); hi = np.array([t.reshape(-1, 2).max(0) for t in isl]); ext = hi - lo
    ar = sum(float(np.abs((t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 1] - t[:, 0, 1]) - (t[:, 1, 1] - t[:, 0, 1]) * (t[:, 2, 0] - t[:, 0, 0])).sum()) / 2 for t in isl)
    G = size // cell
    def attempt(s):                                      # s: pixels per metre
        masks = []
        for t, l, e in zip(isl, lo, ext):
            w = int(np.ceil(e[0] * s / cell + margin_px / cell)) + 1; h = int(np.ceil(e[1] * s / cell + margin_px / cell)) + 1
            masks.append(native.trimask((t - l) * s / cell + margin_px / cell / 2, w, h, margin_px / cell / 2 - 0.35))
        order = sorted(range(len(isl)), key=lambda i: (-max(masks[i].shape), -masks[i].size))
        n, out = native.packmasks([masks[i] for i in order], G)
        return n == len(order), order, out, masks
    # start from the fill reached last time: most edits then need two or three attempts instead of ten
    last = float(open(memo).read()) if os.path.exists(memo) else 0.0; s = np.sqrt((last * 1.02 if last else 0.86) * size * size / ar); best = None; bad = None
    for _ in range(40):
        ok, order, out, masks = attempt(s)
        if ok:
            best = (s, order, out, masks)
            if bad and bad / s < 1.012 or last and s / np.sqrt(last * size * size / ar) > .985:
                break
            s = s * 1.03 if not bad else np.sqrt(s * bad)
        else:
            bad = s
            if best and s / best[0] < 1.012:
                break
            s = s * (0.985 if last else 0.965) if not best else np.sqrt(s * best[0])
    s, order, out, masks = best
    A = np.zeros((len(isl), 2, 3))
    for k, i in enumerate(order):
        x, y, r = out[k]; h, w = masks[i].shape; o = margin_px / cell / 2
        # grid coords inside the mask: g = (p - lo) * s / cell + o
        if r == 0:
            L = np.array([[1.0, 0], [0, 1.0]]); t = np.array([x + o, y + o])
        else:                                            # mask rotated: new x = old y, new y = w - old x
            L = np.array([[0, 1.0], [-1.0, 0]]); t = np.array([x + o, y + w - o])
        A[i, :, :2] = L * s / cell / G; A[i, :, 2] = (t - L @ lo[i] * s / cell) / G
    res = []; o = 0
    for b in builds:
        n = len(b['dens']); a = A[o:o + n].copy(); a[:, :, :2] *= b['dens'][:, None, None]; res.append(a); o += n
    open(memo, 'w').write(f'{ar * s * s / size / size:.4f}'); return res, float(s / size), float(ar * s * s / size / size)
