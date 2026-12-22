"""Editable Blender files for every model in the game: python3 blender/blendfiles.py <out dir> [id ...]

Characters come out rigged (armature with the game's bones), textured and in their T-pose, with a few of the game's own
animations as actions; guns and props as one laid-out file each, every item its own object with its origin where the game has it.
Textures are packed, so each .blend opens anywhere.
"""
import json, os, sys, tempfile
import bpy
from mathutils import Quaternion, Vector
from PIL import Image
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(HERE, '..', 'public', 'assets')
CHARS = ['runner', 'scrapper', 'chorister', 'guard', 'heavy', 'boss', 'drone']
CLIPS = ['Jog_Fwd_Loop', 'Sprint_Loop', 'Pistol_Aim_Neutral', 'Roll', 'Hit_Knockback', 'LayToIdle']


def image(stem, tmp, colour):
    for ext in ('avif', 'webp', 'png'):
        p = f'{stem}.{ext}'
        if os.path.exists(p):
            out = os.path.join(tmp, os.path.basename(stem) + '.png')
            Image.open(p).convert('RGB').save(out)
            im = bpy.data.images.load(out)
            im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
            im.pack()
            return im
    return None


def material(name, stem, tmp, glow):
    """Principled material from the game's three maps: albedo; normal xy + roughness; metal, glow mask, occlusion."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = t.nodes['Principled BSDF']
    def tex(suffix, colour, y):
        im = image(f'{stem}_{suffix}', tmp, colour)
        if im is None:
            return None
        n = t.nodes.new('ShaderNodeTexImage')
        n.image, n.location = im, (-900, y)
        return n
    a, n, k = tex('albedo', True, 300), tex('nrm', False, 0), tex('mask', False, -300)
    if a:
        t.links.new(a.outputs[0], p.inputs['Base Color'])
    if n:
        s = t.nodes.new('ShaderNodeSeparateColor'); s.location = (-600, 0)
        t.links.new(n.outputs[0], s.inputs[0]); t.links.new(s.outputs[2], p.inputs['Roughness'])
        c = t.nodes.new('ShaderNodeCombineColor'); c.location = (-420, -60); c.inputs[2].default_value = 1
        t.links.new(s.outputs[0], c.inputs[0]); t.links.new(s.outputs[1], c.inputs[1])
        nm = t.nodes.new('ShaderNodeNormalMap'); nm.location = (-240, -60)
        t.links.new(c.outputs[0], nm.inputs['Color']); t.links.new(nm.outputs[0], p.inputs['Normal'])
    if k:
        s = t.nodes.new('ShaderNodeSeparateColor'); s.location = (-600, -300)
        t.links.new(k.outputs[0], s.inputs[0]); t.links.new(s.outputs[0], p.inputs['Metallic'])
        p.inputs['Emission Color'].default_value = (*glow, 1)
        g = t.nodes.new('ShaderNodeMath'); g.operation = 'MULTIPLY'; g.inputs[1].default_value = 6; g.location = (-240, -320)
        t.links.new(s.outputs[1], g.inputs[0]); t.links.new(g.outputs[0], p.inputs['Emission Strength'])
    return m


def actions(arm):
    """Bake a handful of game clips on to the armature. Clip rotations are relative to the bind pose in model axes."""
    c = json.load(open(os.path.join(A, 'anim', 'clips.json')))
    b = open(os.path.join(A, 'anim', 'clips.bin'), 'rb').read()
    conv = Quaternion((0.7071068, 0.7071068, 0, 0))      # runtime +Y up to Blender +Z up
    rest = {n.name: n.matrix_local.to_quaternion() for n in arm.data.bones}
    arm.animation_data_create()
    for name in CLIPS:
        k = next(x for x in c['clips'] if x['name'] == name)
        n = k['frames']
        hip = np.frombuffer(b, '<f4', n * 3, k['off']).reshape(n, 3)
        q = np.frombuffer(b, '<i2', n * 88, k['off'] + n * 12).reshape(n, 22, 4) / 32767
        arm.animation_data.action = bpy.data.actions.new(name)
        arm.animation_data.action.use_fake_user = True
        for f in range(n):
            for i, bone in enumerate(c['bones']):
                pb = arm.pose.bones.get(bone)
                if pb is None:
                    continue
                r = Quaternion((q[f, i, 3], q[f, i, 0], q[f, i, 1], q[f, i, 2]))
                w = conv @ r @ conv.inverted()
                pb.rotation_mode = 'QUATERNION'
                pb.rotation_quaternion = rest[bone].inverted() @ w @ rest[bone]
                pb.keyframe_insert('rotation_quaternion', frame=f + 1)
                if i == 0:
                    d = conv @ Vector(hip[f]) - arm.data.bones[bone].head_local
                    pb.location = rest[bone].inverted() @ d
                    pb.keyframe_insert('location', frame=f + 1)
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.rotation_quaternion, pb.location = (1, 0, 0, 0), (0, 0, 0)


def save(out, name):
    p = os.path.join(out, f'{name}.blend')
    bpy.ops.wm.save_as_mainfile(filepath=p, compress=True)
    print(f'{p}  {os.path.getsize(p) / 1e6:.1f} MB')


def main():
    out = os.path.abspath(sys.argv[1]); want = sys.argv[2:] or CHARS + ['weapons', 'props']
    os.makedirs(out, exist_ok=True)
    glows = dict(runner=(.03, .86, 1), scrapper=(.78, 1, .03), chorister=(1, .03, .66))
    for name in want:
        with tempfile.TemporaryDirectory() as tmp:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            folder = 'characters' if name in CHARS else name
            bpy.ops.import_scene.gltf(filepath=os.path.join(A, folder, f'{name}.glb'))
            mat = material(name, os.path.join(A, folder, name), tmp, glows.get(name, (1, .05, .07)))
            meshes = [o for o in bpy.data.objects if o.type == 'MESH']
            for o in meshes:
                o.data.materials.clear(); o.data.materials.append(mat)
            if folder != 'characters':
                x = 0.0
                for o in sorted((o for o in meshes if o.parent is None), key=lambda o: o.name):
                    w = max(o.dimensions.x, o.dimensions.y, .1)
                    o.location = (x + w / 2, 0, 0); x += w + .25
            arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
            if arm:
                arm.name = f'{name}_rig'; arm.show_in_front = True
                actions(arm)
            save(out, name)


main()
