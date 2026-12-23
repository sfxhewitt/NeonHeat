// Opens the browser game's packed GLBs and writes each one out as plain float arrays that export.py can read.
// usage: node dump.mjs <assets dir> <out dir> <file> [<file> ...]   (files without .glb, relative to the assets dir)
import { mkdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';

const [assets, out, ...files] = process.argv.slice(2);
const need = createRequire(join(process.env.SLOWBURN_APP ?? join(import.meta.dirname, '../../apps/slowburn'), 'package.json'));
const three = dirname(dirname(need.resolve('three')));
const { GLTFLoader } = await import(pathToFileURL(join(three, 'examples/jsm/loaders/GLTFLoader.js')).href);
const { MeshoptDecoder } = await import(pathToFileURL(join(three, 'examples/jsm/libs/meshopt_decoder.module.js')).href);
globalThis.self ??= globalThis;

const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);
for (const f of files) {
  const raw = readFileSync(join(assets, `${f}.glb`));
  const g = await loader.parseAsync(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength), '');
  g.scene.updateMatrixWorld(true);
  const parts = [], meshes = [];
  let at = 0;
  const put = (a) => { const b = Buffer.from(a.buffer, a.byteOffset, a.byteLength); parts.push(b); const o = at; at += b.length; return o; };
  g.scene.traverse((o) => {
    if (!o.isMesh) return;
    const m = { name: o.name, skinned: !!o.isSkinnedMesh, matrix: o.matrixWorld.toArray(), attrs: {}, joints: o.skeleton?.bones.map((b) => b.name) };
    if (o.isSkinnedMesh) m.bind = o.bindMatrix.toArray();
    for (const [k, a] of Object.entries(o.geometry.attributes)) {
      const v = new Float32Array(a.count * a.itemSize);
      for (let i = 0; i < a.count; i++) for (let c = 0; c < a.itemSize; c++) v[i * a.itemSize + c] = a.getComponent(i, c);
      m.attrs[k] = { size: a.itemSize, count: a.count, at: put(v) };
    }
    const ix = o.geometry.index;
    const n = ix ? ix.count : o.geometry.attributes.position.count;
    const t = new Uint32Array(n);
    for (let i = 0; i < n; i++) t[i] = ix ? ix.getX(i) : i;
    m.index = { count: n, at: put(t) };
    meshes.push(m);
  });
  const to = join(out, f.replaceAll('/', '_'));
  if (!existsSync(out)) mkdirSync(out, { recursive: true });
  writeFileSync(`${to}.bin`, Buffer.concat(parts));
  writeFileSync(`${to}.json`, JSON.stringify(meshes));
  console.log(f, meshes.length, 'meshes', meshes.reduce((s, m) => s + m.index.count / 3, 0), 'triangles');
}
