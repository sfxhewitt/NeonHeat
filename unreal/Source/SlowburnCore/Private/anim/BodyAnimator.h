#pragma once
// One body. Each frame: smooth the controls, build a base pose (walking, a clip, or a tipped-over shape), hide any change
// of source with inertia, add hits and recoil, plant the feet, bend the arms to the weapons, hang the coat.

#include <string>
#include <vector>

#include "anim/Arms.h"
#include "anim/Chains.h"
#include "anim/Inertia.h"
#include "anim/Legs.h"
#include "anim/Shapes.h"

namespace sb {

/// Angle that chases a moving target without lagging behind a steady pan, and never faster than `fastest`.
struct Track {
  Real x = 0.0;
  Real v = 0.0;
  void step(Real target, Real targetV, Real rate, Real dt, Real fastest);
  void set(Real to) {
    x = to;
    v = 0.0;
  }
};

class BodyAnimator {
 public:
  BodyAnimator(const AnimData& data, Style style, const Json* model);

  void update(const AnimInput& in);
  void play(Action action, Real speed, Facing facing);
  void recoil(Real strength, Hands hands);
  void startReload(Real seconds);
  void flinch(int bone, const Vec3d& dir, Real force);
  void fromRagdoll(const Vec3* p, const Quat* q, bool faceUp);
  void updateExtras(const Vec3* p, const Quat* q, Real dt, const Vec3d& wind);
  void setSupport(const Vec3d* local);
  void setHold(HoldId hold) { holdForced_ = hold; }
  void setWind(const Vec3d& wind) { wind_ = wind; }
  void reset();

  const AnimData& data() const { return *d_; }
  const Chains& chains() const { return chains_; }
  const std::vector<Vec3>& p() const { return p_; }
  const std::vector<Quat>& q() const { return q_; }
  const Grasp& gun(int side) const { return arms_.gun[side]; }
  const Footfall& footfall(int side) const { return falls_[side]; }
  Action action() const { return action_; }
  Real actionTime() const { return actionTime_; }
  Real actionLength() const { return actionLength_; }
  bool down() const;

 private:
  /// Ground: feet on the floor. Clip: a whole-body clip. The rest: tipped over (see Shapes.h).
  enum class Mode { Ground, Clip, Dive, Land, Rise, Fall };
  const StyleTuning& style() const { return d_->tune.styles[static_cast<int>(style_)]; }
  bool onFeet() const { return mode_ == Mode::Ground || (mode_ == Mode::Clip && clipUpper_); }
  bool dualHold() const { return hold_ && hold_->kind == HoldKind::Dual; }

  // Actions.
  void cut(Real blend) { cutBlend_ = std::max(cutBlend_, blend); }
  void toGround(Real blend);
  void freeLegs();
  void startClip(const ClipAction& def, Real speed);
  void rise(Real speed, bool slow);
  void runAction(Real dt);
  void done(Real blend);

  // The frame, in order.
  void begin(const AnimInput& in);
  void catchRagdoll(const AnimInput& in);
  void controls(const AnimInput& in, Real dt);
  void chooseHold(Weapon weapon);
  void trackAim(const AnimInput& in, Real dt);
  void shareArms(const AnimInput& in, Real dt);
  void leanAndBob(const AnimInput& in, Real dt);
  void groundBase(const AnimInput& in, Real dt);
  void clipBase(const AnimInput& in, Real dt);
  void tippedBase(const AnimInput& in, Real dt);
  void additive(Real dt);
  void trunk(const AnimInput& in, Real dt);
  void legwork();
  void reach(const AnimInput& in, Real dt);

  // Parts of the base poses.
  void heading(const AnimInput& in, Real dt);
  void airborne(Real share);
  void lookAndAim(const AnimInput& in, Real dt, Real leanX, Real leanZ);
  void spineTo(const Quat& chest, Real weight);
  void head(const AnimInput& in, Real weight, Real level);
  void cower(Real share);
  void armsIdle();
  void pushOff(const AnimInput& in);
  void riseShape();
  Real staggerNow() const;

  // Limbs after the trunk.
  Real eased(int which, Real want);
  void steady(int first, Real fastest);
  void clearFloor(int a, int b, Real y);
  void pushHand(const AnimInput& in, Real dt);

  const AnimData* d_;
  Style style_;
  Legs legs_;
  Arms arms_;
  Chains chains_;
  Inertia inertia_;
  const Clip* idleClip_;
  const Clip* lowClip_;
  const Clip* jumpClip_;
  LegsIn feetIn_;

