/** Where did that bullet land: per-bone capsules laid over the live pose. */
import { Vector3 } from 'three';
import type { ActorHit, HitZone, WorldPose } from '../core/contracts';
import type { Foe } from './foe';
import { CFG } from './config';

/** from bone, to bone, radius, bone reported near the start, bone reported near the end. */
const TORSO: readonly (readonly [number, number, number, number, number])[] = [[0, 2, 0.155, 0, 2], [2, 4, 0.17, 3, 3], [7, 11, 0.095, 3, 3]];
const LIMBS: readonly (readonly [number, number, number, number, number])[] = [
  [7, 8, 0.062, 7, 7], [8, 9, 0.052, 8, 9], [11, 12, 0.062, 11, 11], [12, 13, 0.052, 12, 13],
  [14, 15, 0.088, 14, 14], [15, 16, 0.066, 15, 15], [16, 17, 0.055, 16, 16], [18, 19, 0.088, 18, 18], [19, 20, 0.066, 19, 19], [20, 21, 0.055, 20, 20],
];
export const HEAD_BONE = 5;
export const PACK_BONE = 3;
const HEAD_R = 0.128;
const HEAD_UP = 0.115;
const HEAD_FWD = 0.014;

/** World position of a point given in a bone's own axes. */
export function onBone(pose: WorldPose, bone: number, x: number, y: number, z: number, out: Vector3): Vector3 {
  const { p, q } = pose, i = bone * 4, qx = q[i]!, qy = q[i + 1]!, qz = q[i + 2]!, qw = q[i + 3]!;
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  return out.set(p[bone * 3]! + x + qw * tx + qy * tz - qz * ty, p[bone * 3 + 1]! + y + qw * ty + qz * tx - qx * tz, p[bone * 3 + 2]! + z + qw * tz + qx * ty - qy * tx);
}
export const headCentre = (pose: WorldPose, out: Vector3): Vector3 => onBone(pose, HEAD_BONE, 0, HEAD_UP, HEAD_FWD, out);

/* The segment under test, unpacked once per call. */
let ox = 0, oy = 0, oz = 0, dx = 0, dy = 0, dz = 0, len2 = 0, len = 0;
/** Result of the last touching capsule: entry along the segment (0..1) and position along the bone (0..1). */
let hitT = 0, hitU = 0;

function capsule(ax: number, ay: number, az: number, bx: number, by: number, bz: number, r: number): boolean {
  // Closest approach of two segments (bullet and bone).
  const ux = bx - ax, uy = by - ay, uz = bz - az, rx = ox - ax, ry = oy - ay, rz = oz - az;
  const e = ux * ux + uy * uy + uz * uz, f = ux * rx + uy * ry + uz * rz, c = dx * rx + dy * ry + dz * rz;
  let s: number, t: number;
  if (e < 1e-10) { t = 0; s = -c / len2; } else {
    const b = dx * ux + dy * uy + dz * uz, den = len2 * e - b * b;
    s = den > 1e-9 ? (b * f - c * e) / den : 0;
    s = s < 0 ? 0 : s > 1 ? 1 : s;
    t = (b * s + f) / e;
    if (t < 0) { t = 0; s = -c / len2; } else if (t > 1) { t = 1; s = (b - c) / len2; }
  }
  s = s < 0 ? 0 : s > 1 ? 1 : s;
  const px = rx + dx * s - ux * t, py = ry + dy * s - uy * t, pz = rz + dz * s - uz * t, d2 = px * px + py * py + pz * pz;
  if (d2 > r * r) return false;
  const back = Math.sqrt(r * r - d2) / len;
  hitT = s > back ? s - back : 0;
  hitU = t;
  return true;
}

const probe = { t: 0, zone: 'torso' as HitZone, bone: 0 };
const tmp = new Vector3();

