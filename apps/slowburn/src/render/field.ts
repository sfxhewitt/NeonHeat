/** The probe volume on the CPU: filled-in for upload, and read back per body to know where the light comes from. */
import { DataUtils, type Vector3 } from 'three';
import type { LevelData, LevelLight, LoadedLevel } from '../core/contracts';
import { clamp } from '../core/math';

export const PROBE_VOLUMES = 4;

/**
 * Copy of the file's half floats in which probes inside walls borrow from their neighbours (three rounds), so that
 * filtering near a wall never drags in the dark inside it.
 */
export function fillProbes(l: LoadedLevel): Uint16Array {
  const [nx, ny, nz] = l.data.probes.dims;
  const n = nx * ny * nz;
  const src = new Uint16Array(l.probes);
  const data = src.length >= n * 16 ? src.slice(0, n * 16) : new Uint16Array(n * 16);
  const valid = new Uint8Array(n);
  let bad = 0;
  for (let i = 0; i < n; i++) {
    valid[i] = DataUtils.fromHalfFloat(data[(3 * n + i) * 4 + 3]!) > 0.5 ? 1 : 0;
    if (!valid[i]) bad++;
  }
  if (bad === 0 || bad === n) return data;
  const sum = new Float32Array(16);
  for (let round = 0; round < 3; round++) {
    const now = valid.slice();
    for (let z = 0; z < nz; z++) for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) {
      const i = x + nx * (y + ny * z);
      if (now[i]) continue;
      sum.fill(0);
      let c = 0;
      for (let k = 0; k < 6; k++) {
        const a = x + (k === 0 ? 1 : k === 1 ? -1 : 0), b = y + (k === 2 ? 1 : k === 3 ? -1 : 0), e = z + (k === 4 ? 1 : k === 5 ? -1 : 0);
        if (a < 0 || b < 0 || e < 0 || a >= nx || b >= ny || e >= nz) continue;
        const j = a + nx * (b + ny * e);
        if (!now[j]) continue;
        c++;
        for (let v = 0; v < 4; v++) for (let q = 0; q < 4; q++) sum[v * 4 + q]! += DataUtils.fromHalfFloat(data[(v * n + j) * 4 + q]!);
      }
      if (!c) continue;
      valid[i] = 1;
      for (let v = 0; v < 4; v++) for (let q = 0; q < 4; q++) data[(v * n + i) * 4 + q] = DataUtils.toHalfFloat(sum[v * 4 + q]! / c);
    }
  }
  return data;
}

/** How many floats a body's light description takes: three group directions, three lamps of two vectors. */
export const BODY_LIGHT = 9 * 4;
export const LAMPS = 3;

export class LightField {
  private readonly g: Float32Array;
  private readonly base: Float32Array;
  private readonly d: LevelData['probes'];
  private readonly lamps: LevelLight[];
  private readonly a = new Float32Array(4);
  private readonly b = new Float32Array(4);
  private readonly best = new Float32Array(LAMPS);
  private readonly pick = new Int32Array(LAMPS);
  private readonly towards = new Float32Array(12);

  constructor(level: LevelData, half: Uint16Array) {
    this.d = level.probes;
    const n = this.d.dims[0] * this.d.dims[1] * this.d.dims[2];
    this.g = new Float32Array(n * 4);
    this.base = new Float32Array(n);
    for (let i = 0; i < n * 4; i++) this.g[i] = DataUtils.fromHalfFloat(half[3 * n * 4 + i]!);
    for (let i = 0; i < n; i++) {
      this.base[i] = 0.2126 * DataUtils.fromHalfFloat(half[i * 4]!) + 0.7152 * DataUtils.fromHalfFloat(half[(n + i) * 4]!) + 0.0722 * DataUtils.fromHalfFloat(half[(2 * n + i) * 4]!);
    }
    this.lamps = level.lights;
  }

  /** Group light (x, y, z) and steady brightness (w) at a point. */
  sample(x: number, y: number, z: number, out: Float32Array): void {
    const { dims, min, step } = this.d;
    const fx = clamp((x - min[0]) / step[0], 0, dims[0] - 1), fy = clamp((y - min[1]) / step[1], 0, dims[1] - 1), fz = clamp((z - min[2]) / step[2], 0, dims[2] - 1);
    const ix = Math.min(Math.floor(fx), Math.max(0, dims[0] - 2)), iy = Math.min(Math.floor(fy), Math.max(0, dims[1] - 2)), iz = Math.min(Math.floor(fz), Math.max(0, dims[2] - 2));
    const tx = fx - ix, ty = fy - iy, tz = fz - iz;
    out[0] = out[1] = out[2] = out[3] = 0;
    for (let k = 0; k < 8; k++) {
      const jx = Math.min(dims[0] - 1, ix + (k & 1)), jy = Math.min(dims[1] - 1, iy + ((k >> 1) & 1)), jz = Math.min(dims[2] - 1, iz + (k >> 2));
      const w = (k & 1 ? tx : 1 - tx) * (k & 2 ? ty : 1 - ty) * (k & 4 ? tz : 1 - tz);
      const i = jx + dims[0] * (jy + dims[1] * jz);
      out[0]! += this.g[i * 4]! * w;
      out[1]! += this.g[i * 4 + 1]! * w;
      out[2]! += this.g[i * 4 + 2]! * w;
      out[3]! += this.base[i]! * w;
    }
  }

