/** Characters: skinned from a bone texture, lit by probes, with a rim that always lifts them off the background. */
import { BRDF, COMMON } from './common';
import { LIGHT_FUNCTIONS, LIGHT_UNIFORMS } from './light';
import { PROBE_FUNCTIONS, PROBE_UNIFORMS } from './probes';
import { QUAT } from './world';

/**
 * Bone texture row: glow, state, tint; three group light directions; three lamps of two texels; then (offset, rotation)
 * per bone. See characters.ts and field.ts.
 */
export const SKIN_HEAD = 12;

export const SKIN_VERTEX = /* glsl */ `
precision highp float;
precision highp int;
uniform mat4 viewMatrix;
uniform mat4 projectionMatrix;
uniform highp sampler2D tBones;
in vec3 position;
in float iRow;
#ifdef GROUND_PASS
out float vSolid;
#endif
#ifndef RIGID
in vec4 skinIndex;
in vec4 skinWeight;
#endif
out vec3 vPos;
#ifndef DEPTH_ONLY
in vec3 normal;
in vec2 uv;
#ifdef TANGENTS
in vec4 tangent;
out vec4 vTan;
#endif
out vec3 vNor;
out vec2 vUv;
out vec3 vBind;
flat out vec4 vGlow;   /* rgb, intensity */
flat out vec4 vState;  /* flash, dissolve, wet, seed */
flat out vec4 vTint;   /* rgb, 0 = foe or 1 = Runner */
flat out int vRow;
#endif
${QUAT}
void main() {
  int row = int(iRow + 0.5);
#ifdef RIGID
  vec4 t0 = texelFetch(tBones, ivec2(${SKIN_HEAD}, row), 0), q0 = texelFetch(tBones, ivec2(${SKIN_HEAD + 1}, row), 0);
  vec3 p = qrot(q0, position) + t0.xyz;
#else
  vec3 p = vec3(0.0);
  vec3 n = vec3(0.0);
#if defined(TANGENTS) && !defined(DEPTH_ONLY)
  vec3 tn = vec3(0.0);
#endif
  float sum = 0.0;
  for (int i = 0; i < 4; i++) {
    float w = skinWeight[i];
    if (w <= 0.002) continue;
    int b = int(skinIndex[i] + 0.5) * 2 + ${SKIN_HEAD};
    vec4 t = texelFetch(tBones, ivec2(b, row), 0), q = texelFetch(tBones, ivec2(b + 1, row), 0);
    p += w * (qrot(q, position) + t.xyz);
#ifndef DEPTH_ONLY
    n += w * qrot(q, normal);
#ifdef TANGENTS
    tn += w * qrot(q, tangent.xyz);
#endif
#endif
    sum += w;
  }
  p /= max(sum, 1e-3);
#endif
  vPos = p;
#ifndef DEPTH_ONLY
#ifdef RIGID
  vNor = qrot(q0, normal);
#ifdef TANGENTS
  vTan = vec4(qrot(q0, tangent.xyz), tangent.w);
#endif
#else
  vNor = n;
#ifdef TANGENTS
  vTan = vec4(tn, tangent.w);
#endif
#endif
  vUv = uv;
  vBind = position;
  vGlow = texelFetch(tBones, ivec2(0, row), 0);
  vState = texelFetch(tBones, ivec2(1, row), 0);
  vTint = texelFetch(tBones, ivec2(2, row), 0);
  vRow = row;
#endif
#ifdef GROUND_PASS
  vSolid = 1.0 - texelFetch(tBones, ivec2(1, row), 0).y;
#endif
  gl_Position = projectionMatrix * (viewMatrix * vec4(p, 1.0));
}
`;

