#pragma once
// The clip bank unpacked to floats, sampling, and the gait analysis that lets forward-only cycles be driven at any speed
// and direction without skating.

#include <string>
#include <vector>

#include "anim/Rig.h"

namespace sb {

struct Clip {
  std::string name;
  int frames = 0;
  Real length = 0.0;  // seconds
  bool loop = false;
  std::vector<Vec3> p;  // hips, per frame
  std::vector<Quat> q;  // parent-relative rotations, frames x 22
};

enum class GaitId { Walk, Formal, Jog, Sprint, Crouch };
constexpr int kGaitCount = 5;
/// What a walk, run or crouch cycle does to the ground. Phase 0.25 = middle of the left foot's stance, 0.75 = right.
struct Gait {
  const Clip* clip = nullptr;
  /// Metres per second at which the planted feet really move back, and metres per cycle.
  Real speed = 0.0;
  Real stride = 0.0;
  /// Clip time (0..1) of each foot's mid-stance, and how long before and after it the toe stays down, in cycles.
  Real mid[2] = {};
  Real half[2] = {};
  /// Mean hips position over the cycle.
  Vec3d hips;
  /// Per frame, left then right: toe position (hips-centred x and z, height above the floor) and foot rotation.
  std::vector<Vec3> toe;
  std::vector<Quat> foot;
};

struct ClipBank {
  std::vector<Clip> clips;
  Gait gaits[kGaitCount];

  bool load(const Json& json, const void* bin, std::size_t size, const Rig& rig, std::string& error);
  const Clip* find(const char* name) const;
  const Gait& gait(GaitId id) const { return gaits[static_cast<int>(id)]; }
};

/// Pose at `t` seconds (loops wrap, others hold): 22 parent-relative rotations and the hips.
void sampleClip(const Clip& c, Real t, Quat* local, Vec3& hips);
/// Add `weight` of a pose to running sums (start from zeros, finish by normalising each bone). Cheaper than slerping.
void addClip(const Clip& c, Real t, Real weight, Quat* local, Vec3& hips);
/// Cycle phase (0..1) to the clip's own time (0..1): both mid-stances land where the phase says.
Real gaitTime(const Gait& g, Real phase);
/// Where a toe is at clip time t01 (0..1), and how its foot is turned.
void sampleFoot(const Gait& g, int side, Real t01, Vec3& toe, Quat& foot);
/// Splits the heading off a foot's rotation: returns it, leaves the rest in q. Read from the sideways axis, which stays
/// level however far the toes point down or up.
Real takeYaw(Quat& q);

}  // namespace sb