  /**
   * Where light reaches a body from: for each group the direction in which it gets brighter (xyz, how one-sided), then the
   * three lamps that matter most here (centre + group, half extent + share of the local light).
   */
  describe(p: Vector3, out: Float32Array, at: number): void {
    const { a, b } = this;
    const y = p.y;
    for (let axis = 0; axis < 3; axis++) {
      const r = 0.9;
      const dx = axis === 0 ? r : 0, dy = axis === 1 ? r : 0, dz = axis === 2 ? r : 0;
      this.sample(p.x + dx, y + dy, p.z + dz, a);
      this.sample(p.x - dx, y - dy, p.z - dz, b);
      for (let g = 0; g < 3; g++) out[at + g * 4 + axis] = (a[g]! - b[g]!) / Math.max(a[g]! + b[g]!, 1e-4);
    }
    // The lamps know better than the slope of the probes, as long as the level lists some for the group.
    const v = this.towards.fill(0);
    for (let i = 0; i < this.lamps.length; i++) {
      const l = this.lamps[i]!;
      if (l.group < 0) continue;
      const dx = l.pos[0] - p.x, dy = l.pos[1] - y, dz = l.pos[2] - p.z;
      const d2 = dx * dx + dy * dy + dz * dz + 0.3;
      const w = l.intensity / (d2 * Math.sqrt(d2));
      const o = l.group * 4;
      v[o]! += dx * w;
      v[o + 1]! += dy * w;
      v[o + 2]! += dz * w;
      v[o + 3]! += l.intensity / d2;
    }
    for (let g = 0; g < 3; g++) {
      const o = at + g * 4;
      const slope = Math.hypot(out[o]!, out[o + 1]!, out[o + 2]!);
      const known = v[g * 4 + 3]! > 1e-5;
      const x = known ? v[g * 4]! : out[o]!, h = known ? v[g * 4 + 1]! : out[o + 1]!, z = known ? v[g * 4 + 2]! : out[o + 2]!;
      const len = Math.hypot(x, h, z);
      const k = len > 1e-6 ? 1 / len : 0;
      out[o] = x * k;
      out[o + 1] = h * k;
      out[o + 2] = z * k;
      // One-sidedness: opposing lamps cancel out; by slope, a lamp three metres off already counts as fully one-sided.
      out[o + 3] = known ? clamp(len / v[g * 4 + 3]!, 0, 1) * 0.95 : clamp(slope * 1.9, 0, 1);
    }
    let sum = 1e-4;
    this.best.fill(0);
    this.pick.fill(-1);
    for (let i = 0; i < this.lamps.length; i++) {
      const l = this.lamps[i]!;
      const dx = l.pos[0] - p.x, dy = l.pos[1] - y, dz = l.pos[2] - p.z;
      const d2 = dx * dx + dy * dy + dz * dz;
      const win = clamp(1 - (d2 / (l.range * l.range)) ** 2, 0, 1);
      if (win <= 0 || l.intensity <= 0) continue;
      let w = (l.intensity * (0.2126 * l.color[0] + 0.7152 * l.color[1] + 0.0722 * l.color[2] + 0.1) * win) / (d2 + 0.6);
      if (l.type === 'spot' && l.dir) {
        const c = -(dx * l.dir[0] + dy * l.dir[1] + dz * l.dir[2]) / Math.max(Math.sqrt(d2) * Math.hypot(l.dir[0], l.dir[1], l.dir[2]), 1e-4);
        w *= clamp((c - Math.cos(l.cone ?? 0.8)) * 8, 0, 1);
      }
      sum += w;
      let k = LAMPS;
      while (k > 0 && this.best[k - 1]! < w) k--;
      if (k >= LAMPS) continue;
      for (let j = LAMPS - 1; j > k; j--) {
        this.best[j] = this.best[j - 1]!;
        this.pick[j] = this.pick[j - 1]!;
      }
      this.best[k] = w;
      this.pick[k] = i;
    }
    for (let k = 0; k < LAMPS; k++) {
      const o = at + 12 + k * 8;
      const i = this.pick[k]!;
      if (i < 0) {
        out.fill(0, o, o + 8);
        out[o + 3] = -2;
        continue;
      }
      const l = this.lamps[i]!;
      out[o] = l.pos[0];
      out[o + 1] = l.pos[1];
      out[o + 2] = l.pos[2];
      out[o + 3] = l.group;
      const tube = l.type === 'tube' && l.dir;
      out[o + 4] = tube ? l.dir![0] : 0;
      out[o + 5] = tube ? l.dir![1] : 0;
      out[o + 6] = tube ? l.dir![2] : 0;
      out[o + 7] = this.best[k]! / sum;
    }
  }
}