function testFoe(f: Foe, fat: number): boolean {
  const reach = (f.type === 'boss' ? 1.5 : 1.2) * Math.max(1, f.cfg.girth * 0.85) + fat;
  // Cheap out: distance from the chest to the segment.
  const cx = f.chest.x - ox, cy = f.chest.y - oy, cz = f.chest.z - oz;
  let s = (cx * dx + cy * dy + cz * dz) / len2;
  s = s < 0 ? 0 : s > 1 ? 1 : s;
  const mx = cx - dx * s, my = cy - dy * s, mz = cz - dz * s;
  if (mx * mx + my * my + mz * mz > reach * reach) return false;
  if (f.type === 'drone') {
    if (!capsule(f.pos.x, f.pos.y, f.pos.z, f.pos.x, f.pos.y, f.pos.z, f.cfg.radius + 0.03 + fat * 0.8)) return false;
    probe.t = hitT; probe.zone = 'torso'; probe.bone = 0;
    return true;
  }
  const { p } = f.pose, g = f.cfg.girth;
  // Someone knocked down is also a ragdoll in the physics world: a slightly thicker skin makes sure we are asked first.
  const pad = f.ragdoll ? 0.045 : 0;
  // The head is judged strictly, however fat the finger: a head shot should be earned.
  headCentre(f.pose, tmp);
  if (capsule(tmp.x, tmp.y, tmp.z, tmp.x, tmp.y, tmp.z, HEAD_R * (1 + (g - 1) * 0.4) + pad + fat * 0.3)) {
    probe.t = hitT; probe.zone = 'head'; probe.bone = HEAD_BONE;
    if (f.type !== 'boss' || !f.exposed) return true;
    // The open coolant pack beats everything else on the boss.
  }
  if (f.type === 'boss') {
    onBone(f.pose, PACK_BONE, 0, 0.03, -0.31, tmp);
    if (capsule(tmp.x, tmp.y, tmp.z, tmp.x, tmp.y, tmp.z, CFG.boss.packRadius + (f.exposed ? fat * 0.7 + 0.08 : 0))) {
      // Reported as a head shot while it is open: that is the critical-hit path every weapon already has.
      probe.t = hitT; probe.zone = f.exposed ? 'head' : 'torso'; probe.bone = PACK_BONE;
      return true;
    }
  }
  let best = 2, bone = 0;
  let zone: HitZone = 'torso';
  for (let k = 0; k < TORSO.length; k++) {
    const c = TORSO[k]!, a = c[0] * 3, b = c[1] * 3;
    if (capsule(p[a]!, p[a + 1]!, p[a + 2]!, p[b]!, p[b + 1]!, p[b + 2]!, c[2] * g + pad + fat * 0.75) && hitT < best) { best = hitT; bone = hitU < 0.45 ? c[3] : c[4]; }
  }
  // An arm in front of the chest does not turn a chest shot into a graze: limbs only count when the body was missed.
  if (best > 1) {
    zone = 'limb';
    for (let k = 0; k < LIMBS.length; k++) {
      const c = LIMBS[k]!, a = c[0] * 3, b = c[1] * 3;
      if (capsule(p[a]!, p[a + 1]!, p[a + 2]!, p[b]!, p[b + 1]!, p[b + 2]!, c[2] * g + pad + fat) && hitT < best) { best = hitT; bone = hitU < 0.6 ? c[3] : c[4]; }
    }
    if (best > 1) {
      // A finger just above the shoulder or beside the ear meant this person.
      headCentre(f.pose, tmp);
      if (fat < 0.06 || !capsule(p[0]!, p[1]!, p[2]!, tmp.x, tmp.y, tmp.z, 0.14 * g + fat)) return false;
      best = hitT; zone = 'torso'; bone = hitU < 0.4 ? 0 : 3;
    }
  }
  probe.t = best; probe.zone = zone; probe.bone = bone;
  return true;
}

/** First living body along from -> to. */
/** `skip`: a body the bullet has already gone through. */
export function hitFoes(foes: readonly Foe[], from: Vector3, to: Vector3, fat: number, out: ActorHit, skip = -1): boolean {
  ox = from.x; oy = from.y; oz = from.z;
  dx = to.x - ox; dy = to.y - oy; dz = to.z - oz;
  len2 = dx * dx + dy * dy + dz * dz;
  if (!(len2 > 1e-10)) return false;
  len = Math.sqrt(len2);
  let best = 2;
  for (let i = 0; i < foes.length; i++) {
    const f = foes[i]!;
    if (!f.present || !f.alive || f.id === skip || !testFoe(f, fat) || probe.t >= best) continue;
    best = probe.t;
    out.id = f.id;
    out.bone = probe.bone;
    out.zone = probe.zone;
  }
  if (best > 1) return false;
  out.dist = best * len;
  out.point.set(ox + dx * best, oy + dy * best, oz + dz * best);
  return true;
}
