/** Guns and every bullet in the air, the Runner's and theirs. Bullets are real: they cross the room and can be dodged. */
import { Quaternion, Vector3 } from 'three';
import weaponsJson from '../../content/weapons.json';
import feel from '../../content/feel.json';
import type { ActorHit, AiApi, BulletView, EnemyType, EventBus, HitOptions, NeonSign, PhysicsApi, RayHit, TimeState, WeaponDef, WeaponId } from '../core/contracts';
import { Mask } from '../core/contracts';
import type { Rng } from '../core/math';
import { clamp } from '../core/math';
import type { Runner } from './runner';

export const WEAPONS = weaponsJson as unknown as Record<WeaponId, WeaponDef>;
export const ORDER: WeaponId[] = ['twins', 'hornet', 'loudhailer', 'longshot', 'shunt'];
const H = feel.hits;

interface Bullet extends BulletView {
  owner: 'hero' | number;
  damage: number;
  pierce: number;
  left: number; // metres
  passed: number; // last body it went through
  whizzed: boolean;
}
interface Mag {
  mag: number;
  reserve: number;
}
const _a = new Vector3();
const _b = new Vector3();
const _d = new Vector3();
const _q = new Quaternion();
const UP = new Vector3(0, 1, 0);

export class Guns {
  readonly bullets: Bullet[] = [];
  current: WeaponId = 'twins';
  readonly ammo = new Map<WeaponId, Mag>();
  cooldown = 0;
  reloadT = 0;
  reloadLen = 1;
  /** Spread bloom from sustained fire, 0..1. */
  heat = 0;
  side: 'l' | 'r' = 'r';
  force = 1;
  hands = 1;
  magScale = 1;
  neon: NeonSign[] = [];
  private readonly neonHits = new Map<number, number>();
  private readonly hit: RayHit = { point: new Vector3(), normal: new Vector3(), dist: 0, surface: 'concrete', ref: { kind: 'static' } };
  private readonly actor: ActorHit = { id: 0, bone: 0, zone: 'torso', point: new Vector3(), dist: 0 };
  private readonly opts: HitOptions = { push: 0, lift: 0, spin: 0, stack: 0 };
  private readonly shotE = { owner: 'hero' as 'hero' | number, weapon: 'twins' as WeaponId | EnemyType, pos: new Vector3(), dir: new Vector3() };
  private readonly worldE = { pos: new Vector3(), normal: new Vector3(), dir: new Vector3(), surface: 'concrete' as RayHit['surface'], weapon: 'twins' as WeaponId | EnemyType, heroShot: true };
  private readonly actorE = { id: 0, bone: 0, zone: 'torso' as ActorHit['zone'], pos: new Vector3(), dir: new Vector3(), damage: 0, killed: false, weapon: 'twins' as WeaponId | EnemyType, stack: 0, airborne: false };
  /** Local muzzle offsets per gun, from the weapon models. */
  muzzle: (id: WeaponId) => Vector3 = () => new Vector3(0, 0.05, 0.2);
  onHeroHit: ((amount: number, dir: Vector3) => void) | null = null;
  onNearMiss: (() => void) | null = null;

  constructor(
    private readonly physics: PhysicsApi,
    private readonly ai: () => AiApi,
    private readonly runner: Runner,
    private readonly bus: EventBus,
    private readonly rng: Rng,
  ) {
    for (let i = 0; i < 192; i++) {
      this.bullets.push({ active: false, hero: true, weapon: 'twins', pos: new Vector3(), prev: new Vector3(), dir: new Vector3(0, 0, 1), age: 0, speed: 0, owner: 'hero', damage: 0, pierce: 0, left: 0, passed: -1, whizzed: false });
    }
    this.give('twins');
  }

  get def(): WeaponDef {
    return WEAPONS[this.current];
  }
  get mag(): Mag {
    return this.ammo.get(this.current)!;
  }
  magSize(id: WeaponId): number {
    return Math.round(WEAPONS[id].mag * this.magScale);
  }
  owned(): WeaponId[] {
    return ORDER.filter((w) => this.ammo.has(w));
  }

