#pragma once
// Rotations as quaternions (x, y, z, w). World rotation of a child = parent * local. Every function works in double and
// rounds its result to float once.

#include "sb/Math.h"

namespace sb {

struct Quat {
  float x = 0.0f, y = 0.0f, z = 0.0f, w = 1.0f;
};

inline Quat makeQuat(Real x, Real y, Real z, Real w) {
  return Quat{static_cast<float>(x), static_cast<float>(y), static_cast<float>(z), static_cast<float>(w)};
}
inline Real dot(const Quat& a, const Quat& b) {
  return static_cast<Real>(a.x) * b.x + static_cast<Real>(a.y) * b.y + static_cast<Real>(a.z) * b.z + static_cast<Real>(a.w) * b.w;
}
inline Quat conjugate(const Quat& q) { return Quat{-q.x, -q.y, -q.z, q.w}; }

/// a * b: b first, then a.
inline Quat operator*(const Quat& a, const Quat& b) {
  const Real ax = a.x, ay = a.y, az = a.z, aw = a.w, bx = b.x, by = b.y, bz = b.z, bw = b.w;
  return makeQuat(aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                  aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz);
}
/// inverse(a) * b: what b is, seen from a.
inline Quat relativeTo(const Quat& a, const Quat& b) { return conjugate(a) * b; }
/// a * inverse(b): the turn that takes b to a.
inline Quat turnFrom(const Quat& b, const Quat& a) { return a * conjugate(b); }

inline Quat normalised(const Quat& q) {
  const Real l = dot(q, q);
  if (!(l > 1e-12)) return Quat{};
  const Real k = 1.0 / std::sqrt(l);
  return makeQuat(q.x * k, q.y * k, q.z * k, q.w * k);
}
/// About +Y.
inline Quat yawTurn(Real a) { return makeQuat(0.0, std::sin(a / 2.0), 0.0, std::cos(a / 2.0)); }
/// Rotation vector (axis times angle) to quaternion.
inline Quat fromTurn(Real x, Real y, Real z) {
  const Real a = std::sqrt(x * x + y * y + z * z);
  const Real s = a > 1e-6 ? std::sin(a / 2.0) / a : 0.5;
  return makeQuat(x * s, y * s, z * s, std::cos(a / 2.0));
}
inline Quat fromTurn(const Vec3d& v) { return fromTurn(v.x, v.y, v.z); }
/// Quaternion to the shortest rotation vector.
inline Vec3 toTurn(const Quat& q) {
  const Real sg = q.w < 0.0f ? -1.0 : 1.0, x = q.x * sg, y = q.y * sg, z = q.z * sg, w = q.w * sg;
  const Real s = std::sqrt(x * x + y * y + z * z);
  const Real k = s > 1e-6 ? 2.0 * std::atan2(s, w) / s : 2.0;
  return Vec3(x * k, y * k, z * k);
}
/// Normalised lerp along the shorter way: good for blends, cheap.
inline Quat nlerp(const Quat& a, const Quat& b, Real t) {
  const Real u = 1.0 - t, v = dot(a, b) < 0.0 ? -t : t;
  return normalised(makeQuat(a.x * u + b.x * v, a.y * u + b.y * v, a.z * u + b.z * v, a.w * u + b.w * v));
}
inline Quat slerp(const Quat& a, const Quat& b, Real t) {
  Real d = dot(a, b);
  const Real sg = d < 0.0 ? -1.0 : 1.0;
  d *= sg;
  if (d > 0.9995) return nlerp(a, b, t);
  const Real th = std::acos(d), s = 1.0 / std::sin(th), u = std::sin((1.0 - t) * th) * s, v = std::sin(t * th) * s * sg;
  return normalised(makeQuat(a.x * u + b.x * v, a.y * u + b.y * v, a.z * u + b.z * v, a.w * u + b.w * v));
}
/// The same rotation, `t` times as far (shortest way).
inline Quat power(const Quat& q, Real t) {
  const Real sg = q.w < 0.0f ? -1.0 : 1.0, x = q.x * sg, y = q.y * sg, z = q.z * sg, w = q.w * sg;
  const Real s = std::sqrt(x * x + y * y + z * z);
  if (s < 1e-6) return makeQuat(x * t, y * t, z * t, 1.0);
  const Real h = std::atan2(s, w) * t, k = std::sin(h) / s;
  return makeQuat(x * k, y * k, z * k, std::cos(h));
}
/// Angle between two rotations, 0..pi.
inline Real angleBetween(const Quat& a, const Quat& b) { return 2.0 * std::acos(std::min(1.0, std::fabs(dot(a, b)))); }

/// q * v
inline Vec3 rotate(const Quat& q, const Vec3d& v) {
  const Real a = q.x, b = q.y, c = q.z, w = q.w;
  const Real tx = 2.0 * (b * v.z - c * v.y), ty = 2.0 * (c * v.x - a * v.z), tz = 2.0 * (a * v.y - b * v.x);
  return Vec3(v.x + w * tx + b * tz - c * ty, v.y + w * ty + c * tx - a * tz, v.z + w * tz + a * ty - b * tx);
}
/// inverse(q) * v
inline Vec3 unrotate(const Quat& q, const Vec3d& v) { return rotate(conjugate(q), v); }

/// Smallest rotation taking unit vector a to unit vector b.
inline Quat arcTurn(const Vec3d& a, const Vec3d& b) {
  const Real w = 1.0 + dot(a, b);
  if (w < 1e-5) {
    // Opposite: any perpendicular axis will do; keep it steady.
    if (std::fabs(a.x) < 0.8) {
      const Real l = 1.0 / std::sqrt(a.y * a.y + a.z * a.z);
      return makeQuat(0.0, a.z * l, -a.y * l, 0.0);
    }
    const Real l = 1.0 / std::sqrt(a.x * a.x + a.z * a.z);
    return makeQuat(-a.z * l, 0.0, a.x * l, 0.0);
  }
  const Vec3d c = cross(a, b);
  return normalised(makeQuat(c.x, c.y, c.z, w));
}

/// Orientation whose X axis is `d` and whose Y axis is `n` made square to it (neither need be unit). Used in pairs, rest
/// and posed, to turn bone directions into rotations.
inline Quat frameTurn(Vec3d d, const Vec3d& n) {
  d = d * (1.0 / std::sqrt(dot(d, d) + 1e-20));
  Vec3d z = cross(d, n);
  Real l = dot(z, z);
  if (l < 1e-12) {
    z = std::fabs(d.y) < 0.9 ? Vec3d{-d.z, 0.0, d.x} : Vec3d{0.0, d.z, -d.y};
    l = dot(z, z);
  }
  z = z * (1.0 / std::sqrt(l));
  const Vec3d y = cross(z, d);
  // Matrix columns (d, y, z) to quaternion.
  const Real t = d.x + y.y + z.z;
  Quat q;
  if (t > 0.0) {
    const Real s = 0.5 / std::sqrt(t + 1.0);
    q = makeQuat((y.z - z.y) * s, (z.x - d.z) * s, (d.y - y.x) * s, 0.25 / s);
  } else if (d.x > y.y && d.x > z.z) {
    const Real s = 2.0 * std::sqrt(1.0 + d.x - y.y - z.z);
    q = makeQuat(0.25 * s, (y.x + d.y) / s, (z.x + d.z) / s, (y.z - z.y) / s);
  } else if (y.y > z.z) {
    const Real s = 2.0 * std::sqrt(1.0 + y.y - d.x - z.z);
    q = makeQuat((y.x + d.y) / s, 0.25 * s, (z.y + y.z) / s, (z.x - d.z) / s);
  } else {
    const Real s = 2.0 * std::sqrt(1.0 + z.z - d.x - y.y);
    q = makeQuat((z.x + d.z) / s, (z.y + y.z) / s, 0.25 * s, (d.y - y.x) / s);
  }
  return normalised(q);
}
/// Orientation whose Z axis is exactly the unit vector f and whose Y axis leans towards u.
inline Quat lookTurn(const Vec3d& f, const Vec3d& u) {
  Vec3d x = cross(u, f);
  if (dot(x, x) < 1e-8) {
    x = Vec3d{f.z, 0.0, -f.x};
    if (x.x * x.x + x.z * x.z < 1e-8) x.x = 1.0;
  }
  return frameTurn(x, cross(f, x));
}
/// Rotation about the parent's X, then Y, then Z axis, in degrees: readable poses in JSON.
inline Quat eulerTurn(Real xDeg, Real yDeg, Real zDeg) {
  const Real k = kPi / 360.0;
  const Real sx = std::sin(xDeg * k), cx = std::cos(xDeg * k), sy = std::sin(yDeg * k), cy = std::cos(yDeg * k);
  const Real sz = std::sin(zDeg * k), cz = std::cos(zDeg * k);
  return makeQuat(sx * cy * cz - cx * sy * sz, cx * sy * cz + sx * cy * sz, cx * cy * sz - sx * sy * cz, cx * cy * cz + sx * sy * sz);
}

}  // namespace sb
