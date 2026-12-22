/**
 * Sparks, embers, glitter and drops: streaks drawn from where a particle is to where it was a moment ago. White-hot at
 * the head, cooling through their own colour, bouncing once or twice off the floor stored at birth. Drops of water are
 * little lenses instead: they show the light behind them upside down. One draw call.
 */
import { AddEquation, CustomBlending, DoubleSide, GLSL3, OneFactor, OneMinusSrcAlphaFactor, ShaderMaterial } from 'three';
import type { Env } from './env';
import { DROP, FRAG, VERT } from './glsl';
import { landing, heightAt, speedAt } from './flight';
import { Pool, type Layout } from './pool';
import { ribbon } from './shapes';
import type { Rng } from '../core/math';
import type { SparkSpec } from './config';

const LAYOUT: Layout = [['aP', 4], ['aV', 4], ['aC', 4], ['aM', 4], ['aB', 4]];
export const KIND: Record<SparkSpec['kind'], number> = { spark: 0, drop: 1, glitter: 2, ember: 3 };
const BOUNCE = { up: 0.36, along: 0.58 };

const VS = VERT + /* glsl */ `
in vec2 corner;
in vec4 aP; /* birth place and time */
in vec4 aV; /* velocity, life */
in vec4 aC; /* hue, brightness */
in vec4 aM; /* half width, streak seconds, drag, gravity */
in vec4 aB; /* first landing, second landing after it, floor, kind + seed */
out vec3 vS;          /* along, across, length: in half widths */
out vec3 vClip;
flat out vec4 vCol;   /* hue, brightness */
flat out vec2 vKind;  /* kind, heat */
flat out float vPix;  /* radius on screen */
flat out vec4 vTurn;  /* screen direction of across and along */
flat out vec3 vC; flat out vec3 vX; flat out vec3 vY; flat out vec3 vZ;
vec3 place(float t, out float rest) {
  vec3 v; float hops;
  return tumble(aP.xyz, aV.xyz, aM.z, aM.w, t, aB.x, aB.y, vec2(${BOUNCE.up}, ${BOUNCE.along}), aB.z, v, rest, hops);
}
void main() {
  float age = uNow - aP.w, n = age / aV.w;
  if (n < 0.0 || n >= 1.0) GONE
  float kind = floor(aB.w), seed = fract(aB.w) * 97.0;
  float rest, r2;
  float back = min(age, aM.y * mix(1.0, 0.5, uBurn));
  vec3 p = place(age, rest), q = place(age - back, r2);
  float bright = aC.a, wid = aM.x, heat = 1.0;
  if (kind > 2.5) {
    /* embers wander on the warm air and breathe */
    vec3 h = h31(seed) * 6.28;
    vec3 sway = vec3(sin(age * 1.7 + h.x) + 0.5 * sin(age * 4.1 + h.y), 0.6 * sin(age * 2.3 + h.z), cos(age * 1.9 + h.y) + 0.5 * cos(age * 3.7 + h.x)) * 0.12 * sat(age * 1.5);
    p += sway; q += sway;
    bright *= 0.55 + 0.45 * sin(age * (5.0 + h.x) + h.z * 3.0);
    heat = (1.0 - n * 0.55) * smoothstep(0.0, 0.04, n) * smoothstep(1.0, 0.75, n);
  } else if (kind > 1.5) {
    /* glitter: a sliver of glass that flashes when it faces a lamp */
    float spin = age * (9.0 + 22.0 * h11(seed)) * (1.0 - 0.93 * rest) + seed;
    float f = pow(abs(sin(spin)), 14.0) + 0.6 * pow(abs(cos(spin * 0.73 + 1.3)), 22.0);
    bright *= 0.05 + f;
    heat = smoothstep(1.0, 0.7, n);
  } else if (kind < 0.5) {
    heat = pow(1.0 - n, 0.75) * (1.0 - 0.35 * h11(seed + floor(age * 60.0)) * n);
    bright *= heat;
    wid *= 0.55 + 0.45 * (1.0 - n);
  } else heat = smoothstep(1.0, 0.8, n);

  vec3 w = cameraPosition - p;
  float dist = length(w);
  w /= dist;
  vec3 d = p - q;
  vec3 side = cross(d, w);
  float s = length(side);
  side = s > 1e-6 ? side / s : camX();
  vec3 up = cross(w, side);
  /* never thinner than a pixel: widen and dim instead of flickering */
  float px = uPx * dist, fat = max(1.0, 0.8 * px / wid);
  wid *= fat;
  bright /= kind > 0.5 && kind < 1.5 ? 1.0 : pow(fat, 1.3);
  float L = max(dot(d, up), 0.0) / wid;
  vec3 pos = mix(q, p, corner.x) + (up * (corner.x * 2.0 - 1.0) + side * corner.y) * wid;
  gl_Position = projectionMatrix * viewMatrix * vec4(pos, 1.0);
  vClip = gl_Position.xyw;
  vS = vec3(corner.x * (L + 2.0) - 1.0, corner.y, L);
  vCol = vec4(aC.rgb, bright * fogAt(dist) * smoothstep(0.12, 0.45, dist));
  vKind = vec2(kind, heat);
  vC = vX = vY = vZ = vec3(0.0);
  vPix = wid / px;
  vTurn = vec4(dot(side, camX()), dot(side, camY()), dot(up, camX()), dot(up, camY()));
  if (kind > 0.5 && kind < 2.5) {
    Light l = lightAt(p);
    vec3 kd, ke = keyAt(p, kd);
    addLamp(l, kd, ke * 0.5);
    addFlashes(l, p);
    if (kind < 1.5) {
      l = inFrame(l, camX(), camY(), w);
      vC = l.c; vX = l.x; vY = l.y; vZ = l.z;
    } else vCol.rgb *= 0.35 + 1.6 * (l.c + 0.5 * abs(l.y));
  }
}
`;

