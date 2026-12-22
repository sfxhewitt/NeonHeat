/** Plays recipes: turns "six chips off the wall, a puff of dust and a flash" into particles in the pools. */
import { Vector3 } from 'three';
import { clamp, type Rng } from '../core/math';
import { cfg, type Layer, type Recipe } from './config';
import type { Decals } from './decals';
import type { Distort } from './distort';
import type { Env } from './env';
import type { Glows } from './glows';
import type { Pieces } from './pieces';
import type { Puffs } from './puffs';
import type { Solids } from './solids';
import type { Sparks } from './sparks';

const TAU = Math.PI * 2;
const _a = new Vector3();
const _t = new Vector3();
const _b = new Vector3();
const _v = new Vector3();
const _p = new Vector3();
const _l = new Vector3();
const UP = new Vector3(0, 1, 0);

export interface Layers {
  puffs: Puffs;
  sparks: Sparks;
  glows: Glows;
  solids: Solids;
  warps: Distort;
  decals: Decals;
  pieces: Pieces;
}

export class Burst {
  /** Of the event being played. */
  readonly pos = new Vector3();
  readonly normal = new Vector3(0, 1, 0);
  readonly dir = new Vector3(0, 0, 1);
  surface: readonly number[] = [0.3, 0.3, 0.32];
  light: readonly number[] = [1, 1, 1];
  /** Everything starts this much later. */
  wait = 0;
  /** Shortens flashes and flames (not smoke): 1 = as written. */
  haste = 1;
  /** Extra velocity all pieces share. */
  readonly carry = new Vector3();

  constructor(private readonly env: Env, private readonly l: Layers, private readonly rng: Rng) {}

  /** Resets the shared fields for a new event at pos. */
  at(pos: Vector3, normal: Vector3 | null, dir: Vector3 | null): this {
    this.pos.copy(pos);
    if (normal) this.normal.copy(normal);
    else this.normal.copy(UP);
    if (dir && dir.lengthSq() > 1e-6) this.dir.copy(dir).normalize();
    else this.dir.copy(this.normal).negate();
    this.wait = 0;
    this.haste = 1;
    this.carry.set(0, 0, 0);
    return this;
  }

  /** How many particles this event may use: fewer far away, fewer on small tiers. */
  private share(): number {
    const e = this.env;
    const d = e.eye.distanceTo(this.pos);
    return e.render.quality.particles * clamp(1.25 - d / cfg.far, 0.18, 1);
  }

  play(name: string, power = 1, scale = 1): void {
    const r: Recipe | undefined = cfg.recipes[name];
    if (!r) return;
    const share = this.share();
    const { l } = this;
    if (r.puffs) for (const s of r.puffs) this.layer(s, share, power, scale, 0);
    if (r.sparks) for (const s of r.sparks) this.layer(s, share, power, scale, 1);
    if (r.glows) for (const s of r.glows) this.layer(s, share, power, scale, 2);
    if (r.solids) for (const s of r.solids) this.layer(s, share, power, scale, 3);
    if (r.pieces) for (const s of r.pieces) this.layer(s, share, power, scale, l.pieces.families.has(s.use) ? 5 : 3, s.or);
    if (r.warps) for (const s of r.warps) this.layer(s, share, power, scale, 4);
    if (r.marks) for (const m of r.marks) l.decals.mark(cfg.marks[m.use]!, this.pos, this.normal, this.surface, scale * (m.scale ?? 1), null, this.wait + (m.wait ?? 0));
    if (r.light) {
      const q = r.light;
      _l.copy(this.pos).addScaledVector(this.normal, (q.push ?? 0.15) * Math.sqrt(scale));
      this.env.flash(_l, (q.color ?? this.light) as [number, number, number], q.power * power, q.range * Math.sqrt(scale), q.life, q.cap ?? 3);
    }
  }

