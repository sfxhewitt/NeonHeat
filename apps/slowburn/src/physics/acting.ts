/**
 * Active tone: what a body *tries* to do while it flies. Every joint gets a target rotation (child in parent) that depends
 * on where the body is going, how long it has been in the air and how it was hit. Weak motors chase the targets, so
 * limbs lag, overshoot and get whipped about by the next hit: a stunt performer, not a dropped coat and not a statue.
 */
import { tuning, PARTS, PART_COUNT, partIndex } from './skeleton';
import { qaxis, qfromTo, qmul, qrot, qrotInv, RAD, smoothstep } from './vec';
import type { Rng } from '../core/math';

const T = tuning.acting;
const PELVIS = partIndex('pelvis'), ABDOMEN = partIndex('abdomen'), CHEST = partIndex('chest'), HEAD = partIndex('head');
const ARMS = ['_l', '_r'].map((s) => ({ upper: partIndex(`uarm${s}`), lower: partIndex(`farm${s}`), side: s === '_l' ? 1 : -1 }));
const LEGS = ['_l', '_r'].map((s) => ({ thigh: partIndex(`thigh${s}`), calf: partIndex(`calf${s}`), foot: partIndex(`foot${s}`), side: s === '_l' ? 1 : -1 }));

/** One performer's habits (rolled per ragdoll, so no two fall alike) and what the last hits asked of them. */
export interface Act {
  time: number;
  /** -1 folded round the hit (pike) .. +1 back arched. */
  arch: number;
  /** Sideways bend and twist away from the hit, -1..1. */
  side: number;
  twist: number;
  /** Random habits. */
  hz: number;
  phase: number;
  armUp: [number, number];
  armFwd: [number, number];
  elbow: [number, number];
  roll: [number, number];
  hip: [number, number];
  knee: [number, number];
  tuck: number;
  target: Float64Array;
}

export const createAct = (): Act => ({
  time: 0, arch: 0, side: 0, twist: 0, hz: 1.5, phase: 0, armUp: [0, 0], armFwd: [0, 0], elbow: [0, 0], roll: [0, 0], hip: [0, 0], knee: [0, 0], tuck: 0,
  target: new Float64Array(PART_COUNT * 4),
});

export function rollHabits(a: Act, rng: Rng): void {
  a.time = 0;
  a.arch = a.side = a.twist = 0;
  a.hz = rng.range(T.flailHz[0]!, T.flailHz[1]!);
  a.phase = rng.range(0, Math.PI * 2);
  const lead = rng.int(2); // one side always leads: symmetry is what makes a ragdoll look like a toy
  for (const i of [0, 1] as const) {
    const s = i === lead ? 1 : -1;
    a.armUp[i] = rng.range(-0.25, 0.25) + s * 0.42;
    a.armFwd[i] = rng.range(-0.25, 0.25) - s * 0.2;
    a.elbow[i] = rng.range(-12, 14) - s * 16;
    a.roll[i] = rng.range(-28, 28);
    a.hip[i] = rng.range(-0.12, 0.12) + s * 0.3;
    a.knee[i] = rng.range(-8, 12) + s * 24;
  }
  a.tuck = rng.next() < T.tuckChance ? rng.range(0.55, 1) : rng.range(0, 0.25);
}

const L = [0, 0, 0], D = [0, 0, 0], F = [0, 0, 0], qa = [0, 0, 0, 1], qb = [0, 0, 0, 1];

/** Rotation from flexion (about +X: forwards), side bend (about +Z) and twist (about +Y), degrees. */
function euler(o: Float64Array, part: number, flex: number, side: number, twist: number): void {
  const i = part * 4;
  qaxis(o, i, 1, 0, 0, flex * RAD);
  qaxis(qa, 0, 0, 0, 1, side * RAD);
  qmul(o, i, o, i, qa, 0);
  qaxis(qa, 0, 0, 1, 0, twist * RAD);
  qmul(o, i, o, i, qa, 0);
}

/**
 * Writes the target of every joint. `Q` holds the parts' world rotations, (vx, vy, vz) is the body's velocity and
 * `spin` its tumble rate (rad/s), `air` the seconds since it last touched anything, `land` the seconds until it will.
 */
