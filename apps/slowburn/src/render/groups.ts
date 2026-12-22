/** The three animated light groups and the neon signs that feed them. Pure functions first, so they can be tested. */
import { DataTexture, NearestFilter, RGBAFormat, FloatType, type BufferGeometry, type Vector3, type Vector4 } from 'three';
import type { LevelData, LightGroup } from '../core/contracts';
import { clamp01, lerp } from '../core/math';
import { CFG } from './config';

const fract = (x: number): number => x - Math.floor(x);
/** Same hash as the shaders use, so a sign and the light it throws can stutter together. */
export const hash1 = (p: number): number => {
  let x = fract(p * 0.1031);
  x *= x + 33.33;
  x *= x + x;
  return fract(x);
};

/** Brightness of a group at world time t. `beat` is the music's decaying pulse. */
export function groupLevel(g: LightGroup, t: number, beat: number): number {
  const s = g.speed || 1;
  switch (g.mode) {
    case 'steady':
      return g.max;
    case 'pulse':
      return lerp(g.min, g.max, 0.5 + 0.5 * Math.sin(t * s * Math.PI * 2 + g.channel));
    case 'beat':
      return lerp(g.min, g.max, clamp01(beat));
    case 'flicker': {
      // Long steady spells with a faint mains buzz, then a stutter.
      const u = t * s + g.channel * 13.7;
      const spell = hash1(Math.floor(u * 0.31) + 4) * 0.55 + hash1(Math.floor(u * 1.7) + 9) * 0.45;
      if (spell < 0.62) return g.max * (0.96 + 0.04 * Math.sin(u * 75));
      return lerp(g.min, g.max, hash1(Math.floor(u * 19)) > 0.42 ? 0.45 + 0.55 * hash1(Math.floor(u * 43)) : 0);
    }
    case 'strobe': {
      // Lightning: every few seconds a train of two to four flashes, each dying fast.
      const u = t * s * 0.16 + g.channel * 0.37;
      const cell = Math.floor(u);
      const at = (u - cell) * (6.25 / s) - 0.4 - hash1(cell + 2) * 2.6;
      let v = 0;
      const n = 2 + Math.floor(hash1(cell + 5) * 3);
      let when = 0;
      for (let i = 0; i < n; i++) {
        const age = at - when;
        if (age >= 0) v = Math.max(v, Math.exp(-age * 9) * (0.45 + 0.55 * hash1(cell * 3 + i)));
        when += 0.07 + 0.16 * hash1(cell * 7 + i);
      }
      return lerp(g.min, g.max, clamp01(v));
    }
    case 'sweep':
      return lerp(g.min, g.max, 0.6 + 0.4 * clamp01(beat));
  }
}

/** Hue turned by `a` (0..1 = once round) at constant brightness. */
export function turnHue(r: number, g: number, b: number, a: number, out: Vector3): Vector3 {
  const c = Math.cos(a * Math.PI * 2);
  const s = Math.sin(a * Math.PI * 2);
  const k = (1 - c) / 3;
  const q = Math.sqrt(1 / 3) * s;
  const x = Math.max(0, (c + k) * r + (k - q) * g + (k + q) * b);
  const y = Math.max(0, (k + q) * r + (c + k) * g + (k - q) * b);
  const z = Math.max(0, (k - q) * r + (k + q) * g + (c + k) * b);
  return out.set(x, y, z);
}

const SIGNS = 256;
/** Lit or shot out, per sign, with the light its group loses when it dies. */
export class NeonTable {
  readonly texture: DataTexture;
  private readonly data = new Float32Array(SIGNS * 4).fill(1);
  private readonly alive = new Uint8Array(SIGNS).fill(1);
  private readonly dying = new Float32Array(SIGNS);
  /** Share of each group's light that a sign makes. */
  private readonly share = new Float32Array(SIGNS * 3);
  readonly gain: [number, number, number] = [1, 1, 1];

  constructor() {
    this.texture = new DataTexture(this.data, SIGNS, 1, RGBAFormat, FloatType);
    this.texture.minFilter = this.texture.magFilter = NearestFilter;
    this.texture.needsUpdate = true;
  }

