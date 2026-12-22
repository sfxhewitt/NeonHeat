/** The Runner: legs, dive, health. Aiming and shooting live in aim.ts and guns.ts. */
import { Quaternion, Vector3 } from 'three';
import feel from '../../content/feel.json';
import type { Animator, EventBus, HeroInfo, Mover, PhysicsApi, Ragdoll, TimeState, WeaponId } from '../core/contracts';
import { clamp, dampAngle, damp } from '../core/math';

const R = feel.runner;
const D = R.dive;
export type RunnerState = 'move' | 'dive' | 'slide' | 'recover' | 'down';

const B = { head: 5, chest: 3, hips: 0, foot: 16 };
const _v = new Vector3();
const _d = new Vector3();
const _q = new Quaternion();

export class Runner implements HeroInfo {
  readonly pos = new Vector3();
  readonly vel = new Vector3();
  readonly chest = new Vector3();
  readonly head = new Vector3();
  yaw = 0;
  alive = true;
  diving = false;
  state: RunnerState = 'move';
  hp: number = R.hp;
  maxHp: number = R.hp;
  /** Seconds in the current state, on the Runner's clock. */
  stateT = 0;
  diveT = 0;
  readonly diveDir = new Vector3(0, 0, 1);
  diveSpeed: number = D.speed;
  diveUp: number = D.up;
  ragdoll: Ragdoll | null = null;
  /** 0..1: guns up. */
  aiming = 0;
  combat = 0;
  hurt = 0;
  speed = 0;
  private flight = 0.75;
  private sinceHurt = 99;
  private stepAcc = 0;
  private wasGrounded = true;
  readonly input = { x: 0, z: 0, len: 0 };
  private readonly foot = { pos: new Vector3(), surface: 'concrete' as Mover['floor'], speed: 0, who: 'hero' as const };
  private readonly landE = { pos: new Vector3(), speed: 0, surface: 'concrete' as Mover['floor'], who: 'hero' as const };
  private readonly hurtE = { amount: 0, hp: 1, dir: new Vector3() };
  private readonly anim: Parameters<Animator['update']>[0];

  constructor(
    private readonly physics: PhysicsApi,
    readonly mover: Mover,
    readonly animator: Animator,
    private readonly bus: EventBus,
  ) {
    this.anim = { dt: 0, pos: this.pos, yaw: 0, vel: this.vel, grounded: true, aiming: 0, aimYaw: 0, aimPitch: 0, weapon: 'twins', crouch: 0, diveDir: this.diveDir, diveT: 0 };
  }

  spawn(pos: Vector3, yaw: number): void {
    this.ragdoll?.remove();
    this.ragdoll = null;
    this.mover.setEnabled(true);
    this.mover.setLow(false);
    this.mover.teleport(pos);
    this.pos.copy(pos);
    this.vel.set(0, 0, 0);
    this.yaw = yaw;
    this.hp = this.maxHp;
    this.alive = true;
    this.set('move');
    this.sinceHurt = 99;
    this.hopping = false;
    this.aiming = 0;
    this.animator.play('none');
    this.refresh();
  }

  private set(s: RunnerState): void {
    this.state = s;
    this.stateT = 0;
    this.diving = s === 'dive';
  }

  canDive(): boolean {
    return this.alive && this.state === 'move' && this.mover.grounded;
  }

  dive(x: number, z: number): void {
    const l = Math.hypot(x, z) || 1;
    this.diveDir.set(x / l, 0, z / l);
    this.set('dive');
    this.hopping = false;
    this.diveT = 0;
    this.flight = (2 * this.diveUp) / D.gravity;
    this.vel.set(this.diveDir.x * this.diveSpeed, this.diveUp, this.diveDir.z * this.diveSpeed);
    this.mover.setLow(true);
    this.animator.play('dive');
    this.bus.emit('dive', { pos: this.pos, dir: this.diveDir });
  }

  /** Straight up, guns still on whatever they were on. */
  hop(): void {
    this.vel.y = R.jump.up;
    this.hopping = true;
    this.hopT = 0;
  }
  private hopping = false;
  private hopT = 0;

  damage(amount: number, dir: Vector3, time: TimeState): void {
    if (!this.alive) return;
    const a = amount * (this.diving ? D.damageScale : 1);
    this.hp -= a;
    this.sinceHurt = 0;
    this.hurt = Math.min(1, this.hurt + a / 35);
    this.animator.flinch(B.chest, dir, Math.min(1, a / 22));
    this.hurtE.amount = a;
    this.hurtE.hp = Math.max(0, this.hp / this.maxHp);
    this.hurtE.dir.copy(dir);
    this.bus.emit('heroHurt', this.hurtE);
    if (this.hp <= 0) this.fall(dir, time);
  }

  heal(amount: number): void {
    if (!this.alive) return;
    this.hp = Math.min(this.maxHp, this.hp + amount);
    if (amount >= 20) this.bus.emit('heroHeal', { amount });
  }