export function perform(a: Act, Q: Float64Array, vx: number, vy: number, vz: number, spin: number, air: number, land: number): void {
  const o = a.target;
  const speed = Math.hypot(vx, vy, vz), inv = speed > 0.01 ? 1 / speed : 0;
  const flying = smoothstep(0, T.airborne, air);
  const stream = smoothstep(T.streamSpeed[0]!, T.streamSpeed[1]!, speed) * flying;
  const fall = smoothstep(T.fallSpeed[0]!, T.fallSpeed[1]!, -vy) * flying;
  // Nothing underfoot and dropping: panic. The arms only go out for the ground when it is nearly there.
  const panic = panicking(vy, air), brace = fall * (1 - smoothstep(T.brace[0]!, T.brace[1]!, land));
  const flail = smoothstep(T.flailAir[0]!, T.flailAir[1]!, air) * (1 - 0.45 * stream * (1 - panic)) * (1 + 0.7 * panic) * (1 - 0.7 * brace);
  const tuck = a.tuck * smoothstep(T.tuckSpin[0]!, T.tuckSpin[1]!, spin) * flying;
  const w = Math.PI * 2 * a.hz * a.time + a.phase;

  // Which way up is it? 1 = on its back in the air, -1 = face down. Everything hangs from the waist, as if on a wire: on the
  // back that means arched, arms flung past the head, knees dropping; face down it folds and the limbs dangle.
  qrot(F, 0, Q, CHEST * 4, 0, 0, 1);
  const up = F[1]!;
  qrot(F, 0, Q, PELVIS * 4, 0, 0, 1);
  const u = 0.5 * (up + F[1]!) * flying, back = Math.max(0, u), front = Math.max(0, -u);

  // Spine: arched back or folded round the hit, never still.
  const bend = Math.max(-1, Math.min(1, a.arch + u * T.hang * (1 - Math.abs(a.arch) * 0.6)));
  const arch = Math.max(0, bend), pike = Math.max(0, -bend);
  const breathe = Math.sin(w * 0.7 + 1.3) * T.wobble * flying, sway = Math.sin(w * 0.53 + 0.4) * T.wobble * flying;
  euler(o, PELVIS, 0, 0, 0);
  euler(o, ABDOMEN, 6 - arch * T.arch.abdomen + pike * T.pike.abdomen + tuck * 24 + breathe, a.side * T.sideBend + sway, a.twist * T.sideTwist);
  euler(o, CHEST, 4 - arch * T.arch.chest + pike * T.pike.chest + tuck * 18 + breathe * 0.8, a.side * T.sideBend * 0.8 + sway * 0.7, a.twist * T.sideTwist + Math.sin(w * 0.61) * T.wobble * flying);
  euler(o, HEAD, 4 - arch * T.arch.head + pike * T.pike.head + tuck * 26 + brace * 16 * (1 - arch) - panic * 12 + breathe, -a.side * 14, a.twist * 26 + Math.sin(w * 0.47 + 2) * T.wobble * 1.4 * flying);

  // Arms: thrown open, streaming back towards where the body came from, windmilling, reaching for the ground.
  for (let k = 0; k < 2; k++) {
    const arm = ARMS[k]!, s = arm.side;
    const ph = w + (s > 0 ? 0 : Math.PI * 0.86);
    D[0] = 0.8 * s;
    D[1] = 0.12 + a.armUp[k]! + back * T.armBack[0]!;
    D[2] = 0.42 + a.armFwd[k]! - back * T.armBack[1]! + front * 0.5;
    // Streaming only counts when it opens the pose: arms swept down along the ribs read as a plank.
    qrotInv(L, 0, Q, CHEST * 4, -vx * inv, -vy * inv, -vz * inv);
    const ws = stream * T.armStream * (0.15 + 0.85 * Math.max(0, L[2]!, L[1]!));
    D[0] = D[0]! * (1 - ws) + (L[0]! + T.armSpread * s) * ws;
    D[1] = D[1]! * (1 - ws) + (L[1]! + 0.6 * a.armUp[k]! + 0.15) * ws;
    D[2] = D[2]! * (1 - ws) + L[2]! * ws;
    const wf = flail * T.armFlail;
    D[1] = D[1]! + Math.cos(ph) * wf;
    D[2] = D[2]! + Math.sin(ph) * wf;
    const wr = brace * T.reach * (1 - 0.35 * k);
    if (wr > 0) {
      qrotInv(F, 0, Q, CHEST * 4, vx * inv * 0.35, -0.8 + vy * inv * 0.2, vz * inv * 0.35);
      D[0] = D[0]! * (1 - wr) + (F[0]! + 0.4 * s) * wr;
      D[1] = D[1]! * (1 - wr) + F[1]! * wr;
      D[2] = D[2]! * (1 - wr) + (F[2]! + 0.25) * wr;
    }
    limb(o, arm.upper, s, 0, 0, a.roll[k]! * s);
    let elbow = 38 + a.elbow[k]! + back * 10;
    elbow += (T.elbowStream + a.elbow[k]! - elbow) * ws;
    elbow += (26 - elbow) * wr + wf * 34 * (0.5 + 0.5 * Math.sin(ph + 0.9)) + tuck * 46;
    hinge(o, arm.lower, 0, -s, 0, elbow);
  }

  // Legs: trail the same way, one knee always higher than the other, pedalling when there is nothing underfoot.
  for (let k = 0; k < 2; k++) {
    const leg = LEGS[k]!, s = leg.side;
    const ph = w * 0.86 + (s > 0 ? 0.6 : 0.6 + Math.PI);
    qrotInv(L, 0, Q, PELVIS * 4, -vx * inv, -vy * inv, -vz * inv);
    const ws = stream * T.legStream;
    D[0] = 0.2 * s * (1 - ws) + (L[0]! + T.legSpread * s) * ws;
    D[1] = -1 * (1 - ws) + (L[1]! - 0.25) * ws;
    D[2] = (0.16 + a.hip[k]!) * (1 - ws) + (L[2]! + a.hip[k]! * 1.4) * ws;
    const wf = flail * T.legFlail;
    D[2] = D[2]! + Math.sin(ph) * wf - arch * 0.16 + pike * 0.35 + tuck * 0.9 - back * 0.12 + front * 0.35;
    limb(o, leg.thigh, 0, -1, 0, 0);
    const knee = 26 + a.knee[k]! + ws * (T.kneeStream - 18) * Math.max(0, L[2]!) + back * (T.kneeBack + a.knee[k]!) + wf * 52 * (0.5 + 0.5 * Math.sin(ph + 1.25)) + brace * 14 + tuck * 62;
    hinge(o, leg.calf, 1, 0, 0, knee);
    euler(o, leg.foot, 20 + 12 * flying + a.knee[k]! * 0.4, 0, 0);
  }
}

