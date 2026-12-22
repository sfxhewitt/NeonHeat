import type { Settings } from '../core/contracts';
import { clamp } from '../core/math';

const KEY = 'neonheat.slowburn.settings.v1';

export const DEFAULTS: Settings = {
  sensitivity: 1, invertY: false, autoFire: true, aimAssist: 0.7, leftHanded: false, shake: 0.8, haptics: true, quality: 'auto', showFps: false, volumes: { master: 0.9, music: 0.7, sfx: 1 },
};
const num = (v: unknown, d: number, a: number, b: number): number => (typeof v === 'number' && Number.isFinite(v) ? clamp(v, a, b) : d);
const bool = (v: unknown, d: boolean): boolean => (typeof v === 'boolean' ? v : d);

/** Reads whatever was saved, keeping only what still makes sense: a damaged or old save never breaks the menu. */
export function parseSettings(raw: string | null): Settings {
  const d = DEFAULTS;
  let s: Partial<Settings> = {};
  try {
    const v: unknown = raw ? JSON.parse(raw) : null;
    if (v && typeof v === 'object') s = v as Partial<Settings>;
  } catch {
    /* damaged: defaults */
  }
  const v: Partial<Settings['volumes']> = s.volumes ?? {};
  return {
    sensitivity: num(s.sensitivity, d.sensitivity, 0.4, 2.5), invertY: bool(s.invertY, d.invertY), autoFire: bool(s.autoFire, d.autoFire), aimAssist: num(s.aimAssist, d.aimAssist, 0, 1),
    leftHanded: bool(s.leftHanded, d.leftHanded), shake: num(s.shake, d.shake, 0, 1), haptics: bool(s.haptics, d.haptics),
    quality: s.quality && ['auto', 'low', 'mid', 'high', 'max'].includes(s.quality) ? s.quality : d.quality, showFps: bool(s.showFps, d.showFps),
    volumes: { master: num(v.master, d.volumes.master, 0, 1), music: num(v.music, d.volumes.music, 0, 1), sfx: num(v.sfx, d.volumes.sfx, 0, 1) },
  };
}
export function loadSettings(): Settings {
  let raw: string | null = null;
  try {
    raw = localStorage.getItem(KEY);
  } catch {
    /* private mode */
  }
  return parseSettings(raw);
}
export function storeSettings(s: Settings): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(s));
  } catch {
    /* storage full or blocked: these settings last until the page closes */
  }
}

/** Small remembered flags (hints done, tips dismissed), equally tolerant. */
export function recall<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(`neonheat.slowburn.${key}`);
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}
export function remember(key: string, v: unknown): void {
  try {
    localStorage.setItem(`neonheat.slowburn.${key}`, JSON.stringify(v));
  } catch {
    /* fine: we ask again next time */
  }
}
