#include "anim/Chains.h"

#include <algorithm>
#include <cstring>

namespace sb {

namespace {
/// Capsules that keep the cloth off the legs: bone a to b, radius at each end. The last one spans the hips.
struct LegCapsule {
  int a, b;
  Real ra, rb;
};
constexpr LegCapsule kLegCapsules[] = {{Bone::ThighL, Bone::CalfL, 0.096, 0.07},
                                       {Bone::ThighR, Bone::CalfR, 0.096, 0.07},
                                       {Bone::CalfL, Bone::FootL, 0.072, 0.05},
                                       {Bone::CalfR, Bone::FootR, 0.072, 0.05},
                                       {Bone::ThighL, Bone::ThighR, 0.112, 0.112}};
constexpr int kThighs = 2, kLegsOnly = 4;

Real distance(const Vec3& a, const Vec3& b) { return length(a - b); }
}  // namespace

Chains::Chains(const AnimData& data, const Json* model) : d_(&data) {
  const Json* extra = model ? model->at("extraBones") : nullptr;
  if (!extra || extra->size() == 0) return;
  for (const Json& j : extra->items()) {
    ExtraBone b;
    b.name = j.str("name");
    double h[3] = {};
    j.numbers("head", h, 3);
    b.rest = Vec3(h[0], h[1], h[2]);
    bones_.push_back(b);
  }
  const auto extraIndex = [&](const char* boneName) {
    for (int k = 0; k < count(); ++k)
      if (name(k) == boneName) return k;
    return -1;
  };
  for (int k = 0; k < count(); ++k) {
    ExtraBone& b = bones_[static_cast<std::size_t>(k)];
    const Json* up = extra->items()[static_cast<std::size_t>(k)].at("parent");
    if (up && up->isNumber()) {
      b.parent = static_cast<int>(up->asNumber());
    } else if (up) {
      const int own = extraIndex(up->asString());
      if (own >= 0) b.parent = kBoneCount + own;
      for (int c = 0; own < 0 && c < kBoneCount; ++c)
        if (std::strcmp(coreBoneName(c), up->asString()) == 0) b.parent = c;
    }
    if (b.parent < 0 || b.parent >= kBoneCount + k) b.parent = 0;  // parents come first
  }

  // Chains to particles: one per joint, and a tip.
  if (const Json* list = model->at("chains")) {
    for (const Json& names : list->items()) {
      Chain c;
      std::vector<Vec3d> joints;
      for (const Json& n : names.items()) {
        const int k = extraIndex(n.asString());
        if (k < 0) continue;
        ExtraBone& b = bones_[static_cast<std::size_t>(k)];
        b.stiff = false;
        c.bones.push_back(kBoneCount + k);
        double h[3] = {};
        extra->items()[static_cast<std::size_t>(k)].numbers("head", h, 3);
        joints.push_back(Vec3d{h[0], h[1], h[2]});
      }
      if (joints.empty()) continue;
      const Vec3d last = joints.back(), previous = joints.size() > 1 ? joints[joints.size() - 2] : last + Vec3d{0.0, 0.2, 0.0};
      joints.push_back(last + (last - previous) * 0.92);
      const int root = parent(c.bones[0] - kBoneCount);
      c.first = static_cast<int>(particles_.size());
      c.n = static_cast<int>(joints.size());
      c.parent = root < kBoneCount ? root : 0;
      for (const Vec3d& j : joints) {
        Particle particle;
        particle.rest = particle.x = j;
        particles_.push_back(particle);
      }
      chains_.push_back(std::move(c));
    }
  }

  // Seams: walk round the body and join neighbours that are close enough; the wide gap at the front stays open.
  struct Around {
    std::size_t chain;
    Real angle;
  };
  std::vector<Around> ring;
  for (std::size_t k = 0; k < chains_.size(); ++k) {
    const Vec3& r = at(chains_[k].first).rest;
    ring.push_back(Around{k, std::atan2(static_cast<Real>(r.x), static_cast<Real>(r.z))});
  }
  std::stable_sort(ring.begin(), ring.end(), [](const Around& a, const Around& b) { return a.angle < b.angle; });
  for (std::size_t k = 0; k < ring.size() && ring.size() > 1; ++k) {
    const Around &a = ring[k], &b = ring[(k + 1) % ring.size()];
    Chain &ca = chains_[a.chain], &cb = chains_[b.chain];
    Real gap = b.angle - a.angle;
    if (gap <= 0.0) gap += kTau;
    if (gap < 1.25 && ca.n == cb.n) {  // joints are paired by number, so only chains of equal length
      ca.left = static_cast<int>(b.chain);
      cb.right = static_cast<int>(a.chain);
    }
  }
  // The ripple also runs round the hem, so neighbouring panels move together instead of crumpling.
  for (std::size_t k = 0; k < ring.size(); ++k) chains_[ring[k].chain].phase = static_cast<Real>(k) * 0.8;
  for (Chain& c : chains_)  // open at the front only: tails at the back just hang
    if ((c.left < 0) != (c.right < 0) && at(c.first).rest.z > 0.02) c.edge = signOf(at(c.first).rest.x);

  for (const Chain& c : chains_)
    for (int k = 0; k < c.n; ++k) {
      Particle& j = at(c.first + k);
      if (k) j.len = static_cast<float>(distance(j.rest, at(c.first + k - 1).rest));
      if (c.left >= 0) j.hem = static_cast<float>(distance(j.rest, at(chains_[static_cast<std::size_t>(c.left)].first + k).rest));
      if (k == c.n - 1) continue;
      Vec3 across = lateral(c, k, &Particle::rest);
      Real l = length(across);
      if (l < 1e-4) {  // a lone tail: square to the way out from the body
        across = Vec3(j.rest.z, 0.0, -j.rest.x);
        l = length(across);
        if (l <= 0.0) l = 1.0;
      }
      j.across = Vec3(across.x / l, across.y / l, across.z / l);
      j.frame = frameTurn(at(c.first + k + 1).rest - j.rest, across);
    }
}

/// Direction along the hem at joint k (towards the body's left), from the neighbours.
Vec3 Chains::lateral(const Chain& c, int k, Vec3 Particle::*where) const {
  Vec3 sum;
  for (int e = 0; e < 2; ++e) {
    const Vec3& own = at(c.first + k + e).*where;
    if (c.left >= 0) sum = sum + (at(chains_[static_cast<std::size_t>(c.left)].first + k + e).*where - own);
    if (c.right >= 0) sum = sum + (own - at(chains_[static_cast<std::size_t>(c.right)].first + k + e).*where);
  }
  return sum;
}

/// Model-space rest point carried by a core bone.
Vec3 Chains::carried(const Vec3* p, const Quat* q, int bone, const Vec3& rest) const { return rotate(q[bone], rest - d_->rig.rest[bone]) + p[bone]; }

void Chains::step(Vec3* p, Quat* q, Real dt, const Vec3d& wind, Real ground) {
  if (bones_.empty()) return;
  bool restart = !ready_;
  if (ready_) {
    const Vec3d d = p[0] - hipsWas_;
    restart = dot(d, d) > 1.4;  // teleported
  }
  if (!restart && !particles_.empty())
    restart = !isFinite(particles_.front().x) || !isFinite(particles_.back().x) || !isFinite(particles_[particles_.size() / 2].x);
  if (restart) {
    for (Chain& c : chains_) {
      for (int k = 0; k < c.n; ++k) {
        Particle& j = at(c.first + k);
        j.x = carried(p, q, c.parent, j.rest);
        j.v = Vec3();
      }
      c.pin = at(c.first).x;
    }
    hipsWas_ = p[0];
    hipsTurnWas_ = q[0];
    ready_ = true;
  }
  if (dt > 1e-5) simulate(p, q, dt, wind, ground);
  dress(p, q);
  hipsWas_ = p[0];
  hipsTurnWas_ = q[0];
}

void Chains::simulate(const Vec3* p, const Quat* q, Real dt, const Vec3d& wind, Real ground) {
  const CoatTuning& t = d_->tune.coat;
  const int steps = dt > 0.0105 ? 2 : 1;
  const Real h = dt / steps;
  const Real openX = std::tan(t.open[0] * 0.01745), openZ = std::tan(t.open[1] * 0.01745), openY = 1.0 / std::sqrt(1.0 + openX * openX + openZ * openZ);
  const Vec3d body{(static_cast<Real>(p[0].x) - hipsWas_.x) / dt, (static_cast<Real>(p[0].y) - hipsWas_.y) / dt, (static_cast<Real>(p[0].z) - hipsWas_.z) / dt};
  // How hard the air pulls on the body as a whole: loosens the cut and drives the waves.
  const Real air = length(wind - body), gale = std::min(1.0, air / t.gale);
  for (int s = 1; s <= steps; ++s) {
    clock_ += h;
    wave_ += 6.283 * (t.beat + t.flutterRate * air) * h;
    const Real a = s / static_cast<Real>(steps), back = (1.0 - a) * dt;
    const Quat hips = nlerp(hipsTurnWas_, q[0], a);
    const Vec3 left = rotate(hips, Vec3d{1.0, 0.0, 0.0});
    for (int k = 0; k < kCapsules; ++k) {
      const LegCapsule& from = kLegCapsules[k];
      Capsule& c = capsules_[k];
      c.a = p[from.a] - body * back;
      c.axis = p[from.b] - p[from.a];
      c.perSquare = static_cast<float>(1.0 / std::max(1e-6, dot(c.axis, c.axis)));
      c.radius = static_cast<float>(from.ra + t.skin);
      c.taper = static_cast<float>(from.rb - from.ra);
    }
    const Real gust = 1.0 + t.gust * std::sin(clock_ * 1.31) * std::sin(clock_ * 0.47 + 1.0);
    const Real damping = std::exp(-(t.airDamp + t.restDamp * std::max(0.0, 1.0 - air / 2.5)) * h);
    const Vec3d gusty{wind.x * gust, wind.y, wind.z * gust};
    for (Chain& c : chains_) {
      // Pinned joint, moving smoothly over the frame.
      const Vec3 pin = carried(p, q, c.parent, at(c.first).rest);
      at(c.first).x = c.pin + (pin - c.pin) * a;
      const bool open = c.left < 0 || c.right < 0;
      for (int k = 1; k < c.n; ++k) {
        Particle& j = at(c.first + k);
        const Particle& above = at(c.first + k - 1);
        Vec3d v = Vec3d(j.v) - Vec3d{0.0, t.gravity * h, 0.0};
        const Vec3d rush = gusty - v;
        v = v + rush * (1.0 - std::exp(-t.drag * length(rush) * h));
        // A wave running down the cloth, square to it, faster and bigger the harder the air pulls.
        if (air > 0.5) {
          const Vec3d along = j.x - above.x;
          const Real w = t.flutter * air * air * (k / static_cast<Real>(c.n - 1)) * h *
                         (std::sin(wave_ - k * 1.35 + c.phase) + 0.5 * std::sin(wave_ * 1.73 - k * 2.2 + c.phase * 2.3) - t.spread * gale) * (open ? t.edge : 1.0);
          const Vec3d out = cross(rotate(hips, at(c.first + std::min(k, c.n - 2)).across), along);
          const Real size = length(out);
          if (size > 1e-4) v = v + out * (w / size);
        }
        // Never much faster than the body it hangs on.
        const Vec3d own = v - body;
        const Real speed = length(own);
        if (speed > t.maxSpeed) v = body + own * (t.maxSpeed / speed);
        j.old = j.x;
        j.x = j.x + v * h;
        // The cut of the cloth: stiff at the waist, soft at the hem.
        const Real cut = t.shape[std::min(static_cast<std::size_t>(k - 1), t.shape.size() - 1)];
        const Real stiff = 1.0 - std::exp(-cut * (1.0 + (t.blown - 1.0) * gale) * h);
        Vec3d hang = j.rest - above.rest;
        if (c.edge != 0.0) {
          const Real l = -hang.y;
          hang = Vec3d{hang.x + c.edge * l * openX, hang.y * openY, hang.z - l * openZ};
        }
        j.x = j.x + (above.x + rotate(hips, hang) - j.x) * stiff;
      }
    }
    for (int pass = 0; pass < t.iterations; ++pass)
      for (const Chain& c : chains_) {
        if (c.left >= 0) {
          const int other = chains_[static_cast<std::size_t>(c.left)].first;
          for (int k = 1; k < c.n; ++k) {
            seam(c.first + k, other + k, t.gather, t.lateral);
            between(c.first + k, other + k);
          }
        }
        for (int k = 1; k < c.n; ++k) {
          const int i = c.first + k;
          if (k > 1) between(i, i - 1);
          else below(i);
          outside(i, c.edge, left);
          keepLength(i);
          Particle& j = at(i);
          if (j.x.y < ground + t.floor)
            j.x = Vec3(j.x.x + (static_cast<Real>(j.old.x) - j.x.x) * t.friction, ground + t.floor, j.x.z + (static_cast<Real>(j.old.z) - j.x.z) * t.friction);
        }
      }
    // Length has the last word: the floor may hold a hem back, but cloth never stretches.
    for (const Chain& c : chains_)
      for (int k = 1; k < c.n; ++k) keepLength(c.first + k);
    for (const Chain& c : chains_)
      for (int k = 1; k < c.n; ++k) {
        Particle& j = at(c.first + k);
        j.v = (j.x - j.old) * (1.0 / h * damping);
      }
  }
}

/// Joints to bones: along the chain, and turned with the neighbours so the cloth faces the right way.
void Chains::dress(Vec3* p, Quat* q) {
  for (Chain& c : chains_) {
    c.pin = at(c.first).x;
    int up = c.parent;
    for (int k = 0; k < c.n - 1; ++k) {
      const Particle& j = at(c.first + k);
      const int b = c.bones[static_cast<std::size_t>(k)];
      const Vec3 across = lateral(c, k, &Particle::x);
      const Real l = 1.0 / std::max(1e-4, length(across));
      const Quat turn = frameTurn(at(c.first + k + 1).x - j.x, across * l + Vec3d(rotate(q[up], j.across)) * 0.5);
      q[b] = normalised(turnFrom(j.frame, turn));
      p[b] = j.x;
      up = b;
    }
  }
  for (int k = 0; k < count(); ++k) {
    const ExtraBone& b = bones_[static_cast<std::size_t>(k)];
    if (!b.stiff) continue;
    const int a = b.parent, own = kBoneCount + k;
    q[own] = q[a];
    p[own] = rotate(q[a], b.rest - (a < kBoneCount ? d_->rig.rest[a] : rest(a - kBoneCount))) + p[a];
  }
}

void Chains::keepLength(int k) {
  Particle& j = at(k);
  const Vec3& above = at(k - 1).x;
  const Vec3d d = j.x - above;
  j.x = above + d * (j.len / std::max(1e-5, length(d)));
}

/// Neighbouring joints stay between `least` and `most` of their distance in the cut.
void Chains::seam(int a, int b, Real least, Real most) {
  Particle &i = at(a), &j = at(b);
  const Vec3d d = j.x - i.x;
  const Real now = std::max(1e-5, length(d)), want = clamp(now, i.hem * least, i.hem * most);
  if (want == now) return;
  const Vec3d half = d * (0.5 * (now - want) / now);
  i.x = i.x + half;
  j.x = j.x - half;
}

/// Push a joint out of the legs. `left`: the pelvis's left, world.
void Chains::outside(int k, Real edge, const Vec3& left) {
  Particle& j = at(k);
  const Vec3d x = j.x;
  Vec3 out;
  for (int c = 0; c < kCapsules; ++c) {
    if (!wayOut(capsules_[c], x, out)) continue;
    // A leg stepping forward comes out of the open front: the edge gives way sideways, it is not worn on the shin.
    const bool sameSide = edge != 0.0 && c < kLegsOnly && (c & 1) == (edge > 0.0 ? 0 : 1);
    j.x = j.x + (out + Vec3d(left) * (sameSide ? edge * length(out) * 1.3 : 0.0));
  }
}
/// The cloth half-way between two joints is kept out of the thighs and calves too: that is where knees poke through.
void Chains::between(int a, int b) {
  Particle &i = at(a), &j = at(b);
  const Vec3d x = (i.x + j.x) * 0.5;
  Vec3 out;
  for (int c = 0; c < kLegsOnly; ++c)
    if (wayOut(capsules_[c], x, out)) {
      i.x = i.x + out;
      j.x = j.x + out;
    }
}
/// The same just under the waistband, where only the lower joint can give way.
void Chains::below(int k) {
  Particle& j = at(k);
  const Vec3& above = at(k - 1).x;
  Vec3 out;
  for (int c = 0; c < kThighs; ++c)
    if (wayOut(capsules_[c], Vec3d(j.x) * 0.6 + Vec3d(above) * 0.4, out)) j.x = j.x + Vec3d(out) * 1.6;
}
/// Shortest way out of a capsule; false if the point is outside already.
bool Chains::wayOut(const Capsule& c, const Vec3d& x, Vec3& out) const {
  const Vec3d p = x - c.a;
  const Real u = clamp01(dot(p, c.axis) * c.perSquare), r = c.radius + c.taper * u;
  const Vec3d d = p - Vec3d(c.axis) * u;
  const Real d2 = dot(d, d);
  if (d2 >= r * r || d2 < 1e-8) return false;
  out = d * (r / std::sqrt(d2) - 1.0);
  return true;
}

}  // namespace sb
