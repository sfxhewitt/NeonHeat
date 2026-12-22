"""The game's materials, as Cycles sees them. Reads public/assets/textures; falls back to plain colours without it."""
import json
import os
from functools import lru_cache
import numpy as np

APP = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
ASSETS = os.path.join(APP, 'public', 'assets')
TEX = os.path.join(ASSETS, 'textures')
CACHE = '/tmp/nh/kit/cache'
NAMES = ['asphalt', 'concrete', 'concrete_panel', 'paving', 'brick', 'metal_painted', 'metal_brushed', 'metal_plate', 'corrugated',
         'marble_black', 'marble_white', 'wood_dark', 'velvet', 'tiles', 'plaster', 'carpet', 'rubber', 'brass', 'gravel', 'leather']
# name: linear albedo, roughness, metal, metres, wetness, surface (used until the real textures exist)
_PLAIN = {
    'asphalt': ((.035, .036, .042), .85, 0, 3, .95, 'asphalt'), 'concrete': ((.22, .21, .21), .8, 0, 3, .7, 'concrete'),
    'concrete_panel': ((.27, .27, .28), .7, 0, 3.6, .55, 'concrete'), 'paving': ((.14, .14, .15), .7, 0, 2.8, .9, 'concrete'),
    'brick': ((.19, .085, .06), .85, 0, 2.3, .55, 'concrete'), 'metal_painted': ((.55, .55, .55), .45, 0, 2, .35, 'metal'),
    'metal_brushed': ((.55, .56, .58), .35, 1, 1.2, .2, 'metal'), 'metal_plate': ((.32, .33, .35), .5, .9, 1.2, .7, 'metal'),
    'corrugated': ((.4, .42, .44), .5, .8, 1.6, .4, 'metal'), 'marble_black': ((.012, .012, .015), .1, 0, 3, .25, 'marble'),
    'marble_white': ((.72, .71, .69), .14, 0, 3, .25, 'marble'), 'wood_dark': ((.09, .05, .03), .5, 0, 1.6, .3, 'wood'),
    'velvet': ((.4, .4, .4), .95, 0, 1.5, .05, 'fabric'), 'tiles': ((.6, .62, .62), .18, 0, 1.2, .45, 'tile'),
    'plaster': ((.5, .48, .45), .9, 0, 2.6, .45, 'concrete'), 'carpet': ((.3, .3, .3), 1, 0, 1.5, .1, 'fabric'),
    'rubber': ((.02, .02, .022), .7, 0, 1, .5, 'plastic'), 'brass': ((.72, .5, .2), .32, 1, 1.2, .15, 'metal'),
    'gravel': ((.2, .19, .18), .95, 0, 1.8, .8, 'dirt'), 'leather': ((.08, .06, .055), .5, 0, 1, .1, 'fabric'),
}


def srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, float), 0, None)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


NAMED = {
    'magenta': '#ff2bd6', 'cyan': '#2bf0ff', 'acid': '#e6ff2b', 'red': '#ff3b4e', 'amber': '#ffa22b', 'warm': '#ffc98a', 'lantern': '#ff7a3c',
    'white': '#ffffff', 'cold': '#cfe4ff', 'violet': '#8a3bff', 'blue': '#3b6bff', 'green': '#3bff9a', 'pink': '#ff6fb5', 'moon': '#9db8ff', 'gold': '#ffd27a',
}


