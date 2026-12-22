"""Editable .blend files: shared pieces (reading the game's packed models and maps), and whole levels (`L.main()` command `blend`)."""
import json
import math
import os
import struct
import subprocess
import tempfile
import numpy as np
from . import geo as G
from . import mats, scene

GLOW_PROP = 7.0  # content/render.json body.propGlow
README = 'READ ME'


# ---------------------------------------------------------------- the game's files
def plain_glb(src, tmp):
    """Path of the model without meshopt compression."""
    out = os.path.join(tmp, os.path.basename(src))
    r = subprocess.run(['node', os.path.join(os.path.dirname(__file__), 'unpack.mjs'), src, out], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'cannot unpack {src}:\n{r.stderr[-800:]}')
    return out


def glb_arrays(path):
    """{node name: ({attribute: float array}, triangles)} of a plain GLB whose nodes sit at the origin."""
    with open(path, 'rb') as f:
        b = f.read()
    n = struct.unpack('<I', b[12:16])[0]
    j, data = json.loads(b[20:20 + n]), b[28 + n:]
    kinds = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}

    def read(i):
        a = j['accessors'][i]
        v = j['bufferViews'][a['bufferView']]
        dt = np.dtype(kinds[a['componentType']])
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        st = v.get('byteStride') or k * dt.itemsize
        raw = np.lib.stride_tricks.as_strided(np.frombuffer(data, 'u1', offset=v.get('byteOffset', 0) + a.get('byteOffset', 0), count=(a['count'] - 1) * st + k * dt.itemsize), (a['count'], k * dt.itemsize), (st, 1))
        x = np.ascontiguousarray(raw).view(dt).reshape(a['count'], k)
        return x / np.iinfo(dt).max if a.get('normalized') else x

    out = {}
    for nd in j['nodes']:
        if 'mesh' in nd:
            p = j['meshes'][nd['mesh']]['primitives'][0]
            out[nd['name']] = ({k: read(i) for k, i in p['attributes'].items()}, read(p['indices']).reshape(-1, 3))
    return out


def picture(path, tmp, colour, size=None, alpha=False, jpeg=0):
    """Load one of the game's maps and pack it into the file as PNG (or JPEG), so that it opens anywhere."""
    import bpy
    from PIL import Image
    im = Image.open(path).convert('RGBA' if alpha else 'RGB')
    if size and im.width > size:
        im = im.resize((size, size), Image.LANCZOS)
    out = os.path.join(tmp, os.path.splitext(os.path.basename(path))[0] + ('.jpg' if jpeg else '.png'))
    im.save(out, **(dict(quality=jpeg, subsampling=0) if jpeg else dict(optimize=False, compress_level=9)))
    img = bpy.data.images.load(out, check_existing=False)
    img.name = os.path.basename(out)
    img.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    img.pack()
    img.filepath_raw = '//textures/' + os.path.basename(out)
    return img


def find(stem):
    return next((f'{stem}.{e}' for e in ('avif', 'webp', 'png') if os.path.exists(f'{stem}.{e}')), None)


