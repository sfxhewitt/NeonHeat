/**
 * Doorways and other gaps too tight for two. They are found on the routes people actually take, and worked like a
 * single-track road: one direction at a time, one body behind another, everybody else waits beside the opening, not in it.
 */
import { T, type Ctx, type Foe } from './foe';
import type { NavPath } from './nav';

/** Sideways room (for the middle of a body) below which two people cannot pass. */
const TIGHT = 0.74;
const LOOK = 9;
const STEP = 0.25;
export const MAX_DOORS = 4;

interface Door {
  /** The two mouths. Walking a -> b is direction 1. */
  ax: number; ay: number; az: number;
  bx: number; by: number; bz: number;
  flow: -1 | 0 | 1;
  users: number[]; // enemy ids inside, oldest first
  /** How long somebody has been waiting to go each way: [against, along] a -> b. */
  wait: [number, number];
}

function who(c: Ctx, id: number): Foe | null {
  for (let i = 0; i < c.foes.length; i++) if (c.foes[i]!.id === id) return c.foes[i]!;
  return null;
}

export class Doors {
  readonly list: Door[] = [];
  reset(): void {
    this.list.length = 0;
  }

  /** Notes the tight stretches on the first few metres of a route. */
  scan(c: Ctx, p: NavPath): void {
    p.doors = 0;
    let s = 0, open = -1, ox = 0, oy = 0, oz = 0, lx = 0, ly = 0, lz = 0, ls = 0;
    const close = (): void => {
      if (open >= 0 && p.doors < MAX_DOORS) {
        const k = this.find(c, ox, oy, oz, lx, ly, lz), i = p.doors++;
        p.door[i] = Math.abs(k) - 1; p.doorDir[i] = k > 0 ? 1 : -1; p.doorFrom[i] = open; p.doorTo[i] = ls;
      }
      open = -1;
    };
    for (let i = 1; i < p.n && s < LOOK; i++) {
      const x0 = p.pts[i * 3 - 3]!, y0 = p.pts[i * 3 - 2]!, z0 = p.pts[i * 3 - 1]!, dx = p.pts[i * 3]! - x0, dy = p.pts[i * 3 + 1]! - y0, dz = p.pts[i * 3 + 2]! - z0;
      const l = Math.hypot(dx, dz);
      if (l < 1e-3) continue;
      const n = Math.max(1, Math.ceil(l / STEP));
      for (let k = 0; k < n; k++) {
        const t = (k + 0.5) / n, x = x0 + dx * t, y = y0 + dy * t, z = z0 + dz * t;
        T.d.set(x, y, z);
        if (c.nav.width(T.d, dx / l, dz / l) < TIGHT) {
          if (open < 0) { open = s + l * t; ox = x; oy = y; oz = z; }
          lx = x; ly = y; lz = z; ls = s + l * t;
        } else if (open >= 0 && s + l * t - ls > 0.45) close();
      }
      s += l;
    }
    close();
  }
  /** Index + 1 of the doorway with these ends (negative when walked the other way), made if it is new. */
  private find(c: Ctx, ax: number, ay: number, az: number, bx: number, by: number, bz: number): number {
    const near = (x: number, y: number, z: number, u: number, v: number, w: number): boolean => Math.hypot(x - u, z - w) < 0.8 && Math.abs(y - v) < 0.8;
    const mx = (ax + bx) / 2, my = (ay + by) / 2, mz = (az + bz) / 2;
    for (let i = 0; i < this.list.length; i++) {
      const d = this.list[i]!;
      if (!near(mx, my, mz, (d.ax + d.bx) / 2, (d.ay + d.by) / 2, (d.az + d.bz) / 2)) continue;
      const ux = d.bx - d.ax, uz = d.bz - d.az;
      return (bx - ax) * ux + (bz - az) * uz >= 0 ? i + 1 : -(i + 1);
    }
    // People cut corners, so the walk through says little about which way the opening faces: measure it.
    let best = 9, ux = 0, uz = 1;
    T.d.set(mx, my, mz);
    for (let i = 0; i < 12; i++) {
      const a = (i * Math.PI) / 12, w = c.nav.width(T.d, Math.sin(a), Math.cos(a));
      if (w < best - 0.02) { best = w; ux = Math.sin(a); uz = Math.cos(a); }
    }
    if ((bx - ax) * ux + (bz - az) * uz < 0) { ux = -ux; uz = -uz; }
    const half = Math.max(0.2, Math.hypot(bx - ax, bz - az) / 2);
    this.list.push({ ax: mx - ux * half, ay, az: mz - uz * half, bx: mx + ux * half, by, bz: mz + uz * half, flow: 0, users: [], wait: [0, 0] });
    return this.list.length;
  }

