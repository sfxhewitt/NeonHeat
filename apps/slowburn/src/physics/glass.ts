/** A pane of glass: a thin static box until something breaks it. */
import { Vector3 } from 'three';
import type { GlassPane } from '../core/contracts';
import { BodyHandle, Layer } from './jolt';
import type { World } from './jolt';
import { Kind } from './registry';
import type { Rec, Registry } from './registry';
import { boxShape } from './shapes';
import { tuning } from './skeleton';
import { len2, qrot } from './vec';

const G = tuning.glass;

export class Pane {
  readonly handle: BodyHandle;
  readonly rec: number;
  readonly hp: number;
  damage = 0;
  broken = false;
  /** Unit normal and the two in-plane axes. */
  readonly n = [0, 0, 1];
  readonly x = [1, 0, 0];
  readonly y = [0, 1, 0];
  /** Filled in by the contact listener when something comes through; dealt with after the sub-step. */
  pending: Rec | null = null;
  readonly at = new Vector3();
  readonly dir = new Vector3();
  force = 0;

  constructor(w: World, reg: Registry, readonly data: GlassPane) {
    const { pos, q, size } = data;
    qrot(this.x, 0, q, 0, 1, 0, 0);
    qrot(this.y, 0, q, 0, 0, 1, 0);
    qrot(this.n, 0, q, 0, 0, 0, 1);
    this.hp = (G.hp as Record<string, number>)[data.kind] ?? G.hp.window;
    const shape = boxShape(w, Math.max(0.01, size[0] / 2), Math.max(0.01, size[1] / 2), Math.max(G.minThickness / 2, size[2] / 2), 0.01);
    w.r.Set(pos[0], pos[1], pos[2]);
    w.q.Set(q[0], q[1], q[2], q[3]);
    const c = new w.j.BodyCreationSettings(shape, w.r, w.q, w.j.EMotionType_Static, Layer.Glass);
    c.mFriction = 0.3;
    c.mRestitution = 0.05;
    this.handle = new BodyHandle(w, w.bodies.CreateBody(c));
    w.j.destroy(c);
    shape.Release();
    this.rec = reg.add(Kind.Glass, { kind: 'glass', id: data.id }, 'glass');
    reg.recs[this.rec]!.pane = this;
    reg.recs[this.rec]!.handle = this.handle;
    this.handle.body.SetUserData(this.rec);
    this.handle.add(false);
  }
  /** Signed distance of a point from the pane's plane. */
  side(x: number, y: number, z: number): number {
    const p = this.data.pos;
    return (x - p[0]) * this.n[0]! + (y - p[1]) * this.n[1]! + (z - p[2]) * this.n[2]!;
  }
  /** Nearest point of the pane's middle plane, kept inside its edges. Returns how far outside the edges the point was. */
  project(x: number, y: number, z: number, out: Vector3): number {
    const { pos: p, size } = this.data;
    const dx = x - p[0], dy = y - p[1], dz = z - p[2];
    const u = dx * this.x[0]! + dy * this.x[1]! + dz * this.x[2]!, v = dx * this.y[0]! + dy * this.y[1]! + dz * this.y[2]!;
    const cu = Math.max(-size[0] / 2, Math.min(size[0] / 2, u)), cv = Math.max(-size[1] / 2, Math.min(size[1] / 2, v));
    out.set(p[0] + this.x[0]! * cu + this.y[0]! * cv, p[1] + this.x[1]! * cu + this.y[1]! * cv, p[2] + this.x[2]! * cu + this.y[2]! * cv);
    return len2(u - cu, v - cv);
  }
  destroy(reg: Registry): void {
    this.handle.destroy();
    reg.remove(this.rec);
  }
}
