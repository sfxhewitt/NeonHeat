"""Level records -> Blender scene. Shared by the previews and the baker."""
import json
import math
import os
from functools import lru_cache
import numpy as np
from . import geo as G
from . import mats

UNIT = 4 * math.pi ** 2  # lamp watts for a brightness of 1 on a white wall 1 m away


def oiio():
    """OpenImageIO ships inside bpy but is not on the path."""
    try:
        import OpenImageIO
    except ImportError:
        import glob
        import sys
        import bpy
        sys.path += glob.glob(os.path.join(bpy.utils.resource_path('LOCAL'), 'python', 'lib', 'python3*', 'site-packages'))
        import OpenImageIO
    return OpenImageIO


def boot():
    """Fresh, empty Cycles scene."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.device = 'CPU'
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.use_auto_tile = False
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.transparent_max_bounces = 5, 3, 3, 2, 8
    cy.sample_clamp_indirect = 4.0
    cy.use_light_tree = False  # half the time per sample, no more noise in rooms this size
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = 'Standard'
    return sc


def tile_uv(p):
    """Texture coordinates of a static part, 1 unit = one repeat, v up."""
    m = mats.table()[p.mat]['metres']
    uv = p.geo.uv / m
    if p.uvrot:
        c, s = math.cos(math.radians(p.uvrot)), math.sin(math.radians(p.uvrot))
        uv = uv @ np.array([[c, s], [-s, c]])
    if p.uvoff is not None:
        uv = uv - np.floor(uv.min(0)) + np.array(p.uvoff)
    return uv


def mesh_object(name, v, n, t, uvs=None, cols=None, materials=(), mat_index=None):
    """Build a mesh from arrays. uvs {name: (N,2) per vertex or (T,3,2) per corner}, cols {name: (N,4)} per vertex."""
    import bpy
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set('co', np.asarray(v, np.float32).ravel())
    me.loops.add(len(t) * 3)
    li = np.asarray(t, np.int32).ravel()
    me.loops.foreach_set('vertex_index', li)
    me.polygons.add(len(t))
    me.polygons.foreach_set('loop_start', np.arange(len(t), dtype=np.int32) * 3)
    for k, uv in (uvs or {}).items():
        uv = np.asarray(uv, np.float32)
        me.uv_layers.new(name=k, do_init=False).data.foreach_set('uv', (uv if uv.ndim == 3 else uv[li]).ravel())
    for k, c in (cols or {}).items():
        me.color_attributes.new(k, 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.asarray(c, np.float32).ravel())
    for m in materials:
        me.materials.append(m)
    if mat_index is not None:
        me.polygons.foreach_set('material_index', np.asarray(mat_index, np.int32))
    me.update(calc_edges=True)
    if n is not None:
        me.polygons.foreach_set('use_smooth', np.ones(len(t), bool))
        me.normals_split_custom_set_from_vertices(np.asarray(n, np.float32))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def clean_tris(v, t):
    """Blender rejects triangles that use a vertex twice."""
    return t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]


def add_lights(level, groups=None, key='full', sky=True, only_key=False):
    """Real light sources. groups: None = everything as it looks at full brightness; -1 = steady only; 'rgb' = the three groups in R, G, B.
    key: 'full', 'bounce' (indirect only) or None."""
    import bpy
    sc = bpy.context.scene
    buckets = {}
    for e in () if only_key else level.store.emitters:
        if groups == -1 and e.group >= 0:
            continue
        if groups == 'rgb':
            if e.group < 0:
                continue
            c = np.zeros(3)
            gc = level.groups[e.group]['color']
            c[e.group] = float(e.color @ gc / max(gc @ gc, 1e-6))
        else:
            c = e.color * (level.groups[e.group]['max'] if e.group >= 0 and groups is None else 1.0)
        if e.kind == 'mesh':
            g = e.geo
            area = 0.5 * np.linalg.norm(g.face_normals(), axis=1).sum()
            flat = e.area is not None and abs(area - e.area) < 0.02 * area
            strength = e.light * math.pi / area * (1 if flat else math.pi)
            key_ = tuple(np.round(np.r_[c, strength], 4))
            buckets.setdefault(key_, []).append(g)
        else:
            lamp(sc, e.kind, e.pos, e.dir, c, e.light, e.cone, e.size)
    for (r, g_, b, s), geos in buckets.items():
        g = G.Geo.join(geos)
        ob = mesh_object('nh_glow', g.v, None, clean_tris(g.v, g.t), materials=[mats.light_material((r, g_, b), s)])
        ob.visible_camera = ob.visible_glossy = ob.visible_transmission = ob.visible_shadow = ob.visible_volume_scatter = False
    if key and level.key:
        k = level.key
        ob = lamp(sc, 'spot' if k['type'] == 'spot' else 'sun', k['pos'], G.unit(k['target'] - k['pos']), k['color'], k['intensity'], k['angle'] * 2, 0.06)
        if key == 'bounce':  # no direct light: that is drawn in real time
            nt = ob.data.node_tree
            if nt is None:
                ob.data.use_nodes = True
                nt = ob.data.node_tree
            em = next((n for n in nt.nodes if n.type == 'EMISSION'), None)
            if em is None:
                em = nt.nodes.new('ShaderNodeEmission')
                nt.links.new(em.outputs[0], (next((n for n in nt.nodes if n.type == 'OUTPUT_LIGHT'), None) or nt.nodes.new('ShaderNodeOutputLight')).inputs[0])
            lp, gt = nt.nodes.new('ShaderNodeLightPath'), nt.nodes.new('ShaderNodeMath')
            gt.operation = 'GREATER_THAN'
            gt.inputs[1].default_value = 1.5
            nt.links.new(lp.outputs['Ray Depth'], gt.inputs[0])
            nt.links.new(gt.outputs[0], em.inputs['Strength'])
            ob.data.cycles.use_multiple_importance_sampling = False
    w = bpy.data.worlds.new('nh_sky')
    sc.world = w
    if w.node_tree is None:
        w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    n = mats._N(nt)
    out, bg = n.add('ShaderNodeOutputWorld'), n.add('ShaderNodeBackground')
    n.link(bg.outputs[0], out.inputs[0])
    top, hor = level.sky_light
    top = np.zeros(3) if not sky or groups == 'rgb' else top
    if hor is not None and sky and groups != 'rgb':
        tc, sp = n.add('ShaderNodeTexCoord'), n.add('ShaderNodeSeparateXYZ')
        n.link(tc.outputs['Generated'], sp.inputs[0])
        f = n.math('POWER', n.math('SUBTRACT', 1.0, n.math('ABSOLUTE', sp.outputs[2]), clamp=True), 5.0)
        n.link(n.mix(f, tuple(top), tuple(hor)), bg.inputs[0])
    else:
        bg.inputs[0].default_value = (*top, 1)
    bg.inputs[1].default_value = 1.0


def lamp(sc, kind, pos, d, c, light, cone, size):
    import bpy
    from mathutils import Matrix, Vector
    L = bpy.data.lights.new('nh_lamp', {'point': 'POINT', 'spot': 'SPOT', 'sun': 'SUN'}[kind])
    L.color = [float(x) for x in np.clip(c, 0, None)]
    if kind == 'sun':
        L.energy, L.angle = light * math.pi, 0.01
    else:
        L.energy, L.shadow_soft_size = light * UNIT, max(size, 0.02)
    ob = bpy.data.objects.new('nh_lamp', L)
    if kind != 'point':
        ob.rotation_euler = Vector([float(x) for x in d]).to_track_quat('-Z', 'Y').to_euler()
        if kind == 'spot':
            L.spot_size, L.spot_blend = min(cone, math.pi), 0.35
    ob.location = [float(x) for x in pos]
    ob.visible_camera = False
    sc.collection.objects.link(ob)
    return ob


# ---------------------------------------------------------------- stand-ins for what other people make
@lru_cache(1)
def prop_defs():
    try:
        with open(os.path.join(mats.ASSETS, 'props', 'props.json')) as f:
            d = json.load(f)
        return d.get('props', d)
    except (OSError, ValueError):
        return {}


# built into the game (src/assets/greybox.ts), used when props.json has nothing better
_GREY = {'crate': (0.35, 0.35, 0.35), 'barrel': (0.29, 0.45, 0.29), 'chair': (0.22, 0.45, 0.22)}


def prop_types():
    return sorted({*prop_defs(), *_GREY})


def prop_half(type):
    """Half size in the game's axes: across, up, deep."""
    d = prop_defs().get(type)
    return tuple(d['half']) if d else _GREY.get(type, (0.25, 0.25, 0.25))


