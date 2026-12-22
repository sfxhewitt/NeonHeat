/** Hovering guns: they drift, bank into every turn, give a second's notice, and come down with a bang. */
import { Euler, Quaternion, Vector3 } from 'three';
import { BONE_COUNT, Mask, type HitOptions } from '../core/contracts';
import { angleDelta, clamp, clamp01, damp } from '../core/math';
import type { Cause } from './bodies';
import { atDifficulty, CFG } from './config';
import { sight } from './cover';
import { range, T, type Ctx, type Foe } from './foe';
import { look, spot } from './fighters';
import { pointAt, shoot, track } from './gun';

const want = new Vector3();
const euler = new Euler(0, 0, 0, 'YXZ');
const lean = new Quaternion();
const BOOM = { pos: new Vector3(), radius: 0, power: 1, kind: 'drone' as const };

export function thinkDrone(c: Ctx, f: Foe, dt: number): void {
  look(c, f, dt);
  const { rng } = c, pace = atDifficulty(CFG.difficulty.pace, c.difficulty);
  if (f.act === 'fall') return;
  if (f.act === 'spawn') {
    if (f.actT >= f.notice) { f.aware = true; c.squad.call(c, f); station(c, f); f.set('move'); } else if (f.notice === Infinity) spot(c, f, dt);
    return;
  }
  if (!c.hero.alive) { c.squad.release(f); f.shotsLeft = 0; if (f.act !== 'move') f.set('move'); if (f.arrived) station(c, f); return; }
  switch (f.act) {
    case 'move':
      f.wants = f.cool <= 0 && f.sees && f.heroDist < f.cfg.range[2];
      if (f.token === 1) { f.aimAt.copy(c.hero.chest); f.blind = false; f.set('aim'); break; }
      if (f.arrived || f.actT > 3.2 || (!f.sees && f.actT > 0.6)) { station(c, f); f.actT = 0; }
      break;
    case 'aim':
      if (!f.sees && f.unseenT > 0.4) { c.squad.release(f); f.cool = 0.5; station(c, f); f.set('move'); break; }
      if (f.arrived) station(c, f);
      if (f.actT >= f.cfg.windup * pace) {
        f.shotsLeft = f.shotOf = Math.round(range(rng, f.cfg.shots));
        f.shotN = 0; f.shotT = 0;
        f.missSide = rng.sign();
        c.squad.brief(c, f);
        f.set('fire');
      }
      break;
    case 'hold':
      if (f.actT > f.cfg.hold) { c.squad.release(f); f.cool = range(rng, f.cfg.rest) * pace; station(c, f); f.set('move'); }
      break;
    default:
  }
}

/** Picks the next place in the air to hang about: a view of the Runner, a clear flight there, not on top of a friend. */
function station(c: Ctx, f: Foe): void {
  const { hero, rng } = c, [near, best, far] = f.cfg.range, b = c.level!.bounds;
  f.arrived = false;
  let top = -1e9;
  const now = Math.atan2(f.pos.x - hero.pos.x, f.pos.z - hero.pos.z);
  f.goal.copy(f.pos);
  for (let i = 0; i < 7; i++) {
    const a = now + rng.range(-1.3, 1.3) * (1 + i * 0.15), r = clamp(best + rng.range(-2.6, 2.6), near, far);
    const p = T.c.set(hero.pos.x + Math.sin(a) * r, Math.max(hero.pos.y, b.min[1]) + range(rng, CFG.drone.hover), hero.pos.z + Math.cos(a) * r);
    p.x = clamp(p.x, b.min[0] + 0.9, b.max[0] - 0.9);
    p.z = clamp(p.z, b.min[2] + 0.9, b.max[2] - 0.9);
    p.y = Math.min(p.y, b.max[1] - 0.7);
    if (!c.physics.clearLine(f.pos, p)) continue;
    let v = (sight(c, p.x, p.y, p.z) ? 2 : 0) + (c.squad.inView(c, p.x, p.z) ? 0.8 : 0) + rng.next() * 0.5;
    for (const o of c.foes) if (o !== f && o.present && o.type === 'drone' && Math.hypot(o.goal.x - p.x, o.goal.z - p.z) < 2.6) v -= 1.5;
    if (v > top) { top = v; f.goal.copy(p); }
  }
  if (top > -1e9) return;
  // Boxed in, below the edge of a roof or down a shaft: straight up into the open first, or a hop to one side.
  const up = T.c.set(f.pos.x, Math.min(Math.max(f.pos.y + 1, hero.pos.y + CFG.drone.hover[1] + 0.8), b.max[1] - 0.7), f.pos.z);
  if (!c.physics.clearLine(f.pos, up)) { const a = rng.range(0, Math.PI * 2); up.set(f.pos.x + Math.sin(a) * 1.5, f.pos.y, f.pos.z + Math.cos(a) * 1.5); }
  if (c.physics.clearLine(f.pos, up)) f.goal.copy(up);
}

