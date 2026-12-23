#include "anim/BodyAnimator.h"

#include <algorithm>
#include <cmath>
#include <initializer_list>

namespace sb {

namespace {
/// Points that hold a lying body off the floor.
struct Prop {
  int bone;
  Vec3d rest;  // model space
  Real radius;
};
const Prop kProps[] = {
    {Bone::Hips, {0.0, 0.94, -0.02}, 0.1},        {Bone::Hips, {0.07, 0.93, -0.03}, 0.095},        {Bone::Hips, {-0.07, 0.93, -0.03}, 0.095},
    {Bone::Spine1, {0.0, 1.12, 0.01}, 0.1},       {Bone::Spine3, {0.08, 1.38, -0.01}, 0.11},       {Bone::Spine3, {-0.08, 1.38, -0.01}, 0.11},
    {Bone::UpperArmL, {0.2, 1.44, -0.065}, 0.06}, {Bone::UpperArmR, {-0.2, 1.44, -0.065}, 0.06}, {Bone::Head, {0.0, 1.69, 0.005}, 0.1},
};
/// How a bend is shared along the spine.
constexpr Real kSpineShare[3] = {0.28, 0.34, 0.38};
/// Least height of knee, ankle and toe above the floor.
constexpr Real kClearance[4] = {0.0, 0.062, 0.056, 0.022};
/// Bones above the legs.
constexpr int kTrunkEnd = Bone::ThighL;

constexpr int kNoKey = -2;  // before the first update: any weapon, even none, is news
/// Weapons and forced holds in one numbering. The twins share a number: they are the same thing held the same way.
int keyOf(Weapon w) { return static_cast<int>(w) - 1; }
int keyOf(HoldId h) { return h == HoldId::None ? -1 : h == HoldId::Twins ? 0 : 10 + static_cast<int>(h) - static_cast<int>(HoldId::Twins); }

/// The joint a bone points at, for turning hits into bends; -1 at the ends of limbs.
int childOf(int b) { return b == Bone::Head || b == Bone::HandL || b == Bone::HandR || b == Bone::ToeL || b == Bone::ToeR ? -1 : b + 1; }

bool usable(const AnimInput& in) {
  return isFinite(in.dt) && isFinite(in.pos) && isFinite(in.yaw) && isFinite(in.vel) && isFinite(in.aiming) && isFinite(in.aimYaw) && isFinite(in.aimPitch) &&
         isFinite(in.crouch) && isFinite(in.diveDir) && isFinite(in.diveT);
}
}  // namespace

void Track::step(Real target, Real targetV, Real rate, Real dt, Real fastest) {
  if (dt <= 0.0) return;
  // The gap is measured against where the target was when this step began: no lag behind a steady pan.
  const Real e = angleDelta(target - targetV * dt, x), r = v - targetV, b = r + rate * e, k = std::exp(-rate * dt);
  const Real next = targetV + (r - rate * b * dt) * k, d = angleDelta(x, target + (e + b * dt) * k), most = fastest * dt;
  x += clamp(d, -most, most);
  v = clamp(next, -fastest, fastest);
}

BodyAnimator::BodyAnimator(const AnimData& data, Style style, const Json* model)
    : d_(&data),
      style_(style),
      legs_(data, data.tune.styles[static_cast<int>(style)].walk),
      arms_(data),
      chains_(data, model),
      idleClip_(data.bank.find("Idle_Loop")),
      lowClip_(data.bank.find("Crouch_Idle_Loop")),
      jumpClip_(data.bank.find("Jump_Loop")),
      holdKey_(kNoKey),
      wind_(data.tune.coat.wind) {
  const std::size_t n = static_cast<std::size_t>(kBoneCount + chains_.count());
  p_.resize(n);
  q_.resize(n);
  for (std::size_t b = 0; b < static_cast<std::size_t>(kBoneCount); ++b) p_[b] = data.rig.rest[b];
  // Nothing has been shown yet. All-zero rotations mean just that: no gap to close and no leg to hold back on the first frame.
  for (int b = 0; b < kBoneCount; ++b) was_.q[b] = before_.q[b] = legWas_[b] = Quat{0.0f, 0.0f, 0.0f, 0.0f};
}

void BodyAnimator::setSupport(const Vec3d* local) {
  arms_.hasSupport = local != nullptr;
  if (local) arms_.support = *local;
}
void BodyAnimator::reset() {
  started_ = false;
  action_ = Action::None;
  actionTime_ = actionLength_ = 0.0;
  mode_ = Mode::Ground;
}
bool BodyAnimator::down() const {
  return mode_ == Mode::Dive || mode_ == Mode::Land || mode_ == Mode::Fall || (mode_ == Mode::Clip && action_ == Action::Knockdown);
}

/* ------------------------------------------------------------ actions */

void BodyAnimator::play(Action action, Real speed, Facing facing) {
  const Mode was = mode_;
  const bool lying = was == Mode::Land || was == Mode::Dive || (was == Mode::Fall && !faceUp_) || (was == Mode::Rise && actionTime_ < riseLength_ * 0.4);
  if (action == Action::None && (was == Mode::Land || was == Mode::Dive || was == Mode::Fall)) action = Action::GetUp;
  action_ = action;
  actionTime_ = actionLength_ = 0.0;
  rate_ = speed;
  staggering_ = false;
  const ActionTuning& a = d_->tune.actions;
  switch (action) {
    case Action::None:
    case Action::Crouch:
    case Action::Cower:
      toGround(0.12);
      break;
    case Action::Dive:
      mode_ = Mode::Dive;
      cut(0.07);
      psi_ = body_;
      psiV_ = 0.0;
      push_ = -2;
      break;
    case Action::DiveLand:
      if (was != Mode::Dive) {
        psi_ = body_;
        psiV_ = 0.0;
      }
      mode_ = Mode::Land;
      cut(0.07);
      push_ = -1;
      freeLegs();
      break;
    case Action::GetUp: {
      if (was == Mode::Ground && !ragdoll_) {  // already up
        action_ = Action::None;
        break;
      }
      const bool up = facing == Facing::Auto ? !lying && faceUp_ : facing == Facing::Up;
      if (lying || !up) rise(speed, !lying);
      else startClip(a.getup, speed);
      break;
    }
    case Action::Knockdown:
      faceUp_ = facing != Facing::Down;
      if (faceUp_) {
        startClip(a.knockdown, speed);
        break;
      }
      mode_ = Mode::Fall;
      cut(0.08);
      dir_ = psi_ = body_;
      psiV_ = 0.0;
      push_ = -1;
      actionLength_ = 0.75 / speed;
      freeLegs();
      break;
    case Action::Stagger:
      toGround(0.08);
      staggering_ = true;
      staggerX_ = hitX_;
      staggerZ_ = hitZ_;
      actionLength_ = d_->tune.stagger.time / speed;
      break;
    case Action::Melee: startClip(a.melee[meleeCount_++ % a.melee.size()], speed); break;
    case Action::Vault: startClip(a.vault, speed); break;
    case Action::Roll: startClip(a.roll, speed); break;
    case Action::Slide: startClip(a.slide, speed); break;
    case Action::Throw: startClip(a.throwing, speed); break;
    case Action::Dance: startClip(a.dance, speed); break;
    case Action::Talk: startClip(a.talk, speed); break;
  }
}

void BodyAnimator::toGround(Real blend) {
  if (mode_ == Mode::Ground) return;
  mode_ = Mode::Ground;
  clip_ = nullptr;
  cut(blend);
}
void BodyAnimator::freeLegs() {
  for (int s = 0; s < 2; ++s)
    if (!legFree_[s]) legFree_[s] = legCut_[s] = true;
}
void BodyAnimator::startClip(const ClipAction& def, Real speed) {
  mode_ = Mode::Clip;
  def_ = def;
  clip_ = def.clip;
  clipT_ = def.from;
  clipLoops_ = def.to <= 0.0;
  clipEnd_ = clipLoops_ ? clip_->length : std::min(def.to, clip_->length);
  rate_ = speed * def.rate;
  actionLength_ = clipLoops_ || action_ == Action::Slide ? 0.0 : (clipEnd_ - def.from) / rate_;
  clipYaw_ = def.alongPath && speed_ > 0.4 ? pathYaw_ : body_;
  cut(def.blend);
}
/// From lying to standing without a clip. `slow`: hurt, both hands on the floor.
void BodyAnimator::rise(Real speed, bool slow) {
  const RecoverTuning& r = d_->tune.recover;
  mode_ = Mode::Rise;
  action_ = Action::GetUp;
  riseLength_ = (slow ? r.slow : r.time) / speed;
  actionLength_ = riseLength_;
  rose_[0] = rose_[1] = false;
  riseFrom_ = std::max(0.1, static_cast<Real>(base_.hips.y));
  armed_ = !slow;
  push_ = -1;
  freeLegs();
  cut(0.07);
  // The hand that pushes off: the lower one, or the left when flat.
  plant_ = slow ? 2 : w_[2] > 0.4 ? 1 : w_[3] > 0.6 ? -1 : 0;
}

void BodyAnimator::recoil(Real strength, Hands hands) {
  const RecoilTuning& r = d_->tune.recoil;
  const Real k = strength * style().recoil, s = hands == Hands::Left ? 1.0 : hands == Hands::Right ? -1.0 : 0.0;
  const bool two = hold_ && !dualHold();
  // Not random, just never the same twice running.
  const Real jitter = std::sin(clock_ * 91.7) * 0.6 + (hands == Hands::Left ? 0.5 : -0.5);
  if (hands != Hands::Right && !two) arms_.fire(k, 0, jitter, two);
  if (hands != Hands::Left || two) arms_.fire(k, 1, jitter, two);
  torsoPitch_.kick(r.torsoPitch * kDegree * k * (two ? 1.25 : 1.0), r.bodyRate);
  torsoYaw_.kick(-s * r.torsoYaw * kDegree * k * (two ? 1.4 : 1.0), r.bodyRate);
}
void BodyAnimator::startReload(Real seconds) {
  arms_.reload = 0.0;
  reloadLength_ = std::max(0.1, seconds);
}

void BodyAnimator::flinch(int bone, const Vec3d& dir, Real force) {
  const FlinchTuning& f = d_->tune.flinch;
  const Real k = force * style().flinch, w = f.rate;
  const Vec3d d = dir * (1.0 / std::max(1e-6, length(dir)));
  const Real level = flat(d.x, d.z);
  if (level > 0.2) {
    hitX_ = d.x / level;
    hitZ_ = d.z / level;
  }
  flinching_ = true;
  // Turn of a bone pushed along d: axis = bone direction x push.
  const auto turn = [&](int b, Real degrees) {
    const int c = childOf(b);
    const std::size_t own = static_cast<std::size_t>(b);
    const Vec3 along = c < 0 ? rotate(q_[own], Vec3d{0.0, 0.12, 0.0}) : Vec3(p_[static_cast<std::size_t>(c)] - p_[own]);
    const Vec3d unit = along * (1.0 / std::max(1e-4, length(along)));
    bendV_[b] = bendV_[b] + cross(unit, d) * (degrees * kDegree * k * w * kE * 0.72);
  };
  const int b = std::max(0, std::min(kBoneCount - 1, bone)), up = d_->rig.parent[b];
  const bool trunkHit = b <= Bone::Spine3 || b == Bone::ClavL || b == Bone::ClavR, headHit = b == Bone::Neck || b == Bone::Head;
  turn(b, f.bone * (trunkHit ? 0.35 : headHit ? 0.9 : 1.0));
  if (up > 0) turn(up, f.parent * (trunkHit ? 0.6 : 1.0));
  for (int s = Bone::Spine1; s <= Bone::Spine3; ++s) turn(s, f.spine * (headHit ? 0.35 : trunkHit ? 1.0 : 0.55));
  if (trunkHit) {  // the head whips the other way
    turn(Bone::Neck, -f.head * 0.4);
    turn(Bone::Head, -f.head * 0.6);
  }
  // A hit off the centre line also twists the chest.
  const Real off = b >= Bone::ClavL && b <= Bone::HandL ? 1.0 : b >= Bone::ClavR && b <= Bone::HandR ? -1.0 : 0.0;
  if (off != 0.0) {
    arms_.knock(off > 0.0 ? 0 : 1, Vec3d{d.x * f.hand * k, (d.y + 0.25) * f.hand * k, d.z * f.hand * k});
    const Real forward = std::sin(body_) * d.x + std::cos(body_) * d.z;
    Vec3& v = bendV_[Bone::Spine3];
    v.y = static_cast<float>(v.y - off * forward * f.spine * 1.6 * kDegree * k * w * kE * 0.7);
  }
  hipX_.kick(d.x * f.hips * k, w);
  hipZ_.kick(d.z * f.hips * k, w);
  hipY_.kick(-f.drop * k * (b >= Bone::ThighL ? 2.4 : 1.0), w);
  const Real side = std::sin(gunYaw_.x) * d.z - std::cos(gunYaw_.x) * d.x;
  offYaw_.kick((-side * 1.2 + 0.4 * std::sin(clock_ * 57.0)) * f.aim * kDegree * k, w);
  offPitch_.kick((off != 0.0 || headHit ? 1.3 : 0.8) * f.aim * kDegree * k, w);
}

/* ------------------------------------------------------------ ragdoll handover */

void BodyAnimator::fromRagdoll(const Vec3* p, const Quat* q, bool faceUp) {
  was_.q[0] = q[0];
  for (int b = 1; b < kBoneCount; ++b) was_.q[b] = relativeTo(q[d_->rig.parent[b]], q[b]);
  for (int b = 0; b < kBoneCount; ++b) before_.q[b] = legWas_[b] = was_.q[b];
  ragHips_ = p[0];
  // Heading of the lying body: on its back the head points away from where it will face, on its front towards it.
  const Vec3d spine = p[Bone::Neck] - p[0];
  Real yaw = std::atan2(spine.x, spine.z);
  if (flat(spine.x, spine.z) < 0.12) {
    const Vec3 ahead = rotate(q[0], Vec3d{0.0, 0.0, 1.0});
    yaw = std::atan2(static_cast<Real>(ahead.x), static_cast<Real>(ahead.z));
  } else if (faceUp) {
    yaw += kPi;
  }
  ragYaw_ = yaw;
  started_ = true;
  ragdoll_ = true;
  inertia_.clear();
  legFree_[0] = legFree_[1] = true;
  faceUp_ = faceUp;
  body_ = dir_ = psi_ = yaw;
  psiV_ = 0.0;
  w_ = Weights{1.0f, 0.0f, 0.0f, 0.0f};
  base_.hips.y = 0.15f;
  mode_ = Mode::Ground;
  play(Action::GetUp, 1.0, faceUp ? Facing::Up : Facing::Down);
  cutBlend_ = 0.13;
}

void BodyAnimator::updateExtras(const Vec3* p, const Quat* q, Real dt, const Vec3d& wind) {
  Real lowest = p[0].y;
  for (int b = 0; b < kBoneCount; ++b) {
    p_[static_cast<std::size_t>(b)] = p[b];
    q_[static_cast<std::size_t>(b)] = q[b];
    lowest = std::min(lowest, static_cast<Real>(p[b].y));
  }
  // The lowest joint is close to whatever the body lies on.
  chains_.step(p_.data(), q_.data(), clamp(dt, 0.0, 0.05), wind, p_[0].y - lowest < 0.45 ? lowest - 0.05 : -1e9);
}

/// First update after a ragdoll: only now is it known where the body is to stand.
void BodyAnimator::catchRagdoll(const AnimInput& in) {
  ragdoll_ = false;
  // Where the get-up starts if it were played on the spot; the rest is made up while the body rises.
  Real hx = 0.0, hz = 0.0;
  if (mode_ == Mode::Clip && clip_) {
    Quat local[kBoneCount];
    Vec3 hips;
    sampleClip(*clip_, clipT_, local, hips);
    const Real sn = std::sin(ragYaw_), cs = std::cos(ragYaw_);
    hx = hips.x * cs + hips.z * sn;
    hz = -hips.x * sn + hips.z * cs;
  }
  anchored_ = true;
  anchorX_ = ragHips_.x - in.pos.x - hx;
  anchorZ_ = ragHips_.z - in.pos.z - hz;
  anchorYaw_ = angleDelta(in.yaw, ragYaw_);
  was_.hips = before_.hips = ragHips_ - in.pos;
  psi_ = dir_ = ragYaw_;
  arms_.reset();
  grip_.set(0.0);
  aim_[0].set(0.0);
  aim_[1].set(0.0);
  spineW_.set(0.0);
}

/* ------------------------------------------------------------ frame */

void BodyAnimator::update(const AnimInput& in) {
  falls_[0] = falls_[1] = Footfall{};
  if (!usable(in)) return;  // one broken number would live on in every spring: better to hold still for a frame
  const Real dt = clamp(in.dt, 0.0, 0.05);
  clock_ += dt;
  const Vec3d jump = in.pos - last_;
  if (!started_ || (dot(jump, jump) > 4.0 && !ragdoll_)) begin(in);
  last_ = in.pos;
  if (dt < 1e-5 && posed_ && !ragdoll_) {
    // Time stands still: so does the body, wherever it is carried.
    for (Vec3& p : p_) p = p + jump;
    return;
  }
  posed_ = true;
  feetIn_.dt = dt;
  feetIn_.pos = in.pos;
  legs_.floor = in.pos.y;
  if (ragdoll_) catchRagdoll(in);
  runAction(dt);
  controls(in, dt);

  // Base pose, then hide the seam if its source changed.
  if (mode_ == Mode::Ground) groundBase(in, dt);
  else if (mode_ == Mode::Clip) clipBase(in, dt);
  else tippedBase(in, dt);
  if (cutBlend_ > 0.0) {
    // Knee bend, landing dip and the like sit on top of the base pose: hand over what the new mode will not add itself.
    const Real dip = dip_ - (onFeet() ? bob_.x - legs_.drop : 0.0) + staggerW_.x * d_->tune.stagger.drop;
    was_.hips.y = static_cast<float>(was_.hips.y + dip);
    before_.hips.y = static_cast<float>(before_.hips.y + dip);
    inertia_.begin(was_, before_, base_, wasDt_, cutBlend_);
    for (int s = 0; s < 2; ++s)
      if (!legFree_[s]) inertia_.drop(thigh(s), thigh(s) + 4);
    cutBlend_ = 0.0;
    held_[0] = held_[1] = 0.0f;
  } else {
    for (int s = 0; s < 2; ++s)
      if (legCut_[s]) inertia_.begin(was_, before_, base_, wasDt_, 0.09, thigh(s), thigh(s) + 4);
  }
  legCut_[0] = legCut_[1] = false;
  inertia_.apply(base_, dt);
  before_ = was_;
  was_ = base_;
  wasDt_ = dt;

  additive(dt);
  trunk(in, dt);
  legwork();
  reach(in, dt);
  for (int b = Bone::ThighL; b < kBoneCount; ++b) legWas_[b] = was_.q[b] = base_.q[b];
  chains_.step(p_.data(), q_.data(), dt, wind_, in.grounded || mode_ != Mode::Ground ? in.pos.y : -1e9);
  for (int s = 0; s < 2; ++s) {
    const Foot& f = legs_.feet[s];
    if (f.fell > 0.0 && !legFree_[s] && in.grounded) falls_[s] = Footfall{true, Vec3(f.out.x, in.pos.y, f.out.z), f.fell};
  }
}

void BodyAnimator::begin(const AnimInput& in) {
  started_ = true;
  posed_ = false;
  body_ = in.yaw;
  bodyV_ = 0.0;
  turning_ = false;
  for (Track* t : {&gunYaw_, &chestYaw_, &headYaw_}) t->set(in.aimYaw);
  for (Track* t : {&gunPitch_, &chestPitch_, &headPitch_}) t->set(in.aimPitch);
  aimWas_ = in.aimYaw;
  pitchWas_ = in.aimPitch;
  aimV_ = pitchV_ = 0.0;
  slowVx_ = in.vel.x;
  slowVz_ = in.vel.z;
  leanX_.set(0.0);
  leanZ_.set(0.0);
  bob_.set(0.0);
  inertia_.clear();
  arms_.reset();
  chains_.reset();
  for (int b = 0; b < kBoneCount; ++b) bend_[b] = bendV_[b] = Vec3();
  flinching_ = false;
  feetIn_.pos = in.pos;
  feetIn_.hipYaw = body_;
  feetIn_.aim = in.weapon != Weapon::None ? in.aiming : 0.0;
  feetIn_.crouch = in.crouch;
  feetIn_.width = style().width;
  aim_[0].set(feetIn_.aim);
  aim_[1].set(feetIn_.aim);
  crouch_.set(in.crouch);
  grip_.set(1.0);
  legFree_[0] = legFree_[1] = false;
  legs_.reset(feetIn_);
  cutBlend_ = 0.0;
}

/// Clock of the current action, and what happens when it ends.
void BodyAnimator::runAction(Real dt) {
  actionTime_ += dt;
  if (mode_ == Mode::Clip && clip_) {
    clipT_ += dt * rate_;
    if (clipT_ >= clipEnd_ && !clipLoops_) {
      if (action_ == Action::Slide || action_ == Action::Knockdown) clipT_ = clipEnd_;  // hold until told otherwise
      else done(0.13);
    }
  } else if (mode_ == Mode::Rise && actionTime_ >= riseLength_) {
    done(0.1);
  } else if (action_ == Action::Stagger && actionTime_ >= actionLength_) {
    done(0.1);
  }
}
void BodyAnimator::done(Real blend) {
  if (mode_ == Mode::Clip && !clipUpper_) body_ = clipYaw_;
  if (mode_ == Mode::Rise) {
    body_ = psi_;
    bodyV_ = psiV_;
  }
  action_ = Action::None;
  actionTime_ = actionLength_ = 0.0;
  staggering_ = false;
  anchored_ = false;
  plant_ = -1;
  toGround(blend);
}

/* ------------------------------------------------------------ controls */

void BodyAnimator::controls(const AnimInput& in, Real dt) {
  const StyleTuning& st = style();
  chooseHold(in.weapon);
  trackAim(in, dt);
  shareArms(in, dt);
  leanAndBob(in, dt);
  if (arms_.reload >= 0.0) {
    arms_.reload += dt / reloadLength_;
    if (arms_.reload >= 1.0) arms_.reload = -1.0;
  }
  const Real flinchRate = d_->tune.flinch.rate, bodyRate = d_->tune.recoil.bodyRate;
  for (Spring* s : {&hipX_, &hipY_, &hipZ_, &offYaw_, &offPitch_}) s->step(0.0, flinchRate, 0.7, dt);
  torsoPitch_.step(0.0, bodyRate, 0.8, dt);
  torsoYaw_.step(0.0, bodyRate, 0.8, dt);
  feetIn_.aim = clamp01(aim_[1].x);
  feetIn_.crouch = clamp01(crouch_.x);
  feetIn_.speed = speed_;
  feetIn_.pathYaw = pathYaw_;
  feetIn_.width = st.width;
  feetIn_.step = st.step;
  feetIn_.cadence = st.cadence;
}

void BodyAnimator::chooseHold(Weapon weapon) {
  const int key = holdForced_ == HoldId::ByWeapon ? keyOf(weapon) : keyOf(holdForced_);
  if (key != holdKey_) {
    holdKey_ = key;
    empty_ = key < 0;
    if (!empty_) {
      int hold = key >= 10 ? key - 10 : d_->tune.holdOf[key];
      if (style_ != Style::Runner && key == 0) hold = static_cast<int>(HoldId::Pistol) - static_cast<int>(HoldId::Twins);  // two guns are the Runner's
      hold_ = &d_->tune.holds[hold];
      arms_.jump();
    }
  }
  // Hands let go of a weapon gradually; only then is it forgotten.
  if (empty_ && hold_ && grip_.x < 0.004) hold_ = nullptr;
}

/// The head leads, the guns whip after it, the chest follows, the feet come last.
void BodyAnimator::trackAim(const AnimInput& in, Real dt) {
  const AimTuning& a = d_->tune.aim;
  const StyleTuning& st = style();
  const Real perSecond = dt > 0.0 ? 1.0 / dt : 0.0, e = 1.0 - std::exp(-22.0 * dt);
  const Real yawStep = angleDelta(aimWas_, in.aimYaw), pitchStep = in.aimPitch - pitchWas_;
  aimWas_ = in.aimYaw;
  pitchWas_ = in.aimPitch;
  // A small step is a pan to be kept up with; a big one is a new target.
  aimV_ += ((std::fabs(yawStep) < 0.22 ? clamp(yawStep * perSecond, -a.feed, a.feed) : 0.0) - aimV_) * e;
  pitchV_ += ((std::fabs(pitchStep) < 0.22 ? clamp(pitchStep * perSecond, -a.feed, a.feed) : 0.0) - pitchV_) * e;
  const Real r = st.aimRate, top = st.servo > 0.0 ? 3.2 : 19.0;
  gunYaw_.step(in.aimYaw, aimV_, a.gun * r, dt, top);
  gunPitch_.step(in.aimPitch, pitchV_, a.gun * r, dt, top);
  const Real chestV = chestYaw_.v;
  chestYaw_.step(in.aimYaw, aimV_, a.chest * r, dt, top * 0.6);
  chestPitch_.step(in.aimPitch, pitchV_, a.chest * r, dt, top * 0.6);
  headYaw_.step(in.aimYaw, aimV_, a.head * (0.4 + 0.6 * r), dt, top * 0.8);
  headPitch_.step(in.aimPitch, pitchV_, a.head * r, dt, top * 0.8);
  // A machine's joints ring when they stop.
  if (st.servo > 0.0) {
    ring_.v += (chestV - chestYaw_.v) * 0.45 * st.servo;
    ring_.step(0.0, 40.0, 0.16, dt);
  }
}

/// Who has the arms and the spine: clip actions take them away and give them back near the end.
void BodyAnimator::shareArms(const AnimInput& in, Real dt) {
  const AimTuning& a = d_->tune.aim;
  const Real armed = hold_ && !empty_ ? 1.0 : 0.0;
  const bool tipped = mode_ == Mode::Dive || mode_ == Mode::Land || mode_ == Mode::Rise, helpless = mode_ == Mode::Rise && !armed_;
  Real want = armed * in.aiming, left = 1.0, spine = 1.0, grip = 1.0, swing = 0.0;
  if (tipped) want = armed * (helpless ? in.aiming * smooth((actionTime_ / riseLength_ - 0.6) / 0.25) : 1.0);
  if (helpless) spine = grip = smooth((actionTime_ / riseLength_ - 0.45) / 0.25);
  if (mode_ == Mode::Fall) want = grip = spine = 0.0;
  if (mode_ == Mode::Clip) {
    const Real u = clipLoops_ ? 0.0 : clamp01((clipT_ - def_.from) / std::max(0.01, clipEnd_ - def_.from));
    const Real back = def_.resume < 1.0 && def_.resume > 0.0 ? smooth((u - def_.resume) / std::max(0.05, 1.0 - def_.resume)) : 0.0;
    want *= std::max(def_.aim, back);
    spine = std::max(def_.spine, back);
    grip = action_ == Action::Slide || (action_ == Action::Roll && !dualHold()) ? 1.0 : back;
    if (action_ == Action::Roll) swing = 1.0 - back;
    if (action_ == Action::Slide) left = dualHold() ? 0.0 : 1.0;  // the other hand trails on the floor
  }
  staggerW_.step(staggering_ ? staggerNow() : 0.0, 26.0, 1.0, dt);
  want *= 1.0 - 0.75 * clamp01(staggerW_.x);
  if (action_ == Action::Cower) want = grip = 0.0;
  aim_[1].step(want, a.raise * style().aimRate, 1.0, dt);
  aim_[0].step(want * left, a.raise * style().aimRate, 1.0, dt);
  grip_.step(empty_ ? 0.0 : grip, 15.0, 1.0, dt);

  speed_ = flat(in.vel.x, in.vel.z);
  if (speed_ > 0.06) pathYaw_ = std::atan2(in.vel.x, in.vel.z);
  if (mode_ == Mode::Ground) swing = 0.92 * smooth((speed_ - 0.6) / 2.2);
  if (left == 0.0) swing = std::max(swing, 1.0);
  swing_.step(swing, 12.0, 1.0, dt);
  // Aiming takes the chest over; carrying a long gun at a run only steadies it.
  const Real aimed = clamp01(std::max(aim_[1].x, aim_[0].x));
  const Real calm = hold_ && !dualHold() && mode_ == Mode::Ground ? a.calm * smooth((speed_ - 0.8) / 2.0) : 0.0;
  spineW_.step(std::max(aimed, calm) * spine, 16.0, 1.0, dt);
  aimShare_ = aimed / std::max(std::max(aimed, calm), 1e-3);
  crouch_.step(action_ == Action::Crouch || action_ == Action::Cower ? 1.0 : in.crouch, 11.0, 1.0, dt);
  cowerW_.step(action_ == Action::Cower ? 1.0 : 0.0, 13.0, 1.0, dt);
}

/// Lean into changes of velocity, down through the knees on landing and on a hard stop.
void BodyAnimator::leanAndBob(const AnimInput& in, Real dt) {
  const BodyTuning& b = d_->tune.body;
  const AirTuning& air = d_->tune.air;
  const StyleTuning& st = style();
  const Real t = b.accelTime, ek = 1.0 - std::exp(-dt / t), ax = (in.vel.x - slowVx_) / t, az = (in.vel.z - slowVz_) / t;
  slowVx_ += (in.vel.x - slowVx_) * ek;
  slowVz_ += (in.vel.z - slowVz_) * ek;
  const Real most = b.leanMax * kDegree, on = mode_ == Mode::Ground && in.grounded ? st.lean : 0.0;
  // Steady running leans too: well forward, less when backing up.
  const Real steadyLean = b.leanSpeed * kDegree * lerp(b.leanBack, 1.0, 0.5 + 0.5 * std::cos(angleDelta(chestYaw_.x, pathYaw_)));
  Real lx = (ax * b.lean + in.vel.x * steadyLean) * on, lz = (az * b.lean + in.vel.z * steadyLean) * on;
  const Real size = flat(lx, lz);
  if (size > most) {
    lx *= most / size;
    lz *= most / size;
  }
  leanX_.step(lx, b.leanRate, b.leanDamp, dt);
  leanZ_.step(lz, b.leanRate, b.leanDamp, dt);
  if (mode_ == Mode::Ground) {
    if (!in.grounded) {
      airTime_ += dt;
      fallV_ = std::min(fallV_, in.vel.y);
    } else {
      if (airTime_ > air.after) bob_.kick(-clamp(-fallV_ * b.landBob, 0.02, 0.15), b.bobRate);
      airTime_ = fallV_ = 0.0;
    }
    const Real was = flat(slowVx_, slowVz_);
    if (speed_ < 0.3 && was > 1.6 && still_ == 0.0) bob_.kick(-b.stopBob * clamp01(was / 4.0) * st.bounce, b.bobRate);
  } else {
    airTime_ = fallV_ = 0.0;
  }
  still_ = speed_ < 0.3 ? still_ + dt : 0.0;
  air_.step(airTime_ > air.after ? 1.0 : 0.0, 1.68 / air.blend, 1.0, dt);
  bob_.step(0.0, b.bobRate, b.bobDamp, dt);
}

/// Where the pelvis should face: with the travel (or its opposite) when moving; planted, then stepping round, when not.
void BodyAnimator::heading(const AnimInput& in, Real dt) {
  const BodyTuning& b = d_->tune.body;
  const StyleTuning& st = style();
  const Real aim = clamp01(aim_[1].x), facing = in.yaw + angleDelta(in.yaw, chestYaw_.x) * aim;
  if (legs_.advance(feetIn_, facing)) cut(0.1);
  const Real stance = (hold_ ? hold_->stanceYaw + st.stance : 0.0) * kDegree * aim;
  float rel = static_cast<float>(angleDelta(facing, body_)), relV = static_cast<float>(bodyV_);
  if (legs_.gaitOn) {
    const Real off = clamp(angleDelta(facing, legs_.pathYaw), -b.hipsMax * kDegree, b.hipsMax * kDegree) * b.hipsShare;
    springStep(rel, relV, off + stance * 0.22 * (1.0 - std::min(1.0, std::fabs(off))), b.moveRate * st.turn, dt);
    turning_ = false;
    body_ = facing + rel;
  } else {
    const Real err = std::fabs(angleDelta(stance, rel)), limit = lerp(b.turnIdle, b.turnAim, aim) * kDegree;
    if (!turning_ && (err > limit || (still_ > b.settle && err > b.settleMin * kDegree && std::fabs(aimV_) < 0.15))) turning_ = true;
    if (turning_) {
      springStep(rel, relV, stance, b.turnRate * st.turn, dt);
      if (std::fabs(angleDelta(stance, rel)) < 0.02) turning_ = false;
    } else {
      relV = static_cast<float>(relV * std::exp(-14.0 * dt));
    }
    body_ = facing + rel;
    if (!turning_) body_ += relV * dt;
  }
  // The spine only twists so far; past that the pelvis is dragged along.
  const Real twist = angleDelta(body_, chestYaw_.x + (hold_ ? hold_->chestYaw : 0.0) * kDegree), most = d_->tune.aim.maxTwist * kDegree;
  if (aim > 0.5 && std::fabs(twist) > most) body_ += clamp((twist - signOf(twist) * most) * (1.0 - std::exp(-12.0 * dt)), -6.0 * dt, 6.0 * dt);
  bodyV_ = relV;
  feetIn_.hipYaw = body_;
  feetIn_.turnRate = bodyV_;
}

/* ------------------------------------------------------------ base pose: on its feet */

void BodyAnimator::groundBase(const AnimInput& in, Real dt) {
  const Tuning& tune = d_->tune;
  const ClipBank& bank = d_->bank;
  const StyleTuning& st = style();
  Quat* l = base_.q;
  heading(in, dt);
  for (int s = 0; s < 2; ++s)
    if (legFree_[s] && airTime_ < tune.air.after) {
      legs_.adopt(s, p_.data(), q_.data());
      legFree_[s] = false;
    }
  const Real moving = legs_.moving, crouch = feetIn_.crouch, upright = 1.0 - crouch, aim = feetIn_.aim;
  // Trunk and arms from the cycles.
  for (int b = 0; b < kBoneCount; ++b) l[b] = Quat{0.0f, 0.0f, 0.0f, 0.0f};
  Vec3 unused;
  if (moving < 0.99) {
    if (upright > 0.01) addClip(*idleClip_, clock_, (1.0 - moving) * upright, l, unused);
    if (crouch > 0.01) addClip(*lowClip_, clock_, (1.0 - moving) * crouch, l, unused);
  }
  Vec3 swing;  // of the hips about their mean place
  Real height = 0.0, weight = 0.0;
  if (moving > 0.01) {
    const auto cycle = [&](GaitId id, Real w) {
      if (w < 0.01) return;
      const Gait& g = bank.gait(id);
      addClip(*g.clip, gaitTime(g, legs_.phase) * g.clip->length, w, l, swing);
      swing = swing - Vec3d{g.hips.x * w, 0.0, g.hips.z * w};
      height += g.hips.y * w;
      weight += w;
    };
    cycle(st.walk, legs_.walk * upright * moving);
    cycle(GaitId::Jog, legs_.jog * upright * moving);
    cycle(GaitId::Sprint, legs_.sprint * upright * moving);
    cycle(GaitId::Crouch, crouch * moving);
  }
  for (int b = 0; b < kBoneCount; ++b) l[b] = normalised(l[b]);

  const auto stance = [&](int k) { return blendStance(tune.idle.hips[k], tune.aimed.hips[k], tune.crouched.hips[k], aim, crouch); };
  const Real stand = stance(1) - st.drop, gait = weight > 0.01 ? height / weight + legs_.raise - st.drop * 0.7 - 0.012 * aim : stand;
  const Real y = lerp(stand, gait, moving) + (weight > 0.01 ? (swing.y - height) * legs_.bounce * st.bounce : 0.0);
  baseX_ = stance(0) * (1.0 - moving);
  baseZ_ = lerp(stance(2), -0.03 - 0.1 * crouch, moving);
  // Airborne: legs trail, arms take what the aim leaves them.
  if (air_.x > 0.01) airborne(clamp01(air_.x));
  // Pelvis: heading, a share of the cycle's own swing, and the lean.
  const Real lx = leanX_.x, lz = leanZ_.x;
  l[0] = fromTurn(lz * 0.62, 0.0, -lx * 0.62) * (yawTurn(body_) * nlerp(Quat{}, l[0], 0.8));
  const Real sn = std::sin(body_), cs = std::cos(body_), ox = baseX_ + swing.x, oz = baseZ_ + swing.z * 0.5;
  base_.hips = Vec3(ox * cs + oz * sn + lx * 0.55 * y, y, -ox * sn + oz * cs + lz * 0.55 * y);
  lookAndAim(in, dt, lx * 0.5, lz * 0.5);
  if (cowerW_.x > 0.004) cower(clamp01(cowerW_.x));
}

void BodyAnimator::airborne(Real share) {
  Quat local[kBoneCount];
  Vec3 unused;
  sampleClip(*jumpClip_, airTime_, local, unused);
  for (int b = 1; b < kBoneCount; ++b) base_.q[b] = nlerp(base_.q[b], local[b], share * (b >= kTrunkEnd ? 1.0 : 0.7));
  if (share > 0.3 && airTime_ > d_->tune.air.after) freeLegs();
}

/// Style hunch, chest on the aim, head on the target. Reads and writes the spine, neck and head of the base pose.
void BodyAnimator::lookAndAim(const AnimInput& in, Real dt, Real leanX, Real leanZ) {
  const AimTuning& a = d_->tune.aim;
  const StyleTuning& st = style();
  Quat* l = base_.q;
  const Real w = clamp01(spineW_.x);
  // The twist has a memory: an aim passing right behind the back swings the chest round the front, it does not flip it.
  const Real limit = (a.maxTwist + 6.0) * kDegree;
  const Real wanted = clamp(angleDelta(body_, chestYaw_.x + (hold_ ? hold_->chestYaw + st.stance * 0.6 : 0.0) * kDegree), -limit, limit) * aimShare_;
  const Real gap = wanted - twist_, most = (5.0 + 11.0 * std::fabs(gap)) * dt;
  twist_ += clamp(gap, -most, most);
  if (st.hunch != 0.0)
    for (int b = Bone::Spine1; b <= Bone::Head; ++b) {
      const bool spine = b <= Bone::Spine3;
      const Real degrees = spine ? st.hunch * kSpineShare[b - 1] : -st.hunch * 0.4 + st.head * 0.5;
      l[b] = l[b] * fromTurn(degrees * kDegree * (spine ? 1.0 - w : 1.0 - w * 0.9), 0.0, 0.0);
    }
  if (w > 0.004) {
    // The shoulders swing against the legs and dip over each landing, however steady the guns are.
    const Real on = onFeet() ? legs_.moving * clamp01(speed_ / 4.5) * kDegree : 0.0, phase = 6.283 * (legs_.phase - 0.05);
    const Real* swing = d_->tune.body.swing;
    const Real turn = twist_ + std::cos(phase) * swing[0] * on, side = std::sin(phase + 0.2) * swing[1] * on;
    const Real pitch = ((hold_ ? hold_->chestPitch : 0.0) + st.hunch * 0.85) * kDegree - chestPitch_.x * a.pitchChest * aimShare_ + std::cos(2.0 * phase - 1.2) * swing[2] * on;
    spineTo(fromTurn(leanZ, 0.0, -leanX) * (yawTurn(body_ + turn) * fromTurn(pitch, 0.0, side)), w);
  }
  head(in, w * aimShare_, 0.36);
}
/// Bend the spine so the chest reaches this world rotation.
void BodyAnimator::spineTo(const Quat& chest, Real weight) {
  Quat* l = base_.q;
  const Quat whole = relativeTo(l[0], chest);
  for (int b = Bone::Spine1; b <= Bone::Spine3; ++b) {
    const Quat part = power(whole, kSpineShare[b - 1]);
    l[b] = weight > 0.999 ? part : nlerp(l[b], part, weight);
  }
}
/// Neck and head look along the aim (fully when aiming, a little otherwise), as far as a neck goes. `level`: how much of
/// the body's tilt the head keeps.
void BodyAnimator::head(const AnimInput& in, Real weight, Real level) {
  const AimTuning& a = d_->tune.aim;
  const StyleTuning& st = style();
  Quat* l = base_.q;
  const Quat chest = l[0] * l[1] * l[2] * l[3];
  const Real share = lerp(mode_ == Mode::Ground ? 0.45 : 0.0, 1.0, weight);
  if (share < 0.01) return;
  const Real yaw = weight > 0.99 ? headYaw_.x : body_ + clamp(angleDelta(body_, headYaw_.x), -1.2, 1.2);
  const Real pitch = clamp(headPitch_.x, -a.maxHeadPitch * kDegree, a.maxHeadPitch * kDegree) * 0.92 - st.head * kDegree * 0.5;
  const Real flatness = std::cos(pitch);
  Quat look = lookTurn(Vec3d{std::sin(yaw) * flatness, std::sin(pitch), std::cos(yaw) * flatness},
                       Vec3d(rotate(chest, Vec3d{0.0, 1.0, 0.0})) * level + Vec3d{0.0, 1.0 - level, 0.0});
  if (hold_ && hold_->headTilt != 0.0) look = look * fromTurn(0.0, 0.0, hold_->headTilt * kDegree * clamp01(aim_[1].x));  // cheek to the stock
  const Vec3 turn = toTurn(relativeTo(chest, look));
  const Real size = length(turn), most = a.maxHeadYaw * kDegree, k = size > most ? most / size : 1.0, decay = std::exp(-38.0 * in.dt);
  springStep(neck_.x, neckV_.x, turn.x * k, 38.0, in.dt, decay);
  springStep(neck_.y, neckV_.y, turn.y * k, 38.0, in.dt, decay);
  springStep(neck_.z, neckV_.z, turn.z * k, 38.0, in.dt, decay);
  l[Bone::Neck] = nlerp(l[Bone::Neck], fromTurn(neck_ * 0.42), share);
  l[Bone::Head] = nlerp(l[Bone::Head], fromTurn(neck_ * 0.58), share);
}
/// Forearms over the head.
void BodyAnimator::cower(Real share) {
  Quat* l = base_.q;
  for (int s = 0; s < 2; ++s) {
    const Real sg = s ? -1.0 : 1.0;
    Quat* arm = l + upperArm(s);
    arm[0] = nlerp(arm[0], eulerTurn(0.0, -78.0 * sg, 48.0 * sg), share);
    arm[1] = nlerp(arm[1], eulerTurn(0.0, -128.0 * sg, 0.0), share);
  }
  for (int b = Bone::Spine1; b <= Bone::Head; ++b) l[b] = l[b] * fromTurn(9.0 * kDegree * share, 0.0, 0.0);
}

/* ------------------------------------------------------------ base pose: clips */

void BodyAnimator::clipBase(const AnimInput& in, Real dt) {
  Quat* l = base_.q;
  Vec3 hips;
  if (def_.walks && (speed_ > 0.35 || (clipUpper_ && speed_ > 0.2))) {
    // On the move: legs keep walking, the clip has the upper body.
    if (!clipUpper_) {
      clipUpper_ = true;
      cut(0.12);
    }
    groundBase(in, dt);
    Quat local[kBoneCount];
    sampleClip(*clip_, clipT_, local, hips);
    for (int b = 1; b < kTrunkEnd; ++b) l[b] = local[b];
    return;
  }
  if (clipUpper_) {
    clipUpper_ = false;
    cut(0.12);
  }
  if (!def_.alongPath && !anchored_ && def_.walks) {
    heading(in, dt);
    clipYaw_ = body_;
  } else {
    legs_.gaitOn = false;
    legs_.moving = 0.0;
  }
  freeLegs();
  sampleClip(*clip_, clipT_, l, hips);
  Real yaw = clipYaw_, ax = 0.0, az = 0.0;
  if (anchored_) {
    const Real a = 1.0 - smooth((actionTime_ / std::max(0.1, actionLength_) - 0.35) / 0.55);
    yaw = in.yaw + anchorYaw_ * a;
    ax = anchorX_ * a;
    az = anchorZ_ * a;
    clipYaw_ = yaw;
  }
  body_ = yaw;
  bodyV_ = 0.0;
  l[0] = yawTurn(yaw) * l[0];
  const Real sn = std::sin(yaw), cs = std::cos(yaw);
  base_.hips = Vec3(hips.x * cs + hips.z * sn + ax, hips.y, -hips.x * sn + hips.z * cs + az);
  feetIn_.hipYaw = yaw;
  if (spineW_.x > 0.01 || def_.spine > 0.0) lookAndAim(in, dt, 0.0, 0.0);
}

/* ------------------------------------------------------------ base pose: dive, floor slide, getting up, falling forward */

void BodyAnimator::tippedBase(const AnimInput& in, Real dt) {
  const DiveTuning& dive = d_->tune.dive;
  Quat* l = base_.q;
  Shape& o = shape_;
  legs_.gaitOn = false;
  legs_.moving = 0.0;
  legs_.pathYaw = psi_;
  const Real aimYaw = hold_ || mode_ != Mode::Fall ? gunYaw_.x : psi_;
  if (mode_ == Mode::Dive && std::fabs(in.diveDir.x) + std::fabs(in.diveDir.z) > 0.01) dir_ = std::atan2(in.diveDir.x, in.diveDir.z);
  // Roll round the body's long axis to keep facing the aim.
  if (mode_ == Mode::Dive || mode_ == Mode::Land || (mode_ == Mode::Rise && armed_)) {
    const Real want = aimYaw + (hold_ ? hold_->chestYaw * 0.6 * kDegree : 0.0), y = angleDelta(want, psi_);
    const Real w = mode_ == Mode::Land ? dive.rollRate * 0.7 : dive.rollRate, e = std::exp(-w * dt), c = psiV_ + w * y;
    psi_ += angleDelta(psi_, want + (y + c * dt) * e);
    psiV_ = (psiV_ - w * c * dt) * e;
  } else if (mode_ == Mode::Rise && anchored_) {
    psi_ = in.yaw + anchorYaw_ * (1.0 - smooth((actionTime_ / riseLength_ - 0.3) / 0.6));
  }
  if (mode_ != Mode::Rise) w_ = weigh(angleDelta(psi_, dir_));

  const auto add = [&o](std::size_t channel, Real v) { o[channel] = static_cast<float>(o[channel] + v); };
  Real drop = 0.0;
  if (mode_ == Mode::Dive) {
    o = diveShape(dive, in.diveT, w_);
    const Real c = actionTime_ / dive.coil;
    if (c < 1.6) drop = dive.coilDrop * std::sin(kPi * std::min(1.0, c / 1.6));
    // Legs that never quite hang still.
    const Real live = smooth(in.diveT / 0.3), t = actionTime_ * 3.1;
    add(kLegL + kFlex, std::sin(t) * dive.drift * live);
    add(kLegR + kFlex, -std::sin(t + 0.5) * dive.drift * live);
    add(kLegL + kKnee, std::sin(t * 0.8 + 1.2) * dive.drift * live);
    add(kLegR + kKnee, std::sin(t * 0.9 + 2.9) * dive.drift * live);
    add(kChest, std::sin(t * 0.7) * 1.2 * live);
    pushOff(in);
  } else if (mode_ == Mode::Land) {
    o = landShape(d_->tune.land, actionTime_, w_);
    o[kHeight] = 0.1f;
  } else if (mode_ == Mode::Fall) {
    const Real u = clamp01(actionTime_ / actionLength_), e = u * u * (1.6 - 0.6 * u), k = smooth(std::min(1.0, u * 1.6));
    const auto bump = [u](Real rate) { return std::sin(kPi * std::min(1.0, u * rate)); };
    w_ = Weights{1.0f, 0.0f, 0.0f, 0.0f};
    o = landShape(d_->tune.land, actionTime_ - actionLength_ * 0.82, w_);
    o[kChest] = 84.0f;
    for (std::size_t c = kLegL; c < o.size(); ++c) o[c] = static_cast<float>(o[c] * k);
    add(kLegL + kKnee, 46.0 * bump(1.25));
    add(kLegR + kKnee, 62.0 * bump(1.15));
    add(kLegL + kFlex, 18.0 * bump(1.3));
    add(kLegR + kFlex, 26.0 * bump(1.2));
    o[kPelvis] = static_cast<float>(o[kPelvis] * e);
    o[kChest] = static_cast<float>(o[kChest] * std::min(1.0, e * 1.25));
    o[kTwist] = static_cast<float>(o[kTwist] * e);
    o[kHeight] = static_cast<float>(lerp(0.88, 0.1, e));
  } else {
    riseShape();
  }
  Real ax = 0.0, az = 0.0;
  if (anchored_) {
    const Real a = 1.0 - smooth((actionTime_ / std::max(0.1, actionLength_) - 0.3) / 0.6);
    ax = anchorX_ * a;
    az = anchorZ_ * a;
  }
  // Pelvis and chest.
  l[0] = tipTurn(dir_, o[kPelvis]) * yawTurn(psi_ + o[kTwist] * kDegree);
  const Quat chest = tipTurn(dir_, o[kChest]) * yawTurn(psi_) * fromTurn(-chestPitch_.x * 0.25 * (hold_ ? 1.0 : 0.0), 0.0, 0.0);
  armsIdle();
  spineTo(chest, 1.0);
  head(in, mode_ == Mode::Fall ? 0.25 : mode_ == Mode::Rise && !armed_ ? 0.6 : 1.0, 0.42);
  legPose(o, l);
  base_.hips = Vec3(ax, o[kHeight] - drop, az);
  body_ = psi_;
  bodyV_ = psiV_;
  feetIn_.hipYaw = psi_;
  feetIn_.turnRate = psiV_;
}

/// Arms for a body without a weapon in play while tipped over: loosely ahead of the shoulders.
void BodyAnimator::armsIdle() {
  const Real u = mode_ == Mode::Fall ? smooth(actionTime_ / 0.25) : 1.0;
  Quat local[kBoneCount];
  Vec3 unused;
  sampleClip(*idleClip_, 0.0, local, unused);
  for (int s = 0; s < 2; ++s) {
    const Real sg = s ? -1.0 : 1.0;
    const int a = upperArm(s);
    Quat* l = base_.q;
    l[a - 1] = local[a - 1];
    l[a] = nlerp(local[a], eulerTurn(0.0, -52.0 * sg, 26.0 * sg), u);
    l[a + 1] = nlerp(local[a + 1], eulerTurn(0.0, -84.0 * sg, 0.0), u);
    l[a + 2] = local[a + 2];
  }
}

/// The leg left behind drives off the floor, then trails.
void BodyAnimator::pushOff(const AnimInput& in) {
  if (push_ == -2) {
    const Real sx = std::sin(dir_), sz = std::cos(dir_);
    const auto back = [&](int s) {
      const Foot& f = legs_.feet[s];
      return (f.out.x - in.pos.x) * sx + (f.out.z - in.pos.z) * sz + (f.state == Foot::State::Locked ? 0.0 : 0.6);
    };
    push_ = in.grounded || actionTime_ < 0.05 ? (back(0) < back(1) ? 0 : 1) : -1;
    if (push_ >= 0 && legFree_[push_]) push_ = -1;
    if (push_ < 0) {
      freeLegs();
    } else {
      const int other = 1 - push_;
      if (!legFree_[other]) legFree_[other] = legCut_[other] = true;
      Foot& f = legs_.feet[push_];
      if (f.state != Foot::State::Locked) {
        f.state = Foot::State::Locked;
        f.lock = f.out;
        f.lock.y = static_cast<float>(in.pos.y + d_->rig.toeHeight);
      }
    }
  }
  if (push_ < 0) return;
  const FootPlace& lock = legs_.feet[push_].lock;
  if (actionTime_ > d_->tune.dive.push || flat(lock.x - in.pos.x, lock.z - in.pos.z) > 0.72) {
    push_ = -1;
    freeLegs();
  }
}

/// Lying to standing: untip, rise, plant one foot and then the other.
void BodyAnimator::riseShape() {
  const RecoverTuning& r = d_->tune.recover;
  const Real u = clamp01(actionTime_ / riseLength_);
  shape_ = landShape(d_->tune.land, 9.0, w_);
  const Real tilt = curveThrough(r.times, r.tilt, u), height = curveThrough(r.times, r.height, u);
  const Real stand = lerp(d_->tune.idle.hips[1], d_->tune.aimed.hips[1], clamp01(aim_[1].x)) - style().drop;
  shape_[kPelvis] = static_cast<float>(shape_[kPelvis] * tilt);
  shape_[kChest] = static_cast<float>(shape_[kChest] * (tilt * lerp(0.78, 0.6, u)));
  shape_[kTwist] = static_cast<float>(shape_[kTwist] * tilt);
  shape_[kHeight] = static_cast<float>(lerp(riseFrom_, stand, height));
  const int first = w_[1] > 0.4 ? 1 : 0;
  for (int n = 0; n < 2; ++n) {
    const int s = n == 0 ? first : 1 - first;
    if (rose_[s] || u < r.steps[n]) continue;
    rose_[s] = true;
    legs_.adopt(s, p_.data(), q_.data());
    legs_.stepNow(s, r.stepTime * riseLength_ * (armed_ ? 1.0 : 0.8));
    legFree_[s] = false;
  }
}

/* ------------------------------------------------------------ hits, recoil, breath */

Real BodyAnimator::staggerNow() const {
  const Real t = actionTime_ / std::max(0.05, actionLength_);
  return t < 0.18 ? smooth(t / 0.18) : 1.0 - smooth((t - 0.3) / 0.7);
}

/// Turns laid over the base pose, world axes.
void BodyAnimator::additive(Real dt) {
  const FlinchTuning& f = d_->tune.flinch;
  for (Vec3& a : add_) a = Vec3();
  if (flinching_) {
    const Real zw = f.damp * f.rate, wd = f.rate * std::sqrt(1.0 - f.damp * f.damp);
    const Real e = std::exp(-zw * dt), c = std::cos(wd * dt), s = std::sin(wd * dt), top = f.max * kDegree;
    Real most = 0.0;
    const auto step = [&](float& turn, float& speed) {
      const Real x = turn, v = speed, b = (v + zw * x) / wd;
      turn = static_cast<float>(clamp(e * (x * c + b * s), -top, top));
      speed = static_cast<float>(e * (v * c - (zw * b + wd * x) * s));
      most = std::max(most, std::max(std::fabs(static_cast<Real>(turn)), std::fabs(static_cast<Real>(speed)) * 0.05));
    };
    for (int b = 1; b < kBoneCount; ++b) {
      step(bend_[b].x, bendV_[b].x);
      step(bend_[b].y, bendV_[b].y);
      step(bend_[b].z, bendV_[b].z);
      add_[b] = bend_[b];
    }
    if (most < 0.0006) {
      flinching_ = false;
      for (int b = 0; b < kBoneCount; ++b) bend_[b] = bendV_[b] = Vec3();
    }
  }
  const auto push = [this](int b, Real x, Real y, Real z) { add_[b] = add_[b] + Vec3d{x, y, z}; };
  // Recoil rocks the torso back along the aim; the head rides it.
  const Real sy = std::sin(gunYaw_.x), cy = std::cos(gunYaw_.x), tp = -torsoPitch_.x, ty = torsoYaw_.x;
  if (std::fabs(tp) + std::fabs(ty) > 1e-5) {
    for (int b = Bone::Spine1; b <= Bone::Spine3; ++b) push(b, cy * tp * 0.34, ty * 0.34, -sy * tp * 0.34);
    push(Bone::Head, -cy * tp * 0.7, -ty * 0.8, sy * tp * 0.7);
  }
  if (style().servo > 0.0 && std::fabs(ring_.x) > 1e-4)
    for (int b = Bone::Spine1; b <= Bone::Spine3; ++b) push(b, 0.0, ring_.x * 0.33, 0.0);
  if (staggerW_.x > 0.002) {
    const StaggerTuning& t = d_->tune.stagger;
    const Real s = staggerW_.x * kDegree, x = staggerZ_, z = -staggerX_, shake = t.head * s * std::cos(clock_ * 9.0);
    for (int b = Bone::Spine1; b <= Bone::Spine3; ++b) push(b, x * t.chest * s / 3.0, 0.0, z * t.chest * s / 3.0);
    push(Bone::Head, x * shake, 0.0, z * shake);
  }
  if (mode_ == Mode::Ground && style().servo == 0.0) {  // machines do not breathe
    const BodyTuning& body = d_->tune.body;
    const Real breath = std::sin(clock_ * body.breath * 6.283) * 0.011 * body.breathAmp, bs = std::sin(body_), bc = std::cos(body_);
    push(Bone::Spine3, -bc * breath, 0.0, bs * breath);
    push(Bone::Head, bc * breath * 0.8, 0.0, -bs * breath * 0.8);
  }
}

/* ------------------------------------------------------------ from base pose to world */

void BodyAnimator::trunk(const AnimInput& in, Real dt) {
  Vec3* p = p_.data();
  Quat* q = q_.data();
  const Quat* l = base_.q;
  const Rig& rig = d_->rig;
  const bool on = onFeet();
  dip_ = (on ? bob_.x : 0.0) - d_->tune.stagger.drop * staggerW_.x;
  p[0] = in.pos + base_.hips + Vec3d{hipX_.x, hipY_.x + dip_, hipZ_.x};
  q[0] = l[0];
  if (!legFree_[0] || !legFree_[1]) {
    legs_.place(feetIn_, baseX_, baseZ_, mode_ == Mode::Dive ? push_ : -1);
    const Real d = legs_.fit(p[0], q[0], dt, legFree_[0] ? 1 : legFree_[1] ? 0 : -1);
    if (on) {
      p[0].y = static_cast<float>(p[0].y - d);
      dip_ -= d;
    }
  }
  // Hits and recoil, given in world axes, are turned into the parent's axes of last frame: this frame's are not known yet,
  // and a sixtieth of a second hardly turns a shake.
  Quat shown[kTrunkEnd];
  for (int b = 1; b < kTrunkEnd; ++b) {
    const Vec3& a = add_[b];
    const bool turned = a.x != 0.0f || a.y != 0.0f || a.z != 0.0f;
    shown[b] = turned ? fromTurn(unrotate(q[rig.parent[b]], a)) * l[b] : l[b];
  }
  rig.forward(shown, p, q, 1, kTrunkEnd);
  if (on) {
    held_[0] = 0.0f;
    return;
  }
  // Off its feet: rest on the floor, never in it.
  Real need = 0.0;
  for (const Prop& k : kProps) need = std::max(need, in.pos.y + k.radius - p[k.bone].y - rotate(q[k.bone], k.rest - rig.rest[k.bone]).y);
  need = eased(0, need);
  if (need > 0.0) {
    for (int b = 0; b < kTrunkEnd; ++b) p[b].y = static_cast<float>(p[b].y + need);
    base_.hips.y = static_cast<float>(base_.hips.y + need);
    was_.hips.y = static_cast<float>(was_.hips.y + need);
  }
}
Real BodyAnimator::eased(int which, Real want) {
  const Real dt = feetIn_.dt, now = held_[which] + clamp(want - held_[which], -3.0 * dt, 4.5 * dt);
  held_[which] = static_cast<float>(now);
  return now;
}

void BodyAnimator::legwork() {
  Vec3* p = p_.data();
  Quat* q = q_.data();
  const Quat* l = base_.q;
  const Rig& rig = d_->rig;
  const Real ground = feetIn_.pos.y;
  pace_ = inertia_.gap() > 0.12 ? 21.0 : std::min(42.0, pace_ + 90.0 * feetIn_.dt);
  Real lift = 0.0;
  for (int s = 0; s < 2; ++s) {
    if (!legFree_[s]) continue;
    const int t = thigh(s);
    for (int b = t; b < t + 4; ++b) {
      q[b] = q[rig.parent[b]] * l[b];
      if (flinching_ && (add_[b].x != 0.0f || add_[b].y != 0.0f)) q[b] = fromTurn(add_[b]) * q[b];
    }
    rig.joints(p, q, t, t + 4);
    // A leg that stands steeply on the floor carries the body up; one that lies flat is swung clear instead.
    for (int j = 1; j < 4; ++j) {
      const Real y = ground + kClearance[j] - p[t + j].y;
      if (y <= 0.0) continue;
      const Vec3d d = p[t + j] - p[t];
      lift = std::max(lift, y * smooth((-d.y / std::max(1e-3, length(d)) - 0.3) / 0.45));
    }
  }
  lift = eased(1, lift);
  if (lift > 0.0) {
    for (int b = 0; b < kTrunkEnd; ++b) p[b].y = static_cast<float>(p[b].y + lift);
    was_.hips.y = static_cast<float>(was_.hips.y + lift);
  }
  for (int s = 0; s < 2; ++s) {
    const int t = thigh(s);
    if (legFree_[s]) {
      if (lift > 0.0)
        for (int b = t; b < t + 4; ++b) p[b].y = static_cast<float>(p[b].y + lift);
      for (int j = 1; j < 4; ++j) clearFloor(t + j - 1, t + j, ground + kClearance[j]);
      steady(t, mode_ == Mode::Clip ? pace_ : std::min(21.0, pace_));
    } else {
      legs_.solve(s, p, q, base_.q, feetIn_.hipYaw);
      steady(t, pace_);
    }
  }
}
/// A leg only swings so fast, whatever pushed it. Leaves the final parent-relative rotations in the base pose.
void BodyAnimator::steady(int first, Real fastest) {
  Vec3* p = p_.data();
  Quat* q = q_.data();
  Quat* l = base_.q;
  const Real top = fastest * feetIn_.dt;
  bool slowed = false;
  for (int b = first; b < first + 4; ++b) {
    const Quat& up = q[d_->rig.parent[b]];
    l[b] = relativeTo(up, q[b]);
    const Real turn = angleBetween(l[b], legWas_[b]);
    if (turn > top && top > 0.0) {
      l[b] = slerp(legWas_[b], l[b], top / turn);
      slowed = true;
    }
    if (slowed) q[b] = up * l[b];
  }
  if (slowed) d_->rig.joints(p, q, first, first + 4);
}
/// If joint b (end of bone a) is below y, swing bone a and all below it up until it is not.
void BodyAnimator::clearFloor(int a, int b, Real y) {
  Vec3* p = p_.data();
  Quat* q = q_.data();
  if (p[b].y >= y) return;
  const Vec3d d = p[b] - p[a];
  const Real size = length(d), r = flat(d.x, d.z);
  if (r < 1e-3) return;
  const Real now = std::asin(clamp(d.y / size, -1.0, 1.0)), want = std::asin(clamp((y - p[a].y) / size, -0.98, 0.98)), turn = want - now;
  // Axis = direction x up.
  const Quat up = fromTurn(-d.z / r * turn, 0.0, d.x / r * turn);
  const int hip = a <= Bone::ToeL ? Bone::ThighL : Bone::ThighR;
  for (int k = a; k < hip + 4; ++k) q[k] = up * q[k];
  d_->rig.joints(p, q, hip, hip + 4);
}

void BodyAnimator::reach(const AnimInput& in, Real dt) {
  const StyleTuning& st = style();
  ArmsIn n;
  n.dt = dt;
  n.clock = clock_;
  n.hold = hold_;
  n.foe = style_ != Style::Runner;
  n.aim[0] = clamp01(aim_[0].x);
  n.aim[1] = clamp01(aim_[1].x);
  n.yaw = gunYaw_.x + offYaw_.x;
  n.pitch = gunPitch_.x + offPitch_.x;
  n.swing = clamp01(swing_.x);
  n.grip = clamp01(grip_.x);
  n.elbow = st.elbow;
  n.sway = st.sway;
  n.reach = st.reach * (mode_ == Mode::Dive ? d_->tune.dive.reach : 1.0);
  n.gun = st.gun;
  n.low = st.carries ? &st.low : nullptr;
  n.floor = mode_ == Mode::Ground ? -1e9 : in.pos.y;
  n.blending = inertia_.gap() > 0.12;
  arms_.solve(n, p_.data(), q_.data(), base_.q);
  pushHand(in, dt);
}

/// Getting up: a hand on the floor takes the weight for the first half.
void BodyAnimator::pushHand(const AnimInput& in, Real dt) {
  Vec3* p = p_.data();
  Quat* q = q_.data();
  const Real u = mode_ == Mode::Rise ? actionTime_ / riseLength_ : 1.0;
  const bool on = mode_ == Mode::Rise && plant_ >= 0 && u < 0.4, first = on && plantW_.x < 0.01;
  if (first) {
    planted_ = plant_ == 2 ? 3u : 1u << plant_;
    plantDir_ = dir_;
  }
  plantW_.step(on ? 1.0 : 0.0, 22.0, 1.0, dt);
  const Real w = clamp01(plantW_.x);
  if (w < 0.004) return;
  const Quat& chest = q[Bone::Spine3];
  const Real c = std::cos(plantDir_), d = std::sin(plantDir_);
  for (int s = 0; s < 2; ++s) {
    if (!(planted_ & (1u << s))) continue;
    const Limb& m = d_->rig.arm[s];
    const Real sg = s ? -1.0 : 1.0;
    const Vec3 shoulder = p[m.a];
    if (on && u < 0.1) {
      plantX_ = static_cast<float>(shoulder.x + (sg * c * 0.2 + d * 0.1));
      plantZ_ = static_cast<float>(shoulder.z + (-sg * d * 0.2 + c * 0.1));
    }
    Vec3 spot(plantX_, in.pos.y + 0.05, plantZ_);
    if (planted_ == 3u) spot = Vec3(shoulder.x + (sg * c * 0.2 + d * 0.08), in.pos.y + 0.05, shoulder.z + (-sg * d * 0.2 + c * 0.08));
    const Vec3 to = arcLerp(shoulder, p[m.c], spot, w);
    const Vec3d reachTo = to - shoulder, dir = reachTo * (1.0 / std::max(1e-4, length(reachTo)));
    Hinge& elbow = plantElbow_[s];
    const Vec3 own = rotate(q[m.a], Vec3d{0.0, 0.0, -1.0});
    if (first) {
      const Vec3d now = p[m.c] - shoulder;
      elbow.seed(chest, now * (1.0 / std::max(1e-4, length(now))), own);
      plantQ_[s] = q[m.c];
    }
    Vec3 pole;
    elbow.steer(pole, chest, dir, Vec3d{lerp(own.x, sg * c * 0.7 - d * 0.6, w), lerp(own.y, 0.5, w), lerp(own.z, -sg * d * 0.7 - c * 0.6, w)}, dt);
    solveLimb(m, p, q, to, pole);
    arms_.reroll(s, q, 1.0 - w);
    // Palm down, fingers the way the head points; turned into it, never snapped.
    const Quat flatHand = slerp(q[m.c], frameTurn(Vec3d{d * sg, 0.0, c * sg}, Vec3d{0.0, 1.0, 0.0}), w);
    const Real turn = angleBetween(flatHand, plantQ_[s]), most = 17.0 * dt;
    plantQ_[s] = turn > most ? slerp(plantQ_[s], flatHand, most / turn) : flatHand;
    q[m.c] = plantQ_[s];
    arms_.socket(p, q);
  }
}

}  // namespace sb