def prop_geos(type):
    """[(Geo, material, tint)] standing on the origin: good enough to judge a layout before the real props arrive."""
    B = lambda c, s, m='wood_dark', t=None, b=0.012: (G.box(s, b).moved((c[0], c[1], c[2] + s[2] / 2)), m, t)
    if type == 'crate':
        o = [B((0, 0, 0.02), (0.64, 0.64, 0.66), t='#8a7358')]
        o += [B((x, y, 0), (0.07, 0.07, 0.7), t='#6e5a44') for x in (-.315, .315) for y in (-.315, .315)]
        return o + [B((0, s * .33, z), (0.6, 0.03, 0.08), t='#6e5a44') for s in (-1, 1) for z in (0.0, 0.62)]
    if type == 'barrel':
        r = [(0.27, 0), (0.29, 0.02), (0.29, 0.28), (0.305, 0.3), (0.29, 0.32), (0.29, 0.58), (0.305, 0.6), (0.29, 0.62), (0.29, 0.88), (0.27, 0.9), (0, 0.88)]
        return [(G.lathe(r, 20, 0.006), 'metal_painted', '#b8431c')]
    if type in ('chair', 'stool'):
        o = [B((0, 0, 0.44), (0.4, 0.4, 0.035), t='#7a2a22')] + [B((x, y, 0), (0.03, 0.03, 0.44), 'metal_brushed') for x in (-.17, .17) for y in (-.17, .17)]
        return o + ([B((0, 0.185, 0.47), (0.38, 0.03, 0.42), t='#7a2a22')] if type == 'chair' else [])
    if type == 'table':
        return [B((0, 0, 0.7), (0.8, 0.8, 0.04)), (G.cylinder(0.035, 0.7, 10), 'metal_brushed', None), (G.cylinder(0.24, 0.03, 18), 'metal_brushed', None)]
    if type == 'bottle':
        return [(G.lathe([(0.034, 0), (0.036, 0.01), (0.036, 0.17), (0.013, 0.23), (0.013, 0.29), (0, 0.29)], 10), 'marble_black', '#6fae7f')]
    d = prop_defs().get(type)
    h = np.array(d['half'] if d else (0.25, 0.25, 0.25), float)
    return [B((0, 0, 0), (h[0] * 2, h[2] * 2, h[1] * 2), 'plaster', '#8890a0', 0.02)]


