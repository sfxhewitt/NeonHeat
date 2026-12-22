"""The shared rig: bones, clips, forward kinematics and skinning (runtime axes: +Y up, faces +Z, left +X)."""
import json, os, struct
import numpy as np

APP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..'))
CHARS = os.path.join(APP, 'public/assets/characters')
_r = json.load(open(os.path.join(APP, 'content/rig.json')))
NAMES = [b['name'] for b in _r['bones']]
PARENT = [b['parent'] for b in _r['bones']]
HEAD = np.array([b['head'] for b in _r['bones']])
B = {n: i for i, n in enumerate(NAMES)}
H = {n: HEAD[i] for i, n in enumerate(NAMES)}


def qmul(a, b):
    ax, ay, az, aw = np.moveaxis(a, -1, 0); bx, by, bz, bw = np.moveaxis(b, -1, 0)
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], -1)


def qrot(q, v):
    u = q[..., :3]; w = q[..., 3:]; t = 2 * np.cross(u, v); return v + w * t + np.cross(u, t)


def qaxis(axis, deg):
    a = np.asarray(axis, float); a = a / np.linalg.norm(a); r = np.radians(deg) / 2; return np.array([*(a * np.sin(r)), np.cos(r)])


_clips = None


def clip(name, frame):
    """(hips position, 22 local quaternions) of a clip frame. 'T' = bind pose."""
    global _clips
    if name == 'T': return HEAD[0].copy(), np.tile([0, 0, 0, 1.0], (22, 1))
    if _clips is None:
        d = os.path.join(APP, 'public/assets/anim'); _clips = ({c['name']: c for c in json.load(open(d + '/clips.json'))['clips'][::-1]}, open(d + '/clips.bin', 'rb').read())
    c = _clips[0][name]; n = c['frames']; f = int(frame) % n if frame >= 0 else n + int(frame)
    hp = np.frombuffer(_clips[1], '<f4', 3, c['off'] + 12 * f).astype(float); q = np.frombuffer(_clips[1], '<i2', 88, c['off'] + 12 * n + 176 * f).reshape(22, 4) / 32767.0
    return hp, q / np.linalg.norm(q, axis=1, keepdims=True)


def fk(hp, q, extra=None, xq=None):
    """World positions and rotations. extra: [{name,parent,head}] appended bones (locals xq, default rest)."""
    head = [*HEAD]; par = list(PARENT); names = list(NAMES); q = list(q)
    for i, e in enumerate(extra or []):
        p = e['parent']; par.append(p if isinstance(p, int) else names.index(p)); names.append(e['name']); head.append(np.array(e['head'])); q.append(np.array([0, 0, 0, 1.0]) if xq is None else xq[i])
    n = len(par); P = np.zeros((n, 3)); Q = np.zeros((n, 4))
    for i in range(n):
        if par[i] < 0: P[i], Q[i] = hp, q[i]
        else: p = par[i]; P[i] = P[p] + qrot(Q[p], head[i] - head[p]); Q[i] = qmul(Q[p], q[i])
    return P, Q, np.array(head)


_poses = None


def game_pose(name, extra=None):
    """World pose dumped from the game's own animator (/tmp/nh/foes/poses.json, made by nhf/poses.ts.txt): positions, rotations, rest heads, weapon sockets."""
    global _poses
    if _poses is None: _poses = json.load(open('/tmp/nh/foes/poses.json'))
    d = _poses[name]; P = np.array(d['p'], float).reshape(-1, 3); Q = np.array(d['q'], float).reshape(-1, 4); names = list(NAMES); head = [*HEAD]; P, Q = [*P], [*Q]
    for i, e in enumerate(extra or []):
        k = 22 + i; j = names.index(e['parent']); names.append(e['name']); head.append(np.array(e['head'], float))
        if k >= len(P): P.append(P[j] + qrot(Q[j], head[k] - head[j])); Q.append(Q[j])
    n = len(names); return np.array(P[:n]), np.array(Q[:n]), np.array(head), d['sock'], d['weapon']


GUNS = {'hornet': [(.036, .060, .30, 0, .045, .06), (.030, .16, .040, 0, -.07, .07), (.026, .026, .16, 0, .055, .28)], 'loudhailer': [(.044, .064, .52, 0, .050, .12), (.040, .040, .34, 0, .062, .42)], 'longshot': [(.040, .066, .60, 0, .050, .10), (.022, .022, .60, 0, .062, .62), (.034, .040, .20, 0, .115, .10)], 'shunt': [(.13, .16, .60, 0, .06, .16), (.10, .10, .34, 0, .06, .60)], 'twins': [(.032, .046, .22, 0, .050, .06)]}


