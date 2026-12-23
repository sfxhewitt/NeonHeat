"""Dresses the map for a photograph or a film, without the game's code: props, panes, rain, and people in poses recorded from
the browser game (Import/dive.json, made by Tools/dive.mjs). Nothing here is saved into the map."""
import json
import math
import random
from pathlib import Path

import unreal as ue

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'Content/Data'
G = '/Game/Slowburn'
LEVEL = json.loads((DATA / 'lantern.json').read_text())
ACTORS = ue.get_editor_subsystem(ue.EditorActorSubsystem)
FAR = ue.Vector(0, 0, -5000)


def P(a):
    """Core metres to Unreal centimetres."""
    return ue.Vector(a[0] * 100, a[2] * 100, a[1] * 100)


def D(a):
    return ue.Vector(a[0], a[2], a[1])


def Q(a):
    return ue.Quat(-a[0], -a[2], -a[1], a[3])


def turn(q, v):
    """Core vector turned by a core quaternion."""
    x, y, z, w = q
    cx, cy, cz = y * v[2] - z * v[1] + w * v[0], z * v[0] - x * v[2] + w * v[1], x * v[1] - y * v[0] + w * v[2]
    return (v[0] + 2 * (y * cz - z * cy), v[1] + 2 * (z * cx - x * cz), v[2] + 2 * (x * cy - y * cx))


def spawn(cls, at=ue.Vector(0, 0, 0), rot=None):
    a = ACTORS.spawn_actor_from_class(cls, at, rot or ue.Rotator(0, 0, 0), True)
    a.set_folder_path('Set')
    return a


def part(actor, cls):
    """Adds a component to an actor that is already in the level, the way the editor's own Add button does. (Components
    added the way a game adds them are thrown away the moment the editor moves their actor.)"""
    sub = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    lib = ue.SubobjectDataBlueprintFunctionLibrary
    root = sub.k2_gather_subobject_data_for_instance(actor)[0]
    handle, why = sub.add_new_subobject(ue.AddNewSubobjectParams(parent_handle=root, new_class=cls))
    c = lib.get_object(lib.get_data(handle))
    if not c:
        raise RuntimeError(f'no {cls}: {why}')
    return c


def thing(mesh, at, rot=None, scale=None, shadow=True, material=None):
    a = spawn(ue.StaticMeshActor, at)
    c = a.static_mesh_component
    c.set_mobility(ue.ComponentMobility.MOVABLE)
    c.set_static_mesh(ue.load_asset(mesh))
    c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    if rot is not None:
        a.set_actor_rotation(rot.rotator(), False)
    if scale is not None:
        a.set_actor_scale3d(scale)
    if material:
        c.set_material(0, ue.load_asset(material))
    if not shadow:
        c.set_editor_property('cast_shadow', False)
    return a


class Many:
    """A pool of one mesh, moved every frame."""

    def __init__(self, mesh, material, n, custom=0, shadow=False):
        self.n = n
        self.a = spawn(ue.Actor)
        self.c = part(self.a, ue.InstancedStaticMeshComponent)
        self.c.set_editor_property('static_mesh', ue.load_asset(mesh))
        self.c.set_material(0, ue.load_asset(material))
        self.c.set_editor_property('cast_shadow', shadow)
        self.c.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        if custom:
            self.c.set_editor_property('num_custom_data_floats', custom)
        self.gone = ue.Transform(FAR, ue.Rotator(0, 0, 0), ue.Vector(0.001, 0.001, 0.001))
        self.c.add_instances([self.gone] * n, False, True)
        self.used = 0

    def show(self, items):
        """items: (Transform, custom floats)"""
        items = items[:self.n]
        k = max(self.used, len(items))
        if k:
            ts = [t for t, _ in items] + [self.gone] * (k - len(items))
            self.c.batch_update_instances_transforms(0, ts, True, True, True)
        for i, (_, data) in enumerate(items):
            for j, x in enumerate(data):
                self.c.set_custom_data_value(i, j, x, i == len(items) - 1 and j == len(data) - 1)
        self.used = len(items)


