/**
 * One body. Each frame: smooth the controls, build a base pose (walking, a clip, or a tipped-over shape), hide any change
 * of source with inertia, add hits and recoil, plant the feet, bend the arms to the weapons, hang the coat.
 */
import type { Quaternion, Vector3 } from 'three';
import tune from '../../content/anim.json';
import type { AnimAction, AnimInput, Animator, WeaponId, WorldPose } from '../core/contracts';
import { angleDelta, clamp, clamp01, lerp, smooth } from '../core/math';
import { Arms, arcLerp, holdOf, type ArmsIn, type Hold, type HoldId } from './arms';
import { Chains, type ExtraBones } from './chains';
import { accumulate, gaitTime, sample, type Clip, type ClipBank, type Gait } from './clips';
import { Inertia } from './inertia';
import { LOCK, Legs, blend3, type LegsIn } from './legs';
import { Spring, qCopy, qEuler, qExp, qFrame, qLog, qLook, qMul, qMulInvA, qNlerp, qNorm, qPow, qRot, qRotInv, qSlerp, qYaw, springStep, type F32 } from './quat';
import { ARM, B, Hinge, LEG, N, OFF, PARENT, REST, SIDES, fk, ik, type Side } from './rig';
import { CH, CHEST, HEIGHT, LEG_L, LEG_R, PELVIS, TWIST, diveShape, landShape, legPose, tip, weigh } from './shapes';

export type StyleId = Exclude<keyof typeof tune.styles, 'about'>;
export interface AnimatorOptions {
  extra?: ExtraBones;
  style?: StyleId;
}
const RAD = Math.PI / 180;
/** ground: feet on the floor. clip: a whole-body clip. dive, land, rise, fall: tipped over (see shapes.ts). */
type Mode = 'ground' | 'clip' | 'dive' | 'land' | 'rise' | 'fall';
interface ClipDef { clip: string; from: number; to: number; rate: number; blend: number; aim: number; spine: number; legs: string; heading: string; resume: number }

/** Angle that chases a moving target without lagging behind a steady pan, and never faster than `top`. */
class Track {
  x = 0;
  v = 0;
  step(target: number, tv: number, w: number, dt: number, top: number): void {
    if (dt <= 0) return;
    // The gap is measured against where the target was when this step began: no lag behind a steady pan.
    const e = angleDelta(target - tv * dt, this.x), r = this.v - tv, b = r + w * e, k = Math.exp(-w * dt);
    const v = tv + (r - w * b * dt) * k, d = angleDelta(this.x, target + (e + b * dt) * k);
    const m = top * dt;
    this.x += clamp(d, -m, m);
    this.v = clamp(v, -top, top);
  }
}

// Scratch, shared by all bodies (never live across update calls).
const S = new Float32Array(64);
/** Pelvis heading relative to the facing, and its speed: one spring in the shape springStep wants. */
const REL = new Float32Array(2), R1 = REL.subarray(1);
const HI = new Float32Array(3), HG = new Float32Array(3), LT = new Float32Array(N * 4);
/** Points that hold a lying body off the floor: bone, rest position, radius (five numbers each). */
const SUP = [
  B.hips, 0, 0.94, -0.02, 0.1, B.hips, 0.07, 0.93, -0.03, 0.095, B.hips, -0.07, 0.93, -0.03, 0.095, B.spine1, 0, 1.12, 0.01, 0.1,
  B.spine3, 0.08, 1.38, -0.01, 0.11, B.spine3, -0.08, 1.38, -0.01, 0.11, B.uarmL, 0.2, 1.44, -0.065, 0.06, B.uarmR, -0.2, 1.44, -0.065, 0.06, B.head, 0, 1.69, 0.005, 0.1,
];
const SPINE = [0.28, 0.34, 0.38];

export class BodyAnimator implements Animator {
  readonly pose: WorldPose;
  action: AnimAction = 'none';
  actionTime = 0;
  actionLength = 0;
  /** Called when a foot comes down: side, ground speed. For footstep sounds and splashes; position is in `footPos`. */
  onStep: ((side: 'l' | 'r', x: number, y: number, z: number, speed: number) => void) | null = null;

  private readonly st: Omit<(typeof tune.styles)['runner'], 'low'> & { low: ArmsIn['low'] };
  private readonly styleId: StyleId;
  private readonly legs: Legs;
  private readonly arms = new Arms();
  readonly chains: Chains;
  private readonly inert = new Inertia();
  private readonly idleClip: Clip; private readonly lowClip: Clip; private readonly jumpClip: Clip;
  private readonly in: LegsIn = { dt: 0, x: 0, y: 0, z: 0, hipYaw: 0, speed: 0, dirYaw: 0, crouch: 0, aim: 0, width: 1, step: 1, cadence: 1, turnRate: 0 };
  private readonly armIn: ArmsIn = { dt: 0, time: 0, hold: null, aimL: 0, aimR: 0, yaw: 0, pitch: 0, swing: 0, grip: 0, elbow: 0, sway: 1, reach: 1, gun: [0, 0, 0, 0], low: null, blending: false, floor: -1e9 };

  /** Base pose: hips world rotation, then parent-relative rotations; and the hips' place relative to the feet point. */
  private readonly l = new Float32Array(N * 4);
  private readonly h = new Float32Array(3);
  private readonly was = new Float32Array(N * 4);
  private readonly wasH = new Float32Array(3);
  private readonly was2 = new Float32Array(N * 4);
  private readonly was2H = new Float32Array(3);
  private wasDt = 0;
  private cutBlend = 0;
  private readonly legCut: [boolean, boolean] = [false, false];
  /** true: the leg takes its pose from the base; false: it stands on the ground. */
  private readonly legFree: [boolean, boolean] = [false, false];

  private mode: Mode = 'ground';
  private started = false;
  private time = 0;
  private lastX = 0; private lastY = 0; private lastZ = 0;

  // Smoothed controls.
  private readonly gunYaw = new Track(); private readonly gunPitch = new Track();
  private readonly chestYaw = new Track(); private readonly chestPitch = new Track();
  private readonly headYaw = new Track(); private readonly headPitch = new Track();
  private aimWas = 0; private pitchWas = 0; private aimV = 0; private pitchV = 0;
  private readonly aimL = new Spring(); private readonly aimR = new Spring();
  private readonly grip = new Spring(); private readonly swing = new Spring(); private readonly spineW = new Spring(); private readonly crouch = new Spring(); private readonly cowerW = new Spring();
  /** How much of the chest's steadying is for the aim rather than for carrying. */
  private aimShare = 1;
  private readonly ring = new Spring();
  /** Pelvis heading. */
  private body = 0; private bodyV = 0; private turning = false; private still = 0;
  private speed = 0; private dirYaw = 0;
  private svx = 0; private svz = 0;
  private readonly leanX = new Spring(); private readonly leanZ = new Spring(); private readonly bob = new Spring();
  private airTime = 0; private fallV = 0; private readonly air = new Spring();
  private hold: Hold | null = null;
  private holdKey: string | null = '?';
  private empty = true;
  private holdForced: HoldId | null | undefined = undefined;

  // Actions.
  private rate = 1;
  private clip: Clip | null = null; private def: ClipDef | null = null; private clipT = 0; private clipEnd = 0; private clipLoops = false; private clipYaw = 0; private clipUpper = false;
  private meleeN = 0;
  private faceUp = true;
  // Tipped-over shapes.
  private readonly w = new Float32Array(4); private readonly shape = new Float32Array(CH); private readonly shapeB = new Float32Array(CH);
  private dir = 0; private psi = 0; private psiV = 0; private push = -1; private riseLen = 0.6; private readonly rose: [boolean, boolean] = [false, false]; private riseFrom = 0.15; private armed = true; private plant = -1; private readonly plantW = new Spring(); private readonly plantAt = new Float32Array(3);
  // Ragdoll handover.
  private ragdoll = false; private readonly ragHips = new Float32Array(3); private ragYaw = 0; private anchorX = 0; private anchorZ = 0; private anchorYaw = 0; private anchored = false;

  // Hits: per-bone rotation springs (world axes), hips push, aim thrown off.
  private readonly fx = new Float32Array(N * 3); private readonly fv = new Float32Array(N * 3); private readonly add = new Float32Array(N * 3); private flinching = false;
  private readonly hipX = new Spring(); private readonly hipY = new Spring(); private readonly hipZ = new Spring();
  private readonly offYaw = new Spring(); private readonly offPitch = new Spring();
  private hitX = 0; private hitZ = -1;
  private readonly torsoP = new Spring(); private readonly torsoY = new Spring();
  private stag = 0; private readonly stagW = new Spring(); private stagX = 0; private stagZ = -1;
  private windX = tune.coat.wind[0]!; private windY = tune.coat.wind[1]!; private windZ = tune.coat.wind[2]!;

  constructor(private readonly bank: ClipBank, o: AnimatorOptions = {}) {
    this.styleId = o.style ?? 'runner';
    this.st = tune.styles[this.styleId];
    this.legs = new Legs(bank, this.st.walk as 'walk' | 'formal');
    this.idleClip = bank.get('Idle_Loop'); this.lowClip = bank.get('Crouch_Idle_Loop'); this.jumpClip = bank.get('Jump_Loop');
    this.armIn.gun = this.st.gun; this.armIn.low = this.st.low;
    this.chains = new Chains(o.extra);
    const n = N + this.chains.count;
    this.pose = { p: new Float32Array(n * 3), q: new Float32Array(n * 4) };
    this.pose.p.set(REST);
    for (let i = 0; i < n; i++) this.pose.q[i * 4 + 3] = 1;
    for (let i = 0; i < N; i++) this.l[i * 4 + 3] = 1;
  }