export function flyDrone(c: Ctx, f: Foe): void {
  const { dt, now } = c, g = f.cfg, D = CFG.drone;
  f.actT += dt;
  f.cool -= dt;
  if (f.act === 'fall') { fall(c, f); return; }
  want.copy(f.goal).sub(f.pos);
  want.y += Math.sin(now * 2.3 + f.id) * D.bob;
  const d = want.length(), fast = f.act === 'aim' || f.act === 'fire' ? g.walk * 0.7 : f.heroDist > g.range[2] ? g.run : g.combat;
  if (d < 0.45) f.arrived = true;
  want.multiplyScalar(Math.min(fast, d * 1.9) / Math.max(d, 1e-4));
  for (const o of c.foes) {
    if (o === f || !o.present || o.type !== 'drone' || !o.alive) continue;
    const x = f.pos.x - o.pos.x, y = f.pos.y - o.pos.y, z = f.pos.z - o.pos.z, s = Math.hypot(x, y, z);
    if (s < 1.7 && s > 1e-3) { const k = ((1.7 - s) * 3) / s; want.x += x * k; want.y += y * k; want.z += z * k; }
  }
  const ax = want.x - f.v.x, ay = want.y - f.v.y, az = want.z - f.v.z, a = Math.hypot(ax, ay, az), max = g.accel * dt, k = a > max ? max / a : 1;
  f.v.x += ax * k; f.v.y += ay * k; f.v.z += az * k;
  move(c, f);
  if (f.act !== 'spawn') track(c, f);
  else f.aimAt.set(f.pos.x + Math.sin(f.faceYaw) * 5, f.pos.y, f.pos.z + Math.cos(f.faceYaw) * 5);
  pointAt(c, f);
  const turn = angleDelta(f.yaw, f.aimYaw);
  f.yaw += clamp(turn * (1 - Math.exp(-7 * dt)), -g.turn * dt, g.turn * dt);
  let threat = 0;
  if (f.act === 'aim') threat = 0.25 + 0.7 * clamp01(f.actT / (g.windup * atDifficulty(CFG.difficulty.pace, c.difficulty)));
  else if (f.act === 'fire') {
    threat = 1;
    f.shotT -= dt;
    while (f.shotsLeft > 0 && f.shotT <= 0) {
      if (!shoot(c, f)) { if (f.actT > 0.8) f.shotsLeft = 0; else f.shotT = 0.06; break; }
      f.shotsLeft--;
      f.shotT += g.interval;
      f.v.addScaledVector(T.a.set(Math.sin(f.yaw), 0, Math.cos(f.yaw)), -0.35);
    }
    if (f.shotsLeft <= 0) f.set('hold');
  }
  f.threat = damp(f.threat, threat, 14, dt);
  f.glow = damp(f.glow, 0.55 + 0.45 * f.threat, 12, dt);
  attitude(f, Math.sin(now * 3.1 + f.id * 2) * 0.03, f.aimPitch, dt);
}

