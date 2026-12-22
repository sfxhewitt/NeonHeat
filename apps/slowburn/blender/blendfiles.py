"""Editable Blender files for the game's characters, guns and props, made from exactly what the game loads.
    python3 blender/blendfiles.py [--out dir] [id ...]        ids: runner scrapper chorister guard heavy boss drone (default: all)

Characters are rigged and skinned, stand in their T-pose and carry a dozen of the game's own animations as actions. Pictures are packed;
nothing else is needed. Guns and props have their own editable files, built by blender/weapons/ and blender/props/; the ids `weapons` and
`props` still give a plain import of what the game loads, for comparing.
Levels: python3 blender/levels/<id>.py blend. Check any of them with blender/checkblend.py.
"""
import json
import math
import os
import sys
import tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'lib'))
from nhkit import blendfile as B, mats, scene  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402

A = mats.ASSETS
RUSTMOUTH, CHOIR, KUROGANE, RUNNER = (0.78, 1, 0.03), (1, 0.03, 0.66), (1, 0.05, 0.07), (0.03, 0.86, 1)  # src/game/actors-view.ts
CHARS = {'runner': RUNNER, 'scrapper': RUSTMOUTH, 'chorister': CHOIR, 'guard': KUROGANE, 'heavy': KUROGANE, 'boss': KUROGANE, 'drone': KUROGANE}
CLIPS = ['Idle_Loop', 'Walk_Loop', 'Jog_Fwd_Loop', 'Sprint_Loop', 'Crouch_Fwd_Loop', 'Pistol_Aim_Neutral', 'Pistol_Reload', 'Roll', 'OverhandThrow', 'Melee_Hook', 'Hit_Knockback', 'LayToIdle', 'Dance_Loop']
UPRIGHT = Quaternion((math.sqrt(0.5), math.sqrt(0.5), 0, 0))  # the game's +Y up to Blender's +Z up


def actions(arm):
    """The game stores, per frame, where the hips are and how each bone is turned against its parent, all measured from the T-pose
    in model axes. Blender wants the same in each bone's own axes."""
    with open(os.path.join(A, 'anim', 'clips.json')) as f:
        c = json.load(f)
    with open(os.path.join(A, 'anim', 'clips.bin'), 'rb') as f:
        data = f.read()
    with open(os.path.join(HERE, '..', 'content', 'rig.json')) as f:
        rig_hip = Vector(next(b for b in json.load(f)['bones'] if b['name'] == 'hips')['head'])
    rest = {b.name: b.matrix_local.to_quaternion() for b in arm.data.bones}
    hips = arm.data.bones['hips']
    tall = hips.head_local.z / rig_hip.y  # taller bodies take longer steps
    up_i = UPRIGHT.inverted()
    arm.animation_data_create()
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    for name in CLIPS:
        k = next(x for x in c['clips'] if x['name'] == name)
        n = k['frames']
        pos = np.frombuffer(data, '<f4', n * 3, k['off']).reshape(n, 3)
        q = np.frombuffer(data, '<i2', n * 88, k['off'] + n * 12).reshape(n, 22, 4) / 32767
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        act.use_frame_range, act.frame_start, act.frame_end, act.use_cyclic = True, 1, n, bool(k['loop'])
        arm.animation_data.action = act
        for i, bone in enumerate(c['bones']):
            pb = arm.pose.bones.get(bone)
            if pb is None:
                continue
            r, ri, last = rest[bone], rest[bone].inverted(), None
            for f in range(n):
                w = ri @ (UPRIGHT @ Quaternion((q[f, i, 3], *q[f, i, :3])) @ up_i) @ r
                if last is not None and w.dot(last) < 0:
                    w.negate()  # the short way round between frames
                pb.rotation_quaternion = last = w
                pb.keyframe_insert('rotation_quaternion', frame=f + 1, group=bone)
                if i == 0:
                    pb.location = ri @ (UPRIGHT @ (Vector(pos[f]) - rig_hip) * tall)
                    pb.keyframe_insert('location', frame=f + 1, group=bone)
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.rotation_quaternion, pb.location = (1, 0, 0, 0), (0, 0, 0)
    bpy.context.scene.render.fps = 30
    bpy.context.scene.frame_end = 60


