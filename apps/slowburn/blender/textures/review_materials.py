"""Cycles contact sheets of the material layers under magenta and cyan area lights.

  tools/heavy.sh blender python3 blender/textures/review_materials.py RAWDIR OUTDIR [--mode patch|street|spheres|far] [--only a,b] [--spp 48] [--dry]

patch: 4 x 4 m wall and 4 x 4 m floor, wetted the way the runtime does it. far: 14 m floor and wall, to catch repeats.
street: what the player sees, a floor running 14 m away to lit signs, eye at 1.6 m.
RAWDIR holds <name>_a.png and <name>_n.png (materials.py --raw, or the AVIFs decoded with --decode).
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from PIL import Image

args = sys.argv[1:]


def opt(k, d=None, flag=False):
    if k in args:
        i = args.index(k)
        if flag:
            args.pop(i)
            return True
        v = args[i + 1]
        del args[i:i + 2]
        return v
    return False if flag else d


mode, only, spp, dry, res = opt("--mode", "patch"), opt("--only"), int(opt("--spp", "40")), opt("--dry", flag=True), opt("--res")
raw, out = args[0], args[1]
HERE = os.path.dirname(os.path.abspath(__file__))
layers = json.load(open(os.path.join(HERE, "../../public/assets/textures/materials.json")))["layers"]
names = only.split(",") if only else [x["name"] for x in layers]
L = {x["name"]: x for x in layers}
work = "/tmp/nh/tex/work"
os.makedirs(work, exist_ok=True)
os.makedirs(out, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = spp
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4
sc.cycles.caustics_reflective = False
sc.render.threads_mode = "FIXED"
sc.render.threads = 2
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
w = bpy.data.worlds.new("w")
sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.028, 0.06, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
sc.view_settings.exposure = 1.0


def puddle_mask():
    p = f"{work}/puddle.png"
    if not os.path.exists(p):
        sys.path.insert(0, HERE)
        import texlib as T
        z = T.spectral(5, 3.2, 1, 40, n=1024)
        m = T.smooth(0.35, 0.75, z)
        Image.fromarray((m * 255).astype(np.uint8)).save(p)
    return p


def img(path, data):
    i = bpy.data.images.load(path, check_existing=True)
    i.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return i


def material(name, wet, puddles):
    lay = L[name]
    n = np.asarray(Image.open(f"{raw}/{name}_n.png").convert("RGB")).astype(np.float32) / 255
    xy = (n[..., :2] * 2 - 1) * lay["normal"]
    z = np.sqrt(np.clip(1 - (xy ** 2).sum(-1), 0.01, 1))
    nm = np.dstack([xy * 0.5 + 0.5, z * 0.5 + 0.5])
    Image.fromarray((nm * 255 + 0.5).astype(np.uint8)).save(f"{work}/{name}_nm.png")
    Image.fromarray((n[..., 2] * 255 + 0.5).astype(np.uint8)).save(f"{work}/{name}_r.png")
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    nd, lk = t.nodes, t.links
    b = nd["Principled BSDF"]
    uv = nd.new("ShaderNodeTexCoord").outputs["UV"]

    def tex(path, data):
        x = nd.new("ShaderNodeTexImage")
        x.image = img(path, data)
        x.interpolation = "Cubic" if mode == "spheres" else "Linear"
        lk.new(uv, x.inputs[0])
        return x.outputs[0]

    def math_(op, a, c, d=None):
        x = nd.new("ShaderNodeMath")
        x.operation = op
        for i, v in enumerate((a, c, d)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                x.inputs[i].default_value = v
            else:
                lk.new(v, x.inputs[i])
        return x.outputs[0]

    col, nrm, rgh = tex(f"{raw}/{name}_a.png", False), tex(f"{work}/{name}_nm.png", True), tex(f"{work}/{name}_r.png", True)
    nmap = nd.new("ShaderNodeNormalMap")
    lk.new(nrm, nmap.inputs["Color"])
    b.inputs["Metallic"].default_value = lay["metal"]
    b.inputs["Specular IOR Level"].default_value = 0.5
    w_ = lay["wetness"] * wet
    if puddles and w_ > 0:
        geo = nd.new("ShaderNodeNewGeometry").outputs["Position"]
        mp = nd.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (0.16, 0.16, 0.16)
        lk.new(geo, mp.inputs["Vector"])
        px = nd.new("ShaderNodeTexImage")
        px.image = img(puddle_mask(), True)
        lk.new(mp.outputs[0], px.inputs[0])
        pud = math_("MULTIPLY", px.outputs[0], w_)
    else:
        pud = 0.0
    rw = math_("MULTIPLY", rgh, 1 - 0.55 * w_)
    lk.new(math_("ADD", math_("MULTIPLY", rw, math_("SUBTRACT", 1.0, pud)), math_("MULTIPLY", pud, 0.04)), b.inputs["Roughness"])
    dark = nd.new("ShaderNodeVectorMath")
    dark.operation = "SCALE"
    lk.new(col, dark.inputs[0])
    lk.new(math_("SUBTRACT", 1 - 0.35 * w_, math_("MULTIPLY", pud, 0.3)), dark.inputs["Scale"])
    lk.new(dark.outputs[0], b.inputs["Base Color"])
    lk.new(math_("SUBTRACT", 1.0, math_("MULTIPLY", pud, 0.92)), nmap.inputs["Strength"])
    lk.new(nmap.outputs[0], b.inputs["Normal"])
    return m


def plane(name, verts, uvs, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], [(0, 1, 2, 3)])
    ul = me.uv_layers.new(name="UVMap")
    for i, u in enumerate(uvs):
        ul.data[i].uv = u
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    return o


def area(loc, rot, size, color, power):
    li = bpy.data.lights.new("a", "AREA")
    li.shape = "RECTANGLE"
    li.size, li.size_y = size
    li.color = color
    li.energy = power
    o = bpy.data.objects.new("a", li)
    o.location = loc
    o.rotation_euler = rot
    sc.collection.objects.link(o)
    return o


def tube(p0, p1, r, color, strength):
    from mathutils import Vector
    p0, p1 = Vector(p0), Vector(p1)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=(p1 - p0).length, location=(p0 + p1) / 2)
    o = bpy.context.object
    o.rotation_euler = (p1 - p0).to_track_quat("Z", "Y").to_euler()
    m = bpy.data.materials.new("tube")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = strength
    b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    o.data.materials.append(m)
    return o


def look(o, target):
    from mathutils import Vector
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()


cam_d = bpy.data.cameras.new("c")
cam = bpy.data.objects.new("c", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
MAG, CYA, WARM = (1.0, 0.06, 0.55), (0.04, 0.75, 1.0), (1.0, 0.55, 0.2)

if mode == "street":
    rx, ry = (int(v) for v in (res or "640x300").split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    cam.location = (0.3, -14.0, 1.6)
    look(cam, (0, -4.0, 0.55))
    cam_d.lens = 26
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.15
    for x, z, sx, sz, c, e in ((-3.6, 2.3, 1.9, 0.7, MAG, 15), (3.4, 2.5, 0.5, 1.9, CYA, 14), (0.3, 1.5, 0.9, 0.35, WARM, 16), (-1.1, 3.3, 0.35, 1.0, (1, 0.1, 0.12), 12)):
        a = plane("sign", [(x - sx / 2, -0.1, z - sz / 2), (x + sx / 2, -0.1, z - sz / 2), (x + sx / 2, -0.1, z + sz / 2), (x - sx / 2, -0.1, z + sz / 2)], [(0, 0), (1, 0), (1, 1), (0, 1)], bpy.data.materials.new("s"))
        m = a.data.materials[0]
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = e
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    tube((-5.2, -9.0, 0.6), (-5.2, -6.0, 0.6), 0.03, CYA, 30)
    tube((5.0, -11.0, 2.2), (5.0, -8.6, 2.2), 0.03, MAG, 40)
    for nme in names:
        m = L[nme]["metres"]
        o1 = plane("floor", [(-7, -16, 0), (7, -16, 0), (7, 0, 0), (-7, 0, 0)], [(0, 0), (14 / m, 0), (14 / m, 16 / m), (0, 16 / m)], material(nme, 0 if dry else 0.8, True))
        o2 = plane("wall", [(-7, 0, 0), (7, 0, 0), (7, 0, 5), (-7, 0, 5)], [(0, 0), (14 / m, 0), (14 / m, 5 / m), (0, 5 / m)], material(nme, 0 if dry else 0.4, False))
        sc.render.filepath = f"{out}/street_{nme}.png"
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(o1)
        bpy.data.objects.remove(o2)
        print("done", nme, flush=True)
elif mode in ("patch", "far"):
    H = 4.0 if mode == "patch" else 14.0
    k = H / 4
    rx, ry = (int(v) for v in (res or "480x360").split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    cam.location = (0.2 * k, -3.95 * k, 1.62 * max(1, k * 0.55))
    look(cam, (0, 0, 0.98 * k))
    cam_d.lens = 31
    # two bare neon tubes a hand off the wall, a soft cool box overhead, a small warm practical
    tube((-1.35 * k, -0.42 * k, 0.55 * k), (-1.35 * k, -0.42 * k, 2.5 * k), 0.022 * k, MAG, 62)
    tube((1.4 * k, -0.42 * k, 0.9 * k), (1.4 * k, -0.42 * k, 2.8 * k), 0.022 * k, CYA, 55)
    area((0.0, -2.0 * k, 4.2 * k), (0, 0, 0), (3.0 * k, 1.0 * k), (0.5, 0.6, 1.0), 34 * k * k)
    a = area((0.35 * k, -0.7 * k, 1.35 * k), (0, 0, 0), (0.16 * k, 0.16 * k), WARM, 9 * k * k)
    look(a, (0.1 * k, 0.0, 0.7 * k))
    for nme in names:
        if not os.path.exists(f"{raw}/{nme}_a.png"):
            continue
        m = L[nme]["metres"]
        wall_wet = material(nme, 0 if dry else 0.55, False)
        floor_wet = material(nme, 0 if dry else 1.0, True)
        h = H / 2
        o1 = plane("wall", [(-h, 0, 0), (h, 0, 0), (h, 0, H), (-h, 0, H)], [(0, 0), (H / m, 0), (H / m, H / m), (0, H / m)], wall_wet)
        o2 = plane("floor", [(-h, -H, 0), (h, -H, 0), (h, 0, 0), (-h, 0, 0)], [(0, 0), (H / m, 0), (H / m, H / m), (0, H / m)], floor_wet)
        sc.render.filepath = f"{out}/{mode}_{nme}.png"
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(o1)
        bpy.data.objects.remove(o2)
        print("done", nme, flush=True)
else:
    cols = 5
    rows = -(-len(names) // cols)
    rx, ry = (int(v) for v in (res or f"{cols * 320}x{rows * 320}").split("x"))
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = cols * 1.12
    cam.location = (0, -10, 0)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    for i, nme in enumerate(names):
        x, z = (i % cols - (cols - 1) / 2) * 1.12, ((rows - 1) / 2 - i // cols) * 1.12
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=64, radius=0.5, location=(x, 0, z))
        o = bpy.context.object
        o.rotation_euler = (0.25, 0, -0.4 - math.pi / 2)
        bpy.ops.object.shade_smooth()
        ul = o.data.uv_layers[0]
        # the ball is 1 m across: circumference pi m, half of it pi / 2
        su, sv = max(1, round(math.pi / L[nme]["metres"])), (math.pi / 2) / L[nme]["metres"]
        for d in ul.data:
            d.uv = (d.uv[0] * su, d.uv[1] * sv)
        o.data.materials.append(material(nme, 0.0, False))
    a = area((-6, -4, 1.5), (0, 0, 0), (0.8, 7), MAG, 900)
    look(a, (0, 0, 0))
    a = area((6, -3.4, 1.0), (0, 0, 0), (0.8, 7), CYA, 700)
    look(a, (0, 0, 0))
    a = area((0, -6, 6), (0, 0, 0), (5, 1.2), (0.75, 0.8, 1.0), 420)
    look(a, (0, 0, 0))
    sc.render.filepath = f"{out}/spheres.png"
    bpy.ops.render.render(write_still=True)
