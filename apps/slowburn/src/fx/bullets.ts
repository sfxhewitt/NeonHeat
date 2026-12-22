/**
 * Every round in the air. At full speed a tracer; in Slowburn a small comet with a white-hot slug, a tapering tail and a
 * corkscrew of vapour that stays where it was made and lingers after the hit. The Runner's are cyan-white and slim, theirs
 * fat, orange-red, with a beating glow and a faint line of where they are going, so they can be dodged. One draw call.
 */
import { AddEquation, BufferAttribute, BufferGeometry, CustomBlending, DoubleSide, GLSL3, OneFactor, ShaderMaterial } from 'three';
import type { BulletView } from '../core/contracts';
import type { Env } from './env';
import type { Distort } from './distort';
import { FRAG, VERT } from './glsl';
import { Pool, type Layout } from './pool';
import { cfg, type TracerSpec } from './config';

const LAYOUT: Layout = [['aP', 4], ['aD', 4], ['aC', 4], ['aW', 4]];
const MAX = 112;
const GHOSTS = 40;

const VS = VERT + /* glsl */ `
in vec3 part; /* corner x, y, which card: 0 tail, 1 head, 2 path ahead */
in vec4 aP;   /* nose, tail length */
in vec4 aD;   /* direction, metres flown */
in vec4 aC;   /* hue, brightness */
in vec4 aW;   /* slug radius, theirs (0/1) , life left (ghosts fade), seed */
out vec2 vQ;
out vec3 vClip;
flat out vec4 vCol;
flat out vec4 vK;   /* card, theirs, left, seed */
flat out vec4 vL;   /* length, half width, slug radius, flown */
flat out float vFine;
void main() {
  if (aW.z <= 0.0 || (aW.z < 1.0 && part.z > 0.5)) GONE
  vec3 p = aP.xyz, D = aD.xyz, to = cameraPosition - p;
  float dist = length(to), len = aP.w, wide, bright = aC.a * fogAt(dist);
  to /= dist;
  vec3 w;
  if (part.z < 0.5 || part.z > 1.5) {
    float l = part.z < 0.5 ? len : 2.6;
    if (part.z > 1.5 && (aW.y < 0.5 || uBurn < 0.05)) GONE
    vec3 mid = p + D * (part.z < 0.5 ? -len * 0.5 : l * 0.5), v = normalize(cameraPosition - mid);
    vec3 s = cross(D, v);
    float sl = length(s);
    if (sl < 0.004) GONE
    s /= sl;
    wide = part.z < 0.5 ? mix(aW.x * 1.6, 0.055 + aW.x * 1.2, uBurn) : 0.012;
    float fat = max(1.0, uPx * dist * 1.1 / (part.z < 0.5 ? aW.x : wide));
    wide *= fat;
    bright /= pow(fat, 0.8);
    w = mid + s * (part.x * wide) + D * (part.y * l * 0.5);
    vL = vec4(l, wide, aW.x * fat, aD.w);
  } else {
    float least = uPx * dist * (aW.y > 0.5 ? 11.0 : 5.0);
    wide = max(aW.x * mix(4.5, 6.5, uBurn), least);
    w = p + (camX() * part.x + camY() * part.y) * wide;
    vL = vec4(1.0, wide, max(aW.x, least * 0.16), aD.w);
  }
  vFine = smoothstep(7.0, 16.0, 0.182 / (uPx * dist));
  gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.0);
  vClip = gl_Position.xyw;
  vQ = part.xy;
  vCol = vec4(aC.rgb, bright * smoothstep(0.10, 0.5, dist));
  vK = vec4(part.z, aW.y, aW.z, aW.w);
}
`;
const FS = FRAG + /* glsl */ `
in vec2 vQ;
in vec3 vClip;
flat in vec4 vCol;
flat in vec4 vK;
flat in vec4 vL;
flat in float vFine;
void main() {
  float gap = behind(vClip) - vClip.z, seen = smoothstep(-0.03, 0.02, gap), i = 0.0, h = 1.0;
  vec3 extra = vec3(0.0);
  float left = vK.z;
  if (vK.x < 0.5) {
    float back = (0.5 - vQ.y * 0.5) * vL.x, t = back / vL.x;
    float x = vQ.x * vL.y, slug = vL.z;
    float w = slug * mix(1.0, 0.12, pow(t, 0.55));
    float core = exp(-x * x / (w * w) * 2.2);
    float haze = exp(-x * x / (w * w * 9.0 + 1e-6)) * 0.16;
    float along = pow(1.0 - t, 1.7) * smoothstep(0.0, slug * 0.6, back);
    i = (core * 0.85 + haze) * along * (left < 1.0 ? 0.0 : 1.0);
    h = sat(0.18 + 0.95 * core * pow(1.0 - t, 2.2));
    /* two threads of vapour wound round the path, fixed in the world */
    float turns = (vL.w - back) * 6.2832 * 5.5, reach = vL.y * 0.62 * smoothstep(0.0, 0.5, back) * mix(1.0, 1.35, 1.0 - left);
    float air = uBurn * vFine * exp(-back * 0.75) * smoothstep(0.02, 0.16, back) * smoothstep(1.0, 0.8, t) * left * left;
    vec4 g = texture(tGrain, vec2(x * 3.0, (vL.w - back) * 0.45) + vK.w);
    for (int k = 0; k < 2; k++) {
      float a = turns + float(k) * PI, xh = sin(a) * reach, front = 0.62 + 0.38 * cos(a);
      float th = 0.0022 + 0.0035 * back + 0.004 * (1.0 - left);
      extra += vCol.rgb * exp(-(x - xh) * (x - xh) / (th * th)) * front * air * smoothstep(0.30, 0.75, g.g) * 0.42;
    }
    extra += vCol.rgb * air * exp(-x * x / (reach * reach + 1e-5) * 1.6) * 0.055 * (0.4 + g.r);
  } else if (vK.x < 1.5) {
    float r = length(vQ) * vL.y, s = vL.z;
    float ball = exp(-r * r / (s * s) * 1.6), halo = exp(-r / (s * 1.5)) * 0.10;
    i = ball * 1.5 + halo;
    h = sat(0.15 + ball * 1.3);
    if (vK.y > 0.5) {
      /* theirs: a fat ember with a broad glow that beats, so it reads against anything and never looks like ours */
      float R = vL.y * (0.40 + 0.05 * sin(uNow * 60.0 + vK.w * 20.0));
      extra += vCol.rgb * exp(-r * r / (R * R)) * mix(0.05, 0.13, uBurn);
    }
    i *= smoothstep(1.0, 0.55, length(vQ));
    extra *= smoothstep(1.0, 0.85, length(vQ));
  } else {
    float y = vQ.y * 0.5 + 0.5, dash = smoothstep(0.15, 0.45, abs(fract(y * 13.0 - uNow * 6.0) - 0.5));
    i = exp(-vQ.x * vQ.x * 5.0) * pow(1.0 - y, 2.0) * smoothstep(0.0, 0.05, y) * 0.05 * uBurn * dash;
    h = 0.45;
  }
  oColor = vec4((hot(vCol.rgb, h) * i + extra) * vCol.a * seen, 0.0);
}
`;

