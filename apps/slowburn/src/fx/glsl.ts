/** GLSL shared by every effect: hashes, flight in closed form, the probe volume, the level's lamps, soft depth. */

export const TUBES = 6;
export const FLASHES = 4;

/** Uniforms bound once in env.ts. The first block is the renderer's (RenderApi.shared), the rest is ours. */
const UNIFORMS = /* glsl */ `
precision highp float;
precision highp int;
precision highp sampler2D;
precision highp sampler3D;
#define PI 3.14159265
#define sat(x) clamp(x, 0.0, 1.0)
uniform sampler2D tDepth;
uniform vec2 uDepthParams;
uniform float uBurn;
uniform float uTimeScale;
uniform sampler3D tProbeR;
uniform sampler3D tProbeG;
uniform sampler3D tProbeB;
uniform sampler3D tProbeGroups;
uniform vec3 uProbeMin;
uniform vec3 uProbeSize;
uniform vec3 uGroupColors[3];

uniform float uNow;                  /* fx clock, world seconds */
uniform float uPx;                   /* metres per pixel, one metre from the camera */
uniform float uHaze;                 /* fog density */
uniform vec4 uFlashPos[${FLASHES}];  /* xyz, 1 / range^2 */
uniform vec4 uFlashCol[${FLASHES}];  /* rgb, source size^2 */
uniform vec4 uTubePos[${TUBES}];     /* centre, thickness */
uniform vec4 uTubeHalf[${TUBES}];    /* half length vector, 1 / range */
uniform vec3 uTubeCol[${TUBES}];     /* radiance */
uniform vec4 uKeyAt;                 /* xyz, 1 = spot, 0 = sun, -1 = none */
uniform vec4 uKeyTo;                 /* direction it shines, cos of the outer cone */
uniform vec4 uKeyLit;                /* rgb * intensity, cos of the inner cone */
uniform float uKeyFar;
uniform sampler2D tGrain;            /* tiling: r clouds, g finer clouds, b cells, a white */
uniform vec2 uWind;                  /* metres per second, x and z */
`;

const MATHS = /* glsl */ `
float h11(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
vec2 h21(float p) { vec3 q = fract(vec3(p) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
vec3 h31(float p) { vec3 q = fract(vec3(p) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
float h12(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float lum(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
/* White hot at h = 1, sinking through its own hue to nothing. */
vec3 hot(vec3 hue, float h) { return pow(vec3(max(h, 0.0)), 1.0 + 3.4 * (1.0 - hue)); }
/* Burning gas: its own colour where it is thin, paling towards white only where it is densest. */
vec3 fire(vec3 hue, float h) { float k = h * h; return hue * (k * 1.05) + mix(hue, vec3(1.0), 0.46) * (k * k * k * 3.4); }
mat3 turn(vec3 a, float r) {
  float c = cos(r), s = sin(r), k = 1.0 - c;
  return mat3(c + a.x * a.x * k, a.y * a.x * k + a.z * s, a.z * a.x * k - a.y * s,
              a.x * a.y * k - a.z * s, c + a.y * a.y * k, a.z * a.y * k + a.x * s,
              a.x * a.z * k + a.y * s, a.y * a.z * k - a.x * s, c + a.z * a.z * k);
}
vec3 qrot(vec4 q, vec3 v) { return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
float fogAt(float d) { return exp(-uHaze * d); }
`;

/** Same formula as flight.ts. k = drag, g = gravity. */
const FLIGHT = /* glsl */ `
vec3 fly(vec3 p, vec3 v, float k, float g, float t) {
  float q = (1.0 - exp(-k * t)) / k;
  return vec3(p.x + v.x * q, p.y + (v.y + g / k) * q - g / k * t, p.z + v.z * q);
}
vec3 flyV(vec3 v, float k, float g, float t) {
  float e = exp(-k * t);
  return vec3(v.x * e, (v.y + g / k) * e - g / k, v.z * e);
}
/* Down at t1, hops for t2, hops once more, then slides to a stop. bounce.x keeps height, bounce.y keeps pace. rest = 0..1. */
vec3 tumble(vec3 p, vec3 v, float k, float g, float t, float t1, float t2, vec2 bounce, float ground, out vec3 vel, out float rest, out float hops) {
  rest = 0.0;
  hops = 0.0;
  if (t < t1) { vel = flyV(v, k, g, t); return fly(p, v, k, g, t); }
  vec3 q = fly(p, v, k, g, t1);
  vec3 w = flyV(v, k, g, t1);
  w = vec3(w.x * bounce.y, abs(w.y) * bounce.x, w.z * bounce.y);
  q.y = ground;
  t -= t1;
  hops = 1.0;
  if (t < t2) { vel = flyV(w, k, g, t); q = fly(q, w, k, g, t); q.y = max(q.y, ground); return q; }
  vec3 q2 = fly(q, w, k, g, t2);
  vec3 w2 = flyV(w, k, g, t2);
  w2 = vec3(w2.x * bounce.y, abs(w2.y) * bounce.x, w2.z * bounce.y);
  q2.y = ground;
  t -= t2;
  hops = 2.0;
  float t3 = 2.0 * w2.y / max(g, 0.01);
  if (t < t3) { rest = 0.6 * t / t3; vel = flyV(w2, k, g, t); q2 = fly(q2, w2, k, g, t); q2.y = max(q2.y, ground); return q2; }
  t -= t3;
  float slide = (1.0 - exp(-7.0 * t)) / 7.0;
  q2.xz += w2.xz * (t3 + slide);
  q2.y = ground;
  rest = 0.6 + 0.4 * sat(t * 9.0);
  vel = vec3(w2.x, 0.0, w2.z) * exp(-7.0 * t);
  return q2;
}
`;

