/**
 * The performer: what a body does when it is shot, thrown, blown up or dropped. The rules of the house:
 *  - a hit moves the *whole* body (push, lift, tumble), then flings the limbs into a new shape, then lets them lag;
 *  - a tumble is steered so that people land on their backs, fronts and shoulders instead of spiking on their heads;
 *  - in Slowburn they lie on the air at head height, arched, and every round rocks them; what is banked lets go at the end;
 *  - muscles are weak springs chasing the poses in acting.ts: strong in the air, slack after a blow, gone on the ground.
 */
import { Vector3 } from 'three';
import type { HitOptions, Ragdoll, Surface, WorldPose } from '../core/contracts';
import { createAct, jolt, panicking, perform, rollHabits, slump } from './acting';
import { ABDOMEN, CHEST, HEAD, JointedBody, N, PELVIS } from './body';
import type { Env } from './body';
import type { Jolt } from './jolt';
import { BONE_PART, PARTS, partIndex, tuning } from './skeleton';
import { len2, len3, qmul, qrot, qrotInv, qset, smoothstep } from './vec';

const T = tuning.body, HIT = tuning.hit, ACT = tuning.acting, STACK = tuning.stack, BLAST = tuning.blast, BOWL = tuning.bowl, WORLD = tuning.world;
const LIMB_ENDS = ['foot_l', 'foot_r', 'farm_l', 'farm_r'].map(partIndex);
const THIGH_L = partIndex('thigh_l'), THIGH_R = partIndex('thigh_r');
/** How much of a panic each part shows: arms most. */
const PANIC = PARTS.map((p) => (/^[uf]arm/.test(p.name) ? 1 : p.side ? 0.5 : 0));
/** Launch: the torso is yanked, the limbs follow. */
const TORSO = PARTS.map((_, i) => i === PELVIS || i === ABDOMEN || i === CHEST);
const YANK = PARTS.map((p, i) => (TORSO[i] ? 1 : p.depth <= 3 ? 0.35 : 0));

/** What the contact listener saw this step: the hardest knock. */
export interface Impact {
  speed: number;
  pos: Vector3;
  normal: Vector3;
  surface: Surface;
  bone: number;
}

// Scratch, never held across calls. `axis` is the horizontal axis a body is tumbling about: tumble() sets it, lean() and turn() use it.
const a3 = [0, 0, 0], b3 = [0, 0, 0], c3 = [0, 0, 0], axis = [1, 0, 0], qa = [0, 0, 0, 1], qb = [0, 0, 0, 1];
const lead = new Float64Array(N);
const usable = (v: Vector3): boolean => Number.isFinite(v.x + v.y + v.z);
const unit = (v: number): number => (v > 1 ? 1 : v < -1 ? -1 : v);
/** Seconds for a body `h` above the floor, rising at `v`, to come down on it. */
const dropTime = (h: number, v: number, g: number): number => (v + Math.sqrt(Math.max(0, v * v + 2 * g * Math.max(0, h - 0.22)))) / g;

export class RagdollImpl extends JointedBody implements Ragdoll {
  id = 0;
  readonly pelvis = new Vector3();
  readonly velocity = new Vector3();
  stacked = 0;
  hits = 0;
  airborne = false;
  airTime = 0;
  restTime = 0;
  tone = ACT.tone;
  /** In use (between spawnRagdoll and remove). */
  live = false;
  onRemove: ((r: RagdollImpl) => void) | null = null;

  // Written by the contact listener.
  touched = false;
  /** Seconds left flat against a wall, then seconds of sliding down it slowly. */
  private stuck = 0;
  private wallHold = 0;
  /** How fast the body was coming at the wall it is meeting, and which way that wall faces. */
  private coming = 0;
  private wallX = 0;
  private wallZ = 0;
  readonly impact: Impact = { speed: 0, pos: new Vector3(), normal: new Vector3(), surface: 'concrete', bone: 0 };
  lastImpact = -1;
  lastImpactSpeed = 0;

  readonly act = createAct();
  /** Motor strength last sent to the joints. */
  private strength = -1;
  /** 1 = just hit and loose, decays; 1 = given up on the ground. */
  private slack = 0;
  private limp = 0;
  private groundTime = 0;
  /** Ground under the body, looked up once per frame; and the same, counting furniture as ground. */
  private floorY = 0;
  private propY = 0;
  /** Seconds spent trying to tip a propped-up body over. */
  private tipping = 0;
  private propped = false;
  /** Torso angle to land at (radians from upright, about the axis it is tumbling around); NaN = no plan. */
  private landing = NaN;
  /** The plan is for a wall in the way, not for the floor. */
  private wallward = false;
  /** Hurled out of Slowburn: no more hanging about, even while time is still easing back. */
  private launched = false;
  private readonly bankDir = [0, 0, 0];
  private readonly bankAxis = [0, 0, 0];

  constructor(env: Env, heavy: boolean, group: number, filter: Jolt.GroupFilterTable) {
    super(env, heavy, group, filter);
    for (const r of this.recs) env.reg.recs[r]!.ragdoll = this;
  }

