/** Pooled point lights: muzzle flashes, explosions, fires. The brightest few near the camera reach the shaders. */
import { Vector3, type Vector4 } from 'three';
import type { DynamicLights, Vec3Tuple } from '../core/contracts';

interface Flash {
  pos: Vector3;
  r: number;
  g: number;
  b: number;
  intensity: number;
  range: number;
  life: number;
  age: number;
}
export interface HeldLight {
  pos: Vector3;
  color: Vec3Tuple;
  intensity: number;
  range: number;
  on: boolean;
}

export class LightPool implements DynamicLights {
  private readonly flashes: Flash[] = [];
  private readonly held: HeldLight[] = [];
  private readonly spare: HeldLight[] = [];
  private readonly score: Float32Array;
  private readonly pick: Int32Array;
  private next = 0;

  constructor(private readonly max: number, pool = 28) {
    for (let i = 0; i < pool; i++) this.flashes.push({ pos: new Vector3(), r: 0, g: 0, b: 0, intensity: 0, range: 1, life: 0, age: 1 });
    this.score = new Float32Array(max);
    this.pick = new Int32Array(max);
  }

  flash(pos: Vector3, color: Vec3Tuple, intensity: number, range: number, life: number): void {
    // Take a finished one, else the one closest to its end.
    let best = this.next;
    let left = Infinity;
    for (let i = 0; i < this.flashes.length; i++) {
      const j = (this.next + i) % this.flashes.length;
      const f = this.flashes[j]!;
      const l = f.life - f.age;
      if (l < left) {
        left = l;
        best = j;
        if (l <= 0) break;
      }
    }
    this.next = (best + 1) % this.flashes.length;
    const f = this.flashes[best]!;
    f.pos.copy(pos);
    f.r = color[0];
    f.g = color[1];
    f.b = color[2];
    f.intensity = intensity;
    f.range = Math.max(range, 0.1);
    f.life = Math.max(life, 0.001);
    f.age = 0;
  }
  acquire(): HeldLight {
    const h = this.spare.pop() ?? { pos: new Vector3(), color: [1, 1, 1] as Vec3Tuple, intensity: 0, range: 5, on: true };
    h.on = true;
    this.held.push(h);
    return h;
  }
  release(h: object): void {
    const i = this.held.indexOf(h as HeldLight);
    if (i >= 0) {
      this.held[i]!.on = false;
      this.spare.push(this.held.splice(i, 1)[0]!);
    }
  }
  clear(): void {
    for (const f of this.flashes) f.age = f.life = 0;
  }

  update(worldDt: number): void {
    for (const f of this.flashes) if (f.age < f.life) f.age += worldDt;
  }

  private readonly eye = new Vector3();
  private readonly look = new Vector3();
  private count = 0;
  /** Insertion into a short sorted list: the few most important lights win. */
  private consider(i: number, p: Vector3, power: number, range: number, max: number): void {
    const dx = p.x - this.eye.x, dy = p.y - this.eye.y, dz = p.z - this.eye.z;
    const d = Math.sqrt(dx * dx + dy * dy + dz * dz);
    // Nothing it lights can be on screen.
    if (dx * this.look.x + dy * this.look.y + dz * this.look.z < -range) return;
    const s = (power * range) / (1 + Math.max(0, d - range * 0.5) * 0.35);
    if (s <= 1e-4) return;
    let at: number;
    if (this.count < max) at = this.count++;
    else if (s > this.score[max - 1]!) at = max - 1;
    else return;
    while (at > 0 && this.score[at - 1]! < s) {
      this.score[at] = this.score[at - 1]!;
      this.pick[at] = this.pick[at - 1]!;
      at--;
    }
    this.score[at] = s;
    this.pick[at] = i;
  }

  /** Fill the shader arrays with the lights that matter most from here. Returns how many. */
  write(eye: Vector3, forward: Vector3, pos: Vector4[], col: Vector4[]): number {
    const max = Math.min(this.max, pos.length);
    const nf = this.flashes.length;
    this.eye.copy(eye);
    this.look.copy(forward);
    this.count = 0;
    for (let i = 0; i < nf; i++) {
      const f = this.flashes[i]!;
      if (f.age >= f.life) continue;
      const k = 1 - f.age / f.life;
      this.consider(i, f.pos, f.intensity * k * k * Math.max(f.r, f.g, f.b), f.range, max);
    }
    for (let i = 0; i < this.held.length; i++) {
      const h = this.held[i]!;
      if (h.on && h.intensity > 0) this.consider(nf + i, h.pos, h.intensity * Math.max(h.color[0], h.color[1], h.color[2]), h.range, max);
    }
    for (let i = 0; i < this.count; i++) {
      const j = this.pick[i]!;
      if (j < nf) {
        const f = this.flashes[j]!;
        const k = 1 - f.age / f.life;
        const v = f.intensity * k * k;
        pos[i]!.set(f.pos.x, f.pos.y, f.pos.z, 1 / (f.range * f.range));
        col[i]!.set(f.r * v, f.g * v, f.b * v, 0.12);
      } else {
        const h = this.held[j - nf]!;
        const r = Math.max(h.range, 0.1);
        pos[i]!.set(h.pos.x, h.pos.y, h.pos.z, 1 / (r * r));
        col[i]!.set(h.color[0] * h.intensity, h.color[1] * h.intensity, h.color[2] * h.intensity, 0.12);
      }
    }
    return this.count;
  }
}