/** 0..1: how much of a long drop this is by now. */
export const panicking = (vy: number, air: number): number => smoothstep(T.fallSpeed[0]!, T.fallSpeed[1]!, -vy) * smoothstep(0.2, 0.55, air);

/** A hit flings the performer into a new shape: some habits are rolled again, more of them the harder it lands. */
export function jolt(a: Act, rng: Rng, power: number): void {
  const m = 0.35 + 0.5 * power;
  const lead = rng.int(2);
  for (const i of [0, 1] as const) {
    const s = i === lead ? 1 : -1;
    a.armUp[i] += (rng.range(-0.3, 0.3) + s * 0.42 - a.armUp[i]) * m;
    a.armFwd[i] += (rng.range(-0.35, 0.35) - s * 0.2 - a.armFwd[i]) * m;
    a.elbow[i] += (rng.range(-14, 22) - s * 16 - a.elbow[i]) * m;
    a.hip[i] += (rng.range(-0.18, 0.18) + s * 0.3 - a.hip[i]) * m;
    a.knee[i] += (rng.range(-10, 16) + s * 24 - a.knee[i]) * m;
  }
  a.phase += rng.range(-1.2, 1.2) * m;
}

/** What a body slumps into once it is down: loose, opened out, nothing folded double. */
export function slump(a: Act): void {
  const o = a.target, lean = a.phase - Math.PI;
  euler(o, PELVIS, 0, 0, 0);
  euler(o, ABDOMEN, 3, lean * 1.5, lean * 1.2);
  euler(o, CHEST, 2, lean * 1.5, 0);
  euler(o, HEAD, 6, lean * 4, lean * 9);
  for (let k = 0; k < 2; k++) {
    const arm = ARMS[k]!, leg = LEGS[k]!, s = arm.side;
    D[0] = 0.78 * s;
    D[1] = -0.25 + a.armUp[k]! * 1.2;
    D[2] = 0.2 + a.armFwd[k]! * 0.6;
    limb(o, arm.upper, s, 0, 0, 0);
    hinge(o, arm.lower, 0, -s, 0, 42 + a.elbow[k]!);
    D[0] = 0.24 * s;
    D[1] = -1;
    D[2] = 0.16 + a.hip[k]! * 0.8;
    limb(o, leg.thigh, 0, -1, 0, 0);
    hinge(o, leg.calf, 1, 0, 0, 16 + a.knee[k]! * 0.6);
    euler(o, leg.foot, 30, 0, 0);
  }
}

/** Points a limb whose rest axis is (ax, ay, az) along D, rolled about itself. */
function limb(o: Float64Array, part: number, ax: number, ay: number, az: number, roll: number): void {
  const l = Math.hypot(D[0]!, D[1]!, D[2]!) || 1;
  qfromTo(qb, 0, ax, ay, az, D[0]! / l, D[1]! / l, D[2]! / l);
  if (roll !== 0) {
    qaxis(qa, 0, ax, ay, az, roll * RAD);
    qmul(o, part * 4, qb, 0, qa, 0);
  } else for (let i = 0; i < 4; i++) o[part * 4 + i] = qb[i]!;
}
function hinge(o: Float64Array, part: number, x: number, y: number, z: number, deg: number): void {
  const j = PARTS[part]!.joint!, a = deg * RAD;
  qaxis(o, part * 4, x, y, z, a < j.twistMin + 0.03 ? j.twistMin + 0.03 : a > j.twistMax - 0.05 ? j.twistMax - 0.05 : a);
}