  /* ---------------------------------------------------------------- life cycle */
  enter(id: number, pose: WorldPose, vel: Vector3, o: { mass?: number; tone?: number }): void {
    this.id = id;
    for (const r of this.recs) (this.env.reg.recs[r]!.ref as { id: number }).id = id;
    this.live = true;
    this.tone = o.tone ?? ACT.tone;
    this.stacked = this.hits = this.airTime = this.restTime = this.groundTime = this.slack = this.limp = this.stuck = this.wallHold = this.coming = this.tipping = 0;
    this.airborne = this.propped = this.launched = false;
    this.strength = -1;
    this.landing = NaN;
    this.lastImpact = -1;
    this.lastImpactSpeed = this.impact.speed = 0;
    this.floorY = this.propY = pose.p[1]! - 0.9;
    this.bankDir.fill(0);
    this.bankAxis.fill(0);
    rollHabits(this.act, this.env.rng);
    this.weigh(o.mass ?? (this.heavy ? T.heavyMass : T.mass));
    this.seat(pose, vel.x, vel.y, vel.z);
    this.publish();
  }
  leave(): void {
    this.unseat();
    this.live = false;
  }
  destroy(): void {
    this.live = false;
    this.free();
  }
  remove(): void {
    if (this.live) this.onRemove?.(this);
  }
  /** Wakes the bodies and reads them; false when there is nothing sensible to work with. */
  private ready(): boolean {
    if (!this.live) return false;
    this.rouse();
    this.restTime = this.stuck = 0; // whatever happens to it next, no wall is holding it any more
    if (!this.load()) return false;
    this.summarise();
    return true;
  }
  /** How much of a slow-motion float applies to this body right now. */
  private get burn(): number {
    return this.launched ? 0 : this.env.burn;
  }

  /* ---------------------------------------------------------------- being shot */
  hit(boneId: number, point: Vector3, dir: Vector3, o: HitOptions): void {
    const len = dir.length();
    if (!usable(point) || !(len > 1e-6) || !Number.isFinite(len + o.push + o.lift + o.spin + o.stack) || !this.ready()) return;
    const dx = dir.x / len, dy = dir.y / len, dz = dir.z / len, part = BONE_PART[boneId] ?? CHEST;
    this.hits++;
    if (o.stack > 0) {
      this.stacked += o.stack;
      this.launched = false;
      this.bankDir[0] = this.bankDir[0]! + dx * o.stack;
      this.bankDir[1] = this.bankDir[1]! + dy * o.stack;
      this.bankDir[2] = this.bankDir[2]! + dz * o.stack;
    }
    const { P, V, W, vel, com, spin, burn } = this, { rng } = this.env;

    // Whole-body push. The last few m/s towards the limit come at a discount, so a burst cannot make a comet of anyone.
    const along = Math.max(0, vel[0]! * dx + vel[1]! * dy + vel[2]! * dz), cap = HIT.maxSpeed + (HIT.maxSpeedBurn - HIT.maxSpeed) * burn;
    const push = o.push * Math.min(1, Math.max(0, 1 - along / cap) * HIT.softness), up = this.liftFor(o, vel[1]! + push * dy);
    const v0 = vel[0]! + dx * push, v1 = vel[1]! + dy * push + up, v2 = vel[2]! + dz * push;

    // The struck part leads and the rest is dragged along behind it: that lag is what reads as force.
    const mean = this.weighLead(part, point), force = Math.max(o.push, HIT.minWhip * Math.min(1, o.push * 4)), whip = HIT.whip * (1 - burn) * force;
    const s0 = spin[0]!, s1 = spin[1]!, s2 = spin[2]!;
    for (let i = 0; i < N; i++) {
      const k = i * 3, m = push + whip * (lead[i]! - mean);
      V[k] = V[k]! + dx * m;
      V[k + 1] = V[k + 1]! + dy * m + up;
      V[k + 2] = V[k + 2]! + dz * m;
    }
    // It also spins about the point of impact.
    const k = part * 3, px = point.x - P[k]!, py = point.y - P[k + 1]!, pz = point.z - P[k + 2]!;
    const sx = py * dz - pz * dy, sy = pz * dx - px * dz, sz = px * dy - py * dx, sl = len3(sx, sy, sz);
    if (sl > 1e-5) {
      const rate = Math.min(HIT.maxPartSpin, sl * whip * HIT.partSpin) / sl;
      W[k] = W[k]! + sx * rate;
      W[k + 1] = W[k + 1]! + sy * rate;
      W[k + 2] = W[k + 2]! + sz * rate;
    }
    // What the lag does to the tumble counts at normal speed. In Slowburn it is a shock running through the joints (see fling).
    this.summarise();
    const own = 1 - burn;

    // Tumble about the axis the blow would really turn the body around, with a little of its own mind.
    const rx = point.x - com[0]!, ry = point.y - com[1]!, rz = point.z - com[2]!, flat = len2(dx, dz) || 1;
    let tx = ry * dz - rz * dy, ty = rz * dx - rx * dz, tz = rx * dy - ry * dx;
    const lever = len3(tx, ty, tz), back = Math.max(0, 1 - lever / 0.22) * 0.12; // dead on the middle still topples it over
    tx += (dz / flat) * back + rng.range(-0.05, 0.05);
    ty += rng.range(-0.07, 0.07);
    tz += (-dx / flat) * back + rng.range(-0.05, 0.05);
    const tl = len3(tx, ty, tz) || 1, have = Math.max(0, s0 * tx + s1 * ty + s2 * tz) / tl;
    const turn = (o.spin * HIT.spin * Math.min(1.1, 0.45 + lever * 1.7) * Math.max(0, 1 - have / T.maxTumble) * (1 - 0.35 * burn)) / tl;
    this.bankAxis[0] = this.bankAxis[0]! + tx / tl;
    this.bankAxis[1] = this.bankAxis[1]! + (ty / tl) * 0.6;
    this.bankAxis[2] = this.bankAxis[2]! + tz / tl;
    const w0 = s0 + (spin[0]! - s0) * own + tx * turn, w1 = s1 + (spin[1]! - s1) * own + ty * turn, w2 = s2 + (spin[2]! - s2) * own + tz * turn;

    const power = Math.min(1, (o.push + o.stack) / 3);
    this.react(dx, dy, dz, ry, part, power);
    if (this.hits > 1) jolt(this.act, rng, power);
    const shock = (HIT.shock + (HIT.shockBurn - HIT.shock) * burn) * Math.min(HIT.maxShock, force);
    for (let i = 0; i < N; i++) lead[i] = (lead[i]! - mean) * shock;
    vel[0] = v0; vel[1] = v1; vel[2] = v2; // the pose streams along where it is about to go
    this.fling((HIT.snapMix + (HIT.snapMixBurn - HIT.snapMix) * burn) * (0.4 + 0.6 * power), HIT.snapRate + (HIT.snapRateBurn - HIT.snapRate) * burn, dx, dy, dz);
    this.setMotion(v0, v1, v2, w0, w1, w2);
    this.choreograph(burn);
    this.store();
  }

