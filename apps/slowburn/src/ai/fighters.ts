/** People with guns and people with fists: what they want (ten times a second) and what they do (every frame). */
import { Vector3 } from 'three';
import { angleDelta, clamp, clamp01, damp, dampAngle } from '../core/math';
import { CFG, atDifficulty } from './config';
import { sight } from './cover';
import { range, T, type Ctx, type Foe } from './foe';
import { laser, pointAt, shoot, strike, track } from './gun';
import { goTo, halt, left } from './steer';

const pace = (c: Ctx): number => atDifficulty(CFG.difficulty.pace, c.difficulty);
const toHero = new Vector3();

/** What everyone works out before deciding anything. */
export function look(c: Ctx, f: Foe, dt: number): void {
  const h = c.hero, dx = h.pos.x - f.pos.x, dz = h.pos.z - f.pos.z;
  f.heroDist = Math.hypot(dx, dz);
  f.heroYaw = Math.atan2(dx, dz);
  f.inView = c.squad.inView(c, f.pos.x, f.pos.z);
  f.sees = h.alive && sight(c, f.head.x, Math.max(f.head.y, f.pos.y + 1), f.head.z);
  f.unseenT = f.sees ? 0 : f.unseenT + dt;
  if (f.wants) f.wantT += dt;
}

export function think(c: Ctx, f: Foe, dt: number): void {
  look(c, f, dt);
  if (!c.hero.alive) { if (f.act !== 'idle' && f.act !== 'spawn' && f.act !== 'getup') standDown(c, f); return; }
  if (f.act === 'idle') place(c, f);
  if (f.act === 'spawn') {
    if (f.actT >= f.notice) {
      f.aware = true;
      f.anim?.play('none');
      c.squad.call(c, f);
      // One or two let fly from where they stand while the rest run for cover: that is how a fight breaks out.
      if (f.type === 'gunner' && c.squad.openers > 0 && f.sees && f.heroDist < f.cfg.range[2]) { c.squad.openers--; f.cool = 0; f.wantT = 3; sidestep(c, f); f.set('open'); } else place(c, f);
    } else if (f.notice === Infinity) loiter(c, f, dt);
    return;
  }
  if (f.act === 'react' || f.act === 'stagger' || f.act === 'getup') return;
  if (f.pushDelay >= 0 && !f.token && (f.act === 'hide' || f.act === 'open' || f.act === 'move' || f.act === 'stalk')) {
    f.pushDelay -= dt;
    if (f.pushDelay < 0) { if (f.role === 'none') f.role = 'push'; f.wants = false; place(c, f); return; }
  }
  if (f.type === 'rusher') thinkRusher(c, f);
  else thinkShooter(c, f, dt);
}

/** Anybody waiting for a fight to start: stand in front of one for long enough and it has. */
export function spot(c: Ctx, f: Foe, dt: number): void {
  const front = Math.abs(angleDelta(f.yaw, f.heroYaw)) < 0.9, S = CFG.senses;
  f.exposedT = f.sees && f.heroDist < (front ? S.spot[0] : S.spot[1]) ? f.exposedT + dt : 0;
  if (f.exposedT > S.spotTime) c.director.alarm(c);
}
/** Before the fight: chat, dance, look about. Walk up to one of them and the evening is over. */
function loiter(c: Ctx, f: Foe, dt: number): void {
  spot(c, f, dt);
  if (f.anim && f.anim.action === 'none' && c.rng.next() < dt * 0.35) {
    if (f.faction === 'choir' && f.type !== 'heavy' && c.rng.next() < 0.6) f.anim.play('dance');
    else if (c.foes.some((o) => o !== f && o.up && o.act === 'spawn' && o.pos.distanceTo(f.pos) < 3.5)) f.anim.play('talk');
  } else if (f.anim && f.anim.action === 'talk' && c.rng.next() < dt * 0.25) f.anim.play('none');
}
function standDown(c: Ctx, f: Foe): void {
  c.squad.release(f);
  f.shotsLeft = 0;
  halt(f);
  f.set('idle');
  if (f.faction === 'choir' && f.type !== 'heavy') f.anim?.play('dance'); else if (c.rng.next() < 0.5) f.anim?.play('talk');
}

/* ------------------------------------------------------------------ shooters */

