"""Pictures that look like the game: Cycles for surfaces, then fog, light halos, key-light shafts, bloom and tone mapping on top."""
import math
import os
import time
import numpy as np
from . import geo as G
from . import mats, scene


THR = 0.04


def _signature(level):
    s = level.store
    return tuple(len(getattr(s, k)) for k in ('parts', 'emitters', 'panes', 'props')), repr(level.key), repr(level.sky_light), repr(level.groups)


def _setup(level, hero):
    import bpy
    sig = (_signature(level), tuple(hero) if hero is not None else None)
    if getattr(level, '_scene', None) == sig:
        return bpy.context.scene
    sc = scene.boot()
    scene.populate(level, hero)
    scene.add_lights(level)
    sc.camera = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(sc.camera)
    level._scene = sig
    return sc


def render(level, cam, target, out, w, h, spp, fov, hero, clean):
    import bpy
    from mathutils import Vector
    t0 = time.time()
    sc = _setup(level, hero)
    cam, target = G.vec(cam), G.vec(target)
    c = sc.camera
    c.location = cam
    c.rotation_euler = Vector(target - cam).to_track_quat('-Z', 'Y').to_euler()
    c.data.sensor_fit, c.data.angle = 'VERTICAL', math.radians(fov)
    c.data.clip_start = 0.05
    c.data.clip_end = 400
    r, cy = sc.render, sc.cycles
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = spp, True, THR
    cy.use_denoising, cy.denoiser = True, 'OPENIMAGEDENOISE'
    cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    sc.view_layers[0].use_pass_z = True
    out = out or f'/tmp/nh/{level.id}/preview.png'
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    r.image_settings.media_type = 'MULTI_LAYER_IMAGE'
    r.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    r.image_settings.color_depth = '32'
    tmp = f'{out}.{os.getpid()}.exr'
    r.filepath = tmp
    bpy.ops.render.render(write_still=True)
    rgb, z = _read_exr(tmp)
    os.remove(tmp)
    img = develop(level, rgb, z, cam, target, fov, clean)
    from PIL import Image
    Image.fromarray(img).save(out)
    print(f'{out}  ({time.time() - t0:.1f}s)', flush=True)
    return out


def _read_exr(path):
    oiio = scene.oiio()
    f = oiio.ImageInput.open(path)
    rgb = z = None
    sub = 0
    while f.seek_subimage(sub, 0):
        sp = f.spec()
        a = np.asarray(f.read_image(sub, 0, 0, sp.nchannels, 'float')).reshape(sp.height, sp.width, sp.nchannels)
        for i, n in enumerate(sp.channelnames):
            if n.endswith('Combined.R'):
                names = list(sp.channelnames)
                p = n[:-1]
                rgb = np.stack([a[..., names.index(p + k)] for k in 'RGB'], -1)
            elif n.endswith('Depth.Z') or n.endswith('Depth.V') or n.endswith('Depth.X'):
                z = a[..., i]
        sub += 1
    f.close()
    return rgb, z


def tonemap(x):
    """Filmic curve that keeps neon coloured: per channel, with a little desaturation in the highlights."""
    x = np.maximum(x, 0)
    peak = x.max(-1, keepdims=True)
    white = np.clip((peak - 1.2) / 14, 0, 0.55)
    x = x * (1 - white) + peak * white
    y = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    return mats.linear_to_srgb(np.clip(y, 0, 1))


