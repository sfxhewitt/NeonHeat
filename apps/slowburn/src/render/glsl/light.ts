/**
 * The light loop every lit surface shares: the shadowed key light, pooled point lights, prefiltered reflection maps
 * and the glint of the baked light. Units: a light term E is "white wall brightness", so lit diffuse = albedo * E.
 */
export const LIGHT_UNIFORMS = /* glsl */ `
uniform sampler2D tShadow;
uniform mat4 uKeyMatrix;     /* world -> shadow uv and depth */
uniform vec4 uKeyPos;        /* xyz, 1 = spot, 0 = directional, -1 = no key light */
uniform vec4 uKeyDir;        /* xyz = where it shines, w = cos of the outer cone */
uniform vec4 uKeyColor;      /* rgb * intensity, w = cos of the inner cone */
uniform vec4 uKeyParams;     /* near, far, penumbra scale, texel */
uniform vec4 uDlPos[DYN_LIGHTS];   /* xyz, 1 / range^2 */
uniform vec4 uDlColor[DYN_LIGHTS]; /* rgb * intensity, source radius^2 */
uniform int uDlCount;
uniform sampler2DArray tEnv; /* octahedral reflection maps: layer 2i steady light, 2i+1 the three light groups */
uniform vec4 uEnvPos[ENV_MAX];     /* xyz, blend distance */
uniform vec4 uEnvMin[ENV_MAX];     /* xyz, mean light level where it was captured */
uniform vec4 uEnvMax[ENV_MAX];     /* xyz, mean group light level */
uniform int uEnvCount;
`;

