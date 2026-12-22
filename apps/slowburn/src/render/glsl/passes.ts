/** Full-screen passes: resolve, blurs, reflection map filtering, rain rings, noise, stand-in materials, plain tone map. */
import { COMMON, PRECISION } from './common';

const HEAD = COMMON + /* glsl */ `
in vec2 vUv;
out vec4 oColor;
`;

/** Undo the knee encoding once the samples have been averaged. */
export const DECODE = HEAD + /* glsl */ `
uniform sampler2D tSrc;
void main() {
  vec4 c = texelFetch(tSrc, ivec2(gl_FragCoord.xy), 0);
  oColor = vec4(hdrDecode(c.rgb), c.a); /* alpha 0 marks foes, see skin.ts */
}
`;

/** Straight copy with a level of detail. */
export const COPY = HEAD + /* glsl */ `
uniform sampler2D tSrc;
uniform float uLod;
void main() { oColor = textureLod(tSrc, vUv, uLod); }
`;

/** One direction of a widening gaussian: nine taps in five fetches. */
export const BLUR = HEAD + /* glsl */ `
uniform sampler2D tSrc;
uniform vec2 uStep;
uniform float uLod;
void main() {
  vec4 c = textureLod(tSrc, vUv, uLod) * 0.2270270;
  c += (textureLod(tSrc, vUv + uStep * 1.3846154, uLod) + textureLod(tSrc, vUv - uStep * 1.3846154, uLod)) * 0.3162162;
  c += (textureLod(tSrc, vUv + uStep * 3.2307692, uLod) + textureLod(tSrc, vUv - uStep * 3.2307692, uLod)) * 0.0702703;
  oColor = c;
}
`;

/** Grounding map, level 0: from MAX-blended extremes to values that may be averaged. */
export const GROUND_RESOLVE = HEAD + /* glsl */ `
uniform sampler2D tSrc;
void main() {
  vec4 g = texelFetch(tSrc, ivec2(gl_FragCoord.xy), 0);
  float lo = 8.0 - g.g;
  oColor = g.r * vec4(1.0, lo, lo * lo, g.b - 8.0);
}
`;
/** GGX prefiltering of one captured cube into one level of one octahedral layer. */
export const ENV_FILTER = (samples: number): string => HEAD + /* glsl */ `
uniform samplerCube tCube;
uniform float uRough;
uniform float uSize;     /* of the level being written */
uniform float uCubeSize;
float radical(uint b) {
  b = (b << 16u) | (b >> 16u);
  b = ((b & 0x55555555u) << 1u) | ((b & 0xAAAAAAAAu) >> 1u);
  b = ((b & 0x33333333u) << 2u) | ((b & 0xCCCCCCCCu) >> 2u);
  b = ((b & 0x0F0F0F0Fu) << 4u) | ((b & 0xF0F0F0F0u) >> 4u);
  b = ((b & 0x00FF00FFu) << 8u) | ((b & 0xFF00FF00u) >> 8u);
  return float(b) * 2.3283064365386963e-10;
}
void main() {
  vec2 e = (gl_FragCoord.xy / uSize - 0.5) / (0.5 - 1.0 / uSize);
  vec3 n = octDecode(e);
  if (uRough < 0.01) { oColor = vec4(textureLod(tCube, n, 0.0).rgb, 1.0); return; }
  vec3 up = abs(n.y) < 0.99 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
  vec3 tx = normalize(cross(up, n)), ty = cross(n, tx);
  float a = uRough * uRough, a2 = a * a;
  vec3 acc = vec3(0.0);
  float sum = 0.0;
  const int N = ${samples};
  for (int i = 0; i < N; i++) {
    vec2 x = vec2((float(i) + 0.5) / float(N), radical(uint(i)));
    float ct = sqrt((1.0 - x.y) / (1.0 + (a2 - 1.0) * x.y)), st = sqrt(1.0 - ct * ct), ph = 6.2831853 * x.x;
    vec3 h = tx * (cos(ph) * st) + ty * (sin(ph) * st) + n * ct;
    vec3 l = 2.0 * dot(n, h) * h - n;
    float nol = dot(n, l);
    if (nol <= 0.0) continue;
    float d = (ct * a2 - ct) * ct + 1.0;
    float pdf = a2 / (PI * d * d) * 0.25 + 1e-4;
    float lod = 0.5 * log2(1.0 / (float(N) * pdf) / (4.0 * PI / (6.0 * uCubeSize * uCubeSize))) + 1.0;
    vec3 c = textureLod(tCube, l, max(lod, 0.0)).rgb;
    /* tame single hot texels so they do not freckle the result */
    acc += min(c, vec3(30.0)) * nol;
    sum += nol;
  }
  oColor = vec4(acc / max(sum, 1e-4), 1.0);
}
`;

