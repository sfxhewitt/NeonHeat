/**
 * Light with a shape: flash cards, shock rings, pressure shells, arcs, beams and halos. All additive, all procedural.
 * One draw call.
 */
import { AddEquation, CustomBlending, DoubleSide, GLSL3, OneFactor, ShaderMaterial } from 'three';
import type { Env } from './env';
import { FRAG, VERT } from './glsl';
import { Pool, type Layout } from './pool';
import { quad } from './shapes';
import type { Rng } from '../core/math';
import type { GlowSpec } from './config';

const LAYOUT: Layout = [['aP', 4], ['aV', 4], ['aC', 4], ['aM', 4], ['aX', 4]];
export const SHAPE: Record<GlowSpec['shape'], number> = { halo: 0, ring: 1, floor: 2, star: 3, bolt: 4, shell: 5, beam: 6, pool: 7, jet: 8, streak: 9 };

const VS = VERT + /* glsl */ `
in vec2 corner;
in vec4 aP; /* place, birth time */
in vec4 aV; /* axis or velocity, life (0 = for ever) */
in vec4 aC; /* hue, brightness */
in vec4 aM; /* half size at birth, at death, shape, seed */
in vec4 aX; /* softness, thickness, raggedness, curve of growth */
out vec2 vQ;
out vec3 vClip;
flat out vec4 vCol;
flat out vec4 vK;   /* shape, seed, n, softness */
flat out vec4 vL;   /* thickness, raggedness, size, length */
void main() {
  float age = uNow - aP.w, n = aV.w > 0.0 ? age / aV.w : fract(age * 0.25);
  if (age < 0.0 || (aV.w > 0.0 && n >= 1.0)) GONE
  int shape = int(aM.z + 0.5);
  float size = mix(aM.x, aM.y, 1.0 - pow(1.0 - n, aX.w));
  vec3 p = aP.xyz, to = cameraPosition - p;
  float dist = length(to);
  to /= dist;
  vec3 X = camX(), Y = camY();
  float len = size;
  vec2 c = corner;
  if (shape == 2 || shape == 7) {
    /* lies on a surface: axis is its normal */
    vec3 N = normalize(aV.xyz);
    X = normalize(cross(abs(N.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0), N));
    Y = cross(N, X);
    p += N * 0.02;
  } else if (shape == 4 || shape == 6 || shape == 8 || shape == 9) {
    /* runs from p along the axis (its length is the length of the axis), always broadside to the camera */
    len = length(aV.xyz) * 0.5;
    vec3 A = aV.xyz / max(len * 2.0, 1e-5);
    vec3 s = cross(A, to);
    float l = length(s);
    X = l > 1e-3 ? s / l : X;
    Y = A;
    p += A * len;
    if (shape == 8) { len *= mix(0.35, 1.0, sat(n * 9.0)); p = aP.xyz + A * len; }
  } else if (shape == 3) {
    float r = aM.w * 6.2832;
    vec3 x = X * cos(r) + Y * sin(r);
    Y = Y * cos(r) - X * sin(r);
    X = x;
    p += to * min(0.06, dist * 0.2) + aV.xyz * age;
  } else p += aV.xyz * age;
  vec3 w = p + X * (c.x * size) + Y * (c.y * len);
  gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.0);
  vClip = gl_Position.xyw;
  vQ = corner;
  /* rings never fill the screen: they go as the camera gets close to them */
  float clear_ = shape == 1 || shape == 2 ? smoothstep(0.9, 2.6, dist / max(size, 0.4)) * smoothstep(1.2, 3.2, dist) : 1.0;
  vCol = vec4(aC.rgb, aC.a * fogAt(dist) * smoothstep(0.08, 0.35, dist) * clear_);
  vK = vec4(aM.z, aM.w, n, aX.x);
  vL = vec4(aX.y, aX.z, size, len);
}
`;

