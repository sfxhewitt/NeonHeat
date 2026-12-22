/**
 * Smoke, dust, steam and fire: relit flipbooks of real 3D simulations. Each puff is a camera-facing card that carries a
 * light answer per pixel, so the neon on its left really lands on its left side, and flashes light it from where they
 * happen. Frames blend along their own motion, so in Slowburn they roll instead of stepping. One draw call.
 */
import { AddEquation, CustomBlending, DoubleSide, GLSL3, OneFactor, OneMinusSrcAlphaFactor, ShaderMaterial } from 'three';
import type { Vector3 } from 'three';
import type { Env } from './env';
import type { FxTextures } from './textures';
import flip from './tex/flip.json';
import { FRAG, VERT } from './glsl';
import { Pool, type Layout } from './pool';
import { quad } from './shapes';
import type { Rng } from '../core/math';
import type { PuffSpec } from './config';

const LAYOUT: Layout = [['aP', 4], ['aV', 4], ['aS', 4], ['aA', 4], ['aH', 4], ['aK', 4], ['aF', 4]];
const BOOKS: Record<PuffSpec['book'], number> = { blast: 0, puff: 1, jet: 2, wisp: 3 };
const EASE = flip.map((f) => 1 / (f?.ease ?? 1.4));
const zoom = flip.map((f) => `vec2(${(f?.a ?? 0).toFixed(4)}, ${(f?.b ?? 10).toFixed(2)})`).join(', ');

/** Most of what a book moves in one frame, in frame widths (bake_fluid.py, FLOW). */
const FLOW = '0.12';