  /** Upward m/s a hit really gives. A falling body first loses its fall, then goes up; the higher it already is, the less it gets. */
  private liftFor(o: HitOptions, vy: number): number {
    const { burn } = this, high = this.com[1]! - this.floorY, fall = this.airborne ? Math.max(0, -this.vel[1]!) * HIT.catch : 0;
    const a = HIT.maxRise + (HIT.minRise - HIT.maxRise) * smoothstep(HIT.high[0]!, HIT.high[1]!, high);
    const b = HIT.maxRiseBurn + (HIT.minRiseBurn - HIT.maxRiseBurn) * smoothstep(HIT.hover[0]!, HIT.hover[1]!, high);
    const rise = Math.max(a + (b - a) * burn, o.lift * (1 - 0.5 * burn)); // one big blow keeps its lift: the cap is there for bursts
    const up = Math.min(o.lift, Math.max(HIT.minPop, rise - Math.max(0, vy))) + fall;
    // Somebody on their feet is knocked off them: the shoes must leave the floor or it is just a fall.
    return this.hits === 1 && !this.airborne && this.age < 0.2 ? up + HIT.knockOff * Math.min(1, o.push / 2.5) : up;
  }
  /** Fills `lead`: 1 near the point of impact, 0 far from it, extra for the part itself. Returns the average by mass. */
  private weighLead(part: number, at: Vector3): number {
    const { P, mass } = this, r2 = HIT.reach * HIT.reach;
    let mean = 0;
    for (let i = 0; i < N; i++) {
      const k = i * 3, near = Math.exp(-((P[k]! - at.x) ** 2 + (P[k + 1]! - at.y) ** 2 + (P[k + 2]! - at.z) ** 2) / r2);
      lead[i] = i === part ? Math.max(near, 0.85) + HIT.struckExtra : near;
      mean += lead[i]! * mass[i]!;
    }
    return mean / this.totalMass;
  }

  /** How the performer sells it: where the blow landed decides between an arched back and a fold. */
  private react(dx: number, dy: number, dz: number, height: number, part: number, power: number): void {
    const { Q, act } = this, { rng, burn } = this.env;
    qrot(b3, 0, Q, ABDOMEN * 4, 0, 1, 0);
    const above = height * Math.sign(b3[1]! || 1); // how far up the body's own spine it landed, roughly
    qrotInv(a3, 0, Q, CHEST * 4, dx, dy, dz); // the blow in the chest's own frame: -z = from the front
    const front = -a3[2]!, sideways = a3[0]!;
    let arch: number;
    if (front > -0.2) arch = part === CHEST || part === HEAD || above > 0.12 ? 1 : part === ABDOMEN || part === PELVIS ? -1 : unit(above * 5);
    else arch = part === HEAD ? -0.6 : 0.9; // from behind, the chest is driven forwards
    arch *= 0.55 + 0.45 * Math.abs(front);
    const k = 0.45 + 0.5 * power;
    act.arch += (arch - act.arch) * k;
    act.side += (unit(-sideways * 1.2) - act.side) * k;
    act.twist += (rng.range(-0.5, 0.5) + sideways * 0.8 - act.twist) * k;
    this.slack = Math.max(this.slack, (0.35 + 0.65 * power) * (1 - 0.6 * burn));
    this.limp *= 1 - 0.8 * power;
  }

