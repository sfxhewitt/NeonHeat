/**
 * The physical half of a ragdoll: 14 Jolt bodies and 13 swing-twist joints with motors, pooled and reused. Knows how to sit
 * in an animated pose without a visible pop, how to read and write body state straight from the WASM heap, how to keep joints
 * closed, and how to turn bodies back into a 22-bone pose. What the body *does* is in ragdoll.ts.
 */
import { BONE_COUNT } from '../core/contracts';
import type { WorldPose } from '../core/contracts';
import type { Rng } from '../core/math';
import { B, BodyHandle, Layer, M } from './jolt';
import type { Jolt, World } from './jolt';
import { Kind } from './registry';
import type { Registry } from './registry';
import { boxShape, capsuleShape } from './shapes';
import { HEADS, LIMBS, PARENTS, PARTS, PART_COUNT, boneIndex, partIndex, tuning } from './skeleton';
import { len2, len3, qblend, qfromAxes, qinvmul, qmul, qnormalize, qrot, qrotInv, qset, smoothstep } from './vec';

export const N = PART_COUNT;
export const PELVIS = 0, ABDOMEN = partIndex('abdomen'), CHEST = partIndex('chest'), HEAD = partIndex('head');
const T = tuning.body, ACT = tuning.acting;
const SPINE1 = boneIndex('spine1'), NECK = boneIndex('neck'), CHEST_BONE = boneIndex('spine3');
/** Bones that only follow a part: their own index, the parent bone they hang from, the part they turn with. */
const RIDERS = [['clav_l', 'spine3', 'chest'], ['clav_r', 'spine3', 'chest'], ['toe_l', 'foot_l', 'foot_l'], ['toe_r', 'foot_r', 'foot_r']].map(([b, up, part]) => ({ bone: boneIndex(b!), up: boneIndex(up!), part: partIndex(part!) }));
const HANDS = [['hand_l', 'farm_l', 1] as const, ['hand_r', 'farm_r', -1] as const].map(([b, up, side]) => ({ bone: boneIndex(b), up: boneIndex(up), part: partIndex(up), side }));
/** Bone offsets from the parent bone, bind pose. */
const OFF = HEADS.map((h, i) => (PARENTS[i]! < 0 ? h : ([h[0] - HEADS[PARENTS[i]!]![0], h[1] - HEADS[PARENTS[i]!]![1], h[2] - HEADS[PARENTS[i]!]![2]] as const)));

export interface Env {
  w: World;
  reg: Registry;
  rng: Rng;
  /** World seconds, and how deep in Slowburn the last step was. */
  time: number;
  burn: number;
  /** Height of the first solid thing below a point (loose props too, if asked). */
  floorBelow(x: number, y: number, z: number, props?: boolean): number;
  /** Metres to the first wall or column along a level unit direction, or Infinity. */
  wallAhead(x: number, y: number, z: number, dx: number, dz: number, far: number): number;
}

// Scratch, never held across calls.
const a3 = [0, 0, 0], b3 = [0, 0, 0], c3 = [0, 0, 0], qa = [0, 0, 0, 1], qb = [0, 0, 0, 1], qc = [0, 0, 0, 1];
const clampAbs = (v: number, m: number): number => (v > m ? m : v < -m ? -m : v);

export class JointedBody {
  pose: WorldPose = { p: new Float32Array(BONE_COUNT * 3), q: new Float32Array(BONE_COUNT * 4) };
  readonly parts: BodyHandle[] = [];
  readonly recs: number[] = [];
  readonly joints: (Jolt.SwingTwistConstraint | null)[] = [];
  /** Live references into the joints: swing and twist motor of part i at 2i and 2i + 1. */
  protected readonly motors: (Jolt.MotorSettings | null)[] = [];
  private readonly motion: Jolt.MotionProperties[] = [];
  private jointsIn = false;

  // Body state copied from the WASM heap: positions (centres of mass), rotations, velocities, spins.
  readonly P = new Float64Array(N * 3);
  readonly Q = new Float64Array(N * 4);
  readonly V = new Float64Array(N * 3);
  readonly W = new Float64Array(N * 3);
  readonly mass = new Float64Array(N);
  private readonly inertia = new Float64Array(N * 3);
  totalMass = 0;
  /** The whole body as one lump: centre of mass, its velocity, tumble rate. See summarise(). */
  readonly com = [0, 0, 0];
  readonly vel = [0, 0, 0];
  readonly spin = [0, 0, 0];
  private readonly goodP = new Float64Array(N * 3);
  private readonly goodQ = new Float64Array(N * 4);
  /** How often the solver blew up and the last good frame was put back. */
  resets = 0;

