/** The 22-bone rig (content/rig.json), forward kinematics and the two-bone IK solve. */
import rigJson from '../../content/rig.json';
import { clamp } from '../core/math';
import { qArc, qExp, qFrame, qMul, qMulInvB, qRot, qRotInv, type F32 } from './quat';

export const N = rigJson.bones.length;
export const PARENT = new Int8Array(rigJson.bones.map((b) => b.parent));
/** Bind-pose joint heads, model space. */
export const REST = new Float32Array(rigJson.bones.flatMap((b) => b.head));
/** Offset from the parent's head in the bind pose (root: its own head). */
export const OFF = new Float32Array(rigJson.bones.flatMap((b) => b.head.map((v, k) => v - (b.parent < 0 ? 0 : rigJson.bones[b.parent]!.head[k]!))));
export type Side = 0 | 1;
/** Left, right. */
export const SIDES: readonly Side[] = [0, 1];
/** Bone indices by name. */
export const B = {
  hips: 0, spine1: 1, spine2: 2, spine3: 3, neck: 4, head: 5, clavL: 6, uarmL: 7, farmL: 8, handL: 9, clavR: 10, uarmR: 11, farmR: 12, handR: 13,
  thighL: 14, calfL: 15, footL: 16, toeL: 17, thighR: 18, calfR: 19, footR: 20, toeR: 21,
} as const;

/** World transforms from parent-relative rotations `l`; p[0..2] and q[0..3] (the hips) must be set already. */
export function fk(l: F32, p: F32, q: F32, from = 1, to = N): void {
  for (let i = from; i < to; i++) {
    const a = PARENT[i]!;
    qMul(q, i * 4, q, a * 4, l, i * 4);
    qRot(p, i * 3, q, a * 4, OFF[i * 3]!, OFF[i * 3 + 1]!, OFF[i * 3 + 2]!);
    p[i * 3]! += p[a * 3]!; p[i * 3 + 1]! += p[a * 3 + 1]!; p[i * 3 + 2]! += p[a * 3 + 2]!;
  }
}

/** A shoulder-elbow-wrist or hip-knee-ankle chain with its rest frames. */
export interface Limb {
  a: number; b: number; c: number;
  l1: number; l2: number;
  /** Rest frame (bone direction, hinge axis) of the upper and lower bone, as quaternions. */
  f1: F32; f2: F32;
  /** Share of the length over which it eases into full stretch. */
  soft: number;
}
function limb(a: number, b: number, c: number, hx: number, hy: number, hz: number, soft: number): Limb {
  const o = (i: number): [number, number, number] => [OFF[i * 3]!, OFF[i * 3 + 1]!, OFF[i * 3 + 2]!];
  const d1 = o(b), d2 = o(c), f1 = new Float32Array(4), f2 = new Float32Array(4);
  qFrame(f1, 0, d1[0], d1[1], d1[2], hx, hy, hz);
  qFrame(f2, 0, d2[0], d2[1], d2[2], hx, hy, hz);
  return { a, b, c, l1: Math.hypot(...d1), l2: Math.hypot(...d2), f1, f2, soft };
}
// The hinge axis turns the lower bone from straight into its natural bend: elbows forward, knees back.
export const ARM: readonly [Limb, Limb] = [limb(B.uarmL, B.farmL, B.handL, 0, -1, 0, 0.045), limb(B.uarmR, B.farmR, B.handR, 0, 1, 0, 0.045)];
export const LEG: readonly [Limb, Limb] = [limb(B.thighL, B.calfL, B.footL, 1, 0, 0, 0.015), limb(B.thighR, B.calfR, B.footR, 1, 0, 0, 0.015)];

const T = new Float32Array(8);
/**
 * Two-bone IK. The joint `m.a` stays where it is, the end goes to (tx,ty,tz) as far as it reaches (it eases into full
 * stretch, so the joint never snaps straight), the middle joint points towards (px,py,pz), a direction. Writes the
 * world position of b and c and the world rotation of a and b. Returns the distance by which it fell short.
 */
