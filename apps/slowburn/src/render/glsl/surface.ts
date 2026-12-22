/** What a wall or a floor is made of: layered material arrays, tile breaking, grime, and what the rain does to it. */
export const SURFACE_UNIFORMS = /* glsl */ `
uniform mediump sampler2DArray tAlbedo;
uniform mediump sampler2DArray tNrm;
uniform sampler2D tNoise;     /* tiling: r broad clouds, g mid blotches, b fine grain, a streaks */
uniform sampler2D tRipple;    /* rain rings this frame: xy normal */
uniform vec4 uWet;            /* scale of the authored wetness, puddle level, ripple strength, rain on loose things */
uniform vec4 uGrime;          /* macro variation, streaks, noise scale, height of the dirty foot of a wall */
`;

export const SURFACE_FUNCTIONS = /* glsl */ `
struct Mat { vec3 albedo; vec3 tn; float rough; };
/* n: normal xy and roughness, wherever they are stored */
void layerFetch(float slot, vec2 uv, vec2 dx, vec2 dy, out vec3 a, out vec3 n) {
#ifdef PACKED
  vec4 p = textureGrad(tAlbedo, vec3(uv, slot), dx, dy);
  a = p.rgb;
  n = vec3(textureGrad(tNrm, vec3(uv, slot), dx, dy).PACKED, p.a);
#elif defined(LEAN)
  a = texture(tAlbedo, vec3(uv, slot)).rgb;
  n = texture(tNrm, vec3(uv, slot)).rgb;
#else
  a = textureGrad(tAlbedo, vec3(uv, slot), dx, dy).rgb;
  n = textureGrad(tNrm, vec3(uv, slot), dx, dy).rgb;
#endif
}

/* One material layer. Loose materials are laid twice with random offsets, cross-faded by a slow noise, so no repeat
   shows; offsets only (never a rotation) keep the normal map true. Laid materials (bricks, slabs) keep their bond. */
Mat matFetch(float slot, vec2 uv, float loose) {
  Mat m;
  vec2 dx = dFdx(uv), dy = dFdy(uv);
  vec3 a, n;
#ifdef TILE_BREAK
  if (loose > 0.5) {
    float k = texture(tNoise, uv * 0.047).r * 9.0;
    float i = floor(k), f = k - i;
    vec2 o1 = hash21(i + 3.0), o2 = hash21(i + 4.0);
    vec3 a1, a2, n1, n2;
    layerFetch(slot, uv + o1, dx, dy, a1, n1);
    layerFetch(slot, uv + o2, dx, dy, a2, n2);
    float w = smoothstep(0.25, 0.75, f - 0.35 * (lum(a1) - lum(a2)));
    a = mix(a1, a2, w);
    n = mix(n1, n2, w);
  } else
#endif
  layerFetch(slot, uv, dx, dy, a, n);
  m.albedo = a;
  m.tn = vec3(n.xy * 2.0 - 1.0, 0.0);
  m.rough = n.z;
  return m;
}

/* Slow variation over metres: soot, damp and rain streaks. The thing that makes a big wall look built, not tiled. */
void weather(vec3 p, vec3 ng, float metal, inout Mat m) {
  bool flat_ = abs(ng.y) > 0.6;
  vec2 q = flat_ ? p.xz : vec2(p.x * abs(ng.z) + p.z * abs(ng.x), p.y);
  vec4 broad = texture(tNoise, q * uGrime.z);
#ifdef LEAN
  vec4 mid = broad.gbra;
#else
  vec4 mid = texture(tNoise, q.yx * uGrime.z * 4.3 + 0.37);
#endif
  float v = broad.r * 0.65 + mid.g * 0.35;
  float dark = uGrime.x * (v - 0.5) * 2.0;
  if (!flat_) {
    /* runs of dirty water: only here and there, fading downwards */
    float foot = saturate(1.0 - p.y / uGrime.w) * 0.5;
    dark -= foot * uGrime.x * (0.4 + mid.g);
#ifndef LEAN
    float s = texture(tNoise, vec2(q.x * 0.083, q.y * 0.013)).a * 0.6 + texture(tNoise, vec2(q.x * 0.21, q.y * 0.027 + 0.4)).a * 0.4;
    dark -= uGrime.y * smoothstep(0.58, 0.95, s) * smoothstep(0.40, 0.80, broad.g);
#endif
  }
  m.albedo *= clamp(1.0 + dark * (1.0 - 0.5 * metal), 0.35, 1.5);
  m.rough = clamp(m.rough + (mid.r - 0.5) * 0.22 - dark * 0.12, 0.03, 1.0);
}

struct Wet { float damp; float film; float puddle; };
/* Water lies in the low places of flat ground and leaves a dark, glossy film on the rest. film: smooth enough to mirror;
   puddle: deep enough to hide the grain. The film reaches further than the puddle, so there is no hard shore line. */
Wet wetness(vec3 p, vec3 ng, float authored, float response, float cavity) {
  Wet w;
  float up = smoothstep(0.80, 0.97, ng.y);
#ifdef LIGHTMAP
  float a = saturate(authored * uWet.x) * response;
#else
  float a = saturate(authored * uWet.x + uWet.w * (0.35 + 0.65 * up)) * response; /* loose things get rained on too */
#endif
#ifdef LEAN
  if (a < 0.02) { w.damp = a; w.film = w.puddle = 0.0; return w; }
#endif
  float n = texture(tNoise, p.xz * 0.061).r * 0.62 + texture(tNoise, p.zx * 0.21 + 0.13).g * 0.38;
  float d = n + cavity * 0.22 - (1.0 - a * uWet.y);
  float on = up * step(0.02, a);
  w.puddle = on * smoothstep(-0.01, 0.13, d);
  w.film = on * smoothstep(-0.16, 0.06, d);
  w.damp = a * mix(0.75 + 0.25 * n, 1.0, w.film);
  return w;
}
vec3 ripples(vec3 p) {
  vec2 a = texture(tRipple, p.xz * 0.93).xy;
  vec2 b = texture(tRipple, p.zx * 0.61 + 0.4).yx;
  return vec3(a.x + b.x, 0.0, a.y + b.y);
}
`;

