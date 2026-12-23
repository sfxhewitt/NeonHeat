#include "anim/Tuning.h"

#include <cstring>
#include <utility>

namespace sb {

namespace {
const char* const kHoldNames[kHoldCount] = {"twins", "pistol", "smg", "shotgun", "rifle", "cannon"};
const char* const kWeaponNames[5] = {"twins", "hornet", "loudhailer", "longshot", "shunt"};
const char* const kStyleNames[kStyleCount] = {"runner", "scrapper", "chorister", "guard", "heavy", "boss"};
const char* const kTableNames[kTables] = {"fwd", "side", "back"};
const char* const kSideNames[2] = {"l", "r"};
const char* const kLegNames[5] = {"flex", "abd", "turn", "knee", "ankle"};

/// Reads one object of the file and remembers the first thing that was not there.
class Reader {
 public:
  Reader(const Json* json, std::string path, std::string& error) : json_(json), path_(std::move(path)), error_(&error) {
    if (!json_) missing("");
  }
  Reader in(const std::string& name) const {
    const Json* child = json_ ? json_->at(name.c_str()) : nullptr;
    return Reader(child, path_.empty() ? name : path_ + "." + name, *error_);
  }
  bool has(const char* name) const {
    const Json* v = json_ ? json_->at(name) : nullptr;
    return v && !v->isNull();
  }
  Real num(const char* name) const {
    const Json* v = json_ ? json_->at(name) : nullptr;
    if (!v || !v->isNumber()) missing(name);
    return v ? v->asNumber() : 0.0;
  }
  Real num(const char* name, Real fallback) const { return has(name) ? num(name) : fallback; }
  void row(const char* name, Real* out, std::size_t count) const {
    if (!json_ || json_->numbers(name, out, count) != count) missing(name);
  }
  Vec3d vec(const char* name) const {
    Real v[3] = {};
    row(name, v, 3);
    return Vec3d{v[0], v[1], v[2]};
  }
  std::vector<double> list(const char* name, std::size_t atLeast) const {
    std::vector<double> v = json_ ? json_->numbers(name) : std::vector<double>();
    if (v.size() < atLeast) {
      missing(name);
      v.resize(atLeast);
    }
    return v;
  }
  std::string str(const char* name) const {
    const Json* v = json_ ? json_->at(name) : nullptr;
    if (!v || !v->isString()) missing(name);
    return v ? v->asString() : "";
  }
  /// Members of a list, each as a reader of its own.
  std::vector<Reader> each(const char* name, std::size_t atLeast) const {
    std::vector<Reader> out;
    const Json* v = json_ ? json_->at(name) : nullptr;
    if (!v || v->size() < atLeast) {
      missing(name);
      return out;
    }
    for (std::size_t k = 0; k < v->size(); ++k) out.push_back(in(std::string(name) + "." + std::to_string(k)));
    return out;
  }
  void missing(const char* name) const {
    if (error_->empty()) *error_ = "anim.json: missing or wrong: " + path_ + (path_.empty() || !*name ? "" : ".") + name;
  }