def model_material(name, stem, tmp, glow=None, strength=GLOW_PROP, size=None, lit=False):
    """Principled material from the three maps every model of ours has: albedo; normal x, y + roughness; metal, glow, occlusion.
    glow = colour of the lights (None: they glow in their own albedo, as guns and props do). lit = also show the baked light
    that a level stores in the object's colour (how much) and its property light_side (where from)."""
    m, n = mats._tree(name)
    n.nt.nodes.clear()
    out, bs = n.add('ShaderNodeOutputMaterial', location=(500, 0)), n.add('ShaderNodeBsdfPrincipled', location=(200, 0))
    n.link(bs.outputs[0], out.inputs[0])
    tex = {}
    for suffix, y in (('albedo', 350), ('nrm', 0), ('mask', -350)):
        p = find(f'{stem}_{suffix}')
        if p:
            tex[suffix] = n.add('ShaderNodeTexImage', image=picture(p, tmp, suffix == 'albedo', size), location=(-1100, y), label={'albedo': 'colour', 'nrm': 'normal x, y | roughness', 'mask': 'metal | glow | occlusion'}[suffix])
    base = tex['albedo'].outputs[0] if 'albedo' in tex else (0.5, 0.5, 0.5, 1)
    n.put(base, bs.inputs['Base Color'])
    if 'nrm' in tex:
        s = n.add('ShaderNodeSeparateColor', location=(-800, 0))
        n.link(tex['nrm'].outputs[0], s.inputs[0])
        n.link(s.outputs[2], bs.inputs['Roughness'])
        n.link(normal_from_xy(n, s.outputs[0], s.outputs[1]), bs.inputs['Normal'])
    light = None
    if 'mask' in tex:
        s = n.add('ShaderNodeSeparateColor', location=(-800, -350))
        n.link(tex['mask'].outputs[0], s.inputs[0])
        n.link(s.outputs[0], bs.inputs['Metallic'])
        amount = n.math('MULTIPLY', s.outputs[1], strength)
        light = scaled(n, base if glow is None else (*glow, 1), amount)
    if lit:  # the probe light at the object's place, times its colour
        info = n.add('ShaderNodeObjectInfo', location=(-800, 600))
        side = n.add('ShaderNodeAttribute', attribute_type='OBJECT', attribute_name='light_side', location=(-1100, 800))
        dot = n.add('ShaderNodeVectorMath', operation='DOT_PRODUCT')
        n.link(side.outputs['Vector'], dot.inputs[0]), n.link(n.add('ShaderNodeNewGeometry').outputs['Normal'], dot.inputs[1])
        e = n.add('ShaderNodeVectorMath', operation='MULTIPLY')
        n.put(base, e.inputs[0]), n.link(scaled(n, info.outputs['Color'], n.math('MAXIMUM', n.math('ADD', dot.outputs['Value'], 1.0), 0.0)), e.inputs[1])
        e = scaled(n, e.outputs[0], switch(n))
        if light is not None:
            a = n.add('ShaderNodeVectorMath', operation='ADD')
            n.link(e, a.inputs[0]), n.link(light, a.inputs[1])
            e = a.outputs[0]
        light = e
    if light is not None:
        n.link(light, bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = 1.0
    m.cycles.emission_sampling = 'NONE'
    return m


def scaled(n, colour, amount):
    s = n.add('ShaderNodeVectorMath', operation='SCALE')
    if hasattr(colour, 'links'):
        n.link(colour, s.inputs[0])
    else:
        s.inputs[0].default_value = tuple(colour)[:3]
    n.put(amount, s.inputs['Scale'])
    return s.outputs[0]


def normal_from_xy(n, x01, y01, strength=1.0, uv=None):
    """The game stores two axes of the normal; the third follows from them."""
    x, y = n.math('MULTIPLY_ADD', x01, 2.0, -1.0), n.math('MULTIPLY_ADD', y01, 2.0, -1.0)
    z = n.math('SQRT', n.math('SUBTRACT', n.math('SUBTRACT', 1.0, n.math('MULTIPLY', x, x)), n.math('MULTIPLY', y, y), clamp=True))
    c, nm = n.add('ShaderNodeCombineColor'), n.add('ShaderNodeNormalMap')
    n.link(x01, c.inputs[0]), n.link(y01, c.inputs[1]), n.link(n.math('MULTIPLY_ADD', z, 0.5, 0.5), c.inputs[2])
    n.link(c.outputs[0], nm.inputs['Color'])
    n.put(strength, nm.inputs['Strength'])
    if uv:
        nm.uv_map = uv
    return nm.outputs[0]


def collection(name, parent=None, hidden=False):
    import bpy
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    root = parent or bpy.context.scene.collection
    if c.name not in root.children:
        root.children.link(c)
    c.hide_render = c.hide_viewport = hidden
    return c


def move(ob, col):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col.objects.link(ob)


def note(text):
    import bpy
    t = bpy.data.texts.get(README) or bpy.data.texts.new(README)
    t.clear()
    t.write(text)


def save(path):
    import bpy
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    for im in list(bpy.data.images):
        if not im.users:
            bpy.data.images.remove(im)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), compress=True, relative_remap=False)
    for extra in (path + '1',):
        if os.path.exists(extra):
            os.remove(extra)
    print(f'{path}  {os.path.getsize(path) / 1e6:.1f} MB', flush=True)
    return path