/** Rain rings on standing water, one tile, redrawn every frame on world time: in Slowburn they crawl. */
export const RIPPLE = HEAD + /* glsl */ `
uniform float uTime;
uniform float uRain;
vec2 rings(vec2 p, float cells, float seed) {
  vec2 q = p * cells, id = floor(q);
  vec2 acc = vec2(0.0);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 c = id + vec2(x, y), w = mod(c, cells);
    vec2 h = hash22(w + seed);
    float t = uTime * (1.1 + 0.5 * h.x) + h.y * 7.0;
    float age = fract(t);
    vec2 o = hash22(w + seed + floor(t) * 3.1) * 0.8 + 0.1;
    vec2 d = q - (c + o);
    float r = length(d), front = age * 1.05;
    float k = (r - front) * 13.0;
    float a = sin(k * 1.9) * exp(-k * k * 0.32) * (1.0 - age) * (1.0 - age) * smoothstep(0.0, 0.06, age);
    a *= step(hash12(w + seed * 1.7 + floor(t)), uRain);
    acc += d / max(r, 1e-3) * a;
  }
  return acc;
}
void main() {
  vec2 n = rings(vUv, 6.0, 1.0) + rings(vUv, 10.0, 17.0) * 0.6;
  /* the film itself is never quite still */
  n += 0.05 * vec2(sin(6.2831853 * (vUv.x * 3.0 + vUv.y) + uTime * 2.1), cos(6.2831853 * (vUv.y * 4.0 - vUv.x) + uTime * 1.7));
  oColor = vec4(n, 0.0, 1.0);
}
`;

const PERIODIC = /* glsl */ `
float ph(vec2 p, vec2 period, float s) { p = mod(p, period); return hash12(p + s * 17.31 + 0.5); }
float vnoise(vec2 p, vec2 period, float s) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  return mix(mix(ph(i, period, s), ph(i + vec2(1, 0), period, s), f.x), mix(ph(i + vec2(0, 1), period, s), ph(i + vec2(1, 1), period, s), f.x), f.y);
}
float fbm(vec2 uv, float cells, float s) {
  float a = 0.0, w = 0.5;
  for (int i = 0; i < 5; i++) { a += w * vnoise(uv * cells, vec2(cells), s + float(i)); cells *= 2.0; w *= 0.5; }
  return a / 0.96875;
}
/* x: distance to the nearest point, y: distance to the border between cells, z: the cell's own random */
vec3 cell(vec2 uv, vec2 n, float s) {
  vec2 p = uv * n, i = floor(p), f = fract(p);
  float d1 = 9.0, d2 = 9.0, id = 0.0;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 g = vec2(x, y), c = mod(i + g, n);
    vec2 o = hash22(c + s * 7.7);
    float d = length(g + o - f);
    if (d < d1) { d2 = d1; d1 = d; id = hash12(c + s * 3.3); } else if (d < d2) d2 = d;
  }
  return vec3(d1, d2 - d1, id);
}
`;

