"""Fast looks at a character while it is being made. Import only from scripts that run with `bpy` available.

Two speeds:
    clay(...)    Workbench, about 0.3 s a frame: shape, silhouette, topology, deformation
    beauty(...)  Cycles with denoising, a few seconds a frame: the game's light (magenta key, cyan rim, warm practical)

Meshes are given in RUNTIME space (+Y up, facing +Z) and converted here.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

from .rig import to_blender

PALETTE = [(0.78, 0.78, 0.8), (0.06, 0.06, 0.08), (0.1, 0.1, 0.14), (0.02, 0.02, 0.03), (0.16, 0.95, 1.0), (0.55, 0.4, 0.25), (0.3, 0.3, 0.34), (0.75, 0.2, 0.3), (0.3, 0.7, 0.3), (0.8, 0.7, 0.2)]


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'Standard'
    return sc


def add(name, V, F, normals=None, uv=None, mats=None, mat_index=None, smooth=True):
    """V runtime positions; F list of tris/quads (or an int array); normals per vertex (runtime) become custom normals;
    uv per vertex; mats list of bpy materials; mat_index per face."""
    me = bpy.data.meshes.new(name)
    F = [list(map(int, f)) for f in F]
    me.from_pydata(to_blender(V).tolist(), [], F)
    if smooth:
        me.shade_smooth()
    if uv is not None:
        lay = me.uv_layers.new(name='UVMap')
        li = np.empty(len(me.loops), int)
        me.loops.foreach_get('vertex_index', li)
        lay.data.foreach_set('uv', np.asarray(uv, 'f')[li].ravel())
    for m in mats or []:
        me.materials.append(m)
    if mat_index is not None:
        me.polygons.foreach_set('material_index', np.asarray(mat_index, 'i'))
    me.update()
    if normals is not None:
        me.normals_split_custom_set_from_vertices(to_blender(normals).tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def flat_material(name, rgb):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    return m


def camera(eye, target, lens=None, ortho=None, fov=None, roll=0.0):
    """eye/target in runtime space. Give `ortho` (frame height in metres), or `fov` (vertical degrees), or `lens`."""
    sc = bpy.context.scene
    if sc.camera is None:
        c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(c)
        sc.camera = c
    c = sc.camera
    e, t = Vector(to_blender(eye)), Vector(to_blender(target))
    c.location = e
    c.rotation_euler = (t - e).to_track_quat('-Z', 'Y').to_euler()
    if roll:
        c.rotation_euler.rotate_axis('Z', math.radians(roll))
    d = c.data
    asp = sc.render.resolution_x / sc.render.resolution_y
    d.clip_start = 0.01
    if ortho:
        d.type = 'ORTHO'
        d.ortho_scale = ortho * max(asp, 1)
    else:
        d.type = 'PERSP'
        d.sensor_fit = 'VERTICAL'
        if fov:
            d.angle = math.radians(fov)
        elif lens:
            d.lens = lens
    return c


def _write(path, size):
    sc = bpy.context.scene
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def clay(path, eye, target, size=(600, 600), wire=False, light='STUDIO', cavity=True, **cam):
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x, sc.render.resolution_y = size
    sh = sc.display.shading
    sh.light = light
    sh.color_type = 'MATERIAL'
    sh.show_cavity = cavity
    sh.cavity_type = 'BOTH'
    sh.show_shadows = False
    sh.show_backface_culling = False
    sc.display.render_aa = '8'
    camera(eye, target, **cam)
    for o in sc.objects:
        if o.type == 'MESH':
            has = 'wire' in o.modifiers
            if wire and not has:
                m = o.modifiers.new('wire', 'WIREFRAME')
                m.thickness = 0.0016
                m.use_replace = False
                m.material_offset = 1
            elif has and not wire:
                o.modifiers.remove(o.modifiers['wire'])
    _write(path, size)


# ---------------------------------------------------------------- beauty
def pbr(name, albedo=None, nrm=None, mask=None, glow=(0.024, 0.87, 1.0), glow_strength=14.0, base=(0.7, 0.7, 0.72), rough=0.45, normal_strength=1.0):
    """The runtime material: albedo sRGB; nrm = normal.x, normal.y, roughness; mask = metal, emissive, AO. Image paths or None."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Roughness'].default_value = rough

    def image(p, cs):
        n = nt.nodes.new('ShaderNodeTexImage')
        im = bpy.data.images.load(p, check_existing=False) if isinstance(p, str) else p
        im.colorspace_settings.name = cs
        n.image = im
        n.interpolation = 'Linear'
        return n

    if albedo:
        a = image(albedo, 'sRGB')
        if mask:
            k = image(mask, 'Non-Color')
            s = nt.nodes.new('ShaderNodeSeparateColor')
            nt.links.new(k.outputs[0], s.inputs[0])
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            mx.blend_type = 'MULTIPLY'
            mx.inputs[0].default_value = 0.85
            nt.links.new(a.outputs[0], mx.inputs[6])
            nt.links.new(s.outputs[2], mx.inputs[7])
            nt.links.new(mx.outputs[2], b.inputs['Base Color'])
            nt.links.new(s.outputs[0], b.inputs['Metallic'])
            g = nt.nodes.new('ShaderNodeMath')
            g.operation = 'MULTIPLY'
            g.inputs[1].default_value = glow_strength
            nt.links.new(s.outputs[1], g.inputs[0])
            b.inputs['Emission Color'].default_value = (*glow, 1)
            nt.links.new(g.outputs[0], b.inputs['Emission Strength'])
        else:
            nt.links.new(a.outputs[0], b.inputs['Base Color'])
    if nrm:
        n = image(nrm, 'Non-Color')
        s = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(n.outputs[0], s.inputs[0])
        nt.links.new(s.outputs[2], b.inputs['Roughness'])
        # rebuild z from x and y, exactly as the shader does
        def math_(op, a_, b_=None):
            q = nt.nodes.new('ShaderNodeMath')
            q.operation = op
            for i, v in enumerate((a_, b_)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    q.inputs[i].default_value = v
                else:
                    nt.links.new(v, q.inputs[i])
            return q.outputs[0]
        x = math_('SUBTRACT', math_('MULTIPLY', s.outputs[0], 2.0), 1.0)
        y = math_('SUBTRACT', math_('MULTIPLY', s.outputs[1], 2.0), 1.0)
        z = math_('SQRT', math_('MAXIMUM', math_('SUBTRACT', 1.0, math_('ADD', math_('MULTIPLY', x, x), math_('MULTIPLY', y, y))), 0.0))
        c = nt.nodes.new('ShaderNodeCombineColor')
        nt.links.new(s.outputs[0], c.inputs[0])
        nt.links.new(s.outputs[1], c.inputs[1])
        nt.links.new(math_('ADD', math_('MULTIPLY', z, 0.5), 0.5), c.inputs[2])
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = normal_strength
        nm.uv_map = 'UVMap'
        nt.links.new(c.outputs[0], nm.inputs['Color'])
        nt.links.new(nm.outputs[0], b.inputs['Normal'])
    return m


def area(name, pos, target, color, power, size=1.0, size_y=None):
    """Soft light in runtime space."""
    l = bpy.data.lights.new(name, 'AREA')
    l.color = color
    l.energy = power
    l.size = size
    if size_y:
        l.shape = 'RECTANGLE'
        l.size_y = size_y
    o = bpy.data.objects.new(name, l)
    p, t = Vector(to_blender(pos)), Vector(to_blender(target))
    o.location = p
    o.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def world(rgb, strength=1.0):
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    o = w.node_tree.nodes.new('ShaderNodeOutputWorld')
    b = w.node_tree.nodes.new('ShaderNodeBackground')
    b.inputs[0].default_value = (*rgb, 1)
    b.inputs[1].default_value = strength
    w.node_tree.links.new(b.outputs[0], o.inputs[0])


def stage(kind='neon', turn=0.0, centre=(0, 1.0, 0), floor=True, power=1.0):
    """Lights: 'neon' (magenta key, cyan rim, warm practical, seen from behind or in front), or 'grey' (neutral softbox).
    `turn` rotates the whole rig about the vertical so the light stays put relative to the camera on a turntable (degrees)."""
    for o in [o for o in bpy.context.scene.objects if o.type == 'LIGHT' or o.name.startswith('stage_')]:
        bpy.data.objects.remove(o, do_unlink=True)
    a = math.radians(turn)

    def R(p):
        x, y, z = p
        return (centre[0] + x * math.cos(a) + z * math.sin(a), y, centre[2] - x * math.sin(a) + z * math.cos(a))
    t = tuple(centre)
    k = power
    if kind == 'neon':  # camera sits on -Z looking +Z (the player's view of the Runner's back) when turn = 0
        world((0.012, 0.012, 0.03), 1.0)
        area('key', R((-2.6, 2.7, -1.9)), t, (1.0, 0.1, 0.55), 150 * k, 1.1, 1.8)
        area('rim', R((2.5, 2.3, 1.7)), t, (0.05, 0.75, 1.0), 210 * k, 0.5, 2.0)
        area('warm', R((1.9, 1.0, -2.3)), t, (1.0, 0.45, 0.14), 34 * k, 0.6, 0.6)
        area('fill', R((0, 4.2, -1.0)), t, (0.35, 0.42, 1.0), 34 * k, 3.0)
    else:
        world((0.32, 0.33, 0.36), 0.7)
        area('key', R((-2.4, 3.0, -2.6)), t, (1, 0.97, 0.93), 130 * k, 1.6)
        area('rim', R((2.6, 2.4, 2.2)), t, (0.85, 0.92, 1), 120 * k, 1.0)
    if floor:
        me = bpy.data.meshes.new('stage_floor')
        s = 6
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        o = bpy.data.objects.new('stage_floor', me)
        fm = pbr('stage_floor', base=(0.03, 0.03, 0.04), rough=0.22)
        me.materials.append(fm)
        bpy.context.scene.collection.objects.link(o)


def beauty(path, eye, target, size=(480, 270), spp=32, exposure=0.0, **cam):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.render.resolution_x, sc.render.resolution_y = size
    c = sc.cycles
    c.device = 'CPU'
    c.samples = spp
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.max_bounces = 4
    c.diffuse_bounces = 2
    c.glossy_bounces = 2
    c.sample_clamp_indirect = 4
    sc.render.threads_mode = 'AUTO'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = exposure
    camera(eye, target, **cam)
    _write(path, size)


def orbit(angle, dist, height, target):
    """Eye position on a circle: 0 = in front (looking at the face), 180 = behind, 90 = the character's left side."""
    a = math.radians(angle)
    return (target[0] + dist * math.sin(a), height, target[2] + dist * math.cos(a))
