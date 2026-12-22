/**
 * Body shapes away from upright: the dive in any direction, sliding on the ground, and getting up. One rule covers every
 * direction: the body faces the aim, then tips over towards the travel. Tip a body that faces its travel and it lies
 * belly down; facing away, on its back; side on, on its shoulder. The shapes in content/anim.json are blended by how
 * much of each a direction holds.
 */
import tune from '../../content/anim.json';
import { clamp01 } from '../core/math';
import { qAxis, qExp, qMul, type F32 } from './quat';
import { B } from './rig';

const RAD = Math.PI / 180;
/** pelvis tip, chest tip, height, pelvis twist, then flex abd turn knee ankle for the left and the right leg. */
export const CH = 14;
export const PELVIS = 0, CHEST = 1, HEIGHT = 2, TWIST = 3, LEG_L = 4, LEG_R = 9;
/** How much of forward, left, right and backward there is in a travel direction seen from the body (rad, + = left). */
export function weigh(rel: number, w: F32): void {
  const c = Math.cos(rel), s = Math.sin(rel);
  w[0] = c > 0 ? c * c : 0; w[1] = s > 0 ? s * s : 0; w[2] = s < 0 ? s * s : 0; w[3] = c < 0 ? c * c : 0;
}

type LegKeys = { flex: number[]; abd: number[]; turn: number[]; knee: number[]; ankle: number[] };
type DiveKeys = { pelvis: number[]; chest: number[]; height: number[]; twist: number[]; l: LegKeys; r: LegKeys };
const LEGCH = ['flex', 'abd', 'turn', 'knee', 'ankle'] as const;
let times = new Float32Array(0);
/** fwd, side, back tables: keys x CH. */
let table: F32[] = [];
let land: F32[] = [];
/** Re-read content/anim.json after a slider moved. */
export function retuneShapes(): void {
  const d = tune.dive;
  times = new Float32Array(d.times);
  table = [d.fwd, d.side, d.back].map((k: DiveKeys) => {
    const o = new Float32Array(times.length * CH);
    for (let i = 0; i < times.length; i++) {
      o[i * CH] = k.pelvis[i]!; o[i * CH + 1] = k.chest[i]!; o[i * CH + 2] = k.height[i]!; o[i * CH + 3] = k.twist[i]!;
      LEGCH.forEach((c, n) => { o[i * CH + LEG_L + n] = k.l[c][i]!; o[i * CH + LEG_R + n] = k.r[c][i]!; });
    }
    return o;
  });
  land = [tune.land.fwd, tune.land.side, tune.land.back].map((k) => new Float32Array([k.pelvis, k.chest, 0, k.twist, ...k.l, ...k.r]));
}
retuneShapes();

/** Left and right legs change places for a dive to the right; so does the twist. */
const mirror = (c: number): number => (c >= LEG_R ? c - 5 : c >= LEG_L ? c + 5 : c);
/** Smooth (Catmull-Rom) through the keys: this is watched at a sixth of the speed, corners would show. */
function curve(tb: F32, i: number, u: number, c: number): number {
  const n = times.length, a = tb[i * CH + c]!, b = tb[(i + 1) * CH + c]!, h = times[i + 1]! - times[i]!;
  const ma = i > 0 ? ((b - tb[(i - 1) * CH + c]!) / (times[i + 1]! - times[i - 1]!)) * h : (b - a) * 0.6;
  const mb = i < n - 2 ? ((tb[(i + 2) * CH + c]! - a) / (times[i + 2]! - times[i]!)) * h : (b - a) * 0.6;
  const u2 = u * u, u3 = u2 * u;
  return (2 * u3 - 3 * u2 + 1) * a + (u3 - 2 * u2 + u) * ma + (3 * u2 - 2 * u3) * b + (u3 - u2) * mb;
}
/** Shape of the dive at progress t (0..1) for direction weights w. */
export function diveShape(t: number, w: F32, o: F32): void {
  t = clamp01(t);
  let i = 0;
  while (i < times.length - 2 && t > times[i + 1]!) i++;
  const u = (t - times[i]!) / (times[i + 1]! - times[i]!);
  for (let c = 0; c < CH; c++) {
    const m = mirror(c), sg = c === TWIST ? -1 : 1;
    let v = 0;
    if (w[0]! > 0) v += w[0]! * curve(table[0]!, i, u, c);
    if (w[1]! > 0) v += w[1]! * curve(table[1]!, i, u, c);
    if (w[2]! > 0) v += w[2]! * sg * curve(table[1]!, i, u, m);
    if (w[3]! > 0) v += w[3]! * curve(table[2]!, i, u, c);
    o[c] = v;
  }
}
/** Lying shape for direction weights w, `time` seconds after touch-down (the lower legs whip up and settle). */
export function landShape(time: number, w: F32, o: F32): void {
  const L = tune.land, k = time / 0.11, hit = time < 0 ? 0 : k * Math.exp(1 - k);
  for (let c = 0; c < CH; c++) {
    const m = mirror(c), sg = c === TWIST ? -1 : 1;
    o[c] = w[0]! * land[0]![c]! + w[1]! * land[1]![c]! + w[2]! * sg * land[1]![m]! + w[3]! * land[2]![c]!;
  }
  const kl = w[0]! * L.fwd.kick[0]! + w[1]! * L.side.kick[0]! + w[2]! * L.side.kick[1]! + w[3]! * L.back.kick[0]!;
  const kr = w[0]! * L.fwd.kick[1]! + w[1]! * L.side.kick[1]! + w[2]! * L.side.kick[0]! + w[3]! * L.back.kick[1]!;
  o[LEG_L + 3]! += kl * hit; o[LEG_R + 3]! += kr * hit;
  if (o[LEG_L + 3]! < 4) o[LEG_L + 3] = 4;
  if (o[LEG_R + 3]! < 4) o[LEG_R + 3] = 4;
}

const T = new Float32Array(8);
/** Leg angles (degrees) to parent-relative rotations of thigh, calf, foot and toe. */
export function legPose(o: F32, l: F32): void {
  for (const s of [0, 1] as const) {
    const a = s ? LEG_R : LEG_L, b = (s ? B.thighR : B.thighL) * 4, sg = s ? -1 : 1;
    qExp(l, b, 0, 0, o[a + 1]! * RAD * sg);
    qExp(T, 0, -o[a]! * RAD, 0, 0); qMul(l, b, l, b, T, 0);
    qExp(T, 0, 0, o[a + 2]! * RAD * sg, 0); qMul(l, b, l, b, T, 0);
    qExp(l, b + 4, o[a + 3]! * RAD, 0, 0);
    qExp(l, b + 8, o[a + 4]! * RAD, 0, 0);
    qExp(l, b + 12, Math.max(0, o[a + 4]! - 10) * RAD * 0.35, 0, 0);
  }
}
/** Tip by `deg` towards the horizontal heading `dir`. */
export function tip(o: F32, oi: number, dir: number, deg: number): void {
  // Axis = up x direction = (cos dir, 0, -sin dir).
  qAxis(o, oi, Math.cos(dir), 0, -Math.sin(dir), deg * RAD);
}
