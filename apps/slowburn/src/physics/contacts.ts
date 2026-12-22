/**
 * The contact listener. It runs inside Jolt's step, where bodies may be read but not changed, so it only takes notes:
 * who touched what and how hard, which pane is about to go, who is being bowled over. The engine acts on them after.
 */
import type { Surface } from '../core/contracts';
import { B, M } from './jolt';
import type { Jolt, World } from './jolt';
import type { Env } from './body';
import { Kind } from './registry';
import type { Rec, Registry } from './registry';
import type { Pane } from './glass';
import type { MoverImpl } from './mover';
import { PARTS, tuning } from './skeleton';
import { len2, len3 } from './vec';

const G = tuning.glass, E = tuning.events, P = tuning.props, BOWL = tuning.bowl;
const HEAVY_PARTS = new Set(PARTS.map((p, i) => (p.mass > 0.06 ? i : -1)).filter((i) => i >= 0));

export interface Strike {
  mover: MoverImpl;
  by: Rec;
  x: number;
  y: number;
  z: number;
}

export class Contacts {
  readonly panes: Pane[] = [];
  readonly strikes: Strike[] = [];
  private readonly strikePool: Strike[] = [];
  private readonly listener: Jolt.ContactListenerJS;
  private readonly rel = [0, 0, 0];

  constructor(private readonly w: World, private readonly reg: Registry, private readonly env: Env) {
    const { j } = w;
    const l = new j.ContactListenerJS();
    const accept = j.ValidateResult_AcceptAllContactsForThisBodyPair, reject = j.ValidateResult_RejectAllContactsForThisBodyPair;
    l.OnContactValidate = (b1, b2) => {
      const u = j.HEAPU32, recs = this.reg.recs;
      const r1 = recs[u[(b1 >> 2) + B.user]!]!, r2 = recs[u[(b2 >> 2) + B.user]!]!;
      if (r1.ragdoll && r1.ragdoll === r2.ragdoll) return r1.ragdoll.overlaps(r1.part, r2.part) ? reject : accept;
      if (r1.pane) return this.meetsGlass(r1.pane, r2, b2) ? reject : accept;
      if (r2.pane) return this.meetsGlass(r2.pane, r1, b1) ? reject : accept;
      if (r1.mover) return this.meetsPerson(r1.mover, r2, b2) ? reject : accept;
      if (r2.mover) return this.meetsPerson(r2.mover, r1, b1) ? reject : accept;
      return accept;
    };
    l.OnContactAdded = (b1, b2, man) => this.touch(b1, b2, man, true);
    l.OnContactPersisted = (b1, b2, man) => this.touch(b1, b2, man, false);
    l.OnContactRemoved = () => undefined;
    w.sys.SetContactListener(l);
    this.listener = l;
  }

  /** True when the pane gives way: the contact is dropped and the body sails on. */
  private meetsGlass(pane: Pane, r: Rec, body: number): boolean {
    if (pane.broken || pane.pending) return true;
    const f = this.w.j.HEAPF32, at = body >> 2, mp = this.w.j.HEAPU32[at + B.mp]! >> 2;
    if (mp === 0) return false;
    const vx = f[mp]!, vy = f[mp + 1]!, vz = f[mp + 2]!, n = pane.n;
    let speed = Math.abs(vx * n[0]! + vy * n[1]! + vz * n[2]!), need = G.breakSpeed;
    if (r.ragdoll) {
      const v = r.ragdoll.vel;
      speed = Math.max(speed * (HEAVY_PARTS.has(r.part) ? 1 : 0.7), Math.abs(v[0]! * n[0]! + v[1]! * n[1]! + v[2]! * n[2]!) * 0.9);
    } else if (r.prop) need *= Math.min(2.2, Math.max(0.7, Math.sqrt(12 / r.prop.def.mass)));
    if (speed < need) return false;
    pane.pending = r;
    pane.force = speed;
    pane.project(f[at]!, f[at + 1]!, f[at + 2]!, pane.at);
    const l = len3(vx, vy, vz) || 1;
    pane.dir.set(vx / l, vy / l, vz / l);
    this.panes.push(pane);
    return true;
  }

  /** True when this body should pass through a living person for now, because they are about to be bowled over. */
  private meetsPerson(m: MoverImpl, r: Rec, body: number): boolean {
    if (!m.enabled) return true;
    if (m.struck) return true;
    const f = this.w.j.HEAPF32, at = body >> 2, mp = this.w.j.HEAPU32[at + B.mp]! >> 2;
    if (mp === 0) return false;
    let vx = f[mp]!, vy = f[mp + 1]!, vz = f[mp + 2]!;
    if (r.ragdoll) {
      const v = r.ragdoll.vel;
      if (len3(v[0]!, v[1]!, v[2]!) > len3(vx, vy, vz) * 0.6) {
        vx = v[0]!; vy = v[1]!; vz = v[2]!;
      }
    } else if (r.prop && r.prop.def.mass < BOWL.minMass) return false;
    const rx = vx - m.vel.x, ry = vy - m.vel.y, rz = vz - m.vel.z;
    const dx = m.pos.x - f[at]!, dz = m.pos.z - f[at + 2]!, dl = len2(dx, dz) || 1;
    const closing = (rx * dx + rz * dz) / dl;
    if (len3(rx, ry, rz) < BOWL.speed || closing < BOWL.speed * 0.5) return false;
    if (this.env.time < m.solidUntil) return false;
    m.struck = true;
    const s = this.strikePool.pop() ?? { mover: m, by: r, x: 0, y: 0, z: 0 };
    s.mover = m;
    s.by = r;
    s.x = vx;
    s.y = vy;
    s.z = vz;
    this.strikes.push(s);
    return true;
  }
  recycle(): void {
    while (this.strikes.length) this.strikePool.push(this.strikes.pop()!);
  }

