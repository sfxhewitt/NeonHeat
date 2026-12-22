/**
 * Glass, whole and in pieces.
 *
 * Whole: every pane of the level in one draw call: tint, reflections of the room and its neon, old smears, rain beads
 * outdoors, mirrors and tanks. Hits leave spider cracks (decals) that grow with every further hit.
 *
 * In pieces: fracture.ts cuts the pane round the point of impact; each piece becomes a little bevelled solid with bright
 * edges. The cracks run out first, the middle goes with whatever came through, its neighbours hang on for a beat, sag and
 * drop, tumble, flash as they turn, bounce and lie flat. All flown by the vertex shader. A second, low-resolution draw of
 * the same pieces bends the picture behind them.
 */
import {
  AddEquation, BoxGeometry, BufferAttribute, BufferGeometry, CustomBlending, DoubleSide, DynamicDrawUsage, GLSL3, InstancedBufferAttribute, InstancedBufferGeometry, InterleavedBuffer,
  InterleavedBufferAttribute, Mesh, OneFactor, OneMinusSrcAlphaFactor, Quaternion, ShaderMaterial, Vector3, ZeroFactor, type Vector2,
} from 'three';
import type { GlassPane, LevelData } from '../core/contracts';
import { clamp, clamp01, type Rng } from '../core/math';
import { cfg } from './config';
import type { Decals } from './decals';
import type { Env } from './env';
import { landing, speedAt } from './flight';
import { createFracture, fracture, MAX_PIECES, pieceCount } from './fracture';
import { FRAG, VERT } from './glsl';
import { ROOM, roomSource } from './room';

const G = cfg.glass;
const KINDS: Record<GlassPane['kind'], number> = { window: 0, rail: 1, mirror: 2, tank: 3 };

