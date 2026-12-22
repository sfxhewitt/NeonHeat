/**
 * Feet on the ground. Forward-only cycles become movement in any direction at any speed: cadence and stride come from a
 * table, the foot paths are scaled and turned to match the ground, planted toes are locked in the world and let go
 * smoothly, and when standing the feet stay put until the body has left them behind, then step after it.
 */
import tune from '../../content/anim.json';
import { TAU, angleDelta, clamp, clamp01, lerp, smooth } from '../core/math';
import { footTrack, gaitTime, takeYaw, toeOffset, type ClipBank, type Gait } from './clips';
import { qArc, qExp, qIdent, qMul, qMulInvA, qNlerp, qNorm, qRot, qYaw, springStep, type F32 } from './quat';
import { B, Hinge, LEG, OFF, REST, SIDES, ik, type Side } from './rig';

const RAD = Math.PI / 180;
export const FOLLOW = 0, LOCK = 1, STEP = 2;
const TOE_Y = REST[B.toeL * 3 + 1]!;
const LEGLEN = LEG[0].l1 + LEG[0].l2;

/** Everything the feet need to know this frame. World space; yaw 0 faces +Z. */
export interface LegsIn {
  dt: number;
  x: number; y: number; z: number; // feet point of the actor
  /** Pelvis heading, and the way the feet point when standing. */
  hipYaw: number;
  /** Ground speed and heading of travel. */
  speed: number;
  dirYaw: number;
  crouch: number;
  aim: number;
  width: number; // stance width factor
  step: number; // step time factor
  cadence: number; // seconds-per-cycle factor
  turnRate: number; // rad/s the pelvis is turning: quick turns take quick steps
}

export class Foot {
  /** Toe x, y, z and foot heading: where it is, where it wants to be, and the decaying gap between the two. */
  readonly out = new Float32Array(4);
  readonly tgt = new Float32Array(4);
  readonly tgtV = new Float32Array(4);
  readonly off = new Float32Array(4);
  readonly offV = new Float32Array(4);
  readonly lock = new Float32Array(4);
  /** Foot rotation once its heading is taken away (heel strike, push-off). */
  readonly rest = new Float32Array([0, 0, 0, 1]);
  readonly from = new Float32Array(4);
  readonly fromRest = new Float32Array([0, 0, 0, 1]);
  state = LOCK;
  t = 0; // step progress, seconds
  dur = 0.24;
  heel = 0; // extra heel raise to reach (rad)
  readonly knee = new Hinge();
  /** Speed of the footfall that happened this frame, 0 = none. For footstep sounds. */
  fell = 0;
}

const S = new Float32Array(24);
const near = (t: number, keys: readonly (readonly number[])[], col: number): number => {
  let i = 0;
  while (i < keys.length - 2 && t > keys[i + 1]![0]!) i++;
  const a = keys[i]!, b = keys[i + 1]!;
  return lerp(a[col]!, b[col]!, clamp01((t - a[0]!) / (b[0]! - a[0]!)));
};

/** Standing, aiming and crouching versions of one number. */
export const blend3 = (a: readonly number[], b: readonly number[], c: readonly number[], k: number, aim: number, crouch: number): number => lerp(lerp(a[k]!, b[k]!, aim), c[k]!, crouch);

export class Legs {
  phase = 0;
  gaitOn = false;
  back = false; // cycle runs in reverse
  walk = 1; jog = 0; sprint = 0; // shares of the upright cycles
  moving = 0; // eased 0..1
  period = 1; bounce = 1; lift = 1; raise = 0;
  drop = 0; // how far the pelvis must sink for the feet to reach
  readonly feet: readonly [Foot, Foot] = [new Foot(), new Foot()];
  private dropV = 0;
  private since = 0; // seconds since the last step began
  private fresh = true;
  /** Heading the cycle runs along (the way of travel, or its opposite when backing up). */
  pathYaw = 0;

  constructor(private readonly bank: ClipBank, private readonly walkId: 'walk' | 'formal') {}

