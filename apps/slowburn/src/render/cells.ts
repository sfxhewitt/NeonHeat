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
 * A coarser copy of the same triangles: corners that share a cube of this size move to one spot, so bevels fold away and
 * the big faces on either side still meet. Returns three corners per triangle, or -1 for one that vanished, and
 * the vertices that had to be added because their corner moved.
 */
export function collapse(g: BufferGeometry, cube: number): { index: Int32Array; from: number[]; to: number[] } {
  const pos = g.getAttribute('position').array as Float32Array;
  const src = g.getIndex()!.array as Uint32Array;
  const n = pos.length / 3;
  const ids = new Map<number, number>();
  const of = new Int32Array(n);
  const sum: number[] = [];
  for (let v = 0; v < n; v++) {
    const x = pos[v * 3]!, y = pos[v * 3 + 1]!, z = pos[v * 3 + 2]!;
    const key = (Math.floor(x / cube) + 65536) * 68719476736 + (Math.floor(y / cube) + 65536) * 262144 + Math.floor(z / cube) + 65536;
    let c = ids.get(key);
    if (c === undefined) {
      c = ids.size;
      ids.set(key, c);
      sum.push(0, 0, 0, 0);
    }
    of[v] = c;
    sum[c * 4]! += x;
    sum[c * 4 + 1]! += y;
    sum[c * 4 + 2]! += z;
    sum[c * 4 + 3]! += 1;
  }
  // A real corner stands for its cube, so flat faces stay flat.
  const star = new Int32Array(ids.size).fill(-1);
  const near = new Float32Array(ids.size).fill(Infinity);
  for (let v = 0; v < n; v++) {
    const c = of[v]!;
    const k = sum[c * 4 + 3]!;
    const d = (pos[v * 3]! - sum[c * 4]! / k) ** 2 + (pos[v * 3 + 1]! - sum[c * 4 + 1]! / k) ** 2 + (pos[v * 3 + 2]! - sum[c * 4 + 2]! / k) ** 2;
    if (d < near[c]!) {
      near[c] = d;
      star[c] = v;
    }
  }
  const index = new Int32Array(src.length).fill(-1);
  const moved = new Int32Array(n).fill(-1);
  const from: number[] = [];
  const to: number[] = [];
  const corner = (v: number): number => {
    if (moved[v]! >= 0) return moved[v]!;
    const s = star[of[v]!]!;
    let r = v;
    if (pos[s * 3] !== pos[v * 3] || pos[s * 3 + 1] !== pos[v * 3 + 1] || pos[s * 3 + 2] !== pos[v * 3 + 2]) {
      r = n + from.length;
      from.push(v);
      to.push(s);
    }
    return (moved[v] = r);
  };
  for (let i = 0; i + 2 < src.length; i += 3) {
    const a = src[i]!, b = src[i + 1]!, c = src[i + 2]!;
    if (of[a] === of[b] || of[b] === of[c] || of[a] === of[c]) continue;
    index[i] = corner(a);
    index[i + 1] = corner(b);
    index[i + 2] = corner(c);
  }
  return { index, from, to };
}

interface Cell {
  box: Box3;
  size: number;
  /** First index and number of indices, as is and coarse. */
  fine: [number, number];
  coarse: [number, number];
}
export interface CellOptions {
  /** Metres: how wide and how high a cell is. */
  cell: readonly [number, number];
  /** Metres: cubes for the coarse copy, 0 = none. */
  cube: number;
}
/** Sort a geometry's triangles by cell, in place. */
export function sortCells(g: BufferGeometry, o: CellOptions): Cell[] {
  const pos = g.getAttribute('position').array as Float32Array;
  const src = g.getIndex()!.array as Uint32Array;
  const tris = src.length / 3;
  const low = o.cube > 0 ? collapse(g, o.cube) : null;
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
      cells.push({ box: new Box3(), size: 0, fine: [0, 0], coarse: [0, 0] });
    }
    cellOf[t] = k;
    const cell = cells[k]!;
    cell.fine[1] += 3;
    if (low && low.index[t * 3]! >= 0) cell.coarse[1] += 3;
    for (const v of [a, b, c]) cell.box.expandByPoint(_v.set(pos[v]!, pos[v + 1]!, pos[v + 2]!));
  }
  // Neighbours lie next to each other in the index, so ranges can grow together.
  const order = [...keys.entries()].sort((p, q) => p[0] - q[0]).map((e) => e[1]);
  let n = 0;
  for (const k of order) {
    cells[k]!.fine[0] = n;
    n += cells[k]!.fine[1];
  }
  for (const k of order) {
    const c = cells[k]!;
    if (!low) c.coarse = c.fine;
    else {
      c.coarse[0] = n;
      n += c.coarse[1];
    }
    c.size = c.box.getSize(_v).length();
    c.box.expandByScalar(o.cube);
  }
  const verts = pos.length / 3 + (low?.from.length ?? 0);
  const out = verts > 65535 ? new Uint32Array(n) : new Uint16Array(n);
  const f = cells.map((c) => c.fine[0]);
  const l = cells.map((c) => c.coarse[0]);
  for (let t = 0; t < tris; t++) {
    const k = cellOf[t]!;
    for (let i = 0; i < 3; i++) out[f[k]!++] = src[t * 3 + i]!;
    if (low && low.index[t * 3]! >= 0) for (let i = 0; i < 3; i++) out[l[k]!++] = low.index[t * 3 + i]!;
  }
  g.setIndex(new BufferAttribute(out, 1));
  if (low?.from.length) {
    for (const name of Object.keys(g.attributes)) {
      const a = g.getAttribute(name) as BufferAttribute;
      const s = a.itemSize;
      const grown = new (a.array.constructor as ArrayType)(verts * s);
      grown.set(a.array);
      const take = name === 'position' ? low.to : low.from;
      let w = a.array.length;
      for (const v of take) for (let i = 0; i < s; i++) grown[w++] = a.array[v * s + i]!;
      g.setAttribute(name, new BufferAttribute(grown, s, a.normalized));
    }
  }
  return order.map((k) => cells[k]!);
}

/** How a pass wants its level: metres from the eye where the coarse copy takes over, and where nothing is drawn any more. */
export interface Sight {
  coarse: number;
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
    const { coarse, end } = this.sight();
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
      const [from, count] = far[seen[k]!]! > coarse ? c.coarse : c.fine;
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
