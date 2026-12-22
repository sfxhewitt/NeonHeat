/**
 * Stand-ins for the physics and animation modules, small enough to run a whole fight in Node: solid boxes, sliding
 * cylinders, one-piece rag dolls and a stick-figure animator. Used by the AI tests, and by the AI lab with ?fake.
 */
import { Quaternion, Vector3 } from 'three';
import rig from '../content/rig.json';
import {
  BONE_COUNT, Mask, type AnimAction, type AnimInput, type Animator, type BodyRef, type EventBus, type HitOptions, type LevelData, type Mover, type PhysicsApi, type PropBody,
  type PropDef, type Ragdoll, type RayHit, type Surface, type WorldPose,
} from '../src/core/contracts';
import { clamp, damp, lerp, Rng } from '../src/core/math';

interface Solid { c: Vector3; h: Vector3; cos: number; sin: number; mat: Surface; gate: string | null; on: boolean }
interface Pane { id: string; s: Solid; hp: number; alive: boolean }

const STEP = 0.35;
const G = 9.81;
const UP = new Vector3(0, 1, 0);

/** Yaw of a rotation that only turns about the vertical (all the fakes support). */
const yawOf = (q: readonly number[] | undefined): number => (q ? Math.atan2(2 * (q[3]! * q[1]! + q[0]! * q[2]!), 1 - 2 * (q[1]! * q[1]! + q[2]! * q[2]!)) : 0);
const solid = (c: readonly number[], h: readonly number[], q: readonly number[] | undefined, mat: Surface, gate: string | null = null): Solid => {
  const y = yawOf(q);
  return { c: new Vector3(c[0], c[1], c[2]), h: new Vector3(h[0], h[1], h[2]), cos: Math.cos(y), sin: Math.sin(y), mat, gate, on: true };
};

class FakeMover implements Mover {
  readonly pos = new Vector3();
  readonly vel = new Vector3();
  grounded = true;
  floor: Surface = 'concrete';
  low = false;
  on = true;
  constructor(readonly id: number, readonly r: number, readonly h: number, pos: Vector3, private w: FakePhysics) {
    this.pos.copy(pos);
  }
  move(v: Vector3, dt: number): void {
    if (dt <= 0) return;
    const { pos, w } = this;
    const x0 = pos.x, y0 = pos.y, z0 = pos.z;
    const n = Math.max(1, Math.ceil((Math.hypot(v.x, v.z) * dt) / (this.r * 0.5)));
    const h = this.low ? 0.7 : this.h;
    for (let k = 0; k < n; k++) {
      pos.x += (v.x * dt) / n;
      pos.z += (v.z * dt) / n;
      for (const s of w.solids) if (s.on && s.c.y + s.h.y > pos.y + STEP && s.c.y - s.h.y < pos.y + h) w.pushOut(this, s);
      if (Math.hypot(v.x, v.z) > 4.2) { const p = w.paneOn(w.at.set(pos.x, pos.y + h / 2, pos.z), w.at2.set(v.x, 0, v.z).normalize(), this.r + 0.1); if (p) w.smash(p, pos, w.at2, 5); }
      for (const p of w.panes) if (p.alive && p.s.c.y + p.s.h.y > pos.y + STEP && p.s.c.y - p.s.h.y < pos.y + h) w.pushOut(this, p.s);
      for (const m of w.movers.values()) {
        if (m === this || !m.on || Math.abs(m.pos.y - pos.y) > 1.5) continue;
        const dx = pos.x - m.pos.x, dz = pos.z - m.pos.z, d = Math.hypot(dx, dz), need = this.r + m.r;
        if (d < need && d > 1e-5) { pos.x = m.pos.x + (dx / d) * need; pos.z = m.pos.z + (dz / d) * need; }
      }
      for (const p of w.props) {
        const def = w.defs[p.type];
        if (!p.alive || !def || p.pos.y > pos.y + h || p.pos.y + def.half[1] < pos.y + STEP * 0.5) continue;
        const dx = pos.x - p.pos.x, dz = pos.z - p.pos.z, d = Math.hypot(dx, dz), need = this.r + def.half[0];
        if (d < need && d > 1e-5) {
          const give = def.fixed ? 0 : clamp(20 / def.mass, 0.1, 0.8), over = need - d;
          (p as FakeProp).shove((-dx / d) * over * give, (-dz / d) * over * give);
          pos.x += (dx / d) * over * (1 - give); pos.z += (dz / d) * over * (1 - give);
        }
      }
    }
    pos.y += v.y * dt;
    const g = w.ground(pos.x, pos.z, Math.max(y0, pos.y) + STEP, this.r * 0.75, this);
    const was = this.grounded;
    this.grounded = v.y <= 0 && (pos.y <= g + 0.02 || (was && pos.y - g < STEP));
    if (this.grounded) pos.y = g;
    this.vel.set((pos.x - x0) / dt, (pos.y - y0) / dt, (pos.z - z0) / dt);
  }
  teleport(p: Vector3): void { this.pos.copy(p); this.vel.set(0, 0, 0); this.grounded = true; }
  setLow(low: boolean): void { this.low = low; }
  setEnabled(on: boolean): void { this.on = on; }
}

