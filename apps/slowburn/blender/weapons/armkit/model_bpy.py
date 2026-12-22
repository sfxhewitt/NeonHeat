"""Builds every part in Blender (bpy), as its own named object with a live modifier stack.

A part script (guns_*.py, market.py ...) says what a part is: an outline, a profile, a set of cross-sections. Here Blender makes it:
  plate   the outline is filled and extruded (bmesh), the Bevel modifier cuts its edges by weight, a Boolean modifier cuts the
          holes with a flared cutter object, so a hole has its own chamfer
  lathe   the profile is a chain of edges, turned by the Screw modifier
  loft    rings bridged with bmesh's bridge tool, ends filled
  hull    rubble: Blender's convex hull of a point cloud
  mesh    leaves, labels, cloth: plain faces
The high poly is the same object with finer settings: rounder bevels, more steps, a last Bevel by angle that breaks every edge,
Subdivision where the form is soft, Weighted Normal on top. The low poly is the same stack with coarse settings, evaluated.
Texture coordinates come from the part script's own layout: each low-poly face finds the face it corresponds to.
"""
import math
import numpy as np
import bpy
import bmesh
from mathutils import Matrix
from .geo import _AX, _islands, area2, inset

C3 = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)      # the game's axes -> Blender's
AXES = {'x': np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float), 'y': np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float), 'z': np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]], float)}


def m4(r, t=(0, 0, 0)):
    m = np.eye(4); m[:3, :3] = r; m[:3, 3] = t; return m


C4 = m4(C3)


def rigid(m):
    """Can an object's location, rotation and scale say this?"""
    a = m[:3, :3]; g = a.T @ a; return np.abs(g - np.diag(np.diag(g))).max() < 1e-6 * max(np.abs(g).max(), 1e-12)


def scaled(m, unit):
    m = m.copy(); m[:3, 3] *= unit; return m


def collection(name, parent=None, hidden=False):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name); root = parent or bpy.context.scene.collection
    if c.name not in root.children:
        root.children.link(c)
    c.hide_render = c.hide_viewport = hidden; return c


# ---------------------------------------------------------------- base meshes (local axes, metres)
def _plate(r, u):
    """Outline in x, y; thickness along z. Returns (mesh, local -> part matrix)."""
    sg = -1 if r['axis'] == 'x' else 1; lo, hi = sorted((sg * r['h'][0] * u, sg * r['h'][1] * u)); near = 0 if sg < 0 else 2; bm = bmesh.new(); w = bm.edges.layers.float.new('bevel_weight_edge')
    f = bm.faces.new([bm.verts.new((a * u, b * u, lo)) for a, b in r['out']]); front = list(f.edges)
    up = bmesh.ops.extrude_face_region(bm, geom=[f], use_keep_orig=True); top = [v for v in up['geom'] if isinstance(v, bmesh.types.BMVert)]; bmesh.ops.translate(bm, vec=(0, 0, hi - lo), verts=top)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); s = set(top)
    for e in bm.edges:
        k = sum(v in s for v in e.verts)
        if k == near or (k != 1 and r['back']):              # the edges round both flat sides (only the near side of an open plate)
            e[w] = 1.0
    assert len(front) == len(r['out'])
    me = bpy.data.meshes.new('plate'); bm.to_mesh(me); bm.free(); a, b, h = _AX[r['axis']]; p = np.zeros((3, 3)); p[a, 0] = p[b, 1] = 1; p[h, 2] = sg
    return me, m4(p)


def _cutter(r, hole, u):
    """A hole's outline as a solid that flares out at the surface: one cut gives the hole and its chamfer."""
    q = np.asarray(hole, float); q = q[::-1] if area2(q) < 0 else q; hc = r['hc']; e = .5 * max(hc, .2) + .2; h0, h1 = r['h']; sg = -1 if r['axis'] == 'x' else 1; g = inset(q, -(hc + e))
    rows = [(h1 + e, g), (h1 - hc, q)] if hc else [(h1 + e, q)]
    rows += [(h0 + hc, q), (h0 - e, g)] if hc and r['back'] else [(h0 - e, q)]
    return _bridge([np.column_stack([k, np.full(len(k), sg * h)]) * u for h, k in rows], False, (True, True), 'cutter')