def dress():
    """What the game puts on the street when it starts."""
    for path in ue.EditorAssetLibrary.list_assets(f'{G}/Textures'):
        t = ue.load_asset(path)
        if isinstance(t, ue.Texture2D):                 # a picture cannot wait for the sharp version to stream in
            t.set_force_mip_levels_to_be_resident(3600, 0)
    kinds = json.loads((DATA / 'props.json').read_text())
    for p in LEVEL['props']:
        k = kinds.get(p['type'])
        if k:
            thing(f"{G}/Props/{k['mesh']}", ue.Vector(*p['pos']), ue.Quat(*p['q']))
    for g in LEVEL['glass']:
        thing('/Engine/BasicShapes/Cube', ue.Vector(*g['pos']), ue.Quat(*g['q']), pane(g), False, f'{G}/Materials/M_Glass')
    for g in LEVEL['gates']:
        a = spawn(ue.StaticMeshActor)
        a.static_mesh_component.set_mobility(ue.ComponentMobility.MOVABLE)
        a.static_mesh_component.set_static_mesh(ue.load_asset(f"{G}/Level/{g['mesh']}"))


def pane(g):
    # Width, height and thickness in the core's own axes (across, up, through); a turned pane keeps them in its own frame.
    w, h, t = g['size']
    return ue.Vector(w / 100, t / 100, h / 100)


class Rain:
    """Drops as real objects: hanging beads in Slowburn, streaks at full speed."""

    def __init__(self, lo, hi, n=4200, wind=(0.7, -0.35)):
        r = random.Random(7)
        self.lo, self.hi, self.wind = lo, hi, wind
        self.pool = Many('/Engine/BasicShapes/Sphere', f'{G}/Materials/M_Drop', n)
        self.seed = [(r.uniform(lo[0], hi[0]), r.uniform(lo[1], hi[1]), r.random(), r.uniform(8.0, 10.5), r.uniform(0.7, 1.4)) for _ in range(n)]

    def at(self, world, scale):
        tall = self.hi[2] - self.lo[2]
        lean = ue.Rotator(roll=math.degrees(math.atan2(-self.wind[1], 9)), pitch=math.degrees(math.atan2(self.wind[0], 9)), yaw=0)
        out = []
        for x, y, s, v, size in self.seed:
            fall = (s * tall + v * world) % tall
            t = fall / v
            z = self.hi[2] - fall
            long = 0.022 + v * scale / 60 * 0.55
            out.append((ue.Transform(ue.Vector((x + self.wind[0] * t) * 100, (y + self.wind[1] * t) * 100, z * 100), lean, ue.Vector(0.0055 * size, 0.0055 * size, long * size * (0.6 if scale > 0.5 else 1))), ()))
        self.pool.show(out)


class Body:
    def __init__(self, who, bones, kit=None):
        self.a = spawn(ue.Actor)
        self.c = part(self.a, ue.PoseableMeshComponent)
        mesh = ue.load_asset(f'{G}/Characters/SK_{who}')
        self.c.set_skinned_asset_and_update(mesh) if hasattr(self.c, 'set_skinned_asset_and_update') else self.c.set_skinned_asset(mesh)
        self.c.set_editor_property('bounds_scale', 4.0)
        for i in range(len(mesh.get_editor_property('materials'))):
            self.c.set_material(i, ue.load_asset(f'{G}/Materials/MI_{who}'))
        self.bones = [ue.Name(b) for b in bones]
        if kit is not None:
            for i, m in enumerate(mesh.get_editor_property('materials')):
                slot = str(m.get_editor_property('material_slot_name'))
                if slot.startswith('kit') and slot != f'kit{kit + 1}':
                    self.c.show_material_section(i, i, False, 0)
        self.guns = {}

    def pose(self, p, q):
        self.a.set_actor_location(P(p[0:3]), False, True)
        one = ue.Vector(1, 1, 1)
        for i, b in enumerate(self.bones):
            if (i + 1) * 4 > len(q):
                break
            t = ue.Transform(P(p[i * 3:i * 3 + 3]), Q(q[i * 4:i * 4 + 4]).rotator(), one)
            self.c.set_bone_transform_by_name(b, t, ue.BoneSpaces.WORLD_SPACE)
        self.settle(P(p[15:18]))

    how = None

    def settle(self, head):
        """In a still editor nothing ticks, so the new pose never reaches the picture by itself. Putting the component back
        into the world makes it look at its joints again; which nudge does that depends on the engine version."""
        mesh = self.c.get_skinned_asset()
        self.n = getattr(self, 'n', 0) + 1

        def swap():
            self.c.set_skinned_asset_and_update(None, False)
            self.c.set_skinned_asset_and_update(mesh, False)
        nudges = {
            'property': lambda: self.c.set_editor_property('bounds_scale', 4.0 + (self.n % 2) * 0.01),
            'same': lambda: self.c.set_skinned_asset_and_update(mesh, False),
            'lod': lambda: self.c.set_forced_lod(1 if self.n % 2 else 0) if hasattr(self.c, 'set_forced_lod') else None,
            'actor': lambda: self.a.set_editor_property('custom_time_dilation', 1.0 + (self.n % 2) * 0.001),
            'swap': swap,
        }

        def right():
            at = self.c.get_socket_transform('head', ue.RelativeTransformSpace.RTS_WORLD).translation
            return (at - head).length() < 1.0
        if Body.how:
            nudges[Body.how]()
            return
        for k, f in nudges.items():
            try:
                f()
            except Exception as e:                      # noqa: BLE001
                ue.log_warning(f'slowburn: nudge {k}: {e}')
            if right():
                Body.how = k
                return
        Body.how = 'property'
        Body.failed = True

    def hold(self, gun, hands):
        for k, h in enumerate(hands):
            key = (gun, k)
            if key not in self.guns:
                self.guns[key] = thing(f'{G}/Weapons/wpn_{gun}', FAR)
            self.guns[key].set_actor_location_and_rotation(P(h[0:3]), Q(h[3:7]).rotator(), False, True)


