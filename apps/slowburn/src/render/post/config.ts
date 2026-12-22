/** Typed view of content/post.json. Every number an artist would touch lives there, none in the shaders. */
import raw from '../../../content/post.json';
import type { LevelId, Tier, Vec3Tuple } from '../../core/contracts';

type PerTier = Record<Tier, number>;

/** How Slowburn bends a level's grade. */
export interface SlowGrade {
  /** Stops for the dim, dull world, and for neon and clean whites. */
  dark: number;
  bright: number;
  /** How much of the world's own colour survives, and the light it is washed with instead. */
  keep: number;
  cool: Vec3Tuple;
  /** Multiplies the level's contrast and saturation; share of the black lift that is left. */
  contrast: number;
  saturation: number;
  lift: number;
}
export interface Grade {
  exposure: number; // stops
  temp: number; // + warmer, - cooler
  tint: number; // + magenta, - green
  contrast: number; // slope of the filmic curve in log space
  mid: number; // where scene 0.18 lands, display linear
  white: number; // scene value that reaches full white
  shoulder: number; // lower = longer, softer roll-off
  burnout: [number, number]; // stops above 1.0 where saturated light starts and finishes burning out to white
  saturation: number;
  mute: number; // extra saturation factor for dull colours only: below 1 leaves accents alone and greys the rest
  shadows: Vec3Tuple; // split tone, luminance-neutral
  highlights: Vec3Tuple;
  lift: Vec3Tuple; // display-referred
  gamma: Vec3Tuple;
  gain: Vec3Tuple;
  slow: SlowGrade;
}

type GradeOverride = Partial<Omit<Grade, 'slow'>> & { slow?: Partial<SlowGrade> };

export interface PostConfig {
  wideGamut: boolean;
  anchor: Vec3Tuple;
  volumetrics: {
    divisor: PerTier; lights: PerTier; steps: PerTier;
    tube: number; point: number; spot: number; key: number; sun: number;
    soft: number;
    /** Reach of a halo as a share of the light's range, and its limits in metres (lamps and tubes; spot beams). */
    haloRange: number; haloMost: number; beamMost: number;
    /** A level gives a tube's whole power; its haze depends on power per metre. Tubes this long keep their number. */
    tubeMetres: number;
    smoke: number; smokeScale: number; smokeDrift: Vec3Tuple;
    forward: number; cut: number; saturate: number; maxFog: number; burnAir: number;
  };
  bloom: { strength: number; weights: number[]; tint: Vec3Tuple; karis: number; beat: number; burn: number };
  streak: { strength: number; start: number; full: number; tint: Vec3Tuple; falloff: number; compact: number; burn: number };
  dof: { radius: number; slope: number; near: number; rim: number; squeeze: number };
  motion: { shutter: number; burn: number; maxPixels: number; near: [number, number]; cut: number };
  /** At strength 1, in screen heights: bend, colour split, half width of the line; glint: extra light on it. Keep bend below
   *  width / 2.33 or the picture folds over itself and looks broken. most: rings on top of each other never bend further. */
  shock: { bend: number; split: number; width: number; glint: number; most: number };
  distort: number;
  burn: {
    /** Easing rates of time.burn in the game (up, down): only used to catch up after skipped frames. */
    rise: number; fall: number;
    /** The front on entry: seconds and metres it travels, curve, thickness, softness of the change behind it. */
    travel: number; reach: number; power: number; width: number; edge: number;
    bend: number; line: number; glow: number; wake: number; crestColour: Vec3Tuple; wakeColour: Vec3Tuple;
    pinch: number; kick: number; kickTime: number;
    /** Lens rings, [bend, colour split, half width] in screen heights, and how many seconds each takes to leave the picture. */
    ringIn: number; ringInLook: Vec3Tuple; ringOut: number; ringOutLook: Vec3Tuple;
    /** Exit: seconds until the slow look is gone, until the rim is calm; [blur, colour split] at the rim; the middle that stays
     *  sharp (share of the frame); contrast punch. */
    snapTime: number; snapRim: number; rimKick: [number, number]; middle: number; punch: number;
    /** Held. */
    rimBlur: number; rimSplit: number; rimStart: number; breath: number; breathDepth: number;
    depthDim: number; depthRange: [number, number]; air: Vec3Tuple; hero: number; clear: number; ink: number; foeLight: number;
    vignette: number; grain: number;
  };
  vignette: { amount: number; start: number; end: number };
  grain: { amount: number; size: number; rate: number; shadow: number };
  sharpen: number;
  damage: { colour: Vec3Tuple; edge: number; split: number; health: number; healthRate: number };
  flash: { stops: number; white: number };
  dead: { desaturate: number; darken: number; tint: Vec3Tuple };
  letterbox: number;
  defaults: Grade;
  grades: Record<LevelId, GradeOverride>;
}

export const postConfig = raw as unknown as PostConfig;

/** A level's grade: its own numbers over the defaults. */
export function gradeFor(level: LevelId | null, c: PostConfig = postConfig): Grade {
  const o: GradeOverride = (level && c.grades[level]) || {};
  return { ...c.defaults, ...o, slow: { ...c.defaults.slow, ...o.slow } };
}
