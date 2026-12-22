// Loads both GLBs with the game's own three.js loader + meshopt decoder (no browser): node blender/weapons/check_three.mjs
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { Box3, Vector3 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

globalThis.self ??= globalThis;
const dir = process.argv[2] ?? fileURLToPath(new URL('../../public/assets', import.meta.url));
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
let bad = 0;
for (const set of ['weapons', 'props']) {
  const b = readFileSync(`${dir}/${set}/${set}.glb`);
  const json = JSON.parse(readFileSync(`${dir}/${set}/${set}.json`, 'utf8'));
  const { scene } = await loader.parseAsync(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), '');
  const names = new Set();
  let tris = 0;
  scene.traverse((o) => { if (o.isMesh) { names.add(o.name); tris += o.geometry.index.count / 3; } });
  for (const [k, d] of Object.entries(json)) {
    const node = scene.getObjectByName(d.mesh ?? k);
    if (!node) { console.info('missing', k); bad++; continue; }
    const box = new Box3().setFromObject(node, true), s = box.getSize(new Vector3()), c = box.getCenter(new Vector3());
    if (d.half) {
      const h = d.shape === 'cylinder' ? [Math.max(s.x, s.z) / 2, s.y / 2, Math.max(s.x, s.z) / 2] : [s.x / 2, s.y / 2, s.z / 2];
      if (h.some((v, i) => Math.abs(v - d.half[i]) > 0.002) || c.length() > 0.003) { console.info('box mismatch', k, h, d.half, c.toArray()); bad++; }
    }
  }
  console.info(set, names.size, 'meshes', tris, 'triangles, attributes', Object.keys(scene.children[0].geometry.attributes).join(' '));
}
process.exit(bad ? 1 : 0);