  private touch(b1: number, b2: number, man: number, fresh: boolean): void {
    const u = this.w.j.HEAPU32, recs = this.reg.recs;
    const r1 = recs[u[(b1 >> 2) + B.user]!]!, r2 = recs[u[(b2 >> 2) + B.user]!]!;
    const d1 = r1.ragdoll, d2 = r2.ragdoll;
    if (d1 && d1 === d2) return;
    // Two bodies meeting in mid-air do not count as landing, lying on somebody who has landed does.
    if (d1 && (!d2 || !d2.airborne)) d1.touched = true;
    if (d2 && (!d1 || !d1.airborne)) d2.touched = true;
    if (!fresh) return;
    const f = this.w.j.HEAPF32, m = man >> 2;
    // ContactManifold: base offset, then the normal (from body 1 to body 2), then depth and sub shapes, then points on 1.
    const nx = f[m + 4]!, ny = f[m + 5]!, nz = f[m + 6]!;
    const px = f[m]! + f[m + 16]!, py = f[m + 1]! + f[m + 17]!, pz = f[m + 2]! + f[m + 18]!;
    const rel = this.rel;
    rel[0] = rel[1] = rel[2] = 0;
    this.velocityAt(b1, r1, px, py, pz, 1);
    this.velocityAt(b2, r2, px, py, pz, -1);
    const speed = rel[0]! * nx + rel[1]! * ny + rel[2]! * nz;
    if (!(speed > E.minKnock)) return;
    if (d1) this.knockBody(r1, r2.surface, speed, px, py, pz, -nx, -ny, -nz, r2);
    if (d2) this.knockBody(r2, r1.surface, speed, px, py, pz, nx, ny, nz, r1);
    if (r1.prop) this.knockProp(r1, r2, speed, px, py, pz);
    if (r2.prop) this.knockProp(r2, r1, speed, px, py, pz);
  }
  private velocityAt(b: number, r: Rec, x: number, y: number, z: number, s: number): void {
    const { rel } = this;
    if (r.mover) {
      rel[0] = rel[0]! + r.mover.vel.x * s;
      rel[1] = rel[1]! + r.mover.vel.y * s;
      rel[2] = rel[2]! + r.mover.vel.z * s;
      return;
    }
    const at = b >> 2, mp = this.w.j.HEAPU32[at + B.mp]! >> 2;
    if (mp === 0) return;
    const f = this.w.j.HEAPF32, rx = x - f[at]!, ry = y - f[at + 1]!, rz = z - f[at + 2]!;
    const wx = f[mp + M.ang]!, wy = f[mp + M.ang + 1]!, wz = f[mp + M.ang + 2]!;
    rel[0] = rel[0]! + (f[mp]! + wy * rz - wz * ry) * s;
    rel[1] = rel[1]! + (f[mp + 1]! + wz * rx - wx * rz) * s;
    rel[2] = rel[2]! + (f[mp + 2]! + wx * ry - wy * rx) * s;
  }
  private knockBody(r: Rec, surface: Surface, speed: number, x: number, y: number, z: number, nx: number, ny: number, nz: number, other: Rec): void {
    const d = r.ragdoll!, i = d.impact, heavy = HEAVY_PARTS.has(r.part);
    const weight = heavy ? speed : speed * 0.7; // a slapped hand should not drown out a landing back
    if (weight <= i.speed) return;
    i.speed = weight;
    i.pos.set(x, y, z);
    i.normal.set(nx, ny, nz);
    i.surface = surface;
    i.bone = PARTS[r.part]!.bone;
    if (heavy && other.kind === Kind.Static && Math.abs(ny) < 0.45 && speed > tuning.hit.clingSpeed) d.wallHold = tuning.hit.clingTime;
  }
  private knockProp(r: Rec, other: Rec, speed: number, x: number, y: number, z: number): void {
    const p = r.prop!;
    if (speed > p.knock) {
      p.knock = speed;
      p.knockAt.set(x, y, z);
    }
    const limit = (P.breakSpeed as Record<string, number>)[p.def.breaks] ?? 0;
    if (p.hp > 0 && limit > 0 && speed > limit && !(other.prop && other.prop.def.mass < 1)) p.hurt += (speed - limit * 0.6) * P.impactDamage;
  }
  destroy(): void {
    this.w.j.destroy(this.listener);
  }
}