interface Ghost {
  x: number; y: number; z: number;
  dx: number; dy: number; dz: number;
  len: number; flown: number; born: number; r: number; hero: boolean;
  spec: TracerSpec;
}

export class Bullets {
  readonly pool: Pool;
  private readonly was: Float32Array; // per bullet: active, flown, x, y, z, dx, dy, dz, hero
  private readonly kinds: (TracerSpec | null)[];
  private readonly ghosts: Ghost[] = [];
  private nextGhost = 0;
  private lit = 0;
  private last = 0;

  constructor(private readonly env: Env, private readonly distort: Distort) {
    const g = new BufferGeometry();
    const p: number[] = [];
    const ix: number[] = [];
    for (let k = 0; k < 3; k++) {
      p.push(-1, -1, k, 1, -1, k, 1, 1, k, -1, 1, k);
      ix.push(k * 4, k * 4 + 1, k * 4 + 2, k * 4, k * 4 + 2, k * 4 + 3);
    }
    g.setAttribute('part', new BufferAttribute(new Float32Array(p), 3));
    g.setIndex(ix);
    const mat = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-bullets', vertexShader: VS, fragmentShader: FS, uniforms: { ...env.u },
      depthTest: false, depthWrite: false, transparent: true, side: DoubleSide, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneFactor,
    });
    this.pool = new Pool(g, MAX, LAYOUT, mat, env.render.fxScene, 40, 0, MAX);
    this.was = new Float32Array(256 * 9);
    this.kinds = Array.from({ length: 256 }, () => null);
    const any = cfg.tracers.twins!;
    for (let i = 0; i < GHOSTS; i++) this.ghosts.push({ x: 0, y: 0, z: 0, dx: 0, dy: 0, dz: 1, len: 0, flown: 0, born: -99, r: 0.01, hero: true, spec: any });
  }

  clear(): void {
    this.was.fill(0);
    for (const g of this.ghosts) g.born = -99;
    this.last = 0;
  }

  private put(x: number, y: number, z: number, dx: number, dy: number, dz: number, len: number, flown: number, s: TracerSpec, hero: boolean, left: number, seed: number): void {
    if (this.lit >= MAX) return;
    const a = this.pool.a;
    const o = this.lit++ * this.pool.stride;
    a[o] = x; a[o + 1] = y; a[o + 2] = z; a[o + 3] = Math.max(len, 0.01);
    a[o + 4] = dx; a[o + 5] = dy; a[o + 6] = dz; a[o + 7] = flown;
    a[o + 8] = s.hue[0]!; a[o + 9] = s.hue[1]!; a[o + 10] = s.hue[2]!; a[o + 11] = s.bright;
    a[o + 12] = s.radius; a[o + 13] = hero ? 0 : 1; a[o + 14] = left; a[o + 15] = seed;
  }

  update(list: readonly BulletView[]): void {
    const { env, was, distort } = this;
    const burn = env.burn;
    this.lit = 0;
    distort.begin();
    const n = Math.min(list.length, 256);
    for (let i = 0; i < n; i++) {
      const b = list[i]!;
      const w = i * 9;
      const flown = b.age * b.speed;
      // Gone, or already somebody else's slot: leave the vapour hanging.
      if (was[w]! > 0 && (!b.active || flown < was[w + 1]! - 1e-3)) this.leave(w, i);
      if (!b.active) {
        was[w] = 0;
        continue;
      }
      const s = cfg.tracers[b.weapon] ?? cfg.tracers[b.hero ? 'twins' : 'gunner']!;
      this.kinds[i] = s;
      was[w] = 1; was[w + 1] = flown;
      was[w + 2] = b.pos.x; was[w + 3] = b.pos.y; was[w + 4] = b.pos.z;
      was[w + 5] = b.dir.x; was[w + 6] = b.dir.y; was[w + 7] = b.dir.z; was[w + 8] = b.hero ? 1 : 0;
      const len = Math.min(flown, s.tail[0]! + (s.tail[1]! - s.tail[0]!) * burn);
      this.put(b.pos.x, b.pos.y, b.pos.z, b.dir.x, b.dir.y, b.dir.z, len, flown, s, b.hero, 1, (i * 0.37) % 1);
      if (burn > 0.02 && s.wake > 0) this.bend(b.pos.x, b.pos.y, b.pos.z, b.dir.x, b.dir.y, b.dir.z, Math.min(flown, 1.9), flown, s.wake * burn);
    }
    for (const g of this.ghosts) {
      const t = (env.now - g.born) / cfg.linger;
      if (t < 0 || t >= 1) continue;
      this.put(g.x, g.y, g.z, g.dx, g.dy, g.dz, g.len, g.flown, g.spec, g.hero, Math.min(0.999, 1 - t), 0.5);
      this.bend(g.x, g.y, g.z, g.dx, g.dy, g.dz, Math.min(g.len, 1.9), g.flown, g.spec.wake * burn * (1 - t) * (1 - t));
    }
    distort.end();
    const { a, stride } = this.pool;
    for (let i = this.lit; i < this.last; i++) a[i * stride + 14] = 0;
    this.pool.front(Math.max(this.lit, this.last), this.lit > 0);
    this.last = this.lit;
  }

  private bend(x: number, y: number, z: number, dx: number, dy: number, dz: number, len: number, flown: number, k: number): void {
    const e = this.env.eye;
    if (len < 0.05 || k <= 0.002 || (x - e.x) ** 2 + (y - e.y) ** 2 + (z - e.z) ** 2 > 260) return;
    this.distort.wake(x - dx * len, y - dy * len, z - dz * len, dx * len, dy * len, dz * len, 0.085, k, flown);
  }

  private leave(w: number, i: number): void {
    if (this.env.burn < 0.15) return;
    const { was } = this;
    const s = this.kinds[i];
    if (!s) return;
    const g = this.ghosts[this.nextGhost]!;
    this.nextGhost = (this.nextGhost + 1) % GHOSTS;
    g.x = was[w + 2]!; g.y = was[w + 3]!; g.z = was[w + 4]!;
    g.dx = was[w + 5]!; g.dy = was[w + 6]!; g.dz = was[w + 7]!;
    g.flown = was[w + 1]!;
    g.len = Math.min(g.flown, s.tail[1]!);
    g.born = this.env.now;
    g.spec = s;
    g.hero = was[w + 8]! > 0;
  }
}
