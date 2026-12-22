/** Bodies in motion, checked with numbers: kinematics, true barrels, planted feet, no pops, a coat that behaves. */
import { readFileSync } from 'node:fs';
import { Quaternion, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { coat } from '../../../apps/slowburn/labs/anim.coat';
import { createAnimator, parseClips, type BodyAnimator, type StyleId } from '../../../apps/slowburn/src/anim';
import { sample } from '../../../apps/slowburn/src/anim/clips';
import { LOCK } from '../../../apps/slowburn/src/anim/legs';
import { ARM, B, LEG, N, OFF, PARENT, REST, fk, ik } from '../../../apps/slowburn/src/anim/rig';
import { BONES, type AnimAction, type AnimInput, type WeaponId } from '../../../apps/slowburn/src/core/contracts';
import { Rng, angleDelta } from '../../../apps/slowburn/src/core/math';

const dir = new URL('../../../apps/slowburn/public/assets/anim/', import.meta.url).pathname;
const bank = parseClips(JSON.parse(readFileSync(`${dir}clips.json`, 'utf8')), readFileSync(`${dir}clips.bin`));
const DEG = 180 / Math.PI;
const GUNS: WeaponId[] = ['twins', 'hornet', 'loudhailer', 'longshot', 'shunt'];

/** An animator with somebody to drive it. */
class Puppet {
  readonly a: BodyAnimator;
  readonly i: AnimInput = { dt: 1 / 60, pos: new Vector3(), yaw: 0, vel: new Vector3(), grounded: true, aiming: 1, aimYaw: 0, aimPitch: 0, weapon: 'twins', crouch: 0, diveDir: new Vector3(0, 0, 1), diveT: 0 };
  constructor(style: StyleId = 'runner') {
    this.a = createAnimator(bank, { style, extra: style === 'runner' ? coat : undefined });
    this.a.update(this.i);
  }
  run(seconds: number, dt = 1 / 60): this {
    for (let k = Math.round(seconds / dt); k > 0; k--) { this.i.dt = dt; this.i.pos.addScaledVector(this.i.vel, dt); this.a.update(this.i); }
    return this;
  }
  aim(yaw: number, pitch: number): this { this.i.aimYaw = this.i.yaw = yaw; this.i.aimPitch = pitch; return this; }
  move(heading: number, speed: number): this { this.i.vel.set(Math.sin(heading) * speed, 0, Math.cos(heading) * speed); return this; }
  /** Fly the Runner's own dive to touch-down, calling `each` every frame. */
  dive(heading: number, each: (t: number) => void = () => {}): this {
    const { i } = this, up = 3.7, g = 9.6, T = (2 * up) / g, dt = 1 / 120;
    i.diveDir.set(Math.sin(heading), 0, Math.cos(heading)); i.diveT = 0; i.grounded = false;
    this.move(heading, 7.4); i.vel.y = up;
    this.a.play('dive');
    for (let t = dt; t < T; t += dt) { i.dt = dt; i.vel.y = up - g * t; i.pos.addScaledVector(i.vel, dt); i.pos.y = Math.max(0, i.pos.y); i.diveT = t / T; this.a.update(i); each(t); }
    i.pos.y = 0; i.vel.y = 0; i.grounded = true; i.diveT = 1;
    this.a.play('diveland');
    return this;
  }
  /** Angle between a barrel and the aim, degrees. */
  off(side: 'l' | 'r'): number {
    this.a.weaponSocket(side, P, Q);
    const c = Math.cos(this.i.aimPitch), want = new Vector3(Math.sin(this.i.aimYaw) * c, Math.sin(this.i.aimPitch), Math.cos(this.i.aimYaw) * c);
    return new Vector3(0, 0, 1).applyQuaternion(Q).angleTo(want) * DEG;
  }
  at(bone: number): Vector3 { return new Vector3().fromArray(this.a.pose.p, bone * 3); }
  turn(bone: number): Quaternion { return new Quaternion().fromArray(this.a.pose.q, bone * 4); }
}
const P = new Vector3();
const Q = new Quaternion();

describe('rig and clips', () => {
  it('uses the contract bone order', () => {
    expect(N).toBe(BONES.length);
    expect(Object.values(B)).toEqual(BONES.map((_, i) => i));
  });

  it('forward kinematics matches the converter: worldQ = parentQ * q, worldP = parentP + parentQ * offset', () => {
    const l = new Float32Array(N * 4), h = new Float32Array(3), p = new Float32Array(N * 3), q = new Float32Array(N * 4);
    let worst = 0;
    for (const c of bank.clips.values()) for (const f of [0, c.frames >> 1, c.frames - 1]) {
      sample(c, (f / (c.frames - 1)) * c.dur - (c.loop && f === c.frames - 1 ? 1e-6 : 0), l, h);
      p.set(h); q.set(l.subarray(0, 4));
      fk(l, p, q);
      const wp: Vector3[] = [], wq: Quaternion[] = [];
      for (let b = 0; b < N; b++) {
        const own = new Quaternion().fromArray(c.q, (f * N + b) * 4), a = PARENT[b]!;
        if (a < 0) { wq.push(own); wp.push(new Vector3().fromArray(c.p, f * 3)); } else { wq.push(wq[a]!.clone().multiply(own)); wp.push(new Vector3().fromArray(OFF, b * 3).applyQuaternion(wq[a]!).add(wp[a]!)); }
        worst = Math.max(worst, wp[b]!.distanceTo(new Vector3().fromArray(p, b * 3)));
      }
    }
    expect(worst).toBeLessThan(2e-3);
  });

  it('measures the true ground speed of each cycle from its planted feet', () => {
    const g = bank.gaits;
    expect(g.walk.speed).toBeGreaterThan(0.95); expect(g.walk.speed).toBeLessThan(1.25);
    expect(g.jog.speed).toBeGreaterThan(5.4); expect(g.jog.speed).toBeLessThan(6.4);
    expect(g.sprint.speed).toBeGreaterThan(8); expect(g.sprint.speed).toBeLessThan(9.3);
    for (const c of Object.values(g)) expect(Math.abs((((c.mid[1] - c.mid[0]) % 1) + 1) % 1 - 0.5)).toBeLessThan(0.08);
  });
});

describe('two-bone IK', () => {
  it('reaches anything in range, keeps bone lengths, bends towards the pole and never breaks out of range', () => {
    const r = new Rng(5), p = new Float32Array(N * 3), q = new Float32Array(N * 4);
    for (const m of [...ARM, ...LEG]) for (let k = 0; k < 400; k++) {
      p[m.a * 3] = r.range(-1, 1); p[m.a * 3 + 1] = r.range(0, 2); p[m.a * 3 + 2] = r.range(-1, 1);
      const a = new Vector3().fromArray(p, m.a * 3), reach = m.l1 + m.l2, d = new Vector3(r.range(-1, 1), r.range(-1, 1), r.range(-1, 1)).normalize(), len = k % 5 === 0 ? r.range(1.05, 3) * reach : r.range(0.25, 0.93) * reach;
      const t = a.clone().addScaledVector(d, len), pole = new Vector3(r.range(-1, 1), r.range(-1, 1), r.range(-1, 1)).normalize();
      if (Math.abs(pole.dot(d)) > 0.95) continue;
      ik(m, p, q, t.x, t.y, t.z, pole.x, pole.y, pole.z);
      const b = new Vector3().fromArray(p, m.b * 3), c = new Vector3().fromArray(p, m.c * 3);
      expect(a.distanceTo(b)).toBeCloseTo(m.l1, 4); expect(b.distanceTo(c)).toBeCloseTo(m.l2, 4);
      if (len < reach * 0.94) expect(c.distanceTo(t)).toBeLessThan(1e-3); else expect(c.sub(a).normalize().dot(d)).toBeGreaterThan(0.9999);
      const flat = pole.clone().addScaledVector(d, -pole.dot(d)), out = b.clone().sub(a).addScaledVector(d, -b.clone().sub(a).dot(d));
      if (out.length() > 0.01) expect(out.normalize().dot(flat.normalize())).toBeGreaterThan(0.999);
      // The rotations carry the rest pose onto those positions.
      expect(new Vector3().fromArray(OFF, m.b * 3).applyQuaternion(new Quaternion().fromArray(q, m.a * 4)).add(a).distanceTo(b)).toBeLessThan(1e-3);
    }
  });
});

describe('aiming', () => {
  it('points every barrel along the aim to within a degree once settled', () => {
    for (const w of GUNS) for (const [y, p] of [[0, 0], [1.2, 0.5], [-2.4, -0.6], [3.1, 0.2]] as const) {
      const d = new Puppet(); d.i.weapon = w; d.aim(y, p).run(2.2);
      expect(d.off('r'), `${w} ${y} ${p}`).toBeLessThan(1);
      if (w === 'twins') expect(d.off('l')).toBeLessThan(1);
    }
    for (const s of ['scrapper', 'chorister', 'guard', 'heavy', 'boss'] as const) { const d = new Puppet(s); d.i.weapon = 'hornet'; d.aim(0.9, 0.3).run(3); expect(d.off('r'), s).toBeLessThan(1.2); }
  });

  it('keeps up with a steady pan and settles back after recoil', () => {
    const d = new Puppet(); d.run(0.5);
    let worst = 0;
    for (let k = 0; k < 90; k++) { d.aim(d.i.aimYaw + 1.8 / 60, 0).run(1 / 60); if (k > 30) worst = Math.max(worst, d.off('r'), d.off('l')); }
    expect(worst).toBeLessThan(2.5);
    d.a.recoil(1.6, 'both'); d.run(0.05);
    expect(d.off('r')).toBeGreaterThan(5);
    d.run(0.7);
    expect(d.off('r')).toBeLessThan(1);
  });

  it('puts the off hand on the support point', () => {
    for (const w of ['hornet', 'loudhailer', 'longshot'] as const) {
      const d = new Puppet('guard'), at = new Vector3(0, 0.02, 0.3); d.i.weapon = w; d.a.setSupport(at); d.run(1.5);
      d.a.weaponSocket('r', P, Q);
      const hold = at.clone().applyQuaternion(Q).add(P), palm = new Vector3(0.082, -0.03, 0).applyQuaternion(d.turn(B.handL)).add(d.at(B.handL));
      expect(palm.distanceTo(hold), w).toBeLessThan(0.02);
    }
  });

  it('holds both guns on the target through a dive in any direction, aim moving or not', () => {
    for (let k = 0; k < 8; k++) {
      const d = new Puppet(); d.run(0.5);
      let worst = 0;
      d.dive((k * Math.PI) / 4, (t) => { if (t > 0.12) worst = Math.max(worst, d.off('l'), d.off('r')); });
      expect(worst, `direction ${k * 45}`).toBeLessThan(1.2);
      d.run(0.4);
      expect(Math.max(d.off('l'), d.off('r')), `sliding ${k * 45}`).toBeLessThan(1.2);
    }
  });
});

describe('feet', () => {
  it('never lets a planted foot slide, whatever the speed and direction', () => {
    for (const v of [0.8, 2.2, 5.3]) for (const h of [0, 0.9, 1.57, 2.4, 3.14, -1.2]) {
      const d = new Puppet('guard'); d.i.weapon = 'hornet'; d.move(h, v).run(1.2);
      const feet = (d.a as unknown as { legs: { feet: { state: number }[] } }).legs.feet;
      let worst = 0, planted = 0;
      for (let k = 0; k < 90; k++) {
        const was = [B.toeL, B.toeR].map((b) => d.at(b)), on = feet.map((f) => f.state === LOCK);
        d.run(1 / 60);
        [B.toeL, B.toeR].forEach((b, s) => { if (!on[s] || feet[s]!.state !== LOCK) return; planted++; const n = d.at(b); worst = Math.max(worst, Math.hypot(n.x - was[s]!.x, n.z - was[s]!.z) * 60); });
      }
      expect(planted, `${v} ${h}`).toBeGreaterThan(8);
      expect(worst, `${v} m/s towards ${h}`).toBeLessThan(0.02);
    }
  });

  it('turns on the spot by stepping: the pelvis follows an aim that leaves it, feet planted between steps', () => {
    const d = new Puppet(); d.run(0.6);
    const before = d.at(B.toeL);
    d.aim(0.5, 0).run(0.35);
    expect(d.at(B.toeL).distanceTo(before)).toBeLessThan(0.01);
    d.aim(1.9, 0).run(1.6);
    const f = new Vector3(0, 0, 1).applyQuaternion(d.turn(B.hips));
    expect(Math.abs(angleDelta(Math.atan2(f.x, f.z), 1.9))).toBeLessThan(0.6);
    expect(d.at(B.toeL).distanceTo(before)).toBeGreaterThan(0.15);
  });
});

describe('twenty thousand frames of anything at all', () => {
  const ACTS: AnimAction[] = ['none', 'dive', 'diveland', 'roll', 'getup', 'knockdown', 'stagger', 'melee', 'throw', 'slide', 'dance', 'talk', 'crouch', 'cower', 'vault'];
  /** Random orders to a body for `frames`; reports the worst joint speeds and any broken number. */
  function thrash(style: StyleId, seed: number, frames: number): { bad: number; trunk: number; joint: number; step: number; stretch: number; low: number; what: string } {
    const r = new Rng(seed), d = new Puppet(style), { a, i } = d, p = a.pose.p, q = a.pose.q, wp = p.slice(), wq = q.slice(), vel = new Vector3(), go = new Vector3(), out = { bad: 0, trunk: 0, joint: 0, step: 0, stretch: 0, low: 0, what: '' };
    let ty = 0, tp = 0, vy = 0, fly = -1;
    const ground = (k: number): number => { const own = q.subarray(k * 4, k * 4 + 4); return own[0]! ** 2 + own[1]! ** 2 + own[2]! ** 2 + own[3]! ** 2; };
    const local = (qq: Float32Array, b: number): Quaternion => { const o = new Quaternion().fromArray(qq, b * 4), u = PARENT[b]!; return u < 0 ? o : new Quaternion().fromArray(qq, u * 4).invert().multiply(o); };
    for (let f = 0; f < frames; f++) {
      if (r.next() < 0.02) { const h = r.range(-3.14, 3.14), v = r.pick([0, 0, 1, 2.5, 4.5, 6]); go.set(Math.sin(h) * v, 0, Math.cos(h) * v); }
      vel.lerp(go, 0.18);
      if (r.next() < 0.015) { ty = r.range(-3.14, 3.14); tp = r.range(-0.8, 0.8); }
      i.aimYaw += angleDelta(i.aimYaw, ty) * 0.2; i.yaw = i.aimYaw; i.aimPitch += (tp - i.aimPitch) * 0.2;
      if (r.next() < 0.004) i.weapon = r.pick([...GUNS, null]);
      if (r.next() < 0.01) i.aiming = r.next() < 0.7 ? 1 : 0;
      if (r.next() < 0.01) i.crouch = r.next() < 0.3 ? 1 : 0;
      if (r.next() < 0.05) a.recoil(r.range(0.3, 1.8), r.pick(['l', 'r', 'both']));
      if (r.next() < 0.004) a.startReload(1.2);
      if (r.next() < 0.01) a.flinch(r.int(N), new Vector3(r.range(-1, 1), r.range(-0.4, 0.4), r.range(-1, 1)), r.range(0.3, 1.5));
      if (r.next() < 0.018) {
        const act = r.pick(ACTS);
        fly = -1;
        if (act === 'dive') { const h = r.range(-3.14, 3.14); i.diveDir.set(Math.sin(h), 0, Math.cos(h)); i.diveT = 0; fly = 0; vy = 3.7; }
        a.play(act, { faceUp: r.next() < 0.5 });
      }
      const was = i.pos.clone(), dt = r.next() < 0.03 ? 0 : 1 / 60;
      if (fly >= 0) { fly += dt; i.vel.copy(i.diveDir).multiplyScalar(7.4).setY(vy); i.diveT = Math.min(1, fly / 0.77); } else i.vel.set(vel.x, vy, vel.z);
      vy = i.pos.y > 0 || fly >= 0 ? vy - 9.6 * dt : 0;
      i.pos.addScaledVector(i.vel, dt);
      if (i.pos.y <= 0) { i.pos.y = 0; vy = 0; if (fly > 0.1) { fly = -1; a.play('diveland'); } }
      i.grounded = i.pos.y <= 0; i.dt = dt;
      wp.set(p); wq.set(q);
      a.update(i);
      const shift = i.pos.clone().sub(was);
      for (let b = 0; b < q.length / 4; b++) if (Math.abs(ground(b) - 1) > 1e-3 || !Number.isFinite(p[b * 3]! + p[b * 3 + 1]! + p[b * 3 + 2]!)) out.bad++;
      if (f < 3) continue;
      for (let b = 0; b < N; b++) {
        const turn = local(q, b).angleTo(local(wq, b)) * DEG, now = d.at(b), step = now.clone().sub(new Vector3().fromArray(wp, b * 3)).sub(shift).length();
        if (b <= B.head) out.trunk = Math.max(out.trunk, turn); else if (turn > out.joint) { out.joint = turn; out.what = `${BONES[b]} in frame ${f}, ${a.action} ${a.actionTime.toFixed(2)} s, ${i.weapon} ${i.aiming}`; }
        out.step = Math.max(out.step, step);
        out.low = Math.min(out.low, now.y - i.pos.y);
        if (b > 0) out.stretch = Math.max(out.stretch, Math.abs(now.distanceTo(d.at(PARENT[b]!)) - Math.hypot(OFF[b * 3]!, OFF[b * 3 + 1]!, OFF[b * 3 + 2]!)));
      }
    }
    return out;
  }
  it.each([['runner', 11], ['scrapper', 12], ['guard', 13], ['boss', 14]] as const)('%s: no NaN, no loose quaternion, no stretched bone, no pop', (style, seed) => {
    const w = thrash(style, seed, 5000);
    expect(w.bad).toBe(0);
    expect(w.stretch).toBeLessThan(2e-3);
    // Per 60 Hz frame. The clips themselves swing a knee or a punching elbow by up to 48 degrees.
    expect(w.trunk).toBeLessThan(26);
    expect(w.joint, w.what).toBeLessThan(75);
    expect(w.step).toBeLessThan(0.75);
    expect(w.low).toBeGreaterThan(-0.45);
  });
});

describe('getting up from a ragdoll', () => {
  it('starts exactly where the body lay and ends standing where it was told to', () => {
    for (const faceUp of [true, false]) {
      const lying = new Puppet('guard'); lying.i.pos.set(3, 0, -2); lying.i.yaw = lying.i.aimYaw = 2; lying.a.reset(); lying.run(0.3);
      lying.a.play('knockdown', { faceUp }); lying.run(1.4);
      const d = new Puppet('guard'); d.i.weapon = 'hornet';
      // The AI puts the feet somewhere sensible nearby; the body must not jump there.
      d.i.pos.copy(lying.at(B.hips)).setY(0); d.i.pos.x += 0.3; d.i.yaw = d.i.aimYaw = 0.4;
      d.a.fromRagdoll(lying.a.pose, faceUp);
      d.run(1 / 60);
      for (const b of [B.hips, B.head, B.footL, B.handR]) expect(d.at(b).distanceTo(lying.at(b)), `${faceUp} ${BONES[b]}`).toBeLessThan(0.09);
      let step = 0, last = d.at(B.head);
      for (let k = 0; k < 110; k++) { d.run(1 / 60); const n = d.at(B.head); step = Math.max(step, n.distanceTo(last)); last = n; }
      expect(step).toBeLessThan(0.12);
      expect(d.a.action).toBe('none');
      expect(d.at(B.head).y).toBeGreaterThan(1.35);
      expect(Math.hypot(d.at(B.hips).x - d.i.pos.x, d.at(B.hips).z - d.i.pos.z)).toBeLessThan(0.2);
      expect(d.off('r')).toBeLessThan(2);
    }
  });
});

describe('coat', () => {
  const tips = [0, 1, 2, 3, 4, 5, 6].map((c) => N + c * 3 + 2);
  it('hangs still when the Runner stands still, clear of the legs', () => {
    const d = new Puppet(); d.a.setWind(new Vector3()); d.run(4);
    // It follows the slow shift of the hips, a millimetre or two a frame, without a shiver.
    let last = tips.map((b) => d.at(b)), pace = tips.map(() => new Vector3());
    for (let f = 0; f < 60; f++) {
      d.run(1 / 60);
      const now = tips.map((b) => d.at(b)), v = now.map((x, k) => x.clone().sub(last[k]!));
      v.forEach((x, k) => { expect(x.length()).toBeLessThan(0.004); if (f) expect(x.distanceTo(pace[k]!)).toBeLessThan(0.0012); });
      last = now; pace = v;
    }
    for (const x of last) expect(x.y).toBeLessThan(0.62);
    for (let b = N; b < N + 21; b++) for (const m of LEG) {
      const a = d.at(m.a), k = d.at(m.b), x = d.at(b), t = Math.min(1, Math.max(0, x.clone().sub(a).dot(k.clone().sub(a)) / k.distanceToSquared(a)));
      if ((b - N) % 3) expect(x.distanceTo(a.lerp(k, t))).toBeGreaterThan(0.07);
    }
  });
  it('streams out behind a dive and keeps its length', () => {
    for (const h of [0, 1.57, -1.57]) {
      const d = new Puppet(); d.run(0.5);
      let back = 0, n = 0, stretch = 0;
      d.dive(h, (t) => {
        if (t < 0.3 || t > 0.65) return;
        for (const b of tips) { back += d.at(b).sub(d.at(B.hips)).dot(d.i.diveDir); n++; const e = coat.extraBones; stretch = Math.max(stretch, Math.abs(d.at(b).distanceTo(d.at(b - 1)) - new Vector3(...(e[b - N]!.head as [number, number, number])).distanceTo(new Vector3(...(e[b - N - 1]!.head as [number, number, number]))))); }
      });
      expect(back / n).toBeLessThan(-0.3);
      expect(stretch).toBeLessThan(0.012);
    }
  });
  it('is driven alone while a ragdoll owns the body', () => {
    const d = new Puppet(); d.run(0.5);
    const rag = { p: d.a.pose.p.slice(0, N * 3), q: d.a.pose.q.slice(0, N * 4) };
    for (let k = 0; k < 30; k++) { for (let b = 0; b < N; b++) rag.p[b * 3]! += 0.05; d.a.updateExtras(rag, 1 / 60, new Vector3()); }
    expect(d.at(B.hips).x).toBeCloseTo(rag.p[0]!, 5);
    for (const b of tips) { expect(d.at(b).distanceTo(d.at(B.hips))).toBeLessThan(1); expect(d.at(b).x).toBeLessThan(rag.p[0]! + 0.35); }
  });
});

it('a paused clock leaves the pose alone', () => {
  const d = new Puppet(); d.move(0.4, 4).run(1);
  const p = d.a.pose.p.slice(), q = d.a.pose.q.slice();
  d.i.dt = 0; for (let k = 0; k < 5; k++) d.a.update(d.i);
  p.forEach((v, k) => expect(Math.abs(v - d.a.pose.p[k]!)).toBeLessThan(2e-3));
  q.forEach((v, k) => expect(Math.abs(v - d.a.pose.q[k]!)).toBeLessThan(4e-3));
  expect(REST.length).toBe(N * 3);
});
