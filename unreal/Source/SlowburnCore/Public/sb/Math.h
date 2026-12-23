#pragma once
// Small helpers shared by the whole core. Space: metres, +Y up, right-handed; a body at yaw 0 faces +Z and its left is
// +X, so forward(yaw) = (sin yaw, 0, cos yaw). Angles in radians unless a name says otherwise.

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

#include "sb/Api.h"

namespace sb {

/// Scalars are double and stored vectors are float, exactly as in the browser game (JavaScript numbers, Float32Array).
/// That is not for looks: clocks add up 1/60 s thousands of times and plans change on comparisons such as "more than
/// 0.05 s since the last step", which land on a different frame when the sum is kept in float.
using Real = double;

constexpr Real kPi = 3.14159265358979323846;
constexpr Real kTau = 2.0 * kPi;
constexpr Real kE = 2.71828182845904523536;
/// Multiply degrees by this.
constexpr Real kDegree = kPi / 180.0;

inline Real clamp(Real v, Real lo, Real hi) { return v < lo ? lo : v > hi ? hi : v; }
inline Real clamp01(Real v) { return v < 0.0 ? 0.0 : v > 1.0 ? 1.0 : v; }
inline Real lerp(Real a, Real b, Real t) { return a + (b - a) * t; }
inline Real invLerp(Real a, Real b, Real v) { return clamp01((v - a) / (b - a)); }
inline Real signOf(Real v) { return v > 0.0 ? 1.0 : v < 0.0 ? -1.0 : 0.0; }
/// Smoothstep on 0..1.
inline Real smooth(Real t) {
  const Real x = clamp01(t);
  return x * x * (3.0 - 2.0 * x);
}
/// Frame-rate independent exponential approach: rate is "per second".
inline Real damp(Real a, Real b, Real rate, Real dt) { return b + (a - b) * std::exp(-rate * dt); }
/// Shortest signed angle from a to b.
inline Real angleDelta(Real a, Real b) {
  Real d = b - a;
  if (std::fabs(d) >= kTau) d = std::fmod(d, kTau);  // fmod is slow and rarely needed
  if (d > kPi) d -= kTau;
  if (d < -kPi) d += kTau;
  return d;
}
inline Real dampAngle(Real a, Real b, Real rate, Real dt) { return a + angleDelta(a, b) * (1.0 - std::exp(-rate * dt)); }

/// Neither infinite nor NaN. By bits: engines like to compile with "fast" maths, where std::isfinite may be assumed true.
inline bool isFinite(Real v) {
  std::uint64_t bits = 0;
  std::memcpy(&bits, &v, sizeof(bits));
  return (bits & 0x7ff0000000000000ull) != 0x7ff0000000000000ull;
}

/// Vector of doubles: what sums and differences are worked out in, and what callers hand in as world positions.
struct Vec3d {
  Real x = 0.0, y = 0.0, z = 0.0;
};
/// Stored vector. Converts to and from Vec3d, so an expression is rounded once, when it is put away.
struct Vec3 {
  float x = 0.0f, y = 0.0f, z = 0.0f;
  Vec3() = default;
  Vec3(Real vx, Real vy, Real vz) : x(static_cast<float>(vx)), y(static_cast<float>(vy)), z(static_cast<float>(vz)) {}
  Vec3(const Vec3d& v) : Vec3(v.x, v.y, v.z) {}
  operator Vec3d() const { return Vec3d{x, y, z}; }
};

inline Vec3d operator+(const Vec3d& a, const Vec3d& b) { return Vec3d{a.x + b.x, a.y + b.y, a.z + b.z}; }
inline Vec3d operator-(const Vec3d& a, const Vec3d& b) { return Vec3d{a.x - b.x, a.y - b.y, a.z - b.z}; }
inline Vec3d operator*(const Vec3d& a, Real k) { return Vec3d{a.x * k, a.y * k, a.z * k}; }
inline Real dot(const Vec3d& a, const Vec3d& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline Vec3d cross(const Vec3d& a, const Vec3d& b) {
  return Vec3d{a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
inline Real length(const Vec3d& a) { return std::sqrt(dot(a, a)); }
inline Vec3d lerp(const Vec3d& a, const Vec3d& b, Real t) { return Vec3d{lerp(a.x, b.x, t), lerp(a.y, b.y, t), lerp(a.z, b.z, t)}; }
inline bool isFinite(const Vec3d& a) { return isFinite(a.x) && isFinite(a.y) && isFinite(a.z); }
/// Length over the ground.
inline Real flat(Real x, Real z) { return std::sqrt(x * x + z * z); }

/// Seeded random numbers (mulberry32): the same stream as the browser game's Rng for the same seed.
class Rng {
 public:
  explicit Rng(std::uint32_t seed = 1) : state_(seed) {}
  /// 0 up to, never including, 1.
  Real next() {
    state_ += 0x6d2b79f5u;
    std::uint32_t t = state_;
    t = (t ^ (t >> 15)) * (t | 1u);
    t ^= t + (t ^ (t >> 7)) * (t | 61u);
    return static_cast<Real>(t ^ (t >> 14)) / 4294967296.0;
  }
  Real range(Real a, Real b) { return a + (b - a) * next(); }
  /// Whole number 0..n-1.
  int below(int n) { return static_cast<int>(std::floor(next() * n)); }
  Real sign() { return next() < 0.5 ? -1.0 : 1.0; }

 private:
  std::uint32_t state_;
};

/// One damped spring on a number: the exact solution for a step, so any dt is stable.
struct Spring {
  Real x = 0.0;
  Real v = 0.0;
  /// `damping` 1 = critical, below 1 rings.
  Real step(Real target, Real omega, Real damping, Real dt) {
    if (dt <= 0.0) return x;
    const Real y = x - target;
    if (damping >= 0.999) {
      const Real e = std::exp(-omega * dt), b = v + omega * y;
      x = target + (y + b * dt) * e;
      v = (v - omega * b * dt) * e;
    } else {
      const Real zw = damping * omega, wd = omega * std::sqrt(1.0 - damping * damping);
      const Real e = std::exp(-zw * dt), c = std::cos(wd * dt), s = std::sin(wd * dt);
      const Real b = (v + zw * y) / wd;
      x = target + e * (y * c + b * s);
      v = e * (v * c - (zw * b + wd * y) * s);
    }
    return x;
  }
  /// Add speed so that a critically damped spring from rest peaks at `peak`.
  void kick(Real peak, Real omega) { v += peak * omega * kE; }
  void set(Real to) {
    x = to;
    v = 0.0;
  }
};

/// Critically damped step on stored values; `decay` = exp(-omega * dt), shared by neighbours with the same rate.
inline void springStep(float& x, float& v, Real target, Real omega, Real dt, Real decay) {
  const Real y = x - target, b = v + omega * y;
  x = static_cast<float>(target + (y + b * dt) * decay);
  v = static_cast<float>((v - omega * b * dt) * decay);
}
inline void springStep(float& x, float& v, Real target, Real omega, Real dt) { springStep(x, v, target, omega, dt, std::exp(-omega * dt)); }
/// The same for a gap that closes to nothing.
inline void springHome(Vec3& x, Vec3& v, Real omega, Real dt, Real decay) {
  springStep(x.x, v.x, 0.0, omega, dt, decay);
  springStep(x.y, v.y, 0.0, omega, dt, decay);
  springStep(x.z, v.z, 0.0, omega, dt, decay);
}

}  // namespace sb
