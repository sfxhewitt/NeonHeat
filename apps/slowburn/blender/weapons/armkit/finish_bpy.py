"""From Blender's low poly to the shipped GLB, and to an editable .blend: finished models with textures, sockets and labels on one
side, every part with its live modifiers on the other. Layout and notes follow blendfiles.py (KIT)."""
import math
import os
import sys
import tempfile
import numpy as np
import bpy
from mathutils import Matrix, Vector
from .bake import to_blender
from .model_bpy import collection, short

HERE = os.path.dirname(os.path.abspath(__file__))


def models(builds):
    """One finished low-poly object per model (welded, custom normals, the atlas layout). -> {model name: object}"""
    col = collection('models'); res = {}
    for b in builds:
        P = b['P'].reshape(-1, 3); _, first, inv = np.unique(np.round(P * 1e6).astype(np.int64), axis=0, return_index=True, return_inverse=True); tri = np.ravel(inv).reshape(-1, 3); N = b['N']; U = b['uv']; me = bpy.data.meshes.new(short(b['name']))
        good = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2]); s = np.sort(tri, 1); _, once = np.unique(s, axis=0, return_index=True); dup = np.ones(len(tri), bool); dup[once] = False
        base = len(first); v = list(P[first]); extra = np.nonzero(dup & good)[0]; tri = tri.copy()
        for t in extra:                                   # two faces on the same corners (thin sheets): the second keeps its own
            tri[t] = np.arange(base, base + 3); v += list(P[t * 3:t * 3 + 3]); base += 3
        tri = tri[good]; me.from_pydata([tuple(x) for x in to_blender(np.asarray(v))], [], [tuple(int(i) for i in t) for t in tri]); assert len(me.polygons) == len(tri), b['name']
        me.uv_layers.new(name='uv').data.foreach_set('uv', U[good].reshape(-1).astype(np.float32)); me.shade_smooth(); me.normals_split_custom_set(to_blender(N[good]).reshape(-1, 3).astype(np.float32)); me.update()
        ob = bpy.data.objects.new(short(b['name']), me); col.objects.link(ob); res[b['name']] = ob
    return res


def read(ob, name):
    """What Blender holds, as arrays for the GLB writer: the file is written from this and nothing else."""
    me = ob.data; me.calc_loop_triangles(); n = len(me.loop_triangles); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); t = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('vertices', t); l = np.empty(n * 3, np.int32); me.loop_triangles.foreach_get('loops', l); c = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get('vector', c); u = np.empty(len(me.loops) * 2, np.float32); me.uv_layers['uv'].data.foreach_get('uv', u)
    back = lambda q: np.stack([q[..., 0], q[..., 2], -q[..., 1]], -1).astype(float)
    return dict(name=name, P=back(v.reshape(-1, 3)[t].reshape(-1, 3, 3)), N=back(c.reshape(-1, 3)[l].reshape(-1, 3, 3)), uv=u.reshape(-1, 2)[l].reshape(-1, 3, 2).astype(float))


NOTE = """NEON HEAT: SLOWBURN - {what}

{n} models. Real size in metres. Left / front: the finished low-poly models, exactly what the game loads.
Right / back, collection 'source parts': the same models as {parts} separate parts with their modifiers still live.
{more}
HOW A PART IS BUILT
  Outlines, profiles and cross-sections are numbers in the scripts under apps/slowburn/blender/. Blender does the modelling:
  flat parts are extruded, their edges cut by a Bevel modifier (by edge weight), holes cut by Boolean modifiers with flared
  cutters (collection 'cutters', hidden); round parts are a profile turned by a Screw modifier; bodies and grips are bridged
  rings, softened by Subdivision where the form is soft. 'Break edges' rounds every remaining edge; Weighted Normal goes last.
  Change a part and its mirrored or repeated copies follow (linked data). Bent and squashed parts are applied, not live.
  The low poly is the same stack with fewer segments. Occlusion, edges and normals were baked in Cycles from these parts.

MATERIAL
  One Principled material from the game's own three pictures, packed in this file:
  colour; normal x, y with roughness in blue; metal, glow and occlusion in red, green and blue.
  The third axis of the normal is worked out in the nodes, as the game does. Colours, wear and lettering are painted by our own
  script (blender/weapons/armkit/paint.py) over the maps baked here. The parts carry plain stand-in colours.

ONLY APPROXIMATE HERE
  Occlusion is not connected: Blender works out its own shadows, the game mixes the painted ones into its soft light.
  The game adds a rim light, wetness, hit flashes and its own film look; this file has a studio with AgX.
  Changes here do not flow back into the game: models are built from the scripts.
"""