  private fall(dir: Vector3, _time: TimeState): void {
    this.hp = 0;
    this.alive = false;
    this.set('down');
    this.mover.setEnabled(false);
    _v.copy(this.vel).multiplyScalar(0.8);
    this.ragdoll = this.physics.spawnRagdoll(0, this.animator.pose, _v, { tone: 0.6 });
    this.ragdoll.hit(B.chest, this.chest, dir, { push: 5.5, lift: 2.6, spin: 3, stack: 0 });
    this.bus.emit('heroDown', { pos: this.pos });
  }

  /** mx,mz: wanted direction in world space, length 0..1. */
  update(time: TimeState, mx: number, mz: number, aimYaw: number, aimPitch: number, firing: boolean, weapon: WeaponId): void {
    const dt = time.heroDt;
    const len = Math.min(1, Math.hypot(mx, mz));
    this.input.x = mx;
    this.input.z = mz;
    this.input.len = len;
    this.hurt = damp(this.hurt, 0, 2.6, time.realDt);
    if (dt <= 0) return;
    this.stateT += dt;
    if (this.state === 'down') {
      if (this.ragdoll) this.pos.copy(this.ragdoll.pelvis);
      return;
    }
    this.sinceHurt += dt;
    const cap = this.maxHp * R.regen.cap;
    if (this.sinceHurt > R.regen.delay && this.hp < cap) this.hp = Math.min(cap, this.hp + R.regen.rate * dt);

    const guns = this.combat > 0.5 || firing || time.burn > 0.3 || this.state !== 'move';
    this.aiming = damp(this.aiming, guns ? 1 : 0, guns ? 18 : 5, dt);

    if (this.state === 'move' || this.state === 'recover') this.walk(dt, mx, mz, len, aimYaw, firing, time.burn);
    else if (this.state === 'dive') this.fly(dt, aimYaw);
    else this.slide(dt, len, aimYaw, time.burn);

    const a = this.anim;
    a.dt = dt;
    a.yaw = this.yaw;
    a.grounded = this.mover.grounded;
    a.aiming = this.aiming;
    a.aimYaw = aimYaw;
    a.aimPitch = aimPitch;
    a.weapon = weapon;
    a.diveT = this.diveT;
    this.animator.update(a);
    this.refresh();
  }

  private walk(dt: number, mx: number, mz: number, len: number, aimYaw: number, firing: boolean, burn: number): void {
    const v = this.vel;
    const slow = this.state === 'recover' ? 0.55 : 1;
    const top = (firing ? R.runFiring : R.run) * slow * (1 + 0.1 * burn);
    const tx = mx * top;
    const tz = mz * top;
    const rate = (len > 0.05 ? R.accel : R.decel) * dt;
    const dx = tx - v.x;
    const dz = tz - v.z;
    const dl = Math.hypot(dx, dz);
    if (dl > rate) {
      v.x += (dx / dl) * rate;
      v.z += (dz / dl) * rate;
    } else {
      v.x = tx;
      v.z = tz;
    }
    if (this.hopping) {
      this.hopT += dt;
      v.y -= R.gravity * dt;
    } else v.y = this.mover.grounded ? -1 : Math.max(-30, v.y - R.gravity * dt);
    this.mover.move(v, dt);
    if (this.hopping) {
      // A low ceiling ends the way up; the floor ends the hop.
      if (v.y > 0 && this.mover.vel.y < v.y * 0.3) v.y = 0;
      if (this.mover.grounded && v.y <= 0 && this.hopT > 0.08) this.hopping = false;
    }
    this.pos.copy(this.mover.pos);
    this.speed = Math.hypot(this.mover.vel.x, this.mover.vel.z);
    if (this.aiming > 0.35) this.yaw = dampAngle(this.yaw, aimYaw, R.turnAim, dt);
    else if (len > 0.1) this.yaw = dampAngle(this.yaw, Math.atan2(mx, mz), R.turn, dt);
    if (this.state === 'recover' && this.stateT > D.recover) {
      this.set('move');
    }
    if (this.mover.grounded) {
      if (!this.wasGrounded) this.landed(2);
      this.stepAcc += this.speed * dt;
      if (this.stepAcc > 1.55) {
        this.stepAcc = 0;
        this.foot.pos.copy(this.pos);
        this.foot.surface = this.mover.floor;
        this.foot.speed = this.speed;
        this.bus.emit('footstep', this.foot);
      }
    }
    this.wasGrounded = this.mover.grounded;
  }

