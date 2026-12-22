/**
 * SLOWBURN contracts: the single source of truth for how the modules fit together.
 * Every module may import types from here; nobody but the lead edits this file.
 *
 * Conventions: metres, seconds, kilograms, radians. +Y up, right-handed. A character at yaw 0 faces +Z and its
 * left is +X; forward(yaw) = (sin yaw, 0, cos yaw). Pitch > 0 looks up. Colours are linear RGB.
 * No allocation in per-frame code: pool, reuse, write into `out` parameters.
 */
import type { Object3D, PerspectiveCamera, Quaternion, Scene, Texture, Vector3, WebGLRenderer, WebGLRenderTarget } from 'three';

/* ------------------------------------------------------------------ ids */
export type LevelId = 'lantern' | 'choir' | 'tower' | 'helipad' | 'testroom';
export type FactionId = 'rustmouth' | 'choir' | 'kurogane';
export type EnemyType = 'gunner' | 'rusher' | 'shotgunner' | 'heavy' | 'sniper' | 'drone' | 'boss';
export type WeaponId = 'twins' | 'hornet' | 'loudhailer' | 'longshot' | 'shunt';
/** Skinned models in public/assets/characters/<id>.glb (+ <id>.json). */
export type ModelId = 'runner' | 'scrapper' | 'chorister' | 'guard' | 'heavy' | 'boss';
export type Surface = 'concrete' | 'asphalt' | 'metal' | 'glass' | 'wood' | 'marble' | 'plastic' | 'fabric' | 'water' | 'armour' | 'tile' | 'dirt';
export type Vec3Tuple = [number, number, number];
export type QuatTuple = [number, number, number, number];

/* ------------------------------------------------------------------ time */
export interface TimeState {
  /** Unscaled seconds since the level started, and this frame's unscaled delta (clamped to 1/20). */
  real: number;
  realDt: number;
  /** Scaled seconds: everything physical, every particle, every enemy. Freezes when paused. */
  world: number;
  worldDt: number;
  /** The Runner's own clock: slowed less than the world in Slowburn. */
  heroDt: number;
  /** Current world time scale: 1 normal, about 0.16 in Slowburn. */
  scale: number;
  /** 0..1 eased "how deep in Slowburn are we": drives look and sound, not physics. */
  burn: number;
}

/* ------------------------------------------------------------------ rig and pose (content/rig.json) */
export const BONES = [
  'hips', 'spine1', 'spine2', 'spine3', 'neck', 'head',
  'clav_l', 'uarm_l', 'farm_l', 'hand_l', 'clav_r', 'uarm_r', 'farm_r', 'hand_r',
  'thigh_l', 'calf_l', 'foot_l', 'toe_l', 'thigh_r', 'calf_r', 'foot_r', 'toe_r',
] as const;
export type BoneName = (typeof BONES)[number];
export const BONE_COUNT = BONES.length; // 22
/** World-space bone transforms: position (3 floats) and rotation (4 floats, xyzw) per bone. In the bind (T) pose every
 *  rotation is identity (times the character's yaw), so the skinning matrix is T(p) * R(q) * T(-restHead).
 *  Arrays may be longer than 22: extra bones (coat chains) follow the core ones, in the order of <model>.json. */
export interface WorldPose {
  p: Float32Array;
  q: Float32Array;
}

