/** Rigid things that move by themselves (props, guns): each stands in one row of a small float texture the vertex shader reads. */
import { BufferAttribute, BufferGeometry, DataTexture, FloatType, NearestFilter, RGBAFormat } from 'three';

const ROWS = 256;
/** Everything the shaders of rigid things read from a vertex. */
const NAMES = ['position', 'normal', 'uv', 'color', '_mat', '_fx', '_grp', '_neon'];

export class Rows {
  private readonly data = new Float32Array(ROWS * 8);
  readonly texture = new DataTexture(this.data, 2, ROWS, RGBAFormat, FloatType);
  private readonly spare = Array.from({ length: ROWS }, (_, i) => ROWS - 1 - i);

  constructor() {
    this.texture.minFilter = this.texture.magFilter = NearestFilter;
    this.texture.needsUpdate = true;
  }
  /** A free row, or -1 when all are taken: that thing stays invisible. */
  take(): number {
    const i = this.spare.pop();
    if (i !== undefined) return i;
    console.warn(`SLOWBURN render: more than ${ROWS} loose things`);
    return -1;
  }
  give(i: number): void {
    if (i < 0) return;
    this.hide(i);
    this.spare.push(i);
  }
  put(i: number, p: { x: number; y: number; z: number }, q: { x: number; y: number; z: number; w: number }, scale: number): void {
    const d = this.data;
    const o = i * 8;
    d[o] = p.x;
    d[o + 1] = p.y;
    d[o + 2] = p.z;
    d[o + 3] = scale;
    d[o + 4] = q.x;
    d[o + 5] = q.y;
    d[o + 6] = q.z;
    d[o + 7] = q.w;
  }
  /** Shrunk to a point: nothing of it is rasterised. */
  hide(i: number): void {
    this.data[i * 8 + 3] = 0;
  }
  upload(): void {
    this.texture.needsUpdate = true;
  }
}

/** Copies of small meshes in one geometry, every vertex knowing the row of the thing it belongs to. */
export function herd(list: readonly { geo: BufferGeometry; row: number }[]): BufferGeometry {
  const out = new BufferGeometry();
  let verts = 0;
  let count = 0;
  for (const { geo } of list) {
    const n = geo.getAttribute('position').count;
    verts += n;
    count += geo.getIndex()?.count ?? n;
  }
  for (const name of NAMES) {
    if (!list.every((x) => x.geo.getAttribute(name))) continue;
    const size = list[0]!.geo.getAttribute(name).itemSize;
    const to = new Float32Array(verts * size);
    let o = 0;
    for (const { geo } of list) {
      const a = geo.getAttribute(name);
      for (let i = 0; i < a.count; i++) for (let c = 0; c < size; c++) to[o++] = c < a.itemSize ? a.getComponent(i, c) : 1;
    }
    out.setAttribute(name, new BufferAttribute(to, size));
  }
  const rows = new Float32Array(verts);
  const index = verts > 65535 ? new Uint32Array(count) : new Uint16Array(count);
  let v = 0;
  let o = 0;
  for (const { geo, row } of list) {
    const n = geo.getAttribute('position').count;
    const x = geo.getIndex();
    rows.fill(row, v, v + n);
    for (let i = 0; i < (x?.count ?? n); i++) index[o++] = v + (x ? x.getX(i) : i);
    v += n;
  }
  out.setAttribute('aRow', new BufferAttribute(rows, 1));
  out.setIndex(new BufferAttribute(index, 1));
  return out;
}
