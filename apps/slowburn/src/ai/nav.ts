/**
 * The walkable mesh at runtime: nearest point, paths, straight-line checks, and routes that open and shut (gates, glass).
 * Talks to Detour through reused raw objects, so asking many small questions a frame makes no garbage.
 */
import { importNavMesh, init, NavMeshQuery, QueryFilter, Raw, statusSucceed, type NavMesh } from '@recast-navigation/core';
import type { Vector3 } from 'three';
import type { LevelData } from '../core/contracts';
import { buildNav, dynamicAreas, navTriangles, type DynamicArea } from './navbuild';

const MAX_POLYS = 128;
const MAX_POINTS = 40;
/** Polygon flags: floor, and floor with a whole pane of glass standing on it. */
const OPEN = 1;
const PANE = 2;
const PANE_COST = 2.2;

/** A walked route: flat xyz points, point 0 is where it was asked from. */
export class NavPath {
  readonly pts = new Float32Array(MAX_POINTS * 3);
  n = 0;
  /** The point being walked to. */
  i = 0;
  partial = false;
  length = 0;
  /** Tight places on the way (see doors.ts): which, walked which way, and from where to where along the route. */
  doors = 0;
  readonly door = new Int16Array(4);
  readonly doorDir = new Int8Array(4);
  readonly doorFrom = new Float32Array(4);
  readonly doorTo = new Float32Array(4);
}

/** A place someone could stand, with how much room there is around it. */
export interface Spot { x: number; y: number; z: number; room: number }

interface RawVec { x: number; y: number; z: number }
interface RawHit { t: number; get_hitNormal(i: number): number }

let started: Promise<void> | null = null;
export const initNav = (): Promise<void> => (started ??= init());

export class Nav {
  mesh: NavMesh | null = null;
  spots: Spot[] = [];
  /** Hit normal of the last blocked `reach`. */
  nx = 0;
  nz = 0;
  private query: NavMeshQuery | null = null;
  /** For those in too much of a hurry to go round a window: whole panes count as floor, at a price. */
  private brave: QueryFilter | null = null;
  private areas: DynamicArea[] = [];
  private refs = new Map<string, number[]>();
  private a = [0, 0, 0];
  private b = [0, 0, 0];
  private ext = [1, 1, 1];
  private outRef: { value: number } | null = null;
  private outPt: RawVec | null = null;
  private outOver: { value: boolean } | null = null;
  private outCount: { value: number } | null = null;
  private hit: RawHit | null = null;
  private polys: { resize(n: number): void; size: number; get(i: number): number } | null = null;
  private line: { resize(n: number): void; getDataPointer?(): number; get(i: number): number } | null = null;
  private lineFlags: { resize(n: number): void } | null = null;
  private lineRefs: { resize(n: number): void } | null = null;
  private visited: { resize(n: number): void } | null = null;

  load(level: LevelData, bytes: Uint8Array): void {
    this.dispose();
    const mesh = bytes.length > 0 ? importNavMesh(bytes).navMesh : buildNav(level).mesh;
    this.mesh = mesh;
    this.query = new NavMeshQuery(mesh, { maxNodes: 2048 });
    this.query.defaultFilter.includeFlags = OPEN;
    this.brave = new QueryFilter();
    this.brave.includeFlags = OPEN | PANE;
    this.brave.excludeFlags = 0;
    const M = Raw.Module as unknown as Record<string, new () => unknown>;
    this.outRef = new M.UnsignedIntRef!() as { value: number };
    this.outPt = new M.Vec3!() as RawVec;
    this.outOver = new M.BoolRef!() as { value: boolean };
    this.outCount = new M.IntRef!() as { value: number };
    this.hit = new M.dtRaycastHit!() as RawHit;
    this.polys = new M.UnsignedIntArray!() as NonNullable<Nav['polys']>;
    this.line = new M.FloatArray!() as NonNullable<Nav['line']>;
    this.lineFlags = new M.UnsignedCharArray!() as NonNullable<Nav['lineFlags']>;
    this.lineRefs = new M.UnsignedIntArray!() as NonNullable<Nav['lineRefs']>;
    this.visited = new M.UnsignedIntArray!() as NonNullable<Nav['visited']>;
    this.line.resize(MAX_POINTS * 3);
    this.lineFlags.resize(MAX_POINTS);
    this.lineRefs.resize(MAX_POINTS);
    this.visited.resize(32);

    this.areas = dynamicAreas(level);
    for (const a of this.areas) if (a.kind === 'glass') this.brave.setAreaCost(a.id, PANE_COST);
    this.refs.clear();
    for (let ti = 0; ti < mesh.getMaxTiles(); ti++) {
      const tile = mesh.getTile(ti), head = tile.header();
      if (!head) continue;
      const base = mesh.getPolyRefBase(tile);
      for (let pi = 0; pi < head.polyCount(); pi++) {
        const area = tile.polys(pi).areaAndType() & 0x3f;
        const d = area ? this.areas[area - 1] : undefined;
        if (!d) continue;
        const key = `${d.kind}:${d.key}`;
        const l = this.refs.get(key);
        if (l) l.push(base | pi); else this.refs.set(key, [base | pi]);
      }
    }
    // Sample while everything is open, then shut what starts shut.
    this.spots = this.sample(1.25);
    for (const d of this.areas) if (d.kind === 'glass') this.setOpen('glass', d.key, false);
    for (const g of level.gates) this.setOpen('gate', g.id, g.start === 'open');
  }