  /** Add up area x brightness of every sign in an emissive mesh. */
  measure(g: BufferGeometry): void {
    const pos = g.getAttribute('position');
    const col = g.getAttribute('color');
    const grp = g.getAttribute('_grp');
    const neon = g.getAttribute('_neon');
    if (!pos || !col || !grp || !neon) return;
    const idx = g.getIndex();
    const n = idx ? idx.count : pos.count;
    for (let i = 0; i + 2 < n; i += 3) {
      const a = idx ? idx.getX(i) : i;
      const b = idx ? idx.getX(i + 1) : i + 1;
      const c = idx ? idx.getX(i + 2) : i + 2;
      const gr = Math.round(grp.getX(a));
      const id = Math.round(neon.getX(a));
      if (gr < 0 || gr > 2) continue;
      const ux = pos.getX(b) - pos.getX(a), uy = pos.getY(b) - pos.getY(a), uz = pos.getZ(b) - pos.getZ(a);
      const vx = pos.getX(c) - pos.getX(a), vy = pos.getY(c) - pos.getY(a), vz = pos.getZ(c) - pos.getZ(a);
      const area = Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) * 0.5;
      const w = area * col.getW(a) * Math.max(col.getX(a), col.getY(a), col.getZ(a));
      this.total[gr]! += w;
      if (id >= 0 && id < SIGNS) this.share[id * 3 + gr]! += w;
    }
  }
  private readonly total = new Float32Array(3);

  reset(): void {
    this.data.fill(1);
    this.alive.fill(1);
    this.dying.fill(0);
    this.share.fill(0);
    this.total.fill(0);
    this.gain[0] = this.gain[1] = this.gain[2] = 1;
    this.texture.needsUpdate = true;
  }

  set(id: number, alive: boolean): void {
    if (id < 0 || id >= SIGNS) return;
    if (alive) {
      this.alive[id] = 1;
      this.dying[id] = 0;
      if (this.data[id * 4] !== 1) {
        this.data[id * 4] = 1;
        this.texture.needsUpdate = true;
      }
    } else if (this.alive[id]) {
      this.alive[id] = 0;
      this.dying[id] = 0.42;
    }
  }

  /** A dying sign spits a few times before it goes dark. */
  update(worldDt: number): void {
    let l0 = 0, l1 = 0, l2 = 0;
    for (let i = 0; i < SIGNS; i++) {
      if (this.alive[i]) continue;
      const left = this.dying[i]!;
      let v = 0;
      if (left > 0) {
        this.dying[i] = Math.max(0, left - worldDt);
        v = hash1(Math.floor(left * 38) + i) > 0.55 ? left / 0.42 : 0.03;
      }
      if (this.data[i * 4] !== v) {
        this.data[i * 4] = v;
        this.texture.needsUpdate = true;
      }
      l0 += this.share[i * 3]! * (1 - v);
      l1 += this.share[i * 3 + 1]! * (1 - v);
      l2 += this.share[i * 3 + 2]! * (1 - v);
    }
    const k = CFG.neonLoss;
    this.gain[0] = 1 - (this.total[0]! > 0 ? (k * l0) / this.total[0]! : 0);
    this.gain[1] = 1 - (this.total[1]! > 0 ? (k * l1) / this.total[1]! : 0);
    this.gain[2] = 1 - (this.total[2]! > 0 ? (k * l2) / this.total[2]! : 0);
  }
}

/** Write this frame's group colours (light) and tints (what tied emissives are multiplied by). */
export function animateGroups(level: LevelData, t: number, beat: number, gain: readonly number[], colors: Vector3[], tints: Vector4[]): void {
  for (let i = 0; i < 3; i++) {
    colors[i]!.set(0, 0, 0);
    tints[i]!.set(1, 1, 1, 1);
  }
  for (const g of level.groups) {
    const c = colors[g.channel]!;
    const v = groupLevel(g, t, beat);
    c.set(g.color[0], g.color[1], g.color[2]);
    if (g.mode === 'sweep') {
      turnHue(g.color[0], g.color[1], g.color[2], t * 0.05 * (g.speed || 1), c);
      const m = Math.max(c.x, c.y, c.z, 1e-3);
      tints[g.channel]!.set((c.x / m) * v, (c.y / m) * v, (c.z / m) * v, 0);
    } else tints[g.channel]!.set(v, v, v, 1);
    c.multiplyScalar(v * gain[g.channel]!);
  }
}
