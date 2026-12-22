/**
 * Bent air: blast fronts, heat over a muzzle, the pull before a Shunt goes off, and the corkscrew behind every bullet.
 * Writes screen-space uv offsets into the renderer's distortion buffer (fxScene, layer 2). One draw call. The first
 * slots belong to the bullets and are rewritten every frame.
 */
import { AddEquation, CustomBlending, DoubleSide, GLSL3, OneFactor, ShaderMaterial, Vector2 } from 'three';
import type { Env } from './env';
import { FRAG, VERT } from './glsl';
import { Pool, type Layout } from './pool';
import { quad } from './shapes';
import type { WarpSpec } from './config';

const LAYOUT: Layout = [['aP', 4], ['aV', 4], ['aM', 4], ['aX', 4]];
export const WARP: Record<WarpSpec['shape'], number> = { front: 0, wake: 1, heat: 2, pull: 3, wash: 4 };
/** Most bullets that can drag a wake at once. */
export const WAKES = 48;

const VS = VERT + /* glsl */ `
in vec2 corner;
in vec4 aP; /* place, birth time */
in vec4 aV; /* axis (wake: from tail to head) or velocity, life (< 0: as long as it is rewritten) */
in vec4 aM; /* half size at birth, at death, shape, seed */
in vec4 aX; /* strength in metres, thickness, along (metres flown), curve */
uniform vec2 uUvPerM; /* screen uv per metre, one metre away */
out vec2 vQ;
out vec3 vClip;
flat out vec4 vK;   /* shape, n, seed, strength in uv heights */
flat out vec4 vL;   /* thickness, flown, half length, half width */
flat out vec4 vAx;  /* screen direction of card x and y */
void main() {
  float age = uNow - aP.w, n = aV.w > 0.0 ? age / aV.w : 0.0;
  if (aX.x == 0.0 || age < 0.0 || n >= 1.0) GONE
  int shape = int(aM.z + 0.5);
  float size = mix(aM.x, aM.y, 1.0 - pow(1.0 - n, aX.w)), len = size;
  vec3 p = aP.xyz, to = cameraPosition - p;
  float dist = length(to);
  to /= dist;
  vec3 X = camX(), Y = camY();
  if (shape == 1) {
    float l = length(aV.xyz);
    vec3 A = aV.xyz / max(l, 1e-4);
    len = l * 0.5;
    p += A * len;
    to = normalize(cameraPosition - p);
    vec3 s = cross(A, to);
    float sl = length(s);
    if (sl < 0.02) GONE
    X = s / sl;
    Y = A;
  } else p += aV.xyz * age;
  vec3 w = p + X * (corner.x * size) + Y * (corner.y * len);
  vec4 v = viewMatrix * vec4(w, 1.0);
  gl_Position = projectionMatrix * v;
  vClip = gl_Position.xyw;
  vQ = corner;
  float d = max(-v.z, 0.2);
  vAx = vec4((viewMatrix * vec4(X, 0.0)).xy, (viewMatrix * vec4(Y, 0.0)).xy);
  float close = shape == 0 ? smoothstep(0.8, 2.4, d / max(size, 0.3)) : shape == 4 ? smoothstep(0.7, 2.2, d) : smoothstep(0.15, 0.6, d);
  vK = vec4(aM.z, n, aM.w, aX.x * close / d);
  vL = vec4(aX.y, aX.z, len, size);
}
`;
const FS = FRAG + /* glsl */ `
in vec2 vQ;
in vec3 vClip;
flat in vec4 vK;
flat in vec4 vL;
flat in vec4 vAx;
uniform vec2 uUvPerM;
void main() {
  int shape = int(vK.x + 0.5);
  float r = length(vQ), n = vK.y;
  vec2 o = vec2(0.0);
  if (shape == 1) {
    /* a corkscrew of thick and thin air: rings seen side-on, tightest at the bullet, slowly opening and dying behind it */
    float y = vQ.y * 0.5 + 0.5, back = (1.0 - y) * vL.z * 2.0;
    float open = mix(0.30, 1.0, sat(back * 1.1));
    float x = vQ.x / open;
    float body = sat(1.0 - x * x);
    float turns = (vL.y - back) * 6.2832 * 11.0;
    float ring = sin(turns + asin(clamp(x, -1.0, 1.0)) * 1.0);
    float fade = exp(-back * 1.5) * smoothstep(0.0, 0.10, y) * smoothstep(1.0, 0.985, y);
    float lens = ring * sqrt(body) * fade;
    /* bow wave: a small cone at the nose */
    float cone = exp(-pow((abs(vQ.x) - back * 2.6) * 7.0, 2.0)) * exp(-back * 9.0);
    o = vec2(x * abs(lens) * 0.9 + sign(vQ.x) * cone * 1.6, lens * 1.25);
  } else if (shape == 0) {
    if (r > 1.0) discard;
    float x = (r - 0.86) / max(vL.x, 0.02);
    float g = x * exp(-x * x * 1.4) * (1.0 - n) * (1.0 - n * 0.4);
    o = -vQ / max(r, 1e-3) * g * smoothstep(1.0, 0.96, r);
  } else if (shape == 2) {
    if (r > 1.0) discard;
    vec4 a = texture(tGrain, vQ * 0.32 + vec2(vK.z, vK.z * 3.0 - uNow * 0.55));
    vec4 b = texture(tGrain, vQ * 0.55 + vec2(-vK.z, vK.z * 5.0 - uNow * 0.8));
    float w = (1.0 - r * r) * (1.0 - r * r) * smoothstep(0.0, 0.1, n) * (1.0 - n);
    o = (vec2(a.r, b.g) + vec2(b.r, a.g) - 1.0) * w;
  } else if (shape == 4) {
    /* air a body has just torn through: slow, uneven swirls with no edge anywhere */
    if (r > 1.0) discard;
    vec2 q = vQ * 0.21 + vec2(vK.z, vK.z * 3.7);
    vec4 a = texture(tGrain, q + vec2(uNow * 0.05, 0.0)), b = texture(tGrain, q * 1.9 - vec2(0.0, uNow * 0.09));
    float w = (1.0 - r * r) * (1.0 - r * r) * smoothstep(0.0, 0.12, n) * (1.0 - n) * (1.0 - n);
    vec2 spin = vec2(-vQ.y, vQ.x) * (fract(vK.z * 7.0) > 0.5 ? 1.0 : -1.0);
    o = (spin * 0.8 + (vec2(a.r + b.g, a.g + b.r) - 1.0) * 1.7) * w;
  } else {
    if (r > 1.0) discard;
    float w = r * (1.0 - r) * (1.0 - r) * 4.0;
    o = vQ / max(r, 1e-3) * w * sin(PI * sat(n)) + vec2(-vQ.y, vQ.x) * w * 0.6 * n;
  }
  float seen = smoothstep(-0.05, 0.1, behind(vClip) - vClip.z);
  vec2 s = (vAx.xy * o.x + vAx.zw * o.y) * vK.w * uUvPerM * seen;
  oColor = vec4(s, 0.0, 0.0);
}
`;