 private:
  const Json* json_;
  std::string path_;
  std::string* error_;
};

int nameIndex(const char* const* names, int count, const std::string& name) {
  for (int k = 0; k < count; ++k)
    if (name == names[k]) return k;
  return -1;
}

LowCarry readLow(const Reader& r) {
  LowCarry low;
  low.r = r.vec("r");
  if (r.has("l")) low.l = r.vec("l");
  low.pitch = r.num("pitch");
  low.yaw = r.num("yaw");
  low.roll = r.num("roll");
  low.offHand = r.num("hand", 1.0) != 0.0;
  return low;
}

HoldTuning readHold(const Reader& r, const SupportTuning& common) {
  HoldTuning h;
  const std::string kind = r.str("kind");
  if (kind == "dual") h.kind = HoldKind::Dual;
  else if (kind == "shoulder") h.kind = HoldKind::Shoulder;
  else if (kind == "hip") h.kind = HoldKind::Hip;
  else r.missing("kind");
  h.chestYaw = r.num("chestYaw");
  h.chestPitch = r.num("chestPitch");
  h.stanceYaw = r.num("stanceYaw");
  h.elbow = r.num("elbow");
  h.sway = r.num("sway");
  h.cant = r.num("cant");
  h.grip = r.vec("grip");
  h.support = r.vec("support");
  h.foeSupport = r.has("foe") ? r.vec("foe") : h.support;
  h.pivot = r.num("pivot", 0.2);
  h.headTilt = r.num("headTilt", 0.0);
  h.fingers = r.has("fingers") ? r.vec("fingers") : common.fingers;
  h.palm = r.has("palm") ? r.vec("palm") : common.palm;
  h.low = readLow(r.in("low"));
  if (h.kind == HoldKind::Dual) {
    h.reach = r.num("reach");
    h.inset = r.num("inset");
    h.raise = r.num("raise");
    h.stagger = r.num("stagger");
    if (!r.has("low.l")) r.missing("low.l");
  }
  return h;
}

StanceTuning readStance(const Reader& r) {
  StanceTuning s;
  for (int k = 0; k < 2; ++k) r.row(kSideNames[k], s.foot[k], 4);
  r.row("hips", s.hips, 3);
  return s;
}

std::vector<ReloadKey> readKeys(const Reader& r, const char* name) {
  std::vector<ReloadKey> out;
  for (const Reader& k : r.each(name, 2)) out.push_back(ReloadKey{k.num("t"), k.num("w", 0.0), k.vec("pos"), k.vec("rot")});
  return out;
}

const Clip* readClip(const Reader& r, const ClipBank& bank) {
  const Clip* c = bank.find(r.str("clip").c_str());
  if (!c) r.missing("clip");
  return c;
}
ClipAction readAction(const Reader& r, const ClipBank& bank) {
  ClipAction a;
  a.clip = readClip(r, bank);
  a.from = r.num("from");
  a.to = r.num("to");
  a.rate = r.num("rate");
  a.blend = r.num("blend");
  a.aim = r.num("aim");
  a.spine = r.num("spine");
  a.walks = r.str("legs") == "auto";
  a.alongPath = r.str("heading") == "move";
  a.resume = r.num("resume");
  return a;
}

StyleTuning readStyle(const Reader& r) {
  StyleTuning s;
  const std::string walk = r.str("walk");
  if (walk == "walk") s.walk = GaitId::Walk;
  else if (walk == "formal") s.walk = GaitId::Formal;
  else r.missing("walk");
  s.hunch = r.num("hunch");
  s.head = r.num("head");
  s.width = r.num("width");
  s.drop = r.num("drop");
  s.elbow = r.num("elbow");
  r.row("gun", s.gun, 4);
  s.stance = r.num("stance");
  s.sway = r.num("sway");
  s.lean = r.num("lean");
  s.bounce = r.num("bounce");
  s.step = r.num("step");
  s.cadence = r.num("cadence");
  s.turn = r.num("turn");
  s.recoil = r.num("recoil");
  s.flinch = r.num("flinch");
  s.aimRate = r.num("aimRate");
  s.servo = r.num("servo");
  s.reach = r.num("reach");
  s.carries = r.has("low");
  if (s.carries) s.low = readLow(r.in("low"));
  return s;
}
}  // namespace

bool styleFromName(const char* name, Style& out) {
  const int k = nameIndex(kStyleNames, kStyleCount, name);
  if (k >= 0) out = static_cast<Style>(k);
  return k >= 0;
}

bool Tuning::load(const Json& json, const ClipBank& bank, std::string& error) {
  error.clear();
  const Reader file(&json, "", error);

  const Reader g = file.in("grip");
  for (int s = 0; s < 2; ++s) {
    const Reader h = g.in(kSideNames[s]);
    const Vec3d barrel = h.vec("barrel"), up = h.vec("up");
    grip[s].pos = h.vec("pos");
    grip[s].frame = frameTurn(cross(up, barrel), up);
  }
  support = SupportTuning{g.vec("support.pos"), g.vec("support.fingers"), g.vec("support.palm")};

  for (int w = 0; w < 5; ++w) {
    holdOf[w] = nameIndex(kHoldNames, kHoldCount, file.in("holdOf").str(kWeaponNames[w]));
    if (holdOf[w] < 0) {
      file.in("holdOf").missing(kWeaponNames[w]);
      holdOf[w] = 0;
    }
  }
  for (int h = 0; h < kHoldCount; ++h) holds[h] = readHold(file.in("holds").in(kHoldNames[h]), support);

  const Reader tk = file.in("tucked");
  tucked = TuckTuning{tk.vec("pos"), tk.num("pitch"), tk.num("yaw"), tk.num("from"), tk.num("to")};

  const Reader a = file.in("aim");
  aim = AimTuning{a.num("gun"), a.num("chest"), a.num("head"), a.num("raise"), a.num("maxTwist"), a.num("maxHeadYaw"), a.num("maxHeadPitch"),
                  a.num("pitchChest"), a.num("calm"), a.num("clavicle"), a.num("gunRoll"), a.num("feed"), a.num("swayAngle"), a.num("swayPos")};

  const Reader b = file.in("body");
  body.turnAim = b.num("turnAim");
  body.turnIdle = b.num("turnIdle");
  body.settle = b.num("settle");
  body.settleMin = b.num("settleMin");
  body.turnRate = b.num("turnRate");
  body.moveRate = b.num("moveRate");
  body.hipsMax = b.num("hipsMax");
  body.hipsShare = b.num("hipsShare");
  body.toBack = b.num("toBack");
  body.toFront = b.num("toFront");
  body.lean = b.num("lean");
  body.leanMax = b.num("leanMax");
  body.leanRate = b.num("leanRate");
  body.leanDamp = b.num("leanDamp");
  body.leanSpeed = b.num("leanSpeed");
  body.leanBack = b.num("leanBack");
  body.accelTime = b.num("accelTime");
  b.row("swing", body.swing, 3);
  body.bobRate = b.num("bobRate");
  body.bobDamp = b.num("bobDamp");
  body.stopBob = b.num("stopBob");
  body.landBob = b.num("landBob");
  body.breath = b.num("breath");
  body.breathAmp = b.num("breathAmp");

  const Reader gt = file.in("gait");
  gait.table.clear();
  for (std::size_t k = 0; k < gt.each("table", 2).size(); ++k) {
    Real v[8] = {};
    gt.row(("table." + std::to_string(k)).c_str(), v, 8);
    gait.table.push_back(GaitRow{v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7]});
  }
  gait.crouch.clear();
  for (std::size_t k = 0; k < gt.each("crouch", 2).size(); ++k) {
    Real v[2] = {};
    gt.row(("crouch." + std::to_string(k)).c_str(), v, 2);
    gait.crouch.push_back(CrouchRow{v[0], v[1]});
  }
  gait.start = gt.num("start");
  gait.stop = gt.num("stop");
  gait.release = gt.num("release");
  gait.drift = gt.num("drift");
  gait.stepTime = gt.num("stepTime");
  gait.stepLift = gt.num("stepLift");
  gait.stepError = gt.num("stepError");
  gait.stepYaw = gt.num("stepYaw");
  gait.stepGap = gt.num("stepGap");

