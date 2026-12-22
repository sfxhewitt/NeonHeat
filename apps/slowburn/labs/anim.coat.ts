/**
 * Stand-in for the Runner's coat until the real model lands: the same seven chains of three bones, hanging from the hips
 * with their joints about 0.95, 0.72 and 0.48 m up and the hem at 0.26 m, and a cloth skinned to them the way the real
 * one will be (each point shared between two chains and, near a joint, two bones).
 */
import type { ExtraBones } from '../src/anim/chains';

const TOPS: [string, number, number][] = [ // name, x, z at the waist; the hem flares by FLARE. Round from left front to right front.
  ['coat_fl', 0.1, 0.148], ['coat_sl', 0.2, 0.005], ['coat_bl', 0.125, -0.155], ['coat_bc', 0, -0.185],
  ['coat_br', -0.125, -0.155], ['coat_sr', -0.2, 0.005], ['coat_fr', -0.1, 0.148],
];
const YS = [0.95, 0.72, 0.48];
const FLARE = [1, 1.2, 1.38, 1.54];

export const coat: ExtraBones = {
  extraBones: TOPS.flatMap(([n, x, z]) => YS.map((y, k) => ({ name: `${n}${k + 1}`, parent: k ? `${n}${k}` : 'hips', head: [x * FLARE[k]!, y, z * FLARE[k]!] }))),
  chains: TOPS.map(([n]) => [`${n}1`, `${n}2`, `${n}3`]),
};

const SUB = 4;
export const COAT_COLS = (TOPS.length - 1) * SUB + 1;
export const COAT_ROWS = 14;
const N = COAT_COLS * COAT_ROWS;
const rest = new Float32Array(N * 3);
const bone = new Uint8Array(N * 4);
const weight = new Float32Array(N * 4);
const cat = (a: number, b: number, c: number, d: number, t: number): number => 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
const step = (t: number): number => { const x = Math.min(1, Math.max(0, t)); return x * x * (3 - 2 * x); };
for (let c = 0; c < COAT_COLS; c++) for (let r = 0; r < COAT_ROWS; r++) {
  const i = c * COAT_ROWS + r, k = Math.min(TOPS.length - 2, Math.floor(c / SUB)), f = c / SUB - k, y = 1.07 - (r / (COAT_ROWS - 1)) * 0.82;
  const at = (n: number, d: 1 | 2): number => TOPS[Math.min(TOPS.length - 1, Math.max(0, n))]![d];
  const flare = y >= 0.95 ? 1 - (y - 0.95) * 0.9 : 1 + ((0.95 - y) / 0.69) * 0.54;
  rest[i * 3] = cat(at(k - 1, 1), at(k, 1), at(k + 1, 1), at(k + 2, 1), f) * flare;
  rest[i * 3 + 1] = y;
  rest[i * 3 + 2] = cat(at(k - 1, 2), at(k, 2), at(k + 1, 2), at(k + 2, 2), f) * flare;
  // Down the chain: hips above the first joint, then bone 1, 2, 3, sharing 7 cm either side of each joint.
  const j = y > 0.835 ? 0 : y > 0.6 ? 1 : 2, w = step((YS[j]! + 0.07 - y) / 0.14); // share of the bone below joint j
  const pick = (chain: number, below: boolean): number => (below ? 22 + chain * 3 + j : j === 0 ? 0 : 22 + chain * 3 + j - 1);
  bone.set([pick(k, true), pick(k, false), pick(k + 1, true), pick(k + 1, false)], i * 4);
  weight.set([(1 - f) * w, (1 - f) * (1 - w), f * w, f * (1 - w)], i * 4);
}
const HIPS = [0, 0.9167, -0.0501];
/** The cloth in world space for this pose. */
export function coatPoints(p: Float32Array, q: Float32Array, out: Float32Array): void {
  for (let i = 0; i < N; i++) {
    let ox = 0, oy = 0, oz = 0;
    for (let k = 0; k < 4; k++) {
      const w = weight[i * 4 + k]!, b = bone[i * 4 + k]!;
      if (w < 1e-4) continue;
      const h = b === 0 ? HIPS : coat.extraBones[b - 22]!.head, x = rest[i * 3]! - h[0]!, y = rest[i * 3 + 1]! - h[1]!, z = rest[i * 3 + 2]! - h[2]!;
      const a = q[b * 4]!, e = q[b * 4 + 1]!, f = q[b * 4 + 2]!, s = q[b * 4 + 3]!, tx = 2 * (e * z - f * y), ty = 2 * (f * x - a * z), tz = 2 * (a * y - e * x);
      ox += w * (p[b * 3]! + x + s * tx + e * tz - f * ty); oy += w * (p[b * 3 + 1]! + y + s * ty + f * tx - a * tz); oz += w * (p[b * 3 + 2]! + z + s * tz + a * ty - e * tx);
    }
    out[i * 3] = ox; out[i * 3 + 1] = oy; out[i * 3 + 2] = oz;
  }
}
/** Triangles of the cloth (open between the two front panels). */
export const coatIndex: number[] = [];
for (let c = 0; c < COAT_COLS - 1; c++) for (let r = 0; r < COAT_ROWS - 1; r++) {
  const a = c * COAT_ROWS + r, b = a + COAT_ROWS;
  coatIndex.push(a, a + 1, b, b, a + 1, b + 1);
}