/* ------------------------------------------------------------------ level data (public/assets/levels/<id>/level.json) */
export interface LevelLight {
  id: string;
  type: 'point' | 'spot' | 'tube';
  pos: Vec3Tuple;
  /** Spot: direction. Tube: half-extent vector of the tube. */
  dir?: Vec3Tuple;
  color: Vec3Tuple; // linear, 0..1
  intensity: number; // radiance scale used for volumetrics and specular glints
  range: number;
  cone?: number; // spot half angle, radians
  /** Light group channel 0..2 (animated at runtime) or -1 for steady lights baked into the base lightmap. */
  group: -1 | 0 | 1 | 2;
  volumetric: boolean;
}
export interface KeyLight {
  /** The one real-time shadowed light of a level: direct light at runtime, only its bounce is baked. */
  type: 'spot' | 'directional';
  pos: Vec3Tuple;
  target: Vec3Tuple;
  color: Vec3Tuple;
  intensity: number;
  angle: number; // spot half angle, radians
  range: number;
  volumetric: number; // 0..1 strength of its shafts
}
export interface LightGroup {
  channel: 0 | 1 | 2;
  color: Vec3Tuple;
  /** steady; flicker = failing neon; pulse = slow sine; beat = on the music; strobe; sweep = colour cycling */
  mode: 'steady' | 'flicker' | 'pulse' | 'beat' | 'strobe' | 'sweep';
  speed: number;
  min: number;
  max: number;
}
export interface BoxCollider {
  c: Vec3Tuple;
  h: Vec3Tuple; // half extents
  q?: QuatTuple;
  mat: Surface;
}
export interface HullCollider {
  points: number[]; // flat xyz, world space
  mat: Surface;
}
export interface GlassPane {
  id: string;
  pos: Vec3Tuple; // centre
  q: QuatTuple;
  size: Vec3Tuple; // width (local x), height (local y), thickness (local z)
  kind: 'window' | 'mirror' | 'tank' | 'rail';
  tint: Vec3Tuple;
}
export interface PropPlacement {
  type: string; // key of public/assets/props/props.json
  pos: Vec3Tuple;
  q: QuatTuple;
}
export interface CoverPoint {
  pos: Vec3Tuple; // floor position to stand on
  dir: Vec3Tuple; // unit vector pointing from the cover towards the threat side
  height: 'low' | 'high';
}
export interface SpawnPoint {
  id: string;
  pos: Vec3Tuple;
  yaw: number;
}
export interface EncounterWave {
  /** Seconds after the previous wave started, or as soon as this many enemies are left, whichever is first. */
  delay: number;
  whenLeft: number;
  enemies: { type: EnemyType; faction: FactionId; spawn: string }[];
}
export interface Encounter {
  id: string;
  title: string; // shown as the objective
  trigger: { min: Vec3Tuple; max: Vec3Tuple }; // starts when the Runner enters
  waves: EncounterWave[];
  /** Colliders (by gate id) closed while the fight runs and opened when it is won. */
  gates: string[];
  checkpoint: { pos: Vec3Tuple; yaw: number };
}
export interface Gate {
  id: string;
  collider: BoxCollider;
  /** Mesh node in level.glb to slide by `move` when it opens. */
  node: string;
  move: Vec3Tuple;
  /** open = starts open and only shuts during its encounter. */
  start: 'open' | 'closed';
}
export interface NeonSign {
  id: number; // index into the neon state table; matches the _neon vertex attribute
  pos: Vec3Tuple;
  half: Vec3Tuple;
  color: Vec3Tuple;
}
export interface LevelData {
  id: LevelId;
  title: string;
  subtitle: string;
  bounds: { min: Vec3Tuple; max: Vec3Tuple };
  playerStart: { pos: Vec3Tuple; yaw: number };
  exit: { pos: Vec3Tuple; radius: number };
  /** Horizontal mirror planes for planar reflections; the renderer uses the best one for the camera. */
  floors: { y: number; min: [number, number]; max: [number, number] }[];
  groups: LightGroup[];
  lights: LevelLight[];
  keyLight: KeyLight | null;
  lightmap: { base: string; groups: string; size: number; range: number; groupRange: number };
  probes: { file: string; min: Vec3Tuple; step: Vec3Tuple; dims: Vec3Tuple };
  reflectionProbes: { pos: Vec3Tuple; min: Vec3Tuple; max: Vec3Tuple }[];
  fog: { color: Vec3Tuple; density: number; heightBase: number; heightFalloff: number };
  exposure: number;
  weather: { rain: number; wind: [number, number] };
  audio: { ambience: 'street' | 'club' | 'lobby' | 'roof'; music: 'lantern' | 'choir' | 'tower' | 'helipad' };
  colliders: BoxCollider[];
  hulls: HullCollider[];
  gates: Gate[];
  glass: GlassPane[];
  props: PropPlacement[];
  neon: NeonSign[];
  covers: CoverPoint[];
  spawns: SpawnPoint[];
  encounters: Encounter[];
  pickups: { kind: 'health' | 'burn' | WeaponId; pos: Vec3Tuple }[];
  story: { at: string; speaker: string; text: string }[]; // at: 'start' | 'enc:<id>' | 'clear:<id>' | 'end'
  nav: string; // recast nav mesh file name
}
export interface PropDef {
  mesh: string; // node name in props.glb
  shape: 'box' | 'cylinder' | 'sphere' | 'hull';
  half: Vec3Tuple; // box half extents; cylinder/sphere: [radius, half height, radius]
  mass: number;
  surface: Surface;
  friction: number;
  restitution: number;
  hp: number; // bullet damage before it breaks; 0 = never breaks
  breaks: 'none' | 'planks' | 'glass' | 'plastic' | 'metal' | 'card' | 'stone' | 'explode';
  /** Glows (and lights its surroundings a little) when set. */
  glow?: Vec3Tuple;
  fixed?: boolean; // bolted down until something breaks or blasts it
}

