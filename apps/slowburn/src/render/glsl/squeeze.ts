/**
 * Texture compression on the GPU at load: one fragment per 4 x 4 block, 128 bits out. ASTC for phones; BC only to test the
 * plumbing on desktops. The art ships as small AVIF and WebP files; without this it sits in GPU memory at four times the size.
 *
 * KIND 0 colour + roughness   ASTC: RGBA ends of 8 bit, one plane of 2-bit weights        BC3
 * KIND 1 normal xy            ASTC: L and A ends of 8 bit, two planes of 2-bit weights    BC5
 * KIND 2 metal, glow, shade   ASTC: RGB ends of 8 bit, one plane of 3-bit weights         BC3
 */
export const SQUEEZE = /* glsl */ `
precision highp float;
precision highp int;
precision highp sampler2D;
uniform sampler2D tSrc;
uniform int uLevel;
uniform vec2 uSize;     /* of the level being read */
uniform vec2 uAt;       /* where its blocks start in the target */
out highp uvec4 oBlock;

vec4 px[16];
void load() {
  ivec2 b = (ivec2(gl_FragCoord.xy) - ivec2(uAt)) * 4;
  for (int i = 0; i < 16; i++) {
    vec4 c = texelFetch(tSrc, min(b + ivec2(i & 3, i >> 2), ivec2(uSize) - 1), uLevel);
#if KIND == 0
    /* the hardware will treat the stored bytes as sRGB again */
    c.rgb = mix(c.rgb * 12.92, 1.055 * pow(max(c.rgb, vec3(1e-6)), vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c.rgb));
#endif
    px[i] = c;
  }
}
/* Ends of the line that fits the sixteen colours best: principal axis, then least squares for the levels in use. */
void fit(vec4 use, float levels, out vec4 e0, out vec4 e1) {
  vec4 mean = vec4(0.0), lo = vec4(1.0), hi = vec4(0.0);
  for (int i = 0; i < 16; i++) { mean += px[i]; lo = min(lo, px[i]); hi = max(hi, px[i]); }
  mean *= 0.0625;
  vec4 axis = (hi - lo) * use + vec4(1e-4, 1.1e-4, 0.9e-4, 0.5e-4);
  for (int k = 0; k < 5; k++) {
    vec4 a = vec4(0.0);
    for (int i = 0; i < 16; i++) { vec4 d = (px[i] - mean) * use; a += d * dot(d, axis); }
    float m = max(max(abs(a.x), abs(a.y)), max(abs(a.z), abs(a.w)));
    if (m < 1e-9) break;
    axis = a / m;
  }
  axis /= max(length(axis), 1e-6);
  float t0 = 1e3, t1 = -1e3;
  for (int i = 0; i < 16; i++) { float t = dot((px[i] - mean) * use, axis); t0 = min(t0, t); t1 = max(t1, t); }
  e0 = clamp(mean + axis * t0, 0.0, 1.0);
  e1 = clamp(mean + axis * t1, 0.0, 1.0);
  for (int k = 0; k < 2; k++) {
    vec4 d = (e1 - e0) * use;
    float dd = dot(d, d);
    if (dd < 1e-7) return;
    float aa = 0.0, ab = 0.0, bb = 0.0;
    vec4 pa = vec4(0.0), pb = vec4(0.0);
    for (int i = 0; i < 16; i++) {
      float w = floor(clamp(dot((px[i] - e0) * use, d) / dd, 0.0, 1.0) * levels + 0.5) / levels, v = 1.0 - w;
      aa += v * v; ab += v * w; bb += w * w;
      pa += v * px[i]; pb += w * px[i];
    }
    float det = aa * bb - ab * ab;
    if (det < 1e-3) return;
    e0 = clamp((pa * bb - pb * ab) / det, 0.0, 1.0);
    e1 = clamp((pb * aa - pa * ab) / det, 0.0, 1.0);
  }
}
uvec4 bytes(vec4 c) { return uvec4(clamp(c, 0.0, 1.0) * 255.0 + 0.5); }

#ifdef ASTC
/* Header, then 8-bit ends from bit 17 up, then weights from bit 127 down with their bits reversed. */
void put(inout uvec4 b, int at, uint v) {
  int w = at >> 5, s = at & 31;
  b[w] |= v << s;
  if (s > 24) b[w + 1] |= v >> (32 - s);
}
void weight(inout uvec4 b, int k, int bits, uint q) {
  for (int j = 0; j < bits; j++) { int at = 127 - k * bits - j; b[at >> 5] |= ((q >> j) & 1u) << (at & 31); }
}
void main() {
  load();
  uvec4 b = uvec4(0u);
#if KIND == 1
  vec2 lo = vec2(1.0), hi = vec2(0.0);
  for (int i = 0; i < 16; i++) { lo = min(lo, px[i].xy); hi = max(hi, px[i].xy); }
  uvec2 u0 = uvec2(lo * 255.0 + 0.5), u1 = uvec2(hi * 255.0 + 0.5);
  /* 4 x 4 weights of 2 bits in two planes; mode 4 = luminance and alpha; the second plane steers alpha */
  b.x = 1090u | (4u << 13);
  put(b, 17, u0.x); put(b, 25, u1.x); put(b, 33, u0.y); put(b, 41, u1.y);
  b.y |= 3u << 30;
  vec2 f0 = vec2(u0) / 255.0, d = max(vec2(u1) / 255.0 - f0, vec2(1e-5));
  for (int i = 0; i < 16; i++) {
    uvec2 q = uvec2(clamp((px[i].xy - f0) / d, 0.0, 1.0) * 3.0 + 0.5);
    weight(b, i * 2, 2, q.x);
    weight(b, i * 2 + 1, 2, q.y);
  }
#else
  vec4 e0, e1;
#if KIND == 0
  vec4 use = vec4(1.0, 1.0, 1.0, 0.7);
  const int BITS = 2;
  b.x = 66u | (12u << 13);   /* 2-bit weights, mode 12 = RGBA */
#else
  vec4 use = vec4(1.0, 1.0, 1.0, 0.0);
  const int BITS = 3;
  b.x = 83u | (8u << 13);    /* 3-bit weights, mode 8 = RGB */
#endif
  float levels = float((1 << BITS) - 1);
  fit(use, levels, e0, e1);
  uvec4 u0 = bytes(e0), u1 = bytes(e1);
  /* the first end must not be the brighter one, or the decoder would unpack the block another way */
  if (u1.r + u1.g + u1.b < u0.r + u0.g + u0.b) { uvec4 t = u0; u0 = u1; u1 = t; }
  put(b, 17, u0.r); put(b, 25, u1.r); put(b, 33, u0.g); put(b, 41, u1.g); put(b, 49, u0.b); put(b, 57, u1.b);
#if KIND == 0
  put(b, 65, u0.a); put(b, 73, u1.a);
#endif
  vec4 f0 = vec4(u0) / 255.0, d = (vec4(u1) / 255.0 - f0) * use;
  float dd = max(dot(d, d), 1e-7);
  for (int i = 0; i < 16; i++) weight(b, i, BITS, uint(clamp(dot((px[i] - f0) * use, d) / dd, 0.0, 1.0) * levels + 0.5));
#endif
  oBlock = b;
}
#else
/* one channel: two bytes and sixteen 3-bit steps between them */
uvec2 single(int c) {
  float lo = 1.0, hi = 0.0;
  for (int i = 0; i < 16; i++) { lo = min(lo, px[i][c]); hi = max(hi, px[i][c]); }
  uint a = uint(hi * 255.0 + 0.5), z = uint(lo * 255.0 + 0.5);
  uvec2 r = uvec2(a | (z << 8), 0u);
  if (a == z) return r;
  for (int i = 0; i < 16; i++) {
    uint s = uint(clamp((float(a) - px[i][c] * 255.0) / float(a - z), 0.0, 1.0) * 7.0 + 0.5);
    uint q = s == 0u ? 0u : s == 7u ? 1u : s + 1u;
    for (int j = 0; j < 3; j++) { int at = 16 + i * 3 + j; r[at >> 5] |= ((q >> j) & 1u) << (at & 31); }
  }
  return r;
}
void main() {
  load();
#if KIND == 1
  oBlock = uvec4(single(0), single(1));
#else
  vec4 e0, e1;
  fit(vec4(1.0, 1.0, 1.0, 0.0), 3.0, e0, e1);
  uvec3 c0 = uvec3(e1.rgb * vec3(31.0, 63.0, 31.0) + 0.5), c1 = uvec3(e0.rgb * vec3(31.0, 63.0, 31.0) + 0.5);
  uint a = (c0.r << 11) | (c0.g << 5) | c0.b, z = (c1.r << 11) | (c1.g << 5) | c1.b;
  if (a < z) { uint t = a; a = z; z = t; uvec3 u = c0; c0 = c1; c1 = u; }
  vec3 f0 = vec3(c0) / vec3(31.0, 63.0, 31.0), d = vec3(c1) / vec3(31.0, 63.0, 31.0) - f0;
  float dd = max(dot(d, d), 1e-7);
  uint bits = 0u;
  if (a != z) for (int i = 0; i < 16; i++) {
    uint s = uint(clamp(dot(px[i].rgb - f0, d) / dd, 0.0, 1.0) * 3.0 + 0.5);
    bits |= (s == 0u ? 0u : s == 3u ? 1u : s + 1u) << (i * 2);
  }
#if KIND == 0
  oBlock = uvec4(single(3), a | (z << 16), bits);
#else
  oBlock = uvec4(0xFFFFu, 0u, a | (z << 16), bits);
#endif
#endif
}
#endif
`;

/** Roughness moves from the normal map's blue into the paint's alpha, so that normals can have a format of their own. */
export const PACK_COLOUR = /* glsl */ `
precision highp float;
precision highp sampler2D;
in vec2 vUv;
uniform sampler2D tA;
uniform sampler2D tB;
out vec4 oColor;
void main() { oColor = vec4(texture(tA, vUv).rgb, texture(tB, vUv).b); }
`;
export const PLAIN_COPY = /* glsl */ `
precision highp float;
precision highp sampler2D;
in vec2 vUv;
uniform sampler2D tA;
out vec4 oColor;
void main() { oColor = textureLod(tA, vUv, 0.0); }
`;
