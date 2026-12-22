"""Cycles review renders straight from the shipped GLB + textures, so what is checked is what is downloaded.

render(shots) with shots = [dict(out=, set='weapons'|'props', items=[(name, 4x4 or None), ...], az=, el=, fov=, size=(w, h),
light='neon'|'studio'|'market'|'club'|'lobby'|'roof', spp=, floor=y|None, target=, dist=, margin=)]. Axes are runtime axes.
"""
import math
import os
import numpy as np
from PIL import Image
from . import glb, native

PUB = os.environ.get('ARMOURY_PUB') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../public/assets'))
TMP = native.SCRATCH

RIGS = {  # (position direction x, y, z; colour; power; size) relative to the subject radius, plus world colour
    'neon': dict(world=(.010, .012, .030), lights=[((1.6, .9, .7), (1, .10, .62), 26, 1.0), ((-1.7, .7, -.2), (.06, .75, 1), 26, 1.0), ((-.3, 1.9, -1.5), (1, .58, .22), 22, .8), ((.2, .5, 2.2), (.6, .7, 1), 5, 1.4)]),
    'studio': dict(world=(.05, .05, .055), lights=[((1.4, 1.6, 1.2), (1, 1, 1), 40, 1.6), ((-1.8, .8, .6), (.8, .9, 1), 16, 1.6), ((-.4, 1.5, -1.8), (1, .95, .9), 26, 1.0)]),
    'market': dict(world=(.014, .010, .022), lights=[((.6, 1.8, .9), (1, .55, .2), 42, 1.0), ((-1.9, .8, .3), (1, .08, .6), 26, .9), ((1.9, .7, -.9), (.05, .8, 1), 20, .9)]),
    'club': dict(world=(.014, .006, .030), lights=[((-1.6, 1.4, .8), (1, .06, .75), 38, 1.0), ((1.7, 1.1, .3), (.35, .12, 1), 38, 1.0), ((.1, 1.2, -1.9), (1, .7, .3), 16, .7)]),
    'lobby': dict(world=(.030, .034, .042), lights=[((1.0, 2.0, .7), (.85, .93, 1), 52, 1.3), ((-1.8, .9, -.3), (1, .10, .12), 16, .8), ((-.6, 1.4, 1.6), (.8, .9, 1), 14, 1.8)]),
    'roof': dict(world=(.010, .016, .034), lights=[((-1.3, 1.9, .9), (.45, .62, 1), 44, 1.2), ((1.8, .5, .1), (1, .10, .06), 24, .7), ((.4, .9, -1.9), (.2, .5, 1), 18, 1.0)]),
}


def _tex(set_, kind):
    for ext in ('avif', 'webp', 'png'):
        p = f'{PUB}/{set_}/{set_}_{kind}.{ext}'
        if os.path.exists(p):
            out = f'{TMP}/cache/{set_}_{kind}_{os.getpid()}.png'; Image.open(p).convert('RGB').save(out, compress_level=1); return out
    raise FileNotFoundError(f'{set_}_{kind}')


def b(p):
    return (float(p[0]), float(-p[2]), float(p[1]))


