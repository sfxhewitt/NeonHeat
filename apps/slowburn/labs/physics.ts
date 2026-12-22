/**
 * Physics lab: the greybox hall, the mannequin skinned with ragdoll poses, and the staged moments of physics.scenes.ts.
 *   /labs/physics.html              pick a scene, space = again, S = Slowburn, drag to orbit, wheel to zoom
 *   /labs/physics.html?still        nothing moves by itself: __lab.scene('juggle'), __lab.step(0.1), __lab.render()
 *   ?scene=name  ?zoom=4 (follow the first body from 4 m)  ?seed=3
 */
import {
  BoxGeometry, BufferAttribute, BufferGeometry, Color, CylinderGeometry, DirectionalLight, DoubleSide, Fog, HemisphereLight, InstancedMesh, LineBasicMaterial, LineSegments,
  Matrix4, Mesh, MeshLambertMaterial, MeshStandardMaterial, Object3D, PCFSoftShadowMap, PerspectiveCamera, PlaneGeometry, Quaternion, Scene as ThreeScene, Skeleton, SkinnedMesh, SpotLight,
  Bone, SRGBColorSpace, Vector3, WebGLRenderer, ACESFilmicToneMapping, CanvasTexture, RepeatWrapping,
} from 'three';
import type { Material } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import rig from '../content/rig.json';
import { greybox, greyProps } from '../src/assets/greybox';
import type { WorldPose } from '../src/core/contracts';
import { createBus } from '../src/core/events';
import { Rng } from '../src/core/math';
import { createPhysics } from '../src/physics';
import type { PhysicsImpl } from '../src/physics';
import { scenes, Stage } from './physics.scenes';
import type { Scene } from './physics.scenes';

const params = new URLSearchParams(location.search), still = params.has('still');
const gl = new WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
gl.shadowMap.enabled = true;
gl.shadowMap.type = PCFSoftShadowMap;
gl.outputColorSpace = SRGBColorSpace;
gl.toneMapping = ACESFilmicToneMapping;
gl.toneMappingExposure = 1.25;
document.body.append(gl.domElement);
const camera = new PerspectiveCamera(50, 2, 0.05, 90);
const world = new ThreeScene();
world.background = new Color(0x0a0c18);
world.fog = new Fog(0x0a0c18, 14, 44);

/* ------------------------------------------------------------------ the hall */
function checker(): CanvasTexture {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d')!;
  g.fillStyle = '#4a5068';
  g.fillRect(0, 0, 128, 128);
  g.fillStyle = '#3a4056';
  g.fillRect(0, 0, 64, 64);
  g.fillRect(64, 64, 64, 64);
  const t = new CanvasTexture(c);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.colorSpace = SRGBColorSpace;
  return t;
}
const level = greybox().data;
{
  const floorTex = checker(), wall = new MeshStandardMaterial({ color: 0x2c3148, roughness: 0.9 });
  for (const [i, b] of level.colliders.entries()) {
    let m: Material = wall;
    if (i === 0) {
      floorTex.repeat.set(b.h[0], b.h[2]);
      m = new MeshStandardMaterial({ map: floorTex, roughness: 0.55, metalness: 0.1 });
    } else if (b.mat === 'metal') m = new MeshStandardMaterial({ color: 0x3c4560, roughness: 0.6, metalness: 0.3 });
    else if (b.mat === 'marble') m = new MeshStandardMaterial({ color: 0x434964, roughness: 0.5 });
    const mesh = new Mesh(new BoxGeometry(b.h[0] * 2, b.h[1] * 2, b.h[2] * 2), m);
    mesh.position.set(...b.c);
    mesh.receiveShadow = true;
    mesh.castShadow = b.c[1] < 5 && b.h[1] < 3.4;
    world.add(mesh);
  }
  world.add(new HemisphereLight(0x8ea4ff, 0x2a1430, 0.7));
  const key = new SpotLight(0xe8f0ff, 330, 40, 0.95, 0.6, 1.6);
  key.position.set(-3, 9.5, -9);
  key.target.position.set(0, 0, -1);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -0.0006;
  key.shadow.camera.near = 2;
  world.add(key, key.target);
  const rim = new DirectionalLight(0xff3bd0, 1.5), fill = new DirectionalLight(0x2bf0ff, 1.1);
  rim.position.set(-6, 4, 7);
  fill.position.set(8, 3, 2);
  world.add(rim, fill);
}
const paneMat = new MeshLambertMaterial({ color: 0x8fe9ff, transparent: true, opacity: 0.18, side: DoubleSide, depthWrite: false });
const panes = new Map<string, Mesh>();
for (const g of level.glass) {
  const m = new Mesh(new PlaneGeometry(g.size[0], g.size[1]), paneMat);
  m.position.set(...g.pos);
  m.quaternion.set(...g.q);
  panes.set(g.id, m);
  world.add(m);
}

