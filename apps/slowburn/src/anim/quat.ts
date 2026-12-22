/**
 * Quaternion (xyzw) and vector helpers over typed arrays: `(array, offset)` in, `(array, offset)` out, no allocation.
 * Outputs may alias inputs. Rotation of a child in the world = parent * local.
 */
export type F32 = Float32Array;

/** o = a * b */
export function qMul(o: F32, oi: number, a: F32, ai: number, b: F32, bi: number): void {
  const ax = a[ai]!, ay = a[ai + 1]!, az = a[ai + 2]!, aw = a[ai + 3]!, bx = b[bi]!, by = b[bi + 1]!, bz = b[bi + 2]!, bw = b[bi + 3]!;
  o[oi] = aw * bx + ax * bw + ay * bz - az * by;
  o[oi + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oi + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[oi + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
/** o = inverse(a) * b */
export function qMulInvA(o: F32, oi: number, a: F32, ai: number, b: F32, bi: number): void {
  const ax = -a[ai]!, ay = -a[ai + 1]!, az = -a[ai + 2]!, aw = a[ai + 3]!, bx = b[bi]!, by = b[bi + 1]!, bz = b[bi + 2]!, bw = b[bi + 3]!;
  o[oi] = aw * bx + ax * bw + ay * bz - az * by;
  o[oi + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oi + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[oi + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
/** o = a * inverse(b) */
export function qMulInvB(o: F32, oi: number, a: F32, ai: number, b: F32, bi: number): void {
  const ax = a[ai]!, ay = a[ai + 1]!, az = a[ai + 2]!, aw = a[ai + 3]!, bx = -b[bi]!, by = -b[bi + 1]!, bz = -b[bi + 2]!, bw = b[bi + 3]!;
  o[oi] = aw * bx + ax * bw + ay * bz - az * by;
  o[oi + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oi + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[oi + 3] = aw * bw - ax * bx - ay * by - az * bz;
}
export function qCopy(o: F32, oi: number, a: F32, ai: number): void {
  o[oi] = a[ai]!; o[oi + 1] = a[ai + 1]!; o[oi + 2] = a[ai + 2]!; o[oi + 3] = a[ai + 3]!;
}
export function qIdent(o: F32, oi: number): void {
  o[oi] = 0; o[oi + 1] = 0; o[oi + 2] = 0; o[oi + 3] = 1;
}
export function qNorm(o: F32, i: number): void {
  const x = o[i]!, y = o[i + 1]!, z = o[i + 2]!, w = o[i + 3]!;
  const l = x * x + y * y + z * z + w * w;
  if (!(l > 1e-12)) { qIdent(o, i); return; }
  const k = 1 / Math.sqrt(l);
  o[i] = x * k; o[i + 1] = y * k; o[i + 2] = z * k; o[i + 3] = w * k;
}
/** Rotation about +Y. */
export function qYaw(o: F32, oi: number, a: number): void {
  o[oi] = 0; o[oi + 1] = Math.sin(a / 2); o[oi + 2] = 0; o[oi + 3] = Math.cos(a / 2);
}
/** Rotation about a unit axis. */
export function qAxis(o: F32, oi: number, x: number, y: number, z: number, a: number): void {
  const s = Math.sin(a / 2);
  o[oi] = x * s; o[oi + 1] = y * s; o[oi + 2] = z * s; o[oi + 3] = Math.cos(a / 2);
}
/** Rotation vector (axis times angle) to quaternion. */
export function qExp(o: F32, oi: number, x: number, y: number, z: number): void {
  const a = Math.sqrt(x * x + y * y + z * z);
  const s = a > 1e-6 ? Math.sin(a / 2) / a : 0.5;
  o[oi] = x * s; o[oi + 1] = y * s; o[oi + 2] = z * s; o[oi + 3] = Math.cos(a / 2);
}
/** Quaternion to the shortest rotation vector. */
export function qLog(o: F32, oi: number, q: F32, qi: number): void {
  let x = q[qi]!, y = q[qi + 1]!, z = q[qi + 2]!, w = q[qi + 3]!;
  if (w < 0) { x = -x; y = -y; z = -z; w = -w; }
  const s = Math.sqrt(x * x + y * y + z * z);
  const k = s > 1e-6 ? (2 * Math.atan2(s, w)) / s : 2;
  o[oi] = x * k; o[oi + 1] = y * k; o[oi + 2] = z * k;
}
/** Normalised lerp along the shorter way: good for blends, cheap. */
export function qNlerp(o: F32, oi: number, a: F32, ai: number, b: F32, bi: number, t: number): void {
  const d = a[ai]! * b[bi]! + a[ai + 1]! * b[bi + 1]! + a[ai + 2]! * b[bi + 2]! + a[ai + 3]! * b[bi + 3]!;
  const u = 1 - t, v = d < 0 ? -t : t;
  o[oi] = a[ai]! * u + b[bi]! * v; o[oi + 1] = a[ai + 1]! * u + b[bi + 1]! * v; o[oi + 2] = a[ai + 2]! * u + b[bi + 2]! * v; o[oi + 3] = a[ai + 3]! * u + b[bi + 3]! * v;
  qNorm(o, oi);
}
export function qSlerp(o: F32, oi: number, a: F32, ai: number, b: F32, bi: number, t: number): void {
  let d = a[ai]! * b[bi]! + a[ai + 1]! * b[bi + 1]! + a[ai + 2]! * b[bi + 2]! + a[ai + 3]! * b[bi + 3]!;
  const sg = d < 0 ? -1 : 1;
  d *= sg;
  if (d > 0.9995) { qNlerp(o, oi, a, ai, b, bi, t); return; }
  const th = Math.acos(d), s = 1 / Math.sin(th), u = Math.sin((1 - t) * th) * s, v = Math.sin(t * th) * s * sg;
  o[oi] = a[ai]! * u + b[bi]! * v; o[oi + 1] = a[ai + 1]! * u + b[bi + 1]! * v; o[oi + 2] = a[ai + 2]! * u + b[bi + 2]! * v; o[oi + 3] = a[ai + 3]! * u + b[bi + 3]! * v;
  qNorm(o, oi);
}
/** The same rotation, `t` times as far (shortest way). */
export function qPow(o: F32, oi: number, q: F32, qi: number, t: number): void {
  let x = q[qi]!, y = q[qi + 1]!, z = q[qi + 2]!, w = q[qi + 3]!;
  if (w < 0) { x = -x; y = -y; z = -z; w = -w; }
  const s = Math.sqrt(x * x + y * y + z * z);
  if (s < 1e-6) { o[oi] = x * t; o[oi + 1] = y * t; o[oi + 2] = z * t; o[oi + 3] = 1; return; }
  const h = Math.atan2(s, w) * t, k = Math.sin(h) / s;
  o[oi] = x * k; o[oi + 1] = y * k; o[oi + 2] = z * k; o[oi + 3] = Math.cos(h);
}
/** o = q * (x, y, z) */
export function qRot(o: F32, oi: number, q: F32, qi: number, x: number, y: number, z: number): void {
  const a = q[qi]!, b = q[qi + 1]!, c = q[qi + 2]!, w = q[qi + 3]!;
  const tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x);
  o[oi] = x + w * tx + b * tz - c * ty; o[oi + 1] = y + w * ty + c * tx - a * tz; o[oi + 2] = z + w * tz + a * ty - b * tx;
}
/** o = inverse(q) * (x, y, z) */
export function qRotInv(o: F32, oi: number, q: F32, qi: number, x: number, y: number, z: number): void {
  const a = -q[qi]!, b = -q[qi + 1]!, c = -q[qi + 2]!, w = q[qi + 3]!;
  const tx = 2 * (b * z - c * y), ty = 2 * (c * x - a * z), tz = 2 * (a * y - b * x);
  o[oi] = x + w * tx + b * tz - c * ty; o[oi + 1] = y + w * ty + c * tx - a * tz; o[oi + 2] = z + w * tz + a * ty - b * tx;
}
/** Smallest rotation taking unit vector a to unit vector b. */
export function qArc(o: F32, oi: number, ax: number, ay: number, az: number, bx: number, by: number, bz: number): void {
  const w = 1 + ax * bx + ay * by + az * bz;
  if (w < 1e-5) {
    // Opposite: any perpendicular axis will do; keep it steady.
    if (Math.abs(ax) < 0.8) { const l = 1 / Math.sqrt(ay * ay + az * az); o[oi] = 0; o[oi + 1] = az * l; o[oi + 2] = -ay * l; } else { const l = 1 / Math.sqrt(ax * ax + az * az); o[oi] = -az * l; o[oi + 1] = 0; o[oi + 2] = ax * l; }
    o[oi + 3] = 0;
    return;
  }
  o[oi] = ay * bz - az * by; o[oi + 1] = az * bx - ax * bz; o[oi + 2] = ax * by - ay * bx; o[oi + 3] = w;
  qNorm(o, oi);
}
/**
 * Orientation whose X axis is `d` and whose Y axis is `n` made square to it (both need not be unit; `n` must not be
 * parallel to `d`). Used in pairs, rest and posed, to turn bone directions into rotations.
 */
export function qFrame(o: F32, oi: number, dx: number, dy: number, dz: number, nx: number, ny: number, nz: number): void {
  let l = 1 / Math.sqrt(dx * dx + dy * dy + dz * dz + 1e-20);
  dx *= l; dy *= l; dz *= l;
  let zx = dy * nz - dz * ny, zy = dz * nx - dx * nz, zz = dx * ny - dy * nx;
  l = zx * zx + zy * zy + zz * zz;
  if (l < 1e-12) { if (Math.abs(dy) < 0.9) { zx = -dz; zy = 0; zz = dx; } else { zx = 0; zy = dz; zz = -dy; } l = zx * zx + zy * zy + zz * zz; }
  l = 1 / Math.sqrt(l);
  zx *= l; zy *= l; zz *= l;
  const yx = zy * dz - zz * dy, yy = zz * dx - zx * dz, yz = zx * dy - zy * dx;
  // Matrix columns (d, y, z) to quaternion.
  const t = dx + yy + zz;
  if (t > 0) {
    const s = 0.5 / Math.sqrt(t + 1);
    o[oi] = (yz - zy) * s; o[oi + 1] = (zx - dz) * s; o[oi + 2] = (dy - yx) * s; o[oi + 3] = 0.25 / s;
  } else if (dx > yy && dx > zz) {
    const s = 2 * Math.sqrt(1 + dx - yy - zz);
    o[oi] = 0.25 * s; o[oi + 1] = (yx + dy) / s; o[oi + 2] = (zx + dz) / s; o[oi + 3] = (yz - zy) / s;
  } else if (yy > zz) {
    const s = 2 * Math.sqrt(1 + yy - dx - zz);
    o[oi] = (yx + dy) / s; o[oi + 1] = 0.25 * s; o[oi + 2] = (zy + yz) / s; o[oi + 3] = (zx - dz) / s;
  } else {
    const s = 2 * Math.sqrt(1 + zz - dx - yy);
    o[oi] = (zx + dz) / s; o[oi + 1] = (zy + yz) / s; o[oi + 2] = 0.25 * s; o[oi + 3] = (dy - yx) / s;
  }
  qNorm(o, oi);
}
/** Orientation whose Z axis is exactly the unit vector f and whose Y axis leans towards u. */
export function qLook(o: F32, oi: number, fx: number, fy: number, fz: number, ux: number, uy: number, uz: number): void {
  let x = uy * fz - uz * fy, y = uz * fx - ux * fz, z = ux * fy - uy * fx;
  if (x * x + y * y + z * z < 1e-8) { x = fz; y = 0; z = -fx; if (x * x + z * z < 1e-8) x = 1; }
  qFrame(o, oi, x, y, z, fy * z - fz * y, fz * x - fx * z, fx * y - fy * x);
}
/** Rotation about X, then Y, then Z axes of the parent (degrees): readable poses in JSON. q = Rz * Ry * Rx. */
export function qEuler(o: F32, oi: number, xd: number, yd: number, zd: number): void {
  const k = Math.PI / 360;
  const sx = Math.sin(xd * k), cx = Math.cos(xd * k), sy = Math.sin(yd * k), cy = Math.cos(yd * k), sz = Math.sin(zd * k), cz = Math.cos(zd * k);
  o[oi] = sx * cy * cz - cx * sy * sz; o[oi + 1] = cx * sy * cz + sx * cy * sz; o[oi + 2] = cx * cy * sz - sx * sy * cz; o[oi + 3] = cx * cy * cz + sx * sy * sz;
}

/** One damped spring on a scalar: exact step, so any dt is stable. `damp` 1 = critical, below 1 rings. */
export class Spring {
  x = 0;
  v = 0;
  step(target: number, omega: number, damp: number, dt: number): number {
    if (dt <= 0) return this.x;
    const y = this.x - target;
    if (damp >= 0.999) {
      const e = Math.exp(-omega * dt), b = this.v + omega * y;
      this.x = target + (y + b * dt) * e;
      this.v = (this.v - omega * b * dt) * e;
    } else {
      const zw = damp * omega, wd = omega * Math.sqrt(1 - damp * damp), e = Math.exp(-zw * dt), c = Math.cos(wd * dt), s = Math.sin(wd * dt);
      const b = (this.v + zw * y) / wd;
      this.x = target + e * (y * c + b * s);
      this.v = e * (this.v * c - (zw * b + wd * y) * s);
    }
    return this.x;
  }
  /** Add speed so that a critically damped spring from rest peaks at `peak`. */
  kick(peak: number, omega: number): void {
    this.v += peak * omega * Math.E;
  }
  set(x: number): void {
    this.x = x;
    this.v = 0;
  }
}
/** Critically damped spring step on element i of (x, v) arrays. */
export function springStep(x: F32, v: F32, i: number, target: number, omega: number, dt: number): void {
  const y = x[i]! - target, e = Math.exp(-omega * dt), b = v[i]! + omega * y;
  x[i] = target + (y + b * dt) * e;
  v[i] = (v[i]! - omega * b * dt) * e;
}
