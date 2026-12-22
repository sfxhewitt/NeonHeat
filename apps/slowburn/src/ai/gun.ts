/** Taking aim and pulling the trigger. Bullets are real and slow; the aim is honest about how bad it is. */
import { Vector3 } from 'three';
import { Mask, type EnemyType } from '../core/contracts';
import { clamp, clamp01, damp, dampAngle, lerp } from '../core/math';
import { atDifficulty, CFG } from './config';
import { T, UP, type Ctx, type Foe } from './foe';

const from = new Vector3();
const dir = new Vector3();
const goal = new Vector3();
const right = new Vector3();
const up = new Vector3();
/** Reused for every shot: the game copies what it needs. */
const FIRE = { owner: 0, type: 'gunner' as EnemyType, from, dir, speed: 0, damage: 0 };
const SHOT = { owner: 0 as number | 'hero', weapon: 'gunner' as EnemyType, pos: from, dir };
const AIM = { id: 0, from: new Vector3(), to: new Vector3(), charge: 0 };

const MUZZLE: Record<EnemyType, [number, number]> = { gunner: [0.03, 0.42], rusher: [0, 0.2], shotgunner: [0.04, 0.55], heavy: [0.05, 0.7], sniper: [0.05, 0.8], drone: [-0.12, 0.3], boss: [0.02, 0.75] };

export function muzzle(f: Foe, out: Vector3): Vector3 {
  const m = MUZZLE[f.type];
  if (f.anim) {
    f.anim.weaponSocket('r', out, T.q);
    out.addScaledVector(T.d.set(0, 1, 0).applyQuaternion(T.q), m[0]).addScaledVector(T.d.set(0, 0, 1).applyQuaternion(T.q), m[1]);
  } else out.copy(f.pos).addScaledVector(UP, m[0]).addScaledVector(T.d.set(0, 0, 1).applyQuaternion(f.tilt), m[1]);
  // A pose that is still blending in must not put the bullet somewhere silly.
  if (!(out.distanceToSquared(f.chest) < 4)) out.copy(f.chest);
  return out;
}

/** Keeps the aim on (or behind) the Runner. `rate` scales how quickly it follows. */
export function track(c: Ctx, f: Foe, rate = 1): void {
  const h = c.hero, r = f.cfg.track * rate;
  f.aimAt.x = damp(f.aimAt.x, h.chest.x, r, c.dt);
  f.aimAt.y = damp(f.aimAt.y, h.chest.y, r, c.dt);
  f.aimAt.z = damp(f.aimAt.z, h.chest.z, r, c.dt);
}
/** Turns the weapon towards aimAt. */
export function pointAt(c: Ctx, f: Foe): void {
  const dx = f.aimAt.x - f.pos.x, dz = f.aimAt.z - f.pos.z, d = Math.hypot(dx, dz);
  if (d < 0.05) return;
  const sh = f.type === 'drone' ? f.pos.y : f.pos.y + (1.42 - f.crouch * 0.45) * (f.cfg.height / 1.8);
  f.aimYaw = dampAngle(f.aimYaw, Math.atan2(dx, dz), 14, c.dt);
  f.aimPitch = damp(f.aimPitch, clamp(Math.atan2(f.aimAt.y - sh, d), -1.2, 1.2), 14, c.dt);
}

/** Metres the next shots may be off by, at the Runner. */
function error(c: Ctx, f: Foe, dist: number): number {
  const A = CFG.aim;
  let e = f.cfg.error * Math.pow(Math.max(1, dist) / 10, A.distancePower) * f.fac.error * atDifficulty(CFG.difficulty.error, c.difficulty);
  e *= 1 + A.perSpeed * Math.min(c.heroSpeed, A.maxLeadSpeed);
  if (c.hero.diving) e *= A.dive;
  if (f.blind) e *= A.blind;
  if (f.act === 'dash') e *= f.cfg.hip!.error;
  // Whoever has just been hit gets room to breathe, however badly they play.
  e *= 1 + A.pressure.error * clamp01((c.pressure - A.pressure.soft) / (A.pressure.hard - A.pressure.soft));
  if (c.heroHp < 0.35) e *= A.lowHp;
  if (f.suppress > 0.5) e *= 1 + Math.min(1, f.suppress) * 0.6;
  return e;
}

