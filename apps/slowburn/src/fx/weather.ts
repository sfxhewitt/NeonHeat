/**
 * Air: rain, its splashes, dust in the beams and embers on the wind. Nothing is simulated: every drop knows from the clock
 * where it is in a box that travels with the camera, and a top-down map of the level's roofs says whether it is still
 * outside. In Slowburn the streaks shrink into round drops that hang there, show the street upside down and bend the
 * picture behind them. One draw call, plus one for the bending.
 */
import { AddEquation, CustomBlending, DoubleSide, GLSL3, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, OneFactor, OneMinusSrcAlphaFactor, ShaderMaterial, Vector3, Vector4, type Vector2 } from 'three';
import type { LevelData } from '../core/contracts';
import { cfg } from './config';
import type { Env } from './env';
import { DROP, FRAG, VERT } from './glsl';
import { quad } from './shapes';
import { Rng } from '../core/math';

const R = cfg.rain;
const A = cfg.air;

const PLACE = /* glsl */ `
in vec2 corner;
in vec4 aI;             /* three seeds, kind: 0 rain far and wide, 1 splash, 2 mote, 3 ember, 4 rain close by */
uniform sampler2D tRoof;
uniform vec4 uRoof;     /* min x, min z, 1 / size x, 1 / size z */
uniform vec3 uEye;
uniform vec3 uFront;    /* middle of the close box: a little ahead of the camera, where the Runner is */
uniform vec4 uRain;     /* metres fallen so far, speed, streak seconds, half width */
uniform vec3 uBox;
float roofAt(vec2 p) {
  vec2 u = (p - uRoof.xy) * uRoof.zw;
  if (min(u.x, u.y) < 0.0 || max(u.x, u.y) > 1.0) return -99.0;
  return textureLod(tRoof, u, 0.0).r;
}
/* a seed that lives in the world but is repeated so that one copy is always near the camera */
vec3 around(vec3 seed, vec3 box, vec3 eye) { return eye + (fract(seed - eye / box) - 0.5) * box; }
/* A drop of rain: where it is, which way it goes, how long it looks, and how it fades at the edge of its box. */
bool drop(out vec3 p, out vec3 dir, out float len, out float wide, out float edge) {
  bool close = aI.w > 3.5;
  float s = 0.86 + 0.28 * fract(aI.x * 7.31 + aI.z);
  vec3 v = vec3(uWind.x * 1.6, -uRain.y, uWind.y * 1.6), box = close ? vec3(${R.close.map((x) => x.toFixed(1)).join(', ')}) : uBox, mid = close ? uFront : uEye;
  p = around(vec3(aI.xyz) + v / uRain.y * (uRain.x * s) / box, box, mid);
  if (roofAt(p.xz) > p.y) return false;
  vec3 e = abs(p - mid) / (box * 0.5);
  edge = 1.0 - smoothstep(0.68, 1.0, max(e.x, e.z));
  dir = normalize(v);
  len = uRain.y * s * uRain.z;
  /* streaks are all alike; hanging drops are mostly tiny, a few fat ones carry the picture */
  float h = fract(aI.y * 5.17 + aI.x);
  wide = mix(uRain.w * (0.7 + 0.5 * h), (close ? 0.0036 : 0.0028) + (close ? 0.0105 : 0.004) * h * h * h, uBurn);
  return edge > 0.002;
}
`;