  /** World seconds since it was seated. */
  protected age = 0;
  // What the animated pose showed beyond the bodies (clip quirks, shrugged shoulders): fades to nothing.
  private readonly offP = new Float64Array(BONE_COUNT * 3);
  private readonly offQ = new Float64Array(BONE_COUNT * 4);
  // How far each joint started outside its limits (below twist, above twist, swing scale); the limits close in over graceTime.
  private readonly over = new Float64Array(N * 3);
  private grace = 0;
  private readonly hand = new Float64Array(6);
  // Parts that began inside each other (folded arms, a hand on the hip) ignore each other until they have come apart.
  private readonly skip = new Uint16Array(N);
  private readonly seen = new Uint16Array(N);
  private fresh = true;

  constructor(protected readonly env: Env, readonly heavy: boolean, group: number, filter: Jolt.GroupFilterTable) {
    const { w, reg } = env;
    const { j } = w;
    const g = heavy ? T.heavyGirth : 1;
    for (let i = 0; i < N; i++) {
      const d = PARTS[i]!;
      let shape: Jolt.Shape;
      if (d.shape === 'box') shape = boxShape(w, d.half[0] * g, d.half[1], d.half[2] * g, d.round);
      else {
        // Jolt's capsules stand along Y: turn them along the limb (they have no front or back, so take the shorter turn).
        const [ax, ay, az] = d.axis, s = ay < 0 ? -1 : 1;
        qset(qa, 0, az * s, 0, -ax * s, 1 + ay * s);
        qnormalize(qa, 0);
        shape = capsuleShape(w, d.halfCyl, d.radius * (i === HEAD ? 1 : g), 0, 0, 0, qa[0]!, qa[1]!, qa[2]!, qa[3]!);
      }
      w.r.Set(0, -50, 0);
      w.q.Set(0, 0, 0, 1);
      const c = new j.BodyCreationSettings(shape, w.r, w.q, j.EMotionType_Dynamic, Layer.Ragdoll);
      const cg = new j.CollisionGroup(filter, group, i);
      c.mCollisionGroup = cg;
      j.destroy(cg);
      c.mFriction = T.friction;
      c.mRestitution = T.bounce;
      c.mLinearDamping = T.linearDrag;
      c.mAngularDamping = T.angularDrag;
      c.mMaxLinearVelocity = T.maxSpeed;
      c.mMaxAngularVelocity = T.maxSpin;
      c.mMotionQuality = j.EMotionQuality_LinearCast;
      const body = w.bodies.CreateBody(c);
      j.destroy(c);
      shape.Release();
      const h = new BodyHandle(w, body);
      this.parts.push(h);
      this.motion.push(body.GetMotionProperties());
      const rec = reg.add(Kind.Ragdoll, { kind: 'ragdoll', id: 0, bone: d.bone }, 'fabric');
      reg.recs[rec]!.handle = h;
      reg.recs[rec]!.part = i;
      this.recs.push(rec);
      body.SetUserData(rec);
    }
    for (let i = 0; i < N; i++) this.addJoint(i);
  }

  private addJoint(i: number): void {
    const d = PARTS[i]!, jd = d.joint;
    if (!jd) {
      this.joints.push(null);
      this.motors.push(null, null);
      return;
    }
    const { w } = this.env;
    const { j } = w;
    const p = PARTS[d.parent]!;
    const s = new j.SwingTwistConstraintSettings();
    s.mSpace = j.EConstraintSpace_LocalToBodyCOM;
    w.r.Set(jd.at[0] - p.com[0], jd.at[1] - p.com[1], jd.at[2] - p.com[2]);
    s.mPosition1 = w.r;
    w.r.Set(jd.at[0] - d.com[0], jd.at[1] - d.com[1], jd.at[2] - d.com[2]);
    s.mPosition2 = w.r;
    w.v.Set(...jd.twistAxis);
    s.mTwistAxis2 = w.v;
    w.v.Set(...jd.planeAxis);
    s.mPlaneAxis2 = w.v;
    // The parent's axes are the child's, turned to the middle of the allowed range.
    qrot(a3, 0, jd.rest, 0, ...jd.twistAxis);
    w.v.Set(a3[0]!, a3[1]!, a3[2]!);
    s.mTwistAxis1 = w.v;
    qrot(a3, 0, jd.rest, 0, ...jd.planeAxis);
    w.v.Set(a3[0]!, a3[1]!, a3[2]!);
    s.mPlaneAxis1 = w.v;
    s.mSwingType = j.ESwingType_Cone;
    s.mTwistMinAngle = jd.twistMin;
    s.mTwistMaxAngle = jd.twistMax;
    s.mPlaneHalfConeAngle = jd.plane;
    s.mNormalHalfConeAngle = jd.normal;
    s.mMaxFrictionTorque = jd.drag;
    const c = j.castObject(s.Create(this.parts[d.parent]!.body, this.parts[i]!.body), j.SwingTwistConstraint);
    c.AddRef();
    c.SetConstraintPriority(100 - d.depth * 10);
    j.destroy(s);
    this.joints.push(c);
    this.motors.push(c.GetSwingMotorSettings(), c.GetTwistMotorSettings());
  }

