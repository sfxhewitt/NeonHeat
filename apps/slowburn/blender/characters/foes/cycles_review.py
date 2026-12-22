"""Beauty check of the shipped files in Blender (Cycles): loads public/assets/characters/<id>.glb + textures, poses them with real clips, lights and renders.
usage: tools/heavy.sh blender python3 cycles_review.py out.png W H spp shot.json     (run from this folder)
shot.json: {"light": "neon|warm|cold|club|studio", "cam": [ex,ey,ez, tx,ty,tz, fov], "foes": [{"id","clip","frame","kit","at":[x,y,z],"yaw","glow":[r,g,b],"amt"}], "wet": 0..1}
or a list of such shots: the outputs are out_0.png, out_1.png ..."""
import json, os, sys
import numpy as np
import bpy
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nhf import rig

GLOW = {'scrapper': (.78, 1.0, .03), 'chorister': (1.0, .03, .66), 'guard': (1.0, .04, .075), 'heavy': (1.0, .04, .075), 'boss': (1.0, .04, .075), 'drone': (1.0, .04, .075), 'runner': (.03, .9, 1.0)}
DIR = os.environ.get('FOE_DIR', rig.CHARS)
to_b = lambda v: np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1)


def image(name, path, srgb):
    a = np.asarray(Image.open(path).convert('RGB'), np.float32)[::-1] / 255; h, w = a.shape[:2]; im = bpy.data.images.new(name, w, h, float_buffer=not srgb); im.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'; im.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1), np.float32)], -1).ravel()); im.update(); return im


def material(id, glow, amt):
    m = bpy.data.materials.new(id); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links; b = N['Principled BSDF']; tex = {}
    for k in ('albedo', 'nrm', 'mask'):
        t = N.new('ShaderNodeTexImage'); p = rig.tex_file(DIR, id, k); key = f'{id}_{k}'; t.image = bpy.data.images.get(key) or image(key, p, k == 'albedo'); tex[k] = t
    L.new(tex['albedo'].outputs[0], b.inputs['Base Color']); s = N.new('ShaderNodeSeparateColor'); L.new(tex['nrm'].outputs[0], s.inputs[0]); L.new(s.outputs[2], b.inputs['Roughness']); math = lambda op, a, c: (lambda n: (setattr(n, 'operation', op), [L.new(x, n.inputs[i]) if not isinstance(x, (int, float)) else setattr(n.inputs[i], 'default_value', x) for i, x in enumerate((a, c)) if x is not None], n.outputs[0])[-1])(N.new('ShaderNodeMath'))
    x = math('SUBTRACT', math('MULTIPLY', s.outputs[0], 2.0), 1.0); y = math('SUBTRACT', math('MULTIPLY', s.outputs[1], 2.0), 1.0); z = math('SQRT', math('MAXIMUM', math('SUBTRACT', 1.0, math('ADD', math('MULTIPLY', x, x), math('MULTIPLY', y, y))), .06), None); c = N.new('ShaderNodeCombineColor'); L.new(s.outputs[0], c.inputs[0]); L.new(s.outputs[1], c.inputs[1]); L.new(math('ADD', math('MULTIPLY', z, .5), .5), c.inputs[2])
    nm = N.new('ShaderNodeNormalMap'); L.new(c.outputs[0], nm.inputs['Color']); L.new(nm.outputs[0], b.inputs['Normal']); q = N.new('ShaderNodeSeparateColor'); L.new(tex['mask'].outputs[0], q.inputs[0]); L.new(q.outputs[0], b.inputs['Metallic']); b.inputs['Emission Color'].default_value = (*glow, 1); L.new(math('MULTIPLY', q.outputs[1], amt), b.inputs['Emission Strength']); return m


def add(f):
    id = f['id']; g = rig.Glb(f'{DIR}/{id}.glb'); V, N = g.P, g.N; clip = f.get('clip', 'Pistol_Idle_Loop')
    gun = None
    if hasattr(g, 'joints') and id != 'drone':
        ex = json.load(open(f'{DIR}/{id}.json')).get('extraBones', []); P, Q, h, *gun = rig.game_pose(clip[1:], ex) if clip[0] == '@' else rig.fk(*rig.clip(clip, f.get('frame', 0)), ex); V, N = rig.skin(V, N, g.J, g.W, P, Q, h)
        if gun: gun = rig.gun_mesh(gun[1], gun[0])
    a = np.radians(f.get('yaw', 0)); R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]]); V = V @ R.T + np.array(f.get('at', [0, 0, 0]), float); N = N @ R.T; k = g.K[g.F[:, 0]]; F = g.F[(k == 0) | (k == f.get('kit', 1))]
    me = bpy.data.meshes.new(id); me.from_pydata(to_b(V).tolist(), [], F.tolist()); uv = me.uv_layers.new(name='uv'); u = g.U[F.ravel()].astype(np.float32); u[:, 1] = 1 - u[:, 1]; uv.data.foreach_set('uv', u.ravel()); me.normals_split_custom_set_from_vertices(to_b(N).tolist()); o = bpy.data.objects.new(id, me); bpy.context.collection.objects.link(o); 
    if gun:
        gm = bpy.data.meshes.new('gun'); gm.from_pydata(to_b(gun[0] @ R.T + np.array(f.get('at', [0, 0, 0]), float)).tolist(), [], gun[2].tolist()); go = bpy.data.objects.new('gun', gm); bpy.context.collection.objects.link(go); mt = bpy.data.materials.get('gun') or bpy.data.materials.new('gun'); mt.use_nodes = True; q = mt.node_tree.nodes['Principled BSDF']; q.inputs['Base Color'].default_value = (.03, .03, .035, 1); q.inputs['Roughness'].default_value = .32; q.inputs['Metallic'].default_value = .6; gm.materials.append(mt)
    me.materials.append(material(id, f.get('glow', GLOW.get(id, (1, 1, 1))), f.get('amt', 7.0)))


