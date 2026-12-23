#pragma once
// The 22-bone rig (content/rig.json), forward kinematics and the two-bone limb solve.

#include <string>

#include "sb/Animator.h"

namespace sb {

/// A shoulder-elbow-wrist or hip-knee-ankle chain with its rest frames.
struct Limb {
  int a = 0, b = 0, c = 0;
  Real l1 = 0.0, l2 = 0.0;
  /// Rest frame (bone direction, hinge axis) of the upper and the lower bone.
  Quat f1, f2;
  /// Share of the length over which it eases into full stretch.
  Real soft = 0.0;
};

struct Rig {
  int parent[kBoneCount] = {};
  /// Bind-pose joints, model space.
  Vec3 rest[kBoneCount];
  /// Offset from the parent's joint in the bind pose (root: its own joint).
  Vec3 offset[kBoneCount];
  /// Left, right.
  Limb arm[2];
  Limb leg[2];
  Real toeHeight = 0.0;
  Real legLength = 0.0;

  bool load(const Json& json, std::string& error);
  /// World transforms from parent-relative rotations; p[0] and q[0] (the hips) must be set already.
  void forward(const Quat* local, Vec3* p, Quat* q, int from = 1, int to = kBoneCount) const;
  /// The same offsets carried by world rotations that are known already.
  void joints(Vec3* p, const Quat* q, int from, int to) const;
};

/// Bone of a side: arms and legs of the right come this many places after the left.
constexpr int upperArm(int side) { return side ? Bone::UpperArmR : Bone::UpperArmL; }
constexpr int hand(int side) { return side ? Bone::HandR : Bone::HandL; }
constexpr int thigh(int side) { return side ? Bone::ThighR : Bone::ThighL; }

/// Two-bone solve. The joint `m.a` stays where it is, the end goes to `target` as far as it reaches (it eases into full
/// stretch, so the joint never snaps straight), the middle joint points towards `pole`, a direction. Writes the world
/// position of b and c and the world rotation of a and b.
void solveLimb(const Limb& m, Vec3* p, Quat* q, const Vec3d& target, const Vec3d& pole);

/// Memory for an elbow or knee direction. Last frame's direction is carried along as the limb swings, then turned round
/// the limb towards where it wants to be, only so fast: it travels, it never flips. Kept in the axes of the body part the
/// limb hangs from.
class Hinge {
 public:
  void reset() { live_ = false; }
  /// `reach`: unit direction of the limb, `wanted`: where the middle joint should point (any length), both in the world.
  /// `out`: the direction to use. Returns the turn still to go, radians.
  Real steer(Vec3& out, const Quat& frame, const Vec3d& reach, const Vec3d& wanted, Real dt, Real fastest = 13.0);
  /// The direction was overruled (floor, pose): remember this one instead.
  void seed(const Quat& frame, const Vec3d& reach, const Vec3d& elbow);

 private:
  Vec3 reach_;  // limb direction
  Vec3 elbow_;  // middle joint, square to it
  bool live_ = false;
};

}  // namespace sb
