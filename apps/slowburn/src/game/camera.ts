/** The camera: over the shoulder in a fight, low and rolling in a dive, circling the last one down. */
import { Quaternion, Vector3, type PerspectiveCamera } from 'three';
import feel from '../../content/feel.json';
import type { PhysicsApi, RayHit, TimeState } from '../core/contracts';
import { Mask } from '../core/contracts';
import { clamp, damp, lerp, smooth } from '../core/math';
import type { Runner } from './runner';

const C = feel.camera;
const _f = new Vector3();
const _r = new Vector3();
const _w = new Vector3();
const _p = new Vector3();
const _q = new Quaternion();
const X = new Vector3(1, 0, 0);
const Y = new Vector3(0, 1, 0);
const Z = new Vector3(0, 0, 1);
/** Bones the lens must not end up inside: hips, chest, head, thighs and shins. */
const BODY = [0, 3, 5, 14, 15, 18, 19] as const;

export class CameraRig {
  mode: 'play' | 'title' | 'last' | 'down' = 'play';
  readonly pivot = new Vector3();
  private dist: number = C.dist;
  private fov: number = C.fov;
  private roll = 0;
  private sink = 0;
  private rise = 0;
  private side = 1;
  private shakeT = 0;
  private kick = 0;
  private t = 0;
  private angle = 0;
  private lift = 0;
  /** Which way round it drifts. */
  private turn = 1;
  /** 0..1: how far we have blended from a cinematic back into play. */
  private back = 1;
  private readonly fromP = new Vector3();
  private readonly fromQ = new Quaternion();
  readonly focus = new Vector3();
  subject: (() => Vector3) | null = null;
  shakeScale = 1;
  /** 0..1 for post: depth of field while a cinematic runs. */
  dof = 0;
  private readonly hit: RayHit = { point: new Vector3(), normal: new Vector3(), dist: 0, surface: 'concrete', ref: { kind: 'static' } };

  constructor(
    readonly camera: PerspectiveCamera,
    private readonly physics: PhysicsApi,
  ) {}

  snap(runner: Runner): void {
    this.pivot.copy(runner.pos).y += C.up;
    this.mode = 'play';
    this.back = 1;
    this.shakeT = this.kick = this.roll = this.sink = this.rise = 0;
    this.dist = C.dist;
  }

  shake(amount: number): void {
    this.shakeT = Math.min(1, this.shakeT + amount);
  }
  recoil(amount: number): void {
    this.kick = Math.min(0.05, this.kick + amount * 0.0085);
  }

  /** The lens is inside the Runner: draw the shot without them until there is room again. */
  hides(runner: Runner): boolean {
    if (this.mode !== 'play') return (this.hiding = false);
    const { position: c } = this.camera;
    const { p } = runner.animator.pose;
    let d = 9;
    for (const b of BODY) d = Math.min(d, Math.hypot(c.x - p[b * 3]!, c.y - p[b * 3 + 1]!, c.z - p[b * 3 + 2]!));
    return (this.hiding = d < (this.hiding ? 0.54 : 0.44));
  }
  private hiding = false;

  /** Seconds into the current cinematic. */
  get watched(): number {
    return this.t;
  }

  /** Circle whoever `subject` returns. */
  cinematic(subject: () => Vector3, mode: 'last' | 'down'): void {
    this.mode = mode;
    this.subject = subject;
    this.t = 0;
    this.turn = 1;
    _w.subVectors(this.camera.position, subject());
    this.angle = Math.atan2(_w.x, _w.z);
    this.lift = clamp(_w.y, 0.35, 1.6);
    this.focus.copy(subject());
    this.dist = clamp(Math.hypot(_w.x, _w.z), 2.6, 7);
  }

  release(): void {
    if (this.mode === 'play') return;
    this.fromP.copy(this.camera.position);
    this.fromQ.copy(this.camera.quaternion);
    this.mode = 'play';
    this.back = 0;
    this.subject = null;
  }

  /** How far the camera can sit from the pivot along dir before it touches something. */
  private clear(from: Vector3, dir: Vector3, max: number): number {
    let best = max;
    for (let i = 0; i < 5; i++) {
      _p.copy(from);
      if (i === 1) _p.addScaledVector(_r, C.collideR);
      else if (i === 2) _p.addScaledVector(_r, -C.collideR);
      else if (i === 3) _p.y += C.collideR;
      else if (i === 4) _p.y -= C.collideR;
      if (this.physics.raycast(_p, dir, max + C.collideR, Mask.Static, this.hit)) best = Math.min(best, Math.max(0.04, this.hit.dist - C.collideR));
    }
    return best;
  }

