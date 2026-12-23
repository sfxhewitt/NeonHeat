#pragma once
// Bodies in motion: turns what a character is doing this frame into the pose of its 22 bones, plus any coat bones.
//
// Once, at start-up (memory buffers in, no file access here):
//
//   sb::AnimLibrary library;
//   sb::AnimSources files;
//   files.rig   = {rigText,   rigLength};      // content/rig.json
//   files.tune  = {animText,  animLength};     // content/anim.json
//   files.clips = {clipsText, clipsLength};    // public/assets/anim/clips.json
//   files.bin   = {clipsBin,  binLength};      // public/assets/anim/clips.bin
//   std::string why;
//   if (!library.load(files, &why)) { ...report why... }
//
// Per character. The library must outlive its animators and stay at the same address:
//
//   sb::Json model;                            // public/assets/characters/runner.json
//   sb::Json::parse(text, length, model);
//   sb::Animator body(library, sb::Style::Runner, &model);   // model may be null: no coat
//
// Per frame:
//
//   sb::AnimInput in;
//   in.dt = dt;  in.pos = feet;  in.vel = velocity;  in.yaw = facing;  in.grounded = true;
//   in.weapon = sb::Weapon::Twins;  in.aiming = 1;  in.aimYaw = yaw;  in.aimPitch = pitch;
//   body.update(in);
//
// Read the pose, either way:
//
//   // World transform of every bone. In the bind (T) pose every rotation is identity, so the skinning matrix of bone b
//   // is Translate(p[b]) * Rotate(q[b]) * Translate(-restHead[b]).
//   const sb::Vec3* p = body.positions();
//   const sb::Quat* q = body.rotations();
//
//   // Or rotations relative to the parent bone and to the bind pose, the way the clips store them, and the place of the
//   // hips. Entry 0 is the hips' own rotation in the space asked for: here, seen from an actor standing at `feet` and
//   // turned by `yaw`.
//   sb::Vec3 hips;
//   sb::Quat local[64];
//   body.localPose(hips, local, body.boneCount(), feet, yaw);
//
//   // Rotations alone are not quite the whole pose. The arms are rolled about their own length after they were bent, and
//   // the bones lie about a degree off that axis, so elbows and wrists put together from rotations only are a tenth of a
//   // millimetre out on average and up to 12 mm in a wild swing. Guns sit in the hands as the world transforms have
//   // them. For the exact pose use those, or the parent-relative joints too:
//   sb::Vec3 joints[64];
//   body.localTransforms(joints, local, body.boneCount(), feet, yaw);
//
// Units and axes are the browser game's: metres, +Y up, right-handed, facing +Z, left +X, radians, pitch > 0 looks up.
// The engine layer converts.
//
// No shared mutable state: different animators may be updated on different threads at once, as long as nobody is inside
// AnimLibrary::load or retune. update() does not allocate.

#include <cstddef>
#include <memory>
#include <string>

#include "sb/Api.h"
#include "sb/Json.h"
#include "sb/Math.h"
#include "sb/Quat.h"

namespace sb {

constexpr int kBoneCount = 22;
/// Order of the core bones everywhere. Coat bones follow in the order of the model's "extraBones".
namespace Bone {
enum Id : int {
  Hips, Spine1, Spine2, Spine3, Neck, Head,
  ClavL, UpperArmL, ForearmL, HandL, ClavR, UpperArmR, ForearmR, HandR,
  ThighL, CalfL, FootL, ToeL, ThighR, CalfR, FootR, ToeR,
};
}
/// Name of a core bone as content/rig.json spells it ("uarm_l").
SLOWBURNCORE_API const char* coreBoneName(int bone);

enum class Weapon { None, Twins, Hornet, Loudhailer, Longshot, Shunt };
/// How a weapon is held. `ByWeapon` goes by AnimInput::weapon; `None` = bare hands whatever the input says.
enum class HoldId { ByWeapon, None, Twins, Pistol, Smg, Shotgun, Rifle, Cannon };
/// Whose body language, by model id.
enum class Style { Runner, Scrapper, Chorister, Guard, Heavy, Boss };
enum class Action { None, Dive, DiveLand, Roll, GetUp, Knockdown, Stagger, Melee, Throw, Slide, Dance, Talk, Crouch, Cower, Vault };
enum class Side { Left, Right };
enum class Hands { Left, Right, Both };
/// Which way up a body lies: on its back is Up. Auto: worked out from what it was doing (knock-downs land on the back).
enum class Facing { Auto, Up, Down };

/// "runner", "guard"... to a style; false if there is no such model.
SLOWBURNCORE_API bool styleFromName(const char* name, Style& out);

struct AnimInput {
  Real dt = 0.0;       // the actor's own clock; clamped to 1/20 s
  Vec3d pos;           // feet
  Real yaw = 0.0;      // body facing
  Vec3d vel;           // world space, m/s of the actor's clock
  bool grounded = true;
  Real aiming = 0.0;   // 0..1: weapon up
  Real aimYaw = 0.0;   // world
  Real aimPitch = 0.0;
  Weapon weapon = Weapon::None;
  Real crouch = 0.0;   // 0..1
  Vec3d diveDir{0.0, 0.0, 1.0};  // unit, world
  Real diveT = 0.0;    // take-off (0) to touch-down (1)
};

struct AnimSources {
  struct Text {
    const char* data = nullptr;
    std::size_t size = 0;
  };
  Text rig, tune, clips;
  struct Bytes {
    const void* data = nullptr;
    std::size_t size = 0;
  } bin;
};

struct AnimData;
/// Rig, tuning and clips, read once and shared by every animator.
class AnimLibrary {
 public:
  SLOWBURNCORE_API AnimLibrary();
  SLOWBURNCORE_API ~AnimLibrary();
  AnimLibrary(const AnimLibrary&) = delete;
  AnimLibrary& operator=(const AnimLibrary&) = delete;