class FakeProp implements PropBody {
  readonly pos = new Vector3();
  readonly quat = new Quaternion();
  readonly vel = new Vector3();
  alive = true;
  asleep = true;
  hp: number;
  constructor(readonly index: number, readonly type: string, readonly def: PropDef) { this.hp = def.hp; }
  shove(x: number, z: number): void { this.pos.x += x; this.pos.z += z; this.asleep = false; }
}

/** One rigid piece in the shape of a person. */
class FakeRagdoll implements Ragdoll {
  readonly pose: WorldPose = { p: new Float32Array(BONE_COUNT * 3), q: new Float32Array(BONE_COUNT * 4) };
  readonly pelvis = new Vector3();
  readonly velocity = new Vector3();
  stacked = 0;
  hits = 0;
  airborne = true;
  airTime = 0;
  restTime = 0;
  tone = 0;
  dead = false;
  private bank = new Vector3();
  private off = new Float32Array(BONE_COUNT * 3);
  private q0 = new Float32Array(BONE_COUNT * 4);
  private turn = new Quaternion();
  private spin = new Vector3();
  private tq = new Quaternion();
  private tv = new Vector3();
  constructor(readonly id: number, src: WorldPose, vel: Vector3, private w: FakePhysics) {
    this.pelvis.set(src.p[0]!, src.p[1]!, src.p[2]!);
    this.velocity.copy(vel);
    for (let i = 0; i < BONE_COUNT; i++) {
      for (let a = 0; a < 3; a++) this.off[i * 3 + a] = src.p[i * 3 + a]! - src.p[a]!;
      for (let a = 0; a < 4; a++) this.q0[i * 4 + a] = src.q[i * 4 + a]!;
    }
    this.write(-1e9);
  }
  hit(_bone: number, _point: Vector3, dir: Vector3, o: HitOptions): void {
    this.velocity.addScaledVector(dir, o.push);
    this.velocity.y += o.lift;
    this.spin.x += dir.z * o.spin * 0.5;
    this.spin.z -= dir.x * o.spin * 0.5;
    this.spin.y += this.w.rng.range(-0.3, 0.3) * o.spin;
    this.hits++;
    this.restTime = 0;
    if (o.stack > 0) { this.stacked += o.stack; this.bank.addScaledVector(dir, o.stack); }
  }
  release(): void {
    if (this.stacked <= 0) return;
    const sp = Math.min(16, this.bank.length());
    if (sp > 0.1) {
      this.bank.normalize();
      this.velocity.addScaledVector(this.bank, sp);
      this.velocity.y += sp * 0.35;
      this.w.bus.emit('launch', { id: this.id, pos: this.pelvis, dir: this.bank, speed: sp, hits: this.hits });
    }
    this.stacked = 0;
    this.bank.set(0, 0, 0);
  }
  remove(): void { this.dead = true; this.w.dropRagdoll(this); }
  step(dt: number, burn: number): void {
    const { pelvis, velocity: v, w } = this;
    if (this.airborne) v.y -= G * dt * lerp(1, 0.55, burn);
    const sp = v.length();
    let touch = false;
    if (sp > 1e-3) {
      const d = this.tv.copy(v).multiplyScalar(1 / sp);
      if (w.cast(pelvis, d, sp * dt + 0.2, true)) {
        const n = w.cn, into = -v.dot(n);
        if (into > 0) {
          if (into > 1.5) w.bus.emit('bodyImpact', { id: this.id, pos: w.cp, normal: n, speed: into, surface: w.cs });
          v.addScaledVector(n, into * 1.25);
          v.multiplyScalar(0.72);
          this.spin.multiplyScalar(0.6);
        }
        touch = true;
      }
      const pane = w.paneOn(pelvis, d, sp * dt + 0.2);
      if (pane && sp > 3) { w.smash(pane, pelvis, d, sp); v.multiplyScalar(0.85); }
      pelvis.addScaledVector(v, dt);
    }
    const g = w.ground(pelvis.x, pelvis.z, pelvis.y + 0.3, 0.1, null);
    const lying = pelvis.y - g < 0.24;
    if (lying) {
      if (v.y < 0) { if (v.y < -1.5) w.bus.emit('bodyImpact', { id: this.id, pos: pelvis, normal: UP, speed: -v.y, surface: 'concrete' }); v.y = v.y < -2 ? -v.y * 0.25 : 0; }
      pelvis.y = Math.max(pelvis.y, g + 0.16);
      v.x = damp(v.x, 0, 3.2, dt); v.z = damp(v.z, 0, 3.2, dt);
      this.spin.multiplyScalar(Math.exp(-6 * dt));
      touch = true;
      // Tip over until the spine is flat.
      const s = this.tv.set(this.off[9]!, this.off[10]!, this.off[11]!).applyQuaternion(this.turn).normalize();
      if (Math.abs(s.y) > 0.08) { this.spin.x += s.z * Math.sign(s.y || 1) * 14 * dt + s.y * 6 * dt; this.spin.z -= s.x * Math.sign(s.y || 1) * 14 * dt; }
    }
    this.airborne = !lying;
    this.airTime = touch ? 0 : this.airTime + dt;
    const a = this.spin.length() * dt;
    if (a > 1e-6) this.turn.premultiply(this.tq.setFromAxisAngle(this.tv.copy(this.spin).normalize(), Math.min(a, 1)));
    this.restTime = lying && v.lengthSq() < 0.1 ? this.restTime + dt : 0;
    this.write(g);
  }
  private write(floor: number): void {
    const { p, q } = this.pose;
    for (let i = 0; i < BONE_COUNT; i++) {
      this.tv.set(this.off[i * 3]!, this.off[i * 3 + 1]!, this.off[i * 3 + 2]!).applyQuaternion(this.turn).add(this.pelvis);
      p[i * 3] = this.tv.x; p[i * 3 + 1] = Math.max(this.tv.y, floor + 0.05); p[i * 3 + 2] = this.tv.z;
      this.tq.set(this.q0[i * 4]!, this.q0[i * 4 + 1]!, this.q0[i * 4 + 2]!, this.q0[i * 4 + 3]!).premultiply(this.turn);
      q[i * 4] = this.tq.x; q[i * 4 + 1] = this.tq.y; q[i * 4 + 2] = this.tq.z; q[i * 4 + 3] = this.tq.w;
    }
  }
}

