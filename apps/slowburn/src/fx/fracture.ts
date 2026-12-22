/**
 * How a pane comes apart: radial cracks from the point of impact, rings between them, long daggers where a ring did not
 * quite close, and the big outer pieces split until there are enough. Pure geometry in pane space (x right, y up,
 * origin at the centre), no three.js. The pieces tile the pane exactly.
 */
import type { Rng } from '../core/math';

/** Reusable result. Piece i owns points start[i] .. start[i + 1] of `xy`, counter-clockwise. */
export interface Fracture {
  count: number;
  start: Uint16Array;
  xy: Float32Array;
  /** Per piece: centroid x, centroid y, area. */
  info: Float32Array;
}
export const MAX_PIECES = 150;
const MAX_POINTS = MAX_PIECES * 9;

export function createFracture(): Fracture {
  return { count: 0, start: new Uint16Array(MAX_PIECES + 1), xy: new Float32Array(MAX_POINTS * 2), info: new Float32Array(MAX_PIECES * 3) };
}

type Poly = number[];

/** Signed area and centroid. */
function measure(p: Poly, out: number[]): number {
  let a = 0;
  let x = 0;
  let y = 0;
  for (let i = 0, n = p.length; i < n; i += 2) {
    const j = (i + 2) % n;
    const c = p[i]! * p[j + 1]! - p[j]! * p[i + 1]!;
    a += c;
    x += (p[i]! + p[j]!) * c;
    y += (p[i + 1]! + p[j + 1]!) * c;
  }
  a /= 2;
  const k = Math.abs(a) > 1e-12 ? 1 / (6 * a) : 0;
  out[0] = x * k;
  out[1] = y * k;
  out[2] = a;
  return a;
}

/** The part of p where nx * x + ny * y <= d. */
export function clip(p: Poly, nx: number, ny: number, d: number): Poly {
  const out: Poly = [];
  const n = p.length;
  for (let i = 0; i < n; i += 2) {
    const j = (i + 2) % n;
    const ax = p[i]!, ay = p[i + 1]!, bx = p[j]!, by = p[j + 1]!;
    const a = nx * ax + ny * ay - d;
    const b = nx * bx + ny * by - d;
    if (a <= 0) out.push(ax, ay);
    if ((a < 0 && b > 0) || (a > 0 && b < 0)) {
      const t = a / (a - b);
      out.push(ax + (bx - ax) * t, ay + (by - ay) * t);
    }
  }
  return out;
}

/** Drops points closer together than e. */
function tidy(p: Poly, e: number): Poly {
  const out: Poly = [];
  for (let i = 0; i < p.length; i += 2) {
    const l = out.length;
    if (l && Math.hypot(out[l - 2]! - p[i]!, out[l - 1]! - p[i + 1]!) < e) continue;
    out.push(p[i]!, p[i + 1]!);
  }
  while (out.length > 2 && Math.hypot(out[0]! - out[out.length - 2]!, out[1]! - out[out.length - 1]!) < e) out.length -= 2;
  return out;
}

/** How many pieces a pane of this size should make. */
export const pieceCount = (w: number, h: number): number => Math.round(Math.max(60, Math.min(140, 52 + 13 * w * h)));