/** Light at a point as constant + slope per world axis (SPEC 3.1). Unit: brightness of a white wall. */
const LIGHT = /* glsl */ `
struct Light { vec3 c; vec3 x; vec3 y; vec3 z; };
vec3 keyAt(vec3 p, out vec3 l) {
  l = -uKeyTo.xyz;
  if (uKeyAt.w < -0.5) return vec3(0.0);
  if (uKeyAt.w < 0.5) return uKeyLit.rgb;
  vec3 d = uKeyAt.xyz - p;
  float r2 = max(dot(d, d), 0.01);
  l = d * inversesqrt(r2);
  float w = sat(1.0 - (r2 * r2) / (uKeyFar * uKeyFar * uKeyFar * uKeyFar));
  return uKeyLit.rgb * (smoothstep(uKeyTo.w, uKeyLit.w, dot(-l, uKeyTo.xyz)) * w * w / r2);
}
Light lightAt(vec3 p) {
  vec3 u = (p - uProbeMin) / uProbeSize;
  vec4 r = textureLod(tProbeR, u, 0.0), g = textureLod(tProbeG, u, 0.0), b = textureLod(tProbeB, u, 0.0), q = textureLod(tProbeGroups, u, 0.0);
  Light l;
  l.c = max(vec3(r.x, g.x, b.x), 0.0) + q.r * uGroupColors[0] + q.g * uGroupColors[1] + q.b * uGroupColors[2];
  l.x = vec3(r.y, g.y, b.y);
  l.y = vec3(r.z, g.z, b.z);
  l.z = vec3(r.w, g.w, b.w);
  return l;
}
void addLamp(inout Light l, vec3 dir, vec3 e) {
  l.c += e * 0.25;
  l.x += e * (0.5 * dir.x);
  l.y += e * (0.5 * dir.y);
  l.z += e * (0.5 * dir.z);
}
/* our own muzzle flashes and blasts light our own smoke and debris */
void addFlashes(inout Light l, vec3 p) {
  for (int i = 0; i < ${FLASHES}; i++) {
    vec3 d = uFlashPos[i].xyz - p;
    float r2 = dot(d, d), w = sat(1.0 - r2 * r2 * uFlashPos[i].w * uFlashPos[i].w);
    vec3 e = uFlashCol[i].rgb * (w * w / (r2 + uFlashCol[i].w));
    /* inside a fireball smoke is lit, not bleached: keep its shape */
    addLamp(l, d * inversesqrt(r2 + 1e-4), e * min(1.0, 1.6 / max(max(e.r, e.g), max(e.b, 1e-4))));
  }
}
vec3 shine(Light l, vec3 n) { return max(l.c + l.x * n.x + l.y * n.y + l.z * n.z, vec3(0.0)); }
/* The same light seen from other axes: a, b, c are unit vectors. */
Light inFrame(Light l, vec3 a, vec3 b, vec3 c) {
  Light o;
  o.c = l.c;
  o.x = l.x * a.x + l.y * a.y + l.z * a.z;
  o.y = l.x * b.x + l.y * b.y + l.z * b.z;
  o.z = l.x * c.x + l.y * c.y + l.z * c.z;
  return o;
}
/* Mirror image of the level's neon tubes and lamps along r. rough 0.02 (clear) .. 0.6 (satin). */
vec3 lamps(vec3 p, vec3 r, float rough) {
  vec3 s = vec3(0.0);
  for (int i = 0; i < ${TUBES}; i++) {
    vec3 a = uTubePos[i].xyz - uTubeHalf[i].xyz - p, d = uTubeHalf[i].xyz * 2.0;
    float rd = dot(r, d), dd = dot(d, d);
    float t = sat((dot(r, a) * rd - dot(a, d)) / (dd - rd * rd + 1e-3));
    vec3 l = a + d * t;
    float len = length(l);
    float w = 1.0 - dot(r, l) / len;              /* half the squared angle */
    float size = uTubePos[i].w / len;             /* half the angle the tube fills */
    float lobe = rough * rough + size * size * 0.5;
    float fall = sat(1.0 - len * uTubeHalf[i].w * 0.6);
    s += uTubeCol[i] * (exp(-w / lobe) * size / (size + rough) * fall);
  }
  return s;
}
vec3 keyGlint(vec3 p, vec3 r, float rough) {
  vec3 l;
  vec3 e = keyAt(p, l);
  float lobe = rough * rough + 0.0006;
  return e * exp(-(1.0 - dot(r, l)) / lobe) * (0.22 / (rough + 0.06));
}
`;

