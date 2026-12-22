/**
 * Marks left on the world: bullet holes, cracks, scorches, scuffs, and spider cracks on glass. Cards laid on the surface
 * with a height map: they shade as relief under the probe volume, shift with the view (parallax) and are cut off at the
 * edge of the face they sit on, so nothing hangs in the air round a corner. One draw call.
 */
import { AddEquation, CustomBlending, DoubleSide, GLSL3, OneFactor, OneMinusSrcAlphaFactor, Quaternion, ShaderMaterial, Vector3, ZeroFactor } from 'three';
import type { BoxCollider, LevelData } from '../core/contracts';
import type { Env } from './env';
import type { FxTextures } from './textures';
import { FRAG, VERT } from './glsl';
import { Pool, type Layout } from './pool';
import { quad } from './shapes';
import type { Rng } from '../core/math';
import type { MarkSpec } from './config';

const LAYOUT: Layout = [['aP', 4], ['aT', 4], ['aN', 4], ['aU', 4], ['aC', 4], ['aL', 4]];

const VS = VERT + /* glsl */ `
in vec2 corner;
in vec4 aP; /* centre, birth time */
in vec4 aT; /* right along the face, half size */
in vec4 aN; /* normal, cell */
in vec4 aU; /* how far it may reach: left, right, down, up (in half sizes) */
in vec4 aC; /* colour of the bare material, turn */
in vec4 aL; /* life, growth seconds, glow, kind: 0 wall, 1 glass */
out vec2 vUv;
out vec3 vP;
flat out vec3 vT; flat out vec3 vB; flat out vec3 vN;
flat out vec4 vCol;
flat out vec4 vK;   /* cell x, y, opacity, kind */
flat out float vGlow;
void main() {
  float age = uNow - aP.w;
  if (age < 0.0 || age >= aL.x) GONE
  vec2 c = vec2(corner.x < 0.0 ? -aU.x : aU.y, corner.y < 0.0 ? -aU.z : aU.w);
  float grow = mix(0.55, 1.0, sat(age / max(aL.y, 0.001)));
  float a = aC.w, s = sin(a), k = cos(a);
  vec3 B = cross(aN.xyz, aT.xyz);
  vec3 w = aP.xyz + (aT.xyz * c.x + B * c.y) * aT.w + aN.xyz * 0.004;
  vec4 v = viewMatrix * vec4(w, 1.0);
  /* lift it towards the eye: level art sits up to a centimetre proud of its collider */
  v.xyz *= 1.0 - min(0.012 / max(-v.z, 0.05), 0.05);
  gl_Position = projectionMatrix * v;
  vP = w;
  /* the picture turns, the card stays square to the face */
  vUv = vec2(k * c.x + s * c.y, k * c.y - s * c.x) / grow;
  vT = aT.xyz * k + B * s;
  vB = B * k - aT.xyz * s;
  vN = aN.xyz;
  vCol = aC;
  vK = vec4(mod(aN.w, 4.0), floor(aN.w / 4.0), smoothstep(aL.x, aL.x - 1.5, age), aL.w);
  vGlow = aL.z * exp(-age * 3.0);
}
`;