def _bridge(rings, loop, caps, name):
    """Rings of equal length -> skin (bmesh bridge), ends filled."""
    bm = bmesh.new(); R = []
    for q in rings:
        vs = []
        for p in q:
            vs.append(bm.verts.new(p))
        R.append(vs)
    m, k = len(R), len(R[0]); pairs = [(i, (i + 1) % m) for i in range(m if loop else m - 1)]
    for vs in R:
        for j in range(k):
            bm.edges.new((vs[j], vs[(j + 1) % k]))
    ok = True
    try:
        for i, i2 in pairs:
            es = [bm.edges.get((q[j], q[(j + 1) % k])) for q in (R[i], R[i2]) for j in range(k)]; got = bmesh.ops.bridge_loops(bm, edges=es)['faces']; want = {frozenset((R[i][j], R[i][(j + 1) % k], R[i2][(j + 1) % k], R[i2][j])) for j in range(k)}
            ok = ok and {frozenset(f.verts) for f in got} == want
    except RuntimeError:
        ok = False
    if not ok:                                            # a ring that touches itself: lay the quads one by one
        for f in bm.faces[:]:
            bm.faces.remove(f)
        for i, i2 in pairs:
            for j in range(k):
                bm.faces.new((R[i][j], R[i][(j + 1) % k], R[i2][(j + 1) % k], R[i2][j]))
    if not loop:
        for on, vs in zip(caps, (R[0][::-1], R[-1])):
            if on:
                bm.faces.new(vs)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-8); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-8); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me['bridged'] = ok; return me


def _profile(r, u):
    """Edges in the x-z plane; Screw turns them about z."""
    me = bpy.data.meshes.new('profile'); me.from_pydata([(q * u, 0, t * u) for t, q in r['prof']], [(i, i + 1) for i in range(len(r['prof']) - 1)], []); me.update()
    p = {'z': np.eye(3), 'y': np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float), 'x': np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)}[r['axis']]
    a = math.radians(r['phase']); z = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    return me, m4(p @ np.diag([r['sx'], r['sy'], 1.0]) @ z)


def _hull(r, u):
    bm = bmesh.new()
    for p in r['pts']:
        bm.verts.new(np.asarray(p) * u)
    bmesh.ops.convex_hull(bm, input=bm.verts[:]); bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(.6), verts=bm.verts[:], edges=bm.edges[:]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new('hull'); bm.to_mesh(me); bm.free(); return me, np.eye(4)


def _plain(p, u):
    """Faces as listed, once each (the back of a two-sided sheet is the same face turned over: kept)."""
    v, inv = np.unique(np.round(p.V, 6), axis=0, return_inverse=True); inv = np.ravel(inv); n = len(v); F = []; seen = set(); vs = list(v)
    for f in p.F:
        q = [int(inv[i]) for i in f]; key = frozenset(q)
        if key in seen:                                   # back side: its own vertices, or Blender drops it
            q = [i + n for i in q]
        seen.add(key); F.append(q)
    if any(max(q) >= n for q in F):
        vs = list(v) + list(v)
    me = bpy.data.meshes.new('sheet'); me.from_pydata([tuple(x * u) for x in np.asarray(vs)], [], F); me.update()
    used = np.zeros(len(vs), bool); used[[i for q in F for i in q]] = True
    if not used.all():
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.delete(bm, geom=[x for x in bm.verts if not x.link_faces], context='VERTS'); bm.to_mesh(me); bm.free()
    return me, np.eye(4)