  private fly(dt: number, aimYaw: number): void {
    const v = this.vel;
    v.y -= D.gravity * dt;
    this.mover.move(v, dt);
    // A wall takes the speed out of a dive.
    const got = this.mover.vel;
    const along = got.x * this.diveDir.x + got.z * this.diveDir.z;
    if (along < this.diveSpeed * 0.5) {
      v.x = got.x;
      v.z = got.z;
    }
    this.pos.copy(this.mover.pos);
    this.diveT = clamp(this.stateT / this.flight, 0, 1);
    this.yaw = dampAngle(this.yaw, aimYaw, 16, dt);
    this.speed = Math.hypot(v.x, v.z);
    if (this.mover.grounded && v.y < 0 && this.stateT > 0.12) {
      this.set('slide');
      this.landed(Math.abs(v.y) + this.speed * 0.4);
      this.animator.play('diveland');
      v.y = -1;
    }
  }

  private slide(dt: number, len: number, aimYaw: number, burn: number): void {
    const v = this.vel;
    const sp = Math.hypot(v.x, v.z);
    const k = sp > 0.01 ? Math.max(0, sp - D.slide * dt) / sp : 0;
    v.x *= k;
    v.z *= k;
    v.y = this.mover.grounded ? -1 : Math.max(-30, v.y - R.gravity * dt);
    this.mover.move(v, dt);
    this.pos.copy(this.mover.pos);
    this.speed = Math.hypot(v.x, v.z);
    this.yaw = dampAngle(this.yaw, aimYaw, 12, dt);
    const wants = len > D.minStick || burn < 0.2;
    if (this.stateT > 0.35 && wants) {
      this.set('recover');
      this.mover.setLow(false);
      this.animator.play(len > 0.5 ? 'roll' : 'getup', { speed: 1.35 });
    }
  }

  private landed(speed: number): void {
    this.landE.pos.copy(this.pos);
    this.landE.speed = speed;
    this.landE.surface = this.mover.floor;
    this.bus.emit('land', this.landE);
  }

  private refresh(): void {
    const p = this.animator.pose.p;
    this.chest.set(p[B.chest * 3]!, p[B.chest * 3 + 1]!, p[B.chest * 3 + 2]!);
    this.head.set(p[B.head * 3]!, p[B.head * 3 + 1]! + 0.1, p[B.head * 3 + 2]!);
    if (this.chest.lengthSq() === 0) {
      this.chest.copy(this.pos).y += 1.3;
      this.head.copy(this.pos).y += 1.65;
    }
  }

  /** Does the segment a->b pass through the body? Returns 0..1 along it, or -1. `near` receives the closest miss distance to the head. */
  hitBy(a: Vector3, b: Vector3): number {
    const p = this.animator.pose.p;
    _v.set((p[B.foot * 3]! + p[20 * 3]!) * 0.5, (p[B.foot * 3 + 1]! + p[20 * 3 + 1]!) * 0.5, (p[B.foot * 3 + 2]! + p[20 * 3 + 2]!) * 0.5);
    const s = segSeg(a, b, _v, this.head);
    return s.dist < 0.27 ? s.s : -1;
  }

  missDistance(a: Vector3, b: Vector3): number {
    _d.subVectors(b, a);
    const l2 = _d.lengthSq();
    const t = l2 > 0 ? clamp(_v.subVectors(this.head, a).dot(_d) / l2, 0, 1) : 0;
    return _v.copy(a).addScaledVector(_d, t).distanceTo(this.head);
  }

  get facing(): Quaternion {
    return _q.setFromAxisAngle(_v.set(0, 1, 0), this.yaw);
  }
}

const seg = { s: 0, t: 0, dist: 0 };
const _u = new Vector3();
const _w = new Vector3();
const _r = new Vector3();
/** Closest points between two segments. */
export function segSeg(p1: Vector3, q1: Vector3, p2: Vector3, q2: Vector3): typeof seg {
  _u.subVectors(q1, p1);
  _w.subVectors(q2, p2);
  _r.subVectors(p1, p2);
  const a = _u.lengthSq();
  const e = _w.lengthSq();
  const f = _w.dot(_r);
  let s = 0;
  let t = 0;
  if (a <= 1e-9 && e <= 1e-9) {
    s = t = 0;
  } else if (a <= 1e-9) t = clamp(f / e, 0, 1);
  else {
    const c = _u.dot(_r);
    if (e <= 1e-9) s = clamp(-c / a, 0, 1);
    else {
      const b = _u.dot(_w);
      const den = a * e - b * b;
      s = den > 1e-9 ? clamp((b * f - c * e) / den, 0, 1) : 0;
      t = (b * s + f) / e;
      if (t < 0) {
        t = 0;
        s = clamp(-c / a, 0, 1);
      } else if (t > 1) {
        t = 1;
        s = clamp((b - c) / a, 0, 1);
      }
    }
  }
  const dx = p1.x + _u.x * s - (p2.x + _w.x * t);
  const dy = p1.y + _u.y * s - (p2.y + _w.y * t);
  const dz = p1.z + _u.z * s - (p2.z + _w.z * t);
  seg.s = s;
  seg.t = t;
  seg.dist = Math.hypot(dx, dy, dz);
  return seg;
}