def develop(level, rgb, z, cam, target, fov, clean=False):
    import cv2
    h, w = rgb.shape[:2]
    rgb = np.nan_to_num(rgb, posinf=50, neginf=0)
    if not clean:
        k = 4
        sw, sh = w // k, h // k
        f = G.unit(target - cam)
        r = G.unit(np.cross(f, G.UP))
        u = np.cross(r, f)
        ty = math.tan(math.radians(fov) / 2)
        xs, ys = np.meshgrid((np.arange(sw) + 0.5) / sw * 2 - 1, 1 - (np.arange(sh) + 0.5) / sh * 2)
        d = f + xs[..., None] * r * ty * w / h + ys[..., None] * u * ty
        ln = np.linalg.norm(d, axis=-1)
        dist = np.minimum(cv2.resize(z, (sw, sh), interpolation=cv2.INTER_AREA) * ln, 80.0) if z is not None else np.full((sh, sw), 30.0)
        d = d / ln[..., None]
        fog = level.fog_spec
        b, fa, de = fog['base'], fog['falloff'], fog['density']
        dz = d[..., 2]
        a0 = de * np.exp(-np.clip(cam[2] - b, 0, 50) * fa)
        e = dz * fa
        tau = np.where(np.abs(e) > 1e-4, a0 * (1 - np.exp(-np.clip(e * dist, -20, 20))) / np.where(np.abs(e) > 1e-4, e, 1), a0 * dist)
        tr = np.exp(-np.clip(tau, 0, 20))
        glow = np.zeros((sh, sw, 3))
        for L in level.store.lights:
            if not L.volumetric:
                continue
            pts = [L.pos] if L.type != 'tube' else [L.pos + L.dir * s for s in (-0.75, -0.25, 0.25, 0.75)]
            col = L.color * L.intensity / len(pts) * (level.groups[L.group]['max'] if L.group >= 0 else 1)
            for p in pts:
                v = p - cam
                s0 = d @ v
                D = np.sqrt(np.maximum(v @ v - s0 ** 2, 0.004))
                q = (np.arctan((dist - s0) / D) + np.arctan(s0 / D)) / D
                if L.type == 'spot':  # crude cone: brightness where the ray passes nearest, limited to the beam
                    near = cam + d * np.clip(s0, 0, dist)[..., None]
                    to = near - p
                    c = (to @ L.dir) / np.maximum(np.linalg.norm(to, axis=-1), 1e-3)
                    q = q * np.clip((c - math.cos(L.cone)) / (1 - math.cos(L.cone)) * 2 + 0.15, 0.06, 1)
                glow += q[..., None] * col
        dens = de * math.exp(-max(1.8 - b, 0) * fa)
        haze = glow * dens * 0.28
        if level.key and level.key['volumetric'] > 0:
            haze += _shafts(level, cam, d, dist, dens)
        haze += fog['color'] * (1 - tr)[..., None]
        up = lambda a: cv2.resize(a.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
        haze = cv2.GaussianBlur(haze.astype(np.float32), (0, 0), 1.0)
        rgb = rgb * up(tr)[..., None] + np.maximum(up(haze), 0)
        # bloom
        b, acc = np.minimum(rgb, 30).astype(np.float32), 0
        lev = b
        for i in range(6):
            lev = cv2.pyrDown(lev)
            acc = acc + cv2.resize(cv2.GaussianBlur(lev, (0, 0), 1.2), (w, h), interpolation=cv2.INTER_LINEAR) * (0.8 ** i)
        rgb = rgb + acc * 0.016
    out = tonemap(rgb * level.exposure)
    return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)


def _shafts(level, cam, d, dist, dens):
    """March the key light through the air at low resolution, asking the level's geometry who is in the way."""
    import cv2
    k = level.key
    bvh = occluders(level)
    sh, sw = dist.shape
    hh, hw = sh // 2, sw // 2
    dd, ds = d[::2, ::2][:hh, :hw], dist[::2, ::2][:hh, :hw]
    n = 18
    kd = G.unit(k['target'] - k['pos'])
    out = np.zeros((hh, hw))
    ca = math.cos(k['angle'])
    rng = np.random.default_rng(3)
    jit = rng.random((hh, hw))
    far = np.minimum(ds, 22.0)
    for i in range(n):
        s = far * (i + jit) / n
        p = cam + dd * s[..., None]
        to = p - k['pos']
        ln = np.linalg.norm(to, axis=-1)
        if k['type'] == 'spot':
            c = (to @ kd) / ln
            lit = np.clip((c - ca) / (1 - ca) * 3, 0, 1) / np.maximum(ln, 0.5) ** 2
        else:
            lit = np.ones_like(ln)
        idx = np.argwhere(lit > 1e-3)
        for y, x in idx:
            if k['type'] == 'spot':
                o, v, m = k['pos'], to[y, x] / ln[y, x], ln[y, x] - 0.02
            else:
                o, v, m = p[y, x], -kd, 60.0
            if bvh.ray_cast(o, v, m)[0] is not None:
                lit[y, x] = 0
        out += lit * far / n
    out = cv2.GaussianBlur(cv2.resize(out.astype(np.float32), (sw, sh), interpolation=cv2.INTER_LINEAR), (0, 0), 1.6)
    return out[..., None] * k['color'] * k['intensity'] * dens * 0.5 * k['volumetric']


def occluders(level):
    from mathutils.bvhtree import BVHTree
    sig = len(level.store.parts)
    if getattr(level, '_bvh', (None,))[0] != sig:
        g = G.Geo.join([p.geo for p in level.store.parts if p.kind == 'static' and p.shadow])
        level._bvh = (sig, BVHTree.FromPolygons(g.v.tolist(), g.t.tolist()))
    return level._bvh[1]


