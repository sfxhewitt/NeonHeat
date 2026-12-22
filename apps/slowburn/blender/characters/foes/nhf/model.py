"""A character: parts -> packed UVs -> baked texel maps -> painted textures -> GLB + JSON. All in runtime axes."""
import json, os, struct, time
import numpy as np
from PIL import Image
from . import fast, geo, rig

PAD = 2.2  # texels of padding round an island, at the final texture size
srgb8 = lambda c: (np.where(c < .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055).clip(0, 1) * 255 + .5).astype(np.uint8)


def corner_normals(V, F, angle):
    _, w = np.unique(np.round(V, 5), axis=0, return_inverse=True); w = w.ravel(); fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); A = np.linalg.norm(fn, axis=1); fu = fn / np.maximum(A, 1e-15)[:, None]
    c = w[F].ravel(); f = np.repeat(np.arange(len(F)), 3); o = np.argsort(c, kind='stable'); cs = c[o]; st = np.r_[True, cs[1:] != cs[:-1]]; g = np.cumsum(st) - 1; s0 = np.where(st)[0]; k = np.diff(np.r_[s0, len(cs)])[g]
    i = np.repeat(np.arange(len(cs)), k); j = np.arange(len(i)) - np.repeat(np.cumsum(k) - k, k) + np.repeat(s0[g], k); a, b = f[o[i]], f[o[j]]; ok = (fu[a] * fu[b]).sum(1) > np.cos(np.radians(angle)) - 1e-6 if angle < 179 else np.ones(len(a), bool)
    N = np.zeros((len(c), 3)); np.add.at(N, o[i[ok]], fu[b[ok]] * A[b[ok], None]); l = np.linalg.norm(N, axis=1, keepdims=True); N = np.where(l > 1e-12, N / np.maximum(l, 1e-12), fu[f]); return N.reshape(-1, 3, 3)


def components(F, n):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]]]); return connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), False)[1]


class Ctx:
    """What a painter sees: arrays over the texels of one part. Set rgb, rough, metal, emis, h (metres)."""

    def __init__(s, n): s.n_ = n; s.rgb = np.full((n, 3), .1); s.rough = np.full(n, .5); s.metal = np.zeros(n); s.emis = np.zeros(n); s.h = np.zeros(n); s.wet = np.ones(n)
    def n(s, freq, octv=4, seed=0, mode=0, gain=.5): return fast.noise(s.P, freq, octv, seed + s.seed, gain=gain, mode=mode)
    def w(s, freq, seed=0): return fast.worley(s.P, freq, seed + s.seed)
    def wear(s, w=.004):
        """0..1 mask of exposed convex edges about w metres wide."""
        if s.lap is not None: return np.clip(s.lap * 9 * (w / .004) ** .5 - .25, 0, 1)
        return np.exp(-(s.ed / w) ** 2) if s.ed is not None else np.zeros(s.n_)
    def cav(s): return np.clip(-s.lap * 9 - .15, 0, 1) if s.lap is not None else np.zeros(s.n_)


