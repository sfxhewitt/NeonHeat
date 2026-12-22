/**
 * The Auditor: a polite man inside a lifting frame. Three phases, every attack announced before it lands, and every
 * attack followed by the moment to hurt him: the coolant pack on his back opens up when the frame runs hot.
 *   1  minigun sweep, then vents
 *   2  adds the leap and its shock ring, calls drones
 *   3  sweeps both ways, leaps more, calls more
 */
import { Vector3 } from 'three';
import type { ActorHit, HitOptions } from '../core/contracts';
import { angleDelta, clamp, clamp01, damp, lerp, smooth } from '../core/math';
import { type Cause } from './bodies';
import { atDifficulty, CFG } from './config';
import { range, T, UP, type Ctx, type Foe } from './foe';
import { hurtDrone } from './drone';
import { look, pose } from './fighters';
import { pointAt, shoot, strike, track } from './gun';
import { PACK_BONE } from './hit';
import { goTo, halt } from './steer';

const B = CFG.boss;
const PHASE = { phase: 1 };
const BOOM = { pos: new Vector3(), radius: 0, power: 1, kind: 'boss' as const };
const LAND = { pos: new Vector3(), speed: 0, surface: 'concrete' as const, who: 0 as number | 'hero' };
const pace = (c: Ctx): number => atDifficulty(CFG.difficulty.pace, c.difficulty);

export function thinkBoss(c: Ctx, f: Foe, dt: number): void {
  look(c, f, dt);
  f.callT -= dt;
  if (f.act === 'spawn') {
    if (f.actT < f.notice + 0.9) return;
    f.aware = true;
    f.callT = 6;
    enter(c, f, 1);
    f.cool = 0.5;
    f.set('open');
    return;
  }
  if (!c.hero.alive) { if (f.act === 'open' || f.act === 'aim' || f.act === 'sweep') { halt(f); f.shotsLeft = 0; f.set('idle'); } return; }
  if (f.act === 'idle') f.set('open');
  if (f.act !== 'open') return;

  if (f.cool > 0) { prowl(c, f); return; }
  const { rng } = c, near = f.heroDist < B.swipeRange && f.sees;
  if (near && f.lastMove !== 'swipe') { begin(c, f, 'swipe'); f.anim?.play('melee', { speed: 0.8 }); return; }
  const drones = c.foes.reduce((n, o) => n + (o.present && o.alive && o.type === 'drone' ? 1 : 0), 0);
  if (f.phase >= 2 && f.callT <= 0 && drones === 0) { begin(c, f, 'call'); f.anim?.play('throw', { speed: 0.7 }); return; }
  const canLeap = f.phase >= 2 && f.heroDist > B.leapRange[0] && f.heroDist < B.leapRange[1];
  const leap = canLeap && (f.lastMove === 'sweep' ? rng.next() < 0.75 : rng.next() < 0.3);
  if (leap) { begin(c, f, 'coil'); return; }
  if (f.sees || c.squad.unseen < 2.5) {
    f.sweepsLeft = f.phase >= 3 ? 2 : 1;
    f.side = rng.sign();
    f.aimAt.copy(c.hero.chest);
    begin(c, f, 'aim');
  } else prowl(c, f);
}

function begin(c: Ctx, f: Foe, act: Foe['act']): void {
  halt(f);
  f.lastMove = act === 'aim' ? 'sweep' : act;
  f.exposed = 0;
  f.set(act);
  if (act === 'aim' || act === 'call') c.squad.call(c, f);
}

/** Heavy steps sideways and in, always looking at the Runner. */
function prowl(c: Ctx, f: Foe): void {
  if (f.hasGoal && !f.arrived && !f.blocked && f.actT < 3) return;
  f.actT = 0;
  const go = f.heroDist > f.cfg.range[1] * 1.15 ? f.cfg.run : f.cfg.walk;
  if (c.covers.open(c, f, f.cfg.range[1], 1.5, 8)) goTo(f, T.e.x, T.e.y, T.e.z, go, 0.3);
  else goTo(f, c.hero.pos.x, c.hero.pos.y, c.hero.pos.z, go, 5);
}

function enter(c: Ctx, f: Foe, phase: number): void {
  f.phase = phase;
  PHASE.phase = phase;
  c.bus.emit('bossPhase', PHASE);
  if (phase > 1) f.callT = 0;
}