/** Choose where to fight from next, and set off. */
export function place(c: Ctx, f: Foe): void {
  c.covers.release(f);
  const [near, best, far] = f.cfg.range;
  if (f.type === 'rusher') { f.set('stalk'); return; }
  let want = best;
  if (f.type === 'shotgunner') want = clamp(f.heroDist - 3.6, near + 0.8, best); // each bound closer than the last
  if (f.role === 'push') want = clamp(f.heroDist - 4, near + 0.5, best);
  if (f.role === 'hunt') want = clamp(f.heroDist - 3, near, best * 0.65);
  f.spotBursts = 0;
  f.exposedT = 0;
  // Fresh out of the blocks or on the charge, a shop window is just another door.
  f.brave = f.cfg.run >= 4.25 && (f.role === 'push' || (f.act === 'spawn' && c.rng.next() < 0.7));
  const i = f.type === 'heavy' ? -1 : c.covers.choose(c, f, want);
  if (i >= 0) {
    c.covers.take(f, i);
    const s = c.covers.of(f)!;
    goTo(f, s.x, s.y, s.z, f.cfg.run, 0.1);
    f.moveLimit = 2.5 + (Math.hypot(s.x - f.pos.x, s.z - f.pos.z) + Math.abs(s.y - f.pos.y) * 3) / f.cfg.run * 1.9;
    f.set('move');
    return;
  }
  const tooFar = f.heroDist > far;
  if (c.covers.open(c, f, want, f.type === 'heavy' ? 0.8 : 1.6, f.type === 'sniper' || tooFar || !f.sees ? 26 : 6.5, f.type === 'sniper' ? 1 : 0)) {
    const go = f.type === 'sniper' || tooFar || !f.sees || f.role === 'push' || f.role === 'flank';
    goTo(f, T.e.x, T.e.y, T.e.z, go ? f.cfg.run : f.cfg.combat, 0.25);
  } else if (f.type === 'sniper' && Math.abs(c.hero.pos.y - f.pos.y) > 1.8 && c.covers.back(c, f)) goTo(f, T.e.x, T.e.y, T.e.z, f.cfg.run, 0.25);
  else goTo(f, c.hero.pos.x, c.hero.pos.y, c.hero.pos.z, f.cfg.run * 0.8, near + 1);
  f.moveLimit = f.type === 'sniper' ? 9 : 4.5;
  f.set('open');
}

/** In the open you keep moving: a couple of steps to one side, then the other. */
function sidestep(c: Ctx, f: Foe): void {
  const s = f.missSide, hx = Math.sin(f.heroYaw), hz = Math.cos(f.heroYaw), [near, best] = f.cfg.range;
  const back = f.heroDist < near ? -0.9 : f.heroDist > best * 1.2 ? 0.6 : 0;
  for (const k of [s, -s]) {
    const l = c.rng.range(1.4, 2.6);
    if (!c.nav.slide(f.pos, (hz * k + hx * back) * l, (-hx * k + hz * back) * l, T.e)) continue;
    if (Math.hypot(T.e.x - f.pos.x, T.e.z - f.pos.z) < 0.7) continue;
    if (k !== s) f.missSide = -s;
    goTo(f, T.e.x, T.e.y, T.e.z, f.cfg.combat, 0.2);
    return;
  }
  f.missSide = -s;
  halt(f);
}

const ready = (c: Ctx, f: Foe): boolean => f.cool <= 0 && f.heroDist < f.cfg.range[2] * 1.2 && c.hero.alive;

