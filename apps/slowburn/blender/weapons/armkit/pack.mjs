// EXT_meshopt_compression for armkit's plain GLBs, and back again for checking.
// usage: node pack.mjs pack <plain.glb> <out.glb> | node pack.mjs unpack <packed.glb> <plain.glb>
import { readFileSync, writeFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const [mode, src, out] = process.argv.slice(2);
const pnpm = join(dirname(fileURLToPath(import.meta.url)), '../../../../../node_modules/.pnpm');
const lib = join(pnpm, readdirSync(pnpm).find((d) => d.startsWith('meshoptimizer@')), 'node_modules/meshoptimizer');
const load = async (f) => import(pathToFileURL(join(lib, f)).href);

const file = readFileSync(src);
const jl = file.readUInt32LE(12);
const g = JSON.parse(file.subarray(20, 20 + jl).toString('utf8'));
const bin = file.subarray(28 + jl);
const slice = (o, n) => new Uint8Array(bin.buffer.slice(bin.byteOffset + o, bin.byteOffset + o + n));
const write = (gltf, parts, size) => {
  const json = Buffer.from(JSON.stringify(gltf));
  const pad = Buffer.alloc(-json.length & 3, 32);
  const u32 = (...v) => Buffer.from(new Uint32Array(v).buffer);
  writeFileSync(out, Buffer.concat([u32(0x46546c67, 2, 28 + json.length + pad.length + size), u32(json.length + pad.length, 0x4e4f534a), json, pad, u32(size, 0x004e4942), ...parts]));
};
const parts = [];
let size = 0;
const put = (a) => { const o = size; const p = -a.length & 3; parts.push(Buffer.from(a), Buffer.alloc(p)); size += a.length + p; return o; };

if (mode === 'pack') {
  const { MeshoptEncoder: E } = await load('meshopt_encoder.module.js');
  await E.ready;
  let plain = 0;
  for (const a of g.accessors) {
    const v = g.bufferViews[a.bufferView];
    const raw = slice(v.byteOffset, v.byteLength);
    let data, stride, kind = 'ATTRIBUTES', filter;
    if (v.target === 34963) { stride = 2; kind = 'TRIANGLES'; data = raw.subarray(0, a.count * 2); }
    else if (a.componentType === 5126) { stride = 12; filter = 'EXPONENTIAL'; data = E.encodeFilterExp(new Float32Array(raw.buffer, 0, a.count * 3), a.count, 12, 16, 'SharedComponent'); }
    else if (a.type === 'VEC3') {
      // unit normals: octahedral, 11 bits
      const s = new Int16Array(raw.buffer, 0, a.count * 4), f = new Float32Array(a.count * 4);
      for (let i = 0; i < a.count; i++) { const l = Math.hypot(s[i * 4], s[i * 4 + 1], s[i * 4 + 2]) || 1; for (let k = 0; k < 3; k++) f[i * 4 + k] = s[i * 4 + k] / l; }
      stride = 8; filter = 'OCTAHEDRAL'; data = E.encodeFilterOct(f, a.count, 8, 11);
    } else { stride = v.byteStride ?? 4; data = raw.subarray(0, a.count * stride); }
    const enc = E.encodeGltfBuffer(data, a.count, stride, kind);
    const len = a.count * stride;
    g.bufferViews[a.bufferView] = { buffer: 1, byteOffset: plain, byteLength: len, ...(kind === 'ATTRIBUTES' ? { byteStride: stride } : {}), target: v.target,
      extensions: { EXT_meshopt_compression: { buffer: 0, byteOffset: put(enc), byteLength: enc.length, byteStride: stride, count: a.count, mode: kind, ...(filter ? { filter } : {}) } } };
    plain += len + (-len & 3);
  }
  g.buffers = [{ byteLength: size }, { byteLength: plain, extensions: { EXT_meshopt_compression: { fallback: true } } }];
  g.extensionsUsed = g.extensionsRequired = ['EXT_meshopt_compression', 'KHR_mesh_quantization'];
} else {
  const { MeshoptDecoder: D } = await load('meshopt_decoder.module.js');
  await D.ready;
  for (const v of g.bufferViews) {
    const x = v.extensions?.EXT_meshopt_compression;
    if (!x) { v.byteOffset = put(slice(v.byteOffset ?? 0, v.byteLength)); continue; }
    const t = new Uint8Array(x.count * x.byteStride);
    D.decodeGltfBuffer(t, x.count, x.byteStride, slice(x.byteOffset, x.byteLength), x.mode, x.filter);
    v.buffer = 0; v.byteOffset = put(t); delete v.extensions;
  }
  g.buffers = [{ byteLength: size }];
  g.extensionsUsed = g.extensionsRequired = ['KHR_mesh_quantization'];
}
write(g, parts, size);