  /**
   * Throws every limb towards the pose the performer now wants, all at once: velocities only, worked out from the pelvis
   * outwards so that no joint is torn. `rate` is how fast (error per second), `mix` how much of the old motion it replaces.
   * With a direction, `lead` (m/s along it, per part) is added as a shock: struck parts jump ahead, the others lag behind.
   */
  private fling(mix: number, rate: number, dx = 0, dy = 0, dz = 0): void {
    const { act, Q, V, W, vel } = this, keep = 1 - mix, shock = dx !== 0 || dy !== 0 || dz !== 0;
    perform(act, Q, vel[0]!, vel[1]!, vel[2]!, 0, Math.max(this.airTime, 0.3), 1);
    for (let i = 1; i < N; i++) {
      const pi = PARTS[i]!.parent, k = i * 3, n = pi * 3;
      // Turn still missing to the target, as a world rotation vector.
      qmul(qa, 0, Q, pi * 4, act.target, i * 4);
      qset(qb, 0, -Q[i * 4]!, -Q[i * 4 + 1]!, -Q[i * 4 + 2]!, Q[i * 4 + 3]!);
      qmul(qa, 0, qa, 0, qb, 0);
      const sg = qa[3]! < 0 ? -1 : 1, sn = len3(qa[0]!, qa[1]!, qa[2]!), angle = 2 * Math.atan2(sn, qa[3]! * sg), g = sn > 1e-5 ? (sg * Math.min(angle, 1.7) * rate) / sn : 0;
      for (let c = 0; c < 3; c++) W[k + c] = W[k + c]! * keep + (W[n + c]! + qa[c]! * g) * mix;
      this.arms(i, a3, b3);
      if (shock) {
        // -b3 runs from the joint to the part's middle: turn about the joint so that the middle moves at `lead` along the blow.
        const f = -lead[i]! / Math.max(0.01, b3[0]! * b3[0]! + b3[1]! * b3[1]! + b3[2]! * b3[2]!);
        const wx = (b3[1]! * dz - b3[2]! * dy) * f, wy = (b3[2]! * dx - b3[0]! * dz) * f, wz = (b3[0]! * dy - b3[1]! * dx) * f, q = Math.min(1, HIT.maxPartSpin / (len3(wx, wy, wz) || 1));
        W[k] = W[k]! + wx * q;
        W[k + 1] = W[k + 1]! + wy * q;
        W[k + 2] = W[k + 2]! + wz * q;
      }
      // Speed of the joint as carried by the parent, less what this part's own turning adds.
      const jx = V[n]! + W[n + 1]! * a3[2]! - W[n + 2]! * a3[1]! - (W[k + 1]! * b3[2]! - W[k + 2]! * b3[1]!);
      const jy = V[n + 1]! + W[n + 2]! * a3[0]! - W[n]! * a3[2]! - (W[k + 2]! * b3[0]! - W[k]! * b3[2]!);
      const jz = V[n + 2]! + W[n]! * a3[1]! - W[n + 1]! * a3[0]! - (W[k]! * b3[1]! - W[k + 1]! * b3[0]!);
      V[k] = V[k]! * keep + jx * mix;
      V[k + 1] = V[k + 1]! * keep + jy * mix;
      V[k + 2] = V[k + 2]! * keep + jz * mix;
    }
  }

  /* ---------------------------------------------------------------- how the tumble ends */
  /**
   * A free body turning at some random rate spikes on its head as often as not; a stunt performer lands on the back, the front
   * or a shoulder. So: predict the time of landing, find the nearest attitude with the torso lying down, and nudge the turn
   * rate to arrive there. From then on attitude() keeps it roughly on course. With a wall in the way it is the wall that gets
   * the torso: upright if that is anywhere near, else upside down, but never head first like a dart.
   */
  private choreograph(burn: number): void {
    this.landing = NaN;
    if (burn > 0.6) return; // still being shot at: decided when time comes back
    this.summarise();
    const t = this.timeToLand(burn), rate = this.tumble();
    const wall = this.timeToWall(t);
    this.wallward = wall < Infinity;
    if (this.wallward) {
      // Shoulders first, legs still on their way.
      const now = this.lean(), tilt = HIT.wallTilt * this.env.rng.range(0.6, 1.4), end = now + Math.max(rate, 1) * wall - tilt, round = 2 * Math.PI;
      const up = round * Math.round(end / round), over = round * (Math.floor(end / round) + 0.5);
      this.landing = tilt + (Math.abs(end - up) < Math.abs(end - over) + HIT.wallUpright ? up : over);
      this.turn((this.landing - now) / Math.max(wall, 0.05), rate, 1);
      return;
    }
    if (!(t > 0.12)) return;
    // Shoulders first, legs still in the air: a little past flat.
    const now = this.lean(), end = now + Math.max(rate, 1) * t, flat = Math.PI / 2 + HIT.landPast;
    let goal = flat + Math.PI * Math.max(0, Math.round((end - flat) / Math.PI)) + this.env.rng.range(-0.22, 0.22);
    if (goal - now < 0.35) goal += Math.PI;
    this.landing = goal;
    // Fast at first, slowing as the limbs trail out: the snap at the start is what sells the blow.
    const want = ((goal - now) / t) * HIT.snap;
    if (want > rate) this.turn(want, rate, 1);
  }
  /** Keeps the tumble on course: towards the planned landing at normal speed, lying on the air in Slowburn. */
  private attitude(dt: number): void {
    const { burn } = this, rate = this.tumble();
    if (burn > 0.5) {
      // Float on the back (or front) with the chest up, rocked by every hit, rather than hanging upside down.
      if (rate < 0.05) return;
      const now = this.lean(), flat = Math.PI / 2;
      const off = now < -2.2 ? -Math.PI - 0.6 - now /* nearly round already: carry on over */ : (now >= 0 ? flat + HIT.floatPast : -flat) - now;
      const want = Math.max(-HIT.floatRate, Math.min(HIT.floatRate, off * HIT.floatPull)), d = (want - rate) * (1 - Math.exp(-HIT.floatGain * dt)) * burn;
      this.addSpin(axis[0]! * d, 0, axis[2]! * d);
      this.store();
    } else if (!Number.isNaN(this.landing) && burn < 0.3) {
      const fall = this.timeToLand(burn), t = this.wallward ? this.timeToWall(fall) : fall;
      if (t === Infinity) this.choreograph(burn); // it is going to miss that wall after all
      if (t === Infinity || t < (this.wallward ? 0.03 : 0.1) || rate < 0.5) return;
      const round = Math.PI * 2, left = this.landing - this.lean();
      this.turn((left - round * Math.round((left - rate * t) / round)) / t, rate, 1 - Math.exp(-HIT.assist * dt));
      this.store();
    }
  }
  /** Seconds until the body comes down, from where it is and how it is moving. */
  private timeToLand(burn: number): number {
    const { com, vel, env } = this, g = WORLD.gravity * WORLD.gravityScale * (1 - (1 - WORLD.gravityBurn) * burn);
    const first = Math.min(1.2, dropTime(com[1]! - env.floorBelow(com[0]!, com[1]!, com[2]!), vel[1]!, g));
    return dropTime(com[1]! - env.floorBelow(com[0]! + vel[0]! * first, com[1]! + 0.4, com[2]! + vel[2]! * first), vel[1]!, g);
  }
  /** Seconds until the body meets a wall or a column on its way, or Infinity if it comes down within `fall` first. */
  private timeToWall(fall: number): number {
    const { com, vel, env } = this, v = len2(vel[0]!, vel[2]!);
    if (v < HIT.wallSpeed) return Infinity;
    return Math.max(0, env.wallAhead(com[0]!, com[1]!, com[2]!, vel[0]! / v, vel[2]! / v, v * fall) - 0.2) / v;
  }
  /** Turn rate about the horizontal axis the body is tumbling around; leaves that axis in `axis`. */
  private tumble(): number {
    const { spin } = this, r = len2(spin[0]!, spin[2]!);
    axis[0] = r > 1e-4 ? spin[0]! / r : 1;
    axis[2] = r > 1e-4 ? spin[2]! / r : 0;
    return r;
  }
  /** Angle of the torso from upright about `axis`. */
  private lean(): number {
    qrot(a3, 0, this.Q, PELVIS * 4, 0, 1, 0);
    qrot(b3, 0, this.Q, CHEST * 4, 0, 1, 0);
    return Math.atan2((a3[2]! + b3[2]!) * axis[0]! - (a3[0]! + b3[0]!) * axis[2]!, a3[1]! + b3[1]!); // axis x up = (-axis.z, 0, axis.x)
  }
  /** Moves the turn rate about `axis` towards `want`, within what still looks natural. */
  private turn(want: number, rate: number, gain: number): void {
    const base = Math.max(rate, HIT.minTumble), least = this.wallward ? HIT.wallLeast : HIT.assistLeast, d = (Math.min(T.maxTumble, Math.max(base * least, Math.min(base * HIT.assistMost, want))) - rate) * gain;
    this.addSpin(axis[0]! * d, 0, axis[2]! * d);
  }