/* ------------------------------------------------------------------ whole panes */
const PANE_VS = VERT + ROOM + /* glsl */ `
in vec4 aAt;    /* centre, alive */
in vec4 aTurn;  /* quaternion */
in vec4 aSize;  /* full size, kind */
in vec4 aTint;  /* rgb, 1 = rained on */
out vec3 vP; out vec3 vL; out vec3 vN;
flat out vec4 vSize; flat out vec4 vTint; flat out vec3 vX; flat out vec3 vY; flat out vec3 vZ; flat out int vRoom;
void main() {
  if (aAt.w < 0.5) GONE
  vec3 q = position * aSize.xyz;
  vP = aAt.xyz + qrot(aTurn, q);
  vL = q;
  vN = normal;
  vX = qrot(aTurn, vec3(1.0, 0.0, 0.0)); vY = qrot(aTurn, vec3(0.0, 1.0, 0.0)); vZ = qrot(aTurn, vec3(0.0, 0.0, 1.0));
  vSize = aSize; vTint = aTint;
  vRoom = roomAt(aAt.xyz);
  gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.0);
}
`;
const PANE_FS = FRAG + ROOM + /* glsl */ `
in vec3 vP; in vec3 vL; in vec3 vN;
flat in vec4 vSize; flat in vec4 vTint; flat in vec3 vX; flat in vec3 vY; flat in vec3 vZ; flat in int vRoom;
/* Beads of rain: a jittered grid of drops, some of which slide and leave a clean trail. Returns slope.xy, cover. */
vec3 beads(vec2 q, float t) {
  vec3 s = vec3(0.0);
  for (int k = 0; k < 2; k++) {
    float f = k == 0 ? 15.0 : 31.0;
    vec2 u = q * f; vec2 id = floor(u), c = fract(u) - 0.5;
    vec2 h = vec2(h12(id + float(k) * 17.0), h12(id + 41.7));
    float r = (k == 0 ? 0.30 : 0.24) * smoothstep(0.42, 1.0, h12(id + 7.3)) + 0.001;
    vec2 d = (c - (h - 0.5) * 0.55) * vec2(1.0, 0.82);
    float w = smoothstep(r, r * 0.55, length(d));
    s += vec3(d / r * w, w) * (r > 0.02 ? 1.0 : 0.0);
  }
  float lane = floor(q.x * 11.0), x = fract(q.x * 11.0) - 0.5, sp = h11(lane + 3.0);
  float y = fract(q.y * 0.4 + t * (0.05 + 0.16 * sp) + h11(lane) * 3.0);
  float wob = 0.22 * sin(q.y * 17.0 + lane * 3.0) + 0.09 * sin(q.y * 41.0);
  vec2 d = vec2((x - wob) * 1.0, (y - 0.12) * 6.5);
  float on = step(0.45, h11(lane + 11.0));
  float head = smoothstep(0.17, 0.08, length(d)) * on;
  float trail = smoothstep(0.075, 0.02, abs(d.x)) * smoothstep(0.10, 0.16, y) * smoothstep(0.62, 0.2, y) * on;
  s.xy += d / 0.17 * head + vec2(d.x * 8.0, 0.0) * trail * 0.5;
  s.z = max(s.z, max(head, trail * 0.35));
  return s;
}
void main() {
  vec3 V = cameraPosition - vP;
  float dist = length(V);
  V /= dist;
  bool face = abs(vN.z) > 0.5;
  vec3 N = normalize(vX * vN.x + vY * vN.y + vZ * vN.z);
  if (dot(N, V) < 0.0) N = -N;
  int kind = int(vSize.w + 0.5);
  Light l = lightAt(vP + N * 0.1);
  addFlashes(l, vP + N * 0.1);
  vec3 all = l.c + (abs(l.x) + abs(l.y) + abs(l.z)) * 0.35;
  if (!face) {
    /* sawn edges gather the light of the whole sheet */
    vec3 e = all * mix(vec3(0.55, 1.0, 0.92), vTint.rgb, 0.4) * 1.5 + lamps(vP, reflect(-V, N), 0.22) * 0.35;
    oColor = vec4(toScene(e * fogAt(dist)), 0.9);
    return;
  }
  vec2 q = vL.xy + vSize.xy * 0.5;
  vec2 rim = min(q, vSize.xy - q);
  float edge = min(rim.x, rim.y);
  vec4 g0 = texture(tGrain, q * vec2(0.31, 0.13) + vP.xz * 0.05), g1 = texture(tGrain, q * vec2(1.7, 0.55) + 0.3);
  float wiped = texture(tGrain, vec2(dot(q, vec2(0.8, 0.6)) * 0.22, dot(q, vec2(-0.6, 0.8)) * 2.6)).r;
  float smear = smoothstep(0.42, 0.85, g0.r * 0.62 + wiped * 0.42) * (0.5 + 0.8 * g1.g);
  float grime = exp(-edge * 16.0) * (0.5 + g1.r) + exp(-q.y * 5.0) * 0.35 * g0.g;
  vec3 drop = vec3(0.0);
  float px = uPx * dist;
  if (vTint.a > 0.5) { drop = beads(q, uNow) * smoothstep(0.012, 0.003, px); N = normalize(N + (vX * drop.x - vY * drop.y * -1.0) * 0.75 * step(0.01, drop.z)); }
  float nv = max(dot(N, V), 0.02), f = 0.045 + 0.955 * pow(1.0 - nv, 5.0);
  f = 1.0 - (1.0 - f) * (1.0 - f);
  vec3 R = reflect(-V, N);
  if (kind == 2) {
    /* mirror: silver behind glass, black spots eating in from the edges */
    float rot = smoothstep(0.05, 0.0, edge - 0.05 * g1.r) * 0.75 + smoothstep(0.74, 0.9, g1.g * exp(-edge * 3.0) + 0.3) * 0.5;
    float haze = smear * 0.6 + drop.z * 0.2;
    vec3 c = room(vRoom, vP, R, haze > 0.5 ? 1.0 : 0.0) * vec3(0.86, 0.90, 0.93) * vTint.rgb;
    c = c * (1.0 - 0.8 * rot) + l.c * (0.035 * smear + 0.02 * grime) + keyGlint(vP, R, 0.05) * 0.4 + lamps(vP, R, 0.03) * 0.3;
    oColor = vec4(toScene(c * fogAt(dist)), 1.0);
    return;
  }
  vec3 c = room(vRoom, vP, R, smear > 0.5 ? 1.0 : 0.0) * f + (lamps(vP, R, 0.035 + 0.12 * smear) * 0.45 + keyGlint(vP, R, 0.05 + 0.15 * smear) * 0.35) * f * 4.0;
  float film = 0.010 + 0.050 * smear + 0.045 * grime;
  c += (all * 0.8 + shine(l, -N) * 0.4) * film;
  float a = f + film * 1.3 + 0.05;
  /* the edge line of the sheet seen through its own face */
  c += all * mix(vec3(0.5, 1.0, 0.9), vTint.rgb, 0.5) * exp(-edge * 170.0) * 0.7;
  if (drop.z > 0.01) {
    /* each bead shows the light above it at its foot */
    vec3 up = max(l.c + (l.y * -drop.y + l.x * drop.x) * 1.4, vec3(0.0));
    c += up * drop.z * 0.16 + all * pow(sat(length(drop.xy)), 4.0) * drop.z * 0.30;
    a += drop.z * 0.10;
  }
  if (kind == 3) {
    /* tank: lit water, slow caustics, strings of bubbles */
    vec2 w = q * 2.3;
    float ca = pow(1.0 - abs(texture(tGrain, w * 0.11 + uNow * 0.012).r - texture(tGrain, w * 0.13 - uNow * 0.016).g) * 2.4, 7.0);
    vec3 water = vTint.rgb * (0.10 + 0.30 * q.y / vSize.y) + vTint.rgb * max(ca, 0.0) * 0.5 * (q.y / vSize.y);
    float lane = floor(q.x * 5.0), bx = fract(q.x * 5.0) - 0.5 + 0.12 * sin(q.y * 9.0 + lane), by = fract(q.y * 3.0 - uNow * (0.35 + 0.3 * h11(lane)) + h11(lane + 5.0));
    float b = length(vec2(bx / 5.0, (by - 0.5) / 3.0)), br = 0.006 + 0.012 * h11(lane + floor(q.y * 3.0 - uNow * 0.4));
    float bub = smoothstep(br, br * 0.8, b) * smoothstep(br * 0.45, br, b) * step(0.5, h11(lane + 21.0));
    c += (water + vTint.rgb * bub * 1.6) * (0.35 + all);
    a = max(a, 0.42);
  } else a = max(a, 0.05 + (1.0 - lum(vTint.rgb)) * 0.30);
  float fog = fogAt(dist);
  oColor = vec4(toScene(c * fog), sat(a));
}
`;