const VS = VERT + /* glsl */ `
in vec2 corner;
in vec4 aP; /* birth place and time */
in vec4 aV; /* velocity, life */
in vec4 aS; /* half size, growth, turn, turning speed */
in vec4 aA; /* albedo, opacity */
in vec4 aH; /* hue of the fire, its strength */
in vec4 aK; /* book + 8 (stands along its velocity) + 16 * body (0..15), drag, gravity, softness */
in vec4 aF; /* first frame, last frame, fade in until, fade out from */
out vec2 vUv;
flat out vec4 vCell;
flat out vec4 vMisc;  /* blend, opacity, softness, fire */
out vec3 vClip;
flat out vec3 vC; flat out vec3 vX; flat out vec3 vY; flat out vec3 vZ;
flat out vec3 vAlbedo;
flat out vec3 vHue;
flat out float vBody;
uniform vec3 uSky;
const vec2 ZOOM[4] = vec2[4](${zoom});
const float EASE[4] = float[4](${EASE.map((e) => e.toFixed(4)).join(', ')});
#ifdef KEY_MAP
uniform sampler2D tShadow;
uniform mat4 uKeyMatrix;
float inBeam(vec3 p) {
  vec4 c = uKeyMatrix * vec4(p, 1.0);
  vec3 u = c.xyz / c.w;
  if (u.z >= 1.0 || min(u.x, u.y) <= 0.0 || max(u.x, u.y) >= 1.0) return 1.0;
  return step(u.z - 0.002, textureLod(tShadow, u.xy, 0.0).r);
}
#else
float inBeam(vec3 p) { return 0.6; }
#endif

void main() {
  float age = uNow - aP.w, n = age / aV.w;
  if (n < 0.0 || n >= 1.0) GONE
  int code = int(aK.x + 0.5), book = code & 7;
  bool stands = (code & 8) != 0;
  vBody = float(code >> 4) / 15.0;
  vec3 p = fly(aP.xyz, aV.xyz, aK.y, aK.z, age);
  p.xz += uWind * age * min(age, 1.0) * 0.35;
  float frame = clamp(mix(aF.x, aF.y, pow(n, EASE[book])), 0.0, 62.99);
  float f0 = floor(frame), size = aS.x * (1.0 - ZOOM[book].x * exp(-frame / ZOOM[book].y)) * mix(1.0, aS.y, n);
  vec2 page = vec2(float(book & 1), float(book >> 1)) * 8.0;
  vCell = vec4(page + vec2(mod(f0, 8.0), floor(f0 / 8.0)), page + vec2(mod(f0 + 1.0, 8.0), floor((f0 + 1.0) / 8.0)));

  vec3 to = cameraPosition - p;
  float dist = length(to);
  to /= dist;
  vec3 X, Y, Z = to;
  vec2 c = corner;
  if (stands) {
    /* stands on its nozzle; seen end-on it becomes a round puff instead of a line */
    vec3 axis = normalize(aV.xyz + vec3(0.0, 1e-5, 0.0));
    vec3 q = axis - to * dot(axis, to);
    float s = length(q);
    Y = s > 1e-3 ? q / s : camY();
    X = normalize(cross(Y, to));
    c.y = (c.y + s) * mix(0.62, 1.0, s);
  } else {
    float a = aS.z + aS.w * age;
    vec2 cs = vec2(cos(a), sin(a));
    X = camX() * cs.x + camY() * cs.y;
    Y = camY() * cs.x - camX() * cs.y;
  }
  vec3 w = p + (X * c.x + Y * c.y) * size;
  gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.0);
  vClip = gl_Position.xyw;
  vUv = corner * 0.5 + 0.5;

  Light l = lightAt(p);
  vec3 kd, ke = keyAt(p, kd);
  if (ke.r + ke.g + ke.b > 0.001) addLamp(l, kd, ke * inBeam(p));
  addFlashes(l, p);
  l.c += uSky; /* the glow of the night sky: no smoke is ever black */
  l = inFrame(l, X, Y, Z);
  vC = l.c; vX = l.x; vY = l.y; vZ = l.z;
  vAlbedo = aA.rgb;
  vHue = aH.rgb;
  /* thin out right in front of the lens */
  float near = smoothstep(0.25, 0.9 + size * 0.6, dist);
  float fade = smoothstep(0.0, max(aF.z, 1e-3), n) * (1.0 - smoothstep(aF.w, 1.0, n)) * near;
  float fog = fogAt(dist);
  vMisc = vec4(frame - f0, aA.w * fade * mix(0.35, 1.0, fog), aK.w, aH.w * near * fog * (1.0 - smoothstep(aF.w, 1.0, n)));
}
`;

const FS = FRAG + /* glsl */ `
in vec2 vUv;
flat in vec4 vCell;
flat in vec4 vMisc;
in vec3 vClip;
flat in vec3 vC; flat in vec3 vX; flat in vec3 vY; flat in vec3 vZ;
flat in vec3 vAlbedo;
flat in vec3 vHue;
flat in float vBody;
uniform sampler2D tSmoke;
uniform sampler2D tMotion;
vec2 at(vec2 cell, vec2 q) { q = clamp(q, 0.008, 0.992); return (cell + vec2(q.x, 1.0 - q.y)) / 16.0; }
vec2 flow(vec4 m) { vec2 e = m.zw * 2.0 - 1.0; return sign(e) * e * e * ${FLOW}; }
void main() {
  float f = vMisc.x;
  vec2 u0 = vUv - flow(texture(tMotion, at(vCell.xy, vUv))) * f;
  vec2 u1 = vUv + flow(texture(tMotion, at(vCell.zw, vUv))) * (1.0 - f);
  vec4 s = mix(texture(tSmoke, at(vCell.xy, u0)), texture(tSmoke, at(vCell.zw, u1)), f);
  if (s.a < 0.004) discard;
  vec4 m = mix(texture(tMotion, at(vCell.xy, u0)), texture(tMotion, at(vCell.zw, u1)), f);
  float gap = behind(vClip) - vClip.z;
  float soft = sat(gap / vMisc.z + 0.12) * step(0.0, gap + 0.02);
  float a = s.a * vMisc.y * soft;
  vec3 l = vC * s.z + (vX * (s.x * 2.0 - 1.0) + vY * (s.y * 2.0 - 1.0) + vZ * (m.y * 2.0 - 1.0)) * 0.9;
  vec3 col = vAlbedo * max(l, vec3(0.0)) * a;
  col += fire(vHue, m.x) * (m.x * vMisc.w * soft);
  oColor = vec4(col, a * vBody);
}
`;

