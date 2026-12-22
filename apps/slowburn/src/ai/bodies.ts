/** Falling down, staying down, getting up again and being cleared away; and what happens to the gun. */
import { Vector3, type Quaternion } from 'three';
import { Mask, type HitOptions, type PropBody, type WeaponId } from '../core/contracts';
import { clamp, damp } from '../core/math';
import { CFG, DIR } from './config';
import { T, UP, type Ctx, type Foe } from './foe';
import { headCentre } from './hit';
import { halt } from './steer';

export type Cause = WeaponId | 'physics' | 'explosion';

const opts: HitOptions = { push: 0, lift: 0, spin: 0, stack: 0 };
const vel = new Vector3();
const wind = new Vector3();

export class Bodies {
  count = 0;
  /** Set once a level's prop table turns out to know (or not) about loose weapons. */
  private gunProps: boolean | null = null;
  private readonly down = { id: 0, type: 'gunner' as Foe['type'], faction: 'kurogane' as Foe['faction'], pos: new Vector3(), weapon: 'physics' as Cause, airborne: false, left: 0 };

  load(c: Ctx): void {
    this.gunProps = null;
    const w = c.level?.weather.wind ?? [0, 0];
    wind.set(w[0], 0, w[1]);
  }

  /** The end of someone: into the ragdoll with everything the last hit carried, and everything banked before it. */
  kill(c: Ctx, f: Foe, bone: number, point: Vector3, dir: Vector3, o: HitOptions, cause: Cause): void {
    const flying = !!f.ragdoll && f.ragdoll.airborne;
    f.alive = false;
    f.hp = 0;
    f.deadT = 0;
    f.dying = 1;
    f.threat = 0;
    f.aware = true;
    c.squad.release(f);
    c.covers.release(f);
    opts.push = o.push * f.cfg.launch;
    opts.lift = o.lift * f.cfg.launch;
    opts.spin = o.spin;
    opts.stack = o.stack > 0 ? o.stack * f.cfg.launch + f.banked * CFG.bank.share : 0;
    this.rag(c, f, dir, opts, bone, point, f.cfg.tone);
    if (f.bankHits && f.ragdoll) f.ragdoll.hits += f.bankHits;
    f.banked = f.bankHits = 0;
    c.physics.removeMover(f.id);
    f.mover = null;
    this.dropGun(c, f, dir, o.push);
    c.squad.shock(c, f.pos, dir.x, dir.z, o.push + o.stack, f.id, 0.7);
    this.announce(c, f, cause, flying);
  }

  /** Tells the world, then the director (who may call the fight won). */
  announce(c: Ctx, f: Foe, cause: Cause, airborne: boolean): void {
    const e = this.down;
    e.id = f.id; e.type = f.type; e.faction = f.faction; e.weapon = cause; e.airborne = airborne;
    e.pos.copy(f.chest);
    e.left = c.director.left(c);
    c.bus.emit('enemyDown', e);
    c.director.onDown(c, f);
  }

  /** Off their feet but not out: they get up again. */
  knock(c: Ctx, f: Foe, dir: Vector3, push: number, lift: number, spin: number, bone = 3, point: Vector3 = f.chest): void {
    c.squad.release(f);
    c.covers.release(f);
    halt(f);
    f.shotsLeft = 0;
    f.threat = 0;
    f.impact = 0;
    f.role = f.role === 'hunt' ? 'hunt' : 'none';
    opts.push = push; opts.lift = lift; opts.spin = spin; opts.stack = 0;
    if (!f.ragdoll) { f.downY = f.pos.y; f.knocked = 0; }
    this.rag(c, f, dir, opts, bone, point, 0.55);
    f.downT = 0;
    f.set('down');
  }

  private rag(c: Ctx, f: Foe, dir: Vector3, o: HitOptions, bone: number, point: Vector3, tone: number): void {
    if (!f.ragdoll) {
      vel.set(f.v.x + f.kickX, f.airT > 0 ? f.v.y : 0, f.v.z + f.kickZ);
      f.mover?.setEnabled(false);
      f.ragdoll = c.physics.spawnRagdoll(f.id, f.pose, vel, { mass: f.cfg.mass, tone, heavy: f.type === 'heavy' || f.type === 'boss' });
    }
    f.ragdoll.tone = tone;
    if (o.push || o.lift || o.stack) f.ragdoll.hit(bone, point, dir, o);
    f.v.set(0, 0, 0);
    f.kickX = f.kickZ = 0;
  }