/* ------------------------------------------------------------------ pieces */
const SHARD_LOCAL = /* glsl */ `
in vec4 aL; /* corner in the piece's own plane, 1 = on the edge */
in vec4 aC; /* where its middle was, when it lets go */
in vec4 aV; /* launch velocity, reach (radius) */
in vec4 aR; /* tumble axis, speed */
in vec4 aB; /* first landing, second after it, floor, seed */
in vec4 aQ; /* the pane's turn */
in vec4 aT; /* tint, when the crack gets here */
vec4 qmul(vec4 a, vec4 b) { return vec4(a.w * b.xyz + b.w * a.xyz + cross(a.xyz, b.xyz), a.w * b.w - dot(a.xyz, b.xyz)); }
/* Everything about one corner of one piece: world place, normal, how much it is an edge, and whether it exists yet. */
bool shard(out vec3 w, out vec3 n, out float edge, out vec3 mid, out float live) {
  float t = uNow - aC.w, c = uNow - aT.w;
  if (aB.w < 0.0) return false;
  float cracked = step(0.0, c);
  /* before it goes: the sheet bellies out and the pieces lean, more and more */
  float wait = max(aC.w - aT.w, 1e-3), lean = t < 0.0 ? cracked * pow(sat(c / wait), 2.5) : 1.0;
  vec3 v, at;
  float rest = 0.0, hops = 0.0, tt = max(t, 0.0);
  vec3 from = aC.xyz + aV.xyz * lean * ${G.belly.toFixed(3)};
  at = tumble(from, aV.xyz, ${G.drag.toFixed(3)}, 9.81, tt, aB.x, aB.y, vec2(${G.bounce[0]!.toFixed(3)}, ${G.bounce[1]!.toFixed(3)}), aB.z, v, rest, hops);
  float air = min(tt, aB.x), low = max(tt - aB.x, 0.0);
  float a = aR.w * (lean * 0.035 + air - (1.0 - exp(-5.0 * air)) * 0.2 + low * 0.45 * (1.0 - rest));
  vec4 q = qmul(vec4(aR.xyz * sin(a * 0.5), cos(a * 0.5)), aQ);
  if (rest > 0.0) {
    /* fall over onto the nearer face */
    vec3 z = qrot(q, vec3(0.0, 0.0, 1.0));
    float s = z.y >= 0.0 ? -0.70710678 : 0.70710678, y = aB.w * 3.14159;
    vec4 f = qmul(vec4(0.0, sin(y), 0.0, cos(y)), vec4(s, 0.0, 0.0, 0.70710678));
    if (dot(f, q) < 0.0) f = -f;
    q = normalize(mix(q, f, smoothstep(0.0, 0.9, rest)));
  }
  vec3 z = qrot(q, vec3(0.0, 0.0, 1.0));
  /* standing on a corner or lying: never through the floor */
  at.y = max(at.y, aB.z + 0.004 + aV.w * sqrt(max(1.0 - z.y * z.y, 0.0)) * 0.55);
  float shrink = (1.0 - cracked * min(0.0011 / aV.w, 0.12)) * smoothstep(${G.life.toFixed(2)}, ${(G.life - 1.2).toFixed(2)}, t);
  if (shrink <= 0.0) return false;
  vec3 l = vec3(aL.xy * shrink, aL.z);
  w = at + qrot(q, l);
  edge = aL.w * cracked;
  n = aL.w > 0.5 ? qrot(q, vec3(normalize(aL.xy + 1e-5), 0.0)) : z * (aL.z >= 0.0 ? 1.0 : -1.0);
  mid = at;
  live = t;
  return true;
}
`;
const SHARD_VS = VERT + ROOM + SHARD_LOCAL + /* glsl */ `
out vec3 vP; out vec3 vN; out float vEdge;
flat out vec3 vTint; flat out vec3 vC; flat out vec3 vX; flat out vec3 vY; flat out vec3 vZ; flat out int vRoom; flat out vec2 vSeed;
void main() {
  vec3 mid; float live;
  if (!shard(vP, vN, vEdge, mid, live)) GONE
  Light l = lightAt(mid);
  addFlashes(l, mid);
  vC = l.c; vX = l.x; vY = l.y; vZ = l.z;
  vTint = aT.rgb;
  vRoom = roomAt(mid);
  vSeed = vec2(aB.w, live);
  gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.0);
}
`;
const SHARD_FS = FRAG + ROOM + /* glsl */ `
in vec3 vP; in vec3 vN; in float vEdge;
flat in vec3 vTint; flat in vec3 vC; flat in vec3 vX; flat in vec3 vY; flat in vec3 vZ; flat in int vRoom; flat in vec2 vSeed;
void main() {
  vec3 V = cameraPosition - vP;
  float dist = length(V);
  V /= dist;
  vec3 N = normalize(vN);
  if (dot(N, V) < 0.0) N = -N;
  Light l = Light(vC, vX, vY, vZ);
  float nv = max(dot(N, V), 0.03), f = 0.05 + 0.95 * pow(1.0 - nv, 5.0);
  f = 1.0 - (1.0 - f) * (1.0 - f);
  vec3 R = reflect(-V, N);
  float e = smoothstep(0.02, 0.9, vEdge);
  vec3 all = l.c + (abs(l.x) + abs(l.y) + abs(l.z)) * 0.4;
  /* the faces mirror the room; the bevels scoop up light from every side and split it a little */
  vec3 c = room(vRoom, vP, R, 0.0) * (f * 1.6 + 0.05);
  vec3 kd, ke = keyAt(vP, kd);
  float turned = pow(sat(dot(N, normalize(V + kd))), 60.0);
  c += lamps(vP, R, 0.12) * (f * 2.6 + 0.16) + ke * turned * 0.9 + keyGlint(vP, R, 0.09) * 0.3 + all * 0.05 * vTint;
  vec3 split = 0.62 + 0.38 * cos(6.2832 * (dot(N, V) * 1.6 + vSeed.x + vec3(0.0, 0.33, 0.67)));
  /* a sawn edge is bright only towards the lamps: most of it stays dark, which is what makes the rest glitter */
  vec3 T = refract(-V, N, 0.66);
  float facing = pow(sat(dot(N, normalize(V + kd)) * 1.05), 10.0);
  vec3 rim = (all * 0.20 + (shine(l, T) + shine(l, R)) * 0.75 + ke * facing * 0.30) * mix(vec3(0.66, 1.0, 0.92), vTint, 0.35) * split * 1.25 + lamps(vP, R, 0.20) * 0.75 + lamps(vP, T, 0.28) * 0.45;
  c = mix(c + all * 0.02 * vTint, rim, e);
  float a = mix(f * 0.8 + 0.07 + (1.0 - lum(vTint)) * 0.25, 0.40, e);
  oColor = vec4(toScene(c * fogAt(dist)), a);
}
`;
const BEND_VS = VERT + SHARD_LOCAL + /* glsl */ `
out vec2 vO; out vec3 vClip;
void main() {
  vec3 w, n, mid; float edge, live;
  if (!shard(w, n, edge, mid, live)) GONE
  vec4 v = viewMatrix * vec4(w, 1.0);
  vec3 m = (viewMatrix * vec4(n, 0.0)).xyz;
  if (m.z < 0.0) m = -m;
  float d = max(-v.z, 0.3), on = sat((live + 0.12) * 9.0);
  float hub = 1.0 - smoothstep(0.0, 0.95, length(aL.xy) / max(aV.w, 1e-3));
  vO = m.xy * hub * (on * ${G.bend.toFixed(3)} * smoothstep(0.2, 0.7, d) / d);
  gl_Position = projectionMatrix * v;
  vClip = gl_Position.xyw;
}
`;
const BEND_FS = FRAG + /* glsl */ `
in vec2 vO; in vec3 vClip;
uniform vec2 uUvPerM;
void main() {
  if (behind(vClip) < vClip.z - 0.03) discard;
  oColor = vec4(vO * uUvPerM, 0.0, 0.0);
}
`;