  /* ---------------------------------------------------------------- being thrown */
  /**
   * Slowburn ends: everything banked lets go. The torso is yanked away and the limbs are left behind for a moment.
   * Returns the launch speed (0 when nothing was banked) and leaves the direction in `out`.
   */
  release(out: Vector3): number {
    if (this.stacked <= 0 || !this.ready()) {
      this.stacked = 0;
      return 0;
    }
    const { V, W, vel, spin, bankDir, bankAxis } = this, { rng } = this.env;
    // Along the average shot, but always off the ground and never straight up or down.
    const flat = len2(bankDir[0]!, bankDir[2]!) || 1e-4, elev = Math.min(STACK.maxElevation, Math.max(STACK.minElevation, Math.atan2(bankDir[1]!, flat) + STACK.lift));
    const x = (bankDir[0]! / flat) * Math.cos(elev), y = Math.sin(elev), z = (bankDir[2]! / flat) * Math.cos(elev);
    const already = Math.max(0, vel[0]! * x + vel[1]! * y + vel[2]! * z), speed = Math.min(STACK.maxSpeed, STACK.base + this.stacked * STACK.gain + already * STACK.keep);
    let mean = 0;
    for (let i = 0; i < N; i++) mean += (YANK[i]! * this.mass[i]!) / this.totalMass;
    for (let i = 0; i < N; i++) {
      const k = i * 3, m = speed * (1 + STACK.yank * (YANK[i]! - mean));
      V[k] = (V[k]! - vel[0]!) * STACK.keepOwn + x * m;
      V[k + 1] = (V[k + 1]! - vel[1]!) * STACK.keepOwn + y * m;
      V[k + 2] = (V[k + 2]! - vel[2]!) * STACK.keepOwn + z * m;
      for (let c = 0; c < 3; c++) W[k + c] = W[k + c]! * 0.8;
    }
    const ax = bankAxis[0]! + rng.range(-0.4, 0.4), ay = bankAxis[1]! + rng.range(-0.5, 0.5), az = bankAxis[2]! + rng.range(-0.4, 0.4), al = len3(ax, ay, az) || 1;
    const turn = Math.max(0, speed * STACK.spin - Math.max(0, (spin[0]! * ax + spin[1]! * ay + spin[2]! * az) / al)) / al;
    this.addSpin(ax * turn, ay * turn, az * turn);
    this.summarise();
    this.slack = 1;
    this.limp = this.stacked = 0;
    this.launched = true;
    const s0 = spin[0]!, s1 = spin[1]!, s2 = spin[2]!;
    this.fling(STACK.fling, HIT.snapRate);
    this.setMotion(x * speed, y * speed, z * speed, s0, s1, s2);
    this.choreograph(0);
    this.store();
    bankDir.fill(0);
    bankAxis.fill(0);
    out.set(x, y, z);
    return speed;
  }

