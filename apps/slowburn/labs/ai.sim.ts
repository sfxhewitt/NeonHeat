/**
 * A fight without a game: the AI, a physics world, a Runner driven by a script and real bullets. Runs in Node (tests,
 * tuning) and in the lab page. Defaults to the stand-ins in ai.fakes.ts; hand it the real modules and it uses those.
 */
import { Vector3 } from 'three';
import weaponsJson from '../content/weapons.json';
import { createAi } from '../src/ai';
import type { Foe, Ctx } from '../src/ai/foe';
import {
  Mask, type ActorHit, type AiApi, type AiDeps, type Animator, type EnemyType, type EventBus, type EventName, type GameEvents, type HeroInfo, type HitOptions, type LoadedLevel, type ModelId, type Mover,
  type PhysicsApi, type PropDef, type RayHit, type TimeState, type WeaponDef, type WeaponId,
} from '../src/core/contracts';
import { createBus } from '../src/core/events';
import { angleDelta, clamp, damp, Rng } from '../src/core/math';
import { FakeAnimator, FakePhysics } from './ai.fakes';

/** For tests, which live outside this package and cannot import three themselves. */
export { Vector3 } from 'three';
export interface SimBullet { on: boolean; hero: boolean; pos: Vector3; dir: Vector3; speed: number; damage: number; left: number; owner: number; type: EnemyType | WeaponId; near: boolean }
export type Pilot = (s: Sim, dt: number) => void;
export interface SimOptions {
  level: LoadedLevel;
  props?: Record<string, PropDef>;
  seed?: number;
  difficulty?: number;
  physics?: (bus: EventBus) => PhysicsApi;
  animator?: (m: ModelId) => Animator;
  weapon?: WeaponId;
}
const WEAPONS = weaponsJson as unknown as Record<WeaponId, WeaponDef>;
const v = new Vector3();
const w = new Vector3();

export class Hero implements HeroInfo {
  readonly pos = new Vector3();
  readonly vel = new Vector3();
  readonly chest = new Vector3();
  yaw = 0;
  alive = true;
  diving = false;
  hp = 100;
  mover!: Mover;
  /** Where the script wants to go (world, length 0..1) and what it shoots at. */
  readonly move = new Vector3();
  target: Foe | null = null;
  fire = false;
  diveT = 0;
  readonly diveDir = new Vector3();
  sinceHurt = 9;
}

export class Sim {
  readonly bus = createBus();
  readonly hero = new Hero();
  readonly bullets: SimBullet[] = [];
  readonly time: TimeState = { real: 0, realDt: 0, world: 0, worldDt: 0, heroDt: 0, scale: 1, burn: 0 };
  readonly rng: Rng;
  readonly counts: Partial<Record<EventName, number>> = {};
  physics: PhysicsApi;
  ai: AiApi;
  weapon: WeaponId;
  pilot: Pilot | null = null;
  slow = false;
  meter = 1;
  god = false;
  cool = 0;
  hurtTotal = 0;
  hitsBy: Partial<Record<string, number>> = {};
  shotsBy: Partial<Record<string, number>> = {};
  /** Milliseconds spent inside ai.update, last frame and worst. */
  ms = 0;
  private readonly hit: RayHit = { point: new Vector3(), normal: new Vector3(), dist: 0, surface: 'concrete', ref: { kind: 'static' } };
  private readonly actor: ActorHit = { id: 0, bone: 0, zone: 'torso', point: new Vector3(), dist: 0 };
  private readonly opts: HitOptions = { push: 0, lift: 0, spin: 0, stack: 0 };

