/** A small tiling noise texture made at start-up: r clouds, g finer clouds, b cells, a white. */
import { DataTexture, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping, RGBAFormat, UnsignedByteType } from 'three';
import { Rng } from '../core/math';

const N = 128;

export function makeGrain(): DataTexture {
  const rng = new Rng(77);
  const out = new Uint8Array(N * N * 4);
  const layer = (cells: number): Float32Array => {
    const g = new Float32Array(cells * cells);
    for (let i = 0; i < g.length; i++) g[i] = rng.next();
    const f = new Float32Array(N * N);
    for (let y = 0; y < N; y++) {
      const v = (y / N) * cells, j = Math.floor(v), b = v - j, sb = b * b * b * (b * (b * 6 - 15) + 10);
      for (let x = 0; x < N; x++) {
        const u = (x / N) * cells, i = Math.floor(u), a = u - i, sa = a * a * a * (a * (a * 6 - 15) + 10);
        const i1 = (i + 1) % cells, j1 = (j + 1) % cells;
        const p = g[j * cells + i]! * (1 - sa) + g[j * cells + i1]! * sa;
        const q = g[j1 * cells + i]! * (1 - sa) + g[j1 * cells + i1]! * sa;
        f[y * N + x] = p * (1 - sb) + q * sb;
      }
    }
    return f;
  };
  const fbm = (base: number, octaves: number): Float32Array => {
    const f = new Float32Array(N * N);
    let amp = 0.5;
    for (let o = 0; o < octaves; o++, amp *= 0.55) {
      const l = layer(base << o);
      for (let i = 0; i < f.length; i++) f[i] = f[i]! + l[i]! * amp;
    }
    let lo = Infinity, hi = -Infinity;
    for (const v of f) {
      lo = Math.min(lo, v);
      hi = Math.max(hi, v);
    }
    for (let i = 0; i < f.length; i++) f[i] = (f[i]! - lo) / (hi - lo);
    return f;
  };
  const r = fbm(4, 5);
  const g = fbm(8, 4);
  const cells = 9;
  const px = Array.from({ length: cells * cells }, () => [rng.next(), rng.next()] as const);
  for (let y = 0; y < N; y++) {
    for (let x = 0; x < N; x++) {
      const u = (x / N) * cells, v = (y / N) * cells, i = Math.floor(u), j = Math.floor(v);
      let d = 9;
      for (let b = -1; b <= 1; b++) {
        for (let a = -1; a <= 1; a++) {
          const [cx, cy] = px[((j + b + cells) % cells) * cells + ((i + a + cells) % cells)]!;
          d = Math.min(d, Math.hypot(i + a + cx - u, j + b + cy - v));
        }
      }
      const o = (y * N + x) * 4;
      out[o] = r[y * N + x]! * 255;
      out[o + 1] = g[y * N + x]! * 255;
      out[o + 2] = Math.min(1, d) * 255;
      out[o + 3] = rng.next() * 255;
    }
  }
  const t = new DataTexture(out, N, N, RGBAFormat, UnsignedByteType);
  t.wrapS = t.wrapT = RepeatWrapping;
  t.magFilter = LinearFilter;
  t.minFilter = LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.needsUpdate = true;
  return t;
}
