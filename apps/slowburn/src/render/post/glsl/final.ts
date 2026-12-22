/**
 * Last pass, canvas resolution: edge anti-aliasing on the finished picture (multisampling cannot smooth a tube twenty
 * times brighter than what is behind it), a touch of sharpening elsewhere, grain, bars, fade, dither.
 * Reads: 5 where there is no edge, about 14 to 18 on edges (5 to 8 % of pixels), plus 2 of a small noise texture.
 */
import { HEAD } from './common';

export const FINAL = /* glsl */ `
${HEAD}
uniform sampler2D tSrc;
uniform sampler2D tNoise;
uniform vec4 uRes;   // source size, 1/size
uniform vec4 uGrain; // amount, noise repeats per canvas pixel, shadow share, sharpening
uniform vec2 uGrainAt;
uniform vec2 uBars;  // bar height, brightness left after the fade
float lum(vec3 c) { return dot(c, vec3(0.299, 0.587, 0.114)); }
float at(vec2 p) { return lum(texture(tSrc, p).rgb); }

vec3 smoothEdges(vec2 uv) {
  vec2 t = uRes.zw;
  vec3 c = texture(tSrc, uv).rgb;
  vec3 cn = texture(tSrc, uv + vec2(0.0, t.y)).rgb, cs = texture(tSrc, uv - vec2(0.0, t.y)).rgb;
  vec3 ce = texture(tSrc, uv + vec2(t.x, 0.0)).rgb, cw = texture(tSrc, uv - vec2(t.x, 0.0)).rgb;
  float m = lum(c), n = lum(cn), s = lum(cs), e = lum(ce), w = lum(cw);
  float hi = max(m, max(max(n, s), max(e, w))), lo = min(m, min(min(n, s), min(e, w)));
  float range = hi - lo;
  if (range < max(0.035, hi * 0.13)) {
    vec3 k = c + (c * 4.0 - cn - cs - ce - cw) * uGrain.w;
    return clamp(k, min(c, min(min(cn, cs), min(ce, cw))) - 0.01, max(c, max(max(cn, cs), max(ce, cw))) + 0.01);
  }
  float ne = at(uv + t), sw = at(uv - t), nw = at(uv + vec2(-t.x, t.y)), se = at(uv + vec2(t.x, -t.y));
  float flat_ = abs(nw + sw - 2.0 * w) + 2.0 * abs(n + s - 2.0 * m) + abs(ne + se - 2.0 * e);
  float tall = abs(nw + ne - 2.0 * n) + 2.0 * abs(w + e - 2.0 * m) + abs(sw + se - 2.0 * s);
  bool level = flat_ >= tall; // the edge runs left to right
  float a = level ? s : w, b = level ? n : e;
  float ga = abs(a - m), gb = abs(b - m), across = level ? t.y : t.x;
  float mean = 0.5 * (b + m);
  if (ga >= gb) { across = -across; mean = 0.5 * (a + m); }
  float need = 0.25 * max(ga, gb);
  // Walk along the edge both ways until it ends; the nearer end says how far the true edge is from this pixel's middle.
  vec2 on = uv + (level ? vec2(0.0, across * 0.5) : vec2(across * 0.5, 0.0)), st = level ? vec2(t.x, 0.0) : vec2(0.0, t.y);
  vec2 p1 = on - st, p2 = on + st;
  float e1 = at(p1) - mean, e2 = at(p2) - mean, hop = 1.5;
  bool d1 = abs(e1) >= need, d2 = abs(e2) >= need;
  for (int i = 0; i < 5 && !(d1 && d2); i++) {
    if (!d1) { p1 -= st * hop; e1 = at(p1) - mean; d1 = abs(e1) >= need; }
    if (!d2) { p2 += st * hop; e2 = at(p2) - mean; d2 = abs(e2) >= need; }
    hop = i < 2 ? 2.0 : 4.0;
  }
  float l1 = level ? uv.x - p1.x : uv.y - p1.y, l2 = level ? p2.x - uv.x : p2.y - uv.y;
  bool below = m - mean < 0.0;
  float o = ((l1 < l2 ? e1 : e2) < 0.0) != below ? 0.5 - min(l1, l2) / (l1 + l2) : 0.0;
  float sub = clamp(abs((2.0 * (n + s + e + w) + ne + nw + se + sw) / 12.0 - m) / range, 0.0, 1.0);
  sub = sub * sub * (3.0 - 2.0 * sub);
  o = max(o, sub * sub * 0.6);
  return texture(tSrc, uv + (level ? vec2(0.0, o * across) : vec2(o * across, 0.0))).rgb;
}

void main() {
  float bar = abs(vUv.y - 0.5) - (0.5 - uBars.x);
  if (bar > 0.0) { outColor = vec4(0.0, 0.0, 0.0, 1.0); return; }
  vec3 c = smoothEdges(vUv);
  float y = lum(c);
  // Silver grain: strongest in the lower mid-tones, gone in burnt-out light, a trace of colour.
  float n = texture(tNoise, gl_FragCoord.xy * uGrain.y + uGrainAt).g - 0.5;
  float k = mix(uGrain.z, 1.0, smoothstep(0.0, 0.3, y)) * (1.0 - 0.85 * smoothstep(0.3, 0.85, y)) * uGrain.x;
  float d = texture(tNoise, gl_FragCoord.xy / 128.0).r * 2.0 - 1.0;
  c += (n + (d * 0.12) * vec3(1.0, -0.6, 0.8)) * k * 2.0;
  c *= uBars.y;
  // Triangular dither, one display step: no banding in fog and dark gradients.
  outColor = vec4(c + sign(d) * (1.0 - sqrt(1.0 - abs(d))) / 255.0, 1.0);
}`;