  /** Explosion at (px, py, pz): the whole body is thrown away from it, nearer parts harder. `power` 0..1 is how much of it arrives. */
  blast(px: number, py: number, pz: number, power: number, push: number, lift: number): void {
    if (!this.ready()) return;
    const { P, V, com, vel, spin, mass } = this, { rng } = this.env;
    let dx = com[0]! - px, dy = com[1]! - py, dz = com[2]! - pz;
    const d = len3(dx, dy, dz);
    if (d < 0.05) {
      dx = rng.range(-1, 1); dy = 0.3; dz = rng.range(-1, 1);
    }
    // Nobody leaves along a ruler: swing the direction a little per body.
    const yaw = rng.range(-BLAST.scatter, BLAST.scatter), c = Math.cos(yaw), s = Math.sin(yaw), n = len3(dx, dy, dz) || 1;
    let hx = (dx * c + dz * s) / n, hy = Math.max(dy / n, 0) * 0.6 + BLAST.upBias, hz = (dz * c - dx * s) / n;
    const hl = len3(hx, hy, hz), v = push * power * rng.range(BLAST.vary[0]!, BLAST.vary[1]!), rise = lift * power * rng.range(BLAST.vary[0]!, BLAST.vary[1]!);
    hx /= hl; hy /= hl; hz /= hl;
    let mean = 0;
    for (let i = 0; i < N; i++) {
      const k = i * 3, e2 = (P[k]! - px) ** 2 + (P[k + 1]! - py) ** 2 + (P[k + 2]! - pz) ** 2;
      lead[i] = Math.exp(-e2 / (0.35 + d * d));
      mean += (lead[i]! * mass[i]!) / this.totalMass;
    }
    const going = Math.max(0, vel[1]!) + hy * v, up = Math.min(rise, Math.max(0, BLAST.maxRise - going));
    for (let i = 0; i < N; i++) {
      const k = i * 3, m = v * (1 + BLAST.yank * (lead[i]! - mean));
      V[k] = V[k]! + hx * m;
      V[k + 1] = V[k + 1]! + hy * m + up;
      V[k + 2] = V[k + 2]! + hz * m;
    }
    // Toppled away from the blast, plus something of its own.
    const roll = BLAST.spin * (0.4 + 0.6 * power) * rng.range(0.7, 1.25) * (rng.next() < 0.75 ? 1 : -1);
    this.addSpin(hz * roll + rng.range(-2, 2) * power, rng.range(-3.5, 3.5) * power, -hx * roll + rng.range(-2, 2) * power);
    this.react(hx, hy, hz, rng.range(-0.3, 0.6), rng.next() < 0.6 ? CHEST : PELVIS, 1);
    jolt(this.act, rng, 1);
    this.summarise();
    const v0 = vel[0]!, v1 = vel[1]!, v2 = vel[2]!, s0 = spin[0]!, s1 = spin[1]!, s2 = spin[2]!;
    this.fling(BLAST.fling, BLAST.flingRate);
    this.setMotion(v0, v1, v2, s0, s1, s2);
    this.choreograph(this.burn);
    this.store();
  }

  /** Somebody was just bowled over by this body: it loses pace and they part company instead of flying off as one bundle. */
  bowl(other: RagdollImpl): void {
    if (!this.ready() || !other.ready()) return;
    const { rng } = this.env, v = this.vel, speed = len2(v[0]!, v[2]!) || 1;
    // Sideways across the line of flight, to whichever side they already are.
    const px = -v[2]! / speed, pz = v[0]! / speed, side = (other.com[0]! - this.com[0]!) * px + (other.com[2]! - this.com[2]!) * pz, sg = Math.abs(side) > 0.04 ? Math.sign(side) : rng.sign();
    const k = sg * BOWL.side * Math.min(1.4, speed / 8) * rng.range(0.7, 1.25);
    other.addVelocity(px * k, BOWL.lift * rng.range(0.6, 1.3), pz * k);
    other.addSpin(rng.range(-3, 3), sg * rng.range(1.5, 4.5), rng.range(-3, 3));
    this.addVelocity(-v[0]! * BOWL.brake - px * k * 0.5, BOWL.lift * 0.3, -v[2]! * BOWL.brake - pz * k * 0.5);
    this.addSpin(rng.range(-2.5, 2.5), -sg * rng.range(1, 3), rng.range(-2.5, 2.5));
    this.store();
    other.store();
    this.summarise();
    other.summarise();
  }
  /** Takes `loss` of the body's speed along a unit normal (it went through glass) and adds a nudge of tumble. */
  brake(nx: number, ny: number, nz: number, loss: number, tumble: number): void {
    if (!this.live || !this.load()) return;
    this.summarise();
    const { vel } = this, { rng } = this.env, v = (vel[0]! * nx + vel[1]! * ny + vel[2]! * nz) * loss;
    this.addVelocity(-nx * v, -ny * v, -nz * v);
    this.addSpin(rng.range(-tumble, tumble), rng.range(-tumble, tumble) * 0.5, rng.range(-tumble, tumble));
    this.store();
  }

