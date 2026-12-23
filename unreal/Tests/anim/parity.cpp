// Replays what generate.ts wrote through the C++ animator and compares every stored pose.
//
//   parity <reference file> <apps/slowburn folder>          compare; exit code 1 when a target is missed
//   parity <reference file> <apps/slowburn folder> --core   the same, but coat bones are only reported, not judged
//   parity <reference file> <apps/slowburn folder> --bench  only time update()

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

#include "sb/Animator.h"

namespace {

std::vector<char> readFile(const std::string& path) {
  std::ifstream f(path, std::ios::binary);
  std::vector<char> data((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
  if (data.empty()) std::printf("cannot read %s\n", path.c_str());
  return data;
}

class Input {
 public:
  explicit Input(const std::vector<char>& data) : data_(&data) {}
  template <class T>
  T get() {
    T v{};
    if (at_ + sizeof(T) <= data_->size()) std::memcpy(&v, data_->data() + at_, sizeof(T));
    at_ += sizeof(T);
    return v;
  }
  unsigned byte() { return get<unsigned char>(); }
  double real() { return get<double>(); }
  sb::Vec3d vec() {
    const double x = real(), y = real(), z = real();
    return sb::Vec3d{x, y, z};
  }
  std::string text() {
    std::string s(get<std::uint32_t>(), '\0');
    for (char& c : s) c = get<char>();
    return s;
  }
  void pose(std::vector<sb::Vec3>& p, std::vector<sb::Quat>& q, int count) {
    p.resize(static_cast<std::size_t>(count));
    q.resize(static_cast<std::size_t>(count));
    for (sb::Vec3& v : p) v = get<sb::Vec3>();
    for (sb::Quat& v : q) v = get<sb::Quat>();
  }
  bool over() const { return at_ > data_->size(); }
  std::size_t place() const { return at_; }
  void rewind(std::size_t to) { at_ = to; }

 private:
  const std::vector<char>* data_;
  std::size_t at_ = 0;
};

double degreesBetween(const sb::Quat& a, const sb::Quat& b) {
  const sb::Quat d = sb::relativeTo(a, b);  // by the sine: arccosines cannot tell small angles apart
  return 2.0 * std::atan2(std::sqrt(double(d.x) * d.x + double(d.y) * d.y + double(d.z) * d.z), std::fabs(double(d.w))) / sb::kDegree;
}

struct Errors {
  double sum = 0.0, most = 0.0, turnSum = 0.0, mostTurn = 0.0;
  long bones = 0;
  int worstBone = -1, worstFrame = -1;
  void add(const sb::Vec3& p, const sb::Quat& q, const sb::Vec3& wantP, const sb::Quat& wantQ, int bone, int frame) {
    const double d = sb::length(p - wantP), t = degreesBetween(q, wantQ);
    sum += d;
    turnSum += t;
    ++bones;
    if (!(d <= most)) {
      most = d;
      worstBone = bone;
      worstFrame = frame;
    }
    if (!(t <= mostTurn)) mostTurn = t;
  }
  double mean() const { return bones ? sum / static_cast<double>(bones) : 0.0; }
  double meanTurn() const { return bones ? turnSum / static_cast<double>(bones) : 0.0; }
  /// Targets: half a millimetre on average, five at worst, half a degree.
  bool good() const { return mean() < 0.5e-3 && most < 5e-3 && mostTurn < 0.5; }
  void add(const Errors& o) {
    sum += o.sum;
    turnSum += o.turnSum;
    bones += o.bones;
    if (o.most > most) most = o.most;
    if (o.mostTurn > mostTurn) mostTurn = o.mostTurn;
  }
};

enum Op { End = 0, Frame, Play, Recoil, Reload, Flinch, Support, Hold, Wind, Reset, FromRagdoll, Extras };

struct Replay {
  Errors body, coat, hands, exact, turnsOnly;
  long frames = 0, wrongState = 0, wrongSteps = 0, steps = 0;
  double seconds = 0.0;
};

void comparePose(const sb::Animator& a, const std::vector<sb::Vec3>& p, const std::vector<sb::Quat>& q, int frame, Replay& r) {
  for (int b = 0; b < a.boneCount(); ++b)
    (b < sb::kBoneCount ? r.body : r.coat).add(a.positions()[b], a.rotations()[b], p[static_cast<std::size_t>(b)], q[static_cast<std::size_t>(b)], b, frame);
}

/// The pose put together again as an engine's skeleton would: from localTransforms(), and from the rotations of
/// localPose() with the bind pose's bone lengths.
void rebuild(const sb::Animator& a, const sb::Vec3d& origin, double yaw, int frame, Replay& r) {
  const int n = a.boneCount();
  const sb::Quat facing = sb::yawTurn(yaw);
  std::vector<sb::Quat> local(static_cast<std::size_t>(n)), q(local.size());
  std::vector<sb::Vec3> joint(local.size()), p(local.size());
  for (const bool exact : {true, false}) {
    if (exact) a.localTransforms(joint.data(), local.data(), n, origin, yaw);
    else a.localPose(joint[0], local.data(), n, origin, yaw);
    for (int b = 0; b < n; ++b) {
      const std::size_t k = static_cast<std::size_t>(b);
      const int parent = a.boneParent(b);
      const std::size_t up = static_cast<std::size_t>(parent < 0 ? 0 : parent);
      const sb::Quat above = parent < 0 ? facing : q[up];
      const sb::Vec3d from = parent < 0 ? origin : sb::Vec3d(p[up]);
      p[k] = sb::rotate(above, exact || parent < 0 ? sb::Vec3d(joint[k]) : a.boneRest(b) - a.boneRest(parent)) + from;
      q[k] = above * local[k];
      (exact ? r.exact : r.turnsOnly).add(p[k], q[k], a.positions()[b], a.rotations()[b], b, frame);
    }
  }
}

bool replay(Input& in, sb::Animator& a, bool compare, Replay& r) {
  std::vector<sb::Vec3> p;
  std::vector<sb::Quat> q;
  const int n = a.boneCount();
  int frame = 0;
  for (;;) {
    switch (in.byte()) {
      case End: return !in.over();
      case Frame: {
        sb::AnimInput i;
        i.dt = in.real();
        i.pos = in.vec();
        i.yaw = in.real();
        i.vel = in.vec();
        i.grounded = in.real() != 0.0;
        i.aiming = in.real();
        i.aimYaw = in.real();
        i.aimPitch = in.real();
        i.weapon = static_cast<sb::Weapon>(static_cast<int>(in.real()));
        i.crouch = in.real();
        i.diveDir = in.vec();
        i.diveT = in.real();
        const unsigned falls = in.byte(), action = in.byte(), down = in.byte(), stored = in.byte();
        const auto before = std::chrono::steady_clock::now();
        a.update(i);
        r.seconds += std::chrono::duration<double>(std::chrono::steady_clock::now() - before).count();
        ++r.frames;
        ++frame;
        if (compare) {
          const unsigned own = (a.footfall(sb::Side::Left).fell ? 1u : 0u) | (a.footfall(sb::Side::Right).fell ? 2u : 0u);
          r.steps += falls ? 1 : 0;
          r.wrongSteps += own != falls ? 1 : 0;
          r.wrongState += static_cast<unsigned>(a.action()) != action || (a.down() ? 1u : 0u) != down ? 1 : 0;
        }
        if (!stored) break;
        const double t = in.real(), length = in.real();
        in.pose(p, q, n);
        if (compare) {
          if (std::fabs(t - a.actionTime()) > 1e-6 || std::fabs(length - a.actionLength()) > 1e-6) ++r.wrongState;
          comparePose(a, p, q, frame, r);
          rebuild(a, i.pos, i.yaw, frame, r);
        }
        for (const sb::Side s : {sb::Side::Left, sb::Side::Right}) {
          const sb::Vec3 wantP = in.get<sb::Vec3>();
          const sb::Quat wantQ = in.get<sb::Quat>();
          sb::Vec3 ownP;
          sb::Quat ownQ;
          a.weaponSocket(s, ownP, ownQ);
          if (compare) r.hands.add(ownP, ownQ, wantP, wantQ, static_cast<int>(s), frame);
        }
        break;
      }
      case Play: {
        const sb::Action act = static_cast<sb::Action>(in.byte());
        const double speed = in.real();
        a.play(act, speed, static_cast<sb::Facing>(in.byte()));
        break;
      }
      case Recoil: {
        const double k = in.real();
        a.recoil(k, static_cast<sb::Hands>(in.byte()));
        break;
      }
      case Reload: a.startReload(in.real()); break;
      case Flinch: {
        const int bone = static_cast<int>(in.byte());
        const sb::Vec3d dir = in.vec();
        a.flinch(bone, dir, in.real());
        break;
      }
      case Support: {
        const bool given = in.byte() != 0;
        const sb::Vec3d at = in.vec();
        a.setSupport(given ? &at : nullptr);
        break;
      }
      case Hold: a.setHold(static_cast<sb::HoldId>(in.byte())); break;
      case Wind: a.setWind(in.vec()); break;
      case Reset: a.reset(); break;
      case FromRagdoll:
        in.pose(p, q, sb::kBoneCount);
        a.fromRagdoll(p.data(), q.data(), in.byte() != 0);
        break;
      case Extras: {
        in.pose(p, q, sb::kBoneCount);
        const double dt = in.real();
        a.updateExtras(p.data(), q.data(), dt, in.vec());
        in.pose(p, q, n);
        if (compare) comparePose(a, p, q, frame, r);
        break;
      }
      default: return false;
    }
    if (in.over()) return false;
  }
}

/// The reader on its own: what it must accept and what it must refuse.
int checkJson() {
  int bad = 0;
  const auto check = [&bad](bool ok, const char* what) {
    if (!ok) std::printf("json: %s\n", what);
    bad += ok ? 0 : 1;
  };
  const std::string good = " {\"a\": {\"b\": [1, -2.5e-1, true, null, \"q\\\"\\u00e9\\ud83d\\ude00\\n\"]}, \"n\": 0.1, \"n\": 123456789.125, \"big\": 1.7976931348623157e308, \"long\": 0.30000000000000004441} ";
  sb::Json j;
  check(sb::Json::parse(good.data(), good.size(), j), "a good document is refused");
  check(j.num("a.b[1]") == -0.25 && j.num("a.b.0") == 1.0 && j.flag("a.b[2]") && j.at("a.b[3]") && j.at("a.b[3]")->isNull(), "wrong values");
  check(std::strcmp(j.str("a.b[4]"), "q\"\xC3\xA9\xF0\x9F\x98\x80\n") == 0, "wrong string");
  check(j.num("n") == 123456789.125 && j.num("big") == 1.7976931348623157e308 && j.num("long") == 0.30000000000000004441, "wrong numbers");
  check(j.num("a.b[9]", 7.0) == 7.0 && !j.at("a.c.d") && j.numbers("a.b").size() == 5, "missing things are found");
  for (const char* wrong : {"", "{", "[1,]", "{\"a\" 1}", "[1 2]", "\"abc", "01x", "-", "1.", "tru", "[1] 2", "\"\\x\"", "{\"a\":}"})
    check(!sb::Json::parse(wrong, std::strlen(wrong), j), wrong);
  const std::string deep(100000, '[');
  check(!sb::Json::parse(deep.data(), deep.size(), j), "bottomless nesting is accepted");
  for (std::size_t cut = 0; cut + 2 < good.size(); ++cut) check(!sb::Json::parse(good.data(), cut, j), "half a document is accepted");
  return bad;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 3) return 2;
  const bool bench = argc > 3 && std::strcmp(argv[3], "--bench") == 0, coreOnly = argc > 3 && std::strcmp(argv[3], "--core") == 0;
  const std::string app = argv[2];
  const std::vector<char> rig = readFile(app + "/content/rig.json"), tune = readFile(app + "/content/anim.json");
  const std::vector<char> clips = readFile(app + "/public/assets/anim/clips.json"), bin = readFile(app + "/public/assets/anim/clips.bin");
  const std::vector<char> reference = readFile(argv[1]);
  sb::AnimLibrary library;
  sb::AnimSources files;
  files.rig = {rig.data(), rig.size()};
  files.tune = {tune.data(), tune.size()};
  files.clips = {clips.data(), clips.size()};
  files.bin = {bin.data(), bin.size()};
  std::string why;
  if (!library.load(files, &why)) {
    std::printf("load failed: %s\n", why.c_str());
    return 1;
  }

  Input in(reference);
  if (in.text() != "sb-anim-parity-2") return 2;
  int bad = checkJson();
  long wrongRandom = 0;
  for (std::uint32_t s = in.get<std::uint32_t>(); s > 0; --s) {
    sb::Rng r(in.get<std::uint32_t>());
    for (std::uint32_t k = in.get<std::uint32_t>(); k > 0; --k) wrongRandom += r.next() != in.real() ? 1 : 0;
  }
  if (!bench) std::printf("random numbers that differ: %ld\n\n%-50s %7s | %8s %8s %8s | %8s %8s %8s | %5s %5s\n%58s | %26s | %26s | %11s\n", wrongRandom, "scene", "frames", "mean mm", "max mm", "max deg", "mean mm", "max mm", "max deg", "state",
                          "steps", "", "body", "coat", "mismatches");
  bad += wrongRandom ? 1 : 0;

  // A damaged tuning file must be refused by name and leave the numbers alone.
  std::string broken(tune.begin(), tune.end());
  const std::size_t hole = broken.find("\"coilDrop\"");
  if (hole != std::string::npos) broken[hole + 1] = 'X';
  if (library.retune(broken.data(), broken.size(), &why) || why.find("dive.coilDrop") == std::string::npos) ++bad;
  if (!library.retune(tune.data(), tune.size(), &why)) ++bad;

  Errors body22, coat, hands, exact, turnsOnly;
  double seconds = 0.0;
  long frames = 0, wrongState = 0, wrongSteps = 0, steps = 0;
  for (std::uint32_t scene = in.get<std::uint32_t>(); scene > 0; --scene) {
    const std::string name = in.text(), who = in.text(), text = in.text();
    sb::Json model;
    sb::Style style = sb::Style::Runner;
    if (!sb::Json::parse(text.data(), text.size(), model, &why) || !sb::styleFromName(who.c_str(), style)) return 1;
    Replay r;
    const std::size_t start = in.place();
    double best = 1e9;
    for (int round = 0; round < (bench ? 7 : 1); ++round) {  // the best round: this machine has other work, too
      in.rewind(start);
      r = Replay();
      sb::Animator body(library, style, &model);
      if (!replay(in, body, !bench, r)) {
        std::printf("%s: the reference file is damaged\n", name.c_str());
        return 1;
      }
      best = std::min(best, r.seconds);
    }
    if (bench) {
      std::printf("%-50s %8.2f us per frame\n", name.c_str(), best / static_cast<double>(r.frames) * 1e6);
      seconds += best;
      frames += r.frames;
      continue;
    }
    std::printf("%-50s %7ld | %8.5f %8.5f %8.5f | %8.5f %8.5f %8.4f | %5ld %5ld", name.c_str(), r.frames, r.body.mean() * 1e3, r.body.most * 1e3, r.body.mostTurn, r.coat.mean() * 1e3, r.coat.most * 1e3, r.coat.mostTurn, r.wrongState, r.wrongSteps);
    if (r.body.most > 1e-4) std::printf("  bone %d, frame %d", r.body.worstBone, r.body.worstFrame);
    std::printf("\n");
    body22.add(r.body);
    coat.add(r.coat);
    hands.add(r.hands);
    exact.add(r.exact);
    turnsOnly.add(r.turnsOnly);
    frames += r.frames;
    wrongState += r.wrongState;
    wrongSteps += r.wrongSteps;
    steps += r.steps;
  }
  if (bench) {
    std::printf("\nall: %.2f us per character per frame, %ld frames\n", seconds / static_cast<double>(frames) * 1e6, frames);
    return 0;
  }
  const auto line = [](const char* what, const Errors& e) {
    std::printf("%-26s mean %.5f mm, max %.4f mm; mean %.5f deg, max %.4f deg (%ld transforms)\n", what, e.mean() * 1e3, e.most * 1e3, e.meanTurn(), e.mostTurn, e.bones);
  };
  std::printf("\n");
  line("22 body bones", body22);
  line("coat bones", coat);
  line("weapon sockets", hands);
  line("from localTransforms()", exact);
  line("from localPose() only", turnsOnly);
  std::printf("%ld frames; action or state differs in %ld; footfall differs in %ld (of %ld with one)\n", frames, wrongState, wrongSteps, steps);
  if (!body22.good() || !hands.good() || !(exact.most < 1e-5) || !(turnsOnly.most < 15e-3) || wrongState || wrongSteps) ++bad;
  if (!coreOnly && !coat.good()) ++bad;
  std::printf(bad ? "FAILED\n" : "passed\n");
  return bad ? 1 : 0;
}