  /** Mass and inertia of every part for a body of `kg`. Thin limbs get rounder inertia: steadier joints, meatier swing. */
  protected weigh(kg: number): void {
    const { w } = this.env, k = kg / T.mass;
    this.totalMass = kg;
    for (let i = 0; i < N; i++) {
      const d = PARTS[i]!, m = d.mass * kg, [hx, hy, hz] = d.half;
      this.mass[i] = m;
      let ix = (m / 3) * (hy * hy + hz * hz), iy = (m / 3) * (hx * hx + hz * hz), iz = (m / 3) * (hx * hx + hy * hy);
      const least = Math.max(ix, iy, iz) * T.minInertia;
      ix = Math.max(ix, least) * T.inertia;
      iy = Math.max(iy, least) * T.inertia;
      iz = Math.max(iz, least) * T.inertia;
      this.inertia[i * 3] = ix;
      this.inertia[i * 3 + 1] = iy;
      this.inertia[i * 3 + 2] = iz;
      this.motion[i]!.SetInverseMass(1 / m);
      w.v.Set(1 / ix, 1 / iy, 1 / iz);
      w.q.Set(0, 0, 0, 1);
      this.motion[i]!.SetInverseInertia(w.v, w.q);
      const c = this.joints[i];
      if (!c) continue;
      c.SetMaxFrictionTorque(d.joint!.drag * k);
      this.motors[i * 2]!.mSpringSettings.mDamping = ACT.damping;
      this.motors[i * 2 + 1]!.mSpringSettings.mDamping = ACT.damping;
    }
  }

  /* ---------------------------------------------------------------- into and out of the world */
  /** Puts the bodies where an animated pose is, moving at (vx, vy, vz), and into the simulation. */
  protected seat(pose: WorldPose, vx: number, vy: number, vz: number): void {
    if (this.pose.p.length !== pose.p.length || this.pose.q.length !== pose.q.length) this.pose = { p: new Float32Array(pose.p.length), q: new Float32Array(pose.q.length) };
    this.fresh = true;
    this.seen.fill(0);
    this.hand.fill(0);
    this.fit(pose);
    for (let k = 0; k < N * 3; k += 3) {
      this.V[k] = vx;
      this.V[k + 1] = vy;
      this.V[k + 2] = vz;
    }
    this.W.fill(0);
    this.place();
    this.measureOffsets(pose);
    this.widenLimits();
    this.pose.p.set(pose.p); // the first frame shows exactly what the animation showed (coat bones and all)
    this.pose.q.set(pose.q);
    for (const h of this.parts) h.add(true);
    this.addJoints();
    this.store();
    this.remember();
    this.summarise();
  }
  private addJoints(): void {
    if (this.jointsIn) return;
    for (const c of this.joints) {
      if (!c) continue;
      c.ResetWarmStart();
      this.env.w.sys.AddConstraint(c);
    }
    this.jointsIn = true;
  }
  private dropJoints(): void {
    if (this.jointsIn) for (const c of this.joints) if (c) this.env.w.sys.RemoveConstraint(c);
    this.jointsIn = false;
  }
  protected unseat(): void {
    this.dropJoints();
    for (const h of this.parts) h.take();
  }
  protected free(): void {
    this.unseat();
    for (const c of this.joints) c?.Release();
    for (const h of this.parts) h.destroy();
    for (const r of this.recs) this.env.reg.remove(r);
    this.joints.length = this.parts.length = this.recs.length = this.motion.length = this.motors.length = 0;
  }