function thinkShooter(c: Ctx, f: Foe, dt: number): void {
  const g = f.cfg, s = c.covers.of(f), { rng } = c;
  switch (f.act) {
    case 'move':
    case 'dash': {
      if (f.blocked || (f.act === 'move' && f.actT > f.moveLimit) || !s) { f.blocked = false; c.squad.release(f); place(c, f); break; }
      // The Runner went round: this cover is no longer any good.
      if (!c.covers.shields(c, s)) { f.exposedT += dt; if (f.exposedT > 0.3) { c.squad.release(f); place(c, f); break; } }
      if (f.act === 'move' && g.hip) { // a burst on the way over, if there is a gap in the shooting
        f.wants = ready(c, f) && f.sees && left(f) > 2;
        if (f.token === 1) { f.shotN = f.shotsLeft = 0; f.speed = g.hip.speed; startAim(c, f, 'dash'); break; }
      } else if (f.act === 'dash' && ((f.shotN > 0 && f.shotsLeft <= 0) || f.unseenT > 0.3)) {
        c.squad.release(f);
        f.cool = range(rng, g.rest) * f.fac.rest * pace(c);
        f.speed = g.run;
        f.moveLimit = 2 + left(f) / g.run * 1.9;
        f.set('move');
      }
      if (f.arrived) {
        c.squad.release(f);
        halt(f);
        f.hideFor = range(rng, g.hide) * f.fac.hide * pace(c) * (f.role === 'hunt' ? 0.5 : 1);
        f.exposedT = 0;
        if (f.role === 'push') f.role = 'none';
        f.set('hide');
      }
      break;
    }
    case 'hide': {
      if (!s) { place(c, f); break; }
      if (f.type !== 'sniper' && (f.heroDist < 3 || !c.covers.shields(c, s))) {
        f.exposedT += dt;
        if (f.exposedT > 0.22) { // flanked: say so, and get out
          c.squad.call(c, f);
          f.cool = Math.min(f.cool, 0.2);
          place(c, f);
          break;
        }
      } else f.exposedT = 0;
      if (f.actT > f.hideFor + Math.min(1.6, f.suppress)) {
        f.wants = ready(c, f);
        if (f.token === 1) {
          const k = c.covers.bestPeek(c, f);
          if (k >= 0) { f.peek = k; f.blind = false; f.set('peek'); } else if (c.squad.unseen < 3 && rng.next() < 0.4 && f.type === 'gunner') { f.peek = 0; f.blind = true; f.set('peek'); } else { c.squad.release(f); place(c, f); }
        } else if (f.actT > f.hideFor + 3.4 && f.pushDelay < 0) place(c, f);
      }
      break;
    }
    case 'peek': {
      if (!s) { c.squad.release(f); place(c, f); break; }
      const p = s.peeks[f.peek] ?? s.peeks[0]!;
      goTo(f, p.x, p.y, p.z, g.combat, 0.1);
      const out = Math.hypot(p.x - f.pos.x, p.z - f.pos.z) < 0.2 && f.crouch < 0.35;
      if (out || f.actT > 1.4) { halt(f); startAim(c, f); }
      break;
    }
    case 'open': {
      f.wants = ready(c, f) && f.sees;
      if (f.role === 'push' && f.arrived) f.role = 'none';
      if (f.token === 1) { f.blind = false; if (f.type === 'heavy' || f.type === 'sniper') halt(f); startAim(c, f); break; }
      if (f.type === 'sniper' && f.arrived) { // a perch: stay on it, low, until it is time
        if (f.actT > 9 || f.heroDist < 5) place(c, f);
        break;
      }
      if (f.arrived || f.blocked || !f.hasGoal || f.actT > f.moveLimit) {
        f.blocked = false;
        if (f.type === 'heavy') {
          if (f.heroDist > g.range[1] * 1.15 || !f.sees) place(c, f); else if (f.actT > 1.2) place(c, f); else halt(f);
        } else if (rng.next() < 0.6 || !f.sees) place(c, f);
        else { sidestep(c, f); f.actT = 0; }
      }
      break;
    }
    case 'aim': {
      if (f.cover < 0) keepMoving(c, f);
      const need = g.windup * f.fac.windup * pace(c);
      if (f.type === 'sniper' ? !f.sees && f.unseenT > 0.5 && f.actT < need * 0.8 : !f.sees && !f.blind && f.unseenT > 0.35) {
        if (f.type === 'gunner' && rng.next() < 0.35) f.blind = true; else { giveUp(c, f); break; }
      }
      if (f.actT >= need && (f.type === 'sniper' || Math.abs(angleDelta(f.aimYaw, f.heroYaw)) < 0.5)) {
        openFire(c, f, g.shots);
        f.set('fire');
      }
      break;
    }
    case 'fire':
    case 'hold': {
      if (f.cover < 0) keepMoving(c, f);
      if (f.act === 'hold' && f.actT >= g.hold * (f.type === 'heavy' ? 1 : pace(c))) {
        const wasFlank = f.role === 'flank';
        c.squad.release(f);
        f.cool = range(rng, g.rest) * f.fac.rest * pace(c) * (f.role === 'hunt' ? 0.7 : 1);
        f.blind = false;
        if (wasFlank) f.role = 'none';
        if (++f.spotBursts >= g.burstsPerSpot || !s || !c.covers.shields(c, s)) place(c, f);
        else { goTo(f, s.x, s.y, s.z, g.combat, 0.1); f.hideFor = range(rng, g.hide) * f.fac.hide * pace(c); f.set('hide'); }
      }
      break;
    }
    default:
      place(c, f);
  }
}

