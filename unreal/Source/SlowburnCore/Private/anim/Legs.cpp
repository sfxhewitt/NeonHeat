#include "anim/Legs.h"

namespace sb {

namespace {
/// The two rows of a table either side of `speed`, and how far between them it is.
template <class Row>
std::size_t rowBelow(const std::vector<Row>& table, Real speed, Real& t) {
  std::size_t i = 0;
  while (i + 2 < table.size() && speed > table[i + 1].speed) ++i;
  t = clamp01((speed - table[i].speed) / (table[i + 1].speed - table[i].speed));
  return i;
}
float narrow(Real v) { return static_cast<float>(v); }
Real across(const FootPlace& a, const FootPlace& b) { return flat(static_cast<Real>(a.x) - b.x, static_cast<Real>(a.z) - b.z); }
void settle(FootPlace& x, FootPlace& v, Real omega, Real dt) {
  const Real decay = std::exp(-omega * dt);
  springStep(x.x, v.x, 0.0, omega, dt, decay);
  springStep(x.y, v.y, 0.0, omega, dt, decay);
  springStep(x.z, v.z, 0.0, omega, dt, decay);
  springStep(x.yaw, v.yaw, 0.0, omega, dt, decay);
}
}  // namespace

/// Running sums over the cycles in use.
struct Legs::Stride {
  Real along = 0.0, side = 0.0, up = 0.0, turn = 0.0, weight = 0.0;
  Quat roll{0.0f, 0.0f, 0.0f, 0.0f};
};

bool Legs::advance(const LegsIn& in, Real facing) {
  const GaitTuning& g = d_->tune.gait;
  const BodyTuning& b = d_->tune.body;
  const Real s = in.speed;
  Real t = 0.0;
  const std::size_t i = rowBelow(g.table, s, t);
  const GaitRow &lo = g.table[i], &hi = g.table[i + 1];
  walk = lerp(lo.walk, hi.walk, t);
  jog = lerp(lo.jog, hi.jog, t);
  sprint = lerp(lo.sprint, hi.sprint, t);
  bounce = lerp(lo.bounce, hi.bounce, t);
  lift_ = lerp(lo.lift, hi.lift, t);
  raise = lerp(lo.raise, hi.raise, t);
  Real tc = 0.0;
  const std::size_t c = rowBelow(g.crouch, s, tc);
  period_ = lerp(lerp(lo.period, hi.period, t), lerp(g.crouch[c].period, g.crouch[c + 1].period, tc), in.crouch) * in.cadence;

  const bool was = gaitOn, wasBack = back_;
  gaitOn = was ? s > g.stop : s > g.start;
  if (gaitOn) {
    const Real a = std::fabs(angleDelta(facing, in.pathYaw)) / kDegree;
    back_ = back_ ? a > b.toFront : a > b.toBack;
    if (!was) back_ = a > 95.0;
    pathYaw = back_ ? in.pathYaw + kPi : in.pathYaw;
  }
  const bool turned = gaitOn && was && wasBack != back_;
  if (gaitOn && !was) phase = firstStep(in);
  // Same legs, other way round: mirror the phase in time so the feet are where they were.
  else if (turned) phase = 0.5 - phase;
  if (gaitOn) phase += (back_ ? -1.0 : 1.0) * in.dt / period_;
  phase -= std::floor(phase);
  moving += (smooth((s - 0.12) / 0.75) - moving) * (1.0 - std::exp(-14.0 * in.dt));
  return turned || (gaitOn && !was && moving > 0.2);
}

/// Which foot swings first: the one left behind, or the outer one when setting off sideways.
Real Legs::firstStep(const LegsIn& in) const {
  const Real sx = std::sin(in.pathYaw), sz = std::cos(in.pathYaw);
  const FootPlace &l = feet[0].out, &r = feet[1].out;
  const Real ahead = (static_cast<Real>(l.x) - r.x) * sx + (static_cast<Real>(l.z) - r.z) * sz;
  const Real side = std::sin(angleDelta(in.hipYaw, in.pathYaw));
  const bool left = std::fabs(side) > 0.6 ? side > 0.0 : ahead < 0.0;
  const Real p = left ? 0.52 : 0.02;
  return back_ ? 0.5 - p + 1.0 : p;
}

void Legs::reset(const LegsIn& in) {
  gaitOn = false;
  back_ = false;
  moving = drop = dropV_ = phase = 0.0;
  for (int s = 0; s < 2; ++s) {
    Foot& f = feet[s];
    stand(in, s, f);
    f.out = f.lock = f.want;
    f.gap = f.gapV = f.wantV = FootPlace{};
    f.heel = 0.0;
    f.state = Foot::State::Locked;
    f.knee.reset();
  }
  fresh_ = true;
}

void Legs::adopt(int side, const Vec3* p, const Quat* q) {
  Foot& f = feet[side];
  const Limb& m = d_->rig.leg[side];
  const Vec3& toe = p[m.c + 1];
  f.roll = q[m.c];
  const Real yaw = takeYaw(f.roll);
  f.out = FootPlace{toe.x, toe.y, toe.z, narrow(yaw)};
  f.gap = f.gapV = FootPlace{};
  f.heel = 0.0;
  f.state = Foot::State::Follow;
  fresh_ = true;
  // The knee starts from where it is, too.
  const Vec3d d = p[m.c] - p[m.a];
  f.knee.seed(q[0], d * (1.0 / std::max(1e-4, length(d))), rotate(q[m.a], Vec3d{0.0, 0.0, 1.0}));
}

void Legs::begin(Foot& f, Real duration) {
  f.state = Foot::State::Step;
  f.t = 0.0;
  f.duration = duration;
  f.from = f.out;
  f.fromRoll = f.roll;
  since_ = 0.0;
}

Quat Legs::stand(const LegsIn& in, int side, Foot& f) const {
  const Real *a = d_->tune.idle.foot[side], *b = d_->tune.aimed.foot[side], *c = d_->tune.crouched.foot[side];
  const auto blend = [&](int k) { return blendStance(a[k], b[k], c[k], in.aim, in.crouch); };
  const Real x = blend(0) * in.width, z = blend(1), sn = std::sin(in.hipYaw), cs = std::cos(in.hipYaw);
  f.want.x = narrow(in.pos.x + x * cs + z * sn);
  f.want.y = narrow(in.pos.y + d_->rig.toeHeight);
  f.want.z = narrow(in.pos.z - x * sn + z * cs);
  f.want.yaw = narrow(in.hipYaw + blend(2) * kDegree * (in.width > 1.0 ? in.width : 1.0));
  return fromTurn(blend(3) * kDegree, 0.0, 0.0);
}

Quat Legs::stride(const LegsIn& in, int side, Foot& f, Real baseX, Real baseZ) const {
  const Real c = in.crouch, u = 1.0 - c;
  const ClipBank& bank = d_->bank;
  Stride sum;
  addCycle(sum, bank.gait(upright_), side, walk * u, lift_, in.speed);
  addCycle(sum, bank.gait(GaitId::Jog), side, jog * u, lift_, in.speed);
  addCycle(sum, bank.gait(GaitId::Sprint), side, sprint * u, lift_, in.speed);
  addCycle(sum, bank.gait(GaitId::Crouch), side, c, 1.0, in.speed);
  const Real n = 1.0 / std::max(sum.weight, 1e-3);
  const Real along = sum.along * n, out = sum.side * n * (0.92 + 0.16 * in.width), up = sum.up * n, yaw = sum.turn * n;
  const Real hs = std::sin(in.hipYaw), hc = std::cos(in.hipYaw), ps = std::sin(pathYaw), pc = std::cos(pathYaw);
  f.want.x = narrow(in.pos.x + (baseX + out) * hc + baseZ * hs + along * ps);
  f.want.y = narrow(in.pos.y + d_->rig.toeHeight + std::max(0.0, up));
  f.want.z = narrow(in.pos.z - (baseX + out) * hs + baseZ * hc + along * pc);
  f.want.yaw = narrow(in.hipYaw + angleDelta(in.hipYaw, pathYaw) * 0.7 + yaw);
  return normalised(sum.roll);
}

void Legs::addCycle(Stride& sum, const Gait& g, int side, Real weight, Real lift, Real speed) const {
  if (weight < 0.01) return;
  const Real k = speed * period_ / g.stride;  // stride of this speed over the clip's own
  Vec3 toe;
  Quat foot;
  sampleFoot(g, side, gaitTime(g, phase), toe, foot);
  const Real yaw = takeYaw(foot), roll = clamp(k + 0.25, 0.35, 1.0);
  sum.along += weight * toe.z * k;
  sum.side += weight * toe.x;
  sum.up += weight * (toe.y - d_->rig.toeHeight) * lift;
  sum.turn += weight * yaw;
  sum.weight += weight;
  const Real w = dot(sum.roll, foot) < 0.0 ? -weight : weight;
  sum.roll = makeQuat(sum.roll.x + foot.x * w * roll, sum.roll.y + foot.y * w * roll, sum.roll.z + foot.z * w * roll, sum.roll.w + foot.w * w);
}

void Legs::place(const LegsIn& in, Real baseX, Real baseZ, int held) {
  using State = Foot::State;
  const GaitTuning& g = d_->tune.gait;
  const Real dt = in.dt, crouch = in.crouch, toeY = d_->rig.toeHeight;
  since_ += dt;
  dt_ = dt;
  const Real bodyX = fresh_ ? 0.0 : in.pos.x - lastX_, bodyZ = fresh_ ? 0.0 : in.pos.z - lastZ_;
  lastX_ = in.pos.x;
  lastZ_ = in.pos.z;
  for (int s = 0; s < 2; ++s) {
    Foot& f = feet[s];
    FootPlace &want = f.want, &wantV = f.wantV, &gap = f.gap, &gapV = f.gapV;
    const FootPlace before = want;
    f.fell = 0.0;
    const Quat roll = gaitOn ? stride(in, s, f, baseX, baseZ) : stand(in, s, f);
    if (fresh_ || dt <= 0.0) {
      wantV = FootPlace{};
    } else {
      wantV.x = narrow((static_cast<Real>(want.x) - before.x) / dt);
      wantV.y = narrow((static_cast<Real>(want.y) - before.y) / dt);
      wantV.z = narrow((static_cast<Real>(want.z) - before.z) / dt);
      wantV.yaw = narrow(angleDelta(before.yaw, want.yaw) / dt);
    }
    if (gaitOn != wasOn_ || fresh_) {
      // A different idea of where the foot should be: keep it where it is and let the gap close.
      gap = FootPlace{f.out.x - want.x, f.out.y - want.y, f.out.z - want.z, narrow(angleDelta(want.yaw, f.out.yaw))};
      gapV = wantV = FootPlace{};
    }
    bool eases = true, landed = false;
    if (gaitOn && held != s) {
      const ClipBank& bank = d_->bank;
      const Real mid = s ? 0.75 : 0.25;
      const Real half = lerp(walk * bank.gait(upright_).half[s] + jog * bank.gait(GaitId::Jog).half[s] + sprint * bank.gait(GaitId::Sprint).half[s],
                             bank.gait(GaitId::Crouch).half[s], crouch);
      Real rel = phase - mid;
      rel -= std::floor(rel + 0.5);
      const bool down = std::fabs(rel) < half && want.y < in.pos.y + 0.05;
      if (f.state == State::Step) f.state = State::Follow;
      if (f.state == State::Locked) {
        const Real ex = static_cast<Real>(f.lock.x) - want.x, ez = static_cast<Real>(f.lock.z) - want.z;
        if (!down || ex * ex + ez * ez > g.drift * g.drift) f.state = State::Follow;
      } else if (down && flat(gap.x, gap.z) < g.drift * 0.8) {
        f.state = State::Locked;
        f.lock = f.out;
        f.fell = std::max(0.3, in.speed);
      }
    } else if (held != s) {
      const Foot& o = feet[s ? 0 : 1];
      if (f.state == State::Follow) {
        begin(f, g.stepTime * in.step * (0.75 + 0.5 * clamp01(flat(gap.x, gap.z) / 0.5)));
      } else if (f.state == State::Locked) {
        // The foot that is further out steps, and only one at a time.
        const Real yawLimit = g.stepYaw * kDegree;
        const Real own = std::max(across(f.lock, want) / (g.stepError * (1.0 + 0.4 * crouch)), std::fabs(angleDelta(f.lock.yaw, want.yaw)) / yawLimit);
        const Real other = std::max(across(o.lock, o.want) / g.stepError, std::fabs(angleDelta(o.lock.yaw, o.want.yaw)) / yawLimit);
        if (own > 1.0 && o.state != State::Step && since_ > g.stepGap && (own >= other || o.state != State::Locked))
          begin(f, g.stepTime * in.step / (1.0 + clamp(std::fabs(in.turnRate) * 0.11, 0.0, 0.9)));
      }
    }
    if (held == s) f.state = State::Locked;

    if (f.state == State::Locked) {
      gap.x = f.lock.x - want.x;
      gap.z = f.lock.z - want.z;
      gap.yaw = narrow(angleDelta(want.yaw, f.lock.yaw));
      gapV.x = -wantV.x;
      gapV.z = -wantV.z;
      gapV.yaw = -wantV.yaw;
      springStep(gap.y, gapV.y, 0.0, 30.0, dt);
    } else if (f.state == State::Step) {
      f.t += dt;
      const Real u = clamp01(f.t / f.duration), e = smooth(u) * 0.75 + u * 0.25;
      const Real distance = across(want, f.from), left = 1.0 - e;
      const Real h = g.stepLift * (0.45 + clamp01(distance / 0.35) * 0.75) * std::sin(kPi * u);
      gap.x = narrow((static_cast<Real>(f.from.x) - want.x) * left);
      gap.y = narrow((static_cast<Real>(f.from.y) - want.y) * left + h);
      gap.z = narrow((static_cast<Real>(f.from.z) - want.z) * left);
      gap.yaw = narrow(angleDelta(want.yaw, f.from.yaw) * left);
      gapV = FootPlace{};
      f.roll = nlerp(f.fromRoll, roll, e) * fromTurn(0.5 * std::sin(kPi * std::min(1.0, u * 1.25)) * (0.4 + clamp01(distance / 0.4)), 0.0, 0.0);
      eases = false;
      landed = u >= 1.0;
    } else {
      settle(gap, gapV, g.release, dt);
    }

    if (f.state != State::Locked && dt > 0.0) {
      // However the plan changes, a foot only flies and turns so fast (seen from the body).
      const Vec3d m{static_cast<Real>(want.x) + gap.x - f.out.x - bodyX, static_cast<Real>(want.y) + gap.y - f.out.y, static_cast<Real>(want.z) + gap.z - f.out.z - bodyZ};
      const Real size = length(m), top = (7.0 + in.speed) * dt;
      if (size > top) {
        const Real over = 1.0 - top / size;
        gap.x = narrow(gap.x - m.x * over);
        gap.y = narrow(gap.y - m.y * over);
        gap.z = narrow(gap.z - m.z * over);
      }
      const Real turn = angleDelta(f.out.yaw, static_cast<Real>(want.yaw) + gap.yaw), most = 11.0 * dt;
      if (std::fabs(turn) > most) gap.yaw = narrow(angleDelta(want.yaw, f.out.yaw + signOf(turn) * most));
    }
    f.out = FootPlace{want.x + gap.x, want.y + gap.y, want.z + gap.z, want.yaw + gap.yaw};
    if (f.out.y < in.pos.y + toeY * 0.9) f.out.y = narrow(in.pos.y + toeY * 0.9);
    if (landed) {
      f.state = State::Locked;
      f.lock = f.out;
      f.lock.y = narrow(in.pos.y + toeY);
      f.fell = 0.5 + across(f.out, f.from) * 2.0;
    }
    if (eases) {
      // Roll of the foot: quick enough for a sprint's push-off, never a snap.
      const Real turn = angleBetween(f.roll, roll);
      f.roll = nlerp(f.roll, roll, std::min(1.0 - std::exp(-26.0 * (gaitOn ? 1.6 : 1.0) * dt), 27.0 * dt / std::max(turn, 1e-3)));
    }
  }
  wasOn_ = gaitOn;
  fresh_ = false;
}

/// Where the ankle goes for a foot, with its heel raise.
Legs::Ankle Legs::ankle(const Foot& f) const {
  Ankle a;
  a.q = yawTurn(f.out.yaw) * f.roll;
  if (f.heel > 1e-4) a.q = a.q * fromTurn(f.heel, 0.0, 0.0);
  a.p = Vec3d{f.out.x, f.out.y, f.out.z} - rotate(a.q, d_->rig.offset[Bone::ToeL]);
  return a;
}

Real Legs::fit(const Vec3& hips, const Quat& hipsTurn, Real dt, int only) {
  const Real most = d_->rig.legLength * 0.988;
  Real need = 0.0;
  for (int s = 0; s < 2; ++s) {
    Foot& f = feet[s];
    if (only >= 0 && only != s) continue;
    const Vec3d hip = hips + rotate(hipsTurn, d_->rig.offset[thigh(s)]);
    f.heel = 0.0;
    if (f.state != Foot::State::Locked) continue;  // a foot in the air is simply not reached
    Vec3d to = ankle(f).p - hip;
    Real d = length(to);
    if (d > most) {
      f.heel = clamp((d - most) / 0.13, 0.0, 0.95);
      to = ankle(f).p - hip;
      d = length(to);
    }
    if (d > most) {
      const Real r = flat(to.x, to.z);
      need = std::max(need, -to.y - std::sqrt(std::max(0.05, most * most - r * r)));
    }
  }
  need = clamp(need, 0.0, 0.22);
  // Down quickly, up gently.
  const Real w = need > drop ? 30.0 : 11.0, y = drop - need, e = std::exp(-w * dt), b = dropV_ + w * y;
  drop = need + (y + b * dt) * e;
  dropV_ = (dropV_ - w * b * dt) * e;
  return drop;
}

void Legs::solve(int side, Vec3* p, Quat* q, Quat* local, Real hipYaw) {
  Foot& f = feet[side];
  const Rig& rig = d_->rig;
  const Limb& m = rig.leg[side];
  const int foot = m.c, toe = m.c + 1;
  // Hip joint from the pelvis, then the leg to the foot.
  p[m.a] = rotate(q[0], rig.offset[m.a]) + p[0];
  const Ankle a = ankle(f);
  const Vec3d reach = a.p - p[m.a], d = reach * (1.0 / std::max(1e-4, length(reach)));
  // Knee: "leg down, knee ahead" carried round to where the leg goes. Undefined only for a foot straight above the hip.
  const Real ahead = hipYaw + clamp(angleDelta(hipYaw, f.out.yaw), -1.7, 1.7) * 0.5 + (side ? -0.12 : 0.12);
  const Quat swing = arcTurn(Vec3d{0.0, -1.0, 0.0}, Vec3d{d.x, std::min(d.y, 0.8), d.z});
  Vec3 knee;
  f.knee.steer(knee, q[0], d, rotate(swing, Vec3d{std::sin(ahead), 0.0, std::cos(ahead)}), dt_);
  solveLimb(m, p, q, a.p, knee);
  q[foot] = a.q;
  // The toes stay flat while the heel is up and the foot is down.
  const Vec3 along = rotate(q[foot], Vec3d{0.0, 0.0, 1.0});
  const Real low = 1.0 - smooth((f.out.y - floor - rig.toeHeight) / 0.09), bend = clamp(std::asin(clamp(-along.y, -1.0, 1.0)), 0.0, 1.0) * low;
  local[toe] = fromTurn(-bend, 0.0, 0.0);
  p[toe] = rotate(q[foot], rig.offset[toe]) + p[foot];
  q[toe] = q[foot] * local[toe];
  local[m.a] = relativeTo(q[0], q[m.a]);
  local[m.b] = relativeTo(q[m.a], q[m.b]);
  local[foot] = relativeTo(q[m.b], q[foot]);
}

}  // namespace sb