  give(id: WeaponId): boolean {
    const w = WEAPONS[id];
    const have = this.ammo.get(id);
    if (have) {
      if (w.reserve >= 0) have.reserve = Math.min(have.reserve + Math.ceil(w.reserve * 0.6), Math.round(w.reserve * this.magScale));
      return false;
    }
    this.ammo.set(id, { mag: this.magSize(id), reserve: w.reserve < 0 ? -1 : Math.round(w.reserve * this.magScale) });
    return true;
  }

  switchTo(id: WeaponId): void {
    if (!this.ammo.has(id) || id === this.current) return;
    this.current = id;
    this.reloadT = 0;
    this.cooldown = 0.16;
    this.heat = 0;
    this.bus.emit('weaponSwitch', { weapon: id });
  }

  next(dir = 1): void {
    const o = this.owned();
    const i = o.indexOf(this.current);
    for (let k = 1; k <= o.length; k++) {
      const w = o[(i + dir * k + o.length * 4) % o.length]!;
      const m = this.ammo.get(w)!;
      if (m.mag > 0 || m.reserve !== 0) {
        this.switchTo(w);
        return;
      }
    }
  }

  reload(): void {
    const m = this.mag;
    if (this.reloadT > 0 || m.mag >= this.magSize(this.current) || m.reserve === 0) return;
    this.reloadLen = this.def.reload / this.hands;
    this.reloadT = this.reloadLen;
    this.runner.animator.startReload(this.reloadLen);
    this.bus.emit('reload', { weapon: this.current, phase: 'start' });
  }

  clearBullets(): void {
    for (const b of this.bullets) b.active = false;
    this.neonHits.clear();
  }

  tick(gunDt: number): void {
    this.cooldown -= gunDt;
    this.heat = Math.max(0, this.heat - gunDt * 2.2);
    if (this.reloadT > 0) {
      this.reloadT -= gunDt;
      if (this.reloadT <= 0) {
        this.reloadT = 0;
        const m = this.mag;
        const want = this.magSize(this.current) - m.mag;
        const got = m.reserve < 0 ? want : Math.min(want, m.reserve);
        m.mag += got;
        if (m.reserve > 0) m.reserve -= got;
        this.bus.emit('reload', { weapon: this.current, phase: 'done' });
      }
    }
  }

  /** One pull of the trigger towards a point. Returns true if a round left the gun. */
  fireAt(point: Vector3, burn: number): boolean {
    if (this.cooldown > 0 || this.reloadT > 0 || !this.runner.alive) return false;
    const w = this.def;
    const m = this.mag;
    if (m.mag <= 0) {
      if (m.reserve === 0) {
        this.bus.emit('dryFire', { weapon: this.current });
        this.cooldown = 0.3;
        this.next();
      } else this.reload();
      return false;
    }
    m.mag--;
    this.cooldown = 60 / (w.rpm * (burn > 0.4 ? 0.8 + 0.2 * this.hands : 1));
    if (w.dual) this.side = this.side === 'r' ? 'l' : 'r';
    else this.side = 'r';
    const an = this.runner.animator;
    an.weaponSocket(this.side, _a, _q);
    _b.copy(this.muzzle(this.current)).applyQuaternion(_q).add(_a);
    // Never shoot from inside a wall the gun is poking through.
    _d.subVectors(_b, this.runner.chest);
    const reach = _d.length();
    if (reach > 0.01 && this.physics.raycast(this.runner.chest, _d.divideScalar(reach), reach, Mask.Static, this.hit)) _b.copy(this.runner.chest).addScaledVector(_d, Math.max(0.05, this.hit.dist - 0.08));
    _d.subVectors(point, _b);
    if (_d.lengthSq() < 0.09) _d.set(Math.sin(this.runner.yaw), 0, Math.cos(this.runner.yaw));
    _d.normalize();
    const sp = w.spread * (1 + this.heat * 1.2) * (burn > 0.4 ? 0.35 : 1);
    for (let i = 0; i < w.pellets; i++) {
      const b = this.bullets.find((x) => !x.active);
      if (!b) break;
      b.active = true;
      b.hero = true;
      b.owner = 'hero';
      b.weapon = this.current;
      b.pos.copy(_b);
      b.prev.copy(_b);
      b.dir.copy(_d);
      if (sp > 0 && (i > 0 || w.pellets === 1)) jitter(b.dir, sp, this.rng);
      b.age = 0;
      b.speed = w.speed * (w.pellets > 1 ? 0.88 + this.rng.next() * 0.24 : 1);
      b.damage = w.damage;
      b.pierce = w.pierce;
      b.left = 140;
      b.passed = -1;
      b.whizzed = false;
    }
    this.heat = Math.min(1, this.heat + 0.12 * w.recoil + 0.05);
    an.recoil(w.recoil, w.dual ? this.side : 'both');
    const e = this.shotE;
    e.owner = 'hero';
    e.weapon = this.current;
    e.pos.copy(_b);
    e.dir.copy(_d);
    this.bus.emit('shot', e);
    if (m.mag === 0 && m.reserve !== 0) this.reload();
    return true;
  }