  /**
   * Works out body transforms from an animated pose. Limb segments are turned about their own axis so that elbows and
   * knees bend exactly about their hinges (clips put that twist in odd places), and positions are chained from the
   * pelvis so no joint starts stretched.
   */
  private fit(pose: WorldPose): void {
    const { P, Q } = this, { p, q } = pose;
    for (let i = 0; i < N; i++) {
      const b = PARTS[i]!.bone * 4;
      qset(Q, i * 4, q[b]!, q[b + 1]!, q[b + 2]!, q[b + 3]!);
      qnormalize(Q, i * 4);
    }
    for (const l of LIMBS) {
      const A = PARTS[l.upper]!.bone * 3, C = PARTS[l.lower]!.bone * 3, E = l.end * 3;
      let ux = p[C]! - p[A]!, uy = p[C + 1]! - p[A + 1]!, uz = p[C + 2]! - p[A + 2]!;
      let gx = p[E]! - p[C]!, gy = p[E + 1]! - p[C + 1]!, gz = p[E + 2]! - p[C + 2]!;
      const ul = len3(ux, uy, uz) || 1, gl = len3(gx, gy, gz) || 1;
      ux /= ul; uy /= ul; uz /= ul; gx /= gl; gy /= gl; gz /= gl;
      // The hinge is square to both segments; when the limb is nearly straight, trust the bone's own idea of it instead.
      let nx = uy * gz - uz * gy, ny = uz * gx - ux * gz, nz = ux * gy - uy * gx;
      const s = len3(nx, ny, nz), bend = Math.atan2(s, ux * gx + uy * gy + uz * gz), k = s > 1e-5 ? smoothstep(0.12, 0.5, bend) : 0, t = k > 0 ? k / s : 0;
      qrot(a3, 0, Q, l.upper * 4, l.hinge[0], l.hinge[1], l.hinge[2]);
      nx = a3[0]! * (1 - k) + nx * t;
      ny = a3[1]! * (1 - k) + ny * t;
      nz = a3[2]! * (1 - k) + nz * t;
      this.aim(l.upper, l.axis, l.hinge, ux, uy, uz, nx, ny, nz);
      this.aim(l.lower, l.axis, l.hinge, gx, gy, gz, nx, ny, nz);
    }
    const hips = PARTS[PELVIS]!, h = HEADS[hips.bone]!;
    qrot(a3, 0, Q, 0, hips.com[0] - h[0], hips.com[1] - h[1], hips.com[2] - h[2]);
    for (let k = 0; k < 3; k++) P[k] = p[hips.bone * 3 + k]! + a3[k]!;
    for (let i = 1; i < N; i++) {
      this.arms(i);
      const n = PARTS[i]!.parent * 3;
      for (let k = 0; k < 3; k++) P[i * 3 + k] = P[n + k]! + a3[k]! - b3[k]!;
    }
  }
  /** Rotation that takes the limb's rest axis to u and its hinge as near to n as it can. */
  private aim(part: number, axis: readonly number[], hinge: readonly number[], ux: number, uy: number, uz: number, nx: number, ny: number, nz: number): void {
    const d = nx * ux + ny * uy + nz * uz;
    nx -= ux * d; ny -= uy * d; nz -= uz * d;
    const l = len3(nx, ny, nz);
    if (l < 1e-4) return;
    nx /= l; ny /= l; nz /= l;
    const ax = axis[0]!, ay = axis[1]!, az = axis[2]!, hx = hinge[0]!, hy = hinge[1]!, hz = hinge[2]!;
    qfromAxes(qa, 0, ax, ay, az, hx, hy, hz, ay * hz - az * hy, az * hx - ax * hz, ax * hy - ay * hx);
    qfromAxes(qb, 0, ux, uy, uz, nx, ny, nz, uy * nz - uz * ny, uz * nx - ux * nz, ux * ny - uy * nx);
    qa[0] = -qa[0]!; qa[1] = -qa[1]!; qa[2] = -qa[2]!;
    qmul(this.Q, part * 4, qb, 0, qa, 0);
    qnormalize(this.Q, part * 4);
  }
  /** Leaves the world vectors from the parent's centre (a3) and from part i's own centre (b3) to their joint. */
  protected arms(i: number, a: number[] = a3, b: number[] = b3): void {
    const d = PARTS[i]!, at = d.joint!.at, p = PARTS[d.parent]!.com, c = d.com;
    qrot(a, 0, this.Q, d.parent * 4, at[0] - p[0], at[1] - p[1], at[2] - p[2]);
    qrot(b, 0, this.Q, i * 4, at[0] - c[0], at[1] - c[1], at[2] - c[2]);
  }