/* ------------------------------------------------------------------ events: the glue between sim, fx, sound and UI */
export type HitZone = 'head' | 'torso' | 'limb';
export type StyleKind =
  | 'headshot' | 'multi' | 'juggle' | 'wallsplat' | 'throughglass' | 'bowled' | 'airborne' | 'dive' | 'explosive' | 'lastdown' | 'longthrow' | 'closecall';

export interface GameEvents {
  /** A weapon fired. `owner` 'hero' or an enemy id. */
  shot: { owner: 'hero' | number; weapon: WeaponId | EnemyType; pos: Vector3; dir: Vector3 };
  bulletWorld: { pos: Vector3; normal: Vector3; dir: Vector3; surface: Surface; weapon: WeaponId | EnemyType; heroShot: boolean };
  bulletActor: { id: number; bone: number; zone: HitZone; pos: Vector3; dir: Vector3; damage: number; killed: boolean; weapon: WeaponId | EnemyType; stack: number; airborne: boolean };
  /** An enemy bullet passed close to the Runner's head. */
  nearMiss: { pos: Vector3; dir: Vector3 };
  heroHurt: { amount: number; hp: number; dir: Vector3 };
  heroDown: { pos: Vector3 };
  heroHeal: { amount: number };
  /** An enemy went down for good. */
  enemyDown: { id: number; type: EnemyType; faction: FactionId; pos: Vector3; weapon: WeaponId | 'physics' | 'explosion'; airborne: boolean; left: number };
  /** Stacked Slowburn hits released: the body is hurled. */
  launch: { id: number; pos: Vector3; dir: Vector3; speed: number; hits: number };
  /** A ragdoll part or a prop hit something hard. speed = closing speed, m/s of world time. */
  bodyImpact: { id: number; pos: Vector3; normal: Vector3; speed: number; surface: Surface };
  propImpact: { type: string; pos: Vector3; speed: number; surface: Surface };
  propBreak: { index: number; type: string; pos: Vector3; vel: Vector3 };
  glassHit: { id: string; pos: Vector3; dir: Vector3; crack: number };
  glassBreak: { id: string; pos: Vector3; dir: Vector3; force: number };
  neonBreak: { id: number; pos: Vector3; color: Vec3Tuple };
  explosion: { pos: Vector3; radius: number; power: number; kind: 'barrel' | 'shunt' | 'drone' | 'boss' };
  slowburn: { on: boolean; dive: boolean; pos: Vector3 };
  dive: { pos: Vector3; dir: Vector3 };
  land: { pos: Vector3; speed: number; surface: Surface; who: 'hero' | number };
  footstep: { pos: Vector3; surface: Surface; speed: number; who: 'hero' | number };
  weaponSwitch: { weapon: WeaponId };
  reload: { weapon: WeaponId; phase: 'start' | 'done' };
  dryFire: { weapon: WeaponId };
  pickup: { kind: string; pos: Vector3 };
  style: { kind: StyleKind; label: string; points: number; pos: Vector3; count: number };
  encounterStart: { id: string; title: string };
  encounterClear: { id: string; pos: Vector3; lastId: number };
  gate: { id: string; open: boolean; pos: Vector3 };
  enemyAlert: { id: number; pos: Vector3; faction: FactionId };
  sniperAim: { id: number; from: Vector3; to: Vector3; charge: number };
  bossPhase: { phase: number };
  story: { speaker: string; text: string };
  levelStart: { id: LevelId };
  levelComplete: { id: LevelId };
}
export type EventName = keyof GameEvents;
/** Event payloads are reused: copy anything you keep past the callback. */
export interface EventBus {
  on<K extends EventName>(name: K, fn: (e: GameEvents[K]) => void): () => void;
  emit<K extends EventName>(name: K, e: GameEvents[K]): void;
}

/* ------------------------------------------------------------------ physics (src/physics, Jolt) */
export type BodyRef =
  | { kind: 'static' }
  | { kind: 'prop'; index: number }
  | { kind: 'glass'; id: string }
  | { kind: 'ragdoll'; id: number; bone: number }
  | { kind: 'actor'; id: number };