/**
 * Soft contact shadows of everything that moves. tGround is a map seen from above: how much of each texel is covered, how
 * low the thing over it reaches (mean and mean square) and how high, with mip levels. A short cone from the surface along
 * its normal reads ever blurrier levels: tight and dark under a shoe, wide and faint under a body flying overhead. The
 * mean square tells feet from the chest above them after blurring. Works for walls, stairs and counters too.
 */
export const GROUND = /* glsl */ `
uniform sampler2D tGround;  /* coverage, * lowest, * lowest squared, * highest */
uniform vec4 uGround;       /* min x, min z, 1 / size, texels per metre */
uniform vec2 uGroundY;      /* reference height, strength */
float groundOcclusion(vec3 p, vec3 n) {
  vec2 c = (p.xz - uGround.xy) * uGround.z;
  vec2 e = min(c, 1.0 - c);
  float fade = saturate(min(e.x, e.y) * 12.0) * uGroundY.y;
  if (fade <= 0.0) return 1.0;
  float open = 1.0;
  float t = 0.05;
  for (int i = 0; i < GROUND_STEPS; i++) {
    float r = t * 1.05 + 0.04;
    vec3 q = p + n * t;
    vec4 g = textureLod(tGround, (q.xz - uGround.xy) * uGround.z, max(log2(2.0 * r * uGround.w), 0.0));
    if (g.r > 0.004) {
      vec3 m = g.gba / g.r;
      float y = q.y - uGroundY.x, above = m.x - (y + r * 0.6);
      float var_ = max(m.y - m.x * m.x, 0.0012);
      float low = above <= 0.0 ? 1.0 : saturate((var_ / (var_ + above * above) - 0.12) * 1.14);
      float in_ = low * (1.0 - smoothstep(m.z - r * 0.2, m.z + r * 1.1, y));
      open *= 1.0 - saturate(g.r * 1.7) * in_ * (0.90 - 0.10 * float(i));
    }
    t *= 2.35;
  }
  return mix(1.0, open, fade);
}
`;

/**
 * Mirror floors. tRefl is the scene seen from below the plane, alpha = metres between the floor and what is reflected.
 * Rough or rippled floors read blurrier mips and more taps up and down the screen the further away the reflected thing is:
 * sharp at a boot, smeared into long streaks for a sign ten metres off, which is how wet streets look at night.
 */
export const PLANAR = /* glsl */ `
uniform sampler2D tRefl;
uniform vec4 uRefl;      /* plane y, strength, normal distortion, highest mip */
uniform vec4 uReflSize;  /* w, h, 1 / w, 1 / h of its top level */
uniform vec2 uReflView;  /* tan(half fov) of the view, x and y */
vec4 planarFetch(vec3 p, vec3 v, vec3 n, float rough, float dist, vec2 suv, mat4 view) {
  vec2 uv = vec2(1.0 - suv.x, suv.y);
  float hit = textureLod(tRefl, uv, 2.5).a;
  float far = hit / (hit + dist);
  /* bend by the normal, in view space, more for things further behind the floor */
  vec3 dn = (view * vec4(n - vec3(0.0, 1.0, 0.0), 0.0)).xyz;
  vec2 bend = vec2(-dn.x, dn.y) * uRefl.z * far / uReflView * 0.5;
  uv += bend;
  hit = mix(hit, textureLod(tRefl, uv, 1.0).a, 0.7);
  far = hit / (hit + dist);
  float cone = rough * rough * 1.9 + 0.0012;
  float px = cone * far * uReflSize.y / uReflView.y * 0.5;       /* blur radius in texels */
  float graze = clamp(0.55 / max(v.y, 0.08), 1.0, 5.0);           /* long streaks when we look along the floor */
  float lod = clamp(log2(px + 1.0), 0.0, uRefl.w);
#if PLANAR_TAPS > 1
  vec4 acc = vec4(0.0);
  float sum = 0.0;
  float step_ = px * graze * uReflSize.w * 2.0 / float(PLANAR_TAPS - 1);
  for (int i = 0; i < PLANAR_TAPS; i++) {
    float k = float(i) - 0.5 * float(PLANAR_TAPS - 1);
    float w = exp(-k * k * 6.0 / float(PLANAR_TAPS * PLANAR_TAPS));
    vec2 q = uv + vec2(0.0, k * step_);
    acc += textureLod(tRefl, clamp(q, vec2(0.002), vec2(0.998)), lod) * w;
    sum += w;
  }
  return acc / sum;
#else
  return textureLod(tRefl, uv, min(lod + 0.6 * log2(graze), uRefl.w));
#endif
}
`;
