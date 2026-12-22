/**
 * The greybox hall with honest baked light, computed here in a second or two: unique lightmap charts, soft shadows from
 * three tube lights, a probe volume with direction, real material layers. Lets RENDER be judged before the Blender kit lands.
 */
import {
  BoxGeometry, BufferAttribute, BufferGeometry, DataTexture, DataUtils, LinearFilter, LinearMipmapLinearFilter, Mesh, RGBAFormat, UnsignedByteType, Vector3,
} from 'three';
import { greybox } from '../src/assets/greybox';
import type { LoadedLevel, Vec3Tuple } from '../src/core/contracts';
import { Rng } from '../src/core/math';

const SIZE = 1024;
const DENSITY = 11;
const RANGE = 6;
interface Tube { c: Vec3Tuple; h: Vec3Tuple; power: number; rgb: Vec3Tuple; group: number }

export function room(rain = 0): LoadedLevel {
  const l = greybox();
  const boxes = l.data.colliders;
  const rng = new Rng(3);
  const tubes: Tube[] = [
    { c: [-13.75, 3.2, -3], h: [0, 0, 2.4], power: 26, rgb: [1, 0.08, 0.62], group: 0 },
    { c: [13.75, 3.2, 2], h: [0, 0, 2.6], power: 26, rgb: [0.05, 0.85, 1], group: 1 },
    { c: [0, 2.66, 6.3], h: [6, 0, 0], power: 11, rgb: [1, 0.46, 0.13], group: -1 },
  ];
  // Is the straight way from a to b free of boxes?
  const lo = boxes.map((b) => b.c.map((v, i) => v - b.h[i]! + 0.004));
  const hi = boxes.map((b) => b.c.map((v, i) => v + b.h[i]! - 0.004));
  const blocked = (ax: number, ay: number, az: number, bx: number, by: number, bz: number): boolean => {
    const dx = 1 / (bx - ax || 1e-9), dy = 1 / (by - ay || 1e-9), dz = 1 / (bz - az || 1e-9);
    for (let i = 0; i < lo.length; i++) {
      const L = lo[i]!, H = hi[i]!;
      const x0 = (L[0]! - ax) * dx, x1 = (H[0]! - ax) * dx;
      const y0 = (L[1]! - ay) * dy, y1 = (H[1]! - ay) * dy;
      const z0 = (L[2]! - az) * dz, z1 = (H[2]! - az) * dz;
      const t0 = Math.max(Math.min(x0, x1), Math.min(y0, y1), Math.min(z0, z1));
      const t1 = Math.min(Math.max(x0, x1), Math.max(y0, y1), Math.max(z0, z1));
      if (t1 > Math.max(t0, 0) && t0 < 0.999) return true;
    }
    return false;
  };
  /** Light from one tube at p; n null = from all sides, dir gets the flux direction. */
  const from = (t: Tube, p: Vector3, n: Vector3 | null, samples: number, dir?: Vector3): number => {
    let e = 0;
    for (let k = 0; k < samples; k++) {
      const f = ((k + rng.next()) / samples) * 2 - 1;
      const x = t.c[0] + t.h[0] * f - p.x, y = t.c[1] + t.h[1] * f - p.y, z = t.c[2] + t.h[2] * f - p.z;
      const d2 = x * x + y * y + z * z + 0.02;
      const d = Math.sqrt(d2);
      const c = n ? (x * n.x + y * n.y + z * n.z) / d : 1;
      if (c <= 0) continue;
      if (blocked(p.x + (n?.x ?? 0) * 0.02, p.y + (n?.y ?? 0) * 0.02, p.z + (n?.z ?? 0) * 0.02, p.x + x * 0.985, p.y + y * 0.985, p.z + z * 0.985)) continue;
      const v = (t.power * c) / (d2 * samples);
      e += v;
      dir?.addScaledVector(new Vector3(x / d, y / d, z / d), v);
    }
    return e;
  };

  const mesh = l.scene.getObjectByName('static_hall') as Mesh;
  const g = mesh.geometry;
  const pos = g.getAttribute('position');
  const nor = g.getAttribute('normal');
  const uv = g.getAttribute('uv');
  const mat = g.getAttribute('_mat');
  const col = g.getAttribute('color');
  const uv1 = new Float32Array(pos.count * 2);
  interface Face { v: number; w: number; h: number; x: number; y: number; vis: boolean }
  const faces: Face[] = [];
  const V = (i: number): Vector3 => new Vector3(pos.getX(i), pos.getY(i), pos.getZ(i));
  for (let v = 0; v < pos.count; v += 4) {
    const mid = V(v).add(V(v + 2)).multiplyScalar(0.5);
    const n = new Vector3(nor.getX(v), nor.getY(v), nor.getZ(v));
    const vis = Math.abs(mid.x + n.x * 0.05) < 14.01 && mid.y + n.y * 0.05 > -0.01 && Math.abs(mid.z + n.z * 0.05) < 10.01;
    faces.push({ v, w: vis ? Math.max(3, Math.ceil(V(v).distanceTo(V(v + 1)) * DENSITY)) : 2, h: vis ? Math.max(3, Math.ceil(V(v).distanceTo(V(v + 3)) * DENSITY)) : 2, x: 0, y: 0, vis });
  }
  let x = 1, y = 1, row = 0;
  for (const f of [...faces].sort((a, b) => b.h - a.h)) {
    if (x + f.w + 3 > SIZE) { x = 1; y += row + 3; row = 0; }
    f.x = x; f.y = y; x += f.w + 3; row = Math.max(row, f.h);
  }
  if (y + row > SIZE) console.warn('room: lightmap overflow', y + row);
  // Surfaces by what they are: wet asphalt floor, panelled back wall, brick sides, white marble columns, tiled counters.
  boxes.forEach((b, i) => {
    const layer = i === 0 ? 0 : i <= 2 ? 2 : i <= 4 ? 4 : i <= 8 ? 10 : i === 9 ? 14 : i <= 25 ? 7 : i === 26 ? 5 : i === 27 ? 13 : i === 28 ? 11 : 6;
    const tint: Vec3Tuple = i === 0 ? [1, 1, 1] : [0.95, 0.95, 1];
    const metres = [3, 3, 3.6, 2.8, 2.3, 2, 1.2, 1.2, 1.6, 3, 3, 1.6, 1.5, 1.2, 2.6][layer] ?? 2;
    for (let k = 0; k < 24; k++) {
      const j = i * 24 + k;
      mat.setX(j, layer);
      col.setXYZW(j, tint[0], tint[1], tint[2], i === 0 ? 0.85 : i <= 4 ? 0.25 : 0);
      const f = Math.floor(k / 4);
      const px = pos.getX(j), py = pos.getY(j), pz = pos.getZ(j);
      const [u, v] = f === 0 ? [-pz, py] : f === 1 ? [pz, py] : f === 2 ? [px, -pz] : f === 3 ? [px, pz] : f === 4 ? [px, py] : [-px, py];
      uv.setXY(j, u / metres, -v / metres);
    }
    void b;
  });
  const base = new Uint8Array(SIZE * SIZE * 4).fill(255);
  const grp = new Uint8Array(SIZE * SIZE * 4).fill(255);
  const enc = (e: number, r: number): number => Math.min(255, Math.round(Math.sqrt(Math.max(0, e) / r) * 255));
  const amb: Vec3Tuple = [0.040, 0.044, 0.066];
  const p = new Vector3();
  for (const f of faces) {
    const a = V(f.v), du = V(f.v + 1).sub(a), dv = V(f.v + 3).sub(a);
    const n = new Vector3(nor.getX(f.v), nor.getY(f.v), nor.getZ(f.v));
    for (const [k, s, t] of [[0, 0, 0], [1, 1, 0], [2, 1, 1], [3, 0, 1]] as const) {
      uv1[(f.v + k) * 2] = (f.x + 0.5 + s * (f.w - 1)) / SIZE;
      uv1[(f.v + k) * 2 + 1] = (f.y + 0.5 + t * (f.h - 1)) / SIZE;
    }
    for (let j = -1; j <= f.h; j++) for (let i = -1; i <= f.w; i++) {
      const o = ((f.y + j) * SIZE + f.x + i) * 4;
      let r = amb[0], gg = amb[1], b = amb[2], g0 = 0.006, g1 = 0.006;
      if (f.vis) {
        p.copy(a).addScaledVector(du, Math.min(0.998, Math.max(0.002, i / (f.w - 1)))).addScaledVector(dv, Math.min(0.998, Math.max(0.002, j / (f.h - 1))));
        g0 += from(tubes[0]!, p, n, 5) + 0.14 / (1 + 0.015 * (p.x + 14) ** 2);
        g1 += from(tubes[1]!, p, n, 5) + 0.14 / (1 + 0.015 * (14 - p.x) ** 2);
        const w = from(tubes[2]!, p, n, 6) + 0.08 / (1 + 0.03 * (p.z - 6) ** 2);
        // bounce of the key spot around where it lands
        const k = 0.16 / (1 + 0.12 * ((p.x + 1) ** 2 + (p.z - 2.5) ** 2 + p.y * p.y * 0.6)) * (0.6 - 0.4 * n.y);
        r += w * tubes[2]!.rgb[0] + k * 0.75; gg += w * tubes[2]!.rgb[1] + k * 0.85; b += w * tubes[2]!.rgb[2] + k;
      }
      base[o] = enc(r, RANGE); base[o + 1] = enc(gg, RANGE); base[o + 2] = enc(b, RANGE);
      grp[o] = enc(g0, RANGE); grp[o + 1] = enc(g1, RANGE); grp[o + 2] = 0;
    }
  }
  g.setAttribute('uv1', new BufferAttribute(uv1, 2));
  const tex = (d: Uint8Array): DataTexture => {
    const t = new DataTexture(d, SIZE, SIZE, RGBAFormat, UnsignedByteType);
    t.magFilter = LinearFilter;
    t.minFilter = LinearMipmapLinearFilter;
    t.generateMipmaps = true;
    t.needsUpdate = true;
    return t;
  };

  // Probes every 2 m: constant and direction per colour, groups as plain numbers.
  const dims: Vec3Tuple = [15, 5, 11];
  const min: Vec3Tuple = [-14, 0.2, -10];
  const step: Vec3Tuple = [2, 1.65, 2];
  const n = dims[0] * dims[1] * dims[2];
  const half = new Uint16Array(n * 16);
  const h = DataUtils.toHalfFloat;
  const dir = new Vector3();
  for (let k = 0; k < dims[2]; k++) for (let j = 0; j < dims[1]; j++) for (let i = 0; i < dims[0]; i++) {
    const at = i + dims[0] * (j + dims[1] * k);
    p.set(min[0] + i * step[0], min[1] + j * step[1], min[2] + k * step[2]);
    p.x = Math.max(-13.7, Math.min(13.7, p.x));
    p.z = Math.max(-9.8, Math.min(9.8, p.z));
    const inside = boxes.some((b) => Math.abs(p.x - b.c[0]) < b.h[0] && Math.abs(p.y - b.c[1]) < b.h[1] && Math.abs(p.z - b.c[2]) < b.h[2]);
    dir.set(0, 0, 0);
    const w = from(tubes[2]!, p, null, 6, dir);
    const c = tubes[2]!.rgb;
    for (let q = 0; q < 3; q++) {
      const o = (q * n + at) * 4;
      half[o] = h(amb[q]! + (w * c[q]!) / 4 + 0.03);
      half[o + 1] = h((dir.x * c[q]!) / 2);
      half[o + 2] = h((dir.y * c[q]!) / 2 + 0.008);
      half[o + 3] = h((dir.z * c[q]!) / 2);
    }
    const o = (3 * n + at) * 4;
    half[o] = h(from(tubes[0]!, p, null, 6) / 4 + 0.05);
    half[o + 1] = h(from(tubes[1]!, p, null, 6) / 4 + 0.05);
    half[o + 2] = 0;
    half[o + 3] = h(inside ? 0 : 1);
  }
  fixtures(l);
  const d = l.data;
  d.groups = [d.groups[0]!, d.groups[1]!];
  d.lightmap = { base: '', groups: '', size: SIZE, range: RANGE, groupRange: RANGE };
  d.probes = { file: '', min, step, dims };
  d.reflectionProbes = [{ pos: [0, 1.7, -2], min: [-14, 0, -10], max: [14, 7, 10] }];
  d.weather = { rain, wind: [0.4, 0.1] };
  // The orange strip burns steadily and belongs to no group.
  const em = l.scene.getObjectByName('emit_neon') as Mesh;
  const grpA = em.geometry.getAttribute('_grp');
  for (let i = 48; i < grpA.count; i++) grpA.setX(i, -1);
  d.lights[2]!.group = -1;
  return { ...l, lightmap: tex(base), groupmap: tex(grp), probes: half.buffer };
}

