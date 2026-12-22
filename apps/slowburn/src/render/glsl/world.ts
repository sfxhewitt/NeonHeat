/** Shaders for everything built from the material arrays: level geometry (lightmapped), gates, props and guns (probe-lit). */
import { BRDF, COMMON } from './common';
import { LIGHT_FUNCTIONS, LIGHT_UNIFORMS } from './light';
import { PROBE_FUNCTIONS, PROBE_UNIFORMS } from './probes';
import { GROUND, PLANAR, SURFACE_FUNCTIONS, SURFACE_UNIFORMS } from './surface';

export const QUAT = /* glsl */ `
vec3 qrot(vec4 q, vec3 v) { return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
`;

/** Rigid things that move (props, guns): which row of tRows each vertex or instance follows. */
export const ROW = /* glsl */ `in float aRow;
uniform highp sampler2D tRows;
#define iPos texelFetch(tRows, ivec2(0, int(aRow + 0.5)), 0)   /* xyz, scale */
#define iQuat texelFetch(tRows, ivec2(1, int(aRow + 0.5)), 0)
`;

/** Shared by every pass of these meshes, so depth, grounding, mirror and main image agree to the bit. */
export const WORLD_VERTEX = /* glsl */ `
precision highp float;
precision highp int;
uniform mat4 modelMatrix;
uniform mat4 viewMatrix;
uniform mat4 projectionMatrix;
in vec3 position;
#ifdef INSTANCED
${ROW}#endif
out vec3 vPos;
#ifdef GROUND_PASS
out float vSolid;
#endif
#ifndef DEPTH_ONLY
in vec3 normal;
in vec2 uv;
#ifndef ATLAS
in vec4 color;
in float _mat;
uniform vec4 uLayers[20];
uniform float uSlots[20];
#endif
out vec3 vNor;
out vec2 vUv;
out vec4 vCol;
flat out float vSlot;
flat out vec4 vLayer;
#ifdef LIGHTMAP
in vec2 uv1;
out vec2 vUv1;
#endif
#endif
${QUAT}
void main() {
#ifdef INSTANCED
  vec3 p = iPos.xyz + qrot(iQuat, position * iPos.w);
#else
  vec3 p = (modelMatrix * vec4(position, 1.0)).xyz;
#endif
  vPos = p;
#ifndef DEPTH_ONLY
#ifdef INSTANCED
  vNor = qrot(iQuat, normal);
#else
  /* works for quantised meshes too, whose node matrix carries a scale */
  mat3 m = mat3(modelMatrix);
  vNor = m * (normal / vec3(dot(m[0], m[0]), dot(m[1], m[1]), dot(m[2], m[2])));
#endif
  vUv = uv;
#ifdef ATLAS
  vCol = vec4(1.0, 1.0, 1.0, 0.0);
  vSlot = 0.0;
  vLayer = vec4(0.0, 1.0, 0.8, 0.0);
#else
  vCol = color;
  int layer = int(_mat + 0.5);
  vSlot = uSlots[layer];
  vLayer = uLayers[layer];
#endif
#ifdef LIGHTMAP
  vUv1 = uv1;
#endif
#endif
#ifdef GROUND_PASS
  vSolid = 1.0;
#endif
  gl_Position = projectionMatrix * (viewMatrix * vec4(p, 1.0));
}
`;

const WORLD_IN = /* glsl */ `
in vec3 vPos;
in vec3 vNor;
in vec2 vUv;
in vec4 vCol;
flat in float vSlot;
flat in vec4 vLayer;  /* metal, normal strength, response to wet, loose (1) or laid (0) */
#ifdef LIGHTMAP
in vec2 vUv1;
uniform sampler2D tLightmap;
uniform sampler2D tGroupmap;
uniform vec4 uLmRange;   /* base range, group range, texture size, 1 / size */
#endif
#ifdef ATLAS
uniform sampler2D tBase;   /* one painted atlas for all guns, one for all props */
uniform sampler2D tNr;
uniform sampler2D tMask;   /* metal, glowing parts, occlusion */
uniform float uGlowGain;
#endif
uniform vec3 cameraPosition;
uniform mat4 viewMatrix;
out vec4 oColor;
`;

