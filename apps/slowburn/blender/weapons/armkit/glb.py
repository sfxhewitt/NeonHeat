"""Minimal GLB writer and reader. One node + mesh per model, one shared material, identity node transforms.
POSITION float32, NORMAL normalised int16 or int8 (KHR_mesh_quantization), TEXCOORD_0 normalised uint16, 16-bit indices."""
import hashlib
import json
import os
import struct
import subprocess
import numpy as np
from . import native


def _index(b):
    """Triangle soup -> unique vertices + cache-friendly indices. uv flipped to glTF (v down)."""
    P = b['P'].reshape(-1, 3); N = b['N'].reshape(-1, 3); U = b['uv'].reshape(-1, 2)
    U = np.stack([U[:, 0], 1 - U[:, 1]], 1)
    key = np.column_stack([np.round(P * 2e5), np.round(N * 500), np.round(U * 65535)]).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1, 3)
    good = (inv[:, 0] != inv[:, 1]) & (inv[:, 1] != inv[:, 2]) & (inv[:, 0] != inv[:, 2])
    idx = native.tipsify(inv[good], len(first))
    # vertices in first-use order
    order = np.full(len(first), -1, np.int64); flat = idx.ravel(); u, fi = np.unique(flat, return_index=True)
    seq = u[np.argsort(fi)]; order[seq] = np.arange(len(seq))
    sel = first[seq]
    return P[sel], N[sel], U[sel], order[idx]


def write(path, builds, material, normal_bits=8):
    bufs, views, acc, meshes, nodes = [], [], [], [], []; off = 0
    def add(a, comp, typ, target, stride=None, norm=False, mm=False):
        nonlocal off
        raw = a.tobytes(); raw += b'\0' * (-len(raw) % 4)
        v = {'buffer': 0, 'byteOffset': off, 'byteLength': len(raw), 'target': target}
        if stride:
            v['byteStride'] = stride
        views.append(v); k = {'VEC3': 3, 'VEC2': 2, 'SCALAR': 1}[typ]
        d = {'bufferView': len(views) - 1, 'componentType': comp, 'count': len(a), 'type': typ}
        if norm:
            d['normalized'] = True
        if mm:
            d['min'] = [float(x) for x in a.min(0)]; d['max'] = [float(x) for x in a.max(0)]
        acc.append(d); bufs.append(raw); off += len(raw); return len(acc) - 1
    stat = {}
    for b in builds:
        P, N, U, I = _index(b)
        n = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        if normal_bits == 8:
            q = np.zeros((len(n), 4), np.int8); q[:, :3] = np.round(n * 127); nc, ns = 5120, 4
        else:
            q = np.zeros((len(n), 4), np.int16); q[:, :3] = np.round(n * 32767); nc, ns = 5122, 8
        at = {'POSITION': add(P.astype('<f4'), 5126, 'VEC3', 34962, None, False, True), 'NORMAL': add(q, nc, 'VEC3', 34962, ns, True),
              'TEXCOORD_0': add(np.round(np.clip(U, 0, 1) * 65535).astype('<u2'), 5123, 'VEC2', 34962, None, True)}
        ix = add(I.astype('<u2').reshape(-1, 1), 5123, 'SCALAR', 34963)
        assert len(P) < 65536
        meshes.append({'name': b['name'], 'primitives': [{'attributes': at, 'indices': ix, 'material': 0}]})
        nodes.append({'name': b['name'], 'mesh': len(meshes) - 1})
        stat[b['name']] = (len(I), len(P))
    j = {'asset': {'version': '2.0', 'generator': 'slowburn armkit'}, 'extensionsUsed': ['KHR_mesh_quantization'], 'extensionsRequired': ['KHR_mesh_quantization'],
         'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': meshes,
         'materials': [{'name': material, 'pbrMetallicRoughness': {'baseColorFactor': [1, 1, 1, 1], 'metallicFactor': 0.0, 'roughnessFactor': 0.6}}],
         'buffers': [{'byteLength': off}], 'bufferViews': views, 'accessors': acc}
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4); bb = b''.join(bufs)
    open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(bb)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bb), 0x004E4942) + bb)
    return stat


def pack(plain, out):
    """Meshopt-compress a plain GLB (Node, the repo's own meshoptimizer)."""
    subprocess.check_call(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pack.mjs'), 'pack', plain, out])


def read(path):
    """-> {node name: dict(P, N, U (v down), I)} straight from the file, dequantised."""
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n])
    if 'EXT_meshopt_compression' in j.get('extensionsUsed', []):
        q = f'{native.SCRATCH}/cache/unpack_{hashlib.sha1(b).hexdigest()[:16]}.glb'
        if not os.path.exists(q):
            subprocess.check_call(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pack.mjs'), 'unpack', path, q])
        b = open(q, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n])
    bin_ = b[20 + n + 8:]; dt = {5126: '<f4', 5123: '<u2', 5121: 'u1', 5125: '<u4', 5122: '<i2', 5120: 'i1'}; k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; d = np.dtype(dt[a['componentType']]); c = k[a['type']]
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0); st = v.get('byteStride', d.itemsize * c)
        raw = np.frombuffer(bin_, np.uint8, st * (a['count'] - 1) + d.itemsize * c, o)
        idx = np.arange(a['count'])[:, None] * st + np.arange(d.itemsize * c)
        r = raw[idx].copy().view(d).reshape(a['count'], c).astype(np.float64)
        if a.get('normalized'):
            r = np.maximum(r / np.iinfo(d).max, -1)
        return r
    out = {}
    for nd in j['nodes']:
        if 'mesh' not in nd:
            continue
        p = j['meshes'][nd['mesh']]['primitives'][0]
        out[nd['name']] = dict(P=acc(p['attributes']['POSITION']), N=acc(p['attributes']['NORMAL']), U=acc(p['attributes']['TEXCOORD_0']), I=acc(p['indices']).astype(int).reshape(-1, 3),
                               identity=not any(x in nd for x in ('translation', 'rotation', 'scale', 'matrix')))
    return out