function startAim(c: Ctx, f: Foe, act: 'aim' | 'dash' = 'aim'): void {
  f.aimAt.copy(c.hero.chest);
  // Come up looking a little to one side, then settle: the swing onto the target is the tell.
  const side = c.rng.sign() * 0.6;
  f.aimAt.x += Math.cos(f.heroYaw) * side;
  f.aimAt.z -= Math.sin(f.heroYaw) * side;
  f.set(act);
}
/** The burst begins: how many, and how they will be aimed. */
function openFire(c: Ctx, f: Foe, shots: readonly [number, number]): void {
  f.shotsLeft = f.shotOf = Math.round(range(c.rng, shots));
  f.shotN = 0;
  f.shotT = 0;
  f.missSide = missSide(c, f);
  c.squad.brief(c, f);
}
function giveUp(c: Ctx, f: Foe): void {
  c.squad.release(f);
  f.threat = 0;
  f.cool = c.rng.range(0.3, 0.8);
  const s = c.covers.of(f);
  if (s && f.spotBursts === 0 && c.rng.next() < 0.5) { f.spotBursts++; goTo(f, s.x, s.y, s.z, f.cfg.combat, 0.1); f.hideFor = 0.4; f.set('hide'); } else place(c, f);
}
function keepMoving(c: Ctx, f: Foe): void {
  if (f.type === 'heavy' || f.type === 'sniper') { halt(f); return; }
  if (!f.hasGoal || f.arrived || f.blocked) sidestep(c, f); else f.speed = Math.min(f.speed, f.cfg.combat);
}
/** Warning shots go past the shoulder on the side the Runner is coming from, so nobody runs into one. */
function missSide(c: Ctx, f: Foe): number {
  const across = c.heroVel.x * Math.cos(f.heroYaw) - c.heroVel.z * Math.sin(f.heroYaw);
  return Math.abs(across) > 0.6 ? -Math.sign(across) : c.rng.sign();
}

/* ------------------------------------------------------------------ rushers */
function thinkRusher(c: Ctx, f: Foe): void {
  const M = CFG.melee, { hero, rng } = c;
  switch (f.act) {
    case 'stalk': {
      f.wants = f.cool <= 0;
      if (f.token === 2) { c.squad.call(c, f); f.weave = 0; f.brave = true; f.shotN = rng.int(1000); f.set('rush'); break; }
      // Prowl at the edge of things, never standing still.
      if (!f.hasGoal || f.arrived || f.blocked || f.actT > 3.5) {
        f.actT = 0;
        if (c.covers.open(c, f, 7.5, 1.5, f.heroDist > 12 ? 20 : 6)) goTo(f, T.e.x, T.e.y, T.e.z, f.heroDist > 11 ? f.cfg.run * 0.8 : f.cfg.combat, 0.3);
        else goTo(f, hero.pos.x, hero.pos.y, hero.pos.z, f.cfg.run * 0.75, 5);
      }
      break;
    }
    case 'rush': {
      goTo(f, hero.pos.x, hero.pos.y, hero.pos.z, f.cfg.run, 0.7);
      const straight = f.heroDist < M.straightWithin || !f.sees;
      f.weave = straight ? 0 : Math.sin(((c.now + f.shotN) * Math.PI * 2) / M.zigPeriod) * M.zigzag;
      if (f.heroDist < M.lunge && f.sees && Math.abs(hero.pos.y - f.pos.y) < 1) {
        f.weave = 0;
        halt(f);
        f.swung = false;
        f.anim?.play('melee');
        f.set('swing');
      } else if (f.blocked || f.actT > 8 || (f.arrived && f.heroDist > M.lunge)) { f.cool = 1; backOff(c, f); }
      break;
    }
    case 'swing':
      if (f.actT > f.cfg.windup + f.cfg.hold) backOff(c, f);
      break;
    case 'back':
      if (f.arrived || f.blocked || f.actT > 1.3) f.set('stalk');
      break;
    default:
      f.set('stalk');
  }
}
function backOff(c: Ctx, f: Foe): void {
  c.squad.release(f);
  f.cool = Math.max(f.cool, range(c.rng, f.cfg.rest) * f.fac.rest * pace(c));
  f.weave = 0;
  f.brave = false;
  const l = range(c.rng, CFG.melee.backOff), a = f.heroYaw + Math.PI + c.rng.range(-0.8, 0.8);
  if (c.nav.slide(f.pos, Math.sin(a) * l, Math.cos(a) * l, T.e)) goTo(f, T.e.x, T.e.y, T.e.z, f.cfg.combat, 0.25);
  f.set('back');
}
const SWISH = { owner: 0 as number | 'hero', weapon: 'rusher' as const, pos: new Vector3(), dir: new Vector3() };

