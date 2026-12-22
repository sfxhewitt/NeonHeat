/** Places worth standing: cover with its firing positions, open spots for a moving fight, and perches for snipers. */
import { Mask, type LevelData } from '../core/contracts';
import { clamp } from '../core/math';
import { CFG } from './config';
import { T, type Ctx, type Foe } from './foe';

export interface CoverSpot {
  x: number; y: number; z: number;
  /** Towards the threat side. */
  dx: number; dz: number;
  low: boolean;
  /** Where to lean out to; for low cover, standing up where you are. */
  peeks: { x: number; y: number; z: number }[];
  owner: number; // enemy id, 0 = free
}

const STAND = 1.45;

export class Covers {
  list: CoverSpot[] = [];
  private ready = false;
  private level: LevelData | null = null;

  load(level: LevelData): void {
    this.level = level;
    this.list = [];
    this.ready = false;
  }

  /** Needs the physics world, so it waits for the first moment somebody wants cover. */
  private prepare(c: Ctx): void {
    this.ready = true;
    const { nav, physics } = c;
    for (const p of this.level?.covers ?? []) {
      if (!nav.nearest(p.pos[0], p.pos[1], p.pos[2], T.a, 0.6, 0.8)) continue;
      const l = Math.hypot(p.dir[0], p.dir[2]) || 1;
      const s: CoverSpot = { x: T.a.x, y: p.pos[1], z: T.a.z, dx: p.dir[0] / l, dz: p.dir[2] / l, low: p.height === 'low', peeks: [], owner: 0 };
      if (s.low) s.peeks.push({ x: s.x, y: s.y, z: s.z });
      else {
        for (const side of [1, -1]) for (const off of [0.6, 0.8, 1, 1.25, 1.5]) {
          const ox = s.dz * side * off, oz = -s.dx * side * off;
          T.b.set(s.x, s.y, s.z);
          if (nav.reachFrom(T.b, ox, oz) < 1) break;
          T.c.set(s.x + ox, s.y + STAND, s.z + oz);
          T.d.set(s.dx, 0, s.dz);
          if (physics.raycast(T.c, T.d, 3, Mask.Static, T.hit)) continue;
          // A hand's breadth more, so the shoulder clears the corner as well.
          const more = off + 0.12, ok = nav.reachFrom(T.b, s.dz * side * more, -s.dx * side * more) >= 1;
          s.peeks.push({ x: s.x + s.dz * side * (ok ? more : off), y: s.y, z: s.z - s.dx * side * (ok ? more : off) });
          break;
        }
        if (!s.peeks.length) s.peeks.push({ x: s.x, y: s.y, z: s.z });
      }
      this.list.push(s);
    }
  }

  release(f: Foe): void {
    const s = this.list[f.cover];
    if (s && s.owner === f.id) s.owner = 0;
    if (f.cover >= 0) f.lastCover = f.cover;
    f.cover = -1;
  }
  take(f: Foe, i: number): void {
    this.release(f);
    f.cover = i;
    this.list[i]!.owner = f.id;
  }
  of(f: Foe): CoverSpot | null {
    return this.list[f.cover] ?? null;
  }

  /** Does this cover stand between its owner and the Runner? */
  shields(c: Ctx, s: CoverSpot): boolean {
    const x = c.hero.pos.x - s.x, z = c.hero.pos.z - s.z, d = Math.hypot(x, z);
    return d > 1.6 && (x * s.dx + z * s.dz) / d > (s.low ? 0.42 : 0.5) && c.hero.pos.y - s.y < 2.2 + d * 0.12;
  }

  /** Can someone leaning out at peek k see the Runner? */
  private peekSees(c: Ctx, s: CoverSpot, k: number): boolean {
    const p = s.peeks[k]!;
    return sight(c, p.x, p.y + STAND, p.z);
  }
  /** The first firing position that has a line to the Runner, or -1. */
  bestPeek(c: Ctx, f: Foe): number {
    const s = this.of(f);
    if (!s) return -1;
    if (s.peeks.length === 1) return this.peekSees(c, s, 0) ? 0 : -1;
    // Of two sides, try the one nearer the Runner first.
    const side = (c.hero.pos.x - s.x) * s.dz - (c.hero.pos.z - s.z) * s.dx;
    const first = side * ((s.peeks[0]!.x - s.x) * s.dz - (s.peeks[0]!.z - s.z) * s.dx) >= 0 ? 0 : 1;
    if (this.peekSees(c, s, first)) return first;
    return this.peekSees(c, s, 1 - first) ? 1 - first : -1;
  }