  private measureOffsets(pose: WorldPose): void {
    this.age = 1e3; // plain output, no offsets
    this.writePose(0, 0);
    this.age = 0;
    const { p, q } = this.pose;
    for (let b = 0; b < BONE_COUNT; b++) {
      qinvmul(this.offQ, b * 4, q, b * 4, pose.q, b * 4);
      qrotInv(this.offP, b * 3, q, b * 4, pose.p[b * 3]! - p[b * 3]!, pose.p[b * 3 + 1]! - p[b * 3 + 1]!, pose.p[b * 3 + 2]! - p[b * 3 + 2]!);
    }
  }
  /** A clip may start a joint outside its limits: let it, and close in on the real limits over the next moments. */
  private widenLimits(): void {
    this.over.fill(0);
    this.grace = 0;
    for (let i = 1; i < N; i++) {
      const jd = PARTS[i]!.joint!;
      this.jointAngles(i, c3);
      const lo = Math.min(0, c3[0]! - jd.twistMin), hi = Math.max(0, c3[0]! - jd.twistMax), e = len2(c3[1]! / jd.plane, c3[2]! / jd.normal);
      if (lo === 0 && hi === 0 && e <= 1) continue;
      this.over[i * 3] = lo * 1.02;
      this.over[i * 3 + 1] = hi * 1.02;
      this.over[i * 3 + 2] = Math.max(0, e * 1.03 - 1);
      this.grace = 1;
    }
    this.setLimits();
  }
  protected narrowLimits(dt: number): void {
    if (this.grace <= 0) return;
    this.grace = Math.max(0, this.grace - dt / T.graceTime);
    this.setLimits();
  }
  private setLimits(): void {
    const k = this.grace, cap = Math.PI * 0.98;
    for (let i = 1; i < N; i++) {
      const c = this.joints[i]!, jd = PARTS[i]!.joint!, wide = 1 + this.over[i * 3 + 2]! * k;
      c.SetTwistMinAngle(Math.max(-cap, jd.twistMin + this.over[i * 3]! * k));
      c.SetTwistMaxAngle(Math.min(cap, jd.twistMax + this.over[i * 3 + 1]! * k));
      c.SetPlaneHalfConeAngle(Math.min(cap, jd.plane * wide));
      c.SetNormalHalfConeAngle(Math.min(cap, jd.normal * wide));
    }
  }
  /** Twist, swing about the normal axis and swing about the plane axis of joint i, radians, in the joint's own frame. */
  jointAngles(i: number, out: number[]): void {
    const d = PARTS[i]!, jd = d.joint!, t = jd.twistAxis, p = jd.planeAxis;
    qfromAxes(qc, 0, t[0], t[1], t[2], p[1] * t[2] - p[2] * t[1], p[2] * t[0] - p[0] * t[2], p[0] * t[1] - p[1] * t[0], p[0], p[1], p[2]);
    qinvmul(qa, 0, this.Q, d.parent * 4, this.Q, i * 4);
    qinvmul(qa, 0, jd.rest, 0, qa, 0);
    qmul(qa, 0, qa, 0, qc, 0);
    qinvmul(qa, 0, qc, 0, qa, 0);
    if (qa[3]! < 0) for (let k = 0; k < 4; k++) qa[k] = -qa[k]!;
    const l = len2(qa[0]!, qa[3]!) || 1;
    out[0] = 2 * Math.atan2(qa[0]!, qa[3]!);
    qset(qb, 0, -qa[0]! / l, 0, 0, qa[3]! / l);
    qmul(qa, 0, qa, 0, qb, 0);
    out[1] = 2 * Math.asin(clampAbs(qa[1]!, 1));
    out[2] = 2 * Math.asin(clampAbs(qa[2]!, 1));
  }