def studio(objects, view=(0.42, -0.9, 0.16), far=1.55):
    """A camera and three soft lights round whatever is there. view = direction from the middle to the camera."""
    bpy.context.view_layer.update()
    pts = np.array([o.matrix_world @ Vector(c) for o in objects for c in o.bound_box])
    lo, hi = pts.min(0), pts.max(0)
    mid, size = (lo + hi) / 2, float(np.linalg.norm(hi - lo))
    col = B.collection('studio')
    look = Vector(mid.tolist())

    def aim(o, at):
        o.location = at
        o.rotation_euler = (look - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
        col.objects.link(o)

    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
    cam.data.lens = 60
    aim(cam, (mid + np.array(view) * size * far).tolist())
    bpy.context.scene.camera = cam
    for name, at, power, c in (('key', tuple(np.array(view) + (0.4, -0.1, 0.9)), 60, (1, 0.95, 0.9)), ('cool rim', (-1.1, 0.9, 0.9), 90, (0.45, 0.75, 1)), ('pink fill', (1.2, 0.6, 0.1), 26, (1, 0.35, 0.75))):
        L = bpy.data.lights.new(name, 'AREA')
        L.energy, L.color, L.size = power * size * size, c, size * 0.6
        aim(bpy.data.objects.new(name, L), (mid + np.array(at) * size).tolist())
    w = bpy.data.worlds.new('dark')
    bpy.context.scene.world = w
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.012, 0.013, 0.025, 1)
    sc = bpy.context.scene
    sc.view_settings.view_transform = 'AgX'
    sc.render.resolution_x = sc.render.resolution_y = 1080
    sc.cycles.samples, sc.cycles.use_denoising = 64, True


def character(name, tmp):
    folder = os.path.join(A, 'characters')
    bpy.ops.import_scene.gltf(filepath=B.plain_glb(os.path.join(folder, f'{name}.glb'), tmp), disable_bone_shape=True)
    glow = CHARS[name]
    mt = B.model_material(name, os.path.join(folder, name), tmp, glow, 5.0 if name == 'runner' else 6.0)
    with open(os.path.join(folder, f'{name}.json')) as f:
        info = json.load(f)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    col = B.collection(name)
    extra = B.collection('other outfits (hidden)') if info.get('variants') else None
    gone = set(info['variants'][0]['hide']) if info.get('variants') else set()
    for o in meshes:
        o.data.materials.clear()
        o.data.materials.append(mt)
        for p in o.data.polygons:
            p.material_index = 0
        B.move(o, extra if o.name in gone else col)
        if o.name in gone:
            o.hide_render = True
            o.hide_set(True)
    for o in bpy.data.objects:
        if o.type not in ('MESH',):
            B.move(o, col)
    if arm:
        arm.name = f'{name} rig'
        arm.show_in_front = True
        arm.data.display_type = 'STICK'
        actions(arm)
    studio([o for o in meshes if o.name not in gone])
    B.note(_CHARACTER.format(name=name, rig=_RIG.format(clips=', '.join(CLIPS), extra=len(info.get('extraBones', []))) if arm else 'It has no skeleton: the game moves its parts as whole pieces.\n',
                             kits='\nThe game mixes four outfits: pieces kit1 to kit4. This file shows the first; the others are hidden in their own collection.\n'
                             + (f"Some outfits are also tinted: {[v['tint'] for v in info['variants']]} (red, green, blue, in order).\n" if any(v.get('tint', [1, 1, 1]) != [1, 1, 1] for v in info.get('variants', [])) else '') if info.get('variants') else ''))


def label(text, at, size, col, turn=(0, 0, 0)):
    t = bpy.data.curves.new(f'label {text}', 'FONT')
    t.body, t.size, t.align_x = text.replace('_', ' '), size, 'CENTER'
    o = bpy.data.objects.new(f'label {text}', t)
    o.location, o.rotation_euler = at, turn
    m = bpy.data.materials.get('label') or bpy.data.materials.new('label')
    m.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (0.6, 0.7, 0.9, 1)
    m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 1.0
    if not t.materials:
        t.materials.append(m)
    col.objects.link(o)


def layout(items, gap, size, wide):
    """[(name, mesh, height above the ground)] in rows; returns the objects."""
    col, lab = B.collection('models'), B.collection('labels')
    out, x, y, deep, row = [], 0.0, 0.0, 0.0, []
    for name, me, up in items:
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', v)
        lo, hi = v.reshape(-1, 3).min(0), v.reshape(-1, 3).max(0)
        w = max(float(hi[0] - lo[0]), len(name) * size * 0.5) + gap
        if x + w > wide and row:
            x, y, deep, row = 0.0, y - deep - gap - size * 2, 0.0, []
        o = bpy.data.objects.new(name, me)
        o.location = (x + w / 2, y - float(hi[1]), up)
        col.objects.link(o)
        label(name, (x + w / 2, y - float(hi[1] - lo[1]) - size * 1.4, 0), size, lab)
        out.append(o)
        row.append(o)
        x, deep = x + w, max(deep, float(hi[1] - lo[1]))
    return out


