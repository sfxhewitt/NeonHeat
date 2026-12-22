/**
 * Cheaper bodies for the passes nobody looks at directly. Vertices that share a small cube in the bind pose become one,
 * which keeps limbs, coats and helmets in outline at a fraction of the triangles. Cells are taken in the T-pose, where arms
 * and trunk are far apart, so nothing grows together.
 */
import { BufferAttribute, BufferGeometry, Vector3 } from 'three';

const _n = new Vector3();

/** `full`: keep texture coordinates and normals usable (the mirror). Otherwise only the shape survives (shadows). */
export function simplify(g: BufferGeometry, index: BufferAttribute | null, cell: number, full: boolean): BufferGeometry {
  const pos = g.getAttribute('position');
  const nor = g.getAttribute('normal');
  const uv = g.getAttribute('uv');
  const bone = g.getAttribute('skinIndex');
  const weight = g.getAttribute('skinWeight');
  const count = index ? index.count : pos.count;
  const at = (i: number): number => (index ? index.getX(i) : i);

  // Which cube is each used vertex in, and where is the middle of what lies in it?
  const cubes = new Map<number, number>();
  const cube = new Int32Array(pos.count).fill(-1);
  const sum: number[] = [];
  for (let i = 0; i < count; i++) {
    const v = at(i);
    if (cube[v]! >= 0) continue;
    const key = (Math.round(pos.getX(v) / cell) + 512) * 1048576 + (Math.round(pos.getY(v) / cell) + 512) * 1024 + (Math.round(pos.getZ(v) / cell) + 512);
    let c = cubes.get(key);
    if (c === undefined) {
      c = cubes.size;
      cubes.set(key, c);
      sum.push(0, 0, 0, 0);
    }
    cube[v] = c;
    sum[c * 4]! += pos.getX(v);
    sum[c * 4 + 1]! += pos.getY(v);
    sum[c * 4 + 2]! += pos.getZ(v);
    sum[c * 4 + 3]! += 1;
  }
  // The real vertex nearest to that middle stands for all: it already has sensible bones.
  const star = new Int32Array(cubes.size).fill(-1);
  const near = new Float32Array(cubes.size).fill(Infinity);
  for (let v = 0; v < pos.count; v++) {
    const c = cube[v]!;
    if (c < 0) continue;
    const n = sum[c * 4 + 3]!;
    const d = (pos.getX(v) - sum[c * 4]! / n) ** 2 + (pos.getY(v) - sum[c * 4 + 1]! / n) ** 2 + (pos.getZ(v) - sum[c * 4 + 2]! / n) ** 2;
    if (d < near[c]!) {
      near[c] = d;
      star[c] = v;
    }
  }
  // Across a texture seam or a sharp fold the corner stays shared in space but keeps separate looks.
  const looks = new Map<string, number>();
  const outOf: number[] = [];
  const map = new Int32Array(pos.count).fill(-1);
  const look = (v: number): number => {
    if (map[v]! >= 0) return map[v]!;
    let key = `${cube[v]!}`;
    if (full && uv && nor) {
      _n.fromBufferAttribute(nor, v);
      const a = Math.abs(_n.x) > Math.abs(_n.y) ? (Math.abs(_n.x) > Math.abs(_n.z) ? 0 : 2) : Math.abs(_n.y) > Math.abs(_n.z) ? 1 : 2;
      key += `:${Math.round(uv.getX(v) * 40)}:${Math.round(uv.getY(v) * 40)}:${a}${_n.getComponent(a) < 0 ? '-' : '+'}`;
    }
    let o = looks.get(key);
    if (o === undefined) {
      o = outOf.length;
      looks.set(key, o);
      outOf.push(v);
    }
    map[v] = o;
    return o;
  };
  const tris: number[] = [];
  const seen = new Set<string>();
  for (let i = 0; i + 2 < count; i += 3) {
    const a = at(i), b = at(i + 1), c = at(i + 2);
    const ca = cube[a]!, cb = cube[b]!, cc = cube[c]!;
    if (ca === cb || cb === cc || ca === cc) continue;
    // Thin parts fold onto themselves: draw such a triangle once per side.
    const lo = Math.min(ca, cb, cc), hi = Math.max(ca, cb, cc), mid = ca + cb + cc - lo - hi;
    const turn = (ca === lo && cb === mid) || (cb === lo && cc === mid) || (cc === lo && ca === mid);
    const key = `${lo}:${mid}:${hi}:${full && turn ? 1 : 0}`;
    if (seen.has(key)) continue;
    seen.add(key);
    tris.push(look(a), look(b), look(c));
  }
  const n = outOf.length;
  const out = new BufferGeometry();
  const P = new Float32Array(n * 3);
  outOf.forEach((v, i) => {
    const s = star[cube[v]!]!;
    P[i * 3] = pos.getX(s);
    P[i * 3 + 1] = pos.getY(s);
    P[i * 3 + 2] = pos.getZ(s);
  });
  out.setAttribute('position', new BufferAttribute(P, 3));
  if (full && nor && uv) {
    const N = new Float32Array(n * 3);
    const U = new Float32Array(n * 2);
    outOf.forEach((v, i) => {
      N[i * 3] = nor.getX(v);
      N[i * 3 + 1] = nor.getY(v);
      N[i * 3 + 2] = nor.getZ(v);
      U[i * 2] = uv.getX(v);
      U[i * 2 + 1] = uv.getY(v);
    });
    out.setAttribute('normal', new BufferAttribute(N, 3));
    out.setAttribute('uv', new BufferAttribute(U, 2));
  }
  if (bone && weight) {
    const B = new Uint8Array(n * 4);
    const W = new Float32Array(n * 4);
    outOf.forEach((v, i) => {
      const s = star[cube[v]!]!;
      for (let k = 0; k < 4; k++) {
        B[i * 4 + k] = bone.getComponent(s, k);
        W[i * 4 + k] = weight.getComponent(s, k);
      }
    });
    out.setAttribute('skinIndex', new BufferAttribute(B, 4));
    out.setAttribute('skinWeight', new BufferAttribute(W, 4));
  }
  out.setIndex(new BufferAttribute(n > 65535 ? new Uint32Array(tris) : new Uint16Array(tris), 1));
  return out;
}