def gun_mesh(weapon, sock):
    """Stand-in weapon boxes placed on the right-hand socket (+Z barrel, +Y up)."""
    if weapon not in GUNS or 'r' not in sock: return None
    s = np.array(sock['r'], float); V, F = [], []; c = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]); f = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
    for i, b in enumerate([*GUNS[weapon], (.030, .11, .044, 0, -.03, 0)]): V.append(c * b[:3] + b[3:]); F.append(f + 8 * i)
    V, F = np.concatenate(V), np.concatenate(F); T = V[F].reshape(-1, 3); n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); n /= np.linalg.norm(n, axis=1, keepdims=True); N = np.repeat(n, 3, 0); return qrot(s[3:], T) + s[:3], qrot(s[3:], N), np.arange(len(T)).reshape(-1, 3)


def skin(V, N, J, W, P, Q, head):
    oV = np.zeros_like(V); oN = np.zeros_like(N)
    for k in range(4):
        j = J[:, k]; w = W[:, k:k + 1]; oV += w * (qrot(Q[j], V - head[j]) + P[j]); oN += w * qrot(Q[j], N)
    return oV, oN / np.maximum(np.linalg.norm(oN, axis=1, keepdims=True), 1e-9)


def tex_file(d, id, kind):
    for e in ('webp', 'avif', 'png'):
        if os.path.exists(f'{d}/{id}_{kind}.{e}'): return f'{d}/{id}_{kind}.{e}'
    raise FileNotFoundError(f'{d}/{id}_{kind}')


class Glb:
    """Minimal GLB reader for skinned or plain meshes; merges every primitive of every mesh node."""

    def __init__(s, path):
        b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; s.j = json.loads(b[20:20 + n]); s.bin = b[28 + n:]
        out = {k: [] for k in ('P', 'N', 'U', 'J', 'W', 'K', 'F')}; base = 0
        for nd in s.j['nodes']:
            if 'mesh' not in nd: continue
            T = np.array(nd.get('translation', [0, 0, 0]), float) if 'skin' not in nd else np.zeros(3)
            for pr in s.j['meshes'][nd['mesh']]['primitives']:
                a = pr['attributes']; p = s.acc(a['POSITION']) + T; m = len(p); out['P'].append(p); out['N'].append(s.acc(a['NORMAL'])); out['U'].append(s.acc(a['TEXCOORD_0']) if 'TEXCOORD_0' in a else np.zeros((m, 2)))
                out['J'].append(s.acc(a['JOINTS_0']).astype(int) if 'JOINTS_0' in a else np.zeros((m, 4), int)); out['W'].append(s.acc(a['WEIGHTS_0']) if 'WEIGHTS_0' in a else np.tile([1.0, 0, 0, 0], (m, 1)))
                k = a.get('_KIT', a.get('_kit')); out['K'].append(s.acc(k)[:, 0] if k is not None else np.zeros(m)); out['F'].append(s.acc(pr['indices']).astype(int).reshape(-1, 3) + base); base += m
        s.P, s.N, s.U, s.J, s.W, s.K, s.F = (np.concatenate(out[k]) for k in ('P', 'N', 'U', 'J', 'W', 'K', 'F'))
        if 'skins' in s.j: s.joints = [s.j['nodes'][i]['name'] for i in s.j['skins'][0]['joints']]

    def acc(s, i):
        a = s.j['accessors'][i]; bv = s.j['bufferViews'][a['bufferView']]; t = {5126: '<f4', 5123: '<u2', 5121: 'u1', 5125: '<u4', 5122: '<i2', 5120: 'i1'}[a['componentType']]; k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0); dt = np.dtype(t); st = bv.get('byteStride') or dt.itemsize * k; raw = np.frombuffer(s.bin, np.uint8, st * (a['count'] - 1) + dt.itemsize * k, off)
        o = np.lib.stride_tricks.as_strided(raw, (a['count'], dt.itemsize * k), (st, 1)).copy().view(dt).reshape(a['count'], k).astype(np.float64)
        if a.get('normalized'): o = o / {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}[a['componentType']]
        return o
