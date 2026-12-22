"""Cycles bakes on the finished meshes: wide occlusion, tight cavity, convex edges, and rounded-edge normals.

All models of an atlas are baked as one object (spaced apart), so parts that only intersect get the soft weld line a
real casting or moulding would have (the Bevel node traces across them). Results are cached on geometry + settings.
"""
import hashlib
import os
import numpy as np
from . import native

CACHE = f'{native.SCRATCH}/cache'


def to_blender(P):
    return np.stack([P[..., 0], -P[..., 2], P[..., 1]], -1)


def soup_object(name, P, N, UV, mat_index=None):
    """Triangle soup -> Blender object with custom normals and one UV map (P, N in runtime axes, uv v-up)."""
    import bpy
    nt = len(P); v = to_blender(P).reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.vertices.add(nt * 3); me.vertices.foreach_set('co', v.astype(np.float32).ravel())
    me.loops.add(nt * 3); me.loops.foreach_set('vertex_index', np.arange(nt * 3, dtype=np.int32))
    me.polygons.add(nt); me.polygons.foreach_set('loop_start', np.arange(0, nt * 3, 3, dtype=np.int32))
    if mat_index is not None:
        me.polygons.foreach_set('material_index', np.asarray(mat_index, np.int32))
    me.update(calc_edges=True)
    lay = me.uv_layers.new(name='uv'); lay.data.foreach_set('uv', UV.reshape(-1).astype(np.float32))
    me.polygons.foreach_set('use_smooth', np.ones(nt, bool))
    me.normals_split_custom_set(to_blender(N).reshape(-1, 3).astype(np.float32))
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


