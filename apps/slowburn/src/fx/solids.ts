/**
 * Everything small, hard and flying: chips, splinters, plates, shards of chrome, paper, cartridge cases. One drum-shaped
 * mesh that the vertex shader reshapes per piece, thrown once and then flown in closed form: tumble, bounce, settle flat.
 * Drawn in the lit world with the probe volume, the guns' own flashes and mirror glints of the neon. One draw call.
 */
import { GLSL3, NoBlending, ShaderMaterial } from 'three';
import type { Env } from './env';
import { FRAG, VERT } from './glsl';
import { landing, speedAt } from './flight';
import { Pool, type Layout } from './pool';
import { drum, RINGS } from './shapes';
import type { Rng } from '../core/math';
import type { SolidSpec } from './config';

const LAYOUT: Layout = [['aP', 4], ['aV', 4], ['aS', 4], ['aR', 4], ['aC', 4], ['aB', 4], ['aQ', 4]];
export const FORM: Record<SolidSpec['form'], number> = { chip: 0, plank: 1, plate: 2, card: 3, brass: 4, shell: 5 };

const VS = VERT + /* glsl */ `
in vec3 peg;
in vec4 aP; /* birth place and time */
in vec4 aV; /* velocity, life */
in vec4 aS; /* half sizes x, y (long axis), z, form */
in vec4 aR; /* tumble axis, speed */
in vec4 aC; /* albedo, metal (0..1) + 2 * glow */
in vec4 aB; /* first landing, second after it, floor, seed */
in vec4 aQ; /* drag, gravity, bounce, keep */
out vec3 vP;
out vec3 vN;
flat out vec4 vCol;
flat out vec4 vLook; /* smooth normals 0/1, roughness, glow, fade */
flat out vec3 vC; flat out vec3 vX; flat out vec3 vY; flat out vec3 vZ;
out vec2 vSkin;      /* along, form detail */

void main() {
  float age = uNow - aP.w;
  if (age < 0.0 || age >= aV.w) GONE
  int form = int(aS.w + 0.5);
  float seed = aB.w, ang = peg.x * 6.2831853, ring = peg.y, t = ring / float(${RINGS - 1});
  vec3 v, h = h31(seed * 91.7), q, n;
  float rest, hops;
  vec3 at = tumble(aP.xyz, aV.xyz, aQ.x, aQ.y, age, aB.x, aB.y, aQ.zw, aB.z, v, rest, hops);

  /* shape, in its own axes: y is the long one */
  vec2 rim = vec2(cos(ang), sin(ang)) * peg.z;
  float y = t * 2.0 - 1.0;
  vec2 cap = ring < 0.5 || ring > ${(RINGS - 1.5).toFixed(1)} ? vec2(0.82) : vec2(1.0);
  vLook = vec4(0.0, 0.75, 0.0, 1.0);
  if (form == 0) {
    /* a lump of stone: a squashed ball with every corner knocked about */
    float k = h11(peg.x * 53.0 + ring * 7.1 + seed * 31.0), r = sqrt(max(1.0 - y * y * 0.86, 0.0));
    q = vec3(rim.x * r, y * (0.8 + 0.4 * h.x), rim.y * r) * (0.68 + 0.56 * k);
    n = vec3(0.0, 1.0, 0.0);
  } else if (form == 1) {
    /* a torn plank: square in section, both ends splintered along the grain */
    vec2 s = sign(rim) * min(abs(rim) * 1.42, 1.0);
    float k = h11(peg.x * 37.0 + seed * 19.0 + (t > 0.5 ? 5.0 : 0.0));
    q = vec3(s.x, y, s.y);
    if (abs(y) > 0.6 && peg.z > 0.5) q.y += sign(y) * (k - 0.35) * 0.55;
    q.xz *= abs(y) > 0.6 ? 0.55 + 0.45 * k : 1.0;
    n = vec3(0.0, 1.0, 0.0);
    vLook.y = 0.7;
  } else if (form == 2) {
    /* a bent plate with a broken outline */
    float k = 0.62 + 0.5 * h11(peg.x * 29.0 + seed * 23.0);
    q = vec3(rim.x * k, y, rim.y * k);
    q.y += (q.x * q.x - 0.35) * (h.y - 0.3) * 6.0;
    n = vec3(0.0, 1.0, 0.0);
    q.xz *= cap;
    vLook.y = 0.32;
  } else if (form == 3) {
    vec2 s = sign(rim) * min(abs(rim) * 1.42, 1.0);
    q = vec3(s.x, y, s.y);
    float curl = sin(s.y * 1.7 + age * 3.0 + seed * 9.0) * 0.18 + s.x * s.x * 0.22 * (h.y - 0.4);
    q.y += curl / max(aS.y / aS.x, 0.02) * (1.0 - rest);
    n = vec3(0.0, 1.0, 0.0);
    vLook.y = 0.9;
  } else {
    /* a cartridge case: rim, groove, body, open mouth */
    float r = ring < 0.5 ? 1.12 : ring < 1.5 ? 1.12 : ring < 2.5 ? 0.98 : ring < 3.5 ? 0.96 : form == 4 ? 0.8 : 0.94;
    float yy = ring < 0.5 ? -1.0 : ring < 1.5 ? -0.86 : ring < 2.5 ? -0.8 : ring < 3.5 ? 0.62 : 1.0;
    q = vec3(rim.x * r, peg.z > 0.5 ? yy : (ring < 0.5 ? -1.0 : 0.2), rim.y * r);
    n = peg.z > 0.5 ? normalize(vec3(rim.x, ring < 0.5 ? -0.9 : 0.0, rim.y)) : vec3(0.0, -1.0, 0.0);
    vLook = vec4(1.0, 0.24, 0.0, 1.0);
  }
  vSkin = vec2(y, float(form));
  q *= aS.xyz;

  /* tumble in the air, then roll over to lie flat */
  float air = min(age, aB.x), low = max(age - aB.x, 0.0);
  float spin = aR.w * (air + low * 0.55 * (1.0 - rest * 0.5)) + seed * 6.28;
  mat3 R = turn(aR.xyz, spin);
  if (form == 3) {
    /* paper rocks like a leaf */
    float w = 2.6 + h.x * 2.0;
    R = turn(normalize(vec3(aR.x, 0.02, aR.z)), sin(age * w + seed * 20.0) * 0.9 * (1.0 - rest)) * turn(vec3(0.0, 1.0, 0.0), aR.w * 0.35 * air + seed * 6.28);
    at.xz += vec2(sin(age * w + seed * 20.0), cos(age * w * 0.8 + seed * 11.0)) * 0.10 * sat(age * 1.4) * (1.0 - rest);
    at.x += (uWind.x) * min(age, aB.x) * 0.3;
    at.z += (uWind.y) * min(age, aB.x) * 0.3;
  }
  vec3 w = R * q, m = R * n;
  /* the way it ends up: smallest side down, turned any way round */
  if (rest > 0.0) {
    mat3 F = turn(vec3(0.0, 1.0, 0.0), seed * 40.0);
    if (form == 1 || form >= 4) F = F * mat3(0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0);  /* long axis along the floor */
    float k = smoothstep(0.0, 1.0, rest);
    w = mix(w, F * q, k);
    m = mix(m, F * n, k);
  }
  float lie = form == 1 ? aS.z : form >= 4 ? aS.x * 1.1 : form == 0 ? aS.y * 0.55 : aS.y;
  at.y = max(at.y, aB.z + lie * mix(1.0, 1.0, rest));
  float gone = smoothstep(aV.w, aV.w - 0.8, age);
  w = w * mix(0.2, 1.0, gone) + at;
  w.y -= (1.0 - gone) * lie;
  gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.0);
  vP = w;
  vN = m;
  float metal = mod(aC.w, 2.0), glow = floor(aC.w * 0.5) / 8.0;
  vCol = vec4(aC.rgb, metal);
  vLook.z = glow * exp(-age * 2.2);
  if (metal > 0.5) vLook.y = min(vLook.y, 0.3);
  Light l = lightAt(at);
  addFlashes(l, at);
  vC = l.c; vX = l.x; vY = l.y; vZ = l.z;
}
`;