export interface RayHit {
  point: Vector3;
  normal: Vector3;
  dist: number;
  surface: Surface;
  ref: BodyRef;
}
/** Capsule character that walks, slides along walls and climbs small steps. Feet at `pos`. */
export interface Mover {
  readonly id: number; // 0 = the Runner, else enemy id
  readonly pos: Vector3;
  readonly vel: Vector3;
  grounded: boolean;
  floor: Surface;
  /** Try to move with this velocity for dt; gravity is the caller's job through vel.y. */
  move(vel: Vector3, dt: number): void;
  teleport(pos: Vector3): void;
  /** low = diving, sliding or crouching (0.7 m tall). */
  setLow(low: boolean): void;
  setEnabled(on: boolean): void;
}
export interface HitOptions {
  /** Whole-body change of velocity in m/s along dir. */
  push: number;
  /** Upward m/s added. */
  lift: number;
  /** Extra tumble, rad/s. */
  spin: number;
  /** Slowburn: bank this much extra m/s, released by releaseStacks(). */
  stack: number;
}
export interface Ragdoll {
  readonly id: number;
  /** World transforms of all 22 bones, refreshed by step(). */
  readonly pose: WorldPose;
  readonly pelvis: Vector3;
  readonly velocity: Vector3;
  /** Hits banked during Slowburn. */
  stacked: number;
  hits: number;
  airborne: boolean;
  /** Seconds (world time) since it last touched anything / since it came to rest (0 while moving). */
  airTime: number;
  restTime: number;
  /** 0 = rag, 1 = fights to hold `target`: used for flailing, bracing and knock-downs that get up again. */
  tone: number;
  hit(bone: number, point: Vector3, dir: Vector3, o: HitOptions): void;
  remove(): void;
}
export interface PropBody {
  readonly index: number;
  readonly type: string;
  readonly pos: Vector3;
  readonly quat: Quaternion;
  readonly vel: Vector3;
  alive: boolean;
  asleep: boolean;
}
export interface PhysicsApi {
  init(): Promise<void>;
  loadLevel(level: LevelData, props: Record<string, PropDef>): void;
  clear(): void;
  /** Advance by worldDt (already time-scaled); sub-steps itself. Emits bodyImpact, propImpact, glassBreak, propBreak... */
  step(dt: number, burn: number): void;
  raycast(from: Vector3, dir: Vector3, max: number, mask: number, out: RayHit): boolean;
  /** True when nothing static or glass blocks the straight line. */
  clearLine(a: Vector3, b: Vector3): boolean;
  createMover(id: number, radius: number, height: number, pos: Vector3): Mover;
  removeMover(id: number): void;
  spawnRagdoll(id: number, pose: WorldPose, vel: Vector3, o: { mass?: number; tone?: number; heavy?: boolean }): Ragdoll;
  ragdolls: readonly Ragdoll[];
  props: readonly PropBody[];
  spawnProp(type: string, pos: Vector3, quat: Quaternion, vel: Vector3): PropBody;
  hitProp(index: number, point: Vector3, dir: Vector3, impulse: number, damage: number): void;
  hitGlass(id: string, point: Vector3, dir: Vector3, damage: number): void;
  setGate(id: string, open: boolean): void;
  /** Radial blast: ragdolls and props fly, glass goes; returns nothing, emits events. Living actors are the caller's job. */
  blast(pos: Vector3, radius: number, push: number, lift: number): void;
  /** End of Slowburn: every ragdoll with banked hits is hurled. */
  releaseStacks(): void;
  stats: { bodies: number; active: number; ms: number };
}
export const Mask = { Static: 1, Prop: 2, Glass: 4, Ragdoll: 8, Actor: 16, World: 1 | 2 | 4, Bullet: 1 | 2 | 4 | 8 } as const;

