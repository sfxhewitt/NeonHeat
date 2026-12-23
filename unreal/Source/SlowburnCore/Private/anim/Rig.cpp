#include "anim/Rig.h"

#include <cstring>

namespace sb {

namespace {
const char* const kNames[kBoneCount] = {
    "hips",   "spine1", "spine2", "spine3", "neck",    "head",   "clav_l", "uarm_l", "farm_l",  "hand_l", "clav_r",
    "uarm_r", "farm_r", "hand_r", "thigh_l", "calf_l", "foot_l", "toe_l",  "thigh_r", "calf_r", "foot_r", "toe_r"};

/// `hinge` turns the lower bone from straight into its natural bend: elbows forward, knees back.
Limb makeLimb(const Rig& rig, int a, const Vec3d& hinge, Real soft) {
  Limb m;
  m.a = a;
  m.b = a + 1;
  m.c = a + 2;
  const Vec3d d1 = rig.offset[m.b], d2 = rig.offset[m.c];
  m.l1 = length(d1);
  m.l2 = length(d2);
  m.f1 = frameTurn(d1, hinge);
  m.f2 = frameTurn(d2, hinge);
  m.soft = soft;
  return m;
}
}  // namespace

const char* coreBoneName(int bone) { return bone >= 0 && bone < kBoneCount ? kNames[bone] : ""; }

bool Rig::load(const Json& json, std::string& error) {
  const Json* bones = json.at("bones");
  if (!bones || bones->size() != static_cast<std::size_t>(kBoneCount)) {
    error = "rig.json: expected 22 bones";
    return false;
  }
  Vec3d head[kBoneCount];
  for (int b = 0; b < kBoneCount; ++b) {
    const Json& bone = bones->items()[static_cast<std::size_t>(b)];
    parent[b] = static_cast<int>(bone.num("parent", -2.0));
    double h[3] = {};
    if (std::strcmp(bone.str("name"), kNames[b]) != 0 || bone.numbers("head", h, 3) != 3 || parent[b] >= b || parent[b] < (b ? 0 : -1)) {
      error = std::string("rig.json: bone ") + kNames[b] + " is missing, damaged or out of order";
      return false;
    }
    head[b] = Vec3d{h[0], h[1], h[2]};
    rest[b] = head[b];
    offset[b] = parent[b] < 0 ? head[b] : head[b] - head[parent[b]];
  }
  arm[0] = makeLimb(*this, Bone::UpperArmL, Vec3d{0.0, -1.0, 0.0}, 0.045);
  arm[1] = makeLimb(*this, Bone::UpperArmR, Vec3d{0.0, 1.0, 0.0}, 0.045);
  leg[0] = makeLimb(*this, Bone::ThighL, Vec3d{1.0, 0.0, 0.0}, 0.015);
  leg[1] = makeLimb(*this, Bone::ThighR, Vec3d{1.0, 0.0, 0.0}, 0.015);
  toeHeight = rest[Bone::ToeL].y;
  legLength = leg[0].l1 + leg[0].l2;
  return true;
}

void Rig::forward(const Quat* local, Vec3* p, Quat* q, int from, int to) const {
  for (int b = from; b < to; ++b) {
    const int a = parent[b];
    q[b] = q[a] * local[b];
    p[b] = rotate(q[a], offset[b]) + p[a];
  }
}
void Rig::joints(Vec3* p, const Quat* q, int from, int to) const {
  for (int b = from; b < to; ++b) p[b] = rotate(q[parent[b]], offset[b]) + p[parent[b]];
}

void solveLimb(const Limb& m, Vec3* p, Quat* q, const Vec3d& target, const Vec3d& pole) {
  const Vec3d a = p[m.a];
  Vec3d d = target - a;
  const Real want = length(d);
  d = want > 1e-6 ? d * (1.0 / want) : Vec3d{0.0, -1.0, 0.0};
  const Real full = m.l1 + m.l2, soft = full * m.soft, knee = full - soft;
  Real reach = want > knee ? knee + soft * (1.0 - std::exp(-(want - knee) / soft)) : want;
  reach = std::min(std::max(reach, std::fabs(m.l1 - m.l2) + 0.05), full * 0.9995);
  // Pole, square to the reach.
  Vec3d e = pole - d * dot(pole, d);
  Real l = dot(e, e);
  if (l < 1e-10) {
    e = Vec3d{d.y, -d.x, 0.0};
    l = dot(e, e);
    if (l < 1e-10) {
      e = Vec3d{1.0, 0.0, 0.0};
      l = 1.0;
    }
  }
  e = e * (1.0 / std::sqrt(l));
  const Real c = clamp((m.l1 * m.l1 + reach * reach - m.l2 * m.l2) / (2.0 * m.l1 * reach), -1.0, 1.0), s = std::sqrt(1.0 - c * c);
  const Vec3d upper = d * c + e * s;  // unit, a to b
  const Vec3d mid = a + upper * m.l1, end = a + d * reach;
  // Hinge axis = (a to b) x (b to c) = pole-to-reach normal.
  const Vec3d hinge = cross(e, d);
  q[m.a] = turnFrom(m.f1, frameTurn(upper, hinge));
  q[m.b] = turnFrom(m.f2, frameTurn(end - mid, hinge));
  p[m.b] = mid;
  p[m.c] = end;
}

Real Hinge::steer(Vec3& out, const Quat& frame, const Vec3d& reach, const Vec3d& wanted, Real dt, Real fastest) {
  Real left = 0.0;
  Vec3d t = unrotate(frame, wanted);
  const Vec3d r = unrotate(frame, reach);
  t = t - r * dot(t, r);
  const Real size = length(t);
  const bool sure = size > 0.04;  // wanted along the limb itself: no direction at all
  if (sure) t = Vec3d{t.x / size, t.y / size, t.z / size};
  if (!live_) {
    elbow_ = t;
    live_ = sure;
  } else {
    elbow_ = rotate(arcTurn(reach_, r), elbow_);
    if (sure) {
      const Real a = std::atan2(dot(cross(elbow_, t), r), dot(elbow_, t));
      const Real turn = clamp(a * (1.0 - std::exp(-32.0 * dt)), -fastest * dt, fastest * dt);
      left = std::fabs(a - turn);
      elbow_ = rotate(fromTurn(r * turn), elbow_);
    }
    elbow_ = elbow_ - r * dot(elbow_, r);
    elbow_ = elbow_ * (1.0 / std::max(1e-4, length(elbow_)));
  }
  reach_ = r;
  out = rotate(frame, elbow_);
  return left;
}
void Hinge::seed(const Quat& frame, const Vec3d& reach, const Vec3d& elbow) {
  const Vec3d e = elbow - reach * dot(elbow, reach);
  const Real l = length(e);
  if (l < 1e-3) return;
  elbow_ = unrotate(frame, Vec3d{e.x / l, e.y / l, e.z / l});
  reach_ = unrotate(frame, reach);
  live_ = true;
}

}  // namespace sb