  /** Cadence and cycle shares for this speed. Call once per frame before sampling the clips. True if the cycle jumped. */
  advance(i: LegsIn, facing: number): boolean {
    const g = tune.gait, b = tune.body, s = i.speed;
    this.walk = near(s, g.table, 2); this.jog = near(s, g.table, 3); this.sprint = near(s, g.table, 4);
    this.bounce = near(s, g.table, 5); this.lift = near(s, g.table, 6); this.raise = near(s, g.table, 7);
    this.period = lerp(near(s, g.table, 1), near(s, g.crouch, 1), i.crouch) * i.cadence;
    const was = this.gaitOn;
    this.gaitOn = was ? s > g.stop : s > g.start;
    const rel = angleDelta(facing, i.dirYaw), wasBack = this.back;
    if (this.gaitOn) {
      const a = Math.abs(rel) / RAD;
      this.back = this.back ? a > b.toFront : a > b.toBack;
      if (!was) this.back = a > 95;
      this.pathYaw = this.back ? i.dirYaw + Math.PI : i.dirYaw;
    }
    const turned = this.gaitOn && was && wasBack !== this.back;
    if (this.gaitOn && !was) this.phase = this.firstStep(i);
    // Same legs, other way round: mirror the phase in time so the feet are where they were.
    else if (turned) this.phase = 0.5 - this.phase;
    if (this.gaitOn) this.phase += ((this.back ? -1 : 1) * i.dt) / this.period;
    this.phase -= Math.floor(this.phase);
    this.moving += (smooth((s - 0.12) / 0.75) - this.moving) * (1 - Math.exp(-14 * i.dt));
    return turned || (this.gaitOn && !was && this.moving > 0.2);
  }
  /** Which foot swings first: the one left behind, or the outer one when setting off sideways. */
  private firstStep(i: LegsIn): number {
    const sx = Math.sin(i.dirYaw), sz = Math.cos(i.dirYaw), l = this.feet[0].out, r = this.feet[1].out;
    const ahead = (l[0]! - r[0]!) * sx + (l[2]! - r[2]!) * sz;
    const side = Math.sin(angleDelta(i.hipYaw, i.dirYaw));
    const left = Math.abs(side) > 0.6 ? side > 0 : ahead < 0;
    const p = left ? 0.52 : 0.02;
    return this.back ? 0.5 - p + 1 : p;
  }

  /** Put the feet straight where a standing body would have them. */
  reset(i: LegsIn): void {
    this.gaitOn = false; this.moving = 0; this.drop = 0; this.dropV = 0; this.phase = 0; this.back = false;
    for (const s of SIDES) {
      const f = this.feet[s];
      this.stand(i, s, f);
      f.out.set(f.tgt); f.lock.set(f.tgt); f.off.fill(0); f.offV.fill(0); f.tgtV.fill(0); f.heel = 0; f.state = LOCK; f.knee.reset();
    }
    this.fresh = true;
  }
  /** The feet were driven by a pose (dive, clip) and are wanted back on the ground: take over from where they are. */
  adopt(side: Side, p: F32, q: F32): void {
    const f = this.feet[side], t = side ? B.toeR : B.toeL, a = side ? B.footR : B.footL;
    for (let k = 0; k < 4; k++) f.rest[k] = q[a * 4 + k]!;
    f.out[3] = takeYaw(f.rest, 0);
    f.out[0] = p[t * 3]!; f.out[1] = p[t * 3 + 1]!; f.out[2] = p[t * 3 + 2]!;
    f.off.fill(0); f.offV.fill(0); f.heel = 0;
    f.state = FOLLOW;
    this.fresh = true;
    // The knee starts from where it is, too.
    const h = LEG[side].a, dx = p[a * 3]! - p[h * 3]!, dy = p[a * 3 + 1]! - p[h * 3 + 1]!, dz = p[a * 3 + 2]! - p[h * 3 + 2]!, n = 1 / Math.max(1e-4, Math.sqrt(dx * dx + dy * dy + dz * dz));
    qRot(S, 8, q, h * 4, 0, 0, 1);
    f.knee.seed(q, 0, dx * n, dy * n, dz * n, S[8]!, S[9]!, S[10]!);
  }
  /** Start a planned step to the standing spot (getting up). */
  stepNow(side: Side, seconds: number): void {
    this.begin(this.feet[side], seconds);
  }
  private begin(f: Foot, dur: number): void {
    f.state = STEP; f.t = 0; f.dur = dur;
    f.from.set(f.out); f.fromRest.set(f.rest);
    this.since = 0;
  }