  update(time: TimeState, runner: Runner, yaw: number, pitch: number): void {
    const dt = time.realDt;
    const cam = this.camera;
    this.t += dt;
    this.shakeT = Math.max(0, this.shakeT - dt * 2.4);
    this.kick = damp(this.kick, 0, 9, dt);
    if (this.mode === 'last' || this.mode === 'down') {
      this.orbit(dt);
      return;
    }
    if (this.mode === 'title') return;
    const burn = time.burn;
    const dive = runner.state === 'dive' || runner.state === 'slide' ? 1 : 0;
    const up = dive ? C.diveUp : C.up;
    _w.copy(runner.pos);
    // In a dive, follow the body itself rather than the feet.
    if (dive) _w.set(runner.chest.x, runner.pos.y, runner.chest.z);
    this.pivot.x = damp(this.pivot.x, _w.x, C.follow, dt);
    this.pivot.z = damp(this.pivot.z, _w.z, C.follow, dt);
    this.pivot.y = damp(this.pivot.y, _w.y + up, C.followY, dt);

    const p = clamp(pitch + this.kick, C.pitchMin, C.pitchMax);
    _q.setFromAxisAngle(Y, yaw + Math.PI);
    cam.quaternion.setFromAxisAngle(X, p).premultiply(_q);
    _f.set(0, 0, -1).applyQuaternion(cam.quaternion);
    _r.set(1, 0, 0).applyQuaternion(cam.quaternion);

    // Shoulder: slide the pivot sideways as far as the wall allows, then pull back.
    // With no room to pull back, step out further to the side instead: the shot stays clear of the Runner's hood.
    const near = dive ? C.tightDive : C.tightDist;
    const close = clamp((near - this.dist) / (near - 0.4), 0, 1);
    const wantSide = C.side * (1 + 0.15 * burn) + close * C.tightSide;
    _w.copy(_r);
    const room = this.clear(this.pivot, _w, wantSide);
    this.side = damp(this.side, room, room < this.side ? 40 : 8, dt);
    _p.set(0, 0, 0);
    const base = new3.copy(this.pivot).addScaledVector(_r, this.side);
    const want = lerp(lerp(C.dist, C.burnDist, burn), C.diveDist, dive) * (1 - 0.12 * Math.max(0, p));
    _w.copy(_f).negate();
    const free = this.clear(base, _w, want);
    this.dist = free < this.dist ? damp(this.dist, free, 45, dt) : damp(this.dist, free, 6, dt);
    this.dist = Math.min(this.dist, free + 0.02);
    cam.position.copy(base).addScaledVector(_f, -this.dist);

    // No room behind: rise over the shoulder, so the Runner's back does not fill the picture.
    const tight = close * (dive ? C.tightDiveLift : C.tightLift);
    let lift = 0;
    if (tight > 0.01) lift = Math.min(tight, this.physics.raycast(cam.position, Y, tight + C.collideR, Mask.Static, this.hit) ? Math.max(0, this.hit.dist - C.collideR) : tight);
    this.rise = damp(this.rise, lift, 9, dt);
    cam.position.y += this.rise;

    // Backed against a wall in a dive or a slide, sink with the Runner: they never drop out of the bottom of the picture.
    let sink = 0;
    if (dive) {
      const flat = Math.hypot(runner.chest.x - cam.position.x, runner.chest.z - cam.position.z);
      const low = Math.max(runner.pos.y + C.diveFloor, runner.chest.y + flat * Math.tan(this.fov * (Math.PI / 360) * C.diveFrame - p));
      sink = Math.max(0, cam.position.y - low) * (1 - close);
    }
    this.sink = damp(this.sink, sink, sink > this.sink ? 14 : 5, dt);
    cam.position.y -= this.sink;

    // Roll into a sideways dive.
    const lateral = dive ? runner.diveDir.x * _r.x + runner.diveDir.z * _r.z : 0;
    this.roll = damp(this.roll, -lateral * C.diveRoll * (0.4 + 0.6 * burn), 5, dt);
    const s = this.shakeT * this.shakeT * C.shake * this.shakeScale;
    const n = time.real * 31;
    _q.setFromAxisAngle(Z, this.roll + s * Math.sin(n * 1.3) * 0.8);
    cam.quaternion.multiply(_q);
    if (s > 0) {
      _q.setFromAxisAngle(X, s * Math.sin(n * 1.7 + 1.1));
      cam.quaternion.multiply(_q);
      _q.setFromAxisAngle(Y, s * Math.sin(n * 1.1 + 2.3));
      cam.quaternion.multiply(_q);
    }
    const fov = lerp(lerp(C.fov, C.burnFov, burn), C.diveFov, dive);
    this.setFov(damp(this.fov, fov, 7, dt));
    this.dof = damp(this.dof, 0, 8, dt);
    if (this.back < 1) {
      this.back = Math.min(1, this.back + dt / 0.45);
      const k = smooth(this.back);
      cam.position.lerpVectors(this.fromP, cam.position, k);
      _q.copy(this.fromQ).slerp(cam.quaternion, k);
      cam.quaternion.copy(_q);
    }
  }

