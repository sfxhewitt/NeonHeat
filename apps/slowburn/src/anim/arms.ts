/**
 * Guns up. Works out where each weapon should be (aimed, tucked, carried low, being reloaded, kicking), then bends the
 * arms to it. A weapon's direction is set, never fallen into: at rest the barrels are exactly on the aim.
 */
import tune from '../../content/anim.json';
import { clamp, clamp01, lerp, smooth } from '../core/math';
import { Spring, qArc, qCopy, qEuler, qExp, qFrame, qLog, qLook, qMul, qMulInvA, qMulInvB, qNlerp, qNorm, qPow, qRot, qRotInv, qSlerp, springStep, type F32 } from './quat';
import { ARM, B, Hinge, OFF, REST, SIDES, ik, type Side } from './rig';

const RAD = Math.PI / 180;
export type HoldId = Exclude<keyof typeof tune.holds, 'about'>;
interface Key { t: number; w?: number; pos: number[]; rot: number[] }
/** One entry of content/anim.json "holds", with everything optional filled in. */
export interface Hold {
  id: HoldId;
  kind: 'dual' | 'shoulder' | 'hip';
  raw: { chestYaw: number; chestPitch: number; stanceYaw: number; elbow: number; sway: number; cant: number; grip: number[]; support: number[]; foe?: number[]; pivot?: number; reach?: number; inset?: number; raise?: number; stagger?: number; fingers?: number[]; palm?: number[]; headTilt?: number; low: { l?: number[]; r: number[]; pitch: number; yaw: number; roll: number } };
}
/** `foe`: the enemy version of the weapon, whose fore-end is somewhere else. */
export function holdOf(id: HoldId, foe = false): Hold {
  const raw = tune.holds[id] as Hold['raw'] & { kind: string };
  return { id, kind: raw.kind as Hold['kind'], raw: foe && raw.foe ? { ...raw, support: raw.foe } : raw };
}

export interface ArmsIn {
  dt: number;
  time: number;
  hold: Hold | null;
  /** Per arm (left, right): 0 carried, 1 aimed. */
  aimL: number;
  aimR: number;
  /** World aim of the weapons, already smoothed. */
  yaw: number;
  pitch: number;
  /** How much of the clip's own arm swing shows while a pair of pistols is carried low (running). */
  swing: number;
  /** 0 leaves the arms to the clip even with a weapon in hand. */
  grip: number;
  elbow: number; // style, degrees outwards
  sway: number;
  reach: number;
  /** Style: shift and cant of an aimed long gun, and its own way of carrying one. */
  gun: number[];
  low: { r: number[]; pitch: number; yaw: number; roll: number; hand: number } | null;
  /** The body is between two plans: nothing may whip across. */
  blending: boolean;
  /** Lowest height for hands and elbows. */
  floor: number;
}

const S = new Float32Array(64);
/** Point at `t` of the way from a to b, both seen from `o`, swinging round it instead of cutting the corner. */
export function arcLerp(out: F32, i: number, o: F32, oi: number, a: F32, ai: number, b: F32, bi: number, t: number): void {
  const ax = a[ai]! - o[oi]!, ay = a[ai + 1]! - o[oi + 1]!, az = a[ai + 2]! - o[oi + 2]!, bx = b[bi]! - o[oi]!, by = b[bi + 1]! - o[oi + 1]!, bz = b[bi + 2]! - o[oi + 2]!;
  const la = Math.sqrt(ax * ax + ay * ay + az * az), lb = Math.sqrt(bx * bx + by * by + bz * bz);
  const x = lerp(ax, bx, t), y = lerp(ay, by, t), z = lerp(az, bz, t), l = Math.sqrt(x * x + y * y + z * z);
  const k = l > 1e-3 ? lerp(1, lerp(la, lb, t) / l, clamp01(l * 6)) : 1;
  out[i] = o[oi]! + x * k; out[i + 1] = o[oi + 1]! + y * k; out[i + 2] = o[oi + 2]! + z * k;
}
const chan = (x: Key, k: number): number => (k < 3 ? x.pos[k]! : k < 6 ? x.rot[k - 3]! : (x.w ?? 0));
/** Keyed offsets (Catmull-Rom): position to S[at..], Euler degrees to S[at+3..], weight to S[at+6]. */
function keyed(keys: readonly Key[], t: number, at: number, mirror: number): void {
  let i = 0;
  while (i < keys.length - 2 && t > keys[i + 1]!.t) i++;
  const a = keys[i]!, b = keys[i + 1]!, p = keys[Math.max(0, i - 1)]!, n = keys[Math.min(keys.length - 1, i + 2)]!, h = b.t - a.t, u = clamp01((t - a.t) / h), u2 = u * u, u3 = u2 * u;
  const h0 = 2 * u3 - 3 * u2 + 1, h1 = u3 - 2 * u2 + u, h2 = 3 * u2 - 2 * u3, h3 = u3 - u2;
  for (let k = 0; k < 7; k++) {
    const va = chan(a, k), vb = chan(b, k), ma = ((vb - chan(p, k)) / Math.max(1e-3, b.t - p.t)) * h, mb = ((chan(n, k) - va) / Math.max(1e-3, n.t - a.t)) * h;
    S[at + k] = (h0 * va + h1 * ma + h2 * vb + h3 * mb) * (k === 0 || k === 4 || k === 5 ? mirror : 1);
  }
}
const W = new Float32Array(4);
/** Turn about the bone's own axis (X) from rotation a to rotation b, -pi..pi. */
function twist(a: F32, ai: number, b: F32, bi: number): number {
  qMulInvA(W, 0, a, ai, b, bi);
  const t = 2 * Math.atan2(W[0]!, W[3]!);
  return t > Math.PI ? t - 2 * Math.PI : t < -Math.PI ? t + 2 * Math.PI : t;
}
const wobble = (t: number, s: number): number => Math.sin(t * 1.13 + s * 5.1) * 0.5 + Math.sin(t * 1.87 + s * 2.3) * 0.32 + Math.sin(t * 3.1 + s * 7.7) * 0.18;