def label(text, at, size, col, turn=(0, 0, 0)):
    t = bpy.data.curves.new(f'label {text}', 'FONT'); t.body, t.size, t.align_x = text.replace('_', ' '), size, 'CENTER'; o = bpy.data.objects.new(f'label {text}', t); o.location, o.rotation_euler = at, turn; m = bpy.data.materials.get('label')
    if m is None:
        m = bpy.data.materials.new('label'); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']; p.inputs['Emission Color'].default_value = (.6, .7, .9, 1); p.inputs['Emission Strength'].default_value = 1.0
    t.materials.append(m); col.objects.link(o)


def studio(objects, view, far):
    """A camera and three soft lights round whatever is there. view = direction from the middle to the camera."""
    bpy.context.view_layer.update(); pts = np.array([o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]); lo, hi = pts.min(0), pts.max(0); mid, size = (lo + hi) / 2, float(np.linalg.norm(hi - lo)); col = collection('studio'); look = Vector(mid.tolist()); sc = bpy.context.scene

    def aim(o, at):
        o.location = at; o.rotation_euler = (look - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); col.objects.link(o)
    cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera')); cam.data.lens = 60; cam.data.clip_end = 200; aim(cam, (mid + np.array(view) * size * far).tolist()); sc.camera = cam
    for name, at, power, c in (('key', tuple(np.array(view) + (.4, -.1, .9)), 60, (1, .95, .9)), ('cool rim', (-1.1, .9, .9), 90, (.45, .75, 1)), ('pink fill', (1.2, .6, .1), 26, (1, .35, .75))):
        L = bpy.data.lights.new(name, 'AREA'); L.energy, L.color, L.size = power * size * size, c, size * .6; aim(bpy.data.objects.new(name, L), (mid + np.array(at) * size).tolist())
    w = bpy.data.worlds.new('dark'); w.use_nodes = True; sc.world = w; w.node_tree.nodes['Background'].inputs[0].default_value = (.012, .013, .025, 1); sc.view_settings.view_transform = 'AgX'; sc.render.engine = 'CYCLES'; sc.render.resolution_x, sc.render.resolution_y = 1600, 1000; sc.cycles.samples, sc.cycles.use_denoising = 64, True


def _standin(spec, name):
    m = bpy.data.materials.get(f'part {name}')
    if m is None:
        m = bpy.data.materials.new(f'part {name}'); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']; fn, _, rest = spec.partition(':'); hexes = [x.split('=')[-1] for x in rest.split(',') if '#' in x]; nums = [float(x) for x in rest.split(',') if x.replace('.', '', 1).isdigit()]
        from .paint import lin
        c = lin(hexes[0]) if hexes else np.float32([.25, .25, .25]); p.inputs['Base Color'].default_value = (*[float(x) for x in c], 1); p.inputs['Roughness'].default_value = nums[0] if nums and nums[0] <= 1 else .5; p.inputs['Metallic'].default_value = 1.0 if fn in ('metal', 'copper', 'galv', 'rust') else 0.0
        if fn in ('glow', 'embers'):
            p.inputs['Emission Color'].default_value = (*[float(x) for x in c], 1); p.inputs['Emission Strength'].default_value = 3.0
    return m


