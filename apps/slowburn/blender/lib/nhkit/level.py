"""The authoring API. Blender axes (Z up, fronts face -Y), metres, degrees. See ../README.md."""
import functools
import math
import os
import random
import sys
from contextlib import contextmanager
import numpy as np
from . import geo as G
from . import glyphs, mats
from .fixtures import Fixtures
from .mats import color

FACING = {'-y': 0, '+x': 90, '+y': 180, '-x': -90}
FACTION_OF = {'lantern': 'rustmouth', 'choir': 'choir', 'tower': 'kurogane', 'helipad': 'kurogane', 'testroom': 'kurogane'}
FX = {'steady': 0, 'flicker': 1, 'pulse': 2, 'chase': 3, 'led': 4, 'equaliser': 5, 'screen': 6, 'ticker': 7}
ENEMIES = ('gunner', 'rusher', 'shotgunner', 'heavy', 'sniper', 'drone', 'boss')
WEAPONS = ('twins', 'hornet', 'loudhailer', 'longshot', 'shunt')


def _rot(rot):
    return FACING[rot] if isinstance(rot, str) else rot


def _proper(m3):
    """Split a (possibly mirrored) 3x3 into a rotation and a flag."""
    s = np.linalg.norm(m3, axis=0)
    r = m3 / s
    if np.linalg.det(r) < 0:
        r = r @ np.diag([-1.0, 1, 1])
    return r


class Rec:
    """Anything placed in the world; knows how to move with its surroundings."""
    pts, dirs, rots = (), (), ()

    def __init__(self, **kw):
        self.__dict__.update(kw)

    def moved(self, m):
        o = self.__class__(**self.__dict__)
        r = m[:3, :3]
        for k in self.pts:
            v = getattr(self, k)
            if v is not None:
                setattr(o, k, np.asarray(v) @ r.T + m[:3, 3])
        for k in self.dirs:
            v = getattr(self, k)
            if v is not None:
                setattr(o, k, r @ np.asarray(v, float))
        for k in self.rots:
            setattr(o, k, _proper(r @ getattr(self, k)))
        return o


class Part(Rec):
    """A piece of geometry. `.lo .hi .top .centre` help you stack things."""

    def moved(self, m):
        o = Part(**self.__dict__)
        if self.upright is not None and np.linalg.det(m[:3, :3]) < 0:  # lettering stays readable when mirrored
            f = self.upright
            m = m @ f @ np.diag([-1.0, 1, 1, 1]) @ np.linalg.inv(f)
        o.geo = self.geo.transformed(m)
        if self.upright is not None:
            o.upright = m @ self.upright
        return o

    @property
    def lo(self):
        return self.geo.lo

    @property
    def hi(self):
        return self.geo.hi

    @property
    def top(self):
        return float(self.geo.hi[2])

    @property
    def centre(self):
        return (self.geo.lo + self.geo.hi) / 2


class Box(Rec):
    pts, rots = ('c',), ('r',)


class Hull(Rec):
    pts = ('p',)


class Light(Rec):
    pts, dirs = ('pos',), ('dir',)


class Emitter(Rec):
    """What actually lights the bake: a simple stand-in mesh, or an analytic lamp."""

    def moved(self, m):
        o = Emitter(**self.__dict__)
        if self.geo is not None:
            o.geo = self.geo.transformed(m)
        else:
            o.pos = m[:3, :3] @ self.pos + m[:3, 3]
            o.dir = None if self.dir is None else m[:3, :3] @ self.dir
        return o


class Pane(Rec):
    pts, rots = ('pos',), ('r',)


class Prop(Rec):
    pts, rots = ('pos',), ('r',)


class Spot(Rec):
    """Covers, spawns, pickups, the exit: a floor point with a facing."""
    pts, dirs = ('pos',), ('dir',)


LISTS = ('parts', 'boxes', 'hulls', 'lights', 'emitters', 'panes', 'props', 'covers', 'spawns', 'pickups')


class Store:
    def __init__(self):
        for k in LISTS:
            setattr(self, k, [])

    def mark(self):
        return {k: len(getattr(self, k)) for k in LISTS}


