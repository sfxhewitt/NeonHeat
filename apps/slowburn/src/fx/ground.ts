/**
 * What is underfoot and what is overhead: a coarse column map built once from a level's colliders and hulls.
 * `floorBelow` tells debris where to bounce; `roof` (the highest surface per cell) keeps the rain outside.
 */
import type { BoxCollider, HullCollider, LevelData } from '../core/contracts';

interface Column {
  tops: number[];
}
const HULL_LIMIT = 40;

/** Planes (nx, ny, nz, d; inside where n.p <= d) of a small convex point cloud, by brute force. */
export function hullPlanes(pts: ArrayLike<number>): number[] {
  const n = pts.length / 3;
  const out: number[] = [];
  if (n > HULL_LIMIT) {
    const lo = [Infinity, Infinity, Infinity];
    const hi = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < n * 3; i++) {
      lo[i % 3] = Math.min(lo[i % 3]!, pts[i]!);
      hi[i % 3] = Math.max(hi[i % 3]!, pts[i]!);
    }
    out.push(1, 0, 0, hi[0]!, -1, 0, 0, -lo[0]!, 0, 1, 0, hi[1]!, 0, -1, 0, -lo[1]!, 0, 0, 1, hi[2]!, 0, 0, -1, -lo[2]!);
    return out;
  }
  for (let a = 0; a < n; a++) {
    for (let b = a + 1; b < n; b++) {
      for (let c = b + 1; c < n; c++) {
        const ux = pts[b * 3]! - pts[a * 3]!, uy = pts[b * 3 + 1]! - pts[a * 3 + 1]!, uz = pts[b * 3 + 2]! - pts[a * 3 + 2]!;
        const vx = pts[c * 3]! - pts[a * 3]!, vy = pts[c * 3 + 1]! - pts[a * 3 + 1]!, vz = pts[c * 3 + 2]! - pts[a * 3 + 2]!;
        let x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
        const l = Math.hypot(x, y, z);
        if (l < 1e-7) continue;
        x /= l; y /= l; z /= l;
        const d = x * pts[a * 3]! + y * pts[a * 3 + 1]! + z * pts[a * 3 + 2]!;
        let above = false;
        let below = false;
        for (let i = 0; i < n && !(above && below); i++) {
          const s = x * pts[i * 3]! + y * pts[i * 3 + 1]! + z * pts[i * 3 + 2]! - d;
          if (s > 1e-3) above = true;
          else if (s < -1e-3) below = true;
        }
        if (above && below) continue;
        const k = above ? -1 : 1;
        let seen = false;
        for (let i = 0; i < out.length && !seen; i += 4) seen = Math.abs(out[i]! - x * k) + Math.abs(out[i + 1]! - y * k) + Math.abs(out[i + 2]! - z * k) < 1e-3 && Math.abs(out[i + 3]! - d * k) < 1e-3;
        if (!seen) out.push(x * k, y * k, z * k, d * k);
      }
    }
  }
  return out;
}

export class Ground {
  readonly nx: number;
  readonly nz: number;
  readonly minX: number;
  readonly minZ: number;
  readonly base: number;
  /** Highest surface per cell, row by row along x. */
  readonly roof: Float32Array;
  private readonly start: Uint32Array;
  private readonly tops: Float32Array;

  constructor(level: Pick<LevelData, 'bounds' | 'colliders' | 'hulls'>, readonly cell = 0.25, limit = 384) {
    const { min, max } = level.bounds;
    const pad = 2;
    this.cell = Math.max(cell, (Math.max(max[0] - min[0], max[2] - min[2]) + pad * 2) / limit);
    this.minX = min[0] - pad;
    this.minZ = min[2] - pad;
    this.nx = Math.max(1, Math.ceil((max[0] - min[0] + pad * 2) / this.cell));
    this.nz = Math.max(1, Math.ceil((max[2] - min[2] + pad * 2) / this.cell));
    this.base = min[1] - 20;
    const cols: Column[] = Array.from({ length: this.nx * this.nz }, () => ({ tops: [] }));
    for (const c of level.colliders) this.addBox(cols, c);
    for (const h of level.hulls) this.addHull(cols, h);
    this.roof = new Float32Array(this.nx * this.nz);
    this.start = new Uint32Array(this.nx * this.nz + 1);
    let n = 0;
    for (const c of cols) {
      c.tops.sort((a, b) => a - b);
      n += c.tops.length;
    }
    this.tops = new Float32Array(n);
    n = 0;
    cols.forEach((c, i) => {
      this.start[i] = n;
      for (const t of c.tops) this.tops[n++] = t;
      this.roof[i] = c.tops.length ? c.tops[c.tops.length - 1]! : this.base;
    });
    this.start[cols.length] = n;
  }

