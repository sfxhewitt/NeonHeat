/**
 * Pooled instances: one interleaved buffer, written once per particle at birth and then left to the vertex shader.
 * Slots are handed out in a ring (the oldest goes first when it is full). When everything in a pool has died the ring
 * starts again from zero, so a quiet scene draws nothing at all.
 */
import { DynamicDrawUsage, InstancedBufferGeometry, InstancedInterleavedBuffer, InterleavedBufferAttribute, Mesh, type BufferGeometry, type Material, type Object3D } from 'three';

export type Layout = readonly (readonly [name: string, size: 1 | 2 | 3 | 4])[];

export class Pool {
  /** Write here, `stride` floats per slot. */
  readonly a: Float32Array;
  readonly stride: number;
  readonly mesh: Mesh;
  /** Most slots ever alive at once. */
  peak = 0;
  private readonly buffer: InstancedInterleavedBuffer;
  private readonly geometry: InstancedBufferGeometry;
  private readonly r0 = { start: 0, count: 0 };
  private readonly r1 = { start: 0, count: 0 };
  private head: number;
  private used = 0;
  private fresh = 0;
  private until = -Infinity;
  private pinned = 0;
  private lead = 0;
  private readonly r2 = { start: 0, count: 0 };

  /** `pins` slots at the front are kept out of the ring, for things that stay (see pin). */
  constructor(shape: BufferGeometry, readonly capacity: number, layout: Layout, material: Material, parent: Object3D, order: number, layer = 0, private readonly pins = 0) {
    this.head = pins;
    this.stride = layout.reduce((n, [, s]) => n + s, 0);
    this.a = new Float32Array(capacity * this.stride);
    this.buffer = new InstancedInterleavedBuffer(this.a, this.stride, 1);
    this.buffer.setUsage(DynamicDrawUsage);
    this.buffer.onUploadCallback = () => {
      this.fresh = 0;
    };
    const g = new InstancedBufferGeometry();
    g.setIndex(shape.index);
    for (const [k, v] of Object.entries(shape.attributes)) g.setAttribute(k, v);
    let o = 0;
    for (const [name, size] of layout) {
      g.setAttribute(name, new InterleavedBufferAttribute(this.buffer, size, o));
      o += size;
    }
    g.instanceCount = 0;
    this.geometry = g;
    this.mesh = new Mesh(g, material);
    this.mesh.frustumCulled = false;
    this.mesh.matrixAutoUpdate = false;
    this.mesh.renderOrder = order;
    this.mesh.visible = false;
    this.mesh.layers.set(layer);
    parent.add(this.mesh);
  }

  /** Claims a slot that must stay alive until `until` (pool clock). Returns the index of its first float. */
  slot(until: number): number {
    const i = this.head;
    this.head = i + 1 === this.capacity ? this.pins : i + 1;
    if (i >= this.used) this.used = i + 1;
    if (this.used > this.peak) this.peak = this.used;
    if (this.fresh < this.capacity) this.fresh++;
    if (until > this.until) this.until = until;
    return i * this.stride;
  }

  /** Claims a slot that is never recycled until clear(). Returns -1 when there are none left. */
  pin(): number {
    if (this.pinned >= this.pins) return -1;
    this.used = Math.max(this.used, this.pins);
    this.touch();
    return this.pinned++ * this.stride;
  }

  /** The first n pinned slots were rewritten this frame; `on` = at least one of them shows. */
  front(n: number, on: boolean): void {
    this.lead = n;
    this.pinned = on ? this.pins : 0;
    if (on) this.used = Math.max(this.used, this.pins);
  }

  /** Call when a slot written earlier was changed by hand: everything goes up again. */
  touch(): void {
    this.fresh = this.capacity;
  }

  /** Once a frame, after all spawning. */
  flush(now: number): void {
    if (this.used > this.pins * (this.pinned > 0 ? 1 : 0) && now > this.until) this.reset();
    const on = this.used > 0;
    this.mesh.visible = on;
    this.geometry.instanceCount = this.used;
    const { r0, r1, r2, stride } = this;
    const b = this.buffer;
    if (!on || (this.fresh === 0 && this.lead === 0)) return;
    b.updateRanges.length = 0;
    if (this.lead > 0 && this.fresh < this.used) {
      r2.start = 0;
      r2.count = this.lead * stride;
      b.updateRanges.push(r2);
    }
    this.lead = 0;
    b.needsUpdate = true;
    const n = this.fresh;
    if (n === 0) return;
    if (n >= this.used || n >= this.capacity - this.pins) {
      r0.start = 0;
      r0.count = this.used * stride;
      b.updateRanges.push(r0);
    } else {
      const from = this.head - n;
      if (from >= this.pins) {
        r0.start = from * stride;
        r0.count = n * stride;
        b.updateRanges.push(r0);
      } else {
        const over = this.pins - from;
        r0.start = this.pins * stride;
        r0.count = (this.head - this.pins) * stride;
        r1.start = (this.capacity - over) * stride;
        r1.count = over * stride;
        if (r0.count > 0) b.updateRanges.push(r0);
        b.updateRanges.push(r1);
      }
    }
  }

  /** The ring starts over; pinned slots stay. */
  private reset(): void {
    this.head = this.pins;
    this.used = this.pinned > 0 ? this.pins : 0;
    this.fresh = 0;
    this.until = -Infinity;
  }

  clear(): void {
    this.pinned = 0;
    this.a.fill(0, 0, this.pins * this.stride);
    this.reset();
    this.mesh.visible = false;
    this.geometry.instanceCount = 0;
  }

  get live(): number {
    return this.used;
  }

  dispose(): void {
    this.mesh.removeFromParent();
    this.geometry.dispose();
  }
}