  /** Free distance from the subject towards the lens at this angle; leaves the direction in _w. */
  private room(angle: number, d: number): number {
    _w.set(Math.sin(angle), this.lift / d, Math.cos(angle)).normalize();
    _r.crossVectors(Y, _w).normalize();
    // Measured from above the floor: somebody lying down is no reason to go in close.
    _c.copy(this.focus);
    _c.y += 0.35;
    return this.clear(_c, _w, d);
  }

  private orbit(dt: number): void {
    const cam = this.camera;
    const s = this.subject?.();
    if (s) {
      this.focus.x = damp(this.focus.x, s.x, 9, dt);
      this.focus.y = damp(this.focus.y, s.y, 7, dt);
      this.focus.z = damp(this.focus.z, s.z, 9, dt);
    }
    const down = this.mode === 'down';
    this.angle += dt * (down ? 0.22 : 0.62) * this.turn;
    const d = down ? 3.4 : lerp(4.4, 3.1, smooth(this.t / 2));
    this.lift = damp(this.lift, down ? 1.5 : 0.75, 1.6, dt);
    let free = this.room(this.angle, d);
    if (free < ROOMY) {
      // A wall in the way: swing round to the nearest side with space, and drift on in that direction.
      let to = this.angle;
      let most = free;
      for (let k = 1; k <= 9 && most < ROOMY; k++) for (const side of [this.turn, -this.turn]) {
        const r = this.room(this.angle + side * k * 0.35, d);
        if (r > most + 0.15) { most = r; to = this.angle + side * k * 0.35; }
      }
      if (to !== this.angle) this.turn = to > this.angle ? 1 : -1;
      this.angle = this.t < 0.05 ? to : damp(this.angle, to, 4.5, dt);
      free = this.room(this.angle, d);
    }
    this.dist = damp(this.dist, free, free < this.dist ? 14 : 3, dt);
    _p.copy(_c).addScaledVector(_w, Math.min(this.dist, free));
    const k = smooth(clamp(this.t / 0.5, 0, 1));
    cam.position.lerp(_p, damp(0, 1, 5 + 20 * k, dt));
    new3.copy(this.focus);
    new3.y += 0.1;
    look(cam, new3, damp(0, 1, 7 + 14 * k, dt));
    this.setFov(damp(this.fov, down ? 40 : 36, 3, dt));
    this.dof = damp(this.dof, 1, 4, dt);
  }

  /** Slow drift in front of the Runner for the title screen. */
  title(time: number, pos: Vector3, yaw: number): void {
    this.mode = 'title';
    const a = yaw + 0.62 + Math.sin(time * 0.09) * 0.2;
    const d = 2.9 + Math.sin(time * 0.07) * 0.25;
    this.camera.position.set(pos.x + Math.sin(a) * d, pos.y + 1.02 + Math.sin(time * 0.11) * 0.12, pos.z + Math.cos(a) * d);
    new3.set(pos.x + Math.sin(yaw + 1.57) * -0.95, pos.y + 1.22, pos.z + Math.cos(yaw + 1.57) * -0.95);
    look(this.camera, new3, 1);
    this.setFov(40);
    this.dof = 0.7;
  }

  private setFov(v: number): void {
    this.fov = v;
    if (Math.abs(this.camera.fov - v) > 0.01) {
      this.camera.fov = v;
      this.camera.updateProjectionMatrix();
    }
  }
}
const new3 = new Vector3();
const _c = new Vector3();
/** Closer than this and a finishing shot is all jacket. */
const ROOMY = 2.3;
const _lq = new Quaternion();
const _lf = new Vector3();
/** Turn a camera towards a point by a fraction. */
function look(cam: PerspectiveCamera, at: Vector3, k: number): void {
  _lf.subVectors(at, cam.position);
  const yaw = Math.atan2(_lf.x, _lf.z);
  const pitch = Math.atan2(_lf.y, Math.hypot(_lf.x, _lf.z));
  _lq.setFromAxisAngle(Y, yaw + Math.PI);
  _q.setFromAxisAngle(X, pitch).premultiply(_lq);
  cam.quaternion.slerp(_q, clamp(k, 0, 1));
}