class Level(Fixtures):
    def __init__(self, id, title='', subtitle='', bounds=((-10, -10, 0), (10, 10, 6)), faction=None, seed=7, ambience='street', music=None, exposure=1.0):
        self.id, self.title, self.subtitle = id, title or id.title(), subtitle
        self.bounds = (G.vec(bounds[0]), G.vec(bounds[1]))
        self.faction = faction or FACTION_OF.get(id, 'rustmouth')
        self.rng = random.Random(seed)
        self.store = self._cur = Store()
        self._m = np.eye(4)
        self._style = {'chunk': 'main', 'mat': 'concrete', 'tint': None, 'wet': 0.0, 'shadow': True, 'lm': 1.0, 'vary': 0.0, 'grime': 0.0}
        self._neon = 0
        self._kits = 0
        self.groups = {}
        self.key = None
        self.sky_light = (np.zeros(3), None)
        self.fog_spec = dict(color=color('#10132a') * 0.5, density=0.018, base=0.0, falloff=0.18)
        self.rain = (0.0, (0.0, 0.0))
        self.exposure = exposure
        self.audio = {'ambience': ambience, 'music': music or (id if id in ('lantern', 'choir', 'tower', 'helipad') else 'tower')}
        self.mirrors, self.probes_at, self.encounters, self.gates, self.story_lines = [], [], [], [], []
        self.start_at, self.exit_at = None, None
        self.views = {}
        self.sight = []
        self._built = None
        self._who, self._calls = None, 0

    # ------------------------------------------------------------ where and how
    @contextmanager
    def at(self, loc=(0, 0, 0), rot=None, scale=1.0):
        """Everything inside is placed relative to `loc`, turned by `rot` (degrees about Z, (x,y,z), or the side it faces: '+x')."""
        old = self._m
        self._m = old @ (loc if np.shape(loc) == (4, 4) else G.matrix(loc, _rot(rot), scale))
        try:
            yield self
        finally:
            self._m = old

    @contextmanager
    def style(self, **kw):
        """Defaults for everything inside: chunk, mat, tint, wet, shadow, lm, vary, grime."""
        bad = set(kw) - set(self._style)
        if bad:
            raise ValueError(f'unknown style {bad}')
        old = self._style
        self._style = {**old, **kw}
        try:
            yield self
        finally:
            self._style = old

    def chunk(self, name):
        return self.style(chunk=name)

    @contextmanager
    def kit(self):
        """Record an assembly without placing it: `with L.kit() as k: ...` then `L.place(k, loc, rot)` as often as you like."""
        k, old, om = Store(), self._cur, self._m
        self._cur, self._m = k, np.eye(4)
        try:
            yield k
        finally:
            self._cur, self._m = old, om

    def place(self, kit, loc=(0, 0, 0), rot=None, scale=1.0, tint=None, chunk=None):
        self._replay(kit, None, self._m @ G.matrix(loc, _rot(rot), scale), tint, chunk)

    def place_many(self, kit, spots, **kw):
        for s in spots:
            self.place(kit, *(s if np.ndim(s[0]) else (s,)), **kw)

    @contextmanager
    def mirror(self, x=None, y=None):
        """Build one side, get both: everything inside is repeated on the other side of the plane x = ... (or y = ...)."""
        start = self._cur.mark()
        yield self
        f = np.eye(4)
        i = 0 if x is not None else 1
        f[i, i], f[i, 3] = -1, 2 * (x if x is not None else (y or 0.0))
        self._replay(self._cur, start, self._m @ f @ np.linalg.inv(self._m))

    def array(self, n, step, start=(0, 0, 0)):
        """`for i in L.array(5, (2, 0, 0)): L.box(...)`: repeats with a growing offset."""
        old = self._m
        s0, st = G.vec(start), G.vec(step)
        try:
            for i in range(n):
                self._m = old @ G.matrix(s0 + st * i)
                yield i
        finally:
            self._m = old

    def _replay(self, src, start, m, tint=None, chunk=None):
        ids = {}
        self._kits += 1
        for k in LISTS:
            items = getattr(src, k)[start[k] if start else 0:]
            for r in items:
                o = r.moved(m)
                if k in ('parts', 'emitters', 'lights') and getattr(r, 'neon', -1) >= 0:
                    if r.neon not in ids:
                        ids[r.neon], self._neon = self._neon, self._neon + 1
                    o.neon = ids[r.neon]
                if k == 'parts':
                    if o.who:
                        o.who = (*o.who, self._kits)  # each placement is a thing of its own
                    if tint is not None and o.kind == 'static':
                        o.geo.c[:, :3] = np.clip(o.geo.c[:, :3] * color(tint), 0, 1)
                    if chunk:
                        o.chunk = chunk
                if k in ('panes', 'spawns', 'lights') and getattr(o, 'id', None):
                    o.id = f'{o.id}.{self._kits}'
                getattr(self._cur, k).append(o)

    def world(self, p):
        return self._m[:3, :3] @ G.vec(p) + self._m[:3, 3]

    # ------------------------------------------------------------ geometry
    def add(self, geo, loc=(0, 0, 0), rot=None, scale=1.0, mat=None, tint=None, wet=None, collide=None, shadow=None, chunk=None, lm=None,
            uv='world', uvrot=0.0, vary=None, grime=None, divide=None, surface=None):
        """Put any Geo into the level. All the shape methods below end up here and take the same options.
        mat      material name            tint   '#rrggbb', palette name or linear rgb; or a function (x, y, z) -> rgb with divide=metres
        wet      0..1 (or a function)     collide 'box', 'hull' or None
        shadow   casts key-light shadow   chunk  draw-call group                 lm    lightmap density: 1 normal, 0.3 cheap
        uv       'world' lines textures up across pieces, 'own' gives each piece its own offset    uvrot  degrees
        vary     random tint variation    grime  darkens towards the foot (0..1)
        """
        st = self._style
        pick = lambda v, k: st[k] if v is None else v
        m = self._m @ G.matrix(loc, _rot(rot), scale)
        mi = mats.index(pick(mat, 'mat'))
        surf = surface or mats.table()[mi]['surface']
        if collide in ('box', True):
            lo, hi = geo.lo, geo.hi
            self._box((lo + hi) / 2, (hi - lo) / 2, m, surf)
        elif collide == 'hull':
            self._cur.hulls.append(Hull(p=G.hull_points(geo.v @ m[:3, :3].T + m[:3, 3]), mat=surf))
        g = geo.transformed(m)
        if divide:
            g.divide(divide)
        off = None
        if uv == 'world':
            g.world_uv()
        else:
            off = (self.rng.random(), self.rng.random())
        tint, wet, vary, grime = pick(tint, 'tint'), pick(wet, 'wet'), pick(vary, 'vary'), pick(grime, 'grime')
        if callable(tint):
            g.c[:, :3] *= np.array([color(tint(*p)) for p in g.v])
        elif tint is not None:
            g.c[:, :3] *= color(tint)
        if vary:
            g.c[:, :3] *= 1 + vary * self.rng.uniform(-1, 1) + np.array([self.rng.uniform(-1, 1) for _ in range(3)]) * vary * 0.25
        if grime:
            z = g.lo[2]
            for h in (0.12, 0.4, 0.9):
                g.slice((0, 0, 1), z + h)
            f = np.clip(1 - (g.v[:, 2] - z) / 0.9, 0, 1) ** 1.6
            g.c[:, :3] *= (1 - grime * f)[:, None] * (1 - grime * 0.25 * f[:, None] * np.array([0, 0.35, 1.0]))
        g.c[:, 3] *= np.array([wet(*p) for p in g.v]) if callable(wet) else wet
        g.c = np.clip(g.c, 0, 1)
        p = Part(who=self._who, geo=g, kind='static', mat=mi, chunk=pick(chunk, 'chunk'), shadow=pick(shadow, 'shadow'), lm=pick(lm, 'lm'), uvrot=uvrot, uvoff=off, upright=None, neon=-1, fx=0, grp=-1)
        self._cur.parts.append(p)
        return p

    def _box(self, c, h, m, surf):
        r = m[:3, :3]
        s = np.linalg.norm(r, axis=0)
        self._cur.boxes.append(Box(c=r @ np.asarray(c, float) + m[:3, 3], h=np.maximum(np.asarray(h, float) * s, 0.005), r=_proper(r), mat=surf))

    def box(self, loc, size, rot=None, bevel=0.012, collide='box', **kw):
        """Bevelled box standing on `loc` (centre of its underside)."""
        s = np.asarray(size, float)
        return self.add(G.box(s, bevel).moved((0, 0, s[2] / 2)), loc, rot, collide=collide, **kw)

    def span(self, lo, hi, bevel=0.012, collide='box', **kw):
        """Bevelled box from corner to corner."""
        a, b = np.minimum(G.vec(lo), G.vec(hi)), np.maximum(G.vec(lo), G.vec(hi))
        return self.add(G.box(b - a, bevel), (a + b) / 2, collide=collide, **kw)

    def slab(self, lo, hi, z=0.0, t=0.25, bevel=0.01, **kw):
        """Floor, ceiling or deck from corner to corner; its upper face is at z."""
        return self.span((lo[0], lo[1], z - t), (hi[0], hi[1], z), bevel, **kw)

    def floor(self, lo, hi, z=0.0, t=0.25, mirror=True, wet=1.0, lm=1.15, **kw):
        """A slab that is also a mirror plane for the planar reflections."""
        if mirror:
            a, b = self.world((*lo[:2], z)), self.world((*hi[:2], z))
            self.mirrors.append((a, b))
        return self.slab(lo, hi, z, t, 0.0, wet=wet, lm=lm, **kw)

    def wall(self, a, b, h, t=0.2, z=0.0, openings=(), align='centre', bevel=0.012, collide=True, outline=None, **kw):
        """Wall along a -> b with holes. openings: (at, width, height, sill=0, 'arch'?), `at` = metres from a to the hole's centre.
        align 'left' / 'right': the body lies on that side of the line a -> b. Returns a part with .hole(i) for `with L.at(w.hole(0)):`,
        origin at the foot of the hole on the wall's centre line, x along the wall, -y out of the wall's right-hand side."""
        a, b = G.vec(a), G.vec(b)
        a[2] += z
        ln = float(np.linalg.norm((b - a)[:2]))
        deg = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        shift = {'centre': 0.0, 'left': t / 2, 'right': -t / 2}[align]
        foot = -0.02  # stands a little into the floor, so no groove shows along its base
        shape, holes, rects = [(0, foot), (ln, foot), (ln, h), (0, h)], [], []
        notch = []
        for o in openings:
            at, w, oh, sill = (*o[:3], o[3] if len(o) > 3 else 0.0)
            arch = len(o) > 4 and o[4] == 'arch'
            rects.append((at - w / 2, at + w / 2, sill, sill + oh))
            pts = G.arch_shape(w, oh) if arch else np.array([(-w / 2, 0), (w / 2, 0), (w / 2, oh), (-w / 2, oh)])
            pts = pts + (at, sill)
            if sill <= 1e-4:
                notch.append((at, np.concatenate([pts[:1], pts[1:][::-1]])))
            else:
                holes.append(pts)
        if notch:
            line = [(0, foot)]
            for _, q in sorted(notch, key=lambda x: x[0]):
                q = q.copy()
                q[[0, -1], 1] = foot
                line += [tuple(p) for p in q]
            shape = line + [(ln, foot), (ln, h), (0, h)]
        if outline is not None:
            shape = outline
        to_wall = np.eye(4)
        to_wall[:3, :3] = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
        to_wall[1, 3] = t / 2 + shift
        g = G.prism(shape, t, holes, bevel).transformed(to_wall)
        part = self.add(g, a, deg, **kw)
        m = self._m @ G.matrix(a, deg)
        if collide:
            surf = mats.table()[part.mat]['surface']
            for x0, x1, z0, z1 in _tile_rect(ln, h, rects):
                self._box(((x0 + x1) / 2, shift, (z0 + z1) / 2), ((x1 - x0) / 2, t / 2, (z1 - z0) / 2), m, surf)
        frames = [np.linalg.inv(self._m) @ m @ G.matrix(((x0 + x1) / 2, shift, z0)) for x0, x1, z0, _ in rects]
        part.hole = lambda i=0: frames[i]
        return part

    def room(self, lo, hi, h, t=0.25, doors=(), sides='-x+x-y+y', **kw):
        """Four walls round a rectangle (inner faces on the rectangle). doors: (side, at, width, height, sill, 'arch'?) with side
        '-x' '+x' '-y' '+y' and `at` measured along the wall from its lower x or y corner. Returns {side: wall}."""
        (x0, y0), (x1, y1) = lo[:2], hi[:2]
        run = {'-y': ((x0 - t, y0), (x1 + t, y0), 'right'), '+y': ((x0 - t, y1), (x1 + t, y1), 'left'),
               '-x': ((x0, y0), (x0, y1), 'left'), '+x': ((x1, y0), (x1, y1), 'right')}
        out = {}
        for s, (a, b, al) in run.items():
            if s in sides:
                ops = [(d[1] + (t if s[1] == 'y' else 0), *d[2:]) for d in doors if d[0] == s]
                out[s] = self.wall(a, b, h, t, openings=ops, align=al, **kw)
        return out

    def prism(self, outline, depth, loc=(0, 0, 0), rot=None, holes=(), bevel=0.012, **kw):
        """Polygon in the ground plane, extruded upwards."""
        return self.add(G.prism(outline, depth, holes, bevel), loc, rot, **kw)

    def lathe(self, pts, loc=(0, 0, 0), rot=None, seg=20, bevel=0.0, **kw):
        """Profile of (radius, z) from the foot up, turned about Z."""
        return self.add(G.lathe(pts, seg, bevel), loc, rot, **kw)

    def cylinder(self, loc, r, h, rot=None, seg=16, bevel=0.01, r2=None, collide=None, **kw):
        return self.add(G.cylinder(r, h, seg, bevel, r2), loc, rot, collide=collide, **kw)

    def sphere(self, loc, r, seg=14, squash=1.0, **kw):
        return self.add(G.sphere(r, seg, squash), loc, **kw)

    def sweep(self, shape, path, bevel=0.0, **kw):
        """2D shape (x right of travel, y up) along a 3D path; sharp corners are mitred."""
        own = {k: kw.pop(k) for k in ('closed', 'closed_shape', 'smooth', 'up', 'caps', 'scale', 'spin') if k in kw}
        return self.add(G.sweep(shape, path, bevel=bevel, **own), **kw)

    def tube(self, path, r=0.03, seg=8, elbow=0.0, closed=False, **kw):
        """Round bar along a path; elbow rounds the corners."""
        kw.setdefault('lm', 0.5)
        own = {k: kw.pop(k) for k in ('caps', 'scale') if k in kw}
        return self.add(G.tube(G.fillet(path, elbow, 4, closed) if elbow else path, r, seg, closed=closed, **own), **kw)

    def sheet(self, fn, nu, nv, thick=0.004, **kw):
        """Cloth or any surface from fn(u, v) -> (x, y, z)."""
        return self.add(G.sheet(fn, nu, nv, thick), **kw)

    def mesh(self, verts, faces, smooth=35.0, **kw):
        """Anything else: vertices and convex polygons (anticlockwise from outside)."""
        return self.add(G.from_faces(verts, faces, smooth), **kw)

    def text(self, text, loc, height=0.3, rot=None, font='sans', depth=0.04, mat='metal_brushed', **kw):
        """Solid raised letters on a wall: front at loc, facing -y."""
        g, w = glyphs.solid_text(text, font, height, depth)
        kw.setdefault('lm', 0.4)
        p = self.add(g.moved((0, -depth, 0)), loc, rot, mat=mat, **kw)
        p.upright = self._m @ G.matrix(loc, _rot(rot))
        p.width = w
        return p

    def collider(self, loc, size, rot=None, surface='concrete'):
        """Invisible solid box standing on loc."""
        s = np.asarray(size, float)
        self._box((0, 0, s[2] / 2), s / 2, self._m @ G.matrix(loc, _rot(rot)), surface)

    def hull(self, points, surface='concrete'):
        self._cur.hulls.append(Hull(p=np.array([self.world(p) for p in points]), mat=surface))

    # ------------------------------------------------------------ light
    def group(self, channel, col, mode='steady', speed=1.0, min=0.0, max=1.0):
        """One of three animated light groups (0, 1, 2). mode: steady flicker pulse beat strobe sweep."""
        self.groups[int(channel)] = dict(channel=int(channel), color=color(col), mode=mode, speed=speed, min=min, max=max)

    def _emit(self, geo, col, intensity, fx=0, group=-1, neon=-1, uv=None, upright=None):
        """Visible glowing geometry, already in local axes. No light of its own."""
        g = geo.transformed(self._m)
        if uv is not None:
            g.uv = np.asarray(uv, float)
        g.c[:, :3] *= np.clip(color(col), 0, 1)
        g.c[:, 3] = intensity / 32
        p = Part(who=self._who, geo=g, kind='emit', mat=0, chunk=self._style['chunk'], shadow=False, lm=0, uvrot=0, uvoff=None, upright=upright, neon=neon, fx=FX.get(fx, fx), grp=-1 if group is None else group)
        self._cur.parts.append(p)
        return p

    def _shine(self, geo, col, light, group, area=None, neon=-1):
        """Baked light from a stand-in mesh whose total output is `light` (brightness on a white wall 1 m away, straight ahead)."""
        c = color(col)
        if geo is not None and light > 0:
            g = geo.transformed(self._m)
            self._cur.emitters.append(Emitter(geo=g, pos=None, dir=None, kind='mesh', color=c, light=light, area=area, group=-1 if group is None else group, neon=neon, cone=None, size=0))

    def _level_light(self, kind, pos, col, light, group, dir=None, cone=None, reach=None, volumetric=True, name='l', neon=-1):
        r = reach or float(np.clip(math.sqrt(max(light, 1e-3) / 0.02), 2.5, 18))
        self._cur.lights.append(Light(id=name, type=kind, pos=self.world(pos), dir=None if dir is None else self._m[:3, :3] @ np.asarray(dir, float), color=color(col),
                                      intensity=float(light), range=r, cone=cone, group=-1 if group is None else group, volumetric=bool(volumetric), neon=neon))

    def new_neon(self):
        self._neon += 1
        return self._neon - 1

    def point_light(self, loc, col='warm', light=2.0, group=None, size=0.08, glow=True, reach=None):
        """A lamp without a shape. light = brightness of a white wall 1 m away (0.35 to 0.6 is 'normally lit')."""
        self._cur.emitters.append(Emitter(geo=None, pos=self.world(loc), dir=None, kind='point', color=color(col), light=light, area=None, group=-1 if group is None else group, neon=-1, cone=None, size=size))
        self._level_light('point', loc, col, light, group, reach=reach, volumetric=glow)

    def spot_light(self, loc, target, col='white', light=6.0, angle=35.0, group=None, size=0.05, glow=True, reach=None):
        """angle = full cone in degrees."""
        d = G.unit(G.vec(target) - G.vec(loc))
        self._cur.emitters.append(Emitter(geo=None, pos=self.world(loc), dir=self._m[:3, :3] @ d, kind='spot', color=color(col), light=light, area=None, group=-1 if group is None else group, neon=-1, cone=math.radians(angle), size=size))
        self._level_light('spot', loc, col, light, group, dir=d, cone=math.radians(angle) / 2, reach=reach, volumetric=glow)

    def area_light(self, loc, size, rot=None, col='white', light=4.0, group=None, glow=False, tilt=0.0):
        """Glowing rectangle that is not drawn: sky openings, big windows. Faces -y at rot 0; tilt 90 faces down."""
        w, h = size
        with self.at(loc, rot):
            with self.at((0, 0, 0), (tilt, 0, 0)):
                self._shine(_quad(w, h), col, light, group, w * h)
                self._level_light('point', (0, -0.05, 0), col, light, group, volumetric=glow)

    def key_light(self, pos, target, col='cold', light=60.0, angle=40.0, reach=24.0, shafts=1.0, kind='spot'):
        """The one shadowed real-time light. Only its bounce is baked. angle = full cone in degrees. For 'directional', light = brightness."""
        self.key = dict(type=kind, pos=G.vec(pos), target=G.vec(target), color=color(col), intensity=light, angle=math.radians(angle) / 2, range=reach, volumetric=shafts)

    def sky(self, col='#0b0d1a', strength=1.0, horizon=None):
        """Light from open sky and city glow: baked everywhere the sky can be seen."""
        self.sky_light = (color(col) * strength, None if horizon is None else color(horizon) * strength)

    def fog(self, col='#141830', density=0.018, base=0.0, falloff=0.18):
        self.fog_spec = dict(color=color(col), density=density, base=base, falloff=falloff)

    def weather(self, rain=0.0, wind=(0.0, 0.0)):
        self.rain = (rain, tuple(wind))

    # ------------------------------------------------------------ neon, signs, screens
    def neon_tube(self, points, col='magenta', intensity=11.0, r=0.013, light=1.0, group=None, fx='steady', smooth=False, bend=0.05, closed=False, back=True, neon=None, glow=True, seg=6):
        """Glass tube along 3D points. light = output per metre. It can be shot out. back=True adds clips behind it (towards +y)."""
        p = np.array([G.vec(q) for q in points])
        p = G.spline(p, 6, closed) if smooth else (G.fillet(p, bend, 3, closed) if len(p) > 2 else p)
        nid = self.new_neon() if neon is None else neon
        geo = G.tube(p, r, seg, closed=closed)
        run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        part = self._emit(geo, col, intensity, fx, group, nid, uv=np.c_[geo.uv[:, 0], geo.uv[:, 1]])
        path = _thin(p, 0.12, closed)
        self._shine(G.tube(path, max(r, 0.01), 4, caps=False, closed=closed), col, light * run[-1], group, 2 * max(r, 0.01) * run[-1], nid)
        if glow:
            self._tube_light(p, col, light * run[-1], group, nid)
        if back:
            for f in np.linspace(0.12, 0.88, max(2, int(run[-1] / 0.6))):
                q = np.array([np.interp(f * run[-1], run, p[:, i]) for i in range(3)])
                self.add(G.box((0.012, 0.05, 0.012), 0.002), q + (0, 0.026, 0), mat='rubber', shadow=False, lm=0.2)
        return part

    def _tube_light(self, p, col, light, group, nid=-1):
        """Best-fitting straight tube for fog and glints."""
        c = (p.min(0) + p.max(0)) / 2
        q = p - p.mean(0)
        w, v = np.linalg.eigh(q.T @ q)
        d = v[:, -1]
        ext = q @ d
        self._level_light('tube', c, col, light, group, dir=d * float(ext.max() - ext.min()) / 2, name='neon', neon=nid)

    def neon_text(self, text, loc, height=0.4, col='magenta', rot=None, font=None, intensity=11.0, light=1.0, group=None, fx='steady', r=None, plate=None, standoff=0.06, spacing=0.2):
        """Neon lettering facing -y, centred on loc (baseline). font=None uses our single-stroke alphabet; 'kanji', 'sans'... trace outlines.
        plate = material name for a backing panel. One sign = one shootable neon."""
        with self.at(loc, rot):
            if font is None:
                lines, w = glyphs.stroke_text(text, height, spacing)
                closed = [False] * len(lines)
            else:
                loops, w = glyphs.outlines(text, font, height, spacing * 0.3, 4)
                lines = [np.c_[q[:, 0], np.zeros(len(q)), q[:, 1]] for o, hs in loops for q in (o, *hs)]
                lines = [_thin(q, height * 0.012, True) for q in lines]
                closed = [True] * len(lines)
            r = r or max(0.008, height * (0.028 if font is None else 0.017))
            nid = self.new_neon()
            off = np.array([0, -standoff, 0])
            up = self._m.copy()
            total = 0.0
            for q, cl in zip(lines, closed):
                geo = G.tube(q + off, r, 6 if font is None else 5, closed=cl)
                self._emit(geo, col, intensity, fx, group, nid, upright=up)
                ln = float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum())
                total += ln
                self._shine(G.tube(_thin(q, height * 0.18, cl) + off, r, 3, caps=False, closed=cl), col, light * ln, group, 2 * r * ln, nid)
            self._level_light('tube', (0, -standoff, height / 2), col, light * total, group, dir=(w / 2, 0, 0), name='neon', neon=nid)
            if plate:
                self.box((0, 0.012 - standoff * 0.35, -height * 0.25), (w + height * 0.7, 0.024, height * 1.5), mat=plate, collide=None, lm=0.6, bevel=0.006)
            return w

    def glow_text(self, text, loc, height=0.6, col='magenta', rot=None, font='black', intensity=5.0, light=None, group=None, fx='steady', depth=0.09, body='#101116', standoff=0.03, spacing=0.05):
        """Channel letters: solid boxes with a glowing face, readable from far away and good for kanji. Faces -y, centred on loc (baseline)."""
        with self.at(loc, rot):
            loops, w = glyphs.outlines(text, font, height, spacing, 5)
            up = np.eye(4)
            up[:3, :3] = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
            up[1, 3] = -standoff
            nid, m, area = self.new_neon(), self._m.copy(), 0.0
            for o, hs in loops:
                p = self.add(G.prism(o, depth, hs, 0.004, 30).transformed(up), mat='metal_painted', tint=body, lm=0.35, shadow=False)
                p.upright = m
                face = G.prism(o, depth, hs, 0.006, 30, caps='top')
                face.keep_tris(face.face_normals()[:, 2] / np.maximum(np.linalg.norm(face.face_normals(), axis=1), 1e-12) > 0.99)
                self._emit(face.moved((0, 0, 0.003)).transformed(up), col, intensity, fx, group, nid, upright=m)
                area += abs(G._area(o)) - sum(abs(G._area(h)) for h in hs)
            li = area * intensity / math.pi if light is None else light
            self._shine(_quad(w, height * 0.8).moved((0, -standoff - depth - 0.02, height / 2)), col, li, group, w * height * 0.8, nid)
            self._level_light('tube', (0, -standoff - depth, height / 2), col, li, group, dir=(w / 2, 0, 0), name='neon', neon=nid)
            return w

    def neon_shape(self, shape, loc, size=0.8, col='magenta', rot=None, plate=None, **kw):
        """Faction marks and simple figures: circle, triangle, square, diamond, hexagon, arrow, wave, bolt, or a list of (x, z) points."""
        s = size / 2
        ang = lambda n, o: [(s * math.cos(math.radians(o + 360 * i / n)), s * math.sin(math.radians(o + 360 * i / n))) for i in range(n)]
        table = {'circle': (ang(24, 90), True), 'triangle': (ang(3, 90), True), 'square': ([(-s, -s), (s, -s), (s, s), (-s, s)], True), 'diamond': (ang(4, 90), True), 'hexagon': (ang(6, 90), True),
                 'arrow': ([(-s, 0), (s, 0), (s * 0.4, s * 0.5), (s, 0), (s * 0.4, -s * 0.5)], False), 'bolt': ([(s * 0.3, s), (-s * 0.35, 0.05 * s), (s * 0.3, -0.05 * s), (-s * 0.3, -s)], False),
                 'wave': ([(-s + 2 * s * i / 24, s * 0.25 * math.sin(i / 24 * 4 * math.pi)) for i in range(25)], False)}
        pts, closed = table[shape] if isinstance(shape, str) else (shape, False)
        with self.at(loc, rot):
            if plate:
                self.box((0, 0.0, -s * 1.25), (size * 1.25, 0.03, size * 1.25), mat=plate, collide=None, lm=0.6)
            return self.neon_tube([(x, -0.06, z) for x, z in pts], col, closed=closed, bend=0.0 if shape == 'circle' else 0.04, **kw)

    def region(self, name):
        """(u0, v0, u1, v1) of a signage atlas picture, v = 0 at the top."""
        reg = mats.atlas()[0]
        if name in reg:
            r = reg[name]
            return r['u0'], r['v0'], r['u1'], r['v1']
        if reg:
            raise ValueError(f'no signage region {name!r}. There are: {", ".join(sorted(reg))}')
        h = sum(ord(c) * (i + 3) for i, c in enumerate(name))
        return (h % 7) / 8, (h // 7 % 7) / 8, (h % 7) / 8 + 0.12, (h // 7 % 7) / 8 + 0.12

    def _picture(self, w, h, region):
        u0, v0, u1, v1 = self.region(region) if isinstance(region, str) else region
        g = _quad(w, h)
        return g, np.array([(u0, v1), (u1, v1), (u1, v0), (u0, v0)])

    def screen(self, region, loc, w, h, rot=None, intensity=3.0, col='white', light=None, group=None, fx='screen', frame=0.05, depth=0.08, tint_light=None):
        """Glowing picture from the signage atlas, facing -y, centred on loc. light=None works out a sensible output."""
        with self.at(loc, rot):
            if frame:
                self._bezel(w, h, frame, depth)
            g, uv = self._picture(w, h, region)
            self._emit(g.moved((0, -0.006, 0)), col, intensity, fx, group, uv=uv, upright=self._m.copy())
            li = w * h * intensity / math.pi * 0.55 if light is None else light
            self._shine(g.moved((0, -0.02, 0)), tint_light or col, li, group, w * h)
            self._level_light('point', (0, -0.15, 0), tint_light or col, li, group, volumetric=False, name='screen')

    def sign_box(self, region, loc, w, h, rot=None, depth=0.22, intensity=3.5, col='white', light=None, group=None, fx='screen', two_sided=False, tint_light=None, mat='metal_painted', tint='#15161c'):
        """Light box: metal case, glowing atlas picture in front (and behind). `loc` is its centre; it hangs in front of the wall (-y)."""
        with self.at(loc, rot):
            f = 0.035
            for z, s in ((h / 2 + f / 2, (w + 2 * f, depth, f)), (-h / 2 - f / 2, (w + 2 * f, depth, f))):
                self.box((0, -depth / 2, z - f / 2), s, mat=mat, tint=tint, collide=None, bevel=0.006, lm=0.5)
            for x in (-w / 2 - f / 2, w / 2 + f / 2):
                self.box((x, -depth / 2, -h / 2), (f, depth, h), mat=mat, tint=tint, collide=None, bevel=0.006, lm=0.5)
            self.box((0, -depth / 2 if two_sided else -depth * 0.4, -h / 2), (w, depth * 0.7, h), mat=mat, tint=tint, collide='box', bevel=0, lm=0.2)
            for back in ((False, True) if two_sided else (False,)):
                with self.at((0, 0, 0) if not back else (0, -depth, 0), 180 if back else 0):
                    g, uv = self._picture(w, h, region)
                    self._emit(g.moved((0, -depth * 0.9, 0)), col, intensity, fx, group, uv=uv, upright=self._m.copy())
                    li = w * h * intensity / math.pi * 0.6 if light is None else light
                    self._shine(g.moved((0, -depth * 0.93, 0)), tint_light or col, li, group, w * h)
                    self._level_light('point', (0, -depth - 0.12, 0), tint_light or col, li, group, volumetric=True, name='sign')

    def glow_panel(self, loc, w, h, rot=None, col='warm', intensity=2.5, light=None, group=None, fx='steady', uv_scale=None, glow=False, tilt=0.0):
        """Plain glowing rectangle facing -y (tilt 90: facing down): diffusers, lit windows, light walls."""
        with self.at(loc, rot):
            with self.at((0, 0, 0), (tilt, 0, 0)):
                g = _quad(w, h)
                s = uv_scale or (w, h)
                self._emit(g, col, intensity, fx, group, uv=np.array([(0, 0), (s[0], 0), (s[0], s[1]), (0, s[1])]))
                li = w * h * intensity / math.pi if light is None else light
                self._shine(g.moved((0, -0.012, 0)), col, li, group, w * h)
                self._level_light('point', (0, -0.1, 0), col, li, group, volumetric=glow, name='panel')

    def led_floor(self, lo, hi, z=0.02, tile=0.5, col='violet', intensity=2.0, group=2, light=None):
        """Dance floor of glowing tiles that react to the beat (fx 4, uv in tiles)."""
        w, d = hi[0] - lo[0], hi[1] - lo[1]
        with self.at(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, z), (-90, 0, 0)):
            g = _quad(w, d)
            self._emit(g, col, intensity, 'led', group, uv=np.array([(0, 0), (w / tile, 0), (w / tile, d / tile), (0, d / tile)]))
            li = w * d * intensity / math.pi * 0.5 if light is None else light
            self._shine(g.moved((0, -0.01, 0)), col, li, group, w * d)

    def equaliser(self, loc, w, h, bars=16, rot=None, col='magenta', intensity=4.0, group=2, light=None):
        """Wall of dancing bars (fx 5: uv.x counts bars, uv.y 0..1 upwards)."""
        with self.at(loc, rot):
            self._bezel(w, h, 0.04, 0.06)
            g = _quad(w, h)
            self._emit(g.moved((0, -0.006, 0)), col, intensity, 'equaliser', group, uv=np.array([(0, 0), (bars, 0), (bars, 1), (0, 1)]))
            self._shine(g.moved((0, -0.02, 0)), col, w * h * intensity / math.pi * 0.35 if light is None else light, group, w * h)

    def _bezel(self, w, h, f, depth):
        self.box((0, depth / 2, -h / 2), (w, depth, h), mat='rubber', collide=None, bevel=0, lm=0.2)
        for z in (h / 2, -h / 2 - f):
            self.box((0, depth / 2 - 0.02, z), (w + 2 * f, depth + 0.04, f), mat='metal_painted', tint='#101116', collide=None, bevel=0.006, lm=0.4)
        for x in (-w / 2 - f / 2, w / 2 + f / 2):
            self.box((x, depth / 2 - 0.02, -h / 2), (f, depth + 0.04, h), mat='metal_painted', tint='#101116', collide=None, bevel=0.006, lm=0.4)

    def decal(self, region, loc, w, h, rot=None, tint='white', alpha=1.0, spin=0.0, floor=False):
        """Atlas picture stuck on a surface: posters, stickers, grime, stains, arrows. Faces -y (or up with floor=True), centred on loc."""
        with self.at(loc, rot):
            with self.at((0, 0, 0.004) if floor else (0, -0.004, 0), (-90 if floor else 0, 0, spin) if floor else (0, spin, 0)):
                g, uv = self._picture(w, h, region)
                g = g.transformed(self._m)
                g.uv = uv
                g.c[:, :3], g.c[:, 3] = np.clip(color(tint), 0, 1), alpha
                self._cur.parts.append(Part(who=self._who, geo=g, kind='decal', mat=0, chunk=self._style['chunk'], shadow=False, lm=0, uvrot=0, uvoff=None, upright=self._m.copy(), neon=-1, fx=0, grp=-1))

    # ------------------------------------------------------------ glass and props
    def glass(self, loc, w, h, rot=None, kind='window', t=0.012, tint=(0.72, 0.95, 1.0), id=None):
        """Breakable pane standing on loc, facing -y. kind: window, mirror, tank, rail."""
        n = sum(len(s.panes) for s in {self.store, self._cur})
        with self.at(loc, rot):
            self._cur.panes.append(Pane(id=id or f'g{n}', pos=self.world((0, 0, h / 2)), r=_proper(self._m[:3, :3]), size=(w, h, t), kind=kind, tint=color(tint)))

    def glass_fixed(self, loc, w, h, rot=None, tint=(0.72, 0.95, 1.0), t=0.01, collide=True):
        """Unbreakable transparent surface (roof lights, shop fronts out of reach)."""
        with self.at(loc, rot):
            g = G.box((w, t, h), 0).moved((0, 0, h / 2)).transformed(self._m)
            g.c[:, :3], g.c[:, 3] = np.clip(color(tint), 0, 1), 0.25
            self._cur.parts.append(Part(who=self._who, geo=g, kind='glass', mat=0, chunk=self._style['chunk'], shadow=False, lm=0, uvrot=0, uvoff=None, upright=None, neon=-1, fx=0, grp=-1))
            if collide:
                self._box((0, 0, h / 2), (w / 2, t / 2, h / 2), self._m, 'glass')

    def prop(self, type, loc, rot=None):
        """Loose object from props.json; loc = where it stands."""
        with self.at(loc, rot):
            self._cur.props.append(Prop(type=type, pos=self.world((0, 0, 0)), r=_proper(self._m[:3, :3])))

    # ------------------------------------------------------------ gameplay
    def _spot(self, into, loc, face=None, yaw=0.0, **kw):
        """face: (x, y) point to look at, or yaw in degrees (0 looks along -y)."""
        a = math.radians(yaw)
        d = np.array([math.sin(a), -math.cos(a), 0.0])
        if face is not None:
            v = G.vec(face) - G.vec(loc)
            v[2] = 0
            d = G.unit(v)
        s = Spot(pos=self.world(loc), dir=self._m[:3, :3] @ d, **kw)
        if into:
            getattr(self._cur, into).append(s)
        return s

    def start(self, loc, face=None, yaw=0.0):
        self.start_at = self._spot(None, loc, face, yaw)

    def exit(self, loc, radius=1.5):
        self.exit_at = self._spot(None, loc, radius=radius)

    def cover(self, loc, threat, height='low'):
        """Somewhere to stand behind something. threat = (x, y) point on the dangerous side."""
        return self._spot('covers', loc, threat, height=height)

    def spawn(self, id, loc, face=None, yaw=0.0):
        return self._spot('spawns', loc, face, yaw, id=id)

    def pickup(self, kind, loc):
        if kind not in ('health', 'burn', *WEAPONS):
            raise ValueError(f'no pickup {kind!r}')
        return self._spot('pickups', loc, kind=kind)

    def encounter(self, id, title, trigger, waves, gates=(), checkpoint=None, faction=None):
        """trigger ((x0,y0),(x1,y1)) or 3D corners. waves: [(delay, when_left, 'gunner@s1 s2, rusher@s3, choir/heavy@s4')].
        checkpoint (x, y, z, yaw)."""
        lo, hi = trigger
        lo = (*lo, -0.5) if len(lo) == 2 else lo
        hi = (*hi, 3.0) if len(hi) == 2 else hi
        out = []
        for delay, left, who in waves:
            en = []
            for part in who.split(','):
                kind, spots = part.strip().split('@')
                fac, kind = kind.split('/') if '/' in kind else (faction or self.faction, kind)
                if kind not in ENEMIES:
                    raise ValueError(f'no enemy {kind!r}')
                en += [dict(type=kind, faction=fac, spawn=s) for s in spots.split()]
            out.append(dict(delay=float(delay), whenLeft=int(left), enemies=en))
        cp = checkpoint or (*(self.start_at.pos if self.start_at else (0, 0, 0)), 0)
        self.encounters.append(dict(id=id, title=title, lo=G.vec(lo), hi=G.vec(hi), waves=out, gates=list(gates), checkpoint=cp))

    @contextmanager
    def gate(self, id, loc, size, move, rot=None, start='open', surface='metal'):
        """A moving barrier: shapes added inside become the door (local origin at the middle of its foot). size of its collider,
        move = how it travels when it OPENS. It is lit by probes, not the lightmap."""
        with self.at(loc, rot):
            mark = self._cur.mark()
            m = self._m.copy()
            yield self
            for p in self._cur.parts[mark['parts']:]:
                if p.kind == 'static':
                    p.kind = f'gate_{id}'
            del self._cur.boxes[mark['boxes']:]
            h = np.asarray(size, float) / 2
            self.gates.append(dict(id=id, box=Box(c=m[:3, :3] @ np.array([0, 0, h[2]]) + m[:3, 3], h=h, r=_proper(m[:3, :3]), mat=surface), move=m[:3, :3] @ G.vec(move), start=start))

    def story(self, at, speaker, text):
        self.story_lines.append(dict(at=at, speaker=speaker, text=text))

    def reflection_probe(self, loc, lo, hi):
        """Where to photograph reflections from, and the box-shaped room they belong to."""
        self.probes_at.append((self.world(loc), self.world(lo), self.world(hi)))

    def view(self, name, cam, target, fov=52, hero=None):
        """Remember a camera for previews. hero (x, y, z, yaw) puts a stand-in Runner there for scale."""
        self.views[name] = dict(cam=G.vec(cam), target=G.vec(target), fov=fov, hero=hero)

    # ------------------------------------------------------------ results
    def preview(self, cam, target=None, out=None, w=960, h=440, spp=24, fov=52, hero=None, clean=False):
        """Path-traced picture with the game's materials, plus fog, halos, shafts and bloom painted on. cam may be a view name."""
        from . import preview
        if isinstance(cam, str):
            v = self.views[cam]
            out = out or f'/tmp/nh/{self.id}/{cam}.png'
            cam, target, fov, hero = v['cam'], v['target'], v['fov'], hero or v['hero']
        return preview.render(self, cam, target, out, w, h, spp, fov, hero, clean)

    def walkthrough(self, names=None, out=None, w=640, h=294, spp=16, cols=2):
        """Contact sheet of the saved views (or of (cam, target) pairs)."""
        from . import preview
        return preview.walkthrough(self, names or list(self.views), out or f'/tmp/nh/{self.id}/walk.png', w, h, spp, cols)

    def plan(self, out=None, scale=None, cut=None):
        """Annotated floor plan: solids, covers, spawns, triggers, sight lines."""
        from . import plan
        return plan.draw(self, out or f'/tmp/nh/{self.id}/plan.png', scale, cut)

    def build(self, preset='draft', out=None):
        """Cull, unwrap, bake and export. preset: 'none' (no bake, seconds), draft, mid, final."""
        from . import build
        return build.run(self, preset, out)

    def main(self):
        """Command line for level scripts: plan | look <name>... | view <name>... | walk | none | draft | mid | final | blend [file.blend]."""
        import sys
        a = sys.argv[1:] or ['plan']
        while a:
            c = a.pop(0)
            if c == 'plan':
                print(self.plan())
            elif c == 'walk':
                print(self.walkthrough())
            elif c in ('view', 'look'):
                names = []
                while a and a[0] in self.views:
                    names.append(a.pop(0))
                for n in names or list(self.views):
                    if c == 'view':
                        print(self.preview(n))
                    else:
                        print(self.preview(n, out=f'/tmp/nh/{self.id}/{n}_look.png', w=480, h=220, spp=16))
            elif c in ('clay', 'game'):
                from . import preview
                names = []
                while a and a[0] in self.views:
                    names.append(a.pop(0))
                for n in names or list(self.views):
                    print(getattr(preview, c)(self, n))
            elif c in ('baked', 'light'):
                from . import preview
                names = []
                while a and a[0] in self.views:
                    names.append(a.pop(0))
                for n in names or list(self.views):
                    print(preview.baked(self, n, f'/tmp/nh/{self.id}/{n}_{c}.png', plain=c == 'light'))
            elif c == 'blend':
                from . import blendfile
                blendfile.level_file(self, a.pop(0) if a and a[0].endswith('.blend') else None)
            elif c in ('none', 'draft', 'mid', 'final'):
                self.build(c)
            else:
                raise SystemExit(f'{c}? use: plan | clay | look | view | game | baked | light [{" ".join(self.views)}] | walk | none | draft | mid | final | blend')


