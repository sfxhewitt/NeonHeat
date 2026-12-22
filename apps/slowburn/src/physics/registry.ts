/** Who is who: every Jolt body carries an index into this table as its user data. */
import type { BodyRef, Surface } from '../core/contracts';
import type { BodyHandle } from './jolt';
import type { RagdollImpl } from './ragdoll';
import type { PropImpl } from './props';
import type { Pane } from './glass';
import type { MoverImpl } from './mover';

export const Kind = { Static: 0, Glass: 1, Prop: 2, Ragdoll: 3, Actor: 4 } as const;
export type KindId = (typeof Kind)[keyof typeof Kind];

export interface Rec {
  kind: KindId;
  ref: BodyRef;
  surface: Surface;
  handle: BodyHandle | null;
  part: number;
  ragdoll: RagdollImpl | null;
  prop: PropImpl | null;
  pane: Pane | null;
  mover: MoverImpl | null;
}

export class Registry {
  readonly recs: Rec[] = [];
  private free: number[] = [];

  /** Index 0 is a stand-in for "nothing we know": plain static concrete. */
  constructor() {
    this.add(Kind.Static, { kind: 'static' }, 'concrete');
  }
  add(kind: KindId, ref: BodyRef, surface: Surface): number {
    const rec: Rec = { kind, ref, surface, handle: null, part: 0, ragdoll: null, prop: null, pane: null, mover: null };
    const i = this.free.pop() ?? this.recs.length;
    this.recs[i] = rec;
    return i;
  }
  remove(i: number): void {
    if (i <= 0) return;
    this.recs[i] = this.recs[0]!;
    this.free.push(i);
  }
}