  /* ------------------------------------------------------------ extras beyond the contract */
  /** Where the off hand holds the current weapon, weapon axes (WeaponView.support). null = the hold's own default. */
  setSupport(local: Vector3 | null): void {
    this.arms.hasSupport = !!local;
    if (local) { this.arms.support[0] = local.x; this.arms.support[1] = local.y; this.arms.support[2] = local.z; }
  }
  /** Hold a weapon the input cannot name (enemy pistol, cannon). undefined = go by AnimInput.weapon again. */
  setHold(id: HoldId | null | undefined): void {
    this.holdForced = id;
  }
  setWind(w: Vector3): void {
    this.windX = w.x; this.windY = w.y; this.windZ = w.z;
  }
  /** Start afresh on the next update: no blending from the last pose (spawns, teleports). */
  reset(): void {
    this.started = false;
    this.action = 'none'; this.actionTime = 0; this.actionLength = 0; this.mode = 'ground';
  }
  /** True while the body is off its feet (diving, sliding on the floor, knocked down). */
  get down(): boolean {
    return this.mode === 'dive' || this.mode === 'land' || this.mode === 'fall' || (this.mode === 'clip' && this.action === 'knockdown');
  }

  /* ------------------------------------------------------------ actions */
  play(action: AnimAction, o?: { speed?: number; faceUp?: boolean }): void {
    const speed = o?.speed ?? 1, was = this.mode;
    const lying = was === 'land' || was === 'dive' || (was === 'fall' && !this.faceUp) || (was === 'rise' && this.actionTime < this.riseLen * 0.4);
    if (action === 'none' && (was === 'land' || was === 'dive' || was === 'fall')) action = 'getup';
    this.action = action; this.actionTime = 0; this.actionLength = 0; this.rate = speed; this.stag = 0;
    const A = tune.actions;
    switch (action) {
      case 'none': case 'crouch': case 'cower':
        this.ground(0.12);
        break;
      case 'dive':
        this.mode = 'dive'; this.cut(0.07); this.psi = this.body; this.psiV = 0; this.push = -2;
        break;
      case 'diveland':
        if (was !== 'dive') { this.psi = this.body; this.psiV = 0; this.push = -2; }
        this.mode = 'land'; this.cut(0.07); this.push = -1; this.freeLegs();
        break;
      case 'getup': {
        if (was === 'ground' && !this.ragdoll) { this.action = 'none'; break; } // already up
        const up = o?.faceUp ?? (lying ? false : this.faceUp);
        if (lying || !up) this.rise(speed, !lying);
        else this.startClip(A.getup, speed);
        break;
      }
      case 'knockdown':
        this.faceUp = o?.faceUp ?? true;
        if (this.faceUp) { this.startClip(A.knockdown, speed); break; }
        this.mode = 'fall'; this.cut(0.08); this.dir = this.body; this.psi = this.body; this.psiV = 0; this.push = -1; this.actionLength = 0.75 / speed; this.freeLegs();
        break;
      case 'stagger':
        this.ground(0.08); this.stag = 1; this.stagX = this.hitX; this.stagZ = this.hitZ; this.actionLength = tune.stagger.time / speed;
        break;
      case 'melee': {
        const m = tune.melee[this.meleeN++ % tune.melee.length]!;
        this.startClip({ ...m, blend: 0.06, aim: 0, spine: 0, legs: 'auto', heading: 'body', resume: 0.75 }, speed);
        break;
      }
      case 'vault':
        this.startClip({ clip: 'NinjaJump_Start', from: 0.13, to: 0.62, rate: 1, blend: 0.07, aim: 0.6, spine: 0.4, legs: 'clip', heading: 'move', resume: 0.5 }, speed);
        break;
      default:
        this.startClip(A[action as 'roll' | 'slide' | 'throw' | 'dance' | 'talk'], speed);
    }
  }
  private cut(blend: number): void {
    this.cutBlend = Math.max(this.cutBlend, blend);
  }
  private ground(blend: number): void {
    if (this.mode === 'ground') return;
    this.mode = 'ground'; this.clip = null; this.def = null;
    this.cut(blend);
  }
  private freeLegs(): void {
    for (const s of SIDES) if (!this.legFree[s]) { this.legFree[s] = true; this.legCut[s] = true; }
  }
  private startClip(d: ClipDef, speed: number): void {
    this.mode = 'clip'; this.def = d; this.clip = this.bank.get(d.clip); this.clipT = d.from; this.clipLoops = d.to <= 0; this.clipEnd = this.clipLoops ? this.clip.dur : Math.min(d.to, this.clip.dur);
    this.rate = speed * d.rate;
    this.actionLength = this.clipLoops || this.action === 'slide' ? 0 : (this.clipEnd - d.from) / this.rate;
    this.clipYaw = d.heading === 'move' && this.speed > 0.4 ? this.dirYaw : this.body;
    this.cut(d.blend);
  }
  private rise(speed: number, slow: boolean): void {
    const r = tune.recover;
    this.mode = 'rise'; this.action = 'getup'; this.riseLen = (slow ? r.slow : r.time) / speed; this.actionLength = this.riseLen;
    this.rose[0] = false; this.rose[1] = false; this.riseFrom = Math.max(0.1, this.h[1]!);
    this.armed = !slow; this.push = -1; this.freeLegs();
    this.cut(0.07);
    // The hand that pushes off: the lower one, or the left when flat.
    this.plant = slow ? 2 : this.w[2]! > 0.4 ? 1 : this.w[3]! > 0.6 ? -1 : 0;
  }

  recoil(strength: number, side: 'l' | 'r' | 'both'): void {
    const r = tune.recoil, k = strength * this.st.recoil, two = !!this.hold && this.hold.kind !== 'dual';
    const j = Math.sin(this.time * 91.7) * 0.6 + (side === 'l' ? 0.5 : -0.5);
    if (side !== 'r' && !two) this.arms.fire(k, 0, j, two);
    if (side !== 'l' || two) this.arms.fire(k, 1, j, two);
    const s = side === 'l' ? 1 : side === 'r' ? -1 : 0;
    this.torsoP.kick(r.torsoPitch * RAD * k * (two ? 1.25 : 1), r.bodyRate);
    this.torsoY.kick(-s * r.torsoYaw * RAD * k * (two ? 1.4 : 1), r.bodyRate);
  }
  startReload(seconds: number): void {
    this.arms.reload = 0;
    this.reloadLen = Math.max(0.1, seconds);
  }
  private reloadLen = 1;

  flinch(bone: number, dir: Vector3, power: number): void {
    const F = tune.flinch, k = power * this.st.flinch, p = this.pose.p, q = this.pose.q;
    let dx = dir.x, dy = dir.y, dz = dir.z;
    const n = 1 / Math.max(1e-6, Math.sqrt(dx * dx + dy * dy + dz * dz));
    dx *= n; dy *= n; dz *= n;
    if (Math.hypot(dx, dz) > 0.2) { const m = 1 / Math.hypot(dx, dz); this.hitX = dx * m; this.hitZ = dz * m; }
    this.flinching = true;
    const w = F.rate;
    // Turn of a bone pushed along dir: axis = bone direction x push.
    const turn = (b: number, deg: number, sign = 1): void => {
      const c = CHILD[b]!;
      if (c < 0) qRot(S, 0, q, b * 4, 0, 0.12, 0); else { S[0] = p[c * 3]! - p[b * 3]!; S[1] = p[c * 3 + 1]! - p[b * 3 + 1]!; S[2] = p[c * 3 + 2]! - p[b * 3 + 2]!; }
      const l = 1 / Math.max(1e-4, Math.hypot(S[0]!, S[1]!, S[2]!)), x = S[0]! * l, y = S[1]! * l, z = S[2]! * l, g = deg * RAD * k * w * Math.E * 0.72 * sign, i = b * 3;
      this.fv[i]! += (y * dz - z * dy) * g; this.fv[i + 1]! += (z * dx - x * dz) * g; this.fv[i + 2]! += (x * dy - y * dx) * g;
    };
    const b = clamp(bone | 0, 0, N - 1), up = PARENT[b]!;
    const trunk = b <= B.spine3 || b === B.clavL || b === B.clavR, head = b === B.neck || b === B.head;
    turn(b, F.bone * (trunk ? 0.35 : head ? 0.9 : 1));
    if (up > 0) turn(up, F.parent * (trunk ? 0.6 : 1));
    for (const s of [B.spine1, B.spine2, B.spine3]) turn(s, F.spine * (head ? 0.35 : trunk ? 1 : 0.55));
    if (trunk) { turn(B.neck, F.head * 0.4, -1); turn(B.head, F.head * 0.6, -1); }
    // A hit off the centre line also twists the chest.
    const off = b === B.uarmL || b === B.farmL || b === B.handL || b === B.clavL ? 1 : b === B.uarmR || b === B.farmR || b === B.handR || b === B.clavR ? -1 : 0;
    if (off) this.arms.knock(off > 0 ? 0 : 1, dx * F.hand * k, (dy + 0.25) * F.hand * k, dz * F.hand * k);
    if (off) { const fwd = Math.sin(this.body) * dx + Math.cos(this.body) * dz; this.fv[B.spine3 * 3 + 1]! -= off * fwd * F.spine * 1.6 * RAD * k * w * Math.E * 0.7; }
    const leg = b >= B.thighL;
    this.hipX.kick(dx * F.hips * k, w); this.hipZ.kick(dz * F.hips * k, w); this.hipY.kick(-F.drop * k * (leg ? 2.4 : 1), w);
    const side = Math.sin(this.gunYaw.x) * dz - Math.cos(this.gunYaw.x) * dx;
    this.offYaw.kick((-side * 1.2 + 0.4 * Math.sin(this.time * 57)) * F.aim * RAD * k, w); this.offPitch.kick((off || head ? 1.3 : 0.8) * F.aim * RAD * k, w);
  }

