"""Ways to look at the Loft that nhkit does not have.
    count   triangles per chunk, neons, haze lights, props
    clay    Workbench picture: shapes, gaps, scale (no light transport, no queue needed)
    mix     one path-traced render split by light group, then developed as six moods: on the beat, between beats, each group alone, steady only"""
import math
import os
import time
import numpy as np
from nhkit import geo as G, mats, preview, scene
from nhkit.level import Part

OUT = '/tmp/nh/choir'


def _props(type, old=scene.prop_geos):
    """Club props in rough: right size and colour (sizes from blender/props/club.py)."""
    B = lambda c, s, m, t=None: (G.box(s, 0.012).moved((c[0], c[1], c[2] + s[2] / 2)), m, t)
    C = lambda p, m, t=None, n=14: (G.lathe(p, n, 0.004), m, t)
    if type == 'bottle_tall':
        return [C([(.038, 0), (.04, .19), (.016, .24), (.014, .33), (0, .33)], 'marble_black', '#8a4fd0', 9)]
    if type == 'glass_tumbler':
        return [C([(.038, 0), (.042, .092), (.036, .092), (.034, .05), (0, .05)], 'marble_white', '#e8a860', 9)]
    if type == 'stool':
        return [C([(.18, 0), (.18, .014), (.03, .05), (.026, .69), (.15, .69), (.19, .72), (.15, .76), (0, .76)], 'metal_brushed'), C([(.15, .7), (.19, .725), (.15, .765), (0, .765)], 'plaster', '#5a1446')]
    if type == 'table_round':
        return [C([(.23, 0), (.05, .03), (.034, .66), (.1, .705), (.36, .705), (.38, .74), (.36, .75), (0, .75)], 'marble_black'), C([(.383, .715), (.383, .738)], 'brass', None, 22)]
    if type == 'chair_lounge':
        return [B((0, -.02, .12), (.72, .7, .3), 'plaster', '#8a1a5a'), B((0, .33, .12), (.78, .12, .66), 'plaster', '#8a1a5a')] + [B((s * .36, -.02, .12), (.1, .74, .46), 'plaster', '#8a1a5a') for s in (-1, 1)]
    if type == 'speaker':
        return [B((0, 0, 0), (.42, .38, .7), 'rubber', None)] + [(G.lathe([(r, 0), (r * .94, .012), (r * .8, .012), (r * .3, -.02), (0, -.02)], 16, 0).moved(rot=(90, 0, 0)).moved((0, -.193, z)), 'metal_painted', '#50525c') for r, z in ((.154, .22), (.084, .52))]
    if type == 'mic_stand':
        return [C([(.156, 0), (.15, .02), (.02, .05), (.012, .9), (.009, 1.4), (0, 1.4)], 'metal_brushed'), C([(.02, 1.38), (.03, 1.5), (.02, 1.56), (0, 1.57)], 'rubber')]
    if type == 'monitor':
        return [B((0, 0, .09), (.62, .06, .37), 'rubber'), B((0, .02, 0), (.18, .2, .1), 'metal_painted', '#333')]
    if type == 'vending':
        return [B((0, 0, 0), (.95, .8, 1.9), 'metal_painted', '#b02a70'), B((0, -.39, .5), (.8, .06, 1.2), 'plaster', '#ff9ad8')]
    if type == 'crate_metal':
        return [B((0, 0, 0), (.8, .6, .6), 'metal_plate')]
    if type == 'light_stand':
        return [C([(.3, 0), (.03, .1), (.02, 1.6), (0, 1.6)], 'metal_brushed', None, 6), B((0, 0, 1.5), (.4, .2, .3), 'metal_painted', '#d8b13a')]
    if type == 'extinguisher':
        return [C([(.085, 0), (.09, .02), (.09, .4), (.03, .48), (.03, .54), (0, .54)], 'metal_painted', '#c01f18')]
    if type == 'trash_can':
        return [C([(.24, 0), (.27, .7), (.28, .72), (0, .72)], 'corrugated')]
    if type == 'toolbox':
        return [B((0, 0, 0), (.5, .24, .24), 'metal_painted', '#b3201a')]
    return old(type)


scene.prop_geos = _props


def _atlas_ok():
    """The signage picture may still be on its way: then every region is a checker."""
    path = mats.atlas()[1]
    if path:
        try:
            mats._atlas_png(path)
        except Exception as e:  # noqa: BLE001
            print('signage picture not readable yet:', e)
            reg = mats.atlas()[0]
            mats.atlas = lambda: (reg, None)


def _shut(L, parts):
    """Without the gates that stand open."""
    away = {f"gate_{g['id']}" for g in L.gates if g['start'] == 'open'}
    return [p for p in parts if p.kind not in away]


