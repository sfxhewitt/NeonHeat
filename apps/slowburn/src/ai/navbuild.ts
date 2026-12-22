/**
 * Builds the walkable mesh of a level from its colliders (Recast). Used by tools/build_nav.mjs to bake nav.bin and by
 * nav.ts to build in place when a level has none (the greybox).
 *
 * Gates and floor-standing glass are not carved out: they are *marked*, each with its own area id, so the runtime can
 * close and open them (a gate shuts, a window is shot out) without rebuilding anything.
 */
import {
  allocCompactHeightfield, allocContourSet, allocHeightfield, allocPolyMesh, allocPolyMeshDetail, buildCompactHeightfield, buildContours, buildDistanceField,
  buildPolyMesh, buildPolyMeshDetail, buildRegions, calcGridSize, createHeightfield, createNavMeshData, createRcConfig, erodeWalkableArea, exportNavMesh,
  filterLedgeSpans, filterLowHangingWalkableObstacles, filterWalkableLowHeightSpans, floodFillPruneNavMesh, freeCompactHeightfield, freeContourSet, freeHeightfield,
  freePolyMesh, freePolyMeshDetail, init, markConvexPolyArea, markWalkableTriangles, NavMesh, NavMeshCreateParams, NavMeshQuery, rasterizeTriangles, Recast,
  RecastBuildContext, TriangleAreasArray, TrianglesArray, VerticesArray,
} from '@recast-navigation/core';
import { Quaternion, Vector3 } from 'three';
import { ConvexHull } from 'three/examples/jsm/math/ConvexHull.js';
import type { BoxCollider, LevelData, PropDef, QuatTuple, Vec3Tuple } from '../core/contracts';

/** The body the mesh is made for, metres and degrees. */
export const AGENT = { radius: 0.38, height: 1.85, step: 0.32, slope: 46 } as const;
const CELL = 0.095;
const CELL_H = 0.05;
/** Widest crack between two floors that a foot simply steps over. */
const GAP = 0.46;
const MAX_AREAS = 62;

export interface DynamicArea {
  id: number; // Detour area id, 1..62
  kind: 'gate' | 'glass';
  key: string; // gate or pane id
  c: Vec3Tuple;
  h: Vec3Tuple;
  q: QuatTuple;
}

/** Things that can open or shut a route, in a fixed order both the tool and the game derive from level.json. */
export function dynamicAreas(level: LevelData): DynamicArea[] {
  const out: DynamicArea[] = [];
  for (const g of level.gates) out.push({ id: 0, kind: 'gate', key: g.id, c: g.collider.c, h: g.collider.h, q: g.collider.q ?? [0, 0, 0, 1] });
  const up = new Vector3();
  const q = new Quaternion();
  for (const p of level.glass) {
    up.set(0, 1, 0).applyQuaternion(q.set(...p.q));
    if (up.y > 0.8) out.push({ id: 0, kind: 'glass', key: p.id, c: p.pos, h: [p.size[0] / 2, p.size[1] / 2, Math.max(0.03, p.size[2] / 2)], q: p.q });
  }
  out.length = Math.min(out.length, MAX_AREAS);
  out.forEach((a, i) => (a.id = i + 1));
  return out;
}

interface Soup {
  pos: number[];
  idx: number[];
}

const CORNERS = [[-1, -1, -1], [1, -1, -1], [1, -1, 1], [-1, -1, 1], [-1, 1, -1], [1, 1, -1], [1, 1, 1], [-1, 1, 1]] as const;
const BOX_TRIS = [4, 7, 6, 4, 6, 5, 0, 1, 2, 0, 2, 3, 0, 4, 5, 0, 5, 1, 1, 5, 6, 1, 6, 2, 2, 6, 7, 2, 7, 3, 3, 7, 4, 3, 4, 0];

function addBox(s: Soup, b: Pick<BoxCollider, 'c' | 'h' | 'q'>): void {
  const base = s.pos.length / 3;
  const q = new Quaternion(...(b.q ?? [0, 0, 0, 1]));
  const v = new Vector3();
  for (const [x, y, z] of CORNERS) {
    v.set(x * b.h[0], y * b.h[1], z * b.h[2]).applyQuaternion(q);
    s.pos.push(v.x + b.c[0], v.y + b.c[1], v.z + b.c[2]);
  }
  for (const i of BOX_TRIS) s.idx.push(base + i);
}