/* ------------------------------------------------------------------ people */
interface Clip { name: string; frames: number; fps: number; off: number }
let clips: Clip[] = [], bank: DataView;
const zero = new Vector3();
/** One frame of a library clip as a world pose. */
function clipPose(name: string, t: number, pos: Vector3, yaw: number): WorldPose {
  const c = clips.find((k) => k.name === name)!, f = Math.round(t * c.fps) % c.frames;
  const p = new Float32Array(66), q = new Float32Array(88), turn = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), yaw);
  const wp: Vector3[] = [], wq: Quaternion[] = [];
  rig.bones.forEach((b, i) => {
    const o = c.off + c.frames * 12 + f * 176 + i * 8, l = new Quaternion(...([0, 2, 4, 6].map((k) => bank.getInt16(o + k, true) / 32767) as [number, number, number, number])).normalize();
    const up = b.parent;
    if (up < 0) {
      wq.push(turn.clone().multiply(l));
      wp.push(new Vector3(...[0, 4, 8].map((k) => bank.getFloat32(c.off + f * 12 + k, true))).applyQuaternion(turn).add(pos));
    } else {
      wq.push(wq[up]!.clone().multiply(l));
      wp.push(new Vector3(...b.head).sub(new Vector3(...rig.bones[up]!.head)).applyQuaternion(wq[up]!).add(wp[up]!));
    }
    wp[i]!.toArray(p, i * 3);
    wq[i]!.toArray(q, i * 4);
  });
  return { p, q };
}

let bodyGeometry: BufferGeometry;
const LIGHTS = [0xff3b4e, 0xe6ff2b, 0xff2bd6, 0x2bf0ff];
class Doll {
  readonly mesh: SkinnedMesh;
  private readonly bones: Bone[] = [];
  private readonly strip: Mesh;
  constructor(i: number, heavy: boolean) {
    const inverses = rig.bones.map((b) => new Matrix4().makeTranslation(-b.head[0]!, -b.head[1]!, -b.head[2]!));
    for (let b = 0; b < rig.bones.length; b++) this.bones.push(new Bone());
    const tone = [0xe4e8f6, 0xf0ddc4, 0xc8ece0, 0xe4d0f4][i % 4]!;
    this.mesh = new SkinnedMesh(bodyGeometry, new MeshStandardMaterial({ color: heavy ? 0xe08a74 : tone, roughness: 0.55, metalness: 0.15 }));
    this.mesh.bindMode = 'detached';
    this.mesh.bind(new Skeleton(this.bones, inverses), new Matrix4());
    this.mesh.frustumCulled = false;
    this.mesh.castShadow = this.mesh.receiveShadow = true;
    this.strip = new Mesh(new BoxGeometry(0.2, 0.025, 0.02), new MeshStandardMaterial({ color: 0, emissive: LIGHTS[i % 4]!, emissiveIntensity: 5 }));
    this.strip.matrixAutoUpdate = false;
    world.add(this.mesh, this.strip);
  }
  set(pose: WorldPose): void {
    const p = zero.clone(), q = new Quaternion(), one = new Vector3(1, 1, 1);
    this.bones.forEach((b, i) => b.matrixWorld.compose(p.fromArray(pose.p, i * 3), q.fromArray(pose.q, i * 4), one));
    const c = 3; // chest: a light strip shows which way it faces
    p.fromArray(pose.p, c * 3);
    q.fromArray(pose.q, c * 4);
    this.strip.matrix.compose(new Vector3(0, 0.05, 0.135).applyQuaternion(q).add(p), q, one);
  }
  remove(): void {
    world.remove(this.mesh, this.strip);
  }
}

/* ------------------------------------------------------------------ props, debris, tracers */
const propMeshes: Mesh[] = [];
const propGeo = (type: string): BufferGeometry => {
  const d = greyProps[type];
  if (!d) return new BoxGeometry(0.1, 0.16, 0.4);
  return d.shape === 'cylinder' ? new CylinderGeometry(d.half[0], d.half[0], d.half[1] * 2, 18) : new BoxGeometry(d.half[0] * 2, d.half[1] * 2, d.half[2] * 2);
};
const propColour: Record<string, number> = { crate: 0x9c7446, barrel: 0xc4482e, chair: 0x7f8fb0 };

