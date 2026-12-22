/**
 * Post lab. Open /labs/post.html to play with it; add ?still for captures:
 *   tools/shot.sh "/labs/post.html?still" --do "__lab.slow(true); __lab.step(1)" --out /tmp/nh/post/x.png
 * __lab: cam(name) grade(id) slow(on) shock() set({dof:1,...}) tier(name) step(sec) render()
 */
import { PerspectiveCamera, Quaternion, Vector3, WebGLRenderer } from 'three';
import { greybox } from '../src/assets/greybox';
import type { FrameLook, LevelData, LevelId, LevelLight, PostInputs, Quality, Tier, Vec3Tuple } from '../src/core/contracts';
import { damp } from '../src/core/math';
import { createPost, type Post } from '../src/render/post';
import { postConfig } from '../src/render/post/config';
import { loadFrame, type FrameDump, type LiveFrame } from './post.frame';
import { Alley, Soup, type AlleyState, type Figure } from './post.scene';

const q = new URLSearchParams(location.search);
const still = q.has('still');
const canvas = document.getElementById('c') as HTMLCanvasElement;
const gl = new WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: still, powerPreference: 'high-performance' });
gl.info.autoReset = false;

/* ------------------------------------------------------------------ tiers: what RENDER would hand over */
const TIERS: Record<Tier, Quality> = {
  low: { tier: 'low', pixelRatio: 1, msaa: 0, reflections: 0, shadowSize: 512, volumetrics: 0, bloomMips: 3, dof: false, motionBlur: false, dynamicLights: 2, particles: 0.4, rain: 0.4 },
  mid: { tier: 'mid', pixelRatio: 1.25, msaa: 2, reflections: 0.33, shadowSize: 1024, volumetrics: 1, bloomMips: 5, dof: false, motionBlur: false, dynamicLights: 4, particles: 0.7, rain: 0.7 },
  high: { tier: 'high', pixelRatio: 1.75, msaa: 4, reflections: 0.5, shadowSize: 1024, volumetrics: 2, bloomMips: 6, dof: true, motionBlur: true, dynamicLights: 6, particles: 1, rain: 1 },
  max: { tier: 'max', pixelRatio: 2.2, msaa: 4, reflections: 0.5, shadowSize: 2048, volumetrics: 2, bloomMips: 6, dof: true, motionBlur: true, dynamicLights: 8, particles: 1, rain: 1 },
};

/* ------------------------------------------------------------------ the alley */
const MAG: Vec3Tuple = [1, 0.03, 0.42];
const CYA: Vec3Tuple = [0.03, 0.72, 1];
const WARM: Vec3Tuple = [1, 0.4, 0.1];
const ACID: Vec3Tuple = [0.78, 1, 0.03];
const RED: Vec3Tuple = [1, 0.035, 0.06];
const lights: LevelLight[] = [];
const alley = new Alley(gl);
const soup = new Soup();

