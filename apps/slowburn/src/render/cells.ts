/**
 * The level as one mesh per material. Its parts are as long as a street, so no camera ever got rid of one: here all their
 * triangles are sorted into cells a few metres wide, each view draws the cells it can see in a single multi-draw, nearest
 * first, and cells far away come without bevels, clips and other small change.
 */
import { Box3, BufferAttribute, BufferGeometry, Frustum, Matrix4, Mesh, Vector3, type Camera, type InterleavedBufferAttribute, type TypedArray, type WebGLRenderer } from 'three';

const IDENTITY = new Matrix4();
const _v = new Vector3();
const _m = new Matrix4();
const _frustum = new Frustum();
const _eye = new Vector3();
/** Metres a face may come forward in a coarser copy: less than the gap between a wall and what is stuck on it. */
const HAIR = 0.0015;

type Attr = BufferAttribute | InterleavedBufferAttribute;
type ArrayType = new (n: number) => TypedArray;
const packed = (a: Attr): { array: TypedArray; stride: number; offset: number } =>
  'data' in a ? { array: a.data.array, stride: a.data.stride, offset: a.offset } : { array: a.array, stride: a.itemSize, offset: 0 };

/** Copy meshes into one geometry in world space, keeping their compact number formats where they agree. */
export function fuse(parts: readonly Mesh[], names: readonly string[]): BufferGeometry {
  const out = new BufferGeometry();
  const at: number[] = [];
  let verts = 0;
  let count = 0;
  for (const p of parts) {
    const n = p.geometry.getAttribute('position').count;
    at.push(verts);
    verts += n;
    count += p.geometry.getIndex()?.count ?? n;
  }
  for (const name of names) {
    const src = parts.map((p) => p.geometry.getAttribute(name) as Attr);
    const a = src[0]!;
    const same = src.every((s) => s.array.constructor === a.array.constructor && s.normalized === a.normalized && s.itemSize === a.itemSize);
    const Type = (same ? a.array.constructor : Float32Array) as ArrayType;
    // Graphics chips want every vertex on a four-byte grid: three short numbers get a fourth.
    let size = a.itemSize;
    if (same) while ((size * a.array.BYTES_PER_ELEMENT) % 4) size++;
    const to = new Type(verts * size);
    src.forEach((s, k) => {
      let o = at[k]! * size;
      if (same) {
        const { array, stride, offset } = packed(s);
        for (let i = 0, f = offset; i < s.count; i++, f += stride, o += size) for (let c = 0; c < s.itemSize; c++) to[o + c] = array[f + c]!;
      } else for (let i = 0; i < s.count; i++, o += size) for (let c = 0; c < size; c++) to[o + c] = c < s.itemSize ? s.getComponent(i, c) : 1;
    });
    out.setAttribute(name, new BufferAttribute(to, size, same && a.normalized));
  }
  const index = new Uint32Array(count);
  let o = 0;
  parts.forEach((p, k) => {
    const x = p.geometry.getIndex();
    const n = x?.count ?? p.geometry.getAttribute('position').count;
    for (let i = 0; i < n; i++) index[o++] = at[k]! + (x ? x.getX(i) : i);
    if (p.matrixWorld.equals(IDENTITY)) return;
    const pos = out.getAttribute('position');
    const nor = out.getAttribute('normal');
    const end = at[k]! + p.geometry.getAttribute('position').count;
    for (let i = at[k]!; i < end; i++) {
      _v.fromBufferAttribute(pos, i).applyMatrix4(p.matrixWorld);
      pos.setXYZ(i, _v.x, _v.y, _v.z);
      _v.fromBufferAttribute(nor, i).transformDirection(p.matrixWorld);
      nor.setXYZ(i, _v.x, _v.y, _v.z);
    }
  });
  out.setIndex(new BufferAttribute(index, 1));
  return out;
}

/**
 * A coarser copy of the same triangles: corners that share a cube of this size move to the one point where their faces
 * meet, so bevels fold away and the big faces on either side still close; failing that to their middle, so round things
 * lose segments inwards. Cubes that cannot keep to three rules stay as they are:
 * - a face sinks by `sink` metres at most, about a pixel seen from where this copy takes over;
 * - it never comes forward by more than a hair: a panel must not swallow the sign or the poster on it;
 * - it may only vanish within `thread` metres of where it was: railings and wires stay until they are thinner than a pixel.
 * Returns three corners per triangle, or -1 for one that vanished, and the vertices that had to be added because their
 * corner moved: whom to copy, and where to put it.
 */