class Debris {
  private readonly mesh: InstancedMesh;
  private readonly bits: { p: Vector3; v: Vector3; r: Vector3; w: Vector3; s: number }[] = [];
  private next = 0;
  constructor(colour: number, private readonly size: Vector3, n = 160, glow = 0) {
    this.mesh = new InstancedMesh(new BoxGeometry(1, 1, 1), new MeshStandardMaterial({ color: colour, roughness: 0.3, emissive: colour, emissiveIntensity: glow }), n);
    this.mesh.frustumCulled = false;
    for (let i = 0; i < n; i++) this.bits.push({ p: new Vector3(0, -9, 0), v: new Vector3(), r: new Vector3(), w: new Vector3(), s: 0 });
    world.add(this.mesh);
  }
  burst(rng: Rng, at: Vector3, spread: Vector3, vel: Vector3, n: number): void {
    for (let i = 0; i < n; i++) {
      const b = this.bits[this.next++ % this.bits.length]!;
      b.p.set(at.x + rng.range(-1, 1) * spread.x, at.y + rng.range(-1, 1) * spread.y, at.z + rng.range(-1, 1) * spread.z);
      const near = Math.exp(-b.p.distanceTo(at) * 1.4);
      b.v.copy(vel).multiplyScalar(0.15 + near * rng.range(0.4, 1)).add(new Vector3(rng.range(-1.6, 1.6), rng.range(-0.5, 2), rng.range(-1.6, 1.6)));
      b.w.set(rng.range(-12, 12), rng.range(-12, 12), rng.range(-12, 12));
      b.s = rng.range(0.4, 1.5);
    }
  }
  step(dt: number): void {
    const o = new Object3D();
    this.bits.forEach((b, i) => {
      if (b.p.y > 0.01) {
        b.v.y -= 11.6 * dt;
        b.p.addScaledVector(b.v, dt);
        b.r.addScaledVector(b.w, dt);
      } else if (b.p.y > -5) b.p.y = 0.01;
      o.position.copy(b.p);
      o.rotation.set(b.r.x, b.r.y, b.r.z);
      o.scale.copy(this.size).multiplyScalar(b.s);
      o.updateMatrix();
      this.mesh.setMatrixAt(i, o.matrix);
    });
    this.mesh.instanceMatrix.needsUpdate = true;
  }
  clear(): void {
    for (const b of this.bits) b.p.y = -9;
  }
}
const shards = new Debris(0xbff4ff, new Vector3(0.13, 0.16, 0.008), 260, 0.35), planks = new Debris(0x9c7446, new Vector3(0.05, 0.4, 0.09), 60);
const tracers: { line: LineSegments; life: number }[] = [];

/* ------------------------------------------------------------------ running a scene */
let ph: PhysicsImpl, stage: Stage, scene: Scene, dolls: Doll[] = [], rng = new Rng(7);
const bus = createBus();
let leave: () => void = () => undefined;
let current = params.get('scene') ?? 'juggle', zoom = Number(params.get('zoom') ?? 0), orbit = { yaw: 0, pitch: 0, dist: 1 };
bus.on('glassBreak', (e) => {
  const pane = panes.get(e.id)!, g = level.glass.find((x) => x.id === e.id)!;
  pane.visible = false;
  shards.burst(rng, new Vector3(...g.pos), new Vector3(g.size[0] / 2, g.size[1] / 2, 0.02), e.dir.clone().multiplyScalar(e.force * 0.6), 90);
});
bus.on('propBreak', (e) => planks.burst(rng, e.pos, new Vector3(0.3, 0.3, 0.3), e.vel, e.type === 'crate' ? 14 : 4));
bus.on('shot', (e) => {
  const g = new BufferGeometry().setAttribute('position', new BufferAttribute(new Float32Array([...e.pos.toArray(), ...e.pos.clone().addScaledVector(e.dir, 9).toArray()]), 3));
  const line = new LineSegments(g, new LineBasicMaterial({ color: 0xfff0b0, transparent: true }));
  world.add(line);
  tracers.push({ line, life: 0.12 });
});