/* ------------------------------------------------------------------ animation (src/anim) */
export type AnimAction = 'none' | 'dive' | 'diveland' | 'roll' | 'getup' | 'knockdown' | 'stagger' | 'melee' | 'throw' | 'slide' | 'dance' | 'talk' | 'crouch' | 'cower' | 'vault';
export interface AnimInput {
  dt: number; // the actor's own clock
  pos: Vector3; // feet
  yaw: number; // body facing
  /** Ground velocity in world space, m/s of the actor's clock. */
  vel: Vector3;
  grounded: boolean;
  aiming: number; // 0..1: weapon up
  aimYaw: number; // world
  aimPitch: number;
  weapon: WeaponId | null;
  crouch: number; // 0..1
  /** Dive: unit world direction, and progress from take-off (0) to touch-down (1). */
  diveDir: Vector3;
  diveT: number;
}
export interface Animator {
  readonly pose: WorldPose; // 22 bones, then the model's extra bones
  action: AnimAction;
  /** Seconds into the current action, and its length (0 = loops). */
  actionTime: number;
  actionLength: number;
  play(action: AnimAction, o?: { speed?: number; faceUp?: boolean }): void;
  update(i: AnimInput): void;
  recoil(strength: number, side: 'l' | 'r' | 'both'): void;
  startReload(seconds: number): void;
  /** Living body absorbs a hit: springs push the bone, spine and head. */
  flinch(bone: number, dir: Vector3, power: number): void;
  /** Blend from a ragdoll's last pose into a get-up. */
  fromRagdoll(pose: WorldPose, faceUp: boolean): void;
  /** Drive only the extra bones (coat) while a ragdoll owns the core ones. */
  updateExtras(pose: WorldPose, dt: number, wind: Vector3): void;
  /** World matrix pieces of the weapon in a hand: out position and rotation (+Z = barrel, +Y = up). */
  weaponSocket(side: 'l' | 'r', outP: Vector3, outQ: Quaternion): void;
}

/* ------------------------------------------------------------------ rendering (src/render) */
export type Tier = 'low' | 'mid' | 'high' | 'max';
export interface Quality {
  tier: Tier;
  pixelRatio: number;
  msaa: 0 | 2 | 4;
  reflections: 0 | 0.33 | 0.5; // planar reflection resolution scale (0 = off)
  shadowSize: number;
  volumetrics: 0 | 1 | 2; // off, analytic only, plus shadowed shafts
  bloomMips: number;
  dof: boolean;
  motionBlur: boolean;
  dynamicLights: number;
  particles: number; // multiplier
  rain: number; // multiplier
}
/** The mutable "look" of this frame, written by the game, read by renderer and post. */
export interface FrameLook {
  time: TimeState;
  exposure: number;
  damage: number; // 0..1 recent hurt
  lowHealth: number; // 0..1
  flash: number; // 0..1 white kick (explosions)
  dead: number; // 0..1 grade out
  dof: number; // 0..1
  focus: number; // metres
  /** Beat of the music, 0..1 decaying, for club lights and LED floors. */
  beat: number;
  /** Expanding refraction rings: world position, age 0..1, strength. */
  shocks: { pos: Vector3; age: number; strength: number; radius: number }[];
  letterbox: number; // 0..1 cinematic bars
  fade: number; // 0..1 to black
}
export interface CharacterView {
  readonly object: Object3D;
  setPose(pose: WorldPose): void;
  /** Accent light strips: colour and brightness. Goes out when an enemy dies. */
  setGlow(color: Vec3Tuple, intensity: number): void;
  setFlash(v: number): void; // hit flash 0..1
  setDissolve(v: number): void; // 0 = solid .. 1 = gone (bodies clearing up)
  setVisible(v: boolean): void;
  dispose(): void;
}
export interface WeaponView {
  readonly object: Object3D; // set position/quaternion from Animator.weaponSocket
  readonly muzzle: Vector3; // local
  readonly eject: Vector3; // local
  readonly support: Vector3; // local, where the off hand holds
}
export interface DynamicLights {
  /** A short-lived light (muzzle flash, explosion). life in world seconds. */
  flash(pos: Vector3, color: Vec3Tuple, intensity: number, range: number, life: number): void;
  /** A light someone owns and moves (drone lamp, fire). Returns a handle. */
  acquire(): { pos: Vector3; color: Vec3Tuple; intensity: number; range: number; on: boolean };
  release(h: object): void;
}
export interface LoadedLevel {
  data: LevelData;
  scene: Object3D; // parsed level.glb
  lightmap: Texture;
  groupmap: Texture;
  probes: ArrayBuffer;
  nav: Uint8Array;
}
export interface RenderApi {
  readonly gl: WebGLRenderer;
  /** Lit world: drawn into the multisampled HDR target. */
  readonly scene: Scene;
  /** Particles, tracers, beams: drawn after the resolve, no depth attachment; materials test depth themselves
   *  with the shared uniforms below (soft particles for free). */
  readonly fxScene: Scene;
  readonly camera: PerspectiveCamera;
  readonly quality: Quality;
  readonly look: FrameLook;
  readonly lights: DynamicLights;
  /** Shared uniforms any ShaderMaterial may reference by object identity. */
  readonly shared: {
    uTime: { value: number }; // world time
    uRealTime: { value: number };
    uBurn: { value: number };
    uTimeScale: { value: number };
    tDepth: { value: Texture | null }; // resolved scene depth, for fxScene materials
    uDepthParams: { value: { x: number; y: number } }; // near, far
    uResolution: { value: { x: number; y: number } }; // of the HDR target, px
    /** Baked light for dynamic things: call sampleProbe() in GLSL chunk render/glsl/probes.ts */
    tProbeR: { value: Texture | null };
    tProbeG: { value: Texture | null };
    tProbeB: { value: Texture | null };
    tProbeGroups: { value: Texture | null };
    uProbeMin: { value: Vector3 };
    uProbeSize: { value: Vector3 };
    uGroupColors: { value: Vector3[] };
  };
  init(): Promise<void>;
  loadLevel(l: LoadedLevel, onProgress?: (f: number) => void): Promise<void>;
  unloadLevel(): void;
  createCharacter(model: ModelId): Promise<CharacterView>;
  createWeapon(id: WeaponId | 'enemy_smg' | 'enemy_shotgun' | 'enemy_rifle' | 'enemy_cannon' | 'enemy_pistol'): WeaponView;
  setProps(bodies: readonly PropBody[], defs: Record<string, PropDef>): void; // reads transforms each frame
  setNeon(id: number, alive: boolean): void;
  setGateOpen(id: string, t: number): void; // 0 closed .. 1 open
  resize(cssWidth: number, cssHeight: number, dpr: number): void;
  render(): void;
  stats: { calls: number; triangles: number; ms: number };
}

