/** Small textures made at start-up: blue-ish noise for grain and dither, a tiling block of smoke for the shafts. */
import { Data3DTexture, DataTexture, LinearFilter, RedFormat, RepeatWrapping, RGFormat, UnsignedByteType } from 'three';
import { Rng } from '../../core/math';

/**
 * Noise with its low frequencies removed: white noise, repeatedly high-passed and re-ranked to a flat histogram.
 * Neighbours differ strongly, so grain looks fine instead of blotchy and dither is close to invisible.
 */
export function blueNoise(n: number, seed = 7): Uint8Array<ArrayBuffer> {
  const rng = new Rng(seed);
  const N = n * n;
  const v = new Float32Array(N);
  const w = new Float32Array(N);
  for (let i = 0; i < N; i++) v[i] = rng.next();
  const keys = new Float64Array(N);
  const K = [0.383, 0.242, 0.0605];
  for (let pass = 0; pass < 6; pass++) {
    const blur = (src: Float32Array, dst: Float32Array, dx: number, dy: number): void => {
      for (let y = 0; y < n; y++)
        for (let x = 0; x < n; x++) {
          let s = K[0]! * src[y * n + x]!;
          for (let k = 1; k < 3; k++) {
            const a = ((y + dy * k + n) % n) * n + ((x + dx * k + n) % n);
            const b = ((y - dy * k + n) % n) * n + ((x - dx * k + n) % n);
            s += K[k]! * (src[a]! + src[b]!);
          }
          dst[y * n + x] = s;
        }
    };
    const t = new Float32Array(N);
    blur(v, t, 1, 0);
    blur(t, w, 0, 1);
    // Rank by value: the index rides along in the low digits, so a plain numeric sort does it.
    for (let i = 0; i < N; i++) keys[i] = Math.round((v[i]! - w[i]! + 2) * 1e6) * N + i;
    keys.sort();
    for (let i = 0; i < N; i++) v[keys[i]! % N] = (i + 0.5) / N;
  }
  const out = new Uint8Array(N);
  for (let i = 0; i < N; i++) out[i] = Math.min(255, Math.floor(v[i]! * 256));
  return out;
}

/**
 * Film grain: white noise with both the blotches (low frequencies) and the pixel checkerboard (highest ones) taken out,
 * so it reads as silver and not as a screen-door. Mean 0.5, one standard deviation = 0.18.
 */
export function grainNoise(n: number, seed = 23): Uint8Array<ArrayBuffer> {
  const rng = new Rng(seed);
  const N = n * n;
  const src = new Float32Array(N);
  for (let i = 0; i < N; i++) src[i] = rng.next() + rng.next() + rng.next() - 1.5;
  const soft = (from: Float32Array, k: readonly number[]): Float32Array => {
    const t = new Float32Array(N);
    const o = new Float32Array(N);
    for (const [a, b, dx, dy] of [[from, t, 1, 0], [t, o, 0, 1]] as const)
      for (let y = 0; y < n; y++)
        for (let x = 0; x < n; x++) {
          let s = k[0]! * a[y * n + x]!;
          for (let j = 1; j < k.length; j++) s += k[j]! * (a[((y + dy * j) % n) * n + ((x + dx * j) % n)]! + a[((y - dy * j + n) % n) * n + ((x - dx * j + n) % n)]!);
          b[y * n + x] = s;
        }
    return o;
  };
  const fine = soft(src, [0.56, 0.22]);
  const wide = soft(src, [0.2, 0.175, 0.12, 0.065, 0.04]);
  let v = 0;
  for (let i = 0; i < N; i++) v += (fine[i]! - wide[i]!) ** 2;
  const g = 0.18 / Math.sqrt(v / N);
  const out = new Uint8Array(N);
  for (let i = 0; i < N; i++) out[i] = Math.round(255 * Math.min(1, Math.max(0, 0.5 + (fine[i]! - wide[i]!) * g)));
  return out;
}

/** R = dither noise, G = film grain. */
export function noiseTexture(n = 128): DataTexture {
  const a = blueNoise(n);
  const b = grainNoise(n);
  const d = new Uint8Array(n * n * 2);
  for (let i = 0; i < n * n; i++) {
    d[i * 2] = a[i]!;
    d[i * 2 + 1] = b[i]!;
  }
  const t = new DataTexture(d, n, n, RGFormat, UnsignedByteType);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.magFilter = t.minFilter = LinearFilter;
  t.needsUpdate = true;
  return t;
}

/** Tiling 3D value noise, three octaves. */
export function smokeTexture(n = 32, seed = 11): Data3DTexture {
  const rng = new Rng(seed);
  const acc = new Float32Array(n * n * n);
  let amp = 0.55;
  for (const cells of [4, 8, 16]) {
    const g = new Float32Array(cells ** 3);
    for (let i = 0; i < g.length; i++) g[i] = rng.next() * amp;
    // Along each axis: the two lattice planes around a texel and the smooth weight between them.
    const i0 = new Int32Array(n);
    const i1 = new Int32Array(n);
    const w = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const p = (i * cells) / n;
      i0[i] = Math.floor(p);
      i1[i] = (i0[i]! + 1) % cells;
      const t = p - i0[i]!;
      w[i] = t * t * (3 - 2 * t);
    }
    let o = 0;
    for (let z = 0; z < n; z++) {
      const za = i0[z]! * cells * cells;
      const zb = i1[z]! * cells * cells;
      const wz = w[z]!;
      for (let y = 0; y < n; y++) {
        const ya = i0[y]! * cells;
        const yb = i1[y]! * cells;
        const wy = w[y]!;
        for (let x = 0; x < n; x++) {
          const xa = i0[x]!;
          const xb = i1[x]!;
          const wx = w[x]!;
          const a = g[za + ya + xa]! * (1 - wx) + g[za + ya + xb]! * wx;
          const b = g[za + yb + xa]! * (1 - wx) + g[za + yb + xb]! * wx;
          const c = g[zb + ya + xa]! * (1 - wx) + g[zb + ya + xb]! * wx;
          const d = g[zb + yb + xa]! * (1 - wx) + g[zb + yb + xb]! * wx;
          acc[o++]! += (a * (1 - wy) + b * wy) * (1 - wz) + (c * (1 - wy) + d * wy) * wz;
        }
      }
    }
    amp *= 0.5;
  }
  let lo = 1e9; let hi = -1e9; let mean = 0;
  for (const v of acc) { lo = Math.min(lo, v); hi = Math.max(hi, v); mean += v; }
  mean /= acc.length;
  const d = new Uint8Array(acc.length);
  // Mean lands on 0.5, so smoke changes where the light is and not how much there is.
  for (let i = 0; i < d.length; i++) {
    const v = acc[i]!;
    d[i] = Math.round(255 * (v < mean ? (0.5 * (v - lo)) / (mean - lo) : 0.5 + (0.5 * (v - mean)) / (hi - mean)));
  }
  const t = new Data3DTexture(d, n, n, n);
  t.format = RedFormat;
  t.type = UnsignedByteType;
  t.wrapS = t.wrapT = t.wrapR = RepeatWrapping;
  t.minFilter = t.magFilter = LinearFilter;
  t.unpackAlignment = 1;
  t.needsUpdate = true;
  return t;
}