/** One of everything the exporter can send: every emissive effect, a decal, fixed glass, a sliding gate. */
function fixtures(l: LoadedLevel): void {
  const quad = (name: string, at: Vec3Tuple, u: Vec3Tuple, v: Vec3Tuple, uvs: [number, number], attrs: Record<string, number[]>): void => {
    const g = new BufferGeometry();
    const U = new Vector3(...u), V = new Vector3(...v), n = U.clone().cross(V).normalize();
    const p: number[] = [], q: number[] = [];
    for (const [s, t] of [[-1, -1], [1, -1], [1, 1], [-1, 1]] as const) {
      p.push(at[0] + U.x * s + V.x * t, at[1] + U.y * s + V.y * t, at[2] + U.z * s + V.z * t);
      q.push(((s + 1) / 2) * uvs[0], ((t + 1) / 2) * uvs[1]);
    }
    g.setAttribute('position', new BufferAttribute(new Float32Array(p), 3));
    g.setAttribute('normal', new BufferAttribute(new Float32Array([...n, ...n, ...n, ...n]), 3));
    g.setAttribute('uv', new BufferAttribute(new Float32Array(q), 2));
    for (const [k, a] of Object.entries(attrs)) g.setAttribute(k, new BufferAttribute(new Float32Array([...a, ...a, ...a, ...a]), a.length));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    const m = new Mesh(g);
    m.name = name;
    l.scene.add(m);
  };
  const emit = (name: string, at: Vec3Tuple, u: Vec3Tuple, v: Vec3Tuple, uvs: [number, number], rgb: Vec3Tuple, a: number, fx: number, grp = -1, neon = -1): void =>
    quad(`emit_${name}`, at, u, v, uvs, { color: [...rgb, a], _fx: [fx], _grp: [grp], _neon: [neon] });
  emit('led', [-10, 0.004, -7], [3, 0, 0], [0, 0, -2.4], [10, 8], [1, 0.05, 0.6], 0.12, 4, 0);
  emit('eq', [-13.98, 1.4, -8], [0, 0, -1.6], [0, 0.7, 0], [16, 1], [0.1, 0.9, 1], 0.2, 5);
  emit('fail', [-13.96, 2.6, -8], [0, 0, -1.6], [0, 0.06, 0], [1, 1], [0.6, 0.1, 1], 0.35, 1, -1, 3);
  emit('chase', [-13.96, 2.9, -8], [0, 0, -1.6], [0, 0.06, 0], [4, 1], [1, 0.8, 0.1], 0.3, 3);
  emit('screen', [-13.97, 1.3, -5.4], [0, 0, -0.7], [0, 0.5, 0], [0.5, 0.5], [0.5, 0.7, 1], 0.12, 6);
  quad('decal_a', [-13.985, 1.7, -3.6], [0, 0, -0.5], [0, 0.6, 0], [0.5, 0.5], { color: [1, 0.5, 0.4, 1] });
  quad('glass_a', [-11, 1.5, -5.6], [1.4, 0, 0], [0, 1.4, 0], [1, 1], { color: [0.7, 0.9, 1, 0.15] });
  const gate = new Mesh(new BoxGeometry(0.12, 2.6, 1.8).translate(-8.2, 1.3, -7));
  const n = gate.geometry.getAttribute('position').count;
  gate.geometry.setAttribute('_mat', new BufferAttribute(new Float32Array(n).fill(8), 1));
  gate.geometry.setAttribute('color', new BufferAttribute(new Float32Array(n * 4).map((_, i) => (i % 4 === 3 ? 0.3 : 0.9)), 4));
  gate.name = 'gate_g1';
  l.scene.add(gate);
  l.data.gates.push({ id: 'g1', node: 'gate_g1', move: [0, 0, -2], start: 'closed', collider: { c: [-8.2, 1.3, -7], h: [0.06, 1.3, 0.9], mat: 'metal' } });
}