export class FakePhysics implements PhysicsApi {
  solids: Solid[] = [];
  panes: Pane[] = [];
  props: FakeProp[] = [];
  ragdolls: FakeRagdoll[] = [];
  movers = new Map<number, FakeMover>();
  defs: Record<string, PropDef> = {};
  rng = new Rng(7);
  stats = { bodies: 0, active: 0, ms: 0 };
  /** As the real module exposes it: a body or prop ran into a standing person. */
  onActorStruck: ((actorId: number, vel: Vector3, by: BodyRef) => void) | null = null;
  readonly cn = new Vector3();
  readonly cp = new Vector3();
  cs: Surface = 'concrete';
  readonly at = new Vector3();
  readonly at2 = new Vector3();
  private td = new Vector3();
  private struck = new Map<number, number>();
  private clock = 0;
  constructor(readonly bus: EventBus) {}

  async init(): Promise<void> { /* nothing to load */ }
  loadLevel(level: LevelData, props: Record<string, PropDef>): void {
    this.clear();
    this.defs = props;
    for (const b of level.colliders) this.solids.push(solid(b.c, b.h, b.q, b.mat));
    for (const h of level.hulls) {
      const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
      h.points.forEach((v, i) => { lo[i % 3] = Math.min(lo[i % 3]!, v); hi[i % 3] = Math.max(hi[i % 3]!, v); });
      this.solids.push(solid(lo.map((v, i) => (v + hi[i]!) / 2), lo.map((v, i) => (hi[i]! - v) / 2), undefined, h.mat));
    }
    for (const g of level.gates) {
      const s = solid(g.collider.c, g.collider.h, g.collider.q, g.collider.mat, g.id);
      s.on = g.start === 'closed';
      this.solids.push(s);
    }
    for (const p of level.glass) this.panes.push({ id: p.id, s: solid(p.pos, [p.size[0] / 2, p.size[1] / 2, Math.max(0.02, p.size[2] / 2)], p.q, 'glass'), hp: 20, alive: true });
    for (const p of level.props) if (props[p.type]) this.spawnProp(p.type, new Vector3(...p.pos), new Quaternion(...p.q), new Vector3());
  }
  clear(): void { this.solids = []; this.panes = []; this.props = []; this.ragdolls = []; this.movers.clear(); this.struck.clear(); }