def walkthrough(level, shots, out, w, h, spp, cols):
    from PIL import Image, ImageDraw, ImageFont
    pics = []
    for i, s in enumerate(shots):
        v = level.views[s] if isinstance(s, str) else dict(cam=s[0], target=s[1], fov=52, hero=None)
        f = render(level, v['cam'], v['target'], f'{out}.{i}.png', w, h, spp, v['fov'], v['hero'], False)
        pics.append((s if isinstance(s, str) else str(i), Image.open(f).copy()))
        os.remove(f)
    rows = math.ceil(len(pics) / cols)
    sheet = Image.new('RGB', (cols * w + (cols - 1) * 4, rows * h + (rows - 1) * 4), (0, 0, 0))
    d = ImageDraw.Draw(sheet)
    for i, (n, p) in enumerate(pics):
        x, y = (i % cols) * (w + 4), (i // cols) * (h + 4)
        sheet.paste(p, (x, y))
        d.text((x + 8, y + 6), n, fill=(255, 255, 255))
    sheet.save(out)
    return out


def baked(level, name, out=None, w=960, h=440, plain=False, gain=1.0):
    """The last bake as the game will read it back (8 bits, compressed), from a saved view: for hunting leaks, seams and blotches.
    About a second a picture. plain = grey surfaces, so that only the light shows."""
    import bpy
    from mathutils import Vector
    from PIL import Image
    v = level.views[name]
    z = np.load(f'/tmp/nh/{level.id}/bake.npz')
    sc = scene.boot()
    imgs = []
    for k in ('base', 'groups'):
        a = z[k]
        im = bpy.data.images.new(f'nh_{k}', a.shape[1], a.shape[0], alpha=False, float_buffer=True, is_data=True)
        im.pixels.foreach_set(np.concatenate([a, np.ones((*a.shape[:2], 1), np.float32)], -1).ravel())
        im.update()
        imgs.append(im)
    colors = [level.groups[k]['color'] * level.groups[k]['max'] if k in level.groups else np.zeros(3) for k in range(3)]
    used = sorted(set(z['mat'].tolist()))
    slot = np.zeros(32, int)
    slot[used] = np.arange(len(used))
    scene.mesh_object('nh_baked', z['v'], z['n'], z['t'], {'lm': z['uv'], 'tile': z['tile']}, {'col': z['col']}, [mats.baked_material(i, *imgs, colors, plain) for i in used], slot[z['mat']])
    em = [p for p in level.store.parts if p.kind == 'emit']
    if em:
        g = G.Geo.join([p.geo for p in em])
        scene.mesh_object('nh_emit', g.v, g.n, scene.clean_tris(g.v, g.t), None, {'col': g.c}, [mats.emission_material()])
    c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(c)
    sc.camera = c
    c.location = v['cam']
    c.rotation_euler = Vector(v['target'] - v['cam']).to_track_quat('-Z', 'Y').to_euler()
    c.data.sensor_fit, c.data.angle = 'VERTICAL', math.radians(v['fov'])
    r, cy = sc.render, sc.cycles
    r.resolution_x, r.resolution_y = w, h
    cy.samples, cy.max_bounces, cy.use_denoising, cy.use_adaptive_sampling = 8, 0, False, False
    r.image_settings.media_type = 'MULTI_LAYER_IMAGE'
    r.image_settings.file_format = 'OPEN_EXR_MULTILAYER'
    out = out or f'/tmp/nh/{level.id}/{name}_baked.png'
    r.filepath = out + '.exr'
    bpy.ops.render.render(write_still=True)
    rgb, _ = _read_exr(r.filepath)
    os.remove(r.filepath)
    level._scene = None
    Image.fromarray((np.clip(tonemap(np.nan_to_num(rgb) * level.exposure * gain), 0, 1) * 255 + 0.5).astype(np.uint8)).save(out)
    return out


def clay(level, name, out=None, w=960, h=440):
    """Shapes only, no queue needed: Workbench with cavity shading and the tints as flat colours. About 6 CPU-seconds a view."""
    import bpy
    from mathutils import Vector
    v = level.views[name]
    sig = ('clay', _signature(level), None if v['hero'] is None else tuple(v['hero']))
    sc = bpy.context.scene
    if getattr(level, '_scene', None) != sig:
        sc = scene.boot()
        scene.populate(level, v['hero'], plain=True)
        sc.camera = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
        sc.collection.objects.link(sc.camera)
        level._scene = sig
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light, sh.color_type = 'STUDIO', 'VERTEX'
    sh.show_cavity, sh.cavity_type, sh.show_shadows, sh.shadow_intensity = True, 'BOTH', True, 0.45
    sc.display.light_direction = (0.35, -0.45, 0.82)
    sc.display.render_aa = '5'
    c = sc.camera
    c.location = v['cam']
    c.rotation_euler = Vector(v['target'] - v['cam']).to_track_quat('-Z', 'Y').to_euler()
    c.data.sensor_fit, c.data.angle, c.data.clip_start = 'VERTICAL', math.radians(v['fov']), 0.05
    r = sc.render
    r.resolution_x, r.resolution_y = w, h
    r.image_settings.media_type = 'IMAGE'
    r.image_settings.file_format = 'PNG'
    r.filepath = out or f'/tmp/nh/{level.id}/{name}_clay.png'
    os.makedirs(os.path.dirname(os.path.abspath(r.filepath)), exist_ok=True)
    bpy.ops.render.render(write_still=True)
    return r.filepath
