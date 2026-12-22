/**
 * Living people: a swept capsule that slides along walls, climbs steps and stands on slopes, with a kinematic body inside
 * so that ragdolls and furniture bounce off (or bowl over) whoever is in there.
 */
import { Vector3 } from 'three';
import type { Mover, Surface } from '../core/contracts';
import { Layer } from './jolt';
import type { Jolt, World } from './jolt';
import { Kind } from './registry';
import type { Registry } from './registry';
import { capsuleShape } from './shapes';
import { tuning } from './skeleton';
import { RAD } from './vec';

const C = tuning.mover;

export class MoverImpl implements Mover {
  readonly pos = new Vector3();
  readonly vel = new Vector3();
  grounded = false;
  floor: Surface = 'concrete';
  enabled = true;
  /** Lets a body pass through once while the game decides whether this person goes flying (see onActorStruck). */
  solidUntil = -1;
  struck = false;
  readonly rec: number;
  private readonly char: Jolt.CharacterVirtual;
  private readonly tall: Jolt.Shape;
  private readonly tallInner: Jolt.Shape;
  private readonly short: Jolt.Shape;
  private readonly shortInner: Jolt.Shape;
  private readonly step: Jolt.ExtendedUpdateSettings;
  private low = false;
  private wantLow = false;
  private readonly steepest = Math.cos(C.maxSlope * RAD);

  constructor(private readonly w: World, private readonly reg: Registry, readonly id: number, readonly radius: number, readonly height: number, pos: Vector3,
    private readonly bust: (m: MoverImpl, vel: Vector3, dt: number) => void) {
    const { j } = w;
    const r = Math.min(radius, height / 2 - 0.01), lr = Math.min(r, C.lowHeight / 2 - 0.01);
    this.tall = capsuleShape(w, height / 2 - r, r, 0, height / 2, 0);
    this.short = capsuleShape(w, C.lowHeight / 2 - lr, lr, 0, C.lowHeight / 2, 0);
    // The body inside starts a little above the floor: walking over somebody lying down must not grind them into it.
    const lift = Math.min(C.shinGap, height * 0.25), ir = r * C.innerGirth, ih = height - lift;
    this.tallInner = capsuleShape(w, Math.max(0.01, ih / 2 - ir), ir, 0, lift + ih / 2, 0);
    this.shortInner = capsuleShape(w, Math.max(0.01, C.lowHeight / 2 - lr * 0.95), lr * 0.95, 0, C.lowHeight / 2, 0);
    const s = new j.CharacterVirtualSettings();
    s.mShape = this.tall;
    s.mInnerBodyShape = this.tallInner;
    s.mInnerBodyLayer = Layer.Actor;
    s.mMass = C.mass;
    s.mMaxStrength = C.strength;
    s.mMaxSlopeAngle = C.maxSlope * RAD;
    s.mCharacterPadding = 0.02;
    s.mPredictiveContactDistance = 0.08;
    s.mPenetrationRecoverySpeed = 0.6;
    s.mEnhancedInternalEdgeRemoval = true;
    w.v.Set(0, 1, 0);
    const plane = new j.Plane(w.v, -r);
    s.mSupportingVolume = plane;
    w.r.Set(pos.x, pos.y, pos.z);
    w.q.Set(0, 0, 0, 1);
    this.char = new j.CharacterVirtual(s, w.r, w.q, w.sys);
    this.char.AddRef();
    j.destroy(plane);
    j.destroy(s);
    this.step = new j.ExtendedUpdateSettings();
    this.rec = reg.add(Kind.Actor, { kind: 'actor', id }, 'fabric');
    reg.recs[this.rec]!.mover = this;
    w.bodies.SetUserData(this.char.GetInnerBodyID(), this.rec);
    this.pos.copy(pos);
  }