  /** Copies the falling body into what is drawn, coat and all. */
  private show(c: Ctx, f: Foe): void {
    const r = f.ragdoll!;
    const a = f.anim;
    // The falling body may bring its own room for the coat bones or not: either way the coat has to follow.
    if (a && a.pose.p.length > r.pose.p.length) {
      a.pose.p.set(r.pose.p);
      a.pose.q.set(r.pose.q);
      a.updateExtras(a.pose, c.dt, wind);
      f.pose = a.pose;
    } else {
      f.pose = r.pose;
      a?.updateExtras(r.pose, c.dt, wind);
    }
    f.pos.set(r.pelvis.x, r.pelvis.y - 0.12, r.pelvis.z);
    f.chest.set(f.pose.p[9]!, f.pose.p[10]!, f.pose.p[11]!);
    headCentre(f.pose, f.head);
  }

  /** Living, but on the floor (or on the way there). */
  updateDown(c: Ctx, f: Foe): void {
    const r = f.ragdoll!, D = CFG.down;
    f.downT += c.dt;
    this.show(c, f);
    // Over the rail and all the way down: the floor has the last word.
    if (this.lost(c, r.pelvis) || (f.downY - r.pelvis.y > D.drop && r.airTime === 0)) { this.kill(c, f, 0, r.pelvis, UP, NONE, 'physics'); return; }
    const still = r.restTime > D.rest || (f.downT > D.forceAfter && r.velocity.lengthSq() < 1.4);
    if (f.downT > D.minTime && still && !r.airborne) {
      // Nowhere to stand (on a shop counter, behind the bar): that will do for tonight.
      const ref = c.nav.nearest(r.pelvis.x, r.pelvis.y, r.pelvis.z, T.a, D.navSlack, 1.1);
      if (ref) this.rise(c, f, T.a); else this.kill(c, f, 0, r.pelvis, UP, NONE, 'physics');
    } else if (f.downT > D.giveUpAfter) this.kill(c, f, 0, r.pelvis, UP, NONE, 'physics');
  }

  private rise(c: Ctx, f: Foe, at: Vector3): void {
    const r = f.ragdoll!, { p, q } = r.pose;
    // Which way is the chest facing? Rotate +Z by the upper spine.
    const x = q[12]!, y = q[13]!, w = q[15]!, z = q[14]!, upness = 2 * (y * z - w * x);
    const faceUp = upness > 0;
    let hx = p[15]! - p[0]!, hz = p[17]! - p[2]!;
    if (faceUp) { hx = -hx; hz = -hz; } // on the back you sit up facing your feet
    f.yaw = f.aimYaw = Math.atan2(hx, hz);
    f.pos.copy(at);
    f.anim?.fromRagdoll(r.pose, faceUp);
    r.remove();
    f.ragdoll = null;
    if (f.anim) f.pose = f.anim.pose;
    f.mover?.teleport(at);
    f.mover?.setEnabled(true);
    f.crouch = 1;
    f.aim = 0;
    f.cool = Math.max(f.cool, 0.8);
    f.set('getup');
  }

  /** Someone on the floor who is not getting up. */
  updateDead(c: Ctx, f: Foe): void {
    const B = DIR.bodies, { dt } = c;
    f.deadT += dt;
    // The light on the coat stutters and goes out.
    f.glow = f.deadT > 0.7 ? damp(f.glow, 0, 9, dt) : f.glow * (Math.sin(f.deadT * 61) > 0.2 ? 1 : 0.35);
    if (f.ragdoll) {
      // The physics keeps a fixed number of bodies and takes the oldest back when it runs out.
      if (f.ragdoll.id !== f.id) { f.ragdoll = null; this.remove(c, f); return; }
      this.show(c, f);
      if (this.lost(c, f.ragdoll.pelvis)) { this.remove(c, f); return; }
      if (f.ragdoll.restTime > 0.5) f.ragdoll.tone = damp(f.ragdoll.tone, 0, 3, dt);
    }
    this.moveGun(c, f);
    if (!f.fades) {
      const old = f.deadT > B.keep, over = !c.director.fighting;
      if ((old && (over || c.director.endless)) || (over && f.deadT > B.minAge && this.offScreen(c, f))) { f.fades = true; f.dying = B.dissolve; }
    } else {
      f.dissolve = Math.min(1, f.dissolve + dt / f.dying);
      if (f.dissolve >= 1) this.remove(c, f);
    }
  }