  /* ------------------------------------------------------------ ragdoll handover */
  fromRagdoll(pose: WorldPose, faceUp: boolean): void {
    const q = pose.q, p = pose.p;
    for (let k = 0; k < 4; k++) this.was[k] = q[k]!;
    for (let i = 1; i < N; i++) qMulInvA(this.was, i * 4, q, PARENT[i]! * 4, q, i * 4);
    this.was2.set(this.was); this.legWas.set(this.was);
    for (let k = 0; k < 3; k++) this.ragHips[k] = p[k]!;
    // Heading of the lying body: on its back the head points away from where it will face, on its front towards it.
    const hx = p[B.neck * 3]! - p[0]!, hz = p[B.neck * 3 + 2]! - p[2]!;
    let yaw = Math.atan2(hx, hz);
    if (Math.hypot(hx, hz) < 0.12) { qRot(S, 0, q, 0, 0, 0, 1); yaw = Math.atan2(S[0]!, S[2]!); } else if (faceUp) yaw += Math.PI;
    this.ragYaw = yaw;
    this.started = true;
    this.ragdoll = true;
    this.inert.clear();
    this.legFree[0] = true; this.legFree[1] = true;
    this.body = yaw; this.faceUp = faceUp; this.dir = yaw; this.psi = yaw; this.psiV = 0;
    this.w.fill(0); this.w[0] = 1;
    this.h[1] = 0.15;
    this.mode = 'ground';
    this.play('getup', { faceUp });
    this.cutBlend = 0.13;
  }

  updateExtras(pose: WorldPose, dt: number, wind: Vector3): void {
    const p = this.pose.p, q = this.pose.q;
    if (pose !== this.pose) for (let i = 0; i < N * 3; i++) p[i] = pose.p[i]!;
    if (pose !== this.pose) for (let i = 0; i < N * 4; i++) q[i] = pose.q[i]!;
    let floor = Infinity;
    for (let i = 0; i < N; i++) floor = Math.min(floor, p[i * 3 + 1]!);
    // The lowest joint is close to whatever the body lies on.
    this.chains.step(p, q, clamp(dt, 0, 0.05), wind.x, wind.y, wind.z, p[1]! - floor < 0.45 ? floor - 0.05 : -1e9);
    if (pose !== this.pose && pose.p.length >= p.length) { pose.p.set(p.subarray(N * 3), N * 3); pose.q.set(q.subarray(N * 4), N * 4); }
  }

  weaponSocket(side: 'l' | 'r', outP: Vector3, outQ: Quaternion): void {
    const s = side === 'r' ? 1 : 0, p = this.arms.gunP, q = this.arms.gunQ;
    outP.set(p[s * 3]!, p[s * 3 + 1]!, p[s * 3 + 2]!);
    outQ.set(q[s * 4]!, q[s * 4 + 1]!, q[s * 4 + 2]!, q[s * 4 + 3]!);
  }

  /* ------------------------------------------------------------ frame */
  update(i: AnimInput): void {
    const dt = clamp(i.dt, 0, 0.05), p = this.pose.p, q = this.pose.q, l = this.l, h = this.h, n = this.in;
    this.time += dt;
    const jx = i.pos.x - this.lastX, jy = i.pos.y - this.lastY, jz = i.pos.z - this.lastZ;
    if (!this.started || (jx * jx + jy * jy + jz * jz > 4 && !this.ragdoll)) this.begin(i);
    this.lastX = i.pos.x; this.lastY = i.pos.y; this.lastZ = i.pos.z;
    if (dt < 1e-5 && this.posed && !this.ragdoll) {
      // Time stands still: so does the body, wherever it is carried.
      for (let b = 0; b < p.length; b += 3) { p[b]! += jx; p[b + 1]! += jy; p[b + 2]! += jz; }
      return;
    }
    this.posed = true;
    n.dt = dt; n.x = i.pos.x; n.y = i.pos.y; n.z = i.pos.z;
    this.legs.floor = i.pos.y;
    if (this.ragdoll) this.catchRagdoll(i);
    this.runAction(i, dt);
    this.controls(i, dt);
    // Base pose, then hide the seam if its source changed.
    if (this.mode === 'ground') this.groundBase(i, dt);
    else if (this.mode === 'clip') this.clipBase(i, dt);
    else this.tippedBase(i, dt);
    if (this.cutBlend > 0) {
      // Knee bend, landing dip and the like sit on top of the base pose: hand over what the new mode will not add itself.
      const dip = this.dip - (this.onFeet ? this.bob.x - this.legs.drop : 0) + this.stagW.x * tune.stagger.drop;
      this.wasH[1]! += dip; this.was2H[1]! += dip;
      this.inert.begin(this.was, this.wasH, this.was2, this.was2H, l, h, this.wasDt, this.cutBlend);
      for (const s of SIDES) if (!this.legFree[s]) this.inert.drop(LEG[s].a, LEG[s].a + 4);
      this.cutBlend = 0; this.held.fill(0);
    } else for (const s of SIDES) if (this.legCut[s]) this.inert.begin(this.was, this.wasH, this.was2, this.was2H, l, h, this.wasDt, 0.09, LEG[s].a, LEG[s].a + 4);
    this.legCut[0] = this.legCut[1] = false;
    this.inert.apply(l, h, dt);
    this.was2.set(this.was); this.was2H.set(this.wasH); this.wasDt = dt;
    this.was.set(l); this.wasH.set(h);
    this.additive(dt);
    this.trunk(i, dt, p, q);
    this.legwork(p, q);
    this.reach(i, dt, p, q);
    for (let k = LEG[0].a * 4; k < N * 4; k++) this.legWas[k] = this.was[k] = l[k]!;
    this.chains.step(p, q, dt, this.windX, this.windY, this.windZ, i.grounded || this.mode !== 'ground' ? i.pos.y : -1e9);
    if (this.onStep) for (const s of SIDES) { const f = this.legs.feet[s]; if (f.fell > 0 && !this.legFree[s] && i.grounded) this.onStep(s ? 'r' : 'l', f.out[0]!, i.pos.y, f.out[2]!, f.fell); }
  }

  /** A pose has been worked out since the last begin(). */
  private posed = false;
  private begin(i: AnimInput): void {
    this.started = true; this.posed = false;
    this.body = i.yaw; this.bodyV = 0; this.turning = false;
    for (const t of [this.gunYaw, this.chestYaw, this.headYaw]) { t.x = i.aimYaw; t.v = 0; }
    for (const t of [this.gunPitch, this.chestPitch, this.headPitch]) { t.x = i.aimPitch; t.v = 0; }
    this.aimWas = i.aimYaw; this.pitchWas = i.aimPitch; this.aimV = 0; this.pitchV = 0;
    this.svx = i.vel.x; this.svz = i.vel.z;
    this.leanX.set(0); this.leanZ.set(0); this.bob.set(0);
    this.inert.clear(); this.arms.reset(); this.chains.reset();
    this.fx.fill(0); this.fv.fill(0); this.flinching = false;
    const n = this.in;
    n.x = i.pos.x; n.y = i.pos.y; n.z = i.pos.z; n.hipYaw = this.body; n.aim = i.weapon ? i.aiming : 0; n.crouch = i.crouch; n.width = this.st.width;
    this.aimL.set(n.aim); this.aimR.set(n.aim); this.crouch.set(i.crouch); this.grip.set(1);
    this.legFree[0] = false; this.legFree[1] = false;
    this.legs.reset(n);
    this.cutBlend = 0;
  }

  /** Clock of the current action, and what happens when it ends. */
  private runAction(i: AnimInput, dt: number): void {
    this.actionTime += dt;
    if (this.mode === 'clip' && this.clip) {
      this.clipT += dt * this.rate;
      if (this.clipT >= this.clipEnd && !this.clipLoops) {
        if (this.action === 'slide' || this.action === 'knockdown') this.clipT = this.clipEnd; // hold until told otherwise
        else this.done(0.13);
      }
    } else if (this.mode === 'rise' && this.actionTime >= this.riseLen) this.done(0.1);
    else if (this.action === 'stagger' && this.actionTime >= this.actionLength) this.done(0.1);
    void i;
  }
  private done(blend: number): void {
    if (this.mode === 'clip' && !this.clipUpper) this.body = this.clipYaw;
    if (this.mode === 'rise') { this.body = this.psi; this.bodyV = this.psiV; }
    this.action = 'none'; this.actionTime = 0; this.actionLength = 0; this.stag = 0; this.anchored = false; this.plant = -1;
    this.ground(blend);
  }