def hero_geos():
    """The Runner, roughly: pearl coat, dark legs, right height."""
    W, D = '#e9e6ee', '#1b1c26'
    o = [(G.tube([(s * 0.1, 0, 0.05), (s * 0.095, 0, 0.5), (s * 0.08, 0, 0.92)], 0.065, 8, scale=[0.7, 0.9, 1.1]), 'leather', D) for s in (-1, 1)]
    o += [(G.box((0.1, 0.26, 0.09), 0.03).moved((s * 0.1, -0.03, 0.045)), 'rubber', '#dfe3ea') for s in (-1, 1)]
    o.append((G.lathe([(0.23, 0.55), (0.2, 0.8), (0.165, 1.02), (0.19, 1.3), (0.2, 1.42), (0.1, 1.52), (0.075, 1.56)], 16, 0, 60).moved(scale=(1.05, 0.75, 1)), 'plaster', W))
    o += [(G.tube([(s * 0.2, 0, 1.43), (s * 0.27, 0.02, 1.16), (s * 0.24, -0.16, 0.98)], 0.052, 8, scale=[1.15, 1, 0.8]), 'plaster', W) for s in (-1, 1)]
    o.append((G.sphere(0.1, 14, 1.25).moved((0, -0.02, 1.675)), 'plaster', '#c79a80'))
    o.append((G.sphere(0.112, 14, 1.1).moved((0, 0.015, 1.705)), 'leather', '#8a5a4a'))
    return o