  /** Never more than a dozen on the floor: the oldest makes room. */
  enforce(c: Ctx): void {
    let n = 0, down = 0, oldest: Foe | null = null;
    for (const f of c.foes) {
      if (!f.present) continue;
      if (f.alive) { if (f.ragdoll) down++; continue; }
      n++;
      if (f.fades && f.dying <= DIR.bodies.rush) continue;
      if (!oldest || f.deadT + (this.offScreen(c, f) ? 6 : 0) > oldest.deadT + (this.offScreen(c, oldest) ? 6 : 0)) oldest = f;
    }
    this.count = n;
    const room = Math.min(DIR.maxBodies, DIR.maxBodies + 2 - down);
    if (n < room || !oldest) return;
    // One place is always kept free, so nobody pops out of sight the moment the next one falls.
    oldest.fades = true;
    oldest.dying = DIR.bodies.rush;
    if (n > room) this.remove(c, oldest);
  }

  remove(c: Ctx, f: Foe): void {
    f.ragdoll?.remove();
    f.ragdoll = null;
    if (f.mover) { c.physics.removeMover(f.id); f.mover = null; }
    // The gun goes with its owner. Not in the contract, but the physics can take a prop out when asked nicely.
    const g = f.gunProp as (PropBody & { destroy?(): void }) | null;
    if (g?.alive) g.destroy?.();
    f.gunProp = null;
    f.present = f.alive = false;
    f.pose = f.ownPose;
    c.covers.release(f);
    c.squad.release(f);
  }

  private lost(c: Ctx, p: Vector3): boolean {
    return !(p.y > (c.level?.bounds.min[1] ?? 0) - DIR.bodies.voidDepth); // also catches NaN
  }
  private offScreen(c: Ctx, f: Foe): boolean {
    const { pos, yaw } = c.hero, fx = Math.sin(yaw), fz = Math.cos(yaw), dx = f.pos.x - pos.x + fx * 3.4, dz = f.pos.z - pos.z + fz * 3.4;
    return dx * fx + dz * fz < Math.cos(DIR.bodies.offscreenAngle) * Math.hypot(dx, dz) - 0.5;
  }

  /* ---------------------------------------------------------------- the gun */
  private dropGun(c: Ctx, f: Foe, dir: Vector3, push: number): void {
    if (!f.weapon || !f.gunHeld) return;
    f.gunHeld = false;
    f.gunRest = false;
    f.gunVel.set(dir.x * push * 0.4 + c.rng.range(-1, 1), 2 + c.rng.next() * 1.6, dir.z * push * 0.4 + c.rng.range(-1, 1));
    f.gunSpin.set(c.rng.range(-9, 9), c.rng.range(-7, 7), c.rng.range(-9, 9));
    f.gunProp = null;
    if (this.gunProps === false) return;
    try {
      f.gunProp = c.physics.spawnProp(f.weapon, f.weaponPos, f.weaponQuat, f.gunVel) ?? null;
    } catch {
      f.gunProp = null;
    }
    this.gunProps = f.gunProp !== null;
  }