  dispose(): void {
    const M = Raw.Module as unknown as { destroy(o: unknown): void } | undefined;
    for (const o of [this.outRef, this.outPt, this.outOver, this.outCount, this.hit, this.polys, this.line, this.lineFlags, this.lineRefs, this.visited]) if (o && M) M.destroy(o);
    this.outRef = this.outPt = this.outOver = this.outCount = this.hit = this.polys = this.line = this.lineFlags = this.lineRefs = this.visited = null;
    this.query?.destroy();
    this.mesh?.destroy();
    if (this.brave && M) M.destroy(this.brave.raw);
    this.query = this.mesh = this.brave = null;
    this.spots = [];
  }

  /** Open or shut the floor under a gate or a pane of glass. */
  setOpen(kind: 'gate' | 'glass', key: string, open: boolean): void {
    if (!this.mesh) return;
    for (const r of this.refs.get(`${kind}:${key}`) ?? []) this.mesh.setPolyFlags(r, open ? OPEN : kind === 'glass' ? PANE : 0);
    if (kind === 'glass' && open) this.brave?.setAreaCost(this.areas.find((a) => a.kind === 'glass' && a.key === key)?.id ?? 0, 1);
  }

  /** Nearest point on the mesh within r metres sideways and h up or down. Returns the polygon, 0 if there is none. */
  nearest(x: number, y: number, z: number, out: Vector3 | null, r = 1, h = 0.9): number {
    const q = this.query;
    if (!q) return 0;
    this.a[0] = x; this.a[1] = y; this.a[2] = z;
    this.ext[0] = r; this.ext[1] = h; this.ext[2] = r;
    q.raw.findNearestPoly(this.a, this.ext, q.defaultFilter.raw, this.outRef as never, this.outPt as never, this.outOver as never);
    const ref = this.outRef!.value;
    if (ref && out) out.set(this.outPt!.x, this.outPt!.y, this.outPt!.z);
    return ref;
  }

  /** Route from a to b. False when either end is off the mesh or there is no way at all; `partial` when it stops short. */
  path(from: Vector3, to: Vector3, out: NavPath, brave = false): boolean {
    const q = this.query, filter = (brave && this.brave ? this.brave : q?.defaultFilter)?.raw;
    out.n = out.doors = 0;
    if (!q || !filter) return false;
    const sr = this.nearest(from.x, from.y, from.z, null, 1, 1);
    if (!sr) return false;
    const sx = this.outPt!.x, sy = this.outPt!.y, sz = this.outPt!.z;
    const er = this.nearest(to.x, to.y, to.z, null, 1.2, 1.1);
    if (!er) return false;
    let ex = this.outPt!.x, ey = this.outPt!.y, ez = this.outPt!.z;
    const { a, b } = this;
    a[0] = sx; a[1] = sy; a[2] = sz;
    b[0] = ex; b[1] = ey; b[2] = ez;
    this.polys!.resize(MAX_POLYS);
    if (!statusSucceed(q.raw.findPath(sr, er, a, b, filter, this.polys as never, MAX_POLYS))) return false;
    const count = this.polys!.size;
    if (count <= 0) return false;
    const last = this.polys!.get(count - 1);
    out.partial = last !== er;
    if (out.partial) {
      q.raw.closestPointOnPoly(last, b, this.outPt as never, this.outOver as never);
      ex = this.outPt!.x; ey = this.outPt!.y; ez = this.outPt!.z;
      b[0] = ex; b[1] = ey; b[2] = ez;
    }
    if (!statusSucceed(q.raw.findStraightPath(a, b, this.polys as never, this.line as never, this.lineFlags as never, this.lineRefs as never, this.outCount as never, MAX_POINTS, 0))) return false;
    const n = this.outCount!.value;
    if (n <= 0) return false;
    let len = 0;
    for (let i = 0; i < n * 3; i++) out.pts[i] = this.line!.get(i);
    for (let i = 1; i < n; i++) len += Math.hypot(out.pts[i * 3]! - out.pts[i * 3 - 3]!, out.pts[i * 3 + 1]! - out.pts[i * 3 - 2]!, out.pts[i * 3 + 2]! - out.pts[i * 3 - 1]!);
    out.n = n;
    out.i = Math.min(1, n - 1);
    out.length = len;
    return true;
  }