  private each(cols: Column[], x0: number, x1: number, z0: number, z1: number, top: (x: number, z: number) => number): void {
    const s = this.cell;
    const i0 = Math.max(0, Math.floor((x0 - this.minX) / s)), i1 = Math.min(this.nx - 1, Math.floor((x1 - this.minX) / s));
    const j0 = Math.max(0, Math.floor((z0 - this.minZ) / s)), j1 = Math.min(this.nz - 1, Math.floor((z1 - this.minZ) / s));
    for (let j = j0; j <= j1; j++) {
      for (let i = i0; i <= i1; i++) {
        const y = top(this.minX + (i + 0.5) * s, this.minZ + (j + 0.5) * s);
        if (y > -Infinity) cols[j * this.nx + i]!.tops.push(y);
      }
    }
  }

  private addBox(cols: Column[], b: BoxCollider): void {
    const [cx, cy, cz] = b.c;
    const [hx, hy, hz] = b.h;
    const [x, y, z, w] = b.q ?? [0, 0, 0, 1];
    if (!b.q || Math.abs(w) > 0.99999) {
      // Thin walls may slip between cell centres: widen to the cell they stand in.
      const e = this.cell / 2;
      this.each(cols, cx - hx, cx + hx, cz - hz, cz + hz, (px, pz) => (Math.abs(px - cx) <= Math.max(hx, e) && Math.abs(pz - cz) <= Math.max(hz, e) ? cy + hy : -Infinity));
      return;
    }
    // Columns of the rotation matrix, then a slab test of the vertical line through the turned box.
    const m = [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)];
    const h = [hx, hy, hz];
    const ex = Math.abs(m[0]!) * hx + Math.abs(m[3]!) * hy + Math.abs(m[6]!) * hz;
    const ez = Math.abs(m[2]!) * hx + Math.abs(m[5]!) * hy + Math.abs(m[8]!) * hz;
    this.each(cols, cx - ex, cx + ex, cz - ez, cz + ez, (px, pz) => {
      let hi = Infinity;
      let lo = -Infinity;
      for (let a = 0; a < 3; a++) {
        const o = m[a * 3]! * (px - cx) + m[a * 3 + 2]! * (pz - cz);
        const d = m[a * 3 + 1]!;
        if (Math.abs(d) < 1e-5) {
          if (Math.abs(o) > h[a]!) return -Infinity;
          continue;
        }
        const t0 = (-h[a]! - o) / d, t1 = (h[a]! - o) / d;
        hi = Math.min(hi, Math.max(t0, t1));
        lo = Math.max(lo, Math.min(t0, t1));
      }
      return hi >= lo ? cy + hi : -Infinity;
    });
  }

  private addHull(cols: Column[], h: HullCollider): void {
    const pl = hullPlanes(h.points);
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    for (let i = 0; i < h.points.length; i += 3) {
      x0 = Math.min(x0, h.points[i]!); x1 = Math.max(x1, h.points[i]!);
      z0 = Math.min(z0, h.points[i + 2]!); z1 = Math.max(z1, h.points[i + 2]!);
    }
    this.each(cols, x0, x1, z0, z1, (px, pz) => {
      let hi = Infinity;
      let lo = -Infinity;
      for (let i = 0; i < pl.length; i += 4) {
        const r = pl[i + 3]! - pl[i]! * px - pl[i + 2]! * pz;
        const d = pl[i + 1]!;
        if (Math.abs(d) < 1e-5) {
          if (r < 0) return -Infinity;
        } else if (d > 0) hi = Math.min(hi, r / d);
        else lo = Math.max(lo, r / d);
      }
      return hi >= lo && hi < Infinity ? hi : -Infinity;
    });
  }

  private index(x: number, z: number): number {
    const i = Math.floor((x - this.minX) / this.cell), j = Math.floor((z - this.minZ) / this.cell);
    return i < 0 || j < 0 || i >= this.nx || j >= this.nz ? -1 : j * this.nx + i;
  }

  /** Height of the first surface under a point (a point up to `step` below a surface still counts as on it). */
  floorBelow(x: number, y: number, z: number, step = 0.12): number {
    const c = this.index(x, z);
    if (c < 0) return this.base;
    for (let i = this.start[c + 1]! - 1; i >= this.start[c]!; i--) if (this.tops[i]! <= y + step) return this.tops[i]!;
    return this.base;
  }

  /** Nothing overhead. */
  openSky(x: number, y: number, z: number): boolean {
    const c = this.index(x, z);
    return c < 0 || this.roof[c]! <= y + 0.05;
  }
}