export function ik(m: Limb, p: F32, q: F32, tx: number, ty: number, tz: number, px: number, py: number, pz: number): number {
  const ax = p[m.a * 3]!, ay = p[m.a * 3 + 1]!, az = p[m.a * 3 + 2]!;
  let dx = tx - ax, dy = ty - ay, dz = tz - az;
  const want = Math.sqrt(dx * dx + dy * dy + dz * dz);
  let k = want > 1e-6 ? 1 / want : 0;
  if (k === 0) { dx = 0; dy = -1; dz = 0; k = 1; }
  dx *= k; dy *= k; dz *= k;
  const full = m.l1 + m.l2, soft = full * m.soft, knee = full - soft;
  let d = want > knee ? knee + soft * (1 - Math.exp(-(want - knee) / soft)) : want;
  d = Math.min(Math.max(d, Math.abs(m.l1 - m.l2) + 0.05), full * 0.9995);
  // Pole, square to the reach.
  const s = px * dx + py * dy + pz * dz;
  let ex = px - dx * s, ey = py - dy * s, ez = pz - dz * s;
  let l = ex * ex + ey * ey + ez * ez;
  if (l < 1e-10) { ex = dy; ey = -dx; ez = 0; l = ex * ex + ey * ey; if (l < 1e-10) { ex = 1; ey = 0; l = 1; } }
  l = 1 / Math.sqrt(l);
  ex *= l; ey *= l; ez *= l;
  const c = Math.min(1, Math.max(-1, (m.l1 * m.l1 + d * d - m.l2 * m.l2) / (2 * m.l1 * d))), sn = Math.sqrt(1 - c * c);
  const ux = dx * c + ex * sn, uy = dy * c + ey * sn, uz = dz * c + ez * sn; // unit, a to b
  const bx = ax + ux * m.l1, by = ay + uy * m.l1, bz = az + uz * m.l1;
  const cx = ax + dx * d, cy = ay + dy * d, cz = az + dz * d;
  // Hinge axis = (a to b) x (b to c) = pole-to-reach normal: e x d.
  const hx = ey * dz - ez * dy, hy = ez * dx - ex * dz, hz = ex * dy - ey * dx;
  qFrame(T, 0, ux, uy, uz, hx, hy, hz);
  qMulInvB(q, m.a * 4, T, 0, m.f1, 0);
  qFrame(T, 4, cx - bx, cy - by, cz - bz, hx, hy, hz);
  qMulInvB(q, m.b * 4, T, 4, m.f2, 0);
  p[m.b * 3] = bx; p[m.b * 3 + 1] = by; p[m.b * 3 + 2] = bz;
  p[m.c * 3] = cx; p[m.c * 3 + 1] = cy; p[m.c * 3 + 2] = cz;
  return want - d;
}

const H = new Float32Array(4);
/**
 * Memory for an elbow or knee direction. Last frame's direction is carried along as the limb swings, then turned round the
 * limb towards where it wants to be, only so fast: it travels, it never flips. Kept in the axes of the body part the limb
 * hangs from.
 */
export class Hinge {
  private readonly d = new Float32Array(3); // limb direction
  private readonly e = new Float32Array(3); // middle joint, square to it
  private live = false;
  reset(): void {
    this.live = false;
  }
  /** q[qi]: frame. d: unit reach (world). t: wanted direction of the middle joint (world, any length). Result (world) in o[0..2]. Returns the turn still to go, radians. */
  steer(o: F32, q: F32, qi: number, dx: number, dy: number, dz: number, tx: number, ty: number, tz: number, dt: number, top = 13): number {
    let left = 0;
    const E = this.e, D = this.d;
    qRotInv(H, 0, q, qi, tx, ty, tz); tx = H[0]!; ty = H[1]!; tz = H[2]!;
    qRotInv(H, 0, q, qi, dx, dy, dz);
    const x = H[0]!, y = H[1]!, z = H[2]!;
    let k = tx * x + ty * y + tz * z;
    tx -= x * k; ty -= y * k; tz -= z * k;
    k = Math.sqrt(tx * tx + ty * ty + tz * tz);
    const sure = k > 0.04;
    if (sure) { tx /= k; ty /= k; tz /= k; }
    if (!this.live) { E[0] = tx; E[1] = ty; E[2] = tz; this.live = sure; } else {
      qArc(H, 0, D[0]!, D[1]!, D[2]!, x, y, z);
      qRot(E, 0, H, 0, E[0]!, E[1]!, E[2]!);
      if (sure) {
        const cx = E[1]! * tz - E[2]! * ty, cy = E[2]! * tx - E[0]! * tz, cz = E[0]! * ty - E[1]! * tx;
        const a = Math.atan2(cx * x + cy * y + cz * z, E[0]! * tx + E[1]! * ty + E[2]! * tz), t = clamp(a * (1 - Math.exp(-32 * dt)), -top * dt, top * dt);
        left = Math.abs(a - t);
        qExp(H, 0, x * t, y * t, z * t);
        qRot(E, 0, H, 0, E[0]!, E[1]!, E[2]!);
      }
      k = E[0]! * x + E[1]! * y + E[2]! * z;
      E[0]! -= x * k; E[1]! -= y * k; E[2]! -= z * k;
      k = 1 / Math.max(1e-4, Math.sqrt(E[0]! * E[0]! + E[1]! * E[1]! + E[2]! * E[2]!));
      E[0]! *= k; E[1]! *= k; E[2]! *= k;
    }
    D[0] = x; D[1] = y; D[2] = z;
    qRot(o, 0, q, qi, E[0]!, E[1]!, E[2]!);
    return left;
  }
  /** The direction was overruled (floor, pose): remember this one (world) instead. d: unit reach. */
  seed(q: F32, qi: number, dx: number, dy: number, dz: number, ex: number, ey: number, ez: number): void {
    const k = ex * dx + ey * dy + ez * dz;
    ex -= dx * k; ey -= dy * k; ez -= dz * k;
    const l = Math.sqrt(ex * ex + ey * ey + ez * ez);
    if (l < 1e-3) return;
    qRotInv(this.e, 0, q, qi, ex / l, ey / l, ez / l);
    qRotInv(this.d, 0, q, qi, dx, dy, dz);
    this.live = true;
  }
}