export function collapse(g: BufferGeometry, cube: number, sink: number, thread: number, next = g.getAttribute('position').count): { index: Int32Array; from: number[]; to: number[] } {
  const pos = g.getAttribute('position').array as Float32Array;
  const src = g.getIndex()!.array as Uint32Array;
  const n = pos.length / 3;
  const ids = new Map<number, number>();
  const of = new Int32Array(n);
  const mean: number[] = [];
  for (let v = 0; v < n; v++) {
    const x = pos[v * 3]!, y = pos[v * 3 + 1]!, z = pos[v * 3 + 2]!;
    const key = (Math.floor(x / cube) + 65536) * 68719476736 + (Math.floor(y / cube) + 65536) * 262144 + Math.floor(z / cube) + 65536;
    let c = ids.get(key);
    if (c === undefined) {
      c = ids.size;
      ids.set(key, c);
      mean.push(0, 0, 0, 0);
    }
    of[v] = c;
    mean[c * 4]! += x;
    mean[c * 4 + 1]! += y;
    mean[c * 4 + 2]! += z;
    mean[c * 4 + 3]! += 1;
  }
  const cubes = ids.size;
  // Unit normals once; a triangle without area never counts.
  const tris = (src.length / 3) | 0;
  const nor = new Float32Array(tris * 4);
  for (let t = 0; t < tris; t++) {
    const a = src[t * 3]! * 3, b = src[t * 3 + 1]! * 3, c = src[t * 3 + 2]! * 3;
    const ux = pos[b]! - pos[a]!, uy = pos[b + 1]! - pos[a + 1]!, uz = pos[b + 2]! - pos[a + 2]!;
    const vx = pos[c]! - pos[a]!, vy = pos[c + 1]! - pos[a + 1]!, vz = pos[c + 2]! - pos[a + 2]!;
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const l = Math.hypot(nx, ny, nz);
    if (l < 1e-10) continue;
    nor.set([nx / l, ny / l, nz / l, l / 2], t * 4);
  }
  // Where the faces that stay meet: least squares over their planes, held near the middle of the cube's own corners.
  const q = new Float64Array(cubes * 10);
  for (let t = 0; t < tris; t++) {
    const w = Math.min(nor[t * 4 + 3]!, 0.02);
    if (w <= 0) continue;
    const a = of[src[t * 3]!]!, b = of[src[t * 3 + 1]!]!, c = of[src[t * 3 + 2]!]!;
    if (a === b || b === c || a === c) continue;
    const x = nor[t * 4]!, y = nor[t * 4 + 1]!, z = nor[t * 4 + 2]!;
    for (let i = 0; i < 3; i++) {
      const v = src[t * 3 + i]!;
      const k = of[v]!;
      const m = mean[k * 4 + 3]!;
      const d = x * (pos[v * 3]! - mean[k * 4]! / m) + y * (pos[v * 3 + 1]! - mean[k * 4 + 1]! / m) + z * (pos[v * 3 + 2]! - mean[k * 4 + 2]! / m);
      const o = k * 10;
      q[o]! += w * x * x;
      q[o + 1]! += w * x * y;
      q[o + 2]! += w * x * z;
      q[o + 3]! += w * y * y;
      q[o + 4]! += w * y * z;
      q[o + 5]! += w * z * z;
      q[o + 6]! += w * x * d;
      q[o + 7]! += w * y * d;
      q[o + 8]! += w * z * d;
      q[o + 9]! += w;
    }
  }
  const spot = new Float32Array(cubes * 3);
  for (let c = 0; c < cubes; c++) {
    const o = c * 10;
    const e = q[o + 9]! * 1e-3 + 1e-12;
    const a = q[o]! + e, b = q[o + 1]!, d = q[o + 2]!, f = q[o + 3]! + e, h = q[o + 4]!, i = q[o + 5]! + e;
    const r = q[o + 6]!, s = q[o + 7]!, t = q[o + 8]!;
    const A = f * i - h * h, B = d * h - b * i, C = b * h - d * f;
    const det = a * A + b * B + d * C;
    const m = mean[c * 4 + 3]!;
    spot[c * 3] = mean[c * 4]! / m + (A * r + B * s + C * t) / det;
    spot[c * 3 + 1] = mean[c * 4 + 1]! / m + (B * r + (a * i - d * d) * s + (b * d - a * h) * t) / det;
    spot[c * 3 + 2] = mean[c * 4 + 2]! / m + (C * r + (b * d - a * h) * s + (a * f - b * b) * t) / det;
  }
  // Leave alone what would show. Giving up one cube brings triangles back that may rule out the next, so go round again.
  const keep = new Uint8Array(cubes); // 0: where the faces meet, 1: the middle, 2: as it was
  const at = (v: number, i: number): number => (keep[of[v]!] === 2 ? pos[v * 3 + i]! : spot[of[v]! * 3 + i]!);
  const gone = (a: number, b: number): boolean => of[a] === of[b] && keep[of[a]!] !== 2;
  const retreat = (c: number): void => {
    if (keep[c]! >= 2) return;
    if (++keep[c]! === 1) for (let i = 0; i < 3; i++) spot[c * 3 + i] = mean[c * 4 + i]! / mean[c * 4 + 3]!;
  };
  for (let round = 0, more = true; more && round < 24; round++) {
    more = false;
    for (let t = 0; t < tris; t++) {
      if (nor[t * 4 + 3]! <= 0) continue;
      const a = src[t * 3]!, b = src[t * 3 + 1]!, c = src[t * 3 + 2]!;
      const over = gone(a, b) || gone(b, c) || gone(a, c);
      const x = nor[t * 4]!, y = nor[t * 4 + 1]!, z = nor[t * 4 + 2]!;
      const [up, down] = over ? [Infinity, thread] : [HAIR, sink];
      let bad = false;
      for (let i = 0; i < 3; i++) {
        const v = src[t * 3 + i]!;
        if (keep[of[v]!] === 2) continue;
        const out = x * (at(v, 0) - pos[v * 3]!) + y * (at(v, 1) - pos[v * 3 + 1]!) + z * (at(v, 2) - pos[v * 3 + 2]!);
        if (out <= up && out >= -down) continue;
        retreat(of[v]!);
        more = bad = true;
      }
      if (bad || over) continue;
      const ux = at(b, 0) - at(a, 0), uy = at(b, 1) - at(a, 1), uz = at(b, 2) - at(a, 2);
      const vx = at(c, 0) - at(a, 0), vy = at(c, 1) - at(a, 1), vz = at(c, 2) - at(a, 2);
      const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
      if (nx * x + ny * y + nz * z > 0.7 * Math.hypot(nx, ny, nz)) continue;
      if (keep[of[a]!] === 2 && keep[of[b]!] === 2 && keep[of[c]!] === 2) continue;
      retreat(of[a]!);
      retreat(of[b]!);
      retreat(of[c]!);
      more = true;
    }
  }
  const index = new Int32Array(src.length).fill(-1);
  const moved = new Int32Array(n).fill(-1);
  const from: number[] = [];
  const to: number[] = [];
  const corner = (v: number): number => {
    if (moved[v]! >= 0) return moved[v]!;
    let r = v;
    if (keep[of[v]!] !== 2) {
      r = next + from.length;
      from.push(v);
      to.push(at(v, 0), at(v, 1), at(v, 2));
    }
    return (moved[v] = r);
  };
  for (let i = 0; i + 2 < src.length; i += 3) {
    const a = src[i]!, b = src[i + 1]!, c = src[i + 2]!;
    if (gone(a, b) || gone(b, c) || gone(a, c)) continue;
    index[i] = corner(a);
    index[i + 1] = corner(b);
    index[i + 2] = corner(c);
  }
  return { index, from, to };
}