class Dive:
    """The recorded moment, one sixtieth of a second at a time."""
    HERO, FOE = (0.05, 0.75, 1.0), (1.0, 0.36, 0.06)

    def __init__(self):
        d = json.loads((ROOT / 'Import/dive.json').read_text())
        extra = json.loads((DATA / 'bodies.json').read_text())
        self.f = d['frames']
        self.hero = Body('runner', d['bones'] + [b['name'] for b in extra['runner']['extraBones']])
        self.foes = {}
        for x in self.f[0]['foes']:
            self.foes[x['id']] = Body('scrapper', d['bones'] + [b['name'] for b in extra['scrapper']['extraBones']], x['v'])
        self.clock, w = [], 0.0
        for f in self.f:
            w += f['dt']
            self.clock.append(w)
        self.flashes, self.sparks, self.puffs = [], [], []
        r = random.Random(3)
        for i, f in enumerate(self.f):
            for n, e in f['ev']:
                t = self.clock[i]
                if n == 'shot':
                    self.flashes.append((t, e['pos'], e['dir'], e['owner'] == 'hero', r.random()))
                    self.puffs.append((t, [e['pos'][k] + e['dir'][k] * 0.3 for k in range(3)], e['dir'], r.random()))
                if n in ('bulletWorld', 'bulletActor'):
                    away = e.get('normal') or [-x for x in e['dir']]
                    for _ in range(26 if n == 'bulletActor' else 18):
                        v = [away[k] * r.uniform(1, 6) + r.gauss(0, 2.4) for k in range(3)]
                        v[1] += 1.2
                        self.sparks.append((t, e['pos'], v, r.uniform(0.12, 0.5)))
        self.hot = Many('/Engine/BasicShapes/Sphere', f'{G}/Materials/M_Hot', 700, 4)
        self.smoke = Many('/Engine/BasicShapes/Sphere', f'{G}/Materials/M_Smoke', 40, 2)
        self.lamps = []
        for _ in range(10):
            a = spawn(ue.PointLight, FAR)
            c = a.get_component_by_class(ue.LocalLightComponent)
            c.set_mobility(ue.ComponentMobility.MOVABLE)
            c.set_editor_property('intensity_units', ue.LightUnits.CANDELAS)
            c.set_editor_property('source_radius', 3.0)
            c.set_attenuation_radius(520)
            self.lamps.append((a, c))

    def show(self, i):
        f, now = self.f[i], self.clock[i]
        h = f['hero']
        self.hero.pose(h['p'], h['q'])
        self.hero.hold(h['gun'], h['hands'])
        for x in f['foes']:
            b = self.foes[x['id']]
            b.pose(x['p'], x['q'])
            b.hold(x['gun'], [x['at']])
        hot, lamps = [], []

        def streak(at, d, long, wide, colour, power):
            n = math.sqrt(sum(k * k for k in d)) or 1
            rot = ue.MathLibrary.make_rot_from_z(D([k / n for k in d]))
            hot.append((ue.Transform(P(at), rot, ue.Vector(wide, wide, long)), (*colour, power)))
        for s in f['shots']:
            c = self.HERO if s['hero'] else self.FOE
            tail = min(0.9, s['age'] * s['v'] * 0.8 + 0.05) if f['scale'] < 0.5 else min(2.2, s['v'] / 60)
            back = [s['p'][k] - s['d'][k] * tail * 0.5 for k in range(3)]
            streak(back, s['d'], tail, 0.012, c, 14)
            streak(s['p'], s['d'], 0.10, 0.020, (1, 0.95, 0.85), 60)
            lamps.append((s['p'], c, 5.0))
        for t, at, d, mine, seed in self.flashes:
            age = (now - t) / 0.05
            if 0 <= age < 1:
                k = (1 - age) ** 1.5
                c = (0.55, 0.85, 1.0) if mine else (1.0, 0.62, 0.22)
                tip = [at[j] + d[j] * 0.22 for j in range(3)]
                streak(tip, d, 0.34 * (0.6 + k), 0.055 * k + 0.01, c, 45 * k)
                for a in range(5):
                    an = seed * 6 + a * 1.257
                    side = [math.cos(an), math.sin(an), 0]
                    dd = [side[j] + d[j] * 0.7 for j in range(3)]
                    streak([at[j] + d[j] * 0.1 + dd[j] * 0.06 for j in range(3)], dd, 0.20 * (0.5 + k) * (0.6 + 0.4 * math.sin(an * 7)), 0.018 * k + 0.004, c, 30 * k)
                lamps.insert(0, (tip, c, 60 * k))
        for t, at, v, life in self.sparks:
            age = now - t
            if 0 <= age < life:
                k = 1 - age / life
                drag = (1 - math.exp(-3 * age)) / 3
                p = [at[0] + v[0] * drag, max(0.01, at[1] + v[1] * drag - 4.9 * age * age), at[2] + v[2] * drag]
                vel = [v[0] * math.exp(-3 * age), v[1] * math.exp(-3 * age) - 9.8 * age, v[2] * math.exp(-3 * age)]
                sp = math.sqrt(sum(x * x for x in vel))
                streak(p, vel, 0.012 + sp * 0.012, 0.0035, (1.0, 0.45 + 0.4 * k, 0.10 + 0.4 * k * k), 38 * k + 2)
        self.hot.show(hot)
        puffs = []
        for t, at, d, seed in self.puffs:
            age = (now - t) / 0.7
            if 0 <= age < 1:
                size = 0.06 + 0.26 * math.sqrt(age)
                go = 0.45 * (1 - math.exp(-4 * age))
                puffs.append((ue.Transform(P([at[0] + d[0] * go, at[1] + d[1] * go + 0.12 * age, at[2] + d[2] * go]), ue.Rotator(seed * 90, seed * 360, 0), ue.Vector(size, size, size)), (age, 0.42 * (1 - age))))
        self.smoke.show(puffs)
        for n, (a, c) in enumerate(self.lamps):
            if n < len(lamps):
                at, col, power = lamps[n]
                a.set_actor_location(P(at), False, True)
                c.set_light_color(ue.LinearColor(*col, 1), True)
                c.set_intensity(power)
            else:
                c.set_intensity(0)
        return f