  constructor(readonly o: SimOptions) {
    this.rng = new Rng((o.seed ?? 1) * 977 + 5);
    this.weapon = o.weapon ?? 'twins';
    this.physics = o.physics ? o.physics(this.bus) : new FakePhysics(this.bus);
    for (let i = 0; i < 160; i++) this.bullets.push({ on: false, hero: false, pos: new Vector3(), dir: new Vector3(), speed: 0, damage: 0, left: 0, owner: 0, type: 'gunner', near: false });
    const deps: AiDeps = { physics: this.physics, bus: this.bus, hero: this.hero, createAnimator: o.animator ?? (() => new FakeAnimator()), fire: (b) => this.enemyFire(b), seed: o.seed ?? 1 };
    this.ai = createAi(deps);
    const names: EventName[] = ['shot', 'enemyAlert', 'enemyDown', 'footstep', 'sniperAim', 'bossPhase', 'encounterStart', 'encounterClear', 'gate', 'launch', 'bodyImpact', 'glassBreak', 'explosion', 'propBreak'];
    for (const n of names) this.bus.on(n, () => { this.counts[n] = (this.counts[n] ?? 0) + 1; });
    this.bus.on('explosion', (e) => { // what the game does with one
      if (e.kind === 'barrel') this.ai.blast(e.pos, e.radius, 130, 13, 6, 'explosion');
      const r = e.pos.distanceTo(this.hero.chest);
      if (e.kind !== 'shunt' && r < e.radius) this.hurt(34 * (1 - r / e.radius), v.copy(this.hero.chest).sub(e.pos).normalize(), e.kind);
    });
  }
  on<K extends EventName>(n: K, fn: (e: GameEvents[K]) => void): void { this.bus.on(n, fn); }

  async init(): Promise<this> {
    await this.physics.init();
    await this.ai.init();
    this.restart();
    return this;
  }
  /** Loads the level afresh. */
  restart(): void {
    const l = this.o.level.data;
    this.ai.clear();
    this.physics.clear();
    this.physics.loadLevel(l, this.o.props ?? {});
    this.hero.mover = this.physics.createMover(0, 0.32, 1.8, v.set(...l.playerStart.pos));
    this.ai.loadLevel(l, this.o.level.nav, this.o.difficulty ?? 1);
    this.place(l.playerStart.pos, l.playerStart.yaw);
  }
  place(p: readonly number[], yaw: number): void {
    const h = this.hero;
    h.pos.set(p[0]!, p[1]!, p[2]!);
    h.mover.teleport(h.pos);
    h.vel.set(0, 0, 0);
    h.yaw = yaw;
    h.hp = 100; h.alive = true; h.diving = false; h.diveT = 0; h.target = null; h.fire = false; h.sinceHurt = 9;
    h.chest.copy(h.pos).y += 1.3;
    for (const b of this.bullets) b.on = false;
    this.slow = false;
    this.meter = 1;
  }
  get foes(): Foe[] { return this.ai.enemies as unknown as Foe[]; }
  get ctx(): Ctx { return (this.ai as unknown as { debug: Ctx }).debug; }
  get living(): Foe[] { return this.foes.filter((f) => f.present && f.alive); }

  step(realDt: number): void {
    const t = this.time, h = this.hero;
    this.pilot?.(this, realDt);
    if (this.slow) { this.meter -= realDt / 5.2; if (this.meter <= 0) { this.meter = 0; this.setSlow(false); } } else this.meter = Math.min(1, Math.max(this.meter, Math.min(0.4, this.meter + 0.04 * realDt)));
    t.realDt = realDt;
    t.scale = damp(t.scale, this.slow ? 0.16 : 1, this.slow ? 26 : 16, realDt);
    t.burn = damp(t.burn, this.slow ? 1 : 0, 10, realDt);
    if (t.burn < 0.002) t.burn = 0;
    t.worldDt = realDt * t.scale;
    t.heroDt = realDt * (this.slow ? 0.46 : Math.max(t.scale, 0.46));
    t.real += realDt;
    t.world += t.worldDt;
    this.moveHero(t.heroDt);
    this.shootHero(realDt * (this.slow ? 0.62 : t.scale));
    this.fly(t.worldDt);
    const t0 = performance.now();
    this.ai.update(t);
    this.ms = performance.now() - t0;
    this.physics.step(t.worldDt, t.burn);
    h.sinceHurt += t.heroDt;
    if (h.alive && h.sinceHurt > 4.5 && h.hp < 62) h.hp = Math.min(62, h.hp + 13 * t.heroDt);
  }
  setSlow(on: boolean): void {
    if (on === this.slow) return;
    this.slow = on;
    if (!on) this.physics.releaseStacks();
    this.bus.emit('slowburn', { on, dive: this.hero.diving, pos: this.hero.pos });
  }
  dive(x: number, z: number): void {
    const h = this.hero, l = Math.hypot(x, z);
    if (h.diving || !h.alive || l < 0.1 || h.diveT < -0.01) return;
    h.diving = true;
    h.diveT = 0;
    h.diveDir.set(x / l, 0, z / l);
    h.vel.set(h.diveDir.x * 7.4, 3.7, h.diveDir.z * 7.4);
    h.mover.setLow(true);
  }