function play(name: string, seed = Number(params.get('seed') ?? 1)): void {
  leave();
  current = name;
  scene = scenes[name]!;
  for (const d of dolls) d.remove();
  dolls = [];
  for (const m of propMeshes.splice(0)) world.remove(m);
  for (const p of panes.values()) p.visible = true;
  shards.clear();
  planks.clear();
  rng = new Rng(seed);
  ph.loadLevel(level, greyProps);
  stage = new Stage(ph, bus, clipPose);
  leave = () => stage.dispose();
  scene.setup(stage);
  dolls = stage.people.map((p, i) => new Doll(i, p.heavy));
  orbit = { yaw: 0, pitch: 0, dist: 1 };
  for (const b of document.querySelectorAll('#panel button')) b.setAttribute('aria-pressed', String(b.textContent === name));
}
function step(sec: number): void {
  for (let left = sec; left > 1e-6; ) {
    const dt = Math.min(left, 1 / 60);
    left -= dt;
    stage.advance(dt);
    shards.step(dt * stage.scale);
    planks.step(dt * stage.scale);
    for (const t of tracers) t.life -= dt;
    while (tracers[0] && tracers[0].life <= 0) world.remove(tracers.shift()!.line);
  }
}
const eye = new Vector3(), aim = new Vector3();
function render(): void {
  stage.people.forEach((p, i) => dolls[i]!.set(p.pose));
  ph.props.forEach((p, i) => {
    let m = propMeshes[i];
    if (!m) {
      m = propMeshes[i] = new Mesh(propGeo(p.type), new MeshStandardMaterial({ color: propColour[p.type] ?? 0x8890a0, roughness: 0.7 }));
      m.castShadow = m.receiveShadow = true;
      world.add(m);
    }
    m.visible = p.alive;
    m.position.copy(p.pos);
    m.quaternion.copy(p.quat);
  });
  eye.set(...scene.cam.pos);
  aim.set(...scene.cam.target);
  camera.fov = scene.cam.fov;
  const first = stage.people[Number(params.get('who') ?? 1) - 1];
  if (zoom > 0 && first) {
    const d = eye.clone().sub(aim).normalize();
    aim.set(first.pose.p[0]!, Math.max(0.5, first.pose.p[1]!), first.pose.p[2]!);
    eye.copy(aim).addScaledVector(d, zoom);
    eye.y = Math.max(eye.y, aim.y + 0.12 * zoom);
    camera.fov = 40;
  }
  const off = eye.clone().sub(aim), r = off.length() * orbit.dist, yaw = Math.atan2(off.x, off.z) + orbit.yaw, pitch = Math.max(-0.2, Math.min(1.4, Math.asin(off.y / off.length()) + orbit.pitch));
  eye.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch)).multiplyScalar(r).add(aim);
  camera.position.copy(eye);
  camera.lookAt(aim);
  gl.setPixelRatio(still ? 1 : Math.min(2, devicePixelRatio));
  gl.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  gl.render(world, camera);
}

/* ------------------------------------------------------------------ start */
const lab = {
  ready: false, step, render,
  scene: (name: string, z = 0, seed = 1) => {
    zoom = z;
    play(name, seed);
  },
  info: () => ({ scene: current, now: stage.now, log: stage.log, stats: ph.stats, gaps: ph.ragdolls.map((r) => ph.jointGap(r)) }),
};
(window as unknown as { __lab: typeof lab }).__lab = lab;

async function start(): Promise<void> {
  const base = import.meta.env.BASE_URL;
  const [meta, bin, glb] = await Promise.all([
    fetch(`${base}assets/anim/clips.json`).then((r) => r.json() as Promise<{ clips: Clip[] }>),
    fetch(`${base}assets/anim/clips.bin`).then((r) => r.arrayBuffer()),
    new GLTFLoader().loadAsync(`${base}assets/characters/mannequin.glb`),
  ]);
  clips = meta.clips;
  bank = new DataView(bin);
  glb.scene.traverse((o) => {
    if ((o as Mesh).isMesh) bodyGeometry = (o as Mesh).geometry;
  });
  ph = createPhysics(bus, { seed: Number(params.get('seed') ?? 1) });
  await ph.init();
  play(current);
  const panel = document.querySelector('#panel')!;
  if (!still) {
    for (const [name, s] of Object.entries(scenes)) {
      const b = document.createElement('button');
      b.textContent = name;
      b.title = s.title;
      b.onclick = () => play(name, Math.floor(performance.now()));
      panel.append(b);
    }
  }
  render();
  lab.ready = true;
  if (still) return;
  addEventListener('keydown', (e) => {
    if (e.key === ' ') play(current, Math.floor(performance.now()));
    if (e.key === 's') stage.slowburn(!stage.slow);
  });
  addEventListener('pointermove', (e) => {
    if (!e.buttons) return;
    orbit.yaw -= e.movementX * 0.006;
    orbit.pitch += e.movementY * 0.006;
  });
  addEventListener('wheel', (e) => void (orbit.dist = Math.max(0.3, Math.min(3, orbit.dist * Math.exp(e.deltaY * 0.001)))));
  const info = document.querySelector('#info')!;
  let last = performance.now();
  gl.setAnimationLoop((t) => {
    const dt = Math.min(0.05, (t - last) / 1000);
    last = t;
    if (stage.now < scene.length + 2.5) step(dt);
    render();
    info.textContent = `${scene.title}\nphysics ${ph.stats.ms.toFixed(1)} ms, ${ph.stats.active} of ${ph.stats.bodies} bodies awake`;
  });
}
void start().catch((e) => {
  document.querySelector('#info')!.textContent = String(e);
  console.error(e);
});