/** The one noise texture: r broad clouds, g blotches, b fine grain, a vertical streaks. Tiles. */
export const NOISE = HEAD + PERIODIC + /* glsl */ `
float level(float v) { return saturate((v - 0.5) * 1.75 + 0.5); }
void main() {
  float r = level(fbm(vUv + 0.06 * vec2(fbm(vUv, 5.0, 31.0), fbm(vUv, 5.0, 37.0)), 4.0, 1.0));
  float g = level(fbm(vUv, 9.0, 11.0) * 0.6 + (1.0 - cell(vUv, vec2(11.0), 2.0).x) * 0.4);
  float b = level(fbm(vUv, 40.0, 21.0));
  float a = level(vnoise(vUv * vec2(64.0, 4.0), vec2(64.0, 4.0), 41.0) * 0.5 + vnoise(vUv * vec2(23.0, 2.0), vec2(23.0, 2.0), 43.0) * 0.5);
  oColor = vec4(r, g, b, a);
}
`;

/**
 * Stand-in materials, used until (or if ever) the real texture arrays fail to load: all twenty layers, tileable, drawn on
 * the GPU at load. Not art, but every surface already reads as what it is.
 */
export const STANDIN = HEAD + PERIODIC + /* glsl */ `
uniform float uLayer;
uniform float uWhat;    /* 0 = albedo, 1 = normal and roughness */
uniform float uTexel;
struct S { vec3 c; float h; float r; };
float box(vec2 f, vec2 half_, float soft) { vec2 d = half_ - abs(f - 0.5); return smoothstep(0.0, soft, min(d.x, d.y)); }
S brickish(vec2 uv, vec2 n, float shift, float gap, vec3 a, vec3 b, vec3 joint, float rough) {
  vec2 p = uv * n; float row = floor(p.y); p.x += mod(row, 2.0) * shift;
  vec2 id = vec2(mod(floor(p.x), n.x), row), f = fract(p);
  float m = box(f, vec2(0.5 - gap * n.x / n.y * 0.5, 0.5 - gap), gap * 0.8);
  float v = hash12(id + 3.0), g = fbm(uv, 24.0, 3.0);
  S s; s.c = mix(joint, mix(a, b, v) * (0.75 + 0.5 * g), m); s.h = m * (0.8 + 0.12 * v) + g * 0.10; s.r = mix(0.92, rough + 0.18 * (g - 0.5), m); return s;
}
S surf(vec2 uv) {
  int L = int(uLayer + 0.5);
  float f1 = fbm(uv, 5.0, 1.0), f2 = fbm(uv, 32.0, 2.0), f3 = vnoise(uv * 190.0, vec2(190.0), 5.0);
  S s; s.c = vec3(0.3); s.h = f2; s.r = 0.7;
  if (L == 0) { vec3 c = cell(uv, vec2(90.0), 1.0); vec3 k = cell(uv, vec2(3.0), 6.0); float crack = smoothstep(0.012, 0.0, k.y - 0.006) * step(0.55, f1); s.h = (1.0 - c.x) * 0.55 + f1 * 0.45 - crack * 0.5; s.c = mix(vec3(0.028, 0.029, 0.034), vec3(0.085, 0.085, 0.092), c.z * c.z) * (0.7 + 0.6 * f1) * (1.0 - 0.6 * crack); s.r = 0.86 - 0.18 * (1.0 - c.x); }
  else if (L == 1 || L == 2) { float pit = smoothstep(0.16, 0.05, cell(uv, vec2(21.0), 4.0).x) * step(0.7, vnoise(uv * 21.0, vec2(21.0), 8.0)); s.h = 0.6 + f2 * 0.12 - pit * 0.5; s.c = vec3(0.19, 0.19, 0.205) * (0.72 + 0.56 * f1) * (0.92 + 0.16 * f3) * (1.0 - 0.45 * pit); s.r = 0.80 - 0.16 * f1;
    if (L == 2) { vec2 f = fract(uv * vec2(1.0, 2.0)); float m = box(f, vec2(0.494, 0.488), 0.01); vec2 t = abs(f - 0.5) - vec2(0.40, 0.36); float tie = smoothstep(0.022, 0.014, length(t * vec2(1.0, 0.5))); s.h = s.h * m - tie * 0.4; s.c *= mix(0.4, 1.0, m) * (1.0 - 0.55 * tie); } }
  else if (L == 3) s = brickish(uv, vec2(4.0, 4.0), 0.5, 0.018, vec3(0.13, 0.13, 0.145), vec3(0.20, 0.195, 0.20), vec3(0.03), 0.66);
  else if (L == 4) s = brickish(uv, vec2(4.0, 12.0), 0.5, 0.06, vec3(0.16, 0.055, 0.042), vec3(0.24, 0.095, 0.065), vec3(0.12, 0.115, 0.115), 0.82);
  else if (L == 5) { float chip = smoothstep(0.70, 0.76, f1 * 0.7 + f2 * 0.3); s.h = 0.6 + f2 * 0.05 - chip * 0.12; s.c = mix(vec3(0.17, 0.18, 0.21) * (0.85 + 0.3 * f1), vec3(0.16, 0.07, 0.035), chip); s.r = mix(0.36 + 0.14 * f1, 0.85, chip); }
  else if (L == 6) { float b = vnoise(vec2(uv.x * 3.0, uv.y * 420.0), vec2(3.0, 420.0), 2.0); s.h = 0.5 + b * 0.06; s.c = vec3(0.52, 0.53, 0.56) * (0.82 + 0.2 * b) * (0.9 + 0.2 * f1); s.r = 0.27 + 0.12 * b + 0.1 * f1; }
  else if (L == 7) { vec2 p = uv * 12.0; vec2 i = floor(p), f = fract(p) - 0.5; float t = mod(i.x + i.y, 2.0) * 1.5707963 + 0.7853982; f = mat2(cos(t), sin(t), -sin(t), cos(t)) * f; float d = smoothstep(1.0, 0.72, length(f / vec2(0.36, 0.105))); s.h = d * 0.7 + f2 * 0.08; s.c = vec3(0.34, 0.35, 0.37) * (0.7 + 0.35 * d) * (0.8 + 0.4 * f1); s.r = 0.44 - 0.14 * d + 0.12 * f1; }
  else if (L == 8) { float w = 0.5 + 0.5 * cos(uv.x * 6.2831853 * 8.0); s.h = w * 1.6; s.c = vec3(0.30, 0.32, 0.36) * (0.8 + 0.35 * f1); float rust = smoothstep(0.55, 0.8, f1) * 0.7; s.c = mix(s.c, vec3(0.17, 0.075, 0.035), rust); s.r = 0.42 + 0.35 * rust; }
  else if (L == 9 || L == 10) { vec2 q = uv + 0.10 * vec2(fbm(uv, 4.0, 7.0), fbm(uv, 4.0, 9.0)); float v = abs(fbm(q, 4.0, 12.0) - 0.5) * 2.0; float vein = pow(1.0 - v, 14.0) + 0.4 * pow(1.0 - abs(fbm(q, 9.0, 15.0) - 0.5) * 2.0, 20.0); s.h = 0.5; s.r = 0.09 + 0.05 * f1;
    s.c = L == 9 ? mix(vec3(0.016, 0.016, 0.020) * (0.6 + f1), vec3(0.42, 0.40, 0.36), vein * 0.55) : mix(vec3(0.74, 0.73, 0.72) * (0.9 + 0.16 * f1), vec3(0.30, 0.31, 0.34), vein * 0.75); }
  else if (L == 11) { vec2 p = uv * vec2(6.0, 1.0); float id = floor(p.x); float g = vnoise(vec2(uv.x * 160.0, uv.y * 7.0), vec2(160.0, 7.0), id) * 0.6 + f2 * 0.4; float m = smoothstep(0.0, 0.02, min(fract(p.x), 1.0 - fract(p.x))); s.h = m * 0.6 + g * 0.12; s.c = mix(vec3(0.055, 0.032, 0.022), vec3(0.14, 0.078, 0.048), g * 0.8 + 0.25 * hash11(id)) * mix(0.35, 1.0, m); s.r = 0.44 + 0.16 * g; }
  else if (L == 12) { s.h = f2 * 0.3; s.c = vec3(0.20, 0.018, 0.055) * (0.65 + 0.7 * f1); s.r = 0.93; }
  else if (L == 13) s = brickish(uv, vec2(8.0), 0.0, 0.035, vec3(0.44, 0.46, 0.48), vec3(0.52, 0.53, 0.54), vec3(0.09), 0.16);
  else if (L == 14) { s.h = 0.5 + f2 * 0.14 + f1 * 0.10; s.c = vec3(0.34, 0.33, 0.33) * (0.75 + 0.5 * f1); s.r = 0.88; }
  else if (L == 15) { float w = vnoise(uv * 230.0, vec2(230.0), 3.0); s.h = w * 0.6; s.c = vec3(0.09, 0.022, 0.05) * (0.55 + 0.8 * w) * (0.8 + 0.4 * f1); s.r = 0.97; }
  else if (L == 16) { s.h = 0.5 + 0.1 * f3; s.c = vec3(0.022) * (0.8 + 0.5 * f1); s.r = 0.72; }
  else if (L == 17) { s.h = 0.5 + 0.03 * f2; s.c = vec3(0.78, 0.50, 0.19) * (0.78 + 0.35 * f1); s.r = 0.24 + 0.18 * f1; }
  else if (L == 18) { vec3 c = cell(uv, vec2(26.0), 3.0); s.h = 1.0 - c.x; s.c = vec3(0.13, 0.13, 0.14) * (0.45 + 1.1 * c.z) * smoothstep(0.0, 0.25, c.y + 0.1); s.r = 0.82; }
  else { vec3 c = cell(uv, vec2(34.0), 5.0); s.h = smoothstep(0.0, 0.22, c.y) * 0.4; s.c = vec3(0.055, 0.035, 0.030) * (0.7 + 0.5 * f1) * (0.7 + 0.3 * smoothstep(0.0, 0.15, c.y)); s.r = 0.46 + 0.1 * f1; }
  return s;
}
void main() {
  S s = surf(vUv);
  if (uWhat < 0.5) { oColor = vec4(saturate(s.c), 1.0); return; }
  float x = surf(vUv + vec2(uTexel, 0.0)).h, y = surf(vUv + vec2(0.0, uTexel)).h;
  vec2 g = vec2(s.h - x, -(s.h - y)) * 5.0;
  vec3 n = normalize(vec3(g, 1.0));
  oColor = vec4(n.xy * 0.5 + 0.5, saturate(s.r), 1.0);
}
`;

/** Plain exposure, tone map and dither: the stand-in for src/render/post. */
export const TONEMAP = PRECISION + /* glsl */ `
in vec2 vUv;
out vec4 oColor;
uniform sampler2D tSrc;
uniform float uExposure;
uniform float uFade;
vec3 film(vec3 x) {
  /* filmic curve with the hue of bright neon kept, going white only at the very top */
  x *= 0.82;
  vec3 y = clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
  return y;
}
void main() {
  vec3 c = texture(tSrc, vUv).rgb * uExposure;
  float m = max(c.r, max(c.g, c.b));
  c = mix(c, vec3(m), smoothstep(2.0, 14.0, m) * 0.65);
  c = film(c);
  c = mix(c * 12.92, 1.055 * pow(max(c, vec3(1e-5)), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
  float n = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
  oColor = vec4(c * uFade + (n - 0.5) / 255.0, 1.0);
}
`;