  /* ---------------------------------------------------------------- heap traffic */
  /** Teleports the bodies to P, Q. */
  private place(): void {
    const { w } = this.env, { P, Q } = this;
    for (let i = 0; i < N; i++) {
      w.r.Set(P[i * 3]!, P[i * 3 + 1]!, P[i * 3 + 2]!);
      w.q.Set(Q[i * 4]!, Q[i * 4 + 1]!, Q[i * 4 + 2]!, Q[i * 4 + 3]!);
      w.bodies.SetPositionAndRotation(this.parts[i]!.id, w.r, w.q, w.j.EActivation_DontActivate);
    }
  }
  /** Copies body state out of the heap; false when anything is not a number or has left the world. */
  protected load(): boolean {
    const f = this.env.w.j.HEAPF32, { P, Q, V, W } = this;
    let sum = 0;
    for (let i = 0; i < N; i++) {
      const h = this.parts[i]!, a = h.at + B.pos, r = h.at + B.rot, l = h.mp + M.lin, g = h.mp + M.ang, i3 = i * 3, i4 = i * 4;
      for (let k = 0; k < 3; k++) {
        P[i3 + k] = f[a + k]!;
        V[i3 + k] = f[l + k]!;
        W[i3 + k] = f[g + k]!;
        sum += f[a + k]! + f[l + k]! + f[g + k]!;
      }
      for (let k = 0; k < 4; k++) {
        Q[i4 + k] = f[r + k]!;
        sum += f[r + k]!;
      }
    }
    return Number.isFinite(sum) && Math.abs(sum) < 1e6;
  }
  /** Writes velocities back. Only for bodies that are awake. */
  store(): void {
    const f = this.env.w.j.HEAPF32, { V, W } = this;
    for (let i = 0; i < N; i++) {
      const h = this.parts[i]!, l = h.mp + M.lin, g = h.mp + M.ang, i3 = i * 3;
      for (let k = 0; k < 3; k++) {
        f[l + k] = V[i3 + k]!;
        f[g + k] = W[i3 + k]!;
      }
    }
  }
  get awake(): boolean {
    return this.parts[PELVIS]!.active || this.parts[CHEST]!.active;
  }
  protected rouse(): void {
    for (const h of this.parts) if (!h.active) this.env.w.bodies.ActivateBody(h.id);
  }
  protected remember(): void {
    this.goodP.set(this.P);
    this.goodQ.set(this.Q);
  }
  /** Something went wrong in the solver: back to the last good frame, standing still. */
  protected recover(): void {
    this.resets++;
    this.P.set(this.goodP);
    this.Q.set(this.goodQ);
    this.V.fill(0);
    this.W.fill(0);
    this.unseat();
    this.place();
    this.store();
    for (const h of this.parts) h.add(true);
    this.addJoints();
    this.summarise();
  }

  /** Works out centre of mass, its velocity, and the tumble rate of the body taken as one rigid lump. */
  protected summarise(): void {
    const { P, V, W, mass, inertia, com, vel, spin } = this;
    let cx = 0, cy = 0, cz = 0, vx = 0, vy = 0, vz = 0;
    for (let i = 0; i < N; i++) {
      const m = mass[i]!, k = i * 3;
      cx += P[k]! * m; cy += P[k + 1]! * m; cz += P[k + 2]! * m;
      vx += V[k]! * m; vy += V[k + 1]! * m; vz += V[k + 2]! * m;
    }
    const im = 1 / this.totalMass;
    cx *= im; cy *= im; cz *= im; vx *= im; vy *= im; vz *= im;
    let xx = 0, yy = 0, zz = 0, xy = 0, xz = 0, yz = 0, lx = 0, ly = 0, lz = 0;
    for (let i = 0; i < N; i++) {
      const m = mass[i]!, k = i * 3, rx = P[k]! - cx, ry = P[k + 1]! - cy, rz = P[k + 2]! - cz;
      const ux = V[k]! - vx, uy = V[k + 1]! - vy, uz = V[k + 2]! - vz;
      const own = (inertia[k]! + inertia[k + 1]! + inertia[k + 2]!) / 3; // parts are small: treat them as balls
      xx += m * (ry * ry + rz * rz) + own; yy += m * (rx * rx + rz * rz) + own; zz += m * (rx * rx + ry * ry) + own;
      xy -= m * rx * ry; xz -= m * rx * rz; yz -= m * ry * rz;
      lx += m * (ry * uz - rz * uy) + own * W[k]!;
      ly += m * (rz * ux - rx * uz) + own * W[k + 1]!;
      lz += m * (rx * uy - ry * ux) + own * W[k + 2]!;
    }
    // spin = inertia tensor inverse x angular momentum
    const A = yy * zz - yz * yz, D = xz * yz - xy * zz, C = xy * yz - xz * yy, det = xx * A + xy * D + xz * C, id = Math.abs(det) > 1e-9 ? 1 / det : 0;
    spin[0] = (A * lx + D * ly + C * lz) * id;
    spin[1] = (D * lx + (xx * zz - xz * xz) * ly + (xy * xz - xx * yz) * lz) * id;
    spin[2] = (C * lx + (xy * xz - xx * yz) * ly + (xx * yy - xy * xy) * lz) * id;
    com[0] = cx; com[1] = cy; com[2] = cz;
    vel[0] = vx; vel[1] = vy; vel[2] = vz;
  }
  /** Adds a rigid rotation about the centre of mass. */
  protected addSpin(x: number, y: number, z: number): void {
    const { P, V, W, com } = this;
    for (let k = 0; k < N * 3; k += 3) {
      const rx = P[k]! - com[0]!, ry = P[k + 1]! - com[1]!, rz = P[k + 2]! - com[2]!;
      V[k] = V[k]! + y * rz - z * ry;
      V[k + 1] = V[k + 1]! + z * rx - x * rz;
      V[k + 2] = V[k + 2]! + x * ry - y * rx;
      W[k] = W[k]! + x;
      W[k + 1] = W[k + 1]! + y;
      W[k + 2] = W[k + 2]! + z;
    }
  }
  protected addVelocity(x: number, y: number, z: number): void {
    const { V } = this;
    for (let k = 0; k < N * 3; k += 3) {
      V[k] = V[k]! + x;
      V[k + 1] = V[k + 1]! + y;
      V[k + 2] = V[k + 2]! + z;
    }
  }
  /** Leaves the body moving and tumbling, as a whole, exactly as asked. */
  protected setMotion(vx: number, vy: number, vz: number, sx: number, sy: number, sz: number): void {
    this.summarise();
    this.addSpin(sx - this.spin[0]!, sy - this.spin[1]!, sz - this.spin[2]!);
    this.addVelocity(vx - this.vel[0]!, vy - this.vel[1]!, vz - this.vel[2]!);
    this.summarise();
  }