const SKIN_IN = /* glsl */ `
in vec3 vPos;
in vec3 vNor;
in vec2 vUv;
in vec3 vBind;
#ifdef TANGENTS
in vec4 vTan;
#endif
flat in vec4 vGlow;
flat in vec4 vState;
flat in vec4 vTint;
flat in int vRow;
uniform sampler2D tBones;
uniform vec3 cameraPosition;
uniform sampler2D tBase;   /* albedo */
uniform sampler2D tNr;     /* normal xy, roughness */
uniform sampler2D tMask;   /* metal, glowing parts, occlusion */
uniform sampler2D tNoise;
uniform float uTime;
out vec4 oColor;
/* Breaking up: a cloud of holes that eats the body, glowing where it is being eaten. Returns the glow. */
float dissolve() {
  if (vState.y <= 0.001) return 0.0;
  float n = texture(tNoise, vBind.xy * 0.83 + vState.w).r * 0.55 + texture(tNoise, vBind.zy * 1.7 + vState.w * 3.1).g * 0.45;
  n = saturate((n - 0.22) * 1.75) * 0.75 + saturate(vBind.y * 0.55) * 0.25;
  float d = vState.y * 1.12;
  if (n < d - 0.06) discard;
  return smoothstep(d + 0.10, d - 0.03, n);
}
/* The three light groups have no direction in the probes; each body is told where every one comes from. */
vec3 groupLight(Probe s, vec3 n) {
  vec3 e = vec3(0.0);
  for (int g = 0; g < 3; g++) {
    vec4 d = texelFetch(tBones, ivec2(3 + g, vRow), 0);
    float c = dot(n, d.xyz);
    /* half of the light is direct and falls on one side, the rest has been round the room */
    float shape = mix(1.0, 0.34 + 2.35 * saturate(c * 0.86 + 0.14) + 0.12 * c, d.w);
    e += s.grp[g] * shape * uGroupColors[g];
  }
  return e;
}
vec3 bodyLight(Probe s, vec3 n) { return probeShaped(s, n) + groupLight(s, n); }
#ifdef STANDIN
/* the plain mannequin still needs light strips and two-tone cloth until the real models are in */
float standinGlow() {
  float band = smoothstep(0.012, 0.006, abs(vBind.y - 1.335 - abs(vBind.x) * 0.35)) * step(abs(vBind.x), 0.19);
  band = max(band, smoothstep(0.010, 0.005, abs(abs(vBind.x) - 0.40)) * step(1.2, vBind.y));
  band = max(band, smoothstep(0.010, 0.005, abs(vBind.y - 0.42)) * step(abs(vBind.x), 0.4));
  return band;
}
#endif
`;

