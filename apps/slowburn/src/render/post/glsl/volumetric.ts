/**
 * Light in wet air, at a third or quarter of the resolution.
 *   SCATTER  closed-form haze for tubes, points and spots, plus the key light marched through its shadow map.
 *            Reads per low-res pixel: 4 depth, then per step 1 shadow + 1 smoke. Output rgb = light, a = depth in metres.
 *   BLUR     3x3 depth-aware: exactly the footprint over which the march's dither pattern averages out.
 *   COMPOSE  full resolution, 5 reads (1 depth, 4 low-res): depth-aware upsample, fog by formula at full precision,
 *            blended as  scene * transmittance + light.
 */
import { DEPTH, FOG, HEAD } from './common';

export const SCATTER = (o: { shafts: boolean; compare: boolean; steps: number }): string => /* glsl */ `
${HEAD}${DEPTH}${FOG}
#define STEPS ${Math.max(1, o.steps)}
uniform sampler2D tDepth;
uniform vec2 uFull;   // full-resolution size
uniform float uBlock; // full pixels per low-res pixel
uniform float uSoft;
uniform int uCount;
uniform vec4 uLPos[16];
uniform vec4 uLDir[16];
uniform vec4 uLCol[16];

// Light with a soft end at R: (1 - r2/R2)^2 over r2 for points, over r for lines. Integrals along the ray are exact.
float pointLobe(float s, float d2, float iR2) {
  float id = inversesqrt(d2);
  return atan(s * id) * id - s * iR2 * (2.0 - iR2 * (d2 + s * s * 0.33333));
}
float lineLobe(float u, float d2, float iR2) {
  float q = sqrt(d2 + u * u);
  float a = asinh(u * inversesqrt(d2));
  return a - iR2 * (u * q + d2 * a) + iR2 * iR2 * (0.25 * u * q * q * q + 0.375 * d2 * (u * q + d2 * a));
}
// The part of the ray inside a cone (apex at oc from the eye, unit axis V, cosine c of the half angle).
bool cone(vec3 oc, vec3 V, float c, vec3 D, inout float ta, inout float tb) {
  float mv = -dot(oc, V), dv = dot(D, V), md = -dot(oc, D), mm = dot(oc, oc), c2 = c * c;
  float a = dv * dv - c2, b = dv * mv - c2 * md, k = mv * mv - c2 * mm;
  float disc = b * b - a * k;
  if (disc <= 0.0) return false;
  float s = sqrt(disc);
  a = abs(a) < 1e-5 ? 1e-5 : a;
  float t1 = (-b - s) / a, t2 = (-b + s) / a;
  float lo = min(t1, t2), hi = max(t1, t2);
  if (a < 0.0) {
    if (mv + 0.5 * (lo + hi) * dv <= 0.0) return false;
    ta = max(ta, lo); tb = min(tb, hi);
  } else if (dv > 0.0) ta = max(ta, hi);
  else tb = min(tb, lo);
  return tb > ta;
}
float haze(int i, vec3 D, float T, out float at) {
  vec3 oc = uLPos[i].xyz - uCam;
  float R = uLPos[i].w, iR2 = 1.0 / (R * R), soft = uSoft * uSoft;
  float od = dot(oc, D);
  float kind = uLCol[i].w;
  if (kind < 0.5) {
    vec3 H = uLDir[i].xyz;
    float h = max(length(H), 0.02);
    vec3 U = H / h;
    float ud = dot(U, D), ou = dot(oc, U);
    float s2 = max(1.0 - ud * ud, 0.004), s = sqrt(s2);
    float t0 = (od - ou * ud) / s2;
    vec3 w = D * t0 - oc;
    w -= U * dot(w, U);
    float d2 = dot(w, w) + soft;
    if (d2 * iR2 >= 1.0) return 0.0;
    float half_ = sqrt(R * R - d2) / s, seg = h * abs(ud) + R;
    float ta = max(max(0.0, t0 - half_), od - seg), tb = min(min(T, t0 + half_), od + seg);
    if (tb <= ta) return 0.0;
    at = clamp(t0, ta, tb);
    float v = at * ud - ou, q = sqrt(d2 + (at - t0) * (at - t0) * s2);
    float ends = (atan((h - v) / q) + atan((h + v) / q)) * 0.31831; // share of an endless tube this one amounts to
    return 0.25 * ends * (lineLobe((tb - t0) * s, d2, iR2) - lineLobe((ta - t0) * s, d2, iR2)) / s;
  }
  float d2 = max(dot(oc, oc) - od * od, 0.0) + soft;
  if (d2 * iR2 >= 1.0) return 0.0;
  float half_ = sqrt(R * R - d2);
  float ta = max(0.0, od - half_), tb = min(T, od + half_);
  if (tb <= ta) return 0.0;
  float edge = 1.0;
  if (kind > 1.5) {
    vec3 V = uLDir[i].xyz;
    float c = uLDir[i].w;
    if (!cone(oc, V, c, D, ta, tb)) return 0.0;
    vec3 m = normalize(D * (0.5 * (ta + tb)) - oc);
    edge = smoothstep(c, mix(c, 1.0, 0.7), dot(m, V)) * 2.0;
  }
  at = clamp(od, ta, tb);
  return edge * 0.0795775 * (pointLobe(tb - od, d2, iR2) - pointLobe(ta - od, d2, iR2));
}

#if ${o.shafts ? 1 : 0}
uniform highp ${o.compare ? 'sampler2DShadow' : 'sampler2D'} tKey;
uniform highp sampler3D tSmoke;
uniform mat4 uKeyMat;
uniform vec4 uKeyPos; // xyz, range (0 = directional)
uniform vec4 uKeyDir; // unit direction the light travels, cosine of the half angle
uniform vec3 uKeyCol;
uniform vec3 uBoxMin;
uniform vec3 uBoxMax;
uniform vec4 uSmoke;  // drift offset, scale
uniform vec4 uPuff;   // amount of smoke, forward scattering g, extra shadow contrast, metres at which a beam is half saturated
float lit(vec3 s) {
  if (any(greaterThan(abs(s.xy - 0.5), vec2(0.5))) || s.z > 1.0) return 1.0;
  ${o.compare ? 'return texture(tKey, vec3(s.xy, s.z - 0.0006));' : 'return step(s.z - 0.0006, texture(tKey, s.xy).r);'}
}
vec3 shafts(vec3 D, float T) {
  float ta = 0.0, tb = min(T, 48.0);
  bool spot = uKeyPos.w > 0.0;
  vec3 oc = uKeyPos.xyz - uCam;
  if (spot) {
    float od = dot(oc, D), d2 = dot(oc, oc) - od * od, R2 = uKeyPos.w * uKeyPos.w;
    if (d2 >= R2) return vec3(0.0);
    ta = max(ta, od - sqrt(R2 - d2)); tb = min(tb, od + sqrt(R2 - d2));
    if (tb <= ta || !cone(oc, uKeyDir.xyz, uKeyDir.w, D, ta, tb)) return vec3(0.0);
  } else {
    // Sunlight, moonlight, lightning: only the air inside the level, so the few steps are spent where shadows are.
    vec3 inv = 1.0 / (D + vec3(1e-5)), a = (uBoxMin - uCam) * inv, b = (uBoxMax - uCam) * inv, lo = min(a, b), hi = max(a, b);
    ta = max(ta, max(lo.x, max(lo.y, lo.z))); tb = min(tb, min(hi.x, min(hi.y, hi.z)));
    if (tb <= ta) return vec3(0.0);
  }
  float dt = (tb - ta) / float(STEPS);
  float t = ta + dt * ign(gl_FragCoord.xy);
  vec3 p = uCam + D * t, st = D * dt;
  vec4 q = uKeyMat * vec4(p, 1.0), dq = uKeyMat * vec4(st, 0.0);
  float sum = 0.0, all_ = 0.0;
  for (int i = 0; i < STEPS; i++) {
    float a = 1.0;
    if (spot) {
      vec3 l = p - uKeyPos.xyz;
      float r2 = dot(l, l), x = r2 / (uKeyPos.w * uKeyPos.w);
      a = (1.0 - x) * (1.0 - x) / max(r2, 0.2) * smoothstep(uKeyDir.w, mix(uKeyDir.w, 1.0, 0.35), dot(l, uKeyDir.xyz) * inversesqrt(r2));
    }
    float m = texture(tSmoke, p * uSmoke.w + uSmoke.xyz).r * 2.0;
    a *= airAt(p.y) * mix(1.0, m * m, uPuff.x);
    all_ += a;
    sum += a * lit(q.xyz / q.w);
    p += st; q += dq;
  }
  // A body only blocks a small part of a wide beam; the eye wants to see it cut. Shadowed share, exaggerated.
  sum *= pow(sum / max(all_, 1e-7), uPuff.z);
  // Long lit rays would add up to a grey veil. Let the path saturate: beams stay beams.
  sum /= 1.0 + (tb - ta) / uPuff.w;
  // Henyey-Greenstein: beams that come towards the lens are brighter.
  vec3 ld = spot ? normalize(D * (0.5 * (ta + tb)) - oc) : uKeyDir.xyz;
  float g = uPuff.y, c = 1.0 + g * g + 2.0 * g * dot(D, ld);
  float phase = 0.0795775 * (1.0 - g * g) / (c * sqrt(c));
  return uKeyCol * (sum * dt * phase * exp(-airDepth(D.y, 0.5 * (ta + tb))));
}
#endif

void main() {
  // One real depth per block: nearest and farthest in a checkerboard, so both sides of every edge survive for the upsample.
  ivec2 lim = ivec2(uFull) - 1, b = ivec2(gl_FragCoord.xy * uBlock), h = ivec2(uBlock * 0.25);
  float d0 = texelFetch(tDepth, clamp(b + ivec2(-h.x, -h.y), ivec2(0), lim), 0).r;
  float d1 = texelFetch(tDepth, clamp(b + ivec2(h.x, -h.y), ivec2(0), lim), 0).r;
  float d2 = texelFetch(tDepth, clamp(b + ivec2(-h.x, h.y), ivec2(0), lim), 0).r;
  float d3 = texelFetch(tDepth, clamp(b + ivec2(h.x, h.y), ivec2(0), lim), 0).r;
  ivec2 g = ivec2(gl_FragCoord.xy);
  float d = ((g.x + g.y) & 1) == 0 ? min(min(d0, d1), min(d2, d3)) : max(max(d0, d1), max(d2, d3));
  float z = metres(d), len = length(vRay), T = min(z * len, 120.0);
  vec3 D = vRay / len, sum = vec3(0.0);
  for (int i = 0; i < uCount; i++) {
    float at = 0.0, k = haze(i, D, T, at);
    if (k > 0.0) sum += uLCol[i].rgb * (k * airAt(uCam.y + D.y * at) * exp(-airDepth(D.y, at)));
  }
#if ${o.shafts ? 1 : 0}
  sum += shafts(D, T);
#endif
  outColor = vec4(sum * uFog.w, min(z, 6.0e4));
}`;