  /// False, with the reason, when a file is damaged or a number is missing; the library is then not usable.
  SLOWBURNCORE_API bool load(const AnimSources& files, std::string* error = nullptr);
  /// Reads content/anim.json again (tuning by hand); live animators pick it up on their next update. Keeps the old
  /// numbers on failure.
  SLOWBURNCORE_API bool retune(const char* text, std::size_t size, std::string* error = nullptr);
  bool ready() const { return ready_; }
  const AnimData& data() const { return *data_; }

 private:
  std::unique_ptr<AnimData> data_;
  bool ready_ = false;
};

/// A foot that came down during the last update: for sounds and splashes.
struct Footfall {
  bool fell = false;
  Vec3 pos;           // toe, at floor height
  Real speed = 0.0;   // how hard, m/s of ground speed
};

class BodyAnimator;
class Animator {
 public:
  /// `model`: the parsed characters/<id>.json, read only here, for its coat ("extraBones" and "chains"). Null = none.
  /// Needs a library that is ready().
  SLOWBURNCORE_API Animator(const AnimLibrary& library, Style style, const Json* model = nullptr);
  SLOWBURNCORE_API ~Animator();
  SLOWBURNCORE_API Animator(Animator&&) noexcept;
  Animator(const Animator&) = delete;
  Animator& operator=(const Animator&) = delete;
  Animator& operator=(Animator&&) = delete;

  // ---- drive it
  SLOWBURNCORE_API void update(const AnimInput& in);
  /// `faceUp` matters to Knockdown and GetUp only.
  SLOWBURNCORE_API void play(Action action, Real speed = 1.0, Facing facing = Facing::Auto);
  SLOWBURNCORE_API void recoil(Real strength, Hands hands);
  SLOWBURNCORE_API void startReload(Real seconds);
  /// A living body takes a hit: springs push the bone, the spine and the head. `dir`: the way the bullet flies.
  SLOWBURNCORE_API void flinch(int bone, const Vec3d& dir, Real force);
  /// Blend from a ragdoll's last pose (22 world transforms) into a get-up. The next update's `pos` is where it will stand.
  SLOWBURNCORE_API void fromRagdoll(const Vec3* p, const Quat* q, bool faceUp);
  /// While a ragdoll owns the core bones: takes its 22 world transforms and moves only the coat. The result, core bones
  /// included, is in positions() and rotations().
  SLOWBURNCORE_API void updateExtras(const Vec3* p, const Quat* q, Real dt, const Vec3d& wind);

  /// Where the off hand holds the weapon, weapon axes (+Z barrel, +Y up). Null = the hold's own default.
  SLOWBURNCORE_API void setSupport(const Vec3d* local);
  /// Hold something the input cannot name (a foe's pistol or cannon).
  SLOWBURNCORE_API void setHold(HoldId hold);
  /// Air the coat hangs in, m/s.
  SLOWBURNCORE_API void setWind(const Vec3d& wind);
  /// Start afresh on the next update: no blending from the last pose (spawns, teleports).
  SLOWBURNCORE_API void reset();

  // ---- read it
  SLOWBURNCORE_API int boneCount() const;  // core and coat
  SLOWBURNCORE_API int boneParent(int bone) const;  // -1 for the hips
  SLOWBURNCORE_API const char* boneName(int bone) const;
  /// Bind-pose joint, model space.
  SLOWBURNCORE_API Vec3 boneRest(int bone) const;
  SLOWBURNCORE_API const Vec3* positions() const;
  SLOWBURNCORE_API const Quat* rotations() const;
  /// Parent-relative rotations (relative to the bind pose) and the hips' place; `count` = room in `rotations`.
  /// Without an origin, entry 0 and the hips are in the world.
  SLOWBURNCORE_API void localPose(Vec3& hips, Quat* rotations, int count) const;
  SLOWBURNCORE_API void localPose(Vec3& hips, Quat* rotations, int count, const Vec3d& origin, Real yaw) const;
  /// The same with every joint's place in its parent's axes: what a bone's local transform is in an engine. Exact.
  SLOWBURNCORE_API void localTransforms(Vec3* p, Quat* q, int count, const Vec3d& origin, Real yaw) const;
  /// The weapon in a hand: world position of its grip and rotation (+Z = barrel, +Y = up). Two-handed ones are in the right.
  SLOWBURNCORE_API void weaponSocket(Side side, Vec3& p, Quat& q) const;

  SLOWBURNCORE_API Action action() const;
  /// Seconds into the current action, and its length (0 = loops or waits).
  SLOWBURNCORE_API Real actionTime() const;
  SLOWBURNCORE_API Real actionLength() const;
  /// Off its feet: diving, sliding on the floor, knocked down.
  SLOWBURNCORE_API bool down() const;
  SLOWBURNCORE_API const Footfall& footfall(Side side) const;

 private:
  std::unique_ptr<BodyAnimator> body_;
};

}  // namespace sb
