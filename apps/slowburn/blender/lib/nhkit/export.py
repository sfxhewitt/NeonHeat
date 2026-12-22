"""Writes level.glb (meshopt-compressed), probes.bin and level.json in the game's axes: (x, y, z) here is (x, z, -y) there."""
import glob
import json
import math
import os
import subprocess
import tempfile
import numpy as np
from . import geo as G
from . import mats, scene

C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
F, U16, I16 = 5126, 5123, 5122


def axes(v):
    v = np.asarray(v, float)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


def r3(v, n=4):
    return [round(float(x), n) + 0.0 for x in np.asarray(v, float).ravel()]


def quat(r):
    """Rotation matrix here -> [x, y, z, w] there."""
    m = C @ np.asarray(r, float) @ C.T
    t = np.trace(m)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(1 + m[i, i] - m[j, j] - m[k, k], 1e-12)) * 2
        q = [0, 0, 0, (m[k, j] - m[j, k]) / s]
        q[i], q[j], q[k] = s / 4, (m[j, i] + m[i, j]) / s, (m[k, i] + m[i, k]) / s
    q = np.array(q) / np.linalg.norm(q)
    return r3(q if q[3] >= 0 else -q, 5)


def yaw(d):
    return round(math.atan2(float(d[0]), float(-d[1])), 4)


def neon_ids(level):
    ids = sorted({p.neon for p in level.store.parts if p.kind == 'emit' and p.neon >= 0})
    if len(ids) > 256:
        print(f'[export] {len(ids)} shootable neons, the game tracks 256: the rest cannot be shot out')
    return {n: i if i < 256 else -1 for i, n in enumerate(ids)}


# ---------------------------------------------------------------- meshes
def _nodes(level, mesh, layout):
    """[(name, {attribute: (array, component type, normalised)}, triangles)]"""
    out, ids = [], neon_ids(level)
    parts = level.store.parts
    chunk = np.array([p.chunk for p in mesh.parts])
    uv = np.concatenate([scene.tile_uv(p) for p in mesh.parts]) if mesh.parts else np.zeros((0, 2))
    mat = np.array([p.mat for p in mesh.parts])[mesh.vpart] if mesh.parts else np.zeros(0)
    keep = ~mesh.hidden
    for c in sorted(set(chunk)):
        t = mesh.g.t[keep & (chunk[mesh.tpart] == c)]
        used, inv = np.unique(t, return_inverse=True)
        g = mesh.g
        out.append((f'static_{c}', {
            'POSITION': (axes(g.v[used]), F, False), 'NORMAL': (axes(g.n[used]), I16, True), 'TEXCOORD_0': (uv[used] * (1, -1), F, False),
            'TEXCOORD_1': (np.clip(layout.uv[used] * (1, -1) + (0, 1), 0, 1), U16, True), 'COLOR_0': (g.c[used], U16, True), '_MAT': (mat[used][:, None], F, False)}, inv.reshape(-1, 3)))

    def simple(name, ps, extra):
        g = G.Geo.join([p.geo for p in ps])
        n = np.concatenate([np.full(len(p.geo.v), i) for i, p in enumerate(ps) if len(p.geo.t)])
        a = {'POSITION': (axes(g.v), F, False), 'NORMAL': (axes(g.n), I16, True), 'COLOR_0': (g.c, U16, True)}
        a.update({k: (f(ps, n, g), F, False) for k, f in extra.items()})
        out.append((name, a, scene.clean_tris(g.v, g.t)))

    per = lambda get: lambda ps, n, g: np.array([get(p) for p in ps], float)[n][:, None]
    for c in sorted({p.chunk for p in parts if p.kind == 'emit'}):
        simple(f'emit_{c}', [p for p in parts if p.kind == 'emit' and p.chunk == c], {
            'TEXCOORD_0': lambda ps, n, g: g.uv, '_FX': per(lambda p: p.fx), '_GRP': per(lambda p: p.grp), '_NEON': per(lambda p: ids.get(p.neon, -1))})
    for kind in ('decal', 'glass'):
        for c in sorted({p.chunk for p in parts if p.kind == kind}):
            simple(f'{kind}_{c}', [p for p in parts if p.kind == kind and p.chunk == c], {'TEXCOORD_0': lambda ps, n, g: g.uv})
    for gate in level.gates:
        ps = [p for p in parts if p.kind == f"gate_{gate['id']}"]
        if ps:
            simple(f"gate_{gate['id']}", ps, {'TEXCOORD_0': lambda ps, n, g: np.concatenate([scene.tile_uv(p) for p in ps if len(p.geo.t)]) * (1, -1), '_MAT': per(lambda p: p.mat)})
    return out