  /* ---------------------------------------------------------------- stepping */
  /** Once per frame: which pose to chase, and how hard. */
  steer(dt: number): void {
    const { act, vel, com, env, burn } = this, fade = Math.exp(-dt / ACT.archHold);
    act.time += dt;
    act.arch *= fade;
    act.side *= fade;
    act.twist *= fade;
    this.slack = Math.max(0, this.slack - (dt / ACT.slackTime) * (1 + (ACT.burnPace - 1) * burn));
    this.narrowLimits(dt);
    this.floorY = env.floorBelow(com[0]!, com[1]!, com[2]!);
    this.propY = this.airborne ? this.floorY : env.floorBelow(com[0]!, com[1]!, com[2]!, true);
    if (this.airborne && this.stuck <= 0) this.attitude(dt);
    // Tone: strong in the air, gone for a moment after every blow, draining away on the ground. What is left there is just
    // enough to open out a body that came down folded.
    const live = this.tone * ACT.toneGain * (1 - smoothstep(0, 1, this.limp)) * (1 - ACT.slackDepth * smoothstep(0, 1, this.slack));
    const down = this.limp * (ACT.slump + ACT.unfold * this.folded()) * (1 - smoothstep(ACT.slumpTime * 0.6, ACT.slumpTime, this.groundTime));
    const s = Math.max(live, down), panic = this.airborne ? panicking(vel[1]!, this.airTime) : 0;
    if (s < 0.025) {
      this.drive(0, 1, 1, 0);
      return;
    }
    act.time += dt * panic * 0.25; // faster and faster
    if (live >= down) perform(act, this.Q, vel[0]!, vel[1]!, vel[2]!, len3(this.spin[0]!, this.spin[1]!, this.spin[2]!), this.airTime, this.airborne ? this.timeToLand(burn) : 0);
    else slump(act);
    this.drive(s, 1 + (ACT.burnPower - 1) * burn, 1 + (ACT.burnPace * 0.6 - 1) * burn, panic);
    const { w } = env, t = act.target;
    for (let i = 1; i < N; i++) {
      w.q.Set(t[i * 4]!, t[i * 4 + 1]!, t[i * 4 + 2]!, t[i * 4 + 3]!);
      this.joints[i]!.SetTargetOrientationBS(w.q);
    }
  }
  /** 0 = laid out or merely bent, 1 = chest on the knees. Nobody should come to rest shut like a penknife. */
  private folded(): number {
    const { Q } = this;
    qrot(a3, 0, Q, CHEST * 4, 0, 1, 0);
    qrot(b3, 0, Q, THIGH_L * 4, 0, -0.5, 0);
    qrot(c3, 0, Q, THIGH_R * 4, 0, -0.5, 0);
    return smoothstep(-0.45, 0.25, a3[0]! * (b3[0]! + c3[0]!) + a3[1]! * (b3[1]! + c3[1]!) + a3[2]! * (b3[2]! + c3[2]!));
  }
  /** Motor strength: `s` 0..1 and beyond, times `power` and `pace` (springiness); `panic` gives the limbs the strength of fear. */
  private drive(s: number, power: number, pace: number, panic: number): void {
    const on = s > 0, was = this.strength > 0, level = on ? s * power + panic : 0;
    if (on === was && Math.abs(level - this.strength) < 0.015) return;
    this.strength = level;
    const { j } = this.env.w, k = this.totalMass / T.mass, state = on ? j.EMotorState_Position : j.EMotorState_Off;
    for (let i = 1; i < N; i++) {
      if (on !== was) {
        this.joints[i]!.SetSwingMotorState(state);
        this.joints[i]!.SetTwistMotorState(state);
      }
      if (!on) continue;
      const jd = PARTS[i]!.joint!, wild = panic * PANIC[i]!;
      const max = jd.torque * k * s * power * (1 + ACT.panicPower * wild), hz = jd.hz * (ACT.hzFloor + (1 - ACT.hzFloor) * s) * pace * (1 + ACT.panicPace * wild);
      for (let m = i * 2; m < i * 2 + 2; m++) {
        const motor = this.motors[m]!;
        motor.mMinTorqueLimit = -max;
        motor.mMaxTorqueLimit = max;
        motor.mSpringSettings.mFrequency = hz;
      }
    }
  }

  /**
   * Told by the contact listener: a part met something upright and solid at `speed`; (nx, nz) points away from it. A hard
   * enough slam sticks. Only the torso can: a head or a foot arriving first takes some of the sting out of it, so what
   * counts is how fast the whole body was coming.
   */
  slam(part: number, speed: number, nx: number, nz: number): void {
    this.coming = Math.max(this.coming, -(this.vel[0]! * nx + this.vel[2]! * nz));
    if (this.wallward) this.landing = NaN; // met: the rest is up to gravity
    if (!TORSO[part] || this.stuck > 0) return;
    const v = Math.max(speed, this.coming);
    if (v < HIT.clingSpeed) return;
    this.wallHold = HIT.clingTime;
    if (v < HIT.stickSpeed) return;
    this.stuck = HIT.stickTime[0]! + (HIT.stickTime[1]! - HIT.stickTime[0]!) * smoothstep(HIT.stickSpeed, HIT.stickHard, v);
    this.wallHold = HIT.clingTime * 0.4; // it has had its moment: let it slide
    this.coming = 0;
    this.wallX = nx;
    this.wallZ = nz;
  }
  /** Flat against the wall for a heartbeat: the torso is caught and held there, the limbs are still arriving. */
  private stick(h: number, gravity: number): void {
    const { V, W } = this, torso = Math.exp(-HIT.stickDrag * h), limb = Math.exp(-HIT.stickDrag * HIT.stickLimbs * h);
    this.stuck -= h;
    this.groundTime = 0;
    for (let i = 0; i < N; i++) {
      const k = i * 3, a = TORSO[i] ? torso : limb, press = TORSO[i] ? HIT.stickPress * h : 0;
      V[k] = V[k]! * a - this.wallX * press;
      V[k + 1] = V[k + 1]! * a + gravity * h;
      V[k + 2] = V[k + 2]! * a - this.wallZ * press;
      for (let c = 0; c < 3; c++) W[k + c] = W[k + c]! * a;
    }
  }

