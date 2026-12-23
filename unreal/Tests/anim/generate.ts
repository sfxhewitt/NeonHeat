/**
 * Drives the browser game's own animator through scripted scenes and writes down everything that went in and came out:
 * every input of every frame, every order given, and every few frames the world pose of every bone. parity.cpp replays the
 * file through the C++ port and compares.
 *
 *   tsx generate.ts <out file> [--plain-roots]
 *
 * --plain-roots: Math.hypot as the plain square root of a sum of squares, which is what the port computes. V8's own is a
 * compensated sum and now and then differs in the last of 53 bits. The code under test is the same either way.
 */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import type { Quaternion, Vector3 } from 'three';
import { createAnimator, parseClips, type BodyAnimator, type ExtraBones, type HoldId, type StyleId } from '../../../apps/slowburn/src/anim';
import type { AnimAction, AnimInput, WeaponId, WorldPose } from '../../../apps/slowburn/src/core/contracts';
import { Rng, TAU, angleDelta } from '../../../apps/slowburn/src/core/math';

if (process.argv.includes('--plain-roots')) Math.hypot = (...v: number[]): number => Math.sqrt(v.reduce((sum, x) => sum + x * x, 0));

const assets = new URL('../../../apps/slowburn/public/assets/', import.meta.url).pathname;
const bank = parseClips(JSON.parse(readFileSync(`${assets}anim/clips.json`, 'utf8')), readFileSync(`${assets}anim/clips.bin`));
const N = 22;
const ACTIONS: AnimAction[] = ['none', 'dive', 'diveland', 'roll', 'getup', 'knockdown', 'stagger', 'melee', 'throw', 'slide', 'dance', 'talk', 'crouch', 'cower', 'vault'];
const WEAPONS: (WeaponId | null)[] = [null, 'twins', 'hornet', 'loudhailer', 'longshot', 'shunt'];
const HOLDS: (HoldId | null | undefined)[] = [undefined, null, 'twins', 'pistol', 'smg', 'shotgun', 'rifle', 'cannon'];
const SIDES = ['l', 'r', 'both'] as const;

/** Just enough of three's vectors for the animator, so the generator needs no packages. */
class V {
  x = 0; y = 0; z = 0; w = 1;
  constructor(x = 0, y = 0, z = 0) { this.set(x, y, z); }
  set(x: number, y: number, z: number, w = 1): this { this.x = x; this.y = y; this.z = z; this.w = w; return this; }
}
const vec = (x = 0, y = 0, z = 0): Vector3 => new V(x, y, z) as unknown as Vector3;

/* ---- file */
class Out {
  private buf = Buffer.alloc(1 << 20);
  private at = 0;
  private room(n: number): void {
    if (this.at + n > this.buf.length) this.buf = Buffer.concat([this.buf, Buffer.alloc(this.buf.length)]);
  }
  u8(v: number): void { this.room(1); this.buf.writeUInt8(v, this.at); this.at += 1; }
  u32(v: number): void { this.room(4); this.buf.writeUInt32LE(v >>> 0, this.at); this.at += 4; }
  f64(...vs: number[]): void { for (const v of vs) { this.room(8); this.buf.writeDoubleLE(v, this.at); this.at += 8; } }
  f32(vs: ArrayLike<number>, n = vs.length): void { for (let k = 0; k < n; k++) { this.room(4); this.buf.writeFloatLE(vs[k]!, this.at); this.at += 4; } }
  str(s: string): void { this.u32(s.length); for (const c of s) this.u8(c.charCodeAt(0)); }
  done(): Buffer { return this.buf.subarray(0, this.at); }
}
const out = new Out();
const enum Op { End = 0, Frame = 1, Play = 2, Recoil = 3, Reload = 4, Flinch = 5, Support = 6, Hold = 7, Wind = 8, Reset = 9, FromRagdoll = 10, Extras = 11 }