interface Cell {
  box: Box3;
  size: number;
  /** First index and number of indices per level of detail, finest first. */
  lods: [number, number][];
}
export interface CellOptions {
  /** Metres: how wide and how high a cell is. */
  cell: readonly [number, number];
  /** Metres: size of the cubes that corners are gathered in, one per coarser level of detail. */
  cubes: readonly number[];
  /** Metres a face may sink in each of them, and half the thickness of what may vanish. */
  sink: readonly number[];
  thread: readonly number[];
  /** Last levels for blurry eyes (mirror, reflection maps): only triangles this wide (m) and this big (square m). */
  bold?: readonly (readonly [number, number])[];
}
/** Sort a geometry's triangles by cell and level of detail, in place. */
export function sortCells(g: BufferGeometry, o: CellOptions): Cell[] {
  const pos = g.getAttribute('position').array as Float32Array;
  const src = g.getIndex()!.array as Uint32Array;
  const tris = src.length / 3;
  const base = pos.length / 3;
  const from: number[] = [];
  const to: number[] = [];
  // Every level names its three corners per triangle, or -1: the triangle is gone.
  const levels: ArrayLike<number>[] = [src];
  o.cubes.forEach((cube, i) => {
    const low = collapse(g, cube, o.sink[i] ?? 0, o.thread[i] ?? 0, base + from.length);
    for (const v of low.from) from.push(v);
    for (const v of low.to) to.push(v);
    levels.push(low.index);
  });
  for (const [wide, area] of o.bold ?? []) {
    const keep = Int32Array.from(src);
    for (let i = 0; i < keep.length; i += 3) if (!isBold(pos, src[i]!, src[i + 1]!, src[i + 2]!, wide, area)) keep[i] = -1;
    levels.push(keep);
  }
  const keys = new Map<number, number>();
  const cells: Cell[] = [];
  const cellOf = new Int32Array(tris);
  for (let t = 0; t < tris; t++) {
    const a = src[t * 3]! * 3, b = src[t * 3 + 1]! * 3, c = src[t * 3 + 2]! * 3;
    const x = (pos[a]! + pos[b]! + pos[c]!) / 3, y = (pos[a + 1]! + pos[b + 1]! + pos[c + 1]!) / 3, z = (pos[a + 2]! + pos[b + 2]! + pos[c + 2]!) / 3;
    const key = (Math.floor(z / o.cell[0]) + 512) * 1048576 + (Math.floor(x / o.cell[0]) + 512) * 1024 + Math.floor(y / o.cell[1]) + 512;
    let k = keys.get(key);
    if (k === undefined) {
      k = cells.length;
      keys.set(key, k);
      cells.push({ box: new Box3(), size: 0, lods: levels.map(() => [0, 0]) });
    }
    cellOf[t] = k;
    // Every level files a triangle under the same cell, so no hole opens where two levels meet.
    const cell = cells[k]!;
    for (let l = 0; l < levels.length; l++) if (levels[l]![t * 3]! >= 0) cell.lods[l]![1] += 3;
    cell.box.expandByPoint(_v.fromArray(pos, a)).expandByPoint(_v.fromArray(pos, b)).expandByPoint(_v.fromArray(pos, c));
  }
  // Neighbours lie next to each other in the index, so ranges can grow together.
  const order = [...keys.entries()].sort((p, q) => p[0] - q[0]).map((e) => cells[e[1]]!);
  let n = 0;
  for (let l = 0; l < levels.length; l++) for (const c of order) {
    c.lods[l]![0] = n;
    n += c.lods[l]![1];
  }
  const verts = base + from.length;
  const out = verts > 65535 ? new Uint32Array(n) : new Uint16Array(n);
  levels.forEach((level, l) => {
    const at = cells.map((c) => c.lods[l]![0]);
    for (let t = 0; t < tris; t++) {
      if (level[t * 3]! < 0) continue;
      const k = cellOf[t]!;
      for (let i = 0; i < 3; i++) out[at[k]!++] = level[t * 3 + i]!;
    }
  });
  const spare = Math.max(0, ...o.cubes);
  for (const c of cells) {
    c.size = c.box.getSize(_v).length();
    c.box.expandByScalar(spare);
  }
  g.setIndex(new BufferAttribute(out, 1));
  if (from.length) {
    for (const name of Object.keys(g.attributes)) {
      const a = g.getAttribute(name) as BufferAttribute;
      const s = a.itemSize;
      const grown = new (a.array.constructor as ArrayType)(verts * s);
      grown.set(a.array);
      let w = a.array.length;
      if (name === 'position') for (const x of to) grown[w++] = x;
      else for (const v of from) for (let i = 0; i < s; i++) grown[w++] = a.array[v * s + i]!;
      g.setAttribute(name, new BufferAttribute(grown, s, a.normalized));
    }
  }
  return order;
}
/** Is a triangle wide and big enough to show in a blurred picture? */
function isBold(pos: Float32Array, a: number, b: number, c: number, wide: number, area: number): boolean {
  const ax = pos[a * 3]!, ay = pos[a * 3 + 1]!, az = pos[a * 3 + 2]!;
  const ux = pos[b * 3]! - ax, uy = pos[b * 3 + 1]! - ay, uz = pos[b * 3 + 2]! - az;
  const vx = pos[c * 3]! - ax, vy = pos[c * 3 + 1]! - ay, vz = pos[c * 3 + 2]! - az;
  const s = Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) * 0.5;
  const long = Math.sqrt(Math.max(ux * ux + uy * uy + uz * uz, vx * vx + vy * vy + vz * vz, (ux - vx) ** 2 + (uy - vy) ** 2 + (uz - vz) ** 2));
  return s >= area && 2 * s >= wide * long;
}