function addHull(s: Soup, pts: readonly number[]): void {
  const list: Vector3[] = [];
  for (let i = 0; i + 2 < pts.length; i += 3) list.push(new Vector3(pts[i]!, pts[i + 1]!, pts[i + 2]!));
  if (list.length < 4) return;
  const hull = new ConvexHull().setFromPoints(list);
  for (const f of hull.faces) {
    const first = f.edge;
    let e = first.next;
    const a = first.head().point;
    while (e.next !== first) {
      const base = s.pos.length / 3;
      const b = e.head().point;
      const c = e.next.head().point;
      s.pos.push(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z);
      s.idx.push(base, base + 1, base + 2);
      e = e.next;
    }
  }
}

/** Walkable triangles in a coarse grid, for "is there a floor about this high here?" */
class Floors {
  private cells = new Map<number, number[]>();
  readonly tris: { a: number[]; n: number[] }[] = [];
  constructor(s: Soup) {
    const min = Math.cos((AGENT.slope * Math.PI) / 180);
    const p = (i: number): number[] => [s.pos[i * 3]!, s.pos[i * 3 + 1]!, s.pos[i * 3 + 2]!];
    for (let t = 0; t < s.idx.length; t += 3) {
      const a = p(s.idx[t]!), b = p(s.idx[t + 1]!), c = p(s.idx[t + 2]!);
      const ux = b[0]! - a[0]!, uy = b[1]! - a[1]!, uz = b[2]! - a[2]!, vx = c[0]! - a[0]!, vy = c[1]! - a[1]!, vz = c[2]! - a[2]!;
      let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
      const l = Math.hypot(nx, ny, nz);
      if (l < 1e-9) continue;
      nx /= l; ny /= l; nz /= l;
      if (ny < min) continue;
      const k = this.tris.push({ a: [...a, ...b, ...c], n: [nx, ny, nz] }) - 1;
      const x0 = Math.floor(Math.min(a[0]!, b[0]!, c[0]!) / 2), x1 = Math.floor(Math.max(a[0]!, b[0]!, c[0]!) / 2);
      const z0 = Math.floor(Math.min(a[2]!, b[2]!, c[2]!) / 2), z1 = Math.floor(Math.max(a[2]!, b[2]!, c[2]!) / 2);
      for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) {
        const key = x * 8192 + z;
        const l2 = this.cells.get(key);
        if (l2) l2.push(k); else this.cells.set(key, [k]);
      }
    }
  }
  /** Highest walkable surface within `step` of y at (x, z), or NaN. */
  at(x: number, z: number, y: number, step: number): number {
    let best = NaN;
    for (const k of this.cells.get(Math.floor(x / 2) * 8192 + Math.floor(z / 2)) ?? []) {
      const { a, n } = this.tris[k]!;
      let inside = true;
      for (let i = 0; i < 3 && inside; i++) {
        const j = (i + 1) % 3;
        const ex = a[j * 3]! - a[i * 3]!, ez = a[j * 3 + 2]! - a[i * 3 + 2]!;
        // Up-facing triangles wind anticlockwise seen from above, which is clockwise in (x, z).
        if (ex * (z - a[i * 3 + 2]!) - ez * (x - a[i * 3]!) > 1e-6) inside = false;
      }
      if (!inside) continue;
      const h = a[1]! - (n[0]! * (x - a[0]!) + n[2]! * (z - a[2]!)) / n[1]!;
      if (Math.abs(h - y) <= step && !(h < best)) best = h;
    }
    return best;
  }
}