const FS = FRAG + /* glsl */ `
in vec3 vP;
in vec3 vN;
in vec2 vSkin;
flat in vec4 vCol;
flat in vec4 vLook;
flat in vec3 vC; flat in vec3 vX; flat in vec3 vY; flat in vec3 vZ;
void main() {
  vec3 V = cameraPosition - vP;
  float dist = length(V);
  V /= dist;
  vec3 g = normalize(cross(dFdx(vP), dFdy(vP)));
  vec3 N = vLook.x > 0.5 ? normalize(vN) : g;
  if (dot(N, V) < 0.0) N = -N;
  Light l = Light(vC, vX, vY, vZ);
  vec3 alb = vCol.rgb;
  float metal = vCol.a, rough = vLook.y;
  if (vSkin.y > 4.5) {
    /* shotgun shell: brass head, bright plastic body */
    if (vSkin.x > -0.62) { metal = 0.0; rough = 0.42; } else { alb = vec3(0.78, 0.55, 0.22); }
  }
  vec3 kd, ke = keyAt(vP, kd) * 0.65;
  vec3 diff = shine(l, N) + ke * max(dot(N, kd), 0.0);
  vec3 R = reflect(-V, N);
  float fres = pow(1.0 - max(dot(N, V), 0.0), 5.0);
  vec3 f0 = mix(vec3(0.04), alb, metal);
  vec3 F = f0 + (max(vec3(1.0 - rough), f0) - f0) * fres;
  vec3 spec = shine(l, R) * mix(0.35, 1.15, metal) + lamps(vP, R, rough * rough + 0.03) + keyGlint(vP, R, rough * rough + 0.05) * 0.5;
  vec3 col = alb * diff * (1.0 - metal) + spec * F;
  col += hot(vec3(1.0, 0.34, 0.08), vLook.z) * vLook.z * 9.0;
  col *= fogAt(dist);
  oColor = vec4(toScene(col), 1.0);
}
`;