def weapons(tmp):
    with open(os.path.join(A, 'weapons', 'weapons.json')) as f:
        info = json.load(f)
    meshes = B.import_models(os.path.join(A, 'weapons', 'weapons.glb'), tmp)
    mt = B.model_material('weapons', os.path.join(A, 'weapons', 'weapons'), tmp)
    col, lab, obs = B.collection('models'), B.collection('labels'), []
    order = sorted(meshes, key=lambda n: (('enemy' in n), n))
    for i, name in enumerate(order):  # a rack, two columns wide, seen from the side: the Runner's guns left, everyone else's right
        me, short = meshes[name], name.replace('wpn_', '')
        me.materials.append(mt)
        side = [n for n in order if ('enemy' in n) == ('enemy' in name)]
        y, z = (1.5 if 'enemy' in name else 0.0), 0.3 + 0.36 * (len(side) - 1 - side.index(name))
        o = bpy.data.objects.new(short, me)
        o.location = (0, y, z)
        col.objects.link(o)
        label(short, (0, y, z - 0.17), 0.05, lab, (math.pi / 2, 0, math.pi / 2))
        obs.append(o)
        info_ = info.get(name, {})
        for key in ('muzzle', 'eject', 'support', 'mag'):
            p = info_.get(key)
            if p:
                e = bpy.data.objects.new(f'{short} {key}', None)
                e.empty_display_type, e.empty_display_size = 'SINGLE_ARROW' if key == 'muzzle' else 'PLAIN_AXES', 0.05
                e.location = (p[0], -p[2], p[1])
                if key == 'muzzle':
                    e.rotation_euler = (math.pi / 2, 0, 0)  # points the way the barrel does
                e.parent = o
                o.users_collection[0].objects.link(e)
    studio(obs, (1.0, -0.12, 0.1), 1.3)
    B.note(_ITEMS.format(what='guns', n=len(obs), more='Barrels point along -Y. Each gun carries empties where it fires, ejects, is held by the off hand and takes its magazine.\n'))


def props(tmp):
    defs = scene.prop_defs()
    meshes = B.import_models(os.path.join(A, 'props', 'props.glb'), tmp)
    mt = B.model_material('props', os.path.join(A, 'props', 'props'), tmp)
    by_mesh = {d['mesh']: (k, d['half'][1]) for k, d in defs.items()}
    items = []
    for name in sorted(meshes, key=lambda n: (n not in by_mesh, by_mesh.get(n, (n,))[0])):
        meshes[name].materials.append(mt)
        short, up = by_mesh.get(name, (name, 0.1))
        items.append((short, meshes[name], up))
    obs = layout(items, 0.25, 0.09, 9.0)
    for o in obs:
        if o.name in defs:
            for k in ('mass', 'surface', 'hp', 'breaks'):
                o[k] = defs[o.name][k]
    studio(obs, (0, -0.72, 0.7), 1.3)
    B.note(_ITEMS.format(what='props', n=len(obs), more='Origins are at the middle, as physics wants them. Weight, surface, toughness and how it breaks are custom properties of each object.\nThe piece_ models are what planks, plastic, metal, stone and card break into.\n'))


_LOOK = """MATERIAL
  One Principled material from the game's own three pictures, packed in this file:
  colour; normal x, y with roughness in blue; metal, glow and occlusion in red, green and blue.
  The third axis of the normal is worked out in the nodes, as the game does.

ONLY APPROXIMATE HERE
  Occlusion is not connected: Blender works out its own shadows, the game mixes the painted ones into its soft light.
  The game adds a rim light, wetness, hit flashes and its own film look; this file has a studio with AgX.
  Changes here do not flow back into the game: models are built from the scripts in apps/slowburn/blender/.
"""
_CHARACTER = """NEON HEAT: SLOWBURN - {name}

{rig}{kits}
""" + _LOOK.replace('{', '{{').replace('}', '}}')
_RIG = """T-pose, facing -Y, real height in metres. Select the rig, open the Action Editor and pick an action:
  {clips}
  30 frames a second. They are the game's raw clips (Universal Animation Library by Quaternius, CC0).
  In the game they are blended with aiming, springs and physics, so nothing there moves exactly like a single clip.
  {extra} extra bones (coat) hang from the hips: the game swings them by physics, here they simply follow.
"""
_ITEMS = """NEON HEAT: SLOWBURN - {what}

{n} models, laid out in rows with labels. Real size in metres.
{more}
""" + _LOOK.replace('{', '{{').replace('}', '}}')


def main():
    a = sys.argv[1:]
    out = '/tmp/nh/blend'
    if '--out' in a:
        i = a.index('--out')
        out = a[i + 1]
        del a[i:i + 2]
    for name in a or CHARS:
        if name not in CHARS and name not in ('weapons', 'props'):
            raise SystemExit(f'{name}? There are: {" ".join([*CHARS, "weapons", "props"])}')
        with tempfile.TemporaryDirectory() as tmp:
            scene.boot()
            {'weapons': weapons, 'props': props}.get(name, lambda t: character(name, t))(tmp)
            for m in [m for m in bpy.data.materials if not m.users]:
                bpy.data.materials.remove(m)
            B.save(os.path.join(out, f'{name}.blend'))


if __name__ == '__main__':
    main()
