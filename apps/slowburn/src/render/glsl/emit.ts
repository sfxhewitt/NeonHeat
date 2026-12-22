/** Things that shine: neon, screens, tickers, LED floors, equalisers; plus decals, fixed glass and the night sky. */
import { BRDF, COMMON } from './common';
import { LIGHT_FUNCTIONS, LIGHT_UNIFORMS } from './light';
import { PROBE_FUNCTIONS, PROBE_UNIFORMS } from './probes';
import { PLANAR } from './surface';
import { QUAT } from './world';

export const EMIT_VERTEX = /* glsl */ `
precision highp float;
precision highp int;
uniform mat4 modelMatrix;
uniform mat4 viewMatrix;
uniform mat4 projectionMatrix;
uniform sampler2D tNeon;       /* one texel per sign: how lit it is right now */
uniform vec4 uGroupTint[3];    /* rgb the group multiplies emissives by, w = how much of the sign's own colour stays */
uniform float uTime;
in vec3 position;
in vec3 normal;
in vec2 uv;
in vec4 color;
in float _fx;
in float _grp;
in float _neon;
#ifdef INSTANCED
in vec4 iPos;
in vec4 iQuat;
#endif
out vec3 vPos;
out vec3 vNor;
out vec2 vUv;
out vec3 vEmit;
flat out vec4 vFx;   /* kind, seed, lit, group */
float h11(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
${QUAT}
void main() {
#ifdef INSTANCED
  vec4 w = vec4(iPos.xyz + qrot(iQuat, position * iPos.w), 1.0);
  vNor = qrot(iQuat, normal);
#else
  vec4 w = modelMatrix * vec4(position, 1.0);
  mat3 m = mat3(modelMatrix);
  vNor = m * (normal / vec3(dot(m[0], m[0]), dot(m[1], m[1]), dot(m[2], m[2])));
#endif
  vPos = w.xyz;
  vUv = uv;
  float lit = 1.0;
  float id = floor(_neon + 0.5);
  if (id > -0.5) lit = texelFetch(tNeon, ivec2(int(id) & 255, 0), 0).r;
  vec3 e = color.rgb * color.a * 32.0;
  int g = int(floor(_grp + 0.5));
  if (g >= 0 && g < 3) {
    vec4 t = uGroupTint[g];
    float own = max(e.r, max(e.g, e.b));
    e = mix(vec3(own), e, t.w) * t.rgb;
  }
  float kind = floor(_fx + 0.5), seed = h11(id + 7.3);
  if (kind == 1.0) {
    /* a failing tube: long steady spells, then a stutter */
    float t = uTime + seed * 40.0;
    float spell = step(0.62, h11(floor(t * 0.37)) * 0.6 + h11(floor(t * 1.9)) * 0.4);
    float stutter = step(0.45, h11(floor(t * 21.0)));
    lit *= mix(0.94 + 0.06 * sin(t * 90.0), stutter * (0.35 + 0.65 * h11(floor(t * 47.0))), spell);
  } else if (kind == 2.0) {
    lit *= 0.55 + 0.45 * sin(uTime * 1.9 + seed * 6.28);
  }
  vEmit = e * lit;
  vFx = vec4(kind, seed, lit, float(g));
  gl_Position = projectionMatrix * (viewMatrix * w);
}
`;