/* ---- somebody to drive */
class Puppet {
  readonly a: BodyAnimator;
  readonly i: AnimInput = { dt: 1 / 60, pos: vec(), yaw: 0, vel: vec(), grounded: true, aiming: 1, aimYaw: 0, aimPitch: 0, weapon: 'twins', crouch: 0, diveDir: vec(0, 0, 1), diveT: 0 };
  frames = 0;
  private falls = 0;
  constructor(style: StyleId, extra: ExtraBones, private readonly every: number) {
    this.a = createAnimator(bank, { style, extra });
    this.a.onStep = (side) => { this.falls |= side === 'l' ? 1 : 2; };
    if (style !== 'runner') this.i.weapon = 'hornet';
  }
  frame(dt = 1 / 60): this {
    const { a, i } = this;
    i.dt = dt;
    this.falls = 0;
    a.update(i);
    out.u8(Op.Frame);
    out.f64(i.dt, i.pos.x, i.pos.y, i.pos.z, i.yaw, i.vel.x, i.vel.y, i.vel.z, i.grounded ? 1 : 0, i.aiming, i.aimYaw, i.aimPitch, WEAPONS.indexOf(i.weapon), i.crouch, i.diveDir.x, i.diveDir.y, i.diveDir.z, i.diveT);
    out.u8(this.falls); out.u8(ACTIONS.indexOf(a.action)); out.u8(a.down ? 1 : 0);
    const keep = this.frames++ % this.every === 0;
    out.u8(keep ? 1 : 0);
    if (keep) this.keep();
    return this;
  }
  private keep(): void {
    const { a } = this, p = new V(), q = new V();
    out.f64(a.actionTime, a.actionLength);
    out.f32(a.pose.p); out.f32(a.pose.q);
    for (const s of ['l', 'r'] as const) { a.weaponSocket(s, p as unknown as Vector3, q as unknown as Quaternion); out.f32([p.x, p.y, p.z, q.x, q.y, q.z, q.w]); }
  }
  /** Moves with its own velocity. `each` runs before every frame. */
  run(seconds: number, dt = 1 / 60, each: (t: number) => void = () => {}): this {
    const { i } = this;
    for (let k = 0, n = Math.round(seconds / dt); k < n; k++) {
      each(k * dt);
      i.pos.x += i.vel.x * dt; i.pos.y += i.vel.y * dt; i.pos.z += i.vel.z * dt;
      this.frame(dt);
    }
    return this;
  }
  move(heading: number, speed: number): this { this.i.vel.set(Math.sin(heading) * speed, 0, Math.cos(heading) * speed); return this; }
  aim(yaw: number, pitch = 0): this { this.i.aimYaw = this.i.yaw = yaw; this.i.aimPitch = pitch; return this; }
  play(action: AnimAction, o: { speed?: number; faceUp?: boolean } = {}): this {
    this.a.play(action, o);
    out.u8(Op.Play); out.u8(ACTIONS.indexOf(action)); out.f64(o.speed ?? 1); out.u8(o.faceUp === undefined ? 0 : o.faceUp ? 1 : 2);
    return this;
  }
  recoil(k: number, side: 'l' | 'r' | 'both'): this { this.a.recoil(k, side); out.u8(Op.Recoil); out.f64(k); out.u8(SIDES.indexOf(side)); return this; }
  reload(s: number): this { this.a.startReload(s); out.u8(Op.Reload); out.f64(s); return this; }
  flinch(bone: number, x: number, y: number, z: number, power: number): this { this.a.flinch(bone, vec(x, y, z), power); out.u8(Op.Flinch); out.u8(bone); out.f64(x, y, z, power); return this; }
  support(at: [number, number, number] | null): this { this.a.setSupport(at && vec(...at)); out.u8(Op.Support); out.u8(at ? 1 : 0); out.f64(...(at ?? [0, 0, 0])); return this; }
  hold(id: HoldId | null | undefined): this { this.a.setHold(id); out.u8(Op.Hold); out.u8(HOLDS.indexOf(id)); return this; }
  wind(x: number, y: number, z: number): this { this.a.setWind(vec(x, y, z)); out.u8(Op.Wind); out.f64(x, y, z); return this; }
  reset(): this { this.a.reset(); out.u8(Op.Reset); return this; }
  fromRagdoll(pose: WorldPose, faceUp: boolean): this { this.a.fromRagdoll(pose, faceUp); out.u8(Op.FromRagdoll); out.f32(pose.p, N * 3); out.f32(pose.q, N * 4); out.u8(faceUp ? 1 : 0); return this; }
  extras(pose: WorldPose, dt: number, x: number, y: number, z: number): this {
    this.a.updateExtras(pose, dt, vec(x, y, z));
    out.u8(Op.Extras); out.f32(pose.p, N * 3); out.f32(pose.q, N * 4); out.f64(dt, x, y, z);
    out.f32(this.a.pose.p); out.f32(this.a.pose.q);
    return this;
  }
  /** Fire `n` times at the given rate while running. */
  fire(n: number, gap: number, strength: number): this {
    const two = this.i.weapon === 'twins';
    for (let k = 0; k < n; k++) this.recoil(strength, two ? (k % 2 ? 'l' : 'r') : 'r').run(gap);
    return this;
  }
  /** The Runner's own dive to touch-down; `scale` slows its clock. `each` steers the aim. */
  dive(heading: number, scale = 1, each: (t: number) => void = () => {}): this {
    const { i } = this, up = 3.7, g = 9.6, T = (2 * up) / g, dt = scale / 60;
    i.diveDir.set(Math.sin(heading), 0, Math.cos(heading)); i.diveT = 0; i.grounded = false;
    this.move(heading, 7.4); i.vel.y = up;
    this.play('dive');
    for (let t = dt; t < T; t += dt) {
      i.vel.y = up - g * t; i.diveT = t / T;
      each(t);
      i.pos.x += i.vel.x * dt; i.pos.z += i.vel.z * dt; i.pos.y = Math.max(0, i.pos.y + i.vel.y * dt);
      this.frame(dt);
    }
    i.pos.y = 0; i.vel.y = 0; i.grounded = true; i.diveT = 1;
    return this.play('diveland');
  }
  /** Off the ground and down again. */
  jump(up: number): this {
    const { i } = this, dt = 1 / 60;
    i.grounded = false; i.vel.y = up;
    do { i.vel.y -= 9.6 * dt; i.pos.x += i.vel.x * dt; i.pos.z += i.vel.z * dt; i.pos.y = Math.max(0, i.pos.y + i.vel.y * dt); i.grounded = i.pos.y <= 0; this.frame(dt); } while (!i.grounded);
    i.vel.y = 0;
    return this;
  }
  /** Copy of the pose as a ragdoll would hand it over. */
  body(): WorldPose { return { p: this.a.pose.p.slice(0, N * 3), q: this.a.pose.q.slice(0, N * 4) }; }
}