/** Weapon axes in the hand, and the open off hand on a fore-end. Rebuilt by retune(). */
const GRIP = new Float32Array(8), HOLDQ = new Float32Array(4);
export function retuneArms(): void {
  for (const s of SIDES) {
    const g = s ? tune.grip.r : tune.grip.l, b = g.barrel, u = g.up;
    qFrame(GRIP, s * 4, u[1]! * b[2]! - u[2]! * b[1]!, u[2]! * b[0]! - u[0]! * b[2]!, u[0]! * b[1]! - u[1]! * b[0]!, u[0]!, u[1]!, u[2]!);
  }
}
retuneArms();

export class Arms {
  /** Weapon transforms (left, right) as carried by the solved hands. */
  readonly gunP = new Float32Array(6);
  readonly gunQ = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1]);
  readonly kick = [new Spring(), new Spring()] as const;
  readonly rise = [new Spring(), new Spring()] as const;
  readonly roll = [new Spring(), new Spring()] as const;
  readonly yaw = [new Spring(), new Spring()] as const;
  /** Reload progress 0..1, or -1. */
  reload = -1;
  /** Where the off hand holds, weapon axes; set by the weapon model, else the hold's own default. */
  readonly support = new Float32Array(3);
  hasSupport = false;
  /** Hand poses as asked for, chest axes: left then right. Used to hide switches. */
  private readonly hp = new Float32Array(6);
  private readonly hq = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1]);
  private readonly op = new Float32Array(6);
  private readonly opV = new Float32Array(6);
  private readonly or = new Float32Array(6);
  private readonly orV = new Float32Array(6);
  private cut = false;
  private fresh = true;

  /** Hands knocked off course by a hit: world offset and its speed, left then right. */
  private readonly kx = new Float32Array(6);
  private readonly kv = new Float32Array(6);
  private knocked = false;
  knock(side: Side, x: number, y: number, z: number): void {
    const w = 15 * Math.E;
    this.kv[side * 3]! += x * w; this.kv[side * 3 + 1]! += y * w; this.kv[side * 3 + 2]! += z * w;
    this.knocked = true;
  }
  /** The next frame may ask for something quite different: keep the hands where they are and let them travel. */
  jump(): void {
    this.cut = true;
  }
  reset(): void {
    this.kx.fill(0); this.kv.fill(0); this.knocked = false;
    this.op.fill(0); this.opV.fill(0); this.or.fill(0); this.orV.fill(0); this.hinge[0].reset(); this.hinge[1].reset();
    this.fresh = true;
    for (const s of SIDES) { this.kick[s].set(0); this.rise[s].set(0); this.roll[s].set(0); this.yaw[s].set(0); }
  }
  fire(strength: number, side: Side, jitter: number, two: boolean): void {
    const r = tune.recoil, w = r.handRate, k = strength * (two ? r.twoHand : 1);
    this.kick[side].kick(r.kick * k, w);
    this.rise[side].kick(r.rise * RAD * k, w * 0.8);
    this.roll[side].kick(r.roll * RAD * k * jitter, w * 0.7);
    this.yaw[side].kick(r.roll * 0.5 * RAD * k * jitter, w * 0.8);
  }

  /**
   * p, q: world pose with trunk solved; the arms must hold the clip's pose (fk done). l: parent-relative rotations,
   * updated for the arm bones.
   */
  solve(i: ArmsIn, p: F32, q: F32, l: F32): void {
    const r = tune.recoil, dt = i.dt;
    for (const s of SIDES) {
      this.kick[s].step(0, r.handRate, 1, dt); this.rise[s].step(0, r.handRate * 0.8, 1, dt);
      this.roll[s].step(0, r.handRate * 0.7, 1, dt); this.yaw[s].step(0, r.handRate * 0.8, 1, dt);
    }
    const c = B.spine3 * 4, cp = B.spine3 * 3;
    // Aim frame: +Z down the barrel. Its up leans with the body, so a sideways dive shoots sideways.
    const sy = Math.sin(i.yaw), cy = Math.cos(i.yaw), sp = Math.sin(i.pitch), cpi = Math.cos(i.pitch);
    const fx = sy * cpi, fy = sp, fz = cy * cpi;
    qRot(S, 0, q, c, 0, 1, 0);
    const gr = tune.aim.gunRoll, ux = S[0]! * gr, uy = S[1]! * gr + (1 - gr), uz = S[2]! * gr;
    qLook(S, 4, fx, fy, fz, ux, uy, uz);
    // S[0..3] free, S[4..7] = aim frame A.
    for (const s of SIDES) { const n = s ? B.uarmR : B.uarmL, k = 8 + s * 3; qRot(S, k, q, c, REST[n * 3]! - REST[cp]!, REST[n * 3 + 1]! - REST[cp + 1]!, REST[n * 3 + 2]! - REST[cp + 2]!); S[k]! += p[cp]!; S[k + 1]! += p[cp + 1]!; S[k + 2]! += p[cp + 2]!; }
    // S[8..10], S[11..13] = resting shoulder joints.
    // Wanted hands: positions S[14..19], rotations S[20..27]; without a grip on the weapon, where the clip has them.
    const h = i.hold, g = h ? i.grip : 0;
    if (h && g > 0.002) { if (h.kind === 'dual') this.dual(i, h, p, q); else this.long(i, h, p, q); }
    for (const s of SIDES) if (g < 0.999) {
      const o = 14 + s * 3, oq = 20 + s * 4, n = s ? B.handR : B.handL;
      if (g > 0.002) { arcLerp(S, o, S, 8 + s * 3, p, n * 3, S, o, g); qSlerp(S, oq, q, n * 4, S, oq, g); } else { for (let k = 0; k < 3; k++) S[o + k] = p[n * 3 + k]!; qCopy(S, oq, q, n * 4); }
    }
    if (this.knocked) {
      let most = 0;
      for (let k = 0; k < 6; k++) { springStep(this.kx, this.kv, k, 0, 15, dt); S[14 + k]! += this.kx[k]!; most = Math.max(most, Math.abs(this.kx[k]!) + Math.abs(this.kv[k]!) * 0.02); }
      if (h && h.kind !== 'dual') for (let k = 0; k < 3; k++) S[14 + k]! += this.kx[3 + k]!; // both hands are on the same thing
      if (most < 1e-4) this.knocked = false;
    }
    this.quick = i.blending ? 1 : g;
    this.settle(p, q, dt, this.quick);
    if (g > 0.002 || this.busy || i.floor > -1e8) { for (const s of SIDES) this.bend(s, i, g, p, q, l); this.idle = false; } else if (!this.idle) { this.idle = true; this.hinge[0].reset(); this.hinge[1].reset(); }
    this.sockets(p, q);
  }

  private dual(i: ArmsIn, h: Hold, p: F32, q: F32): void {
    const c = B.spine3 * 4, w = h.raw, tk = tune.tucked, A = 4;
    for (const s of SIDES) {
      const sg = s ? -1 : 1, sh = 8 + s * 3, aim = s ? i.aimR : i.aimL, hand = s ? B.handR : B.handL;
      // Across the body the far arm gives up and tucks its gun in.
      qRot(S, 0, S, A, 0, 0, 1); qRotInv(S, 0, q, c, S[0]!, S[1]!, S[2]!);
      const own = 1 - smooth((-S[0]! * sg - tk.from) / (tk.to - tk.from));
      const n1 = wobble(i.time, s + 0.3), n2 = wobble(i.time * 0.83, s + 3.7), sw = i.sway * w.sway;
      // Aimed.
      qRot(S, 28, S, A, -sg * w.inset! + n1 * tune.aim.swayPos * sw, w.raise! + n2 * tune.aim.swayPos * sw + this.rise[s].x * 0.06, w.reach! * i.reach - (s ? w.stagger! : 0) - this.kick[s].x);
      for (let k = 0; k < 3; k++) S[28 + k]! += S[sh + k]!;
      const a = tune.aim.swayAngle * RAD * sw;
      qExp(S, 0, -this.rise[s].x + n2 * a, this.yaw[s].x * sg + n1 * a, this.roll[s].x + w.cant * RAD * sg);
      qMul(S, 32, S, A, S, 0);
      if (own < 0.999) {
        qRot(S, 0, q, c, tk.pos[0]! * sg, tk.pos[1]!, tk.pos[2]!);
        for (let k = 0; k < 3; k++) S[36 + k] = S[0 + k]! + S[sh + k]!;
        arcLerp(S, 28, S, sh, S, 36, S, 28, own);
        qEuler(S, 0, -tk.pitch, tk.yaw * sg, 0); qMul(S, 0, q, c, S, 0);
        qSlerp(S, 32, S, 0, S, 32, own);
      }
      if (this.reload >= 0) {
        keyed(tune.reload.dual, clamp01(this.reload * 1.06 - (s ? 0.06 : 0)), 40, sg);
        const away = clamp01(S[46]!);
        qRot(S, 36, q, c, S[40]!, S[41]!, S[42]!);
        for (let k = 0; k < 3; k++) S[36 + k]! += S[sh + k]!;
        arcLerp(S, 28, S, sh, S, 28, S, 36, away);
        qEuler(S, 0, -S[43]!, S[44]!, S[45]!); qMul(S, 0, q, c, S, 0);
        qSlerp(S, 32, S, 32, S, 0, away);
      }
      this.gunToHand(s, 28, 32, 36, 40);
      // Carried: the clip's swinging arm, or held low.
      const low = (s ? w.low.r : w.low.l!), carry = 1 - i.swing;
      qRot(S, 46, q, c, low[0]!, low[1]! + 0.004 * wobble(i.time * 0.7, s + 9), low[2]!);
      for (let k = 0; k < 3; k++) S[46 + k]! += S[sh + k]!;
      qEuler(S, 0, -w.low.pitch, w.low.yaw * sg, w.low.roll * sg); qMul(S, 32, q, c, S, 0);
      this.gunToHand(s, 46, 32, 49, 52);
      arcLerp(S, 49, S, sh, p, hand * 3, S, 49, carry);
      qSlerp(S, 52, q, hand * 4, S, 52, carry);
      const o = 14 + s * 3, oq = 20 + s * 4, e = smooth(aim);
      arcLerp(S, o, S, sh, S, 49, S, 36, e);
      qSlerp(S, oq, S, 52, S, 40, e);
    }
  }

  private long(i: ArmsIn, h: Hold, p: F32, q: F32): void {
    const c = B.spine3 * 4, w = h.raw, A = 4, aim = smooth(i.aimR), sh = 11;
    const n1 = wobble(i.time, 1.3), n2 = wobble(i.time * 0.83, 4.7), sw = i.sway * w.sway, pivot = w.pivot ?? 0.2;
    const rise = this.rise[1].x + this.rise[0].x, kick = this.kick[1].x + this.kick[0].x;
    // Aimed: the stock sits in the shoulder and the weapon rocks about it; a hip weapon swings on the hip.
    const gx = w.grip[0]! + i.gun[0]!, gy = w.grip[1]! + i.gun[1]!, gz = w.grip[2]! + i.gun[2]! - pivot;
    if (h.kind === 'hip') {
      // Beside the hip whichever way up the body is: up the spine, and across it towards the aim.
      qRot(S, 0, q, c, 0, 1, 0); qRot(S, 44, q, c, 0, 0, 1);
      const ux = S[0]!, uy = S[1]!, uz = S[2]!;
      qRot(S, 0, S, A, 0, 0, 1);
      const zx = S[0]! + S[44]! * 0.35, zy = S[1]! + S[45]! * 0.35, zz = S[2]! + S[46]! * 0.35;
      qFrame(S, 0, uy * zz - uz * zy, uz * zx - ux * zz, ux * zy - uy * zx, ux, uy, uz);
      qRot(S, 28, S, 0, gx, gy, gz);
    } else qRot(S, 28, S, A, gx, gy, gz);
    const a = tune.aim.swayAngle * RAD * sw;
    qExp(S, 0, -rise + n2 * a, this.yaw[1].x + n1 * a, this.roll[1].x + (w.cant + i.gun[3]!) * RAD);
    qMul(S, 32, S, A, S, 0);
    qRot(S, 0, S, 32, n1 * tune.aim.swayPos * sw, n2 * tune.aim.swayPos * sw, pivot - kick);
    for (let k = 0; k < 3; k++) S[28 + k]! += S[k]! + S[sh + k]!;
    // Carried: low across the body, or the way this lot do it.
    const low = i.low ?? w.low;
    qRot(S, 36, q, c, low.r[0]!, low.r[1]!, low.r[2]!);
    for (let k = 0; k < 3; k++) S[36 + k]! += S[sh + k]!;
    qEuler(S, 0, -low.pitch, low.yaw, low.roll); qMul(S, 40, q, c, S, 0);
    arcLerp(S, 28, S, sh, S, 36, S, 28, aim);
    qSlerp(S, 32, S, 40, S, 32, aim);
    const rl = this.reload;
    if (rl >= 0) {
      keyed(tune.reload.tilt, rl, 40, 1);
      qRot(S, 0, q, c, S[40]!, S[41]!, S[42]!);
      for (let k = 0; k < 3; k++) S[28 + k]! += S[k]!;
      qEuler(S, 0, -S[43]!, S[44]!, S[45]!); qMul(S, 32, S, 32, S, 0);
    }
    this.gunToHand(1, 28, 32, 17, 24);
    // Off hand: on the fore-end, or fetching a magazine.
    const g = tune.grip.support, f = w.fingers ?? g.fingers, pm = w.palm ?? g.palm;
    qFrame(HOLDQ, 0, f[0]!, f[1]!, f[2]!, -pm[0]!, -pm[1]!, -pm[2]!);
    qMul(S, 20, S, 32, HOLDQ, 0);
    const sx = this.hasSupport ? this.support[0]! : w.support[0]!, syy = this.hasSupport ? this.support[1]! : w.support[1]!, sz = this.hasSupport ? this.support[2]! : w.support[2]!;
    qRot(S, 36, S, 32, sx, syy, sz);
    if (rl >= 0) {
      const ks = tune.reload.off;
      let n = 0;
      while (n < ks.length - 2 && rl > ks[n + 1]!.t) n++;
      const u = smooth((rl - ks[n]!.t) / Math.max(1e-3, ks[n + 1]!.t - ks[n]!.t));
      this.spot(ks[n]!.at, 40, 44, 28, 32, p, q); this.spot(ks[n + 1]!.at, 48, 52, 28, 32, p, q);
      for (let k = 0; k < 3; k++) S[36 + k] = lerp(S[40 + k]!, S[48 + k]!, u) - S[28 + k]!;
      qSlerp(S, 20, S, 44, S, 52, u);
    }
    qRot(S, 0, S, 20, g.pos[0]!, g.pos[1]!, g.pos[2]!);
    for (let k = 0; k < 3; k++) S[14 + k] = S[28 + k]! + S[36 + k]! - S[k]!;
    // Some carry it one-handed: the off arm is the clip's until the gun comes up.
    const loose = i.low && !i.low.hand && rl < 0 ? 1 - smooth(i.aimR * 1.6) : 0;
    if (loose > 0.001) { arcLerp(S, 14, S, 8, S, 14, p, B.handL * 3, loose); qSlerp(S, 20, S, 20, q, B.handL * 4, loose); }
    // Out of reach (the aim is far behind the left shoulder): let go and hold the arm in.
    const d = Math.hypot(S[14]! - S[8]!, S[15]! - S[9]!, S[16]! - S[10]!), slack = smooth((d - 0.56) / 0.12) * (1 - loose);
    if (slack > 0.001) {
      qRot(S, 36, q, c, 0.08, -0.3, 0.24);
      for (let k = 0; k < 3; k++) S[36 + k]! += S[8 + k]!;
      arcLerp(S, 14, S, 8, S, 14, S, 36, slack);
      qEuler(S, 0, 10, -70, 30); qMul(S, 0, q, c, S, 0); qSlerp(S, 20, S, 20, S, 0, slack);
    }
    this.loose = loose;
  }
  /** World place and hand rotation of a named spot of the reload. gp, gq: weapon transform in S. */
  private spot(at: string, o: number, oq: number, gp: number, gq: number, p: F32, q: F32): void {
    const t = tune.reload;
    if (at === 'belt') {
      qRot(S, o, q, 0, t.belt[0]!, t.belt[1]!, t.belt[2]!);
      for (let k = 0; k < 3; k++) S[o + k]! += p[k]!;
      qFrame(S, 0, 0.1, -0.9, 0.35, 1, 0.1, 0); qMul(S, oq, q, 0, S, 0);
      return;
    }
    const v = at === 'mag' ? t.mag : at === 'seat' ? t.seat : null;
    if (v) qRot(S, o, S, gq, v[0]!, v[1]!, v[2]!); else { for (let k = 0; k < 3; k++) S[o + k] = S[36 + k]!; }
    for (let k = 0; k < 3; k++) S[o + k]! += S[gp + k]!;
    qMul(S, oq, S, gq, HOLDQ, 0);
  }
  /** Weapon at S[gp], S[gq] to the hand that holds it: S[hp], S[hq]. */
  private gunToHand(s: Side, gp: number, gq: number, hp: number, hq: number): void {
    const g = (s ? tune.grip.r : tune.grip.l).pos;
    qMulInvB(S, hq, S, gq, GRIP, s * 4);
    qRot(S, 0, S, hq, g[0]!, g[1]!, g[2]!);
    for (let k = 0; k < 3; k++) S[hp + k] = S[gp + k]! - S[k]!;
  }

  /** Absorb sudden changes of plan (weapon switch, action change) in chest axes, so hands never teleport. */
  private settle(p: F32, q: F32, dt: number, g: number): void {
    const c = B.spine3 * 4, cp = B.spine3 * 3;
    for (const s of SIDES) {
      const o = 14 + s * 3, oq = 20 + s * 4, i3 = s * 3, i4 = s * 4;
      qRotInv(S, 56, q, c, S[o]! - p[cp]!, S[o + 1]! - p[cp + 1]!, S[o + 2]! - p[cp + 2]!);
      qMulInvA(S, 60, q, c, S, oq);
      if (this.cut && !this.fresh) {
        for (let k = 0; k < 3; k++) { this.op[i3 + k] = this.hp[i3 + k]! - S[56 + k]!; this.opV[i3 + k] = 0; this.orV[i3 + k] = 0; }
        qMulInvB(S, 0, this.hq, i4, S, 60);
        qLog(this.or, i3, S, 0);
      }
      for (let k = 0; k < 3; k++) { springStep(this.op, this.opV, i3 + k, 0, 17, dt); springStep(this.or, this.orV, i3 + k, 0, 17, dt); S[56 + k]! += this.op[i3 + k]!; }
      qExp(S, 0, this.or[i3]!, this.or[i3 + 1]!, this.or[i3 + 2]!);
      qMul(S, 60, S, 0, S, 60); qNorm(S, 60);
      if (!this.fresh && dt > 0) this.limit(s, i3, i4, dt, g);
      for (let k = 0; k < 3; k++) this.hp[i3 + k] = S[56 + k]!;
      qCopy(this.hq, i4, S, 60);
      qRot(S, o, q, c, S[56]!, S[57]!, S[58]!);
      for (let k = 0; k < 3; k++) S[o + k]! += p[cp + k]!;
      qMul(S, oq, q, c, S, 60);
    }
    this.cut = false; this.fresh = false;
    this.busy = false;
    for (let k = 0; k < 6; k++) if (Math.abs(this.op[k]!) > 0.002 || Math.abs(this.or[k]!) > 0.01) this.busy = true;
    if (this.held > 0) { this.busy = true; this.held--; }
  }
  /** 1 = the off hand hangs free of a long gun. */
  private loose = 0;
  /** The arms are the clip's own and were not solved last frame. */
  private idle = true;
  /** The hands are still travelling to where they were told to be. */
  private busy = false;
  private held = 0;
  /** An arm swings round its shoulder, and a wrist turns, only so fast. Wanted hand in S[56..58], S[60..63], chest axes. */
  private limit(s: Side, i3: number, i4: number, dt: number, g: number): void {
    const n = (s ? B.uarmR : B.uarmL) * 3, c = B.spine3 * 3, sx = REST[n]! - REST[c]!, sy = REST[n + 1]! - REST[c + 1]!, sz = REST[n + 2]! - REST[c + 2]!;
    const ax = this.hp[i3]! - sx, ay = this.hp[i3 + 1]! - sy, az = this.hp[i3 + 2]! - sz, bx = S[56]! - sx, by = S[57]! - sy, bz = S[58]! - sz;
    const la = Math.max(1e-3, Math.sqrt(ax * ax + ay * ay + az * az)), lb = Math.max(1e-3, Math.sqrt(bx * bx + by * by + bz * bz)), top = lerp(46, 17, g) * dt;
    const ang = Math.acos(clamp((ax * bx + ay * by + az * bz) / (la * lb), -1, 1)), len = Math.max(0.15, la + clamp(lb - la, -9 * dt, 9 * dt));
    if (ang > top || len !== lb) {
      qArc(S, 0, ax / la, ay / la, az / la, bx / lb, by / lb, bz / lb);
      qPow(S, 0, S, 0, ang > top ? top / ang : 1);
      qRot(S, 56, S, 0, (ax / la) * len, (ay / la) * len, (az / la) * len);
      S[56]! += sx; S[57]! += sy; S[58]! += sz;
      this.held = 3;
    }
    qMulInvB(S, 0, S, 60, this.hq, i4);
    const turn = 2 * Math.acos(clamp(Math.abs(S[3]!), 0, 1)), most = lerp(50, 21, g) * dt;
    if (turn > most) { qPow(S, 0, S, 0, most / turn); qMul(S, 60, S, 0, this.hq, i4); qNorm(S, 60); this.held = 3; }
  }

  /** Clavicle, two-bone solve, forearm twist for one arm whose hand target is in S. */
  private bend(s: Side, i: ArmsIn, g: number, p: F32, q: F32, l: F32): void {
    const m = ARM[s], sg = s ? -1 : 1, c = B.spine3 * 4, cp = B.spine3 * 3, cl = s ? B.clavR : B.clavL, o = 14 + s * 3, oq = 20 + s * 4, sh = 8 + s * 3;
    const aim = s ? i.aimR : i.aimL;
    qCopy(S, 28, q, m.a * 4); qCopy(S, 32, q, m.b * 4); // the clip's own arm, for its roll
    if (S[o + 1]! < i.floor + 0.07) S[o + 1] = i.floor + 0.07;
    // A hand pushed right up against its own shoulder has no direction: keep it a forearm's breadth in front.
    const near = 0.18 - Math.hypot(S[o]! - S[sh]!, S[o + 1]! - S[sh + 1]!, S[o + 2]! - S[sh + 2]!);
    if (near > 0) { qRot(S, 0, q, c, 0, 0, near * 1.6); S[o]! += S[0]!; S[o + 1]! += Math.max(0, S[1]!); S[o + 2]! += S[2]!; }
    // Which way the arm goes, chest axes.
    let x = S[o]! - S[sh]!, y = S[o + 1]! - S[sh + 1]!, z = S[o + 2]! - S[sh + 2]!;
    const n = 1 / Math.max(1e-4, Math.sqrt(x * x + y * y + z * z));
    qRotInv(S, 56, q, c, x * n, y * n, z * n);
    x = S[56]!; y = S[57]!; z = S[58]!;
    const cv = tune.aim.clavicle, up = Math.asin(clamp(y, -1, 1)) * (y > 0 ? cv * 1.25 : cv * 0.3), fw = Math.asin(clamp(z, -1, 1)) * cv - this.kick[s].x * 1.6;
    // The clip's elbow direction, before the shoulder moves.
    qRot(S, 48, q, m.a * 4, 0, 0, -1);
    qExp(S, 0, 0, -fw * sg, up * sg);
    qNlerp(l, cl * 4, l, cl * 4, S, 0, g);
    qMul(q, cl * 4, q, c, l, cl * 4);
    qRot(S, 0, q, c, OFF[cl * 3]!, OFF[cl * 3 + 1]!, OFF[cl * 3 + 2]!);
    for (let k = 0; k < 3; k++) p[cl * 3 + k] = p[cp + k]! + S[k]!;
    qRot(S, 0, q, cl * 4, OFF[m.a * 3]!, OFF[m.a * 3 + 1]!, OFF[m.a * 3 + 2]!);
    for (let k = 0; k < 3; k++) p[m.a * 3 + k] = p[cl * 3 + k]! + S[k]!;
    // Elbow: a direction carried round with the arm from "pointing ahead, elbow down and out". Only straight back is
    // undefined, and arms do not go there.
    const ew = ((i.hold ? i.hold.raw.elbow : 35) + i.elbow) * RAD;
    qArc(S, 0, 0, 0, 1, x, y, Math.max(z, -0.86));
    qRot(S, 52, S, 0, Math.sin(ew) * sg, -Math.cos(ew), 0);
    qRot(S, 52, q, c, S[52]!, S[53]!, S[54]!);
    const nat = g * (!i.hold || i.hold.kind === 'dual' ? Math.max(smooth(aim), 1 - i.swing) : s ? 1 : 1 - this.loose);
    const tx = S[o]!, ty = S[o + 1]!, tz = S[o + 2]!;
    const ax = p[m.a * 3]!, ay = p[m.a * 3 + 1]!, az = p[m.a * 3 + 2]!;
    let dx = tx - ax, dy = ty - ay, dz = tz - az;
    const d = Math.min(Math.sqrt(dx * dx + dy * dy + dz * dz), m.l1 + m.l2 - 1e-3), dn = 1 / Math.max(1e-4, Math.sqrt(dx * dx + dy * dy + dz * dz));
    dx *= dn; dy *= dn; dz *= dn;
    // Until elbow and rolls have met the clip's own arm it is not handed back.
    if (this.hinge[s].steer(S, q, c, dx, dy, dz, lerp(S[48]!, S[52]!, nat), lerp(S[49]!, S[53]!, nat), lerp(S[50]!, S[54]!, nat), i.dt, lerp(34, 13, this.quick)) > 0.06) this.held = 3;
    let px = S[0]!, py = S[1]!, pz = S[2]!;
    // Keep the elbow off the floor: swing it up round the line of the arm.
    const ca = clamp((m.l1 * m.l1 + d * d - m.l2 * m.l2) / (2 * m.l1 * Math.max(d, 0.05)), -1, 1), rr = m.l1 * Math.sqrt(1 - ca * ca), cyy = ay + dy * m.l1 * ca;
    if (cyy - rr < i.floor + 0.05 && rr > 0.01) {
      const ym = Math.sqrt(Math.max(1e-4, 1 - dy * dy)); // highest a unit pole can point
      const e1x = (-dx * dy) / ym, e1y = ym, e1z = (-dz * dy) / ym, e2x = dy * e1z - dz * e1y, e2z = dx * e1y - dy * e1x, e2y = dz * e1x - dx * e1z;
      const k1 = px * e1x + py * e1y + pz * e1z, k2 = px * e2x + py * e2y + pz * e2z, lim = Math.acos(clamp((i.floor + 0.05 - cyy) / (rr * ym), -1, 1));
      const al = clamp(Math.atan2(k2, k1), -lim, lim), ca2 = Math.cos(al), sa = Math.sin(al);
      px = e1x * ca2 + e2x * sa; py = e1y * ca2 + e2y * sa; pz = e1z * ca2 + e2z * sa;
      this.hinge[s].seed(q, c, dx, dy, dz, px, py, pz);
    }
    ik(m, p, q, tx, ty, tz, px, py, pz);
    qCopy(q, m.c * 4, S, oq);
    // Half of the hand's roll happens in the forearm; an arm that belongs to the clip keeps the clip's own roll.
    const wrist = twist(q, m.b * 4, q, m.c * 4) * 0.5, own = g < 0.999 ? twist(q, m.b * 4, S, 32) : wrist;
    this.roll2(s + 2, g < 0.999 ? twist(q, m.a * 4, S, 28) * (1 - g) : 0, i.dt);
    if (Math.abs(this.fr[s + 2]!) > 1e-4) { qExp(S, 0, this.fr[s + 2]!, 0, 0); qMul(q, m.a * 4, q, m.a * 4, S, 0); }
    this.roll2(s, own + (wrist - own) * g, i.dt);
    qExp(S, 0, this.fr[s]!, 0, 0);
    qMul(q, m.b * 4, q, m.b * 4, S, 0);
    qMulInvA(l, m.a * 4, q, cl * 4, q, m.a * 4);
    qMulInvA(l, m.b * 4, q, m.a * 4, q, m.b * 4);
    qMulInvA(l, m.c * 4, q, m.b * 4, q, m.c * 4);
  }
  private readonly hinge = [new Hinge(), new Hinge()] as const;
  /** 0 = the clip may swing the arms as fast as it likes (a punch), 1 = hands move at the pace of somebody aiming. */
  private quick = 1;
  /** Rolls of the forearms and of the upper arms about their own length, eased. */
  private readonly fr = new Float32Array(4);
  private roll2(s: number, to: number, dt: number): void {
    const now = this.fr[s]!;
    this.fr[s] = this.idle ? to : now + clamp((to - now) * (1 - Math.exp(-45 * dt)), -11 * dt, 11 * dt);
    if (Math.abs(to - this.fr[s]!) > 0.06) this.held = 3;
  }
  /** The arm was bent again after solve(): give its bones their roll back, `k` of it. */
  reroll(s: Side, q: F32, k: number): void {
    const m = ARM[s];
    qExp(S, 0, this.fr[s + 2]! * k, 0, 0); qMul(q, m.a * 4, q, m.a * 4, S, 0);
    qExp(S, 0, this.fr[s]! * k, 0, 0); qMul(q, m.b * 4, q, m.b * 4, S, 0);
  }
  /** The hands were moved after solve(): read the weapon transforms again. */
  resocket(p: F32, q: F32): void {
    this.sockets(p, q);
  }
  private sockets(p: F32, q: F32): void {
    for (const s of SIDES) {
      const n = s ? B.handR : B.handL, g = (s ? tune.grip.r : tune.grip.l).pos;
      qMul(this.gunQ, s * 4, q, n * 4, GRIP, s * 4);
      qNorm(this.gunQ, s * 4);
      qRot(this.gunP, s * 3, q, n * 4, g[0]!, g[1]!, g[2]!);
      for (let k = 0; k < 3; k++) this.gunP[s * 3 + k]! += p[n * 3 + k]!;
    }
  }
}
void qPow; void qNlerp;
