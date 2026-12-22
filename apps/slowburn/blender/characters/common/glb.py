"""Reading and writing skinned character GLBs without Blender's exporter, so joints, weights, normals and tangents
arrive exactly as computed.

    m = read_glb('.../mannequin.glb')          # dict: P N UV T J W I joints
    write_glb(path, rig, P, N, T, UV, J, W, I) # one mesh, one material slot, joints named and ordered as the rig
"""
import json
import struct

import numpy as np

_CT = {5126: '<f4', 5121: 'u1', 5125: '<u4', 5123: '<u2', 5120: 'i1', 5122: '<i2'}
_NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
_MAX = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}


def _parse(path):
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    return json.loads(b[20:20 + n]), b[20 + n + 8:]


def read_accessor(j, B, i):
    a = j['accessors'][i]
    v = j['bufferViews'][a['bufferView']]
    dt = np.dtype(_CT[a['componentType']])
    k = _NC[a['type']]
    off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    st = v.get('byteStride') or dt.itemsize * k
    raw = np.frombuffer(B, 'u1', st * (a['count'] - 1) + dt.itemsize * k, off)
    ix = np.arange(a['count'])[:, None] * st + np.arange(dt.itemsize * k)[None]
    out = np.frombuffer(raw[ix].tobytes(), dt).reshape(a['count'], k).astype(float)
    return out / _MAX[a['componentType']] if a.get('normalized') else out


def read_glb(path, mesh=0):
    j, B = _parse(path)
    out = {k: [] for k in ('P', 'N', 'UV', 'T', 'J', 'W', 'I')}
    base = 0
    for p in j['meshes'][mesh]['primitives']:
        at = p['attributes']
        for key, name in (('P', 'POSITION'), ('N', 'NORMAL'), ('UV', 'TEXCOORD_0'), ('T', 'TANGENT'), ('J', 'JOINTS_0'), ('W', 'WEIGHTS_0')):
            if name in at:
                out[key].append(read_accessor(j, B, at[name]))
        out['I'].append(read_accessor(j, B, p['indices'])[:, 0].astype(int).reshape(-1, 3) + base)
        base += len(out['P'][-1])
    r = {k: np.concatenate(v) if v else None for k, v in out.items()}
    r['joints'] = [j['nodes'][i]['name'] for i in j['skins'][0]['joints']] if j.get('skins') else []
    if r['J'] is not None:
        r['J'] = r['J'].astype(int)
    return r


def dense_weights(J, W, bones):
    """(verts, 4) joints + weights -> dense (verts, bones)."""
    d = np.zeros((len(J), bones))
    for k in range(J.shape[1]):
        np.add.at(d, (np.arange(len(J)), J[:, k]), W[:, k])
    return d / np.maximum(d.sum(1, keepdims=True), 1e-12)


def top4(W):
    """Dense weights -> four strongest joints per vertex, weights as normalised bytes that add up to exactly 255."""
    o = np.argsort(-W, 1, kind='stable')[:, :4]
    w = np.take_along_axis(W, o, 1)
    w = w / w.sum(1, keepdims=True)
    q = np.floor(w * 255).astype(int)
    rest = 255 - q.sum(1)
    frac = w * 255 - q
    r = np.argsort(np.argsort(-frac, 1, kind='stable'), 1, kind='stable')
    q += r < rest[:, None]
    o = np.where(q > 0, o, 0)
    return o.astype('u1'), q.astype('u1')