export function actBoss(c: Ctx, f: Foe): void {
  const { dt, hero } = c, g = f.cfg;
  f.actT += dt;
  f.cool -= dt;
  f.staggerT -= dt;
  f.stagger = Math.max(0, f.stagger - dt * 22);
  ring(c, f);
  let threat = 0, glow = 0.6;
  f.face = 'hero';
  f.aimW = 0.4;
  f.crouchW = 0;
  switch (f.act) {
    case 'spawn': f.face = 'yaw'; f.aimW = 0; break;
    case 'idle': f.aimW = 0; break;
    case 'open': break;
    case 'aim': { // the barrels wind up, the frame squats
      const k = clamp01(f.actT / (g.windup * pace(c)));
      f.aimW = 1; f.crouchW = 0.35 * k;
      threat = 0.2 + 0.7 * k; glow = 0.6 + 0.4 * k;
      // The gun starts well to one side: that is the way it will come from.
      f.sweepFrom = f.heroYaw + B.sweepArc * f.side;
      f.sweepTo = f.heroYaw - B.sweepArc * f.side;
      aimAlong(c, f, lerp(f.heroYaw, f.sweepFrom, smooth(k * 1.4)));
      if (k >= 1) { f.shotT = 0; f.shotN = 0; f.shotOf = 1; f.warning = false; f.leadK = 0; f.set('sweep'); }
      break;
    }
    case 'sweep': {
      const k = clamp01((f.actT * (f.phase >= 3 ? 1.25 : 1)) / (B.sweepTime * pace(c)));
      f.aimW = 1; f.crouchW = 0.2; threat = 1; glow = 1;
      // And all the while he keeps walking towards you.
      if (f.heroDist > B.sweepStop) goTo(f, hero.pos.x, hero.pos.y, hero.pos.z, B.sweepWalk, B.sweepStop); else halt(f);
      aimAlong(c, f, lerp(f.sweepFrom, f.sweepTo, k));
      f.shotT -= dt;
      if (f.actT < 0) f.shotT = Math.max(0, f.shotT);
      while (f.shotT <= 0 && f.actT >= 0) { shootStraight(c, f); f.shotT += 60 / B.sweepRpm; }
      if (k < 1) break;
      // Third phase: a breath, then back the other way.
      if (--f.sweepsLeft > 0) { f.side = -f.side; f.sweepFrom = f.sweepTo; f.sweepTo = f.heroYaw - B.sweepArc * f.side; f.actT = -0.3; } else { halt(f); f.exposed = B.ventTime; f.set('vent'); }
      break;
    }
    case 'vent': { // steam, and his back to you
      f.face = 'yaw';
      f.faceYaw = f.heroYaw + 2.2 * f.side;
      f.aimW = 0; f.crouchW = 0.55;
      glow = 0.55 + 0.45 * Math.sin(f.actT * 16);
      f.exposed = Math.max(0.01, B.ventTime - f.actT);
      if (f.actT >= B.ventTime) { f.exposed = 0; f.cool = range(c.rng, g.rest) * pace(c); f.set('open'); }
      break;
    }
    case 'coil': {
      const k = clamp01(f.actT / (B.leapWindup * pace(c)));
      f.crouchW = 1; f.aimW = 0; threat = 0.3 + 0.7 * k; glow = 0.5 + 0.5 * k;
      if (k >= 1) takeOff(c, f);
      break;
    }
    case 'leap': {
      const k = clamp01(f.actT / B.leapAir);
      f.aimW = 0; f.crouchW = k < 0.7 ? 0.7 : 0.2; threat = 1; glow = 1;
      f.pos.lerpVectors(f.leapFrom, f.leapTo, k);
      f.pos.y += 4 * B.leapHeight * k * (1 - k);
      f.mover?.teleport(f.pos);
      if (k >= 1) touchDown(c, f);
      break;
    }
    case 'slam':
      f.crouchW = 1 - clamp01(f.actT / 0.8) * 0.7; f.aimW = 0; threat = 0.4;
      f.exposed = 0.01;
      if (f.actT > 1.15 * pace(c)) { f.exposed = 0; f.cool = range(c.rng, g.rest) * 0.7 * pace(c); f.set('open'); }
      break;
    case 'swipe': {
      const w = B.swipeWindup * pace(c);
      f.aimW = 0; threat = f.actT < w ? 1 : 0.2; glow = f.actT < w ? 1 : 0.6;
      const dx = hero.pos.x - f.pos.x, dz = hero.pos.z - f.pos.z, d = Math.hypot(dx, dz) || 1, step = f.actT < w + 0.1 && d > 1.3 ? 2.6 : 0;
      f.wantX = (dx / d) * step; f.wantZ = (dz / d) * step;
      if (!f.swung && f.actT >= w) {
        f.swung = true;
        if (d < B.swipeRange && Math.abs(hero.pos.y - f.pos.y) < 1.4 && Math.abs(angleDelta(f.yaw, f.heroYaw)) < 1.2) strike(c, f, dx / d, 0.15, dz / d, B.swipeDamage);
      }
      if (f.actT > w + 0.75) { f.swung = false; f.cool = range(c.rng, g.rest) * 0.6 * pace(c); f.set('open'); }
      break;
    }
    case 'call':
      f.aimW = 0; threat = 0.3; glow = 0.5 + 0.5 * Math.sin(f.actT * 22);
      if (f.actT > 0.9) {
        const n = B.droneCall[f.phase - 1] ?? 0;
        for (let i = 0; i < n; i++) c.director.reinforce(c, f, 'drone', i);
        f.callT = B.droneEvery[f.phase - 1] ?? 30;
        f.cool = 0.6;
        f.set('open');
      }
      break;
    case 'stagger': {
      f.aimW = 0; f.crouchW = 0.75; f.wantX = f.wantZ = 0;
      glow = Math.sin(f.actT * 37) > 0 ? 0.9 : 0.25;
      f.exposed = Math.max(0.01, f.reactFor - f.actT);
      f.face = 'yaw';
      if (f.actT >= f.reactFor) { f.exposed = 0; f.staggerT = B.staggerCooldown; f.cool = 0.5; f.anim?.play('none'); f.set('open'); }
      break;
    }
    default:
      f.set('open');
  }
  if (f.act !== 'aim' && f.act !== 'sweep') { if (f.aware) track(c, f); pointAt(c, f); }
  f.threat = damp(f.threat, threat, 12, dt);
  f.glow = damp(f.glow, glow, 20, dt);
  pose(c, f);
}

