/**
 * content/fx.json with types. Two levels: *specs* say what one particle of a kind is (puffs, sparks, glows, solids, warps,
 * marks), *recipes* say which of them an event throws, how many and which way. A spec may start from another with "like".
 */
import data from '../../content/fx.json';

type Pair = [number, number];
type RGB = [number, number, number];

export interface PuffSpec {
  book: 'blast' | 'puff' | 'jet' | 'wisp';
  /** Half size at the end of the book, metres. */
  size: Pair;
  /** Extra growth over its life. */
  grow: number;
  life: Pair;
  albedo: RGB;
  opacity: number;
  /** Colour of the fire in it and how bright (0 = plain smoke). */
  hue: RGB;
  heat: number;
  drag: number;
  /** Positive falls, negative rises. */
  gravity: number;
  /** Metres over which it fades into walls. */
  soft: number;
  frames: Pair;
  /** Share of its life when it is fully there, and when it starts to go. */
  fade: Pair;
  spin: number;
  /** Start up to this many frames in, for variety. */
  slip: number;
  /** 1 = hides what is behind it (soot), 0 = only ever adds light, so it can never be darker than its background. */
  body: number;
  /** Not made at all further away than this. */
  far?: number;
  /** Stands on its nozzle along its velocity (jet, wisp). */
  stands?: boolean;
}
export interface SparkSpec {
  kind: 'spark' | 'drop' | 'glitter' | 'ember';
  hue: RGB;
  bright: number;
  width: Pair;
  /** Seconds of flight the streak covers. */
  streak: number;
  drag: number;
  gravity: number;
  life: Pair;
  bounce: boolean;
}
export interface GlowSpec {
  shape: 'halo' | 'ring' | 'floor' | 'star' | 'bolt' | 'shell' | 'beam' | 'pool' | 'jet' | 'streak';
  hue: RGB;
  bright: number;
  size: Pair;
  life: number;
  soft: number;
  thick: number;
  ragged: number;
  /** 1 = grows evenly, more = fast first. */
  curve: number;
}
export interface SolidSpec {
  form: 'chip' | 'plank' | 'plate' | 'card' | 'brass' | 'shell';
  half: RGB;
  scale: Pair;
  albedo: RGB;
  vary: number;
  metal: number;
  /** Starts red hot, 0..1. */
  glow: number;
  drag: number;
  gravity: number;
  bounce: number;
  keep: number;
  spin: number;
  life: Pair;
}
export interface WarpSpec {
  shape: 'front' | 'heat' | 'pull' | 'wake' | 'wash';
  size: Pair;
  life: number;
  strength: number;
  thick: number;
  curve: number;
}
export interface MarkSpec {
  /** Cells of the decal atlas to pick from, 0..15. */
  cells: number[];
  size: Pair;
  life: number;
  grow: number;
  glow: number;
  upright?: boolean;
}
export interface TracerSpec {
  hue: RGB;
  bright: number;
  radius: number;
  /** Tail length at full speed and in Slowburn. */
  tail: Pair;
  /** Strength of the bent air behind it, metres. */
  wake: number;
}

export type Axis = 'normal' | 'reflect' | 'dir' | 'back' | 'up' | 'side';
/** One ingredient of a recipe. */
export interface Layer {
  use: string;
  n: number;
  axis?: Axis;
  /** Half angle of the cone, radians; PI = every way. */
  cone?: number;
  speed?: Pair;
  /** Thrown in a ring round the axis instead of a cone; `cone` tips it up from flat. */
  ring?: boolean;
  /** Extra upward speed. */
  lift?: number;
  scale?: Pair;
  /** Start this far off along the axis, and scattered this wide. */
  push?: number;
  spread?: number;
  /** Start this far out along its own direction (with a negative speed: rushing in). */
  from?: number;
  wait?: Pair;
  /** Colour from the event: what was hit, or whose light it is. */
  tint?: 'surface' | 'light';
  /** Length for bolts, beams, jets and streaks. */
  length?: Pair;
  /** Only this often. */
  chance?: number;
  /** Counts do not follow the power of the event. */
  fixed?: boolean;
}
export interface LightSpec {
  color?: RGB;
  power: number;
  range: number;
  life: number;
  push?: number;
  /** Brightest it may make the nearest surface (1 = a white wall in ordinary light). */
  cap?: number;
}
export interface Recipe {
  puffs?: Layer[];
  sparks?: Layer[];
  glows?: Layer[];
  solids?: Layer[];
  /** Real break pieces of the props; `or` is the solid to throw when the props have none. */
  pieces?: (Layer & { or?: string })[];
  warps?: Layer[];
  marks?: { use: string; scale?: number; wait?: number }[];
  light?: LightSpec;
}

export interface FxConfig {
  pools: { puffs: number; sparks: number; glows: number; solids: number; decals: number; warps: number };
  linger: number;
  far: number;
  puffs: Record<string, PuffSpec>;
  sparks: Record<string, SparkSpec>;
  glows: Record<string, GlowSpec>;
  solids: Record<string, SolidSpec>;
  warps: Record<string, WarpSpec>;
  marks: Record<string, MarkSpec>;
  tracers: Record<string, TracerSpec>;
  recipes: Record<string, Recipe>;
  /** Per surface: recipe of a bullet hit, colour of the bare material, mark. */
  surfaces: Record<string, { hit: string; bare: RGB; slam: string; dust: number }>;
  /** Per weapon or foe: recipe at the muzzle, the case it throws, how long it smokes. */
  guns: Record<string, { muzzle: string; case: string | null; smoke: number; power: number }>;
  breaks: Record<string, string>;
  factions: Record<string, RGB>;
  glass: {
    thick: number; bevel: number; drag: number; bounce: Pair; life: number; belly: number; bend: number; crackSpeed: number;
    hole: Pair; hang: Pair; star: Pair; spread: number;
  };
  rain: { streaks: number; box: [number, number, number]; closeDrops: number; close: [number, number, number]; speed: number; width: number; bright: number; splashes: number; splashRange: number; shutter: number };
  air: { motes: number; box: number; bright: number; embers: number };
  /** Steam, per level: x, y, z, direction, strength. Props called vent, grate and the like steam by themselves. */
  vents: Record<string, [number, number, number, number, number, number, number][]>;
}

/** Fills in "like" chains. */
export function resolve<T extends object>(table: Record<string, Partial<T> & { like?: string }>): Record<string, T> {
  const out: Record<string, T> = {};
  const get = (name: string, depth: number): T => {
    if (out[name]) return out[name]!;
    const raw = table[name];
    if (!raw || depth > 8) throw new Error(`fx.json: no spec "${name}"`);
    const { like, ...own } = raw;
    return (out[name] = { ...(like ? get(like, depth + 1) : {}), ...own } as T);
  };
  for (const k of Object.keys(table)) get(k, 0);
  return out;
}

const raw = data as unknown as FxConfig;
export const cfg: FxConfig = {
  ...raw,
  puffs: resolve(raw.puffs), sparks: resolve(raw.sparks), glows: resolve(raw.glows), solids: resolve(raw.solids),
  warps: resolve(raw.warps), marks: resolve(raw.marks), tracers: resolve(raw.tracers), recipes: resolve(raw.recipes),
};
