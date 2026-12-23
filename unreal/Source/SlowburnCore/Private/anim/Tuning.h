#pragma once
// content/anim.json, read once into plain numbers so nothing is looked up by name while a game runs. Names, units and
// meaning are the file's own; see the "about" texts there.

#include <array>
#include <cstddef>
#include <string>
#include <vector>

#include "anim/Clips.h"

namespace sb {

/// Channels of a tipped-over body shape: pelvis tip, chest tip, height, pelvis twist, then five angles for each leg.
constexpr std::size_t kPelvis = 0, kChest = 1, kHeight = 2, kTwist = 3, kLegL = 4, kLegR = 9, kChannels = 14;
/// Within a leg's five.
constexpr std::size_t kFlex = 0, kAbduct = 1, kTurn = 2, kKnee = 3, kAnkle = 4;
using Shape = std::array<float, kChannels>;
/// How much of forward, left, right and backward there is in a direction seen from the body.
using Weights = std::array<float, 4>;
/// Directions that have a table of their own; right is left mirrored.
enum ShapeTable { kForward = 0, kSideways = 1, kBackward = 2, kTables = 3 };

struct GripTuning {
  Vec3d pos;
  Quat frame;  // weapon axes in the hand bone's axes, from "barrel" and "up"
};
struct SupportTuning { Vec3d pos, fingers, palm; };

enum class HoldKind { Dual, Shoulder, Hip };
constexpr int kHoldCount = 6;
struct LowCarry {
  Vec3d l, r;
  Real pitch = 0.0, yaw = 0.0, roll = 0.0;
  bool offHand = true;  // the off hand stays on the weapon
};
struct HoldTuning {
  HoldKind kind = HoldKind::Dual;
  Real chestYaw = 0.0, chestPitch = 0.0, stanceYaw = 0.0, elbow = 0.0, sway = 0.0, cant = 0.0;
  Vec3d grip, support, foeSupport;
  Real pivot = 0.0, reach = 0.0, inset = 0.0, raise = 0.0, stagger = 0.0, headTilt = 0.0;
  Vec3d fingers, palm;  // off hand: the hold's own, else the common ones
  LowCarry low;
};

struct TuckTuning { Vec3d pos; Real pitch, yaw, from, to; };
struct AimTuning {
  Real gun, chest, head, raise, maxTwist, maxHeadYaw, maxHeadPitch, pitchChest, calm, clavicle, gunRoll, feed, swayAngle, swayPos;
};
struct BodyTuning {
  Real turnAim, turnIdle, settle, settleMin, turnRate, moveRate, hipsMax, hipsShare, toBack, toFront;
  Real lean, leanMax, leanRate, leanDamp, leanSpeed, leanBack, accelTime, swing[3];
  Real bobRate, bobDamp, stopBob, landBob, breath, breathAmp;
};
/// One row of "gait.table" by speed.
struct GaitRow { Real speed, period, walk, jog, sprint, bounce, lift, raise; };
struct CrouchRow { Real speed, period; };
struct GaitTuning {
  std::vector<GaitRow> table;
  std::vector<CrouchRow> crouch;
  Real start, stop, release, drift, stepTime, stepLift, stepError, stepYaw, stepGap;
};
/// Toe left and forward of the feet point, foot heading, heel raise; hips left, height, forward.
struct StanceTuning { Real foot[2][4]; Real hips[3]; };
struct RecoilTuning { Real handRate, bodyRate, kick, rise, roll, torsoPitch, torsoYaw, twoHand; };

struct ReloadKey { Real t, w; Vec3d pos, rot; };
enum class ReloadSpot { Support, Magazine, Seat, Belt };
struct SpotKey { Real t; ReloadSpot at; };
struct ReloadTuning {
  std::vector<ReloadKey> dual, tilt;
  std::vector<SpotKey> off;
  Vec3d magazine, seat, belt;
};

struct DiveTuning {
  Real coil, coilDrop, push, rollRate, drift, reach;
  std::vector<float> times;
  std::vector<Shape> keys[kTables];  // one shape per time
};
struct LandTuning {
  Shape shape[kTables];
  Real kick[kTables][2];
};
struct RecoverTuning {
  Real time, slow, steps[2], stepTime;
  std::vector<double> times, tilt, height;
};
struct FlinchTuning { Real bone, parent, spine, head, hips, drop, hand, aim, rate, damp, max; };

/// A clip-driven action.
struct ClipAction {
  const Clip* clip = nullptr;
  Real from = 0.0, to = 0.0, rate = 1.0, blend = 0.0;
  Real aim = 0.0, spine = 0.0;  // how far guns and spine still follow the aim
  bool walks = false;           // legs may keep walking ("auto") rather than come from the clip
  bool alongPath = false;       // heads where the body moves ("move") rather than where it faces
  Real resume = 0.0;            // share of the clip after which the arms are given back
};
struct ActionTuning {
  ClipAction roll, slide, getup, knockdown, throwing, dance, talk, vault;
  std::vector<ClipAction> melee;
};
struct StaggerTuning { Real time, chest, head, drop; };
struct AirTuning { Real after, blend; };
struct CoatTuning {
  Real gravity, drag, airDamp, restDamp, blown, gale, lateral, gather, flutter, beat, flutterRate, spread, edge, gust, skin, friction, floor, maxSpeed;
  std::vector<double> shape;
  Real open[2];
  Vec3d wind;
  int iterations;
};

constexpr int kStyleCount = 6;
struct StyleTuning {
  GaitId walk = GaitId::Walk;
  Real hunch, head, width, drop, elbow, gun[4], stance, sway, lean, bounce, step, cadence, turn, recoil, flinch, aimRate, servo, reach;
  bool carries = false;  // has its own way of carrying a long gun
  LowCarry low;
};

struct Tuning {
  GripTuning grip[2];
  SupportTuning support;
  /// By Weapon, without None.
  int holdOf[5];
  HoldTuning holds[kHoldCount];
  TuckTuning tucked;
  AimTuning aim;
  BodyTuning body;
  GaitTuning gait;
  StanceTuning idle, aimed, crouched;
  RecoilTuning recoil;
  ReloadTuning reload;
  DiveTuning dive;
  LandTuning land;
  RecoverTuning recover;
  FlinchTuning flinch;
  ActionTuning actions;
  StaggerTuning stagger;
  AirTuning air;
  CoatTuning coat;
  StyleTuning styles[kStyleCount];

  /// Every number the code reads must be in the file: the first one missing is named in `error`.
  bool load(const Json& json, const ClipBank& bank, std::string& error);
};

/// Everything an animator reads and never writes.
struct AnimData {
  Rig rig;
  ClipBank bank;
  Tuning tune;
};

}  // namespace sb