/** Breaks a w x h pane hit at (ix, iy) into about `want` pieces. */
export function fracture(w: number, h: number, ix: number, iy: number, want: number, rng: Rng, out: Fracture): number {
  const hw = w / 2;
  const hh = h / 2;
  ix = Math.max(-hw * 0.96, Math.min(hw * 0.96, ix));
  iy = Math.max(-hh * 0.96, Math.min(hh * 0.96, iy));
  const far = Math.max(Math.hypot(hw - ix, hh - iy), Math.hypot(hw + ix, hh - iy), Math.hypot(hw - ix, hh + iy), Math.hypot(hw + ix, hh + iy)) * 1.45;

  // The web: spokes[k] points on ring k. The number of spokes doubles whenever the gaps grow too wide.
  const rings: { r: number; ang: number[]; rad: number[] }[] = [];
  let n = 11 + rng.int(4);
  const turn = rng.next() * 6.28;
  let ang = Array.from({ length: n }, (_, i) => turn + ((i + (rng.next() - 0.5) * 0.62) / n) * Math.PI * 2);
  let r = Math.min(w, h) * rng.range(0.028, 0.042);
  const widest = Math.max(0.16, Math.sqrt((w * h) / want) * 2.1);
  for (let k = 0; r < far * 1.7 && k < 16; k++) {
    const gap = (Math.PI * 2 * r) / n;
    if (k > 1 && gap > widest && n < 44) {
      const next: number[] = [];
      for (let i = 0; i < n; i++) {
        const a = ang[i]!;
        const b = i + 1 < n ? ang[i + 1]! : ang[0]! + Math.PI * 2;
        next.push(a, a + (b - a) * rng.range(0.34, 0.66));
      }
      ang = next;
      n *= 2;
    }
    const bend = k > 0 ? 0.05 / (1 + k * 0.4) : 0;
    ang = ang.map((a) => a + (rng.next() - 0.5) * bend);
    const wob = k === 0 ? 0.35 : 0.24;
    rings.push({ r, ang: ang.slice(), rad: ang.map(() => r * (1 + (rng.next() - 0.5) * wob)) });
    r *= rng.range(1.55, 1.95);
  }

  const m = [0, 0, 0];
  const cells: { p: Poly; a: number; x: number; y: number }[] = [];
  const add = (p: Poly): void => {
    let q = p;
    q = clip(q, 1, 0, hw);
    if (q.length >= 6) q = clip(q, -1, 0, hw);
    if (q.length >= 6) q = clip(q, 0, 1, hh);
    if (q.length >= 6) q = clip(q, 0, -1, hh);
    q = tidy(q, 1e-5);
    if (q.length < 6) return;
    measure(q, m);
    if (m[2]! < 1e-7) return;
    cells.push({ p: q, a: m[2]!, x: m[0]!, y: m[1]! });
  };
  const px = (k: number, i: number): [number, number] => {
    const g = rings[k]!;
    const j = i % g.ang.length;
    return [ix + Math.cos(g.ang[j]!) * g.rad[j]!, iy + Math.sin(g.ang[j]!) * g.rad[j]!];
  };
  // Slivers at the very centre.
  for (let i = 0; i < rings[0]!.ang.length; i++) add([ix, iy, ...px(0, i), ...px(0, i + 1)]);
  // Everything else, some of it running on through the next ring as one long dagger.
  const taken = rings.map((g) => new Uint8Array(g.ang.length));
  for (let k = 0; k + 1 < rings.length; k++) {
    const a = rings[k]!.ang.length;
    const split = rings[k + 1]!.ang.length / a;
    for (let i = 0; i < a; i++) {
      if (taken[k]![i]) continue;
      const poly: Poly = [...px(k, i)];
      let last = k + 1;
      let s = split;
      // Out along one side ...
      poly.push(...px(k + 1, i * s));
      const long = k > 0 && k + 2 < rings.length && split === 1 && rings[k + 2]!.ang.length === rings[k + 1]!.ang.length && rng.next() < 0.5;
      if (long) {
        taken[k + 1]![i] = 1;
        last = k + 2;
        s = 1;
        poly.push(...px(last, i));
      }
      // ... across ...
      if (s === 2) poly.push(...px(last, i * 2 + 1));
      poly.push(...px(last, (i + 1) * s));
      // ... and back in.
      if (long) poly.push(...px(k + 1, i + 1));
      poly.push(...px(k, i + 1));
      add(poly);
    }
  }

  // Split the largest pieces until there are enough of them. Cuts run roughly outwards or straight across.
  let guard = 400;
  while (cells.length < Math.min(want, MAX_PIECES) && guard-- > 0) {
    let big = 0;
    for (let i = 1; i < cells.length; i++) if (cells[i]!.a > cells[big]!.a) big = i;
    const c = cells[big]!;
    const out2 = Math.atan2(c.y - iy, c.x - ix) + (rng.next() < 0.74 ? 0 : Math.PI / 2) + (rng.next() - 0.5) * 0.8;
    const nx = -Math.sin(out2);
    const ny = Math.cos(out2);
    const d = nx * c.x + ny * c.y + (rng.next() - 0.5) * Math.sqrt(c.a) * 0.3;
    const p = tidy(clip(c.p, nx, ny, d), 1e-5);
    const q = tidy(clip(c.p, -nx, -ny, -d), 1e-5);
    if (p.length < 6 || q.length < 6) continue;
    const a = measure(p, m);
    cells[big] = { p, a, x: m[0]!, y: m[1]! };
    const b = measure(q, m);
    cells.push({ p: q, a: b, x: m[0]!, y: m[1]! });
  }
  // Too many (tiny panes): the smallest slivers become dust.
  if (cells.length > MAX_PIECES) {
    cells.sort((a, b) => b.a - a.a);
    cells.length = MAX_PIECES;
  }

  let o = 0;
  out.count = 0;
  for (const c of cells) {
    const np = c.p.length / 2;
    if (o + np > MAX_POINTS) break;
    out.start[out.count] = o;
    out.info[out.count * 3] = c.x;
    out.info[out.count * 3 + 1] = c.y;
    out.info[out.count * 3 + 2] = c.a;
    for (let i = 0; i < np; i++) {
      out.xy[(o + i) * 2] = c.p[i * 2]!;
      out.xy[(o + i) * 2 + 1] = c.p[i * 2 + 1]!;
    }
    o += np;
    out.count++;
  }
  out.start[out.count] = o;
  return out.count;
}
