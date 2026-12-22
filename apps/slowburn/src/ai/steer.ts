/**
 * Getting from here to there like a person: follow the route, speed up and slow down, step round each other and the
 * furniture, give way in doorways, and never push against a wall or wander off an edge.
 */
import type { Vector3 } from 'three';
import { Mask } from '../core/contracts';
import { clamp, damp } from '../core/math';
import { T, type Ctx, type Foe } from './foe';

const AVOID_EVERY = 1 / 18;
const GRAVITY = 12;

/** Walk to a point. Asking again for (nearly) the same point keeps the current route. */
export function goTo(f: Foe, x: number, y: number, z: number, speed: number, arrive = 0.16): void {
  f.speed = speed;
  f.arrive = arrive;
  if (f.hasGoal && Math.hypot(f.goal.x - x, f.goal.z - z) < 0.2 && Math.abs(f.goal.y - y) < 0.6) return;
  f.goal.set(x, y, z);
  f.hasGoal = true;
  f.arrived = false;
  f.blocked = false;
  f.repath = 0;
  f.noPath = 0;
}
export function halt(f: Foe): void {
  f.hasGoal = false;
  f.arrived = false;
  f.path.n = 0;
  f.pass = -1;
  f.weave = 0;
}

/** Distance still to walk on the current route. */
export function left(f: Foe): number {
  const { pts, n, i } = f.path;
  if (n === 0) return Math.hypot(f.goal.x - f.pos.x, f.goal.z - f.pos.z);
  let d = Math.hypot(pts[i * 3]! - f.pos.x, pts[i * 3 + 2]! - f.pos.z);
  for (let k = i + 1; k < n; k++) d += Math.hypot(pts[k * 3]! - pts[k * 3 - 3]!, pts[k * 3 + 2]! - pts[k * 3 - 1]!);
  return d;
}