# ---------------------------------------------------------------- a part as an object
class Source:
    """One part: Blender object, modifiers, and the two settings of them."""

    def __init__(self, p, name, unit, radius, col, cut_col):
        r = p.rec; self.p = p; self.unit = unit; self.kind = r['kind'] if r else 'mesh'; self.low, self.high = [], []; self.flipped = self.turned = False; self.double = self.kind == 'mesh' and len({frozenset(tuple(q) for q in np.round(p.V[list(f)], 4)) for f in p.F}) < len(p.F)
        if self.kind == 'plate':
            me, L = _plate(r, unit)
        elif self.kind == 'loft':
            me = _bridge(r['rings'] * unit, r['loop'], r['caps'], 'loft'); L = np.eye(4)
        elif self.kind == 'lathe':
            me, L = _profile(r, unit)
        elif self.kind == 'hull':
            me, L = _hull(r, unit)
        else:
            me, L = _plain(p, unit)
        me.name = name; me.shade_smooth(); self.ob = ob = bpy.data.objects.new(name, me); col.objects.link(ob); self.L = L; self.X = p.X if r else np.eye(4); self.fns = p.fns if r else []
        self.dev = .0004 * (radius / .0013)               # how far the high poly may stand proud of the low one
        soft = self.kind in ('loft', 'lathe') and p.smooth >= 55 and not p.flat; rnd = radius * .75
        if self.kind == 'plate' and r['c'] > 0:
            b = ob.modifiers.new('Edges', 'BEVEL'); b.limit_method = 'WEIGHT'; b.width = r['c'] * unit; b.offset_type = 'OFFSET'; b.use_clamp_overlap = False; b.profile = .5
            self._set(b, 'segments', r['cs'], max(4, r['cs'] * 2)); self.dev += r['c'] * unit * (.30 if r['cs'] == 1 else .08)
        if self.kind == 'plate' and r['holes']:
            for i, h in enumerate(r['holes']):
                c = bpy.data.objects.new(f'{name} cutter {i + 1}', _cutter(r, h, unit)); cut_col.objects.link(c); c.display_type = 'WIRE'; c.hide_render = True; c.parent = ob
                b = ob.modifiers.new(f'Hole {i + 1}', 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = c; b.solver = 'EXACT'
        if self.kind == 'lathe':
            s = ob.modifiers.new('Lathe', 'SCREW'); s.axis = 'Z'; s.angle = 2 * math.pi; s.screw_offset = 0; s.use_merge_vertices = True; s.merge_threshold = 1e-7; s.use_smooth_shade = True; s.use_normal_calculate = True
            n = r['n']; k = max(1, round(64 / n)) if 360 / n < p.smooth - 1 else 1; self._set(s, 'steps', n, n * k); self._set(s, 'render_steps', n, n * k)
            self.dev += max(q for _, q in r['prof']) * unit * (1 - math.cos(math.pi / n)) * (k > 1)
        if soft and self.kind == 'loft':
            self._creases(me, p.smooth); s = ob.modifiers.new('Soft form', 'SUBSURF'); s.boundary_smooth = 'PRESERVE_CORNERS'; self._set(s, 'levels', 0, 2); self._set(s, 'render_levels', 0, 2); self.dev += .0006 * (radius / .0013)
        if not p.flat and self.kind != 'mesh':
            b = ob.modifiers.new('Break edges', 'BEVEL'); b.limit_method = 'ANGLE'; b.angle_limit = math.radians(31); b.width = rnd; b.offset_type = 'OFFSET'; b.segments = 3; b.use_clamp_overlap = True; b.miter_outer = 'MITER_ARC'; b.harden_normals = False
            self.low.append((b, 'show_viewport', False)); self.high.append((b, 'show_viewport', True)); self.low.append((b, 'show_render', True)); self.high.append((b, 'show_render', True))
        w = ob.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL'); w.mode = 'FACE_AREA'; w.weight = 50; w.keep_sharp = True; self.low.append((w, 'show_viewport', False)); self.high.append((w, 'show_viewport', True))
        if self.fns or not rigid(self.X @ L):
            self._freeze(name)
        self.world = self.X @ self.L; self.mesh_kind = me

    def _set(self, mod, key, lo, hi):
        self.low.append((mod, key, lo)); self.high.append((mod, key, hi)); setattr(mod, key, lo)

    @staticmethod
    def _creases(me, deg):
        bm = bmesh.new(); bm.from_mesh(me); c = bm.edges.layers.float.new('crease_edge')
        for e in bm.edges:
            if not e.is_manifold or e.calc_face_angle(0) > math.radians(min(deg, 50)):
                e[c] = 1.0
        bm.to_mesh(me); bm.free()

    def settings(self, which):
        for mod, key, v in getattr(self, which):
            setattr(mod, key, v)

    def evaluated(self, which):
        self.settings(which); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); return bpy.data.meshes.new_from_object(self.ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)

    def _freeze(self, name):
        """Bent or squashed parts: apply the stack, then the bend, to both versions. They stay as plain meshes."""
        out = {}
        for which in ('low', 'high'):
            me = self.evaluated(which); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3).astype(float) / self.unit; v = v @ self.L[:3, :3].T
            for X, fn in self.fns:
                v = v @ X[:3, :3].T + X[:3, 3]; v = np.array([fn(*q) for q in v], float)
            if not self.fns:
                v = v @ self.X[:3, :3].T + self.X[:3, 3]
            me.vertices.foreach_set('co', (v * self.unit).astype(np.float32).ravel()); me.update(); me.name = f'{name} {which}'
            if 'custom_normal' in me.attributes:
                me.attributes.remove(me.attributes['custom_normal'])
            out[which] = me
        for m in list(self.ob.modifiers):
            if m.type != 'WEIGHTED_NORMAL':
                self.ob.modifiers.remove(m)
        w = self.ob.modifiers['Weighted normals']; self.L = np.eye(4); self.X = self.X if self.fns else np.eye(4); self.low = [(self.ob, 'data', out['low']), (w, 'show_viewport', False)]; self.high = [(self.ob, 'data', out['high']), (w, 'show_viewport', True)]; self.fns = []; self.kind = 'mesh'

    # ------------------------------------------------------------ low poly
    def lowpoly(self):
        """-> polygons of the coarse version in part axes and model units: corners, corner normals, layout, island, material, reused?"""
        me = self.evaluated('low'); p = self.p; np_ = len(me.polygons); nl = len(me.loops); co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); W = self.world[:3, :3]
        V = co.reshape(-1, 3).astype(float) / self.unit @ W.T + self.world[:3, 3]; li = np.empty(nl, int); me.loops.foreach_get('vertex_index', li); st = np.empty(np_, int); me.polygons.foreach_get('loop_start', st); cnt = np.empty(np_, int); me.polygons.foreach_get('loop_total', cnt)
        F = [li[s:s + c] for s, c in zip(st, cnt)]; det = np.linalg.det(W) < 0; pn = p.normals(); pa = np.linalg.norm(pn, axis=1); pn = pn / np.maximum(pa, 1e-12)[:, None]; size = max(np.ptp(p.V, axis=0).max(), 1e-9); tol = 2e-4 * size
        corner = {}
        key = lambda P: tuple(sorted(tuple(np.round(q / (tol * 4)).astype(int)) for q in P))
        for i, f in enumerate(p.F):
            corner.setdefault(key(p.V[list(f)]), []).append(i)
        me.calc_loop_triangles(); probe = {}                # a point that is surely on each face: the middle of its biggest triangle
        for t in me.loop_triangles:
            q = V[list(t.vertices)]; a = np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0]))
            if a > probe.get(t.polygon_index, (-1,))[0]:
                probe[t.polygon_index] = (a, q.mean(0))
        ref = np.full(np_, -1); U = [None] * np_; sign = np.zeros(np_)
        for k, f in enumerate(F):
            P = V[f]; n = .5 * np.sum(np.cross(P, np.roll(P, -1, 0)), 0); a = np.linalg.norm(n); n = n / max(a, 1e-12)
            if a < 1e-9 * size * size:
                continue
            c = probe[k][1]; best = None
            for i in range(len(p.F)):
                d = float(pn[i] @ n)
                if abs(d) < (.93 if p.partial else .5):
                    continue
                Q = p.V[list(p.F[i])]; g = _gap(c, Q, pn[i]) + abs((c - Q[0]) @ pn[i]) + (.5 * tol if d < 0 else 0) + max(0, .985 - abs(d)) * size * .5
                if best is None or g < best[0]:
                    best = (g, i, d)
            if best is None or (p.partial and best[0] > .012 * size):
                continue
            i = best[1]; ref[k] = i; sign[k] = best[2]; Q = p.V[list(p.F[i])]; dd = np.linalg.norm(P[:, None] - Q[None], axis=2); j = dd.argmin(1)
            if dd.min(1).max() < tol * 4 and len(set(j)) == len(j):
                U[k] = np.asarray(p.U[i])[j]
            else:                                         # a piece of a flat face: the layout is a plane too
                A = np.column_stack([Q - Q.mean(0), np.ones(len(Q))]); s, *_ = np.linalg.lstsq(A, np.asarray(p.U[i]), rcond=None); U[k] = np.column_stack([P - Q.mean(0), np.ones(len(P))]) @ s
        ok = ref >= 0; neg = sign[ok] < 0
        if ok.any() and (neg.mean() > .5) != det and not self.turned:   # came out inside out (Blender cannot know, on an open form): turn it, start again
            self.turned = True; screw = self.ob.modifiers.get('Lathe')
            if screw:
                screw.use_normal_flip = not screw.use_normal_flip
            for q in {self.ob.data, *[v for _, key, v in self.low + self.high if key == 'data']} if not screw else ():
                q.flip_normals()
            bpy.data.meshes.remove(me); return self.lowpoly()
        self.report = (int((~ok).sum()), float(sum(np.linalg.norm(.5 * np.sum(np.cross(V[F[k]], np.roll(V[F[k]], -1, 0)), 0)) for k in np.nonzero(ok)[0])), float(pa.sum()), int((neg != self.flipped).sum()))
        # hard edges where the part script says so, then Blender's weighted normals over the rest
        for poly in me.polygons:
            poly.use_smooth = True
        edge = {}
        for k in range(np_):
            for a, b in zip(F[k], np.roll(F[k], -1)):
                edge.setdefault((min(a, b), max(a, b)), []).append(k)
        sharp = np.zeros(len(me.edges), bool); ev = np.empty(len(me.edges) * 2, int); me.edges.foreach_get('vertices', ev); fnn = np.array([unit_n(V[f]) for f in F])
        for e, (a, b) in enumerate(ev.reshape(-1, 2)):
            ks = edge.get((min(a, b), max(a, b)), [])
            if len(ks) != 2 or ref[ks[0]] < 0 or ref[ks[1]] < 0:
                sharp[e] = True
            else:
                i, j = ref[ks[0]], ref[ks[1]]; sharp[e] = i != j and fnn[ks[0]] @ fnn[ks[1]] < p.limit(i, j)
        at = me.attributes.get('sharp_edge') or me.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE'); at.data.foreach_set('value', sharp); me.update()
        bad = np.nonzero(~ok)[0]
        tmp = bpy.data.objects.new('tmp', me); bpy.context.scene.collection.objects.link(tmp)
        if len(bad):                                      # hidden faces the script leaves out
            bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[i] for i in bad], context='FACES_ONLY'); bm.to_mesh(me); bm.free()
        w = tmp.modifiers.new('w', 'WEIGHTED_NORMAL'); w.mode = 'FACE_AREA'; w.weight = 50; w.keep_sharp = True; bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); e = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg), depsgraph=dg)
        N = np.empty(len(e.loops) * 3, np.float32); e.corner_normals.foreach_get('vector', N); N = N.reshape(-1, 3).astype(float) @ np.linalg.inv(W); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); keep = np.nonzero(ok)[0]; assert len(e.polygons) == len(keep)
        e.calc_loop_triangles(); tri = np.empty(len(e.loop_triangles) * 3, int); e.loop_triangles.foreach_get('loops', tri); tp = np.empty(len(e.loop_triangles), int); e.loop_triangles.foreach_get('polygon_index', tp); eli = np.empty(len(e.loops), int); e.loops.foreach_get('vertex_index', eli); eco = np.empty(len(e.vertices) * 3, np.float32); e.vertices.foreach_get('co', eco); EV = eco.reshape(-1, 3).astype(float) / self.unit @ W.T + self.world[:3, 3]; est = np.empty(len(e.polygons), int); e.polygons.foreach_get('loop_start', est)
        tri = tri.reshape(-1, 3); UU = np.concatenate([U[k] for k in keep]) if len(keep) else np.zeros((0, 2)); T = dict(P=EV[eli[tri]], N=N[tri], U=UU[tri], ref=ref[keep][tp])
        if self.flipped != bool(det):
            T = {k: (v[:, ::-1] if k != 'ref' else v) for k, v in T.items()}
        g = np.cross(T['P'][:, 1] - T['P'][:, 0], T['P'][:, 2] - T['P'][:, 0]); s = np.sign(np.sum(g * pn[T['ref']], 1)); fl = s < 0         # winding follows the script's outside
        for k in ('P', 'N', 'U'):
            T[k][fl] = T[k][fl][:, ::-1]
        T['N'] = np.where((np.sum(T['N'] * pn[T['ref']][:, None], 2) < 0)[..., None], -T['N'], T['N'])
        bpy.data.objects.remove(tmp); bpy.data.meshes.remove(e); return T