def _glb(nodes, path):
    head, blobs, off = {'nodes': []}, [], 0

    def push(a):
        nonlocal off
        b = a.tobytes()
        b += b'\0' * (-len(b) % 4)
        blobs.append(b)
        off += len(b)
        return off - len(b)

    for name, attrs, tri in nodes:
        n = {'name': name, 'count': len(next(iter(attrs.values()))[0]), 'attributes': {}}
        for k, (a, comp, norm) in attrs.items():
            a = np.asarray(a, float)
            if k == 'POSITION':
                a = np.round(a * 4096) / 4096
                n['min'], n['max'] = a.min(0).tolist(), a.max(0).tolist()
            size = a.shape[1]
            if comp == U16:
                a = np.round(np.clip(a, 0, 1) * 65535).astype(np.uint16)
            elif comp == I16:
                a = np.round(np.clip(a, -1, 1) * 32767).astype(np.int16)
            else:
                a = a.astype(np.float32)
            if a.dtype != np.float32 and size == 3:  # whole words per vertex
                a = np.c_[a, np.zeros(len(a), a.dtype)]
            n['attributes'][k] = dict(offset=push(a), size=size, comp=comp, norm=norm, stride=a.shape[1] * a.dtype.itemsize)
        n['indices'] = dict(offset=push(np.asarray(tri, np.uint32)), count=int(tri.size))
        head['nodes'].append(n)
    enc = sorted(glob.glob(os.path.join(mats.APP, '..', '..', 'node_modules', '.pnpm', 'meshoptimizer@*', 'node_modules', 'meshoptimizer', 'meshopt_encoder.module.js')))
    if not enc:
        raise SystemExit('meshoptimizer is missing from node_modules: run pnpm install')
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, 'mesh.json'), 'w') as f:
            json.dump(head, f)
        with open(os.path.join(d, 'mesh.bin'), 'wb') as f:
            f.write(b''.join(blobs))
        r = subprocess.run(['node', os.path.join(os.path.dirname(__file__), 'pack.mjs'), enc[-1], d, path], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f'packing level.glb failed:\n{r.stderr[-2000:]}')
        print(r.stdout.strip(), flush=True)


# ---------------------------------------------------------------- probes
def _probes(vol, maps, path):
    """Four RGBA half-float volumes, x fastest, then height, then runtime z (= -y here)."""
    nx, ny, nz = vol.dims
    sh = maps['probes'].reshape(nx, ny, nz, 4, 3)
    gr = maps['probe_groups'].reshape(nx, ny, nz, 3)
    ok = vol.ok.reshape(nx, ny, nz)
    k = np.stack([sh[..., 0, :], sh[..., 1, :], sh[..., 3, :], -sh[..., 2, :]], -2)  # c0, cx, cy (up), cz
    vols = [np.moveaxis(k[..., c], -1, -1) for c in range(3)] + [np.concatenate([np.maximum(gr, 0), ok[..., None].astype(float)], -1)]
    a = np.stack([v[:, ::-1].transpose(1, 2, 0, 3) for v in vols])  # [volume][z][y][x][4]
    a.astype('<f2').tofile(path)
    lo = vol.lo + (0, (ny - 1) * vol.step[1], 0)
    return dict(file='probes.bin', min=r3(axes(lo)), step=r3([vol.step[0], vol.step[2], vol.step[1]]), dims=[nx, nz, ny])


# ---------------------------------------------------------------- level.json
def prop_centre(p):
    """Scripts say where a prop stands; the game wants its middle."""
    return p.pos + p.r @ np.array([0, 0, scene.prop_half(p.type)[1]])


def _span(a, b):
    p = axes(np.array([a, b]))
    return r3(p.min(0)), r3(p.max(0))


