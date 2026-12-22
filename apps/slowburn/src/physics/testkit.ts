/** Small helpers for tests and labs that live outside the app (and so cannot import three themselves). */
import { Quaternion, Vector3 } from 'three';
import type { Ragdoll } from '../core/contracts';
import type { RagdollImpl } from './ragdoll';
import { PARTS } from './skeleton';
import { len2 } from './vec';

export const vec3 = (x = 0, y = 0, z = 0): Vector3 => new Vector3(x, y, z);
export const quat = (x = 0, y = 0, z = 0, w = 1): Quaternion => new Quaternion(x, y, z, w);

/** How far the worst joint is past its limit right now (radians), and which one. */
export function jointLimits(r: Ragdoll): { over: number; part: string } {
  const d = r as RagdollImpl, a = [0, 0, 0];
  let over = 0, part = '';
  for (let i = 1; i < PARTS.length; i++) {
    const j = PARTS[i]!.joint!;
    d.jointAngles(i, a);
    const twist = Math.max(0, j.twistMin - a[0]!, a[0]! - j.twistMax);
    const e = len2(a[1]! / j.plane, a[2]! / j.normal), swing = e > 1 ? len2(a[1]!, a[2]!) * (1 - 1 / e) : 0;
    const worst = Math.max(twist, swing);
    if (worst > over) {
      over = worst;
      part = PARTS[i]!.name;
    }
  }
  return { over, part };
}