def write_glb(path, rig, P, N, T, UV, J, W, I, name='body', material=None, compact=True, generator='slowburn characters/common'):
    """compact: normals and tangents as int16, UVs as uint16, weights as uint8 (all `normalized`), which needs
    KHR_mesh_quantization (three.js reads it natively). Positions stay float32. T is (n, 4) with the MikkTSpace sign in w."""
    bufs, views, acc = [], [], []
    off = 0

    def add(a, comp, typ, target=None, mm=False, norm=False):
        nonlocal off
        a = np.ascontiguousarray(a)
        stride = None
        b = a.tobytes()
        row = a.dtype.itemsize * a.shape[1]
        if target == 34962 and row % 4:
            pad = 4 - row % 4
            rows = np.frombuffer(b, 'u1').reshape(len(a), row)
            b = np.concatenate([rows, np.zeros((len(a), pad), 'u1')], 1).tobytes()
            stride = row + pad
        b += b'\0' * (-len(b) % 4)
        v = {'buffer': 0, 'byteOffset': off, 'byteLength': len(b)}
        if target:
            v['target'] = target
        if stride:
            v['byteStride'] = stride
        views.append(v)
        d = {'bufferView': len(views) - 1, 'componentType': comp, 'count': len(a), 'type': typ}
        if norm:
            d['normalized'] = True
        if mm:
            d['min'], d['max'] = a.min(0).tolist(), a.max(0).tolist()
        acc.append(d)
        bufs.append(b)
        off += len(b)
        return len(acc) - 1

    s16 = lambda a: np.clip(np.round(np.asarray(a) * 32767), -32767, 32767).astype('<i2')
    at = {'POSITION': add(np.asarray(P, '<f4'), 5126, 'VEC3', 34962, True)}
    if compact:
        at['NORMAL'] = add(s16(N), 5122, 'VEC3', 34962, norm=True)
        if T is not None:
            at['TANGENT'] = add(s16(T), 5122, 'VEC4', 34962, norm=True)
        assert UV.min() >= 0 and UV.max() <= 1, 'compact UVs must stay inside 0..1'
        at['TEXCOORD_0'] = add(np.round(np.asarray(UV) * 65535).astype('<u2'), 5123, 'VEC2', 34962, norm=True)
    else:
        at['NORMAL'] = add(np.asarray(N, '<f4'), 5126, 'VEC3', 34962)
        if T is not None:
            at['TANGENT'] = add(np.asarray(T, '<f4'), 5126, 'VEC4', 34962)
        at['TEXCOORD_0'] = add(np.asarray(UV, '<f4'), 5126, 'VEC2', 34962)
    at['JOINTS_0'] = add(np.asarray(J, 'u1'), 5121, 'VEC4', 34962)
    at['WEIGHTS_0'] = add(np.asarray(W, 'u1'), 5121, 'VEC4', 34962, norm=True)
    I = np.asarray(I).reshape(-1, 1)
    ix = add(I.astype('<u2'), 5123, 'SCALAR', 34963) if len(P) < 65536 else add(I.astype('<u4'), 5125, 'SCALAR', 34963)
    n = len(rig)
    ib = np.tile(np.eye(4), (n, 1, 1))
    ib[:, :3, 3] = -rig.head
    ibi = add(ib.transpose(0, 2, 1).reshape(n, 16).astype('<f4'), 5126, 'MAT4')
    nodes = []
    for i in range(n):
        p = rig.parent[i]
        nd = {'name': rig.names[i], 'translation': (rig.head[i] - (rig.head[p] if p >= 0 else 0)).tolist()}
        ch = [c for c in range(n) if rig.parent[c] == i]
        if ch:
            nd['children'] = ch
        nodes.append(nd)
    nodes.append({'name': name, 'mesh': 0, 'skin': 0})
    j = {'asset': {'version': '2.0', 'generator': generator}, 'scene': 0, 'scenes': [{'nodes': [0, n]}], 'nodes': nodes,
         'meshes': [{'name': name, 'primitives': [{'attributes': at, 'indices': ix, 'material': 0}]}],
         'materials': [material or {'name': name, 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': 0.6}}],
         'skins': [{'joints': list(range(n)), 'inverseBindMatrices': ibi, 'skeleton': 0}],
         'buffers': [{'byteLength': off}], 'bufferViews': views, 'accessors': acc}
    if compact:
        j['extensionsUsed'] = j['extensionsRequired'] = ['KHR_mesh_quantization']
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    bb = b''.join(bufs)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(bb)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bb), 0x004E4942) + bb)
    return 28 + len(js) + len(bb)