const FS = FRAG + /* glsl */ `
in vec2 vUv;
in vec3 vP;
flat in vec3 vT; flat in vec3 vB; flat in vec3 vN;
flat in vec4 vCol;
flat in vec4 vK;
flat in float vGlow;
uniform sampler2D tMarks;
uniform sampler2D tMarks2;
vec2 at(vec2 q) { return (vK.xy + vec2(q.x, -q.y) * 0.498 + 0.5) / 4.0; }
void main() {
  vec3 V = cameraPosition - vP;
  float dist = length(V);
  V /= dist;
  vec3 N = vN;
  float nv = dot(N, V);
  if (vK.w > 0.5 && nv < 0.0) { N = -N; nv = -nv; }
  vec2 q = vUv;
  vec2 dx = dFdx(q) * 0.125, dy = dFdy(q) * 0.125;
  dx.y = -dx.y; dy.y = -dy.y;
  if (vK.w < 0.5) {
    /* parallax: two steps towards the true depth */
    vec2 slope = vec2(dot(V, vT), dot(V, vB)) / max(nv, 0.35) * 0.30;
    float h = textureGrad(tMarks2, at(q), dx, dy).g - 0.5;
    q = vUv + slope * h;
    h = textureGrad(tMarks2, at(q), dx, dy).g - 0.5;
    q = vUv + slope * h;
  }
  if (max(abs(q.x), abs(q.y)) > 1.0) discard;
  vec4 m = textureGrad(tMarks, at(q), dx, dy);
  float bright = textureGrad(tMarks2, at(q), dx, dy).r;
  if (m.a < 0.01) discard;
  vec2 n2 = m.xy * 2.0 - 1.0;
  vec3 n = normalize(vT * n2.x + vB * n2.y + N * sqrt(max(1.0 - dot(n2, n2), 0.05)));
  Light l = lightAt(vP + N * 0.05);
  addFlashes(l, vP + N * 0.03);
  vec3 kd, ke = keyAt(vP, kd);
  vec3 col;
  float a = m.a * vK.z;
  vec3 R = reflect(-V, n);
  if (vK.w > 0.5) {
    /* glass: cracks gather light from everywhere; the crushed middle is white */
    vec3 e = l.c * 1.3 + abs(l.x) * 0.5 + abs(l.y) * 0.5 + ke * 0.12;
    float tw = 0.45 + 0.75 * pow(abs(dot(n, normalize(V + vec3(0.3, 0.5, 0.2)))), 3.0);
    col = e * (0.30 + 0.9 * bright) * tw + lamps(vP, R, 0.16) * bright * 0.5;
    a *= 0.55 * bright + 0.25;
    oColor = vec4(toScene(col * fogAt(dist)) * a, a * 0.55);
    return;
  }
  float tone = m.z;
  vec3 alb = tone < 0.5 ? vCol.rgb * (tone * 2.0) : mix(vCol.rgb, vec3(0.20) + vCol.rgb * 0.85, tone * 2.0 - 1.0);
  float hollow = sat(0.25 + tone * 1.6);
  a *= mix(0.16, 1.0, smoothstep(0.06, 0.34, abs(tone - 0.5) * 2.0 + bright * 0.35 + length(n2) * 0.25));
  vec3 e = (shine(l, n) + ke * max(dot(n, kd), 0.0) * 0.8) * hollow;
  col = alb * e * (1.0 + bright * 0.5);
  col += hot(vec3(1.0, 0.30, 0.06), vGlow * sat(1.2 - length(q) * 2.2)) * 7.0;
  oColor = vec4(toScene(col * fogAt(dist)) * a, a);
}
`;

const _n = new Vector3();
const _t = new Vector3();
const _b = new Vector3();
const _l = new Vector3();
const _q = new Quaternion();

/** Where a face ends around a point on it: metres to the left, right, bottom and top edge, along t and b. */
interface Room {
  l: number;
  r: number;
  d: number;
  u: number;
}

export class Decals {
  readonly pool: Pool;
  private boxes: readonly BoxCollider[] = [];
  private readonly room: Room = { l: 9, r: 9, d: 9, u: 9 };

