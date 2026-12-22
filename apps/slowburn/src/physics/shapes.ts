/** Shape builders. Every function returns a shape holding one reference for the caller: Release() it once a body has it. */
import type { Jolt, World } from './jolt';

const keep = <T extends Jolt.Shape>(s: T): T => {
  s.AddRef();
  return s;
};

export function boxShape(w: World, hx: number, hy: number, hz: number, round = 0.05): Jolt.Shape {
  w.v.Set(hx, hy, hz);
  return keep(new w.j.BoxShape(w.v, Math.min(round, Math.min(hx, hy, hz) * 0.9)));
}
export const sphereShape = (w: World, r: number): Jolt.Shape => keep(new w.j.SphereShape(r));
export function cylinderShape(w: World, r: number, halfHeight: number, round = 0.05): Jolt.Shape {
  return keep(new w.j.CylinderShape(halfHeight, r, Math.min(round, r * 0.5, halfHeight * 0.5)));
}

/** Upright capsule moved to (x, y, z) and turned by the quaternion (qx..qw). */
export function capsuleShape(w: World, halfCyl: number, r: number, x: number, y: number, z: number, qx = 0, qy = 0, qz = 0, qw = 1): Jolt.Shape {
  const { j } = w;
  const cs = new j.CapsuleShapeSettings(Math.max(0.005, halfCyl), r);
  w.v.Set(x, y, z);
  w.q.Set(qx, qy, qz, qw);
  const s = new j.RotatedTranslatedShapeSettings(w.v, w.q, cs);
  const shape = keep(s.Create().Get());
  j.destroy(s); // releases the capsule settings with it
  return shape;
}

/** Convex hull of flat xyz points; null when they are degenerate. */
export function hullShape(w: World, points: readonly number[]): Jolt.Shape | null {
  const { j } = w;
  const s = new j.ConvexHullShapeSettings();
  for (let i = 0; i + 2 < points.length; i += 3) {
    w.v.Set(points[i]!, points[i + 1]!, points[i + 2]!);
    s.mPoints.push_back(w.v);
  }
  s.mMaxConvexRadius = 0.02;
  const res = s.Create();
  const shape = res.IsValid() ? keep(res.Get()) : null;
  res.Clear();
  j.destroy(s);
  return shape;
}