def render(shots, emit=9.0):
    import bpy
    from .bake import soup_object
    libs = {}; texs = {}
    for sh in shots:
        s = sh.get('set', 'weapons')
        for q in {s} | {it[2] for it in sh['items'] if len(it) > 2}:
            if q not in libs:
                libs[q] = glb.read(f'{PUB}/{q}/{q}.glb'); texs[q] = {k: _tex(q, k) for k in ('albedo', 'nrm', 'mask')}
    for sh in shots:
        bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 2
        sc.cycles.samples = sh.get('spp', 32); sc.cycles.use_denoising = True; sc.cycles.denoiser = 'OPENIMAGEDENOISE'; sc.cycles.max_bounces = 5; sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = .03
        sc.view_settings.view_transform = sh.get('view', 'AgX'); sc.view_settings.exposure = sh.get('exposure', 0.0)
        w, h = sh.get('size', (960, 540)); sc.render.resolution_x = w; sc.render.resolution_y = h; sc.render.resolution_percentage = 100
        mats = {q: _material(bpy, q, texs[q], sh) for q in texs}
        allp = []
        for it in sh['items']:
            name, M = it[0], it[1] if len(it) > 1 else None; q = it[2] if len(it) > 2 else sh.get('set', 'weapons')
            if name.startswith('#'):                                     # helpers: '#hand'
                P, N, U = helper(name[1:]); col = it[3] if len(it) > 3 else (.05, .055, .07); m = _plain(bpy, col, .62)
            else:
                g = libs[q][name]; I = g['I']; P = g['P'][I]; N = g['N'][I]; U = g['U'][I].copy(); U[..., 1] = 1 - U[..., 1]; m = mats[q]
            if M is not None:
                P = P @ M[:3, :3].T + M[:3, 3]; R = np.linalg.inv(M[:3, :3]); N = N @ R; N = N / np.linalg.norm(N, axis=-1, keepdims=True)
                if np.linalg.det(M[:3, :3]) < 0:
                    P = P[:, ::-1]; N = N[:, ::-1]; U = U[:, ::-1]
            ob = soup_object(name, P, N, U); ob.data.materials.append(m)
            if not (name.startswith('#') and sh.get('ignore_helpers')):
                allp.append(P.reshape(-1, 3))
        allp = np.concatenate(allp); lo, hi = allp.min(0), allp.max(0); cen = np.array(sh['target']) if 'target' in sh else (lo + hi) / 2; rad = np.linalg.norm(hi - lo) / 2
        rad_l = sh.get('light_radius', rad)
        if sh.get('floor') is not None:
            y = lo[1] if sh['floor'] is True else sh['floor']; k = rad * 14
            fl = soup_object('floor', np.array([[[-k, y, -k], [-k, y, k], [k, y, k]], [[-k, y, -k], [k, y, k], [k, y, -k]]]) + np.array([cen[0], 0, cen[2]]), np.tile([0, 1., 0], (2, 3, 1)), np.zeros((2, 3, 2)))
            fl.data.materials.append(_plain(bpy, sh.get('floor_col', (.035, .036, .045)), sh.get('floor_rough', .28)))
        if sh.get('wall') is not None:
            k = rad * 14; z = lo[2] - sh['wall']; fl = soup_object('wall', np.array([[[-k, -k, z], [k, -k, z], [k, k, z]], [[-k, -k, z], [k, k, z], [-k, k, z]]]) + np.array([cen[0], 0, 0]), np.tile([0, 0, 1.], (2, 3, 1)), np.zeros((2, 3, 2)))
            fl.data.materials.append(_plain(bpy, sh.get('wall_col', (.05, .05, .06)), .6))
        rig = RIGS[sh.get('light', 'neon')]; wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True
        bg = wd.node_tree.nodes['Background'] if 'Background' in wd.node_tree.nodes else wd.node_tree.nodes.new('ShaderNodeBackground'); bg.inputs[0].default_value = (*rig['world'], 1); bg.inputs[1].default_value = sh.get('ambient', 1.0) * 1.6
        import mathutils
        for d, c, p, s in rig['lights']:
            L = bpy.data.lights.new('l', 'AREA'); L.color = c; L.energy = p * rad_l * rad_l * 3.2 * sh.get('gain', 1.0); L.size = s * rad_l * 1.1; o = bpy.data.objects.new('l', L); sc.collection.objects.link(o)
            pos = np.array(b(cen + np.array(d) * rad_l * 1.7)); o.location = pos; dr = mathutils.Vector(np.array(b(cen)) - pos); o.rotation_euler = dr.to_track_quat('-Z', 'Y').to_euler()
        cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
        fov = math.radians(sh.get('fov', 28)); cam.sensor_fit = 'VERTICAL'; cam.angle_y = fov; cam.clip_start = .005
        az, el = math.radians(sh.get('az', 60)), math.radians(sh.get('el', 14)); d = np.array([math.sin(az) * math.cos(el), math.sin(el), math.cos(az) * math.cos(el)])
        f = -d; r = np.cross(f, [0, 1, 0]); r = r / np.linalg.norm(r); u = np.cross(r, f)
        if 'dist' in sh:
            dist = sh['dist']
        else:                                                              # fit all vertices
            q = allp - cen; x, y, z = q @ r, q @ u, q @ f; t = math.tan(fov / 2); asp = w / h; mg = sh.get('margin', 1.12)
            for _ in range(3):
                dist = max((np.abs(y) * mg / t - z).max(), (np.abs(x) * mg / (t * asp) - z).max())
                px = x / (z + dist); py = y / (z + dist)
                if 'target' in sh:
                    break
                cx = (px.max() + px.min()) / 2 * dist; cy = (py.max() + py.min()) / 2 * dist; cen = cen + r * cx + u * cy; q = allp - cen; x, y, z = q @ r, q @ u, q @ f
        p = cen + d * dist; co.location = b(p); dr = mathutils.Vector(b(cen)) - mathutils.Vector(b(p)); co.rotation_euler = dr.to_track_quat('-Z', 'Y').to_euler()
        os.makedirs(os.path.dirname(sh['out']), exist_ok=True); sc.render.filepath = sh['out']; sc.render.image_settings.file_format = 'PNG'; bpy.ops.render.render(write_still=True)
        print('shot', sh['out'], flush=True)