export const BLUR = /* glsl */ `
${HEAD}
uniform sampler2D tVol;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), m = textureSize(tVol, 0) - 1;
  vec4 c = texelFetch(tVol, p, 0);
  vec3 sum = c.rgb;
  float w = 1.0, tol = 1.0 / (0.12 * c.a + 0.05);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    if (x == 0 && y == 0) continue;
    vec4 s = texelFetch(tVol, clamp(p + ivec2(x, y), ivec2(0), m), 0);
    float k = max(0.0, 1.0 - abs(s.a - c.a) * tol);
    sum += s.rgb * k; w += k;
  }
  outColor = vec4(sum / w, c.a);
}`;

export const COMPOSE = /* glsl */ `
${HEAD}${DEPTH}${FOG}
uniform sampler2D tDepth;
uniform sampler2D tVol;
uniform vec3 uFogCol;
uniform float uMaxFog;
void main() {
  float z = metres(texelFetch(tDepth, ivec2(gl_FragCoord.xy), 0).r);
  vec2 size = vec2(textureSize(tVol, 0)), p = vUv * size - 0.5, f = fract(p);
  ivec2 i = ivec2(floor(p)), m = ivec2(size) - 1;
  vec4 a = texelFetch(tVol, clamp(i, ivec2(0), m), 0), b = texelFetch(tVol, clamp(i + ivec2(1, 0), ivec2(0), m), 0);
  vec4 c = texelFetch(tVol, clamp(i + ivec2(0, 1), ivec2(0), m), 0), d = texelFetch(tVol, clamp(i + ivec2(1, 1), ivec2(0), m), 0);
  vec4 w = vec4((1.0 - f.x) * (1.0 - f.y), f.x * (1.0 - f.y), (1.0 - f.x) * f.y, f.x * f.y);
  w *= 1.0 / (0.02 + abs(vec4(a.a, b.a, c.a, d.a) - min(z, 6.0e4)) / z);
  vec3 light = (a.rgb * w.x + b.rgb * w.y + c.rgb * w.z + d.rgb * w.w) / (w.x + w.y + w.z + w.w);
  float len = length(vRay);
  float fog = min(1.0 - exp(-airDepth(vRay.y / len, min(z * len, 400.0))), uMaxFog);
  outColor = vec4(light + uFogCol * fog, 1.0 - fog);
}`;