  move(vel: Vector3, dt: number): void {
    if (!this.enabled || !(dt > 0) || !Number.isFinite(vel.x + vel.y + vel.z)) return;
    const { w, char } = this;
    if (this.wantLow !== this.low) this.changeStance();
    this.bust(this, vel, dt);
    // Falling or walking hugs the floor and climbs steps; taking off does neither.
    const rising = vel.y > 0.5;
    let vx = vel.x, vy = vel.y, vz = vel.z;
    if (this.grounded && !rising) {
      // Uphill: aim along the slope, or the ground eats the effort twice over.
      const n = char.GetGroundNormal(), nx = n.GetX(), ny = n.GetY(), nz = n.GetZ(), into = vx * nx + vz * nz, flat = Math.hypot(vx, vz);
      if (into < -1e-3 && ny > this.steepest && flat > 0.01) {
        const tx = vx - nx * into, ty = -ny * into, tz = vz - nz * into, k = flat / Math.hypot(tx, ty, tz);
        vx = tx * k;
        vy = ty * k;
        vz = tz * k;
      }
    }
    w.v.Set(vx, vy, vz);
    char.SetLinearVelocity(w.v);
    w.v.Set(0, rising ? 0 : -C.stepDown, 0);
    this.step.mStickToFloorStepDown = w.v;
    w.v.Set(0, rising || this.low ? 0 : C.stepUp, 0);
    this.step.mWalkStairsStepUp = w.v;
    w.v.Set(0, -tuning.world.gravity, 0);
    const layer = Layer.Mover;
    char.ExtendedUpdate(dt, w.v, this.step, w.broadFilter(layer), w.objectFilter(layer), w.noBodyFilter, w.noShapeFilter, w.jolt.GetTempAllocator());
    const p = char.GetPosition(), x = p.GetX(), y = p.GetY(), z = p.GetZ();
    if (!Number.isFinite(x + y + z)) {
      this.teleport(this.pos);
      return;
    }
    this.vel.set((x - this.pos.x) / dt, (y - this.pos.y) / dt, (z - this.pos.z) / dt);
    this.pos.set(x, y, z);
    this.grounded = char.GetGroundState() === w.j.EGroundState_OnGround;
    if (this.grounded) this.floor = this.reg.recs[w.bodies.GetUserData(char.GetGroundBodyID())]?.surface ?? 'concrete';
  }
  teleport(pos: Vector3): void {
    this.pos.copy(pos);
    this.vel.set(0, 0, 0);
    this.w.r.Set(pos.x, pos.y, pos.z);
    this.char.SetPosition(this.w.r);
    this.syncInner();
  }
  setLow(low: boolean): void {
    this.wantLow = low;
    if (low !== this.low) this.changeStance();
  }
  /** Getting low always works; standing up waits until there is room. */
  private changeStance(): void {
    const { w, char } = this, low = this.wantLow, layer = Layer.Mover;
    const ok = char.SetShape(low ? this.short : this.tall, low ? 1 : 0.06, w.broadFilter(layer), w.objectFilter(layer), w.noBodyFilter, w.noShapeFilter, w.jolt.GetTempAllocator());
    if (!ok) return;
    char.SetInnerBodyShape(low ? this.shortInner : this.tallInner);
    this.low = low;
  }
  setEnabled(on: boolean): void {
    if (on === this.enabled) return;
    this.enabled = on;
    this.w.bodies.SetObjectLayer(this.char.GetInnerBodyID(), on ? Layer.Actor : Layer.None);
    if (on) this.syncInner();
  }
  private syncInner(): void {
    const { w } = this;
    w.r.Set(this.pos.x, this.pos.y, this.pos.z);
    w.q.Set(0, 0, 0, 1);
    w.bodies.SetPositionAndRotation(this.char.GetInnerBodyID(), w.r, w.q, w.j.EActivation_DontActivate);
  }
  destroy(): void {
    this.enabled = false;
    this.w.j.destroy(this.step);
    this.char.Release(); // takes the inner body with it
    for (const s of [this.tall, this.tallInner, this.short, this.shortInner]) s.Release();
    this.reg.remove(this.rec);
  }
}
