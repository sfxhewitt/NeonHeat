// Packs the exporter's raw arrays into a GLB with EXT_meshopt_compression. usage: node pack.mjs <meshopt encoder> <raw dir> <out.glb>
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const [encPath, dir, out] = process.argv.slice(2);
const { MeshoptEncoder: E } = await import(pathToFileURL(encPath).href);
await E.ready;
const head = JSON.parse(readFileSync(`${dir}/mesh.json`, 'utf8'));
const file = readFileSync(`${dir}/mesh.bin`);
const raw = file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength);

const gltf = {
  asset: { version: '2.0', generator: 'nhkit' }, extensionsUsed: ['EXT_meshopt_compression', 'KHR_mesh_quantization'], extensionsRequired: ['EXT_meshopt_compression', 'KHR_mesh_quantization'],
  scene: 0, scenes: [{ nodes: [] }], nodes: [], meshes: [], accessors: [], bufferViews: [], buffers: [{ byteLength: 0 }, { byteLength: 0, extensions: { EXT_meshopt_compression: { fallback: true } } }],
};
const parts = [];
let size = 0;
let plain = 0;
function view(data, count, stride, mode, filter) {
  const enc = E.encodeGltfBuffer(data, count, stride, mode);
  const len = count * stride;
  gltf.bufferViews.push({
    buffer: 1, byteOffset: plain, byteLength: len, ...(mode === 'ATTRIBUTES' ? { byteStride: stride, target: 34962 } : { target: 34963 }),
    extensions: { EXT_meshopt_compression: { buffer: 0, byteOffset: size, byteLength: enc.length, byteStride: stride, count, mode, ...(filter ? { filter } : {}) } },
  });
  plain += len + (-len & 3);
  const pad = -enc.length & 3;
  parts.push(Buffer.from(enc), Buffer.alloc(pad));
  size += enc.length + pad;
  return gltf.bufferViews.length - 1;
}
const TYPES = { 1: 'SCALAR', 2: 'VEC2', 3: 'VEC3', 4: 'VEC4' };
let tris = 0;
let verts = 0;
for (const n of head.nodes) {
  if (!n.indices.count) continue;
  const idx = new Uint32Array(raw.slice(n.indices.offset, n.indices.offset + n.indices.count * 4));
  const [remap, unique] = E.reorderMesh(idx, true, true);
  tris += idx.length / 3;
  verts += unique;
  const attributes = {};
  for (const [name, a] of Object.entries(n.attributes)) {
    const src = new Uint8Array(raw, a.offset, n.count * a.stride);
    const dst = new Uint8Array(unique * a.stride);
    for (let i = 0; i < n.count; i++) if (remap[i] !== 0xffffffff) dst.set(src.subarray(i * a.stride, (i + 1) * a.stride), remap[i] * a.stride);
    let data = dst;
    let filter;
    if (a.comp === 5126 && a.size > 1) {
      // Floats: keep about a third of a millimetre, lose the noise bits that will not compress.
      data = E.encodeFilterExp(new Float32Array(dst.buffer), unique, a.stride, name === 'POSITION' ? 18 : 16, 'SharedComponent');
      filter = 'EXPONENTIAL';
    }
    gltf.accessors.push({
      bufferView: view(data, unique, a.stride, 'ATTRIBUTES', filter), componentType: a.comp, count: unique, type: TYPES[a.size], ...(a.norm ? { normalized: true } : {}), ...(name === 'POSITION' ? { min: n.min, max: n.max } : {}),
    });
    attributes[name] = gltf.accessors.length - 1;
  }
  const small = unique < 65536;
  const ix = small ? new Uint16Array(idx) : idx;
  gltf.accessors.push({ bufferView: view(new Uint8Array(ix.buffer), ix.length, small ? 2 : 4, 'TRIANGLES'), componentType: small ? 5123 : 5125, count: ix.length, type: 'SCALAR' });
  gltf.meshes.push({ name: n.name, primitives: [{ attributes, indices: gltf.accessors.length - 1, mode: 4 }] });
  gltf.nodes.push({ name: n.name, mesh: gltf.meshes.length - 1 });
  gltf.scenes[0].nodes.push(gltf.nodes.length - 1);
}
gltf.buffers[0].byteLength = size;
gltf.buffers[1].byteLength = plain;
const json = Buffer.from(JSON.stringify(gltf));
const jpad = Buffer.alloc(-json.length & 3, 32);
const u32 = (...v) => Buffer.from(new Uint32Array(v).buffer);
const total = 12 + 8 + json.length + jpad.length + 8 + size;
writeFileSync(out, Buffer.concat([u32(0x46546c67, 2, total), u32(json.length + jpad.length, 0x4e4f534a), json, jpad, u32(size, 0x004e4942), ...parts]));
console.log(`[export] level.glb: ${(total / 1024).toFixed(0)} kB (${(plain / 1024).toFixed(0)} kB unpacked), ${gltf.nodes.length} meshes, ${tris} triangles, ${verts} vertices`);
