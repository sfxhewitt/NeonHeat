/**
 * AI lab: the squad against a scripted Runner, from above and over the Runner's shoulder, with the real physics and
 * animation (add &fake for the stand-ins).
 *   ?scene=hall|rush|bounds|heavy|sniper|drones|boss|mixed|heatwave  &pilot=novice|expert|stroll|still  &seed=1  &view=both|top|third  &god  &still
 *   &level=<id> plays the authored encounters of a baked level instead of the proving ground.
 * window.__lab: ready, step(sec), render(), sim, slow(on), skip(sec) (fast forward without drawing).
 */
import {
  AmbientLight, Bone, BoxGeometry, BufferAttribute, BufferGeometry, Color, DirectionalLight, Fog, Group, HemisphereLight, InstancedMesh, LineBasicMaterial, LineSegments, Matrix4, Mesh, MeshBasicMaterial,
  MeshLambertMaterial, MeshStandardMaterial, PerspectiveCamera, Quaternion, Scene, Skeleton, SkinnedMesh, SphereGeometry, Vector3, WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import rig from '../content/rig.json';
import { createAnimator, loadClips } from '../src/anim';
import { loadLevel } from '../src/assets/load';
import { greybox, greyProps } from '../src/assets/greybox';
import type { Foe } from '../src/ai/foe';
import { navTriangles } from '../src/ai/navbuild';
import type { Animator, AnimInput, EnemyType, LevelId, LoadedLevel, WorldPose } from '../src/core/contracts';
import { damp } from '../src/core/math';
import { createPhysics } from '../src/physics';
import { arena, EXPERT, fighter, NOVICE, Sim, type Pilot, type SimOptions } from './ai.sim';

const params = new URLSearchParams(location.search), still = params.has('still'), scene0 = params.get('scene') ?? 'hall', view = params.get('view') ?? 'both';
const SCENES: Record<string, EnemyType[][] | null> = {
  hall: null, heatwave: null,
  rush: [['rusher', 'rusher', 'gunner', 'gunner'], ['rusher', 'rusher', 'rusher']],
  bounds: [['shotgunner', 'shotgunner', 'gunner', 'gunner', 'gunner']],
  heavy: [['heavy', 'gunner', 'gunner']],
  sniper: [['gunner', 'gunner', 'gunner', 'rusher', 'gunner', 'sniper']],
  drones: [['drone', 'drone', 'drone', 'gunner', 'gunner']],
  boss: [['boss']],
  mixed: [['gunner', 'gunner', 'rusher', 'shotgunner'], ['gunner', 'heavy', 'rusher', 'sniper', 'drone', 'gunner']],
};
const COLOUR: Record<string, number> = { gunner: 0xff4a55, rusher: 0xffa53a, shotgunner: 0xd86bff, heavy: 0xff2f3c, sniper: 0xf4ff52, drone: 0x74d8ff, boss: 0xff2f86 };

const canvas = document.getElementById('c') as HTMLCanvasElement;
const flat = canvas.getContext('2d')!;
const glCanvas = document.createElement('canvas');
const gl = new WebGLRenderer({ canvas: glCanvas, antialias: true, preserveDrawingBuffer: true });
const world = new Scene();
const camera = new PerspectiveCamera(52, 2, 0.05, 90);
world.background = new Color(0x0b0d1a);
world.fog = new Fog(0x0b0d1a, 14, 46);
const key = new DirectionalLight(0xcfe0ff, 2.2);
key.position.set(5, 9, -6);
world.add(new HemisphereLight(0x8fa4ff, 0x191426, 1.6), new AmbientLight(0x404a70, 0.8), key);

/* ------------------------------------------------------------------ bodies */
let body: { geometry: BufferGeometry } | null = null;
const HEADS = rig.bones.map((b) => new Vector3(b.head[0], b.head[1], b.head[2]));
const P = new Vector3(), Q = new Quaternion(), ONE = new Vector3(1, 1, 1);

class Doll {
  readonly root = new Group();
  private readonly bones: Bone[];
  private readonly mat: MeshStandardMaterial;
  constructor(colour: number, girth: number) {
    this.bones = HEADS.map(() => new Bone());
    for (const b of this.bones) { b.matrixAutoUpdate = false; b.matrixWorldAutoUpdate = false; }
    const inv = HEADS.map((h) => new Matrix4().makeTranslation(-h.x, -h.y, -h.z));
    this.mat = new MeshStandardMaterial({ color: new Color(colour).lerp(new Color(0x20222e), 0.45), roughness: 0.6 });
    const m = new SkinnedMesh(body!.geometry, this.mat);
    m.frustumCulled = false;
    m.bindMode = 'detached';
    m.bind(new Skeleton(this.bones, inv), new Matrix4());
    this.root.add(m);
    this.girth = girth;
    world.add(this.root);
  }
  private readonly girth: number;
  set(p: WorldPose, glow: number, flash: number, dissolve: number, colour: number): void {
    ONE.setScalar(this.girth);
    this.bones.forEach((b, i) => { P.fromArray(p.p, i * 3); Q.fromArray(p.q, i * 4); b.matrixWorld.compose(P, Q, ONE); });
    this.mat.emissive.set(colour).multiplyScalar(0.12 + glow * 0.3 + flash * 1.6);
    this.mat.transparent = dissolve > 0;
    this.mat.opacity = 1 - dissolve;
    this.root.visible = dissolve < 0.98;
  }
  dispose(): void { world.remove(this.root); this.mat.dispose(); }
}
const dolls = new Map<number, { doll: Doll; gun: Mesh | null }>();
const gunGeo = new BoxGeometry(0.05, 0.09, 0.55).translate(0, 0.02, 0.18);
const gunMat = new MeshLambertMaterial({ color: 0x15161d });
const droneGeo = new BoxGeometry(0.62, 0.16, 0.5);

/* ------------------------------------------------------------------ the fight */
let sim: Sim;
let base: LoadedLevel;
let heroAnim: Animator;
let heroDoll: Doll;
const heroIn: AnimInput = { dt: 0, pos: new Vector3(), yaw: 0, vel: new Vector3(), grounded: true, aiming: 0, aimYaw: 0, aimPitch: 0, weapon: 'twins', crouch: 0, diveDir: new Vector3(0, 0, 1), diveT: 0 };
let boxes: InstancedMesh;
const props: Mesh[] = [];
const panes: { id: string; mesh: Mesh }[] = [];
const trails = new Map<number, number[]>();
const booms: { m: Mesh; age: number; r: number }[] = [];
const lasers = new Map<number, { from: Vector3; to: Vector3; charge: number }>();
const says: { x: number; y: number; z: number; t: number }[] = [];
let camYaw = 0;
let nav: number[][] = [];

const bulletGeo = new BufferGeometry().setAttribute('position', new BufferAttribute(new Float32Array(170 * 6), 3)).setAttribute('color', new BufferAttribute(new Float32Array(170 * 6), 3));
const bulletLines = new LineSegments(bulletGeo, new LineBasicMaterial({ vertexColors: true, toneMapped: false }));
bulletLines.frustumCulled = false;
world.add(bulletLines);

async function start(): Promise<void> {
  const assets = `${import.meta.env.BASE_URL}assets/`, fake = params.has('fake');
  const [gltf, bank] = await Promise.all([new GLTFLoader().loadAsync(`${assets}characters/mannequin.glb`), loadClips(`${assets}anim/`)]);
  gltf.scene.traverse((o) => { if ((o as Mesh).isMesh) body = { geometry: (o as Mesh).geometry }; });
  const id = params.get('level') as LevelId | null;
  base = id ? await loadLevel(`${assets}levels/${id}/`) : greybox();
  const waves = SCENES[scene0];
  const o: SimOptions = { level: waves ? arena(base, waves, { faction: (params.get('faction') as 'kurogane' | null) ?? 'kurogane' }) : base, props: greyProps, seed: Number(params.get('seed') ?? 1), difficulty: Number(params.get('difficulty') ?? 1) };
  if (!fake) { o.physics = (bus) => createPhysics(bus); o.animator = (m) => createAnimator(bank, { style: m === 'heavy' || m === 'boss' ? m : 'runner' }); }
  sim = await new Sim(o).init();
  sim.god = params.has('god');
  const p = params.get('pilot') ?? 'novice';
  sim.pilot = p === 'stroll' || p === 'still' ? stroll(p === 'still' ? 0 : 6) : fighter(p === 'expert' ? EXPERT : NOVICE);
  if (scene0 === 'heatwave') sim.ai.startHeatwave();
  heroAnim = createAnimator(bank, { style: 'runner' });
  heroDoll = new Doll(0xf4f6ff, 1);
  sim.on('explosion', (e) => { const m = new Mesh(new SphereGeometry(1, 16, 10), new MeshBasicMaterial({ color: 0xffa040, transparent: true })); m.position.copy(e.pos); world.add(m); booms.push({ m, age: 0, r: e.radius }); });
  sim.on('sniperAim', (e) => { if (e.charge > 0) lasers.set(e.id, { from: e.from.clone(), to: e.to.clone(), charge: e.charge }); else lasers.delete(e.id); });
  sim.on('enemyAlert', (e) => says.push({ x: e.pos.x, y: e.pos.y + 0.35, z: e.pos.z, t: 0.8 }));
  build();
  resize();
}
/** Wanders about looking at the nearest foe and never fires: for watching what they do. */
function stroll(width: number): Pilot {
  let t = 0;
  return (s, dt) => {
    t += dt;
    const h = s.hero, start = base.data.playerStart.pos, n = [...s.living].sort((a, b) => a.heroDist - b.heroDist)[0];
    if (n) h.yaw = damp(h.yaw, h.yaw + Math.atan2(Math.sin(Math.atan2(n.pos.x - h.pos.x, n.pos.z - h.pos.z) - h.yaw), Math.cos(Math.atan2(n.pos.x - h.pos.x, n.pos.z - h.pos.z) - h.yaw)), 3, dt);
    h.move.set(start[0] + Math.sin(t * 0.5) * width - h.pos.x, 0, start[2] + 3.4 + Math.sin(t * 0.31) * width * 0.3 - h.pos.z).multiplyScalar(0.8);
  };
}

function build(): void {
  const l = base.data, m = new Matrix4(), mat = new MeshLambertMaterial({ color: 0xffffff });
  boxes = new InstancedMesh(new BoxGeometry(1, 1, 1), mat, l.colliders.length + l.gates.length);
  const c = new Color();
  l.colliders.forEach((b, i) => {
    boxes.setMatrixAt(i, m.compose(P.set(...b.c), Q.set(...(b.q ?? [0, 0, 0, 1])), new Vector3(b.h[0] * 2, b.h[1] * 2, b.h[2] * 2)));
    const top = b.c[1] + b.h[1];
    boxes.setColorAt(i, c.set(top < 0.05 ? 0x20222f : b.h[1] > 1.5 ? 0x3a3d52 : 0x565b78));
  });
  boxes.count = l.colliders.length;
  world.add(boxes);
  for (const g of l.glass) {
    const pane = new Mesh(new BoxGeometry(...g.size), new MeshBasicMaterial({ color: 0x5fb6e8, transparent: true, opacity: 0.16, depthWrite: false }));
    pane.position.set(...g.pos);
    pane.quaternion.set(...g.q);
    world.add(pane);
    panes.push({ id: g.id, mesh: pane });
  }
  sim.on('glassBreak', (e) => { const p = panes.find((x) => x.id === e.id); if (p) p.mesh.visible = false; });
  nav = navTriangles(sim.ctx.nav.mesh!);
}

/* ------------------------------------------------------------------ frame */
let owed = 0;
function step(sec: number): void {
  owed += sec;
  while (owed > 1 / 120) {
    const dt = Math.min(owed, 1 / 60);
    owed -= dt;
    sim.step(dt);
    follow(dt);
  }
}
function follow(dt: number): void {
  const h = sim.hero, t = sim.time;
  heroIn.dt = t.heroDt; heroIn.pos.copy(h.pos); heroIn.yaw = h.yaw; heroIn.vel.copy(h.vel); heroIn.grounded = h.mover.grounded; heroIn.aiming = h.fire || sim.slow ? 1 : 0.6; heroIn.aimYaw = h.yaw;
  heroIn.aimPitch = h.target ? Math.atan2(h.target.chest.y - h.chest.y, h.target.heroDist || 5) : 0; heroIn.diveDir.copy(h.diveDir); heroIn.diveT = h.diving ? Math.min(1, h.diveT / 0.77) : 0;
  if (h.diving && heroAnim.action !== 'dive') heroAnim.play('dive');
  else if (!h.diving && heroAnim.action === 'dive') heroAnim.play('diveland');
  else if (heroAnim.action === 'diveland' && h.diveT === 0) heroAnim.play('getup');
  heroAnim.update(heroIn);
  camYaw = damp(camYaw, camYaw + Math.atan2(Math.sin(h.yaw - camYaw), Math.cos(h.yaw - camYaw)), 7, dt);
  for (const b of booms) b.age += t.worldDt;
  for (const s of says) s.t -= t.worldDt;
  while (says.length && says[0]!.t <= 0) says.shift();
  for (const f of sim.foes) {
    if (!f.present) { trails.delete(f.id); continue; }
    const l = trails.get(f.id) ?? [];
    if (l.length < 2 || Math.hypot(l[l.length - 2]! - f.pos.x, l[l.length - 1]! - f.pos.z) > 0.2) l.push(f.pos.x, f.pos.z);
    if (l.length > 60) l.splice(0, 2);
    trails.set(f.id, l);
  }
}

function resize(): void {
  canvas.width = innerWidth;
  canvas.height = innerHeight;
}
addEventListener('resize', resize);

function render(): void {
  const w = canvas.width, h = canvas.height, b = base.data.bounds;
  const topW = view === 'third' ? 0 : view === 'top' ? w : Math.min(Math.round(w * 0.42), Math.round((h * (b.max[0] - b.min[0] + 1)) / (b.max[2] - b.min[2] + 1)));
  flat.fillStyle = '#07080f';
  flat.fillRect(0, 0, w, h);
  if (view !== 'top') third(topW, w - topW, h);
  if (topW) plan(topW, h);
}

function third(x: number, w: number, h: number): void {
  gl.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  const hero = sim.hero, fx = Math.sin(camYaw), fz = Math.cos(camYaw), far = 3.1;
  const at = new Vector3(hero.pos.x - fx * far - fz * 0.55, hero.pos.y + 1.75, hero.pos.z - fz * far + fx * 0.55);
  const dir = at.clone().sub(P.set(hero.pos.x, hero.pos.y + 1.5, hero.pos.z)), len = dir.length();
  dir.normalize();
  const hit = { point: new Vector3(), normal: new Vector3(), dist: 0, surface: 'concrete' as const, ref: { kind: 'static' as const } };
  if (sim.physics.raycast(P, dir, len, 1, hit as never)) at.copy(P).addScaledVector(dir, Math.max(0.6, hit.dist - 0.2));
  camera.position.copy(at);
  camera.lookAt(at.x + fx * 8, at.y - 0.55, at.z + fz * 8);

  heroDoll.set(heroAnim.pose, 0, 0, 0, 0x2bf0ff);
  const seen = new Set<number>();
  for (const f of sim.foes) {
    if (!f.present) continue;
    seen.add(f.id);
    let d = dolls.get(f.id);
    if (!d) {
      const c = COLOUR[f.type]!;
      const doll = f.type === 'drone' ? null : new Doll(c, 1);
      const gun = f.type === 'drone' ? new Mesh(droneGeo, new MeshStandardMaterial({ color: 0x2a2c38, emissive: c })) : f.weapon ? new Mesh(gunGeo, gunMat) : null;
      if (gun) world.add(gun);
      d = { doll: doll as Doll, gun };
      dolls.set(f.id, d);
    }
    d.doll?.set(f.pose, f.glow, f.flash, f.dissolve, COLOUR[f.type]!);
    if (d.gun) {
      if (f.type === 'drone') { d.gun.position.copy(f.pos); d.gun.quaternion.fromArray(f.pose.q); (d.gun.material as MeshStandardMaterial).emissiveIntensity = 0.2 + f.glow * 0.6 + f.flash; } else { d.gun.position.copy(f.weaponPos); d.gun.quaternion.copy(f.weaponQuat); d.gun.visible = f.dissolve < 0.6; }
    }
  }
  for (const [id, d] of dolls) if (!seen.has(id)) { d.doll?.dispose(); if (d.gun) world.remove(d.gun); dolls.delete(id); }

  // Loose furniture.
  sim.physics.props.forEach((p, i) => {
    let m = props[i];
    if (!m || m.userData.of !== p) {
      if (m) world.remove(m);
      const def = greyProps[p.type], hx = def?.half ?? [0.03, 0.05, 0.25];
      m = new Mesh(new BoxGeometry(hx[0] * 2, hx[1] * 2, hx[2] * 2), new MeshLambertMaterial({ color: p.type === 'barrel' ? 0xc8552a : 0x7d6a4e }));
      m.userData.of = p;
      m.visible = !!def;
      props[i] = m;
      world.add(m);
    }
    m.position.copy(p.pos);
    m.quaternion.copy(p.quat);
    if (!p.alive) m.visible = false;
  });
  for (let i = booms.length - 1; i >= 0; i--) {
    const e = booms[i]!, k = e.age / 0.45;
    e.m.scale.setScalar(0.3 + e.r * Math.sqrt(Math.min(1, k)));
    (e.m.material as MeshBasicMaterial).opacity = Math.max(0, 0.7 * (1 - k));
    if (k > 1) { world.remove(e.m); booms.splice(i, 1); }
  }
  const pos = bulletGeo.getAttribute('position') as BufferAttribute, col = bulletGeo.getAttribute('color') as BufferAttribute;
  let n = 0;
  const seg = (a: Vector3, c: Vector3, r: number, g: number, bl: number): void => {
    pos.setXYZ(n, a.x, a.y, a.z); pos.setXYZ(n + 1, c.x, c.y, c.z);
    col.setXYZ(n, r, g, bl); col.setXYZ(n + 1, r, g, bl);
    n += 2;
  };
  for (const k of sim.bullets) if (k.on) seg(k.pos, P.copy(k.pos).addScaledVector(k.dir, -Math.min(1.1, k.speed * 0.02)), k.hero ? 0.5 : 1, k.hero ? 1 : 0.55, k.hero ? 1 : 0.15);
  for (const k of lasers.values()) seg(k.from, k.to, 1, k.charge > 0.8 ? 0.9 : 0.05, k.charge > 0.8 ? 0.8 : 0.1);
  bulletGeo.setDrawRange(0, n);
  pos.needsUpdate = col.needsUpdate = true;
  gl.render(world, camera);
  flat.drawImage(glCanvas, x, 0, w, h);

  // Who is about to do what.
  flat.font = `${Math.max(9, Math.round(h / 34))}px system-ui`;
  flat.textAlign = 'center';
  for (const f of sim.living) {
    P.copy(f.head).project(camera);
    if (P.z > 1 || Math.abs(P.x) > 1 || Math.abs(P.y) > 1) continue;
    const sx = x + (P.x * 0.5 + 0.5) * w, sy = (0.5 - P.y * 0.5) * h - h / 24;
    flat.fillStyle = f.token ? '#ffffff' : '#9aa3c4';
    flat.fillText(f.act, sx, sy - 5);
    flat.fillStyle = '#1b1e2c';
    flat.fillRect(sx - 12, sy, 24, 3);
    flat.fillStyle = `rgb(255,${Math.round(210 - 190 * f.threat)},60)`;
    flat.fillRect(sx - 12, sy, 24 * f.threat, 3);
  }
  for (const s of says) {
    P.set(s.x, s.y + 0.25, s.z).project(camera);
    if (P.z < 1 && Math.abs(P.x) < 1) { flat.fillStyle = '#ffe14a'; flat.fillText('!', x + (P.x * 0.5 + 0.5) * w, (0.5 - P.y * 0.5) * h); }
  }
  flat.textAlign = 'left';
  flat.fillStyle = '#8df5c0';
  flat.fillText(`${sim.time.world.toFixed(1)}s  hp ${sim.hero.hp.toFixed(0)}  left ${sim.ai.encounter?.left ?? 0}${sim.slow ? '  SLOWBURN' : ''}${sim.ai.bossInfo ? `  boss ${(sim.ai.bossInfo.hp * 100).toFixed(0)}%` : ''}`, x + 8, h - 8);
}

function plan(w: number, h: number): void {
  const l = base.data, b = l.bounds, k = Math.min(w / (b.max[0] - b.min[0] + 1), h / (b.max[2] - b.min[2] + 1)), ox = w / 2, oz = h / 2, mx = (b.min[0] + b.max[0]) / 2, mz = (b.min[2] + b.max[2]) / 2;
  const X = (x: number): number => ox - (x - mx) * k, Z = (z: number): number => oz - (z - mz) * k;
  flat.save();
  flat.beginPath();
  flat.rect(0, 0, w, h);
  flat.clip();
  for (const t of nav) {
    const up = Math.min(1, Math.max(0, (t[1]! - b.min[1]) / 4));
    flat.fillStyle = t[9] ? '#1c3350' : `rgb(${20 + up * 30},${26 + up * 4},${36 + up * 34})`;
    flat.beginPath();
    flat.moveTo(X(t[0]!), Z(t[2]!)); flat.lineTo(X(t[3]!), Z(t[5]!)); flat.lineTo(X(t[6]!), Z(t[8]!));
    flat.fill();
  }
  flat.fillStyle = '#4a4f69';
  for (const c of l.colliders) if (c.c[1] + c.h[1] > b.min[1] + 0.4 && c.c[1] - c.h[1] < b.min[1] + 1.7) {
    flat.save();
    flat.translate(X(c.c[0]), Z(c.c[2]));
    if (c.q) flat.rotate(2 * Math.atan2(c.q[1], c.q[3]));
    flat.fillRect(-c.h[0] * k, -c.h[2] * k, c.h[0] * 2 * k, c.h[2] * 2 * k);
    flat.restore();
  }
  flat.fillStyle = '#8d8a3c';
  for (const c of sim.ctx.covers.list) flat.fillRect(X(c.x) - 1.5, Z(c.z) - 1.5, 3, 3);
  for (const s of sim.bullets) if (s.on) {
    flat.strokeStyle = s.hero ? '#6ff' : '#fa5';
    flat.beginPath(); flat.moveTo(X(s.pos.x), Z(s.pos.z)); flat.lineTo(X(s.pos.x - s.dir.x), Z(s.pos.z - s.dir.z)); flat.stroke();
  }
  for (const f of sim.foes) if (f.present) dot(f, X, Z, k);
  const p = sim.hero;
  flat.fillStyle = '#fff';
  flat.beginPath(); flat.arc(X(p.pos.x), Z(p.pos.z), 4.5, 0, 7); flat.fill();
  flat.strokeStyle = '#2bf0ff';
  flat.beginPath(); flat.moveTo(X(p.pos.x), Z(p.pos.z)); flat.lineTo(X(p.pos.x + Math.sin(p.yaw) * 1.2), Z(p.pos.z + Math.cos(p.yaw) * 1.2)); flat.stroke();
  flat.fillStyle = '#7f88ab';
  flat.font = `${Math.max(9, Math.round(h / 34))}px system-ui`;
  flat.fillText(`${sim.ctx.squad.beat}  ${sim.ctx.squad.shooters}/${sim.ctx.squad.maxShooters} shooting`, 6, h - 8);
  flat.restore();
}
function dot(f: Foe, X: (x: number) => number, Z: (z: number) => number, k: number): void {
  const c = `#${COLOUR[f.type]!.toString(16).padStart(6, '0')}`, t = trails.get(f.id) ?? [], x = X(f.pos.x), z = Z(f.pos.z);
  if (!f.alive) { flat.strokeStyle = '#555c78'; flat.strokeRect(x - 2, z - 2, 4, 4); return; }
  flat.strokeStyle = c;
  flat.globalAlpha = 0.45;
  flat.beginPath();
  for (let i = 0; i < t.length; i += 2) if (i) flat.lineTo(X(t[i]!), Z(t[i + 1]!)); else flat.moveTo(X(t[i]!), Z(t[i + 1]!));
  flat.stroke();
  flat.globalAlpha = 1;
  flat.fillStyle = c;
  flat.beginPath(); flat.arc(x, z, Math.max(3, f.cfg.radius * k), 0, 7); flat.fill();
  if (f.token) { flat.strokeStyle = '#fff'; flat.stroke(); }
  flat.strokeStyle = '#fff';
  flat.beginPath(); flat.moveTo(x, z); flat.lineTo(x - Math.sin(f.yaw) * k * 0.7, z - Math.cos(f.yaw) * k * 0.7); flat.stroke();
  if (f.role !== 'none') { flat.fillStyle = '#ffe14a'; flat.fillText(f.role, x + 6, z - 4); }
}

const lab = {
  ready: false, step, render,
  get sim(): Sim { return sim; },
  slow: (on: boolean): void => sim.setSlow(on),
  skip: (sec: number): void => step(sec),
};
(window as unknown as { __lab: typeof lab }).__lab = lab;
document.getElementById('menu')!.innerHTML = still ? '' : Object.keys(SCENES).map((s) => `<a href="?scene=${s}&pilot=${params.get('pilot') ?? 'novice'}${params.has('god') ? '&god' : ''}">${s}</a>`).join('');
void start().then(() => {
  lab.ready = true;
  render();
  if (still) return;
  let last = performance.now();
  const loop = (now: number): void => { step(Math.min(0.05, (now - last) / 1000)); last = now; render(); requestAnimationFrame(loop); };
  requestAnimationFrame(loop);
});
