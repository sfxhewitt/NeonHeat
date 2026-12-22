/**
 * Aiming for thumbs. The camera is the aim; this adds the help: friction and pull near a foe, auto-fire when the
 * reticle rests on one, and direct touch: whoever is under a finger becomes the target.
 */
import { Matrix4, Vector3, type PerspectiveCamera } from 'three';
import feel from '../../content/feel.json';
import type { AiApi, Enemy, InputFrame, PhysicsApi, Ragdoll, RayHit, Settings, TimeState } from '../core/contracts';
import { Mask } from '../core/contracts';
import { angleDelta, clamp } from '../core/math';

const A = feel.aim;
/** Bones a finger or reticle can choose between: head, chest, belly, hips, thighs, shins, hands. */
const PICK_BONES = [5, 3, 2, 0, 14, 18, 15, 19, 9, 13];
const _v = new Vector3();
const _p = new Vector3();
const _vp = new Matrix4();

export interface AimTarget {
  kind: 'foe' | 'body' | 'point';
  id: number;
  bone: number;
  point: Vector3;
}
const target = (): AimTarget => ({ kind: 'point', id: -1, bone: 3, point: new Vector3() });

export class Aim {
  /** Camera angles the player steers. */
  yaw = 0;
  pitch = -0.05;
  /** Where the guns point. */
  readonly point = new Vector3();
  /** What the reticle rests on. */
  readonly reticle = target();
  onTarget = false;
  /** A foe or body chosen by touch: keeps the guns on it for a moment after the finger lifts. */
  readonly touch = target();
  touchT = 0;
  /** Queue of touch shots still to fire. */
  pending = 0;
  painting = false;
  autoFire = false;
  private dwell = 0;
  private aspect = 2;
  private readonly los = new Map<number, { t: number; clear: boolean }>();
  private readonly hit: RayHit = { point: new Vector3(), normal: new Vector3(), dist: 0, surface: 'concrete', ref: { kind: 'static' } };
  private readonly lastDir = new Map<number, number>();
  private now = 0;

  constructor(
    private readonly physics: PhysicsApi,
    private readonly camera: PerspectiveCamera,
  ) {}

  reset(yaw: number): void {
    this.yaw = yaw;
    this.pitch = -0.06;
    this.touchT = 0;
    this.pending = 0;
    this.painting = false;
    this.los.clear();
    this.lastDir.clear();
  }

  private project(p: Vector3, out: Vector3): boolean {
    out.copy(p).applyMatrix4(_vp);
    return out.z < 1 && out.z > -1;
  }