/** How a pass sees the level. */
export interface Sight {
  /** Level of detail next to the eye. */
  first: number;
  /** Metres from the eye at which each following level takes over. */
  steps: readonly number[];
  /** Metres beyond which nothing is drawn, give or take the size of the cell: a skyline stays. */
  end: number;
}

/** Draws the cells in view. Uses three.js's path for batched meshes, which boils down to one multi-draw call. */
export class CellMesh extends Mesh {
  readonly isBatchedMesh = true;
  readonly colorTexture = null;
  readonly _colorsTexture = null;
  readonly _matricesTexture = null;
  readonly _indirectTexture = null;
  readonly _multiDrawInstances = null;
  readonly _multiDrawStarts: Int32Array;
  readonly _multiDrawCounts: Int32Array;
  _multiDrawCount = 0;
  private readonly bytes: number;
  private readonly seen: Int32Array;
  private readonly far: Float32Array;

  constructor(geometry: BufferGeometry, private readonly cells: readonly Cell[], private readonly sight: () => Sight) {
    super(geometry);
    this.bytes = geometry.getIndex()?.array.BYTES_PER_ELEMENT ?? 1;
    this._multiDrawStarts = new Int32Array(Math.max(1, cells.length));
    this._multiDrawCounts = new Int32Array(Math.max(1, cells.length));
    this.seen = new Int32Array(cells.length);
    this.far = new Float32Array(cells.length);
    this.frustumCulled = false;
    this.matrixAutoUpdate = false;
  }