  private stand(i: LegsIn, s: Side, f: Foot): void {
    const st = tune.stance, k = s ? 'r' : 'l', a = st.idle[k], b = st.aim[k], c = st.crouch[k];
    const x = blend3(a, b, c, 0, i.aim, i.crouch) * i.width, z = blend3(a, b, c, 1, i.aim, i.crouch), sn = Math.sin(i.hipYaw), cs = Math.cos(i.hipYaw);
    f.tgt[0] = i.x + x * cs + z * sn; f.tgt[1] = i.y + TOE_Y; f.tgt[2] = i.z - x * sn + z * cs;
    f.tgt[3] = i.hipYaw + blend3(a, b, c, 2, i.aim, i.crouch) * RAD * (i.width > 1 ? i.width : 1);
    qExp(S, 0, blend3(a, b, c, 3, i.aim, i.crouch) * RAD, 0, 0);
  }
  private stride(i: LegsIn, s: Side, f: Foot, baseX: number, baseZ: number): void {
    const c = i.crouch, u = 1 - c, gu = this.bank.gaits;
    this.along = 0; this.side = 0; this.up = 0; this.turn = 0; this.sum = 0;
    S[8] = 0; S[9] = 0; S[10] = 0; S[11] = 0;
    this.cycle(gu[this.walkId], s, this.walk * u, this.lift, i.speed);
    this.cycle(gu.jog, s, this.jog * u, this.lift, i.speed);
    this.cycle(gu.sprint, s, this.sprint * u, this.lift, i.speed);
    this.cycle(gu.crouch, s, c, 1, i.speed);
    const n = 1 / Math.max(this.sum, 1e-3), along = this.along * n, side = this.side * n * (0.92 + 0.16 * i.width), up = this.up * n, yaw = this.turn * n;
    const hs = Math.sin(i.hipYaw), hc = Math.cos(i.hipYaw), ps = Math.sin(this.pathYaw), pc = Math.cos(this.pathYaw);
    f.tgt[0] = i.x + (baseX + side) * hc + baseZ * hs + along * ps;
    f.tgt[1] = i.y + TOE_Y + Math.max(0, up);
    f.tgt[2] = i.z - (baseX + side) * hs + baseZ * hc + along * pc;
    f.tgt[3] = i.hipYaw + angleDelta(i.hipYaw, this.pathYaw) * 0.7 + yaw;
    S[0] = S[8]!; S[1] = S[9]!; S[2] = S[10]!; S[3] = S[11]!;
    qNorm(S, 0);
  }

  // Running sums of stride(): how far along the path, sideways, up, foot heading, total share.
  private along = 0; private side = 0; private up = 0; private turn = 0; private sum = 0;
  private cycle(g: Gait, s: Side, w: number, lift: number, speed: number): void {
    if (w < 0.01) return;
    const k = (speed * this.period) / g.stride;
    footTrack(g, s, gaitTime(g, this.phase), S, 12, S, 16);
    const y = takeYaw(S, 16), p = clamp(k + 0.25, 0.35, 1);
    this.along += w * S[14]! * k; this.side += w * S[12]!; this.up += w * (S[13]! - TOE_Y) * lift; this.turn += w * y; this.sum += w;
    const sg = S[8]! * S[16]! + S[9]! * S[17]! + S[10]! * S[18]! + S[11]! * S[19]! < 0 ? -w : w;
    S[8]! += S[16]! * sg * p; S[9]! += S[17]! * sg * p; S[10]! += S[18]! * sg * p; S[11]! += S[19]! * sg;
  }