const VS = VERT + PLACE + /* glsl */ `
out vec3 vS;
out vec3 vClip;
flat out vec4 vCol;
flat out vec3 vKind; /* kind, phase, seed */
flat out vec3 vC; flat out vec3 vX; flat out vec3 vY; flat out vec3 vZ;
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
float inBeam(vec3 p) { return 0.5; }
#endif
void main() {
  int kind = int(aI.w + 0.5);
  vec3 p, dir = vec3(0.0, -1.0, 0.0), up, side, w;
  float len = 0.0, wide = 0.01, bright = 1.0, phase = 0.0;
  vC = vX = vY = vZ = vec3(0.0);
  vS = vec3(corner, 0.0);
  if (kind == 0 || kind == 4) {
    float edge;
    /* in Slowburn the far rain thins to nothing: only what hangs around the Runner is worth seeing */
    if (!drop(p, dir, len, wide, edge)) GONE
    vec3 to = cameraPosition - p;
    float dist = length(to);
    to /= dist;
    side = normalize(cross(dir, to));
    up = cross(to, side);
    float fat = max(1.0, uPx * dist * mix(0.75, 1.15, uBurn) / wide);
    wide *= fat;
    len = max(len, wide * 0.2);
    float L = len / wide;
    w = p - dir * (len * (corner.y * 0.5 + 0.5)) + up * (corner.y * wide * -1.0) + side * (corner.x * wide);
    vS = vec3(corner.x, corner.y * (L * 0.5 + 1.0), L * 0.5);
    phase = wide / (uPx * dist);
    /* a streak spreads the same light over its length */
    bright = pow(1.0 / fat, mix(1.2, 1.5, uBurn)) * mix(1.0 / (1.0 + L * 0.10), 0.62, uBurn) * smoothstep(0.25, 0.8, dist) * edge * mix(1.0, kind == 4 ? smoothstep(5.2, 2.6, dist) : 0.22, uBurn) * ${R.bright.toFixed(2)};
    Light l = lightAt(p);
    vec3 kd, ke = keyAt(p, kd);
    addLamp(l, kd, ke * inBeam(p));
    addFlashes(l, p);
    l = inFrame(l, side, -up, to); /* up runs the way it falls; the drop is drawn sky side up */
    vC = l.c; vX = l.x; vY = l.y; vZ = l.z;
    vCol = vec4(1.0, 1.0, 1.0, bright * fogAt(dist));
  } else if (kind == 1) {
    /* a crown of water where a drop came down; every turn of its little clock it lands somewhere else */
    float clock = uNow * (2.4 + aI.z) + aI.x * 7.0, turn_ = floor(clock);
    phase = fract(clock);
    vec2 h = h21(aI.y * 913.0 + turn_ * 3.7);
    vec3 box = vec3(${(R.splashRange * 2).toFixed(1)});
    p = around(vec3(h.x, 0.0, h.y), box, uEye);
    p.y = roofAt(p.xz);
    vec3 to = cameraPosition - p;
    float dist = length(to);
    if (p.y < -90.0 || to.y < 0.05 || dist > box.x * 0.5) GONE
    to /= dist;
    float size = 0.020 + 0.030 * aI.y;
    side = normalize(vec3(to.z, 0.0, -to.x));
    float tall = size * 1.25;
    w = p + side * (corner.x * size) + vec3(0.0, (corner.y * 0.5 + 0.5) * tall, 0.0) + cross(side, vec3(0.0, 1.0, 0.0)) * ((corner.y * 0.5 - 0.5) * size * 0.4 * -1.0);
    float px = uPx * dist;
    bright = smoothstep(box.x * 0.5, box.x * 0.25, dist) * sat(size / (px * 2.2)) * fogAt(dist);
    Light l = lightAt(p + vec3(0.0, 0.05, 0.0));
    addFlashes(l, p + vec3(0.0, 0.05, 0.0));
    l = inFrame(l, side, vec3(0.0, 1.0, 0.0), to);
    vC = l.c; vX = l.x; vY = l.y; vZ = l.z;
    vCol = vec4(1.0, 1.0, 1.0, bright);
  } else {
    vec3 box = kind == 2 ? vec3(${A.box.toFixed(1)}, ${(A.box * 0.55).toFixed(1)}, ${A.box.toFixed(1)}) : vec3(16.0, 9.0, 16.0);
    vec3 seed = aI.xyz, wander = vec3(sin(uNow * 0.23 + seed.y * 40.0), sin(uNow * 0.17 + seed.z * 50.0) * 0.6, cos(uNow * 0.19 + seed.x * 60.0));
    vec3 drift = kind == 2 ? vec3(uWind.x * 0.15, -0.018, uWind.y * 0.15) * uNow + wander * 0.22 : vec3(uWind.x * 0.9, 0.55 + 0.5 * seed.x, uWind.y * 0.9) * uNow + wander * vec3(0.7, 0.3, 0.7);
    p = around(seed + drift / box, box, uEye);
    vec3 to = cameraPosition - p;
    float dist = length(to);
    side = camX(); up = camY();
    float seen = smoothstep(0.3, 0.9, dist) * smoothstep(box.x * 0.5, box.x * 0.3, dist);
    if (kind == 2) {
      wide = 0.0022 + 0.0030 * seed.z * seed.z;
      vec3 kd, ke = keyAt(p, kd) * inBeam(p);
      Light l = lightAt(p);
      addFlashes(l, p);
      /* dust is brightest looking into the lamp */
      float into = 0.35 + 1.9 * pow(sat(dot(-to / dist, kd) * 0.5 + 0.5), 6.0);
      vCol.rgb = ke * 0.10 * into + l.c * 0.35;
      bright = seen * ${A.bright.toFixed(2)} * (0.55 + 0.45 * sin(uNow * (1.1 + seed.x) + seed.y * 30.0));
    } else {
      wide = 0.0035 + 0.003 * seed.y;
      vCol.rgb = vec3(1.0, 0.36, 0.08);
      bright = seen * 5.0 * pow(0.5 + 0.5 * sin(uNow * (3.0 + 4.0 * seed.x) + seed.z * 40.0), 2.0);
      if (roofAt(p.xz) > p.y) bright = 0.0;
    }
    float fat = max(1.0, uPx * dist * 0.9 / wide);
    wide *= fat;
    vCol.a = bright / (fat * fat) * fogAt(dist);
    if (vCol.a < 0.0005) GONE
    w = p + (side * corner.x + up * corner.y) * wide * 2.2;
  }
  vKind = vec3(aI.w, phase, aI.x);
  gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.0);
  vClip = gl_Position.xyw;
}
`;
const FS = FRAG + DROP + /* glsl */ `
in vec3 vS;
in vec3 vClip;
flat in vec4 vCol;
flat in vec3 vKind;
flat in vec3 vC; flat in vec3 vX; flat in vec3 vY; flat in vec3 vZ;
void main() {
  float seen = smoothstep(-0.02, 0.04, behind(vClip) - vClip.z);
  int kind = int(vKind.x + 0.5);
  Light l = Light(vC, vX, vY, vZ);
  if (kind == 0 || kind == 4) {
    vec2 q = vec2(vS.x, vS.y - clamp(vS.y, -vS.z, vS.z));
    /* fat drops wobble as they fall */
    float shake = uBurn * 0.10 * sin(uNow * 34.0 + vKind.z * 60.0);
    q *= vec2(1.0 + shake, 1.0 - shake);
    float d2 = dot(q, q);
    if (d2 > 1.0) discard;
    vec4 drop = dropLook(q, l, vKind.y);
    vec3 streak = (l.c * 1.2 + abs(l.x) * 0.7 + abs(l.y) * 0.4 + max(-l.z, vec3(0.0)) * 0.9) * (1.0 - d2) * (0.55 - 0.45 * vS.y / (vS.z + 1.0));
    float k = smoothstep(4.0, 1.2, vS.z);
    float o = vCol.a * seen;
    oColor = vec4(mix(streak, drop.rgb, k) * o, drop.a * k * seen * sat(vCol.a * 2.0));
    return;
  }
  if (kind == 1) {
    float n = vKind.y, x = vS.x, y = vS.y * 0.5 + 0.5;
    /* the wall of the crown leans out as it rises and breaks into beads */
    float r = 0.25 + 0.62 * sqrt(n), h = 0.92 * sin(PI * pow(n, 0.6)) + 0.02;
    float lean = r * (0.72 + 0.4 * y), u = x / lean;
    float a = asin(clamp(u, -1.0, 1.0)), teeth = 0.72 + 0.28 * cos(a * 7.0 + vKind.z * 30.0);
    float top = h * teeth, wall = step(abs(u), 1.0) * smoothstep(top, top * 0.75, y);
    float skin = wall * (0.10 + 0.9 * pow(abs(u), 9.0)) * (1.0 - n);
    float bead = 0.0;
    for (int i = 0; i < 5; i++) {
      float b = (float(i) - 2.0) / 2.4, bx = sin(b * 1.4) * r * 1.12, by = h * (1.05 + 0.25 * h11(vKind.z * 77.0 + float(i)));
      bead += smoothstep(0.085, 0.02, length(vec2(x - bx, (y - by) * 1.2)));
    }
    float jet = smoothstep(0.07, 0.0, abs(x)) * smoothstep(0.0, 0.1, n - 0.35) * smoothstep(0.75 * sin(PI * sat((n - 0.3) * 1.4)) + 0.01, 0.0, y - 0.02) * 0.8;
    float i = (skin + bead * (1.0 - n * 0.7) + jet) * seen * vCol.a;
    vec3 c = l.c * 1.5 + abs(l.x) * 0.8 + abs(l.y) * 0.9;
    oColor = vec4(c * i, 0.12 * i);
    return;
  }
  float d2 = dot(vS.xy, vS.xy);
  if (d2 > 1.0) discard;
  float i = exp(-d2 * 5.0) * (1.0 - d2) * vCol.a * seen;
  oColor = vec4(kind == 3 ? hot(vCol.rgb, 0.45 + 0.6 * exp(-d2 * 9.0)) * i : vCol.rgb * i, 0.0);
}
`;
const LENS_VS = VERT + PLACE + /* glsl */ `
out vec2 vQ; out vec3 vClip; flat out float vK; flat out vec4 vAx;
void main() {
  vec3 p, dir; float len, wide, edge;
  if ((aI.w > 0.5 && aI.w < 3.5) || !drop(p, dir, len, wide, edge)) GONE
  vec3 to = cameraPosition - p;
  float dist = length(to);
  if (dist > 4.5) GONE
  to /= dist;
  float pixels = wide / (uPx * dist);
  if (pixels < 2.6) GONE
  vec3 X = camX(), Y = camY();
  vec4 v = viewMatrix * vec4(p - dir * len * 0.5 + (X * corner.x + Y * corner.y) * (wide + len * 0.25), 1.0);
  gl_Position = projectionMatrix * v;
  vClip = gl_Position.xyw;
  vQ = corner;
  vK = uBurn * edge * smoothstep(2.6, 5.5, pixels) * smoothstep(4.5, 2.8, dist) * smoothstep(0.25, 0.6, dist) * 0.045 / dist;
}
`;
const LENS_FS = FRAG + /* glsl */ `
in vec2 vQ; in vec3 vClip; flat in float vK;
uniform vec2 uUvPerM;
void main() {
  float r = length(vQ);
  if (r > 0.9 || behind(vClip) < vClip.z) discard;
  /* upside down inside, nothing at the rim: the rim is drawn, and must stay where it is */
  oColor = vec4(-vQ * (0.55 + r * r) * smoothstep(0.88, 0.55, r) * vK * uUvPerM, 0.0, 0.0);
}
`;