  /** A loose weapon is one more prop when the physics knows the type; otherwise a tumbling stick of our own. */
  private moveGun(c: Ctx, f: Foe): void {
    if (f.gunHeld || !f.weapon) return;
    if (f.gunProp) {
      if (f.gunProp.alive) { f.weaponPos.copy(f.gunProp.pos); f.weaponQuat.copy(f.gunProp.quat); }
      return;
    }
    if (f.gunRest) return;
    const { dt } = c, v = f.gunVel;
    v.y -= 9.81 * dt;
    const sp = v.length(), dir = T.a.copy(v).multiplyScalar(1 / Math.max(sp, 1e-6));
    if (sp > 1e-3 && c.physics.raycast(f.weaponPos, dir, sp * dt + 0.06, Mask.Static, T.hit)) {
      const n = T.hit.normal, into = v.dot(n);
      f.weaponPos.copy(T.hit.point).addScaledVector(n, 0.05);
      if (into < 0) v.addScaledVector(n, -into * 1.32);
      v.multiplyScalar(0.62);
      f.gunSpin.multiplyScalar(0.5);
      if (n.y > 0.7 && v.lengthSq() < 0.5) { f.gunRest = true; lieFlat(f.weaponQuat); }
    } else f.weaponPos.addScaledVector(v, dt);
    const a = f.gunSpin.length();
    if (a > 0.01 && !f.gunRest) f.weaponQuat.premultiply(T.q.setFromAxisAngle(T.b.copy(f.gunSpin).multiplyScalar(1 / a), Math.min(1, a * dt))).normalize();
    if (f.weaponPos.y < (c.level?.bounds.min[1] ?? 0) - 6) f.gunRest = true;
  }
}
const NONE: HitOptions = { push: 0, lift: 0, spin: 0, stack: 0 };

/** Settles a gun on its side, keeping the way it points. */
function lieFlat(q: Quaternion): void {
  const b = T.b.set(0, 0, 1).applyQuaternion(q), yaw = Math.atan2(b.x, b.z);
  q.setFromAxisAngle(UP, yaw).multiply(T.q.setFromAxisAngle(T.c.set(0, 0, 1), Math.PI / 2));
}

/** A body in flight met a standing person. Returns true when they went over. */
export function bowl(c: Ctx, f: Foe, v: Vector3): boolean {
  const B = CFG.bowl, sp = v.length();
  if (!f.up || f.bowlT > 0 || sp < B.minSpeed || f.type === 'drone' || f.type === 'boss') return false;
  f.bowlT = B.cooldown;
  const big = f.type === 'heavy';
  const dir = T.e.copy(v).multiplyScalar(1 / sp);
  f.flash = 1;
  const dmg = Math.max(0, sp - B.damageFrom) * B.damagePerSpeed * (big ? 0.4 : 1);
  if (f.armour > 0) f.armour = Math.max(0, f.armour - dmg); else f.hp -= dmg;
  opts2.push = sp * B.share * (big ? 0.5 : 1);
  opts2.lift = B.lift + sp * 0.08;
  opts2.spin = 4 + sp * 0.3;
  if (f.hp <= 0) { c.bodies.kill(c, f, 1, f.chest, dir, opts2, 'physics'); return true; }
  if (big && sp < 9) { stagger(c, f, dir, 1.2); return false; }
  c.bodies.knock(c, f, dir, opts2.push, opts2.lift, opts2.spin, 1);
  return true;
}
const opts2: HitOptions = { push: 0, lift: 0, spin: 0, stack: 0 };

/** Rocked back: whatever they were about to do is off. */
export function stagger(c: Ctx, f: Foe, dir: Vector3, scale = 1): void {
  c.squad.release(f);
  f.shotsLeft = 0;
  f.threat = 0;
  f.hurt = 0;
  halt(f);
  f.kickX += dir.x * 2.2 * scale;
  f.kickZ += dir.z * 2.2 * scale;
  f.reactFor = f.cfg.staggerTime * clamp(scale, 0.7, 2);
  f.anim?.play('stagger', { speed: 1 / clamp(scale, 0.7, 2) });
  f.set('stagger');
}

/** Enough was banked in Slowburn to lift somebody who is still standing: over they go. */
export function releaseBank(c: Ctx, f: Foe): void {
  const B = CFG.bank;
  if (f.up && f.banked >= B.throwLiving && f.type !== 'drone' && f.type !== 'boss') {
    const dir = T.e.copy(f.bankDir);
    if (dir.lengthSq() > 1e-6) {
      dir.normalize();
      const p = Math.min(12, f.banked * B.livingShare) * (f.type === 'heavy' ? 0.55 : 1);
      c.bodies.knock(c, f, dir, p, p * B.lift + 1.2, 3 + p * 0.4);
    }
  }
  f.banked = f.bankHits = 0;
  f.bankDir.set(0, 0, 0);
}