/** Decides the velocity this foe would like (wantX, wantZ). */
export function steer(c: Ctx, f: Foe): void {
  const { nav } = c, { pos } = f, dt = c.dt;
  f.wantX = f.wantZ = 0;
  f.sideT -= dt;
  f.roomT -= dt;
  f.avoidT -= dt;
  const tick = f.avoidT <= 0;
  if (tick) f.avoidT += AVOID_EVERY;
  if (f.avoidT < -0.2) f.avoidT = 0;
  if (f.roomT > 0 && (!f.hasGoal || f.holdT > 0)) {
    if (nav.reachFrom(pos, f.roomX * 0.35, f.roomZ * 0.35) >= 1) { f.wantX = f.roomX * 1.8; f.wantZ = f.roomZ * 1.8; }
    return;
  }
  if (!f.hasGoal) {
    if (tick) stepAside(c, f);
    f.wantX = f.avoidX; f.wantZ = f.avoidZ;
    return;
  }
  f.repath -= dt;
  if (f.repath <= 0 && c.pathBudget > 0) {
    c.pathBudget--;
    if (nav.path(pos, f.goal, f.path, f.brave)) {
      c.doors.scan(c, f.path);
      f.repath = c.rng.range(0.9, 1.5);
      f.noPath = 0;
    } else {
      f.repath = 0.3;
      f.path.n = 0;
      if (++f.noPath > 3) f.blocked = true;
    }
  }
  const P = f.path;
  if (P.n === 0) { // off the mesh, or nowhere to go: make for the nearest floor
    if (nav.nearest(pos.x, pos.y, pos.z, T.a, 3, 1.5)) {
      const dx = T.a.x - pos.x, dz = T.a.z - pos.z, d = Math.hypot(dx, dz);
      if (d > 0.08) { f.wantX = (dx / d) * 2; f.wantZ = (dz / d) * 2; }
    }
    return;
  }
  // Next corner: once we are at it, past it, or can walk straight to the one after.
  while (P.i < P.n - 1) {
    const k = P.i * 3, dx = P.pts[k]! - pos.x, dz = P.pts[k + 2]! - pos.z, d = Math.hypot(dx, dz);
    const past = P.i > 0 && dx * (P.pts[k]! - P.pts[k - 3]!) + dz * (P.pts[k + 2]! - P.pts[k - 1]!) < 0;
    if (d < 0.2 || (past && d < 0.8)) P.i++;
    else if (tick && d < 3 && nav.reachFrom(pos, P.pts[k + 3]! - pos.x, P.pts[k + 5]! - pos.z, f.brave) >= 1 && Math.abs(P.pts[k + 4]! - pos.y) < 0.5) P.i++;
    else break;
  }
  const k = P.i * 3;
  let dx = P.pts[k]! - pos.x, dz = P.pts[k + 2]! - pos.z;
  let d = Math.hypot(dx, dz), rest = left(f), last = P.i >= P.n - 1;
  if (rest < f.arrive && Math.abs(P.pts[(P.n - 1) * 3 + 1]! - pos.y) < 1) f.arrived = true;
  if (!P.doors) f.pass = -1;
  else if (!c.doors.pass(c, f, P.length - rest)) { // somebody is coming through: wait beside the door
    dx = f.holdAt.x - pos.x; dz = f.holdAt.z - pos.z;
    d = rest = Math.hypot(dx, dz);
    last = true;
    f.stuckT = 0;
  }
  if (rest < 0.05) return;
  dx /= Math.max(d, 1e-5); dz /= Math.max(d, 1e-5);
  const brake = f.cfg.accel * 0.55;
  let sp = Math.min(f.speed, Math.sqrt(2 * brake * rest));
  if (!last) { // ease off for sharp corners
    const ex = P.pts[k + 3]! - P.pts[k]!, ez = P.pts[k + 5]! - P.pts[k + 2]!, l = Math.hypot(ex, ez);
    const turn = l > 1e-4 ? (ex * dx + ez * dz) / l : 1, through = f.speed * clamp(0.45 + 0.55 * turn, 0.25, 1);
    sp = Math.min(sp, Math.sqrt(through * through + 2 * brake * d));
  }
  if (f.weave) { // zig-zag, or a side step after getting stuck
    const wx = dx + dz * f.weave, wz = dz - dx * f.weave, l = Math.hypot(wx, wz);
    dx = wx / l; dz = wz / l;
  }
  if (f.sideT > 0) {
    const wx = dx * 0.25 + dz * f.side, wz = dz * 0.25 - dx * f.side, l = Math.hypot(wx, wz);
    dx = wx / l; dz = wz / l;
  }
  if (tick) avoid(c, f, dx, dz, sp, d);
  if (f.avoidX !== 0 || f.avoidZ !== 0) { f.wantX = f.avoidX; f.wantZ = f.avoidZ; } else { f.wantX = dx * sp; f.wantZ = dz * sp; }
  f.wallT -= dt;
  if (tick) keepOnFloor(c, f, d);
  else if (f.wallT > 0) project(f, f.wallX, f.wallZ, false);
}

/** Bends the wanted velocity along the edge of the walkable floor when it would cross it soon. */
function keepOnFloor(c: Ctx, f: Foe, corner: number): void {
  const { nav } = c, { pos } = f;
  const l = Math.hypot(f.wantX, f.wantZ);
  if (l < 0.05) return;
  const ref = nav.nearest(pos.x, pos.y, pos.z, T.a, 0.35, 0.7);
  if (!ref) return;
  // No further than the next corner: corners, like the best cover, are right on the edge.
  const look = Math.min(Math.max(0.3, 0.22 * l), corner) / l;
  for (let i = 0; i < 2; i++) {
    if (nav.reach(ref, T.a.x, T.a.y, T.a.z, f.wantX * look, f.wantZ * look, f.brave) >= 1) return;
    f.wallX = nav.nx; f.wallZ = nav.nz;
    f.wallT = AVOID_EVERY * 1.6;
    project(f, nav.nx, nav.nz, true);
    if (f.avoidX !== 0 || f.avoidZ !== 0) { f.avoidX = f.wantX; f.avoidZ = f.wantZ; }
  }
}
function project(f: Foe, nx: number, nz: number, keep: boolean): void {
  let into = f.wantX * nx + f.wantZ * nz;
  if (into > 0) { nx = -nx; nz = -nz; into = -into; }
  const before = Math.hypot(f.wantX, f.wantZ);
  f.wantX -= nx * into; f.wantZ -= nz * into;
  const after = Math.hypot(f.wantX, f.wantZ);
  if (keep && after > 0.2 * before && after > 1e-4) { const k = Math.min(1.25, before / after); f.wantX *= k; f.wantZ *= k; }
}