/* ---- scenes */
let scenes = 0;
const list: [string, StyleId, number, (d: Puppet) => void, ExtraBones | undefined][] = [];
const scene = (name: string, style: StyleId, every: number, act: (d: Puppet) => void, extra?: ExtraBones): void => { list.push([name, style, every, act, extra]); };

scene('stand and aim', 'runner', 3, (d) => {
  d.i.aiming = 0; d.run(1.5); d.i.aiming = 1; d.run(1.5); d.i.crouch = 1; d.run(1); d.i.crouch = 0; d.i.aiming = 0; d.run(1); d.i.weapon = null; d.run(1.5); d.i.weapon = 'twins'; d.i.aiming = 1; d.run(1);
});
scene('long idle', 'runner', 12, (d) => { d.i.aiming = 0; d.run(20); d.i.weapon = null; d.run(20); });
scene('walk, jog, sprint in all directions, aim turning', 'runner', 4, (d) => {
  for (const v of [1.2, 3.6, 7.4]) for (let h = 0; h < 8; h++) { d.move((h * TAU) / 8, v).run(0.7, 1 / 60, () => d.aim(d.i.aimYaw + 0.02, Math.sin(d.i.aimYaw) * 0.4)); if (h % 4 === 3) d.move(0, 0).run(0.4); }
});
scene('crouched and unarmed walking', 'runner', 4, (d) => {
  d.i.crouch = 1; d.move(0.5, 1.6).run(1.5); d.aim(2.6).run(1); d.i.crouch = 0.4; d.i.weapon = null; d.i.aiming = 0; d.move(2, 2.4).run(1.5); d.move(2, 0).run(0.6); d.i.crouch = 0; d.move(-1, 5).run(1.5);
});
scene('aim to the limits', 'runner', 3, (d) => {
  for (const w of ['twins', 'longshot', 'shunt'] as const) { d.i.weapon = w; for (const [y, p] of [[0, 1.4], [1.5, -1.4], [3.1, 1.2], [-3, -0.9], [-1.2, 0]] as const) d.aim(y, p).run(0.55); }
  d.run(2, 1 / 60, (t) => { d.i.yaw = 0; d.i.aimYaw = t * 3.2; }); // right round, the body told to stay
});
scene('fire and reload every weapon', 'runner', 3, (d) => {
  for (const [w, gap, k] of [['twins', 0.1, 1], ['hornet', 0.07, 0.6], ['loudhailer', 0.4, 1.8], ['longshot', 0.5, 1.6], ['shunt', 0.6, 2]] as const) {
    d.i.weapon = w; d.support(w === 'twins' ? null : [0, 0.03, 0.17]); d.run(0.4).fire(4, gap, k).reload(1.1).run(1.25).move(1, 4).fire(2, gap, k).reload(0.8).run(0.9).move(0, 0);
  }
});
scene('dives with the aim elsewhere', 'runner', 2, (d) => {
  for (let k = 0; k < 6; k++) {
    d.aim(k * 0.9, 0.1); d.run(0.35);
    d.dive((k * TAU) / 4 + (k > 3 ? 0.8 : 0), k % 2 ? 0.4 : 1, (t) => { d.aim(k * 0.9 + t * (k - 2), Math.sin(t * 5) * 0.4); if (t > 0.3 && t < 0.32) d.recoil(1, 'both'); });
    d.move((k * TAU) / 4, 3).run(0.25).move(0, 0).run(0.35).play(k === 3 ? 'none' : 'getup').run(0.8);
  }
  d.i.weapon = 'loudhailer'; d.run(0.3).dive(2).run(0.4).play('getup').run(0.8);
  d.i.weapon = null; d.i.aiming = 0; d.run(0.5).dive(-1).run(0.4).play('getup').run(0.8);
});
scene('jumps, landings and hard stops', 'runner', 2, (d) => {
  d.run(0.3).jump(3.4).run(0.7).move(0.3, 6).run(0.8).jump(4).run(0.6).move(0, 0).run(0.8).move(2, 3).run(0.5).jump(6).move(0, 0).run(1);
  d.i.weapon = 'hornet'; d.jump(3).run(0.6); d.i.pos.y = 0.18; d.run(0.4); d.i.pos.y = 0; d.run(0.4);
});
scene('hits from everywhere', 'guard', 3, (d) => {
  for (let b = 0; b < N; b++) { if (b % 5 === 0) d.move(b, b % 10 ? 2 : 0); d.flinch(b, Math.sin(b * 2.1), (b % 3) * 0.3 - 0.3, Math.cos(b * 2.1), 0.6 + (b % 4) * 0.3).run(0.25); }
  d.move(0, 0).flinch(3, 0, 0, -1, 1.5).play('stagger').run(0.9).play('stagger', { speed: 1.5 }).run(0.7);
  d.play('knockdown').run(1.4).play('getup').run(1.6).play('knockdown', { faceUp: false }).run(1.4).play('getup').run(1.8).play('knockdown', { faceUp: false }).run(0.5).play('none').run(1.4);
});
scene('clip actions', 'runner', 3, (d) => {
  d.move(0.4, 4).run(0.4).play('roll').run(0.9).play('slide').run(0.8).play('none').run(0.5).play('vault').run(0.7).move(0, 0).run(0.4);
  for (let k = 0; k < 4; k++) d.play('melee').run(0.5);
  d.move(1, 2.5).play('melee').run(0.4).play('melee', { speed: 0.6 }).run(0.7).play('throw').run(1).move(0, 0).play('throw').run(1.2).play('talk').run(1.4).play('dance').run(1.6).move(2, 1.4).run(0.8).play('none').run(0.5);
  d.play('crouch').run(0.7).play('cower').run(1).play('none').run(0.7);
  d.i.weapon = 'loudhailer'; d.run(0.3).move(1, 4).play('roll').run(0.9).play('slide').run(0.6).play('none').run(0.4);
});
scene('slow motion and stopped time', 'runner', 6, (d) => {
  d.move(0.8, 6).run(0.5); d.run(0.5, 0.16 / 60, (t) => d.aim(0.8 + t, 0.2)).recoil(1, 'r').run(0.3, 0.16 / 60).flinch(8, 1, 0, 0.3, 1).run(0.3, 0.16 / 60);
  for (let k = 0; k < 12; k++) d.frame(0); // paused
  d.dive(0.8, 0.16, (t) => d.aim(0.8 + t * 2, 0.1)).run(0.2, 0.16 / 60).run(0.4, 1 / 144).play('getup').run(0.8, 1 / 90).run(0.6, 1 / 30).run(0.6, 1 / 14);
});
scene('coat in wind, sprints and teleports', 'runner', 2, (d) => {
  d.wind(4, 0, -2).run(1.5).move(1, 7.4).run(1.2).move(-2, 7.4).run(0.8).move(0, 0).run(1.2).wind(0, 0, 0);
  d.i.pos.x += 9; d.run(0.8); d.reset(); d.i.pos.z -= 4; d.aim(2).run(0.8).run(1, 1 / 60, (t) => d.aim(2 + t * 6));
  d.i.crouch = 1; d.run(0.8);
});
scene('coat tails of a foe', 'chorister', 3, (d) => { d.run(0.6).move(1, 3).run(1.2).wind(6, 0, 3).move(-1, 4.5).run(1.2).move(0, 0).run(1).play('knockdown').run(1.2).play('getup').run(1.4); });
for (const s of ['scrapper', 'chorister', 'guard', 'heavy', 'boss'] as const) {
  scene(`${s}: every hold`, s, 4, (d) => {
    for (const h of HOLDS) {
      d.hold(h); d.i.aiming = 0; d.aim(d.i.yaw + 1.1, 0.1).move(d.i.yaw + 0.5, 1.4).run(0.6);
      d.i.aiming = 1; d.support(h === 'rifle' ? [0, 0.02, 0.3] : null).move(d.i.yaw - 1.7, 2.6).run(0.6).recoil(1.2, 'r').run(0.12).recoil(1.2, 'both').run(0.2).move(0, 0).reload(0.9).run(1);
    }
    d.hold(undefined); d.i.weapon = 'twins'; d.run(0.6).play('stagger').run(0.8);
  });
}
scene('ragdoll there and back', 'runner', 2, (d) => {
  for (const up of [true, false, true]) {
    d.run(0.4).play('knockdown', { faceUp: up }).run(1);
    const rag = d.body(), h = up ? 0.4 : -0.7;
    for (let k = 0; k < 40; k++) { for (let b = 0; b < N; b++) { rag.p[b * 3]! += Math.sin(h) * 0.04; rag.p[b * 3 + 1]! += Math.max(-0.02, 0.03 - k * 0.002); rag.p[b * 3 + 2]! += Math.cos(h) * 0.04; } d.extras(rag, 1 / 60, 0.3, 0, 0.1); }
    d.i.pos.set(rag.p[0]! + 0.3, 0, rag.p[2]! - 0.1); d.aim(d.i.yaw + 1);
    d.fromRagdoll(rag, up).run(2.2);
  }
});
scene('ragdoll of a foe', 'heavy', 2, (d) => {
  for (const up of [false, true]) { d.run(0.4).play('knockdown', { faceUp: up }).run(1); const rag = d.body(); d.i.pos.set(rag.p[0]! - 0.2, 0, rag.p[2]! + 0.3); d.fromRagdoll(rag, up); d.i.crouch = 1; d.run(1); d.i.crouch = 0; d.run(1.2); }
});
scene('ragdoll picked up off a rail, head over hips', 'guard', 2, (d) => {
  d.run(0.4);
  for (const up of [true, false]) { const rag = d.body(); d.i.pos.x += 0.2; d.fromRagdoll(rag, up).run(1.8); }
});
/** Bones no real model has yet: a lone tail, a chain of one, bones that hang stiffly, parents by number. The two chains are
 *  kept apart: neighbours of unequal length are sewn together here and read past their end; the port leaves them unsewn. */