  /* ---------------------------------------------------------------- joints and self contact */
  /**
   * The solver lets joints open a little under brutal hits. Anything past `maxGap` is closed here, from the pelvis outwards,
   * by moving the outer part: a centimetre nobody sees, instead of an arm that stretches.
   */
  protected closeGaps(): void {
    const { P, parts } = this, f = this.env.w.j.HEAPF32, tol = T.maxGap;
    for (let i = 1; i < N; i++) {
      this.arms(i);
      const k = i * 3, n = PARTS[i]!.parent * 3;
      const ex = P[n]! + a3[0]! - P[k]! - b3[0]!, ey = P[n + 1]! + a3[1]! - P[k + 1]! - b3[1]!, ez = P[n + 2]! + a3[2]! - P[k + 2]! - b3[2]!;
      const e = len3(ex, ey, ez);
      if (e <= tol) continue;
      const g = 1 - tol / e, at = parts[i]!.at + B.pos;
      f[at] = P[k] = P[k]! + ex * g;
      f[at + 1] = P[k + 1] = P[k + 1]! + ey * g;
      f[at + 2] = P[k + 2] = P[k + 2]! + ez * g;
    }
  }
  /** Largest gap between the two halves of any joint, metres. */
  gap(): number {
    const { P } = this;
    let worst = 0;
    for (let i = 1; i < N; i++) {
      this.arms(i);
      const k = i * 3, n = PARTS[i]!.parent * 3;
      worst = Math.max(worst, len3(P[n]! + a3[0]! - P[k]! - b3[0]!, P[n + 1]! + a3[1]! - P[k + 1]! - b3[1]!, P[n + 2]! + a3[2]! - P[k + 2]! - b3[2]!));
    }
    return worst;
  }
  /** Contact listener: should this pair of its own parts ignore each other for now? */
  overlaps(a: number, b: number): boolean {
    if (!this.fresh && !(this.skip[a]! & (1 << b))) return false;
    this.seen[a] = this.seen[a]! | (1 << b);
    this.seen[b] = this.seen[b]! | (1 << a);
    return true;
  }
  /** Bookkeeping around each sub-step. */
  protected beginStep(): void {
    this.skip.set(this.seen);
    this.seen.fill(0);
  }
  protected endStep(h: number): void {
    this.age += h;
    this.fresh = false;
  }

