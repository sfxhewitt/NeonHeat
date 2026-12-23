import json
import struct
import numpy as np


class Glb:
    """A small, strict glTF 2.0 writer: float attributes, named material slots, optional skin."""

    def __init__(self):
        self.j = {'asset': {'version': '2.0', 'generator': 'slowburn export.py'}, 'scene': 0, 'scenes': [{'nodes': []}], 'nodes': [], 'meshes': [], 'accessors': [], 'bufferViews': [], 'buffers': [{}], 'materials': []}
        self.parts, self.size, self.slots = [], 0, {}

    def put(self, a, kind, target=None, bounds=False):
        a = np.ascontiguousarray(a)
        raw = a.tobytes()
        raw += b'\0' * (-len(raw) & 3)
        view = {'buffer': 0, 'byteOffset': self.size, 'byteLength': a.nbytes}
        if target:
            view['target'] = target
        self.j['bufferViews'].append(view)
        self.parts.append(raw)
        self.size += len(raw)
        ct = {'float32': 5126, 'uint32': 5125, 'uint16': 5123, 'uint8': 5121}[a.dtype.name]
        acc = {'bufferView': len(self.j['bufferViews']) - 1, 'componentType': ct, 'count': len(a), 'type': kind}
        if bounds:
            acc['min'], acc['max'] = a.min(0).tolist(), a.max(0).tolist()
        self.j['accessors'].append(acc)
        return len(self.j['accessors']) - 1

    def slot(self, name):
        if name not in self.slots:
            self.slots[name] = len(self.j['materials'])
            self.j['materials'].append({'name': name, 'pbrMetallicRoughness': {'metallicFactor': 0, 'roughnessFactor': 0.6}})
        return self.slots[name]

    def primitive(self, tris, slot, pos, nrm, uv=None, uv1=None, color=None, tangent=None, joints=None, weights=None):
        used, inv = np.unique(tris, return_inverse=True)
        take = lambda a: a[used].astype(np.float32)
        n = take(nrm)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-8)
        at = {'POSITION': self.put(take(pos), 'VEC3', 34962, True), 'NORMAL': self.put(n, 'VEC3', 34962)}
        if tangent is not None:
            t = take(tangent)
            t[:, :3] /= np.maximum(np.linalg.norm(t[:, :3], axis=1, keepdims=True), 1e-8)
            t[:, 3] = np.where(t[:, 3] < 0, -1, 1)
            at['TANGENT'] = self.put(t, 'VEC4', 34962)
        at['TEXCOORD_0'] = self.put(take(uv) if uv is not None else np.zeros((len(used), 2), np.float32), 'VEC2', 34962)
        if uv1 is not None:
            at['TEXCOORD_1'] = self.put(take(uv1), 'VEC2', 34962)
        if color is not None:
            at['COLOR_0'] = self.put(np.clip(take(color), 0, 1), 'VEC4', 34962)
        if joints is not None:
            w = take(weights)
            w /= np.maximum(w.sum(1, keepdims=True), 1e-8)
            at['JOINTS_0'] = self.put(joints[used].astype(np.uint16), 'VEC4', 34962)
            at['WEIGHTS_0'] = self.put(w, 'VEC4', 34962)
        return {'attributes': at, 'indices': self.put(inv.reshape(-1).astype(np.uint32), 'SCALAR', 34963), 'material': self.slot(slot), 'mode': 4}

    def mesh(self, name, prims, **node):
        self.j['meshes'].append({'name': name, 'primitives': prims})
        self.j['nodes'].append({'name': name, 'mesh': len(self.j['meshes']) - 1, **node})
        return len(self.j['nodes']) - 1

    def save(self, path, roots):
        self.j['scenes'][0]['nodes'] = roots
        self.j['buffers'][0]['byteLength'] = self.size
        js = json.dumps(self.j, separators=(',', ':')).encode()
        js += b' ' * (-len(js) & 3)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + self.size) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', self.size, 0x004E4942) + b''.join(self.parts))
