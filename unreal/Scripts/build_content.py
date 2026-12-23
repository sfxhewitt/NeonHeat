"""Builds every asset and the Lantern Row map from Import/ and Content/Data/. Safe to run again: it replaces what it made.

Run without opening the editor:
  UnrealEditor-Cmd.exe Slowburn.uproject -run=pythonscript -script="<path>/build_content.py" -unattended -nosplash
Steps can be named to run only some of them: set SB_STEPS=textures,materials,meshes,people,sounds,map
"""
import json
import math
import os
import sys
from pathlib import Path

import unreal as ue

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shaders as hl                                    # noqa: E402
from sbmat import EAL, LIB, P, TOOLS, Mat, fresh, instance   # noqa: E402

ROOT = HERE.parent
IMPORT = ROOT / 'Import'
DATA = ROOT / 'Content/Data'
G = '/Game/Slowburn'
STEPS = [s for s in os.environ.get('SB_STEPS', 'textures,materials,meshes,people,sounds,map').split(',') if s]
LEVEL = json.loads((DATA / 'lantern.json').read_text())
LAYERS = json.loads((DATA / 'layers.json').read_text())['layers']
BODIES = json.loads((DATA / 'bodies.json').read_text())
F3 = ue.CustomMaterialOutputType.CMOT_FLOAT3
F1 = ue.CustomMaterialOutputType.CMOT_FLOAT1
problems = []


def say(*a):
    ue.log('slowburn: ' + ' '.join(str(x) for x in a))


def put(o, name, value):
    """Set a property; note it and go on if this engine version calls it something else."""
    try:
        o.set_editor_property(name, value)
        return True
    except Exception as e:                              # noqa: BLE001
        problems.append(f'{type(o).__name__}.{name}: {e}')
        return False


def load(path):
    a = EAL.load_asset(path)
    if a is None:
        problems.append(f'missing {path}')
    return a


def flatten(folder):
    """The importer files each thing under its own name and kind. Bring everything up to one plain folder."""
    root = f'{G}/{folder}'
    for path in EAL.list_assets(root):
        clean = path.split('.')[0]
        name = clean.rsplit('/', 1)[1]
        if clean == f'{root}/{name}':
            continue
        if EAL.does_asset_exist(f'{root}/{name}'):
            EAL.delete_asset(f'{root}/{name}')
        if not EAL.rename_asset(clean, f'{root}/{name}'):
            problems.append(f'could not move {clean}')
    for d in EAL.list_assets(root, recursive=False, include_folder=True):
        if d.endswith('/') and not EAL.list_assets(d):
            EAL.delete_directory(d.rstrip('/'))


def bring(files, folder):
    tasks = []
    for f in files:
        t = ue.AssetImportTask()
        t.filename = str(f)
        t.destination_path = folder
        t.automated = True
        t.replace_existing = True
        t.save = True
        tasks.append(t)
    TOOLS.import_asset_tasks(tasks)
    return tasks


# ------------------------------------------------------------------ textures
def textures():
    bring(sorted((IMPORT / 'Textures').glob('*.png')), f'{G}/Textures')
    for path in EAL.list_assets(f'{G}/Textures'):
        t = EAL.load_asset(path)
        if not isinstance(t, ue.Texture2D):
            continue
        n = t.get_name()
        colour = n.endswith('_A')
        put(t, 'srgb', colour)
        put(t, 'compression_settings', ue.TextureCompressionSettings.TC_BC7)
        put(t, 'lod_group', ue.TextureGroup.TEXTUREGROUP_WORLD)
        put(t, 'never_stream', n.startswith(('T_runner', 'T_scrapper')))
        EAL.save_loaded_asset(t)
    say('textures done')


# ------------------------------------------------------------------ materials
def collection():
    c = fresh('MPC_Sb', f'{G}/Materials', ue.MaterialParameterCollection, ue.MaterialParameterCollectionFactoryNew())
    rows = []
    for k, v in (('Group0', 1), ('Group1', 1), ('Group2', 1), ('Rain', LEVEL['weather']['rain']), ('Burn', 0)):
        r = ue.CollectionScalarParameter()
        r.set_editor_property('parameter_name', k)
        r.set_editor_property('default_value', float(v))
        rows.append(r)
    c.set_editor_property('scalar_parameters', rows)
    EAL.save_loaded_asset(c)
    return c