/* ------------------------------------------------------------------ input (src/input) and UI (src/ui) */
export interface InputFrame {
  device: 'touch' | 'mouse' | 'pad';
  /** Left stick: x right, y forward, length 0..1. */
  moveX: number;
  moveY: number;
  /** Look delta this frame in radians: yaw (right positive), pitch (up positive). */
  lookYaw: number;
  lookPitch: number;
  /** Fire button, mouse button or trigger held: shoot at the reticle. */
  fire: boolean;
  /** Quick taps on the world this frame, in NDC (-1..1, y up): shoot whatever is there. */
  taps: { x: number; y: number }[];
  /** A finger that went down on an enemy and is still down: keep shooting under it. */
  paint: { x: number; y: number } | null;
  /** Slow motion pressed this frame. On glass it dives as well when the stick is pushed: one thumb, one button. */
  slowburn: boolean;
  /** Jump pressed this frame (keyboard and gamepad only): a dive on the run, a hop on the spot. */
  jump: boolean;
  reload: boolean;
  nextWeapon: boolean;
  slot: number; // 1..5 pressed this frame, else 0
  pause: boolean;
  skip: boolean; // any tap/confirm: skips cards and cinematics
}
export interface HudState {
  hp: number; // 0..1
  burn: number; // 0..1 meter
  slowOn: boolean;
  weapon: WeaponId;
  ammo: number; // in the magazine
  reserve: number; // -1 = endless
  reloading: number; // 0..1, 0 = not reloading
  owned: WeaponId[];
  score: number;
  combo: number; // multiplier, 1 = none
  comboTime: number; // 0..1 left
  enemiesLeft: number;
  heat: number; // 1..5 chevrons
  objective: string;
  objectiveDir: number | null; // screen angle to the next area when it is off screen, radians
  reticle: { visible: boolean; spread: number; onTarget: boolean };
  boss: { name: string; hp: number } | null;
  /** Living enemies on or near the screen edge for threat arrows: NDC x,y and 0..1 danger. */
  threats: { x: number; y: number; level: number }[];
}

/* ------------------------------------------------------------------ sound (src/audio) */
export interface AudioApi {
  /** Call inside the first user gesture (and again on every later one: iOS interrupts contexts). */
  unlock(): void;
  load(level: LevelId | 'title', onProgress?: (f: number) => void): Promise<void>;
  /** intensity 0..1: 0 calm between fights, 1 everything on. */
  music(track: LevelId | 'title' | null, intensity: number): void;
  /** Every frame: listener pose, time state. Slowburn drops pitch, muffles the world and brings up the heartbeat. */
  update(time: TimeState, pos: Vector3, forward: Vector3): void;
  attach(bus: EventBus): void; // plays world sounds from events
  ui(name: 'tap' | 'back' | 'start' | 'upgrade' | 'denied' | 'card' | 'tick'): void;
  setPaused(p: boolean): void;
  setVolumes(v: { master: number; music: number; sfx: number }): void;
  /** 0..1 decaying beat pulse of the playing track. */
  readonly beat: number;
}