  private controls(i: AnimInput, dt: number): void {
    const A = tune.aim, b = tune.body, st = this.st, n = this.in, D = this.def;
    // Weapon in hand.
    const key = this.holdForced !== undefined ? this.holdForced : i.weapon;
    if (key !== this.holdKey) {
      this.holdKey = key;
      const solo = this.styleId !== 'runner' && key === 'twins' ? 'pistol' : null;
      this.empty = !key;
      if (key) { this.hold = holdOf(solo ?? (this.holdForced !== undefined ? (key as HoldId) : (tune.holdOf[key as WeaponId] as HoldId)), this.styleId !== 'runner'); this.arms.jump(); }
    }
    // Hands let go of a weapon gradually; only then is it forgotten.
    if (this.empty && this.hold && this.grip.x < 0.004) this.hold = null;
    const armed = this.hold && !this.empty ? 1 : 0, tipped = this.mode === 'dive' || this.mode === 'land' || this.mode === 'rise';
    // Aim trackers: the head leads, the guns whip after it, the chest follows, the feet come last.
    const k = dt > 0 ? 1 / dt : 0, jy = angleDelta(this.aimWas, i.aimYaw), jp = i.aimPitch - this.pitchWas, e = 1 - Math.exp(-22 * dt);
    this.aimWas = i.aimYaw; this.pitchWas = i.aimPitch;
    this.aimV += ((Math.abs(jy) < 0.22 ? clamp(jy * k, -A.feed, A.feed) : 0) - this.aimV) * e;
    this.pitchV += ((Math.abs(jp) < 0.22 ? clamp(jp * k, -A.feed, A.feed) : 0) - this.pitchV) * e;
    const r = st.aimRate, top = st.servo > 0 ? 3.2 : 19;
    this.gunYaw.step(i.aimYaw, this.aimV, A.gun * r, dt, top); this.gunPitch.step(i.aimPitch, this.pitchV, A.gun * r, dt, top);
    const cv = this.chestYaw.v;
    this.chestYaw.step(i.aimYaw, this.aimV, A.chest * r, dt, top * 0.6); this.chestPitch.step(i.aimPitch, this.pitchV, A.chest * r, dt, top * 0.6);
    this.headYaw.step(i.aimYaw, this.aimV, A.head * (0.4 + 0.6 * r), dt, top * 0.8); this.headPitch.step(i.aimPitch, this.pitchV, A.head * r, dt, top * 0.8);
    // A machine's joints ring when they stop.
    if (st.servo > 0) { this.ring.v += (cv - this.chestYaw.v) * 0.45 * st.servo; this.ring.step(0, 40, 0.16, dt); }
    // Who holds what: clip actions take the arms away and give them back near the end.
    let want = armed * i.aiming, left = 1, spine = 1, grip = 1, swing = 0;
    if (tipped) want = armed * (this.mode === 'rise' && !this.armed ? i.aiming * smooth((this.actionTime / this.riseLen - 0.6) / 0.25) : 1);
    if (this.mode === 'rise' && !this.armed) { grip = smooth((this.actionTime / this.riseLen - 0.45) / 0.25); spine = grip; }
    if (this.mode === 'fall') { want = 0; grip = 0; spine = 0; }
    if (this.mode === 'clip' && D) {
      const u = this.clipLoops ? 0 : clamp01((this.clipT - D.from) / Math.max(0.01, this.clipEnd - D.from)), back = D.resume < 1 && D.resume > 0 ? smooth((u - D.resume) / Math.max(0.05, 1 - D.resume)) : 0;
      want *= Math.max(D.aim, back); spine = Math.max(D.spine, back);
      grip = this.action === 'slide' ? 1 : this.action === 'roll' && this.hold?.kind !== 'dual' ? 1 : back;
      if (this.action === 'roll') swing = 1 - back;
      if (this.action === 'slide') left = this.hold?.kind === 'dual' ? 0 : 1;
    }
    this.stagW.step(this.stag ? this.staggerNow() : 0, 26, 1, dt);
    want *= 1 - 0.75 * clamp01(this.stagW.x);
    if (this.action === 'cower') { want = 0; grip = 0; }
    this.aimR.step(want, A.raise * r, 1, dt); this.aimL.step(want * left, A.raise * r, 1, dt);
    this.grip.step(this.empty ? 0 : grip, 15, 1, dt);
    this.speed = Math.hypot(i.vel.x, i.vel.z);
    if (this.speed > 0.06) this.dirYaw = Math.atan2(i.vel.x, i.vel.z);
    if (this.mode === 'ground') swing = 0.92 * smooth((this.speed - 0.6) / 2.2);
    if (left === 0) swing = Math.max(swing, 1);
    this.swing.step(swing, 12, 1, dt);
    // Aiming takes the chest over; carrying a long gun at a run only steadies it.
    const aimed = clamp01(Math.max(this.aimR.x, this.aimL.x)), calm = this.hold && this.hold.kind !== 'dual' && this.mode === 'ground' ? A.calm * smooth((this.speed - 0.8) / 2) : 0;
    this.spineW.step(Math.max(aimed, calm) * spine, 16, 1, dt);
    this.aimShare = aimed / Math.max(aimed, calm, 1e-3);
    const duck = this.action === 'crouch' || this.action === 'cower' ? 1 : i.crouch;
    this.crouch.step(duck, 11, 1, dt);
    this.cowerW.step(this.action === 'cower' ? 1 : 0, 13, 1, dt);
    // Lean into changes of velocity; on the ground only.
    const t = b.accelTime, ek = 1 - Math.exp(-dt / t), ax = (i.vel.x - this.svx) / t, az = (i.vel.z - this.svz) / t;
    this.svx += (i.vel.x - this.svx) * ek; this.svz += (i.vel.z - this.svz) * ek;
    const m = b.leanMax * RAD, on = this.mode === 'ground' && i.grounded ? st.lean : 0;
    // Steady running leans too: well forward, less when backing up.
    const ls = b.leanSpeed * RAD * lerp(b.leanBack, 1, 0.5 + 0.5 * Math.cos(angleDelta(this.chestYaw.x, this.dirYaw)));
    let lx = (ax * b.lean + i.vel.x * ls) * on, lz = (az * b.lean + i.vel.z * ls) * on;
    const ll = Math.hypot(lx, lz);
    if (ll > m) { lx *= m / ll; lz *= m / ll; }
    this.leanX.step(lx, b.leanRate, b.leanDamp, dt); this.leanZ.step(lz, b.leanRate, b.leanDamp, dt);
    // Down through the knees on landing and on a hard stop.
    if (this.mode === 'ground') {
      if (!i.grounded) { this.airTime += dt; this.fallV = Math.min(this.fallV, i.vel.y); } else {
        if (this.airTime > tune.air.after) this.bob.kick(-clamp(-this.fallV * b.landBob, 0.02, 0.15), b.bobRate);
        this.airTime = 0; this.fallV = 0;
      }
      const was = Math.hypot(this.svx, this.svz);
      if (this.speed < 0.3 && was > 1.6 && this.still === 0) this.bob.kick(-b.stopBob * clamp01(was / 4) * st.bounce, b.bobRate);
    } else { this.airTime = 0; this.fallV = 0; }
    this.still = this.speed < 0.3 ? this.still + dt : 0;
    this.air.step(this.airTime > tune.air.after ? 1 : 0, 1.68 / tune.air.blend, 1, dt);
    this.bob.step(0, b.bobRate, b.bobDamp, dt);
    if (this.arms.reload >= 0) { this.arms.reload += dt / this.reloadLen; if (this.arms.reload >= 1) this.arms.reload = -1; }
    this.hipX.step(0, tune.flinch.rate, 0.7, dt); this.hipY.step(0, tune.flinch.rate, 0.7, dt); this.hipZ.step(0, tune.flinch.rate, 0.7, dt);
    this.offYaw.step(0, tune.flinch.rate, 0.7, dt); this.offPitch.step(0, tune.flinch.rate, 0.7, dt);
    this.torsoP.step(0, tune.recoil.bodyRate, 0.8, dt); this.torsoY.step(0, tune.recoil.bodyRate, 0.8, dt);
    n.aim = clamp01(this.aimR.x); n.crouch = clamp01(this.crouch.x); n.speed = this.speed; n.dirYaw = this.dirYaw; n.width = st.width; n.step = st.step; n.cadence = st.cadence;
  }

  /** Where the pelvis should face: with the travel (or its opposite) when moving; planted, then stepping round, when not. */
  private heading(i: AnimInput, dt: number): void {
    const b = tune.body, L = this.legs, aim = clamp01(this.aimR.x), n = this.in;
    const facing = i.yaw + angleDelta(i.yaw, this.chestYaw.x) * aim;
    if (L.advance(n, facing)) this.cut(0.1);
    const stance = (this.hold ? this.hold.raw.stanceYaw + this.st.stance : 0) * RAD * aim;
    const R = REL;
    R[0] = angleDelta(facing, this.body); R[1] = this.bodyV;
    if (L.gaitOn) {
      const off = clamp(angleDelta(facing, L.pathYaw), -b.hipsMax * RAD, b.hipsMax * RAD) * b.hipsShare;
      springStep(R, R1, 0, off + stance * 0.22 * (1 - Math.min(1, Math.abs(off))), b.moveRate * this.st.turn, dt);
      this.turning = false;
      this.body = facing + R[0]!;
    } else {
      const err = Math.abs(angleDelta(stance, R[0]!)), lim = lerp(b.turnIdle, b.turnAim, aim) * RAD;
      if (!this.turning && (err > lim || (this.still > b.settle && err > b.settleMin * RAD && Math.abs(this.aimV) < 0.15))) this.turning = true;
      if (this.turning) { springStep(R, R1, 0, stance, b.turnRate * this.st.turn, dt); if (Math.abs(angleDelta(stance, R[0]!)) < 0.02) this.turning = false; } else R[1]! *= Math.exp(-14 * dt);
      this.body = facing + R[0]!;
      if (!this.turning) this.body += R[1]! * dt;
    }
    // The spine only twists so far; past that the pelvis is dragged along.
    const tw = angleDelta(this.body, this.chestYaw.x + (this.hold ? this.hold.raw.chestYaw : 0) * RAD), max = tune.aim.maxTwist * RAD;
    if (aim > 0.5 && Math.abs(tw) > max) this.body += clamp((tw - Math.sign(tw) * max) * (1 - Math.exp(-12 * dt)), -6 * dt, 6 * dt);
    this.bodyV = R[1]!;
    n.hipYaw = this.body; n.turnRate = this.bodyV;
  }

