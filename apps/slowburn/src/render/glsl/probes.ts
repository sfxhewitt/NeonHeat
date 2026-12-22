/**
 * Baked light for anything that moves: the probe volume of a level (SPEC 3.1, point 3).
 * Bind the matching entries of RenderApi.shared by identity (tProbeR, tProbeG, tProbeB, tProbeGroups, uProbeMin,
 * uProbeSize, uGroupColors) and paste PROBES into a GLSL 3 shader after `precision highp float;`.
 *
 *   vec3 sampleProbe(vec3 worldPos, vec3 worldNormal)   light arriving on a surface; lit diffuse = albedo * this
 *   vec3 sampleProbeAmbient(vec3 worldPos)              the same without a direction: smoke, dust, rain, sparks
 */
export const PROBE_UNIFORMS = /* glsl */ `
uniform highp sampler3D tProbeR;
uniform highp sampler3D tProbeG;
uniform highp sampler3D tProbeB;
uniform highp sampler3D tProbeGroups;
uniform vec3 uProbeMin;
uniform vec3 uProbeSize;
uniform vec3 uGroupColors[3];
`;

export const PROBE_FUNCTIONS = /* glsl */ `
struct Probe { vec4 r; vec4 g; vec4 b; vec4 grp; };
Probe probeFetch(vec3 p) {
  vec3 u = (p - uProbeMin) / uProbeSize;
  Probe s;
  s.r = texture(tProbeR, u);
  s.g = texture(tProbeG, u);
  s.b = texture(tProbeB, u);
  s.grp = texture(tProbeGroups, u);
  return s;
}
/* steady light only, for a surface facing n */
vec3 probeBase(Probe s, vec3 n) {
  vec4 k = vec4(1.0, n);
  return max(vec3(dot(s.r, k), dot(s.g, k), dot(s.b, k)), vec3(0.0));
}
/* the three animated light groups, no direction */
vec3 probeGroups(Probe s) {
  return s.grp.r * uGroupColors[0] + s.grp.g * uGroupColors[1] + s.grp.b * uGroupColors[2];
}
vec3 probeE(Probe s, vec3 n) { return probeBase(s, n) + probeGroups(s); }
/* The same steady light with its contrast restored: a cosine lobe that narrows as the light gets more one-sided (after
   Geomerics). Same average, but the lit side of a body is brighter and the far side darker. */
float probeLobe(vec4 c, vec3 n) {
  float len = length(c.yzw) * 0.5, k = min(len / max(c.x, 1e-4), 0.98);
  float q = 0.5 + 0.25 * dot(c.yzw, n) / max(len, 1e-5);
  float p = 1.0 + 2.0 * k, a = (1.0 - k) / (1.0 + k);
  return c.x * (a + (1.0 - a) * (p + 1.0) * pow(clamp(q, 0.0, 1.0), p));
}
vec3 probeShaped(Probe s, vec3 n) { return max(vec3(probeLobe(s.r, n), probeLobe(s.g, n), probeLobe(s.b, n)), vec3(0.0)); }
vec3 sampleProbe(vec3 p, vec3 n) { return probeE(probeFetch(p), n); }
vec3 sampleProbeAmbient(vec3 p) {
  Probe s = probeFetch(p);
  return max(vec3(s.r.x, s.g.x, s.b.x), vec3(0.0)) + probeGroups(s);
}
`;

export const PROBES = PROBE_UNIFORMS + PROBE_FUNCTIONS;