export const SKIN_FRAGMENT = COMMON + BRDF + PROBE_UNIFORMS + PROBE_FUNCTIONS + LIGHT_UNIFORMS + LIGHT_FUNCTIONS + SKIN_IN + /* glsl */ `
uniform vec4 uRim;    /* strength, width, floor, light wrap */
uniform vec4 uBody;   /* environment strength, -, glint, wet coat strength */
uniform float uStruck; /* brightest a hit makes the edge of a figure */
uniform vec4 uForm[2];   /* foes, then the Runner: gain on the shaded and on the lit side, how white the light is made, least light */
uniform vec4 uFormKey;   /* gains for direct light: foes' shaded and lit side, the Runner's shaded and lit side */
uniform vec4 uFormSide;  /* where shade ends and where full light starts (cosines), weight of the sideways and of the upward part */
/* Form. The lamps are mostly in front of whoever walks towards them, so a back would be one flat value, and the grade then
   flattens what little is left. So the light a body gets is dealt out again: more on the side most of it comes from as the
   camera sees it, always a little from above, and less on the other. */
float formSide(Probe b, vec3 n, vec3 v) {
  vec3 k = vec3(lum(vec3(b.r.y, b.g.y, b.b.y)), lum(vec3(b.r.z, b.g.z, b.b.z)), lum(vec3(b.r.w, b.g.w, b.b.w)));
  for (int g = 0; g < 3; g++) {
    vec4 d = texelFetch(tBones, ivec2(3 + g, vRow), 0);
    k += d.xyz * (d.w * b.grp[g] * lum(uGroupColors[g]));
  }
  k /= max(length(k), 1e-5);
  k -= v * dot(k, v) * 0.85;
  k = normalize(k * uFormSide.z + vec3(0.0, uFormSide.w, 0.0));
  return smoothstep(uFormSide.x, uFormSide.y, dot(n, k));
}
/* Bright light bends over instead of clipping, so a white coat keeps its folds under the key light and next to a gun. */
vec3 shoulder(vec3 c) {
  float m = max3(c);
  return m <= 0.9 ? c : c * ((0.9 + 0.8 * (1.0 - exp((0.9 - m) / 0.8))) / m);
}
#ifdef LAMP_COUNT
void lampGlints(Shade s, Probe pb, inout vec3 spec) {
  for (int i = 0; i < LAMP_COUNT; i++) lampGlint(s, pb, texelFetch(tBones, ivec2(6 + i * 2, vRow), 0), texelFetch(tBones, ivec2(7 + i * 2, vRow), 0), spec);
}
#endif
void main() {
  float burnt = dissolve();
  vec3 d = cameraPosition - vPos;
  float dist = length(d);
  vec3 v = d / dist;
  vec3 ng = normalize(vNor);
  if (dot(ng, v) < -0.15) ng = -ng; /* inside of a coat */
  vec4 base = texture(tBase, vUv);
#ifdef PACKED
  vec3 nr = vec3(texture(tNr, vUv).PACKED, base.a);
#else
  vec3 nr = texture(tNr, vUv).rgb;
#endif
  vec3 mask = texture(tMask, vUv).rgb;
#ifdef STANDIN
  mask = vec3(0.0, standinGlow(), 1.0);
#endif
  vec3 albedo = base.rgb * vTint.rgb;
  float metal = mask.r;
  vec2 t = nr.xy * 2.0 - 1.0;
  vec3 tn = vec3(t, sqrt(max(1.0 - dot(t, t), 0.06)));
#ifdef TANGENTS
  /* the basis the normal map was baked in */
  vec3 tx = vTan.xyz - ng * dot(ng, vTan.xyz);
  tx *= inversesqrt(max(dot(tx, tx), 1e-8));
  vec3 n = normalize(tx * tn.x + cross(ng, tx) * (vTan.w * tn.y) + ng * tn.z);
#else
  vec3 n = normalize(cotangentFrame(ng, -d, vUv) * tn);
#endif
  float ao = mask.b;
  float wet = vState.z;
  float rough = clamp(nr.z, 0.05, 1.0);
  rough = mix(rough, rough * 0.7, wet * (1.0 - metal));

  Shade s;
  s.p = vPos; s.v = v; s.n = n; s.ng = ng;
  s.nov = clamp(dot(n, v), 0.02, 1.0);
  s.a2 = specularAA(n, sq(sq(rough)), 0.09);
  s.rough = sqrt(sqrt(s.a2));
  s.f0 = mix(vec3(0.045), albedo, metal);

  Probe pb = probeFetch(vPos + ng * 0.08);
  /* soft wrap: the baked light turns the corner of a body gently */
  bool hero = vTint.a > 0.5;
  vec4 form = uForm[hero ? 1 : 0];
  vec3 sn = normalize(mix(n, ng, 0.1));
  float side = formSide(pb, sn, v);
  vec3 e = bodyLight(pb, sn) * mix(form.x, form.y, side);
  e = mix(e, vec3(lum(e)), form.z);
  /* nobody goes under: in a dark gap the light that is there is turned up to a floor, keeping its colour */
  float dim = lum(e);
  e = (e + e / max(dim, 0.02) * max(form.w - dim, 0.0) * 0.7) * ao;
  vec3 diff = vec3(0.0), spec = vec3(0.0);
  vec3 kl;
  vec3 ke = tame(keyLight(vPos, kl));
  float facing = dot(ng, kl);
  if (max3(ke) > 0.0015 && facing > -uRim.w) {
    ke *= keyShadow(vPos, ng, kl, gl_FragCoord.xy);
    lightOne(s, kl, ke, uRim.w * 0.6, diff, spec);
  }
  lightDynamic(s, uRim.w * 0.6, diff, spec);
  vec2 direct = hero ? uFormKey.zw : uFormKey.xy;
  diff *= ao * mix(direct.x, direct.y, side);
  spec += bakedGlint(s, pb, ao) * uBody.z;
#ifdef LAMP_COUNT
  vec3 lamp = vec3(0.0);
  lampGlints(s, pb, lamp);
  spec += lamp * ao * uBody.z;
#endif

  vec3 r = reflect(-v, n);
  float a = s.rough * s.rough;
  r = normalize(mix(n, r, (1.0 - a) * (sqrt(1.0 - a) + a)));
  float ref;
  vec3 env = envLight(vPos, r, s.rough, ref);
  float here = lum(bodyLight(pb, r) + diff * 0.5);
  float open = saturate(here / max(ref, 0.01)) * 0.75 + 0.25;
  env *= uBody.x * mix(ao, 1.0, 0.3) * open * saturate(1.1 + 1.1 * dot(r, ng));
  vec3 fe = envBrdf(s.f0, s.rough, s.nov);
  vec3 col = albedo * (1.0 - metal) * (e + diff) * (1.0 - saturate(max3(fe)) * 0.8) + spec + env * fe;

#ifdef WET_COAT
  if (wet > 0.01) {
    /* a film of rain: beads and runs on whatever faces the sky */
    float bead = texture(tNoise, vBind.xy * vec2(5.3, 2.1) + vec2(0.0, uTime * 0.05)).b;
    float film = wet * smoothstep(-0.45, 0.65, ng.y) * (0.55 + 0.45 * bead) * uBody.w;
    vec3 nc = normalize(mix(ng, n, 0.35) + (bead - 0.5) * 0.10);
    Shade c = s;
    c.n = nc; c.rough = 0.16; c.a2 = 0.0011; c.f0 = vec3(0.045);
    c.nov = clamp(dot(nc, v), 0.02, 1.0);
    vec3 cd = vec3(0.0), cs = vec3(0.0);
    if (max3(ke) > 0.0015) lightOne(c, kl, ke, 0.0, cd, cs);
    lightDynamic(c, 0.0, cd, cs);
#ifdef LAMP_COUNT
    lampGlints(c, pb, cs);
#endif
    float cref;
    cs += envLight(vPos, reflect(-v, nc), 0.16, cref) * envBrdf(c.f0, 0.16, c.nov) * open * 1.3;
    col = col * (1.0 - film * 0.25) + cs * film * mix(ao, 1.0, 0.5);
  }
#endif

  col = shoulder(col);

  /* rim: what shines from behind the figure, caught on its edge; never quite zero */
  float edge = pow(1.0 - s.nov, uRim.y);
  vec3 back = normalize(-v + vec3(0.0, 0.35, 0.0) + ng * 0.6);
  vec3 er = bodyLight(pb, back);
  float el = lum(er);
  er = (er * uRim.x + er / max(el, 0.03) * uRim.z) * (0.45 + 0.55 * smoothstep(-0.7, 0.5, n.y));
  col += er * edge * mix(ao, 1.0, 0.4) * (0.35 + 0.65 * mix(lum(albedo), 1.0, 0.45));

  /* faction light: white-hot in the middle of the strip */
  float glow = mask.g * vGlow.a;
  col += (vGlow.rgb + 0.12) * glow * (0.55 + 0.6 * s.nov);
  /* struck: a flicker of the figure's own colour that gathers at its edge, a third of its light strips at the most */
  vec3 accent = vGlow.rgb / max(max3(vGlow.rgb), 0.05);
  col += accent * (vState.x * uStruck * (0.05 + 0.95 * pow(1.0 - s.nov, 2.2)));
  col += burnt * (vGlow.rgb * 14.0 + vec3(1.2));
  /* alpha marks who this is for the grade: 0 = a foe, 1 = the Runner and everything else */
  oColor = vec4(hdrEncode(col), vTint.a);
}
`;

