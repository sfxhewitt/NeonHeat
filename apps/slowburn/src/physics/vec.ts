/** Quaternion and vector maths on flat arrays with offsets: no objects, no garbage. Quaternions are xyzw. */
export type Arr = Float64Array | Float32Array | number[];

/** Lengths without Math.hypot, which is slow and makes garbage. */
export const len2 = (x: number, y: number): number => Math.sqrt(x * x + y * y);
export const len3 = (x: number, y: number, z: number): number => Math.sqrt(x * x + y * y + z * z);

export const qset = (o: Arr, oi: number, x: number, y: number, z: number, w: number): void => {
  o[oi] = x;
  o[oi + 1] = y;
  o[oi + 2] = z;
  o[oi + 3] = w;
};
export const vset = (o: Arr, oi: number, x: number, y: number, z: number): void => {
  o[oi] = x;
  o[oi + 1] = y;
  o[oi + 2] = z;
};
/** o = a * b */
export const qmul = (o: Arr, oi: number, a: Arr, ai: number, b: Arr, bi: number): void => {
  const ax = a[ai]!, ay = a[ai + 1]!, az = a[ai + 2]!, aw = a[ai + 3]!;
  const bx = b[bi]!, by = b[bi + 1]!, bz = b[bi + 2]!, bw = b[bi + 3]!;
  o[oi] = aw * bx + ax * bw + ay * bz - az * by;
  o[oi + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oi + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[oi + 3] = aw * bw - ax * bx - ay * by - az * bz;
};
/** o = inverse(a) * b */
export const qinvmul = (o: Arr, oi: number, a: Arr, ai: number, b: Arr, bi: number): void => {
  const ax = -a[ai]!, ay = -a[ai + 1]!, az = -a[ai + 2]!, aw = a[ai + 3]!;
  const bx = b[bi]!, by = b[bi + 1]!, bz = b[bi + 2]!, bw = b[bi + 3]!;
  o[oi] = aw * bx + ax * bw + ay * bz - az * by;
  o[oi + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[oi + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[oi + 3] = aw * bw - ax * bx - ay * by - az * bz;
};
/** o = q * (x, y, z) */
export const qrot = (o: Arr, oi: number, q: Arr, qi: number, x: number, y: number, z: number): void => {
  const qx = q[qi]!, qy = q[qi + 1]!, qz = q[qi + 2]!, qw = q[qi + 3]!;
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  o[oi] = x + qw * tx + qy * tz - qz * ty;
  o[oi + 1] = y + qw * ty + qz * tx - qx * tz;
  o[oi + 2] = z + qw * tz + qx * ty - qy * tx;
};
/** o = inverse(q) * (x, y, z) */
export const qrotInv = (o: Arr, oi: number, q: Arr, qi: number, x: number, y: number, z: number): void => {
  const qx = -q[qi]!, qy = -q[qi + 1]!, qz = -q[qi + 2]!, qw = q[qi + 3]!;
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  o[oi] = x + qw * tx + qy * tz - qz * ty;
  o[oi + 1] = y + qw * ty + qz * tx - qx * tz;
  o[oi + 2] = z + qw * tz + qx * ty - qy * tx;
};
export const qnormalize = (q: Arr, i: number): void => {
  const l = Math.sqrt(q[i]! ** 2 + q[i + 1]! ** 2 + q[i + 2]! ** 2 + q[i + 3]! ** 2);
  if (l > 1e-9) {
    const s = 1 / l;
    q[i] = q[i]! * s;
    q[i + 1] = q[i + 1]! * s;
    q[i + 2] = q[i + 2]! * s;
    q[i + 3] = q[i + 3]! * s;
  } else qset(q, i, 0, 0, 0, 1);
};
/** Normalised lerp along the short way round: close enough to slerp for blending poses. */
export const qblend = (o: Arr, oi: number, a: Arr, ai: number, b: Arr, bi: number, t: number): void => {
  const d = a[ai]! * b[bi]! + a[ai + 1]! * b[bi + 1]! + a[ai + 2]! * b[bi + 2]! + a[ai + 3]! * b[bi + 3]!;
  const s = 1 - t, u = d < 0 ? -t : t;
  qset(o, oi, a[ai]! * s + b[bi]! * u, a[ai + 1]! * s + b[bi + 1]! * u, a[ai + 2]! * s + b[bi + 2]! * u, a[ai + 3]! * s + b[bi + 3]! * u);
  qnormalize(o, oi);
};
/** Rotation of `angle` radians about the unit axis (x, y, z). */
export const qaxis = (o: Arr, oi: number, x: number, y: number, z: number, angle: number): void => {
  const s = Math.sin(angle * 0.5);
  qset(o, oi, x * s, y * s, z * s, Math.cos(angle * 0.5));
};
/** Shortest rotation taking unit vector a to unit vector b. */
export const qfromTo = (o: Arr, oi: number, ax: number, ay: number, az: number, bx: number, by: number, bz: number): void => {
  const w = 1 + ax * bx + ay * by + az * bz;
  if (w < 1e-5) {
    // Opposite: any perpendicular axis will do.
    const px = Math.abs(ax) < 0.7 ? 0 : -az, py = Math.abs(ax) < 0.7 ? az : 0, pz = Math.abs(ax) < 0.7 ? -ay : ax;
    const l = len3(px, py, pz) || 1;
    qset(o, oi, px / l, py / l, pz / l, 0);
    return;
  }
  qset(o, oi, ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx, w);
  qnormalize(o, oi);
};
/** Quaternion whose rotation matrix has these columns (a right-handed orthonormal frame). */
export const qfromAxes = (o: Arr, oi: number, xx: number, xy: number, xz: number, yx: number, yy: number, yz: number, zx: number, zy: number, zz: number): void => {
  const t = xx + yy + zz;
  if (t > 0) {
    const s = Math.sqrt(t + 1) * 2;
    qset(o, oi, (yz - zy) / s, (zx - xz) / s, (xy - yx) / s, s / 4);
  } else if (xx > yy && xx > zz) {
    const s = Math.sqrt(1 + xx - yy - zz) * 2;
    qset(o, oi, s / 4, (yx + xy) / s, (zx + xz) / s, (yz - zy) / s);
  } else if (yy > zz) {
    const s = Math.sqrt(1 + yy - xx - zz) * 2;
    qset(o, oi, (yx + xy) / s, s / 4, (zy + yz) / s, (zx - xz) / s);
  } else {
    const s = Math.sqrt(1 + zz - xx - yy) * 2;
    qset(o, oi, (zx + xz) / s, (zy + yz) / s, s / 4, (xy - yx) / s);
  }
  qnormalize(o, oi);
};
export const smoothstep = (a: number, b: number, v: number): number => {
  const t = v <= a ? 0 : v >= b ? 1 : (v - a) / (b - a);
  return t * t * (3 - 2 * t);
};
export const RAD = Math.PI / 180;
