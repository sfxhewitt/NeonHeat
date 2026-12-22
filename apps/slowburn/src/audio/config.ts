import raw from '../../content/audio.json';
import type { EnemyType, Surface, WeaponId } from '../core/contracts';
import type { RoomDef } from './reverb';

export type BusName = 'world' | 'hero' | 'over' | 'ui';
/** [clip, dB, seconds late, speed] */
export type Layer = [string, number?, number?, number?];
export interface SoundDef {
  /** Clips stacked to make the sound; the clip of the same name when missing. */
  use?: Layer[];
  db: number;
  /** 0..100: who gets a voice when all are busy. */
  prio: number;
  /** world and hero sink in Slowburn (hero less); over and ui never do. */
  bus?: BusName;
  send?: number;
  /** Random speed, plus or minus this fraction. */
  vary?: number;
  /** Full level within `near` metres, silent past `far`. */
  near?: number;
  far?: number;
  /** Shortest time between two of these, seconds. */
  gap?: number;
  /** At most this many in a quarter of a second. */
  burst?: number;
  /** 0..1: how far the music steps aside. */
  duck?: number;
}
export interface LevelDef {
  room: string;
  music: string;
  beds: [string, number][];
  outside?: [string, number][];
  wet: boolean;
  /** Scale steps (semitones above D) that stacked hits climb, so they are always in the music's key. */
  key: number[];
  /** [sound, soonest, latest, dB, metres away] */
  spots?: [string, number, number, number, number][];
  /** Low-pass on the music until the first fight: a wall between you and the band. */
  muffle?: number;
}
export interface SurfaceDef { hit: string; step: string; slam: string; shell: string; ricochet: number }
export interface Config {
  master: { trim: number; highpass: number; limiter: { threshold: number; knee: number; ratio: number; attack: number; release: number }; knee: number; ceiling: number };
  buses: Record<'music' | 'world' | 'hero' | 'over' | 'ui' | 'ambience', number>;
  voices: number;
  listener: { near: number; rolloff: number; far: number; pan: number; panNear: number; air: number; behind: number; behindHz: number };
  duck: { attack: number; max: number; release: number };
  rooms: Record<string, RoomDef>;
  wet: Record<string, number>;
  levels: Record<string, LevelDef>;
  alias: Record<string, string>;
  music: {
    bed: [number, number][]; drive: [number, number][]; peak: [number, number][];
    up: number; down: number; calm: Record<string, { drive?: number; hz?: number }>; fade: number;
  };
  burn: {
    rate: number; sink: number; hz: number; level: number; world: number; worldFloor: number; snap: number; hero: number; worldHz: number; heroHz: number;
    heart: number; breath: number; hold: number; vacuum: number; worldLevel: number; heroLevel: number;
  };
  surfaces: Record<Surface, SurfaceDef>;
  /** slow: dB of the big soft layer under a shot in Slowburn; slowMain: dB of the shot itself there. */
  guns: Record<WeaponId, { slow: number; slowMain: number; slowRate: number; duck: number; shell: number }>;
  foes: Record<EnemyType, string>;
  sounds: Record<string, SoundDef>;
  reload: Record<WeaponId, { start: Layer[]; done: Layer[] }>;
  switch: Record<WeaponId, Layer[]>;
}
export const cfg = raw as unknown as Config;

export const dB = (v: number): number => Math.pow(10, v / 20);

/** Piecewise-linear lookup in [[x, y], ...]. */
export function at(points: readonly (readonly [number, number])[], x: number): number {
  const n = points.length;
  if (x <= points[0]![0]) return points[0]![1];
  for (let i = 1; i < n; i++) {
    const b = points[i]!;
    if (x <= b[0]) {
      const a = points[i - 1]!;
      return a[1] + ((b[1] - a[1]) * (x - a[0])) / (b[0] - a[0]);
    }
  }
  return points[n - 1]![1];
}