class Model:
    def __init__(s, name, tex=1024, extra=None, chains=None): s.name, s.tex, s.parts, s.extra, s.chains, s.post, s.anchor, s.tints = name, tex, [], extra or [], chains or [], None, {}, [(1, 1, 1)] * 4
    def add(s, *ps):
        for p in ps: s.parts += p if isinstance(p, list) else [p]
        return ps[0]
    def both(s, *ps, unique=False):
        for p in ps: s.parts += [p, p.mirror(unique=unique)]
        return ps[0]
    def sym(s, p):
        """Half-built symmetric solid: add the half and its mirror."""
        s.parts += [p, p.mirror()] if p.info.get('half') else [p]; return p
    def tris(s): return sum(len(p.F) for p in s.parts)
    def kits(s): return {k: sum(len(p.F) for p in s.parts if p.kit in (0, k)) for k in range(5)}

    # -------------------------------------------------------------- geometry
    def finish(s, pack=True, verbose=True):
        t = time.time(); idx = {id(p): i for i, p in enumerate(s.parts)}; P, N, UV, LU, W, K, F, FP, SK, Q = ([] for _ in range(10)); base = 0
        for p in s.parts:  # no slivers: a face without area has no normal
            a = np.linalg.norm(np.cross(p.V[p.F[:, 1]] - p.V[p.F[:, 0]], p.V[p.F[:, 2]] - p.V[p.F[:, 0]]), axis=1); k = a > 2e-9
            if not k.all(): p.F, p.skip = p.F[k], p.skip[k]
        NC = {}
        for p in s.parts:  # a part and its mirror image are shaded as one surface, so centre seams vanish
            if p.src is not None and (abs(p.V[:, 0]) < 2e-4).any(): q = p.src; n = corner_normals(np.r_[q.V, p.V], np.r_[q.F, p.F + len(q.V)], p.angle); NC[id(q)], NC[id(p)] = n[:len(q.F)], n[len(q.F):]
        for i, p in enumerate(s.parts):
            cn = NC.get(id(p)); cn = (corner_normals(p.V, p.F, p.angle) if cn is None else cn).reshape(-1, 3); key = np.c_[p.F.ravel(), np.round(cn * 200).astype(int)]; u, ix, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); v = u[:, 0]; W_ = p.W[v]
            if W_.shape[1] < 22 + len(s.extra): W_ = np.c_[W_, np.zeros((len(v), 22 + len(s.extra) - W_.shape[1]))]
            P.append(p.V[v]); N.append(cn[ix]); LU.append(p.UV[v]); W.append(W_); K.append(np.full(len(v), p.kit, float)); F.append(inv.reshape(-1, 3) + base); FP.append(np.full(len(p.F), i)); SK.append(p.skip | (p.src is not None)); q = p.q[v] if p.q is not None else np.zeros((len(v), 1)); Q.append(np.c_[q, np.zeros((len(v), 4 - q.shape[1]))]); base += len(v)
        s.P, s.N, s.LU, s.W, s.K, s.F, s.FP, s.SK, s.Q = (np.concatenate(x) for x in (P, N, LU, W, K, F, FP, SK, Q)); s.vp = np.concatenate([np.full(len(x), i) for i, x in enumerate(P)]); l = np.linalg.norm(s.N, axis=1); s.N[l < .5] = [0, 1.0, 0]; s.N /= np.linalg.norm(s.N, axis=1, keepdims=True)
        o = np.argsort(-s.W, 1)[:, :4]; w = np.take_along_axis(s.W, o, 1); w[w < .02] = 0; w /= w.sum(1, keepdims=True); o[w == 0] = 0; s.J4, s.W4 = o, w
        if pack: s._pack(idx, verbose)
        if verbose: print(f'{s.name}: {len(s.F)} tris {len(s.P)} verts, kits {s.kits()}, {time.time() - t:.1f}s', flush=True)
        return s

    def _pack(s, idx, verbose):
        comp = components(s.F, len(s.P)); fc = comp[s.F[:, 0]]; own = np.array([p.src is None for p in s.parts]); isl = []; T = s.tex
        for c in np.unique(fc):
            f = np.where(fc == c)[0]; p = s.parts[s.FP[f[0]]]
            if not own[s.FP[f[0]]]: continue
            v = np.unique(s.F[f]); q = s.LU[v] * p.dens; R = np.eye(2)
            if p.info.get('sdf') is not None and len(v) > 2:
                best = 1e9
                for a in np.radians(np.arange(0, 90, 6)): r = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]); e = np.ptp(q @ r.T, 0); best, R = (e[0] * e[1], r) if e[0] * e[1] < best else (best, R)
            q = q @ R.T; lo = q.min(0); tri = s.F[f]; m = np.zeros(len(s.P), int); m[v] = np.arange(len(v)); a = q[m[tri]]; ar = abs(np.cross(np.c_[a[:, 1] - a[:, 0], np.zeros(len(a))], np.c_[a[:, 2] - a[:, 0], np.zeros(len(a))])[:, 2]).sum() / 2; isl.append(dict(v=v, q=q - lo, f=m[tri], area=ar, ext=np.ptp(q, 0), part=s.FP[f[0]]))
        isl.sort(key=lambda d: -max(d['ext'])); tot = sum(d['area'] for d in isl); G = 256 if T <= 512 else 512; k = np.sqrt(.93 / tot); pad = PAD * G / T
        from scipy.ndimage import binary_dilation
        while True:
            bm, grp = [], []
            for i, d in enumerate(isl):
                q = d['q'] * k * G + pad + .5; w, h = np.ceil(q.max(0) + pad + .5).astype(int); ss = 2; id_, _ = fast.uvraster(q / [w, h], d['f'], w * ss, h * ss); b = (id_ >= 0).reshape(h, ss, w, ss).any((1, 3)); e = np.zeros((h, w), bool)
                for a, c in ((0, 1), (1, 2), (2, 0)):
                    A, B = q[d['f'][:, a]], q[d['f'][:, c]]; n = int(np.ceil(abs(A - B).max())) + 1
                    for t in np.linspace(0, 1, n): x = (A + (B - A) * t).astype(int); e[x[:, 1].clip(0, h - 1), x[:, 0].clip(0, w - 1)] = True
                b |= e; r = int(np.ceil(pad)); yy, xx = np.mgrid[-r:r + 1, -r:r + 1]; b = binary_dilation(b, xx * xx + yy * yy <= pad * pad + .5)
                for z in range(4): bm.append(np.rot90(b, z)); grp.append(i)
            ok, ox, oy = fast.pack(G, G, bm, grp)
            if ok: break
            k *= .975
        s.UV = np.zeros((len(s.P), 2)); s.isl = np.full(len(s.P), -1); cover = 0
        for i, d in enumerate(isl):
            for z in range(4):
                j = 4 * i + z
                if ox[j] < 0: continue
                h, w = bm[4 * i].shape; q = d['q'] * k * G + pad + .5; x, y = q[:, 0], q[:, 1]
                if z == 1: x, y = y, w - x
                elif z == 2: x, y = w - x, h - y
                elif z == 3: x, y = h - y, x
                s.UV[d['v']] = np.stack([x + ox[j], y + oy[j]], 1) / G; s.isl[d['v']] = i; cover += d['area'] * k * k
        for i, p in enumerate(s.parts):
            if p.src is not None: # identical topology: same dedup order may differ, so match by local uv and position
                j = idx[id(p.src)]; a, b = np.where(s.vp == i)[0], np.where(s.vp == j)[0]; from scipy.spatial import cKDTree; m = [-1, 1, 1] if True else 1; ka = np.c_[s.P[a] * m, s.LU[a], s.N[a] * m * .01]; kb = np.c_[s.P[b], s.LU[b], s.N[b] * .01]
                if p.info.get('moved'): ka, kb = np.c_[s.LU[a], p.q[:0].sum() * 0 + np.zeros(len(a))], np.c_[s.LU[b], np.zeros(len(b))]
                s.UV[a] = s.UV[b[cKDTree(kb).query(ka)[1]]]
        s.mpt = 1 / (k * T); s.cover = cover
        if verbose: print(f'  pack: {len(isl)} islands, cover {cover:.2f}, {s.mpt * 1000:.2f} mm/texel at density 1')

    # -------------------------------------------------------------- texel bake
    def bake(s, T=None, ao_rays=40, ao=True):
        t = time.time(); T = T or s.tex; s.T = T; ok = ~s.SK; tid, bc = fast.uvraster(s.UV, s.F[ok], T); fi = np.where(ok)[0]; px = np.where(tid >= 0)[0]; f = fi[tid[px]]; u, v = bc[px].T; b = np.stack([1 - u - v, u, v], 1); I = s.F[f]; lerp = lambda A: (A[I] * b[..., None]).sum(1)
        s.px = px; s.tf = f; s.tp = s.FP[f]; s.tP = lerp(s.P); n = lerp(s.N); s.tN = n / np.linalg.norm(n, axis=1, keepdims=True); s.tLU = lerp(s.LU); s.tQ = lerp(s.Q); s.tI = s.isl[I[:, 0]]
        e1, e2 = s.P[s.F[:, 1]] - s.P[s.F[:, 0]], s.P[s.F[:, 2]] - s.P[s.F[:, 0]]; d1, d2 = s.UV[s.F[:, 1]] - s.UV[s.F[:, 0]], s.UV[s.F[:, 2]] - s.UV[s.F[:, 0]]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(abs(det) < 1e-14, 1e-14, det)
        Tf = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det[:, None]; Bf = -(e2 * d1[:, :1] - e1 * d2[:, :1]) / det[:, None]; A3 = np.linalg.norm(np.cross(e1, e2), axis=1); s.fmpt = np.sqrt(A3 / np.maximum(abs(det), 1e-14)) / T
        nz = lambda x: x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12); VT, VB = s._tangents(ok)
        tT = lerp(VT); tT = nz(tT - s.tN * (tT * s.tN).sum(1, keepdims=True)); tB = lerp(VB); sg = np.sign((np.cross(s.tN, tT) * tB).sum(1)); tB = np.cross(s.tN, tT) * np.where(sg == 0, 1, sg)[:, None]; s.tT, s.tB = tT, tB
        # true normals and edge measures per part
        s.tG = s.tN.copy(); s.ctx = {}
        for i in np.unique(s.tp):
            p = s.parts[i]; m = np.where(s.tp == i)[0]; c = Ctx(len(m)); c.P, c.N0, c.u, c.v, c.q, c.m, c.part, c.seed, c.mpt = s.tP[m], s.tN[m], s.tLU[m, 0], s.tLU[m, 1], s.tQ[m], m, p, p.seed, s.fmpt[s.tf[m]]; c.lap = c.ed = None; c.flip = bool(p.info.get('flip'))
            if c.flip: c.P = c.P * [-1, 1, 1]; c.N0 = c.N0 * [-1, 1, 1]
            if p.nrm is not None: g = p.nrm(c); bad = (g * c.N0).sum(1) < .15; g[bad] = c.N0[bad]; s.tG[m] = g * [-1, 1, 1] if c.flip else g
            c.N = s.tG[m] * [-1, 1, 1] if c.flip else s.tG[m]
            if p.edge is not None:
                e = p.edge(c)
                if p.info.get('lap'): c.lap = e
                else: c.ed = np.maximum(-e, 0)
            s.ctx[i] = c
        s.tA = np.ones(len(px))
        if ao: s.tA = s._ao(ao_rays)
        for i, c in s.ctx.items(): c.ao = s.tA[c.m]
        print(f'  bake {T}: {len(px)} texels, {time.time() - t:.1f}s', flush=True); return s

    def _tangents(s, faces=None):
        """Per-vertex sums of the U and image-up directions of the given faces (area weighted)."""
        F = s.F if faces is None else s.F[faces]; e1, e2 = s.P[F[:, 1]] - s.P[F[:, 0]], s.P[F[:, 2]] - s.P[F[:, 0]]; d1, d2 = s.UV[F[:, 1]] - s.UV[F[:, 0]], s.UV[F[:, 2]] - s.UV[F[:, 0]]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(abs(det) < 1e-14, 1e-14, det); T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det[:, None]; B = -(e2 * d1[:, :1] - e1 * d2[:, :1]) / det[:, None]; A = np.linalg.norm(np.cross(e1, e2), axis=1)[:, None]; n = lambda x: x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12); VT = np.zeros_like(s.P); VB = np.zeros_like(s.P)
        for k in range(3): np.add.at(VT, F[:, k], n(T) * A); np.add.at(VB, F[:, k], n(B) * A)
        return VT, VB

    def tangents(s):
        """glTF TANGENT: xyz along +U, w so that cross(N, T) * w points up the image (normal maps are +Y up)."""
        VT, VB = s._tangents(); T = VT - s.N * (VT * s.N).sum(1, keepdims=True); l = np.linalg.norm(T, axis=1, keepdims=True); alt = np.cross(s.N, [.577, .577, .577]); T = np.where(l > 1e-12, T / np.maximum(l, 1e-12), alt / np.linalg.norm(alt, axis=1, keepdims=True)); w = np.sign((np.cross(s.N, T) * VB).sum(1)); return np.c_[T, np.where(w == 0, 1, w)]

    def _ao(s, rays, maxd=.28):
        T = s.T; x, y = s.px % T, s.px // T; st = max(1, round(T / 512)); pick = (x % st == 0) & (y % st == 0); a = np.ones(len(s.px)); kit = np.array([p.kit for p in s.parts]); tk = kit[s.tp]
        for k in np.unique(tk):
            occ = np.isin(kit[s.FP], [0, k]) & np.array([not p.info.get('noao') for p in s.parts])[s.FP]; bv = fast.Bvh(s.P, s.F[occ]); m = np.where((tk == k) & pick)[0]; a[m] = bv.ao(s.tP[m] + s.tN[m] * .0025, s.tG[m], rays, maxd, .0005, .6)
        if st > 1:
            G = np.full((T // st + 2, T // st + 2), np.nan); I = np.full(G.shape, -1); m = np.where(pick)[0]; G[y[m] // st, x[m] // st] = a[m]; I[y[m] // st, x[m] // st] = s.tI[m]; num = np.zeros(len(a)); den = np.zeros(len(a)); X, Y = x // st, y // st; fx, fy = x / st - X, y / st - Y
            for dy in (-1, 0, 1, 2):
                for dx in (-1, 0, 1, 2):
                    yy, xx = (Y + dy).clip(0, G.shape[0] - 1), (X + dx).clip(0, G.shape[1] - 1); g = G[yy, xx]; w = np.exp(-((fx - dx) ** 2 + (fy - dy) ** 2) * 1.1) * ((I[yy, xx] == s.tI) & ~np.isnan(g)); num += w * np.nan_to_num(g); den += w
            a = np.where(den > 1e-6, num / np.maximum(den, 1e-6), np.where(pick, a, .8))
        return a

    # -------------------------------------------------------------- paint
    def paint(s, scale_h=1.0):
        t = time.time(); n = len(s.px); T = s.T; R = np.zeros((n, 3)); ro, me, em, H = (np.zeros(n) for _ in range(4))
        for i, c in s.ctx.items():
            p = c.part; c.rgb = np.full((c.n_, 3), .1); c.rough = np.full(c.n_, .5); c.metal = np.zeros(c.n_); c.emis = np.zeros(c.n_); c.h = np.zeros(c.n_); c.wet = np.ones(c.n_)
            for f in (p.paint if isinstance(p.paint, (list, tuple)) else [p.paint] if p.paint else []): f(c)
            if s.post: s.post(c)
            R[c.m], ro[c.m], me[c.m], em[c.m], H[c.m] = c.rgb, c.rough, c.metal, c.emis, c.h
        mask = np.zeros(T * T, bool); mask[s.px] = True; ix = fast.dilate_index(mask.reshape(T, T), 24); full = np.where(ix >= 0, ix, 0); lut = np.zeros(T * T, np.int64); lut[s.px] = np.arange(n)
        Hi = np.zeros(T * T); Hi[s.px] = H; Hi = np.where(ix >= 0, Hi[full], 0).reshape(T, T); gx = np.zeros_like(Hi); gy = np.zeros_like(Hi); gx[:, 1:-1] = (Hi[:, 2:] - Hi[:, :-2]) / 2; gy[1:-1] = (Hi[2:] - Hi[:-2]) / 2; mp = s.fmpt[s.tf]; dx, dy = -gx.ravel()[s.px] / mp * scale_h, gy.ravel()[s.px] / mp * scale_h; l = np.sqrt(dx * dx + dy * dy); k = np.where(l > 1.6, 1.6 / np.maximum(l, 1e-9), 1); dx *= k; dy *= k
        bx, by, bz = (s.tG * s.tT).sum(1), (s.tG * s.tB).sum(1), np.maximum((s.tG * s.tN).sum(1), .12); nx, ny, nz = bx + dx * bz, by + dy * bz, bz; l = np.sqrt(nx * nx + ny * ny + nz * nz); s.nt = np.stack([nx / l, ny / l, nz / l], 1)
        def img(a, bg):
            a = np.asarray(a, float); o = np.zeros((T * T, a.shape[1])); o[s.px] = a; o = o[full]; o[ix < 0] = bg; return o.reshape(T, T, -1)
        A = img(np.clip(R, .002, .95), R.mean(0)); Nn = img(np.c_[s.nt[:, :2] * .5 + .5, np.clip(ro, .045, 1)], [.5, .5, ro.mean()]); M = img(np.c_[np.clip(me, 0, 1), np.clip(em, 0, 1), np.clip(s.tA, 0, 1)], [0, 0, 1])
        if T > s.tex:
            q = T // s.tex; ds = lambda a: a.reshape(s.tex, q, s.tex, q, -1).mean((1, 3)); nn = np.c_[Nn[..., :2].reshape(-1, 2) * 2 - 1]; z = np.sqrt(np.maximum(1 - (nn ** 2).sum(1), 0)); v = ds(np.c_[nn, z].reshape(T, T, 3)); l = np.linalg.norm(v, axis=-1, keepdims=True); var = np.clip((1 - l) / np.maximum(l, .3), 0, .3); v /= l; r = ds(Nn[..., 2:3]); r = np.sqrt(np.sqrt(np.clip(r ** 4 + var * .5, 0, 1))); Nn = np.concatenate([v[..., :2] * .5 + .5, r], -1); A, M = ds(A), ds(M)
        s.img = (srgb8(A), (Nn * 255 + .5).clip(0, 255).astype(np.uint8), (M * 255 + .5).clip(0, 255).astype(np.uint8)); print(f'  paint {time.time() - t:.1f}s', flush=True); return s

    # -------------------------------------------------------------- output
    def save(s, out=rig.CHARS, q=(72, 80, 70), node='body'):
        os.makedirs(out, exist_ok=True); size = {}
        for im, k, Q in zip(s.img, ('albedo', 'nrm', 'mask'), q): f = f'{out}/{s.name}_{k}.' + ('webp' if k == 'mask' else 'avif'); size[k] = encode(im, k, f, Q)
        s.glb(f'{out}/{s.name}.glb', node); json.dump({'extraBones': [{'name': e['name'], 'parent': e['parent'], 'head': [round(float(x), 5) for x in e['head']]} for e in s.extra], 'chains': s.chains, 'textures': {'mask': f'{s.name}_mask.webp'}, **({'variants': [{'hide': [f'kit{j}' for j in range(1, 5) if j != k and any(p.kit == j for p in s.parts)], 'tint': list(s.tints[k - 1])} for k in range(1, 5)]} if any(p.kit for p in s.parts) else {})}, open(f'{out}/{s.name}.json', 'w')); size['glb'] = os.path.getsize(f'{out}/{s.name}.glb'); print('  saved', s.name, {k: f'{v / 1024:.0f}K' for k, v in size.items()}, f'total {sum(size.values()) / 1024:.0f}K', flush=True); return size

    def glb(s, path, node='body'):
        skinned = not getattr(s, 'static', False); bufs, views, acc = [], [], []; off = 0
        def put(a, comp, typ, target=None, mm=False, norm=False):
            nonlocal off
            a = np.ascontiguousarray(a); b = a.tobytes(); b += b'\0' * (-len(b) % 4); v = {'buffer': 0, 'byteOffset': off, 'byteLength': len(b)}
            if comp == 5120: v['byteStride'] = 4
            if target: v['target'] = target
            views.append(v); d = {'bufferView': len(views) - 1, 'componentType': comp, 'count': len(a), 'type': typ}
            if mm: d['min'], d['max'] = a.min(0).tolist(), a.max(0).tolist()
            if norm: d['normalized'] = True
            acc.append(d); bufs.append(b); off += len(b); return len(acc) - 1
        TG = s.tangents(); kf = np.array([p.kit for p in s.parts])[s.FP]; meshes = []; w = np.floor(s.W4 * 255 + .5).astype(int); w[:, 0] += 255 - w.sum(1)
        for k in sorted(set(kf.tolist())):
            F = s.F[kf == k]; v, inv = np.unique(F, return_inverse=True); F = order_faces(inv.reshape(-1, 3)); o = np.full(len(v), -1); first = np.unique(F.ravel(), return_index=True); o[first[0][np.argsort(first[1])]] = np.arange(len(v)); F = o[F]; v = v[np.argsort(o)]
            A = {'POSITION': put(s.P[v].astype('<f4'), 5126, 'VEC3', 34962, True), 'NORMAL': put(np.c_[np.round(s.N[v] * 127), np.zeros(len(v))].astype('i1'), 5120, 'VEC3', 34962, norm=True), 'TEXCOORD_0': put(np.round(s.UV[v].clip(0, 1) * 65535).astype('<u2'), 5123, 'VEC2', 34962, norm=True), 'TANGENT': put(np.round(TG[v] * 127).astype('i1'), 5120, 'VEC4', 34962, norm=True)}
            if skinned: A['JOINTS_0'] = put(s.J4[v].astype('u1'), 5121, 'VEC4', 34962); A['WEIGHTS_0'] = put(w[v].astype('u1'), 5121, 'VEC4', 34962, norm=True); 
            if skinned and kf.any(): A['_KIT'] = put(s.K[v].astype('<f4').reshape(-1, 1), 5126, 'SCALAR', 34962)
            ix = put(F.astype('<u2').reshape(-1, 1), 5123, 'SCALAR', 34963); meshes.append({'name': f'kit{k}' if k else node, 'primitives': [{'attributes': A, 'indices': ix, 'material': 0}]})
        mat = [{'name': s.name, 'pbrMetallicRoughness': {'baseColorFactor': [.3, .3, .33, 1], 'metallicFactor': 0, 'roughnessFactor': .6}}]; j = {'asset': {'version': '2.0', 'generator': 'slowburn foes'}, 'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'], 'scene': 0, 'materials': mat, 'meshes': meshes}
        if skinned:
            names = rig.NAMES + [e['name'] for e in s.extra]; par = list(rig.PARENT) + [names.index(e['parent']) for e in s.extra]; H = np.array([*rig.HEAD, *[e['head'] for e in s.extra]]); n = len(names); ib = np.tile(np.eye(4), (n, 1, 1)); ib[:, :3, 3] = -H; ibi = put(ib.transpose(0, 2, 1).reshape(n, 16).astype('<f4'), 5126, 'MAT4')
            nodes = [{'name': names[i], 'translation': (H[i] - (H[par[i]] if par[i] >= 0 else 0)).round(5).tolist(), 'children': [c for c in range(n) if par[c] == i]} for i in range(n)]
            for d in nodes:
                if not d['children']: del d['children']
            nodes += [{'name': x['name'], 'mesh': i, 'skin': 0} for i, x in enumerate(meshes)]; j['skins'] = [{'joints': list(range(n)), 'inverseBindMatrices': ibi, 'skeleton': 0}]; j['scenes'] = [{'nodes': [0, *range(n, n + len(meshes))]}]
        else: nodes = [{'name': node, 'mesh': 0, 'children': [k + 1 for k in range(len(s.anchor))]}] + [{'name': k, 'translation': [float(x) for x in v]} for k, v in s.anchor.items()]; j['scenes'] = [{'nodes': [0]}]
        j['nodes'] = nodes; j['buffers'] = [{'byteLength': off}]; j['bufferViews'] = views; j['accessors'] = acc; js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4); bb = b''.join(bufs)
        open(path + '.tmp', 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(bb)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bb), 0x004E4942) + bb); os.replace(path + '.tmp', path)

    # -------------------------------------------------------------- preview
    def posed(s, clip='T', frame=0, kit=1):
        """clip: a clip name, or '@name' for a pose dumped from the game's animator."""
        s.gun = None
        if clip[0] == '@': P, Q, h, so, w = rig.game_pose(clip[1:], s.extra); s.gun = rig.gun_mesh(w, so)
        else: P, Q, h = rig.fk(*rig.clip(clip, frame), s.extra)
        V, N = rig.skin(s.P, s.N, s.J4, s.W4, P, Q, h); f = np.isin(np.array([p.kit for p in s.parts])[s.FP], [0, kit]); return V, N, s.F[f]

    def put(s, scene, clip='T', frame=0, kit=1, glow=(1, .1, .2), amt=6.0, at=(0, 0, 0), yaw=0, clay=False):
        V, N, F = s.posed(clip, frame, kit); a = np.radians(yaw); R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
        if s.gun: g = s.gun; scene.add(g[0] @ R.T + at, g[1] @ R.T, g[2], color=(.03, .03, .035), rough=.35, metal=.5)
        return scene.add(V @ R.T + at, N @ R.T, F, s.UV if hasattr(s, 'UV') else None, None if clay or not hasattr(s, 'img') else s.img, glow=glow, glow_amt=amt, color=(.42, .42, .45), rough=.5)


