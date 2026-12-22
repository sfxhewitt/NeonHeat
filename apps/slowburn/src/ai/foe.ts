/** One slot of the enemy pool: everything known about one foe. Plain data; the behaviour lives in the other files. */
import { Quaternion, Vector3 } from 'three';
import { BONE_COUNT, type Animator, type AnimInput, type AiDeps, type Enemy, type EnemyType, type EventBus, type FactionId, type HeroInfo, type LevelData, type ModelId, type Mover, type PhysicsApi, type PropBody, type Ragdoll, type RayHit, type WorldPose } from '../core/contracts';
import type { Rng } from '../core/math';
import { CFG, type EnemyWeapon, type FactionCfg, type TypeCfg } from './config';
import { NavPath, type Nav } from './nav';
import type { Bodies } from './bodies';
import type { Covers } from './cover';
import type { Director } from './director';
import type { Doors } from './doors';
import type { Squad } from './squad';

/** What a foe is doing. Shooters: move, dash (shooting on the way), hide, peek, aim, fire, hold, open. Rushers: stalk, rush, swing, back. The rest is the boss. */
export type Act =
  | 'spawn' | 'move' | 'dash' | 'hide' | 'peek' | 'aim' | 'fire' | 'hold' | 'open' | 'stalk' | 'rush' | 'swing' | 'back'
  | 'react' | 'stagger' | 'down' | 'getup' | 'idle' | 'fall'
  | 'sweep' | 'vent' | 'coil' | 'leap' | 'slam' | 'swipe' | 'call';
export type Role = 'none' | 'flank' | 'push' | 'hunt';

/** Shared state of the whole AI, handed to every function. */
export interface Ctx {
  deps: AiDeps;
  physics: PhysicsApi;
  bus: EventBus;
  hero: HeroInfo;
  rng: Rng;
  nav: Nav;
  level: LevelData | null;
  difficulty: number;
  foes: Foe[];
  covers: Covers;
  doors: Doors;
  squad: Squad;
  bodies: Bodies;
  director: Director;
  /** World seconds, this frame's step, and how deep in Slowburn. */
  now: number;
  dt: number;
  burn: number;
  /** The Runner as the foes see them: velocity in world time, smoothed. */
  heroVel: Vector3;
  heroSpeed: number;
  heroHurtT: number;
  /** Damage taken lately, draining away: see aim.pressure. */
  pressure: number;
  heroHp: number;
  /** Routes left to plan this frame. */
  pathBudget: number;
  /** An explosion of our own making: hurts and throws the living near it (except `not`). */
  boom(pos: Vector3, radius: number, damage: number, push: number, lift: number, not?: Foe): void;
}

export class Foe implements Enemy {
  id = 0;
  type: EnemyType = 'gunner';
  faction: FactionId = 'kurogane';
  model: ModelId | 'drone' = 'guard';
  variant = 0;
  alive = false;
  present = false;
  hp = 0;
  maxHp = 1;
  readonly pos = new Vector3();
  readonly chest = new Vector3();
  readonly head = new Vector3();
  yaw = 0;
  pose: WorldPose;
  ragdoll: Ragdoll | null = null;
  weapon: EnemyWeapon | null = null;
  readonly weaponPos = new Vector3();
  readonly weaponQuat = new Quaternion();
  glow = 0;
  flash = 0;
  dissolve = 0;
  aware = false;
  threat = 0;

  cfg: TypeCfg = CFG.types.gunner;
  fac: FactionCfg = CFG.factions.kurogane;
  /** Used while there is no animator (drones). */
  readonly ownPose: WorldPose = { p: new Float32Array(BONE_COUNT * 3), q: new Float32Array(BONE_COUNT * 4) };
  mover: Mover | null = null;
  anim: Animator | null = null;
  readonly input: AnimInput;