def world_pos(m):
    # Large-world positions reach a Custom node as a special type: cut them back to plain floats first.
    p = m.node(ue.MaterialExpressionWorldPosition)
    t = m.node(ue.MaterialExpressionTruncateLWC, x=-600)
    LIB.connect_material_expressions(p, '', t, '')
    return t


def materials():
    mpc = collection()
    T = lambda n: load(f'{G}/Textures/{n}')
    U = ue.MaterialUsage
    B = ue.BlendMode
    S = ue.MaterialShadingModel

    # Everything built: stone, metal, wood, cloth. Wet where the level says so.
    m = Mat('M_Surface', tangent_space_normal=False)
    vc, time = m.node(ue.MaterialExpressionVertexColor), m.node(ue.MaterialExpressionTime)
    c = m.custom(hl.SURFACE, {
        'UV': m.uv(), 'WP': world_pos(m), 'T': time, 'VC': (vc, ''), 'VCA': (vc, 'A'), 'NW': m.node(ue.MaterialExpressionVertexNormalWS),
        'TA': m.texture('A', T('T_concrete_A')), 'TN': m.texture('N', T('T_concrete_N'), True),
        'Metal': m.scalar('Metal', 0), 'Wet': m.scalar('Wet', 0.7), 'Rain': m.shared(mpc, 'Rain'), 'Bump': m.scalar('Bump', 1),
    }, more=[('Rough', F1), ('NormalW', F3), ('MetalO', F1), ('AO', F1)])
    m.to(c, 'return', P.MP_BASE_COLOR)
    m.to(c, 'Rough', P.MP_ROUGHNESS)
    m.to(c, 'NormalW', P.MP_NORMAL)
    m.to(c, 'MetalO', P.MP_METALLIC)
    m.use(U.MATUSAGE_NANITE, U.MATUSAGE_INSTANCED_STATIC_MESHES)
    surface = m.done()
    for l in LAYERS:
        n = l['name']
        instance(f'MI_{n}', surface, tex={'A': T(f'T_{n}_A'), 'N': T(f'T_{n}_N')}, scalar={'Metal': l['metal'], 'Wet': l['wetness'], 'Bump': l['normal']})

    # Neon tubes and lamps: real light sources to Lumen.
    m = Mat('M_Neon', shading_model=S.MSM_UNLIT)
    vc = m.node(ue.MaterialExpressionVertexColor)
    c = m.custom(hl.NEON, {'UV': m.uv(), 'UV1': m.uv(1), 'VC': (vc, ''), 'VCA': (vc, 'A'), 'T': m.node(ue.MaterialExpressionTime),
                           'G0': m.shared(mpc, 'Group0'), 'G1': m.shared(mpc, 'Group1'), 'G2': m.shared(mpc, 'Group2'), 'Gain': m.scalar('Gain', 1)})
    m.to(c, '', P.MP_EMISSIVE_COLOR)
    m.use(U.MATUSAGE_NANITE)
    m.done()

    m = Mat('M_Screen', shading_model=S.MSM_UNLIT)
    vc = m.node(ue.MaterialExpressionVertexColor)
    c = m.custom(hl.SCREEN, {'UV': m.uv(), 'VC': (vc, ''), 'VCA': (vc, 'A'), 'T': m.node(ue.MaterialExpressionTime), 'TA': m.texture('A', T('T_signage_A')), 'Gain': m.scalar('Gain', 0.5)})
    m.to(c, '', P.MP_EMISSIVE_COLOR)
    m.use(U.MATUSAGE_NANITE)
    m.done()

    # Posters, stickers, stains: laid into the wall behind them, so their edges are soft and the wall's own bumps show through.
    m = Mat('M_Decal', material_domain=ue.MaterialDomain.MD_DEFERRED_DECAL, blend_mode=B.BLEND_TRANSLUCENT)
    vc = m.node(ue.MaterialExpressionVertexColor)
    c = m.custom('float4 a = Texture2DSample(TA, TASampler, UV); float w = max(fwidth(a.a), 0.02); Alpha = saturate((a.a - 0.45) / w * 0.5 + 0.5) * VCA * 0.94; Rough = 0.5; return a.rgb * pow(max(VC, 0.0001), 2.2);',
                 {'UV': m.uv(), 'VC': (vc, ''), 'VCA': (vc, 'A'), 'TA': m.texture('A', T('T_signage_A'))}, more=[('Alpha', F1), ('Rough', F1)])
    m.to(c, 'return', P.MP_BASE_COLOR)
    m.to(c, 'Alpha', P.MP_OPACITY)
    m.to(c, 'Rough', P.MP_ROUGHNESS)
    m.done()

    # A drop of rain, big enough to see: nearly clear, picking up whatever neon is nearest.
    m = Mat('M_Drop', blend_mode=B.BLEND_TRANSLUCENT, translucency_lighting_mode=ue.TranslucencyLightingMode.TLM_SURFACE)
    c = m.custom('float f = 1 - saturate(dot(normalize(NW), normalize(Cam))); Alpha = lerp(0.10, 0.75, f * f); return float3(0.75, 0.85, 1.0);',
                 {'NW': m.node(ue.MaterialExpressionVertexNormalWS), 'Cam': m.node(ue.MaterialExpressionCameraVectorWS)}, more=[('Alpha', F1)])
    m.to(c, 'return', P.MP_BASE_COLOR)
    m.to(c, 'Alpha', P.MP_OPACITY)
    m.to(m.scalar('Rough', 0.08), '', P.MP_ROUGHNESS)
    m.to(m.scalar('Shine', 1), '', P.MP_SPECULAR)
    m.to(m.vector('Glint', (0.010, 0.014, 0.022, 1)), '', P.MP_EMISSIVE_COLOR)
    m.use(U.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.done()

    # Panes: nearly nothing head on, a mirror at a slant, beaded with rain.
    m = Mat('M_Glass', blend_mode=B.BLEND_TRANSLUCENT, two_sided=True, translucency_lighting_mode=ue.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    c = m.custom(hl.NOISE + '''
      float2 cell = UV * 60; float2 id = floor(cell), f = frac(cell) - 0.5;
      float r = SbN.h(id), size = 0.12 + 0.25 * SbN.h(id + 4.0);
      float2 d = f - (SbN.h2(id + 2.0) - 0.5) * 0.4;
      float bead = smoothstep(size, size * 0.5, length(d)) * step(0.7, r);
      NormalT = normalize(float3(d / size * bead * 0.6, 1));
      Alpha = lerp(0.10, 0.32, bead);
      Rough = 0.03;
      return Tint.rgb * 0.05;''', {'UV': m.uv(), 'Tint': m.vector('Tint', (0.72, 0.95, 1.0, 1))}, more=[('NormalT', F3), ('Alpha', F1), ('Rough', F1)])
    m.to(c, 'return', P.MP_BASE_COLOR)
    m.to(c, 'NormalT', P.MP_NORMAL)
    m.to(c, 'Alpha', P.MP_OPACITY)
    m.to(c, 'Rough', P.MP_ROUGHNESS)
    m.to(m.scalar('Shine', 1), '', P.MP_SPECULAR)
    m.done()

    m = Mat('M_Shard', blend_mode=B.BLEND_TRANSLUCENT, two_sided=True, translucency_lighting_mode=ue.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    fade = m.node(ue.MaterialExpressionPerInstanceCustomData, data_index=0, const_default_value=1.0)
    m.to(m.vector('Tint', (0.05, 0.07, 0.08, 1)), '', P.MP_BASE_COLOR)
    c = m.custom('return 0.35 * Fade;', {'Fade': fade}, out=F1)
    m.to(c, '', P.MP_OPACITY)
    m.to(m.scalar('Rough', 0.04), '', P.MP_ROUGHNESS)
    m.to(m.scalar('Shine', 1), '', P.MP_SPECULAR)
    m.use(U.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.done()

    # People, guns and props share one: painted colour, bumps and roughness, a mask for metal, glow and shade.
    m = Mat('M_Body')
    c = m.custom(hl.BODY, {
        'UV': m.uv(), 'WP': world_pos(m), 'T': m.node(ue.MaterialExpressionTime), 'NW': m.node(ue.MaterialExpressionVertexNormalWS),
        'TA': m.texture('A', T('T_runner_A')), 'TN': m.texture('N', T('T_runner_N'), True), 'TM': m.texture('M', T('T_runner_M'), True),
        'Glow': m.vector('Glow', (0.024, 0.87, 1, 1)), 'GlowGain': m.scalar('GlowGain', 9), 'Tint': m.vector('Tint', (1, 1, 1, 1)), 'Wet': m.scalar('Wet', 0.8), 'Hit': m.scalar('Hit', 0),
        'Cam': m.node(ue.MaterialExpressionCameraVectorWS),
    }, more=[('Rough', F1), ('NormalT', F3), ('MetalO', F1), ('AO', F1), ('Emit', F3)])
    m.to(c, 'return', P.MP_BASE_COLOR)
    m.to(c, 'Rough', P.MP_ROUGHNESS)
    m.to(c, 'NormalT', P.MP_NORMAL)
    m.to(c, 'MetalO', P.MP_METALLIC)
    m.to(c, 'AO', P.MP_AMBIENT_OCCLUSION)
    m.to(c, 'Emit', P.MP_EMISSIVE_COLOR)
    m.use(U.MATUSAGE_SKELETAL_MESH, U.MATUSAGE_NANITE, U.MATUSAGE_INSTANCED_STATIC_MESHES)
    body = m.done()
    for n, glow, wet in (('runner', (0.024, 0.87, 1, 1), 0.85), ('scrapper', (0.79, 1.0, 0.024, 1), 0.8), ('weapons', (0.024, 0.87, 1, 1), 0.5), ('props', (1, 0.45, 0.1, 1), 0.45)):
        instance(f'MI_{n}', body, tex={'A': T(f'T_{n}_A'), 'N': T(f'T_{n}_N'), 'M': T(f'T_{n}_M')}, vector={'Glow': glow}, scalar={'Wet': wet})

    # Hot things: tracers, sparks, shell glow. Colour and brightness come with each instance.
    m = Mat('M_Hot', shading_model=S.MSM_UNLIT, blend_mode=B.BLEND_ADDITIVE)
    cd = [m.node(ue.MaterialExpressionPerInstanceCustomData, data_index=i, const_default_value=1.0) for i in range(4)]
    c = m.custom('return float3(R, Gr, Bl) * I;', dict(zip(('R', 'Gr', 'Bl', 'I'), cd)))
    m.to(c, '', P.MP_EMISSIVE_COLOR)
    m.use(U.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.done()

    m = Mat('M_Brass')
    m.to(m.vector('Colour', (0.86, 0.6, 0.26, 1)), '', P.MP_BASE_COLOR)
    m.to(m.scalar('Metal', 1), '', P.MP_METALLIC)
    m.to(m.scalar('Rough', 0.24), '', P.MP_ROUGHNESS)
    m.use(U.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.done()

    m = Mat('M_Smoke', blend_mode=B.BLEND_TRANSLUCENT, translucency_lighting_mode=ue.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    c = m.custom(hl.SMOKE, {'NW': m.node(ue.MaterialExpressionVertexNormalWS), 'Cam': m.node(ue.MaterialExpressionCameraVectorWS), 'Rnd': m.node(ue.MaterialExpressionPerInstanceRandom),
                            'Life': m.node(ue.MaterialExpressionPerInstanceCustomData, data_index=0, const_default_value=0.3),
                            'Alpha': m.node(ue.MaterialExpressionPerInstanceCustomData, data_index=1, const_default_value=0.5)}, out=F1)
    fade = m.node(ue.MaterialExpressionDepthFade, x=-120, fade_distance_default=45.0)
    LIB.connect_material_expressions(c, '', fade, 'Opacity')
    m.to(m.vector('Colour', (0.62, 0.64, 0.68, 1)), '', P.MP_BASE_COLOR)
    m.to(fade, '', P.MP_OPACITY)
    m.use(U.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.done()

    m = Mat('M_Rain', shading_model=S.MSM_UNLIT, blend_mode=B.BLEND_TRANSLUCENT, disable_depth_test=False,
            translucency_pass=ue.MaterialTranslucencyPass.MTP_AFTER_MOTION_BLUR)     # or a turn of the head smears every drop into a bar
    op = m.node(ue.MaterialExpressionTruncateLWC, x=-600)
    LIB.connect_material_expressions(m.node(ue.MaterialExpressionObjectPositionWS), '', op, '')
    cam = m.node(ue.MaterialExpressionTruncateLWC, x=-600)
    LIB.connect_material_expressions(m.node(ue.MaterialExpressionCameraPositionWS), '', cam, '')
    c = m.custom(hl.RAIN_WPO, {'OP': op, 'Cam': cam, 'T': m.node(ue.MaterialExpressionTime), 'Rnd': m.node(ue.MaterialExpressionPerInstanceRandom),
                               'Wind': m.vector('Wind', (LEVEL['weather']['wind'][0], LEVEL['weather']['wind'][1], 0, 0)), 'Half': m.vector('Half', (900, 900, 600, 0)),
                               'TR': m.texture('Roof', T('T_runner_M'), True), 'At': m.vector('RoofAt', (-1e7, -1e7, 0, 0)), 'Size': m.vector('RoofSize', (2e7, 2e7, 1, 0))})
    m.to(c, '', P.MP_WORLD_POSITION_OFFSET)
    m.to(m.vector('Colour', (0.55, 0.68, 0.9, 1)), '', P.MP_EMISSIVE_COLOR)
    # A drop a hand's breadth from the lens would be a white stick: they fade in between one and five metres.
    m.to(m.custom('  return A * saturate((D - 110) / 400);', {'A': m.scalar('Alpha', 0.19), 'D': m.node(ue.MaterialExpressionPixelDepth)}, out=F1), '', P.MP_OPACITY)
    m.use(U.MATUSAGE_INSTANCED_STATIC_MESHES)
    m.done()

    m = Mat('M_Hole', material_domain=ue.MaterialDomain.MD_DEFERRED_DECAL, blend_mode=B.BLEND_TRANSLUCENT)
    c = m.custom(hl.HOLE, {'UV': m.uv(), 'Seed': m.scalar('Seed', 0.3)}, out=F1, more=[('Depth', F1), ('NormalT', F3)])
    d = m.custom('return lerp(0.012, 0.16, Depth) * float3(1, 0.98, 0.95);', {'Depth': (c, 'Depth')})
    m.to(d, '', P.MP_BASE_COLOR)
    m.to(c, 'return', P.MP_OPACITY)
    m.to(c, 'NormalT', P.MP_NORMAL)
    m.to(m.scalar('Rough', 0.85), '', P.MP_ROUGHNESS)
    m.done()
    say('materials done')


# ------------------------------------------------------------------ meshes
def nanite(mesh, on=True, keep=100.0):
    """Set straight on the mesh: the editor's own helper for this does not exist when nothing is on screen."""
    try:
        n = mesh.get_editor_property('nanite_settings')
        put(n, 'enabled', on)
        put(n, 'fallback_target', ue.NaniteFallbackTarget.PERCENT_TRIANGLES)
        put(n, 'fallback_percent_triangles', keep / 100.0)
        mesh.set_editor_property('nanite_settings', n)
    except Exception as e:                              # noqa: BLE001
        problems.append(f'nanite {mesh.get_name()}: {e}')


def dress(mesh, look):
    """Give each named slot its material. `look` maps a slot name to a material path."""
    slots = mesh.get_editor_property('static_materials')
    for i, s in enumerate(slots):
        # The importer may add a number when two files use the same slot name.
        name = str(s.get_editor_property('material_slot_name'))
        want = look(name)
        if want:
            mesh.set_material(i, load(want))
        else:
            problems.append(f'{mesh.get_name()}: no material for slot {name}')


def meshes():
    M = f'{G}/Materials'
    layer = {l['name']: f"{M}/MI_{l['name']}" for l in LAYERS}
    special = {'emit_neon': f'{M}/M_Neon', 'emit_screen': f'{M}/M_Screen', 'decal': f'{M}/M_Decal', 'glass': f'{M}/M_Glass', 'weapons': f'{M}/MI_weapons', 'props': f'{M}/MI_props', 'shard': f'{M}/M_Shard'}
    table = {**layer, **special}

    def look(name):
        if name in table:
            return table[name]
        return next((table[k] for k in sorted(table, key=len, reverse=True) if name.startswith(k)), None)
    for folder in ('Level', 'Weapons', 'Props', 'Fx'):
        bring(sorted((IMPORT / folder).glob('*.glb')), f'{G}/{folder}')
        flatten(folder)
        for path in EAL.list_assets(f'{G}/{folder}'):
            a = EAL.load_asset(path)
            if isinstance(a, ue.StaticMesh):
                n = a.get_name()
                dress(a, look)
                nanite(a, on=not n.startswith(('glass', 'shard', 'decal')))
                b = a.get_editor_property('body_setup')
                if b:
                    put(b, 'collision_trace_flag', ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if folder == 'Level' else ue.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)
                EAL.save_loaded_asset(a)
        for path in EAL.list_assets(f'{G}/{folder}'):
            a = EAL.load_asset(path)
            if isinstance(a, (ue.Material, ue.MaterialInstanceConstant)):
                EAL.delete_asset(path)                  # the importer's stand-ins
    # The rain streak: engine cube with its bounds stretched, so it is never culled while its shader moves it.
    streak = f'{G}/Fx/rain_streak'
    if EAL.does_asset_exist(streak):
        EAL.delete_asset(streak)
    s = EAL.duplicate_asset('/Engine/BasicShapes/Cube', streak)
    put(s, 'positive_bounds_extension', ue.Vector(1500, 1500, 1500))
    put(s, 'negative_bounds_extension', ue.Vector(1500, 1500, 1500))
    EAL.save_loaded_asset(s)
    say('meshes done')


def people():
    bring(sorted((IMPORT / 'Characters').glob('*.glb')), f'{G}/Characters')
    flatten('Characters')
    for path in EAL.list_assets(f'{G}/Characters'):
        a = EAL.load_asset(path)
        if isinstance(a, ue.SkeletalMesh):
            who = a.get_name().replace('SK_', '')
            mats = a.get_editor_property('materials')
            mi = load(f'{G}/Materials/MI_{who}')
            new = []
            for i in range(len(mats)):                  # each one read is a copy: collect the changed copies
                s = mats[i]
                s.set_editor_property('material_interface', mi)
                new.append(s)
            a.set_editor_property('materials', new)
            EAL.save_loaded_asset(a)
    for path in EAL.list_assets(f'{G}/Characters'):
        a = EAL.load_asset(path)
        if isinstance(a, (ue.Material, ue.MaterialInstanceConstant)):
            EAL.delete_asset(path)
    say('people done')


def sounds():
    bring(sorted((IMPORT / 'Audio').glob('*.wav')), f'{G}/Audio')
    near = fresh('ATT_Near', f'{G}/Audio', ue.SoundAttenuation, ue.SoundAttenuationFactory())
    s = near.get_editor_property('attenuation')
    put(s, 'falloff_distance', 3200.0)
    put(s, 'attenuation_shape_extents', ue.Vector(250, 0, 0))
    put(s, 'spatialization_algorithm', ue.SoundSpatializationAlgorithm.SPATIALIZATION_HRTF)
    put(s, 'enable_occlusion', True)
    put(s, 'enable_reverb_send', True)
    put(near, 'attenuation', s)
    EAL.save_loaded_asset(near)
    for path in EAL.list_assets(f'{G}/Audio'):
        a = EAL.load_asset(path)
        if isinstance(a, ue.SoundWave) and a.get_name().startswith(('music_', 'amb_')):
            put(a, 'looping', True)
            EAL.save_loaded_asset(a)
    say('sounds done')


# ------------------------------------------------------------------ the map
def v(p):
    return ue.Vector(*p)


def build_map():
    path = '/Game/Maps/LanternRow'
    levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    levels.new_level(path)

    def spawn(cls, pos=(0, 0, 0), rot=None, name=None, folder='Level'):
        a = actors.spawn_actor_from_class(cls, v(pos), rot or ue.Rotator(0, 0, 0))
        if name:
            a.set_actor_label(name)
        a.set_folder_path(folder)
        return a

    for n, kind in LEVEL['meshes'].items():
        if kind == 'gate':
            continue                                    # the game moves these
        a = spawn(ue.StaticMeshActor, name=n, folder='Look')
        c = a.static_mesh_component
        c.set_static_mesh(load(f'{G}/Level/{n}'))
        c.set_mobility(ue.ComponentMobility.STATIC)
        # Solid things are tagged, and the game decides what may hit them: bullets meet these real surfaces,
        # people and props meet the simple boxes the game lays down.
        c.set_collision_enabled(ue.CollisionEnabled.QUERY_ONLY if kind == 'static' else ue.CollisionEnabled.NO_COLLISION)
        c.set_collision_response_to_all_channels(ue.CollisionResponseType.ECR_IGNORE)
        a.tags = [kind]
        put(c, 'can_ever_affect_navigation', False)
        if kind in ('emit', 'decal', 'glass'):
            put(c, 'cast_shadow', False)

    # Every lamp and tube is a real light, all of them casting shadows: this is what MegaLights is for.
    k = math.pi
    for l in LEVEL['lights']:
        if l['intensity'] <= 0:
            continue
        spot = l['type'] == 'spot'
        rot = None
        if spot:
            rot = ue.MathLibrary.make_rot_from_x(v(l['dir']))
        a = spawn(ue.SpotLight if spot else ue.PointLight, l['pos'], rot, l['id'], 'Lights')
        c = a.get_component_by_class(ue.LocalLightComponent)
        c.set_mobility(ue.ComponentMobility.MOVABLE)
        put(c, 'intensity_units', ue.LightUnits.CANDELAS)
        c.set_intensity(l['intensity'] * k)
        c.set_light_color(ue.LinearColor(*l['color'], 1), True)   # the level's colours are linear: let Unreal store them so
        c.set_attenuation_radius(l['range'] * 1.2)
        put(c, 'source_radius', 2.5)
        if spot:
            c.set_outer_cone_angle(min(80, l.get('angle', 45)))
            c.set_inner_cone_angle(min(80, l.get('angle', 45)) * 0.5)
        if l['type'] == 'tube' and 'dir' in l:
            d = l['dir']
            length = 2 * math.sqrt(sum(x * x for x in d))
            put(c, 'source_length', max(4.0, length))
            a.set_actor_rotation(ue.MathLibrary.make_rot_from_z(v(d)) if length > 1 else ue.Rotator(0, 0, 0), False)
        put(c, 'volumetric_scattering_intensity', 0.6)
        put(c, 'cast_volumetric_shadow', False)
        if l['group'] >= 0:
            a.tags = [f"group{l['group']}"]

    key = LEVEL['key']
    aim = [t - p for t, p in zip(key['target'], key['pos'])]
    a = spawn(ue.SpotLight, key['pos'], ue.MathLibrary.make_rot_from_x(v(aim)), 'KeyLight', 'Lights')
    c = a.get_component_by_class(ue.LocalLightComponent)
    c.set_mobility(ue.ComponentMobility.MOVABLE)
    put(c, 'intensity_units', ue.LightUnits.CANDELAS)
    c.set_intensity(key['intensity'] * k)
    c.set_light_color(ue.LinearColor(*key['color'], 1), True)
    c.set_attenuation_radius(key['range'] * 1.6)
    c.set_outer_cone_angle(key['angle'])
    c.set_inner_cone_angle(key['angle'] * 0.7)
    put(c, 'source_radius', 6.0)
    put(c, 'volumetric_scattering_intensity', 2.5)
    put(c, 'cast_volumetric_shadow', True)

    # A little light from the city on the clouds, so the tops of things are not pure black.
    a = spawn(ue.SkyLight, (0, -2500, 1500), name='CityGlow', folder='Lights')
    c = a.light_component
    c.set_mobility(ue.ComponentMobility.MOVABLE)
    put(c, 'source_type', ue.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    put(c, 'cubemap', ue.load_asset('/Engine/EngineResources/GrayTextureCube'))
    c.set_light_color(ue.LinearColor(0.20, 0.27, 0.62, 1))
    c.set_intensity(0.7)

    f = LEVEL['fog']
    a = spawn(ue.ExponentialHeightFog, (0, -2500, 0), name='Haze', folder='Air')
    c = a.component
    c.set_fog_density(0.045)
    c.set_fog_height_falloff(0.04)
    put(c, 'fog_inscattering_luminance', ue.LinearColor(*[x * 0.5 for x in f['color']], 1))
    c.set_volumetric_fog(True)
    put(c, 'volumetric_fog_scattering_distribution', 0.45)
    put(c, 'volumetric_fog_extinction_scale', 1.6)
    put(c, 'volumetric_fog_distance', 6000.0)
    put(c, 'volumetric_fog_albedo', ue.Color(r=235, g=238, b=255, a=255))

    pp = spawn(ue.PostProcessVolume, name='Look', folder='Air')
    pp.set_editor_property('unbound', True)
    s = pp.get_editor_property('settings')

    def look(name, value):
        put(s, f'override_{name}', True)
        put(s, name, value)
    look('auto_exposure_method', ue.AutoExposureMethod.AEM_MANUAL)
    look('auto_exposure_apply_physical_camera_exposure', False)
    look('auto_exposure_bias', 0.6)
    look('bloom_method', ue.BloomMethod.BM_SOG)
    look('bloom_intensity', 0.55)
    look('vignette_intensity', 0.45)
    look('scene_fringe_intensity', 0.25)
    look('film_grain_intensity', 0.16)
    look('motion_blur_amount', 0.35)
    look('motion_blur_max', 3.0)
    look('local_exposure_highlight_contrast_scale', 0.75)
    look('local_exposure_shadow_contrast_scale', 0.85)
    look('color_saturation', ue.Vector4(1.06, 1.06, 1.06, 1))
    look('color_contrast', ue.Vector4(1.06, 1.06, 1.06, 1))
    look('color_gain_shadows', ue.Vector4(0.92, 0.95, 1.16, 1))
    look('lumen_scene_lighting_quality', 2.0)
    look('lumen_final_gather_quality', 2.0)
    look('lumen_reflection_quality', 2.0)
    look('lumen_front_layer_translucency_reflections', True)
    look('ray_tracing_ao', False)
    pp.set_editor_property('settings', s)

    b = LEVEL['bounds']
    mid = [(x + y) / 2 for x, y in zip(b['min'], b['max'])]
    size = [y - x for x, y in zip(b['min'], b['max'])]
    nav = spawn(ue.NavMeshBoundsVolume, (mid[0], mid[1], 150), name='Nav', folder='Game')
    nav.set_actor_scale3d(ue.Vector(size[0] / 200 + 1, size[1] / 200 + 1, 4))
    start = LEVEL['start']
    spawn(ue.PlayerStart, (start['pos'][0], start['pos'][1], 100), ue.Rotator(roll=0, pitch=0, yaw=start['yaw']), 'Start', 'Game')
    levels.save_current_level()
    say('map done:', len(LEVEL['lights']), 'lights')


RUN = {'textures': textures, 'materials': materials, 'meshes': meshes, 'people': people, 'sounds': sounds, 'map': build_map}
for step in STEPS:
    say('step', step)
    try:
        RUN[step]()
    except Exception:                                   # noqa: BLE001
        import traceback
        problems.append(f'STEP {step} FAILED\n' + traceback.format_exc())
        ue.log_error('slowburn: ' + problems[-1])
report = ROOT / 'Saved' / f"content_report_{'_'.join(STEPS) if len(STEPS) < 3 else 'all'}.txt"
report.parent.mkdir(exist_ok=True)
report.write_text('\n'.join(problems) or 'clean')
say('finished with', len(problems), 'notes, see', report)
