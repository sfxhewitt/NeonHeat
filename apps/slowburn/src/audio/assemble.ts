/**
 * Rebuilds a track's three stems from its clips and score: a small sampler and mixing desk that runs once, at load.
 * No Web Audio here, so it also runs in Node (tests, and the offline mix checks). Mirrors tools/audio/mix.py.
 */
import { RATE, type Clip, type Score, type ScoreLayer } from './types';

const BLOCK = 32; // control rate of automation, samples
const LIM = 64; // block of the shared limiter

export interface Stems {
  /** [bed L, bed R, drive L, drive R, peak L, peak R] */
  ch: Float32Array[];
  length: number;
  /** Deepest gain reduction of the shared limiter (1 = never worked). */
  limited: number;
}

/** Piecewise curve over the track, sampled once per block. `log` interpolates like the ear hears frequency. */
export function curve(points: readonly (readonly [number, number])[], bars: number, blocks: number, log: boolean): Float32Array {
  const out = new Float32Array(blocks + 1);
  let k = 0;
  for (let i = 0; i <= blocks; i++) {
    const x = (i / blocks) * bars;
    while (k < points.length - 2 && x > points[k + 1]![0]) k++;
    const a = points[k]!;
    const b = points[Math.min(k + 1, points.length - 1)]!;
    const t = b[0] > a[0] ? Math.min(1, Math.max(0, (x - a[0]) / (b[0] - a[0]))) : 1;
    out[i] = log ? Math.exp(Math.log(a[1]) + (Math.log(b[1]) - Math.log(a[1])) * t) : a[1] + (b[1] - a[1]) * t;
  }
  return out;
}

/** 0..1 sidechain depth per block: instant grab, short hold, eased release, wrapping round the loop. */
export function duckCurve(score: Score): Float32Array {
  const blocks = Math.ceil(score.length / BLOCK);
  const out = new Float32Array(blocks + 1);
  const att = Math.round(0.004 * RATE), hold = Math.round(0.045 * RATE), rel = score.release;
  const n = att + hold + rel;
  for (let i = 0; i < score.kicks.length; i += 2) {
    const p = score.kicks[i]!, v = score.kicks[i + 1]! / 100;
    const b0 = Math.ceil(p / BLOCK);
    for (let b = b0; b * BLOCK < p + n; b++) {
      const t = b * BLOCK - p;
      const w = t < att ? t / att : t < att + hold ? 1 : 0.5 + 0.5 * Math.cos((Math.PI * (t - att - hold)) / rel);
      const q = b % blocks;
      if (w * v > out[q]!) out[q] = w * v;
    }
  }
  out[blocks] = out[0]!;
  return out;
}

/** Mixes one event into L/R, wrapping past the end of the loop. */
function lay(
  L: Float32Array, R: Float32Array, n: number, clip: Clip, pos: number, gl: number, gr: number, len: number, semis: number, off: number, rel: number,
): void {
  const a = clip[0]!, b = clip[1] ?? a;
  const size = a.length;
  const rate = semis ? Math.pow(2, semis / 12) : 1;
  let m = Math.floor((size - off) / rate) - 2;
  let cut = 0; // samples of fade at the end
  if (len > 0 && len < m) {
    cut = Math.min(rel, m - len);
    m = len + cut;
  }
  const from = m - cut;
  const fadeIn = off > 0 ? Math.min(m, 1440) : 0;
  let i = 0, w = pos % n;
  // Runs without a wrap or a change of shape, so the middle of every note is a bare loop.
  while (i < m) {
    const shape = i < fadeIn ? 1 : i >= from && cut > 0 ? 2 : 0;
    const stop = Math.min(m, i + (n - w), shape === 1 ? fadeIn : shape === 0 && cut > 0 ? from : m);
    for (; i < stop; i++, w++) {
      let x: number, y: number;
      if (rate === 1) {
        x = a[off + i]!;
        y = b[off + i]!;
      } else {
        const q = off + i * rate;
        const k = Math.floor(q);
        const f = q - k;
        if (k < 1 || k + 2 >= size) {
          x = a[k] ?? 0;
          y = b[k] ?? 0;
        } else {
          // four-point Hermite: clean enough for a few semitones either way
          const w0 = f * (-0.5 + f * (1 - 0.5 * f)), w1 = 1 + f * f * (1.5 * f - 2.5), w2 = f * (0.5 + f * (2 - 1.5 * f)), w3 = f * f * (0.5 * f - 0.5);
          x = a[k - 1]! * w0 + a[k]! * w1 + a[k + 1]! * w2 + a[k + 2]! * w3;
          y = b === a ? x : b[k - 1]! * w0 + b[k]! * w1 + b[k + 1]! * w2 + b[k + 2]! * w3;
        }
      }
      if (shape !== 0) {
        const e = shape === 1 ? 0.5 - 0.5 * Math.cos((Math.PI * i) / fadeIn) : 0.5 + 0.5 * Math.cos((Math.PI * (i - from)) / cut);
        x *= e;
        y *= e;
      }
      L[w] = L[w]! + x * gl;
      R[w] = R[w]! + y * gr;
    }
    if (w === n) w = 0;
  }
}