  /** The best free cover to fight from at about `want` metres, or -1. Ground rules first, line of sight for the short list only. */
  choose(c: Ctx, f: Foe, want: number): number {
    if (!this.ready) this.prepare(c);
    const { hero, squad } = c, [near, , far] = f.cfg.range;
    let b0 = -1, b1 = -1, b2 = -1, s0 = -9, s1 = -9, s2 = -9;
    for (let i = 0; i < this.list.length; i++) {
      const s = this.list[i]!;
      if ((s.owner && s.owner !== f.id) || (i === f.lastCover && f.role !== 'none')) continue;
      const hx = hero.pos.x - s.x, hz = hero.pos.z - s.z, dh = Math.hypot(hx, hz);
      if (dh < Math.max(2.6, near * 0.75) || dh > far * 1.15 || !this.shields(c, s)) continue;
      const ds = Math.hypot(s.x - f.pos.x, s.z - f.pos.z) + Math.abs(s.y - f.pos.y) * 3;
      if (ds > 20) continue;
      let v = 1.1 - (Math.abs(dh - want) / (far - near)) * 1.7 - ds * 0.055;
      v += ((hx * s.dx + hz * s.dz) / dh) * 0.35;
      if (i === f.lastCover) v -= 0.8;
      if (f.role === 'flank') v += squad.flankOf(c, f, s.x, s.z) * 1.6 * f.fac.flank;
      else if (squad.inView(c, s.x, s.z)) v += 0.35;
      if (f.type === 'sniper') v += clamp(s.y - hero.pos.y, 0, 4) * 0.4;
      v -= this.crowd(c, f, s.x, s.z) * 0.8;
      if (passes(f.pos.x, f.pos.z, s.x, s.z, hero.pos.x, hero.pos.z) < 2.6) v -= 1.2;
      v += c.rng.range(0, 0.3);
      if (v > s0) { b2 = b1; s2 = s1; b1 = b0; s1 = s0; b0 = i; s0 = v; } else if (v > s1) { b2 = b1; s2 = s1; b1 = i; s1 = v; } else if (v > s2) { b2 = i; s2 = v; }
    }
    let best = -1, top = -9;
    for (let n = 0; n < 3; n++) {
      const i = n === 0 ? b0 : n === 1 ? b1 : b2;
      if (i < 0) break;
      const s = this.list[i]!;
      for (let k = 0; k < s.peeks.length; k++) if (this.peekSees(c, s, k)) {
        const v = (n === 0 ? s0 : n === 1 ? s1 : s2) + this.spectacle(c, s.peeks[k]!.x, s.peeks[k]!.y, s.peeks[k]!.z);
        if (v > top) { top = v; best = i; }
        break;
      }
    }
    return best;
  }

  /**
   * What happens to somebody who is shot standing there? They leave in a straight line away from the Runner: through a
   * window is best, into the furniture is good, an open lane is fine, and flat against a wall is a waste of a good body.
   */
  private spectacle(c: Ctx, x: number, y: number, z: number): number {
    const from = T.a.set(x, y + 1.15, z), dir = T.b.set(x - c.hero.pos.x, 0, z - c.hero.pos.z), S = CFG.squad.spectacle;
    if (dir.lengthSq() < 0.01) return 0;
    dir.normalize();
    if (!c.physics.raycast(from, dir, 8, Mask.World, T.hit)) return S.lane;
    const { ref, dist } = T.hit;
    return ref.kind === 'glass' ? S.glass : ref.kind === 'prop' ? S.prop : dist > 3 ? S.wall : dist < 1.4 ? S.pinned : 0;
  }

  /** Others standing near, or heading for, a place. */
  crowd(c: Ctx, f: Foe, x: number, z: number): number {
    let n = 0;
    const r = CFG.squad.spacing;
    for (const o of c.foes) {
      if (o === f || !o.up || o.type === 'drone') continue;
      const ox = o.hasGoal ? o.goal.x : o.pos.x, oz = o.hasGoal ? o.goal.z : o.pos.z, d = Math.hypot(ox - x, oz - z);
      if (d < r) n += 1 - (d / r) * 0.6;
    }
    return n;
  }

