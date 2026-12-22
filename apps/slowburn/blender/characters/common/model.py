"""From Parts to one skinned mesh with one texture set: unwrap, pack, frames, UV-space bake sources, export."""
import json
import os

import numpy as np

from . import glb, mesh as M, uv as U
from .rig import qmat


def _weld_normals(V, F, tol=2e-5):
    Vw, Fw, m = M.weld(V, F, tol)
    return M.normals(Vw, Fw)[m]


class Model:
    """parts in the design pose + rig + the pose they were modelled in (world p, q per bone)."""

    def __init__(self, rig, parts, pose):
        self.rig, self.parts = rig, parts
        self.wp, self.wq = pose

    # ---- UVs
    def unwrap(self, size=2048, margin=5, min_px=0.0):
        """Every unique part gets islands at `density`; twins (`share`) reuse the UVs of their original."""
        self.size = size
        by = {p.name: p for p in self.parts}
        off = 0
        Fs, UVs, isl, scale = [], [], [], []
        for p in self.parts:
            if p.share:
                continue
            P = p.VT if getattr(p, 'VT', None) is not None else p.V
            if getattr(p, 'uv0', None) is not None:
                F2, src, uv = p.uv0
            else:
                F2, src, uv = U.unwrap(P, p.F, p.isl)
            # lay every island with the grain: +v down the garment (or down `p.grain`, a scalar per vertex that grows along it)
            g = -P[src, 1] if getattr(p, 'grain', None) is None else np.asarray(p.grain, float)[src]
            isv = np.zeros(len(src), int)
            for k in range(4):
                q = F2[:, k] >= 0
                isv[F2[q, k]] = p.isl[q]
            for i in np.unique(p.isl):
                q = isv == i
                A = np.c_[uv[q] - uv[q].mean(0), np.ones(q.sum())]
                d = np.linalg.lstsq(A, g[q] - g[q].mean(), rcond=None)[0][:2]
                if np.linalg.norm(d) > .05:
                    d = d / np.linalg.norm(d)
                    uv[q] = (uv[q] - uv[q].mean(0)) @ np.array([[d[1], d[0]], [-d[0], d[1]]])
            p.F2, p.src_v, p.uvm = F2, src, uv
            _, ii = np.unique(p.isl, return_inverse=True)
            dens = np.ones(ii.max() + 1)
            iz = np.array([np.bincount(p.zone[ii == k]).argmax() for k in range(ii.max() + 1)])
            dens *= p.density
            if hasattr(p, 'zone_density'):
                for z, d in p.zone_density.items():
                    dens[iz == z] *= d
            Fs.append(np.where(F2 < 0, -1, F2 + off))
            UVs.append(uv)
            isl.append(ii + len(scale))
            scale += dens.tolist()
            p.uv_off = off
            off += len(uv)
        F, uv, isl = np.concatenate(Fs), np.concatenate(UVs), np.concatenate(isl)
        scale = np.array(scale)
        import hashlib, pickle, tempfile
        # one layout for every output size, remembered between runs
        full, key = 2048, hashlib.md5(np.round(uv, 5).tobytes() + F.tobytes() + scale.tobytes()).hexdigest()[:16]
        base = os.path.join(tempfile.gettempdir(), f'nh_pack_{len(self.parts)}_{len(scale)}')
        last = pickle.load(open(base + '.pkl', 'rb')) if os.path.exists(base + '.pkl') else None
        if last and last[0] == key:
            packed, ppm, fill, layout = last[1]
        else:
            packed, ppm, fill, layout = U.pack_tight(F, uv, isl, scale, full, margin, cell=6, hint=last[1][3] if last else None)
            pickle.dump((key, (packed, ppm, fill, layout)), open(base + '.pkl', 'wb'))
        ppm = ppm * size / full
        self.ppm, self.fill = ppm, fill
        for p in self.parts:
            if not p.share:
                p.uv = packed[p.uv_off:p.uv_off + len(p.uvm)]
        for p in self.parts:
            if p.share:
                o = by[p.share]
                p.F2, p.src_v, p.uv = M.flip(o.F2), o.src_v, o.uv
        return ppm, fill

    # ---- the runtime mesh
    def finish(self):
        """Triangles, normals, MikkTSpace tangents in the design pose."""
        import bpy
        P, N, W, UV, T, off = [], [], [], [], [], 0
        self.tri_part = []
        for k, p in enumerate(self.parts):
            n = p.N if p.N is not None else _weld_normals(p.V, p.F)
            p.Nlow = n
            v = p.V[p.src_v]
            P.append(v)
            N.append(n[p.src_v])
            W.append(p.W[p.src_v])
            UV.append(p.uv)
            t = M.tris(p.F2, v)
            p.v_off = off
            T.append(t + off)
            self.tri_part.append(np.full(len(t), k))
            off += len(v)
        self.P, self.N, self.W, self.UV, self.T = map(np.concatenate, (P, N, W, UV, T))
        self.tri_part = np.concatenate(self.tri_part)
        me = bpy.data.meshes.new('mikk')
        me.from_pydata(self.P.tolist(), [], self.T.tolist())
        me.shade_smooth()
        lay = me.uv_layers.new(name='UVMap')
        li = np.empty(len(me.loops), int)
        me.loops.foreach_get('vertex_index', li)
        lay.data.foreach_set('uv', np.c_[self.UV[:, 0], 1 - self.UV[:, 1]].astype('f')[li].ravel())
        me.normals_split_custom_set_from_vertices(self.N.tolist())
        me.calc_tangents(uvmap='UVMap')
        tg = np.empty(len(li) * 3, 'f')
        sg = np.empty(len(li), 'f')
        me.loops.foreach_get('tangent', tg)
        me.loops.foreach_get('bitangent_sign', sg)
        tg = tg.reshape(-1, 3).astype(float)
        A = np.zeros((len(self.P), 3))
        S = np.zeros(len(self.P))
        np.add.at(A, li, tg)
        np.add.at(S, li, sg)
        A -= np.sum(A * self.N, 1, keepdims=True) * self.N
        L = np.linalg.norm(A, axis=1, keepdims=True)
        bad = L[:, 0] < 1e-6
        A[bad] = np.cross(self.N[bad], [0.123, 0.987, 0.1])
        self.Tan = np.c_[A / np.linalg.norm(A, axis=1, keepdims=True), np.where(S < 0, -1.0, 1.0)]
        self.tangent_split = float(np.mean(np.sum(tg * self.Tan[li, :3], 1) < .9))
        bpy.data.meshes.remove(me)
        # quantise the weights now, so the backwards skinning is exact for what is exported
        self.J4, self.W4 = glb.top4(self.W)
        Wd = glb.dense_weights(self.J4.astype(int), self.W4 / 255.0, len(self.rig))
        self.Wd = Wd
        self.PT = self.rig.unskin(self.P, Wd, self.wp, self.wq)
        R = np.einsum('vb,bij->vij', Wd, qmat(self.wq))
        inv = np.linalg.inv(R)
        nt = np.einsum('vij,vj->vi', inv, self.N)
        tt = np.einsum('vij,vj->vi', inv, self.Tan[:, :3])
        self.NT = nt / np.linalg.norm(nt, axis=1, keepdims=True)
        tt -= np.sum(tt * self.NT, 1, keepdims=True) * self.NT
        self.TT = np.c_[tt / np.linalg.norm(tt, axis=1, keepdims=True), self.Tan[:, 3]]

    def export(self, path, extra=None, compact=True):
        T = self.T
        # reorder vertices by first use: friendlier to the GPU's cache and to gzip
        order = np.full(len(self.P), -1)
        flat = T.ravel()
        _, first = np.unique(flat, return_index=True)
        seq = flat[np.sort(first)]
        order[seq] = np.arange(len(seq))
        n = glb.write_glb(path, self.rig, self.PT[seq], self.NT[seq], self.TT[seq], self.UV[seq], self.J4[seq], self.W4[seq], order[T], name=os.path.basename(path).split('.')[0], compact=compact)
        side = self.rig.extras_json()
        side.update(extra or {})
        json.dump(side, open(path.replace('.glb', '.json'), 'w'), indent=1)
        return n

    # ---- the dense surface everything is baked from
    def dense(self):
        """Subdivided high-poly of every unique part in the design pose with UVs and all painter attributes."""
        V, N, Q, UV, T, zone, part, W, off = [], [], [], [], [], [], [], [], 0
        tags = {'gx': [], 'gy': []}
        names = sorted(set().union(*[p.tag.keys() for p in self.parts if not p.share]))
        for k, p in enumerate(self.parts):
            if p.share:
                continue
            HV, HF, par, S = p.high()
            HN = M.normals(HV, HF) if False else None
            if p.N is not None:
                HN = S @ p.N
                HN /= np.maximum(np.linalg.norm(HN, axis=1, keepdims=True), 1e-9)
            else:
                HN = _weld_normals(HV, HF)
            S2, HF2, par2 = M.subdivide(p.F2, len(p.src_v), p.levels)
            assert (par2 == par).all()
            m = np.zeros(S2.shape[0], int)
            ok = HF2 >= 0
            m[HF2[ok]] = HF[ok]
            t = M.tris(HF2)
            z = p.zone[par[M.tri_source(HF2)]]
            V.append(HV[m]); N.append(HN[m]); Q.append((S @ p.Q)[m]); W.append((S @ p.W)[m])
            UV.append(S2 @ p.uv)
            T.append(t + off)
            zone.append(z)
            part.append(np.full(len(t), k))
            tags['gx'].append(S2 @ p.uvm[:, 0])
            tags['gy'].append(S2 @ p.uvm[:, 1])
            for nme in names:
                a = p.tag.get(nme)
                tags.setdefault(nme, []).append((S2 @ np.asarray(a, float)[p.src_v]) if a is not None else np.zeros(len(m)))
            off += len(m)
        d = dict(V=np.concatenate(V), N=np.concatenate(N), Q=np.concatenate(Q), W=np.concatenate(W), UV=np.concatenate(UV), T=np.concatenate(T), zone=np.concatenate(zone), part=np.concatenate(part))
        d['tags'] = {k: np.concatenate(v) for k, v in tags.items()}
        return d

    def whole(self):
        """Everything, twins included, dense and welded per part: what occludes what."""
        out = []
        for p in self.parts:
            HV, HF, par, S = p.high()
            out.append((HV, HF, S @ p.W))
        return out