/* ------------------------------------------------------------------ weapons (content/weapons.json, lead) */
export interface WeaponDef {
  id: WeaponId;
  name: string;
  blurb: string;
  damage: number; // per bullet or pellet; a gunner has 100 hp
  headshot: number; // multiplier
  pellets: number;
  rpm: number;
  auto: boolean;
  spread: number; // radians, half cone
  speed: number; // m/s
  mag: number;
  reserve: number; // -1 endless
  reload: number; // seconds
  push: number; // whole-body m/s per hit on a ragdoll
  lift: number;
  spin: number;
  stack: number; // m/s banked per hit in Slowburn
  recoil: number;
  pierce: number; // bodies it passes through
  blast: number; // explosion radius on impact, 0 = none
  dual: boolean;
  sway: number;
}

/* ------------------------------------------------------------------ enemies (src/ai) */
export interface ActorHit {
  id: number;
  bone: number;
  zone: HitZone;
  point: Vector3;
  dist: number;
}
export interface Enemy {
  readonly id: number;
  readonly type: EnemyType;
  readonly faction: FactionId;
  readonly model: ModelId | 'drone';
  /** Which outfit variation, 0..3 (kit pieces and tint). */
  readonly variant: number;
  alive: boolean;
  /** Still in the world (living, ragdoll or being cleared away). */
  present: boolean;
  hp: number;
  maxHp: number;
  readonly pos: Vector3; // feet (or drone centre)
  readonly chest: Vector3; // aim point
  readonly head: Vector3;
  yaw: number;
  /** What to draw: the animator's pose while up, the ragdoll's when down. */
  pose: WorldPose;
  ragdoll: Ragdoll | null;
  readonly weapon: 'enemy_smg' | 'enemy_shotgun' | 'enemy_rifle' | 'enemy_cannon' | 'enemy_pistol' | null;
  /** Weapon in hand (false once dropped: it becomes a prop-like body handled by the AI module). */
  weaponPos: Vector3;
  weaponQuat: Quaternion;
  glow: number; // 0..1 accent light level
  flash: number; // 0..1 hit flash, decays
  dissolve: number; // 0..1 clearing up
  aware: boolean;
  /** 0..1 how close it is to shooting at the Runner (telegraph for UI and FX). */
  threat: number;
}
/** What the enemies may know about the Runner. */
export interface HeroInfo {
  readonly pos: Vector3;
  readonly vel: Vector3;
  readonly chest: Vector3;
  yaw: number;
  alive: boolean;
  diving: boolean;
}
export interface AiDeps {
  physics: PhysicsApi;
  bus: EventBus;
  hero: HeroInfo;
  createAnimator(model: ModelId): Animator;
  /** Enemy bullets are real, slow enough to dodge in Slowburn. */
  fire(o: { owner: number; type: EnemyType; from: Vector3; dir: Vector3; speed: number; damage: number }): void;
  seed: number;
}
export interface AiApi {
  init(): Promise<void>;
  loadLevel(level: LevelData, nav: Uint8Array, difficulty: number): void;
  clear(): void;
  /** Slots are reused; check `present`. */
  readonly enemies: readonly Enemy[];
  update(time: TimeState): void;
  /** Closest living body crossed by the segment (per-bone capsules from the current pose, padded by `fat` metres).
   *  `skip`: one body to ignore, because the bullet has already gone through it. */
  hitTest(from: Vector3, to: Vector3, fat: number, out: ActorHit, skip?: number): boolean;
  /** A Runner bullet landed on a living foe. Handles flinch, stagger, death into ragdoll (then the same HitOptions apply). */
  damage(hit: ActorHit, dir: Vector3, amount: number, push: HitOptions, weapon: WeaponId, burn: number): { killed: boolean };
  /** Explosion: hurts and throws living foes in range. */
  blast(pos: Vector3, radius: number, damage: number, push: number, lift: number, weapon: WeaponId | 'explosion'): void;
  /** The encounter director. */
  readonly encounter: { id: string; title: string; active: boolean; left: number; index: number; total: number } | null;
  /** Restart the current encounter after the Runner goes down: clears foes, reopens gates, returns where to stand. */
  retry(): { pos: Vec3Tuple; yaw: number };
  /** Endless mode: ignore the authored encounters and send growing waves. */
  startHeatwave(): void;
  readonly wave: number;
  readonly bossInfo: { name: string; hp: number } | null;
}