function aimAlong(c: Ctx, f: Foe, yaw: number): void {
  const d = clamp(f.heroDist, 3, 18);
  f.aimAt.set(f.pos.x + Math.sin(yaw) * d, c.hero.chest.y, f.pos.z + Math.cos(yaw) * d);
  pointAt(c, f);
}
/** Down the barrel, no leading, no mercy, no correction: the sweep is where it is. */
function shootStraight(c: Ctx, f: Foe): void {
  f.missSide = 0;
  shoot(c, f);
}

function takeOff(c: Ctx, f: Foe): void {
  const h = c.hero;
  f.leapFrom.copy(f.pos);
  // Where the Runner is now, not where they are going: moving is the answer.
  const ref = c.nav.nearest(h.pos.x, h.pos.y, h.pos.z, f.leapTo, 2.5, 1.5);
  if (!ref) { f.cool = 0.5; f.set('open'); return; }
  const d = Math.hypot(f.leapTo.x - f.pos.x, f.leapTo.z - f.pos.z);
  if (d > 1.6) f.leapTo.lerp(f.pos, 0.7 / d); // lands at their feet, not on their head
  f.yaw = f.faceYaw = Math.atan2(f.leapTo.x - f.pos.x, f.leapTo.z - f.pos.z);
  f.mover?.setEnabled(false);
  f.set('leap');
}

function touchDown(c: Ctx, f: Foe): void {
  f.pos.copy(f.leapTo);
  f.mover?.teleport(f.pos);
  f.mover?.setEnabled(true);
  f.v.set(0, 0, 0);
  f.ringAt.copy(f.pos);
  f.ringR = 0.3;
  f.ringHit = false;
  LAND.pos.copy(f.pos); LAND.speed = 11; LAND.who = f.id;
  c.bus.emit('land', LAND);
  BOOM.pos.copy(f.pos); BOOM.pos.y += 0.1;
  BOOM.radius = B.slamRadius; // the game hurts a Runner inside this, as it does for every explosion
  c.boom(BOOM.pos, B.slamRadius + 0.8, 35, 7, 3.5, f);
  c.physics.blast(BOOM.pos, B.slamRadius + 1.2, 7, 3.5);
  c.bus.emit('explosion', BOOM);
  f.ringHit = c.hero.chest.distanceTo(BOOM.pos) < B.slamRadius; // one or the other, not both
  f.set('slam');
}

/** The ring runs out along the floor. Be in the air when it gets to you. */
function ring(c: Ctx, f: Foe): void {
  if (f.ringR < 0) return;
  const h = c.hero, step = B.ringSpeed * c.dt, dx = h.pos.x - f.ringAt.x, dz = h.pos.z - f.ringAt.z, d = Math.hypot(dx, dz);
  f.ringR += step;
  if (!f.ringHit && h.alive && d > f.ringR - step - 0.3 && d < f.ringR + 0.2 && Math.abs(h.pos.y - f.ringAt.y) < B.ringHeight) {
    f.ringHit = true;
    if (!h.diving) strike(c, f, dx / (d || 1), 0.5, dz / (d || 1), B.ringDamage);
  }
  if (f.ringR > B.ringRadius) f.ringR = -1;
}