  /** A foe's round. */
  enemyShot(o: { owner: number; type: EnemyType; from: Vector3; dir: Vector3; speed: number; damage: number }): void {
    const b = this.bullets.find((x) => !x.active);
    if (!b) return;
    b.active = true;
    b.hero = false;
    b.owner = o.owner;
    b.weapon = o.type;
    b.pos.copy(o.from);
    b.prev.copy(o.from);
    b.dir.copy(o.dir).normalize();
    b.age = 0;
    b.speed = o.speed;
    b.damage = o.damage;
    b.pierce = 0;
    b.left = 90;
    b.passed = -1;
    b.whizzed = false;
  }

  update(time: TimeState): void {
    const dt = time.worldDt;
    if (dt <= 0) return;
    for (const b of this.bullets) {
      if (!b.active) continue;
      b.age += dt;
      let step = b.speed * dt;
      b.prev.copy(b.pos);
      let guard = 0;
      while (step > 1e-5 && b.active && guard++ < 6) {
        _a.copy(b.pos);
        const far = Math.min(step, b.left);
        const w = this.physics.raycast(_a, b.dir, far, b.hero ? Mask.Bullet : Mask.World, this.hit);
        const wd = w ? this.hit.dist : far;
        _b.copy(_a).addScaledVector(b.dir, wd);
        if (b.hero) {
          const got = this.ai().hitTest(_a, _b, b.weapon === 'loudhailer' ? 0.05 : 0.03, this.actor) && this.actor.id !== b.passed;
          if (got) {
            this.strikeFoe(b, time.burn);
            if (!b.active) break;
            b.pos.copy(this.actor.point);
            step -= Math.max(0.05, this.actor.dist);
            continue;
          }
        } else {
          const s = this.runner.alive ? this.runner.hitBy(_a, _b) : -1;
          if (s >= 0) {
            b.active = false;
            this.onHeroHit?.(b.damage, b.dir);
            break;
          }
          if (!b.whizzed && this.runner.alive && this.runner.missDistance(_a, _b) < 0.95) {
            b.whizzed = true;
            this.bus.emit('nearMiss', { pos: b.pos, dir: b.dir });
            this.onNearMiss?.();
          }
        }
        b.pos.copy(_b);
        b.left -= wd;
        step -= wd;
        if (b.left <= 0) b.active = false;
        if (w) {
          this.strikeWorld(b, time.burn);
          if (b.active) {
            b.pos.addScaledVector(b.dir, 0.03);
            step -= 0.03;
          }
        }
      }
    }
  }

  private hitOptions(w: WeaponDef, burn: number): HitOptions {
    const o = this.opts;
    const k = this.force;
    const slow = clamp(burn * 1.4, 0, 1);
    o.push = w.push * k * (1 + (H.burnPush - 1) * slow);
    o.lift = w.lift * k * (1 + (H.burnLift - 1) * slow);
    o.spin = w.spin * (1 + (H.burnSpin - 1) * slow);
    o.stack = burn > 0.35 ? w.stack * k : H.normalStack;
    return o;
  }