  private moveHero(dt: number): void {
    const h = this.hero;
    if (!h.alive) return;
    if (h.diving) {
      h.vel.y -= 9.6 * dt;
      h.diveT += dt;
      if (h.mover.grounded && h.diveT > 0.12 && h.vel.y < 0) { h.diving = false; h.diveT = -0.7; }
    } else {
      const top = (h.fire ? 4.4 : 5.3) * (h.diveT < 0 ? 0.3 : 1), l = Math.max(1, h.move.length());
      h.vel.x = damp(h.vel.x, (h.move.x / l) * top, 12, dt);
      h.vel.z = damp(h.vel.z, (h.move.z / l) * top, 12, dt);
      h.vel.y = h.mover.grounded ? -1 : h.vel.y - 22 * dt;
      if (h.diveT < 0 && (h.diveT += dt) >= 0) { h.diveT = 0; h.mover.setLow(false); }
    }
    h.mover.move(h.vel, dt);
    h.pos.copy(h.mover.pos);
    const low = h.diving || h.diveT < 0;
    h.chest.set(h.pos.x, damp(h.chest.y, h.pos.y + (low ? 0.5 : 1.3), 14, dt), h.pos.z);
  }
  private shootHero(dt: number): void {
    const h = this.hero, def = WEAPONS[this.weapon], f = h.target;
    this.cool -= dt;
    if (f && f.present) h.yaw += clamp(angleDelta(h.yaw, Math.atan2(f.chest.x - h.pos.x, f.chest.z - h.pos.z)), -7 * dt, 7 * dt);
    if (!h.fire || !h.alive || !f?.present || this.cool > 0) return;
    this.cool = 60 / def.rpm;
    const from = v.set(h.chest.x + Math.sin(h.yaw) * 0.45, h.chest.y + 0.1, h.chest.z + Math.cos(h.yaw) * 0.45), d = w.copy(f.chest).sub(from).normalize();
    for (let i = 0; i < def.pellets; i++) {
      const b = this.bullets.find((x) => !x.on);
      if (!b) return;
      const s = def.spread + this.spray;
      b.on = true; b.hero = true; b.pos.copy(from); b.dir.copy(d);
      b.dir.x += this.rng.range(-s, s); b.dir.y += this.rng.range(-s, s); b.dir.z += this.rng.range(-s, s);
      b.dir.normalize();
      b.speed = def.speed; b.damage = def.damage; b.left = 60; b.type = this.weapon; b.near = false;
    }
    this.bus.emit('shot', { owner: 'hero', weapon: this.weapon, pos: from, dir: d });
  }
  /** Extra scatter of the scripted Runner, radians: how good a shot the player is. */
  spray = 0.012;