export const LIGHT_FUNCTIONS = /* glsl */ `
struct Shade {
  vec3 p; vec3 v; vec3 n; vec3 ng;
  float nov;
  float rough; /* perceptual */
  float a2;    /* roughness^4 after anti-aliasing */
  vec3 f0;
};

float keyLinear(float z) {
  return uKeyPos.w > 0.5 ? uKeyParams.x * uKeyParams.y / (uKeyParams.y - z * (uKeyParams.y - uKeyParams.x)) : mix(uKeyParams.x, uKeyParams.y, z);
}
/* Contact-hardening soft shadow: look for what is in the way, then blur by how far away it is. */
float keyShadow(vec3 p, vec3 ng, vec3 l, vec2 pix) {
  float slope = 1.0 - saturate(dot(ng, l));
  vec4 c = uKeyMatrix * vec4(p + ng * (0.012 + 0.05 * slope), 1.0);
  vec3 u = c.xyz / c.w;
  if (u.z >= 1.0 || u.x <= 0.0 || u.y <= 0.0 || u.x >= 1.0 || u.y >= 1.0) return 1.0;
  float z = keyLinear(u.z);
  float bias = 0.014 + 0.03 * slope;
#if SHADOW_TAPS > 4
  float turn = ign(pix) * 6.2831853;
  vec2 r0 = vec2(cos(turn), sin(turn));
  float search = max(uKeyParams.z * (uKeyPos.w > 0.5 ? 1.0 / z : 1.0), uKeyParams.w * 2.0);
  float zb = 0.0, nb = 0.0;
  for (int i = 0; i < SHADOW_SEARCH; i++) {
    float f = float(i) + 0.5;
    float r = sqrt(f / float(SHADOW_SEARCH)), t = f * 2.3999632;
    vec2 o = vec2(cos(t), sin(t)) * r;
    o = vec2(o.x * r0.x - o.y * r0.y, o.x * r0.y + o.y * r0.x);
    float d = keyLinear(textureLod(tShadow, u.xy + o * search, 0.0).r);
    if (d < z - bias) { zb += d; nb += 1.0; }
  }
  if (nb < 0.5) return 1.0;
  zb /= nb;
  float w = search * clamp((z - zb) / (uKeyPos.w > 0.5 ? zb : 6.0), 0.0, 1.0);
  w = clamp(w, uKeyParams.w * 1.1, search);
  float lit = 0.0;
  for (int i = 0; i < SHADOW_TAPS; i++) {
    float f = float(i) + 0.5;
    float r = sqrt(f / float(SHADOW_TAPS)), t = f * 2.3999632;
    vec2 o = vec2(cos(t), sin(t)) * r;
    o = vec2(o.x * r0.x - o.y * r0.y, o.x * r0.y + o.y * r0.x);
    float d = keyLinear(textureLod(tShadow, u.xy + o * w, 0.0).r);
    lit += saturate((d - z + bias) * 60.0 + 1.0);
  }
  return lit / float(SHADOW_TAPS);
#else
  float lit = 0.0;
  for (int i = 0; i < 4; i++) {
    vec2 o = vec2(i < 2 ? -0.7 : 0.7, (i & 1) == 0 ? -0.7 : 0.7) * uKeyParams.w;
    lit += step(z - bias, keyLinear(textureLod(tShadow, u.xy + o, 0.0).r));
  }
  return lit * 0.25;
#endif
}
/* Unshadowed key light at p: how much light, and from where. */
vec3 keyLight(vec3 p, out vec3 l) {
  l = -uKeyDir.xyz;
  if (uKeyPos.w < -0.5) return vec3(0.0);
  if (uKeyPos.w < 0.5) return uKeyColor.rgb;
  vec3 d = uKeyPos.xyz - p;
  float r2 = max(dot(d, d), 0.01);
  l = d * inversesqrt(r2);
  float cone = smoothstep(uKeyDir.w, uKeyColor.w, dot(-l, uKeyDir.xyz));
  float win = saturate(1.0 - sq(r2 / sq(uKeyParams.y)));
  return uKeyColor.rgb * (cone * win * win / r2);
}

/* On bodies a light may be only so strong: past that it would wipe out the shading that shows their shape. */
vec3 tame(vec3 e) {
#ifdef TAME
  float m = max(e.r, max(e.g, e.b));
  if (m > 0.75) e *= (0.75 + 0.75 * (1.0 - exp((0.75 - m) / 0.75))) / m;
#endif
  return e;
}

/* One light on one surface. wrap softens the terminator (cloth, skin). */
void lightOne(Shade s, vec3 l, vec3 e, float wrap, inout vec3 diff, inout vec3 spec) {
  float d = dot(s.n, l);
  diff += e * saturate((d + wrap) / (1.0 + wrap));
  if (d <= 0.0) return;
  vec3 h = normalize(l + s.v);
  float noh = saturate(dot(s.n, h)), voh = saturate(dot(s.v, h));
  float a2 = max(s.a2, 0.00012);
  spec += e * (d * PI * min(dGGX(a2, noh), 400.0) * vSmith(sqrt(a2), s.nov, d)) * fSchlick(s.f0, voh);
}
void lightDynamic(Shade s, float wrap, inout vec3 diff, inout vec3 spec) {
  for (int i = 0; i < DYN_LIGHTS; i++) {
    if (i >= uDlCount) break;
    vec3 d = uDlPos[i].xyz - s.p;
    float r2 = dot(d, d);
    float win = saturate(1.0 - sq(r2 * uDlPos[i].w));
    if (win <= 0.0) continue;
    lightOne(s, d * inversesqrt(r2 + 1e-5), tame(uDlColor[i].rgb * (win * win / (r2 + uDlColor[i].w))), wrap, diff, spec);
  }
}

/* ---- prefiltered reflections ---- */
vec3 envFetch(float layer, vec2 e, float lod) {
  float l0 = floor(lod), l1 = min(l0 + 1.0, ENV_LEVELS - 1.0);
  /* every level keeps a one-texel folded gutter so filtering never sees the seam */
  vec3 a = textureLod(tEnv, vec3(e * (0.5 - exp2(l0) / ENV_SIZE) + 0.5, layer), l0).rgb;
  vec3 b = textureLod(tEnv, vec3(e * (0.5 - exp2(l1) / ENV_SIZE) + 0.5, layer), l1).rgb;
  return mix(a, b, lod - l0);
}
/* Reflection from the room's captured maps, corrected for where in the room we are. ref: mean light there. */
vec3 envLight(vec3 p, vec3 r, float rough, out float ref) {
  float lod = saturate(rough) * (ENV_LEVELS - 1.0);
  float left = 1.0;
  vec3 acc = vec3(0.0);
  ref = 0.0;
  r += vec3(1e-5);
  float gl = lum(uGroupColors[0] + uGroupColors[1] + uGroupColors[2]) * 0.333;
  for (int i = 0; i < ENV_MAX; i++) {
    if (i >= uEnvCount) break;
    vec3 lo = uEnvMin[i].xyz, hi = uEnvMax[i].xyz;
    float inside = min(min3(p - lo), min3(hi - p));
    float w = (i == uEnvCount - 1 ? 1.0 : saturate(inside / uEnvPos[i].w)) * left;
    if (w < 0.01) continue;
    vec3 q = clamp(p, lo + 0.05, hi - 0.05);
    vec3 m = max((hi - q) / r, (lo - q) / r);
    vec3 d = q + r * min3(m) - uEnvPos[i].xyz;
    /* rough reflections come from everywhere: less parallax */
    vec2 e = octEncode(normalize(mix(d, r * length(d), rough * rough)));
    vec3 c = envFetch(float(i * 2), e, lod);
#ifdef ENV_GROUPS
    vec3 g = envFetch(float(i * 2 + 1), e, lod);
    c += g.r * uGroupColors[0] + g.g * uGroupColors[1] + g.b * uGroupColors[2];
#endif
    acc += c * w;
    ref += (uEnvMin[i].w + uEnvMax[i].w * gl) * w;
    left -= w;
    if (left < 0.01) break;
  }
  return acc;
}

/* The highlight of one neon lamp: its nearest point as the surface mirrors it, as bright as the baked light says it is here.
   a: centre, light group (-1 steady, -2 none). h: half length of the tube, share of the local light. */
void lampGlint(Shade s, Probe b, vec4 a, vec4 h, inout vec3 spec) {
  if (a.w < -1.5) return;
  vec3 c = a.xyz - s.p, r = reflect(-s.v, s.n);
  float rr = dot(r, h.xyz), t = (dot(r, c) * rr - dot(c, h.xyz)) / max(dot(h.xyz, h.xyz) - rr * rr, 1e-4);
  vec3 l = normalize(c + h.xyz * clamp(t, -1.0, 1.0));
  vec3 e = max(vec3(b.r.x, b.g.x, b.b.x), vec3(0.0));
  if (a.w > -0.5) { int g = int(a.w + 0.5); e = b.grp[g] * uGroupColors[g]; }
  vec3 none = vec3(0.0);
  lightOne(s, l, e * h.w * 3.2, 0.0, none, spec);
}

/* The baked light as one soft light: gives rough materials a sheen and lets normal maps catch the neon. */
vec3 bakedGlint(Shade s, Probe b, float level) {
  vec3 g = vec3(dot(vec3(b.r.y, b.g.y, b.b.y), vec3(0.2126, 0.7152, 0.0722)),
                dot(vec3(b.r.z, b.g.z, b.b.z), vec3(0.2126, 0.7152, 0.0722)),
                dot(vec3(b.r.w, b.g.w, b.b.w), vec3(0.2126, 0.7152, 0.0722)));
  float len = length(g);
  if (len < 1e-5) return vec3(0.0);
  vec3 l = g / len;
  float dir = saturate(len / max(2.0 * lum(vec3(b.r.x, b.g.x, b.b.x)), 1e-4)); /* 1 = a single lamp, 0 = fog */
  vec3 e = max(vec3(dot(b.r.yzw, l), dot(b.g.yzw, l), dot(b.b.yzw, l)), vec3(0.0)) * 2.0 * level;
  Shade t = s;
  float a = mix(1.0, sqrt(s.a2), sqrt(dir) * 0.85);
  t.a2 = a * a;
  vec3 dummy = vec3(0.0), spec = vec3(0.0);
  lightOne(t, l, e, 0.0, dummy, spec);
  return spec * dir;
}
`;