def _remember(cls, names):
    """Label parts with the call in the level script that made them: (number, method, the script's own function)."""
    def wrap(name, fn):
        @functools.wraps(fn)
        def call(self, *a, **k):
            if self._who:  # a fixture building itself out of simpler calls
                return fn(self, *a, **k)
            f = sys._getframe(1)
            while f and os.path.dirname(os.path.abspath(f.f_code.co_filename)) == os.path.dirname(os.path.abspath(__file__)):
                f = f.f_back
            home = f.f_code.co_name if f else ''
            self._calls += 1
            self._who = (self._calls, name, '' if home.startswith('<') else home)
            try:
                return fn(self, *a, **k)
            finally:
                self._who = None
        return call

    for n in names:
        setattr(cls, n, wrap(n, getattr(cls, n)))


def _quad(w, h):
    """Rectangle facing -y, centred."""
    v = np.array([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], float)
    n = np.tile((0, -1.0, 0), (4, 1))
    return G.Geo(v, n, None, [(0, 1, 2), (0, 2, 3)], n)


def _thin(p, step, closed=False):
    """Drop points of a polyline that hardly change its shape (Douglas-Peucker), so light stand-ins stay tiny."""
    p = np.asarray(p, float)
    if len(p) < 4:
        return p

    def dp(a, b):
        if b - a < 2:
            return []
        d = p[b] - p[a]
        ln = np.linalg.norm(d)
        q = p[a + 1:b] - p[a]
        e = np.linalg.norm(np.cross(q, d), axis=1) / ln if ln > 1e-9 else np.linalg.norm(q, axis=1)
        i = int(np.argmax(e))
        return dp(a, a + 1 + i) + [a + 1 + i] + dp(a + 1 + i, b) if e[i] > step * 0.25 else []

    if closed:
        k = len(p) // 2
        idx = [0] + dp(0, k) + [k] + dp(k, len(p) - 1) + [len(p) - 1]
        q = p[sorted(set(idx))]
        return q if len(q) > 2 else p
    return p[[0] + dp(0, len(p) - 1) + [len(p) - 1]]


def _tile_rect(w, h, holes):
    """Cover a w x h wall minus rectangular holes with few boxes: full-height strips between holes, lintels and sills in them."""
    xs = sorted({0.0, w, *[max(0, min(w, x)) for r in holes for x in r[:2]]})
    out = []
    for x0, x1 in zip(xs, xs[1:]):
        if x1 - x0 < 1e-4:
            continue
        mid = (x0 + x1) / 2
        gaps = sorted((r[2], r[3]) for r in holes if r[0] < mid < r[1])
        z = 0.0
        for a, b in gaps + [(h, h)]:
            if a - z > 1e-3:
                if out and not gaps and abs(out[-1][1] - x0) < 1e-6 and out[-1][2:] == (0.0, h):
                    out[-1] = (out[-1][0], x1, 0.0, h)
                else:
                    out.append((x0, x1, z, a))
            z = max(z, b)
    return out


_remember(Level, [n for n in ('add box span slab floor wall prism lathe cylinder sphere sweep tube sheet mesh text neon_tube neon_text glow_text neon_shape screen sign_box '
                              'glow_panel led_floor equaliser decal glass_fixed').split()] + [n for n, f in vars(Fixtures).items() if callable(f) and not n.startswith('_')])
