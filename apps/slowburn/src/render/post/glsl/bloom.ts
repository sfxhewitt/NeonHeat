/**
 * Threshold-free, energy-conserving bloom: the lens spreads a fixed share of *all* light.
 *   DOWN    13 reads, halves the size. The first step tames single-pixel sparks (partial Karis weighting).
 *   UP      4 bilinear reads = a 3x3 tent; blended over the smaller level with the level weights from post.json.
 *   STREAK  one squashed pass picks the brightest cores, one long horizontal pass draws them out (anamorphic lens).
 */
import { HEAD } from './common';

export const DOWN = (first: boolean): string => /* glsl */ `
${HEAD}
uniform sampler2D tSrc;
uniform vec2 uTexel;
uniform float uKaris;
vec3 s(float x, float y) { return ${first ? 'sane(texture(tSrc, vUv + vec2(x, y) * uTexel).rgb)' : 'texture(tSrc, vUv + vec2(x, y) * uTexel).rgb'}; }
void main() {
  vec3 a = s(-2.0, 2.0), b = s(0.0, 2.0), c = s(2.0, 2.0);
  vec3 d = s(-2.0, 0.0), e = s(0.0, 0.0), f = s(2.0, 0.0);
  vec3 g = s(-2.0, -2.0), h = s(0.0, -2.0), i = s(2.0, -2.0);
  vec3 j = s(-1.0, 1.0), k = s(1.0, 1.0), l = s(-1.0, -1.0), m = s(1.0, -1.0);
#if ${first ? 1 : 0}
  vec3 q0 = (j + k + l + m) * 0.25, q1 = (a + b + d + e) * 0.25, q2 = (b + c + e + f) * 0.25;
  vec3 q3 = (d + e + g + h) * 0.25, q4 = (e + f + h + i) * 0.25;
  float w0 = 0.5 / (1.0 + uKaris * peak(q0)), w1 = 0.125 / (1.0 + uKaris * peak(q1)), w2 = 0.125 / (1.0 + uKaris * peak(q2));
  float w3 = 0.125 / (1.0 + uKaris * peak(q3)), w4 = 0.125 / (1.0 + uKaris * peak(q4));
  outColor = vec4((q0 * w0 + q1 * w1 + q2 * w2 + q3 * w3 + q4 * w4) / (w0 + w1 + w2 + w3 + w4), 1.0);
#else
  outColor = vec4((j + k + l + m + e) * 0.125 + (b + d + f + h) * 0.0625 + (a + c + g + i) * 0.03125, 1.0);
#endif
}`;

export const UP = /* glsl */ `
${HEAD}
uniform sampler2D tSrc;
uniform vec2 uTexel;
uniform vec3 uGain;  // weight (and tint) of what comes up
uniform float uKeep; // weight of what is already here (destination factor)
void main() {
  vec3 c = texture(tSrc, vUv + uTexel * vec2(-0.5, -0.5)).rgb + texture(tSrc, vUv + uTexel * vec2(0.5, -0.5)).rgb
         + texture(tSrc, vUv + uTexel * vec2(-0.5, 0.5)).rgb + texture(tSrc, vUv + uTexel * vec2(0.5, 0.5)).rgb;
  outColor = vec4(c * 0.25 * uGain, uKeep);
}`;

/** Squash to 1/8 width, keep only hot cores, and take off tall bars so that vertical tubes do not smear into bands. */
export const STREAK_PICK = /* glsl */ `
${HEAD}
uniform sampler2D tSrc;
uniform vec2 uTexel;
uniform vec3 uPick; // start, full, compactness
vec3 row(float y) {
  vec3 c = texture(tSrc, vUv + uTexel * vec2(-3.0, y)).rgb + texture(tSrc, vUv + uTexel * vec2(-1.0, y)).rgb
         + texture(tSrc, vUv + uTexel * vec2(1.0, y)).rgb + texture(tSrc, vUv + uTexel * vec2(3.0, y)).rgb;
  return c * 0.25;
}
void main() {
  vec3 c = row(0.0), n = min(row(3.5), row(-3.5));
  c = max(c - n * uPick.z, 0.0);
  outColor = vec4(c * smoothstep(uPick.x, uPick.y, peak(c) * 3.0), 1.0);
}`;
export const STREAK_BLUR = /* glsl */ `
${HEAD}
uniform sampler2D tSrc;
uniform vec2 uTexel;
uniform float uFall;
void main() {
  vec3 sum = texture(tSrc, vUv).rgb;
  float w = 1.0;
  for (int i = 0; i < 7; i++) {
    float x = float(i) * 2.0 + 1.5, k = exp(-x * uFall) * 2.0;
    sum += (texture(tSrc, vUv + vec2(x * uTexel.x, 0.0)).rgb + texture(tSrc, vUv - vec2(x * uTexel.x, 0.0)).rgb) * k;
    w += 2.0 * k;
  }
  outColor = vec4(sum / w, 1.0);
}`;