const SLOTS = 8;
const VERTS = 2600;
const TRIS = 4400;
const STRIDE = 28;

interface Whole {
  pane: GlassPane;
  index: number;
  alive: boolean;
  n: Vector3;
  x: Vector3;
  y: Vector3;
  q: Quaternion;
  cracks: { slot: number; born: number; u: number; v: number; size: number }[];
}

const _v = new Vector3();
const _p = new Vector3();
const _a = new Vector3();
const _d = new Vector3();

export class Glass {
  readonly panes = new Map<string, Whole>();
  /** Pieces in flight or lying about. */
  pieces = 0;
  private readonly paneMesh: Mesh;
  private readonly paneGeo = new InstancedBufferGeometry();
  private readonly paneMat: ShaderMaterial;
  private readonly verts = new Float32Array(SLOTS * VERTS * STRIDE);
  private readonly index = new Uint32Array(SLOTS * TRIS * 3);
  private readonly vb: InterleavedBuffer;
  private readonly ib: BufferAttribute;
  private readonly geo = new BufferGeometry();
  private readonly mesh: Mesh;
  private readonly bend: Mesh;
  private readonly slots = Array.from({ length: SLOTS }, () => ({ until: -Infinity, count: 0 }));
  private readonly dirty = Array.from({ length: SLOTS }, () => ({ v: { start: 0, count: 0 }, i: { start: 0, count: 0 }, on: false }));
  private readonly cut = createFracture();
  private next = 0;