const EMIT_IN = /* glsl */ `
in vec3 vPos;
in vec3 vNor;
in vec2 vUv;
in vec3 vEmit;
flat in vec4 vFx;
uniform vec3 cameraPosition;
uniform sampler2D tSign;
uniform float uTime;
uniform float uBeat;
out vec4 oColor;
vec3 signTexel(vec2 uv) { return texture(tSign, uv).rgb; }
/* the moving part of an emissive surface, 0..n times its own colour */
vec3 emitFx(out float glass) {
  float kind = vFx.x;
  glass = 0.0;
  if (kind == 3.0) {
    float k = fract(vUv.x - uTime * 1.6);
    return vec3(0.10 + 1.5 * smoothstep(0.55, 1.0, k));
  }
  if (kind == 4.0) {
    glass = 1.0;
    vec2 id = floor(vUv), f = fract(vUv) - 0.5;
    float r = length(f * f * f * f) * 5.0;
    float tile = smoothstep(0.34, 0.27, r);                       /* rounded tile */
    float core = 0.45 + 0.55 * smoothstep(0.55, 0.0, length(f));
    float bar = floor(uTime * 0.25), step_ = floor(uTime * 2.0);
    float pick = hash11(bar + 0.5);
    float wave = 0.5 + 0.5 * sin(length(id - 5.0) * 0.95 - uTime * 5.0);
    float cross_ = 0.5 + 0.5 * sin((id.x + (pick > 0.5 ? id.y : -id.y)) * 0.8 + uTime * 4.0);
    float spark = smoothstep(0.55, 0.95, hash12(id + step_ * 3.7));
    float lev = pick < 0.34 ? wave * wave : pick < 0.67 ? cross_ * cross_ : spark;
    float hue = hash12(id * 1.7 + bar * 5.1);
    lev = 0.06 + lev * (0.35 + 0.95 * uBeat);
    vec3 other = uGroupColors[hue < 0.5 ? 1 : 0];
    float om = max(max3(other), 1e-3);
    vec3 own = vec3(1.0);
    vec3 tinted = other / om * max3(vEmit) / max(vEmit, vec3(0.02));
    return mix(own, tinted, step(0.62, hue) * step(0.05, om)) * lev * tile * core;
  }
  if (kind == 5.0) {
    float n = floor(vUv.x), t = uTime;
    float h = 0.18 + 0.5 * uBeat * hash11(n + floor(t * 4.0)) + 0.32 * (0.5 + 0.5 * sin(t * (2.2 + hash11(n) * 3.0) + n));
    vec2 f = fract(vec2(vUv.x, vUv.y * 14.0));
    float seg = step(0.12, f.x) * step(f.x, 0.88) * step(0.22, f.y);
    float on = step(floor(vUv.y * 14.0) / 14.0, h);
    return vec3(seg * (0.05 + 1.2 * on));
  }
  if (kind == 6.0) {
    vec2 q = vUv;
    float t = uTime + vFx.y * 30.0;
    float glitch = step(0.965, hash11(floor(t * 7.0)));
    q.x += glitch * (hash11(floor(q.y * 900.0) + floor(t * 30.0)) - 0.5) * 0.006;
    vec3 c = signTexel(q);
    float scan = 0.88 + 0.12 * sin(vPos.y * 210.0);
    return c * c * (scan * (0.92 + 0.08 * sin(t * 11.0)) * (1.0 + glitch * 0.5));
  }
  if (kind == 7.0) {
    vec3 c = signTexel(vec2(vUv.x + uTime * 0.045, vUv.y));
    float led = 0.65 + 0.35 * step(0.3, fract(vPos.y * 90.0));
    return c * c * led * 1.3;
  }
  return vec3(1.0);
}
`;

export const EMIT_FRAGMENT = COMMON + BRDF + PROBE_UNIFORMS + PROBE_FUNCTIONS + LIGHT_UNIFORMS + LIGHT_FUNCTIONS + EMIT_IN + /* glsl */ `
uniform mat4 viewMatrix;
uniform vec2 uResolution;
uniform vec4 uSpec;
#ifdef PLANAR_TAPS
${PLANAR}
#endif
void main() {
  vec3 d = cameraPosition - vPos;
  float dist = length(d);
  vec3 v = d / dist;
  vec3 n = normalize(vNor);
  float nov = saturate(abs(dot(n, v)));
  float glass;
  vec3 fx = emitFx(glass);
  vec3 col = vEmit * fx;
  if (vFx.x < 3.5) {
    /* a tube: gas burns white in the middle, colour gathers at the edge */
    float m = max3(col);
    col = mix(col, vec3(m) * 0.75 + col * 0.45, 0.42 * nov * nov * smoothstep(2.0, 9.0, m));
    /* unlit glass is still there */
    col += vec3(0.012, 0.013, 0.018) * (1.0 - saturate(vFx.z));
  }
  if (glass > 0.5) {
    /* polished glass over the lamps */
    float ref;
    vec3 env = envLight(vPos, reflect(-v, n), 0.10, ref);
#ifdef PLANAR_TAPS
    float mirror = uRefl.y * smoothstep(0.17, 0.06, abs(vPos.y - uRefl.x)) * smoothstep(0.90, 0.97, n.y);
    if (mirror > 0.004) env = mix(env, planarFetch(vPos, v, n, 0.12, dist, gl_FragCoord.xy / uResolution, viewMatrix).rgb, mirror);
#endif
    col += env * envBrdf(vec3(0.05), 0.12, max(nov, 0.02)) * uSpec.w;
    Shade s;
    s.p = vPos; s.v = v; s.n = n; s.ng = n; s.nov = max(nov, 0.02); s.rough = 0.16; s.a2 = 0.0011; s.f0 = vec3(0.05);
    vec3 diff = vec3(0.0), spec = vec3(0.0);
    lightDynamic(s, 0.0, diff, spec);
    col += spec + diff * 0.02;
  }
  oColor = vec4(hdrEncode(min(col, vec3(60.0))), 1.0);
}
`;