/**
 * Level geometry for blurry eyes (mirror floor, reflection maps): the same vertices, without the slivers. Everything in a
 * level has bevelled edges, bolts, clips and cables; they are most of its triangles and none of what a puddle shows.
 * Keeps triangles at least `wide` metres across and `area` square metres big.
 */
export function thin(g: BufferGeometry, wide: number, area: number): BufferGeometry {
  const pos = g.getAttribute('position');
  const index = g.getIndex();
  const n = index ? index.count : pos.count;
  const keep: number[] = [];
  for (let i = 0; i + 2 < n; i += 3) {
    const a = index ? index.getX(i) : i, b = index ? index.getX(i + 1) : i + 1, c = index ? index.getX(i + 2) : i + 2;
    const ax = pos.getX(a), ay = pos.getY(a), az = pos.getZ(a);
    const ux = pos.getX(b) - ax, uy = pos.getY(b) - ay, uz = pos.getZ(b) - az;
    const vx = pos.getX(c) - ax, vy = pos.getY(c) - ay, vz = pos.getZ(c) - az;
    const s = Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) * 0.5;
    if (s < area) continue;
    const long = Math.sqrt(Math.max(ux * ux + uy * uy + uz * uz, vx * vx + vy * vy + vz * vz, (ux - vx) ** 2 + (uy - vy) ** 2 + (uz - vz) ** 2));
    if ((2 * s) / long < wide) continue;
    keep.push(a, b, c);
  }
  const out = new BufferGeometry();
  // The same attribute objects: the GPU keeps one copy of the vertices.
  for (const k of Object.keys(g.attributes)) out.setAttribute(k, g.getAttribute(k));
  out.setIndex(new BufferAttribute(pos.count > 65535 ? new Uint32Array(keep) : new Uint16Array(keep), 1));
  if (!g.boundingSphere) g.computeBoundingSphere();
  out.boundingSphere = g.boundingSphere;
  return out;
}
