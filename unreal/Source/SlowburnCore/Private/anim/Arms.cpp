#include "anim/Arms.h"

namespace sb {

namespace {
constexpr int kChestBone = Bone::Spine3;

/// Slow, never repeating wander of a held weapon.
Real wobble(Real t, Real s) { return std::sin(t * 1.13 + s * 5.1) * 0.5 + std::sin(t * 1.87 + s * 2.3) * 0.32 + std::sin(t * 3.1 + s * 7.7) * 0.18; }

/// Turn about the bone's own axis (X) from rotation a to rotation b, -pi..pi.
Real twistBetween(const Quat& a, const Quat& b) {
  const Quat w = relativeTo(a, b);
  const Real t = 2.0 * std::atan2(static_cast<Real>(w.x), static_cast<Real>(w.w));
  return t > kPi ? t - kTau : t < -kPi ? t + kTau : t;
}

struct Offset {
  Vec3 pos, rot;  // rot: Euler degrees
  Real weight;
};
/// Keyed offsets (Catmull-Rom). `mirror` -1 for the right hand's copy of a left-hand path.
Offset keyed(const std::vector<ReloadKey>& keys, Real t, Real mirror) {
  std::size_t i = 0;
  while (i + 2 < keys.size() && t > keys[i + 1].t) ++i;
  const ReloadKey &a = keys[i], &b = keys[i + 1], &before = keys[i ? i - 1 : 0], &after = keys[std::min(keys.size() - 1, i + 2)];
  const Real h = b.t - a.t, u = clamp01((t - a.t) / h), u2 = u * u, u3 = u2 * u;
  const Real h0 = 2.0 * u3 - 3.0 * u2 + 1.0, h1 = u3 - 2.0 * u2 + u, h2 = 3.0 * u2 - 2.0 * u3, h3 = u3 - u2;
  const auto through = [&](Real vBefore, Real va, Real vb, Real vAfter) {
    const Real ma = (vb - vBefore) / std::max(1e-3, b.t - before.t) * h, mb = (vAfter - va) / std::max(1e-3, after.t - a.t) * h;
    return h0 * va + h1 * ma + h2 * vb + h3 * mb;
  };
  Offset o;
  o.pos = Vec3(through(before.pos.x, a.pos.x, b.pos.x, after.pos.x) * mirror, through(before.pos.y, a.pos.y, b.pos.y, after.pos.y),
               through(before.pos.z, a.pos.z, b.pos.z, after.pos.z));
  o.rot = Vec3(through(before.rot.x, a.rot.x, b.rot.x, after.rot.x), through(before.rot.y, a.rot.y, b.rot.y, after.rot.y) * mirror,
               through(before.rot.z, a.rot.z, b.rot.z, after.rot.z) * mirror);
  o.weight = through(before.w, a.w, b.w, after.w);
  return o;
}
}  // namespace

Vec3 arcLerp(const Vec3d& centre, const Vec3d& a, const Vec3d& b, Real t) {
  const Vec3d ra = a - centre, rb = b - centre, r = lerp(ra, rb, t);
  const Real l = length(r);
  const Real k = l > 1e-3 ? lerp(1.0, lerp(length(ra), length(rb), t) / l, clamp01(l * 6.0)) : 1.0;
  return centre + r * k;
}

void Arms::knock(int side, const Vec3d& push) {
  knockV_[side] = knockV_[side] + push * (15.0 * kE);
  knocked_ = true;
}

void Arms::reset() {
  for (int s = 0; s < 2; ++s) {
    knock_[s] = knockV_[s] = Vec3();
    gapP_[s] = gapPV_[s] = gapR_[s] = gapRV_[s] = Vec3();
    hinge_[s].reset();
    kick_[s].set(0.0);
    rise_[s].set(0.0);
    roll_[s].set(0.0);
    yaw_[s].set(0.0);
  }
  knocked_ = false;
  fresh_ = true;
}

void Arms::fire(Real strength, int side, Real jitter, bool both) {
  const RecoilTuning& r = d_->tune.recoil;
  const Real w = r.handRate, k = strength * (both ? r.twoHand : 1.0);
  kick_[side].kick(r.kick * k, w);
  rise_[side].kick(r.rise * kDegree * k, w * 0.8);
  roll_[side].kick(r.roll * kDegree * k * jitter, w * 0.7);
  yaw_[side].kick(r.roll * 0.5 * kDegree * k * jitter, w * 0.8);
}

void Arms::solve(const ArmsIn& in, Vec3* p, Quat* q, Quat* local) {
  const Real dt = in.dt, rate = d_->tune.recoil.handRate;
  const Rig& rig = d_->rig;
  for (int s = 0; s < 2; ++s) {
    kick_[s].step(0.0, rate, 1.0, dt);
    rise_[s].step(0.0, rate * 0.8, 1.0, dt);
    roll_[s].step(0.0, rate * 0.7, 1.0, dt);
    yaw_[s].step(0.0, rate * 0.8, 1.0, dt);
  }
  Frame f;
  const Quat& chest = q[kChestBone];
  // The aim's up leans with the body, so a sideways dive shoots sideways.
  const Real level = std::cos(in.pitch), lean = d_->tune.aim.gunRoll;
  f.aim = lookTurn(Vec3d{std::sin(in.yaw) * level, std::sin(in.pitch), std::cos(in.yaw) * level},
                   Vec3d(rotate(chest, Vec3d{0.0, 1.0, 0.0})) * lean + Vec3d{0.0, 1.0 - lean, 0.0});
  for (int s = 0; s < 2; ++s) f.shoulder[s] = rotate(chest, rig.rest[upperArm(s)] - rig.rest[kChestBone]) + p[kChestBone];

  // Wanted hands; without a grip on the weapon, where the clip has them.
  const Real grip = in.hold ? in.grip : 0.0;
  if (grip > 0.002) {
    if (in.hold->kind == HoldKind::Dual) dual(in, f, p, q);
    else twoHanded(in, f, p, q);
  }
  if (grip < 0.999)
    for (int s = 0; s < 2; ++s) {
      Grasp& h = f.hand[s];
      const int n = hand(s);
      if (grip > 0.002) h = Grasp{arcLerp(f.shoulder[s], p[n], h.p, grip), slerp(q[n], h.q, grip)};
      else h = Grasp{p[n], q[n]};
    }
  if (knocked_) {
    Real most = 0.0;
    const Real decay = std::exp(-15.0 * dt);
    for (int s = 0; s < 2; ++s) {
      springHome(knock_[s], knockV_[s], 15.0, dt, decay);
      f.hand[s].p = f.hand[s].p + knock_[s];
      most = std::max(most, std::fabs(knock_[s].x) + std::fabs(knockV_[s].x) * 0.02);
      most = std::max(most, std::fabs(knock_[s].y) + std::fabs(knockV_[s].y) * 0.02);
      most = std::max(most, std::fabs(knock_[s].z) + std::fabs(knockV_[s].z) * 0.02);
    }
    if (in.hold && in.hold->kind != HoldKind::Dual) f.hand[0].p = f.hand[0].p + knock_[1];  // both hands are on the same thing
    if (most < 1e-4) knocked_ = false;
  }
  care_ = in.blending ? 1.0 : grip;
  settle(f, p, q, dt, care_);
  if (grip > 0.002 || busy_ || in.floor > -1e8) {
    for (int s = 0; s < 2; ++s) bend(s, in, f, grip, p, q, local);
    idle_ = false;
  } else if (!idle_) {
    idle_ = true;
    hinge_[0].reset();
    hinge_[1].reset();
  }
  socket(p, q);
}

/// A gun in each hand.
void Arms::dual(const ArmsIn& in, Frame& f, const Vec3* p, const Quat* q) const {
  const HoldTuning& w = *in.hold;
  const TuckTuning& tuck = d_->tune.tucked;
  const AimTuning& at = d_->tune.aim;
  const Quat& chest = q[kChestBone];
  for (int s = 0; s < 2; ++s) {
    const Real sg = s ? -1.0 : 1.0;
    const Vec3d shoulder = f.shoulder[s];
    // Across the body the far arm gives up and tucks its gun in.
    const Vec3 ahead = unrotate(chest, rotate(f.aim, Vec3d{0.0, 0.0, 1.0}));
    const Real own = 1.0 - smooth((-ahead.x * sg - tuck.from) / (tuck.to - tuck.from));
    const Real n1 = wobble(in.clock, s + 0.3), n2 = wobble(in.clock * 0.83, s + 3.7), sway = in.sway * w.sway;
    // Aimed.
    Grasp g;
    g.p = rotate(f.aim, Vec3d{-sg * w.inset + n1 * at.swayPos * sway, w.raise + n2 * at.swayPos * sway + rise_[s].x * 0.06,
                              w.reach * in.reach - (s ? w.stagger : 0.0) - kick_[s].x}) + shoulder;
    const Real a = at.swayAngle * kDegree * sway;
    g.q = f.aim * fromTurn(-rise_[s].x + n2 * a, yaw_[s].x * sg + n1 * a, roll_[s].x + w.cant * kDegree * sg);
    if (own < 0.999) {
      const Vec3 away = rotate(chest, Vec3d{tuck.pos.x * sg, tuck.pos.y, tuck.pos.z}) + shoulder;
      g.p = arcLerp(shoulder, away, g.p, own);
      g.q = slerp(chest * eulerTurn(-tuck.pitch, tuck.yaw * sg, 0.0), g.q, own);
    }
    if (reload >= 0.0) {
      const Offset k = keyed(d_->tune.reload.dual, clamp01(reload * 1.06 - (s ? 0.06 : 0.0)), sg);
      const Real away = clamp01(static_cast<float>(k.weight));
      g.p = arcLerp(shoulder, g.p, Vec3(rotate(chest, k.pos) + shoulder), away);
      g.q = slerp(g.q, chest * eulerTurn(-k.rot.x, k.rot.y, k.rot.z), away);
    }
    const Grasp aimed = handFor(s, g);
    // Carried: the clip's swinging arm, or held low.
    const Vec3d& low = s ? w.low.r : w.low.l;
    const Real carry = 1.0 - in.swing;
    g.p = rotate(chest, Vec3d{low.x, low.y + 0.004 * wobble(in.clock * 0.7, s + 9.0), low.z}) + shoulder;
    g.q = chest * eulerTurn(-w.low.pitch, w.low.yaw * sg, w.low.roll * sg);
    Grasp carried = handFor(s, g);
    carried.p = arcLerp(shoulder, p[hand(s)], carried.p, carry);
    carried.q = slerp(q[hand(s)], carried.q, carry);
    const Real e = smooth(in.aim[s]);
    f.hand[s] = Grasp{arcLerp(shoulder, carried.p, aimed.p, e), slerp(carried.q, aimed.q, e)};
  }
}

/// One weapon, held by the right hand and steadied by the left.
void Arms::twoHanded(const ArmsIn& in, Frame& f, const Vec3* p, const Quat* q) {
  const HoldTuning& w = *in.hold;
  const AimTuning& at = d_->tune.aim;
  const ReloadTuning& rl = d_->tune.reload;
  const Quat& chest = q[kChestBone];
  const Vec3d shoulder = f.shoulder[1];
  const Real aim = smooth(in.aim[1]);
  const Real n1 = wobble(in.clock, 1.3), n2 = wobble(in.clock * 0.83, 4.7), sway = in.sway * w.sway;
  const Real rise = rise_[1].x + rise_[0].x, kick = kick_[1].x + kick_[0].x;
  // Aimed: the stock sits in the shoulder and the weapon rocks about it; a hip weapon swings on the hip.
  const Vec3d seat{w.grip.x + in.gun[0], w.grip.y + in.gun[1], w.grip.z + in.gun[2] - w.pivot};
  Vec3 pivot;
  if (w.kind == HoldKind::Hip) {
    // Beside the hip whichever way up the body is: up the spine, and across it towards the aim.
    const Vec3d up = rotate(chest, Vec3d{0.0, 1.0, 0.0});
    const Vec3d ahead = rotate(f.aim, Vec3d{0.0, 0.0, 1.0}) + Vec3d(rotate(chest, Vec3d{0.0, 0.0, 1.0})) * 0.35;
    pivot = rotate(frameTurn(cross(up, ahead), up), seat);
  } else {
    pivot = rotate(f.aim, seat);
  }
  const Real a = at.swayAngle * kDegree * sway;
  Grasp g;
  g.q = f.aim * fromTurn(-rise + n2 * a, yaw_[1].x + n1 * a, roll_[1].x + (w.cant + in.gun[3]) * kDegree);
  g.p = pivot + (rotate(g.q, Vec3d{n1 * at.swayPos * sway, n2 * at.swayPos * sway, w.pivot - kick}) + shoulder);
  // Carried: low across the body, or the way this lot do it.
  const LowCarry& low = in.low ? *in.low : w.low;
  g.p = arcLerp(shoulder, Vec3(rotate(chest, low.r) + shoulder), g.p, aim);
  g.q = slerp(chest * eulerTurn(-low.pitch, low.yaw, low.roll), g.q, aim);
  if (reload >= 0.0) {
    const Offset k = keyed(rl.tilt, reload, 1.0);
    g.p = g.p + rotate(chest, k.pos);
    g.q = g.q * eulerTurn(-k.rot.x, k.rot.y, k.rot.z);
  }
  f.hand[1] = handFor(1, g);

  // Off hand: on the fore-end, or fetching a magazine.
  const Quat open = frameTurn(w.fingers, w.palm * -1.0);
  const Vec3 foreEnd = rotate(g.q, hasSupport ? Vec3d(support) : in.foe ? w.foeSupport : w.support);
  Vec3 palm = foreEnd;  // from the weapon's origin
  Quat turn = g.q * open;
  if (reload >= 0.0) {
    const std::vector<SpotKey>& path = rl.off;
    std::size_t n = 0;
    while (n + 2 < path.size() && reload > path[n + 1].t) ++n;
    const Real u = smooth((reload - path[n].t) / std::max(1e-3, path[n + 1].t - path[n].t));
    const Grasp from = spot(path[n].at, g, foreEnd, open, p, q), to = spot(path[n + 1].at, g, foreEnd, open, p, q);
    palm = lerp(from.p, to.p, u) - g.p;
    turn = slerp(from.q, to.q, u);
  }
  Grasp& off = f.hand[0];
  off.p = Vec3d(g.p) + palm - rotate(turn, d_->tune.support.pos);
  off.q = turn;
  const Vec3d other = f.shoulder[0];
  // Some carry it one-handed: the off arm is the clip's until the gun comes up.
  const Real loose = in.low && !in.low->offHand && reload < 0.0 ? 1.0 - smooth(in.aim[1] * 1.6) : 0.0;
  if (loose > 0.001) {
    off.p = arcLerp(other, off.p, p[Bone::HandL], loose);
    off.q = slerp(off.q, q[Bone::HandL], loose);
  }
  // Out of reach (the aim is far behind the left shoulder): let go and hold the arm in.
  const Real slack = smooth((length(off.p - other) - 0.56) / 0.12) * (1.0 - loose);
  if (slack > 0.001) {
    off.p = arcLerp(other, off.p, Vec3(rotate(chest, Vec3d{0.08, -0.3, 0.24}) + other), slack);
    off.q = slerp(off.q, chest * eulerTurn(10.0, -70.0, 30.0), slack);
  }
  loose_ = loose;
}

/// World place and hand rotation of a named spot of the reload. `foreEnd`: where the hand normally holds, seen from the
/// weapon's origin, world axes.
Grasp Arms::spot(ReloadSpot at, const Grasp& weapon, const Vec3& foreEnd, const Quat& open, const Vec3* p, const Quat* q) const {
  const ReloadTuning& t = d_->tune.reload;
  if (at == ReloadSpot::Belt)
    return Grasp{rotate(q[0], t.belt) + p[0], q[0] * frameTurn(Vec3d{0.1, -0.9, 0.35}, Vec3d{1.0, 0.1, 0.0})};
  Vec3 from = foreEnd;
  if (at == ReloadSpot::Magazine) from = rotate(weapon.q, t.magazine);
  if (at == ReloadSpot::Seat) from = rotate(weapon.q, t.seat);
  return Grasp{from + weapon.p, weapon.q * open};
}

/// The hand that would hold a weapon there.
Grasp Arms::handFor(int side, const Grasp& weapon) const {
  const GripTuning& g = d_->tune.grip[side];
  Grasp h;
  h.q = turnFrom(g.frame, weapon.q);
  h.p = weapon.p - rotate(h.q, g.pos);
  return h;
}

/// Absorb sudden changes of plan (weapon switch, action change) in chest axes, so hands never teleport.
void Arms::settle(Frame& f, const Vec3* p, const Quat* q, Real dt, Real care) {
  const Quat& chest = q[kChestBone];
  const Vec3d origin = p[kChestBone];
  const Real decay = std::exp(-17.0 * dt);
  busy_ = false;
  for (int s = 0; s < 2; ++s) {
    Grasp h{unrotate(chest, f.hand[s].p - origin), relativeTo(chest, f.hand[s].q)};
    if (cut_ && !fresh_) {
      gapP_[s] = asked_[s].p - h.p;
      gapR_[s] = toTurn(turnFrom(h.q, asked_[s].q));
      gapPV_[s] = gapRV_[s] = Vec3();
    }
    springHome(gapP_[s], gapPV_[s], 17.0, dt, decay);
    springHome(gapR_[s], gapRV_[s], 17.0, dt, decay);
    h.p = h.p + gapP_[s];
    h.q = normalised(fromTurn(gapR_[s]) * h.q);
    if (!fresh_ && dt > 0.0) limit(s, h, dt, care);
    asked_[s] = h;
    f.hand[s] = Grasp{rotate(chest, h.p) + origin, chest * h.q};
    const Vec3 &g = gapP_[s], &r = gapR_[s];
    if (std::fabs(g.x) > 0.002 || std::fabs(g.y) > 0.002 || std::fabs(g.z) > 0.002 || std::fabs(r.x) > 0.01 || std::fabs(r.y) > 0.01 || std::fabs(r.z) > 0.01)
      busy_ = true;
  }
  cut_ = false;
  fresh_ = false;
  if (held_ > 0) {
    busy_ = true;
    --held_;
  }
}

/// An arm swings round its shoulder, and a wrist turns, only so fast. `h`: wanted hand, chest axes.
void Arms::limit(int side, Grasp& h, Real dt, Real care) {
  const Rig& rig = d_->rig;
  const Vec3d shoulder = rig.rest[upperArm(side)] - rig.rest[kChestBone];
  const Vec3d a = asked_[side].p - shoulder, b = h.p - shoulder;
  const Real la = std::max(1e-3, length(a)), lb = std::max(1e-3, length(b)), top = lerp(46.0, 17.0, care) * dt;
  const Real angle = std::acos(clamp(dot(a, b) / (la * lb), -1.0, 1.0));
  const Real size = std::max(0.15, la + clamp(lb - la, -9.0 * dt, 9.0 * dt));
  if (angle > top || size != lb) {
    const Vec3d from{a.x / la, a.y / la, a.z / la};
    const Quat swing = power(arcTurn(from, Vec3d{b.x / lb, b.y / lb, b.z / lb}), angle > top ? top / angle : 1.0);
    h.p = rotate(swing, from * size) + shoulder;
    held_ = 3;
  }
  const Quat turn = turnFrom(asked_[side].q, h.q);
  const Real turned = 2.0 * std::acos(clamp(std::fabs(turn.w), 0.0, 1.0)), most = lerp(50.0, 21.0, care) * dt;
  if (turned > most) {
    h.q = normalised(power(turn, most / turned) * asked_[side].q);
    held_ = 3;
  }
}

/// Clavicle, two-bone solve and forearm twist for one arm.
void Arms::bend(int side, const ArmsIn& in, Frame& f, Real grip, Vec3* p, Quat* q, Quat* local) {
  const Rig& rig = d_->rig;
  const Limb& m = rig.arm[side];
  const int clavicle = m.a - 1;
  const Real sg = side ? -1.0 : 1.0, lowest = in.floor;
  const Quat chest = q[kChestBone];
  const Quat clipUpper = q[m.a], clipFore = q[m.b];  // the clip's own arm, for its roll
  Vec3& to = f.hand[side].p;
  const Vec3& shoulder = f.shoulder[side];
  if (to.y < lowest + 0.07) to.y = static_cast<float>(lowest + 0.07);
  // A hand pushed right up against its own shoulder has no direction: keep it a forearm's breadth in front.
  const Real tooClose = 0.18 - length(to - shoulder);
  if (tooClose > 0.0) {
    const Vec3 out = rotate(chest, Vec3d{0.0, 0.0, tooClose * 1.6});
    to = to + Vec3d{out.x, std::max(0.0f, out.y), out.z};
  }
  // Which way the arm goes, chest axes.
  const Vec3d raw = to - shoulder;
  const Vec3 way = unrotate(chest, raw * (1.0 / std::max(1e-4, length(raw))));
  const Real share = d_->tune.aim.clavicle;
  const Real up = std::asin(clamp(way.y, -1.0, 1.0)) * (way.y > 0.0f ? share * 1.25 : share * 0.3);
  const Real forward = std::asin(clamp(way.z, -1.0, 1.0)) * share - kick_[side].x * 1.6;
  // The clip's elbow direction, before the shoulder moves.
  const Vec3 clipElbow = rotate(q[m.a], Vec3d{0.0, 0.0, -1.0});
  local[clavicle] = nlerp(local[clavicle], fromTurn(0.0, -forward * sg, up * sg), grip);
  q[clavicle] = chest * local[clavicle];
  p[clavicle] = p[kChestBone] + rotate(chest, rig.offset[clavicle]);
  p[m.a] = p[clavicle] + rotate(q[clavicle], rig.offset[m.a]);
  // Elbow: a direction carried round with the arm from "pointing ahead, elbow down and out". Only straight back is
  // undefined, and arms do not go there.
  const Real spread = ((in.hold ? in.hold->elbow : 35.0) + in.elbow) * kDegree;
  const Quat swing = arcTurn(Vec3d{0.0, 0.0, 1.0}, Vec3d{way.x, way.y, std::max(static_cast<Real>(way.z), -0.86)});
  const Vec3 ownElbow = rotate(chest, rotate(swing, Vec3d{std::sin(spread) * sg, -std::cos(spread), 0.0}));
  const bool dualHold = !in.hold || in.hold->kind == HoldKind::Dual;
  const Real own = grip * (dualHold ? std::max(smooth(in.aim[side]), 1.0 - in.swing) : side ? 1.0 : 1.0 - loose_);
  const Vec3d a = p[m.a], reach = to - a;
  const Real distance = length(reach), d = std::min(distance, m.l1 + m.l2 - 1e-3);
  const Vec3d dir = reach * (1.0 / std::max(1e-4, distance));
  Vec3 bent;
  // Until elbow and rolls have met the clip's own arm it is not handed back.
  if (hinge_[side].steer(bent, chest, dir, lerp(clipElbow, ownElbow, own), in.dt, lerp(34.0, 13.0, care_)) > 0.06) held_ = 3;
  Vec3d pole = bent;
  // Keep the elbow off the floor: swing it up round the line of the arm.
  const Real ca = clamp((m.l1 * m.l1 + d * d - m.l2 * m.l2) / (2.0 * m.l1 * std::max(d, 0.05)), -1.0, 1.0);
  const Real radius = m.l1 * std::sqrt(1.0 - ca * ca), centre = a.y + dir.y * m.l1 * ca;
  if (centre - radius < lowest + 0.05 && radius > 0.01) {
    const Real highest = std::sqrt(std::max(1e-4, 1.0 - dir.y * dir.y));  // a unit pole can point no higher
    const Vec3d e1{-dir.x * dir.y / highest, highest, -dir.z * dir.y / highest};
    const Vec3d e2 = cross(dir, e1);
    const Real most = std::acos(clamp((lowest + 0.05 - centre) / (radius * highest), -1.0, 1.0));
    const Real al = clamp(std::atan2(dot(pole, e2), dot(pole, e1)), -most, most);
    pole = e1 * std::cos(al) + e2 * std::sin(al);
    hinge_[side].seed(chest, dir, pole);
  }
  solveLimb(m, p, q, to, pole);
  q[m.c] = f.hand[side].q;
  // Half of the hand's roll happens in the forearm; an arm that belongs to the clip keeps the clip's own roll.
  const bool shared = grip < 0.999;
  const Real wrist = twistBetween(q[m.b], q[m.c]) * 0.5, clipRoll = shared ? twistBetween(q[m.b], clipFore) : wrist;
  rollTowards(upperRoll_[side], shared ? twistBetween(q[m.a], clipUpper) * (1.0 - grip) : 0.0, in.dt);
  if (std::fabs(upperRoll_[side]) > 1e-4) q[m.a] = q[m.a] * fromTurn(upperRoll_[side], 0.0, 0.0);
  rollTowards(foreRoll_[side], clipRoll + (wrist - clipRoll) * grip, in.dt);
  q[m.b] = q[m.b] * fromTurn(foreRoll_[side], 0.0, 0.0);
  local[m.a] = relativeTo(q[clavicle], q[m.a]);
  local[m.b] = relativeTo(q[m.a], q[m.b]);
  local[m.c] = relativeTo(q[m.b], q[m.c]);
}

void Arms::rollTowards(Real& roll, Real to, Real dt) {
  roll = static_cast<float>(idle_ ? to : roll + clamp((to - roll) * (1.0 - std::exp(-45.0 * dt)), -11.0 * dt, 11.0 * dt));
  if (std::fabs(to - roll) > 0.06) held_ = 3;
}

void Arms::reroll(int side, Quat* q, Real k) const {
  const Limb& m = d_->rig.arm[side];
  q[m.a] = q[m.a] * fromTurn(upperRoll_[side] * k, 0.0, 0.0);
  q[m.b] = q[m.b] * fromTurn(foreRoll_[side] * k, 0.0, 0.0);
}

void Arms::socket(const Vec3* p, const Quat* q) {
  for (int s = 0; s < 2; ++s) {
    const GripTuning& g = d_->tune.grip[s];
    const int n = hand(s);
    gun[s] = Grasp{rotate(q[n], g.pos) + p[n], normalised(q[n] * g.frame)};
  }
}

}  // namespace sb