/** Bodies in the mirror. */
export const SKIN_LITE_FRAGMENT = COMMON + BRDF + PROBE_UNIFORMS + PROBE_FUNCTIONS + LIGHT_UNIFORMS + LIGHT_FUNCTIONS + SKIN_IN + /* glsl */ `
uniform vec4 uRefl;
uniform vec4 uFog;
uniform vec4 uRim;
void main() {
  float burnt = dissolve();
  vec3 d = cameraPosition - vPos;
  float dist = length(d);
  vec3 v = d / dist;
  vec3 n = normalize(vNor);
  vec3 albedo = texture(tBase, vUv).rgb * vTint.rgb;
  vec3 mask = texture(tMask, vUv).rgb;
#ifdef STANDIN
  mask = vec3(0.0, standinGlow(), 1.0);
#endif
  Probe pb = probeFetch(vPos + n * 0.08);
  vec3 e = bodyLight(pb, n) * mask.b;
  vec3 kl;
  vec3 ke = keyLight(vPos, kl);
  float nol = dot(n, kl);
  if (nol > 0.0) e += ke * (nol * keyShadow(vPos, n, kl, gl_FragCoord.xy));
  for (int i = 0; i < DYN_LIGHTS; i++) {
    if (i >= uDlCount) break;
    vec3 q = uDlPos[i].xyz - vPos;
    float r2 = dot(q, q), win = saturate(1.0 - sq(r2 * uDlPos[i].w));
    e += uDlColor[i].rgb * (win * win * saturate(dot(n, q) * inversesqrt(r2 + 1e-5)) / (r2 + uDlColor[i].w));
  }
  float edge = pow(1.0 - saturate(abs(dot(n, v))), uRim.y);
  vec3 col = albedo * e + e * 0.05 + bodyLight(pb, normalize(-v + n * 0.6)) * edge * uRim.x * 0.5;
  col += (vGlow.rgb + 0.1) * (mask.g * vGlow.a);
  col += vGlow.rgb * (vState.x * edge * 1.2 + burnt * 12.0);
  col = mix(uFog.rgb, col, exp(-uFog.a * dist));
  float t = (uRefl.x - cameraPosition.y) / max(vPos.y - cameraPosition.y, 1e-3);
  oColor = vec4(min(col, vec3(60.0)), dist * saturate(1.0 - t));
}
`;