class Eye:
    """The camera, and the look that goes with the speed of time."""

    def __init__(self):
        self.a = spawn(ue.CameraActor)
        self.c = self.a.camera_component
        self.c.set_editor_property('constrain_aspect_ratio', False)
        self.pp = next(a for a in ACTORS.get_all_level_actors() if isinstance(a, ue.PostProcessVolume))
        self.levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)

    def look(self, at, rot, tall):
        """`tall` is the view from top to bottom in degrees, as the browser game counts it."""
        self.a.set_actor_location_and_rotation(at, rot, False, True)
        self.c.set_field_of_view(math.degrees(2 * math.atan(math.tan(math.radians(tall) / 2) * 16 / 9)))

    def core(self, cam):
        q = cam[3:7]
        self.look(P(cam[0:3]), ue.MathLibrary.make_rot_from_xz(D(turn(q, (0, 0, -1))), D(turn(q, (0, 1, 0)))), cam[7])

    def aim(self, at, to, tall):
        self.look(at, ue.MathLibrary.find_look_at_rotation(at, to), tall)

    def mood(self, slow, focus=None, fstop=2.8):
        """slow: 0 at full speed, 1 in Slowburn."""
        s = self.pp.get_editor_property('settings')

        def put(k, v):
            s.set_editor_property(f'override_{k}', True)
            s.set_editor_property(k, v)
        sat, con = 1.0 - 0.22 * slow, 1.06 + 0.06 * slow
        put('color_saturation', ue.Vector4(sat, sat, sat, 1))
        put('color_contrast', ue.Vector4(con, con, con, 1))
        put('vignette_intensity', 0.45 + 0.3 * slow)
        put('scene_fringe_intensity', 0.2 + 0.5 * slow)
        if focus:
            put('depth_of_field_fstop', fstop)
            put('depth_of_field_focal_distance', focus)
        self.pp.set_editor_property('settings', s)