  private strikeFoe(b: Bullet, burn: number): void {
    const w = WEAPONS[b.weapon as WeaponId];
    const h = this.actor;
    const dmg = b.damage * (h.zone === 'head' ? w.headshot : h.zone === 'limb' ? 0.8 : 1);
    const res = this.ai().damage(h, b.dir, dmg, this.hitOptions(w, burn), w.id, burn);
    const e = this.actorE;
    e.id = h.id;
    e.bone = h.bone;
    e.zone = h.zone;
    e.pos.copy(h.point);
    e.dir.copy(b.dir);
    e.damage = dmg;
    e.killed = res.killed;
    e.weapon = b.weapon;
    e.stack = 1;
    e.airborne = false;
    this.bus.emit('bulletActor', e);
    if (w.blast > 0) this.explode(h.point, w, burn);
    if (b.pierce-- <= 0) b.active = false;
    else b.passed = h.id;
  }

  private strikeWorld(b: Bullet, burn: number): void {
    const h = this.hit;
    const ref = h.ref;
    const w = b.hero ? WEAPONS[b.weapon as WeaponId] : null;
    if (ref.kind === 'ragdoll' && w) {
      const rag = this.physics.ragdolls.find((r) => r.id === ref.id);
      if (rag) {
        const air = rag.airborne;
        rag.hit(ref.bone, h.point, b.dir, this.hitOptions(w, burn));
        const e = this.actorE;
        e.id = ref.id;
        e.bone = ref.bone;
        e.zone = ref.bone === 5 || ref.bone === 4 ? 'head' : ref.bone < 4 ? 'torso' : 'limb';
        e.pos.copy(h.point);
        e.dir.copy(b.dir);
        e.damage = b.damage;
        e.killed = false;
        e.weapon = b.weapon;
        e.stack = rag.hits;
        e.airborne = air;
        this.bus.emit('bulletActor', e);
      }
      if (w.blast > 0) this.explode(h.point, w, burn);
      if (b.pierce-- <= 0) b.active = false;
      else b.pos.addScaledVector(b.dir, 0.45);
      return;
    }
    if (ref.kind === 'glass') {
      this.physics.hitGlass(ref.id, h.point, b.dir, b.damage);
      return; // straight on through
    }
    const e = this.worldE;
    e.pos.copy(h.point);
    e.normal.copy(h.normal);
    e.dir.copy(b.dir);
    e.surface = h.surface;
    e.weapon = b.weapon;
    e.heroShot = b.hero;
    this.bus.emit('bulletWorld', e);
    if (ref.kind === 'prop') this.physics.hitProp(ref.index, h.point, b.dir, (w ? w.push * 9 : 6) * this.force, b.damage);
    else this.neonAt(h.point);
    if (w && w.blast > 0) this.explode(h.point, w, burn);
    b.active = false;
  }

  private neonAt(p: Vector3): void {
    for (const n of this.neon) {
      if (Math.abs(p.x - n.pos[0]) > n.half[0] + 0.16 || Math.abs(p.y - n.pos[1]) > n.half[1] + 0.16 || Math.abs(p.z - n.pos[2]) > n.half[2] + 0.16) continue;
      const c = (this.neonHits.get(n.id) ?? 0) + 1;
      this.neonHits.set(n.id, c);
      if (c === 2) this.bus.emit('neonBreak', { id: n.id, pos: p, color: n.color });
      return;
    }
  }

  private explode(p: Vector3, w: WeaponDef, burn: number): void {
    const o = this.hitOptions(w, burn * 0.5);
    this.bus.emit('explosion', { pos: p, radius: w.blast, power: 1, kind: 'shunt' });
    this.ai().blast(p, w.blast, w.damage, o.push, o.lift, w.id);
    this.physics.blast(p, w.blast, o.push, o.lift);
  }
}

/** Nudge a unit direction inside a cone. */
export function jitter(d: Vector3, angle: number, rng: Rng): void {
  const r = Math.sqrt(rng.next()) * angle;
  const a = rng.next() * Math.PI * 2;
  _s.crossVectors(d, UP);
  if (_s.lengthSq() < 1e-4) _s.set(1, 0, 0);
  _s.normalize();
  _t.crossVectors(_s, d);
  d.addScaledVector(_s, Math.cos(a) * r).addScaledVector(_t, Math.sin(a) * r).normalize();
}
const _s = new Vector3();
const _t = new Vector3();
