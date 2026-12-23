#include "anim/Shapes.h"

namespace sb {

namespace {
/// Left and right legs change places for a dive to the right.
std::size_t mirrored(std::size_t c) { return c >= kLegR ? c - 5 : c >= kLegL ? c + 5 : c; }

/// Smooth (Catmull-Rom) through the keys: this is watched at a sixth of the speed, corners would show.
Real curve(const std::vector<float>& times, const std::vector<Shape>& keys, std::size_t i, Real u, std::size_t c) {
  const Real a = keys[i][c], b = keys[i + 1][c], h = static_cast<Real>(times[i + 1]) - times[i];
  const Real ma = i > 0 ? (b - keys[i - 1][c]) / (static_cast<Real>(times[i + 1]) - times[i - 1]) * h : (b - a) * 0.6;
  const Real mb = i + 2 < times.size() ? (keys[i + 2][c] - a) / (static_cast<Real>(times[i + 2]) - times[i]) * h : (b - a) * 0.6;
  const Real u2 = u * u, u3 = u2 * u;
  return (2.0 * u3 - 3.0 * u2 + 1.0) * a + (u3 - 2.0 * u2 + u) * ma + (3.0 * u2 - 2.0 * u3) * b + (u3 - u2) * mb;
}
}  // namespace

Weights weigh(Real relative) {
  const Real c = std::cos(relative), s = std::sin(relative);
  return Weights{static_cast<float>(c > 0.0 ? c * c : 0.0), static_cast<float>(s > 0.0 ? s * s : 0.0),
                 static_cast<float>(s < 0.0 ? s * s : 0.0), static_cast<float>(c < 0.0 ? c * c : 0.0)};
}

Shape diveShape(const DiveTuning& tune, Real t, const Weights& w) {
  const std::vector<float>& times = tune.times;
  const Real at = clamp01(t);
  std::size_t i = 0;
  while (i + 2 < times.size() && at > times[i + 1]) ++i;
  const Real u = (at - times[i]) / (static_cast<Real>(times[i + 1]) - times[i]);
  Shape out;
  for (std::size_t c = 0; c < out.size(); ++c) {
    const Real flip = c == kTwist ? -1.0 : 1.0;
    Real v = 0.0;
    if (w[0] > 0.0f) v += w[0] * curve(times, tune.keys[kForward], i, u, c);
    if (w[1] > 0.0f) v += w[1] * curve(times, tune.keys[kSideways], i, u, c);
    if (w[2] > 0.0f) v += w[2] * flip * curve(times, tune.keys[kSideways], i, u, mirrored(c));
    if (w[3] > 0.0f) v += w[3] * curve(times, tune.keys[kBackward], i, u, c);
    out[c] = static_cast<float>(v);
  }
  return out;
}

Shape landShape(const LandTuning& tune, Real since, const Weights& w) {
  const Real k = since / 0.11, hit = since < 0.0 ? 0.0 : k * std::exp(1.0 - k);
  const Shape &fwd = tune.shape[kForward], &side = tune.shape[kSideways], &back = tune.shape[kBackward];
  Shape out;
  for (std::size_t c = 0; c < out.size(); ++c) {
    const Real flip = c == kTwist ? -1.0 : 1.0;
    out[c] = static_cast<float>(static_cast<Real>(w[0]) * fwd[c] + static_cast<Real>(w[1]) * side[c] + w[2] * flip * side[mirrored(c)] + static_cast<Real>(w[3]) * back[c]);
  }
  for (int s = 0; s < 2; ++s) {
    const Real kick = w[0] * tune.kick[kForward][s] + w[1] * tune.kick[kSideways][s] + w[2] * tune.kick[kSideways][1 - s] + w[3] * tune.kick[kBackward][s];
    float& knee = out[static_cast<std::size_t>((s ? kLegR : kLegL) + kKnee)];
    knee = static_cast<float>(knee + kick * hit);
    if (knee < 4.0f) knee = 4.0f;  // a knee does not bend the other way
  }
  return out;
}

void legPose(const Shape& shape, Quat* local) {
  for (int s = 0; s < 2; ++s) {
    const float* a = &shape[static_cast<std::size_t>(s ? kLegR : kLegL)];
    Quat* leg = local + thigh(s);
    const Real sg = s ? -1.0 : 1.0;
    leg[0] = fromTurn(0.0, 0.0, a[kAbduct] * kDegree * sg) * fromTurn(-a[kFlex] * kDegree, 0.0, 0.0) * fromTurn(0.0, a[kTurn] * kDegree * sg, 0.0);
    leg[1] = fromTurn(a[kKnee] * kDegree, 0.0, 0.0);
    leg[2] = fromTurn(a[kAnkle] * kDegree, 0.0, 0.0);
    leg[3] = fromTurn(std::max(0.0, a[kAnkle] - 10.0) * kDegree * 0.35, 0.0, 0.0);
  }
}

Quat tipTurn(Real heading, Real degrees) {
  // Axis = up x direction = (cos heading, 0, -sin heading).
  const Real s = std::sin(degrees * kDegree / 2.0);
  return makeQuat(std::cos(heading) * s, 0.0, -std::sin(heading) * s, std::cos(degrees * kDegree / 2.0));
}

Real curveThrough(const std::vector<double>& times, const std::vector<double>& values, Real u) {
  std::size_t i = 0;
  while (i + 2 < times.size() && u > times[i + 1]) ++i;
  const Real a = values[i], b = values[i + 1], h = times[i + 1] - times[i], x = clamp01((u - times[i]) / h);
  const Real ma = i > 0 ? (b - values[i - 1]) / (times[i + 1] - times[i - 1]) * h : b - a;
  const Real mb = i + 2 < times.size() ? (values[i + 2] - a) / (times[i + 2] - times[i]) * h : 0.0;
  const Real x2 = x * x, x3 = x2 * x;
  return (2.0 * x3 - 3.0 * x2 + 1.0) * a + (x3 - 2.0 * x2 + x) * ma + (3.0 * x2 - 2.0 * x3) * b + (x3 - x2) * mb;
}

}  // namespace sb