  override onBeforeRender(renderer: WebGLRenderer, _scene: unknown, camera: Camera): void {
    _frustum.setFromProjectionMatrix(_m.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    _eye.setFromMatrixPosition(camera.matrixWorld);
    const all = this.userData.all === true;
    const { first, steps, end } = this.sight();
    const { cells, seen, far } = this;
    // Nearest first: what they hide is never shaded.
    let n = 0;
    for (let i = 0; i < cells.length; i++) {
      const c = cells[i]!;
      const d = c.box.distanceToPoint(_eye);
      if (!all && (d > end + c.size || !_frustum.intersectsBox(c.box))) continue;
      far[i] = d;
      let k = n++;
      for (; k > 0 && far[seen[k - 1]!]! > d; k--) seen[k] = seen[k - 1]!;
      seen[k] = i;
    }
    // Without multi-draw every range is a call of its own: draw in index order then, and across small gaps.
    const many = renderer.extensions.has('WEBGL_multi_draw');
    if (!many) seen.subarray(0, n).sort();
    const starts = this._multiDrawStarts;
    const counts = this._multiDrawCounts;
    let m = 0;
    let last = -1;
    for (let k = 0; k < n; k++) {
      const c = cells[seen[k]!]!;
      let lod = first;
      for (let i = 0; i < steps.length && far[seen[k]!]! > steps[i]!; i++) lod++;
      const r = c.lods[Math.min(lod, c.lods.length - 1)]!;
      const from = r[0];
      const count = r[1];
      if (!count) continue;
      if (m && (from === last || (!many && from > last && from - last < 1500))) counts[m - 1] = counts[m - 1]! + from - last + count;
      else {
        starts[m] = from * this.bytes;
        counts[m++] = count;
      }
      last = from + count;
    }
    this._multiDrawCount = m;
  }
}