def _plain(bpy, col, rough, metal=0.0):
    m = bpy.data.materials.new('plain'); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']; p.inputs['Base Color'].default_value = (*col, 1); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal; return m


def _material(bpy, name, tx, sh):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; L = nt.links; p = nt.nodes['Principled BSDF']
    def img(path, cs):
        n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(path, check_existing=True); n.image.colorspace_settings.name = cs; return n
    def math_(op, a, b_=None):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op
        for i, v in enumerate((a, b_)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L.new(v, n.inputs[i])
        return n.outputs[0]
    al = img(tx['albedo'], 'sRGB'); nr = img(tx['nrm'], 'Non-Color'); mk = img(tx['mask'], 'Non-Color')
    sn = nt.nodes.new('ShaderNodeSeparateColor'); L.new(nr.outputs[0], sn.inputs[0]); sm = nt.nodes.new('ShaderNodeSeparateColor'); L.new(mk.outputs[0], sm.inputs[0])
    x = math_('SUBTRACT', math_('MULTIPLY', sn.outputs[0], 2.0), 1.0); y = math_('SUBTRACT', math_('MULTIPLY', sn.outputs[1], 2.0), 1.0)
    z = math_('SQRT', math_('MAXIMUM', math_('SUBTRACT', 1.0, math_('ADD', math_('MULTIPLY', x, x), math_('MULTIPLY', y, y))), 0.0))
    c = nt.nodes.new('ShaderNodeCombineColor'); L.new(sn.outputs[0], c.inputs[0]); L.new(sn.outputs[1], c.inputs[1]); L.new(math_('ADD', math_('MULTIPLY', z, .5), .5), c.inputs[2])
    nm = nt.nodes.new('ShaderNodeNormalMap'); L.new(c.outputs[0], nm.inputs['Color']); nm.uv_map = 'uv'
    if sh.get('clay'):
        p.inputs['Base Color'].default_value = (.45, .45, .47, 1); p.inputs['Roughness'].default_value = .5; L.new(nm.outputs[0], p.inputs['Normal']); return m
    if sh.get('flat_normals'):
        pass
    else:
        L.new(nm.outputs[0], p.inputs['Normal'])
    L.new(al.outputs[0], p.inputs['Base Color']); L.new(sm.outputs[0], p.inputs['Metallic']); L.new(sn.outputs[2], p.inputs['Roughness']); L.new(al.outputs[0], p.inputs['Emission Color']); L.new(math_('MULTIPLY', sm.outputs[1], sh.get('emit', 9.0)), p.inputs['Emission Strength'])
    return m


def helper(name):
    """Stand-ins for scale: a gloved right hand closed round the grip at the origin (runtime axes, metres)."""
    from .geo import Model, tube, box, rrect, loft, S as Sc, V
    m = Model(name)
    if name.startswith('hand'):
        # palm behind and to the right of the grip, fingers wrapping round the front to the left side
        m.add(box(20, 88, 60, 8, at=(-24, 0, -22), smooth=70)); m.add(box(34, 80, 22, 8, at=(-6, 2, -40), smooth=70))
        for i, y in enumerate((30, 9, -12, -32)):
            r = (10.5, 10.5, 10, 8.8)[i]
            if i == 0:                                                      # trigger finger lies along the frame
                m.add(tube((-24, 34, 2), (-19, 38, 40), r, 10, smooth=70)); m.add(tube((-19, 38, 40), (-6, 36, 58), r * .9, 10, smooth=70)); continue
            m.add(tube((-26, y, -4), (-18, y, 32), r, 10, smooth=70)); m.add(tube((-20, y, 31), (12, y, 34), r, 10, smooth=70)); m.add(tube((13, y, 33), (24, y, 10), r * .95, 10, smooth=70))
        m.add(tube((-14, 34, -40), (16, 42, -26), 12, 10, smooth=70)); m.add(tube((16, 42, -26), (24, 44, 14), 10.5, 10, smooth=70)); m.add(tube((-14, -6, -52), (-10, -40, -250), 30, 14, r1=40, smooth=70))
    b_ = m.build(); return b_['P'], b_['N'], b_['U']