  /**
   * A spot in the open with a line to the Runner, about `want` away, a few steps from here. `high` favours height
   * (perches). Writes T.e and returns whether it found one.
   */
  open(c: Ctx, f: Foe, want: number, minStep: number, maxStep: number, high = 0): boolean {
    const { spots } = c.nav, { hero, squad } = c, [near, , far] = f.cfg.range;
    if (!spots.length) return false;
    let tries = 0;
    let bestV = -1e9;
    // Two passes over the best few: rank everything cheaply, then test sight from the top down.
    ranked.length = 0;
    for (let i = 0; i < spots.length; i++) {
      const s = spots[i]!, ds = Math.hypot(s.x - f.pos.x, s.z - f.pos.z) + Math.abs(s.y - f.pos.y) * 2.5;
      if (ds < minStep || ds > maxStep || s.room < 0.3) continue;
      const hx = hero.pos.x - s.x, hz = hero.pos.z - s.z, dh = Math.hypot(hx, hz);
      if (dh < near || dh > far * 1.2) continue;
      let v = -Math.abs(dh - want) * 0.16 - ds * 0.05 + Math.min(s.room, 1.2) * 0.25 + high * (s.y - hero.pos.y) * 0.45 + c.rng.range(0, 0.5);
      if (f.role === 'flank') v += squad.flankOf(c, f, s.x, s.z) * 1.4;
      else if (squad.inView(c, s.x, s.z)) v += 0.3;
      if (v < bestV - 1.2) continue;
      if (passes(f.pos.x, f.pos.z, s.x, s.z, hero.pos.x, hero.pos.z) < 2.2) v -= 1.5;
      v -= this.crowd(c, f, s.x, s.z) * 0.7;
      bestV = Math.max(bestV, v);
      ranked.push(i);
      score[i] = v;
    }
    ranked.sort(byScore);
    let found = 0, top = -1e9;
    // A marksman lives by the view, so he looks harder for one.
    const most = f.type === 'sniper' ? 20 : 7;
    for (const i of ranked) {
      if (++tries > most || found >= 3) break;
      const s = spots[i]!;
      if (!sight(c, s.x, s.y + STAND, s.z)) continue;
      found++;
      const v = score[i]! + this.spectacle(c, s.x, s.y, s.z);
      if (v > top) { top = v; T.e.set(s.x, s.y, s.z); }
    }
    return found > 0;
  }

  /** No view from anywhere, and the Runner is on another floor: stay on this one and stand well back, where a view will open up. */
  back(c: Ctx, f: Foe): boolean {
    const { spots } = c.nav, { hero } = c;
    let best = -1e9;
    for (const s of spots) {
      if (Math.abs(s.y - f.pos.y) > 0.6 || s.room < 0.3) continue;
      const own = Math.hypot(s.x - f.pos.x, s.z - f.pos.z);
      if (own > 24) continue;
      const off = Math.hypot(hero.pos.x - s.x, hero.pos.z - s.z);
      let v = Math.min(off, 16) - own * 0.15 - this.crowd(c, f, s.x, s.z) * 1.5;
      if (v + 30 <= best) continue;
      // Closer than he would like, but with a view over the rail: better than any amount of distance.
      if (sight(c, s.x, s.y + STAND, s.z)) v += 30;
      if (v <= best) continue;
      if (!c.nav.path(f.pos, T.a.set(s.x, s.y, s.z), f.path) || f.path.partial) continue;
      best = v;
      T.e.set(s.x, s.y, s.z);
    }
    return best > -1e9;
  }
}
const ranked: number[] = [];
const score: number[] = [];
const byScore = (a: number, b: number): number => score[b]! - score[a]!;

/** Clear view from a point to the Runner's chest: walls block it, glass and furniture do not. */
export function sight(c: Ctx, x: number, y: number, z: number): boolean {
  const from = T.a.set(x, y, z), dir = T.b.copy(c.hero.chest).sub(from), d = dir.length();
  if (d < 0.3) return true;
  dir.multiplyScalar(1 / d);
  return !c.physics.raycast(from, dir, d - 0.2, Mask.Static, T.hit);
}

/** Closest the straight walk a -> b comes to p. */
export function passes(ax: number, az: number, bx: number, bz: number, px: number, pz: number): number {
  const ux = bx - ax, uz = bz - az, l = ux * ux + uz * uz;
  const t = l > 1e-6 ? clamp(((px - ax) * ux + (pz - az) * uz) / l, 0, 1) : 0;
  return Math.hypot(ax + ux * t - px, az + uz * t - pz);
}