  idle = readStance(file.in("stance.idle"));
  aimed = readStance(file.in("stance.aim"));
  crouched = readStance(file.in("stance.crouch"));

  const Reader rc = file.in("recoil");
  recoil = RecoilTuning{rc.num("handRate"), rc.num("bodyRate"), rc.num("kick"), rc.num("rise"), rc.num("roll"), rc.num("torsoPitch"), rc.num("torsoYaw"), rc.num("twoHand")};

  const Reader rl = file.in("reload");
  reload.dual = readKeys(rl, "dual");
  reload.tilt = readKeys(rl, "tilt");
  reload.off.clear();
  for (const Reader& k : rl.each("off", 2)) {
    static const char* const kSpots[4] = {"support", "mag", "seat", "belt"};
    const int spot = nameIndex(kSpots, 4, k.str("at"));
    if (spot < 0) k.missing("at");
    reload.off.push_back(SpotKey{k.num("t"), static_cast<ReloadSpot>(std::max(spot, 0))});
  }
  reload.magazine = rl.vec("mag");
  reload.seat = rl.vec("seat");
  reload.belt = rl.vec("belt");

  const Reader dv = file.in("dive");
  dive.coil = dv.num("coil");
  dive.coilDrop = dv.num("coilDrop");
  dive.push = dv.num("push");
  dive.rollRate = dv.num("rollRate");
  dive.drift = dv.num("drift");
  dive.reach = dv.num("reach");
  const std::vector<double> times = dv.list("times", 2);
  dive.times.clear();
  for (const double t : times) dive.times.push_back(static_cast<float>(t));
  for (int t = 0; t < kTables; ++t) {
    const Reader k = dv.in(kTableNames[t]);
    std::vector<Shape>& keys = dive.keys[t];
    keys.assign(times.size(), Shape{});
    const auto channel = [&](const std::string& name, int at) {
      const std::vector<double> v = k.list(name.c_str(), times.size());
      for (std::size_t n = 0; n < times.size(); ++n) keys[n][static_cast<std::size_t>(at)] = static_cast<float>(v[n]);
    };
    channel("pelvis", kPelvis);
    channel("chest", kChest);
    channel("height", kHeight);
    channel("twist", kTwist);
    for (int s = 0; s < 2; ++s)
      for (int c = 0; c < 5; ++c) channel(std::string(kSideNames[s]) + "." + kLegNames[c], (s ? kLegR : kLegL) + c);

    const Reader ld = file.in("land").in(kTableNames[t]);
    Shape& lying = land.shape[t];
    lying = Shape{};
    lying[kPelvis] = static_cast<float>(ld.num("pelvis"));
    lying[kChest] = static_cast<float>(ld.num("chest"));
    lying[kTwist] = static_cast<float>(ld.num("twist"));
    for (int s = 0; s < 2; ++s) {
      Real leg[5] = {};
      ld.row(kSideNames[s], leg, 5);
      for (int c = 0; c < 5; ++c) lying[static_cast<std::size_t>((s ? kLegR : kLegL) + c)] = static_cast<float>(leg[c]);
    }
    ld.row("kick", land.kick[t], 2);
  }