function tube(pos: Vec3Tuple, half: Vec3Tuple, rgb: Vec3Tuple, group: -1 | 0 | 1 | 2, o: { glow?: number; power?: number; range?: number; r?: number; light?: boolean } = {}): void {
  const r = o.r ?? 0.022;
  const h = half.map((v) => Math.max(Math.abs(v), r)) as Vec3Tuple;
  soup.box(pos, h, rgb, 4, o.glow ?? 14);
  if (o.light !== false) lights.push({ id: `t${lights.length}`, type: 'tube', pos, dir: half, color: rgb, intensity: o.power ?? 5, range: o.range ?? 6, group, volumetric: true });
}
function build(): void {
  const wall: Vec3Tuple = [0.2, 0.2, 0.23];
  soup.box([0, -0.25, 12], [5, 0.25, 19], [0.05, 0.05, 0.058], 1);
  // left (+x): noodle bar
  soup.box([4.15, 4.6, 12], [0.4, 4.6, 19], wall, 0);
  soup.box([3.55, 0.52, 7], [0.42, 0.52, 2.9], [0.16, 0.07, 0.04], 3);
  soup.box([3.5, 1.07, 7], [0.52, 0.035, 3.0], [0.3, 0.2, 0.12], 2);
  soup.box([3.72, 1.95, 7], [0.02, 0.62, 2.7], [1, 0.42, 0.14], 4, 0.55);
  for (let i = 0; i < 7; i++) soup.box([3.66, 1.42 + (i % 2) * 0.42, 4.7 + i * 0.75], [0.05, 0.13 + 0.04 * (i % 3), 0.2], [0.05, 0.03, 0.03], 2);
  soup.box([3.2, 2.72, 7], [0.95, 0.03, 3.2], [0.32, 0.03, 0.05], 2, 1, new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), 0.22));
  for (let i = 0; i < 5; i++) {
    const z = 4.7 + i * 1.15;
    soup.ball([2.62, 2.18, z], [0.2, 0.25, 0.2], WARM, 5.5);
    soup.box([2.62, 2.46, z], [0.09, 0.03, 0.09], [0.03, 0.02, 0.02], 2);
    if (i % 2 === 0) lights.push({ id: `lan${i}`, type: 'point', pos: [2.62, 2.18, z], color: WARM, intensity: 2.6, range: 5.5, group: -1, volumetric: true });
  }
  // right (-x): shutters, machine, signs
  soup.box([-3.95, 4.6, 12], [0.4, 4.6, 19], wall, 0);
  soup.box([-3.5, 1.35, 3.0], [0.08, 1.35, 1.5], [0.17, 0.2, 0.24], 5);
  soup.box([-3.1, 1.0, 6.1], [0.42, 1.0, 0.55], [0.1, 0.12, 0.16], 2);
  soup.box([-2.67, 1.15, 6.1], [0.015, 0.7, 0.42], [0.45, 0.85, 1], 4, 1.6);
  for (let i = 0; i < 12; i++) soup.box([-2.65, 0.66 + Math.floor(i / 4) * 0.42, 5.8 + (i % 4) * 0.2], [0.012, 0.12, 0.055], [[0.7, 0.05, 0.1], [0.05, 0.3, 0.6], [0.7, 0.5, 0.05]][i % 3] as Vec3Tuple, 2);
  lights.push({ id: 'vend', type: 'point', pos: [-2.4, 1.2, 6.1], color: [0.45, 0.85, 1], intensity: 1.6, range: 4, group: -1, volumetric: true });
  // blade sign: a frame, a ring of segments (Choir) facing the street
  soup.box([-2.75, 3.75, 9.0], [0.72, 1.35, 0.09], [0.02, 0.02, 0.028], 2);
  for (const s of [-1, 1]) {
    tube([-2.75 + s * 0.64, 3.75, 8.86], [0, 1.24, 0], MAG, 0, { power: 5, range: 7, light: s > 0 });
    tube([-2.75, 3.75 + s * 1.26, 8.86], [0.62, 0, 0], MAG, 0, { light: false });
  }
  for (let i = 0; i < 18; i++) {
    const a = (i / 18) * Math.PI * 2;
    soup.box([-2.75 + Math.cos(a) * 0.4, 4.2 + Math.sin(a) * 0.4, 8.86], [0.072, 0.02, 0.02], [1, 0.5, 0.75], 4, 11, new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), a + Math.PI / 2));
  }
  for (let i = 0; i < 3; i++) tube([-2.75, 3.35 - i * 0.24, 8.86], [0.4 - 0.1 * i, 0, 0], CYA, 1, { light: false, glow: 12 });
  // long cyan line on the right wall, far amber board, acid triangle
  tube([-3.5, 2.95, 14.5], [0, 0, 3.6], CYA, 1, { power: 5, range: 7 });
  tube([3.7, 3.5, 13.5], [0, 0, 1.8], MAG, 0, { power: 4, range: 6 });
  soup.box([0, 5, 27.4], [5, 5, 0.4], [0.14, 0.14, 0.17], 0);
  for (let i = 0; i < 24; i++) if ((i * 7) % 5 > 1) soup.box([-3.2 + (i % 6) * 1.25, 1.6 + Math.floor(i / 6) * 1.6, 26.98], [0.42, 0.55, 0.02], (i % 3 ? [1, 0.55, 0.25] : [0.4, 0.7, 1]) as Vec3Tuple, 4, 0.25 + 0.3 * ((i * 3) % 4));
  soup.box([1.1, 5.2, 26.7], [1.8, 0.62, 0.12], [0.03, 0.03, 0.03], 2);
  tube([1.1, 5.2 + 0.5, 26.55], [1.66, 0, 0], WARM, 2, { power: 6, range: 9, r: 0.03 });
  tube([1.1, 5.2 - 0.5, 26.55], [1.66, 0, 0], WARM, 2, { light: false, r: 0.03 });
  for (let i = 0; i < 5; i++) tube([-0.2 + i * 0.65, 5.2, 26.55], [0, 0.26, 0], WARM, 2, { light: false, r: 0.045 });
  // footbridge
  soup.box([0, 4.05, 18.6], [4, 0.16, 0.8], [0.12, 0.12, 0.14], 0);
  for (const z of [17.85, 19.35]) { soup.box([0, 5.15, z], [4, 0.03, 0.03], [0.1, 0.1, 0.12], 2); for (let i = 0; i < 9; i++) soup.box([-3.6 + i * 0.9, 4.65, z], [0.018, 0.5, 0.018], [0.1, 0.1, 0.12], 2); }
  tube([0, 3.84, 17.95], [2.9, 0, 0], ACID, -1, { power: 3.2, range: 6 });
  // clutter that breaks the planes: pipes, boxes, cables, vents
  for (const [x, z] of [[3.62, 3.4], [3.62, 11], [-3.42, 11.5], [-3.42, 5.1]] as const) { soup.box([x, 4, z], [0.06, 4, 0.06], [0.12, 0.13, 0.15], 2); soup.box([x, 2.2, z], [0.09, 0.05, 0.09], [0.16, 0.16, 0.18], 2); }
  for (const [x, y, z] of [[3.4, 4.3, 9.4], [-3.2, 4.4, 4.2], [3.4, 5.6, 15], [-3.2, 6, 13]] as const) { soup.box([x, y, z], [0.32, 0.3, 0.45], [0.2, 0.21, 0.23], 2); soup.box([x - Math.sign(x) * 0.33, y, z], [0.012, 0.2, 0.3], [0.03, 0.03, 0.04], 5); }
  for (let i = 0; i < 7; i++) soup.box([0, 5.6 + ((i * 5) % 7) * 0.22, 3 + i * 2.6], [3.6, 0.012, 0.012], [0.02, 0.02, 0.025], 2, 1, new Quaternion().setFromAxisAngle(new Vector3(0, 0, 1), 0.06 * ((i % 3) - 1)));
  for (const [x, z, s] of [[2.5, 2.2, 0.34], [2.9, 2.75, 0.3], [-2.9, 7.6, 0.33], [-2.4, 12.6, 0.36], [2.7, 13.2, 0.4]] as const) soup.box([x, s, z], [s, s, s], [0.24, 0.15, 0.08], 2, 1, new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), x + z));
  // light behind the camera, so the Runner's white has something to catch
  tube([-3.45, 2.5, 0.6], [0, 0, 1.5], MAG, 0, { power: 4.5, range: 6.5 });
  tube([3.6, 3.1, -0.4], [0, 0, 1.4], CYA, 1, { power: 4.5, range: 6.5 });
  // the gantry that slices the key light
  for (let i = 0; i < 5; i++) soup.box([0.1 + i * 0.62, 6.25, 13.4], [0.1, 0.02, 0.85], [0.05, 0.05, 0.06], 2);
  soup.box([1.35, 6.25, 12.6], [1.7, 0.05, 0.05], [0.05, 0.05, 0.06], 2);
  soup.box([1.35, 6.25, 14.2], [1.7, 0.05, 0.05], [0.05, 0.05, 0.06], 2);
}