  constructor(private readonly env: Env, private readonly decals: Decals, uvPerM: Vector2, private readonly rng: Rng, linear: boolean) {
    const src = roomSource(env.render);
    const defines = { ...src.defines, ...(linear ? { HDR_LINEAR: 1 } : {}) };
    const blend = { blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor, blendSrcAlpha: ZeroFactor, blendDstAlpha: OneFactor } as const;
    const box = new BoxGeometry(1, 1, 1);
    this.paneGeo.setIndex(box.index);
    this.paneGeo.setAttribute('position', box.attributes.position!);
    this.paneGeo.setAttribute('normal', box.attributes.normal!);
    this.paneGeo.instanceCount = 0;
    this.paneMat = new ShaderMaterial({ glslVersion: GLSL3, name: 'fx-panes', vertexShader: PANE_VS, fragmentShader: PANE_FS, uniforms: { ...env.u, ...src.uniforms }, defines, transparent: true, depthWrite: false, ...blend });
    this.paneMesh = new Mesh(this.paneGeo, this.paneMat);
    this.vb = new InterleavedBuffer(this.verts, STRIDE);
    this.vb.setUsage(DynamicDrawUsage);
    ['aL', 'aC', 'aV', 'aR', 'aB', 'aQ', 'aT'].forEach((k, i) => this.geo.setAttribute(k, new InterleavedBufferAttribute(this.vb, 4, i * 4)));
    this.ib = new BufferAttribute(this.index, 1);
    this.ib.setUsage(DynamicDrawUsage);
    this.geo.setIndex(this.ib);
    const mat = new ShaderMaterial({ glslVersion: GLSL3, name: 'fx-shards', vertexShader: SHARD_VS, fragmentShader: SHARD_FS, uniforms: { ...env.u, ...src.uniforms }, defines, transparent: true, depthWrite: false, side: DoubleSide, ...blend });
    this.mesh = new Mesh(this.geo, mat);
    const warp = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-shard-bend', vertexShader: BEND_VS, fragmentShader: BEND_FS, uniforms: { ...env.u, uUvPerM: { value: uvPerM } },
      transparent: true, depthTest: false, depthWrite: false, side: DoubleSide, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneFactor,
    });
    this.bend = new Mesh(this.geo, warp);
    this.bend.layers.set(2);
    this.paneMesh.renderOrder = 3;
    this.mesh.renderOrder = 4;
    for (const m of [this.paneMesh, this.mesh, this.bend]) {
      m.frustumCulled = false;
      m.matrixAutoUpdate = false;
      m.visible = false;
    }
    env.render.scene.add(this.paneMesh, this.mesh);
    env.render.fxScene.add(this.bend);
  }

  loadLevel(l: LevelData): void {
    this.clear();
    this.panes.clear();
    const n = l.glass.length;
    const at = new Float32Array(n * 4), turn = new Float32Array(n * 4), size = new Float32Array(n * 4), tint = new Float32Array(n * 4);
    l.glass.forEach((g, i) => {
      const q = new Quaternion(...g.q);
      const w: Whole = { pane: g, index: i, alive: true, q, n: new Vector3(0, 0, 1).applyQuaternion(q), x: new Vector3(1, 0, 0).applyQuaternion(q), y: new Vector3(0, 1, 0).applyQuaternion(q), cracks: [] };
      this.panes.set(g.id, w);
      const wet = l.weather.rain > 0 && (this.env.ground.openSky(g.pos[0] + w.n.x * 0.6, g.pos[1], g.pos[2] + w.n.z * 0.6) || this.env.ground.openSky(g.pos[0] - w.n.x * 0.6, g.pos[1], g.pos[2] - w.n.z * 0.6));
      at.set([...g.pos, 1], i * 4);
      turn.set(g.q, i * 4);
      size.set([g.size[0], g.size[1], Math.max(g.size[2], 0.012), KINDS[g.kind]], i * 4);
      tint.set([...g.tint, wet ? 1 : 0], i * 4);
    });
    for (const [k, a] of [['aAt', at], ['aTurn', turn], ['aSize', size], ['aTint', tint]] as const) this.paneGeo.setAttribute(k, new InstancedBufferAttribute(a, 4));
    (this.paneGeo as unknown as { _maxInstanceCount?: number })._maxInstanceCount = undefined;
    this.paneGeo.instanceCount = n;
    this.paneMesh.visible = n > 0;
  }

  /** Every pane whole again, nothing on the floor. */
  clear(): void {
    for (const s of this.slots) s.until = -Infinity;
    this.mesh.visible = this.bend.visible = false;
    this.next = 0;
    this.pieces = 0;
    const at = this.paneGeo.attributes.aAt as InstancedBufferAttribute | undefined;
    for (const w of this.panes.values()) {
      w.alive = true;
      w.cracks.length = 0;
      at?.setW(w.index, 1);
    }
    if (at) at.needsUpdate = true;
  }

  /** A shot that did not bring it down: one more star, and the ones already there spread. `crack` = 0..1 of what it can take. */
  hit(id: string, pos: Vector3, crack: number): void {
    const w = this.panes.get(id);
    if (!w || !w.alive) return;
    const { size } = w.pane;
    const u = _v.set(pos.x - w.pane.pos[0], pos.y - w.pane.pos[1], pos.z - w.pane.pos[2]).dot(w.x);
    const v = _v.dot(w.y);
    for (const c of w.cracks) {
      if (this.decals.pool.a[c.slot + 3] !== c.born) continue;
      c.size *= G.spread;
      this.decals.resize(c.slot, c.size, size[0] / 2 + c.u, size[0] / 2 - c.u, size[1] / 2 + c.v, size[1] / 2 - c.v);
    }
    const s = this.rng.range(G.star[0]!, G.star[1]!) * (0.75 + 0.9 * clamp01(crack));
    _p.set(w.pane.pos[0], w.pane.pos[1], w.pane.pos[2]).addScaledVector(w.x, u).addScaledVector(w.y, v);
    const slot = this.decals.onGlass(cfg.marks.glass!, _p, w.n, w.x, size[0] / 2 + u, size[0] / 2 - u, size[1] / 2 + v, size[1] / 2 - v, s);
    if (w.cracks.length < 12) w.cracks.push({ slot, born: this.decals.pool.a[slot + 3]!, u, v, size: s });
  }

  /** It goes. `dir` and `force` (m/s) belong to whatever went through. Returns the pane, or null if it was gone already. */
  break(id: string, pos: Vector3, dir: Vector3, force: number): Whole | null {
    const w = this.panes.get(id);
    if (!w || !w.alive) return null;
    w.alive = false;
    const at = this.paneGeo.attributes.aAt as InstancedBufferAttribute;
    at.setW(w.index, 0);
    at.needsUpdate = true;
    for (const c of w.cracks) if (this.decals.pool.a[c.slot + 3] === c.born) this.decals.remove(c.slot);
    w.cracks.length = 0;
    this.shatter(w, pos, dir, force);
    return w;
  }

  private shatter(w: Whole, pos: Vector3, dir: Vector3, force: number): void {
    const { rng, env, cut } = this;
    const { pane } = w;
    const [pw, ph] = pane.size;
    const thick = Math.max(pane.size[2], G.thick) / 2;
    _v.set(pos.x - pane.pos[0], pos.y - pane.pos[1], pos.z - pane.pos[2]);
    const iu = _v.dot(w.x), iv = _v.dot(w.y);
    const want = Math.round(pieceCount(pw, ph) * clamp(env.render.quality.particles * 0.5 + 0.5, 0.5, 1));
    const n = Math.min(fracture(pw, ph, iu, iv, want, rng, cut), MAX_PIECES);
    const s = this.next;
    this.next = (s + 1) % SLOTS;
    const now = env.now;
    const pace = clamp(force, 1.2, 14);
    const hole = G.hole[0]! + G.hole[1]! * clamp01((pace - 2) / 8);
    let vi = s * VERTS;
    let ii = s * TRIS * 3;
    const v0 = vi;
    const i0 = ii;
    const { verts, index } = this;
    _d.copy(dir).normalize();
    for (let k = 0; k < n; k++) {
      const a = cut.start[k]!, b = cut.start[k + 1]!, np = b - a;
      if (vi - v0 + np * 3 + 2 > VERTS || ii - i0 + np * 18 > TRIS * 3) break;
      const cx = cut.info[k * 3]!, cy = cut.info[k * 3 + 1]!, area = cut.info[k * 3 + 2]!;
      const du = cx - iu, dv = cy - iv, r = Math.hypot(du, dv) + 1e-4;
      const near = Math.exp(-((r / hole) ** 2));
      const mid = Math.exp(-r / (hole * 1.9));
      // The crack front runs out from the hit; the middle lets go at once, the rest hangs on, longest at the top corners.
      const crackAt = now + r / G.crackSpeed;
      const hang = (1 - near) * (G.hang[0]! + (G.hang[1]! - G.hang[0]!) * rng.next() * clamp01(r / 1.6)) * (1 - 0.45 * clamp01((pace - 4) / 8));
      const goAt = crackAt + hang;
      // With the blow, outwards from the hole, and a scatter; far pieces mostly just fall.
      const go = pace * (near * rng.range(0.55, 1.05) + (1 - near) * mid * rng.range(0.12, 0.4)) + rng.range(0.05, 0.35);
      const out = pace * (0.42 * near + 0.16 * mid) * rng.range(0.5, 1.3) + 0.12;
      _a.copy(_d).multiplyScalar(go).addScaledVector(w.x, (du / r) * out).addScaledVector(w.y, (dv / r) * out);
      const light = clamp(0.02 / Math.sqrt(area), 0.12, 0.5);
      _a.x += (rng.next() - 0.5) * pace * light; _a.y += (rng.next() - 0.35) * pace * light; _a.z += (rng.next() - 0.5) * pace * light;
      _p.set(pane.pos[0], pane.pos[1], pane.pos[2]).addScaledVector(w.x, cx).addScaledVector(w.y, cy);
      let reach = 0;
      for (let j = a; j < b; j++) reach = Math.max(reach, Math.hypot(cut.xy[j * 2]! - cx, cut.xy[j * 2 + 1]! - cy));
      const fx = _p.x + _a.x * 0.25, fz = _p.z + _a.z * 0.25;
      const floor = env.ground.floorBelow(fx, _p.y, fz);
      const t1 = landing(_p.y, _a.y, G.drag, 9.81, floor);
      const t2 = Math.max(landing(floor, Math.abs(speedAt(_a.y, G.drag, 9.81, t1)) * G.bounce[0]!, G.drag, 9.81, floor), 1e-3);
      // It turns about an axis in its own plane, mostly across the push.
      _v.crossVectors(w.n, _a).addScaledVector(w.x, rng.next() - 0.5).addScaledVector(w.y, rng.next() - 0.5).addScaledVector(w.n, (rng.next() - 0.5) * 0.5).normalize();
      const spin = rng.sign() * (1.2 + (rng.range(2, 9) + pace * (0.4 + 1.1 * near) * rng.next()) * clamp(0.09 / Math.sqrt(area), 0.35, 1.6));
      const seed = rng.next();
      const first = vi;
      const bevel = Math.min(0.42 * Math.sqrt(area), G.bevel);
      const put = (x: number, y: number, z: number, e: number): void => {
        const o = vi++ * STRIDE;
        verts[o] = x; verts[o + 1] = y; verts[o + 2] = z; verts[o + 3] = e;
        verts[o + 4] = _p.x; verts[o + 5] = _p.y; verts[o + 6] = _p.z; verts[o + 7] = goAt;
        verts[o + 8] = _a.x; verts[o + 9] = _a.y; verts[o + 10] = _a.z; verts[o + 11] = Math.max(reach, 0.004);
        verts[o + 12] = _v.x; verts[o + 13] = _v.y; verts[o + 14] = _v.z; verts[o + 15] = spin;
        verts[o + 16] = t1; verts[o + 17] = t2; verts[o + 18] = floor; verts[o + 19] = seed;
        verts[o + 20] = w.q.x; verts[o + 21] = w.q.y; verts[o + 22] = w.q.z; verts[o + 23] = w.q.w;
        verts[o + 24] = pane.tint[0]; verts[o + 25] = pane.tint[1]; verts[o + 26] = pane.tint[2]; verts[o + 27] = crackAt;
      };
      for (let j = a; j < b; j++) {
        const x = cut.xy[j * 2]! - cx, y = cut.xy[j * 2 + 1]! - cy;
        const q = Math.max(0.3, 1 - bevel / Math.max(Math.hypot(x, y), 1e-4));
        put(x * q, y * q, thick, 0);
        put(x * q, y * q, -thick, 0);
        put(x, y, 0, 1);
      }
      const hubF = vi;
      put(0, 0, thick, 0);
      const hubB = vi;
      put(0, 0, -thick, 0);
      for (let j = 0; j < np; j++) {
        const p = first + j * 3, q = first + ((j + 1) % np) * 3;
        index[ii++] = hubF; index[ii++] = p; index[ii++] = q;
        index[ii++] = hubB; index[ii++] = q + 1; index[ii++] = p + 1;
        index[ii++] = p; index[ii++] = p + 2; index[ii++] = q;
        index[ii++] = q; index[ii++] = p + 2; index[ii++] = q + 2;
        index[ii++] = p + 1; index[ii++] = q + 1; index[ii++] = p + 2;
        index[ii++] = q + 1; index[ii++] = q + 2; index[ii++] = p + 2;
      }
    }
    index.fill(v0, ii, i0 + TRIS * 3);
    this.slots[s]!.until = now + G.life + G.hang[1]! + 1;
    this.slots[s]!.count = n;
    const d = this.dirty[s]!;
    d.v.start = v0 * STRIDE;
    d.v.count = (vi - v0) * STRIDE;
    d.i.start = i0;
    d.i.count = TRIS * 3;
    d.on = true;
  }

  update(): void {
    const now = this.env.now;
    let top = -1;
    this.pieces = 0;
    for (let i = 0; i < SLOTS; i++) {
      if (this.slots[i]!.until < now) continue;
      top = i;
      this.pieces += this.slots[i]!.count;
    }
    if (top < 0) this.next = 0;
    this.mesh.visible = this.bend.visible = top >= 0;
    let first = true;
    for (const d of this.dirty) {
      if (!d.on) continue;
      d.on = false;
      if (first) {
        first = false;
        this.vb.needsUpdate = true;
        this.ib.needsUpdate = true;
      }
      this.vb.updateRanges.push(d.v);
      this.ib.updateRanges.push(d.i);
    }
    if (top >= 0) this.geo.setDrawRange(0, (top + 1) * TRIS * 3);
  }

  get meshes(): Mesh[] {
    return [this.paneMesh, this.mesh, this.bend];
  }
  get calls(): number {
    return (this.paneMesh.visible ? 1 : 0) + (this.mesh.visible ? 2 : 0);
  }

  dispose(): void {
    for (const m of [this.paneMesh, this.mesh, this.bend]) m.removeFromParent();
  }
}
