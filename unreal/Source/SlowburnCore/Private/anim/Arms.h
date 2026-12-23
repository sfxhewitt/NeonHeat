#pragma once
// Guns up. Works out where each weapon should be (aimed, tucked, carried low, being reloaded, kicking), then bends the
// arms to it. A weapon's direction is set, never fallen into: at rest the barrels are exactly on the aim.

#include "anim/Tuning.h"

namespace sb {

struct ArmsIn {
  Real dt = 0.0;
  Real clock = 0.0;
  const HoldTuning* hold = nullptr;
  bool foe = false;  // the enemy version of the weapon, whose fore-end is somewhere else
  /// Per arm (left, right): 0 carried, 1 aimed.
  Real aim[2] = {};
  /// World aim of the weapons, already smoothed.
  Real yaw = 0.0, pitch = 0.0;
  /// How much of the clip's own arm swing shows while a pair of pistols is carried low (running).
  Real swing = 0.0;
  /// 0 leaves the arms to the clip even with a weapon in hand.
  Real grip = 0.0;
  Real elbow = 0.0;  // style, degrees outwards
  Real sway = 1.0;
  Real reach = 1.0;
  /// Style: shift and cant of an aimed long gun, and its own way of carrying one (or null).
  const Real* gun = nullptr;
  const LowCarry* low = nullptr;
  /// The body is between two plans: nothing may whip across.
  bool blending = false;
  /// Lowest height for hands and elbows.
  Real floor = -1e9;
};

/// A place and a rotation; for hands and weapons.
struct Grasp {
  Vec3 p;
  Quat q;
};

/// Point at `t` of the way from a to b, both seen from `centre`, swinging round it instead of cutting the corner.
Vec3 arcLerp(const Vec3d& centre, const Vec3d& a, const Vec3d& b, Real t);

class Arms {
 public:
  explicit Arms(const AnimData& data) : d_(&data) {}

  /// Reload progress 0..1, or -1.
  Real reload = -1.0;
  /// Where the off hand holds, weapon axes, once somebody has said so; else the hold's own default.
  Vec3 support;
  bool hasSupport = false;
  /// Weapon transforms (left, right) as carried by the solved hands.
  Grasp gun[2];

  void fire(Real strength, int side, Real jitter, bool twoHanded);
  /// A hit throws a hand off course.
  void knock(int side, const Vec3d& push);
  /// The next frame may ask for something quite different: keep the hands where they are and let them travel.
  void jump() { cut_ = true; }
  void reset();
  /// p, q: world pose with the trunk solved and the arms in the clip's pose. `local`: updated for the arm bones.
  void solve(const ArmsIn& in, Vec3* p, Quat* q, Quat* local);
  /// The arm was bent again after solve(): give its bones their roll back, `k` of it.
  void reroll(int side, Quat* q, Real k) const;
  /// Weapon transforms from the hands; again, if those were moved after solve().
  void socket(const Vec3* p, const Quat* q);

 private:
  /// What one frame works with.
  struct Frame {
    Quat aim;          // +Z down the barrel
    Vec3 shoulder[2];  // resting joints, world
    Grasp hand[2];     // where the hands should be, world
  };
  void dual(const ArmsIn& in, Frame& f, const Vec3* p, const Quat* q) const;
  void twoHanded(const ArmsIn& in, Frame& f, const Vec3* p, const Quat* q);
  Grasp spot(ReloadSpot at, const Grasp& weapon, const Vec3& foreEnd, const Quat& open, const Vec3* p, const Quat* q) const;
  Grasp handFor(int side, const Grasp& weapon) const;
  void settle(Frame& f, const Vec3* p, const Quat* q, Real dt, Real care);
  void limit(int side, Grasp& hand, Real dt, Real care);
  void bend(int side, const ArmsIn& in, Frame& f, Real grip, Vec3* p, Quat* q, Quat* local);
  void rollTowards(Real& roll, Real to, Real dt);

  const AnimData* d_;
  Spring kick_[2], rise_[2], roll_[2], yaw_[2];
  /// Hands as asked for, chest axes. Used to hide switches.
  Grasp asked_[2];
  Vec3 gapP_[2], gapPV_[2], gapR_[2], gapRV_[2];
  bool cut_ = false;
  bool fresh_ = true;
  /// Hands knocked off course by a hit: world offset and its speed.
  Vec3 knock_[2], knockV_[2];
  bool knocked_ = false;
  /// 1 = the off hand hangs free of a long gun.
  Real loose_ = 0.0;
  /// The arms are the clip's own and were not solved last frame.
  bool idle_ = true;
  /// The hands are still travelling to where they were told to be; kept up for a few frames more.
  bool busy_ = false;
  int held_ = 0;
  Hinge hinge_[2];
  /// 0 = the clip may swing the arms as fast as it likes (a punch), 1 = hands move at the pace of somebody aiming.
  Real care_ = 1.0;
  /// Rolls of the forearms and of the upper arms about their own length, eased.
  Real foreRoll_[2] = {}, upperRoll_[2] = {};
};

}  // namespace sb