/** Lays planks over cracks a person would step across (the top stair that stops short of a landing). */
function bridgeGaps(s: Soup): number {
  const floors = new Floors(s);
  let n = 0;
  for (const { a } of floors.tris) {
    for (let i = 0; i < 3; i++) {
      const j = (i + 1) % 3;
      const ax = a[i * 3]!, ay = a[i * 3 + 1]!, az = a[i * 3 + 2]!;
      const ex = a[j * 3]! - ax, ey = a[j * 3 + 1]! - ay, ez = a[j * 3 + 2]! - az;
      const len = Math.hypot(ex, ez);
      if (len < 0.3) continue;
      const nx = -ez / len, nz = ex / len; // outwards
      const steps = Math.ceil(len / 0.2);
      for (let k = 0; k < steps; k++) {
        const t = (k + 0.5) / steps;
        const x = ax + ex * t, y = ay + ey * t, z = az + ez * t;
        if (!Number.isNaN(floors.at(x + nx * 0.03, z + nz * 0.03, y, AGENT.step))) continue;
        for (let d = 0.07; d <= GAP; d += 0.03) {
          const h = floors.at(x + nx * d, z + nz * d, y, AGENT.step);
          if (Number.isNaN(h)) continue;
          const w = (len / steps) * 0.5 + 0.06, tx = (ex / len) * w, tz = (ez / len) * w;
          const x0 = x - nx * 0.12, z0 = z - nz * 0.12, x1 = x + nx * (d + 0.12), z1 = z + nz * (d + 0.12);
          const b = s.pos.length / 3;
          s.pos.push(x0 - tx, y, z0 - tz, x0 + tx, y, z0 + tz, x1 + tx, h, z1 + tz, x1 - tx, h, z1 - tz);
          s.idx.push(b, b + 1, b + 2, b, b + 2, b + 3);
          // Whichever way round it came out, make it face up.
          const p = s.pos, up = (p[b * 3 + 5]! - p[b * 3 + 2]!) * (p[b * 3 + 6]! - p[b * 3]!) - (p[b * 3 + 3]! - p[b * 3]!) * (p[b * 3 + 8]! - p[b * 3 + 2]!);
          if (up < 0) s.idx.splice(-6, 6, b, b + 2, b + 1, b, b + 3, b + 2);
          n++;
          break;
        }
      }
    }
  }
  return n;
}

export interface NavBuild {
  mesh: NavMesh;
  areas: DynamicArea[];
  planks: number;
  ms: number;
}

