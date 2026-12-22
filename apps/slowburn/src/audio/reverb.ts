/**
 * Impulse responses, designed rather than recorded: band-limited noise with its own decay per octave, a build-up, and a
 * handful of early reflections. Pure maths, a few milliseconds each, nothing to download.
 */
import { Rng, TAU } from '../core/math';

export interface RoomDef {
  /** Seconds to fall 60 dB at 125, 500, 2000 and 8000 Hz. */
  t60: [number, number, number, number];
  /** Level of the same four bands, dB. */
  tone: [number, number, number, number];
  seconds: number;
  pre: number;
  build: number;
  /** [seconds, gain, pan -1..1] */
  early?: [number, number, number][];
  /** A repeating slap (alleys, courtyards): [seconds between, gain, how many]. */
  slap?: [number, number, number];
}

/** Two-pole band-pass, in place accumulate. */
function band(src: Float32Array, out: Float32Array, hz: number, q: number, rate: number, gain: number, t60: number): void {
  const w = Math.tan((Math.PI * Math.min(hz, rate * 0.45)) / rate);
  const k = 1 / q;
  const a1 = 1 / (1 + w * (w + k)), a2 = w * a1, a3 = w * a2;
  const d = Math.pow(10, -3 / (t60 * rate));
  let s1 = 0, s2 = 0, e = gain * k;
  for (let i = 0; i < src.length; i++) {
    const v3 = src[i]! - s2;
    const v1 = a1 * s1 + a2 * v3;
    const v2 = s2 + a2 * s1 + a3 * v3;
    s1 = 2 * v1 - s1;
    s2 = 2 * v2 - s2;
    out[i] = out[i]! + v1 * e;
    e *= d;
  }
}

const CENTRES = [90, 180, 360, 720, 1440, 2880, 5760, 11000];

export function impulse(def: RoomDef, rate: number, seed = 7): [Float32Array, Float32Array] {
  const n = Math.round(def.seconds * rate), pre = Math.round(def.pre * rate);
  const rng = new Rng(seed);
  const pick = (v: readonly number[], hz: number): number => {
    const x = Math.min(2.999, Math.max(0, Math.log2(hz / 125) / 2));
    const i = Math.floor(x);
    return v[i]! + (v[i + 1]! - v[i]!) * (x - i);
  };
  const out: Float32Array[] = [];
  for (let ch = 0; ch < 2; ch++) {
    const noise = new Float32Array(n);
    for (let i = 0; i < n; i++) noise[i] = rng.next() * 2 - 1;
    const y = new Float32Array(n);
    for (const hz of CENTRES) band(noise, y, hz, 1.1, rate, Math.pow(10, pick(def.tone, hz) / 20), pick(def.t60, hz));
    let sum = 0;
    const fade = Math.round(n * 0.2);
    for (let i = 0; i < n; i++) {
      const t = i / rate;
      let v = y[i]! * (1 - Math.exp(-t / Math.max(def.build, 1e-4)));
      if (i > n - fade) v *= 0.5 + 0.5 * Math.cos((Math.PI * (i - (n - fade))) / fade);
      y[i] = v;
      sum += v * v;
    }
    const g = 1 / Math.sqrt(sum || 1);
    const z = new Float32Array(n + pre);
    for (let i = 0; i < n; i++) z[i + pre] = y[i]! * g;
    const tap = (t: number, gain: number, pan: number): void => {
      const at = Math.round(t * rate);
      const side = Math.cos(((pan * (ch ? -1 : 1) + 1) * Math.PI) / 4) * 1.4142;
      // a reflection is a short dull burst, not a click
      for (let j = 0; j < 90 && at + j < z.length; j++) z[at + j] = z[at + j]! + gain * side * 0.22 * Math.exp(-j / 14) * Math.cos((TAU * j) / 40);
    };
    for (const e of def.early ?? []) tap(...e);
    if (def.slap) for (let k = 1; k <= def.slap[2]; k++) tap(def.pre + def.slap[0] * k * (1 + 0.013 * (k % 2)), Math.pow(def.slap[1], k), k % 2 ? 0.6 : -0.6);
    out.push(z);
  }
  return out as [Float32Array, Float32Array];
}