/** One trigger pull. False when a friend is standing in the way. */
export function shoot(c: Ctx, f: Foe): boolean {
  const g = f.cfg, A = CFG.aim;
  muzzle(f, from);
  goal.copy(f.aimAt);
  const dist = goal.distanceTo(from), t = dist / g.bullet;
  const lead = f.leadK * lerp(1, A.leadInBurn, c.burn), hs = Math.max(1e-6, c.heroSpeed), k = Math.min(1, A.maxLeadSpeed / hs) * lead * t;
  goal.x += c.heroVel.x * k;
  goal.z += c.heroVel.z * k;
  dir.copy(goal).sub(from).normalize();
  right.crossVectors(UP, dir).normalize();
  up.crossVectors(dir, right);
  const e = error(c, f, dist), through = f.shotOf > 1 ? f.shotN / (f.shotOf - 1) : 1;
  let sx: number, sy: number;
  if (f.warning) {
    // On purpose: past the shoulder, close enough to be heard.
    const miss = lerp(A.firstMiss[1], A.firstMiss[0], through) + c.rng.next() * 0.25;
    sx = f.missSide * miss;
    sy = c.rng.range(-0.1, 0.4);
  } else { // walks in: the first rounds of a burst go wide, the last ones do not
    const w = e * lerp(A.walkIn[0], A.walkIn[1], through);
    sx = (c.rng.next() + c.rng.next() - 1) * w * 1.35;
    sy = (c.rng.next() + c.rng.next() - 1) * w * 0.75;
    if (f.shotN === 0 && f.shotOf > 2) sx += f.missSide * w * 0.5;
  }
  goal.addScaledVector(right, sx).addScaledVector(up, sy);
  dir.copy(goal).sub(from).normalize();
  if (friendInWay(c, f, dir, dist)) return false;
  // Shoulder round a corner: if the muzzle itself is inside something, fire from the eyes instead.
  if (f.type !== 'drone' && c.physics.raycast(f.head, T.a.copy(from).sub(f.head).normalize(), from.distanceTo(f.head), Mask.Static, T.hit)) { from.copy(f.head); dir.copy(goal).sub(from).normalize(); }
  right.crossVectors(UP, dir).normalize();
  up.crossVectors(dir, right);
  goal.copy(dir);
  FIRE.owner = f.id; FIRE.type = f.type; FIRE.speed = g.bullet;
  FIRE.damage = g.damage * atDifficulty(CFG.difficulty.damage, c.difficulty);
  for (let p = 0; p < g.pellets; p++) {
    const a = c.rng.next() * Math.PI * 2, r = g.spread * Math.sqrt(c.rng.next());
    dir.copy(goal).addScaledVector(right, Math.cos(a) * r).addScaledVector(up, Math.sin(a) * r).normalize();
    c.deps.fire(FIRE);
  }
  dir.copy(goal);
  SHOT.owner = f.id; SHOT.weapon = f.type;
  c.bus.emit('shot', SHOT);
  f.anim?.recoil(f.type === 'gunner' ? 0.45 : f.type === 'boss' ? 0.25 : 1.1, 'r');
  f.shotN++;
  return true;
}

function friendInWay(c: Ctx, f: Foe, d: Vector3, dist: number): boolean {
  for (const o of c.foes) {
    if (o === f || !o.up) continue;
    const x = o.chest.x - from.x, y = o.chest.y - from.y, z = o.chest.z - from.z, t = x * d.x + y * d.y + z * d.z;
    if (t < 0.4 || t > dist) continue;
    const px = x - d.x * t, py = y - d.y * t, pz = z - d.z * t;
    if (px * px + pz * pz < 0.16 && py * py < 0.8) return true;
  }
  return false;
}

/** A blow lands: a bullet too close to miss, so every kind of hurt reaches the Runner the same way. */
export function strike(c: Ctx, f: Foe, dirX: number, dirY: number, dirZ: number, damage: number): void {
  dir.set(dirX, dirY, dirZ).normalize();
  from.copy(c.hero.chest).addScaledVector(dir, -0.45);
  FIRE.owner = f.id; FIRE.type = f.type; FIRE.speed = 45;
  FIRE.damage = damage * atDifficulty(CFG.difficulty.damage, c.difficulty);
  c.deps.fire(FIRE);
}

/** The sniper's laser. charge 0 switches it off; from about 0.8 it holds still, which is the moment to move. */
export function laser(c: Ctx, f: Foe, charge: number): void {
  f.lasing = charge > 0;
  AIM.id = f.id;
  AIM.charge = clamp01(charge);
  muzzle(f, AIM.from);
  dir.copy(f.aimAt).sub(AIM.from).normalize();
  if (c.physics.raycast(AIM.from, dir, 70, Mask.World, T.hit)) AIM.to.copy(T.hit.point); else AIM.to.copy(AIM.from).addScaledVector(dir, 70);
  // The beam ends on the Runner when it is on them.
  const along = T.a.copy(c.hero.chest).sub(AIM.from).dot(dir);
  if (along > 0 && along < AIM.to.distanceTo(AIM.from) && T.b.copy(AIM.from).addScaledVector(dir, along).distanceTo(c.hero.chest) < 0.3) AIM.to.copy(T.b);
  c.bus.emit('sniperAim', AIM);
}