export class Puffs {
  readonly pool: Pool;
  constructor(private readonly env: Env, tex: FxTextures, capacity: number, private readonly rng: Rng, extra: { shadow: boolean }) {
    const shared = env.render.shared as unknown as Record<string, { value: unknown }>;
    const mat = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-puffs', vertexShader: VS, fragmentShader: FS,
      uniforms: { ...env.u, tSmoke: { value: tex.smoke }, tMotion: { value: tex.motion }, ...(extra.shadow ? { tShadow: shared.tShadow!, uKeyMatrix: shared.uKeyMatrix! } : {}) },
      defines: extra.shadow ? { KEY_MAP: 1 } : {},
      depthTest: false, depthWrite: false, transparent: true, side: DoubleSide,
      blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor,
    });
    this.pool = new Pool(quad(), capacity, LAYOUT, mat, env.render.fxScene, 10);
  }

  /** One puff. `scale` sizes it, `wait` delays its birth, `tint` replaces the fire hue, `dye` colours the dust. */
  emit(s: PuffSpec, x: number, y: number, z: number, vx: number, vy: number, vz: number, scale = 1, wait = 0, tint: readonly number[] | null = null, dye: readonly number[] | null = null, haste = 1): void {
    const { rng, pool, env } = this;
    if (s.far && (x - env.eye.x) ** 2 + (y - env.eye.y) ** 2 + (z - env.eye.z) ** 2 > s.far * s.far) return;
    const life = rng.range(s.life[0], s.life[1]) * (s.heat > 0 ? haste : 1);
    const born = env.now + wait;
    const o = pool.slot(born + life);
    const a = pool.a;
    a[o] = x; a[o + 1] = y; a[o + 2] = z; a[o + 3] = born;
    a[o + 4] = vx; a[o + 5] = vy; a[o + 6] = vz; a[o + 7] = life;
    a[o + 8] = rng.range(s.size[0], s.size[1]) * scale; a[o + 9] = s.grow; a[o + 10] = s.stands ? 0 : rng.next() * 6.2832; a[o + 11] = s.stands ? 0 : (rng.next() - 0.5) * 2 * s.spin;
    // Dust is paler than what it came from.
    a[o + 12] = dye ? dye[0]! * 0.7 + s.albedo[0]! * 0.4 : s.albedo[0]!; a[o + 13] = dye ? dye[1]! * 0.7 + s.albedo[1]! * 0.4 : s.albedo[1]!; a[o + 14] = dye ? dye[2]! * 0.7 + s.albedo[2]! * 0.4 : s.albedo[2]!;
    a[o + 15] = s.opacity;
    const h = tint ?? s.hue;
    a[o + 16] = h[0]!; a[o + 17] = h[1]!; a[o + 18] = h[2]!; a[o + 19] = s.heat;
    a[o + 20] = BOOKS[s.book] + (s.stands ? 8 : 0) + 16 * Math.round(s.body * 15); a[o + 21] = Math.max(0.02, s.drag); a[o + 22] = s.gravity; a[o + 23] = Math.max(0.02, s.soft * scale);
    const slip = rng.next() * s.slip;
    a[o + 24] = s.frames[0]! + slip; a[o + 25] = s.frames[1]!; a[o + 26] = s.fade[0]!; a[o + 27] = s.fade[1]!;
  }

  at(s: PuffSpec, p: Vector3, scale = 1, wait = 0): void {
    this.emit(s, p.x, p.y, p.z, 0, 0, 0, scale, wait);
  }
}