/** Baked light of a lightmapped surface. With LM_SMOOTH the 8-bit map is read through a cubic filter: no stair-stepping. */
const LIGHTMAP = /* glsl */ `
#ifdef LIGHTMAP
#ifdef LM_SMOOTH
vec3 lmFetch(sampler2D t, vec2 uv) {
  vec2 x = uv * uLmRange.z - 0.5, f = fract(x);
  x -= f;
  vec2 f2 = f * f, f3 = f2 * f;
  vec2 w0 = (1.0 - f) * (1.0 - f) * (1.0 - f) / 6.0, w1 = (4.0 - 6.0 * f2 + 3.0 * f3) / 6.0;
  vec2 w3 = f3 / 6.0, w2 = 1.0 - w0 - w1 - w3;
  vec2 s0 = w0 + w1, s1 = w2 + w3;
  vec2 a = (x - 0.5 + w1 / s0) * uLmRange.w, b = (x + 1.5 + w3 / s1) * uLmRange.w;
  return (texture(t, a).rgb * s0.x + texture(t, vec2(b.x, a.y)).rgb * s1.x) * s0.y
       + (texture(t, vec2(a.x, b.y)).rgb * s0.x + texture(t, b).rgb * s1.x) * s1.y;
}
#else
vec3 lmFetch(sampler2D t, vec2 uv) { return texture(t, uv).rgb; }
#endif
vec3 bakedBase() { vec3 c = lmFetch(tLightmap, vUv1); return c * c * uLmRange.x; }
vec3 bakedGroups() { vec3 c = texture(tGroupmap, vUv1).rgb; return c * c * uLmRange.y; }
#endif
`;