  step(dt: number, burn: number): void {
    const t0 = performance.now();
    this.clock += dt;
    for (const r of [...this.ragdolls]) r.step(dt, burn);
    for (const p of this.props) {
      if (!p.alive || p.asleep) continue;
      p.vel.y -= G * dt;
      p.pos.addScaledVector(p.vel, dt);
      const g = this.ground(p.pos.x, p.pos.z, p.pos.y + 0.1, 0.05, null) + p.def.half[1];
      if (p.pos.y <= g) { p.pos.y = g; p.vel.y = p.vel.y < -1.5 ? -p.vel.y * 0.2 : 0; p.vel.x = damp(p.vel.x, 0, 4, dt); p.vel.z = damp(p.vel.z, 0, 4, dt); }
      if (p.vel.lengthSq() < 0.02) { p.asleep = true; p.vel.set(0, 0, 0); }
    }
    for (const r of this.ragdolls) {
      const sp = r.velocity.length();
      if (sp < 3) continue;
      for (const m of this.movers.values()) {
        if (!m.on || m.id === 0 || m.id === r.id || Math.hypot(m.pos.x - r.pelvis.x, m.pos.z - r.pelvis.z) > m.r + 0.32 || r.pelvis.y < m.pos.y - 0.2 || r.pelvis.y > m.pos.y + m.h + 0.2) continue;
        const k = r.id * 4096 + m.id;
        if ((this.struck.get(k) ?? -9) > this.clock - 0.5) continue;
        this.struck.set(k, this.clock);
        this.onActorStruck?.(m.id, r.velocity, { kind: 'ragdoll', id: r.id, bone: 0 });
        r.velocity.multiplyScalar(0.6);
      }
    }
    this.stats.bodies = this.ragdolls.length + this.props.length;
    this.stats.ms = performance.now() - t0;
  }