  /** Before each sub-step: hang time, walls, tumble limit and settling, straight onto the velocities. */
  before(h: number, gravity: number): void {
    const { vel, spin, V, W, burn } = this;
    let rise = 0, dirty = false;
    this.coming *= Math.exp(-HIT.stickMemory * h);
    if (this.stuck > 0) {
      this.stick(h, gravity);
      this.store();
      this.touched = false;
      this.beginStep();
      return;
    }
    if (this.airborne && burn > 0) {
      rise += gravity * h * (1 - WORLD.gravityBurn) * burn;
      const drag = vel[1]! < 0 ? HIT.hangDrag : HIT.ceilingDrag * smoothstep(HIT.hover[0]!, HIT.hover[1]!, this.com[1]! - this.floorY);
      rise -= vel[1]! * (1 - Math.exp(-drag * burn * h));
    }
    if (this.wallHold > 0) {
      // Sliding down a wall, slowly to begin with.
      this.wallHold -= h;
      rise += gravity * h * 0.75 - vel[1]! * Math.min(1, 6 * h);
    }
    if (rise !== 0) {
      this.addVelocity(0, rise, 0);
      dirty = true;
    }
    const rate = len3(spin[0]!, spin[1]!, spin[2]!);
    if (rate > T.maxTumble) {
      const k = -((rate - T.maxTumble) / rate) * (1 - Math.exp(-14 * h));
      this.addSpin(spin[0]! * k, spin[1]! * k, spin[2]! * k);
      dirty = true;
    }
    if (!this.airborne && this.groundTime > T.settleDelay) {
      if (this.tip(h)) dirty = true;
      else {
        this.tipping = 0;
        let most = 0; // squared speed of the liveliest part: a leg still coming down must not be slowed
        for (let k = 0; k < N * 3; k += 3) most = Math.max(most, V[k]! ** 2 + V[k + 1]! ** 2 + V[k + 2]! ** 2);
        if (most < T.restSpeed * T.restSpeed) {
          const a = Math.exp(-T.restDrag * h), b = Math.exp(-T.restAngularDrag * h);
          for (let k = 0; k < N * 3; k++) {
            V[k] = V[k]! * a;
            W[k] = W[k]! * b;
          }
          dirty = true;
        }
      }
    }
    if (dirty) this.store();
    this.touched = false;
    this.beginStep();
  }

  /**
   * Nobody comes to rest sitting up, on their knees, or with a shin standing in the air: whatever is propped up gets tipped
   * over, gently at first, then with conviction. Returns whether anything needed it.
   */
  private tip(h: number): boolean {
    const { P, V, Q, vel, com, propY } = this;
    this.propped = false;
    if (Math.abs(vel[0]!) + Math.abs(vel[1]!) + Math.abs(vel[2]!) > 1.2 || this.groundTime > T.toppleTime) return false;
    const chest = P[CHEST * 3 + 1]! - propY, hips = P[PELVIS * 3 + 1]! - propY, a = Math.min(T.toppleMost, 1 + this.tipping * T.toppleGrow) * h;
    if (Math.max(chest, hips) > T.proppedUp) {
      // Roll the whole body about its own length, towards whichever side it already favours.
      let x = P[CHEST * 3]! - P[PELVIS * 3]!, z = P[CHEST * 3 + 2]! - P[PELVIS * 3 + 2]!;
      if (len2(x, z) < 0.12) {
        qrot(a3, 0, Q, PELVIS * 4, 0, 0, 1);
        x = a3[0]!;
        z = a3[2]!;
      }
      qrot(a3, 0, Q, PELVIS * 4, 1, 0, 0);
      const s = Math.abs(a3[1]!) > 0.08 ? -Math.sign(a3[1]!) : this.act.phase > Math.PI ? 1 : -1, w = (s * a) / (len2(x, z) || 1), i = (chest >= hips ? CHEST : PELVIS) * 3;
      this.addSpin(x * w * T.toppleRoll, 0, z * w * T.toppleRoll); // it takes a real shove: their own weight holds them there
      V[i] = V[i]! + z * w * 0.6;
      V[i + 2] = V[i + 2]! - x * w * 0.6;
      this.propped = true;
    }
    for (let e = 0; e < LIMB_ENDS.length; e++) {
      const i = LIMB_ENDS[e]! * 3;
      if (P[i + 1]! - propY < T.limbUp) continue;
      const x = P[i]! - com[0]!, z = P[i + 2]! - com[2]!, l = len2(x, z) || 1;
      V[i] = V[i]! + (x / l) * a;
      V[i + 1] = V[i + 1]! - a * 0.6;
      V[i + 2] = V[i + 2]! + (z / l) * a;
      this.propped = true;
    }
    if (this.propped) this.tipping += h;
    return this.propped;
  }

  /** After each sub-step: read back, check sanity, work out whether it is flying, sliding or done. */
  after(h: number): void {
    if (!this.load()) {
      this.recover();
      return;
    }
    this.closeGaps();
    this.summarise();
    const speed = len3(this.vel[0]!, this.vel[1]!, this.vel[2]!);
    if (this.touched) {
      this.airTime = 0;
      this.groundTime += h;
      this.limp = Math.min(1, this.limp + (h / ACT.relax) * (speed < ACT.relaxSpeed ? 1 : ACT.relaxSliding));
    } else {
      this.airTime += h;
      if (this.airTime > T.coastTime) {
        this.groundTime = 0;
        this.limp = Math.max(0, this.limp - h / ACT.tense);
      }
    }
    this.airborne = this.airTime > T.coastTime;
    this.restTime = !this.airborne && !this.propped && this.stuck <= 0 && speed < 0.12 ? this.restTime + h : 0;
    this.endStep(h);
  }
  /** A sub-step slept through. */
  doze(h: number): void {
    this.airborne = false;
    this.airTime = 0;
    this.restTime += h;
  }
  /** Once per step after the last sub-step. */
  finish(dt: number): void {
    this.remember();
    this.writePose(dt, this.limp);
    this.publish();
  }
  private publish(): void {
    const { p } = this.pose;
    this.pelvis.set(p[0]!, p[1]!, p[2]!);
    this.velocity.set(this.vel[0]!, this.vel[1]!, this.vel[2]!);
  }
}