export const WORLD_FRAGMENT = COMMON + BRDF + PROBE_UNIFORMS + PROBE_FUNCTIONS + LIGHT_UNIFORMS + LIGHT_FUNCTIONS + SURFACE_UNIFORMS + SURFACE_FUNCTIONS + WORLD_IN + LIGHTMAP
  + /* glsl */ `
#ifdef GROUND_STEPS
${GROUND}
#endif
#ifdef PLANAR_TAPS
${PLANAR}
#endif
uniform vec4 uSpec;   /* environment strength, occlusion of it by dark lightmaps, baked glint, mirror floor boost */
uniform vec2 uResolution;
#ifdef LAMP_COUNT
uniform vec4 uLamps[6]; /* the lamps that matter around the player */
#endif
#ifdef DEBUG_VIEW
uniform float uDebug; /* lab only: 1 contact shadow, 2 baked light, 3 mirror, 4 reflection maps, 5 normals, 6 roughness, 7 albedo, 8 key light */
#endif

void main() {
  vec3 d = cameraPosition - vPos;
  float dist = length(d);
  vec3 v = d / dist;
  vec3 ng = normalize(vNor);
#ifdef ATLAS
  Mat m;
  vec4 paint = texture(tBase, vUv);
  m.albedo = paint.rgb;
#ifdef PACKED
  vec3 nr = vec3(texture(tNr, vUv).PACKED, paint.a);
#else
  vec3 nr = texture(tNr, vUv).rgb;
#endif
  vec3 mask = texture(tMask, vUv).rgb;
  m.tn = vec3(nr.xy * 2.0 - 1.0, 0.0);
  m.rough = nr.z;
  float metal = mask.r, ao = mask.b;
  vec3 glow = m.albedo * (mask.g * uGlowGain);
#else
  float metal = vLayer.x, ao = 1.0;
  Mat m = matFetch(vSlot, vUv, vLayer.w);
#endif
  float relief = lum(m.albedo);
  m.albedo *= vCol.rgb;
#ifdef LIGHTMAP
  weather(vPos, ng, metal, m);
#endif
  Wet w = wetness(vPos, ng, vCol.a, vLayer.z, 0.5 - relief);

#if defined(LEAN) && defined(LIGHTMAP)
  vec3 n = ng;
#else
  vec3 tn = m.tn * vLayer.y * (1.0 - 0.3 * w.damp) * (1.0 - 0.45 * w.film) * (1.0 - w.puddle);
  mat3 tbn = cotangentFrame(ng, -d, vUv);
  vec3 n = normalize(tbn * vec3(tn.xy, sqrt(max(1.0 - dot(tn.xy, tn.xy), 0.06))));
#endif
#ifdef RIPPLES
  n = normalize(n + ripples(vPos) * uWet.z * (0.75 * w.puddle + 0.25 * w.film));
#endif
  float soft = 1.0 - metal;
  m.albedo *= mix(1.0, 0.5, w.damp * soft) * mix(1.0, 0.62, w.puddle);
  /* wet ground is as glossy right up to the shore as it is anywhere: a band in between would outline every puddle */
  float rough = mix(m.rough, m.rough * 0.13 + 0.075, smoothstep(0.0, 0.8, w.damp));
  rough = mix(rough, 0.03, w.puddle);

  Shade s;
  s.p = vPos; s.v = v; s.n = n; s.ng = ng;
  s.nov = clamp(dot(n, v), 0.02, 1.0);
  /* water fills the grain: wet ground keeps its gloss far away instead of averaging out to matt */
  s.a2 = specularAA(n, sq(sq(max(rough, 0.025))), mix(0.09, 0.0022, max(w.damp, w.film)));
  s.rough = sqrt(sqrt(s.a2));
  s.f0 = mix(vec3(0.045), m.albedo, metal);

  /* baked light, turned towards or away from the lamp by the normal map */
#if !defined(LEAN) || !defined(LIGHTMAP)
  Probe pb = probeFetch(vPos + ng * 0.14);
#endif
#ifdef LIGHTMAP
  vec3 g = bakedGroups();
  vec3 e = bakedBase() + g.r * uGroupColors[0] + g.g * uGroupColors[1] + g.b * uGroupColors[2];
#endif
#if defined(LIGHTMAP) && defined(LEAN)
  float level = 1.0;
#elif defined(LIGHTMAP)
  float level = lum(e) / max(lum(probeE(pb, ng)), 0.004);
  e *= clamp(probeE(pb, n) / max(probeE(pb, ng), vec3(1e-3)), 0.4, 2.5);
#else
  vec3 e = probeShaped(pb, n) + probeGroups(pb);
  float level = 1.0;
#endif
  float open = ao;
#if defined(GROUND_STEPS) && defined(LIGHTMAP)
  open = groundOcclusion(vPos, ng);
#endif
  e *= open;

  vec3 diff = vec3(0.0), spec = vec3(0.0);
  vec3 kl;
  vec3 ke = keyLight(vPos, kl);
  if (max3(ke) > 0.0015 && dot(ng, kl) > 0.0) {
    ke *= keyShadow(vPos, ng, kl, gl_FragCoord.xy);
    lightOne(s, kl, ke, 0.0, diff, spec);
  }
  lightDynamic(s, 0.0, diff, spec);
#ifndef LEAN
  spec += bakedGlint(s, pb, min(level, 1.6) * open) * uSpec.z;
#endif
#if defined(LAMP_COUNT) && !defined(LIGHTMAP)
  vec3 lamp = vec3(0.0);
  for (int i = 0; i < LAMP_COUNT; i++) lampGlint(s, pb, uLamps[i * 2], uLamps[i * 2 + 1], lamp);
  spec += lamp * ao;
#endif

  /* what the surface mirrors */
  float a = s.rough * s.rough;
  vec3 r = reflect(-v, n);
  r = normalize(mix(n, r, (1.0 - a) * (sqrt(1.0 - a) + a)));
  float ref = 1.0;
#ifdef LEAN
  /* matt things mirror nothing worth looking up */
  vec3 env = s.rough < 0.55 || metal > 0.5 ? envLight(vPos, r, s.rough, ref) * uSpec.x : e * 0.6;
#else
  vec3 env = envLight(vPos, r, s.rough, ref) * uSpec.x;
#endif
  float shade = saturate(lum(e + diff) / max(ref, 0.01));
  env *= mix(1.0, shade, uSpec.y * (0.3 + 0.7 * s.rough)) * mix(1.0, open, 0.6);
  env *= saturate(1.0 + 1.2 * dot(r, ng)); /* bumps must not mirror the inside of the wall */
  float boost = 1.0;
#ifdef PLANAR_TAPS
  float mirror = uRefl.y * smoothstep(0.17, 0.06, abs(vPos.y - uRefl.x)) * smoothstep(0.90, 0.97, ng.y) * smoothstep(0.86, 0.5, s.rough);
  if (mirror > 0.004) {
    /* the crack under a sole is dark in the mirror as well, more so where the floor is too rough to show the sole */
    vec3 pl = planarFetch(vPos, v, n, s.rough, dist, gl_FragCoord.xy / uResolution, viewMatrix).rgb;
    env = mix(env, pl * mix(1.0, open, 0.35 + 0.5 * smoothstep(0.05, 0.3, s.rough)), mirror);
    boost = mix(1.0, uSpec.w, mirror * max(w.damp, smoothstep(0.4, 0.15, s.rough)));
  }
#endif
  vec3 fe = envBrdf(s.f0, s.rough, s.nov);
  vec3 col = m.albedo * soft * (e + diff) * (1.0 - saturate(max3(fe)) * 0.9) + spec + env * min(fe * boost, vec3(1.0));
#ifdef ATLAS
  col += glow;
#endif
#ifdef DEBUG_VIEW
  if (uDebug > 0.5) {
    int k = int(uDebug + 0.5);
    col = k == 1 ? vec3(open) * 0.6 : k == 2 ? e : k == 3 ? env : k == 4 ? envLight(vPos, reflect(-v, ng), 0.05, ref) : k == 5 ? n * 0.4 + 0.4 : k == 6 ? vec3(s.rough) : k == 7 ? m.albedo : diff;
  }
#endif
  oColor = vec4(hdrEncode(col), 1.0);
}
`;