const FS = FRAG + DROP + /* glsl */ `
in vec3 vS;
in vec3 vClip;
flat in vec4 vCol;
flat in vec2 vKind;
flat in float vPix;
flat in vec4 vTurn;
flat in vec3 vC; flat in vec3 vX; flat in vec3 vY; flat in vec3 vZ;
void main() {
  float over = vS.x - clamp(vS.x, 0.0, vS.z);
  float d2 = over * over + vS.y * vS.y;
  if (d2 > 1.0) discard;
  float seen = smoothstep(-0.02, 0.03, behind(vClip) - vClip.z);
  float along = vS.z > 0.01 ? sat(vS.x / vS.z) : 1.0;
  if (vKind.x > 0.5 && vKind.x < 1.5) {
    vec4 c = dropLook(vTurn.xy * vS.y + vTurn.zw * over, Light(vC, vX, vY, vZ), vPix);
    float o = c.a * vCol.a * vKind.y * seen;
    oColor = vec4(c.rgb * vCol.rgb * o, o * 0.42);
    return;
  }
  float core = exp(-d2 * 7.0), halo = exp(-d2 * 2.2) * 0.16;
  float tail = vKind.x < 0.5 ? mix(0.06, 1.0, along * along) : 1.0;
  float i = (core + halo) * smoothstep(1.0, 0.6, d2) * tail;
  vec3 c = hot(vCol.rgb, sat(0.42 + 0.80 * vKind.y * core * tail)) * (i * vCol.a * seen);
  if (vKind.x > 1.5 && vKind.x < 2.5) c = vCol.rgb * (i * vCol.a * seen * vKind.y);
  oColor = vec4(c, 0.0);
}
`;

export class Sparks {
  readonly pool: Pool;
  constructor(private readonly env: Env, capacity: number, private readonly rng: Rng) {
    const mat = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-sparks', vertexShader: VS, fragmentShader: FS, uniforms: { ...env.u },
      depthTest: false, depthWrite: false, transparent: true, side: DoubleSide,
      blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor,
    });
    this.pool = new Pool(ribbon(), capacity, LAYOUT, mat, env.render.fxScene, 20);
  }

  /** One particle. `floor` = height it bounces on. */
  emit(s: SparkSpec, x: number, y: number, z: number, vx: number, vy: number, vz: number, floor: number, wait = 0, tint: readonly number[] | null = null, scale = 1): void {
    const { rng, pool, env } = this;
    const life = rng.range(s.life[0], s.life[1]);
    const born = env.now + wait;
    const o = pool.slot(born + life);
    const a = pool.a;
    const w = rng.range(s.width[0], s.width[1]) * scale;
    const k = Math.max(0.02, s.drag * (0.75 + 0.5 * rng.next()));
    const g = s.gravity;
    const fl = floor + w * 0.6;
    const t1 = s.bounce ? landing(y, vy, k, g, fl) : 99;
    let t2 = 99;
    if (t1 < life) {
      const up = Math.abs(speedAt(vy, k, g, t1)) * BOUNCE.up;
      t2 = landing(fl, up, k, g, fl);
      if (heightAt(fl, up, k, g, t2 * 0.5) < fl) t2 = 0.001;
    }
    a[o] = x; a[o + 1] = y; a[o + 2] = z; a[o + 3] = born;
    a[o + 4] = vx; a[o + 5] = vy; a[o + 6] = vz; a[o + 7] = life;
    const h = tint ?? s.hue;
    a[o + 8] = h[0]!; a[o + 9] = h[1]!; a[o + 10] = h[2]!; a[o + 11] = s.bright * (0.6 + 0.8 * rng.next());
    a[o + 12] = w; a[o + 13] = s.streak; a[o + 14] = k; a[o + 15] = g;
    a[o + 16] = t1; a[o + 17] = t2; a[o + 18] = fl; a[o + 19] = KIND[s.kind] + rng.next() * 0.98;
  }
}
