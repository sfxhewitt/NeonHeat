/**
 * The picture, in one full-resolution pass: HDR scene in, graded display-encoded colour out (RGB10_A2, or straight to
 * the canvas on tier low). Every effect that bends the picture adds to two vectors, `move` (where to look) and `smear`
 * (along what to blur), and one loop reads the scene for all of them.
 *
 * Full-resolution reads: 1 depth + 1 colour where nothing smears (most pixels), up to TAPS colour at the rim, in a
 * shock ring or in camera motion; 1 more in Slowburn for the foe mask. Low-resolution reads: distort 1, bloom 2, streak 1,
 * film table 1 (2 in Slowburn), depth of field 1 (when on).
 */
import { DEPTH, FOG, HEAD } from './common';
import { COC } from './dof';
import { SLOW } from './slow';
import { LUT_MIN, LUT_RANGE } from '../grade';

export interface UberOptions {
  taps: number;
  motion: boolean;
  dof: boolean;
  streak: boolean;
  direct: boolean;
}

export const MAX_SHOCKS = 6;

export const UBER = (o: UberOptions): string => /* glsl */ `
${HEAD}${DEPTH}${COC}${SLOW}${o.direct ? FOG : ''}
#define TAPS ${o.taps}
uniform sampler2D tColor;
uniform sampler2D tDepth;
uniform sampler2D tDistort;
uniform sampler2D tBloom;
uniform sampler2D tTight;
uniform sampler2D tStreak;
uniform sampler2D tDof;
uniform sampler2D tNoise;
uniform mediump sampler3D tFilm;
uniform mediump sampler3D tSlow;
${o.direct ? 'uniform vec3 uFogCol;\nuniform float uMaxFog;' : ''}
uniform vec4 uRes;      // width, height, 1/width, 1/height
uniform vec2 uLut;      // table scale, offset
uniform float uFocal;   // 1 / tan(fov/2)
uniform float uDistort;
uniform mat4 uPrev;     // eye-relative world position to last frame's clip space
uniform vec4 uMotion;   // shutter, longest smear (screen heights), near fade start, end
uniform vec4 uBloom;    // strength, share of the tight level, streak, 0
uniform vec3 uStreakTint;
uniform vec4 uVig;      // amount, start, end, exposure
uniform int uShocks;
uniform vec4 uShock[${MAX_SHOCKS}];  // eye-relative centre, radius now
uniform vec4 uShockK[${MAX_SHOCKS}]; // screen position of the centre, strength, 0
uniform vec4 uShockLook; // most it bends and splits (screen heights, at strength 1), glint, width
uniform vec2 uOriginUv;
uniform float uMost;    // rings on top of each other never bend further than this
uniform vec4 uRing;     // lens ring: radius, bend, colour split, width, all in screen heights
uniform vec4 uFrontLook; // where the front crosses things: bend, line light, glow, wake
uniform vec3 uCrestCol;
uniform vec3 uWakeCol;
uniform vec4 uRim;      // held: start, blur, split, strength
uniform vec4 uBlast;    // exit, outside the middle of the frame only: blur, colour split, where the middle ends; contrast punch
uniform vec4 uHurt;     // damage, damage smear, low health, heartbeat
uniform vec3 uHurtCol;
uniform vec2 uFlash;    // gain, white
uniform vec4 uDead;     // tint, desaturation
uniform vec4 uFrame;    // darken, letterbox, fade, 0

vec3 film(mediump sampler3D t, vec3 c) {
  return texture(t, clamp((log2(max(c, 1e-6)) - ${LUT_MIN.toFixed(1)}) / ${LUT_RANGE.toFixed(1)}, 0.0, 1.0) * uLut.x + uLut.y).rgb;
}

void main() {
  float z = metres(texture(tDepth, vUv).r), len = length(vRay), far = z * len;
  vec3 D = vRay / len;
  vec2 asp = vec2(uRes.x * uRes.w, 1.0); // everything below is in screen heights
  vec2 q = (vUv - 0.5) * asp, fromRunner = (vUv - uOriginUv) * asp;
  float ql = max(length(q), 1e-4), r = ql / length(0.5 * asp);
  float fl = max(length(fromRunner), 1e-4);
  vec2 away = q / ql, burst = fromRunner / fl;
  vec2 move = texture(tDistort, vUv).xy * asp * uDistort, smear = vec2(0.0);
  float prism = 0.0, gain = 1.0; // prism: how far red and blue may part, in screen heights
  vec3 add = vec3(0.0);

#if ${o.motion ? 1 : 0}
  if (uMotion.x > 0.0) {
    vec4 pc = uPrev * vec4(vRay * z, 1.0);
    vec2 v = (vUv - (pc.xy / pc.w * 0.5 + 0.5)) * asp * uMotion.x * smoothstep(uMotion.z, uMotion.w, z);
    smear += v * min(1.0, uMotion.y / max(length(v), 1e-5));
  }
#endif

  vec2 bent = vec2(0.0);
  // Shock rings: the rim of a growing glass sphere in the world, a thin clean line on screen. Nearer walls hide it.
  for (int i = 0; i < uShocks; i++) {
    vec3 c = uShock[i].xyz;
    vec4 k = uShockK[i];
    float tc = dot(c, D);
    if (tc < 0.3) continue;
    float x = (length(D * tc - c) - uShock[i].w) * uFocal * 0.5 / (tc * uShockLook.w);
    if (abs(x) > 2.6) continue;
    float g = exp(-x * x) * k.z * smoothstep(-0.3, 0.2, far - tc);
    vec2 dir = normalize((vUv - k.xy) * asp + 1e-5);
    bent -= dir * (x * g * 2.33 * uShockLook.x);
    smear += dir * (g * uShockLook.y);
    prism = max(prism, g * uShockLook.y);
    gain += g * uShockLook.z;
  }

  // The Slowburn front: a sphere in the world, drawn as a line of light where it crosses things.
  vec3 p = vRay * z;
  float slow = slowAt(vRay * min(z, 55.0));
  if (uFront.y > 0.0) {
    float x = frontX(vRay * min(z, 55.0));
    // The line, a glow around it and a wake behind it. It lights what it crosses but never veils it: shadows stay dark.
    float crest = exp(-x * x * 40.0), glow_ = exp(-x * x * 5.0), wake = smoothstep(0.1, -0.5, x) * exp(min(x, 0.0) * 1.3);
    gain += (crest * 2.0 + glow_ * 0.5) * uFront.y;
    add += (uCrestCol * (crest * uFrontLook.y + glow_ * uFrontLook.z) + uWakeCol * wake * uFrontLook.w) * uFront.y;
    move -= burst * (crest * uFrontLook.x * uFront.y);
  }
  // The lens ring that passes the camera, on entry and on the snap.
  if (uRing.y > 0.0) {
    float s = (fl - uRing.x) / uRing.w, g = exp(-s * s);
    bent -= burst * (s * g * 2.33 * uRing.y);
    smear += burst * (g * uRing.z);
    prism = max(prism, g * uRing.z);
    gain += g * 0.22;
  }
  move += bent * min(1.0, uMost / max(length(bent), 1e-5)) + fromRunner * uSlow.y * exp(-fl * fl * 2.2);

  // Held: the rim of the picture is soft and splits into colour; the middle, where you aim, stays clean.
  float e = smoothstep(uRim.x, 1.05, r) * uRim.w;
  smear += away * (e * e * uRim.y);
  prism = max(prism, 0.76 * e * e * e * uRim.y * uRim.z);
  // Snap: only outside the middle of the frame.
  float outer = smoothstep(uBlast.z, uBlast.z + 0.55, length(vUv * 2.0 - 1.0));
  smear += away * (outer * uBlast.x);
  prism = max(prism, outer * uBlast.y);
  float hurt = uHurt.x * smoothstep(0.42, 1.06, r);
  smear += away * (hurt * uHurt.y);
  prism = max(prism, hurt * uHurt.y * 0.4);

  vec2 uv = vUv + move / asp;
  float long_ = length(smear), px = long_ * uRes.y;
  vec3 c;
  if (px < 0.8) c = texture(tColor, uv).rgb;
  else {
    int n = int(clamp(px * 0.45 + 2.5, 3.0, float(TAPS)));
    vec2 st = smear / asp;
    float jit = ign(gl_FragCoord.xy), split = clamp(prism / (0.76 * long_), 0.0, 1.0);
    vec3 sum = vec3(0.0), ws = vec3(0.0);
    for (int i = 0; i < n; i++) {
      float t = (float(i) + mix(0.5, jit, 0.6)) / float(n);
      // Red bends least, blue most: a small prism. The two end up 0.76 of the smear apart at full split.
      vec3 w = mix(vec3(1.0), clamp(1.6 - abs(t - vec3(0.12, 0.5, 0.88)) * 4.2, 0.02, 1.0), split);
      vec2 at = uv + st * (t - 0.5);
      // Long smears read the half-size picture: already soft, so few taps leave no noise on bright thin tubes.
      sum += w * min(px > 7.0 ? texture(tTight, at).rgb : texture(tColor, at).rgb, 60.0);
      ws += w;
    }
    c = sum / ws;
  }

  c = sane(c);
  if (slow > 0.0) c = slowScene(c, texture(tColor, uv).a, p, z, slow);

#if ${o.dof ? 1 : 0}
  if (uCoc.w > 0.0) {
    vec4 soft = texture(tDof, uv);
    float a = smoothstep(0.06, 0.3, coc(z));
    c = mix(c, soft.rgb, a + soft.a - a * soft.a);
  }
#endif

#if ${o.direct ? 1 : 0}
  float fog = min(1.0 - exp(-airDepth(D.y, min(far, 400.0))), uMaxFog); // no haze passes on this tier
  c = c * (1.0 - fog) + uFogCol * fog;
#endif
  vec3 glow = mix(texture(tBloom, uv).rgb, texture(tTight, uv).rgb, uBloom.y);
  c = mix(c, glow, uBloom.x);
#if ${o.streak ? 1 : 0}
  c += texture(tStreak, uv).rgb * uStreakTint * uBloom.z;
#endif

  c = c * gain + add;
  c *= 1.0 + slow * uSlow.w * exp(-far * 0.05); // afterglow of the front
  // The punch of the snap: contrast around middle grey. Blacks sink, lights jump, nothing is lifted.
  if (uBlast.w > 0.0) c *= clamp(pow(max(luma(c) * uVig.w, 1e-4) / 0.18, uBlast.w), 0.3, 2.0);
  c *= uVig.w * (1.0 - uVig.x * smoothstep(uVig.y, uVig.z, r));

  c = c * uFlash.x + uFlash.y * vec3(1.0, 0.93, 0.84);

  vec3 g = film(tFilm, c);
  if (slow > 0.0) g = mix(g, film(tSlow, c), slow);
  // Hurt, after the film so it is the same red in any grade: light leaking in from the edges. The middle stays readable.
  float y = luma(g), ill = uHurt.z * uHurt.w * smoothstep(0.35, 1.05, r);
  g = mix(g, uHurtCol * (0.15 + 1.15 * y) + g * 0.12, min(hurt, 0.95));
  g = mix(g, uHurtCol * (0.07 + 0.75 * y) + g * 0.1, ill);
  g = mix(g, luma(g) * uDead.rgb, uDead.w) * uFrame.x;
#if ${o.direct ? 1 : 0}
  g *= (1.0 - uFrame.z) * step(abs(vUv.y - 0.5), 0.5 - uFrame.y);
  float n = texture(tNoise, gl_FragCoord.xy / 128.0).r * 2.0 - 1.0;
  g += sign(n) * (1.0 - sqrt(1.0 - abs(n))) / 255.0;
#endif
  outColor = vec4(g, 1.0);
}`;