/* ------------------------------------------------------------------ every frame */
/** Posture, aim, trigger finger and timers. Sets where to look and how to stand; steer.ts does the walking. */
export function act(c: Ctx, f: Foe): void {
  const { dt, hero } = c, g = f.cfg;
  f.actT += dt;
  f.cool -= dt;
  let threat = 0;
  switch (f.act) {
    case 'spawn':
      f.face = 'yaw'; f.aimW = 0; f.crouchW = 0;
      break;
    case 'idle':
      f.face = 'hero'; f.aimW = 0; f.crouchW = 0;
      break;
    case 'move':
      f.face = 'move'; f.aimW = 0.12; f.crouchW = 0;
      break;
    case 'dash': {
      f.face = 'hero'; f.aimW = 1; f.crouchW = 0;
      const h = g.hip!, k = clamp01(f.actT / (h.windup * pace(c)));
      threat = 0.25 + 0.6 * k;
      if (k >= 1 && f.shotN === 0 && f.shotsLeft <= 0) openFire(c, f, h.shots);
      trigger(c, f);
      break;
    }
    case 'hide': {
      const s = c.covers.of(f);
      if (s && !f.hasGoal) { f.face = 'yaw'; f.faceYaw = Math.atan2(s.dx, s.dz); } else f.face = 'hero';
      f.aimW = 0.15;
      f.crouchW = s?.low || f.type === 'sniper' ? 1 : f.suppress > 0.8 ? 0.6 : 0;
      threat = f.wants ? 0.1 : 0;
      break;
    }
    case 'peek':
      f.face = 'hero'; f.aimW = 0.8; f.crouchW = 0;
      threat = 0.2;
      break;
    case 'open':
      // Run when there is ground to cover, otherwise face the music and walk sideways.
      f.face = f.speed > g.combat * 1.3 && f.hasGoal && !f.arrived ? 'move' : 'hero';
      f.aimW = f.face === 'hero' ? 0.75 : 0.15;
      f.crouchW = f.type === 'sniper' && f.arrived ? 0.7 : 0;
      threat = f.wants ? 0.15 : 0.05;
      break;
    case 'aim': {
      f.face = 'hero'; f.aimW = 1; f.crouchW = 0;
      const need = g.windup * f.fac.windup * pace(c), k = clamp01(f.actT / need);
      threat = 0.25 + 0.7 * k;
      if (f.type === 'sniper') {
        const hold = need - 0.34;
        if (f.actT < hold) track(c, f, 0.55 + 0.75 * k);
        pointAt(c, f);
        laser(c, f, k);
      }
      break;
    }
    case 'fire': {
      f.face = 'hero'; f.aimW = 1; f.crouchW = 0;
      threat = 1;
      trigger(c, f);
      if (f.shotsLeft <= 0) { if (f.type === 'sniper') laser(c, f, 0); f.set('hold'); }
      break;
    }
    case 'hold':
      f.face = 'hero'; f.aimW = f.actT < g.hold * 0.7 ? 1 : 0.6; f.crouchW = 0;
      threat = 0.3;
      break;
    case 'stalk':
    case 'back':
      f.face = 'hero'; f.aimW = 0; f.crouchW = 0;
      break;
    case 'rush':
      f.face = 'move'; f.aimW = 0; f.crouchW = 0;
      threat = clamp(1 - (f.heroDist - 1.5) / CFG.melee.telegraphWithin, 0.2, 0.85);
      break;
    case 'swing': {
      f.face = 'hero'; f.aimW = 0; f.crouchW = 0;
      threat = f.swung ? 0.2 : 1;
      const M = CFG.melee;
      toHero.set(hero.pos.x - f.pos.x, 0, hero.pos.z - f.pos.z);
      const d = toHero.length();
      toHero.multiplyScalar(1 / Math.max(d, 1e-4));
      // One long step into it.
      const step = f.actT < g.windup + 0.06 && d > 0.95 ? M.lungeSpeed : 0;
      f.wantX = toHero.x * step; f.wantZ = toHero.z * step;
      if (!f.swung && f.actT >= g.windup) {
        f.swung = true;
        SWISH.owner = f.id;
        SWISH.pos.copy(f.chest).addScaledVector(toHero, 0.4);
        SWISH.dir.copy(toHero);
        c.bus.emit('shot', SWISH);
        const facing = Math.abs(angleDelta(f.yaw, Math.atan2(toHero.x, toHero.z))) < M.cone;
        if (hero.alive && facing && d < M.reach * (hero.diving ? 0.7 : 1) && Math.abs(hero.pos.y - f.pos.y) < 1.1) strike(c, f, toHero.x, -0.1, toHero.z, g.damage);
      }
      break;
    }
    case 'react': {
      f.face = f.reactKind === 'dive' ? 'yaw' : 'hero';
      f.aimW = f.reactKind === 'flinch' ? 0.3 : 0;
      f.crouchW = f.reactKind === 'flinch' ? 0.35 : 1;
      f.wantX = f.wantZ = 0;
      if (f.reactKind === 'dive') {
        f.faceYaw = Math.atan2(f.reactX, f.reactZ);
        const v = f.actT < 0.42 ? 4.6 : 4.6 * clamp01((0.62 - f.actT) / 0.2);
        f.wantX = f.reactX * v; f.wantZ = f.reactZ * v;
      }
      if (f.actT >= f.reactFor) {
        if (f.anim && (f.anim.action === 'cower' || f.anim.action === 'roll')) f.anim.play('none');
        if (f.cover >= 0) { f.hideFor = 0.3; f.set('hide'); } else place(c, f);
      }
      break;
    }
    case 'stagger':
      f.face = 'hero'; f.aimW = 0; f.crouchW = 0;
      f.wantX = f.wantZ = 0;
      if (f.actT >= f.reactFor) { f.cool = Math.max(f.cool, 0.35); place(c, f); }
      break;
    case 'getup':
      f.face = 'yaw'; f.faceYaw = f.yaw; f.aimW = 0; f.crouchW = 0;
      f.wantX = f.wantZ = 0;
      if (f.actT >= Math.max(CFG.down.getup, f.anim?.action === 'getup' ? f.anim.actionLength : 0)) { f.anim?.play('none'); place(c, f); }
      break;
    default:
  }
  if (f.type !== 'sniper' || f.act !== 'aim') { if (f.aware) track(c, f); pointAt(c, f); }
  f.threat = damp(f.threat, threat, 14, dt);
  pose(c, f);
}