LIGHTS = {  # position, target, size x, size y, colour, watts
    'neon': [((-2.6, 2.0, 1.4), .5, 2.2, (1, .06, .62), 170), ((2.7, 1.8, 1.0), .4, 2.2, (.04, .75, 1), 150), ((.8, 3.0, -2.6), 1.8, .5, (1, .52, .2), 170)],
    'warm': [((-2.0, 2.5, 2.4), 1.1, 1.1, (1, .56, .25), 210), ((2.7, 1.6, -1.2), .3, 2.2, (.05, .6, 1), 130), ((-2.2, 2.2, -2.2), .5, 1.6, (1, .1, .6), 130)],
    'cold': [((.4, 4.0, 1.4), 1.3, 1.3, (.86, .93, 1), 420), ((2.6, 1.6, -1.6), .3, 2.2, (1, .06, .09), 140), ((-2.8, 1.8, -1.0), .4, 2.2, (.3, .42, 1), 90)],
    'club': [((0, 3.4, -2.8), 3.0, .4, (.45, .10, 1), 330), ((-2.8, 1.4, 1.8), .3, 2.0, (1, .04, .55), 170), ((2.8, 2.6, 1.8), .5, .5, (1, .62, .3), 70)],
    'studio': [((-2.2, 2.8, 2.6), 1.8, 1.8, (1, .97, .92), 230), ((2.8, 1.8, 1.6), .8, 2.0, (.75, .87, 1), 80), ((1.2, 2.8, -2.8), 2.2, .8, (.85, .9, 1), 200)],
}


def scene(sh, W, H, spp, out):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = spp; s.cycles.use_denoising = True; s.cycles.max_bounces = 5; s.cycles.use_adaptive_sampling = True; s.render.threads_mode = 'FIXED'; s.render.threads = 2; s.render.resolution_x, s.render.resolution_y = W, H; s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'; s.view_settings.exposure = sh.get('exposure', 0.0)
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground'); st = sh.get('light', 'neon'); bg.inputs[0].default_value = (.30, .30, .34, 1) if st == 'studio' else (.055, .06, .12, 1); bg.inputs[1].default_value = .55 if st == 'studio' else .30
    for f in sh['foes']: add(f)
    from mathutils import Vector
    c = sh.get('centre', [0, 0, 0]); k = sh.get('spread', 1.0)
    for p, sx, sy, col, e in LIGHTS[st]:
        l = bpy.data.lights.new('l', 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y, l.color, l.energy = sx * k, sy, col, e * k * k; o = bpy.data.objects.new('l', l); q = np.array(p) * [k, 1, k] + c; o.location = to_b(q); o.rotation_euler = (Vector(to_b(np.array([c[0], 1.05, c[2]]))) - o.location).to_track_quat('-Z', 'Y').to_euler(); bpy.context.collection.objects.link(o)
    if not sh.get('nofloor'):
        bpy.ops.mesh.primitive_plane_add(size=60); p = bpy.context.object; m = bpy.data.materials.new('floor'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.022, .023, .028, 1) if st != 'studio' else (.12, .12, .13, 1); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1.4; r = nt.nodes.new('ShaderNodeMapRange'); wet = sh.get('wet', .6); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .42, .60, .06 + .5 * (1 - wet), .42; tc = nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'], n.inputs['Vector']); nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], b.inputs['Roughness']); p.data.materials.append(m)
    ex, ey, ez, tx, ty, tz, fov = sh['cam']; cam = bpy.data.cameras.new('c'); cam.sensor_fit = 'VERTICAL'; cam.angle = np.radians(fov); o = bpy.data.objects.new('c', cam); o.location = to_b(np.array([ex, ey, ez])); o.rotation_euler = (Vector(to_b(np.array([tx, ty, tz]))) - o.location).to_track_quat('-Z', 'Y').to_euler(); bpy.context.collection.objects.link(o); s.camera = o; s.render.filepath = out; s.render.image_settings.file_format = 'PNG'; bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    out, W, H, spp, sj = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), json.load(open(sys.argv[5])); shots = sj if isinstance(sj, list) else [sj]
    for i, sh in enumerate(shots): scene(sh, sh.get('w', W), sh.get('h', H), sh.get('spp', spp), out if not isinstance(sj, list) else out.replace('.png', f'_{i}.png'))