# ---------------------------------------------------------------- the whole level
def populate(level, hero=None, plain=False, loose=None):
    """Everything the player would see, with preview materials. plain = no materials, colours baked into the vertices (Workbench).
    loose = function (points, normals) -> light: only what is not in the lightmap, lit by that."""
    import bpy
    st = level.store
    solid = [p for p in st.parts if (p.kind == 'static' and loose is None) or p.kind.startswith('gate_')]
    used = sorted({p.mat for p in solid})
    groups = [(p.geo, p.mat, tile_uv(p)) for p in solid]
    extra = []
    for pr in st.props:
        for g, m, tint in prop_geos(pr.type):
            extra.append((pr.r, pr.pos, g, m, tint))
    if hero is not None:
        x, y, z, yaw = (*hero, 0, 0)[:4] if len(hero) < 4 else hero
        for g, m, tint in hero_geos():
            extra.append((G.rot_matrix(yaw), np.array([x, y, z], float), g, m, tint))
    for r, pos, g, m, tint in extra:
        mm = np.eye(4)
        mm[:3, :3], mm[:3, 3] = r, pos
        q = g.transformed(mm)
        q.c[:, :3] *= mats.color(tint)
        q.c[:, 3] = 0
        mi = mats.index(m)
        used = sorted({*used, mi})
        groups.append((q, mi, q.uv / mats.table()[mi]['metres']))
    if groups:
        g = G.Geo.join([a for a, _, _ in groups])
        uv = np.concatenate([u for a, _, u in groups if len(a.t)])
        slot = {m: i for i, m in enumerate(used)}
        idx = np.concatenate([np.full(len(a.t), slot[m]) for a, m, _ in groups if len(a.t)])
        if plain:
            mean = np.array([m['mean'] for m in mats.table()])
            vm = np.concatenate([np.full(len(a.v), m) for a, m, _ in groups if len(a.t)])
            c = np.c_[np.clip(mean[vm] * g.c[:, :3] * 1.6 + 0.02, 0, 1), np.ones(len(g.v))]
            mesh_object('nh_solid', g.v, g.n, g.t, None, {'col': c})
        else:
            cols = {'col': g.c} if loose is None else {'col': g.c, 'lit': np.c_[loose(g.v, g.n), np.ones(len(g.v))]}
            mesh_object('nh_solid', g.v, g.n, g.t, {'tile': uv}, cols, [mats.surface_material(m, None if loose is None else 'probes') for m in used], idx)
    if plain:
        ps = [p for p in st.parts if p.kind in ('emit', 'decal', 'glass')]
        if ps:
            g = G.Geo.join([p.geo for p in ps])
            mesh_object('nh_glow', g.v, g.n, clean_tris(g.v, g.t), None, {'col': np.c_[g.c[:, :3], np.ones(len(g.v))]})
        return
    flip = lambda uv: np.c_[uv[:, 0], 1 - uv[:, 1]]
    for name, sel, mat in (('nh_emit', lambda p: p.kind == 'emit' and p.fx not in (6, 7), mats.emission_material),
                           ('nh_screens', lambda p: p.kind == 'emit' and p.fx in (6, 7), mats.screen_material),
                           ('nh_decals', lambda p: p.kind == 'decal', lambda: mats.screen_material(True))):
        ps = [p for p in st.parts if sel(p)]
        if ps:
            g = G.Geo.join([p.geo for p in ps])
            ob = mesh_object(name, g.v, g.n, clean_tris(g.v, g.t), {'tile': flip(g.uv)}, {'col': g.c}, [mat()])
            if name != 'nh_decals':
                ob.visible_diffuse = ob.visible_shadow = False
    for mirror in (False, True):
        gs = [G.box(p.size[:1] + p.size[2:] + p.size[1:2], 0).transformed(np.block([[p.r, np.asarray(p.pos, float)[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]])) for p in st.panes if (p.kind == 'mirror') == mirror]
        if not mirror:
            gs += [p.geo for p in st.parts if p.kind == 'glass']
        if gs:
            g = G.Geo.join(gs)
            ob = mesh_object('nh_glass', g.v, None, g.t, materials=[mats.glass_material(mirror=mirror)])
            ob.visible_shadow = ob.visible_diffuse = mirror