const FS = FRAG + /* glsl */ `
in vec2 vQ;
in vec3 vClip;
flat in vec4 vCol;
flat in vec4 vK;
flat in vec4 vL;
void main() {
  int shape = int(vK.x + 0.5);
  float n = vK.z, r = length(vQ), i = 0.0, h = 1.0;
  float die = (1.0 - n) * (1.0 - n);
  if (shape == 0) {
    if (r > 1.0) discard;
    float e = 1.0 - r;
    i = (exp(-r * r * 9.0) + 0.22 * exp(-r * 4.0)) * e * die;
    h = sat(0.25 + 1.1 * exp(-r * r * 14.0));
  } else if (shape == 1 || shape == 2) {
    /* a hair of light on the edge of squeezed air: never a whole circle, just a few arcs that come and go */
    if (r > 1.0) discard;
    float a = atan(vQ.y, vQ.x) * 0.15915494 + 0.5;
    vec4 g = texture(tGrain, vec2(a * 2.0 + vK.y * 7.0, vK.y + n * 0.10)), f = texture(tGrain, vec2(a * 9.0 + vK.y * 3.0, vK.y * 5.0 - n * 0.2));
    float edge = 0.95 - 0.045 * vL.y * (g.g - 0.3), w = max(fwidth(r) * 0.75, vL.x);
    float x = (r - edge) / w;
    float arcs = smoothstep(0.50, 0.74, g.r) * (0.35 + 0.65 * smoothstep(0.35, 0.7, f.r));
    i = (exp(-x * x) + 0.05 * exp(-abs(x) * 0.22) * step(x, 0.0)) * arcs * die * min(vL.x / w, 1.0);
    h = 0.55 + 0.35 * exp(-x * x);
  } else if (shape == 3) {
    /* the burst seen from in front of the muzzle: a ball of light with a few long spikes and many short ones */
    if (r > 1.0) discard;
    float a = atan(vQ.y, vQ.x) / 6.2832 + 0.5;
    float k = 0.0;
    float arms = 4.0 + floor(h11(vK.y * 31.0) * 3.0);
    for (int j = 0; j < 2; j++) {
      float m = j == 0 ? arms : arms * 3.0;
      float cell = a * m + vK.y * 5.0 * float(j), id = floor(cell), f = abs(fract(cell) - 0.5) * 2.0;
      float reach = (j == 0 ? 0.55 : 0.34) + (j == 0 ? 0.45 : 0.3) * h11(mod(id, m) + vK.y * 57.0 + float(j) * 9.0);
      float w = (1.0 - r / reach) * (j == 0 ? 0.32 : 0.5);
      k += w > 0.0 ? smoothstep(w + 0.02, w * 0.3, 1.0 - (1.0 - f)) * (1.0 - r / reach) * (j == 0 ? 1.0 : 0.6) * smoothstep(0.0, 0.12, r) : 0.0;
    }
    float g = texture(tGrain, vQ * 0.35 + vK.y * 3.0).g;
    i = (exp(-r * r * 42.0) * 1.6 + exp(-r * 6.5) * 0.35 + k * (0.55 + 0.9 * g)) * die * (1.0 - r);
    h = sat(exp(-r * r * 26.0) + 0.55 * k + 0.12);
  } else if (shape == 4) {
    /* an arc: a jagged line that jumps to a new path a few times */
    float y = vQ.y * 0.5 + 0.5, beat = floor(n * 5.0) + vK.y * 40.0;
    float env = sin(PI * sat(y)) * 0.8 + 0.1;
    float path = 0.0, amp = 0.5;
    for (int j = 0; j < 4; j++) {
      float s = y * (3.0 * exp2(float(j))) + beat * 7.3, b = floor(s), f = fract(s);
      path += (mix(h11(b + beat * 13.0), h11(b + 1.0 + beat * 13.0), f) - 0.5) * amp;
      amp *= 0.55;
    }
    float d = abs(vQ.x - path * env * 1.5) * vL.z;
    float t = vL.x;
    i = (exp(-d * d / (t * t)) + 0.13 * exp(-d / (t * 5.0))) * (0.55 + 0.45 * h11(beat)) * smoothstep(1.0, 0.75, n) * smoothstep(1.0, 0.8, abs(vQ.x));
    h = sat(0.3 + exp(-d * d / (t * t)));
  } else if (shape == 5) {
    /* a bubble of squeezed air: bright only where we look along its skin */
    if (r > 1.0) discard;
    float c = sqrt(1.0 - r * r), f = pow(1.0 - c, 3.0);
    i = (f * smoothstep(1.0, 0.985, r) + 0.02) * die;
    h = 0.55;
  } else if (shape == 6) {
    float y = vQ.y * 0.5 + 0.5;
    float g = texture(tGrain, vec2(vQ.x * 0.35 + vK.y, y * 0.8 - uNow * 0.09)).r;
    float w = exp(-vQ.x * vQ.x * 7.0) * smoothstep(1.0, 0.7, abs(vQ.x));
    i = w * pow(1.0 - y, 1.6) * (0.55 + 0.7 * g) * smoothstep(0.0, 0.03, y);
    h = 0.35 + 0.3 * w * (1.0 - y);
  } else if (shape == 7) {
    if (r > 1.0) discard;
    float ring = exp(-pow((r - 0.86 + 0.02 * sin(uNow * 2.0)) * 30.0, 2.0));
    i = (0.30 * pow(1.0 - r, 1.5) + 0.8 * ring) * (vL.y > 0.5 ? die : 1.0);
    h = 0.4 + 0.4 * ring;
  } else if (shape == 8) {
    /* the burst seen from the side: a tongue of flame with shock diamonds in it */
    float y = vQ.y * 0.5 + 0.5;
    float g = texture(tGrain, vec2(vQ.x * 0.22 + vK.y * 9.0, y * 0.75 - n * 0.9 + vK.y)).g;
    float w = (0.16 + 0.84 * pow(y, 0.55) * pow(1.0 - y, 0.75) * 1.7) * (0.72 + 0.56 * g);
    float x = abs(vQ.x) / max(w, 0.02);
    float body = exp(-x * x * 2.6) * pow(1.0 - y, 0.8) * smoothstep(0.0, 0.03, y);
    float dia = 0.6 + 0.55 * pow(0.5 + 0.5 * cos(y * 21.0), 3.0) * (1.0 - y);
    i = body * dia * die * smoothstep(1.0, 0.7, abs(vQ.x));
    h = sat(body * 1.25 * (1.1 - 0.6 * y));
  } else {
    /* a soft line of light, brightest at its head */
    float y = vQ.y * 0.5 + 0.5;
    i = exp(-vQ.x * vQ.x * 8.0) * smoothstep(1.0, 0.6, abs(vQ.x)) * y * y * smoothstep(1.0, 0.94, y) * die;
    h = sat(0.2 + i);
  }
  float gap = behind(vClip) - vClip.z;
  i *= vK.w > 0.0 ? sat(gap / vK.w + 0.5) * step(-vK.w, gap) : 1.0;
  if (shape == 2 || shape == 7) i *= smoothstep(-0.10, -0.04, gap);
  oColor = vec4(hot(vCol.rgb, h) * (i * vCol.a), 0.0);
}
`;