/* ------------------------------------------------------------------ state */
const base = greybox().data;
const level: LevelData = {
  ...base, id: 'lantern', lights,
  groups: [{ channel: 0, color: MAG, mode: 'flicker', speed: 1, min: 0.6, max: 1 }, { channel: 1, color: CYA, mode: 'steady', speed: 1, min: 1, max: 1 }, { channel: 2, color: WARM, mode: 'pulse', speed: 0.5, min: 0.7, max: 1 }],
  keyLight: { type: 'spot', pos: [1.9, 8.2, 15.2], target: [-0.7, 0, 7.2], color: [0.72, 0.86, 1], intensity: 95, angle: 0.36, range: 17, volumetric: 1 },
  fog: { color: [0.012, 0.014, 0.03], density: 0.03, heightBase: 0, heightFalloff: 0.12 },
};
const groups = [new Vector3(...MAG), new Vector3(...CYA), new Vector3(...WARM)];
const look: FrameLook & { hero: Vector3 | null } = {
  time: { real: 0, realDt: 1 / 60, world: 0, worldDt: 1 / 60, heroDt: 1 / 60, scale: 1, burn: 0 },
  exposure: 1.15, damage: 0, lowHealth: 0, flash: 0, dead: 0, dof: 0, focus: 6, beat: 0, shocks: [], letterbox: 0, fade: 0, hero: new Vector3(0, 1.2, 0),
};
const state: AlleyState = { lights, groups, key: level.keyLight!, time: 0, slow: 0, rain: 1, wakes: [], heat: { pos: new Vector3(0, 0, 0), size: 0.1, amount: 0 } };
const camera = new PerspectiveCamera(52, 2, 0.1, 90);
let post: Post;
let tier: Tier = (q.get('tier') as Tier) || 'max';
let scale = Number(q.get('scale') ?? 1);
let walker: Figure;
let hero: Figure;