  /* walking */
  readonly path = new NavPath();
  readonly goal = new Vector3();
  hasGoal = false;
  arrived = false;
  speed = 0;
  arrive = 0.15;
  repath = 0;
  noPath = 0;
  /** Will run through a window rather than round it. */
  brave = false;
  /** Velocity asked for, our own accelerated one, shoves from hits, and what really happened. */
  wantX = 0;
  wantZ = 0;
  readonly v = new Vector3();
  kickX = 0;
  kickZ = 0;
  readonly moved = new Vector3();
  avoidT = 0;
  avoidX = 0;
  avoidZ = 0;
  /** The edge being walked along, for the frames between checks. */
  wallT = 0;
  wallX = 0;
  wallZ = 0;
  stuckT = 0;
  readonly stuckAt = new Vector3();
  stuckN = 0;
  blocked = false;
  sideT = 0;
  side = 1;
  /** Doorways: the one being walked through, and the one being waited for (where, which way, for how much longer). */
  pass = -1;
  holdDoor = -1;
  holdDir = 1;
  holdT = 0;
  readonly holdAt = new Vector3();
  weave = 0;
  /** Somebody needs to get past: step this way for a moment. */
  roomT = 0;
  roomX = 0;
  roomZ = 0;
  airT = 0;
  offMesh = 0;
  stride = 0;
  readonly footUp = [false, false];
  stepsKnown = false;
  onStep: ((side: 'l' | 'r', x: number, y: number, z: number, speed: number) => void) | null = null;

  /* posture */
  face: 'move' | 'hero' | 'yaw' = 'move';
  faceYaw = 0;
  aimW = 0;
  crouchW = 0;
  aim = 0;
  crouch = 0;
  aimYaw = 0;
  aimPitch = 0;
  readonly aimAt = new Vector3();

  /* thinking */
  act: Act = 'spawn';
  actT = 0;
  thinkT = 0;
  notice = 0;
  role: Role = 'none';
  cover = -1;
  lastCover = -1;
  peek = 0;
  spotBursts = 0;
  hideFor = 0;
  sees = false;
  unseenT = 0;
  inView = false;
  heroDist = 99;
  heroYaw = 0;
  /** 0 none, 1 may shoot, 2 may swing. */
  token: 0 | 1 | 2 = 0;
  wants = false;
  wantT = 0;
  cool = 0;
  /** This burst is meant to miss. */
  warning = false;
  leadK = 0;
  missSide = 1;
  shotsLeft = 0;
  shotT = 0;
  shotN = 0;
  shotOf = 1;
  blind = false;
  lasing = false;
  openT = 0;
  bound = 0;
  moveLimit = 6;
  exposedT = 0;
  pushDelay = -1;
  suppress = 0;
  hurt = 0;
  impact = 0;
  banked = 0;
  bankHits = 0;
  readonly bankDir = new Vector3();
  reactKind: 'flinch' | 'cower' | 'dive' = 'flinch';
  reactFor = 0;
  reactX = 0;
  reactZ = 0;
  swung = false;
  bowlT = 0;

  /* down and out */
  downT = 0;
  /** Height they were knocked down from, and damage already charged for hitting things on the way. */
  downY = 0;
  knocked = 0;
  deadT = 0;
  dying = 0;
  fades = false;
  gunHeld = true;
  gunProp: PropBody | null = null;
  readonly gunVel = new Vector3();
  readonly gunSpin = new Vector3();
  gunRest = false;

  /* armour, drones and the boss */
  armour = 0;
  maxArmour = 0;
  readonly tilt = new Quaternion();
  phase = 0;
  stagger = 0;
  staggerNeed = 0;
  staggerT = 0;
  exposed = 0;
  sweepFrom = 0;
  sweepTo = 0;
  sweepsLeft = 0;
  callT = 0;
  ringR = -1;
  ringHit = false;
  readonly ringAt = new Vector3();
  readonly leapFrom = new Vector3();
  readonly leapTo = new Vector3();
  lastMove = '';

  constructor(readonly slot: number) {
    this.pose = this.ownPose;
    this.input = {
      dt: 0, pos: this.pos, yaw: 0, vel: this.moved, grounded: true, aiming: 0, aimYaw: 0, aimPitch: 0, weapon: null, crouch: 0, diveDir: new Vector3(0, 0, 1), diveT: 0,
    };
  }

  set(act: Act): void {
    this.act = act;
    this.actT = 0;
  }
  /** On its feet and in charge of itself. */
  get up(): boolean {
    return this.present && this.alive && !this.ragdoll;
  }
}

/** Scratch, shared by everything that runs inside one update and never kept past a call. */
export const T = {
  a: new Vector3(), b: new Vector3(), c: new Vector3(), d: new Vector3(), e: new Vector3(), q: new Quaternion(), q2: new Quaternion(),
  hit: { point: new Vector3(), normal: new Vector3(), dist: 0, surface: 'concrete', ref: { kind: 'static' } } as RayHit,
};
export const UP = new Vector3(0, 1, 0);
export const range = (r: Rng, x: readonly [number, number]): number => r.range(x[0], x[1]);