  /**
   * Move the feet for this frame. (baseX, baseZ) is the pelvis offset from the feet point in pelvis axes. `held` keeps a
   * foot planted no matter what (the push of a dive).
   */
  place(i: LegsIn, baseX: number, baseZ: number, held = -1): void {
    const g = tune.gait, dt = i.dt;
    this.since += dt; this.dt = dt;
    const c = i.crouch, bx = this.fresh ? 0 : i.x - this.lastX, bz = this.fresh ? 0 : i.z - this.lastZ;
    this.lastX = i.x; this.lastZ = i.z;
    for (const s of SIDES) {
      const f = this.feet[s], T = f.tgt, V = f.tgtV, O = f.off, W = f.offV;
      const px = T[0]!, py = T[1]!, pz = T[2]!, pw = T[3]!;
      f.fell = 0;
      if (this.gaitOn) this.stride(i, s, f, baseX, baseZ); else this.stand(i, s, f);
      if (this.fresh || dt <= 0) V.fill(0);
      else { V[0] = (T[0]! - px) / dt; V[1] = (T[1]! - py) / dt; V[2] = (T[2]! - pz) / dt; V[3] = angleDelta(pw, T[3]!) / dt; }
      if (this.gaitOn !== this.wasOn || this.fresh) {
        // A different idea of where the foot should be: keep it where it is and let the gap close.
        for (let k = 0; k < 3; k++) { O[k] = f.out[k]! - T[k]!; W[k] = 0; }
        O[3] = angleDelta(T[3]!, f.out[3]!); W[3] = 0; V.fill(0);
      }
      const rx = S[0]!, ry = S[1]!, rz = S[2]!, rw = S[3]!; // wanted rest rotation
      let ease = 26, landed = false;
      if (this.gaitOn && held !== s) {
        const mid = s ? 0.75 : 0.25, gu = this.bank.gaits, wk = gu[this.walkId];
        const half = lerp(this.walk * wk.before[s] + this.jog * gu.jog.before[s] + this.sprint * gu.sprint.before[s], gu.crouch.before[s], c);
        let rel = this.phase - mid;
        rel -= Math.round(rel);
        const down = Math.abs(rel) < half && T[1]! < i.y + 0.05;
        if (f.state === STEP) f.state = FOLLOW;
        if (f.state === LOCK) {
          const ex = f.lock[0]! - T[0]!, ez = f.lock[2]! - T[2]!;
          if (!down || ex * ex + ez * ez > g.drift * g.drift) f.state = FOLLOW;
        } else if (down && Math.hypot(O[0]!, O[2]!) < g.drift * 0.8) {
          f.state = LOCK; f.lock.set(f.out); f.fell = Math.max(0.3, i.speed);
        }
      } else if (held !== s) {
        const o = this.feet[s ? 0 : 1];
        if (f.state === FOLLOW) this.begin(f, g.stepTime * i.step * (0.75 + 0.5 * clamp01(Math.hypot(O[0]!, O[2]!) / 0.5)));
        else if (f.state === LOCK) {
          const e = Math.hypot(f.lock[0]! - T[0]!, f.lock[2]! - T[2]!) / (g.stepError * (1 + 0.4 * c)), ey = Math.abs(angleDelta(f.lock[3]!, T[3]!)) / (g.stepYaw * RAD);
          const want = Math.max(e, ey), other = Math.max(Math.hypot(o.lock[0]! - o.tgt[0]!, o.lock[2]! - o.tgt[2]!) / g.stepError, Math.abs(angleDelta(o.lock[3]!, o.tgt[3]!)) / (g.stepYaw * RAD));
          if (want > 1 && o.state !== STEP && this.since > g.stepGap && (want >= other || o.state !== LOCK)) this.begin(f, (g.stepTime * i.step) / (1 + clamp(Math.abs(i.turnRate) * 0.11, 0, 0.9)));
        }
      }
      if (held === s) f.state = LOCK;
      if (f.state === LOCK) {
        O[0] = f.lock[0]! - T[0]!; O[2] = f.lock[2]! - T[2]!; O[3] = angleDelta(T[3]!, f.lock[3]!);
        W[0] = -V[0]!; W[2] = -V[2]!; W[3] = -V[3]!;
        springStep(O, W, 1, 0, 30, dt);
      } else if (f.state === STEP) {
        f.t += dt;
        const u = clamp01(f.t / f.dur), e = smooth(u) * 0.75 + u * 0.25, up = Math.sin(Math.PI * u);
        const far = Math.hypot(T[0]! - f.from[0]!, T[2]! - f.from[2]!);
        const h = (g.stepLift * (0.45 + clamp01(far / 0.35) * 0.75)) * up;
        O[0] = (f.from[0]! - T[0]!) * (1 - e); O[1] = (f.from[1]! - T[1]!) * (1 - e) + h; O[2] = (f.from[2]! - T[2]!) * (1 - e); O[3] = angleDelta(T[3]!, f.from[3]!) * (1 - e);
        W.fill(0);
        qNlerp(f.rest, 0, f.fromRest, 0, S, 0, e);
        qExp(S, 4, 0.5 * Math.sin(Math.PI * Math.min(1, u * 1.25)) * (0.4 + clamp01(far / 0.4)), 0, 0);
        qMul(f.rest, 0, f.rest, 0, S, 4);
        ease = 0;
        if (u >= 1) landed = true;
      } else for (let k = 0; k < 4; k++) springStep(O, W, k, 0, g.release, dt);
      if (f.state !== LOCK && dt > 0) {
        // However the plan changes, a foot only flies and turns so fast (seen from the body).
        const mx = T[0]! + O[0]! - f.out[0]! - bx, my = T[1]! + O[1]! - f.out[1]!, mz = T[2]! + O[2]! - f.out[2]! - bz, ms = Math.sqrt(mx * mx + my * my + mz * mz), top = (7 + i.speed) * dt;
        if (ms > top) { const q = 1 - top / ms; O[0]! -= mx * q; O[1]! -= my * q; O[2]! -= mz * q; }
        const mw = angleDelta(f.out[3]!, T[3]! + O[3]!), tw = 11 * dt;
        if (Math.abs(mw) > tw) O[3] = angleDelta(T[3]!, f.out[3]! + Math.sign(mw) * tw);
      }
      for (let k = 0; k < 4; k++) f.out[k] = T[k]! + O[k]!;
      if (f.out[1]! < i.y + TOE_Y * 0.9) f.out[1] = i.y + TOE_Y * 0.9;
      if (landed) { f.state = LOCK; f.lock.set(f.out); f.lock[1] = i.y + TOE_Y; f.fell = 0.5 + Math.hypot(f.out[0]! - f.from[0]!, f.out[2]! - f.from[2]!) * 2; }
      if (ease > 0) {
        S[0] = rx; S[1] = ry; S[2] = rz; S[3] = rw;
        // Roll of the foot: quick enough for a sprint's push-off, never a snap.
        const turn = 2 * Math.acos(Math.min(1, Math.abs(f.rest[0]! * rx + f.rest[1]! * ry + f.rest[2]! * rz + f.rest[3]! * rw)));
        qNlerp(f.rest, 0, f.rest, 0, S, 0, Math.min(1 - Math.exp(-ease * (this.gaitOn ? 1.6 : 1) * dt), (27 * dt) / Math.max(turn, 1e-3)));
      }
    }
    this.wasOn = this.gaitOn;
    this.fresh = false;
  }
  private wasOn = false;
  private dt = 0;
  private lastX = 0;
  private lastZ = 0;