export const EMIT_LITE_FRAGMENT = COMMON + /* glsl */ `
uniform vec3 uGroupColors[3];
` + EMIT_IN + /* glsl */ `
uniform vec4 uRefl;
uniform vec4 uFog;
uniform float uCapture;
void main() {
  float glass;
  vec3 col = vEmit * emitFx(glass);
#ifdef CAPTURE
  bool grouped = vFx.w > -0.5;
  if (uCapture > 0.5) {
    /* a sign tied to a group is stored as that group's own brightness */
    vec3 g = vec3(0.0);
    if (grouped) g[int(vFx.w + 0.5)] = max3(col) / max(max3(uGroupColors[int(vFx.w + 0.5)]), 0.05);
    oColor = vec4(min(g, vec3(60.0)), 1.0);
    return;
  }
  oColor = vec4(grouped ? vec3(0.0) : min(col, vec3(60.0)), 1.0);
#else
  float dist = length(cameraPosition - vPos);
  col = mix(uFog.rgb, col, exp(-uFog.a * dist * 0.7));
  float t = (uRefl.x - cameraPosition.y) / max(vPos.y - cameraPosition.y, 1e-3);
  oColor = vec4(min(col, vec3(60.0)), dist * saturate(1.0 - t));
#endif
}
`;

const FLAT_VERTEX = /* glsl */ `
precision highp float;
uniform mat4 modelMatrix;
uniform mat4 viewMatrix;
uniform mat4 projectionMatrix;
in vec3 position;
in vec3 normal;
in vec2 uv;
in vec4 color;
out vec3 vPos;
out vec3 vNor;
out vec2 vUv;
out vec4 vCol;
void main() {
  vec4 w = modelMatrix * vec4(position, 1.0);
  vPos = w.xyz;
  mat3 m = mat3(modelMatrix);
  vNor = m * (normal / vec3(dot(m[0], m[0]), dot(m[1], m[1]), dot(m[2], m[2])));
  vUv = uv;
  vCol = color;
  gl_Position = projectionMatrix * (viewMatrix * w);
}
`;
export const DECAL_VERTEX = FLAT_VERTEX;
export const GLASS_VERTEX = FLAT_VERTEX;

/** Posters, stains, arrows, stickers: painted on, lit by the probes. */
export const DECAL_FRAGMENT = COMMON + BRDF + PROBE_UNIFORMS + PROBE_FUNCTIONS + LIGHT_UNIFORMS + LIGHT_FUNCTIONS + /* glsl */ `
in vec3 vPos;
in vec3 vNor;
in vec2 vUv;
in vec4 vCol;
uniform vec3 cameraPosition;
uniform sampler2D tSign;
uniform vec4 uSpec;
out vec4 oColor;
void main() {
  vec4 t = texture(tSign, vUv);
  float a = t.a * vCol.a;
  if (a < 0.004) discard;
  vec3 d = cameraPosition - vPos;
  vec3 v = normalize(d), n = normalize(vNor);
  Shade s;
  s.p = vPos; s.v = v; s.n = n; s.ng = n; s.nov = clamp(dot(n, v), 0.02, 1.0); s.rough = 0.5; s.a2 = 0.0625; s.f0 = vec3(0.04);
  Probe pb = probeFetch(vPos + n * 0.14);
  vec3 e = probeE(pb, n), diff = vec3(0.0), spec = vec3(0.0), kl;
  vec3 ke = keyLight(vPos, kl);
  if (max3(ke) > 0.0015 && dot(n, kl) > 0.0) { ke *= keyShadow(vPos, n, kl, gl_FragCoord.xy); lightOne(s, kl, ke, 0.0, diff, spec); }
  lightDynamic(s, 0.0, diff, spec);
  float ref;
  vec3 env = envLight(vPos, reflect(-v, n), 0.5, ref) * saturate(lum(e) / max(ref, 0.01));
  vec3 col = t.rgb * vCol.rgb * (e + diff) + spec + env * envBrdf(s.f0, 0.5, s.nov) * uSpec.x;
  oColor = vec4(hdrEncode(col), a);
}
`;