// A stand-in for the game's clock with the same rates (content/feel.json): ease in, 75 ms of near-freeze, snap.
const clock = { phase: 'off' as 'off' | 'on' | 'snap', hold: 0 };
function tick(dt: number): void {
  const t = look.time;
  t.realDt = dt;
  let target = 1;
  let rate = 16;
  if (clock.phase === 'on') { target = 0.16; rate = 26; }
  if (clock.phase === 'snap') {
    target = 0.035; rate = 60;
    clock.hold -= dt;
    if (clock.hold <= 0) clock.phase = 'off';
  }
  t.scale = damp(t.scale, target, rate, dt);
  const off = clock.phase === 'off';
  t.burn = damp(t.burn, off ? 0 : 1, off ? 11 : 9, dt);
  if (t.burn < 0.002) t.burn = 0;
  t.real += dt;
  t.worldDt = dt * t.scale;
  t.world += t.worldDt;
  t.heroDt = dt * (1 - 0.54 * t.burn);
  for (const s of look.shocks) s.age += dt * (s as { rate?: number }).rate!;
  for (let i = look.shocks.length - 1; i >= 0; i--) if (look.shocks[i]!.age >= 1) look.shocks.splice(i, 1);
  look.flash *= Math.exp(-dt * 9);
  look.damage *= Math.exp(-dt * 2.2);
  alley.advance(t.worldDt, t.heroDt);
  walker.pos.x -= t.worldDt * 1.35;
  if (walker.pos.x < -2.6) walker.pos.x = 2.4;
  const f = Math.sin(t.world * 31) * Math.sin(t.world * 17.3) > 0.82 ? 0.55 : 1;
  groups[0]!.set(...MAG).multiplyScalar(f);
  state.time = t.world;
  state.slow = t.burn;
  view.update(dt);
}

const cams: Record<string, { pos: Vec3Tuple; at: Vec3Tuple; fov?: number }> = {
  follow: { pos: [-0.56, 1.62, -2.75], at: [-0.4, 1.35, 6], fov: 52 },
  slow: { pos: [-0.62, 1.55, -2.35], at: [-0.42, 1.42, 6], fov: 45 },
  beam: { pos: [-1.9, 1.5, 2.6], at: [0.5, 2.1, 10], fov: 50 },
  shaft: { pos: [-1.7, 0.95, 3.6], at: [0.35, 2.05, 9.5], fov: 54 },
  sign: { pos: [-1.2, 2.2, 4.6], at: [-2.9, 3.6, 9], fov: 46 },
  far: { pos: [0.3, 2.2, 10.5], at: [0.2, 3.9, 20], fov: 50 },
  last: { pos: [-1.3, 0.85, 4.0], at: [0.9, 1.25, 7.2], fov: 36 },
  dark: { pos: [0.2, 1.4, 21], at: [-3, 0.6, 24], fov: 40 },
};
const view = {
  name: 'follow', pos: new Vector3(), at: new Vector3(), drift: 0, yaw: 0, sway: !still,
  go(n: string): void {
    const c = cams[n];
    if (!c) throw new Error(`no camera ${n}`);
    this.name = n;
    this.pos.set(...c.pos); this.at.set(...c.at);
    camera.fov = c.fov ?? 50;
    this.apply();
  },
  apply(): void {
    camera.position.copy(this.pos);
    camera.lookAt(this.at);
    if (this.yaw) camera.rotateY(this.yaw);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);
  },
  update(dt: number): void {
    this.yaw += this.drift * dt;
    if (this.sway) this.yaw = 0.05 * Math.sin(look.time.real * 0.5);
    this.apply();
  },
};

