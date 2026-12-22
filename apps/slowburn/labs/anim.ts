/**
 * Animation lab: the mannequin (or ?model=runner, guard...) skinned with src/anim's pose on a plain floor, the real guns in
 * the sockets (boxes until they load, or with ?boxes) and, on the mannequin, the stand-in coat. By hand: WASD or arrows run, mouse orbits and aims, left button fires, Space dives where you are
 * running, Shift = Slowburn, 1-5 weapons, R reload; buttons for the rest. From a script (?still):
 *   __lab.set({ weapon, style, aiming, yaw, pitch, coat }); __lab.run(dirDeg, speed); __lab.dive(dirDeg); __lab.play('roll');
 *   __lab.cam(yawDeg, dist, height, fov, lookY) or __lab.gameCam(); __lab.slow(0.36); __lab.step(sec); __lab.render()
 */
import {
  AmbientLight, BoxGeometry, BufferAttribute, BufferGeometry, Bone, DirectionalLight, DoubleSide, GridHelper, Group, HemisphereLight, Matrix4, Mesh, MeshStandardMaterial,
  PCFSoftShadowMap, PerspectiveCamera, PlaneGeometry, Quaternion, Scene, Skeleton, SkinnedMesh, SRGBColorSpace, TextureLoader, Vector3, WebGLRenderer, type Object3D, type Texture,
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { AnimAction, AnimInput, WeaponId } from '../src/core/contracts';
import { createAnimator, loadClips, type BodyAnimator, type ClipBank, type ExtraBones, type HoldId, type StyleId } from '../src/anim';
import feel from '../content/feel.json';
import rig from '../content/rig.json';
import weapons from '../content/weapons.json';
import { COAT_COLS, COAT_ROWS, coat, coatIndex, coatPoints } from './anim.coat';

const RAD = Math.PI / 180;
const q = new URLSearchParams(location.search);
const still = q.has('still');
const D = feel.runner.dive;

/* ---------------------------------------------------------------- scene */
const gl = new WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
gl.shadowMap.enabled = true;
gl.shadowMap.type = PCFSoftShadowMap;
gl.setPixelRatio(still ? 1 : Math.min(2, devicePixelRatio));
document.body.prepend(gl.domElement);
const scene = new Scene();
const camera = new PerspectiveCamera(32, 1, 0.05, 80);
scene.add(new HemisphereLight(0x9fb4ff, 0x30283a, 1.5), new AmbientLight(0xffffff, 0.25));
const sun = new DirectionalLight(0xfff1dc, 2.6);
sun.castShadow = true;
sun.shadow.mapSize.set(1024, 1024);
Object.assign(sun.shadow.camera, { left: -2.6, right: 2.6, top: 2.6, bottom: -2.6, near: 0.5, far: 14 });
sun.shadow.bias = -0.0015;
scene.add(sun, sun.target);
const rim = new DirectionalLight(0x2bf0ff, 1.2);
scene.add(rim, rim.target);
const floor = new Mesh(new PlaneGeometry(240, 240).rotateX(-Math.PI / 2), new MeshStandardMaterial({ color: 0x23263a, roughness: 0.95 }));
floor.receiveShadow = true;
const grid = new GridHelper(240, 480, 0x4a5580, 0x343a58);
grid.position.y = 0.002;
scene.add(floor, grid);
scene.background = floor.material.color.clone().multiplyScalar(0.42);

/* ---------------------------------------------------------------- body */
class Body {
  readonly mesh = new Group();
  private bones: Bone[] = [];
  private readonly m = new Matrix4();
  private readonly p = new Vector3();
  private readonly r = new Quaternion();
  private readonly one = new Vector3(1, 1, 1);
  constructor(model: Object3D, heads: number[][], skin: Texture | null) {
    const parts: SkinnedMesh[] = [];
    model.traverse((o) => { if ((o as SkinnedMesh).isSkinnedMesh && !/^kit[2-9]/.test(o.name)) parts.push(o as SkinnedMesh); });
    if (!parts.length) throw new Error('no skinned mesh');
    this.bones = heads.map(() => { const b = new Bone(); b.matrixAutoUpdate = false; b.matrixWorldAutoUpdate = false; return b; });
    const skeleton = new Skeleton(this.bones, heads.map((h) => new Matrix4().makeTranslation(-h[0]!, -h[1]!, -h[2]!)));
    const mat = new MeshStandardMaterial({ color: skin ? 0xffffff : 0xb9bccb, map: skin, roughness: 0.62, metalness: 0.05 });
    // Joints are matched by name; the order in the file does not matter.
    const names = [...rig.bones.map((b) => b.name), ...((extra?.extraBones ?? []).map((b) => b.name))];
    for (const s of parts) {
      const map = s.skeleton.bones.map((b) => Math.max(0, names.indexOf(b.name))), g = s.geometry.clone(), ji = g.getAttribute('skinIndex'), fixed = new Uint16Array(ji.count * 4);
      for (let n = 0; n < ji.count; n++) for (let k = 0; k < 4; k++) fixed[n * 4 + k] = map[ji.getComponent(n, k)]!;
      g.setAttribute('skinIndex', new BufferAttribute(fixed, 4));
      const mesh = new SkinnedMesh(g, mat);
      mesh.bind(skeleton, new Matrix4());
      mesh.frustumCulled = false;
      mesh.castShadow = true;
      this.mesh.add(mesh);
    }
  }
  set(p: Float32Array, r: Float32Array): void {
    this.bones.forEach((b, i) => b.matrixWorld.copy(this.m.compose(this.p.fromArray(p, i * 3), this.r.fromArray(r, i * 4), this.one)));
  }
}
const gunMat = new MeshStandardMaterial({ color: 0xd8c878, roughness: 0.4, metalness: 0.5 });
type Boxes = [x: number, y: number, z: number, w: number, h: number, d: number][];
const GUNS: Record<string, { boxes: Boxes; support: [number, number, number] }> = {
  twins: { boxes: [[0, 0.062, 0.055, 0.028, 0.034, 0.2], [0, 0, -0.005, 0.026, 0.1, 0.04]], support: [0, 0, 0] },
  hornet: { boxes: [[0, 0.06, 0.1, 0.044, 0.068, 0.34], [0, 0.065, 0.32, 0.02, 0.02, 0.14], [0, 0, -0.005, 0.028, 0.1, 0.04], [0, -0.05, 0.11, 0.024, 0.16, 0.04], [0, 0.045, -0.17, 0.024, 0.06, 0.24]], support: [0, 0.02, 0.24] },
  loudhailer: { boxes: [[0, 0.06, 0.12, 0.044, 0.06, 0.4], [0, 0.07, 0.45, 0.028, 0.028, 0.4], [0, 0.03, 0.38, 0.048, 0.04, 0.18], [0, 0, -0.005, 0.028, 0.1, 0.04], [0, 0.03, -0.18, 0.03, 0.08, 0.26]], support: [0, 0.015, 0.36] },
  longshot: { boxes: [[0, 0.06, 0.15, 0.044, 0.068, 0.48], [0, 0.065, 0.62, 0.024, 0.024, 0.56], [0, 0.125, 0.08, 0.032, 0.036, 0.2], [0, 0, -0.005, 0.028, 0.1, 0.04], [0, 0.03, -0.19, 0.03, 0.09, 0.28]], support: [0, 0.025, 0.38] },
  shunt: { boxes: [[0, 0.08, 0.16, 0.1, 0.11, 0.52], [0, 0.08, 0.46, 0.076, 0.076, 0.12], [0, 0, -0.005, 0.028, 0.1, 0.04], [0, 0.06, -0.16, 0.06, 0.08, 0.16]], support: [0.03, 0.03, 0.34] },
};
function gun(id: string): Group {
  const g = new Group();
  for (const [x, y, z, w, h, d] of GUNS[id]!.boxes) { const m = new Mesh(new BoxGeometry(w, h, d), gunMat); m.position.set(x, y, z); m.castShadow = true; g.add(m); }
  g.visible = false;
  scene.add(g);
  return g;
}
const guns = new Map(Object.keys(GUNS).map((k) => [k, [gun(k), gun(k)] as const]));
/** What a foe carries when its hold is asked for by the Runner's weapon names. */
const FOE: Record<string, string> = { twins: 'enemy_pistol', hornet: 'enemy_smg', loudhailer: 'enemy_shotgun', longshot: 'enemy_rifle', shunt: 'enemy_cannon' };
async function realGuns(base: string): Promise<void> {
  const [g, map] = await Promise.all([new GLTFLoader().loadAsync(`${base}weapons/weapons.glb`), new TextureLoader().loadAsync(`${base}weapons/weapons_albedo.avif`).catch(() => null)]);
  if (map) { map.flipY = false; map.colorSpace = SRGBColorSpace; }
  const mat = new MeshStandardMaterial({ map, color: map ? 0xffffff : 0xd8c878, roughness: 0.45, metalness: 0.4 });
  for (const [k, pair] of guns) for (const holder of pair) {
    const parts = [['mine', k], ['theirs', FOE[k]!]].map(([who, id]) => { const o = g.scene.getObjectByName(`wpn_${id}`)?.clone(); if (o) { o.name = who!; o.traverse((m) => { if ((m as Mesh).isMesh) { (m as Mesh).material = mat; m.castShadow = true; } }); } return o; });
    if (parts.every(Boolean)) { holder.clear(); holder.add(...(parts as Object3D[])); }
  }
}
const ribbon = new BufferGeometry();
const ribbonP = new Float32Array(COAT_COLS * COAT_ROWS * 3);
ribbon.setAttribute('position', new BufferAttribute(ribbonP, 3));
ribbon.setIndex(coatIndex);
const ribbonMesh = new Mesh(ribbon, new MeshStandardMaterial({ color: 0xeceaf2, roughness: 0.5, side: DoubleSide }));
ribbonMesh.frustumCulled = false;
ribbonMesh.castShadow = true;
scene.add(ribbonMesh);

/* ---------------------------------------------------------------- the little world around it */
const model = q.get('model') ?? 'mannequin';
let extra: ExtraBones | null = null;
let bank: ClipBank;
let body: Body;
let anim: BodyAnimator;
const i: AnimInput = { dt: 0, pos: new Vector3(), yaw: 0, vel: new Vector3(), grounded: true, aiming: 1, aimYaw: 0, aimPitch: 0, weapon: 'twins', crouch: 0, diveDir: new Vector3(0, 0, 1), diveT: 0 };
const want = new Vector3();
let style: StyleId = (['scrapper', 'chorister', 'guard', 'heavy', 'boss'] as const).find((s) => s === model) ?? 'runner', scale = 1, wearing = true, flight = -1, sliding = 0, view = { yaw: 40, dist: 4.2, height: 1.4, fov: 32, look: 0.85, game: false, aim: false }, side: 'l' | 'r' = 'r', cool = 0, firing = false, ms = 0;

function rebuild(): void {
  anim = createAnimator(bank, { style, extra: extra ?? (wearing && style === 'runner' ? coat : undefined) });
}
function tick(dt: number): void {
  const p = i.pos, v = i.vel;
  i.dt = dt;
  if (flight >= 0) {
    flight += dt;
    v.y -= D.gravity * dt;
    p.addScaledVector(v, dt);
    i.diveT = Math.min(1, flight / ((2 * D.up) / D.gravity));
    i.grounded = false;
    if (p.y <= 0 && v.y < 0) { p.y = 0; v.y = 0; i.grounded = true; flight = -1; sliding = 0.35; anim.play('diveland'); }
  } else if (sliding > 0) {
    const s = v.length(), k = s > 0.01 ? Math.max(0, s - D.slide * dt) / s : 0;
    v.multiplyScalar(k);
    p.addScaledVector(v, dt);
    if (!still) { sliding -= dt; if (sliding <= 0) anim.play(want.length() > 2 ? 'roll' : 'getup', { speed: 1.35 }); }
  } else {
    const d = want.clone().sub(v).setY(0), l = d.length(), r = feel.runner.accel * dt;
    if (l > r) v.addScaledVector(d, r / l); else v.copy(want);
    p.addScaledVector(v, dt);
  }
  if (firing && cool <= 0 && i.weapon) { const w = weapons[i.weapon]; side = side === 'r' ? 'l' : 'r'; anim.recoil(w.recoil, w.dual ? side : 'both'); cool = 60 / w.rpm; }
  cool -= dt;
  const t = performance.now();
  anim.update(i);
  ms += (performance.now() - t - ms) * 0.05;
}
const gp = new Vector3(), gq = new Quaternion();
function place(): void {
  body.set(anim.pose.p, anim.pose.q);
  for (const [k, pair] of guns) {
    const on = i.weapon === k, both = k === 'twins' && style === 'runner';
    pair.forEach((g, n) => {
      g.visible = on && (n === 1 || both);
      for (const o of g.children) if (o.name) o.visible = (o.name === 'mine') === (style === 'runner');
      if (g.visible) { anim.weaponSocket(n ? 'r' : 'l', gp, gq); g.position.copy(gp); g.quaternion.copy(gq); }
    });
  }
  ribbonMesh.visible = wearing && !extra && style === 'runner';
  if (ribbonMesh.visible) { coatPoints(anim.pose.p, anim.pose.q, ribbonP); ribbon.getAttribute('position').needsUpdate = true; ribbon.computeVertexNormals(); }
  const p = anim.pose.p, cx = p[0]!, cz = p[2]!;
  if (view.game) {
    // The game's own camera: over the right shoulder, looking down the aim.
    const y = i.aimYaw, C = feel.camera, low = anim.down, fwd = new Vector3(Math.sin(y) * Math.cos(i.aimPitch), Math.sin(i.aimPitch), Math.cos(y) * Math.cos(i.aimPitch)), right = new Vector3(-Math.cos(y), 0, Math.sin(y));
    const pivot = new Vector3(low ? p[9]! : i.pos.x, i.pos.y + (low ? C.diveUp : C.up), low ? p[11]! : i.pos.z).addScaledVector(right, C.side);
    camera.position.copy(pivot).addScaledVector(fwd, -(low ? C.diveDist : C.dist));
    camera.lookAt(pivot.addScaledVector(fwd, 10));
    camera.fov = low ? C.diveFov : C.fov;
  } else {
    const a = view.yaw * RAD + (view.aim ? i.aimYaw : 0);
    camera.position.set(cx + Math.sin(a) * view.dist, view.height, cz + Math.cos(a) * view.dist);
    camera.lookAt(cx, view.look, cz);
    camera.fov = view.fov;
  }
  camera.updateProjectionMatrix();
  // The key light keeps to the camera's left.
  const f = new Vector3().subVectors(camera.position, new Vector3(cx, 0.8, cz)).setY(0).normalize();
  sun.target.position.set(cx, 0.6, cz);
  sun.position.set(cx + f.x * 3 - f.z * -3, 6, cz + f.z * 3 + f.x * -3);
  rim.target.position.copy(sun.target.position);
  rim.position.set(cx - f.x * 5 + f.z * 3, 3, cz - f.z * 5 - f.x * 3);
}
function draw(): void {
  const w = innerWidth, h = innerHeight;
  if (gl.domElement.width !== w * gl.getPixelRatio() || gl.domElement.height !== h * gl.getPixelRatio()) gl.setSize(w, h);
  camera.aspect = w / h;
  place();
  gl.render(scene, camera);
  document.getElementById('info')!.textContent = `${style}  ${i.weapon ?? 'empty hands'}  ${anim.action} ${anim.actionTime.toFixed(2)}  ${i.vel.length().toFixed(1)} m/s  ${(ms * 1000).toFixed(0)} us`;
}

const lab = {
  ready: false,
  get anim() { return anim; },
  input: i,
  set(o: { weapon?: WeaponId | null; hold?: HoldId | null; style?: StyleId; aiming?: number; yaw?: number; pitch?: number; crouch?: number; coat?: boolean; fire?: boolean }): void {
    if (o.style !== undefined || o.coat !== undefined) { style = o.style ?? style; wearing = o.coat ?? wearing; rebuild(); anim.update({ ...i, dt: 0 }); }
    if (o.weapon !== undefined) i.weapon = o.weapon;
    if (o.hold !== undefined) anim.setHold(o.hold);
    if (o.aiming !== undefined) i.aiming = o.aiming;
    if (o.yaw !== undefined) i.aimYaw = i.yaw = o.yaw * RAD;
    if (o.pitch !== undefined) i.aimPitch = o.pitch * RAD;
    if (o.crouch !== undefined) i.crouch = o.crouch;
    if (o.fire !== undefined) firing = o.fire;
  },
  /** Run that way (0 = +Z, 90 = +X, the body's left at yaw 0). */
  run(deg: number, speed: number): void { want.set(Math.sin(deg * RAD), 0, Math.cos(deg * RAD)).multiplyScalar(speed); },
  dive(deg: number): void {
    i.diveDir.set(Math.sin(deg * RAD), 0, Math.cos(deg * RAD)); i.diveT = 0; flight = 0; sliding = 0;
    i.vel.copy(i.diveDir).multiplyScalar(D.speed).setY(D.up);
    anim.play('dive');
  },
  play(a: AnimAction, o?: { speed?: number; faceUp?: boolean }): void { sliding = 0; anim.play(a, o); },
  flinch(bone: number, x: number, y: number, z: number, power: number): void { anim.flinch(bone, new Vector3(x, y, z), power); },
  cam(yaw: number, dist = 4.2, height = 1.4, fov = 32, look = 0.85): void { view = { yaw, dist, height, fov, look, game: false, aim: false }; },
  gameCam(on = true): void { view.game = on; },
  slow(s: number): void { scale = s; },
  /** Seconds on the body's own clock. */
  step(sec: number): void { const h = scale / 60, n = Math.max(1, Math.round(sec / h)); for (let k = 0; k < n; k++) tick(sec / n); },
  render(): void { draw(); },
};
declare global { interface Window { __lab: unknown } }
window.__lab = lab;

/* ---------------------------------------------------------------- by hand */
function hands(): void {
  const panel = document.getElementById('panel')!, keys = new Set<string>();
  panel.hidden = false;
  const button = (label: string, fn: (b: HTMLButtonElement) => void): void => { const b = document.createElement('button'); b.textContent = label; b.onclick = () => { fn(b); b.blur(); }; panel.append(b); };
  const pick = (list: string[], fn: (v: string) => void): void => { const s = document.createElement('select'); s.append(...list.map((v) => new Option(v))); s.onchange = () => { fn(s.value); s.blur(); }; panel.append(s); };
  pick(['runner', 'scrapper', 'chorister', 'guard', 'heavy', 'boss'], (v) => lab.set({ style: v as StyleId, coat: v === 'runner' }));
  pick([...Object.keys(GUNS), 'none'], (v) => lab.set({ weapon: v === 'none' ? null : (v as WeaponId) }));
  for (const a of ['roll', 'slide', 'stagger', 'knockdown', 'getup', 'melee', 'throw', 'crouch', 'cower', 'vault', 'dance', 'talk', 'none'] as const) button(a, () => lab.play(a));
  button('flinch', () => lab.flinch(3, -Math.sin(i.aimYaw), 0, -Math.cos(i.aimYaw), 1));
  button('aim', (b) => { i.aiming = i.aiming ? 0 : 1; b.setAttribute('aria-pressed', String(!!i.aiming)); });
  button('camera', () => { view.game = !view.game; });
  addEventListener('keydown', (e) => {
    keys.add(e.code);
    if (e.code === 'Space' && flight < 0) { const a = want.length() > 0.5 ? Math.atan2(want.x, want.z) : i.aimYaw; lab.dive(a / RAD); e.preventDefault(); }
    if (e.code === 'KeyR') anim.startReload(i.weapon ? weapons[i.weapon].reload : 1);
    const n = Number(e.key);
    if (n >= 1 && n <= 5) lab.set({ weapon: Object.keys(GUNS)[n - 1] as WeaponId });
  });
  addEventListener('keyup', (e) => keys.delete(e.code));
  gl.domElement.addEventListener('pointermove', (e) => { if (e.buttons || view.game) { i.aimYaw -= e.movementX * 0.005; i.yaw = i.aimYaw; i.aimPitch = Math.max(-1, Math.min(1, i.aimPitch - e.movementY * 0.004)); } });
  gl.domElement.addEventListener('pointerdown', () => { firing = true; });
  addEventListener('pointerup', () => { firing = false; });
  view = { yaw: 180, dist: 3.6, height: 1.7, fov: 46, look: 0.95, game: false, aim: true };
  let last = performance.now();
  const loop = (now: number): void => {
    const on = (...k: string[]): number => (k.some((c) => keys.has(c)) ? 1 : 0), x = on('KeyA', 'ArrowLeft') - on('KeyD', 'ArrowRight'), z = on('KeyW', 'ArrowUp') - on('KeyS', 'ArrowDown');
    const l = Math.hypot(x, z) || 1, s = Math.sin(i.aimYaw), c = Math.cos(i.aimYaw);
    want.set((x * c + z * s) / l, 0, (-x * s + z * c) / l).multiplyScalar(x || z ? feel.runner.run : 0);
    tick(Math.min(0.05, (now - last) / 1000) * (keys.has('ShiftLeft') ? feel.slowburn.diveHeroScale : 1));
    last = now;
    draw();
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
}

async function main(): Promise<void> {
  const base = `${import.meta.env.BASE_URL}assets/`;
  const [b, gltf, x] = await Promise.all([loadClips(`${base}anim/`), new GLTFLoader().loadAsync(`${base}characters/${model}.glb`), fetch(`${base}characters/${model}.json`).then((r) => r.json() as Promise<ExtraBones>)]);
  bank = b;
  if (x.extraBones.length) extra = x;
  const skin = model === 'mannequin' ? null : await new TextureLoader().loadAsync(`${base}characters/${model}_albedo.avif`).catch(() => null);
  if (skin) { skin.flipY = false; skin.colorSpace = SRGBColorSpace; }
  if (!q.has('boxes')) await realGuns(base).catch(() => undefined);
  body = new Body(gltf.scene, [...rig.bones.map((r) => r.head), ...(extra?.extraBones ?? []).map((r) => r.head)], skin);
  scene.add(body.mesh);
  rebuild();
  for (let k = 0; k < 30; k++) tick(1 / 60);
  draw();
  lab.ready = true;
  if (!still) hands();
}
void main();