/* ------------------------------------------------------------------ stepping round things */
const MAXN = 16;
const NX = new Float32Array(MAXN), NZ = new Float32Array(MAXN), NVX = new Float32Array(MAXN), NVZ = new Float32Array(MAXN), NR = new Float32Array(MAXN), NW = new Float32Array(MAXN), NS = new Uint8Array(MAXN);
let count = 0;
function add(x: number, z: number, vx: number, vz: number, r: number, w: number, share: boolean): void {
  if (count >= MAXN) return;
  NX[count] = x; NZ[count] = z; NVX[count] = vx; NVZ[count] = vz; NR[count] = r; NW[count] = w; NS[count] = share ? 1 : 0;
  count++;
}
/** Seconds until two discs touch: relative position p, relative velocity w (ours minus theirs). 9 = never. */
function touch(px: number, pz: number, wx: number, wz: number, r: number): number {
  const c = px * px + pz * pz - r * r, b = px * wx + pz * wz;
  if (c <= 0) return b > 0 ? 0 : 9;
  if (b <= 0) return 9;
  const a = wx * wx + wz * wz, k = b * b - a * c;
  return k < 0 || a < 1e-9 ? 9 : (b - Math.sqrt(k)) / a;
}
function gather(c: Ctx, f: Foe, far: number): void {
  count = 0;
  const { pos } = f;
  for (let i = 0; i < c.foes.length; i++) {
    const o = c.foes[i]!;
    if (o === f || !o.present || !o.alive || o.type === 'drone') continue;
    const x = o.pos.x - pos.x, z = o.pos.z - pos.z;
    if (x * x + z * z > far * far || Math.abs(o.pos.y - pos.y) > 1.4) continue;
    const moving = !o.ragdoll && o.act !== 'react' && o.type !== 'heavy' && o.type !== 'boss';
    add(x, z, o.ragdoll ? 0 : o.v.x, o.ragdoll ? 0 : o.v.z, f.cfg.radius + (o.ragdoll ? 0.42 : o.cfg.radius) + 0.06, o.ragdoll ? 0.7 : 1, moving);
  }
  const h = c.hero;
  if (h.alive && f.act !== 'rush' && f.act !== 'swing') {
    const x = h.pos.x - pos.x, z = h.pos.z - pos.z;
    if (x * x + z * z < far * far && Math.abs(h.pos.y - pos.y) < 1.4) add(x, z, c.heroVel.x, c.heroVel.z, f.cfg.radius + 0.55, 1.4, false);
  }
}

const ANGLES = [0, -0.32, 0.32, -0.66, 0.66, -1.05, 1.05, -1.55, 1.55, -2.2, 2.2];
const SX = new Float32Array(ANGLES.length * 2 + 1), SZ = new Float32Array(SX.length), SC = new Float32Array(SX.length);