export class Weather {
  readonly mesh: Mesh;
  readonly lens: Mesh;
  private readonly geo = new InstancedBufferGeometry();
  private readonly uRain = { value: new Vector4() };
  private readonly uBox = { value: new Vector3(...R.box) };
  private readonly uFront = { value: new Vector3() };
  private fallen = 0;
  private wet = 0;
  count = 0;

  constructor(private readonly env: Env, uvPerM: Vector2, shadow: boolean) {
    const shared = env.render.shared as unknown as Record<string, { value: unknown }>;
    const g = quad();
    this.geo.setIndex(g.index);
    this.geo.setAttribute('corner', g.attributes.corner!);
    this.geo.instanceCount = 0;
    const uniforms = { ...env.u, uRain: this.uRain, uBox: this.uBox, uFront: this.uFront, uUvPerM: { value: uvPerM }, ...(shadow ? { tShadow: shared.tShadow!, uKeyMatrix: shared.uKeyMatrix! } : {}) };
    const mat = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-weather', vertexShader: VS, fragmentShader: FS, uniforms, defines: shadow ? { KEY_MAP: 1 } : {},
      depthTest: false, depthWrite: false, transparent: true, side: DoubleSide, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor,
    });
    const lens = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-rain-lens', vertexShader: LENS_VS, fragmentShader: LENS_FS, uniforms,
      depthTest: false, depthWrite: false, transparent: true, side: DoubleSide, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneFactor,
    });
    this.mesh = new Mesh(this.geo, mat);
    this.lens = new Mesh(this.geo, lens);
    this.mesh.renderOrder = 5;
    this.lens.layers.set(2);
    for (const m of [this.mesh, this.lens]) {
      m.frustumCulled = false;
      m.matrixAutoUpdate = false;
      m.visible = false;
      env.render.fxScene.add(m);
    }
  }

  loadLevel(l: LevelData): void {
    const q = this.env.render.quality;
    const rng = new Rng(5);
    this.wet = l.weather.rain;
    this.fallen = 0;
    const drops = Math.round(R.streaks * q.rain * Math.min(1, l.weather.rain));
    const close = Math.round(R.closeDrops * q.rain * Math.min(1, l.weather.rain));
    const splashes = Math.round(R.splashes * q.rain * Math.min(1, l.weather.rain));
    const motes = Math.round(A.motes * q.particles * (l.weather.rain > 0 ? 0.35 : 1));
    const embers = l.id === 'helipad' ? Math.round(A.embers * q.particles) : 0;
    const n = (this.count = drops + splashes + motes + embers + close);
    const a = new Float32Array(n * 4);
    for (let i = 0; i < n; i++) {
      a[i * 4] = rng.next();
      a[i * 4 + 1] = rng.next();
      a[i * 4 + 2] = rng.next();
      a[i * 4 + 3] = i < drops ? 0 : i < drops + splashes ? 1 : i < drops + splashes + motes ? 2 : i < drops + splashes + motes + embers ? 3 : 4;
    }
    this.geo.setAttribute('aI', new InstancedBufferAttribute(a, 4));
    (this.geo as unknown as { _maxInstanceCount?: number })._maxInstanceCount = undefined;
    this.geo.instanceCount = n;
    this.mesh.visible = n > 0;
  }

  update(): void {
    const { env } = this;
    this.fallen += env.dt * R.speed;
    this.uFront.value.copy(env.eye).addScaledVector(env.ahead, R.close[0] * 0.42);
    const b = env.burn;
    // The shutter follows the world: long streaks at full speed, round drops when it crawls.
    this.uRain.value.set(this.fallen, R.speed, (R.shutter * (1 - b) + 0.0022 * b) * env.scale, R.width * (1 + 2.1 * b));
    this.lens.visible = this.wet > 0 && b > 0.05;
  }

  hide(): void {
    this.mesh.visible = this.lens.visible = false;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.lens.removeFromParent();
  }
}