def color(c):
    """'#rrggbb' or a palette name (both sRGB), or a linear (r, g, b) as it is."""
    if c is None:
        return np.ones(3)
    if isinstance(c, str):
        c = NAMED.get(c, c)
        h = c.lstrip('#')
        if len(h) == 3:
            h = ''.join(x * 2 for x in h)
        return srgb_to_linear([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    a = np.asarray(c, float).ravel()
    return np.full(3, a[0]) if a.size == 1 else a[:3].copy()


def _png(src, size):
    """Textures arrive as AVIF: keep small PNG copies for Blender."""
    from PIL import Image
    os.makedirs(CACHE, exist_ok=True)
    dst = os.path.join(CACHE, f'{os.path.splitext(os.path.basename(src))[0]}_{size}.png')
    if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
        im = Image.open(src).convert('RGB')
        if im.width != size:
            im = im.resize((size, size), Image.LANCZOS)
        tmp = f'{dst}.{os.getpid()}.png'
        im.save(tmp)
        os.replace(tmp, dst)
    return dst


@lru_cache(1)
def table():
    """[{name, metal, metres, normal, wetness, surface, mean (linear albedo), rough, albedo, nrm}] in layer order."""
    from PIL import Image
    real = {}
    try:
        with open(os.path.join(TEX, 'materials.json')) as f:
            d = json.load(f)
        real = {m['name']: m for m in (d['layers'] if isinstance(d, dict) else d)}
    except (OSError, ValueError, KeyError):
        pass
    out = []
    for name in NAMES:
        a, r, metal, metres, wetness, surface = _PLAIN[name]
        m = {'name': name, 'metal': metal, 'metres': metres, 'normal': 1.0, 'wetness': wetness, 'surface': surface, 'mean': np.array(a, float), 'rough': r, 'albedo': None, 'nrm': None}
        q = real.get(name)
        if q:
            m.update({k: q[k] for k in ('metal', 'metres', 'normal', 'wetness', 'surface') if k in q})
            pa, pn = (os.path.join(TEX, q.get(k) or '-') for k in ('albedo', 'nrm'))
            try:
                m['albedo'], m['nrm'] = _png(pa, 1024), _png(pn, 1024)
                small = np.asarray(Image.open(_png(pa, 64)), float) / 255
                m['mean'] = srgb_to_linear(small).reshape(-1, 3).mean(0)
                m['rough'] = float(np.asarray(Image.open(_png(pn, 64)), float)[..., 2].mean() / 255)
            except OSError:
                m['albedo'] = m['nrm'] = None
        out.append(m)
    return out


def index(mat):
    if isinstance(mat, (int, np.integer)):
        return int(mat)
    if mat not in NAMES:
        raise ValueError(f'no material {mat!r}: pick one of {", ".join(NAMES)}')
    return NAMES.index(mat)


@lru_cache(1)
def atlas():
    """Signage regions {name: {u0, v0, u1, v1, kind}} plus the picture path, or ({}, None) until TEX delivers."""
    try:
        with open(os.path.join(TEX, 'signage.json')) as f:
            d = json.load(f)
        d = d.get('regions', d)
        for ext in ('png', 'avif', 'webp'):
            p = os.path.join(TEX, f'signage.{ext}')
            if os.path.exists(p):
                return {k: v for k, v in d.items() if isinstance(v, dict) and 'u0' in v}, p
    except (OSError, ValueError):
        pass
    return {}, None


# ---------------------------------------------------------------- Cycles nodes
def _tree(name):
    import bpy
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, _N(m.node_tree)


class _N:
    """A little shorthand for building node trees."""

    def __init__(self, nt):
        self.nt = nt

    def add(self, kind, **kw):
        n = self.nt.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.nt.links.new(a, b)

    def put(self, v, sock):
        if hasattr(v, 'links'):
            self.nt.links.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=0.0, c=None, clamp=False):
        n = self.add('ShaderNodeMath', operation=op, use_clamp=clamp)
        self.put(a, n.inputs[0]), self.put(b, n.inputs[1])
        if c is not None:
            self.put(c, n.inputs[2])
        return n.outputs[0]

    def mix(self, f, a, b, mode='MIX'):
        n = self.add('ShaderNodeMix', data_type='RGBA', blend_type=mode)
        s = [i for i in n.inputs if i.enabled]
        self.put(f, s[0])
        for v, i in ((a, s[1]), (b, s[2])):
            self.put((*v, 1.0) if isinstance(v, (tuple, list, np.ndarray)) and len(v) == 3 else v, i)
        return next(o for o in n.outputs if o.enabled)

    def attr(self, name):
        return self.add('ShaderNodeAttribute', attribute_name=name)

    def image(self, path, uv, data=False, ext='REPEAT', interp='Linear'):
        import bpy
        img = path
        if isinstance(path, str):
            img = bpy.data.images.load(path, check_existing=True)
            img.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
        n = self.add('ShaderNodeTexImage', image=img, extension=ext, interpolation=interp)
        self.link(uv, n.inputs['Vector'])
        return n


def surface_material(i, light=None, packed=None):
    """Material of a layer in previews: attributes `col` (tint, wetness) and UV map `tile`, with the water model of the game's shader.
    light = (lightmap image, group image, three group colours): read the baked light instead of tracing it; only mirrors and the
    key light are traced then. light = 'probes': the same for loose things, whose light sits in the vertex colour `lit`.
    packed = {albedo, nrm}: use these pictures instead of the files in the cache."""
    m = {**table()[i], **({'albedo': packed.get('albedo'), 'nrm': packed.get('nrm')} if packed is not None else {})}
    mt, n = _tree(('nh_game_' if light else 'nh_') + m['name'])
    out = n.add('ShaderNodeOutputMaterial')
    col = n.attr('col')
    a = n.math('MULTIPLY', col.outputs['Alpha'], m['wetness'])
    rough, normal = m['rough'], None
    geo = n.add('ShaderNodeNewGeometry')
    up = n.add('ShaderNodeSeparateXYZ')
    n.link(geo.outputs['Normal'], up.inputs[0])
    # where water stands: the same thresholds as wetness() in render/glsl/surface.ts
    ns = n.add('ShaderNodeTexNoise', noise_dimensions='2D')
    ns.inputs['Scale'].default_value, ns.inputs['Detail'].default_value = 0.75, 3.0
    n.link(geo.outputs['Position'], ns.inputs['Vector'])
    flat = n.math('MULTIPLY_ADD', up.outputs[2], 5.9, -4.7, clamp=True)
    d = n.math('SUBTRACT', ns.outputs[0], n.math('MULTIPLY_ADD', a, -0.56, 1.0))
    puddle = n.math('MULTIPLY', flat, n.math('MULTIPLY_ADD', d, 7.1, 0.07, clamp=True))
    film = n.math('MULTIPLY', flat, n.math('MULTIPLY_ADD', d, 4.5, 0.73, clamp=True))
    damp = n.math('MULTIPLY', a, n.math('MULTIPLY_ADD', film, 0.12, 0.88))
    if m['albedo']:
        uv = n.add('ShaderNodeUVMap', uv_map='tile').outputs[0]
        base = n.image(m['albedo'], uv).outputs[0]
        nrm = n.add('ShaderNodeSeparateColor')
        n.link(n.image(m['nrm'], uv, True).outputs[0], nrm.inputs[0])
        rough = nrm.outputs[2]
        x = n.math('MULTIPLY_ADD', nrm.outputs[0], 2.0, -1.0)
        y = n.math('MULTIPLY_ADD', nrm.outputs[1], 2.0, -1.0)
        z = n.math('SQRT', n.math('SUBTRACT', n.math('SUBTRACT', 1.0, n.math('MULTIPLY', x, x)), n.math('MULTIPLY', y, y), clamp=True))
        cb = n.add('ShaderNodeCombineColor')
        n.link(nrm.outputs[0], cb.inputs[0]), n.link(nrm.outputs[1], cb.inputs[1]), n.link(n.math('MULTIPLY_ADD', z, 0.5, 0.5), cb.inputs[2])
        nm = n.add('ShaderNodeNormalMap', uv_map='tile')
        n.link(cb.outputs[0], nm.inputs['Color'])
        n.put(n.math('MULTIPLY', n.math('SUBTRACT', 1.0, n.math('MULTIPLY_ADD', film, 0.45, puddle), clamp=True), m['normal']), nm.inputs['Strength'])
        normal = nm.outputs[0]
    else:
        base = (*m['mean'], 1.0)
    base = n.mix(1.0, base, col.outputs['Color'], 'MULTIPLY')
    if m['metal'] < 0.5:
        base = n.mix(n.math('MULTIPLY', damp, 0.5), base, (0, 0, 0))
    base = n.mix(n.math('MULTIPLY', puddle, 0.38), base, (0, 0, 0))
    lerp = lambda p, q, f: n.math('ADD', n.math('MULTIPLY', p, n.math('SUBTRACT', 1.0, f)), n.math('MULTIPLY', q, f))
    rough = lerp(rough, n.math('MULTIPLY_ADD', rough, 0.22, 0.05), damp)
    rough = lerp(lerp(rough, 0.13, film), 0.03, puddle)
    if light is None:
        bs = n.add('ShaderNodeBsdfPrincipled')
        n.link(base, bs.inputs['Base Color']), n.link(rough, bs.inputs['Roughness'])
        bs.inputs['Metallic'].default_value = m['metal']
        if normal:
            n.link(normal, bs.inputs['Normal'])
        if m['name'] == 'velvet':
            bs.inputs['Sheen Weight'].default_value = 0.35
        n.link(bs.outputs[0], out.inputs[0])
        return mt
    glow, df, gl, fr = (n.add(k) for k in ('ShaderNodeEmission', 'ShaderNodeBsdfDiffuse', 'ShaderNodeBsdfGlossy', 'ShaderNodeFresnel'))
    mu = n.add('ShaderNodeVectorMath', operation='MULTIPLY')
    n.link(n.attr('lit').outputs['Color'] if light == 'probes' else baked_light(n, *light), mu.inputs[0]), n.link(base, mu.inputs[1])
    n.link(mu.outputs[0], glow.inputs[0]), n.link(base, df.inputs[0]), n.link(rough, gl.inputs['Roughness'])
    fr.inputs[0].default_value = 1.45
    if normal:
        for k in (df, gl, fr):
            n.link(normal, k.inputs['Normal'])
    both = n.add('ShaderNodeAddShader')
    n.link(glow.outputs[0], both.inputs[0]), n.link(df.outputs[0], both.inputs[1])
    mx = n.add('ShaderNodeMixShader')
    if m['metal'] > 0.5:
        n.link(base, gl.inputs[0])
        mx.inputs[0].default_value = m['metal']
    else:
        n.put((1, 1, 1, 1), gl.inputs[0])
        # rough surfaces scatter most of what Fresnel would mirror
        n.link(n.math('MULTIPLY', fr.outputs[0], n.math('MULTIPLY_ADD', rough, -0.8, 1.0)), mx.inputs[0])
    n.link(both.outputs[0], mx.inputs[1]), n.link(gl.outputs[0], mx.inputs[2]), n.link(mx.outputs[0], out.inputs[0])
    mt.cycles.emission_sampling = 'NONE'
    return mt


def baked_light(n, base, groups, colors):
    """Lightmap plus the three groups in their colours."""
    uv = n.add('ShaderNodeUVMap', uv_map='lm').outputs[0]
    pick = []
    for img in (base, groups):
        t = n.add('ShaderNodeTexImage', image=img, interpolation='Linear', extension='EXTEND')
        n.link(uv, t.inputs[0])
        pick.append(t.outputs[0])
    sep = n.add('ShaderNodeSeparateColor')
    n.link(pick[1], sep.inputs[0])
    e = pick[0]
    for k in range(3):
        sc, ad = n.add('ShaderNodeVectorMath', operation='SCALE'), n.add('ShaderNodeVectorMath', operation='ADD')
        sc.inputs[0].default_value = tuple(float(x) for x in colors[k])
        n.link(sep.outputs[k], sc.inputs['Scale'])
        n.link(e, ad.inputs[0]), n.link(sc.outputs[0], ad.inputs[1])
        e = ad.outputs[0]
    return e


def emission_material():
    """Emissive shapes in the preview: seen by camera and mirrors only (their light comes from proxies), so no fireflies."""
    mt, n = _tree('nh_emit')
    out = n.add('ShaderNodeOutputMaterial')
    em = n.add('ShaderNodeEmission')
    col = n.attr('col')
    n.link(col.outputs['Color'], em.inputs[0])
    n.link(n.math('MULTIPLY', col.outputs['Alpha'], 32.0), em.inputs[1])
    n.link(em.outputs[0], out.inputs[0])
    mt.cycles.emission_sampling = 'NONE'
    return mt


def screen_material(cutout=False, picture=None):
    """Signage atlas pictures: glowing (screens, light boxes) or as lit decals with transparency."""
    path = picture or atlas()[1]
    mt, n = _tree('nh_decal' if cutout else 'nh_screen')
    out = n.add('ShaderNodeOutputMaterial')
    col = n.attr('col')
    uv = n.add('ShaderNodeUVMap', uv_map='tile').outputs[0]
    if path:
        im = n.image(picture or _atlas_png(path), uv, ext='EXTEND')
        pic, alpha = im.outputs[0], im.outputs[1]
    else:
        ck = n.add('ShaderNodeTexChecker')
        ck.inputs['Scale'].default_value = 60.0
        ck.inputs['Color1'].default_value, ck.inputs['Color2'].default_value = (.8, .8, .8, 1), (.25, .25, .3, 1)
        n.link(uv, ck.inputs[0])
        pic, alpha = ck.outputs[0], 1.0
    c = n.mix(1.0, pic, col.outputs['Color'], 'MULTIPLY')
    if cutout:
        bs = n.add('ShaderNodeBsdfPrincipled')
        n.link(c, bs.inputs['Base Color'])
        bs.inputs['Roughness'].default_value = 0.55
        n.put(n.math('MULTIPLY', alpha, col.outputs['Alpha']), bs.inputs['Alpha'])
        n.link(bs.outputs[0], out.inputs[0])
    else:
        em = n.add('ShaderNodeEmission')
        n.link(c, em.inputs[0])
        n.link(n.math('MULTIPLY', col.outputs['Alpha'], 32.0), em.inputs[1])
        n.link(em.outputs[0], out.inputs[0])
        mt.cycles.emission_sampling = 'NONE'
    return mt


def _atlas_png(path):
    from PIL import Image
    if path.endswith('.png'):
        return path
    os.makedirs(CACHE, exist_ok=True)
    dst = os.path.join(CACHE, 'signage.png')
    if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(path):
        Image.open(path).convert('RGBA').save(dst)
    return dst


def glass_material(tint=(0.7, 0.95, 1.0), mirror=False):
    mt, n = _tree('nh_glass')
    out = n.add('ShaderNodeOutputMaterial')
    gl = n.add('ShaderNodeBsdfGlossy')
    gl.inputs['Roughness'].default_value = 0.02
    if mirror:
        gl.inputs[0].default_value = (*(np.asarray(tint) * 0.8), 1)
        n.link(gl.outputs[0], out.inputs[0])
        return mt
    tr = n.add('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value = (*(np.asarray(tint) * 0.35 + 0.6), 1)
    fr = n.add('ShaderNodeFresnel')
    fr.inputs[0].default_value = 1.5
    mx = n.add('ShaderNodeMixShader')
    n.link(n.math('ADD', fr.outputs[0], 0.03), mx.inputs[0])
    n.link(tr.outputs[0], mx.inputs[1]), n.link(gl.outputs[0], mx.inputs[2]), n.link(mx.outputs[0], out.inputs[0])
    return mt


def light_material(rgb, strength, name='nh_light'):
    """Proxy emitters: front side only, invisible to the camera."""
    mt, n = _tree(name)
    out = n.add('ShaderNodeOutputMaterial')
    em = n.add('ShaderNodeEmission')
    em.inputs[0].default_value = (*[float(x) for x in rgb], 1)
    em.inputs[1].default_value = float(strength)
    n.link(em.outputs[0], out.inputs[0])
    mt.cycles.emission_sampling = 'FRONT'
    return mt


def bake_material(image):
    """Receiver: plain white when baked itself (albedo stays out of the lightmap), real mean colour for every bounce."""
    mt, n = _tree('nh_bake')
    out = n.add('ShaderNodeOutputMaterial')
    white, col = n.add('ShaderNodeBsdfDiffuse'), n.add('ShaderNodeBsdfDiffuse')
    white.inputs[0].default_value = (0.8, 0.8, 0.8, 1)
    at = n.attr('alb')
    n.link(at.outputs['Color'], col.inputs[0])
    lp, mx = n.add('ShaderNodeLightPath'), n.add('ShaderNodeMixShader')
    n.link(lp.outputs['Is Camera Ray'], mx.inputs[0])
    n.link(col.outputs[0], mx.inputs[1]), n.link(white.outputs[0], mx.inputs[2]), n.link(mx.outputs[0], out.inputs[0])
    target(mt, image)
    return mt


def backface_material(image):
    """Finds texels buried in solids: every inside surface glows, everything else is black."""
    mt, n = _tree('nh_inside')
    out = n.add('ShaderNodeOutputMaterial')
    white, em = n.add('ShaderNodeBsdfDiffuse'), n.add('ShaderNodeEmission')
    white.inputs[0].default_value = (0.8, 0.8, 0.8, 1)
    g = n.add('ShaderNodeNewGeometry')
    lp, mx = n.add('ShaderNodeLightPath'), n.add('ShaderNodeMixShader')
    # Red: inside something. Pieces that touch face to face count: the first thing a covered texel sees is the front of its
    # neighbour, no distance away. Green: the same, or so close to something that it is only a crack.
    ray = lp.outputs['Ray Length']
    cc = n.add('ShaderNodeCombineColor')
    n.link(n.math('MAXIMUM', g.outputs['Backfacing'], n.math('LESS_THAN', ray, 0.003)), cc.inputs[0])
    n.link(n.math('MAXIMUM', g.outputs['Backfacing'], n.math('LESS_THAN', ray, 0.03)), cc.inputs[1])
    n.link(cc.outputs[0], em.inputs[0])
    em.inputs[1].default_value = 1.0
    n.link(lp.outputs['Is Camera Ray'], mx.inputs[0])
    n.link(em.outputs[0], mx.inputs[1]), n.link(white.outputs[0], mx.inputs[2]), n.link(mx.outputs[0], out.inputs[0])
    mt.cycles.emission_sampling = 'NONE'
    target(mt, image)
    return mt


def target(mt, image):
    """Tell the baker where to write."""
    nt = mt.node_tree
    t = nt.nodes.get('bake_target') or nt.nodes.new('ShaderNodeTexImage')
    t.name = 'bake_target'
    t.image = image
    nt.nodes.active = t
    t.select = True


def baked_material(i, base, groups, colors, plain):
    """Shows the lightmap as the game would: albedo * (base + groups). plain = a flat grey surface, to judge the light alone."""
    m = table()[i]
    mt, n = _tree(f'nh_baked_{i}')
    out, em = n.add('ShaderNodeOutputMaterial'), n.add('ShaderNodeEmission')
    n.link(em.outputs[0], out.inputs[0])
    e = baked_light(n, base, groups, colors)
    if plain:
        alb = (0.5, 0.5, 0.5)
    else:
        col = n.attr('col')
        tile = n.add('ShaderNodeUVMap', uv_map='tile').outputs[0]
        alb = n.mix(1.0, n.image(m['albedo'], tile).outputs[0] if m['albedo'] else tuple(m['mean']), col.outputs['Color'], 'MULTIPLY')
    mu = n.add('ShaderNodeVectorMath', operation='MULTIPLY')
    n.link(e, mu.inputs[0]), n.put(alb, mu.inputs[1])
    n.link(mu.outputs[0], em.inputs[0])
    mt.cycles.emission_sampling = 'NONE'
    return mt
