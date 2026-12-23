#pragma once
// The coat (and any other hanging chains): particles in world space with drag, weight, a memory of the cut, seams to the
// neighbouring chains and capsules for the legs. Works the same whether the animator or a ragdoll owns the body.

#include <string>
#include <vector>

#include "anim/Tuning.h"

namespace sb {

class Chains {
 public:
  /// `model`: characters/<id>.json with "extraBones" and "chains", or null.
  Chains(const AnimData& data, const Json* model);

  int count() const { return static_cast<int>(bones_.size()); }
  const std::string& name(int extra) const { return bones_[static_cast<std::size_t>(extra)].name; }
  int parent(int extra) const { return bones_[static_cast<std::size_t>(extra)].parent; }
  const Vec3& rest(int extra) const { return bones_[static_cast<std::size_t>(extra)].rest; }

  /// Forget the motion: hang the coat in its rest shape on the next step.
  void reset() { ready_ = false; }
  /// p, q: world pose, core bones in, extra bones out. `ground`: height of the floor, or far below for none.
  void step(Vec3* p, Quat* q, Real dt, const Vec3d& wind, Real ground);

 private:
  struct ExtraBone {
    std::string name;
    int parent = 0;  // pose index
    Vec3 rest;
    bool stiff = true;  // hangs from no chain: carried stiffly
  };
  struct Chain {
    std::vector<int> bones;  // pose indices
    int first = 0;           // first particle
    int n = 0;               // particles = bones + tip
    int parent = 0;          // core bone the first joint hangs from
    Real phase = 0.0;
    int left = -1, right = -1;  // neighbouring chains, -1 = open edge
    Real edge = 0.0;            // open front edge: +1 on the left, -1 on the right, else 0
    Vec3 pin;                   // pinned joint last frame
  };
  struct Particle {
    Vec3 x, v, old;
    Vec3 rest;        // model space
    float len = 0.0f;  // to the joint above
    float hem = 0.0f;  // rest distance to the same joint of the left neighbour
    Quat frame;        // rest frame of the bone that starts here
    Vec3 across;       // rest direction along the hem
  };
  /// Leg capsule for one sub-step.
  struct Capsule {
    Vec3 a, axis;
    float perSquare = 0.0f, radius = 0.0f, taper = 0.0f;
  };

  Particle& at(int k) { return particles_[static_cast<std::size_t>(k)]; }
  const Particle& at(int k) const { return particles_[static_cast<std::size_t>(k)]; }
  Vec3 lateral(const Chain& c, int k, Vec3 Particle::*where) const;
  Vec3 carried(const Vec3* p, const Quat* q, int bone, const Vec3& rest) const;
  void keepLength(int k);
  void seam(int a, int b, Real least, Real most);
  void outside(int k, Real edge, const Vec3& left);
  void between(int a, int b);
  void below(int k);
  bool wayOut(const Capsule& c, const Vec3d& x, Vec3& out) const;
  void simulate(const Vec3* p, const Quat* q, Real dt, const Vec3d& wind, Real ground);
  void dress(Vec3* p, Quat* q);

  const AnimData* d_;
  std::vector<ExtraBone> bones_;
  std::vector<Chain> chains_;
  std::vector<Particle> particles_;
  static constexpr int kCapsules = 5;
  Capsule capsules_[kCapsules];
  Vec3 hipsWas_;
  Quat hipsTurnWas_;
  bool ready_ = false;
  Real clock_ = 0.0;
  Real wave_ = 0.0;  // phase of the ripple: runs faster in fast air, never jumps
};

}  // namespace sb