def data(level, info, probes, size):
    st = level.store
    ids = neon_ids(level)
    lo, hi = _span(*level.bounds)
    neon = []
    for n, i in ids.items():
        ps = [p for p in st.parts if p.neon == n]
        v = axes(np.concatenate([p.geo.v for p in ps]))
        if i >= 0:
            neon.append(dict(id=i, pos=r3((v.min(0) + v.max(0)) / 2), half=r3(np.maximum((v.max(0) - v.min(0)) / 2, 0.02)), color=r3(ps[0].geo.c[0, :3])))
    gone = {n for n, i in ids.items() if i < 0}
    lights = []
    for i, L in enumerate(st.lights):
        d = dict(id=f'{L.id}{i}', type=L.type, pos=r3(axes(L.pos)), color=r3(L.color), intensity=round(L.intensity, 3), range=round(L.range, 2), group=int(L.group), volumetric=bool(L.volumetric and L.neon not in gone))
        if L.dir is not None:
            d['dir'] = r3(axes(L.dir))
        if L.cone is not None:
            d['cone'] = round(L.cone, 4)
        lights.append(d)
    box = lambda b: {**dict(c=r3(axes(b.c)), h=r3([b.h[0], b.h[2], b.h[1]]), mat=b.mat), **({} if abs(np.trace(b.r) - 3) < 1e-9 else {'q': quat(b.r)})}
    groups = [dict(channel=c, color=r3(g['color']), mode=g['mode'], speed=g['speed'], min=g['min'], max=g['max']) if (g := level.groups.get(c)) else dict(channel=c, color=[1, 1, 1], mode='steady', speed=1, min=0, max=0) for c in range(3)]
    k = level.key
    enc = []
    for e in level.encounters:
        a, b = _span(e['lo'], e['hi'])
        cp = e['checkpoint']
        enc.append(dict(id=e['id'], title=e['title'], trigger=dict(min=a, max=b), waves=e['waves'], gates=e['gates'], checkpoint=dict(pos=r3(axes(np.array(cp[:3], float))), yaw=round(math.radians(cp[3]) if len(cp) > 3 else 0.0, 4))))
    refl = [dict(pos=r3(axes(p)), min=_span(a, b)[0], max=_span(a, b)[1]) for p, a, b in level.probes_at]
    if not refl:
        mid = (level.bounds[0] + level.bounds[1]) / 2
        refl = [dict(pos=r3(axes((mid[0], mid[1], level.bounds[0][2] + 1.9))), min=lo, max=hi)]
    floors = []
    for a, b in level.mirrors:
        p, q = _span(a, b)
        floors.append(dict(y=p[1], min=[p[0], p[2]], max=[q[0], q[2]]))
    return dict(
        id=level.id, title=level.title, subtitle=level.subtitle, bounds=dict(min=lo, max=hi),
        playerStart=dict(pos=r3(axes(level.start_at.pos)), yaw=yaw(level.start_at.dir)), exit=dict(pos=r3(axes(level.exit_at.pos)), radius=level.exit_at.radius),
        floors=floors, groups=groups, lights=lights,
        keyLight=None if k is None else dict(type=k['type'], pos=r3(axes(k['pos'])), target=r3(axes(k['target'])), color=r3(k['color']), intensity=k['intensity'], angle=round(k['angle'], 4), range=k['range'], volumetric=k['volumetric']),
        lightmap=dict(base=info['base']['file'], groups=info['groups']['file'], size=size, range=round(info['base']['range'], 5), groupRange=round(info['groups']['range'], 5)),
        probes=probes, reflectionProbes=refl,
        fog=dict(color=r3(level.fog_spec['color'], 5), density=level.fog_spec['density'], heightBase=level.fog_spec['base'], heightFalloff=level.fog_spec['falloff']),
        exposure=level.exposure, weather=dict(rain=level.rain[0], wind=list(level.rain[1])), audio=level.audio,
        colliders=[box(b) for b in st.boxes], hulls=[dict(points=r3(axes(h.p)), mat=h.mat) for h in st.hulls],
        gates=[dict(id=g['id'], collider=box(g['box']), node=f"gate_{g['id']}", move=r3(axes(g['move'])), start=g['start']) for g in level.gates],
        glass=[dict(id=p.id, pos=r3(axes(p.pos)), q=quat(p.r), size=r3(p.size), kind=p.kind, tint=r3(p.tint)) for p in st.panes],
        props=[dict(type=p.type, pos=r3(axes(prop_centre(p))), q=quat(p.r)) for p in st.props], neon=neon,
        covers=[dict(pos=r3(axes(c.pos)), dir=r3(axes(c.dir)), height=c.height) for c in st.covers],
        spawns=[dict(id=s.id, pos=r3(axes(s.pos)), yaw=yaw(s.dir)) for s in st.spawns], encounters=enc,
        pickups=[dict(kind=p.kind, pos=r3(axes(p.pos))) for p in st.pickups], story=level.story_lines, nav='nav.bin')


def write(level, mesh, layout, vol, maps, info, out):
    _glb(_nodes(level, mesh, layout), os.path.join(out, 'level.glb'))
    probes = _probes(vol, maps, os.path.join(out, 'probes.bin'))
    d = data(level, info, probes, layout.size)
    with open(os.path.join(out, 'level.json'), 'w') as f:
        f.write('{\n' + ',\n'.join(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(",", ":"))}' for k, v in d.items()) + '\n}\n')
