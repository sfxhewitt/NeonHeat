/** Typed view of content/enemies.json and content/encounters.json: every number a designer would touch. */
import type { EnemyType, FactionId, LevelId, ModelId } from '../core/contracts';
import { clamp } from '../core/math';
import encountersJson from '../../content/encounters.json';
import enemiesJson from '../../content/enemies.json';

type Range = [number, number];
export type EnemyWeapon = 'enemy_smg' | 'enemy_shotgun' | 'enemy_rifle' | 'enemy_cannon' | 'enemy_pistol';

export interface TypeCfg {
  hp: number; armour: number; mass: number; radius: number; height: number; girth: number; weapon: EnemyWeapon | null;
  walk: number; combat: number; run: number; accel: number; turn: number;
  range: [number, number, number]; // nearest, best, furthest distance to fight at
  windup: number; shots: Range; interval: number; hold: number; rest: Range; hide: Range; burstsPerSpot: number;
  bullet: number; damage: number; pellets: number; spread: number;
  error: number; // metres of aim error at 10 m, standing Runner
  lead: Range; // share of the Runner's movement it aims ahead, picked afresh for every burst
  track: number; // how fast the aim follows, per second
  /** Shooting on the run: how fast, how long to bring the gun up, rounds, and how much worse the aim is. Null: never. */
  hip: { speed: number; windup: number; shots: Range; error: number } | null;
  stagger: number; // damage within half a second that staggers
  staggerTime: number;
  knock: number; // push (m/s) within a moment that knocks it off its feet
  launch: number; // multiplier on the killing throw
  tone: number;
  attackWeight: number;
}
export interface FactionCfg { model: ModelId; error: number; rest: number; windup: number; hide: number; flank: number; nerve: number }
type Three = [number, number, number];

export interface EnemiesCfg {
  types: Record<EnemyType, TypeCfg>;
  factions: Record<FactionId, FactionCfg>;
  difficulty: { shooters: Three; swingers: Three; error: Three; damage: Three; pace: Three; hp: Three };
  aim: {
    distancePower: number; perSpeed: number; dive: number; blind: number; walkIn: Range; warnings: number; firstMiss: Range; firstMissAfter: number; maxLeadSpeed: number; leadInBurn: number;
    /** Damage the Runner has just taken (hp, draining at `decay` a second) from `soft` to `hard` spoils everyone's aim by up to `error`. */
    pressure: { decay: number; soft: number; hard: number; error: number }; lowHp: number;
  };
  senses: { thinkHz: number; eye: number; noticeFirst: Range; noticeLater: Range; spot: Range; spotTime: number; viewCone: number; memory: number; callGap: number };
  squad: {
    openers: number; shotGap: number; breatheTokens: number; withBoss: number; pin: Range; push: Range; breathe: Range; pushers: number; flankEvery: number; flankAngle: number; spacing: number; openLimit: number;
    huntWhenLeft: number; huntAfter: number; offscreenPenalty: number;
    /** Taste in places to be shot: added to a position's score. */
    spectacle: { glass: number; prop: number; lane: number; wall: number; pinned: number };
  };
  react: { radius: number; flinch: number; cower: number; cowerTime: Range; diveAside: number; diveFlinch: number; bulletRadius: number; suppressPerBullet: number; suppressDecay: number };
  bowl: { minSpeed: number; radius: number; share: number; lift: number; damageFrom: number; damagePerSpeed: number; cooldown: number };
  down: { minTime: number; rest: number; forceAfter: number; giveUpAfter: number; getup: number; navSlack: number; /** A fall this deep is the end of it. */ drop: number; fallDamageFrom: number; fallDamagePerSpeed: number };
  bank: { share: number; throwLiving: number; livingShare: number; lift: number };
  melee: { reach: number; lunge: number; lungeSpeed: number; cone: number; backOff: Range; zigzag: number; zigPeriod: number; straightWithin: number; telegraphWithin: number };
  drone: { hover: Range; bob: number; bank: number; blastRadius: number; blastDamage: number; blastPush: number; blastLift: number; fallTime: number; hitPush: number };
  boss: {
    name: string; phases: Three; packRadius: number; packDamage: number; closedPack: number; ventTime: number; burnStagger: number; staggerCooldown: number;
    sweepArc: number; sweepTime: number; sweepWalk: number; sweepStop: number; sweepRpm: number; sweepMiss: number;
    leapWindup: number; leapAir: number; leapHeight: number; leapRange: Range; slamRadius: number; ringSpeed: number; ringRadius: number; ringDamage: number; ringHeight: number;
    swipeRange: number; swipeWindup: number; swipeDamage: number; droneCall: Three; droneEvery: Three; droneCap: number;
    finale: { push: number; lift: number; spin: number };
  };
}
export type HeatEnemy = Exclude<EnemyType, 'boss'>;
export interface DirectorCfg {
  maxAlive: number;
  maxBodies: number;
  spawn: { stagger: Range; minDistance: number; hiddenSearch: number; waitHidden: number; fadeIn: number; gateClear: number; gateWait: number };
  bodies: { keep: number; dissolve: number; rush: number; offscreenAngle: number; minAge: number; voidDepth: number };
  retryGrace: number;
  /** Difficulty taken off per retry of the same fight, and at most. */
  retryEase: { step: number; most: number };
  heatwave: {
    title: string; firstDelay: number; gap: number; breatherEvery: number; breather: number; whenLeft: number; timeLimit: number; wavesPerHeat: number;
    budget: { base: number; perWave: number; max: number }; aliveByHeat: number[]; difficultyPerHeat: number;
    cost: Record<HeatEnemy, number>; mix: Partial<Record<HeatEnemy, number>>[]; cap: Partial<Record<HeatEnemy, number>>; faction: Record<LevelId, FactionId>;
  };
}

export const CFG = enemiesJson as unknown as EnemiesCfg;
export const DIR = encountersJson as unknown as DirectorCfg;

/** The three-step tables run easy (0), normal (1), hard (2) and blend between. */
export const atDifficulty = (t: readonly [number, number, number], d: number): number => {
  const x = clamp(d, 0, 2);
  return x <= 1 ? t[0] + (t[1] - t[0]) * x : t[1] + (t[2] - t[1]) * (x - 1);
};

/** HEAT chevrons (1..5) for a Heatwave wave number: what the HUD shows. */
export const heatOfWave = (wave: number): number => Math.min(5, 1 + Math.floor(Math.max(0, wave) / DIR.heatwave.wavesPerHeat));
