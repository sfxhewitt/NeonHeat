#include "sb/Animator.h"

#include <algorithm>
#include <initializer_list>
#include <vector>

#include "anim/BodyAnimator.h"

namespace sb {

/* ------------------------------------------------------------ library */

AnimLibrary::AnimLibrary() : data_(new AnimData()) {}
AnimLibrary::~AnimLibrary() = default;

namespace {
bool readJson(const AnimSources::Text& text, const char* file, Json& out, std::string& error) {
  std::string why;
  if (text.data && Json::parse(text.data, text.size, out, &why)) return true;
  error = std::string(file) + ": " + (text.data ? why : "not given");
  return false;
}
}  // namespace

bool AnimLibrary::load(const AnimSources& files, std::string* error) {
  std::string why;
  Json rig, tune, clips;
  AnimData& d = *data_;
  ready_ = readJson(files.rig, "rig.json", rig, why) && readJson(files.tune, "anim.json", tune, why) && readJson(files.clips, "clips.json", clips, why);
  if (ready_ && !files.bin.data) {
    ready_ = false;
    why = "clips.bin: not given";
  }
  ready_ = ready_ && d.rig.load(rig, why) && d.bank.load(clips, files.bin.data, files.bin.size, d.rig, why) && d.tune.load(tune, d.bank, why);
  for (const char* name : {"Idle_Loop", "Crouch_Idle_Loop", "Jump_Loop"})
    if (ready_ && !d.bank.find(name)) {
      ready_ = false;
      why = std::string("clips.json: no clip \"") + name + "\"";
    }
  if (error) *error = why;
  return ready_;
}

bool AnimLibrary::retune(const char* text, std::size_t size, std::string* error) {
  std::string why;
  Json json;
  Tuning fresh;
  const bool ok = readJson(AnimSources::Text{text, size}, "anim.json", json, why) && fresh.load(json, data_->bank, why);
  // Copied into place: live animators hold on to the addresses of their holds.
  if (ok) data_->tune = fresh;
  if (error) *error = why;
  return ok;
}

/* ------------------------------------------------------------ animator */

Animator::Animator(const AnimLibrary& library, Style style, const Json* model) : body_(new BodyAnimator(library.data(), style, model)) {}
Animator::~Animator() = default;
Animator::Animator(Animator&&) noexcept = default;

void Animator::update(const AnimInput& in) { body_->update(in); }
void Animator::play(Action action, Real speed, Facing facing) { body_->play(action, speed, facing); }
void Animator::recoil(Real strength, Hands hands) { body_->recoil(strength, hands); }
void Animator::startReload(Real seconds) { body_->startReload(seconds); }
void Animator::flinch(int bone, const Vec3d& dir, Real force) { body_->flinch(bone, dir, force); }
void Animator::fromRagdoll(const Vec3* p, const Quat* q, bool faceUp) { body_->fromRagdoll(p, q, faceUp); }
void Animator::updateExtras(const Vec3* p, const Quat* q, Real dt, const Vec3d& wind) { body_->updateExtras(p, q, dt, wind); }
void Animator::setSupport(const Vec3d* local) { body_->setSupport(local); }
void Animator::setHold(HoldId hold) { body_->setHold(hold); }
void Animator::setWind(const Vec3d& wind) { body_->setWind(wind); }
void Animator::reset() { body_->reset(); }

int Animator::boneCount() const { return static_cast<int>(body_->p().size()); }
int Animator::boneParent(int bone) const { return bone < kBoneCount ? body_->data().rig.parent[bone] : body_->chains().parent(bone - kBoneCount); }
const char* Animator::boneName(int bone) const { return bone < kBoneCount ? coreBoneName(bone) : body_->chains().name(bone - kBoneCount).c_str(); }
Vec3 Animator::boneRest(int bone) const { return bone < kBoneCount ? body_->data().rig.rest[bone] : body_->chains().rest(bone - kBoneCount); }
const Vec3* Animator::positions() const { return body_->p().data(); }
const Quat* Animator::rotations() const { return body_->q().data(); }

void Animator::localPose(Vec3& hips, Quat* out, int count) const {
  const std::vector<Quat>& q = body_->q();
  hips = body_->p()[0];
  for (int b = 0; b < std::min(count, boneCount()); ++b) {
    const int up = boneParent(b);
    out[b] = up < 0 ? q[static_cast<std::size_t>(b)] : relativeTo(q[static_cast<std::size_t>(up)], q[static_cast<std::size_t>(b)]);
  }
}
void Animator::localPose(Vec3& hips, Quat* out, int count, const Vec3d& origin, Real yaw) const {
  localPose(hips, out, count);
  const Quat facing = yawTurn(yaw);
  hips = unrotate(facing, hips - origin);
  if (count > 0) out[0] = relativeTo(facing, out[0]);
}

void Animator::localTransforms(Vec3* p, Quat* out, int count, const Vec3d& origin, Real yaw) const {
  if (count <= 0) return;
  localPose(p[0], out, count, origin, yaw);
  for (int b = 1; b < std::min(count, boneCount()); ++b) {
    const std::size_t up = static_cast<std::size_t>(boneParent(b));
    p[b] = unrotate(body_->q()[up], body_->p()[static_cast<std::size_t>(b)] - body_->p()[up]);
  }
}

void Animator::weaponSocket(Side side, Vec3& p, Quat& q) const {
  const Grasp& g = body_->gun(side == Side::Left ? 0 : 1);
  p = g.p;
  q = g.q;
}
Action Animator::action() const { return body_->action(); }
Real Animator::actionTime() const { return body_->actionTime(); }
Real Animator::actionLength() const { return body_->actionLength(); }
bool Animator::down() const { return body_->down(); }
const Footfall& Animator::footfall(Side side) const { return body_->footfall(side == Side::Left ? 0 : 1); }

}  // namespace sb