  /** Ray against one yawed box: entry distance or -1. Normal in td when it is the closest so far. */
  private ray(s: Solid, o: Vector3, d: Vector3, max: number, n: Vector3): number {
    const px = o.x - s.c.x, py = o.y - s.c.y, pz = o.z - s.c.z;
    const ox = s.cos * px - s.sin * pz, oz = s.sin * px + s.cos * pz, dx = s.cos * d.x - s.sin * d.z, dz = s.sin * d.x + s.cos * d.z;
    let t0 = -Infinity, t1 = max, ax = 0;
    for (let a = 0; a < 3; a++) {
      const p = a === 0 ? ox : a === 1 ? py : oz, v = a === 0 ? dx : a === 1 ? d.y : dz, h = a === 0 ? s.h.x : a === 1 ? s.h.y : s.h.z;
      if (Math.abs(v) < 1e-9) { if (Math.abs(p) > h) return -1; continue; }
      let a0 = (-h - p) / v, a1 = (h - p) / v;
      if (a0 > a1) { const k = a0; a0 = a1; a1 = k; }
      if (a0 > t0) { t0 = a0; ax = a; }
      if (a1 < t1) t1 = a1;
      if (t0 > t1) return -1;
    }
    if (t0 < 0) return -1;
    if (ax === 1) n.set(0, -Math.sign(d.y), 0);
    else if (ax === 0) { const k = -Math.sign(dx); n.set(k * s.cos, 0, -k * s.sin); } else { const k = -Math.sign(dz); n.set(k * s.sin, 0, k * s.cos); }
    return t0;
  }
  /** Closest static hit into cp, cn, cs. */
  cast(o: Vector3, d: Vector3, max: number, gates: boolean): boolean {
    let best = max, hit = false;
    for (const s of this.solids) {
      if (!s.on || (!gates && s.gate)) continue;
      const t = this.ray(s, o, d, best, this.td);
      if (t >= 0 && t < best) { best = t; hit = true; this.cn.copy(this.td); this.cs = s.mat; }
    }
    if (hit) this.cp.copy(o).addScaledVector(d, best);
    return hit;
  }
  paneOn(o: Vector3, d: Vector3, max: number): Pane | null {
    for (const p of this.panes) if (p.alive && this.ray(p.s, o, d, max, this.td) >= 0) return p;
    return null;
  }
  raycast(from: Vector3, dir: Vector3, max: number, mask: number, out: RayHit): boolean {
    let best = max, ref: BodyRef | null = null;
    if (mask & Mask.Static && this.cast(from, dir, best, true)) {
      best = this.cp.distanceTo(from); ref = { kind: 'static' }; out.normal.copy(this.cn); out.surface = this.cs;
    }
    if (mask & Mask.Glass) for (const p of this.panes) {
      if (!p.alive) continue;
      const t = this.ray(p.s, from, dir, best, this.td);
      if (t >= 0 && t < best) { best = t; ref = { kind: 'glass', id: p.id }; out.normal.copy(this.td); out.surface = 'glass'; }
    }
    if (mask & Mask.Prop) for (const p of this.props) {
      if (!p.alive) continue;
      const t = sphere(from, dir, p.pos.x, p.pos.y, p.pos.z, Math.max(p.def.half[0], p.def.half[1]) * 0.95);
      if (t >= 0 && t < best) { best = t; ref = { kind: 'prop', index: p.index }; out.normal.copy(dir).negate(); out.surface = p.def.surface; }
    }
    if (mask & Mask.Ragdoll) for (const r of this.ragdolls) for (const b of [0, 3, 5, 15, 19]) {
      const t = sphere(from, dir, r.pose.p[b * 3]!, r.pose.p[b * 3 + 1]!, r.pose.p[b * 3 + 2]!, b < 6 ? 0.2 : 0.12);
      if (t >= 0 && t < best) { best = t; ref = { kind: 'ragdoll', id: r.id, bone: b }; out.normal.copy(dir).negate(); out.surface = 'fabric'; }
    }
    if (mask & Mask.Actor) for (const m of this.movers.values()) {
      if (!m.on) continue;
      const t = sphere(from, dir, m.pos.x, m.pos.y + 1, m.pos.z, 0.5);
      if (t >= 0 && t < best) { best = t; ref = { kind: 'actor', id: m.id }; out.normal.copy(dir).negate(); out.surface = 'fabric'; }
    }
    if (!ref) return false;
    out.ref = ref;
    out.dist = best;
    out.point.copy(from).addScaledVector(dir, best);
    return true;
  }
  clearLine(a: Vector3, b: Vector3): boolean {
    const d = lineDir.copy(b).sub(a), l = d.length();
    if (l < 1e-4) return true;
    d.multiplyScalar(1 / l);
    return !this.cast(a, d, l, true) && !this.paneOn(a, d, l);
  }
  pushOut(m: { pos: Vector3; r: number }, s: Solid): void {
    const px = m.pos.x - s.c.x, pz = m.pos.z - s.c.z;
    const lx = s.cos * px - s.sin * pz, lz = s.sin * px + s.cos * pz;
    if (Math.abs(lx) > s.h.x + m.r || Math.abs(lz) > s.h.z + m.r) return;
    const cx = clamp(lx, -s.h.x, s.h.x), cz = clamp(lz, -s.h.z, s.h.z);
    let nx = lx - cx, nz = lz - cz, d = Math.hypot(nx, nz);
    if (d >= m.r) return;
    let out = m.r - d;
    if (d < 1e-6) { // inside: leave by the nearest face
      const ex = s.h.x - Math.abs(lx), ez = s.h.z - Math.abs(lz);
      if (ex < ez) { nx = Math.sign(lx) || 1; nz = 0; out = ex + m.r; } else { nx = 0; nz = Math.sign(lz) || 1; out = ez + m.r; }
      d = 1;
    }
    nx = (nx / d) * out; nz = (nz / d) * out;
    m.pos.x += s.cos * nx + s.sin * nz;
    m.pos.z += -s.sin * nx + s.cos * nz;
  }
  /** Highest top at or below `y` under a disc. */
  ground(x: number, z: number, y: number, r: number, who: FakeMover | null): number {
    let best = -50;
    for (const s of this.solids) {
      if (!s.on) continue;
      const top = s.c.y + s.h.y;
      if (top > y || top <= best) continue;
      const px = x - s.c.x, pz = z - s.c.z, lx = Math.abs(s.cos * px - s.sin * pz), lz = Math.abs(s.sin * px + s.cos * pz);
      const ox = Math.max(0, lx - s.h.x), oz = Math.max(0, lz - s.h.z);
      if (ox * ox + oz * oz <= r * r) { best = top; if (who) who.floor = s.mat; }
    }
    return best;
  }
  createMover(id: number, radius: number, height: number, pos: Vector3): Mover {
    const m = new FakeMover(id, radius, height, pos, this);
    this.movers.set(id, m);
    return m;
  }
  removeMover(id: number): void { this.movers.delete(id); }
  spawnRagdoll(id: number, pose: WorldPose, vel: Vector3, o: { mass?: number; tone?: number; heavy?: boolean }): Ragdoll {
    const r = new FakeRagdoll(id, pose, vel, this);
    r.tone = o.tone ?? 0;
    this.ragdolls.push(r);
    return r;
  }
  dropRagdoll(r: FakeRagdoll): void { const i = this.ragdolls.indexOf(r); if (i >= 0) this.ragdolls.splice(i, 1); }
  spawnProp(type: string, pos: Vector3, quat: Quaternion, vel: Vector3): PropBody {
    const def = this.defs[type];
    if (!def) throw new Error(`no prop ${type}`);
    const p = new FakeProp(this.props.length, type, def);
    p.pos.copy(pos); p.quat.copy(quat); p.vel.copy(vel);
    p.asleep = vel.lengthSq() === 0;
    this.props.push(p);
    return p;
  }
  hitProp(index: number, point: Vector3, dir: Vector3, impulse: number, damage: number): void {
    const p = this.props[index];
    if (!p?.alive || p.def.fixed) return;
    p.vel.addScaledVector(dir, impulse / p.def.mass);
    p.asleep = false;
    if (p.hp > 0 && (p.hp -= damage) <= 0) {
      p.alive = false;
      this.bus.emit('propBreak', { index, type: p.type, pos: p.pos, vel: p.vel });
      if (p.def.breaks === 'explode') { this.blast(p.pos, 3.6, 8, 4); this.bus.emit('explosion', { pos: p.pos, radius: 3.6, power: 1, kind: 'barrel' }); }
    }
    void point;
  }
  smash(p: Pane, pos: Vector3, dir: Vector3, force: number): void {
    p.alive = false;
    this.bus.emit('glassBreak', { id: p.id, pos, dir, force });
  }
  hitGlass(id: string, point: Vector3, dir: Vector3, damage: number): void {
    const p = this.panes.find((x) => x.id === id);
    if (!p?.alive) return;
    p.hp -= damage;
    if (p.hp <= 0) this.smash(p, point, dir, 4); else this.bus.emit('glassHit', { id, pos: point, dir, crack: 1 - p.hp / 20 });
  }
  setGate(id: string, open: boolean): void { for (const s of this.solids) if (s.gate === id) s.on = !open; }
  blast(pos: Vector3, radius: number, push: number, lift: number): void {
    const d = new Vector3();
    for (const r of this.ragdolls) {
      const l = d.copy(r.pelvis).sub(pos).length();
      if (l < radius) r.hit(0, pos, d.normalize(), { push: push * (1 - l / radius), lift: lift * (1 - l / radius), spin: 5, stack: 0 });
    }
    for (const p of this.panes) if (p.alive && p.s.c.distanceTo(pos) < radius) this.smash(p, p.s.c, UP, push);
    for (const p of this.props) if (p.alive && p.pos.distanceTo(pos) < radius && !p.def.fixed) { p.vel.add(d.copy(p.pos).sub(pos).normalize().multiplyScalar(push * 0.6)); p.vel.y += lift; p.asleep = false; }
  }
  releaseStacks(): void { for (const r of this.ragdolls) r.release(); }
}
const lineDir = new Vector3();

