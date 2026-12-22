/** Loose furniture: crates, barrels, chairs. Asleep until touched; breaks, or goes off, when it has had enough. */
import { Quaternion, Vector3 } from 'three';
import type { PropBody, PropDef } from '../core/contracts';
import { B, BodyHandle, Layer, M } from './jolt';
import type { Jolt, World } from './jolt';
import { Kind } from './registry';
import type { Registry } from './registry';
import { boxShape, cylinderShape, hullShape, sphereShape } from './shapes';
import { tuning } from './skeleton';

const P = tuning.props;

const loose = new Map<string, PropDef>();
/** Things the prop table does not know, dropped weapons mostly: a plain metal box of about the right size. */
export function looseProp(type: string): PropDef {
  let d = loose.get(type);
  if (!d) {
    const k = (tuning.loose as unknown as Record<string, { half: PropDef['half']; mass: number }>)[type] ?? { half: [0.1, 0.08, 0.18], mass: 2 };
    d = { mesh: '', shape: 'box', half: k.half, mass: k.mass, surface: 'metal', friction: 0.6, restitution: 0.25, hp: 0, breaks: 'none' };
    loose.set(type, d);
  }
  return d;
}

/** Builds a prop's shape. 'hull' props may carry their own `points` (local xyz); without them they are boxes. */
export function propShape(w: World, d: PropDef): Jolt.Shape {
  const [x, y, z] = d.half;
  if (d.shape === 'sphere') return sphereShape(w, x);
  if (d.shape === 'cylinder') return cylinderShape(w, x, y, 0.03);
  const points = (d as PropDef & { points?: number[] }).points;
  if (d.shape === 'hull' && points && points.length >= 12) {
    const s = hullShape(w, points);
    if (s) return s;
  }
  return boxShape(w, x, y, z, 0.03);
}

export class PropImpl implements PropBody {
  readonly pos = new Vector3();
  readonly quat = new Quaternion();
  readonly vel = new Vector3();
  alive = true;
  asleep = true;
  hp: number;
  /** Seconds until it goes off; negative = not lit. */
  fuse = -1;
  fixed: boolean;
  /** Placed by the level (kept) or thrown in later (may be recycled). */
  readonly handle: BodyHandle;
  readonly rec: number;
  // The hardest knock of this step, from the contact listener.
  knock = 0;
  readonly knockAt = new Vector3();
  lastKnock = -1;
  hurt = 0;

  constructor(private readonly w: World, private readonly reg: Registry, readonly index: number, readonly type: string, readonly def: PropDef, shape: Jolt.Shape,
    px: number, py: number, pz: number, qx: number, qy: number, qz: number, qw: number, readonly spawned: boolean) {
    const { j } = w;
    this.hp = def.hp;
    this.fixed = def.fixed === true;
    w.r.Set(px, py, pz);
    w.q.Set(qx, qy, qz, qw);
    const c = new j.BodyCreationSettings(shape, w.r, w.q, this.fixed ? j.EMotionType_Static : j.EMotionType_Dynamic, Layer.Prop);
    c.mAllowDynamicOrKinematic = true;
    c.mOverrideMassProperties = j.EOverrideMassProperties_CalculateInertia;
    c.mMassPropertiesOverride.mMass = Math.max(0.2, def.mass);
    c.mFriction = def.friction;
    c.mRestitution = def.restitution;
    c.mLinearDamping = P.linearDrag;
    c.mAngularDamping = P.angularDrag;
    c.mMaxLinearVelocity = tuning.body.maxSpeed;
    c.mMaxAngularVelocity = tuning.body.maxSpin;
    c.mMotionQuality = j.EMotionQuality_LinearCast;
    this.handle = new BodyHandle(w, w.bodies.CreateBody(c));
    j.destroy(c);
    this.rec = reg.add(Kind.Prop, { kind: 'prop', index }, def.surface);
    reg.recs[this.rec]!.prop = this;
    reg.recs[this.rec]!.handle = this.handle;
    this.handle.body.SetUserData(this.rec);
    this.pos.set(px, py, pz);
    this.quat.set(qx, qy, qz, qw);
  }
  /** Copies position, rotation and speed out of the heap. False = nonsense. */
  load(): boolean {
    this.asleep = !this.handle.active;
    if (this.asleep) {
      this.vel.set(0, 0, 0);
      return true;
    }
    const f = this.w.j.HEAPF32, a = this.handle.at, m = this.handle.mp;
    const cx = f[a + B.pos]!, cy = f[a + B.pos + 1]!, cz = f[a + B.pos + 2]!;
    if (!Number.isFinite(cx + cy + cz + f[a + B.rot]! + f[m + M.lin]! + f[m + M.ang]!)) return false;
    this.quat.set(f[a + B.rot]!, f[a + B.rot + 1]!, f[a + B.rot + 2]!, f[a + B.rot + 3]!);
    this.pos.set(cx, cy, cz); // shapes are centred on their origin, so centre of mass = position
    this.vel.set(f[m + M.lin]!, f[m + M.lin + 1]!, f[m + M.lin + 2]!);
    return true;
  }
  /** Puts it back where it was last seen, still. */
  recover(): void {
    const { w } = this;
    this.handle.take();
    w.r.Set(this.pos.x, this.pos.y, this.pos.z);
    w.q.Set(this.quat.x, this.quat.y, this.quat.z, this.quat.w);
    w.bodies.SetPositionAndRotation(this.handle.id, w.r, w.q, w.j.EActivation_DontActivate);
    w.v.Set(0, 0, 0);
    w.bodies.SetLinearAndAngularVelocity(this.handle.id, w.v, w.v);
    this.handle.add(false);
  }
  /** Unbolts a fixed prop. */
  loosen(): void {
    if (!this.fixed) return;
    this.fixed = false;
    this.w.bodies.SetMotionType(this.handle.id, this.w.j.EMotionType_Dynamic, this.w.j.EActivation_Activate);
  }
  /** Adds speed (m/s) and spin (rad/s). */
  shove(x: number, y: number, z: number, sx: number, sy: number, sz: number): void {
    const { w } = this;
    w.bodies.ActivateBody(this.handle.id);
    w.v.Set(x, y, z);
    w.v2.Set(sx, sy, sz);
    w.bodies.AddLinearAndAngularVelocity(this.handle.id, w.v, w.v2);
  }
  destroy(): void {
    this.handle.destroy();
    this.reg.remove(this.rec);
    this.alive = false;
  }
}