  private enemyFire(o: { owner: number; type: EnemyType; from: Vector3; dir: Vector3; speed: number; damage: number }): void {
    const b = this.bullets.find((x) => !x.on);
    if (!Number.isFinite(o.from.x + o.dir.x + o.dir.y + o.speed + o.damage)) throw new Error(`bad shot from a ${o.type}`);
    if (!b) return;
    this.shotsBy[o.type] = (this.shotsBy[o.type] ?? 0) + 1;
    b.on = true; b.hero = false; b.pos.copy(o.from); b.dir.copy(o.dir); b.speed = o.speed; b.damage = o.damage; b.left = 60; b.owner = o.owner; b.type = o.type; b.near = false;
  }
  private fly(dt: number): void {
    if (dt <= 0) return;
    const { physics, hit, actor, hero } = this;
    for (const b of this.bullets) {
      if (!b.on) continue;
      let step = Math.min(b.speed * dt, b.left);
      b.left -= step;
      for (let guard = 0; guard < 4 && b.on && step > 1e-4; guard++) {
        const far = physics.raycast(b.pos, b.dir, step, b.hero ? Mask.Bullet : Mask.World, hit) ? hit.dist : step;
        w.copy(b.pos).addScaledVector(b.dir, far);
        if (b.hero && this.ai.hitTest(b.pos, w, 0.03, actor)) {
          const def = WEAPONS[b.type as WeaponId], k = this.time.burn > 0.35 ? 1 : 0;
          this.opts.push = def.push * (1 - 0.5 * k); this.opts.lift = def.lift; this.opts.spin = def.spin; this.opts.stack = k * def.stack;
          this.ai.damage(actor, b.dir, b.damage * (actor.zone === 'head' ? def.headshot : actor.zone === 'limb' ? 0.8 : 1), this.opts, b.type as WeaponId, this.time.burn);
          b.on = false;
          break;
        }
        if (!b.hero && hero.alive) {
          const low = hero.diving || hero.diveT < 0, y0 = hero.pos.y + 0.1, y1 = hero.pos.y + (low ? 0.7 : 1.72);
          const d = axisGap(b.pos, w, hero.pos.x, y0, hero.pos.z, y1);
          if (d < 0.27) { b.on = false; this.hurt(b.damage * (hero.diving ? 0.45 : 1), b.dir, b.type); break; }
          if (d < 0.95 && !b.near) { b.near = true; this.bus.emit('nearMiss', { pos: b.pos, dir: b.dir }); }
        }
        b.pos.copy(w);
        if (far >= step) break;
        step -= far;
        const r = hit.ref;
        if (r.kind === 'glass') { physics.hitGlass(r.id, hit.point, b.dir, b.damage); b.pos.addScaledVector(b.dir, 0.05); continue; }
        if (r.kind === 'ragdoll' && b.hero) {
          const def = WEAPONS[b.type as WeaponId];
          this.opts.push = def.push; this.opts.lift = def.lift; this.opts.spin = def.spin; this.opts.stack = this.time.burn > 0.35 ? def.stack : 0;
          physics.ragdolls.find((x) => x.id === r.id)?.hit(r.bone, hit.point, b.dir, this.opts);
        } else {
          if (r.kind === 'prop') physics.hitProp(r.index, hit.point, b.dir, 20, b.damage);
          this.bus.emit('bulletWorld', { pos: hit.point, normal: hit.normal, dir: b.dir, surface: hit.surface, weapon: b.type, heroShot: b.hero });
        }
        b.on = false;
      }
      if (b.left <= 0) b.on = false;
    }
  }
  private hurt(a: number, dir: Vector3, by: string): void {
    const h = this.hero;
    if (!h.alive) return;
    this.hurtTotal += a;
    this.hitsBy[by] = (this.hitsBy[by] ?? 0) + a;
    h.sinceHurt = 0;
    if (!this.god) h.hp -= a;
    this.bus.emit('heroHurt', { amount: a, hp: Math.max(0, h.hp / 100), dir });
    if (h.hp <= 0) { h.alive = false; h.vel.set(0, 0, 0); this.bus.emit('heroDown', { pos: h.pos }); }
  }
  run(seconds: number, until?: () => boolean, dt = 1 / 60): number {
    const n = Math.round(seconds / dt);
    for (let i = 0; i < n; i++) { this.step(dt); if (until?.()) return (i + 1) * dt; }
    return seconds;
  }
}

/** Distance between a bullet's path this frame and an upright line. */
function axisGap(a: Vector3, b: Vector3, x: number, y0: number, z: number, y1: number): number {
  const dx = b.x - a.x, dz = b.z - a.z, l = dx * dx + dz * dz, t = l > 1e-9 ? clamp(((x - a.x) * dx + (z - a.z) * dz) / l, 0, 1) : 0;
  const px = a.x + dx * t - x, pz = a.z + dz * t - z, y = a.y + (b.y - a.y) * t;
  return Math.hypot(px, pz, y < y0 ? y0 - y : y > y1 ? y - y1 : 0);
}

/* ------------------------------------------------------------------ hands for the Runner */
export interface Skill { react: number; spray: number; duty: number; stand: number; slowEvery: number; retreat: number }
/** Somebody who has done this before; somebody on a phone for the first time. */
export const EXPERT: Skill = { react: 0.12, spray: 0.012, duty: 1, stand: 0.05, slowEvery: 7, retreat: 45 };
export const NOVICE: Skill = { react: 0.55, spray: 0.05, duty: 0.62, stand: 0.4, slowEvery: 13, retreat: 0 };