  const Reader rv = file.in("recover");
  recover.time = rv.num("time");
  recover.slow = rv.num("slow");
  rv.row("steps", recover.steps, 2);
  recover.stepTime = rv.num("stepTime");
  recover.times = rv.list("times", 2);
  recover.tilt = rv.list("tilt", recover.times.size());
  recover.height = rv.list("height", recover.times.size());

  const Reader fl = file.in("flinch");
  flinch = FlinchTuning{fl.num("bone"), fl.num("parent"), fl.num("spine"), fl.num("head"), fl.num("hips"), fl.num("drop"),
                        fl.num("hand"), fl.num("aim"), fl.num("rate"), fl.num("damp"), fl.num("max")};

  const Reader ac = file.in("actions");
  actions.roll = readAction(ac.in("roll"), bank);
  actions.slide = readAction(ac.in("slide"), bank);
  actions.getup = readAction(ac.in("getup"), bank);
  actions.knockdown = readAction(ac.in("knockdown"), bank);
  actions.throwing = readAction(ac.in("throw"), bank);
  actions.dance = readAction(ac.in("dance"), bank);
  actions.talk = readAction(ac.in("talk"), bank);
  actions.melee.clear();
  for (const Reader& m : file.each("melee", 1)) {
    ClipAction hit;
    hit.clip = readClip(m, bank);
    hit.from = m.num("from");
    hit.to = m.num("to");
    hit.rate = m.num("rate");
    hit.blend = 0.06;
    hit.walks = true;
    hit.resume = 0.75;
    actions.melee.push_back(hit);
  }
  // The vault is the one action that has never been in the tuning file.
  ClipAction& vault = actions.vault;
  vault = ClipAction{};
  vault.clip = bank.find("NinjaJump_Start");
  vault.from = 0.13;
  vault.to = 0.62;
  vault.blend = 0.07;
  vault.aim = 0.6;
  vault.spine = 0.4;
  vault.alongPath = true;
  vault.resume = 0.5;
  if (!vault.clip && error.empty()) error = "clips.json: no clip \"NinjaJump_Start\"";

  const Reader sg = file.in("stagger");
  stagger = StaggerTuning{sg.num("time"), sg.num("chest"), sg.num("head"), sg.num("drop")};
  air = AirTuning{file.in("air").num("after"), file.in("air").num("blend")};

  const Reader ct = file.in("coat");
  coat.gravity = ct.num("gravity");
  coat.drag = ct.num("drag");
  coat.airDamp = ct.num("airDamp");
  coat.restDamp = ct.num("restDamp");
  coat.blown = ct.num("blown");
  coat.gale = ct.num("gale");
  coat.lateral = ct.num("lateral");
  coat.gather = ct.num("gather");
  coat.flutter = ct.num("flutter");
  coat.beat = ct.num("beat");
  coat.flutterRate = ct.num("flutterRate");
  coat.spread = ct.num("spread");
  coat.edge = ct.num("edge");
  coat.gust = ct.num("gust");
  coat.skin = ct.num("skin");
  coat.friction = ct.num("friction");
  coat.floor = ct.num("floor");
  coat.maxSpeed = ct.num("maxSpeed");
  coat.shape = ct.list("shape", 1);
  ct.row("open", coat.open, 2);
  coat.wind = ct.vec("wind");
  coat.iterations = static_cast<int>(ct.num("iterations"));

  for (int s = 0; s < kStyleCount; ++s) styles[s] = readStyle(file.in("styles").in(kStyleNames[s]));
  return error.empty();
}

}  // namespace sb
