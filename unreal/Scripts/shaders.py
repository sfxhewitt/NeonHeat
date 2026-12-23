"""The HLSL inside the materials. One Custom node per material does the work, so it can be read and changed as text."""

NOISE = r'''
struct SbFn {
  float h(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }
  float2 h2(float2 p) { return float2(h(p), h(p + 17.17)); }
  float n(float2 p) {
    float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
    return lerp(lerp(h(i), h(i + float2(1, 0)), f.x), lerp(h(i + float2(0, 1)), h(i + float2(1, 1)), f.x), f.y);
  }
  float fbm(float2 p) { return n(p) * 0.55 + n(p * 2.13 + 3.1) * 0.28 + n(p * 4.31 + 9.7) * 0.17; }
  // One drop per cell: a ring that opens and fades. Returns the slope of the water.
  float2 ring(float2 p, float t) {
    float2 i = floor(p), s = 0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
      float2 c = i + float2(x, y), r = h2(c);
      float k = frac(t * (0.7 + 0.5 * r.x) + r.y);
      float2 d = p - (c + 0.2 + 0.6 * h2(c + floor(t * (0.7 + 0.5 * r.x) + r.y)));
      float l = length(d), w = l - k * 0.9;
      s += (d / max(l, 1e-3)) * sin(w * 34) * smoothstep(0.16, 0.0, abs(w)) * (1 - k) * (1 - k);
    }
    return s;
  }
};
SbFn SbN;
'''

# Inputs: UV, WP (world position, cm), T (game time, so rain and ripples slow down in Slowburn), VC, VCA (vertex colour and its alpha), NW (vertex normal),
#         TA, TN (textures), Metal, Wet, Rain, Bump
# Outputs: return = base colour; Rough, NormalW, MetalO, AO
SURFACE = NOISE + r'''
  float3 tint = pow(max(VC, 0.0001), 2.2);
  float4 a = Texture2DSample(TA, TASampler, UV);
  float3 nr = Texture2DSample(TN, TNSampler, UV).rgb;
  // The same picture again, turned and larger, mixed in by slow noise: no visible repeat down a long wall.
  float2 uv2 = float2(UV.y, -UV.x) * 0.37 + 0.31;
  float mixk = smoothstep(0.35, 0.65, SbN.n(WP.xy * 0.004 + WP.z * 0.006));
  a.rgb = lerp(a.rgb, a.rgb * (0.55 + 0.9 * Texture2DSample(TA, TASampler, uv2).rgb / max(dot(a.rgb, 0.333), 0.06) * dot(a.rgb, 0.333)), 0.5 * mixk);
  float3 base = a.rgb * tint;
  float2 nxy = (nr.xy * 2 - 1) * float2(1, -1) * Bump;
  float rough = nr.z;
  float up = saturate(NW.z);
  float wet = saturate(VCA * Wet) * Rain;
  float lum = dot(a.rgb, float3(0.3, 0.59, 0.11));
  // Water lies where the ground is low: broad hollows first, then the dark gaps between stones.
  float low = SbN.fbm(WP.xy * 0.0052) + (0.5 - lum) * 0.25 + (1 - nr.z) * 0.05;
  float puddle = smoothstep(0.50, 0.60, low) * smoothstep(0.85, 0.98, up) * saturate(wet * 1.6 - 0.35);
  // Runs of water down walls.
  float side = 1 - saturate(abs(NW.z) * 1.5);
  float2 wall = float2(abs(NW.x) > abs(NW.y) ? WP.y : WP.x, WP.z);
  float lane = SbN.n(float2(wall.x * 0.21, 1.7));
  float run = smoothstep(0.62, 0.8, lane) * smoothstep(0.35, 0.7, SbN.n(float2(wall.x * 0.21, wall.y * 0.018 + T * (1.1 + lane)))) * side * wet;
  float film = saturate(wet * (0.55 + 0.6 * SbN.n(WP.xy * 0.02 + WP.z * 0.015)));
  float soak = max(film, puddle);
  // Soaked stone goes darker and richer; metal only gets glossier.
  base = lerp(base, pow(max(base, 1e-4), 1.18) * 0.62, soak * (1 - Metal));
  rough = lerp(rough, rough * 0.42, film);
  rough = lerp(rough, 0.16, run * 0.8);
  rough = lerp(rough, 0.022, puddle);
  nxy *= lerp(1, 0.55, film) * (1 - puddle * 0.97);
  float3 nt = normalize(float3(nxy, sqrt(saturate(1 - dot(nxy, nxy))) + 1e-3));
  float3 nw = normalize(mul(nt, Parameters.TangentToWorld));
  float2 rip = 0;
  if (puddle > 0.01 || (up > 0.9 && film > 0.3)) {
    rip = SbN.ring(WP.xy * 0.045, T) + SbN.ring(WP.xy * 0.071 + 5.3, T * 1.13 + 0.4) * 0.8;
    nw = normalize(nw + float3(rip, 0) * (0.05 * film + 0.13 * puddle) * Rain);
  }
  Rough = clamp(rough, 0.02, 1);
  NormalW = nw;
  MetalO = Metal * (1 - puddle);
  AO = 1;
  return saturate(base);
'''