  private refreshMatrix(): void {
    this.camera.updateMatrixWorld();
    _vp.multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse);
    this.aspect = this.camera.aspect;
  }

  /** Nearest pickable bone of a pose to a screen point. Returns the distance in "screen heights / 2". */
  private nearestBone(pose: Float32Array, x: number, y: number): { bone: number; d: number } {
    let best = 1e9;
    let bone = 3;
    for (const b of PICK_BONES) {
      _v.set(pose[b * 3]!, pose[b * 3 + 1]! + (b === 5 ? 0.1 : 0), pose[b * 3 + 2]!);
      if (!this.project(_v, _p)) continue;
      const d = Math.hypot((_p.x - x) * this.aspect, _p.y - y) * (b === 5 ? 0.92 : 1);
      if (d < best) {
        best = d;
        bone = b;
      }
    }
    return { bone, d: best };
  }

  /** What is under a screen point? Living foes first, then bodies in the air (or any body, in Slowburn). */
  find(ai: AiApi, x: number, y: number, tol: number, burn: number, out: AimTarget): boolean {
    let best = tol;
    let ok = false;
    for (const e of ai.enemies) {
      if (!e.present) continue;
      const body = e.ragdoll;
      if (!e.alive && !(body && (burn > 0.25 || body.airborne))) continue;
      const cam = this.camera.position.distanceTo(e.chest);
      if (cam > A.range) continue;
      const r = e.model === 'drone' ? this.droneDist(e, x, y) : this.nearestBone(e.pose.p, x, y);
      // Living foes win ties with bodies on the floor.
      const d = r.d + (e.alive ? 0 : 0.035);
      if (d >= best || !this.visible(e)) continue;
      best = d;
      ok = true;
      out.kind = e.alive ? 'foe' : 'body';
      out.id = e.id;
      out.bone = r.bone;
      this.locate(e, r.bone, out.point);
    }
    return ok;
  }

  private droneDist(e: Enemy, x: number, y: number): { bone: number; d: number } {
    if (!this.project(e.chest, _p)) return { bone: 0, d: 1e9 };
    return { bone: 0, d: Math.hypot((_p.x - x) * this.aspect, _p.y - y) };
  }

  private locate(e: Enemy, bone: number, out: Vector3): void {
    if (e.model === 'drone') out.copy(e.chest);
    else {
      const p = e.pose.p;
      out.set(p[bone * 3]!, p[bone * 3 + 1]! + (bone === 5 ? 0.09 : 0), p[bone * 3 + 2]!);
    }
  }

  /** Line of sight, cached for a tenth of a second per foe. */
  private visible(e: Enemy): boolean {
    let c = this.los.get(e.id);
    if (!c) this.los.set(e.id, (c = { t: -1, clear: false }));
    if (this.now - c.t > 0.1) {
      c.t = this.now + (e.id % 5) * 0.01;
      _v.subVectors(e.chest, this.camera.position);
      const d = _v.length();
      _v.divideScalar(d || 1);
      const blocked = this.physics.raycast(this.camera.position, _v, d - 0.4, Mask.Static | Mask.Prop, this.hit);
      c.clear = !blocked || (_v.subVectors(e.head, this.camera.position), !this.physics.raycast(this.camera.position, _v.normalize(), this.camera.position.distanceTo(e.head) - 0.3, Mask.Static, this.hit));
    }
    return c.clear;
  }

  pickAt(ai: AiApi, x: number, y: number, burn: number): boolean {
    this.refreshMatrix();
    return this.find(ai, x, y, A.tapNdc * 1.1, burn, scratch);
  }

  /** Turn the camera. Runs before the camera rig moves. */
  look(input: InputFrame, s: Settings, ai: AiApi, realDt: number, firing: boolean): void {
    this.now += realDt;
    this.refreshMatrix();
    let dy = input.lookYaw;
    let dp = input.lookPitch;
    const assist = s.aimAssist * (input.device === 'mouse' ? 0 : 1);
    if (assist > 0) {
      const near = this.find(ai, 0, 0, A.assistNdc * 1.6, 0, scratch) && scratch.kind === 'foe';
      if (near) {
        const k = 1 - A.friction * assist;
        dy *= k;
        dp *= k;
        // Follow a foe that runs across the reticle, and lean gently towards it while shooting.
        _v.subVectors(scratch.point, this.camera.position);
        const wantYaw = Math.atan2(_v.x, _v.z);
        const wantPitch = Math.atan2(_v.y, Math.hypot(_v.x, _v.z));
        const last = this.lastDir.get(scratch.id);
        if (last !== undefined) this.yaw += clamp(angleDelta(last, wantYaw), -0.06, 0.06) * A.track * assist * (firing ? 1 : 0.5);
        this.lastDir.clear();
        this.lastDir.set(scratch.id, wantYaw);
        if (firing) {
          const g = 1 - Math.exp(-A.pull * assist * realDt);
          this.yaw += angleDelta(this.yaw, wantYaw) * g;
          this.pitch += (wantPitch - this.pitch) * g;
        }
      } else this.lastDir.clear();
    }
    // Looking right turns clockwise seen from above, which is a smaller yaw (left is +X at yaw 0).
    this.yaw -= dy;
    this.pitch = clamp(this.pitch + dp, feel.camera.pitchMin, feel.camera.pitchMax);
  }

  /** Decide what the guns point at and whether they should be firing. */
  update(input: InputFrame, s: Settings, ai: AiApi, bodies: readonly Ragdoll[], time: TimeState, burst: number): void {
    this.refreshMatrix();
    const cam = this.camera;
    const burn = time.burn;
    void bodies;
    // Reticle ray.
    _v.set(0, 0, -1).applyQuaternion(cam.quaternion);
    const hit = this.physics.raycast(cam.position, _v, 120, Mask.World, this.hit);
    this.reticle.kind = 'point';
    this.reticle.id = -1;
    this.reticle.point.copy(cam.position).addScaledVector(_v, hit ? Math.max(this.hit.dist, 1.5) : 60);
    const tol = A.autoFireNdc * (input.device === 'mouse' ? 0.35 : 1);
    this.onTarget = this.find(ai, 0, 0, tol, burn, scratch);
    if (this.onTarget) {
      this.reticle.kind = scratch.kind;
      this.reticle.id = scratch.id;
      this.reticle.bone = scratch.bone;
      this.reticle.point.copy(scratch.point);
      this.dwell += time.realDt;
    } else this.dwell = 0;
    this.autoFire = s.autoFire && input.device !== 'mouse' && this.onTarget && this.dwell > A.autoFireDelay;

    // Direct touch.
    this.painting = false;
    if (input.paint) {
      if (this.find(ai, input.paint.x, input.paint.y, A.tapNdc * 1.35, Math.max(burn, 0.3), this.touch)) {
        this.touchT = A.tapHold;
        this.painting = true;
      } else if (this.touchT > 0 && this.touch.kind !== 'point') {
        this.painting = true;
        this.touchT = A.tapHold;
      } else {
        this.worldPoint(input.paint.x, input.paint.y, this.touch);
        this.touchT = A.tapHold;
        this.painting = true;
      }
    }
    for (const t of input.taps) {
      if (!this.find(ai, t.x, t.y, A.tapNdc, Math.max(burn, 0.3), this.touch)) this.worldPoint(t.x, t.y, this.touch);
      this.touchT = A.tapHold;
      this.pending = Math.min(this.pending + burst, burst * 4);
    }
    if (this.touchT > 0) {
      this.touchT -= time.realDt;
      if (this.touch.kind !== 'point') {
        const e = ai.enemies.find((x) => x.id === this.touch.id && x.present);
        if (e) {
          this.locate(e, this.touch.bone, this.touch.point);
          if (!e.alive) this.touch.kind = 'body';
        } else this.touch.kind = 'point';
      }
      this.point.copy(this.touch.point);
    } else {
      this.pending = 0;
      this.point.copy(this.reticle.point);
    }
  }

  private worldPoint(x: number, y: number, out: AimTarget): void {
    _p.set(x, y, 0.5).unproject(this.camera).sub(this.camera.position).normalize();
    const h = this.physics.raycast(this.camera.position, _p, 80, Mask.World, this.hit);
    out.kind = 'point';
    out.id = -1;
    out.point.copy(this.camera.position).addScaledVector(_p, h ? this.hit.dist : 40);
  }
}
const scratch = target();