function makePost(): void {
  post?.dispose();
  post = createPost(gl, TIERS[tier]) as Post;
  resize();
}
function resize(): void {
  const w = innerWidth;
  const h = innerHeight;
  const dpr = still ? devicePixelRatio : Math.min(devicePixelRatio, 3);
  gl.setPixelRatio(dpr);
  gl.setSize(w, h, false);
  const s = still ? scale * dpr : Math.min(dpr, TIERS[tier].pixelRatio);
  const [rw, rh] = [Math.round(w * s), Math.round(h * s)];
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  alley.resize(rw, rh);
  post.resize(rw, rh, Math.round(w * dpr), Math.round(h * dpr));
}

const inputs = (): PostInputs => ({
  color: alley.resolved.texture, depth: alley.depth, distort: alley.distortTexture, camera, look, level, groups,
  key: { light: level.keyLight!, map: alley.keyMap, matrix: alley.keyMatrix },
});
let passes = 0;
/** A captured frame instead of the alley, when one is loaded. */
let real: { live: LiveFrame; dump: FrameDump } | null = null;
function replay(f: FrameDump): void {
  real = { live: loadFrame(f), dump: f };
  if (f.level) Object.assign(level, f.level);
  f.groups.forEach((g, k) => groups[k]?.fromArray(g));
  look.exposure = f.exposure;
  look.hero = null;
  camera.fov = f.fov;
  camera.near = f.near;
  camera.far = f.far;
  view.apply = () => {
    camera.matrixWorld.fromArray(f.matrix).decompose(camera.position, camera.quaternion, camera.scale);
    camera.aspect = f.aspect;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld(true);
  };
  view.apply();
  alley.resize(f.w, f.h);
  post.resize(f.w, f.h, canvas.width, canvas.height);
}
function frame(): void {
  gl.info.reset();
  const i = inputs();
  if (real) {
    alley.copy(real.live.color);
    i.depth = real.live.depth;
    i.distort = null;
    i.key = real.live.key && level.keyLight ? { light: level.keyLight, ...real.live.key } : null;
  } else alley.render(camera, state);
  post.volumetrics(i, alley.resolved);
  if (!real) alley.effects(state);
  post.finish(i);
  passes = post.countPasses();
}

const lab = {
  ready: false,
  look, level, state, config: postConfig, camera, alley, view,
  get post(): Post { return post; },
  get passes(): number { return passes; },
  /** Advances in 1/60 s steps; every step is a real frame for the look's own clock, only the last is drawn. */
  step(sec: number): void {
    const n = Math.max(1, Math.round(sec * 60));
    for (let k = 0; k < n; k++) {
      tick(sec / n);
      if (k < n - 1) post.timeline.update(look.time.burn, look.time.scale, look.time.realDt);
    }
  },
  render: frame,
  slow(on: boolean): void {
    if (on) clock.phase = 'on';
    else if (clock.phase === 'on') { clock.phase = 'snap'; clock.hold = 0.075; }
  },
  /** Straight into the settled state, without the entry. */
  held(on: boolean): void {
    clock.phase = on ? 'on' : 'off';
    look.time.burn = on ? 1 : 0;
    look.time.scale = on ? 0.16 : 1;
    post.timeline.reset();
    state.slow = look.time.burn;
  },
  shock(pos: Vec3Tuple = [0.3, 1.2, 7.4], radius = 3.2, strength = 1, life = 0.55): void {
    look.shocks.push(Object.assign({ pos: new Vector3(...pos), age: 0, strength, radius }, { rate: 1 / life }));
  },
  grade(id: LevelId): void { level.id = id; },
  cam(n: string): void { view.go(n); },
  set(o: Partial<FrameLook>): void { Object.assign(look, o); },
  tier(t: Tier): void { tier = t; makePost(); },
  scale(s: number): void { scale = s; resize(); },
  regrade(): void { post.regrade(); },
  /** Milliseconds per pass on this machine (software GL here: only the proportions mean anything). */
  profile(rounds = 3): Record<string, number> {
    const ctx = gl.getContext();
    const px = new Uint8Array(4);
    const out: Record<string, number> = {};
    const screen = (post as unknown as { screen: { draw(m: { name: string }, ...r: unknown[]): void } }).screen;
    const real = screen.draw.bind(screen);
    const wait = (): void => {
      gl.setRenderTarget(null);
      ctx.readPixels(0, 0, 1, 1, ctx.RGBA, ctx.UNSIGNED_BYTE, px);
    };
    frame();
    screen.draw = (m, ...r) => {
      wait();
      const t = performance.now();
      for (let k = 0; k < rounds; k++) real(m, ...r);
      wait();
      out[m.name] = Math.round(((out[m.name] ?? 0) + (performance.now() - t) / rounds) * 10) / 10;
    };
    frame();
    wait();
    screen.draw = real;
    return out;
  },
  figures: alley.figures,
  /** Run the chain on a captured frame (see post.frame.ts), given as an object or a URL. */
  async frame(f: FrameDump | string): Promise<void> {
    replay(typeof f === 'string' ? ((await (await fetch(f)).json()) as FrameDump) : f);
  },
};
(window as unknown as { __lab: typeof lab }).__lab = lab;