def count(L, _=()):
    st = L.store
    rows = {}
    for p in st.parts:
        k = p.kind if p.kind in ('static', 'emit', 'decal', 'glass') else 'gate'
        rows.setdefault(p.chunk, {}).setdefault(k, 0)
        rows[p.chunk][k] += len(p.geo.t)
    for c, r in sorted(rows.items()):
        print(f'{c:9s} {sum(r.values()):7d}  ' + '  '.join(f'{k} {n}' for k, n in r.items()))
    print('triangles', sum(sum(r.values()) for r in rows.values()), 'parts', len(st.parts))
    print('neons', len({p.neon for p in st.parts if p.neon >= 0}), 'haze', sum(q.volumetric for q in st.lights), 'lights', len(st.lights), 'panes', len(st.panes), 'props', len(st.props), 'colliders', len(st.boxes) + len(st.hulls), 'covers', len(st.covers))
    tot = {}
    for e in st.emitters:
        tot[e.group] = tot.get(e.group, 0) + e.light
    print('light per group', {k: round(float(v), 1) for k, v in sorted(tot.items())})


# ------------------------------------------------------------ what the shaders draw on LED floors and equalisers
def _h11(p):
    p = (p * 0.1031) % 1.0
    p *= p + 33.33
    p *= p + p
    return p % 1.0


def patterned(p, t=3.1, beat=0.8):
    """The part as the game would show it at one moment: rounded tiles in a travelling ring, bars at their heights."""
    if p.fx == 4:
        v, c, tr = [], [], []
        base = p.geo.c[0]
        for q in range(0, len(p.geo.v), 4):
            u = np.floor(p.geo.uv[q] + 1e-6)
            o = p.geo.v[q]
            d = math.hypot(u[0] - 5, u[1] - 5)
            w = 0.5 + 0.5 * math.sin(d * 0.95 - t * 5)
            lev = 0.06 + w * w * (0.35 + 0.95 * beat)
            n = len(v)
            r = 0.46
            pts = [(-r, -r + 0.12), (-r + 0.12, -r), (r - 0.12, -r), (r, -r + 0.12), (r, r - 0.12), (r - 0.12, r), (-r + 0.12, r), (-r, r - 0.12)]
            v.append(o + (0.5, 0.5, 0)), c.append(np.r_[base[:3] * min(lev, 1), base[3]])
            for a, b in pts:
                v.append(o + (0.5 + a, 0.5 + b, 0)), c.append(np.r_[base[:3] * min(lev * 0.5, 1), base[3]])
            tr += [(n, n + 1 + i, n + 1 + (i + 1) % 8) for i in range(8)]
        return Part(**{**p.__dict__, 'geo': G.Geo(v, np.tile((0, 0, 1.0), (len(v), 1)), np.zeros((len(v), 2)), tr, None, c), 'fx': 0})
    if p.fx == 5:
        a, b, _, d = p.geo.v[:4]
        k0, k1 = p.geo.uv[0][0], p.geo.uv[1][0]
        n = int(round(k1 - k0))
        v, c, tr = [], [], []
        for i in range(n):
            k = k0 + i
            h = 0.18 + 0.5 * beat * _h11(k + math.floor(t * 4)) + 0.32 * (0.5 + 0.5 * math.sin(t * (2.2 + _h11(k) * 3) + k))
            for j in range(14):
                lev = (0.05 + 1.2 * (j / 14 <= h)) / 1.25
                m = len(v)
                for x, y in ((0.12, 0.22), (0.88, 0.22), (0.88, 1), (0.12, 1)):
                    v.append(a + (b - a) * (i + x) / n + (d - a) * (j + y) / 14), c.append(np.r_[p.geo.c[0][:3] * lev, p.geo.c[0][3]])
                tr += [(m, m + 1, m + 2), (m, m + 2, m + 3)]
        return Part(**{**p.__dict__, 'geo': G.Geo(v, np.tile(p.geo.n[0], (len(v), 1)), np.zeros((len(v), 2)), tr, None, c), 'fx': 0})
    return p


def _hero(v, name='nh_hero'):
    """Stand-in Runner as an object of its own, so one scene serves many cameras."""
    obs = []
    x, y, z, yaw = v
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = G.rot_matrix(yaw), (x, y, z)
    for i, (g, mat, tint) in enumerate(scene.hero_geos()):
        q = g.transformed(m)
        q.c[:, :3] *= mats.color(tint)
        q.c[:, 3] = 0
        k = mats.index(mat)
        obs.append(scene.mesh_object(f'{name}{i}', q.v, q.n, q.t, {'tile': q.uv / mats.table()[k]['metres']}, {'col': q.c}, [_surface(k)]))
    return obs