  update(c: Ctx): void {
    for (let i = 0; i < this.list.length; i++) {
      const d = this.list[i]!;
      for (let k = d.users.length - 1; k >= 0; k--) {
        const f = who(c, d.users[k]!);
        if (f && f.pass === i && f.up) {
          const mx = (d.ax + d.bx) / 2, mz = (d.az + d.bz) / 2, reach = Math.hypot(d.bx - d.ax, d.bz - d.az) / 2 + 1.9;
          if (Math.hypot(f.pos.x - mx, f.pos.z - mz) < reach) continue;
          f.pass = -1; // long gone, or never came
        }
        d.users.splice(k, 1);
      }
      if (!d.users.length) d.flow = 0;
      for (const s of [0, 1] as const) {
        let waiting = false;
        for (const f of c.foes) if (f.up && f.holdDoor === i && (f.holdDir > 0 ? 1 : 0) === s && f.holdT > 0) waiting = true;
        d.wait[s] = waiting ? d.wait[s] + c.dt : 0;
      }
    }
    for (const f of c.foes) if (f.holdT > 0) f.holdT -= c.dt;
  }

  /**
   * Called while walking a route, `gone` metres along it. True: carry on. False: wait at f.holdAt.
   */
  pass(c: Ctx, f: Foe, gone: number): boolean {
    const p = f.path;
    if (f.pass >= 0) {
      let on = false;
      for (let i = 0; i < p.doors; i++) if (p.door[i] === f.pass && gone < p.doorTo[i]! + 0.45) on = true;
      if (!on) f.pass = -1;
    }
    for (let i = 0; i < p.doors; i++) {
      const k = p.door[i]!, dir = p.doorDir[i]! as 1 | -1, ahead = p.doorFrom[i]! - gone;
      if (k === f.pass || gone > p.doorTo[i]! + 0.2) continue;
      if (ahead > 1.5) return true;
      const d = this.list[k];
      if (!d) return true;
      if (this.free(c, d, dir)) {
        f.pass = k;
        f.holdT = 0;
        f.holdDoor = -1;
        d.flow = dir;
        d.users.push(f.id);
        return true;
      }
      if (f.holdDoor !== k || f.holdT <= 0) this.stand(c, f, d, dir, k);
      f.holdT = 0.3;
      return false;
    }
    return true;
  }
  private free(c: Ctx, d: Door, dir: 1 | -1): boolean {
    if (!d.users.length) {
      // Nobody inside: whoever has waited longer goes first.
      const mine = d.wait[dir > 0 ? 1 : 0], other = d.wait[dir > 0 ? 0 : 1];
      return !(other > mine + 0.25 && other > 0.6);
    }
    if (d.flow !== dir || d.wait[dir > 0 ? 0 : 1] > 1.4) return false;
    // Follow on, a body's length behind the last one in.
    const last = who(c, d.users[d.users.length - 1]!);
    const ex = dir > 0 ? d.ax : d.bx, ez = dir > 0 ? d.az : d.bz;
    return !last || Math.hypot(last.pos.x - ex, last.pos.z - ez) > 0.75;
  }
  /** A place to wait: beside the mouth, clear of the line people come out on. */
  private stand(c: Ctx, f: Foe, d: Door, dir: 1 | -1, k: number): void {
    f.holdDoor = k;
    f.holdDir = dir;
    const ex = dir > 0 ? d.ax : d.bx, ey = dir > 0 ? d.ay : d.by, ez = dir > 0 ? d.az : d.bz;
    let ux = ex - (dir > 0 ? d.bx : d.ax), uz = ez - (dir > 0 ? d.bz : d.az);
    const l = Math.hypot(ux, uz) || 1;
    ux /= l; uz /= l; // out of the doorway, on our side
    const side = (f.pos.x - ex) * uz - (f.pos.z - ez) * ux >= 0 ? 1 : -1;
    for (let n = 0; n < 8; n++) {
      const s = n % 2 ? -side : side, off = 1.05 + (n >> 1) * 0.72;
      T.d.set(ex + ux * 0.6, ey, ez + uz * 0.6);
      if (!c.nav.slide(T.d, uz * s * off, -ux * s * off, T.e)) continue;
      const lat = Math.abs((T.e.x - ex) * uz - (T.e.z - ez) * ux);
      if (lat < 0.9 || c.foes.some((o) => o !== f && o.up && Math.hypot((o.holdT > 0 ? o.holdAt.x : o.pos.x) - T.e.x, (o.holdT > 0 ? o.holdAt.z : o.pos.z) - T.e.z) < 0.66)) continue;
      f.holdAt.copy(T.e);
      return;
    }
    // No room beside it: keep well back.
    c.nav.slide(T.d.set(ex + ux * 0.6, ey, ez + uz * 0.6), ux * 1.8, uz * 1.8, T.e);
    f.holdAt.copy(T.e);
  }
}