/* ------------------------------------------------------------------ start */
async function start(): Promise<void> {
  build();
  await alley.load();
  alley.setStatic(soup);
  hero = alley.addFigure({ clip: 'Pistol_Aim_Neutral', pos: [0, 0, 0], yaw: 0, hero: true, tint: [0.03, 0.72, 1] });
  alley.addFigure({ clip: 'Pistol_Aim_Neutral', pos: [1.25, 0, 7.4], yaw: Math.PI + 0.12, tint: ACID });
  alley.addFigure({ clip: 'Pistol_Idle_Loop', pos: [-1.75, 0, 9.6], yaw: Math.PI - 0.2, tint: ACID, time: 0.6 });
  walker = alley.addFigure({ clip: 'Walk_Loop', pos: [0.55, 0, 9.0], yaw: -Math.PI / 2, tint: ACID, time: 0.3 });
  alley.addFigure({ clip: 'Jog_Fwd_Loop', pos: [0.75, 0, 13.4], yaw: Math.PI, tint: MAG, time: 0.5 });
  alley.addFigure({ clip: 'Pistol_Aim_Down', pos: [-1.5, 4.21, 18.2], yaw: Math.PI, tint: RED });
  alley.addFigure({ clip: 'Hit_Knockback', pos: [-0.75, 0, 6.6], yaw: Math.PI + 0.5, tilt: -0.95, lift: 0.75, tint: ACID, time: 0.28 });
  void hero;
  view.go(q.get('cam') ?? 'follow');
  makePost();
  tick(1 / 60);
  const url = q.get('frame');
  if (url) await lab.frame(url);
  lab.ready = true;
  if (still) return;
  controls();
  addEventListener('resize', resize);
  let last = performance.now();
  gl.setAnimationLoop((now) => {
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    tick(dt);
    frame();
  });
}

/* ------------------------------------------------------------------ hands-on controls */
function controls(): void {
  const ui = document.getElementById('ui')!;
  const slow = document.getElementById('slow')!;
  ui.hidden = slow.hidden = false;
  slow.onclick = () => lab.slow(clock.phase !== 'on');
  const button = (t: string, f: () => void): void => {
    const b = document.createElement('button');
    b.textContent = t;
    b.onclick = f;
    ui.append(b);
  };
  const select = (list: string[], v: string, f: (s: string) => void): void => {
    const s = document.createElement('select');
    for (const x of list) s.add(new Option(x, x, x === v, x === v));
    s.onchange = () => f(s.value);
    ui.append(s);
  };
  const slider = (t: string, v: number, max: number, f: (v: number) => void): void => {
    const l = document.createElement('label');
    const i = document.createElement('input');
    i.type = 'range'; i.min = '0'; i.max = String(max); i.step = String(max / 200); i.value = String(v);
    i.oninput = () => f(Number(i.value));
    l.append(t, i);
    ui.append(l);
  };
  select(Object.keys(postConfig.grades), 'lantern', (s) => lab.grade(s as LevelId));
  select(Object.keys(cams), 'follow', (s) => view.go(s));
  select(Object.keys(TIERS), tier, (s) => lab.tier(s as Tier));
  button('Shock', () => lab.shock());
  button('Hurt', () => { look.damage = 1; });
  button('Flash', () => { look.flash = 1; });
  slider('Focus blur', 0, 1, (v) => { look.dof = v; });
  slider('Focus', 7, 24, (v) => { look.focus = v; });
  slider('Exposure', look.exposure, 3, (v) => { look.exposure = v; });
  slider('Low health', 0, 1, (v) => { look.lowHealth = v; });
  slider('Down', 0, 1, (v) => { look.dead = v; });
  slider('Bars', 0, 1, (v) => { look.letterbox = v; });
}
void start();