_mats = {}


def _surface(k):
    if k not in _mats:
        _mats[k] = mats.surface_material(k)
    return _mats[k]


# ------------------------------------------------------------ clay
def clay(L, names):
    import bpy
    sc = scene.boot()
    st = L.store
    mean = np.array([m['mean'] for m in mats.table()])
    geos, cols = [], []
    for p in _shut(L, st.parts):
        if p.kind == 'decal':
            continue
        q = patterned(p) if p.kind == 'emit' else p
        c = q.geo.c.copy()
        if p.kind == 'emit':
            c[:, :3] = np.clip(0.35 + 0.65 * c[:, :3], 0, 1)
        elif p.kind == 'glass':
            continue
        else:
            c[:, :3] = np.clip((mean[p.mat] * c[:, :3]) * 1.6 + 0.02, 0, 1)
        c[:, 3] = 1
        geos.append(q.geo), cols.append(c)
    for pr in st.props:
        for g, m, tint in scene.prop_geos(pr.type):
            mm = np.eye(4)
            mm[:3, :3], mm[:3, 3] = pr.r, pr.pos
            q = g.transformed(mm)
            geos.append(q), cols.append(np.c_[np.tile(np.clip(mean[mats.index(m)] * mats.color(tint) * 1.6 + 0.05, 0, 1), (len(q.v), 1)), np.ones(len(q.v))])
    g = G.Geo.join([a for a in geos if len(a.t)])
    c = np.concatenate([b for a, b in zip(geos, cols) if len(a.t)])
    ob = scene.mesh_object('clay', g.v, g.n, scene.clean_tris(g.v, g.t), cols={'Col': c})
    ob.data.color_attributes.active_color_index = 0
    for p in st.panes:
        q = G.box((p.size[0], 0.01, p.size[1]), 0).transformed(np.block([[p.r, np.asarray(p.pos, float)[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]))
        w = scene.mesh_object('pane', q.v, None, q.t, cols={'Col': np.tile((0.25, 0.75, 0.85, 1), (len(q.v), 1))})
        w.display_type = 'WIRE'
    sc.render.engine = 'BLENDER_WORKBENCH'
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_cavity, sh.show_shadows, sh.show_object_outline = 'STUDIO', 'VERTEX', True, False, False
    sh.cavity_type = 'WORLD'
    sc.camera = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(sc.camera)
    sc.render.resolution_x, sc.render.resolution_y = 640, 294
    pics = []
    for n in names or list(L.views):
        v = L.views[n]
        old = [o for o in sc.objects if o.name.startswith('nh_hero')]
        for o in old:
            bpy.data.objects.remove(o)
        if v['hero'] is not None:
            x, y, z, yaw = v['hero']
            m = np.eye(4)
            m[:3, :3], m[:3, 3] = G.rot_matrix(yaw), (x, y, z)
            h = G.Geo.join([a.transformed(m) for a, _, _ in scene.hero_geos()])
            o = scene.mesh_object('nh_hero', h.v, h.n, h.t, cols={'Col': np.tile((0.9, 0.9, 1, 1), (len(h.v), 1))})
            o.data.color_attributes.active_color_index = 0
        _aim(sc.camera, v)
        f = f'{OUT}/clay_{n}.png'
        sc.render.filepath = f
        bpy.ops.render.render(write_still=True)
        pics.append((n, f))
    sheet(pics, f'{OUT}/clay.png', 3)


def _aim(c, v):
    from mathutils import Vector
    c.location = v['cam']
    c.rotation_euler = Vector(v['target'] - v['cam']).to_track_quat('-Z', 'Y').to_euler()
    c.data.sensor_fit, c.data.angle = 'VERTICAL', math.radians(v['fov'])
    c.data.clip_start, c.data.clip_end = 0.05, 200


def sheet(pics, out, cols):
    from PIL import Image, ImageDraw
    ims = [(n, Image.open(f).convert('RGB') if isinstance(f, str) else Image.fromarray(f)) for n, f in pics]
    w, h = ims[0][1].size
    rows = math.ceil(len(ims) / cols)
    s = Image.new('RGB', (cols * w + (cols - 1) * 4, rows * h + (rows - 1) * 4))
    d = ImageDraw.Draw(s)
    for i, (n, im) in enumerate(ims):
        x, y = (i % cols) * (w + 4), (i // cols) * (h + 4)
        s.paste(im, (x, y))
        d.text((x + 8, y + 6), n, fill=(255, 255, 255))
    s.save(out)
    print(out, s.size, flush=True)


# ------------------------------------------------------------ mix
TAGS = {-1: 'steady', 0: 'g0', 1: 'g1', 2: 'g2'}
MOODS = (('on the beat', (1.0, 0.8, 0.75), 1), ('between beats', (0.2, 0.62, 0.5), 1), ('0 magenta alone', (1, 0, 0), 0), ('1 violet-blue alone', (0, 1, 0), 0), ('2 gold alone', (0, 0, 1), 0), ('steady alone', (0, 0, 0), 1))


def mix(L, names, w=480, h=220, spp=20):
    import bpy
    t0 = time.time()
    big = 'big' in names
    names = [n for n in names if n != 'big']
    if big:
        w, h, spp = 960, 440, 36
    st = L.store
    keep = {k: getattr(st, k) for k in ('parts', 'emitters', 'props', 'panes', 'lights')}
    groups = {k: dict(g) for k, g in L.groups.items()}
    for g in L.groups.values():
        g['max'] = 1.0
    sc = scene.boot()
    vl = sc.view_layers[0]
    for t in TAGS.values():
        vl.lightgroups.add(name=t)
    _atlas_ok()
    st.parts = _shut(L, [p for p in keep['parts'] if p.kind != 'emit'])
    scene.populate(L)
    st.props, st.panes = [], []
    for g, tag in TAGS.items():
        have = set(bpy.data.objects)
        st.parts = [patterned(p) for p in keep['parts'] if p.kind == 'emit' and (p.grp if p.grp in TAGS else -1) == g]
        scene.populate(L)
        st.emitters = [e for e in keep['emitters'] if e.group == g]
        scene.add_lights(L, key='full' if g < 0 else None, sky=g < 0)
        for o in set(bpy.data.objects) - have:
            o.lightgroup = tag
    sc.world.lightgroup = 'steady'
    for k, v in keep.items():
        setattr(st, k, v)
    sc.camera = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(sc.camera)
    r, cy = sc.render, sc.cycles
    r.resolution_x, r.resolution_y = w, h
    cy.samples, cy.use_adaptive_sampling, cy.use_denoising = spp, False, False
    vl.use_pass_z = True
    vl.cycles.denoising_store_passes = True
    r.image_settings.media_type = 'MULTI_LAYER_IMAGE'
    r.image_settings.file_format, r.image_settings.color_depth = 'OPEN_EXR_MULTILAYER', '32'
    print(f'scene ready {time.time() - t0:.0f}s', flush=True)
    for n in names or list(L.views):
        t1 = time.time()
        v = L.views[n]
        obs = _hero(v['hero']) if v['hero'] is not None else []
        _aim(sc.camera, v)
        tmp = f'{OUT}/{n}.{os.getpid()}.exr'
        r.filepath = tmp
        bpy.ops.render.render(write_still=True)
        for o in obs:
            bpy.data.objects.remove(o)
        ch = _channels(tmp)
        os.remove(tmp)
        np.savez_compressed(f'{OUT}/{n}.npz', **{k: a.astype(np.float16 if k != 'z' else np.float32) for k, a in ch.items()})
        _moods(L, n, v, ch, big)
        print(f'{n} {time.time() - t1:.0f}s', flush=True)
    for k, g in groups.items():
        L.groups[k].update(g)


def _channels(path):
    oiio = scene.oiio()
    f = oiio.ImageInput.open(path)
    sub, raw = 0, {}
    while f.seek_subimage(sub, 0):
        sp = f.spec()
        a = np.asarray(f.read_image(sub, 0, 0, sp.nchannels, 'float')).reshape(sp.height, sp.width, sp.nchannels)
        for i, n in enumerate(sp.channelnames):
            raw[n] = a[..., i]
        sub += 1
    f.close()
    pick = lambda key, ks: np.stack([next(raw[n] for n in raw if n.endswith(f'{key}.{k}')) for k in ks], -1)
    alb, nrm = pick('Denoising Albedo', 'RGB'), pick('Denoising Normal', 'XYZ')
    out = {t: denoise(np.nan_to_num(pick(f'Combined_{t}', 'RGB'), posinf=50), alb, nrm) for t in TAGS.values()}
    z = [raw[n] for n in raw if n.endswith(('Depth.Z', 'Depth.V')) and 'Denoising' not in n]
    out['z'] = z[0]
    return out


def denoise(img, alb, nrm):
    import ctypes
    from nhkit.oidn import _lib
    lib, dev = _lib()
    h, w = img.shape[:2]
    keep = [np.ascontiguousarray(a, np.float32) for a in (img, alb, nrm)]
    out = np.zeros_like(keep[0])
    f = lib.oidnNewFilter(dev, b'RT')
    for name, a in zip((b'color', b'albedo', b'normal', b'output'), (*keep, out)):
        lib.oidnSetSharedFilterImage(f, name, a.ctypes.data, 3, w, h, 0, 0, 0)
    lib.oidnSetFilterBool(f, b'hdr', True)
    lib.oidnCommitFilter(f)
    lib.oidnExecuteFilter(f)
    msg = ctypes.c_char_p()
    if lib.oidnGetDeviceError(dev, ctypes.byref(msg)):
        print('denoiser:', msg.value)
    lib.oidnReleaseFilter(f)
    return np.maximum(out, 0)


def develop(L, v, ch, weight, steady, gain=1.0):
    """One mood: what the game shows with the groups at these levels."""
    st = L.store
    lights, key, old = st.lights, L.key, {k: g['max'] for k, g in L.groups.items()}
    st.lights = [q for q in lights if (steady if q.group < 0 else weight[q.group] > 0)]
    L.key = key if steady else None
    for k in L.groups:
        L.groups[k]['max'] = weight[k]
    rgb = sum(ch[f'g{k}'].astype(np.float32) * weight[k] for k in range(3)) + ch['steady'].astype(np.float32) * steady
    im = preview.develop(L, rgb * gain, ch['z'], np.asarray(v['cam']), np.asarray(v['target']), v['fov'])
    st.lights, L.key = lights, key
    for k, m in old.items():
        L.groups[k]['max'] = m
    return im


def _moods(L, n, v, ch, big=False):
    from PIL import Image
    ims = [(f'{n}: {name}', develop(L, v, ch, wt, s)) for name, wt, s in MOODS]
    Image.fromarray(ims[0][1]).save(f'{OUT}/{n}{"_big" if big else ""}.png')
    if big:
        Image.fromarray(ims[1][1]).save(f'{OUT}/{n}_big_off.png')
    sheet(ims, f'{OUT}/mix_{n}.png', 2)


# ------------------------------------------------------------ gameplay data without a bake
def nav(L, _=()):
    """level.json for the nav tool only (no meshes, no light), then the walkable mesh and its complaints. Writes to /tmp."""
    import json
    import subprocess
    from nhkit import export
    from nhkit.build import validate
    validate(L)
    f = dict(file='x', range=1.0)
    d = export.data(L, dict(base=f, groups=f), dict(file='x', min=[0, 0, 0], step=[1, 1, 1], dims=[1, 1, 1]), 64)
    with open(f'{OUT}/level.json', 'w') as h:
        json.dump(d, h)
    r = subprocess.run(['node', 'tools/build_nav.mjs', f'{OUT}/level.json', f'{OUT}/nav.bin', '--preview', f'{OUT}/nav.png'], cwd=mats.APP, capture_output=True, text=True)
    print((r.stdout + r.stderr)[-3500:])


# ------------------------------------------------------------ glow: a rough guess at the light in seconds
ROOMS = (((-8.2, -21.0, -1), (5.8, -10.45, 4.2)), ((-1.95, -10.45, -1), (1.95, -0.1, 3.3)), ((-7.4, -7.0, 3.35), (7.4, 0.0, 7.4)), ((-17, 24.2, -1), (13.4, 33.4, 7.6)))


def _room(p):
    """Room number per point: lobby, throat, VIP, backstage, and 4 for the hall and everything else."""
    out = np.full(len(p), 4)
    for i, (lo, hi) in enumerate(ROOMS):
        out[((p > lo) & (p < hi)).all(1)] = i
    return out


def _sources(L):
    """(position, facing or 0, brightness, colour, group, cone cosine or -2) of point-like bits of every emitter."""
    rows = []
    for e in L.store.emitters:
        if e.kind != 'mesh':
            rows.append((e.pos, e.dir if e.dir is not None else np.zeros(3), e.light, e.color, e.group, math.cos(e.cone / 2) if e.cone else -2))
            continue
        a, b, c = (e.geo.v[e.geo.t[:, i]] for i in range(3))
        n = np.cross(b - a, c - a)
        ar = np.linalg.norm(n, axis=1)
        mid = (a + b + c) / 3
        flat = np.linalg.norm(n.sum(0)) > 0.98 * ar.sum()
        size = np.ptp(e.geo.v, axis=0)
        k = np.floor((mid - e.geo.v.min(0)) / np.maximum(1.6, size / 12)).astype(int)
        key = k @ (1, 100, 10000)
        for u in np.unique(key):
            s = key == u
            w = ar[s].sum()
            if w > 0:
                rows.append(((mid[s] * ar[s, None]).sum(0) / w, n.sum(0) / ar.sum() if flat else np.zeros(3), e.light * w / ar.sum(), e.color, e.group, -2))
    return rows


def glow(L, names):
    import bpy
    from PIL import Image
    t0 = time.time()
    st = L.store
    table = mats.table()
    mean = np.array([m['mean'] * (0.55 if m['metal'] > 0.5 else 1) for m in table])
    geos, albs, emi, grp = [], [], [], []
    def put(g, alb, e, gr):
        geos.append(g), albs.append(alb), emi.append(e), grp.append(np.full(len(g.v), gr))
    for p in _shut(L, st.parts):
        if p.kind in ('decal', 'glass') or not len(p.geo.t):
            continue
        if p.kind == 'emit':
            q = patterned(p)
            put(q.geo, np.zeros((len(q.geo.v), 3)), q.geo.c[:, :3] * q.geo.c[:, 3:] * 32, p.grp)
            continue
        g = p.geo.copy()
        if np.ptp(g.v, axis=0).max() > 2.2 and p.lm >= 0.5:
            g.divide(1.1)
        put(g, mean[p.mat] * g.c[:, :3], np.zeros((len(g.v), 3)), -1)
    for pr in st.props:
        mm = np.eye(4)
        mm[:3, :3], mm[:3, 3] = pr.r, pr.pos
        for g, m, tint in scene.prop_geos(pr.type):
            q = g.transformed(mm)
            put(q, np.tile(mean[mats.index(m)] * mats.color(tint), (len(q.v), 1)), np.zeros((len(q.v), 3)), -1)
    for n in names:
        if L.views[n]['hero'] is not None:
            x, y, z, yaw = L.views[n]['hero']
            m = np.eye(4)
            m[:3, :3], m[:3, 3] = G.rot_matrix(yaw), (x, y, z)
            for g, mt, tint in scene.hero_geos():
                q = g.transformed(m)
                put(q, np.tile(mean[mats.index(mt)] * mats.color(tint), (len(q.v), 1)), np.zeros((len(q.v), 3)), -1)
    g = G.Geo.join(geos)
    alb, em, gr = (np.concatenate(a) for a in (albs, emi, grp))
    src = _sources(L)
    k = L.key
    src.append((k['pos'], G.unit(k['target'] - k['pos']), k['intensity'] * 0.42, k['color'], -1, math.cos(k['angle'])))
    E = np.zeros((4, len(g.v), 3), np.float32)
    lit = np.flatnonzero(alb.sum(1) > 0)
    V, N = g.v[lit].astype(np.float32), g.n[lit].astype(np.float32)
    rv = _room(g.v[lit] + g.n[lit] * 0.05)
    rs = _room(np.array([s[0] for s in src]) + 1e-3)
    order = np.argsort(rv, kind='stable')
    for (q, d, li, col, gp, cone), r in zip(src, rs):
        i = order[np.searchsorted(rv[order], r):np.searchsorted(rv[order], r, 'right')]
        w = np.asarray(q, np.float32) - V[i]
        r2 = (w * w).sum(1) + 0.03
        near = r2 < max(li / 0.004, 4)
        i, w, r2 = i[near], w[near], r2[near]
        w /= np.sqrt(r2)[:, None]
        c = np.clip((N[i] * w).sum(1), 0, 1)
        if cone > -1:
            c = c * np.clip(((-w) @ np.asarray(d, np.float32) - cone) / (1 - cone) * 3, 0, 1)
        elif np.any(d):
            c = c * np.clip((-w) @ np.asarray(d, np.float32), 0, 1)
        E[gp][lit[i]] += (li * c / r2)[:, None] * np.asarray(col, np.float32)
    sc = scene.boot()
    ob = scene.mesh_object('glow', g.v, g.n, scene.clean_tris(g.v, g.t), cols={'Col': np.ones((len(g.v), 4))})
    me = ob.data
    me.color_attributes.active_color_index = 0
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light, sc.display.shading.color_type = 'FLAT', 'VERTEX'
    sc.camera = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(sc.camera)
    sc.render.resolution_x, sc.render.resolution_y = 480, 220
    pics = {n: [] for n in names}
    for mood, wt, steady in MOODS:
        c = alb * (E[-1] * steady + sum(E[i] * wt[i] for i in range(3)) + 0.004)
        lev = np.array([*wt, steady])[gr]
        rgb = preview.tonemap(c * 1.25 + em * lev[:, None])
        me.color_attributes['Col'].data.foreach_set('color', np.c_[mats.srgb_to_linear(rgb), np.ones(len(rgb))].astype(np.float32).ravel())
        me.update()
        for n in names:
            _aim(sc.camera, L.views[n])
            f = f'{OUT}/glow_{n}_{len(pics[n])}.png'
            sc.render.filepath = f
            bpy.ops.render.render(write_still=True)
            pics[n].append((f'{n}: {mood}', f))
    for n in names:
        sheet(pics[n], f'{OUT}/glow_{n}.png', 2)
        for _, f in pics[n]:
            os.remove(f)
    print(f'{len(g.v)} points, {len(src)} sources, {time.time() - t0:.0f}s')


# ------------------------------------------------------------ faces in the same plane
def planes(L, _=()):
    """Pairs of parts with big faces in one plane, facing the same way and overlapping: they would flicker."""
    faces = []
    for i, p in enumerate(_shut(L, L.store.parts)):
        if p.kind in ('glass',) or not len(p.geo.t):
            continue
        a, b, c = (p.geo.v[p.geo.t[:, k]] for k in range(3))
        n = np.cross(b - a, c - a)
        ar = np.linalg.norm(n, axis=1) / 2
        ok = ar > 0.004
        if not ok.any():
            continue
        n = n[ok] / (2 * ar[ok, None])
        off = (n * a[ok]).sum(1)
        key = np.round(np.c_[n * 50, off * 500]).astype(int)
        u, inv = np.unique(key, axis=0, return_inverse=True)
        tri = p.geo.t[ok]
        for k in range(len(u)):
            s = inv.ravel() == k
            v = p.geo.v[tri[s].ravel()]
            faces.append((n[s][0], off[s].mean(), v.min(0), v.max(0), ar[ok][s].sum(), i, p))
    N = np.array([f[0] for f in faces])
    O = np.array([f[1] for f in faces])
    order = np.lexsort((O, np.round(N[:, 2], 1), np.round(N[:, 1], 1), np.round(N[:, 0], 1)))
    found = []
    for x, i in enumerate(order):
        for j in order[x + 1:x + 60]:
            if abs(O[j] - O[i]) > 0.0022 or N[i] @ N[j] < 0.999:
                if N[i] @ N[j] > 0.999:
                    break
                continue
            f, g = faces[i], faces[j]
            if f[5] == g[5] or (f[0][2] < -0.9 and f[1] > -0.01) or (f[6].kind == g[6].kind == 'emit'):  # undersides at floor level are never seen
                continue
            lo, hi = np.maximum(f[2], g[2]), np.minimum(f[3], g[3])
            d = np.sort(np.maximum(hi - lo, 0) + (np.abs(f[0]) > 0.5) * 0)
            if (hi - lo > -1e-4).all() and d[1] > 0.012 and d[2] > 0.05:
                full = min(f[4], g[4])
                found.append((d[1] * d[2], (lo + hi) / 2, f[0], f[6], g[6], full))
    found.sort(key=lambda r: -r[0])
    for ar, at, n, p, q, _f in found[:45]:
        print(f'{ar:7.3f} m2 at ({at[0]:6.2f},{at[1]:6.2f},{at[2]:5.2f}) n ({n[0]:.0f},{n[1]:.0f},{n[2]:.0f})  {p.chunk}/{mats.NAMES[p.mat] if p.kind != "emit" else "glow"}  {q.chunk}/{mats.NAMES[q.mat] if q.kind != "emit" else "glow"}')
    print(len(found), 'pairs')


# ------------------------------------------------------------ meter: numbers instead of pictures
SPOTS = {  # where, which way the surface faces
    'lobby: person, front': ((0, -16, 1.3), (0, -1, 0)), 'lobby: west wall': ((-5.42, -18.4, 1.8), (1, 0, 0)), 'lobby: by the arch': ((0.9, -11.6, 1.3), (0, -1, 0)),
    'throat: person, back': ((0, -5, 1.3), (0, -1, 0)), 'throat: wall': ((-1.76, -5.6, 1.4), (1, 0, 0)),
    'floor: person facing south': ((0, 11, 1.0), (0, -1, 0)), 'floor: person facing north': ((0, 11, 1.0), (0, 1, 0)), 'floor: shoulders': ((0, 11, 1.2), (0, 0, 1)),
    'promenade west, facing east': ((-8.0, 9, 1.3), (1, 0, 0)), 'promenade east, facing west': ((8.0, 9, 1.3), (-1, 0, 0)),
    'booth wall': ((-12.7, 9.35, 1.6), (1, 0, 0)), 'booth table': ((-11.4, 8, 0.8), (0, 0, 1)), 'column west': ((-8.93, 9.35, 1.5), (1, 0, 0)), 'column east': ((8.93, 10.7, 1.5), (-1, 0, 0)),
    'behind bar: person': ((11.4, 8, 1.3), (1, 0, 0)), 'bar counter top': ((10.05, 8, 1.13), (0, 0, 1)), 'south wall': ((-6.5, 0.3, 1.6), (0, 1, 0)), 'south soffit': ((-5, 2.4, 3.4), (0, 0, -1)),
    'organ low': ((-4.5, 23.4, 2.0), (0, -1, 0)), 'organ mid': ((-5.2, 23.4, 3.6), (0, -1, 0)), 'organ high': ((-6.6, 23.4, 6.2), (0, -1, 0)), 'stage: person facing south': ((1.6, 21.6, 2.1), (0, -1, 0)), 'stage: person facing north': ((1.6, 21.6, 2.1), (0, 1, 0)),
    'stair, half way up': ((8.0, 19.0, 3.0), (0, -1, 0)), 'gallery west: wall': ((-12.9, 8.3, 5.0), (1, 0, 0)), 'gallery west: person': ((-10.4, 12, 5.0), (1, 0, 0)), 'gallery deck': ((-10.0, 10, 3.75), (0, 0, 1)),
    'terrace: person facing north': ((0, 2.4, 5.0), (0, 1, 0)), 'terrace: person, back': ((0, 2.4, 5.0), (0, -1, 0)), 'lounge: sofa wall': ((-6.9, -1.2, 5.3), (1, 0, 0)), 'lounge: carpet': ((2.6, -3.5, 3.75), (0, 0, 1)),
    'ceiling, middle': ((3.5, 14, 7.9), (0, 0, -1)), 'crew passage': ((-11, 20, 1.3), (0, -1, 0)), 'landing': ((10.5, 25.3, 5.0), (0, 1, 0)), 'drum room: person facing west': ((5, 27.5, 1.3), (-1, 0, 0)), 'drum room: person facing east': ((5, 27.5, 1.3), (1, 0, 0)),
    'drum room: west half': ((-7, 28.9, 1.3), (1, 0, 0)), 'dock door': ((-12.6, 27.0, 1.5), (1, 0, 0)),
}


def meter(L, _=()):
    """Direct light at named spots, brightness of a white wall there, with shadows, no bounces. Aim: steady 0.04 to 0.15, groups 0.2 to 0.8 where they rule."""
    bvh = preview.occluders(L)
    src = _sources(L)
    k = L.key
    src.append((k['pos'], G.unit(k['target'] - k['pos']), k['intensity'], k['color'], -1, math.cos(k['angle'])))
    print(f"{'':32s} steady  magenta  violet  gold")
    for name, (p, n) in SPOTS.items():
        p, n = np.asarray(p, float), np.asarray(n, float)
        o = p + n * 0.12
        e = np.zeros(4)
        for q, d, li, col, g, cone in src:
            w = np.asarray(q, float) - o
            r = float(np.linalg.norm(w))
            w = w / max(r, 1e-6)
            c = float(n @ w)
            if c <= 0:
                continue
            f = li * c / max(r * r, 0.02)
            if cone > -1:
                f *= float(np.clip((-(w @ np.asarray(d)) - cone) / (1 - cone) * 3, 0, 1))
            elif np.any(d):
                f *= max(0.0, float(-(w @ np.asarray(d))))
            if f < 1e-4 or bvh.ray_cast(o.tolist(), w.tolist(), max(r - 0.2, 0.01))[0] is not None:
                continue
            e[g] += f * float(max(col))
        print(f'{name:32s} {e[-1]:6.2f} {e[0]:7.2f} {e[1]:7.2f} {e[2]:7.2f}')


# ------------------------------------------------------------ who could be seen arriving
def seen(L, _=()):
    """For every arrival point: from how many likely standing places of the Runner is it in plain sight (static solids only, like the game asks)?"""
    from nhkit.plan import _clear
    H = {'floor': [(0, 3, 0), (0, 11, DZ_), (-7.6, 9, 0), (7.6, 9, 0), (0, 17.8, 0), (-3, 16, DZ_), (3, 6, DZ_), (-2, 21.5, 0.9)],
         'gallery': [(-11, 21, 3.7), (11, 21, 3.7), (-8, 23, 3.7), (8, 23, 3.7), (-10.5, 15, 3.7), (10.5, 15, 3.7)],
         'stage': [(3, 26, 0), (-6, 29, 0), (-3, 32, 0), (8, 29, 0), (3, 31.5, 0)]}
    pos = {q.id: q.pos for q in L.store.spawns}
    for e in L.encounters:
        if e['id'] not in H:
            continue
        for w, wave in enumerate(e['waves']):
            out = []
            for x in wave['enemies']:
                p = pos[x['spawn']]
                n = sum(any(_clear(L, np.array(h, float) + (0, 0, 1.9), p + (0, 0, z)) > 0.995 for z in (1.5, 0.5)) for h in H[e['id']])
                out.append(f"{x['spawn']} {n}/{len(H[e['id']])}")
            print(e['id'], 'wave', w + 1, ' '.join(out))


DZ_ = -0.34