  /** How far along the straight walk from (x, z) by (dx, dz) the floor carries on: 1 = all the way. Sets nx, nz when blocked. */
  reach(ref: number, x: number, y: number, z: number, dx: number, dz: number, brave = false): number {
    const q = this.query;
    if (!q || !ref) return 0;
    this.a[0] = x; this.a[1] = y; this.a[2] = z;
    this.b[0] = x + dx; this.b[1] = y; this.b[2] = z + dz;
    if (!statusSucceed(q.raw.raycast(ref, this.a, this.b, (brave && this.brave ? this.brave : q.defaultFilter).raw, 0, this.hit as never, 0))) return 0;
    const t = this.hit!.t;
    if (t >= 1) return 1;
    this.nx = this.hit!.get_hitNormal(0);
    this.nz = this.hit!.get_hitNormal(2);
    return t;
  }

  /** Same from a position whose polygon is not known. */
  reachFrom(p: Vector3, dx: number, dz: number, brave = false): number {
    const ref = this.nearest(p.x, p.y, p.z, null, 0.5, 0.9);
    return ref ? this.reach(ref, this.outPt!.x, this.outPt!.y, this.outPt!.z, dx, dz, brave) : 0;
  }

  /** Walk from p by (dx, dz) along the mesh, sliding along its edges. */
  slide(p: Vector3, dx: number, dz: number, out: Vector3): boolean {
    const q = this.query;
    const ref = this.nearest(p.x, p.y, p.z, null, 0.6, 0.9);
    if (!q || !ref) return false;
    const { a, b } = this;
    a[0] = this.outPt!.x; a[1] = this.outPt!.y; a[2] = this.outPt!.z;
    b[0] = p.x + dx; b[1] = p.y; b[2] = p.z + dz;
    q.raw.moveAlongSurface(ref, a, b, q.defaultFilter.raw, this.outPt as never, this.visited as never, 32);
    out.set(this.outPt!.x, this.outPt!.y, this.outPt!.z);
    return true;
  }

  /** Free width across (x, z) at right angles to a walking direction, up to 2 m: narrow means a doorway. */
  width(p: Vector3, dirX: number, dirZ: number): number {
    const ref = this.nearest(p.x, p.y, p.z, null, 0.6, 0.9);
    if (!ref) return 0;
    const x = this.outPt!.x, y = this.outPt!.y, z = this.outPt!.z;
    return this.reach(ref, x, y, z, dirZ, -dirX) + this.reach(ref, x, y, z, -dirZ, dirX);
  }

  private sample(step: number): Spot[] {
    const out: Spot[] = [];
    const seen = new Set<string>();
    for (const t of navTriangles(this.mesh!)) {
      if (t[9]) continue;
      const [ax, ay, az, bx, by, bz, cx, cy, cz] = t as [number, number, number, number, number, number, number, number, number];
      const d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
      if (Math.abs(d) < 1e-6) continue;
      const x0 = Math.ceil(Math.min(ax, bx, cx) / step), x1 = Math.floor(Math.max(ax, bx, cx) / step);
      const z0 = Math.ceil(Math.min(az, bz, cz) / step), z1 = Math.floor(Math.max(az, bz, cz) / step);
      for (let i = x0; i <= x1; i++) for (let k = z0; k <= z1; k++) {
        const x = i * step, z = k * step;
        const u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d, v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d;
        if (u < -1e-4 || v < -1e-4 || u + v > 1.0001) continue;
        const y = u * ay + v * by + (1 - u - v) * cy;
        const key = `${i}:${k}:${Math.round(y / 1.2)}`;
        if (seen.has(key)) continue;
        seen.add(key);
        const ref = this.nearest(x, y, z, null, 0.3, 0.5);
        if (!ref) continue;
        let room = 2;
        for (let a = 0; a < 8; a++) room = Math.min(room, 2 * this.reach(ref, x, y, z, Math.cos((a * Math.PI) / 4) * 2, Math.sin((a * Math.PI) / 4) * 2));
        if (room > 0.12) out.push({ x, y, z, room });
      }
    }
    return out;
  }
}