/** Recast must be initialised (`await init()`). Throws when the level has no walkable floor. */
export function buildNav(level: LevelData, props?: Record<string, PropDef>): NavBuild {
  const t0 = performance.now();
  const s: Soup = { pos: [], idx: [] };
  for (const b of level.colliders) addBox(s, b);
  for (const h of level.hulls) addHull(s, h.points);
  // Bolted-down or very heavy furniture is part of the building as far as walking goes.
  if (props) for (const p of level.props) {
    const d = props[p.type];
    if (!d || !(d.fixed || d.mass >= 90)) continue;
    const h: Vec3Tuple = d.shape === 'box' || d.shape === 'hull' ? d.half : [d.half[0], d.shape === 'sphere' ? d.half[0] : d.half[1], d.half[0]];
    addBox(s, { c: p.pos, h, q: p.q });
  }
  const areas = dynamicAreas(level);
  // Panes beyond the last free area id are simply walls.
  const marked = new Set(areas.map((a) => a.key));
  for (const p of level.glass) if (!marked.has(p.id)) addBox(s, { c: p.pos, h: [p.size[0] / 2, p.size[1] / 2, Math.max(0.05, p.size[2] / 2)], q: p.q });
  const planks = bridgeGaps(s);

  const lo: Vec3Tuple = [Infinity, Infinity, Infinity], hi: Vec3Tuple = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < s.pos.length; i++) {
    lo[i % 3] = Math.min(lo[i % 3]!, s.pos[i]!);
    hi[i % 3] = Math.max(hi[i % 3]!, s.pos[i]!);
  }
  // Nothing outside the level's own bounds can be reached; keep the grid small.
  const { min, max } = level.bounds;
  for (const i of [0, 2]) { lo[i] = Math.max(lo[i]!, min[i]! - 1); hi[i] = Math.min(hi[i]!, max[i]! + 1); }

  const ctx = new RecastBuildContext();
  const verts = new VerticesArray();
  verts.copy(s.pos);
  const tris = new TrianglesArray();
  tris.copy(s.idx);
  const nt = s.idx.length / 3;
  const rc = createRcConfig({
    cs: CELL, ch: CELL_H, walkableSlopeAngle: AGENT.slope, walkableHeight: Math.ceil(AGENT.height / CELL_H), walkableClimb: Math.floor(AGENT.step / CELL_H + 1e-6),
    walkableRadius: Math.ceil(AGENT.radius / CELL - 1e-6), maxEdgeLen: Math.round(6 / CELL), maxSimplificationError: 1.1, minRegionArea: 36, mergeRegionArea: 400,
    maxVertsPerPoly: 6, detailSampleDist: 0.6, detailSampleMaxError: 0.06, borderSize: 0, tileSize: 0,
  });
  const grid = calcGridSize(lo, hi, CELL);
  rc.width = grid.width;
  rc.height = grid.height;
  const fail = (what: string): never => { throw new Error(`nav: ${what} (${level.id})`); };

  const hf = allocHeightfield();
  if (!createHeightfield(ctx, hf, grid.width, grid.height, lo, hi, CELL, CELL_H)) fail('no heightfield');
  const ta = new TriangleAreasArray();
  ta.resize(nt);
  markWalkableTriangles(ctx, rc.walkableSlopeAngle, verts, s.pos.length / 3, tris, nt, ta);
  if (!rasterizeTriangles(ctx, verts, s.pos.length / 3, tris, ta, nt, hf, rc.walkableClimb)) fail('rasterise');
  ta.destroy(); verts.destroy(); tris.destroy();
  filterLowHangingWalkableObstacles(ctx, rc.walkableClimb, hf);
  filterLedgeSpans(ctx, rc.walkableHeight, rc.walkableClimb, hf);
  filterWalkableLowHeightSpans(ctx, rc.walkableHeight, hf);
  const chf = allocCompactHeightfield();
  if (!buildCompactHeightfield(ctx, rc.walkableHeight, rc.walkableClimb, hf, chf)) fail('compact');
  freeHeightfield(hf);
  if (!erodeWalkableArea(ctx, rc.walkableRadius, chf)) fail('erode');

  // Later marks win where two overlap, so gates (first in the list) go last.
  const q = new Quaternion(), v = new Vector3();
  for (let i = areas.length - 1; i >= 0; i--) {
    const a = areas[i]!;
    const ring = new VerticesArray();
    const pts: number[] = [];
    q.set(...a.q);
    for (const [sx, sz] of [[-1, -1], [-1, 1], [1, 1], [1, -1]] as const) {
      v.set(sx * (a.h[0] + AGENT.radius), 0, sz * (a.h[2] + AGENT.radius)).applyQuaternion(q);
      pts.push(v.x + a.c[0], a.c[1], v.z + a.c[2]);
    }
    ring.copy(pts);
    markConvexPolyArea(ctx, ring, 4, a.c[1] - a.h[1] - 0.4, a.c[1] + a.h[1], a.id, chf);
    ring.destroy();
  }

  if (!buildDistanceField(ctx, chf)) fail('distance field');
  if (!buildRegions(ctx, chf, 0, rc.minRegionArea, rc.mergeRegionArea)) fail('regions');
  const cs = allocContourSet();
  if (!buildContours(ctx, chf, rc.maxSimplificationError, rc.maxEdgeLen, cs, Recast.RC_CONTOUR_TESS_WALL_EDGES)) fail('contours');
  const pm = allocPolyMesh();
  if (!buildPolyMesh(ctx, cs, rc.maxVertsPerPoly, pm)) fail('poly mesh');
  const dm = allocPolyMeshDetail();
  if (!buildPolyMeshDetail(ctx, pm, chf, rc.detailSampleDist, rc.detailSampleMaxError, dm)) fail('detail mesh');
  freeCompactHeightfield(chf);
  freeContourSet(cs);
  if (pm.npolys() === 0) fail('nothing walkable');
  for (let i = 0; i < pm.npolys(); i++) {
    if (pm.areas(i) === Recast.RC_WALKABLE_AREA) pm.setAreas(i, 0);
    pm.setFlags(i, 1);
  }
  const cp = new NavMeshCreateParams();
  cp.setPolyMeshCreateParams(pm);
  cp.setPolyMeshDetailCreateParams(dm);
  cp.setWalkableHeight(AGENT.height);
  cp.setWalkableRadius(AGENT.radius);
  cp.setWalkableClimb(AGENT.step);
  cp.setCellSize(CELL);
  cp.setCellHeight(CELL_H);
  cp.setBuildBvTree(true);
  const data = createNavMeshData(cp);
  cp.destroy();
  freePolyMesh(pm);
  freePolyMeshDetail(dm);
  ctx.destroy();
  if (!data.success) fail('detour data');
  const mesh = new NavMesh();
  if (!data.navMeshData || !mesh.initSolo(data.navMeshData)) fail('detour init');

  // Roof tops, counter tops and the like: nobody can get there, so nobody should be sent there.
  const query = new NavMeshQuery(mesh);
  const seeds: number[] = [];
  const seed = (p: Vec3Tuple): void => {
    const r = query.findNearestPoly({ x: p[0], y: p[1], z: p[2] }, { halfExtents: { x: 0.8, y: 0.8, z: 0.8 } });
    if (r.success && r.nearestRef) seeds.push(r.nearestRef);
  };
  seed(level.playerStart.pos);
  for (const x of level.spawns) seed(x.pos);
  for (const x of level.encounters) seed(x.checkpoint.pos);
  if (seeds.length) floodFillPruneNavMesh(mesh, seeds);
  query.destroy();
  return { mesh, areas, planks, ms: performance.now() - t0 };
}