/** Lets off whatever of the burst is due this frame. */
function trigger(c: Ctx, f: Foe): void {
  if (f.shotsLeft <= 0) return;
  f.shotT -= c.dt;
  while (f.shotsLeft > 0 && f.shotT <= 0) {
    // A friend in the line: wait a moment, then give it up rather than hold the turn.
    if (!shoot(c, f)) { if (f.actT > 1.2) { f.shotsLeft = 0; f.shotN ||= 1; } else f.shotT = 0.06; return; }
    f.shotsLeft--;
    f.shotT += f.cfg.interval;
  }
}

/** Eases the body towards the posture asked for. */
export function pose(c: Ctx, f: Foe): void {
  const { dt } = c, g = f.cfg;
  let yaw = f.yaw;
  const sp = Math.hypot(f.v.x, f.v.z);
  if (f.face === 'move') { if (Math.hypot(f.wantX, f.wantZ) > 0.5) yaw = Math.atan2(f.wantX, f.wantZ); else if (sp > 0.5) yaw = Math.atan2(f.v.x, f.v.z); } else if (f.face === 'hero') yaw = f.aware ? f.aimYaw : f.yaw; else yaw = f.faceYaw;
  // Quick to start, never faster than a person can pivot.
  const next = dampAngle(f.yaw, yaw, 9, dt), max = g.turn * dt;
  f.yaw += clamp(angleDelta(f.yaw, next), -max, max);
  f.aim = damp(f.aim, f.aimW, f.aimW > f.aim ? 9 : 7, dt);
  f.crouch = damp(f.crouch, f.crouchW, 8.5, dt);
}