/** Panes nobody can break: a skin of reflection over whatever is behind, smeared a little by old rain and hands. */
export const GLASS_FRAGMENT = COMMON + BRDF + PROBE_UNIFORMS + PROBE_FUNCTIONS + LIGHT_UNIFORMS + LIGHT_FUNCTIONS + /* glsl */ `
in vec3 vPos;
in vec3 vNor;
in vec2 vUv;
in vec4 vCol;
uniform vec3 cameraPosition;
uniform sampler2D tNoise;
uniform vec4 uWet;
uniform float uTime;
out vec4 oColor;
void main() {
  vec3 v = normalize(cameraPosition - vPos), n = normalize(vNor);
  if (dot(n, v) < 0.0) n = -n;
  vec2 q = vec2(vPos.x * abs(n.z) + vPos.z * abs(n.x), vPos.y);
  float smear = texture(tNoise, q * vec2(0.41, 0.17)).g * 0.6 + texture(tNoise, q * vec2(1.9, 0.6)).b * 0.4;
  float run = 0.0;
  if (uWet.z > 0.01) {
    /* rain running down the outside */
    float lane = floor(q.x * 26.0), sp = 0.25 + 0.75 * hash11(lane);
    float y = fract(q.y * 0.45 + uTime * sp * 0.22 + hash11(lane + 9.0));
    float x = fract(q.x * 26.0) - 0.5;
    run = smoothstep(0.22, 0.0, abs(x + 0.18 * sin(q.y * 31.0 + lane))) * smoothstep(0.0, 0.10, y) * smoothstep(0.55, 0.1, y) * step(0.45, hash11(lane + 3.0)) * uWet.z;
    n = normalize(n + vec3(x * abs(n.z), 0.25, x * abs(n.x)) * run * 0.8);
  }
  float nov = clamp(dot(n, v), 0.02, 1.0);
  float f = 0.045 + 0.955 * pow(1.0 - nov, 5.0);
  f = 1.0 - sq(1.0 - f); /* both faces */
  float rough = 0.04 + 0.22 * smoothstep(0.45, 0.9, smear);
  float ref;
  vec3 col = envLight(vPos, reflect(-v, n), rough, ref) * f;
  Shade s;
  s.p = vPos; s.v = v; s.n = n; s.ng = n; s.nov = nov; s.rough = rough; s.a2 = max(sq(sq(rough)), 0.0004); s.f0 = vec3(0.045);
  vec3 diff = vec3(0.0), spec = vec3(0.0), kl;
  vec3 ke = keyLight(vPos, kl);
  if (max3(ke) > 0.0015) lightOne(s, kl, ke, 0.0, diff, spec);
  lightDynamic(s, 0.0, diff, spec);
  vec3 e = sampleProbe(vPos + n * 0.14, n);
  float film = (0.012 + 0.05 * smoothstep(0.5, 0.85, smear)) * (0.4 + vCol.a);
  col += spec + (e + diff) * film * (vCol.rgb * 0.7 + 0.3) + run * e * 0.05;
  oColor = vec4(hdrEncode(col), saturate(f + vCol.a * 0.35 + film));
}
`;

/** Low cloud over a lit city: drawn behind everything, also in mirrors and reflection maps. */
export const SKY_VERTEX = /* glsl */ `
precision highp float;
uniform mat4 viewMatrix;
uniform mat4 projectionMatrix;
in vec3 position;
out vec3 vDir;
void main() {
  vec3 e = vec3(position.x / projectionMatrix[0][0], position.y / projectionMatrix[1][1], -1.0);
  vDir = e * mat3(viewMatrix);
  gl_Position = vec4(position.xy, 1.0, 1.0);
}
`;
export const SKY_FRAGMENT = COMMON + /* glsl */ `
in vec3 vDir;
uniform sampler2D tNoise;
uniform vec4 uSkyLow;    /* glow at the horizon, cloud amount */
uniform vec4 uSkyHigh;   /* overhead, lightning */
uniform float uTime;
uniform float uCapture;
out vec4 oColor;
void main() {
  vec3 d = normalize(vDir);
  float h = max(d.y, 0.0);
  vec3 c = mix(uSkyLow.rgb, uSkyHigh.rgb, pow(h, 0.42));
  vec2 q = d.xz / (h + 0.22);
  float n = texture(tNoise, q * 0.055 + uTime * 0.0011).r * 0.6 + texture(tNoise, q.yx * 0.16 - uTime * 0.0019).r * 0.4;
  float cloud = smoothstep(0.35, 0.8, n) * uSkyLow.a;
  c *= 0.75 + cloud * 1.1;
  c += vec3(0.5, 0.62, 1.0) * uSkyHigh.a * (0.25 + cloud * 1.3) * (0.3 + 0.7 * h);
  if (d.y < 0.0) c = mix(c, uSkyLow.rgb * 0.35, saturate(-d.y * 6.0));
  if (uCapture > 0.5) c = vec3(0.0);
#ifdef MIRROR
  oColor = vec4(c, 60.0);
#else
  oColor = vec4(hdrEncode(c), 1.0);
#endif
}
`;
