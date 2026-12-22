/** Tuning numbers of the renderer: content/render.json with types. */
import data from '../../content/render.json';
import type { Quality, Surface, Tier } from '../core/contracts';

/** What each tier switches on inside the shaders, beyond the contract's Quality. */
export interface Features {
  shadowTaps: number;
  shadowSearch: number;
  planarTaps: number;
  groundSteps: number;
  groundSize: number;
  tileBreak: boolean;
  envGroups: boolean;
  lmSmooth: boolean;
  wetCoat: boolean;
  ripples: boolean;
  /** Fewer noise reads and no baked glint: for weak phones and software rendering. */
  lean: boolean;
  lampGlints: number;
  /** Reflection maps: how many at most, size of one, and samples per texel when they are blurred. */
  envProbes: number;
  envSize: number;
  envSamples: number;
  /** Extra shrink of the 3D picture against the canvas. */
  renderScale: number;
  /** Metres from the eye at which the level's next coarser version takes over. */
  detail: number[];
  textureSize: number;
  aniso: number;
}
export interface LayerDef {
  name: string;
  metal: number;
  normal: number;
  wetness: number;
  surface: Surface;
}
type Four = [number, number, number, number];
interface Config {
  tiers: Record<Tier, Omit<Quality, 'tier'>>;
  features: Record<Tier, Features>;
  benchmark: { size: [number, number]; passes: number; warm: number; budgetMs: { max: number; high: number; mid: number } };
  wet: { scale: number; puddles: number; ripple: number; rainFloor: number };
  grime: { variation: number; streaks: number; scale: number; foot: number };
  spec: { environment: number; occlusion: number; glint: number; mirrorBoost: number };
  mirror: { strength: number; distortion: number; levels: number; clip: number; reach: number };
  /** The level's cells (cells.ts): width and height in m, cubes per coarser level of detail and how far a face may sink and how thin a thing may vanish in each (see collapse), and for blurred passes the least width and area, near and beyond `blurFar` m. */
  cells: { size: [number, number]; cubes: number[]; sink: number[]; thread: number[]; bold: [number, number][]; blurFar: number };
  /** Cubes (m) that details fold into in the mirror, in shadows and in grounding; metres past which they drop out of the mirror and of the other two. */
  props: { lod: [number, number, number]; reach: [number, number] };
  /** The same, and a lighter copy for the picture itself while the nearest gun of a kind is beyond `farAt` m. */
  guns: { lod: [number, number, number]; reach: [number, number]; farAt: number };
  ground: { size: number; ahead: number; strength: number };
  shadow: { softness: number; directionalSoftness: number; margin: number; bias: [number, number] };
  /** form.foe and .hero: gain on the shaded and lit side, whiteness, least light; form.key and .side: see skin.ts. */
  body: { environment: number; form: { foe: Four; hero: Four; key: Four; side: Four }; glint: number; coat: number; rim: number; rimWidth: number; rimFloor: number; wrap: number; propGlow: number; propLight: number; lod: [number, number, number]; reach: [number, number, number]; farAt: number; farCube: number; flash: number };
  env: { size: number; blend: number };
  neonLoss: number;
  /** Seconds to wait, with the page in view, for a lost graphics context to come back. */
  patience: number;
  looseLayers: string[];
  layers: LayerDef[];
}
export const CFG = data as unknown as Config;

export function qualityFor(tier: Tier): Quality {
  return { tier, ...CFG.tiers[tier] };
}
export const featuresFor = (tier: Tier): Features => CFG.features[tier];

/** Number of material layers in the texture arrays (SPEC 3.1). */
export const LAYER_COUNT = 20;
/** Most reflection maps one level can have. */
export const ENV_MAX = 8;
export const ENV_LEVELS = 6;

/** Which passes an object takes part in. Layer 2 is reserved for the distortion objects of fxScene. */
export const LAYER = { main: 0, mirror: 1, distort: 2, castDynamic: 3, castStatic: 4, ground: 5, capture: 6 } as const;