  private groundBase(i: AnimInput, dt: number): void {
    const l = this.l, h = this.h, st = this.st, L = this.legs, n = this.in, g = this.bank.gaits;
    this.heading(i, dt);
    for (const s of SIDES) if (this.legFree[s] && this.airTime < tune.air.after) { L.adopt(s, this.pose.p, this.pose.q); this.legFree[s] = false; }
    const m = L.moving, c = n.crouch, u = 1 - c, aim = n.aim;
    // Trunk and arms from the cycles.
    l.fill(0); HI.fill(0); HG.fill(0);
    const T = this.time;
    if (m < 0.99) { if (u > 0.01) accumulate(this.idleClip, T, (1 - m) * u, l, HI); if (c > 0.01) accumulate(this.lowClip, T, (1 - m) * c, l, HI); }
    this.my = 0; this.mw = 0;
    if (m > 0.01) { this.cycle(g[st.walk as 'walk'], L.walk * u * m); this.cycle(g.jog, L.jog * u * m); this.cycle(g.sprint, L.sprint * u * m); this.cycle(g.crouch, c * m); }
    const my = this.my, mw = this.mw;
    for (let k = 0; k < N * 4; k += 4) qNorm(l, k);
    const sh = tune.stance, h1 = sh.idle.hips, h2 = sh.aim.hips, h3 = sh.crouch.hips;
    const stand = blend3(h1, h2, h3, 1, aim, c) - st.drop, gait = mw > 0.01 ? my / mw + L.raise - st.drop * 0.7 - 0.012 * aim : stand;
    const y = lerp(stand, gait, m) + (mw > 0.01 ? (HG[1]! - my) * L.bounce * st.bounce : 0);
    const bx = blend3(h1, h2, h3, 0, aim, c) * (1 - m), bz = lerp(blend3(h1, h2, h3, 2, aim, c), -0.03 - 0.1 * c, m);
    // Airborne: legs trail, arms take what the aim leaves them.
    if (this.air.x > 0.01) this.airborne(clamp01(this.air.x));
    // Pelvis: heading, a share of the cycle's own swing, and the lean.
    qNlerp(S, 0, ID, 0, l, 0, 0.8);
    qYaw(S, 4, this.body); qMul(l, 0, S, 4, S, 0);
    const lx = this.leanX.x, lz = this.leanZ.x;
    qExp(S, 0, lz * 0.62, 0, -lx * 0.62); qMul(l, 0, S, 0, l, 0);
    const sn = Math.sin(this.body), cs = Math.cos(this.body), ox = bx + HG[0]!, oz = bz + HG[2]! * 0.5;
    h[0] = ox * cs + oz * sn + lx * 0.55 * y; h[2] = -ox * sn + oz * cs + lz * 0.55 * y; h[1] = y;
    this.baseX = bx; this.baseZ = bz;
    this.lookAndAim(i, dt, lx * 0.5, lz * 0.5);
    if (this.cowerW.x > 0.004) this.cower(clamp01(this.cowerW.x));
  }
  private baseX = 0; private baseZ = 0;
  /** Sums over the cycles in use: mean hips height and total share. */
  private my = 0; private mw = 0;
  private cycle(G: Gait, w: number): void {
    if (w < 0.01) return;
    accumulate(G.clip, gaitTime(G, this.legs.phase) * G.clip.dur, w, this.l, HG);
    HG[0]! -= G.hips[0] * w; HG[2]! -= G.hips[2] * w;
    this.my += G.hips[1] * w; this.mw += w;
  }
  private twist = 0;

  private airborne(a: number): void {
    sample(this.jumpClip, this.airTime, LT, HI);
    for (let b = 1; b < N; b++) qNlerp(this.l, b * 4, this.l, b * 4, LT, b * 4, a * (b >= B.thighL ? 1 : 0.7));
    if (a > 0.3 && this.airTime > tune.air.after) this.freeLegs();
  }

  /** Style hunch, chest on the aim, head on the target. Reads and writes the spine, neck and head of the base pose. */
  private lookAndAim(i: AnimInput, dt: number, lx: number, lz: number): void {
    const l = this.l, st = this.st, A = tune.aim, w = clamp01(this.spineW.x), hold = this.hold?.raw;
    // The twist has a memory: an aim passing right behind the back swings the chest round the front, it does not flip it.
    const lim = (A.maxTwist + 6) * RAD, tw0 = clamp(angleDelta(this.body, this.chestYaw.x + (hold ? hold.chestYaw + st.stance * 0.6 : 0) * RAD), -lim, lim) * this.aimShare;
    const gap = tw0 - this.twist, most = (5 + 11 * Math.abs(gap)) * dt;
    this.twist += clamp(gap, -most, most);
    if (st.hunch !== 0) for (let b = 1; b <= 5; b++) { qExp(S, 0, (b <= 3 ? st.hunch * SPINE[b - 1]! : -st.hunch * 0.4 + st.head * 0.5) * RAD * (b <= 3 ? 1 - w : 1 - w * 0.9), 0, 0); qMul(l, b * 4, l, b * 4, S, 0); }
    if (w > 0.004) {
      // The shoulders swing against the legs and dip over each landing, however steady the guns are.
      const L = this.legs, on = this.onFeet ? L.moving * clamp01(this.speed / 4.5) * RAD : 0, sw = tune.body.swing, ph = 6.283 * (L.phase - 0.05);
      const tw = this.twist + Math.cos(ph) * sw[0]! * on, side = Math.sin(ph + 0.2) * sw[1]! * on;
      const pitch = ((hold ? hold.chestPitch : 0) + st.hunch * 0.85) * RAD - this.chestPitch.x * A.pitchChest * this.aimShare + Math.cos(2 * ph - 1.2) * sw[2]! * on;
      qYaw(S, 0, this.body + tw); qExp(S, 4, pitch, 0, side); qMul(S, 0, S, 0, S, 4);
      qExp(S, 4, lz, 0, -lx); qMul(S, 0, S, 4, S, 0);
      this.spineTo(S, 0, w);
    }
    this.head(i, w * this.aimShare, 0.36);
  }
  /** Bend the spine so the chest reaches world rotation c[ci..], weight w. */
  private spineTo(c: F32, ci: number, w: number): void {
    const l = this.l;
    qMulInvA(S, 8, l, 0, c, ci);
    for (let b = 1; b <= 3; b++) { qPow(S, 12, S, 8, SPINE[b - 1]!); if (w > 0.999) qCopy(l, b * 4, S, 12); else qNlerp(l, b * 4, l, b * 4, S, 12, w); }
  }
  /** Neck and head look along the aim (fully when aiming, a little otherwise), as far as a neck goes. */
  private head(i: AnimInput, w: number, level: number): void {
    const l = this.l, A = tune.aim, st = this.st, hold = this.hold;
    qMul(S, 16, l, 0, l, 4); qMul(S, 16, S, 16, l, 8); qMul(S, 16, S, 16, l, 12); // chest, world
    const relaxed = this.mode === 'ground' ? 0.45 : 0;
    const g = lerp(relaxed, 1, w);
    if (g < 0.01) return;
    const yaw = w > 0.99 ? this.headYaw.x : this.body + clamp(angleDelta(this.body, this.headYaw.x), -1.2, 1.2), pitch = clamp(this.headPitch.x, -A.maxHeadPitch * RAD, A.maxHeadPitch * RAD) * 0.92 - st.head * RAD * 0.5;
    const cp = Math.cos(pitch), fx = Math.sin(yaw) * cp, fy = Math.sin(pitch), fz = Math.cos(yaw) * cp;
    qRot(S, 20, S, 16, 0, 1, 0);
    const ux = S[20]! * level, uy = S[21]! * level + 1 - level, uz = S[22]! * level;
    qLook(S, 24, fx, fy, fz, ux, uy, uz);
    if (hold?.raw.headTilt) { qExp(S, 28, 0, 0, hold.raw.headTilt * RAD * clamp01(this.aimR.x)); qMul(S, 24, S, 24, S, 28); } // cheek to the stock
    qMulInvA(S, 28, S, 16, S, 24);
    qLog(S, 20, S, 28);
    const a = Math.hypot(S[20]!, S[21]!, S[22]!), max = A.maxHeadYaw * RAD, k = a > max ? max / a : 1, n = this.neck, v = this.neckV;
    for (let d = 0; d < 3; d++) springStep(n, v, d, S[20 + d]! * k, 38, i.dt);
    qExp(S, 28, n[0]! * 0.42, n[1]! * 0.42, n[2]! * 0.42); qNlerp(l, 16, l, 16, S, 28, g);
    qExp(S, 28, n[0]! * 0.58, n[1]! * 0.58, n[2]! * 0.58); qNlerp(l, 20, l, 20, S, 28, g);
  }
  /** Turn of the head on the chest, as a rotation vector that is never allowed to jump. */
  private readonly neck = new Float32Array(3); private readonly neckV = new Float32Array(3);
  private cower(a: number): void {
    // Forearms over the head.
    for (const s of SIDES) {
      const sg = s ? -1 : 1, u = (s ? B.uarmR : B.uarmL) * 4;
      qEuler(S, 0, 0, -78 * sg, 48 * sg); qNlerp(this.l, u, this.l, u, S, 0, a);
      qEuler(S, 0, 0, -128 * sg, 0); qNlerp(this.l, u + 4, this.l, u + 4, S, 0, a);
    }
    for (let b = 1; b <= 5; b++) { qExp(S, 0, 9 * RAD * a, 0, 0); qMul(this.l, b * 4, this.l, b * 4, S, 0); }
  }