SPEED = 4


def encode(im, kind, f, q):
    """AVIF 4:4:4 for colour and normals. The mask is lossless WebP on coarse steps: the slightest noise in its glow channel would light up the whole body."""
    if kind == 'mask':
        a = im.astype(int); o = a.copy(); o[..., 0] = np.round(a[..., 0] / 17) * 17; o[..., 1] = np.where(a[..., 1] < 10, 0, np.round(a[..., 1] / 17) * 17); o[..., 2] = np.round(a[..., 2] / 7.96875) * 7.96875; Image.fromarray(o.clip(0, 255).astype(np.uint8)).save(f + '.tmp', format='WEBP', lossless=True, method=2 if SPEED > 6 else 5, quality=40 if SPEED > 6 else 90)
    else: Image.fromarray(im).save(f + '.tmp', format='AVIF', quality=q, subsampling='4:4:4', speed=SPEED)
    os.replace(f + '.tmp', f); return os.path.getsize(f)  # atomic: a page loading right now never sees half a file


def order_faces(F, cache=24):
    """Greedy vertex-cache order."""
    n = F.max() + 1; adj = [[] for _ in range(n)]
    for i, f in enumerate(F):
        for v in f: adj[v].append(i)
    done = np.zeros(len(F), bool); out = []; C = []; nx = 0
    while len(out) < len(F):
        best, bs = -1, -1
        for v in C[-cache:]:
            for i in adj[v]:
                if not done[i]:
                    k = sum(x in C[-cache:] for x in F[i])
                    if k > bs: best, bs = i, k
        if best < 0:
            while done[nx]: nx += 1
            best = nx
        done[best] = True; out.append(best); C += [int(v) for v in F[best] if v not in C[-cache:]]; C = C[-64:]
    return F[out]
