#pragma once
// Feet on the ground. Forward-only cycles become movement in any direction at any speed: cadence and stride come from a
// table, the foot paths are scaled and turned to match the ground, planted toes are locked in the world and let go
// smoothly, and when standing the feet stay put until the body has left them behind, then step after it.

#include "anim/Tuning.h"

namespace sb {

/// Everything the feet need to know this frame. World space; yaw 0 faces +Z.
struct LegsIn {
  Real dt = 0.0;
  Vec3d pos;  // feet point of the actor
  /// Pelvis heading, and the way the feet point when standing.
  Real hipYaw = 0.0;
  /// Ground speed and heading of travel.
  Real speed = 0.0, pathYaw = 0.0;
  Real crouch = 0.0, aim = 0.0;
  Real width = 1.0;    // stance width factor
  Real step = 1.0;     // step time factor
  Real cadence = 1.0;  // seconds-per-cycle factor
  Real turnRate = 0.0; // rad/s the pelvis is turning: quick turns take quick steps
};

/// Toe position and foot heading.
struct FootPlace {
  float x = 0.0f, y = 0.0f, z = 0.0f, yaw = 0.0f;
};

struct Foot {
  enum class State { Follow, Locked, Step };
  /// Where it is, where it wants to be (and how fast that moves), and the closing gap between the two.
  FootPlace out, want, wantV, gap, gapV;
  FootPlace lock, from;
  /// Foot rotation once its heading is taken away (heel strike, push-off).
  Quat roll, fromRoll;
  State state = State::Locked;
  Real t = 0.0;  // step progress, seconds
  Real duration = 0.24;
  Real heel = 0.0;  // extra heel raise to reach, radians
  Hinge knee;
  /// Speed of the footfall that happened this frame, 0 = none.
  Real fell = 0.0;
};

class Legs {
 public:
  Legs(const AnimData& data, GaitId upright) : d_(&data), upright_(upright) {}

  /// Cadence and cycle shares for this speed. Once per frame, before the clips are sampled. True if the cycle jumped.
  bool advance(const LegsIn& in, Real facing);
  /// Put the feet straight where a standing body would have them.
  void reset(const LegsIn& in);
  /// The foot was driven by a pose (dive, clip) and is wanted back on the ground: take over from where it is.
  void adopt(int side, const Vec3* p, const Quat* q);
  /// Start a planned step to the standing spot (getting up).
  void stepNow(int side, Real seconds) { begin(feet[side], seconds); }
  /// Move the feet for this frame. (baseX, baseZ) is the pelvis offset from the feet point in pelvis axes. `held` keeps
  /// one foot planted no matter what (the push of a dive); -1 = neither.
  void place(const LegsIn& in, Real baseX, Real baseZ, int held);
  /// Heel raise and pelvis drop so both planted feet reach. p, q: hips world transform. `only`: one side, or -1.
  Real fit(const Vec3& hips, const Quat& hipsTurn, Real dt, int only);
  /// Bend a leg to its foot: world p, q in and out, plus the parent-relative rotations of the leg bones.
  void solve(int side, Vec3* p, Quat* q, Quat* local, Real hipYaw);

  Real phase = 0.0;
  bool gaitOn = false;
  Real walk = 1.0, jog = 0.0, sprint = 0.0;  // shares of the upright cycles
  Real moving = 0.0;                         // eased 0..1
  Real bounce = 1.0, raise = 0.0;
  Real drop = 0.0;     // how far the pelvis must sink for the feet to reach
  Real pathYaw = 0.0;  // heading the cycle runs along (the way of travel, or its opposite when backing up)
  Real floor = 0.0;
  Foot feet[2];

 private:
  struct Ankle {
    Quat q;
    Vec3 p;
  };
  struct Stride;
  Real firstStep(const LegsIn& in) const;
  void begin(Foot& f, Real duration);
  /// Both set `want` and return the roll the foot should have.
  Quat stand(const LegsIn& in, int side, Foot& f) const;
  Quat stride(const LegsIn& in, int side, Foot& f, Real baseX, Real baseZ) const;
  void addCycle(Stride& sum, const Gait& g, int side, Real weight, Real lift, Real speed) const;
  Ankle ankle(const Foot& f) const;

  const AnimData* d_;
  GaitId upright_;
  bool back_ = false;  // cycle runs in reverse
  Real period_ = 1.0, lift_ = 1.0;
  Real dropV_ = 0.0;
  Real since_ = 0.0;  // seconds since the last step began
  bool fresh_ = true;
  bool wasOn_ = false;
  Real dt_ = 0.0;
  Real lastX_ = 0.0, lastZ_ = 0.0;
};

/// Standing, aiming and crouching versions of one number.
inline Real blendStance(Real idle, Real aimed, Real crouched, Real aim, Real crouch) { return lerp(lerp(idle, aimed, aim), crouched, crouch); }

}  // namespace sb