/**
 * The same surfaces, cheaply: seen in the mirror pass (alpha = metres behind the floor) and in the reflection maps
 * captured at load (CAPTURE; uCapture 0 = steady light, 1 = the three groups as three numbers).
 */
export const WORLD_LITE_FRAGMENT = COMMON + BRDF + PROBE_UNIFORMS + PROBE_FUNCTIONS + LIGHT_UNIFORMS + LIGHT_FUNCTIONS + WORLD_IN + LIGHTMAP + /* glsl */ `
uniform mediump sampler2DArray tAlbedo;
uniform mediump sampler2DArray tNrm;
uniform vec4 uWet;
uniform vec4 uRefl;
uniform vec4 uFog;     /* rgb, density */
uniform float uCapture;
void main() {
  vec3 d = cameraPosition - vPos;
  float dist = length(d);
  vec3 v = d / dist;
  vec3 ng = normalize(vNor);
#ifdef ATLAS
  vec3 a = texture(tBase, vUv, 0.6).rgb, mask = texture(tMask, vUv, 0.6).rgb;
#else
  vec3 a = texture(tAlbedo, vec3(vUv, vSlot), 0.6).rgb * vCol.rgb;
#endif
#ifdef LIGHTMAP
  float wet = saturate(vCol.a * uWet.x) * vLayer.z;
#else
  float wet = saturate(vCol.a * uWet.x + uWet.w) * vLayer.z;
#endif
  a *= mix(1.0, 0.5, wet * (1.0 - vLayer.x));
#ifdef LIGHTMAP
  vec3 g = bakedGroups();
  vec3 base = bakedBase();
#else
  Probe pb = probeFetch(vPos + ng * 0.14);
  vec3 g = pb.grp.rgb;
  vec3 base = probeBase(pb, ng);
#endif
#ifdef CAPTURE
  vec3 e = base;
  if (uCapture > 0.5) { oColor = vec4(min(g * lum(a), vec3(60.0)), 1.0); return; }
#else
  vec3 e = base + g.r * uGroupColors[0] + g.g * uGroupColors[1] + g.b * uGroupColors[2];
#endif
  vec3 kl;
  vec3 ke = keyLight(vPos, kl);
  float nol = dot(ng, kl);
  if (nol > 0.0 && max3(ke) > 0.002) e += ke * (nol * keyShadow(vPos, ng, kl, gl_FragCoord.xy));
#ifndef CAPTURE
  for (int i = 0; i < DYN_LIGHTS; i++) {
    if (i >= uDlCount) break;
    vec3 q = uDlPos[i].xyz - vPos;
    float r2 = dot(q, q), win = saturate(1.0 - sq(r2 * uDlPos[i].w));
    e += uDlColor[i].rgb * (win * win * saturate(dot(ng, q) * inversesqrt(r2 + 1e-5)) / (r2 + uDlColor[i].w));
  }
#endif
  vec3 col = a * e;
#ifdef CAPTURE
  oColor = vec4(min(col, vec3(60.0)), 1.0);
#else
  /* wet and metal things have a sheen in the mirror too */
  col += envBrdf(mix(vec3(0.045), a, vLayer.x), 0.55, saturate(dot(ng, v))) * e * 0.5;
#ifdef ATLAS
  col = col * mask.b + a * (mask.g * uGlowGain);
#endif
  col = mix(uFog.rgb, col, exp(-uFog.a * dist));
  float t = (uRefl.x - cameraPosition.y) / max(vPos.y - cameraPosition.y, 1e-3);
  oColor = vec4(min(col, vec3(60.0)), dist * saturate(1.0 - t));
#endif
}
`;

export const DEPTH_FRAGMENT = /* glsl */ `
precision highp float;
void main() {}
`;
/** Seen from above, drawn with MAX blending: covered, how low it reaches, how high it reaches. */
export const GROUND_FRAGMENT = /* glsl */ `
precision highp float;
in vec3 vPos;
in float vSolid;
uniform vec2 uGroundY;
out vec4 oColor;
void main() {
  float y = clamp(vPos.y - uGroundY.x, -7.5, 7.5);
  oColor = vec4(vSolid, 8.0 - y, 8.0 + y, 1.0);
}
`;