  /** Ankle position for a foot (with its heel raise) into S[20..22]; foot world rotation into q at qi. */
  private ankle(f: Foot, q: F32, qi: number): void {
    qYaw(S, 4, f.out[3]!);
    qMul(q, qi, S, 4, f.rest, 0);
    if (f.heel > 1e-4) { qExp(S, 4, f.heel, 0, 0); qMul(q, qi, q, qi, S, 4); }
    toeOffset(S, 20, q, qi);
    S[20] = f.out[0]! - S[20]!; S[21] = f.out[1]! - S[21]!; S[22] = f.out[2]! - S[22]!;
  }
  /** Heel raise and pelvis drop so both planted feet reach. p, q: hips world transform in element 0. */
  fit(p: F32, q: F32, dt: number, only = -1): number {
    let need = 0;
    const max = LEGLEN * 0.988;
    for (const s of SIDES) {
      const f = this.feet[s];
      if (only >= 0 && only !== s) continue;
      const th = (s ? B.thighR : B.thighL) * 3;
      qRot(S, 8, q, 0, OFF[th]!, OFF[th + 1]!, OFF[th + 2]!);
      const hx = p[0]! + S[8]!, hy = p[1]! + S[9]!, hz = p[2]! + S[10]!;
      f.heel = 0;
      this.ankle(f, S, 12);
      let d = Math.hypot(S[20]! - hx, S[21]! - hy, S[22]! - hz);
      const planted = f.state === LOCK;
      if (d > max && planted) {
        f.heel = clamp((d - max) / 0.13, 0, 0.95);
        this.ankle(f, S, 12);
        d = Math.hypot(S[20]! - hx, S[21]! - hy, S[22]! - hz);
      }
      if (d > max && planted) {
        const r = Math.hypot(S[20]! - hx, S[22]! - hz), h = hy - S[21]!;
        need = Math.max(need, h - Math.sqrt(Math.max(0.05, max * max - r * r)));
      }
    }
    S[23] = this.drop;
    need = clamp(need, 0, 0.22);
    // Down quickly, up gently.
    const w = need > this.drop ? 30 : 11, y = this.drop - need, e = Math.exp(-w * dt), b = this.dropV + w * y;
    this.drop = need + (y + b * dt) * e;
    this.dropV = (this.dropV - w * b * dt) * e;
    return this.drop;
  }
  /** Bend the legs to the feet. World p, q in and out, plus the parent-relative rotations l of the leg bones. */
  solve(side: Side, p: F32, q: F32, l: F32, hipYaw: number): void {
    const f = this.feet[side], m = LEG[side], ft = m.c, toe = ft + 1;
    // Hip joint from the pelvis, then the leg to the foot.
    qRot(p, m.a * 3, q, 0, OFF[m.a * 3]!, OFF[m.a * 3 + 1]!, OFF[m.a * 3 + 2]!);
    for (let n = 0; n < 3; n++) p[m.a * 3 + n]! += p[n]!;
    this.ankle(f, S, 12);
    const out = side ? -0.12 : 0.12, k = hipYaw + clamp(angleDelta(hipYaw, f.out[3]!), -1.7, 1.7) * 0.5 + out;
    // Knee: "leg down, knee ahead" carried round to where the leg goes. Undefined only for a foot straight above the hip.
    const a3 = m.a * 3, dx = S[20]! - p[a3]!, dy = S[21]! - p[a3 + 1]!, dz = S[22]! - p[a3 + 2]!, dn = 1 / Math.max(1e-4, Math.sqrt(dx * dx + dy * dy + dz * dz));
    qArc(S, 4, 0, -1, 0, dx * dn, Math.min(dy * dn, 0.8), dz * dn);
    qRot(S, 8, S, 4, Math.sin(k), 0, Math.cos(k));
    f.knee.steer(S, q, 0, dx * dn, dy * dn, dz * dn, S[8]!, S[9]!, S[10]!, this.dt);
    ik(m, p, q, S[20]!, S[21]!, S[22]!, S[0]!, S[1]!, S[2]!);
    for (let n = 0; n < 4; n++) q[ft * 4 + n] = S[12 + n]!;
    // The toes stay flat while the heel is up and the foot is down.
    qRot(S, 8, q, ft * 4, 0, 0, 1);
    const low = 1 - smooth((f.out[1]! - this.floor - TOE_Y) / 0.09), bend = clamp(Math.asin(clamp(-S[9]!, -1, 1)), 0, 1) * low;
    qExp(l, toe * 4, -bend, 0, 0);
    qRot(p, toe * 3, q, ft * 4, OFF[toe * 3]!, OFF[toe * 3 + 1]!, OFF[toe * 3 + 2]!);
    for (let n = 0; n < 3; n++) p[toe * 3 + n]! += p[ft * 3 + n]!;
    qMul(q, toe * 4, q, ft * 4, l, toe * 4);
    qMulInvA(l, m.a * 4, q, 0, q, m.a * 4);
    qMulInvA(l, m.b * 4, q, m.a * 4, q, m.b * 4);
    qMulInvA(l, ft * 4, q, m.b * 4, q, ft * 4);
  }
  floor = 0;
}
void TAU; void qIdent;