/** Walks to the fight, shoots the nearest foe it can see, strafes, dives into Slowburn now and then. */
export function fighter(k: Skill = EXPERT): Pilot {
  let see = 0, side = 1, sideT = 0, stand = 0, slowT = 3, burst = 0;
  const next = new Vector3(), hit: RayHit = { point: new Vector3(), normal: new Vector3(), dist: 0, surface: 'concrete', ref: { kind: 'static' } };
  let last: Foe | null = null;
  return (s, dt) => {
    const h = s.hero;
    if (!h.alive) { h.fire = false; return; }
    s.spray = k.spray;
    let best: Foe | null = null, d = 1e9, near: Foe | null = null, dn = 1e9;
    for (const f of s.living) {
      const l = f.chest.distanceTo(h.chest);
      if (l < dn) { dn = l; near = f; }
      v.copy(f.chest).sub(h.chest).multiplyScalar(1 / Math.max(l, 1e-3));
      if (l > 32 || s.physics.raycast(h.chest, v, l - 0.3, Mask.Static, hit)) continue;
      const cost = l + (f === last ? -2 : 0) + Math.abs(angleDelta(h.yaw, Math.atan2(v.x, v.z))) * 2;
      if (cost < d) { d = cost; best = f; }
    }
    see = best && best === last ? see + dt : 0;
    last = best;
    h.target = best ?? near;
    burst += dt;
    h.fire = !!best && see > k.react && burst % 1 < k.duty;
    sideT -= dt; stand -= dt; slowT -= dt;
    if (sideT <= 0) { side = s.rng.sign(); sideT = s.rng.range(0.7, 1.6); if (s.rng.next() < k.stand) stand = s.rng.range(0.8, 2); }
    h.move.set(0, 0, 0);
    const go = (x: number, y: number, z: number): void => {
      next.set(x, y, z);
      (s.ai as unknown as { nextStep(a: Vector3, b: Vector3, o: Vector3): boolean }).nextStep(h.pos, next, next);
      h.move.set(next.x - h.pos.x, 0, next.z - h.pos.z).normalize();
      if (!best) h.yaw += clamp(angleDelta(h.yaw, Math.atan2(h.move.x, h.move.z)), -6 * dt, 6 * dt);
    };
    const enc = s.ai.encounter;
    if (best) {
      const x = best.pos.x - h.pos.x, z = best.pos.z - h.pos.z, l = Math.hypot(x, z) || 1, back = h.hp < k.retreat ? -1 : l > 11 ? 0.8 : l < 4 ? -0.7 : 0;
      if (stand <= 0) h.move.set((z / l) * side + (x / l) * back, 0, (-x / l) * side + (z / l) * back);
    } else if (near) go(near.pos.x, near.pos.y, near.pos.z);
    else {
      const e = s.o.level.data.encounters[enc && !enc.active ? enc.index + 1 : 0];
      if (e && !enc?.active) { const t = e.trigger; go(clamp(h.pos.x, t.min[0] + 0.5, t.max[0] - 0.5), t.min[1], clamp(h.pos.z, t.min[2] + 0.5, t.max[2] - 0.5)); }
    }
    if (!s.slow && slowT <= 0 && s.meter > 0.5 && best && d < 15) { slowT = k.slowEvery; s.setSlow(true); s.dive(h.move.x || side, h.move.z); }
    if (s.slow && (s.meter < 0.35 || !best)) s.setSlow(false);
  };
}

/* ------------------------------------------------------------------ places to fight in */
/** The proving ground with other people in it: one list of enemy types per wave, spread over the spawn points. */
export function arena(base: LoadedLevel, waves: EnemyType[][], o: { faction?: 'rustmouth' | 'choir' | 'kurogane'; delay?: number; whenLeft?: number } = {}): LoadedLevel {
  const l = base.data, n = l.spawns.length;
  let k = 0;
  return {
    ...base,
    data: {
      ...l,
      encounters: [{
        ...l.encounters[0]!, waves: waves.map((w, i) => ({ delay: i ? o.delay ?? 20 : 0, whenLeft: o.whenLeft ?? 1, enemies: w.map((type) => ({ type, faction: o.faction ?? 'kurogane', spawn: l.spawns[k++ % n]!.id })) })),
      }],
    },
  };
}
