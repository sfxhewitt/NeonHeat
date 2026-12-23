#include "anim/Clips.h"

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <utility>

namespace sb {

namespace {
const char* const kGaitClips[kGaitCount] = {"Walk_Loop", "Walk_Formal_Loop", "Jog_Fwd_Loop", "Sprint_Loop", "Crouch_Fwd_Loop"};
constexpr std::size_t kBones = static_cast<std::size_t>(kBoneCount);

struct Between {
  std::size_t a, b;  // frames either side
  Real t;
};
Between frameAt(const Clip& c, Real t) {
  const Real last = c.frames - 1;
  Real f = t / c.length * last;
  if (c.loop) f -= std::floor(f / last) * last;
  else f = clamp(f, 0.0, last);
  const Real whole = std::min(std::floor(f), last);
  const std::size_t a = static_cast<std::size_t>(whole);
  return Between{a, std::min(a + 1, static_cast<std::size_t>(c.frames - 1)), f - whole};
}

Gait analyse(const Clip& c, const Rig& rig) {
  Gait g;
  g.clip = &c;
  const int cycles = c.frames - 1;
  const Real dt = c.length / cycles;
  const auto at = [](int frame, int side) { return static_cast<std::size_t>(frame * 2 + side); };
  for (int f = 0; f < cycles; ++f) {
    const Vec3& h = c.p[static_cast<std::size_t>(f)];
    g.hips = g.hips + Vec3d{h.x / static_cast<Real>(cycles), h.y / static_cast<Real>(cycles), h.z / static_cast<Real>(cycles)};
  }
  g.toe.resize(static_cast<std::size_t>(c.frames) * 2);
  g.foot.resize(static_cast<std::size_t>(c.frames) * 2);
  for (int f = 0; f < c.frames; ++f) {
    Vec3 p[kBoneCount];
    Quat q[kBoneCount];
    const Quat* local = &c.q[static_cast<std::size_t>(f) * kBones];
    p[0] = c.p[static_cast<std::size_t>(f)];
    q[0] = local[0];
    rig.forward(local, p, q);
    for (int s = 0; s < 2; ++s) {
      const Limb& m = rig.leg[s];
      g.toe[at(f, s)] = p[m.c + 1] - Vec3d{g.hips.x, 0.0, g.hips.z};
      g.foot[at(f, s)] = q[m.c];
    }
  }
  // A foot is planted while its toe is low and moving back at a steady rate: the median of that rate is the true speed.
  for (int s = 0; s < 2; ++s) {
    const auto toe = [&](int f) -> const Vec3& { return g.toe[at((f + cycles) % cycles, s)]; };
    Real low = 1e9;
    for (int f = 0; f < cycles; ++f) low = std::min(low, static_cast<Real>(toe(f).y));
    std::vector<Real> back, down;
    for (int f = 0; f < cycles; ++f) {
      back.push_back((static_cast<Real>(toe(f - 1).z) - toe(f + 1).z) / (2.0 * dt));
      if (toe(f).y < low + 0.012 && back.back() > 0.3) down.push_back(back.back());
    }
    std::sort(down.begin(), down.end());
    const Real speed = down.empty() ? 1.0 : down[down.size() / 2];
    g.speed += speed / 2.0;
    const auto planted = [&](int f) {
      const int k = (f + cycles) % cycles;
      const Real r = back[static_cast<std::size_t>(k)];
      return toe(k).y < low + 0.014 && r > speed * 0.6 && r < speed * 1.4;
    };
    int best = 0, start = 0;
    for (int f = 0; f < cycles; ++f) {
      if (!planted(f) || planted(f - 1)) continue;
      int run = 0;
      while (run < cycles && planted(f + run)) ++run;
      if (run > best) {
        best = run;
        start = f;
      }
    }
    g.mid[s] = std::fmod((start + (best - 1) / 2.0) / cycles, 1.0);
    g.half[s] = (best + 0.4) / 2.0 / cycles;
  }
  g.stride = g.speed * c.length;
  return g;
}
}  // namespace

bool ClipBank::load(const Json& json, const void* bin, std::size_t size, const Rig& rig, std::string& error) {
  clips.clear();
  const Json* list = json.at("clips");
  if (!list || !list->isArray()) {
    error = "clips.json: no list of clips";
    return false;
  }
  if (const Json* bones = json.at("bones"))
    for (int b = 0; b < kBoneCount; ++b) {
      const Json* n = bones->get(static_cast<std::size_t>(b));
      if (bones->size() != kBones || !n || std::strcmp(n->asString(), coreBoneName(b)) != 0) {
        error = "clips.json: made for another skeleton";
        return false;
      }
    }
  const unsigned char* bytes = static_cast<const unsigned char*>(bin);
  constexpr std::size_t kFrameBytes = 3 * sizeof(float) + kBones * 4 * sizeof(std::int16_t);
  clips.reserve(list->size());  // the gaits point into it
  for (const Json& j : list->items()) {
    const char* name = j.str("name");
    if (find(name)) continue;  // both libraries carry a T pose
    Clip c;
    c.name = name;
    c.frames = static_cast<int>(j.num("frames"));
    c.length = j.num("dur");
    c.loop = j.flag("loop");
    const double offset = j.num("off", -1.0);
    if (c.frames < 2 || c.length <= 0.0 || offset < 0.0 || offset + static_cast<double>(c.frames) * static_cast<double>(kFrameBytes) > static_cast<double>(size)) {
      error = "clips.json: clip \"" + c.name + "\" does not fit clips.bin";
      return false;
    }
    const std::size_t frames = static_cast<std::size_t>(c.frames);
    const unsigned char* from = bytes + static_cast<std::size_t>(offset);
    c.p.resize(frames);
    for (std::size_t f = 0; f < frames; ++f) {
      float v[3];
      std::memcpy(v, from + f * sizeof(v), sizeof(v));
      c.p[f] = Vec3(v[0], v[1], v[2]);
    }
    from += frames * 3 * sizeof(float);
    c.q.resize(frames * kBones);
    for (std::size_t k = 0; k < c.q.size(); ++k) {
      std::int16_t v[4];
      std::memcpy(v, from + k * sizeof(v), sizeof(v));
      c.q[k] = normalised(makeQuat(v[0] / 32767.0, v[1] / 32767.0, v[2] / 32767.0, v[3] / 32767.0));
    }
    clips.push_back(std::move(c));
  }
  for (int g = 0; g < kGaitCount; ++g) {
    const Clip* c = find(kGaitClips[g]);
    if (!c) {
      error = std::string("clips.json: no clip \"") + kGaitClips[g] + "\"";
      return false;
    }
    gaits[g] = analyse(*c, rig);
  }
  return true;
}

const Clip* ClipBank::find(const char* name) const {
  for (const Clip& c : clips)
    if (c.name == name) return &c;
  return nullptr;
}

void sampleClip(const Clip& c, Real t, Quat* local, Vec3& hips) {
  const Between f = frameAt(c, t);
  const Quat *a = &c.q[f.a * kBones], *b = &c.q[f.b * kBones];
  for (int k = 0; k < kBoneCount; ++k) local[k] = nlerp(a[k], b[k], f.t);
  hips = Vec3d(c.p[f.a]) * (1.0 - f.t) + Vec3d(c.p[f.b]) * f.t;
}
void addClip(const Clip& c, Real t, Real weight, Quat* local, Vec3& hips) {
  const Between f = frameAt(c, t);
  const Quat *a = &c.q[f.a * kBones], *b = &c.q[f.b * kBones];
  const Real wa = weight * (1.0 - f.t), wb = weight * f.t;
  for (int k = 0; k < kBoneCount; ++k) {
    const Real x = a[k].x * wa + b[k].x * wb, y = a[k].y * wa + b[k].y * wb, z = a[k].z * wa + b[k].z * wb, w = a[k].w * wa + b[k].w * wb;
    Quat& sum = local[k];
    const Real s = sum.x * x + sum.y * y + sum.z * z + sum.w * w < 0.0 ? -1.0 : 1.0;
    sum = makeQuat(sum.x + x * s, sum.y + y * s, sum.z + z * s, sum.w + w * s);
  }
  hips = hips + (Vec3d(c.p[f.a]) * wa + Vec3d(c.p[f.b]) * wb);
}

Real gaitTime(const Gait& g, Real phase) {
  const Real u = phase - 0.25, k = u - std::floor(u);  // 0 at left mid-stance, 0.5 at right
  Real d = g.mid[1] - g.mid[0];
  d -= std::floor(d);
  return g.mid[0] + (k < 0.5 ? k * 2.0 * d : d + (k - 0.5) * 2.0 * (1.0 - d));
}
void sampleFoot(const Gait& g, int side, Real t01, Vec3& toe, Quat& foot) {
  const Between f = frameAt(*g.clip, t01 * g.clip->length);
  const std::size_t s = static_cast<std::size_t>(side), a = f.a * 2 + s, b = f.b * 2 + s;
  toe = Vec3d(g.toe[a]) * (1.0 - f.t) + Vec3d(g.toe[b]) * f.t;
  foot = nlerp(g.foot[a], g.foot[b], f.t);
}
Real takeYaw(Quat& q) {
  const Real x = q.x, y = q.y, z = q.z, w = q.w;
  const Real yaw = std::atan2(2.0 * (w * y - x * z), 1.0 - 2.0 * (y * y + z * z));
  q = relativeTo(yawTurn(yaw), q);
  return yaw;
}

}  // namespace sb