/* ------------------------------------------------------------------ post (src/render/post) */
export interface PostInputs {
  color: Texture; // resolved HDR scene, RGBA16F, linear, exposure 1
  depth: Texture;
  /** Half-resolution RGBA16F: rg = screen-space uv offset (bullet wakes, heat haze), or null. */
  distort: Texture | null;
  camera: PerspectiveCamera;
  look: FrameLook;
  level: LevelData | null;
  /** Current colour x brightness of the three light groups. */
  groups: readonly Vector3[];
  key: { light: KeyLight; map: Texture; matrix: Float32Array } | null; // matrix: world -> shadow uvz (column major)
}
export interface PostApi {
  /** w,h: HDR target size. outW,outH: canvas pixels. */
  resize(w: number, h: number, outW: number, outH: number): void;
  /** Adds fog, light halos and shafts onto the resolved scene (called before fxScene is drawn). */
  volumetrics(i: PostInputs, target: WebGLRenderTarget): void;
  /** Distortion, depth of field, motion blur, bloom, grade, tone map, grain -> canvas. */
  finish(i: PostInputs): void;
  dispose(): void;
}

/* ------------------------------------------------------------------ fx (src/fx) */
export interface FxApi {
  init(): Promise<void>;
  loadLevel(level: LevelData): void;
  clear(): void;
  /** Reads bullets each frame (pool owned by the game) and advances everything by time.worldDt. */
  update(time: TimeState): void;
  bullets: readonly BulletView[];
}
export interface BulletView {
  active: boolean;
  hero: boolean;
  weapon: WeaponId | EnemyType;
  pos: Vector3;
  prev: Vector3; // tail
  dir: Vector3;
  age: number; // world seconds
  speed: number;
}

/* ------------------------------------------------------------------ input and UI */
export interface InputApi {
  attach(el: HTMLElement): void;
  /** Collects everything since the last call. The same object is reused. */
  sample(realDt: number): InputFrame;
  /** The game tells input whether a foe is under a screen point (NDC), with a fat-finger margin. */
  pick: (x: number, y: number) => boolean;
  setEnabled(on: boolean): void;
  /** Stick and buttons drawn by the UI read this. */
  readonly touch: { stick: { active: boolean; x: number; y: number; dx: number; dy: number }; lastDevice: 'touch' | 'mouse' | 'pad' };
}
export interface Settings {
  sensitivity: number; // 0.4..2.5
  invertY: boolean;
  autoFire: boolean;
  aimAssist: number; // 0..1
  leftHanded: boolean;
  shake: number; // 0..1
  haptics: boolean;
  quality: 'auto' | Tier;
  showFps: boolean;
  volumes: { master: number; music: number; sfx: number };
}
export type UiAction =
  | { type: 'play'; level: LevelId; mode: 'story' | 'heatwave' }
  | { type: 'continue' } | { type: 'resume' } | { type: 'retry' } | { type: 'restart' } | { type: 'quit' } | { type: 'next' }
  | { type: 'pause' } | { type: 'slowburn' } | { type: 'weapon' }
  | { type: 'upgrade'; id: string }
  | { type: 'settings'; settings: Settings }
  | { type: 'gesture' }; // first touch: unlock sound
export interface UpgradeCard {
  id: string;
  name: string;
  text: string;
  level: number; // 0..max owned
  max: number;
}
export interface ResultsData {
  level: LevelId;
  title: string;
  score: number;
  best: number;
  grade: 'S' | 'A' | 'B' | 'C' | 'D';
  stats: { label: string; value: string }[];
  last: boolean; // final level of the story
}
export type ScreenId = 'title' | 'levels' | 'loading' | 'hud' | 'pause' | 'upgrade' | 'down' | 'results' | 'settings' | 'credits' | 'ending';
export interface UiApi {
  init(root: HTMLElement, input: InputApi, bus: EventBus): Promise<void>;
  readonly screen: ScreenId;
  readonly settings: Settings;
  show(s: ScreenId, data?: { progress?: number; level?: LevelId; cards?: UpgradeCard[]; results?: ResultsData; unlocked?: LevelId[]; bests?: Partial<Record<LevelId, number>>; canContinue?: boolean; waves?: number }): void;
  setLoading(f: number, label: string): void;
  hud(s: HudState, realDt: number): void;
  onAction(fn: (a: UiAction) => void): void;
}