def bake(builds, size, key, ao=0.05, cav=0.006, edge=0.004, bevel=0.0015, spp=16, nspp=8, spacing=6.0):
    """-> dict ao, cav, edge (size*size float32, 1 = open / 0 = flat for edge) and nrm (size*size, 3), all v-up.
    The wide occlusion is baked at half size: it is smooth, and the machine is shared."""
    h = hashlib.sha1()
    for b in builds:
        for k in ('P', 'N', 'uv', 'slave', 'item'):
            h.update(np.ascontiguousarray(np.round(b[k].astype(float), 6)).tobytes())
    h.update(f'{size} {ao} {cav} {edge} {bevel} {spp} {nspp} {spacing} v6'.encode())
    path = f'{CACHE}/bake_{key}_{h.hexdigest()[:16]}.npz'
    if os.path.exists(path):
        d = np.load(path); return {k: d[k] for k in d.files}
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 2
    sc.cycles.use_denoising = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new('w')
    P, N, UV, X = [], [], [], []; nx = 0
    side = int(np.ceil(np.sqrt(len(builds))))
    for i, b in enumerate(builds):
        o = np.array([(i % side) * spacing, 0, (i // side) * spacing])
        P.append(b['P'] + o); N.append(b['N'])
        c = b['item'] + nx; nx += b['item'].max() + 1; X.append(b['P'] + (np.stack([c % 10, (c // 10) % 10, c // 100], 1) * (spacing * .75))[:, None])      # every part on its own
        uv = b['uv'].copy(); uv[b['slave']] = np.array([[-3.0, -3.0], [-2.9, -3.0], [-3.0, -2.9]]); UV.append(uv)
    N, UV = np.concatenate(N), np.concatenate(UV); ob = soup_object('bake', np.concatenate(P), N, UV); far = soup_object('parts', np.concatenate(X), N, UV); far.location = (0, 400, 0)

    def run(kind, build_nodes, samples, ob=ob, size=size):
        bpy.ops.object.select_all(action='DESELECT'); bpy.context.view_layer.objects.active = ob; ob.select_set(True)
        m = bpy.data.materials.new(kind); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        out = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(build_nodes(nt).outputs[0], out.inputs['Surface'])
        img = bpy.data.images.new(kind, size, size, alpha=True, float_buffer=True, is_data=True)
        img.pixels.foreach_set(np.full(size * size * 4, -9.0, np.float32))
        tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = img; nt.nodes.active = tx
        ob.data.materials.clear(); ob.data.materials.append(m)
        sc.cycles.samples = samples
        sc.render.bake.normal_space = 'TANGENT'
        bpy.ops.object.bake(type=kind, margin=0, use_clear=False)
        px = np.empty(size * size * 4, np.float32); img.pixels.foreach_get(px); bpy.data.images.remove(img)
        return px.reshape(-1, 4)[:, :3].copy()

    def occ(*layers):
        def f(nt):
            c = nt.nodes.new('ShaderNodeCombineColor')
            for i, (dist, inside) in enumerate(layers):
                n = nt.nodes.new('ShaderNodeAmbientOcclusion'); n.samples = 2; n.inside = inside; n.inputs['Distance'].default_value = dist
                nt.links.new(n.outputs['AO'], c.inputs[i])
            e = nt.nodes.new('ShaderNodeEmission'); nt.links.new(c.outputs[0], e.inputs[0]); return e
        return f

    def rounded(nt):
        n = nt.nodes.new('ShaderNodeBevel'); n.samples = 6; n.inputs['Radius'].default_value = bevel
        d = nt.nodes.new('ShaderNodeBsdfDiffuse'); nt.links.new(n.outputs[0], d.inputs['Normal']); return d

    import cv2
    h2 = size // 2; w = run('EMIT', occ((ao, False)), spp, size=h2)[:, 0]; w = w[_nearest(w > -1, h2)].reshape(h2, h2); w = cv2.resize(cv2.GaussianBlur(w, (0, 0), .7), (size, size), interpolation=cv2.INTER_LINEAR).ravel()
    c = run('EMIT', occ((cav, False)), max(spp // 2, 4))[:, 0]; e = run('EMIT', occ((edge, True)), max(spp // 2, 4), far)[:, 0]; n = run('NORMAL', rounded, nspp)
    ok = (c > -1) & (e > -1) & (n[:, 0] > -1); ids = _nearest(ok, size)
    res = dict(ao=np.clip(w, 0, 1).astype(np.float32), cav=np.clip(c[ids], 0, 1).astype(np.float32), edge=np.clip(1 - e[ids], 0, 1).astype(np.float32), nrm=(n[ids] * 2 - 1).astype(np.float32), ok=ok)
    np.savez(path, **res)
    return res


def _nearest(ok, size):
    """Flat index of the closest valid texel, for every texel."""
    from scipy.ndimage import distance_transform_edt
    m = ok.reshape(size, size)
    _, (iy, ix) = distance_transform_edt(~m, return_indices=True)
    return (iy * size + ix).ravel()


def draft(builds, size, key, ao=0.05, cav=0.006, edge=0.004, bevel=0.0015, spp=10, nspp=9, **_):
    """Same maps as bake() from the local ray caster, model by model, cached per model. Look-dev, and the set shipped on 22 December 2026."""
    out = dict(ao=np.ones(size * size, np.float32), cav=np.ones(size * size, np.float32), edge=np.zeros(size * size, np.float32), nrm=np.tile(np.float32([0, 0, 1]), (size * size, 1)))
    for b in builds:
        m = ~b['slave']; uv = b['uv'][m]; h = hashlib.sha1()
        for x in (b['P'], b['N'], uv):
            h.update(np.ascontiguousarray(np.round(x.astype(float), 6)).tobytes())
        h.update(f'{size} {ao} {cav} {edge} {bevel} {spp} {nspp} d3'.encode()); path = f'{CACHE}/draft_{h.hexdigest()[:16]}.npz'
        if os.path.exists(path):
            d = np.load(path); d = {k: d[k] for k in d.files}
        else:
            ids, b1, b2, _c = native.raster(uv * size, size, 1.6); tex = np.nonzero(ids >= 0)[0]; t = ids[tex]; w1, w2 = np.clip(b1[tex], 0, 1)[:, None], np.clip(b2[tex], 0, 1)[:, None]; w0 = np.clip(1 - w1 - w2, 0, 1); k = w0 + w1 + w2; P, N = b['P'][m], b['N'][m]
            p = (P[t, 0] * w0 + P[t, 1] * w1 + P[t, 2] * w2) / k; n = N[t, 0] * w0 + N[t, 1] * w1 + N[t, 2] * w2; n /= np.linalg.norm(n, axis=1, keepdims=True); g = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)
            a, c, e, r = native.draft_bake(b['P'], b['N'], b['item'], p, g[t], b['item'][m][t], spp, nspp, ao, cav, edge, bevel)
            e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; u1, u2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; dt = u1[:, 0] * u2[:, 1] - u2[:, 0] * u1[:, 1]; dt = np.where(np.abs(dt) < 1e-14, 1e-14, dt)[:, None]; T = ((e1 * u2[:, 1:] - e2 * u1[:, 1:]) / dt)[t]; B = ((e2 * u1[:, :1] - e1 * u2[:, :1]) / dt)[t]
            T = T - n * np.sum(T * n, 1, keepdims=True); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12); B = B - n * np.sum(B * n, 1, keepdims=True); B /= np.maximum(np.linalg.norm(B, axis=1, keepdims=True), 1e-12)
            d = dict(tex=tex, ao=a, cav=c, edge=e, nrm=np.stack([np.sum(r * T, 1), np.sum(r * B, 1), np.sum(r * n, 1)], 1).astype(np.float32)); np.savez(path, **d)
        for k in ('ao', 'cav', 'edge', 'nrm'):
            out[k][d['tex']] = d[k]
    return out
