#pragma once
// Pop-free changes of plan. When the source of the pose changes, the gap between what was on screen and what is now asked
// for is measured once and then springs away; nothing has to be played twice.

#include "anim/Rig.h"

namespace sb {

/// A base pose: hips world rotation then parent-relative ones, and the hips' place relative to the feet point.
struct BasePose {
  Quat q[kBoneCount];
  Vec3 hips;
};

class Inertia {
 public:
  void clear();
  /// `was`: shown last frame, `before`: the frame before that, `now`: what the new plan asks for. Bones from..to; the
  /// hips' place goes with bone 0.
  void begin(const BasePose& was, const BasePose& before, const BasePose& now, Real dt, Real blend, int from = 0, int to = kBoneCount);
  /// Forget the gap of some bones (their pose now comes from somewhere else).
  void drop(int from, int to);
  void apply(BasePose& pose, Real dt);
  /// Widest gap still open, radians: above a tenth or so the body is visibly between two plans.
  Real gap() const { return gap_; }

 private:
  /// Gaps as rotation vectors (world axes for the hips), and the hips' place.
  Vec3 turn_[kBoneCount], turnV_[kBoneCount];
  Vec3 place_, placeV_;
  /// Closing rates: a wide gap closes more slowly, so nothing whips across the screen.
  float rate_[kBoneCount] = {};
  float placeRate_ = 0.0f;
  bool live_ = false;
  Real gap_ = 0.0;
};

}  // namespace sb