/** Ray to sphere: entry distance or -1. */
function sphere(o: Vector3, d: Vector3, x: number, y: number, z: number, r: number): number {
  const px = o.x - x, py = o.y - y, pz = o.z - z, b = px * d.x + py * d.y + pz * d.z, c = px * px + py * py + pz * pz - r * r;
  const k = b * b - c;
  if (k < 0 || (c > 0 && b > 0)) return -1;
  return Math.max(0, -b - Math.sqrt(k));
}

/* ------------------------------------------------------------------ animator */
const HEAD = rig.bones.map((b) => b.head as [number, number, number]);
const LENGTH: Partial<Record<AnimAction, number>> = { roll: 0.75, getup: 1.1, stagger: 0.6, melee: 0.6, throw: 0.8, knockdown: 0.9, dive: 0.8, diveland: 0.4, vault: 0.7 };

/** Bind pose moved to pos and yaw, with just enough posture to read: knees bend, legs swing, arms aim. */
export class FakeAnimator implements Animator {
  readonly pose: WorldPose = { p: new Float32Array(BONE_COUNT * 3), q: new Float32Array(BONE_COUNT * 4) };
  action: AnimAction = 'none';
  actionTime = 0;
  actionLength = 0;
  crouch = 0;
  aim = 0;
  private phase = 0;
  private lean = 0;
  private leanX = 0;
  private yaw = 0;
  private aimYaw = 0;
  private pitch = 0;
  private pos = new Vector3();
  private kick = 0;
  private q = new Quaternion();
  private v = new Vector3();
  play(a: AnimAction, o?: { speed?: number }): void { this.action = a; this.actionTime = 0; this.actionLength = (LENGTH[a] ?? 0) / (o?.speed ?? 1); }
  recoil(s: number): void { this.kick = Math.min(1, this.kick + s * 0.4); }
  startReload(): void { /* no hands to do it with */ }
  flinch(_b: number, dir: Vector3, power: number): void { this.lean += (dir.z * Math.cos(this.yaw) + dir.x * Math.sin(this.yaw)) * power * 0.3; this.leanX += (dir.x * Math.cos(this.yaw) - dir.z * Math.sin(this.yaw)) * power * 0.3; }
  fromRagdoll(): void { this.play('getup'); this.crouch = 1; }
  updateExtras(): void { /* no coat */ }
  update(i: AnimInput): void {
    const { dt } = i;
    if (this.action !== 'none') {
      this.actionTime += dt;
      if (this.actionLength > 0 && this.actionTime >= this.actionLength) this.action = 'none';
    }
    const a = this.action, low = a === 'cower' || a === 'crouch' || a === 'roll' || a === 'getup' || a === 'knockdown';
    this.crouch = damp(this.crouch, low ? 1 : i.crouch, 12, dt);
    this.aim = damp(this.aim, a === 'none' ? i.aiming : 0, 12, dt);
    this.lean = damp(this.lean, a === 'stagger' ? -0.35 : 0, 6, dt);
    this.leanX = damp(this.leanX, 0, 6, dt);
    this.kick = damp(this.kick, 0, 14, dt);
    this.yaw = i.yaw; this.aimYaw = i.aimYaw; this.pitch = i.aimPitch; this.pos.copy(i.pos);
    const sp = Math.hypot(i.vel.x, i.vel.z), fwd = i.vel.x * Math.sin(i.yaw) + i.vel.z * Math.cos(i.yaw), side = i.vel.x * Math.cos(i.yaw) - i.vel.z * Math.sin(i.yaw);
    this.phase += (sp * dt * Math.PI) / (0.55 + sp * 0.14);
    this.build(sp, sp > 0.1 ? fwd / sp : 1, sp > 0.1 ? side / sp : 0);
  }
  private put(i: number, x: number, y: number, z: number): void {
    const s = Math.sin(this.yaw), c = Math.cos(this.yaw), k = y * 0.6;
    x += this.leanX * k * 0.5; z += this.lean * k * 0.5;
    this.pose.p[i * 3] = this.pos.x + x * c + z * s;
    this.pose.p[i * 3 + 1] = this.pos.y + y;
    this.pose.p[i * 3 + 2] = this.pos.z - x * s + z * c;
  }
  /** Turn bone i so its rest direction points from joint i to joint j. */
  private point(i: number, j: number, rx: number, ry: number, rz: number): void {
    const p = this.pose.p;
    this.v.set(p[j * 3]! - p[i * 3]!, p[j * 3 + 1]! - p[i * 3 + 1]!, p[j * 3 + 2]! - p[i * 3 + 2]!).normalize().applyAxisAngle(UP, -this.yaw);
    this.q.setFromUnitVectors(rest.set(rx, ry, rz), this.v).premultiply(yq.setFromAxisAngle(UP, this.yaw));
    this.pose.q.set([this.q.x, this.q.y, this.q.z, this.q.w], i * 4);
  }
  private build(sp: number, fwd: number, side: number): void {
    const cr = this.crouch, hip = 0.93 - cr * 0.42, dy = hip - 0.93;
    yq.setFromAxisAngle(UP, this.yaw);
    for (let i = 0; i < BONE_COUNT; i++) {
      this.put(i, HEAD[i]![0], HEAD[i]![1] + dy, HEAD[i]![2] + cr * (HEAD[i]![1] - 0.9) * 0.35);
      this.pose.q.set([yq.x, yq.y, yq.z, yq.w], i * 4);
    }
    const swing = Math.min(0.42, sp * 0.13);
    for (const [k, sg] of [[14, 1], [18, -1]] as const) {
      const ph = this.phase + (sg > 0 ? 0 : Math.PI), off = Math.sin(ph) * swing, up = Math.max(0, Math.cos(ph)) * Math.min(0.16, sp * 0.06);
      const fx = 0.1 * sg + off * side, fz = off * fwd - cr * 0.12, fy = 0.09 + up;
      this.put(k + 1, 0.1 * sg + off * side * 0.4, (hip + fy) / 2, (fz + 0.02) / 2 + 0.1 + cr * 0.28);
      this.put(k + 2, fx, fy, fz);
      this.put(k + 3, fx, 0.02 + up, fz + 0.14);
      this.point(k, k + 1, 0, -1, 0); this.point(k + 1, k + 2, 0, -1, 0);
    }
    const sh = 1.44 + dy, z0 = cr * 0.18, ay = this.aimYaw - this.yaw, a = this.aim, swingArm = this.action === 'melee' ? Math.sin(Math.min(1, this.actionTime / Math.max(0.01, this.actionLength)) * Math.PI) : 0;
    for (const [k, sg] of [[7, 1], [11, -1]] as const) {
      const reach = 0.5 - this.kick * 0.12, hx = lerp(0.24 * sg, 0.05 * sg + Math.sin(ay) * reach, a), hz = lerp(0.12 - Math.sin(this.phase) * sg * swing * 0.7, Math.cos(ay) * reach, a) + swingArm * 0.6 * (sg < 0 ? 1 : 0);
      const hy = lerp(sh - 0.5, sh - 0.06 + Math.sin(this.pitch) * reach, a) + swingArm * 0.5 * (sg < 0 ? 1 : 0);
      this.put(k + 1, (0.19 * sg + hx) / 2 + 0.1 * sg, (sh + hy) / 2 - 0.08, (z0 + hz) / 2);
      this.put(k + 2, hx, hy, hz + z0);
      this.point(k, k + 1, sg, 0, 0); this.point(k + 1, k + 2, sg, 0, 0);
      this.pose.q.set(this.pose.q.subarray((k + 1) * 4, (k + 1) * 4 + 4), (k + 2) * 4);
    }
  }
  weaponSocket(side: 'l' | 'r', p: Vector3, q: Quaternion): void {
    const i = side === 'l' ? 9 : 13;
    p.set(this.pose.p[i * 3]!, this.pose.p[i * 3 + 1]!, this.pose.p[i * 3 + 2]!);
    q.setFromAxisAngle(UP, lerp(this.yaw, this.aimYaw, this.aim)).multiply(yq.setFromAxisAngle(rest.set(1, 0, 0), lerp(1, -this.pitch, this.aim)));
  }
}
const yq = new Quaternion();
const rest = new Vector3();