export class Solids {
  readonly pool: Pool;
  constructor(private readonly env: Env, capacity: number, private readonly rng: Rng, linear: boolean) {
    const mat = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-solids', vertexShader: VS, fragmentShader: FS, uniforms: { ...env.u }, defines: linear ? { HDR_LINEAR: 1 } : {},
      blending: NoBlending, side: 2,
    });
    this.pool = new Pool(drum(), capacity, LAYOUT, mat, env.render.scene, 1);
  }

  emit(s: SolidSpec, x: number, y: number, z: number, vx: number, vy: number, vz: number, floor: number, wait = 0, tint: readonly number[] | null = null, scale = 1): void {
    const { rng, pool, env } = this;
    const life = rng.range(s.life[0], s.life[1]);
    const born = env.now + wait;
    const o = pool.slot(born + life);
    const a = pool.a;
    const k = Math.max(0.03, s.drag);
    const g = s.gravity;
    const size = rng.range(s.scale[0], s.scale[1]) * scale;
    const sx = s.half[0]! * size * (0.75 + 0.5 * rng.next());
    const sy = s.half[1]! * size * (0.75 + 0.5 * rng.next());
    const sz = s.half[2]! * size * (0.75 + 0.5 * rng.next());
    const t1 = landing(y, vy, k, g, floor);
    const t2 = landing(floor, Math.abs(speedAt(vy, k, g, t1)) * s.bounce, k, g, floor);
    a[o] = x; a[o + 1] = y; a[o + 2] = z; a[o + 3] = born;
    a[o + 4] = vx; a[o + 5] = vy; a[o + 6] = vz; a[o + 7] = life;
    a[o + 8] = sx; a[o + 9] = sy; a[o + 10] = s.form === 'brass' || s.form === 'shell' ? sx : sz; a[o + 11] = FORM[s.form];
    let rx = rng.next() - 0.5, ry = rng.next() - 0.5, rz = rng.next() - 0.5;
    const l = Math.hypot(rx, ry, rz) || 1;
    rx /= l; ry /= l; rz /= l;
    a[o + 12] = rx; a[o + 13] = ry; a[o + 14] = rz; a[o + 15] = s.spin * (0.4 + 1.2 * rng.next());
    const c = tint ?? s.albedo;
    const v = 1 + (rng.next() - 0.5) * s.vary;
    a[o + 16] = c[0]! * v; a[o + 17] = c[1]! * v; a[o + 18] = c[2]! * v; a[o + 19] = s.metal + 2 * Math.round(s.glow * 8);
    a[o + 20] = t1; a[o + 21] = Math.max(t2, 1e-3); a[o + 22] = floor; a[o + 23] = rng.next();
    a[o + 24] = k; a[o + 25] = g; a[o + 26] = s.bounce; a[o + 27] = s.keep;
  }
}