/** Filter, sidechain and fader of a layer, then into its stem. */
function strip(layer: ScoreLayer, score: Score, duck: Float32Array, L: Float32Array, R: Float32Array, outL: Float32Array, outR: Float32Array): void {
  const n = score.length;
  const blocks = Math.ceil(n / BLOCK);
  const lp = layer.lp ? curve(layer.lp, score.bars, blocks, true) : null;
  const auto = layer.auto ? curve(layer.auto, score.bars, blocks, false) : null;
  const depth = layer.duck ?? 0;
  const k = 1 / 0.72;
  const s = [0, 0, 0, 0];
  let [s1, s2, r1, r2] = s as [number, number, number, number];
  let g1 = (auto ? auto[0]! : 1) * (1 - depth * duck[0]!);
  for (let b = 0; b < blocks; b++) {
    const i0 = b * BLOCK, i1 = Math.min(n, i0 + BLOCK);
    const g0 = g1;
    g1 = (auto ? auto[b + 1]! : 1) * (1 - depth * duck[b + 1]!);
    const dg = (g1 - g0) / BLOCK;
    let g = g0;
    if (lp) {
      const w = Math.tan((Math.PI * Math.min(lp[b]!, RATE * 0.49)) / RATE);
      const a1 = 1 / (1 + w * (w + k)), a2 = w * a1, a3 = w * a2;
      for (let i = i0; i < i1; i++) {
        let v3 = L[i]! - s2;
        let v1 = a1 * s1 + a2 * v3;
        let v2 = s2 + a2 * s1 + a3 * v3;
        s1 = 2 * v1 - s1;
        s2 = 2 * v2 - s2;
        outL[i] = outL[i]! + v2 * g;
        v3 = R[i]! - r2;
        v1 = a1 * r1 + a2 * v3;
        v2 = r2 + a2 * r1 + a3 * v3;
        r1 = 2 * v1 - r1;
        r2 = 2 * v2 - r2;
        outR[i] = outR[i]! + v2 * g;
        g += dg;
      }
    } else {
      for (let i = i0; i < i1; i++) {
        outL[i] = outL[i]! + L[i]! * g;
        outR[i] = outR[i]! + R[i]! * g;
        g += dg;
      }
    }
  }
}

/** One gain curve for all six channels, so the stems still add up to the master. Returns the deepest reduction. */
export function limitTogether(ch: readonly Float32Array[], n: number, ceiling: number): number {
  const nb = Math.ceil(n / LIM);
  const need = new Float32Array(nb);
  let worst = 1;
  for (let b = 0; b < nb; b++) {
    let pk = 0;
    const i1 = Math.min(n, (b + 1) * LIM);
    for (let i = b * LIM; i < i1; i++) {
      let l = 0, r = 0;
      // every step of the build has to fit: bed, bed + drive, everything
      for (let c = 0; c < ch.length; c += 2) {
        l += ch[c]![i]!;
        r += ch[c + 1]![i]!;
        const a = Math.max(l < 0 ? -l : l, r < 0 ? -r : r);
        if (a > pk) pk = a;
      }
    }
    need[b] = pk > ceiling ? ceiling / pk : 1;
    if (need[b]! < worst) worst = need[b]!;
  }
  if (worst === 1) return 1;
  const at = (b: number): number => need[((b % nb) + nb) % nb]!;
  const e = new Float32Array(nb);
  let env = 1;
  for (let round = 0; round < 2; round++) {
    for (let b = 0; b < nb; b++) {
      const m = Math.min(at(b - 1), at(b), at(b + 1), at(b + 2), at(b + 3));
      env = m < env ? m : env + (m - env) * 0.022;
      e[b] = env;
    }
  }
  const g = new Float32Array(nb);
  for (let b = 0; b < nb; b++) g[b] = (e[b]! + e[(b - 1 + nb) % nb]! + e[(b - 2 + nb) % nb]!) / 3;
  for (let b = 0; b < nb; b++) {
    const a = g[b]!, z = g[(b + 1) % nb]!;
    if (a > 0.99999 && z > 0.99999) continue;
    const i0 = b * LIM + LIM / 2;
    for (let j = 0; j < LIM; j++) {
      const i = (i0 + j) % n;
      const v = a + ((z - a) * j) / LIM;
      for (const c of ch) c[i] = c[i]! * v;
    }
  }
  return worst;
}

/**
 * @param out six channels of score.length samples to mix into (pass AudioBuffer channel data to save a copy)
 * @param breathe awaited between layers so a loading screen can keep drawing
 */
export async function assemble(score: Score, clip: (index: number) => Clip | null, out: Float32Array[], breathe?: () => Promise<void>): Promise<Stems> {
  const n = score.length;
  const duck = duckCurve(score);
  const L = new Float32Array(n), R = new Float32Array(n);
  let dirty = false;
  for (const layer of score.layers) {
    const oL = out[layer.stem * 2]!, oR = out[layer.stem * 2 + 1]!;
    const plain = !layer.lp && !layer.auto && !layer.duck;
    if (dirty && !plain) {
      L.fill(0);
      R.fill(0);
    }
    const tL = plain ? oL : L, tR = plain ? oR : R;
    let pos = 0;
    for (let i = 0; i < layer.c.length; i++) {
      pos += layer.p[i]! * 8;
      const c = clip(layer.c[i]!);
      if (!c) continue;
      const v = (layer.g[i]! / 200) * layer.gain;
      const pan = (layer.n?.[i] ?? 0) / 10;
      lay(tL, tR, n, c, pos, v * Math.min(1, 1 - pan), v * Math.min(1, 1 + pan), (layer.l?.[i] ?? 0) * 32, layer.s?.[i] ?? 0, (layer.o?.[i] ?? 0) * 32, layer.rel);
      if (breathe && (i & 127) === 127) await breathe();
    }
    if (!plain) {
      strip(layer, score, duck, L, R, oL, oR);
      dirty = true;
    }
    if (breathe) await breathe();
  }
  const limited = limitTogether(out, n, score.ceiling);
  return { ch: out, length: n, limited };
}