def unit_n(P):
    n = np.sum(np.cross(P, np.roll(P, -1, 0)), 0); return n / max(np.linalg.norm(n), 1e-12)


def _gap(c, Q, n):
    """Distance from c to polygon Q measured in its plane, 0 inside."""
    a = np.roll(Q, -1, 0) - Q; ins = 0; d = 1e18; u = a[0] / max(np.linalg.norm(a[0]), 1e-12); v = np.cross(n, u); x, y = (Q - c) @ u, (Q - c) @ v; x2, y2 = np.roll(x, -1), np.roll(y, -1)
    k = (y > 0) != (y2 > 0); t = np.where(k, x + (0 - y) * (x2 - x) / np.where(k, y2 - y, 1), -1); ins = np.count_nonzero(k & (t > 0)) % 2
    if ins:
        return 0.0
    ex, ey = x2 - x, y2 - y; s = np.clip(-(x * ex + y * ey) / np.maximum(ex * ex + ey * ey, 1e-18), 0, 1); d = np.hypot(x + s * ex, y + s * ey).min(); return float(d)


# ---------------------------------------------------------------- whole models
def short(name):
    return name.replace('wpn_', '').replace('prop_', '')


def build(models, radius):
    """Every model in Blender. -> (dicts like Model.build() but with Blender's low poly, {model name: [(object, Source)]})."""
    bpy.ops.wm.read_factory_settings(use_empty=True); src = collection('source parts'); cut = collection('cutters', hidden=True); builds, objs = [], {}
    for m in models:
        nm = short(m.name); col = collection(f'{nm} parts', src); cc = collection(f'{nm} cutters', cut); root = bpy.data.objects.new(f'{nm} parts', None); root.empty_display_size = .02; col.objects.link(root)
        out = dict(P=[], N=[], U=[], isl=[], part=[], mat=[], slave=[], item=[]); isl = 0; mats, tags, flats, dens, seen, used, dev = {}, [], [], [], {}, {}, []; lst = []
        for it, (p, M, slave) in enumerate(m.items):
            if id(p) not in seen:
                k = used[p.tag] = used.get(p.tag, 0) + 1; s = Source(p, f'{nm} {p.tag or "part"}' + (f' {k}' if k > 1 else ''), m.unit, radius, col, cc); T = s.lowpoly(); ids, c = _islands(p); seen[id(p)] = (s, T, isl, ids, len(tags)); isl += c; tags.append(p.tag); flats.append(p.flat); dens += [p.dens * m.dens] * c; ob = s.ob
                miss, a, b, odd = s.report
                if abs(a - b) > .004 * b or odd:
                    print(f'  ! {nm} {p.tag} ({s.kind}): Blender area {a:.1f}, script {b:.1f}, unmatched {miss}, odd {odd}')
            else:
                s = seen[id(p)][0]; ob = s.ob.copy(); ob.name = f'{s.ob.name} copy'; col.objects.link(ob)        # linked data: edit one, all follow
                for b in [x for x in ob.modifiers if x.type == 'BOOLEAN']:      # but each needs its cutters where it is
                    c = b.object.copy(); c.parent = ob; cc.objects.link(c); b.object = c
            s, T, base, ids, idx = seen[id(p)]; ob.parent = root; ob.matrix_local = Matrix(C4 @ scaled(M, m.unit) @ scaled(s.world, m.unit)); lst.append((ob, s))
            A = M[:3, :3]; P = T['P'] @ A.T + M[:3, 3]; N = T['N'] @ np.linalg.inv(A); N = N / np.linalg.norm(N, axis=2, keepdims=True); U = T['U']
            if np.linalg.det(A) < 0:
                P, N, U = P[:, ::-1], N[:, ::-1], U[:, ::-1]
            big = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) * m.unit ** 2 >= 2e-10; r = T['ref'][big]
            out['P'].append(P[big] * m.unit); out['N'].append(N[big]); out['U'].append(U[big] * m.unit); out['isl'].append(base + np.array(ids)[r]); out['part'].append(np.full(len(r), idx)); out['mat'].append(np.array([mats.setdefault(p.M[i], len(mats)) for i in r], int)); out['slave'].append(np.array([slave or p.mst[i] >= 0 for i in r], bool)); out['item'].append(np.full(len(r), it)); dev.append(np.full(len(r), s.dev))
        b = {k: np.concatenate(v) for k, v in out.items()}; b.update(name=m.name, mats=list(mats), tags=tags, dens=np.array(dens), flat=np.array(flats), dev=np.concatenate(dev)); builds.append(b); objs[m.name] = lst
        for s, *_ in seen.values():
            s.settings('high')
        for ob, s in lst:                                 # copies made before the switch carry the coarse numbers
            if ob is not s.ob:
                for a_, b_ in zip(ob.modifiers, s.ob.modifiers):
                    for k in ('segments', 'steps', 'render_steps', 'levels', 'render_levels', 'show_viewport'):
                        if hasattr(b_, k) and getattr(a_, k, None) != getattr(b_, k):
                            setattr(a_, k, getattr(b_, k))
                if ob.data is not s.ob.data:
                    ob.data = s.ob.data
    bpy.context.view_layer.update(); return builds, objs
