// Undoes EXT_meshopt_compression, which Blender's importer cannot read. usage: node unpack.mjs <in.glb> <out.glb>
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const { MeshoptDecoder: D } = await import(new URL('../../../node_modules/three/examples/jsm/libs/meshopt_decoder.module.js', import.meta.url).href);
await D.ready;
const [src, out] = process.argv.slice(2);
if (!out) { console.error(`usage: node ${fileURLToPath(import.meta.url)} <in.glb> <out.glb>`); process.exit(2); }
const b = readFileSync(src);
const jl = b.readUInt32LE(12);
const g = JSON.parse(b.subarray(20, 20 + jl).toString('utf8'));
const bin = b.subarray(28 + jl);
const X = 'EXT_meshopt_compression';
const parts = [];
let at = 0;
for (const v of g.bufferViews) {
  const c = v.extensions?.[X];
  let d;
  if (c) {
    d = new Uint8Array(c.count * c.byteStride);
    D.decodeGltfBuffer(d, c.count, c.byteStride, bin.subarray(c.byteOffset ?? 0, (c.byteOffset ?? 0) + c.byteLength), c.mode, c.filter);
    delete v.extensions;
  } else d = bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength);
  Object.assign(v, { buffer: 0, byteOffset: at, byteLength: d.length });
  const pad = -d.length & 3;
  parts.push(Buffer.from(d), Buffer.alloc(pad));
  at += d.length + pad;
}
g.buffers = [{ byteLength: at }];
for (const k of ['extensionsUsed', 'extensionsRequired']) {
  g[k] = (g[k] ?? []).filter((x) => x !== X);
  if (!g[k].length) delete g[k];
}
const js = Buffer.from(JSON.stringify(g));
const jp = Buffer.alloc(-js.length & 3, 32);
const u = (...a) => Buffer.from(new Uint32Array(a).buffer);
writeFileSync(out, Buffer.concat([u(0x46546c67, 2, 28 + js.length + jp.length + at), u(js.length + jp.length, 0x4e4f534a), js, jp, u(at, 0x004e4942), ...parts]));