  /* ---- clips */
  private clipBase(i: AnimInput, dt: number): void {
    const d = this.def!, l = this.l, h = this.h, L = this.legs;
    const moving = d.legs === 'auto' && this.speed > 0.35;
    if (moving || (d.legs === 'auto' && this.clipUpper && this.speed > 0.2)) {
      // On the move: legs keep walking, the clip has the upper body.
      if (!this.clipUpper) { this.clipUpper = true; this.cut(0.12); }
      this.groundBase(i, dt);
      sample(this.clip!, this.clipT, LT, HI);
      for (let b = 1; b < B.thighL; b++) qCopy(l, b * 4, LT, b * 4);
      return;
    }
    if (this.clipUpper) { this.clipUpper = false; this.cut(0.12); }
    if (d.heading === 'body' && !this.anchored && d.legs === 'auto') { this.heading(i, dt); this.clipYaw = this.body; } else { L.gaitOn = false; L.moving = 0; }
    this.freeLegs();
    sample(this.clip!, this.clipT, l, HI);
    let yaw = this.clipYaw, ax = 0, az = 0;
    if (this.anchored) { const a = 1 - smooth((this.actionTime / Math.max(0.1, this.actionLength) - 0.35) / 0.55); yaw = i.yaw + this.anchorYaw * a; ax = this.anchorX * a; az = this.anchorZ * a; this.clipYaw = yaw; }
    this.body = yaw; this.bodyV = 0;
    qYaw(S, 0, yaw); qMul(l, 0, S, 0, l, 0);
    const sn = Math.sin(yaw), cs = Math.cos(yaw);
    h[0] = HI[0]! * cs + HI[2]! * sn + ax; h[1] = HI[1]!; h[2] = -HI[0]! * sn + HI[2]! * cs + az;
    this.in.hipYaw = yaw;
    if (this.spineW.x > 0.01 || d.spine > 0) this.lookAndAim(i, dt, 0, 0);
  }

  /* ---- tipped over: dive, floor slide, getting up, falling forward */
  private tippedBase(i: AnimInput, dt: number): void {
    const l = this.l, h = this.h, D = tune.dive, o = this.shape, L = this.legs;
    L.gaitOn = false; L.moving = 0; L.pathYaw = this.psi;
    const aimYaw = this.hold || this.mode !== 'fall' ? this.gunYaw.x : this.psi;
    if (this.mode === 'dive' && (Math.abs(i.diveDir.x) + Math.abs(i.diveDir.z) > 0.01)) this.dir = Math.atan2(i.diveDir.x, i.diveDir.z);
    // Roll round the body's long axis to keep facing the aim.
    if (this.mode === 'dive' || this.mode === 'land' || (this.mode === 'rise' && this.armed)) {
      const want = aimYaw + (this.hold ? this.hold.raw.chestYaw * 0.6 * RAD : 0), y = angleDelta(want, this.psi), w = this.mode === 'land' ? D.rollRate * 0.7 : D.rollRate, e = Math.exp(-w * dt), c = this.psiV + w * y;
      this.psi = this.psi + angleDelta(this.psi, want + (y + c * dt) * e); this.psiV = (this.psiV - w * c * dt) * e;
    } else if (this.mode === 'rise' && this.anchored) {
      const a = 1 - smooth((this.actionTime / this.riseLen - 0.3) / 0.6);
      this.psi = i.yaw + this.anchorYaw * a;
    }
    if (this.mode !== 'rise') weigh(angleDelta(this.psi, this.dir), this.w);
    let drop = 0, ax = 0, az = 0;
    if (this.mode === 'dive') {
      diveShape(i.diveT, this.w, o);
      const c = this.actionTime / D.coil;
      drop = c < 1.6 ? D.coilDrop * Math.sin(Math.PI * Math.min(1, c / 1.6)) : 0;
      const live = smooth(i.diveT / 0.3), t = this.actionTime * 3.1;
      o[LEG_L]! += Math.sin(t) * D.drift * live; o[LEG_R]! -= Math.sin(t + 0.5) * D.drift * live;
      o[LEG_L + 3]! += Math.sin(t * 0.8 + 1.2) * D.drift * live; o[LEG_R + 3]! += Math.sin(t * 0.9 + 2.9) * D.drift * live;
      o[CHEST]! += Math.sin(t * 0.7) * 1.2 * live;
      this.pushOff(i);
    } else if (this.mode === 'land') {
      landShape(this.actionTime, this.w, o);
      o[HEIGHT] = 0.1;
    } else if (this.mode === 'fall') {
      const u = clamp01(this.actionTime / this.actionLength), e = u * u * (1.6 - 0.6 * u);
      this.w.fill(0); this.w[0] = 1;
      landShape(this.actionTime - this.actionLength * 0.82, this.w, o);
      o[CHEST] = 84;
      const k = smooth(Math.min(1, u * 1.6));
      for (let c = LEG_L; c < CH; c++) o[c]! *= k;
      o[LEG_L + 3]! += 46 * Math.sin(Math.PI * Math.min(1, u * 1.25)); o[LEG_R + 3]! += 62 * Math.sin(Math.PI * Math.min(1, u * 1.15));
      o[LEG_L]! += 18 * Math.sin(Math.PI * Math.min(1, u * 1.3)); o[LEG_R]! += 26 * Math.sin(Math.PI * Math.min(1, u * 1.2));
      o[PELVIS]! *= e; o[CHEST]! *= Math.min(1, e * 1.25); o[TWIST]! *= e; o[HEIGHT] = lerp(0.88, 0.1, e);
    } else this.riseShape(i, o);
    if (this.anchored) { const a = 1 - smooth((this.actionTime / Math.max(0.1, this.actionLength) - 0.3) / 0.6); ax = this.anchorX * a; az = this.anchorZ * a; }
    // Pelvis and chest.
    tip(S, 32, this.dir, o[PELVIS]!); qYaw(S, 0, this.psi + o[TWIST]! * RAD); qMul(l, 0, S, 32, S, 0);
    tip(S, 32, this.dir, o[CHEST]!); qYaw(S, 0, this.psi); qMul(S, 32, S, 32, S, 0);
    qExp(S, 0, -this.chestPitch.x * 0.25 * (this.hold ? 1 : 0), 0, 0); qMul(S, 32, S, 32, S, 0);
    this.armsIdle();
    this.spineTo(S, 32, 1);
    this.head(i, this.mode === 'fall' ? 0.25 : this.mode === 'rise' && !this.armed ? 0.6 : 1, 0.42);
    legPose(o, l);
    h[0] = ax; h[2] = az; h[1] = o[HEIGHT]! - drop;
    this.body = this.psi; this.bodyV = this.psiV; this.in.hipYaw = this.psi; this.in.turnRate = this.psiV;
  }
  /** Arms for a body without a weapon in play while tipped over: loosely ahead of the shoulders. */
  private armsIdle(): void {
    const u = this.mode === 'fall' ? smooth(this.actionTime / 0.25) : 1;
    sample(this.idleClip, 0, LT, HI);
    for (const s of SIDES) {
      const sg = s ? -1 : 1, a = (s ? B.uarmR : B.uarmL) * 4;
      qCopy(this.l, a - 4, LT, a - 4); qCopy(this.l, a + 8, LT, a + 8);
      qEuler(S, 0, 0, -52 * sg, 26 * sg); qNlerp(this.l, a, LT, a, S, 0, u);
      qEuler(S, 0, 0, -84 * sg, 0); qNlerp(this.l, a + 4, LT, a + 4, S, 0, u);
    }
  }
  /** The leg left behind drives off the floor, then trails. */
  private pushOff(i: AnimInput): void {
    const L = this.legs, D = tune.dive;
    if (this.push === -2) {
      const f = L.feet, sx = Math.sin(this.dir), sz = Math.cos(this.dir);
      const back = (s: Side): number => (f[s].out[0]! - i.pos.x) * sx + (f[s].out[2]! - i.pos.z) * sz + (f[s].state === LOCK ? 0 : 0.6);
      this.push = i.grounded || this.actionTime < 0.05 ? (back(0) < back(1) ? 0 : 1) : -1;
      const free = this.push === 0 ? 1 : 0;
      if (this.push >= 0 && this.legFree[this.push as Side]) this.push = -1;
      if (this.push < 0) this.freeLegs();
      else { if (!this.legFree[free]) { this.legFree[free] = true; this.legCut[free] = true; } const g = f[this.push as Side]; if (g.state !== LOCK) { g.state = LOCK; g.lock.set(g.out); g.lock[1] = i.pos.y + REST[B.toeL * 3 + 1]!; } }
    }
    if (this.push < 0) return;
    const s = this.push as Side, f = L.feet[s];
    const far = Math.hypot(f.lock[0]! - i.pos.x, f.lock[2]! - i.pos.z);
    if (this.actionTime > D.push || far > 0.72) { this.push = -1; this.freeLegs(); }
  }
  /** Lying to standing: untip, rise, plant one foot and then the other. */
  private riseShape(i: AnimInput, o: F32): void {
    const R = tune.recover, u = clamp01(this.actionTime / this.riseLen), L = this.legs;
    landShape(9, this.w, o);
    const k = keys(R.times, R.tilt, u), y = keys(R.times, R.height, u);
    const stand = lerp(tune.stance.idle.hips[1]!, tune.stance.aim.hips[1]!, clamp01(this.aimR.x)) - this.st.drop;
    o[PELVIS]! *= k; o[CHEST]! *= k * lerp(0.78, 0.6, u); o[TWIST]! *= k;
    o[HEIGHT] = lerp(this.riseFrom, stand, y);
    const first = this.w[1]! > 0.4 ? 1 : 0;
    for (const n of SIDES) {
      const s = (n === 0 ? first : 1 - first) as Side;
      if (!this.rose[s] && u >= R.steps[n]!) { this.rose[s] = true; L.adopt(s, this.pose.p, this.pose.q); L.stepNow(s, R.stepTime * this.riseLen * (this.armed ? 1 : 0.8)); this.legFree[s] = false; }
    }
    void i;
  }