# Inputs: UV, UV1 (light group, neon number), VC, T, G0, G1, G2 (light groups), Gain
NEON = r'''
  float3 c = pow(max(VC, 0.0001), 2.2);
  float g = UV1.x < -0.5 ? 1 : UV1.x < 0.5 ? G0 : UV1.x < 1.5 ? G1 : G2;
  // Glass tubes are hottest down the middle and never quite steady.
  float hum = 0.97 + 0.03 * sin(T * 96 + UV1.y * 2.1);
  return c * (VCA * 32) * g * hum * Gain;
'''

# Inputs: UV, VC, T, TA, Gain
SCREEN = NOISE + r'''
  float4 a = Texture2DSample(TA, TASampler, UV);
  float3 c = pow(max(VC, 0.0001), 2.2);
  float scan = 0.93 + 0.07 * sin(UV.y * 2048 * 1.6);
  float roll = 0.96 + 0.04 * SbN.n(float2(UV.y * 40, T * 7));
  return a.rgb * lerp(1, a.a, 0.5) * c * (VCA * 32) * scan * roll * Gain;
'''

# Inputs: UV, TA, TN, TM, Glow (colour), GlowGain, Tint, Wet, NW, WP, T, Hit
# Outputs: return = base; Rough, NormalT, MetalO, AO, Emit
BODY = NOISE + r'''
  float3 a = Texture2DSample(TA, TASampler, UV).rgb * Tint.rgb;
  float3 nr = Texture2DSample(TN, TNSampler, UV).rgb;
  float3 m = Texture2DSample(TM, TMSampler, UV).rgb;
  float2 n = (nr.xy * 2 - 1) * float2(1, -1);
  // Beads of rain on whatever faces the sky, runs on the rest.
  float2 cell = UV * 190;
  float2 id = floor(cell), f = frac(cell) - 0.5;
  float r = SbN.h(id);
  float2 off = (SbN.h2(id + 3.3) - 0.5) * 0.5;
  float size = 0.10 + 0.22 * SbN.h(id + 9.1);
  float bead = smoothstep(size, size * 0.6, length(f - off)) * step(0.62, r) * saturate(NW.z * 0.7 + 0.55) * Wet;
  n += (f - off) / max(size, 0.05) * bead * 0.8;
  Rough = clamp(lerp(nr.z * lerp(1, 0.62, Wet), 0.05, bead), 0.03, 1);
  NormalT = normalize(float3(n, sqrt(saturate(1 - dot(n, n))) + 1e-3));
  MetalO = m.r;
  AO = m.b;
  Emit = Glow.rgb * (m.g * GlowGain) + Hit * float3(1.0, 0.72, 0.45) * (0.012 + 0.5 * pow(1 - saturate(dot(normalize(NW), normalize(Cam))), 3));
  return lerp(a, a * 0.8, Wet * (1 - m.r) * 0.6);
'''

# Broken bullet hole, all from one square. Inputs: UV, Seed. Returns opacity; Depth, NormalT
HOLE = NOISE + r'''
  float2 p = UV * 2 - 1;
  float l = length(p), an = atan2(p.y, p.x);
  float edge = 0.17 + 0.07 * SbN.n(float2(an * 2.2 + Seed * 31, Seed * 7));
  float crater = smoothstep(edge + 0.05, edge - 0.03, l);
  float chip = smoothstep(edge * 2.4, edge * 1.1, l + 0.22 * SbN.n(p * 5 + Seed * 13));
  float crack = smoothstep(0.045, 0.0, abs(frac(an * 0.95 + Seed * 3 + SbN.n(float2(l * 6, Seed)) * 0.45) - 0.5) * l) * smoothstep(0.95, 0.35, l);
  Depth = saturate(1 - crater);
  float2 slope = p / max(l, 1e-3) * (smoothstep(edge + 0.09, edge, l) - smoothstep(edge, edge - 0.09, l));
  NormalT = normalize(float3(slope * 0.9, 1));
  return saturate(max(max(crater, chip * 0.75), crack * 0.6));
'''

# A streak of rain. The mesh is a thin box; each instance falls through a box of air that follows the camera.
# Inputs: WP, OP (instance position), T, Cam, Rnd, Wind, Half (box half size)
RAIN_WPO = r'''
  float3 seed = frac(float3(Rnd * 91.17, Rnd * 47.31, Rnd * 13.73));
  float speed = 900 + 260 * seed.z;
  float3 fall = float3(Wind.xy * 100, -speed) * T;
  float3 p = seed * Half * 2 + fall - Cam;
  p = p - floor(p / (Half * 2)) * (Half * 2) - Half + Cam;
  // Under a roof it does not rain: the game measures how high the town stands above every spot, once, as it starts.
  float roof = Texture2DSampleLevel(TR, TRSampler, (p.xy - At.xy) / Size.xy, 0).r;
  if (p.z < roof) p.z = -200000;
  return p - OP;
'''

SMOKE = NOISE + r'''
  // A ball of smoke: dense in the middle, torn at the edge by moving noise, gone where it meets a wall.
  float facing = saturate(dot(normalize(NW), normalize(Cam)));
  float2 q = float2(NW.x + NW.z, NW.y - NW.z);
  float n = SbN.fbm(q * 2.3 + Life * 1.4 + Rnd * 20);
  return saturate(pow(facing, 1.6) * smoothstep(0.25, 0.75, n + facing * 0.45 - Life * 0.35)) * Alpha;
'''