/** Picks a velocity near (dx, dz) * sp that does not run into anyone. avoidX = avoidZ = 0 means the way is clear. */
function avoid(c: Ctx, f: Foe, dx: number, dz: number, sp: number, corner: number): void {
  gather(c, f, 1.6 + sp * 0.55);
  // Furniture: feel for it at knee height.
  const knee = T.b.set(f.pos.x, f.pos.y + 0.42, f.pos.z), dir = T.c.set(dx, 0, dz);
  if (sp > 0.4 && c.physics.raycast(knee, dir, 0.55 + sp * 0.22, Mask.Prop, T.hit)) {
    const p = T.hit.point;
    add(p.x + dx * 0.22 - f.pos.x, p.z + dz * 0.22 - f.pos.z, 0, 0, f.cfg.radius + 0.3, 0.9, false);
  }
  f.avoidX = f.avoidZ = 0;
  if (count === 0) return;
  const vx = dx * sp, vz = dz * sp;
  let conflict = false;
  for (let i = 0; i < count; i++) {
    const t = touch(NX[i]!, NZ[i]!, vx - NVX[i]!, vz - NVZ[i]!, NR[i]!);
    if (t < 1.5) { conflict = true; break; }
  }
  if (!conflict) return;
  let n = 0;
  const cur = Math.max(sp, 0.5);
  for (let s = 0; s < 2; s++) for (let a = 0; a < ANGLES.length; a++) {
    const co = Math.cos(ANGLES[a]!), si = Math.sin(ANGLES[a]!), v = sp * (s ? 0.5 : 1);
    SX[n] = (dx * co + dz * si) * v; SZ[n] = (dz * co - dx * si) * v;
    n++;
  }
  SX[n] = SZ[n] = 0; n++;
  for (let k = 0; k < n; k++) {
    const x = SX[k]!, z = SZ[k]!;
    let cost = (1.5 * Math.hypot(x - vx, z - vz) + 0.4 * Math.hypot(x - f.v.x, z - f.v.z)) / cur;
    // Everyone keeps to the same side, so two people never dance on the spot.
    cost += (x * dz - z * dx) / cur > 0.05 ? 0 : 0.06;
    for (let i = 0; i < count; i++) {
      const wx = NS[i] ? 2 * x - f.v.x - NVX[i]! : x - NVX[i]!, wz = NS[i] ? 2 * z - f.v.z - NVZ[i]! : z - NVZ[i]!;
      const t = touch(NX[i]!, NZ[i]!, wx, wz, NR[i]!);
      if (t < 1.6) cost += NW[i]! * (t <= 0 ? 7 : Math.min(7, 0.75 / (t + 0.06)));
    }
    SC[k] = cost;
  }
  const ref = c.nav.nearest(f.pos.x, f.pos.y, f.pos.z, T.a, 0.4, 0.7);
  for (let tries = 0; tries < 4; tries++) {
    let b = 0;
    for (let k = 1; k < n; k++) if (SC[k]! < SC[b]!) b = k;
    const x = SX[b]!, z = SZ[b]!;
    f.avoidX = x; f.avoidZ = z;
    if ((x === 0 && z === 0) || !ref || tries === 3) break;
    const look = Math.min(0.4, (corner + 0.02) / Math.max(0.1, Math.hypot(x, z)));
    if (c.nav.reach(ref, T.a.x, T.a.y, T.a.z, x * look, z * look, f.brave) >= 1) break;
    SC[b]! += 2.5;
  }
  if (Math.hypot(f.avoidX, f.avoidZ) < 0.35 * sp) askRoom(c, f, dx, dz);
  if (f.avoidX === 0 && f.avoidZ === 0) f.avoidX = 1e-5; // "stand still" is an answer too
}

/** Hemmed in by people who are only standing there: they move over. */
function askRoom(c: Ctx, f: Foe, dx: number, dz: number): void {
  for (const o of c.foes) {
    if (o === f || !o.up || o.roomT > 0 || (o.hasGoal && o.holdT <= 0 && Math.hypot(o.v.x, o.v.z) > 0.4)) continue;
    const x = o.pos.x - f.pos.x, z = o.pos.z - f.pos.z, d = Math.hypot(x, z);
    if (d > 1.3 || x * dx + z * dz < -0.1 || Math.abs(o.pos.y - f.pos.y) > 1) continue;
    const side = x * dz - z * dx >= 0 ? 1 : -1;
    for (const k of [side, -side]) {
      const rx = dz * k * 0.9 + dx * 0.45, rz = -dx * k * 0.9 + dz * 0.45;
      if (c.nav.reachFrom(o.pos, rx * 0.8, rz * 0.8) < 1) continue;
      o.roomT = 0.45; o.roomX = rx; o.roomZ = rz;
      break;
    }
  }
}

/** Nobody asked us to move, but someone is on our toes. */
function stepAside(c: Ctx, f: Foe): void {
  f.avoidX = f.avoidZ = 0;
  if (f.act === 'react' || f.act === 'stagger' || f.act === 'getup' || f.act === 'swing') return;
  gather(c, f, 1.1);
  for (let i = 0; i < count; i++) {
    const d = Math.hypot(NX[i]!, NZ[i]!), over = NR[i]! + 0.04 - d;
    if (over > 0 && d > 1e-4) { f.avoidX -= (NX[i]! / d) * over * 6; f.avoidZ -= (NZ[i]! / d) * over * 6; }
  }
  const l = Math.hypot(f.avoidX, f.avoidZ);
  if (l > 1.2) { f.avoidX *= 1.2 / l; f.avoidZ *= 1.2 / l; }
  if (l > 0.05 && c.nav.reachFrom(f.pos, f.avoidX * 0.3, f.avoidZ * 0.3) < 1) f.avoidX = f.avoidZ = 0;
}