const throwIt: HitOptions = { push: 0, lift: 0, spin: 0, stack: 0 };
const NO_PUSH: HitOptions = { push: 0, lift: 0, spin: 0, stack: 0 };
const away = new Vector3();

export function hurtBoss(c: Ctx, f: Foe, hit: ActorHit, dir: Vector3, amount: number, o: HitOptions, cause: Cause): boolean {
  if (f.act === 'spawn') amount *= 0.25;
  const pack = hit.bone === PACK_BONE && hit.zone === 'head';
  if (hit.zone === 'head' && !pack) amount *= B.closedPack; // the visor
  f.flash = pack ? 1 : 0.55;
  f.hp -= amount;
  f.anim?.flinch(hit.bone, dir, pack ? 0.9 : 0.35);
  // He is the size of a van: hits push the frame about only when time is slow, and then you can see it.
  const slow = c.burn > 0.5;
  f.stagger += amount * (slow ? B.burnStagger : 1) * (pack ? 1.4 : 1);
  if (slow) { f.kickX += dir.x * 0.35; f.kickZ += dir.z * 0.35; }
  if (f.hp <= 0) { finale(c, f, hit, dir, o, cause); return true; }
  const next = f.phase + 1, gate = B.phases[f.phase];
  if (gate !== undefined && f.phase < 3 && f.hp / f.maxHp < gate) { enter(c, f, next); reel(c, f, dir, 1.35); } else if (f.stagger >= f.staggerNeed && f.staggerT <= 0 && f.act !== 'stagger') { f.staggerNeed *= 1.15; reel(c, f, dir, slow ? 1.25 : 1); }
  return false;
}

/** Knocked off his stride: whatever was coming is cancelled, and the pack is open while he sorts himself out. */
function reel(c: Ctx, f: Foe, dir: Vector3, scale: number): void {
  if (f.act === 'leap') { // shot out of the air
    f.leapTo.copy(f.pos);
    if (c.nav.nearest(f.pos.x, f.leapFrom.y, f.pos.z, T.a, 3, 3)) f.leapTo.copy(T.a);
    f.pos.copy(f.leapTo);
    f.mover?.teleport(f.pos);
    f.mover?.setEnabled(true);
    scale *= 1.5;
    c.physics.blast(f.pos, 2, 3, 2);
  }
  halt(f);
  f.stagger = 0;
  f.shotsLeft = 0;
  f.sweepsLeft = 0;
  f.swung = false;
  f.kickX += dir.x * 3.4; f.kickZ += dir.z * 3.4;
  f.reactFor = f.cfg.staggerTime * scale;
  f.faceYaw = f.yaw;
  f.anim?.play('stagger', { speed: 0.6 / scale });
  f.set('stagger');
}

/** The biggest throw of the game: the pack goes, and the frame leaves with it. */
function finale(c: Ctx, f: Foe, hit: ActorHit, dir: Vector3, o: HitOptions, cause: Cause): void {
  const F = B.finale, slow = c.burn > 0.5;
  away.set(dir.x, 0, dir.z);
  if (away.lengthSq() < 1e-4) away.set(Math.sin(f.heroYaw), 0, Math.cos(f.heroYaw)).negate();
  away.normalize();
  // In Slowburn he lifts off slowly and everything is banked for the moment time comes back.
  throwIt.push = Math.max(o.push, slow ? F.push * 0.22 : F.push);
  throwIt.lift = Math.max(o.lift, slow ? F.lift * 0.45 : F.lift);
  throwIt.spin = F.spin;
  throwIt.stack = slow ? Math.max(o.stack, F.push) : 0;
  f.exposed = 0;
  f.ringR = -1;
  f.mover?.setEnabled(true);
  BOOM.pos.copy(f.chest).addScaledVector(T.a.set(Math.sin(f.yaw), 0, Math.cos(f.yaw)), -0.4);
  BOOM.radius = 2.4;
  // Nobody is flying the drones any more.
  for (const d of c.foes) if (d.present && d.alive && d.type === 'drone') hurtDrone(c, d, UP, 1e4, NO_PUSH, 'explosion');
  c.bodies.kill(c, f, hit.bone, hit.point, away, throwIt, cause);
  c.boom(BOOM.pos, 6, 200, 9, 5, f);
  c.physics.blast(T.b.copy(BOOM.pos).addScaledVector(UP, -0.5), 5, 5, 3);
  c.bus.emit('explosion', BOOM);
}