scene('odd extra bones', 'guard', 2, (d) => { d.wind(3, 0, 1).run(0.6).move(0.7, 5).run(1).move(0, 0).run(0.6).play('knockdown').run(1).play('getup').run(1.4); }, {
  extraBones: [
    { name: 'tail_1', parent: 0, head: [0, 0.98, -0.14] }, { name: 'tail_2', parent: 'tail_1', head: [0, 0.8, -0.17] },
    { name: 'strap', parent: 'spine3', head: [0.1, 1.3, 0.15] }, { name: 'badge', parent: 'head', head: [0, 1.75, 0.1] }, { name: 'pin', parent: 25, head: [0, 1.78, 0.12] },
  ],
  chains: [['tail_1', 'tail_2'], ['strap'], ['nobody']],
});

/** Orders at random, as in tests/unit/slowburn/anim.test.ts: whatever the scenes above forgot. */
const thrash = (style: StyleId, seed: number, frames: number): void => scene(`anything at all, ${style}`, style, 4, (d) => {
  const r = new Rng(seed), { i } = d, vel = { x: 0, z: 0 }, go = { x: 0, z: 0 };
  let ty = 0, tp = 0, vy = 0, fly = -1;
  for (let f = 0; f < frames; f++) {
    if (r.next() < 0.02) { const h = r.range(-3.14, 3.14), v = r.pick([0, 0, 1, 2.5, 4.5, 6]); go.x = Math.sin(h) * v; go.z = Math.cos(h) * v; }
    vel.x += (go.x - vel.x) * 0.18; vel.z += (go.z - vel.z) * 0.18;
    if (r.next() < 0.015) { ty = r.range(-3.14, 3.14); tp = r.range(-0.8, 0.8); }
    i.aimYaw += angleDelta(i.aimYaw, ty) * 0.2; i.yaw = i.aimYaw; i.aimPitch += (tp - i.aimPitch) * 0.2;
    if (r.next() < 0.006) i.weapon = r.pick(WEAPONS);
    if (r.next() < 0.004) d.hold(r.pick(HOLDS));
    if (r.next() < 0.01) i.aiming = r.next() < 0.7 ? 1 : 0;
    if (r.next() < 0.01) i.crouch = r.next() < 0.3 ? 1 : 0;
    if (r.next() < 0.05) d.recoil(r.range(0.3, 1.8), r.pick(SIDES));
    if (r.next() < 0.006) d.reload(1.2);
    if (r.next() < 0.015) d.flinch(r.int(N), r.range(-1, 1), r.range(-0.4, 0.4), r.range(-1, 1), r.range(0.3, 1.5));
    if (r.next() < 0.018) {
      const act = r.pick(ACTIONS);
      fly = -1;
      if (act === 'dive') { const h = r.range(-3.14, 3.14); i.diveDir.set(Math.sin(h), 0, Math.cos(h)); i.diveT = 0; fly = 0; vy = 3.7; }
      d.play(act, { faceUp: r.next() < 0.5 });
    }
    const dt = r.next() < 0.03 ? 0 : r.next() < 0.1 ? 0.16 / 60 : 1 / 60;
    if (fly >= 0) { fly += dt; i.vel.set(i.diveDir.x * 7.4, vy, i.diveDir.z * 7.4); i.diveT = Math.min(1, fly / 0.77); } else i.vel.set(vel.x, vy, vel.z);
    vy = i.pos.y > 0 || fly >= 0 ? vy - 9.6 * dt : 0;
    i.pos.x += i.vel.x * dt; i.pos.y += i.vel.y * dt; i.pos.z += i.vel.z * dt;
    if (i.pos.y <= 0) { i.pos.y = 0; vy = 0; if (fly > 0.1) { fly = -1; d.play('diveland'); } }
    i.grounded = i.pos.y <= 0;
    d.frame(dt);
  }
});
for (const [style, seed] of [['runner', 11], ['scrapper', 12], ['chorister', 15], ['guard', 13], ['heavy', 16], ['boss', 14]] as const) thrash(style, seed, 1500);

/* ---- write */
out.str('sb-anim-parity-2');
const seeds = [1, 7, 20261222, 0xffffffff];
out.u32(seeds.length);
for (const s of seeds) { const r = new Rng(s); out.u32(s); out.u32(500); for (let k = 0; k < 500; k++) out.f64(r.next()); }
out.u32(list.length);
let total = 0;
for (const [name, style, every, act, own] of list) {
  const model = own ? JSON.stringify(own) : readFileSync(`${assets}characters/${style}.json`, 'utf8');
  out.str(name); out.str(style); out.str(model);
  const d = new Puppet(style, JSON.parse(model) as ExtraBones, every);
  act(d);
  out.u8(Op.End);
  scenes++; total += d.frames;
}
const file = process.argv[2] ?? 'reference.bin', bytes = out.done();
mkdirSync(dirname(file), { recursive: true });
writeFileSync(file, bytes);
console.log(`${scenes} scenes, ${total} frames, ${(bytes.length / 1e6).toFixed(1)} MB -> ${file}`);