  private layer(s: Layer, share: number, power: number, scale: number, kind: 0 | 1 | 2 | 3 | 4 | 5, or?: string): void {
    const { rng, l, env } = this;
    if (s.chance !== undefined && rng.next() > s.chance) return;
    const want = s.fixed ? s.n : s.n * share * clamp(0.4 + 0.6 * power, 0.3, 2.2);
    let n = Math.floor(want);
    if (rng.next() < want - n) n++;
    if (s.n >= 1 && n < 1 && (kind !== 3 || share > 0.5)) n = 1;
    if (n <= 0) return;

    switch (s.axis) {
      case 'dir': _a.copy(this.dir); break;
      case 'back': _a.copy(this.dir).negate(); break;
      case 'up': _a.copy(UP); break;
      case 'reflect': _a.copy(this.dir).addScaledVector(this.normal, -2 * this.dir.dot(this.normal)).addScaledVector(this.normal, 0.35).normalize(); break;
      case 'side': _a.crossVectors(this.dir, UP); if (_a.lengthSq() < 1e-4) _a.set(1, 0, 0); _a.normalize(); break;
      default: _a.copy(this.normal);
    }
    _t.set(Math.abs(_a.y) < 0.9 ? 0 : 1, Math.abs(_a.y) < 0.9 ? 1 : 0, 0).cross(_a).normalize();
    _b.crossVectors(_a, _t);

    const cone = s.cone ?? 0;
    const lo = Math.cos(cone);
    const sp0 = s.speed?.[0] ?? 0, sp1 = s.speed?.[1] ?? 0;
    const pace = Math.sqrt(scale) * (0.75 + 0.25 * power);
    const turn = rng.next() * TAU;
    const tint = s.tint === 'surface' ? this.surface : s.tint === 'light' ? this.light : null;
    const spec = kind === 3 && or ? or : s.use;
    for (let i = 0; i < n; i++) {
      const phi = turn + ((i + rng.next() * 0.8) / n) * TAU;
      let c: number;
      if (s.ring) c = Math.sin(cone * (0.4 + 0.6 * rng.next()));
      else c = lo + (1 - lo) * rng.next();
      const q = Math.sqrt(Math.max(0, 1 - c * c));
      const cx = Math.cos(phi) * q, cy = Math.sin(phi) * q;
      _v.set(_a.x * c + _t.x * cx + _b.x * cy, _a.y * c + _t.y * cx + _b.y * cy, _a.z * c + _t.z * cx + _b.z * cy);
      const k = (s.scale ? rng.range(s.scale[0], s.scale[1]) : 1) * scale;
      const w = this.wait + (s.wait ? rng.range(s.wait[0], s.wait[1]) : 0);
      _p.copy(this.pos).addScaledVector(_a, (s.push ?? 0) * scale);
      if (s.spread) {
        const r = s.spread * scale * Math.sqrt(rng.next()), f = rng.next() * TAU;
        _p.addScaledVector(_t, Math.cos(f) * r).addScaledVector(_b, Math.sin(f) * r);
      }
      if (s.from) _p.addScaledVector(_v, s.from * scale);
      if (kind === 2) {
        const g = cfg.glows[spec]!;
        const len = s.length ? rng.range(s.length[0], s.length[1]) * scale : 1;
        if (g.shape === 'floor' || g.shape === 'pool') l.glows.emit(g, _p.x, _p.y, _p.z, _a.x, _a.y, _a.z, k, w, tint, power, this.haste);
        else if (s.length) l.glows.emit(g, _p.x, _p.y, _p.z, _v.x * len, _v.y * len, _v.z * len, k, w, tint, power, this.haste);
        else l.glows.emit(g, _p.x, _p.y, _p.z, this.carry.x, this.carry.y, this.carry.z, k, w, tint, power, this.haste);
        continue;
      }
      const v = rng.range(sp0, sp1) * pace;
      const vx = _v.x * v + this.carry.x, vy = _v.y * v + this.carry.y + (s.lift ?? 0) * (0.5 + rng.next()), vz = _v.z * v + this.carry.z;
      if (kind === 0) l.puffs.emit(cfg.puffs[spec]!, _p.x, _p.y, _p.z, vx, vy, vz, k, w, s.tint === 'light' ? tint : null, s.tint === 'surface' ? tint : null, this.haste);
      else if (kind === 4) l.warps.emit(cfg.warps[spec]!, _p.x, _p.y, _p.z, vx, vy, vz, k, w);
      else {
        const floor = env.ground.floorBelow(_p.x + vx * 0.12, _p.y, _p.z + vz * 0.12);
        if (kind === 5) l.pieces.emit(spec, _p.x, _p.y, _p.z, vx, vy, vz, floor, w, k);
        else if (kind === 1) l.sparks.emit(cfg.sparks[spec]!, _p.x, _p.y, _p.z, vx, vy, vz, floor, w, tint, s.scale ? k / scale : 1);
        else l.solids.emit(cfg.solids[spec]!, _p.x, _p.y, _p.z, vx, vy, vz, floor, w, tint, k);
      }
    }
  }
}