  /* ---------------------------------------------------------------- pose for skinning */
  /** Turns bodies into the world transforms of all 22 bones. `limp` 0..1 lets the hands hang. */
  protected writePose(dt: number, limp: number): void {
    const { P, Q } = this, { p, q } = this.pose;
    for (let i = 0; i < N; i++) {
      const d = PARTS[i]!, b = d.bone, h = HEADS[b]!;
      qrot(a3, 0, Q, i * 4, h[0] - d.com[0], h[1] - d.com[1], h[2] - d.com[2]);
      for (let k = 0; k < 3; k++) p[b * 3 + k] = P[i * 3 + k]! + a3[k]!;
      for (let k = 0; k < 4; k++) q[b * 4 + k] = Q[i * 4 + k]!;
    }
    // Bones between two bodies bend halfway; their joints sit where that keeps the chain closed.
    this.hang(SPINE1, 0, PELVIS);
    qblend(q, SPINE1 * 4, Q, PELVIS * 4, Q, ABDOMEN * 4, 0.5);
    this.hang(NECK, CHEST_BONE, CHEST);
    qblend(q, NECK * 4, Q, CHEST * 4, Q, HEAD * 4, 0.5);
    for (let i = 0; i < RIDERS.length; i++) {
      const r = RIDERS[i]!;
      this.hang(r.bone, r.up, r.part);
      for (let k = 0; k < 4; k++) q[r.bone * 4 + k] = Q[r.part * 4 + k]!;
    }
    this.flopHands(dt, limp);
    const fade = T.offsetFade * 3;
    if (this.age >= fade) return;
    const k = 1 - smoothstep(0, fade, this.age);
    for (let b = 0; b < BONE_COUNT; b++) {
      qrot(a3, 0, q, b * 4, this.offP[b * 3]! * k, this.offP[b * 3 + 1]! * k, this.offP[b * 3 + 2]! * k);
      for (let c = 0; c < 3; c++) p[b * 3 + c] = p[b * 3 + c]! + a3[c]!;
      qset(qa, 0, 0, 0, 0, 1);
      qblend(qa, 0, qa, 0, this.offQ, b * 4, k);
      qmul(qb, 0, q, b * 4, qa, 0);
      for (let c = 0; c < 4; c++) q[b * 4 + c] = qb[c]!;
    }
  }
  /** Position of a bone that hangs off `up` and turns with `part`. */
  private hang(b: number, up: number, part: number): void {
    const { p } = this.pose, o = OFF[b]!;
    qrot(a3, 0, this.Q, part * 4, o[0], o[1], o[2]);
    for (let k = 0; k < 3; k++) p[b * 3 + k] = p[up * 3 + k]! + a3[k]!;
  }
  /** Hands have no bodies: they lag behind the forearm's swing and droop with gravity. */
  private flopHands(dt: number, limp: number): void {
    const { q } = this.pose, { Q, W, hand } = this, H = tuning.hands, droop = H.droop * (0.35 + 0.65 * limp), g = 1 / (1 + H.spring * dt);
    for (let s = 0; s < 2; s++) {
      const h = HANDS[s]!, k = s * 3, i = h.part;
      this.hang(h.bone, h.up, i);
      qrotInv(a3, 0, Q, i * 4, W[i * 3]!, W[i * 3 + 1]!, W[i * 3 + 2]!);
      qrotInv(b3, 0, Q, i * 4, 0, -1, 0);
      const x = (hand[k] = clampAbs((hand[k]! - a3[0]! * H.lag * 0.3 * dt) * g, 0.35));
      const y = (hand[k + 1] = clampAbs((hand[k + 1]! + (-a3[1]! * H.lag - h.side * b3[2]! * droop * H.spring) * dt) * g, 0.5));
      const z = (hand[k + 2] = clampAbs((hand[k + 2]! + (-a3[2]! * H.lag + h.side * (b3[1]! * droop - H.curl) * H.spring) * dt) * g, 1.15));
      const a = len3(x, y, z), sn = a > 1e-6 ? Math.sin(a / 2) / a : 0.5;
      qset(qa, 0, x * sn, y * sn, z * sn, Math.cos(a / 2));
      qmul(qb, 0, Q, i * 4, qa, 0);
      for (let c = 0; c < 4; c++) q[h.bone * 4 + c] = qb[c]!;
    }
  }
}

/** Collisions between a part and its parent are off, everything else on (bar belly and thighs: they overlap in any deep fold). */
export function selfFilter(w: World): Jolt.GroupFilterTable {
  const f = new w.j.GroupFilterTable(N);
  for (let i = 1; i < N; i++) f.DisableCollision(i, PARTS[i]!.parent);
  f.DisableCollision(ABDOMEN, partIndex('thigh_l'));
  f.DisableCollision(ABDOMEN, partIndex('thigh_r'));
  f.AddRef();
  return f;
}
