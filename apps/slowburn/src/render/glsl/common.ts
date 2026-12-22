/** Small shared GLSL: precision, maths, hashes, octahedral maps, the HDR knee and the specular model. */

/** highp everywhere: mediump is 16 bit on phones and world positions, depth and HDR all break in it. */
export const PRECISION = /* glsl */ `
precision highp float;
precision highp int;
precision highp sampler2D;
precision highp sampler3D;
precision highp sampler2DArray;
precision highp samplerCube;
`;

/**
 * Knee encoding for the multisampled target. Values up to 1 are stored as they are, brighter ones squeeze into 1..2, so
 * averaging the samples of an edge between a neon tube (20) and the night behind it gives a smooth step instead of a
 * jagged one. Shaders drawn into RenderApi.scene may use hdrEncode() for values above 1; below 1 it changes nothing.
 */
export const HDR_KNEE = /* glsl */ `
vec3 hdrEncode(vec3 c) {
#ifdef HDR_LINEAR
  return min(max(c, vec3(0.0)), vec3(90.0));
#else
  c = max(c, vec3(0.0));
  float m = max(c.r, max(c.g, c.b));
  if (m <= 1.0) return c;
  float e = 1.0 + (m - 1.0) / (m + 3.0);
  return c * (e / m);
#endif
}
vec3 hdrDecode(vec3 c) {
  c = max(c, vec3(0.0));
  float e = max(c.r, max(c.g, c.b));
  if (e <= 1.0) return c;
  float k = min(e - 1.0, 0.955);
  float m = 1.0 + 4.0 * k / (1.0 - k);
  return c * (m / e);
}
`;

export const COMMON = PRECISION + /* glsl */ `
#define PI 3.14159265
#define saturate(x) clamp(x, 0.0, 1.0)
float sq(float x) { return x * x; }
float lum(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float min3(vec3 v) { return min(v.x, min(v.y, v.z)); }
float max3(vec3 v) { return max(v.x, max(v.y, v.z)); }
/* interleaved gradient noise: a stable per-pixel dither */
float ign(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
float hash11(float p) { p = fract(p * 0.1031); p *= p + 33.33; p *= p + p; return fract(p); }
float hash12(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 hash21(float p) { vec3 q = fract(vec3(p) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
vec2 hash22(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }

/* +Y is the pole of the octahedral maps */
vec2 octEncode(vec3 d) {
  d /= abs(d.x) + abs(d.y) + abs(d.z);
  vec2 e = d.xz;
  if (d.y < 0.0) e = (1.0 - abs(e.yx)) * vec2(e.x >= 0.0 ? 1.0 : -1.0, e.y >= 0.0 ? 1.0 : -1.0);
  return e;
}
vec3 octDecode(vec2 e) {
  /* outside the square the map continues folded over its edge: that is what fills the gutter texels */
  if (abs(e.x) > 1.0) e = vec2(sign(e.x) * (2.0 - abs(e.x)), -e.y);
  if (abs(e.y) > 1.0) e = vec2(-e.x, sign(e.y) * (2.0 - abs(e.y)));
  vec3 d = vec3(e.x, 1.0 - abs(e.x) - abs(e.y), e.y);
  if (d.y < 0.0) d.xz = (1.0 - abs(d.zx)) * vec2(d.x >= 0.0 ? 1.0 : -1.0, d.z >= 0.0 ? 1.0 : -1.0);
  return normalize(d);
}
` + HDR_KNEE;

/** Specular model: GGX with Hammon's visibility fit, Schlick fresnel and Karis' environment fit. */
export const BRDF = /* glsl */ `
float dGGX(float a2, float noh) { float d = (noh * a2 - noh) * noh + 1.0; return a2 / (PI * d * d); }
float vSmith(float a, float nov, float nol) { return 0.5 / max(mix(2.0 * nol * nov, nol + nov, a), 1e-4); }
vec3 fSchlick(vec3 f0, float voh) { float f = 1.0 - voh; float f2 = f * f; return f0 + (saturate(50.0 * f0.g) - f0) * (f2 * f2 * f); }
vec3 envBrdf(vec3 f0, float rough, float nov) {
  vec4 r = rough * vec4(-1.0, -0.0275, -0.572, 0.022) + vec4(1.0, 0.0425, 1.04, -0.04);
  float a = min(r.x * r.x, exp2(-9.28 * nov)) * r.x + r.y;
  vec2 ab = vec2(-1.04, 1.04) * a + r.zw;
  return f0 * ab.x + ab.y * saturate(50.0 * f0.g);
}
/* Tangent frame from screen derivatives. Texture v runs down the image, normal maps are +Y up. */
mat3 cotangentFrame(vec3 n, vec3 p, vec2 uv) {
  vec3 dp1 = dFdx(p), dp2 = dFdy(p);
  vec2 d1 = dFdx(uv), d2 = dFdy(uv);
  vec3 a = cross(dp2, n), b = cross(n, dp1);
  vec3 t = a * d1.x + b * d2.x, s = a * d1.y + b * d2.y;
  float k = inversesqrt(max(max(dot(t, t), dot(s, s)), 1e-14));
  return mat3(t * k, -s * k, n);
}
/* Widen the highlight where the normal turns quickly inside a pixel: no sparkling edges. */
float specularAA(vec3 n, float a2, float most) {
  vec3 u = dFdx(n), v = dFdy(n);
  return min(a2 + min(0.25 * (dot(u, u) + dot(v, v)), most), 1.0);
}
`;