def vertex_ao(V, F, samples=48, distance=0.30):
    """Ambient occlusion per vertex, by Cycles."""
    import bpy
    sc = bpy.context.scene
    for o in list(sc.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    me = bpy.data.meshes.new('ao')
    me.from_pydata(V.tolist(), [], [[i for i in f if i >= 0] for f in F.tolist()])
    me.shade_smooth()
    me.materials.append(bpy.data.materials.new('ao'))
    a = me.color_attributes.new('ao', 'FLOAT_COLOR', 'POINT')
    me.color_attributes.active_color = a
    ob = bpy.data.objects.new('ao', me)
    sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    w = sc.world or bpy.data.worlds.new('w')
    sc.world = w
    w.light_settings.distance = distance
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
    c = np.empty(len(V) * 4, 'f')
    me.color_attributes['ao'].data.foreach_get('color', c)
    bpy.data.objects.remove(ob, do_unlink=True)
    return c.reshape(-1, 4)[:, 0].astype(float)


def model_ao(model, poses, samples=40, distance=0.30):
    """Average occlusion over several poses, so nothing is burnt in that moves away. poses: [(wp, wq, weight)].
    Returned in the vertex order of `Model.dense()`."""
    ws = model.whole()
    F, off = [], 0
    for HV, HF, _ in ws:
        F.append(np.where(HF < 0, -1, HF + off))
        off += len(HV)
    F = np.concatenate(F)
    V = np.concatenate([w[0] for w in ws])
    W = np.concatenate([w[2] for w in ws])
    VT = model.rig.unskin(V, W, model.wp, model.wq)
    tot, acc = 0, 0
    for wp, wq, k in poses:
        X = V if wp is model.wp else model.rig.skin(VT, W, wp, wq)
        acc = acc + k * vertex_ao(X, F, samples, distance)
        tot += k
    ao = acc / tot
    out, off = [], 0
    for p, (HV, HF, _) in zip(model.parts, ws):
        if not p.share:
            S2, HF2, _ = M.subdivide(p.F2, len(p.src_v), p.levels)
            m = np.zeros(S2.shape[0], int)
            ok = HF2 >= 0
            m[HF2[ok]] = HF[ok]
            out.append(ao[off:off + len(HV)][m])
        off += len(HV)
    return np.concatenate(out)