  /// What is shown: core bones, then the coat.
  std::vector<Vec3> p_;
  std::vector<Quat> q_;
  /// Base pose of this frame, and what was shown in the last two.
  BasePose base_, was_, before_;
  Quat legWas_[kBoneCount];
  Real wasDt_ = 0.0;
  Real cutBlend_ = 0.0;
  bool legCut_[2] = {};
  /// true: the leg takes its pose from the base; false: it stands on the ground.
  bool legFree_[2] = {};

  Mode mode_ = Mode::Ground;
  bool started_ = false;
  bool posed_ = false;  // a pose has been worked out since begin()
  Real clock_ = 0.0;
  Vec3d last_;
  Footfall falls_[2];

  // Smoothed controls.
  Track gunYaw_, gunPitch_, chestYaw_, chestPitch_, headYaw_, headPitch_;
  Real aimWas_ = 0.0, pitchWas_ = 0.0, aimV_ = 0.0, pitchV_ = 0.0;
  Spring aim_[2];  // left, right
  Spring grip_, swing_, spineW_, crouch_, cowerW_;
  Real aimShare_ = 1.0;  // how much of the chest's steadying is for the aim rather than for carrying
  Spring ring_;
  Real body_ = 0.0, bodyV_ = 0.0;  // pelvis heading
  bool turning_ = false;
  Real still_ = 0.0;
  Real speed_ = 0.0, pathYaw_ = 0.0;
  Real slowVx_ = 0.0, slowVz_ = 0.0;
  Spring leanX_, leanZ_, bob_;
  Real airTime_ = 0.0, fallV_ = 0.0;
  Spring air_;
  const HoldTuning* hold_ = nullptr;
  int holdKey_;
  bool empty_ = true;
  HoldId holdForced_ = HoldId::ByWeapon;
  Real reloadLength_ = 1.0;
  Vec3 neck_, neckV_;  // turn of the head on the chest, never allowed to jump
  Real twist_ = 0.0;
  Real baseX_ = 0.0, baseZ_ = 0.0;
  Real dip_ = 0.0;  // vertical extras of the last frame (landing dip, knee bend, stagger), metres

  // Actions.
  Action action_ = Action::None;
  Real actionTime_ = 0.0, actionLength_ = 0.0;
  Real rate_ = 1.0;
  const Clip* clip_ = nullptr;
  ClipAction def_;
  Real clipT_ = 0.0, clipEnd_ = 0.0, clipYaw_ = 0.0;
  bool clipLoops_ = false, clipUpper_ = false;
  std::size_t meleeCount_ = 0;
  bool faceUp_ = true;

  // Tipped-over shapes.
  Weights w_{};
  Shape shape_{};
  Real dir_ = 0.0, psi_ = 0.0, psiV_ = 0.0;
  int push_ = -1;  // the leg that drives a dive off the floor; -2 = to be chosen
  Real riseLength_ = 0.6, riseFrom_ = 0.15;
  bool rose_[2] = {};
  bool armed_ = true;

  // A hand on the floor while getting up.
  int plant_ = -1;    // 0 left, 1 right, 2 both
  unsigned planted_ = 0;  // bit per side: hands on the floor, kept until they have let go
  Spring plantW_;
  float plantX_ = 0.0f, plantZ_ = 0.0f;
  Real plantDir_ = 0.0;
  Quat plantQ_[2];
  Hinge plantElbow_[2];

  // Ragdoll handover.
  bool ragdoll_ = false;
  Vec3 ragHips_;
  Real ragYaw_ = 0.0;
  bool anchored_ = false;
  Real anchorX_ = 0.0, anchorZ_ = 0.0, anchorYaw_ = 0.0;

  // Hits: per-bone rotation springs (world axes), hips push, aim thrown off.
  Vec3 bend_[kBoneCount], bendV_[kBoneCount], add_[kBoneCount];
  bool flinching_ = false;
  Spring hipX_, hipY_, hipZ_, offYaw_, offPitch_, torsoPitch_, torsoYaw_;
  Real hitX_ = 0.0, hitZ_ = -1.0;
  bool staggering_ = false;
  Spring staggerW_;
  Real staggerX_ = 0.0, staggerZ_ = -1.0;
  Vec3d wind_;

  /// Being pushed up out of the floor takes a few frames, never one: trunk, legs.
  float held_[2] = {};
  /// How fast a leg joint may turn (rad/s): held down while two plans are being blended, then let go again gradually.
  Real pace_ = 42.0;
};

}  // namespace sb