/* ------------------------------------------------------------------ legs */
const vel = { x: 0, y: 0, z: 0 } as Vector3;

/** Moves the body for this frame and notices when it is getting nowhere. */
export function walk(c: Ctx, f: Foe): void {
  const m = f.mover, dt = c.dt;
  if (!m) return;
  const { v } = f;
  let ax = f.wantX - v.x, az = f.wantZ - v.z;
  const a = Math.hypot(ax, az), braking = f.wantX * v.x + f.wantZ * v.z < 0 || Math.hypot(f.wantX, f.wantZ) < Math.hypot(v.x, v.z);
  // Turn first, then run: nobody sets off backwards when they mean to face where they are going.
  const w = Math.hypot(f.wantX, f.wantZ), ahead = f.face === 'move' && w > 0.5 && !braking ? (Math.sin(f.yaw) * f.wantX + Math.cos(f.yaw) * f.wantZ) / w : 1;
  const max = f.cfg.accel * (braking ? 1.5 : 1) * Math.min(1, Math.max(0.3, 0.65 + ahead * 0.6)) * dt;
  if (a > max) { ax *= max / a; az *= max / a; }
  v.x += ax; v.z += az;
  const fade = Math.exp(-6.5 * dt);
  f.kickX *= fade; f.kickZ *= fade;
  if (m.grounded) { v.y = -1.5; f.airT = 0; } else { v.y = Math.max(-20, v.y - GRAVITY * dt); f.airT += dt; }
  vel.x = v.x + f.kickX; vel.y = v.y; vel.z = v.z + f.kickZ;
  const x0 = f.pos.x, z0 = f.pos.z;
  m.move(vel, dt);
  f.pos.copy(m.pos);
  const rx = (f.pos.x - x0) / dt, rz = (f.pos.z - z0) / dt;
  f.moved.x = damp(f.moved.x, rx, 22, dt);
  f.moved.z = damp(f.moved.z, rz, 22, dt);
  f.moved.y = 0;
  // Leaning on something: let go of the speed we are not getting.
  if (Math.hypot(rx, rz) < 0.55 * Math.hypot(v.x, v.z)) { v.x = damp(v.x, rx, 9, dt); v.z = damp(v.z, rz, 9, dt); }

  f.stuckT += dt;
  if (f.stuckT < 0.45) return;
  const went = Math.hypot(f.pos.x - f.stuckAt.x, f.pos.z - f.stuckAt.z);
  f.stuckT = 0;
  f.stuckAt.copy(f.pos);
  if (!f.hasGoal || f.arrived || f.holdT > 0 || went > 0.055 * f.speed + 0.02) { if (f.stuckN > 0) f.stuckN--; return; }
  // Getting nowhere: near enough will do; else try again, boot the chair, step aside, and in the end go somewhere else.
  if (left(f) < 0.45) { f.arrived = true; return; }
  f.repath = 0;
  f.brave = false;
  if (++f.stuckN === 1) kickAside(c, f);
  else if (f.stuckN === 2) { f.side = c.rng.sign(); f.sideT = 0.35; } else { f.blocked = true; f.stuckN = 0; }
}

/** A chair in the way gets the boot. */
function kickAside(c: Ctx, f: Foe): void {
  const P = f.path, x = P.pts[P.i * 3]! - f.pos.x, z = P.pts[P.i * 3 + 2]! - f.pos.z, l = Math.hypot(x, z);
  if (P.n === 0 || l < 0.1) return;
  const from = T.b.set(f.pos.x, f.pos.y + 0.4, f.pos.z), dir = T.c.set(x / l, 0, z / l);
  if (!c.physics.raycast(from, dir, 0.95, Mask.Prop, T.hit) || T.hit.ref.kind !== 'prop') return;
  dir.y = 0.35;
  dir.normalize();
  c.physics.hitProp(T.hit.ref.index, T.hit.point, dir, 60, 0);
}