const DEPTH = /* glsl */ `
/* Metres from the camera plane to the solid world behind this pixel. clip.z = our own distance. */
float behind(vec3 clip) {
  float z = texture(tDepth, clip.xy / clip.z * 0.5 + 0.5).r;
  return uDepthParams.x * uDepthParams.y / (uDepthParams.y - z * (uDepthParams.y - uDepthParams.x));
}
`;

/**
 * A drop of water. Clear in the middle (what is behind it is bent by the distortion pass), darkening towards the edge, with
 * a bright crescent inside the side away from the light, a hair of rim and one hard glint towards the light. Below a few
 * pixels all of that is noise, so it becomes a faint point instead. q = place in the drop (-1..1, y up), light in the
 * drop's own axes, pixels = its radius on screen. Returns colour (already covered) and how much it hides.
 */
export const DROP = /* glsl */ `
vec4 dropLook(vec2 q, Light l, float pixels) {
  float r = length(q);
  if (r > 1.0) return vec4(0.0);
  vec3 all = l.c + (abs(l.x) + abs(l.y)) * 0.6;
  float big = smoothstep(1.7, 3.8, pixels);
  /* a point of light: round, soft, dim */
  vec3 bead = mix(vec3(lum(all)), all, 0.40) * vec3(0.80, 0.92, 1.05) * exp(-r * r * 3.4) * (1.0 - r * r) * 0.62;
  if (big <= 0.0) return vec4(bead, 0.0);
  float body = 1.0 - smoothstep(1.0 - min(1.6 / pixels, 0.6), 1.0, r);
  vec2 from = vec2(lum(l.x), lum(l.y)) + vec2(0.02, 0.30) * lum(l.c);
  from /= max(length(from), 1e-4);
  float side = dot(q / max(r, 1e-3), from);
  vec3 lit = max(l.c + l.x * from.x + l.y * from.y, vec3(0.0));
  float crescent = smoothstep(0.35, 0.80, r) * smoothstep(1.0, 0.86, r) * pow(sat(-side * 0.6 + 0.4), 2.2);
  float rim = smoothstep(0.80, 0.93, r) * (0.18 + 0.5 * sat(side));
  vec2 g = q - from * 0.52;
  float glint = exp(-dot(g, g) * 46.0);
  float dark = smoothstep(0.25, 0.85, r) * (1.0 - 0.75 * crescent);
  vec3 c = lit * (crescent * 3.4 + glint * 9.0) + all * rim * 1.1;
  return mix(vec4(bead, 0.0), vec4(c * body, body * (0.05 + 0.60 * dark)), big);
}
`;

/** Values above 1 squeezed into 1..2 for the multisampled target (render/glsl/common.ts, HDR_KNEE). */
const ENCODE = /* glsl */ `
vec3 toScene(vec3 c) {
#ifdef HDR_LINEAR
  return min(max(c, vec3(0.0)), vec3(90.0));
#else
  c = max(c, vec3(0.0));
  float m = max(c.r, max(c.g, c.b));
  if (m <= 1.0) return c;
  return c * ((1.0 + (m - 1.0) / (m + 3.0)) / m);
#endif
}
`;

export const VERT = UNIFORMS + MATHS + FLIGHT + LIGHT + /* glsl */ `
#define GONE { gl_Position = vec4(0.0, 0.0, -2.0, 1.0); return; }
vec3 camX() { return vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]); }
vec3 camY() { return vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]); }
vec3 camZ() { return vec3(viewMatrix[0][2], viewMatrix[1][2], viewMatrix[2][2]); }
`;
export const FRAG = UNIFORMS + MATHS + LIGHT + DEPTH + ENCODE + /* glsl */ `
layout(location = 0) out highp vec4 oColor;
`;