  private catchRagdoll(i: AnimInput): void {
    this.ragdoll = false;
    // Where the get-up starts if it were played on the spot; the rest is made up while the body rises.
    let hx = 0, hz = 0;
    if (this.mode === 'clip' && this.clip) {
      sample(this.clip, this.clipT, LT, HI);
      const sn = Math.sin(this.ragYaw), cs = Math.cos(this.ragYaw);
      hx = HI[0]! * cs + HI[2]! * sn; hz = -HI[0]! * sn + HI[2]! * cs;
    }
    this.anchored = true;
    this.anchorX = this.ragHips[0]! - i.pos.x - hx; this.anchorZ = this.ragHips[2]! - i.pos.z - hz; this.anchorYaw = angleDelta(i.yaw, this.ragYaw);
    for (let k = 0; k < 3; k++) this.wasH[k] = this.ragHips[k]! - (k === 0 ? i.pos.x : k === 1 ? i.pos.y : i.pos.z);
    this.was2H.set(this.wasH);
    this.psi = this.ragYaw; this.dir = this.ragYaw;
    this.arms.reset();
    this.grip.set(0); this.aimL.set(0); this.aimR.set(0); this.spineW.set(0);
  }

  /* ---- hits, recoil, breath */
  private staggerNow(): number {
    const t = this.actionTime / Math.max(0.05, this.actionLength);
    return t < 0.18 ? smooth(t / 0.18) : 1 - smooth((t - 0.3) / 0.7);
  }
  private additive(dt: number): void {
    const a = this.add, F = tune.flinch;
    a.fill(0);
    if (this.flinching) {
      const zw = F.damp * F.rate, wd = F.rate * Math.sqrt(1 - F.damp * F.damp), e = Math.exp(-zw * dt), c = Math.cos(wd * dt), s = Math.sin(wd * dt), top = F.max * RAD;
      let most = 0;
      for (let k = 3; k < N * 3; k++) {
        const x = this.fx[k]!, v = this.fv[k]!, b = (v + zw * x) / wd;
        this.fx[k] = clamp(e * (x * c + b * s), -top, top); this.fv[k] = e * (v * c - (zw * b + wd * x) * s);
        a[k] = this.fx[k]!; most = Math.max(most, Math.abs(this.fx[k]!), Math.abs(this.fv[k]!) * 0.05);
      }
      if (most < 0.0006) { this.flinching = false; this.fx.fill(0); this.fv.fill(0); }
    }
    // Recoil rocks the torso back along the aim; the head rides it.
    const sy = Math.sin(this.gunYaw.x), cy = Math.cos(this.gunYaw.x), tp = -this.torsoP.x, ty = this.torsoY.x;
    if (Math.abs(tp) + Math.abs(ty) > 1e-5) {
      for (let b = 1; b <= 3; b++) { a[b * 3]! += cy * tp * 0.34; a[b * 3 + 1]! += ty * 0.34; a[b * 3 + 2]! -= sy * tp * 0.34; }
      a[B.head * 3]! -= cy * tp * 0.7; a[B.head * 3 + 2]! += sy * tp * 0.7; a[B.head * 3 + 1]! -= ty * 0.8;
    }
    if (this.st.servo > 0 && Math.abs(this.ring.x) > 1e-4) for (let b = 1; b <= 3; b++) a[b * 3 + 1]! += this.ring.x * 0.33;
    if (this.stagW.x > 0.002) {
      const T = tune.stagger, s = this.stagW.x * RAD, x = this.stagZ, z = -this.stagX;
      for (let b = 1; b <= 3; b++) { a[b * 3]! += (x * T.chest * s) / 3; a[b * 3 + 2]! += (z * T.chest * s) / 3; }
      a[B.head * 3]! += x * T.head * s * Math.cos(this.time * 9); a[B.head * 3 + 2]! += z * T.head * s * Math.cos(this.time * 9);
    }
    if (this.mode === 'ground') {
      const br = Math.sin(this.time * tune.body.breath * 6.283) * 0.011 * tune.body.breathAmp * (this.st.servo ? 0 : 1);
      const bs = Math.sin(this.body), bc = Math.cos(this.body);
      a[B.spine3 * 3]! -= bc * br; a[B.spine3 * 3 + 2]! += bs * br; a[B.head * 3]! += bc * br * 0.8; a[B.head * 3 + 2]! -= bs * br * 0.8;
    }
  }

  /** Vertical extras of the last frame (landing dip, knee bend, stagger), metres. */
  private dip = 0;
  private get onFeet(): boolean {
    return this.mode === 'ground' || (this.mode === 'clip' && this.clipUpper);
  }
  private trunk(i: AnimInput, dt: number, p: F32, q: F32): void {
    const l = this.l, h = this.h, a = this.add, on = this.onFeet;
    this.dip = (on ? this.bob.x : 0) - tune.stagger.drop * this.stagW.x;
    p[0] = i.pos.x + h[0]! + this.hipX.x; p[1] = i.pos.y + h[1]! + this.hipY.x + this.dip; p[2] = i.pos.z + h[2]! + this.hipZ.x;
    qCopy(q, 0, l, 0);
    if (!this.legFree[0] || !this.legFree[1]) {
      const n = this.in, held = this.mode === 'dive' ? this.push : -1;
      this.legs.place(n, this.baseX, this.baseZ, held);
      const only = this.legFree[0] ? 1 : this.legFree[1] ? 0 : -1, d = this.legs.fit(p, q, dt, only);
      if (on) { p[1]! -= d; this.dip -= d; }
    }
    for (let b = 1; b < B.thighL; b++) {
      const k = b * 3, x = a[k]!, y = a[k + 1]!, z = a[k + 2]!, up = PARENT[b]! * 4;
      qCopy(LT, b * 4, l, b * 4);
      if (x !== 0 || y !== 0 || z !== 0) { qRotInv(S, 0, q, up, x, y, z); qExp(S, 4, S[0]!, S[1]!, S[2]!); qMul(LT, b * 4, S, 4, LT, b * 4); }
    }
    fk(LT, p, q, 1, B.thighL);
    // Off its feet: rest on the floor, never in it.
    if (!on) {
      let need = 0;
      for (let k = 0; k < SUP.length; k += 5) { const b = SUP[k]!; qRot(S, 0, q, b * 4, SUP[k + 1]! - REST[b * 3]!, SUP[k + 2]! - REST[b * 3 + 1]!, SUP[k + 3]! - REST[b * 3 + 2]!); need = Math.max(need, i.pos.y + SUP[k + 4]! - p[b * 3 + 1]! - S[1]!); }
      need = this.rate3(0, need);
      if (need > 0) { for (let b = 0; b < B.thighL; b++) p[b * 3 + 1]! += need; this.h[1]! += need; this.wasH[1]! += need; }
    } else this.held[0] = 0;
  }
  /** Being pushed up out of the floor takes a few frames, never one. */
  private readonly held = new Float32Array(2);
  private rate3(k: Side, want: number): number {
    const dt = this.in.dt;
    return (this.held[k] = this.held[k]! + clamp(want - this.held[k]!, -3 * dt, 4.5 * dt));
  }

