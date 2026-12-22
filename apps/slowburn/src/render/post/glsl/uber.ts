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
uniform vec4 uShockK[${MAX_SHOCKS}]; // screen position of the centre, strength, width
uniform vec3 uShockLook; // bend, split, crest
uniform vec2 uOriginUv;
uniform vec4 uFrontLook; // bend, split, crest light, screen ring radius
uniform vec3 uCrestCol;
uniform vec3 uWakeCol;
uniform vec4 uRim;      // start, blur, split, held
uniform vec4 uHurt;     // damage, damage smear, low health, heartbeat
uniform vec3 uHurtCol;
uniform vec4 uFlash;    // gain, white, snap split, 0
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
  float split = 0.0, gain = 1.0;
  vec3 add = vec3(0.0);

#if ${o.motion ? 1 : 0}
  if (uMotion.x > 0.0) {
    vec4 pc = uPrev * vec4(vRay * z, 1.0);
    vec2 v = (vUv - (pc.xy / pc.w * 0.5 + 0.5)) * asp * uMotion.x * smoothstep(uMotion.z, uMotion.w, z);
    smear += v * min(1.0, uMotion.y / max(length(v), 1e-5));
  }
#endif

  // Shock rings: the rim of a growing glass sphere in the world. Nearer walls hide it.
  for (int i = 0; i < uShocks; i++) {
    vec3 c = uShock[i].xyz;
    vec4 k = uShockK[i];
    float tc = dot(c, D), x = (length(D * tc - c) - uShock[i].w) / k.w;
    if (tc < 0.3 || abs(x) > 2.6) continue;
    float g = exp(-x * x) * k.z * smoothstep(-0.3, 0.2, far - tc);
    vec2 dir = normalize((vUv - k.xy) * asp + 1e-5);
    float w = min(k.w * uFocal * 0.5 / tc, 0.12);
    move -= dir * (x * g * w * uShockLook.x * 2.3);
    smear += dir * (g * w * uShockLook.y);
    split = max(split, g);
    gain += g * uShockLook.z * 6.0;
    add += g * uShockLook.z * vec3(0.55, 0.8, 1.0) * 0.4;
  }

  // The Slowburn front: a sphere in the world, drawn where it crosses things, and a lens ring that passes the camera.
  vec3 p = vRay * z;
  float slow = slowAt(vRay * min(z, 55.0));
  if (uFront.y > 0.0) {
    float x = frontX(vRay * min(z, 55.0));
    // A hard bright line, a cyan glow around it and a magenta wake behind it; it lights what it crosses.
    float crest = exp(-x * x * 26.0), glow_ = exp(-x * x * 4.5), wake = smoothstep(0.1, -0.5, x) * exp(min(x, 0.0) * 1.1);
    gain += (crest * 7.0 + glow_ * 1.6 + wake * 1.0) * uFront.y * uFrontLook.z;
    add += (uCrestCol * (crest * 0.5 + glow_ * 0.11) + uWakeCol * wake * 0.12) * uFront.y * uFrontLook.z;
    move -= burst * (crest * uFrontLook.x * uFront.y);
    smear += burst * (crest * uFrontLook.y * uFront.y);
    float s = (fl - uFrontLook.w) / 0.075, ring = exp(-s * s) * uFront.y;
    move -= burst * (s * ring * uFrontLook.x * 1.6);
    smear += burst * (ring * uFrontLook.y * 1.4);
    split = max(split, max(ring, crest * uFront.y));
    gain += ring * 0.35;
  }
  move += fromRunner * uSlow.y * exp(-fl * fl * 2.2);

  // Held: the rim of the picture is soft and splits into colour; the middle, where you aim, stays clean.
  float e = smoothstep(uRim.x, 1.05, r) * uRim.w;
  smear += away * (e * e * uRim.y);
  split = max(split, e * uRim.z);
  // Snap: everything is thrown outwards from the Runner.
  smear += fromRunner * uSlow.z;
  split = max(split, uFlash.z);
  float hurt = uHurt.x * smoothstep(0.42, 1.06, r);
  smear += away * (hurt * uHurt.y);
  split = max(split, hurt * step(1e-4, uHurt.y));

  vec2 uv = vUv + move / asp;
  float px = length(smear) * uRes.y;
  vec3 c;
  if (px < 0.8) c = texture(tColor, uv).rgb;
  else {
    int n = int(clamp(px * 0.45 + 2.5, 3.0, float(TAPS)));
    vec2 st = smear / asp;
    float jit = ign(gl_FragCoord.xy);
    vec3 sum = vec3(0.0), ws = vec3(0.0);
    split = min(split, 1.0);
    for (int i = 0; i < n; i++) {
      float t = (float(i) + mix(0.5, jit, 0.6)) / float(n);
      // Red bends least, blue most: a small prism.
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