class Camera:
    """Takes pictures one after another from the editor's own tick. `plan` yields (name, prepare function, ticks to wait)."""

    def __init__(self, out, plan, wide, high, eye, note, first=240.0, linger=24):
        self.out, self.plan, self.size, self.eye, self.note = out, iter(plan), (wide, high), eye, note
        import time
        self.now, self.t, self.state, self.wait, self.task, self.busy = time.time, time.time(), 'warm', 0, None, False
        self.first = first
        self.file = None
        for c in (f'r.HighResScreenshotDelay {linger}', 'viewmode lit', 't.MaxFPS 0',
                  # The editor quietly draws its own view smaller than the picture unless told otherwise.
                  'r.Editor.Viewport.ScreenPercentageMode.RealTime 0', 'r.Editor.Viewport.ScreenPercentageMode.NonRealTime 0', 'r.Editor.Viewport.MinRenderingResolution 0',
                  'r.Editor.Viewport.MaxRenderingResolution 8640', 'r.ScreenPercentage.Default 100', 'r.ScreenPercentage 100'):
            ue.SystemLibrary.execute_console_command(None, c)
        try:
            ue.EditorPythonScripting.set_keep_python_script_alive(True)
        except Exception as e:                          # noqa: BLE001
            note(f'keep alive: {e}')
        for f in (lambda: eye.levels.pilot_level_actor(eye.a), lambda: eye.levels.editor_set_game_view(True)):
            try:
                f()
            except Exception as e:                      # noqa: BLE001
                note(f'viewport: {e}')
        self.handle = ue.register_slate_post_tick_callback(self.tick)

    def stop(self, why):
        self.note(why)
        ue.unregister_slate_post_tick_callback(self.handle)
        ue.EditorPythonScripting.set_keep_python_script_alive(False)

    def tick(self, _):
        if self.busy:
            return
        self.busy = True
        try:
            if self.state == 'warm':
                if self.now() - self.t > self.first:
                    self.state = 'next'
            elif self.state == 'next':
                try:
                    name, prepare, self.wait = next(self.plan)
                except StopIteration:
                    return self.stop('done')
                prepare()
                self.file = self.out / f'{name}.png'
                self.state, self.t = 'wait', self.now()
            elif self.state == 'wait':
                self.wait -= 1
                if self.wait <= 0:
                    self.task = ue.AutomationLibrary.take_high_res_screenshot(*self.size, str(self.file), self.eye.a)
                    self.state, self.t = 'shoot', self.now()
            elif self.state == 'shoot':
                done = self.task.is_task_done() if self.task and self.task.is_valid_task() else self.file.exists()
                if done or self.now() - self.t > 40:
                    if not done:
                        self.note(f'{self.file.name}: no answer after 40 s')
                    self.state = 'next'
        except Exception as e:                          # noqa: BLE001
            import traceback
            self.stop(f'stopped: {e}\n{traceback.format_exc()}')
        finally:
            self.busy = False