# ---------------------------------------------------------------- one switch for a whole level
def _driven(owner, prop, expr, index=-1):
    """owner.prop = expr(b), b = the scene's baked_light. Simple expressions run without 'auto-run scripts'."""
    import bpy
    d = (owner.driver_add(prop) if index < 0 else owner.driver_add(prop, index)).driver
    d.type = 'SCRIPTED'
    v = d.variables.new()
    v.name, v.type = 'b', 'SINGLE_PROP'
    v.targets[0].id_type, v.targets[0].id = 'SCENE', bpy.context.scene
    v.targets[0].data_path = '["baked_light"]'
    d.expression = expr


def make_switch():
    import bpy
    sc = bpy.context.scene
    sc['baked_light'] = 1.0
    sc.id_properties_ui('baked_light').update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0, description='1: light as baked for the game. 0: lit live by the lamps in this file')
    g = bpy.data.node_groups.new('Baked light switch', 'ShaderNodeTree')
    g.interface.new_socket('Value', in_out='OUTPUT', socket_type='NodeSocketFloat')
    v, o = g.nodes.new('ShaderNodeValue'), g.nodes.new('NodeGroupOutput')
    v.name = 'baked'
    g.links.new(v.outputs[0], o.inputs[0])
    v.outputs[0].default_value = 1.0
    _driven(v.outputs[0], 'default_value', 'b')


def switch(n):
    import bpy
    return n.add('ShaderNodeGroup', node_tree=bpy.data.node_groups['Baked light switch']).outputs[0]


def make_baked_group(level, dir_, data, tmp):
    """Node group with the lightmap, the three animated light groups and their colours: one place for all surfaces."""
    import bpy
    g = bpy.data.node_groups.new('Baked light', 'ShaderNodeTree')
    g.interface.new_socket('Light', in_out='OUTPUT', socket_type='NodeSocketColor')
    n = mats._N(g)
    uv = n.add('ShaderNodeUVMap', uv_map='lightmap', location=(-1300, 0)).outputs[0]
    lm, e = data['lightmap'], None
    for key, rng, y in (('base', lm['range'], 200), ('groups', lm['groupRange'], -200)):
        t = n.add('ShaderNodeTexImage', image=picture(os.path.join(dir_, lm[key]), tmp, False), interpolation='Cubic', extension='EXTEND', location=(-1100, y), label={'base': 'steady light: sqrt(E / range)', 'groups': 'three animated groups in R, G, B'}[key])
        n.link(uv, t.inputs[0])
        sq = n.add('ShaderNodeVectorMath', operation='MULTIPLY', location=(-800, y))
        n.link(t.outputs[0], sq.inputs[0]), n.link(t.outputs[0], sq.inputs[1])
        v = scaled(n, sq.outputs[0], rng)
        if key == 'base':
            e = v
            continue
        sp = n.add('ShaderNodeSeparateXYZ', location=(-450, y))
        n.link(v, sp.inputs[0])
        for gr in data['groups']:
            c = n.add('ShaderNodeRGB', location=(-450, y - 200 * (gr['channel'] + 1)), label=f"group {gr['channel']}: {gr['mode']}")
            c.outputs[0].default_value = (*[x * gr['max'] for x in gr['color']], 1)
            a = n.add('ShaderNodeVectorMath', operation='ADD')
            n.link(e, a.inputs[0]), n.link(scaled(n, c.outputs[0], sp.outputs[gr['channel']]), a.inputs[1])
            e = a.outputs[0]
    # gates, prints and parts that were never baked: light from the probes, kept in the colour attribute `probe`
    u = n.add('ShaderNodeSeparateXYZ', location=(-1100, 500))
    n.link(uv, u.inputs[0])
    e = n.mix(n.math('LESS_THAN', u.outputs[0], 0.0), e, n.attr('probe').outputs['Color'])
    o = n.add('NodeGroupOutput', location=(400, 0))
    n.link(scaled(n, e, switch(n)), o.inputs[0])