export class Glows {
  readonly pool: Pool;
  constructor(private readonly env: Env, capacity: number, private readonly rng: Rng) {
    const mat = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-glows', vertexShader: VS, fragmentShader: FS, uniforms: { ...env.u },
      depthTest: false, depthWrite: false, transparent: true, side: DoubleSide, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneFactor,
    });
    this.pool = new Pool(quad(), capacity, LAYOUT, mat, env.render.fxScene, 30, 0, 16);
  }

  /** ax..az: axis, surface normal or velocity, depending on the shape. Life 0 in the spec = stays until `end`. Returns its slot, or -1. */
  emit(s: GlowSpec, x: number, y: number, z: number, ax: number, ay: number, az: number, scale = 1, wait = 0, tint: readonly number[] | null = null, gain = 1, haste = 1): number {
    const { rng, pool, env } = this;
    const born = env.now + wait;
    const life = s.life * haste;
    const o = s.life > 0 ? pool.slot(born + life) : pool.pin();
    if (o < 0) return o;
    const a = pool.a;
    a[o] = x; a[o + 1] = y; a[o + 2] = z; a[o + 3] = born;
    a[o + 4] = ax; a[o + 5] = ay; a[o + 6] = az; a[o + 7] = life;
    const h = tint ?? s.hue;
    a[o + 8] = h[0]!; a[o + 9] = h[1]!; a[o + 10] = h[2]!; a[o + 11] = s.bright * gain;
    a[o + 12] = s.size[0]! * scale; a[o + 13] = s.size[1]! * scale; a[o + 14] = SHAPE[s.shape]; a[o + 15] = rng.next();
    a[o + 16] = s.soft; a[o + 17] = s.thick; a[o + 18] = s.ragged; a[o + 19] = s.curve;
    return o;
  }

  /** Puts out a glow that was made to last. */
  end(slot: number): void {
    if (slot < 0) return;
    this.pool.a[slot + 3] = 1e9;
    this.pool.touch();
  }
}
