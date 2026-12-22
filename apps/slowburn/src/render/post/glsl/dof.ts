/**
 * Depth of field at half resolution, only while look.dof > 0 (last-knock-out camera, menus).
 *   PREP    8 reads (4 colour, 4 depth): colour weighted by blur so sharp things do not bleed, a = signed blur -1..1.
 *   GATHER  48 taps on a golden-angle disc with a slightly bright rim, squeezed upright like an anamorphic lens.
 *           a = how much of the pixel near-field blur covers.
 *   FILL    5 reads: closes the gaps between taps.
 */
import { DEPTH, HEAD } from './common';
import { SLOW } from './slow';

export const COC = /* glsl */ `
uniform vec4 uCoc; // focus distance, slope, near-field share, amount
float coc(float z) {
  float c = (z - uCoc.x) / max(z, 0.05) * uCoc.y;
  // A little depth around the subject stays sharp.
  c = sign(c) * max(abs(c) - 0.09, 0.0);
  return clamp(c, -uCoc.z, 1.0) * uCoc.w;
}`;

export const DOF_PREP = /* glsl */ `
${HEAD}${DEPTH}${COC}${SLOW}
uniform sampler2D tColor;
uniform sampler2D tDepth;
void main() {
  vec2 px = 1.0 / vec2(textureSize(tColor, 0));
  vec3 sum = vec3(0.0);
  float w = 0.0, near = 0.0, far = 0.0;
  for (int i = 0; i < 4; i++) {
    // Each read averages 2x2 pixels, four of them cover 4x4: a bright dot is wide enough for the disc to catch it.
    vec2 q = vUv + px * vec2(i & 1, i >> 1) * 2.0 - px;
    vec4 s = texture(tColor, q);
    float z = metres(texture(tDepth, q).r), k = coc(z);
    vec3 p = vRay * z, c = sane(s.rgb);
    float slow = slowAt(p);
    if (slow > 0.0) c = slowScene(c, s.a, p, z, slow);
    near = min(near, k); far = max(far, k);
    float g = (abs(k) + 0.02) / (1.0 + 0.2 * peak(c));
    sum += c * g; w += g;
  }
  outColor = vec4(sum / w, -near > far ? near : far);
}`;

export const DOF_GATHER = /* glsl */ `
${HEAD}
uniform sampler2D tSrc;
uniform vec2 uDisc; // disc radius in uv, x already squeezed
uniform float uEdge; // one half-res pixel as a share of the radius
uniform float uRimGlow;
#define TAPS 48
void main() {
  vec4 c0 = texture(tSrc, vUv);
  vec4 back = vec4(c0.rgb, 1.0) * 0.6, front = vec4(0.0);
  float turn = ign(gl_FragCoord.xy) * 6.2831853;
  for (int i = 0; i < TAPS; i++) {
    float r = sqrt((float(i) + 0.5) / float(TAPS)), a = float(i) * 2.39996323 + turn;
    vec4 s = texture(tSrc, vUv + vec2(cos(a), sin(a)) * r * uDisc);
    float glow = 1.0 + uRimGlow * r * r;
    // Behind: a sample reaches here if its own disc is big enough, but never spreads over something sharper in front of it.
    float b = clamp((max(min(c0.a, s.a), 0.0) - r + uEdge) / uEdge, 0.0, 1.0) * glow;
    back += vec4(s.rgb, 1.0) * b;
    // In front: near blur spills over everything.
    float f = clamp((-s.a - r + uEdge) / uEdge, 0.0, 1.0) * step(uEdge * 0.5, -s.a) * glow;
    front += vec4(s.rgb, 1.0) * f;
  }
  back.rgb /= back.a;
  float cover = clamp(front.a * 3.0 / float(TAPS), 0.0, 1.0);
  outColor = vec4(mix(back.rgb, front.rgb / max(front.a, 1e-4), cover), cover);
}`;

export const DOF_FILL = /* glsl */ `
${HEAD}
uniform sampler2D tSrc;
uniform vec2 uTexel;
void main() {
  // Turned square around the middle: as wide as the gap between two taps of the disc.
  vec4 c = texture(tSrc, vUv) * 0.28;
  c += (texture(tSrc, vUv + uTexel * vec2(1.35, 0.55)) + texture(tSrc, vUv + uTexel * vec2(-0.55, 1.35))
      + texture(tSrc, vUv + uTexel * vec2(-1.35, -0.55)) + texture(tSrc, vUv + uTexel * vec2(0.55, -1.35))) * 0.18;
  outColor = c;
}`;