function move(c: Ctx, f: Foe): void {
  const m = f.mover;
  if (!m) { f.pos.addScaledVector(f.v, c.dt); return; }
  // Its capsule hangs below the centre: the physics thinks in feet.
  m.move(f.v, c.dt);
  f.pos.set(m.pos.x, m.pos.y + f.cfg.height / 2, m.pos.z);
  f.moved.copy(m.vel);
}

/** Leans into its own movement and writes the one-bone pose the renderer reads. */
function attitude(f: Foe, wobble: number, pitch: number, dt: number): void {
  const b = CFG.drone.bank, s = Math.sin(f.yaw), co = Math.cos(f.yaw), fwd = f.v.x * s + f.v.z * co, side = f.v.x * co - f.v.z * s;
  lean.setFromEuler(euler.set(clamp(fwd * b, -0.5, 0.5) - pitch * 0.5, f.yaw, clamp(-side * b * 1.4, -0.6, 0.6) + wobble));
  f.tilt.slerp(lean, 1 - Math.exp(-9 * dt));
  write(f);
}
function write(f: Foe): void {
  const { p, q } = f.ownPose;
  for (let i = 0; i < BONE_COUNT; i++) {
    p[i * 3] = f.pos.x; p[i * 3 + 1] = f.pos.y; p[i * 3 + 2] = f.pos.z;
    q[i * 4] = f.tilt.x; q[i * 4 + 1] = f.tilt.y; q[i * 4 + 2] = f.tilt.z; q[i * 4 + 3] = f.tilt.w;
  }
  f.pose = f.ownPose;
  f.chest.copy(f.pos);
  f.head.copy(f.pos);
}

/** Shot: shoved about while it flies, and once it is dead it leaves on the last bullet like everyone else. */
export function hurtDrone(c: Ctx, f: Foe, dir: Vector3, amount: number, o: HitOptions, cause: Cause): boolean {
  f.flash = 1;
  f.hp -= amount;
  f.v.addScaledVector(dir, o.push * CFG.drone.hitPush);
  f.tilt.multiply(T.q.setFromEuler(euler.set(c.rng.range(-0.3, 0.3), 0, c.rng.range(-0.4, 0.4))));
  if (f.hp > 0) {
    if (f.act === 'aim') f.actT = Math.max(0, f.actT - 0.25);
    return false;
  }
  f.alive = false;
  f.hp = 0;
  f.threat = 0;
  c.squad.release(f);
  f.v.addScaledVector(dir, (o.push + o.stack) * CFG.drone.hitPush);
  f.v.y += 1.5 + o.lift * 0.4;
  f.set('fall');
  c.physics.removeMover(f.id);
  f.mover = null;
  c.bodies.announce(c, f, cause, true);
  return true;
}

function fall(c: Ctx, f: Foe): void {
  const { dt } = c;
  f.deadT += dt;
  f.v.y -= 9.81 * dt;
  f.yaw += 13 * dt;
  f.tilt.multiply(T.q.setFromEuler(euler.set(dt * 5, dt * 9, dt * 3)));
  f.glow = Math.sin(f.deadT * 70) > 0 ? 1 : 0.2;
  const sp = f.v.length();
  let hit = f.deadT > CFG.drone.fallTime;
  if (sp > 0.01 && c.physics.raycast(f.pos, T.a.copy(f.v).multiplyScalar(1 / sp), sp * dt + f.cfg.radius, Mask.World, T.hit)) hit = true;
  for (const o of c.foes) if (o.up && o !== f && o.type !== 'drone' && o.chest.distanceToSquared(f.pos) < 0.6) hit = true;
  f.pos.addScaledVector(f.v, dt);
  write(f);
  if (!hit && f.pos.y > (c.level?.bounds.min[1] ?? 0) - 6) return;
  const D = CFG.drone;
  BOOM.pos.copy(f.pos);
  BOOM.radius = D.blastRadius;
  c.bodies.remove(c, f);
  c.boom(BOOM.pos, D.blastRadius, D.blastDamage, D.blastPush, D.blastLift);
  c.physics.blast(BOOM.pos, D.blastRadius, D.blastPush, D.blastLift);
  c.bus.emit('explosion', BOOM);
}