def level_materials(used, tmp):
    """The surface layers as Principled materials with the game's 1K textures and water, plus glowing, printed and glass ones."""
    import bpy
    out = {}
    for i in used:
        m = mats.table()[i]
        paths = {}
        for k, colour in (('albedo', True), ('nrm', False)):
            src = os.path.join(mats.TEX, os.path.basename(m[k] or '-').rsplit('_', 1)[0] + '.avif')
            if os.path.exists(src):
                paths[k] = picture(src, tmp, colour, 1024, jpeg=93)
        mt = mats.surface_material(i, packed=paths)
        mt.name = m['name']
        bs = next(x for x in mt.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
        n = mats._N(mt.node_tree)
        if bpy.data.node_groups.get('Baked light'):
            e = n.add('ShaderNodeVectorMath', operation='MULTIPLY')
            n.link(bs.inputs['Base Color'].links[0].from_socket, e.inputs[0])
            n.link(n.add('ShaderNodeGroup', node_tree=bpy.data.node_groups['Baked light']).outputs[0], e.inputs[1])
            n.link(e.outputs[0], bs.inputs['Emission Color'])
            n.put(1.0 - m['metal'], bs.inputs['Emission Strength'])
            mt.cycles.emission_sampling = 'NONE'
        out[i] = mt
    return out


def _light_prints(mt):
    import bpy
    n = mats._N(mt.node_tree)
    bs = next(x for x in mt.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    e = n.add('ShaderNodeVectorMath', operation='MULTIPLY')
    n.link(bs.inputs['Base Color'].links[0].from_socket, e.inputs[0])
    n.link(n.add('ShaderNodeGroup', node_tree=bpy.data.node_groups['Baked light']).outputs[0], e.inputs[1])
    n.link(e.outputs[0], bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value = 1.0
    mt.cycles.emission_sampling = 'NONE'


def _quiet(mt):
    """Glowing things are only seen: their light comes from the stand-ins, some of which sit inside the glass. So they must not block
    that light, nor add a second helping through bounces."""
    n = mats._N(mt.node_tree)
    em, out = (next(x for x in mt.node_tree.nodes if x.type == k) for k in ('EMISSION', 'OUTPUT_MATERIAL'))
    lp, mx, clear = n.add('ShaderNodeLightPath'), n.add('ShaderNodeMixShader'), n.add('ShaderNodeBsdfTransparent')
    n.link(n.math('MAXIMUM', lp.outputs['Is Camera Ray'], n.math('MAXIMUM', lp.outputs['Is Glossy Ray'], lp.outputs['Is Transmission Ray'])), mx.inputs[0])
    n.link(clear.outputs[0], mx.inputs[1]), n.link(em.outputs[0], mx.inputs[2]), n.link(mx.outputs[0], out.inputs[0])
    return mt


# ---------------------------------------------------------------- a whole level
def _match(level, parts, dir_, tmp):
    """Lightmap coordinates of the installed level for our vertices, found by place, normal and texture coordinate: works for
    whatever bake is installed, wherever it was made. Returns {id(part): (n, 2) or nan}, share found."""
    from scipy.spatial import cKDTree
    glb = glb_arrays(plain_glb(os.path.join(dir_, 'level.glb'), tmp))
    out, seen, hit = {}, 0, 0
    key = lambda p, n, uv: np.c_[p, n * 0.05, uv * 0.1]
    for chunk in sorted({p.chunk for p in parts}):
        ps = [p for p in parts if p.chunk == chunk]
        a = glb.get(f'static_{chunk}', (None,))[0]
        if a is None:
            continue
        tree = cKDTree(key(np.stack([a['POSITION'][:, 0], -a['POSITION'][:, 2], a['POSITION'][:, 1]], 1), np.stack([a['NORMAL'][:, 0], -a['NORMAL'][:, 2], a['NORMAL'][:, 1]], 1), a['TEXCOORD_0'] * (1, -1)))
        for p in ps:
            d, i = tree.query(key(p.geo.v, p.geo.n, scene.tile_uv(p)))
            uv = np.where((d < 0.006)[:, None], a['TEXCOORD_1'][np.minimum(i, len(a['TEXCOORD_1']) - 1)] * (1, -1) + (0, 1), np.nan)
            out[id(p)] = uv
        seen += len(a['POSITION'])
        ours = cKDTree(np.concatenate([key(p.geo.v, p.geo.n, scene.tile_uv(p)) for p in ps]))
        hit += int((ours.query(tree.data)[0] < 0.006).sum())
    return out, hit / max(seen, 1)


class Probes:
    """Baked light in mid-air, from the installed probe volume: what the game uses for everything without a lightmap."""

    def __init__(self, dir_, data):
        d = data['probes']
        nx, ny, nz = d['dims']
        self.v = np.fromfile(os.path.join(dir_, d['file']), '<f2').astype(float).reshape(4, nz, ny, nx, 4)
        self.lo, self.step = np.array(d['min']), np.array(d['step'])
        self.groups = np.array([np.array(g['color']) * g['max'] for g in data['groups']])

    def _read(self, p):
        from scipy.ndimage import map_coordinates
        q = np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1)
        at = ((q - self.lo) / self.step).T[::-1]
        return np.stack([np.stack([map_coordinates(self.v[i, ..., k], at, order=1, mode='nearest') for k in range(4)], -1) for i in range(4)])

    def on(self, p, n):
        """Light arriving at points p on surfaces facing n."""
        s = self._read(p + n * 0.14)
        k = np.c_[np.ones(len(n)), n[:, 0], n[:, 2], -n[:, 1]]
        return np.maximum(np.stack([(s[i] * k).sum(1) for i in range(3)], 1), 0) + np.maximum(s[3, :, :3], 0) @ self.groups

    def at(self, p):
        """(colour, which way it leans) at one point."""
        s = self._read(np.asarray(p, float)[None])[:, 0]
        c = np.maximum(s[:3, 0], 0) + np.maximum(s[3, :3], 0) @ self.groups
        lean = s[:3, 1:].sum(0) / max(c.sum(), 1e-6)
        return c, np.array([lean[0], -lean[2], lean[1]])


def level_file(level, path=None, installed=None):
    """Save the level as an editable Blender file."""
    import bpy
    from mathutils import Matrix, Vector
    path = path or f'/tmp/nh/blend/{level.id}.blend'
    dir_ = installed or os.path.join(mats.ASSETS, 'levels', level.id)
    baked = os.path.exists(os.path.join(dir_, 'level.json'))
    st = level.store
    with tempfile.TemporaryDirectory() as tmp:
        sc = scene.boot()
        make_switch()
        data, luv, share = None, {}, 0.0
        static = [p for p in st.parts if p.kind == 'static']
        if baked:
            with open(os.path.join(dir_, 'level.json')) as f:
                data = json.load(f)
            luv, share = _match(level, static, dir_, tmp)
            make_baked_group(level, dir_, data, tmp)
            probes = Probes(dir_, data)
        else:
            sc['baked_light'] = 0.0
        solid = [p for p in st.parts if p.kind == 'static' or p.kind.startswith('gate_')]
        ms = level_materials(sorted({p.mat for p in solid}), tmp)
        atlas = mats.atlas()[1]
        pic = picture(atlas, tmp, True, alpha=True) if atlas else None
        extra = {'emit': _quiet(mats.emission_material()), 'screen': _quiet(mats.screen_material(picture=pic)), 'decal': mats.screen_material(True, picture=pic), 'glass': mats.glass_material(), 'mirror': mats.glass_material(mirror=True)}
        if baked:
            _light_prints(extra['decal'])
        for k, v in extra.items():
            v.name = {'emit': 'neon', 'screen': 'lit signage', 'decal': 'printed signage', 'glass': 'glass', 'mirror': 'mirror'}[k]
        root = collection(level.title)
        slot_of = lambda p: ms[p.mat] if p.kind == 'static' or p.kind.startswith('gate_') else extra['screen'] if p.kind == 'emit' and p.fx in (6, 7) else extra[p.kind]
        # one object for everything a single call in the level script made
        groups = {}
        for p in st.parts:
            if len(p.geo.t):
                gate = p.kind if p.kind.startswith('gate_') else None
                groups.setdefault((gate or p.chunk, getattr(p, 'who', None) or ('x', 'part', '')), []).append(p)
        count = 0
        for (place, who), ps in groups.items():
            slots = list(dict.fromkeys(slot_of(p) for p in ps))
            g = G.Geo.join([p.geo for p in ps])
            tile, light = [], []
            for p in ps:
                if p.kind == 'static' or p.kind.startswith('gate_'):
                    tile.append(scene.tile_uv(p))
                else:
                    tile.append(np.c_[p.geo.uv[:, 0], 1 - p.geo.uv[:, 1]] if p.kind == 'decal' or p.fx in (6, 7) else p.geo.uv)
                light.append(luv.get(id(p), np.full((len(p.geo.v), 2), np.nan)))
            light = np.concatenate(light)[g.t]
            light[np.isnan(light).any((1, 2))] = -1.0  # parts nobody sees own no texels
            foot = np.array([*(g.lo[:2] + g.hi[:2]) / 2, g.lo[2]])
            idx = np.concatenate([np.full(len(p.geo.t), slots.index(slot_of(p))) for p in ps])
            main = max(ps, key=lambda p: len(p.geo.t))
            what = who[1] if who[1] not in ('box', 'span', 'slab', 'add', 'prism', 'mesh', 'sweep', 'tube', 'cylinder', 'part') else f'{mats.NAMES[main.mat] if main.kind == "static" else main.kind} {who[1]}'
            name = f'{who[2]}: {what}' if who[2] else what
            uvs = {'tile': np.concatenate(tile)[g.t]}
            if baked:
                uvs['lightmap'] = light
            cols = {'col': g.c}
            if baked:
                lost = np.zeros(len(g.v), bool)
                lost[g.t[(light < 0).any((1, 2))]] = True
                if lost.any() and any(p.kind != 'emit' for p in ps):
                    cols['probe'] = np.c_[np.zeros((len(g.v), 3)), np.ones(len(g.v))]
                    cols['probe'][lost, :3] = probes.on(g.v[lost], g.n[lost])
            ob = scene.mesh_object(name[:60], g.v - foot, g.n, g.t, uvs, cols, slots, idx)
            ob.location = foot
            move(ob, collection(place.replace('gate_', 'gate '), root))
            count += 1
        for i, p in enumerate(st.panes):
            g = G.box((p.size[0], p.size[2], p.size[1]), 0)
            ob = scene.mesh_object(f'{p.kind} {p.id}', g.v, None, g.t, materials=[extra['mirror' if p.kind == 'mirror' else 'glass']])
            ob.matrix_world = Matrix(np.block([[p.r, np.asarray(p.pos, float)[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]).tolist())
            ob.visible_shadow = False
            move(ob, collection('breakable glass', root))
        _props(level, root, tmp, probes.at if baked else None)
        # lamps: exactly what the baker used
        before = set(bpy.data.objects)
        scene.add_lights(level)
        lamps, glows = collection('lamps', root), collection('light stand-ins', root)
        for ob in set(bpy.data.objects) - before:
            if ob.type == 'LIGHT':
                L = ob.data
                kind = {'POINT': 'lamp', 'SPOT': 'spot', 'SUN': 'sun'}[L.type]
                key = level.key is not None and (Vector(level.key['pos'].tolist()) - ob.location).length < 1e-3
                ob.name = L.name = 'KEY LIGHT (live in the game)' if key else f'{kind} {_hex(L.color)}'
                move(ob, root if key else lamps)
                if not key:
                    _driven(L, 'energy', f'{L.energy:.5g} * (1 - b)')
            else:
                mt = ob.data.materials[0]
                em = next(x for x in mt.node_tree.nodes if x.type == 'EMISSION')
                ob.name = mt.name = f'glow {_hex(em.inputs[0].default_value)}'
                ob.display_type = 'WIRE'
                ob.hide_select = True
                _driven(em.inputs[1], 'default_value', f'{em.inputs[1].default_value:.5g} * (1 - b)')
                move(ob, glows)
        bg = next(x for x in sc.world.node_tree.nodes if x.type == 'BACKGROUND')
        n = mats._N(sc.world.node_tree)
        n.link(n.math('SUBTRACT', 1.0, n.math('MULTIPLY', n.add('ShaderNodeLightPath').outputs['Is Diffuse Ray'], switch(n))), bg.inputs[1])
        sc.world.name = 'night sky'
        cams = collection('cameras', root)
        for name, v in level.views.items():
            c = bpy.data.objects.new(name, bpy.data.cameras.new(name))
            c.location = v['cam'].tolist()
            c.rotation_euler = Vector((v['target'] - v['cam']).tolist()).to_track_quat('-Z', 'Y').to_euler()
            c.data.sensor_fit, c.data.angle, c.data.clip_start, c.data.clip_end = 'VERTICAL', math.radians(v['fov']), 0.05, 400
            cams.objects.link(c)
            sc.camera = sc.camera or c
        _gameplay(level, root)
        r, cy = sc.render, sc.cycles
        r.resolution_x, r.resolution_y = 1912, 880
        cy.samples, cy.use_denoising, cy.use_adaptive_sampling, cy.transparent_max_bounces = 64, True, True, 16
        cy.sample_clamp_indirect, cy.use_light_tree = 4.0, True
        try:  # with the light baked, bounces would count it twice
            cy.diffuse_bounces = 0
            _driven(cy, 'diffuse_bounces', '3 * (1 - b)')
        except (TypeError, AttributeError):
            pass
        sc.view_settings.view_transform = 'AgX'
        sc.view_settings.exposure = round(math.log2(max(level.exposure, 1e-3)) + 1.5, 2)  # the haze that brightens the game's picture is missing here
        note(_LEVEL_NOTE.format(title=level.title, sub=level.subtitle, objects=count, baked='1 (as baked for the game)' if baked else '0 (no bake was installed when this was saved)'))
        save(path)
    print(f'  {count} objects, {sum(len(p.geo.t) for p in st.parts)} triangles, {len(st.emitters)} lamps, {len(level.views)} cameras' + (f'; {share * 100:.1f}% of the baked vertices found their place' if baked else '; no baked light'), flush=True)
    if baked and share < 0.98:
        print(f'  ! The level script has changed since the installed bake: {(1 - share) * 100:.0f}% of that bake no longer fits, and changed parts show only rough light while baked_light is 1. Save this file again after the next bake.', flush=True)
    level._scene = None
    return path


def _hex(c):
    v = np.clip(mats.linear_to_srgb(np.asarray(c, float)[:3] / max(max(c[:3]), 1e-6)), 0, 1)
    return '#' + ''.join(f'{int(round(x * 255)):02x}' for x in v)


def _props(level, root, tmp, light):
    import bpy
    from mathutils import Matrix
    if not level.store.props:
        return
    col, defs = collection('props', root), scene.prop_defs()
    meshes = import_models(os.path.join(mats.ASSETS, 'props', 'props.glb'), tmp)
    mt = model_material('props', os.path.join(mats.ASSETS, 'props', 'props'), tmp, lit=True, size=1024)
    from .export import prop_centre
    for p in level.store.props:
        me = meshes.get(defs.get(p.type, {}).get('mesh'))
        if me is None:
            continue
        if not me.materials or me.materials[0] is not mt:
            me.materials.clear()
            me.materials.append(mt)
        ob = bpy.data.objects.new(p.type, me)
        c = prop_centre(p)
        ob.matrix_world = Matrix(np.block([[p.r, np.asarray(c, float)[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]).tolist())
        much, side = light(c) if light else (np.ones(3), np.zeros(3))
        ob.color, ob['light_side'] = (*much.tolist(), 1), side.tolist()
        col.objects.link(ob)
    for me in meshes.values():
        if not me.users:
            bpy.data.meshes.remove(me)


def import_models(glb, tmp):
    """{node name: mesh} in Blender axes with the game's origin."""
    import bpy
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=plain_glb(glb, tmp), disable_bone_shape=True)
    out = {}
    for o in set(bpy.data.objects) - before:
        if o.type == 'MESH':
            o.data.transform(o.matrix_world)
            o.data.name = o.name
            out[o.name] = o.data
            o.data.use_fake_user = False
            o.data.materials.clear()
    for o in set(bpy.data.objects) - before:
        bpy.data.objects.remove(o)
    for m in [m for m in bpy.data.materials if not m.users]:
        bpy.data.materials.remove(m)
    return out


def _gameplay(level, root):
    """Where things happen: hidden until you want it."""
    import bpy
    from .plan import corners
    col = collection('gameplay (hidden)', root)

    def empty(name, pos, d=None, kind='SINGLE_ARROW', size=0.6):
        o = bpy.data.objects.new(name, None)
        o.empty_display_type, o.empty_display_size = kind, size
        o.location = np.asarray(pos, float).tolist()
        if d is not None:
            from mathutils import Vector
            o.rotation_euler = Vector(np.asarray(d, float).tolist()).to_track_quat('Z', 'Y').to_euler()
        col.objects.link(o)

    if level.start_at:
        empty('START', level.start_at.pos, level.start_at.dir, size=1.2)
    if level.exit_at:
        empty('EXIT', level.exit_at.pos, None, 'SPHERE', level.exit_at.radius)
    for s in level.store.spawns:
        empty(f'spawn {s.id}', s.pos, s.dir)
    for s in level.store.covers:
        empty(f'cover {s.height}', s.pos, s.dir, size=0.35)
    for s in level.store.pickups:
        empty(f'pickup {s.kind}', s.pos, None, 'CUBE', 0.2)
    boxes = [(b.c, corners(b)) for b in level.store.boxes]
    faces = np.array([(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    if boxes:
        v = np.concatenate([c for _, c in boxes])
        f = np.concatenate([faces + 8 * i for i in range(len(boxes))])
        me = bpy.data.meshes.new('colliders')
        me.from_pydata(v.tolist(), [], f.tolist())
        o = bpy.data.objects.new('colliders', me)
        o.display_type, o.hide_render = 'WIRE', True
        col.objects.link(o)
    for e in level.encounters:
        o = bpy.data.objects.new(f"trigger {e['id']}: {e['title']}", None)
        o.empty_display_type, o.empty_display_size = 'CUBE', 1.0
        o.location, o.scale = ((e['lo'] + e['hi']) / 2).tolist(), ((e['hi'] - e['lo']) / 2).tolist()
        col.objects.link(o)
    col.hide_viewport = col.hide_render = True


_LEVEL_NOTE = """NEON HEAT: SLOWBURN - {title} - {sub}
{objects} objects, sorted into collections by area. An object's name says which part of the level script made it.

ONE SWITCH FOR THE LIGHT
  Scene properties > Custom Properties > baked_light, now {baked}
  1  surfaces show the light that was baked for the game (UV layer "lightmap"). Quick, and close to the game.
     Shadows and glows stay where they were when you move something.
  0  everything is lit live by the lamps in this file: use it after editing. Render with Cycles.
     The first frame takes a while: this is what the baker does too.
  Lamps: collections "lamps" and "light stand-ins" (invisible meshes that shine like neon). KEY LIGHT is live either way.

MATERIALS
  UV layer "tile" is the repeating texture. Colour attribute "col": tint in RGB, how wet it is in alpha.
  Textures are inside this file. File > External Data > Unpack writes them out.

ONLY APPROXIMATE HERE
  Fog, light shafts, bloom, rain, ripples and the game's own film look are not in this file (view transform: AgX).
  Flickering, pulsing and beating lights stand still at full brightness. LED floors, tickers and equalisers are plain glow.
  Puddles use the game's rule with a different noise, so they lie elsewhere. Props show the baked light of one
  point each. Exposure is raised by 1.5 stops to make up for the missing haze.

GAMEPLAY
  Collection "gameplay (hidden)": colliders, spawns, cover, triggers.
  Changes here do not flow back into the game: levels are built from apps/slowburn/blender/levels/*.py.
"""