  constructor(private readonly env: Env, tex: FxTextures, capacity: number, private readonly rng: Rng, linear: boolean) {
    const mat = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-decals', vertexShader: VS, fragmentShader: FS,
      uniforms: { ...env.u, tMarks: { value: tex.marks }, tMarks2: { value: tex.marks2 } }, defines: linear ? { HDR_LINEAR: 1 } : {},
      depthWrite: false, transparent: true, side: DoubleSide,
      blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor, blendSrcAlpha: ZeroFactor, blendDstAlpha: OneFactor,
    });
    this.pool = new Pool(quad(), capacity, LAYOUT, mat, env.render.scene, 2);
  }

  loadLevel(l: LevelData): void {
    this.boxes = l.colliders;
  }

  /**
   * Finds the static face under p. Fills _t (level right along the face), _b and `room`; false when p is not on one
   * (a prop, a gate, something that may move away).
   */
  private face(p: Vector3, n: Vector3): boolean {
    let found = false;
    let best = 0.035;
    for (const c of this.boxes) {
      _l.set(p.x - c.c[0], p.y - c.c[1], p.z - c.c[2]);
      _n.copy(n);
      if (c.q) {
        _q.set(-c.q[0], -c.q[1], -c.q[2], c.q[3]);
        _l.applyQuaternion(_q);
        _n.applyQuaternion(_q);
      }
      const ax: number = Math.abs(_n.x) > 0.8 ? 0 : Math.abs(_n.y) > 0.8 ? 1 : Math.abs(_n.z) > 0.8 ? 2 : -1;
      if (ax < 0) continue;
      const at = ax === 0 ? _l.x : ax === 1 ? _l.y : _l.z;
      const side = (ax === 0 ? _n.x : ax === 1 ? _n.y : _n.z) > 0 ? 1 : -1;
      const off = Math.abs(at * side - c.h[ax]!);
      if (off > best) continue;
      const i = ax === 0 ? 2 : 0;
      const j = ax === 1 ? 2 : 1;
      const u = i === 0 ? _l.x : _l.z;
      const v = j === 1 ? _l.y : _l.z;
      if (Math.abs(u) > c.h[i]! + 0.02 || Math.abs(v) > c.h[j]! + 0.02) continue;
      best = off + 1e-4;
      found = true;
      // World axes of the face: t along local i, b = n x t.
      _t.set(i === 0 ? 1 : 0, 0, i === 2 ? 1 : 0);
      if (c.q) {
        _q.set(c.q[0], c.q[1], c.q[2], c.q[3]);
        _t.applyQuaternion(_q);
      }
      _b.crossVectors(n, _t);
      // Which way b runs along local j.
      const up = j === 1 ? _l.set(0, 1, 0) : _l.set(0, 0, 1);
      if (c.q) up.applyQuaternion(_q);
      const s = _b.dot(up) > 0 ? 1 : -1;
      this.room.l = c.h[i]! + u;
      this.room.r = c.h[i]! - u;
      this.room.d = c.h[j]! + v * s;
      this.room.u = c.h[j]! - v * s;
    }
    return found;
  }

  private write(s: MarkSpec, p: Vector3, n: Vector3, tint: readonly number[], size: number, turn: number, wait: number, kind: number): number {
    const { rng, pool, env, room } = this;
    const born = env.now + wait;
    const o = pool.slot(born + s.life);
    const a = pool.a;
    const cell = s.cells[rng.int(s.cells.length)]!;
    a[o] = p.x; a[o + 1] = p.y; a[o + 2] = p.z; a[o + 3] = born;
    a[o + 4] = _t.x; a[o + 5] = _t.y; a[o + 6] = _t.z; a[o + 7] = size;
    a[o + 8] = n.x; a[o + 9] = n.y; a[o + 10] = n.z; a[o + 11] = cell;
    // A turned picture needs a larger card: its corners reach 1.42 out, but the content keeps inside the circle.
    a[o + 12] = Math.min(1, Math.max(0, room.l / size)); a[o + 13] = Math.min(1, Math.max(0, room.r / size));
    a[o + 14] = Math.min(1, Math.max(0, room.d / size)); a[o + 15] = Math.min(1, Math.max(0, room.u / size));
    a[o + 16] = tint[0]!; a[o + 17] = tint[1]!; a[o + 18] = tint[2]!; a[o + 19] = turn;
    a[o + 20] = s.life; a[o + 21] = s.grow; a[o + 22] = s.glow; a[o + 23] = kind;
    return o;
  }

  /** Marks a static face. Returns false when there is none there. */
  mark(s: MarkSpec, p: Vector3, n: Vector3, tint: readonly number[], scale = 1, turn: number | null = null, wait = 0): boolean {
    if (!this.face(p, n)) return false;
    const { rng } = this;
    this.write(s, p, n, tint, rng.range(s.size[0]!, s.size[1]!) * scale, turn ?? (s.upright ? 0 : rng.next() * 6.2832), wait, 0);
    return true;
  }

  /** Cracks on a pane; t, b and the reach come from the pane. Returns the slot so it can go when the pane goes. */
  onGlass(s: MarkSpec, p: Vector3, n: Vector3, t: Vector3, l: number, r: number, d: number, u: number, size: number): number {
    _t.copy(t);
    this.room.l = l; this.room.r = r; this.room.d = d; this.room.u = u;
    return this.write(s, p, n, [1, 1, 1], size, this.rng.next() * 6.2832, 0, 1);
  }
  resize(slot: number, size: number, l: number, r: number, d: number, u: number): void {
    const a = this.pool.a;
    a[slot + 7] = size;
    a[slot + 12] = Math.min(1, l / size); a[slot + 13] = Math.min(1, r / size); a[slot + 14] = Math.min(1, d / size); a[slot + 15] = Math.min(1, u / size);
    this.pool.touch();
  }
  remove(slot: number): void {
    this.pool.a[slot + 20] = 0;
    this.pool.touch();
  }
}