export class Distort {
  readonly pool: Pool;
  readonly uvPerM = new Vector2(1, 1);
  private lit = 0;

  constructor(private readonly env: Env, capacity: number) {
    const mat = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-distort', vertexShader: VS, fragmentShader: FS, uniforms: { ...env.u, uUvPerM: { value: this.uvPerM } },
      depthTest: false, depthWrite: false, transparent: true, side: DoubleSide, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneFactor,
    });
    this.pool = new Pool(quad(), capacity + WAKES, LAYOUT, mat, env.render.fxScene, 0, 2, WAKES);
  }

  emit(s: WarpSpec, x: number, y: number, z: number, vx: number, vy: number, vz: number, scale = 1, wait = 0): void {
    const { pool, env } = this;
    const born = env.now + wait;
    const o = pool.slot(born + s.life);
    const a = pool.a;
    a[o] = x; a[o + 1] = y; a[o + 2] = z; a[o + 3] = born;
    a[o + 4] = vx; a[o + 5] = vy; a[o + 6] = vz; a[o + 7] = s.life;
    a[o + 8] = s.size[0]! * scale; a[o + 9] = s.size[1]! * scale; a[o + 10] = WARP[s.shape]; a[o + 11] = (born * 7.13) % 1;
    a[o + 12] = s.strength * scale; a[o + 13] = s.thick; a[o + 14] = 0; a[o + 15] = s.curve;
  }

  /** Wakes of this frame: call begin, then wake per bullet, then end. */
  begin(): void {
    this.lit = 0;
  }
  /** From tail to head; flown = metres since the muzzle, so the screw stands still in the air. */
  wake(tx: number, ty: number, tz: number, dx: number, dy: number, dz: number, width: number, strength: number, flown: number): void {
    if (this.lit >= WAKES) return;
    const a = this.pool.a;
    const o = this.lit++ * this.pool.stride;
    a[o] = tx; a[o + 1] = ty; a[o + 2] = tz; a[o + 3] = -1e6;
    a[o + 4] = dx; a[o + 5] = dy; a[o + 6] = dz; a[o + 7] = -1;
    a[o + 8] = width; a[o + 9] = width; a[o + 10] = WARP.wake; a[o + 11] = 0;
    a[o + 12] = strength; a[o + 13] = 0; a[o + 14] = flown; a[o + 15] = 1;
  }
  private last = 0;
  end(): void {
    const { a, stride } = this.pool;
    for (let i = this.lit; i < this.last; i++) a[i * stride + 12] = 0;
    this.pool.front(Math.max(this.lit, this.last) > 0 ? Math.max(this.lit, this.last) : 0, this.lit > 0);
    this.last = this.lit;
  }
}