  /** How fast a leg joint may turn (rad/s): held down while two plans are being blended, then let go again gradually. */
  private pace = 42;
  private legwork(p: F32, q: F32): void {
    const l = this.l, floor = this.in.y;
    this.pace = this.inert.gap > 0.12 ? 21 : Math.min(42, this.pace + 90 * this.in.dt);
    let lift = 0;
    for (const s of SIDES) {
      const t = LEG[s].a;
      if (!this.legFree[s]) continue;
      for (let b = t; b < t + 4; b++) {
        const k = b * 3;
        qMul(q, b * 4, q, PARENT[b]! * 4, l, b * 4);
        if (this.flinching && (this.add[k] !== 0 || this.add[k + 1] !== 0)) { qExp(S, 0, this.add[k]!, this.add[k + 1]!, this.add[k + 2]!); qMul(q, b * 4, S, 0, q, b * 4); }
      }
      this.chainLeg(t, p, q);
      // A leg that stands steeply on the floor carries the body up; one that lies flat is swung clear instead.
      for (let j = 1; j < 4; j++) {
        const y = floor + CLEAR[j]! - p[(t + j) * 3 + 1]!;
        if (y <= 0) continue;
        const dx = p[(t + j) * 3]! - p[t * 3]!, dy = p[(t + j) * 3 + 1]! - p[t * 3 + 1]!, dz = p[(t + j) * 3 + 2]! - p[t * 3 + 2]!;
        lift = Math.max(lift, y * smooth((-dy / Math.max(1e-3, Math.sqrt(dx * dx + dy * dy + dz * dz)) - 0.3) / 0.45));
      }
    }
    lift = this.rate3(1, lift);
    if (lift > 0) {
      for (let b = 0; b < B.thighL; b++) p[b * 3 + 1]! += lift;
      this.wasH[1]! += lift;
    }
    for (const s of SIDES) {
      const t = LEG[s].a;
      if (this.legFree[s]) {
        if (lift > 0) for (let b = t; b < t + 4; b++) p[b * 3 + 1]! += lift;
        for (let j = 1; j < 4; j++) this.clear(t + j - 1, t + j, floor + CLEAR[j]!, p, q);
        this.steady(t, p, q, this.mode === 'clip' ? this.pace : Math.min(21, this.pace));
      } else {
        this.legs.solve(s, p, q, l, this.in.hipYaw);
        this.steady(t, p, q, this.pace);
      }
    }
  }
  /** A free leg only swings so fast, whatever pushed it. Leaves the final parent-relative rotations in l. */
  private steady(t: number, p: F32, q: F32, most: number): void {
    const l = this.l, top = most * this.in.dt;
    let slow = false;
    for (let b = t; b < t + 4; b++) {
      const i = b * 4, a = PARENT[b]! * 4;
      qMulInvA(l, i, q, a, q, i);
      const d = Math.min(1, Math.abs(l[i]! * this.legWas[i]! + l[i + 1]! * this.legWas[i + 1]! + l[i + 2]! * this.legWas[i + 2]! + l[i + 3]! * this.legWas[i + 3]!)), turn = 2 * Math.acos(d);
      if (turn > top && top > 0) { qSlerp(l, i, this.legWas, i, l, i, top / turn); slow = true; }
      if (slow) qMul(q, i, q, a, l, i);
    }
    if (slow) this.chainLeg(t, p, q);
  }
  private readonly legWas = new Float32Array(N * 4);
  /** Positions of a leg's joints from its world rotations. */
  private chainLeg(t: number, p: F32, q: F32): void {
    for (let b = t; b < t + 4; b++) { const a = PARENT[b]!; qRot(p, b * 3, q, a * 4, OFF[b * 3]!, OFF[b * 3 + 1]!, OFF[b * 3 + 2]!); for (let k = 0; k < 3; k++) p[b * 3 + k]! += p[a * 3 + k]!; }
  }
  /** If joint b (end of bone a) is below y, swing bone a and all below it up until it is not. */
  private clear(a: number, b: number, y: number, p: F32, q: F32): void {
    const by = p[b * 3 + 1]!;
    if (by >= y) return;
    const dx = p[b * 3]! - p[a * 3]!, dy = by - p[a * 3 + 1]!, dz = p[b * 3 + 2]! - p[a * 3 + 2]!, len = Math.sqrt(dx * dx + dy * dy + dz * dz), r = Math.hypot(dx, dz);
    if (r < 1e-3) return;
    const now = Math.asin(clamp(dy / len, -1, 1)), want = Math.asin(clamp((y - p[a * 3 + 1]!) / len, -0.98, 0.98)), turn = want - now;
    // Axis = direction x up.
    qExp(S, 0, (-dz / r) * turn, 0, (dx / r) * turn);
    const t = a <= B.toeL ? B.toeL : B.toeR;
    for (let k = a; k <= t; k++) qMul(q, k * 4, S, 0, q, k * 4);
    this.chainLeg(a <= B.toeL ? B.thighL : B.thighR, p, q);
  }

  private reach(i: AnimInput, dt: number, p: F32, q: F32): void {
    const n = this.armIn, st = this.st;
    n.dt = dt; n.time = this.time; n.hold = this.hold; n.aimL = clamp01(this.aimL.x); n.aimR = clamp01(this.aimR.x);
    n.yaw = this.gunYaw.x + this.offYaw.x; n.pitch = this.gunPitch.x + this.offPitch.x; n.swing = clamp01(this.swing.x); n.grip = clamp01(this.grip.x);
    n.elbow = st.elbow; n.sway = st.sway; n.reach = st.reach * (this.mode === 'dive' ? tune.dive.reach : 1); n.floor = this.mode === 'ground' ? -1e9 : i.pos.y;
    n.blending = this.inert.gap > 0.12;
    this.arms.solve(n, p, q, this.l);
    this.pushHand(i, dt, p, q);
  }
  /** Getting up: a hand on the floor takes the weight for the first half. */
  private pushHand(i: AnimInput, dt: number, p: F32, q: F32): void {
    const u = this.mode === 'rise' ? this.actionTime / this.riseLen : 1, on = this.mode === 'rise' && this.plant >= 0 && u < 0.4;
    const first = on && this.plantW.x < 0.01;
    if (first) { this.planted = this.plant === 2 ? 3 : 1 << this.plant; this.plantDir = this.dir; }
    this.plantW.step(on ? 1 : 0, 22, 1, dt);
    const w = clamp01(this.plantW.x);
    if (w < 0.004) return;
    for (const s of SIDES) {
      if (!(this.planted & (1 << s))) continue;
      const m = ARM[s], sg = s ? -1 : 1, c = Math.cos(this.plantDir), d = Math.sin(this.plantDir);
      const a = m.a * 3;
      if (on && u < 0.1) { this.plantAt[0] = p[a]! + (sg * c * 0.2 + d * 0.1); this.plantAt[2] = p[a + 2]! + (-sg * d * 0.2 + c * 0.1); }
      let tx = this.plantAt[0]!, tz = this.plantAt[2]!;
      if (this.planted === 3) { tx = p[a]! + (sg * c * 0.2 + d * 0.08); tz = p[a + 2]! + (-sg * d * 0.2 + c * 0.08); }
      S[8] = tx; S[9] = i.pos.y + 0.05; S[10] = tz;
      arcLerp(S, 12, p, a, p, m.c * 3, S, 8, w);
      const hx = S[12]!, hy = S[13]!, hz = S[14]!;
      const dx = hx - p[a]!, dy = hy - p[a + 1]!, dz = hz - p[a + 2]!, dn = 1 / Math.max(1e-4, Math.sqrt(dx * dx + dy * dy + dz * dz)), H = this.plantElbow[s], ch = B.spine3 * 4;
      if (first) { qRot(S, 0, q, m.a * 4, 0, 0, -1); const ex = p[m.c * 3]! - p[a]!, ey = p[m.c * 3 + 1]! - p[a + 1]!, ez = p[m.c * 3 + 2]! - p[a + 2]!, en = 1 / Math.max(1e-4, Math.hypot(ex, ey, ez)); H.seed(q, ch, ex * en, ey * en, ez * en, S[0]!, S[1]!, S[2]!); qCopy(this.plantQ, s * 4, q, m.c * 4); }
      qRot(S, 0, q, m.a * 4, 0, 0, -1);
      H.steer(S, q, ch, dx * dn, dy * dn, dz * dn, lerp(S[0]!, sg * c * 0.7 - d * 0.6, w), lerp(S[1]!, 0.5, w), lerp(S[2]!, -sg * d * 0.7 - c * 0.6, w), dt);
      ik(m, p, q, hx, hy, hz, S[0]!, S[1]!, S[2]!);
      this.arms.reroll(s, q, 1 - w);
      // Palm down, fingers the way the head points; turned into it, never snapped.
      qFrame(S, 4, d * sg, 0, c * sg, 0, 1, 0);
      qSlerp(S, 4, q, m.c * 4, S, 4, w);
      const Q = this.plantQ, o = s * 4, turn = 2 * Math.acos(Math.min(1, Math.abs(S[4]! * Q[o]! + S[5]! * Q[o + 1]! + S[6]! * Q[o + 2]! + S[7]! * Q[o + 3]!))), most = 17 * dt;
      if (turn > most) qSlerp(Q, o, Q, o, S, 4, most / turn); else qCopy(Q, o, S, 4);
      qCopy(q, m.c * 4, Q, o);
      this.arms.resocket(p, q);
    }
  }
  /** Bit 0 left, bit 1 right: hands on the floor, kept until they have let go. */
  private planted = 0;
  private plantDir = 0;
  private readonly plantQ = new Float32Array(8);
  private readonly plantElbow = [new Hinge(), new Hinge()] as const;
}
const ID = new Float32Array([0, 0, 0, 1]);
/** Least height of knee, ankle and toe above the floor. */
const CLEAR = [0, 0.062, 0.056, 0.022];
/** The joint each bone points at, for turning hits into bends. */
const CHILD = [1, 2, 3, 4, 5, -1, 7, 8, 9, -1, 11, 12, 13, -1, 15, 16, 17, -1, 19, 20, 21, -1];
function keys(t: readonly number[], v: readonly number[], u: number): number {
  let i = 0;
  while (i < t.length - 2 && u > t[i + 1]!) i++;
  const a = v[i]!, b = v[i + 1]!, h = t[i + 1]! - t[i]!, x = clamp01((u - t[i]!) / h);
  const ma = i > 0 ? ((b - v[i - 1]!) / (t[i + 1]! - t[i - 1]!)) * h : b - a, mb = i < t.length - 2 ? ((v[i + 2]! - a) / (t[i + 2]! - t[i]!)) * h : 0;
  const x2 = x * x, x3 = x2 * x;
  return (2 * x3 - 3 * x2 + 1) * a + (x3 - 2 * x2 + x) * ma + (3 * x2 - 2 * x3) * b + (x3 - x2) * mb;
}