export interface NavReport {
  problems: string[];
  area: number;
  polys: number;
}

/** What a level author wants to know: is everything standing on the mesh, and can everyone reach the Runner? */
export function checkNav(level: LevelData, mesh: NavMesh): NavReport {
  const problems: string[] = [];
  const query = new NavMeshQuery(mesh);
  const at = (p: Vec3Tuple, r: number): { ref: number; d: number } => {
    const n = query.findNearestPoly({ x: p[0], y: p[1], z: p[2] }, { halfExtents: { x: r, y: 0.7, z: r } });
    return { ref: n.nearestRef, d: Math.hypot(n.nearestPoint.x - p[0], n.nearestPoint.z - p[2]) };
  };
  const start = level.playerStart.pos;
  const reach = (p: Vec3Tuple): boolean => {
    const r = query.computePath({ x: start[0], y: start[1], z: start[2] }, { x: p[0], y: p[1], z: p[2] });
    const e = r.path[r.path.length - 1];
    return r.success && !!e && Math.hypot(e.x - p[0], e.z - p[2]) < 0.9 && Math.abs(e.y - p[1]) < 0.9;
  };
  const f = (p: Vec3Tuple): string => p.map((x) => x.toFixed(2)).join(', ');
  const need = (what: string, p: Vec3Tuple, slack: number): void => {
    const n = at(p, 1.2);
    if (!n.ref) problems.push(`${what} at (${f(p)}) is not on the walkable mesh`);
    else if (n.d > slack) problems.push(`${what} at (${f(p)}) is ${n.d.toFixed(2)} m off the walkable mesh`);
    else if (!reach(p)) problems.push(`${what} at (${f(p)}) cannot be reached from the start`);
  };
  need('player start', start, 0.3);
  need('exit', level.exit.pos, 0.8);
  for (const s of level.spawns) need(`spawn ${s.id}`, s.pos, 0.3);
  level.covers.forEach((c, i) => need(`cover ${i}`, c.pos, 0.25));
  for (const e of level.encounters) {
    need(`checkpoint of ${e.id}`, e.checkpoint.pos, 0.3);
    for (const w of e.waves) for (const x of w.enemies) if (!level.spawns.some((s) => s.id === x.spawn)) problems.push(`encounter ${e.id} uses unknown spawn ${x.spawn}`);
    for (const g of e.gates) if (!level.gates.some((y) => y.id === g)) problems.push(`encounter ${e.id} uses unknown gate ${g}`);
  }
  query.destroy();
  let area = 0, polys = 0;
  for (const t of navTriangles(mesh)) {
    area += Math.abs((t[3]! - t[0]!) * (t[8]! - t[2]!) - (t[6]! - t[0]!) * (t[5]! - t[2]!)) / 2;
    polys++;
  }
  return { problems, area, polys };
}

/** Reachable triangles as flat [ax, ay, az, bx, by, bz, cx, cy, cz, areaId]. For previews, labs and sampling. */
export function navTriangles(mesh: NavMesh): number[][] {
  const out: number[][] = [];
  for (let ti = 0; ti < mesh.getMaxTiles(); ti++) {
    const tile = mesh.getTile(ti);
    const head = tile.header();
    if (!head) continue;
    for (let pi = 0; pi < head.polyCount(); pi++) {
      const poly = tile.polys(pi);
      if (poly.getType() === 1 || poly.flags() === 0) continue;
      const d = tile.detailMeshes(pi), nv = poly.vertCount();
      for (let k = 0; k < d.triCount(); k++) {
        const t: number[] = [];
        for (let c = 0; c < 3; c++) {
          const vi = tile.detailTris((d.triBase() + k) * 4 + c);
          if (vi < nv) for (let a = 0; a < 3; a++) t.push(tile.verts(poly.verts(vi) * 3 + a));
          else for (let a = 0; a < 3; a++) t.push(tile.detailVerts((d.vertBase() + vi - nv) * 3 + a));
        }
        t.push(poly.areaAndType() & 0x3f);
        out.push(t);
      }
    }
  }
  return out;
}

/** Bake: initialises Recast if need be and returns the bytes for nav.bin plus the report. */
export async function bakeNav(level: LevelData, props?: Record<string, PropDef>): Promise<{ bytes: Uint8Array; report: NavReport; build: NavBuild }> {
  await init();
  const build = buildNav(level, props);
  return { bytes: exportNavMesh(build.mesh), report: checkNav(level, build.mesh), build };
}
