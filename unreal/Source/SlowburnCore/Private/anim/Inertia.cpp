#include "anim/Inertia.h"

namespace sb {

namespace {
bool isZero(const Vec3& v) { return v.x == 0.0f && v.y == 0.0f && v.z == 0.0f; }
Real widest(const Vec3& v) { return std::max(std::fabs(v.x), std::max(std::fabs(v.y), std::fabs(v.z))); }
Vec3 capped(const Vec3d& v, Real most) { return Vec3(clamp(v.x, -most, most), clamp(v.y, -most, most), clamp(v.z, -most, most)); }
}  // namespace

void Inertia::clear() {
  drop(0, kBoneCount);
  place_ = placeV_ = Vec3();
  live_ = false;
  gap_ = 0.0;
}

void Inertia::begin(const BasePose& was, const BasePose& before, const BasePose& now, Real dt, Real blend, int from, int to) {
  const Real rate = 1.68 / std::max(blend, 0.01), perSecond = dt > 1e-4 ? 1.0 / dt : 0.0;
  live_ = true;
  for (int b = from; b < to; ++b) {
    turn_[b] = toTurn(turnFrom(now.q[b], was.q[b]));
    turnV_[b] = capped(Vec3d(toTurn(turnFrom(before.q[b], was.q[b]))) * perSecond, 9.0);
    rate_[b] = static_cast<float>(std::min(rate, (b == 0 ? 8.0 : 9.0) * kE / std::max(1e-3, length(turn_[b]))));
  }
  if (from > 0) return;
  place_ = was.hips - now.hips;
  placeV_ = capped((was.hips - before.hips) * perSecond, 2.5);
  placeRate_ = static_cast<float>(std::min(rate, 3.6 * kE / std::max(1e-3, length(place_))));
}

void Inertia::drop(int from, int to) {
  for (int b = from; b < to; ++b) turn_[b] = turnV_[b] = Vec3();
}

void Inertia::apply(BasePose& pose, Real dt) {
  if (!live_) return;
  Real most = 0.0;
  for (int b = 0; b < kBoneCount; ++b) {
    if (isZero(turn_[b]) && isZero(turnV_[b])) continue;
    springHome(turn_[b], turnV_[b], rate_[b], dt, std::exp(-rate_[b] * dt));
    most = std::max(most, widest(turn_[b]));
    if (!isZero(turn_[b])) pose.q[b] = fromTurn(turn_[b]) * pose.q[b];
  }
  springHome(place_, placeV_, placeRate_, dt, std::exp(-placeRate_ * dt));
  most = std::max(most, widest(place_));
  pose.hips = pose.hips + place_;
  gap_ = most;
  if (most < 1e-5) clear();
}

}  // namespace sb