def blend(path, finished, objs, presets, stem, info, defs, what):
    """Save the editable file."""
    lib = os.path.abspath(f'{HERE}/../../lib'); sys.path[:0] = [] if lib in sys.path else [lib]
    from nhkit import blendfile as B
    guns = what == 'guns'; seen = set(); parts = sum(len(v) for v in objs.values())
    for lst in objs.values():
        for ob, s in lst:
            for me in {ob.data, *[v for k, key, v in s.low + s.high if key == 'data']}:
                if me.name in seen:
                    continue
                seen.add(me.name); a = np.array([np.linalg.norm(x) for x in s.p.normals()]); names = list(s.p.M); best = max(set(names), key=lambda q: a[[i for i, x in enumerate(names) if x == q]].sum()); me.materials.clear(); me.materials.append(_standin(presets.get(best, best), best))
    order = sorted(finished, key=lambda n: ('enemy' in n, n)) if guns else sorted(finished, key=lambda n: ('piece_' in n, n)); lab = collection('labels'); x = y = deep = 0.0; row = []; wide = 9.0; spots = {}
    for n in order:
        me = finished[n].data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3); lo, hi = v.min(0), v.max(0)
        if guns:                                          # a rack seen from the side: ours, theirs, then both again in parts
            side = [q for q in order if ('enemy' in q) == ('enemy' in n)]; at = np.array([0, 1.5 if 'enemy' in n else 0.0, .3 + .36 * (len(side) - 1 - side.index(n))]); spots[n] = (at, at + [0, 3.4, 0]); label(short(n), (0, at[1], at[2] - .17), .05, lab, (math.pi / 2, 0, math.pi / 2)); label(f'{short(n)} parts', (0, at[1] + 3.4, at[2] - .17), .05, lab, (math.pi / 2, 0, math.pi / 2))
        else:
            up = float(-lo[2]); w = max(float(hi[0] - lo[0]), len(short(n)) * .045) + .25
            if x + w > wide and row:
                x, y, deep, row = 0.0, y - deep - .43, 0.0, []
            at = np.array([x + w / 2, y - float(hi[1]), up]); spots[n] = (at, None); label(short(n), (x + w / 2, y - float(hi[1] - lo[1]) - .13, 0), .09, lab); row.append(n); x += w; deep = max(deep, float(hi[1] - lo[1]))
    shift = np.array([wide + 1.0, 0, 0])
    with tempfile.TemporaryDirectory() as tmp:
        mt = B.model_material(what, stem, tmp)
        for n, ob in finished.items():
            a, p = spots[n]; ob.location = a; p = a + shift if p is None else p; objs[n][0][0].parent.location = p; ob.data.materials.clear(); ob.data.materials.append(mt)
            for key in ('muzzle', 'eject', 'support', 'mag'):
                q = info.get(n, {}).get(key)
                if q is not None:
                    e = bpy.data.objects.new(f'{ob.name} {key}', None); e.empty_display_type, e.empty_display_size = 'SINGLE_ARROW' if key == 'muzzle' else 'PLAIN_AXES', .05; e.location = to_blender(np.array(q, float)); e.parent = ob; ob.users_collection[0].objects.link(e)
                    if key == 'muzzle':
                        e.rotation_euler = (math.pi / 2, 0, 0)
            d = defs.get(ob.name)
            for k in ('mass', 'surface', 'hp', 'breaks') if d else ():
                ob[k] = d[k]
        studio([*finished.values(), *[o for v in objs.values() for o, _ in v]], (1.0, -.12, .1) if guns else (0, -.72, .7), 1.1)
        B.note(NOTE.format(what=what, n=len(finished), parts=parts, more='Barrels point along -Y. Each gun carries empties where it fires, ejects, is held by the off hand and takes its magazine.\n' if guns else 'Origins are at the middle, as physics wants them. Weight, surface, toughness and how it breaks are custom properties of each object.\nThe piece_ models are what planks, plastic, metal, stone and card break into.\n'))
        for m in [m for m in bpy.data.materials if not m.users]:
            bpy.data.materials.remove(m)
        for me in [m for m in bpy.data.meshes if not m.users]:
            bpy.data.meshes.remove(me)
        return B.save(path)
