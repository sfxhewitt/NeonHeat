/**
 * Physics for SLOWBURN on Jolt. `createPhysics(bus)` gives the PhysicsApi of the contracts plus `onActorStruck`, called when a
 * flying body or prop hits a living mover (bowl them over there), and a few read-outs for tests and labs.
 *
 * World time only: step() takes the already slowed delta. In Slowburn the steps are simply tiny.
 */
import { Vector3 } from 'three';
import type { Quaternion } from 'three';
import type { BodyRef, EventBus, GameEvents, Gate, LevelData, Mover, PhysicsApi, PropBody, PropDef, RayHit, Ragdoll, Surface, WorldPose } from '../core/contracts';
import { clamp01, Rng } from '../core/math';
import { Contacts } from './contacts';
import { Pane } from './glass';
import { BodyHandle, createWorld, Layer } from './jolt';
import type { Jolt, JoltLoader, World } from './jolt';
import { MoverImpl } from './mover';
import { looseProp, PropImpl, propShape } from './props';
import { selfFilter } from './body';
import type { Env } from './body';
import { RagdollImpl } from './ragdoll';
import { Kind, Registry } from './registry';
import { boxShape, hullShape } from './shapes';
import { tuning } from './skeleton';
import { len3 } from './vec';

export type { JoltLoader, JoltModule } from './jolt';

export interface PhysicsOptions {
  /** Where Jolt comes from. Default: the browser build, or the embedded one with `node`. */
  load?: JoltLoader;
  /** Running in Node (tests, tools): use the build with the WASM inside the script. */
  node?: boolean;
  seed?: number;
}
export interface PhysicsImpl extends PhysicsApi {
  /** A ragdoll or a fast prop is running into a living mover at `vel`. Remove the mover and spawn a ragdoll here to have them
   *  bowled over; leave it alone and the body bounces off them. Called between sub-steps; `vel` is reused. */
  onActorStruck?: ((actorId: number, vel: Vector3, by: BodyRef) => void) | null;
  /** World seconds simulated since the level was loaded. */
  readonly time: number;
  /** Worst gap in any joint of a ragdoll right now, metres. */
  jointGap(r: Ragdoll): number;
  /** Unbroken pane ids, for labs and tests. */
  glassLeft(): number;
  /** Bytes in use inside the WASM heap. */
  memory(): number;
  /** Test hook: fills a ragdoll's bodies with NaN, the way a solver blow-up would. */
  poison(r: Ragdoll): void;
  /** Frees the whole world. */
  dispose(): void;
}

const W = tuning.world, G = tuning.glass, P = tuning.props, E = tuning.events, BL = tuning.blast;

interface GateState {
  data: Gate;
  handle: BodyHandle;
  rec: number;
  open: boolean;
}

export function createPhysics(bus: EventBus, opts: PhysicsOptions = {}): PhysicsImpl {
  return new Engine(bus, opts);
}

/** Kept out of the browser bundle: Vite must not follow this one. */
const NODE_BUILD = './load-node';
const nodeLoader: JoltLoader = async () => ((await import(/* @vite-ignore */ NODE_BUILD)) as { loadJoltNode: JoltLoader }).loadJoltNode();
const browserLoader: JoltLoader = async () => (await import('./load-browser')).loadJolt();

class Engine implements PhysicsImpl {
  onActorStruck?: ((actorId: number, vel: Vector3, by: BodyRef) => void) | null;
  readonly ragdolls: RagdollImpl[] = [];
  readonly props: PropImpl[] = [];
  readonly stats = { bodies: 0, active: 0, ms: 0 };

  private w!: World;
  private reg!: Registry;
  private env!: Env;
  private contacts!: Contacts;
  private readonly rng: Rng;
  private readonly statics: { handle: BodyHandle; rec: number }[] = [];
  private readonly panes = new Map<string, Pane>();
  private readonly paneList: Pane[] = [];
  private readonly gates = new Map<string, GateState>();
  private readonly movers = new Map<number, MoverImpl>();
  private readonly pool: RagdollImpl[] = [];
  private readonly shapes = new Map<string, Jolt.Shape>();
  private defs: Record<string, PropDef> = {};
  private floorY = -1000;
  private groups = 0;
  private filter!: Jolt.GroupFilterTable;
  private fuses = 0;

  // Ray casting, reused.
  private ray!: Jolt.RRayCast;
  private rayS!: Jolt.RayCastSettings;
  private nearest!: Jolt.CastRayClosestHitCollisionCollector;
  private any!: Jolt.CastRayAnyHitCollisionCollector;

  // Event payloads, reused.
  private readonly evBody: GameEvents['bodyImpact'] = { id: 0, pos: new Vector3(), normal: new Vector3(), speed: 0, surface: 'concrete' };
  private readonly evProp: GameEvents['propImpact'] = { type: '', pos: new Vector3(), speed: 0, surface: 'wood' };
  private readonly evBreak: GameEvents['propBreak'] = { index: 0, type: '', pos: new Vector3(), vel: new Vector3() };
  private readonly evGlass: GameEvents['glassBreak'] = { id: '', pos: new Vector3(), dir: new Vector3(), force: 0 };
  private readonly evCrack: GameEvents['glassHit'] = { id: '', pos: new Vector3(), dir: new Vector3(), crack: 0 };
  private readonly evLaunch: GameEvents['launch'] = { id: 0, pos: new Vector3(), dir: new Vector3(), speed: 0, hits: 0 };
  private readonly evBoom: GameEvents['explosion'] = { pos: new Vector3(), radius: 0, power: 0, kind: 'barrel' };
  private readonly tmp = new Vector3();
  private readonly tmp2 = new Vector3();
  private readonly rayHit: RayHit = { point: new Vector3(), normal: new Vector3(), dist: 0, surface: 'concrete', ref: { kind: 'static' } };

  constructor(private readonly bus: EventBus, private readonly opts: PhysicsOptions) {
    this.rng = new Rng(opts.seed ?? 1977);
  }

  /* ------------------------------------------------------------------ set-up and levels */
  async init(): Promise<void> {
    if (this.w) return;
    const j = await (this.opts.load ?? (this.opts.node ? nodeLoader : browserLoader))();
    this.w = createWorld(j, {
      maxBodies: W.maxBodies, maxPairs: W.maxPairs, maxContacts: W.maxContacts, gravity: W.gravity * W.gravityScale,
      velocitySteps: W.velocitySteps, positionSteps: W.positionSteps, baumgarte: W.baumgarte, speculative: W.speculative, slop: W.slop,
      timeToSleep: W.timeToSleep, sleepSpeed: W.sleepSpeed, minBounceSpeed: W.minBounceSpeed,
    });
    this.reg = new Registry();
    this.env = { w: this.w, reg: this.reg, rng: this.rng, time: 0, burn: 0, floorBelow: (x, y, z, props) => this.floorBelow(x, y, z, props), wallAhead: (x, y, z, dx, dz, far) => this.wallAhead(x, y, z, dx, dz, far) };
    this.contacts = new Contacts(this.w, this.reg, this.env);
    this.filter = selfFilter(this.w);
    this.ray = new j.RRayCast(this.w.r, this.w.v);
    this.rayS = new j.RayCastSettings();
    this.nearest = new j.CastRayClosestHitCollisionCollector();
    this.any = new j.CastRayAnyHitCollisionCollector();
  }
  get time(): number {
    return this.env.time;
  }

  loadLevel(level: LevelData, props: Record<string, PropDef>): void {
    this.clear();
    const { w } = this;
    this.defs = props;
    this.floorY = level.bounds.min[1] - W.killDepth;
    for (const b of level.colliders) this.addStatic(boxShape(w, b.h[0], b.h[1], b.h[2], 0.02), b.c, b.q ?? [0, 0, 0, 1], b.mat);
    for (const h of level.hulls) {
      const s = hullShape(w, h.points);
      if (s) this.addStatic(s, [0, 0, 0], [0, 0, 0, 1], h.mat);
    }
    for (const g of level.gates) {
      const b = g.collider;
      const { handle, rec } = this.staticBody(boxShape(w, b.h[0], b.h[1], b.h[2], 0.02), b.c, b.q ?? [0, 0, 0, 1], b.mat);
      this.gates.set(g.id, { data: g, handle, rec, open: g.start === 'open' });
      if (g.start !== 'open') handle.add(false);
    }
    for (const g of level.glass) {
      const pane = new Pane(w, this.reg, g);
      this.panes.set(g.id, pane);
      this.paneList.push(pane);
    }
    for (const p of level.props) this.addProp(p.type, p.pos[0], p.pos[1], p.pos[2], p.q[0], p.q[1], p.q[2], p.q[3], false);
    w.sys.OptimizeBroadPhase();
    this.count();
  }
  private staticBody(shape: Jolt.Shape, c: readonly number[], q: readonly number[], mat: Surface): { handle: BodyHandle; rec: number } {
    const { w } = this;
    w.r.Set(c[0]!, c[1]!, c[2]!);
    w.q.Set(q[0]!, q[1]!, q[2]!, q[3]!);
    const s = new w.j.BodyCreationSettings(shape, w.r, w.q, w.j.EMotionType_Static, Layer.Static);
    s.mFriction = (tuning.friction as Record<string, number>)[mat] ?? 0.6;
    s.mRestitution = 0.02;
    const handle = new BodyHandle(w, w.bodies.CreateBody(s));
    w.j.destroy(s);
    shape.Release();
    const rec = this.reg.add(Kind.Static, { kind: 'static' }, mat);
    this.reg.recs[rec]!.handle = handle;
    handle.body.SetUserData(rec);
    return { handle, rec };
  }
  private addStatic(shape: Jolt.Shape, c: readonly number[], q: readonly number[], mat: Surface): void {
    const s = this.staticBody(shape, c, q, mat);
    s.handle.add(false);
    this.statics.push(s);
  }

  clear(): void {
    if (!this.w) return;
    for (const r of [...this.ragdolls, ...this.pool]) r.destroy();
    this.ragdolls.length = this.pool.length = 0;
    for (const m of this.movers.values()) m.destroy();
    this.movers.clear();
    for (const p of this.props) if (p.alive) p.destroy();
    this.props.length = 0;
    for (const p of this.paneList) p.destroy(this.reg);
    this.panes.clear();
    this.paneList.length = 0;
    for (const g of this.gates.values()) {
      g.handle.destroy();
      this.reg.remove(g.rec);
    }
    this.gates.clear();
    for (const s of this.statics) {
      s.handle.destroy();
      this.reg.remove(s.rec);
    }
    this.statics.length = 0;
    for (const s of this.shapes.values()) s.Release();
    this.shapes.clear();
    this.contacts.panes.length = 0;
    this.contacts.recycle();
    this.fuses = 0;
    this.groups = 0;
    this.env.time = 0;
    this.count();
  }
  dispose(): void {
    if (!this.w) return;
    this.clear();
    const { j } = this.w;
    this.filter.Release();
    for (const x of [this.ray, this.rayS, this.nearest, this.any]) j.destroy(x);
    this.contacts.destroy();
    j.destroy(this.w.jolt);
  }
  private count(): void {
    this.stats.bodies = this.w.sys.GetNumBodies();
    this.stats.active = this.w.sys.GetNumActiveBodies(this.w.j.EBodyType_RigidBody);
  }
  memory(): number {
    const a = this.w.jolt;
    return a.sGetTotalMemory() - a.sGetFreeMemory();
  }
  jointGap(r: Ragdoll): number {
    return (r as RagdollImpl).gap();
  }
  poison(r: Ragdoll): void {
    const d = r as RagdollImpl;
    d.V.fill(NaN);
    d.store();
  }
  glassLeft(): number {
    return this.paneList.reduce((n, p) => n + (p.broken ? 0 : 1), 0);
  }

  /* ------------------------------------------------------------------ stepping */
  step(dt: number, burn: number): void {
    const t0 = performance.now();
    this.env.burn = clamp01(burn);
    if (!(dt > 0)) return;
    dt = Math.min(dt, 0.05);
    const { env, ragdolls, w } = this;
    let quick = 0;
    for (const r of ragdolls) {
      if (!r.awake) continue;
      r.steer(dt);
      quick = Math.max(quick, len3(r.vel[0]!, r.vel[1]!, r.vel[2]!));
    }
    const most = quick > W.fastSpeed ? W.stepFast : quick > W.calmSpeed ? W.stepRagdoll : W.stepSlow; // finer steps only while somebody is flying
    const n = Math.max(1, Math.ceil(dt / most - 1e-3)), h = dt / n, g = W.gravity * W.gravityScale;
    for (let s = 0; s < n; s++) {
      if (this.fuses > 0) this.burnFuses(h);
      for (const r of ragdolls) if (r.awake) r.before(h, g);
      w.jolt.Step(h, 1);
      env.time += h;
      for (const r of ragdolls) {
        if (r.awake) r.after(h);
        else r.doze(h);
      }
      this.settle();
    }
    for (const r of ragdolls) {
      if (!r.awake) {
        if (r.velocity.lengthSq() > 0) r.velocity.set(0, 0, 0);
        continue;
      }
      r.finish(dt);
      if (r.pelvis.y < this.floorY) this.parkBody(r);
    }
    for (const p of this.props) {
      if (!p.alive) continue;
      if (!p.load()) p.recover();
      else if (p.pos.y < this.floorY) this.dropProp(p);
    }
    this.report();
    this.count();
    this.stats.ms = performance.now() - t0;
  }

  /** Deals with what the contact listener noted during the sub-step. */
  private settle(): void {
    const { panes, strikes } = this.contacts;
    for (let i = 0; i < panes.length; i++) {
      const pane = panes[i]!, by = pane.pending;
      pane.pending = null;
      if (pane.broken) continue;
      this.shatter(pane, pane.at, pane.dir, pane.force);
      if (by?.ragdoll) by.ragdoll.brake(pane.n[0]!, pane.n[1]!, pane.n[2]!, G.loss, G.tumble);
      else if (by?.prop?.alive) by.prop.shove(-pane.dir.x * pane.force * G.loss, -pane.dir.y * pane.force * G.loss, -pane.dir.z * pane.force * G.loss, 0, 0, 0);
    }
    panes.length = 0;
    for (let i = 0; i < strikes.length; i++) {
      const s = strikes[i]!;
      s.mover.struck = false;
      s.mover.solidUntil = this.env.time + tuning.bowl.solidTime; // unless the game removes them, they stand their ground
      const { mover: m, by } = s;
      if (this.movers.get(m.id) !== m) continue;
      this.onActorStruck?.(m.id, this.tmp2.set(s.x, s.y, s.z), by.ref);
      if (this.movers.get(m.id) === m && m.enabled) continue;
      const fallen = this.ragdolls.find((r) => r.id === m.id && r !== by.ragdoll);
      if (fallen && by.ragdoll) by.ragdoll.bowl(fallen);
    }
    this.contacts.recycle();
    for (const p of this.props) {
      if (p.hurt <= 0) continue;
      const hurt = p.hurt;
      p.hurt = 0;
      if (p.alive) this.damageProp(p, hurt);
    }
  }

  /** Sends this step's knocks out as events, one per body, not too often. */
  private report(): void {
    const { env, bus } = this;
    for (const r of this.ragdolls) {
      const i = r.impact;
      if (i.speed > 0) {
        const since = env.time - r.lastImpact;
        if (i.speed > E.bodySpeed && (r.lastImpact < 0 || since > E.bodyCooldown || i.speed > r.lastImpactSpeed * 1.4)) {
          const e = this.evBody;
          e.id = r.id;
          e.pos.copy(i.pos);
          e.normal.copy(i.normal);
          e.speed = i.speed;
          e.surface = i.surface;
          r.lastImpact = env.time;
          r.lastImpactSpeed = i.speed;
          i.speed = 0;
          bus.emit('bodyImpact', e);
        }
        i.speed = 0;
      }
    }
    for (const p of this.props) {
      if (p.knock <= 0) continue;
      const k = p.knock;
      p.knock = 0;
      if (!p.alive || k < E.propSpeed || (p.lastKnock >= 0 && env.time - p.lastKnock < E.propCooldown)) continue;
      p.lastKnock = env.time;
      const e = this.evProp;
      e.type = p.type;
      e.pos.copy(p.knockAt);
      e.speed = k;
      e.surface = p.def.surface;
      bus.emit('propImpact', e);
    }
  }

  /* ------------------------------------------------------------------ rays */
  raycast(from: Vector3, dir: Vector3, max: number, mask: number, out: RayHit): boolean {
    const { w } = this, layer = Layer.Query + (mask & 31), l = dir.length();
    if (layer === Layer.Query || !(l > 0) || !(max > 0) || !Number.isFinite(from.x + from.y + from.z)) return false;
    const k = max / l;
    w.r.Set(from.x, from.y, from.z);
    w.v.Set(dir.x * k, dir.y * k, dir.z * k);
    this.ray.mOrigin = w.r;
    this.ray.mDirection = w.v;
    this.nearest.Reset();
    w.sys.GetNarrowPhaseQueryNoLock().CastRay(this.ray, this.rayS, this.nearest, w.broadFilter(layer), w.objectFilter(layer), w.noBodyFilter, w.noShapeFilter);
    if (!this.nearest.HadHit()) return false;
    const hit = this.nearest.mHit, f = hit.mFraction, id = hit.mBodyID;
    const rec = this.reg.recs[w.bodies.GetUserData(id)] ?? this.reg.recs[0]!;
    out.dist = f * max;
    out.point.set(from.x + dir.x * k * f, from.y + dir.y * k * f, from.z + dir.z * k * f);
    out.surface = rec.surface;
    out.ref = rec.ref;
    const body = w.sys.GetBodyLockInterfaceNoLock().TryGetBody(id);
    w.r.Set(out.point.x, out.point.y, out.point.z);
    const n = body.GetWorldSpaceSurfaceNormal(hit.mSubShapeID2, w.r);
    out.normal.set(n.GetX(), n.GetY(), n.GetZ());
    if (f <= 0 || !Number.isFinite(out.normal.x + out.normal.y + out.normal.z) || out.normal.dot(dir) > 0) out.normal.copy(dir).multiplyScalar(-1 / l);
    return true;
  }
  private floorBelow(x: number, y: number, z: number, props = false): number {
    return this.raycast(this.rayB.set(x, y, z), this.rayA2.set(0, -1, 0), 30, props ? 3 : 1, this.rayHit) ? this.rayHit.point.y : y - 30;
  }
  private wallAhead(x: number, y: number, z: number, dx: number, dz: number, far: number): number {
    const h = this.rayHit;
    return this.raycast(this.rayB.set(x, y, z), this.rayA2.set(dx, 0, dz), far, 1, h) && Math.abs(h.normal.y) < 0.45 ? h.dist : Infinity;
  }
  clearLine(a: Vector3, b: Vector3): boolean {
    const { w } = this, layer = Layer.Query + 5; // static and glass
    w.r.Set(a.x, a.y, a.z);
    w.v.Set(b.x - a.x, b.y - a.y, b.z - a.z);
    this.ray.mOrigin = w.r;
    this.ray.mDirection = w.v;
    this.any.Reset();
    w.sys.GetNarrowPhaseQueryNoLock().CastRay(this.ray, this.rayS, this.any, w.broadFilter(layer), w.objectFilter(layer), w.noBodyFilter, w.noShapeFilter);
    return !this.any.HadHit();
  }

  /* ------------------------------------------------------------------ people */
  createMover(id: number, radius: number, height: number, pos: Vector3): Mover {
    this.removeMover(id);
    const m = new MoverImpl(this.w, this.reg, id, radius, height, pos, this.bust);
    this.movers.set(id, m);
    return m;
  }
  removeMover(id: number): void {
    const m = this.movers.get(id);
    if (!m) return;
    this.movers.delete(id);
    m.destroy();
  }
  /** Somebody running or diving at a window goes through it. */
  private readonly bust = (m: MoverImpl, vel: Vector3, dt: number): void => {
    const y = m.pos.y + m.height * 0.5;
    for (const p of this.paneList) {
      if (p.broken) continue;
      const vn = vel.x * p.n[0]! + vel.y * p.n[1]! + vel.z * p.n[2]!, d = p.side(m.pos.x, y, m.pos.z);
      if (Math.abs(vn) < G.moverSpeed || d * vn > 0 || Math.abs(d) > m.radius + 0.06 + Math.abs(vn) * dt) continue;
      if (p.project(m.pos.x, y, m.pos.z, this.tmp) > m.radius) continue;
      this.shatter(p, this.tmp, this.tmp2.copy(vel).normalize(), Math.abs(vn));
    }
  };

  spawnRagdoll(id: number, pose: WorldPose, vel: Vector3, o: { mass?: number; tone?: number; heavy?: boolean }): Ragdoll {
    const heavy = o.heavy === true;
    let i = this.pool.findIndex((r) => r.heavy === heavy);
    if (i < 0 && this.ragdolls.length + this.pool.length >= tuning.body.max) {
      // Full house: the one that has been lying still longest makes room.
      let old: RagdollImpl | null = null;
      for (const r of this.ragdolls) if (!old || r.restTime > old.restTime) old = r;
      if (old) this.retire(old);
      i = this.pool.findIndex((r) => r.heavy === heavy);
      if (i < 0 && this.pool.length) this.pool.pop()!.destroy();
    }
    const r = i >= 0 ? this.pool.splice(i, 1)[0]! : new RagdollImpl(this.env, heavy, ++this.groups, this.filter);
    r.onRemove = this.retire;
    r.enter(id, pose, vel, o);
    this.ragdolls.push(r);
    return r;
  }
  private readonly retire = (r: RagdollImpl): void => {
    const i = this.ragdolls.indexOf(r);
    if (i < 0) return;
    this.ragdolls.splice(i, 1);
    r.leave();
    r.id = -1; // whoever still holds it can tell it is no longer theirs
    this.pool.push(r);
  };
  /** Fell out of the world: stop simulating it, keep the last pose. */
  private parkBody(r: RagdollImpl): void {
    for (const h of r.parts) this.w.bodies.DeactivateBody(h.id);
  }
  releaseStacks(): void {
    for (const r of this.ragdolls) {
      const hits = r.hits, e = this.evLaunch, speed = r.release(e.dir);
      if (speed <= 0) continue;
      e.id = r.id;
      e.pos.set(r.com[0]!, r.com[1]!, r.com[2]!);
      e.speed = speed;
      e.hits = hits;
      this.bus.emit('launch', e);
    }
  }

  /* ------------------------------------------------------------------ props */
  private addProp(type: string, px: number, py: number, pz: number, qx: number, qy: number, qz: number, qw: number, spawned: boolean): PropImpl {
    const def = this.defs[type] ?? looseProp(type);
    let shape = this.shapes.get(type);
    if (!shape) {
      shape = propShape(this.w, def);
      this.shapes.set(type, shape);
    }
    let index = this.props.length;
    if (index >= P.max) {
      // Reuse a broken one's place, else retire the oldest thing thrown in later.
      const dead = this.props.findIndex((p) => !p.alive), later = this.props.findIndex((p) => p.spawned && p.asleep);
      index = dead >= 0 ? dead : later >= 0 ? later : this.props.findIndex((p) => p.spawned);
      if (index < 0) index = this.props.length;
      const old = this.props[index];
      if (old?.alive) old.destroy();
    }
    const p = new PropImpl(this.w, this.reg, index, type, def, shape, px, py, pz, qx, qy, qz, qw, spawned);
    p.handle.add(spawned);
    this.props[index] = p;
    return p;
  }
  spawnProp(type: string, pos: Vector3, quat: Quaternion, vel: Vector3): PropBody {
    const p = this.addProp(type, pos.x, pos.y, pos.z, quat.x, quat.y, quat.z, quat.w, true);
    const { rng } = this, v = vel.length(), s = v < 0.2 ? 0 : Math.min(9, 1 + v * 0.8); // put down, not thrown: no spin
    p.shove(vel.x, vel.y, vel.z, rng.range(-s, s), rng.range(-s, s), rng.range(-s, s));
    p.load();
    return p;
  }
  hitProp(index: number, point: Vector3, dir: Vector3, impulse: number, damage: number): void {
    const p = this.props[index];
    if (!p?.alive || !Number.isFinite(point.x + point.y + point.z + dir.x + dir.y + dir.z + impulse)) return;
    if (!p.fixed && impulse > 0) {
      const { w } = this, l = dir.length() || 1, k = Math.min(impulse, p.def.mass * P.maxShotSpeed) / l;
      w.bodies.ActivateBody(p.handle.id);
      w.v.Set(dir.x * k, dir.y * k + Math.min(impulse, p.def.mass * P.maxShotSpeed) * P.shotLift, dir.z * k);
      w.r.Set(point.x, point.y, point.z);
      w.bodies.AddImpulse(p.handle.id, w.v, w.r);
    }
    this.damageProp(p, damage);
  }
  private damageProp(p: PropImpl, damage: number): void {
    if (p.hp <= 0 || !(damage > 0)) return;
    p.hp -= damage;
    if (p.hp > 0) return;
    if (p.def.breaks === 'none') {
      p.hp = 0;
      p.loosen();
    } else if (p.def.breaks === 'explode') this.light(p, P.fuse);
    else this.breakProp(p);
  }
  private light(p: PropImpl, fuse: number): void {
    if (p.fuse >= 0) return;
    p.fuse = fuse;
    this.fuses++;
  }
  private burnFuses(h: number): void {
    for (const p of this.props) {
      if (!p.alive || p.fuse < 0) continue;
      p.fuse -= h;
      if (p.fuse > 0) continue;
      p.fuse = -1;
      this.fuses--;
      const at = this.evBoom.pos;
      at.copy(p.pos);
      this.breakProp(p);
      const e = this.evBoom, B = P.explosive;
      e.pos.copy(at);
      e.radius = B.radius;
      e.power = B.power;
      e.kind = 'barrel';
      this.bus.emit('explosion', e);
      this.blast(this.tmp.copy(at), B.radius, B.push, B.lift);
    }
  }
  private breakProp(p: PropImpl): void {
    if (!p.alive) return;
    p.load();
    const e = this.evBreak;
    e.index = p.index;
    e.type = p.type;
    e.pos.copy(p.pos);
    e.vel.copy(p.vel);
    const s = Math.max(...p.def.half) + 0.15;
    if (p.fuse >= 0) this.fuses--;
    p.fuse = -1;
    p.destroy();
    this.stir(p.pos.x, p.pos.y, p.pos.z, s, s + 0.1, s);
    this.bus.emit('propBreak', e);
  }
  private dropProp(p: PropImpl): void {
    if (p.fuse >= 0) this.fuses--;
    p.fuse = -1;
    p.destroy();
  }
  /** Wakes everything resting in a box (whatever held it up may be gone). */
  private stir(x: number, y: number, z: number, hx: number, hy: number, hz: number): void {
    const { w } = this, { j } = w;
    w.v.Set(x - hx, y - hy, z - hz);
    w.v2.Set(x + hx, y + hy, z + hz);
    const box = new j.AABox(w.v, w.v2);
    const layer = Layer.Query + 2 + 8;
    w.bodies.ActivateBodiesInAABox(box, w.broadFilter(layer), w.objectFilter(layer));
    j.destroy(box);
  }

  /* ------------------------------------------------------------------ glass and gates */
  hitGlass(id: string, point: Vector3, dir: Vector3, damage: number): void {
    const p = this.panes.get(id);
    if (!p || p.broken) return;
    p.damage += Math.max(0, damage);
    if (p.damage >= p.hp) {
      this.shatter(p, point, dir, Math.max(3, damage * G.shotForce));
      return;
    }
    const e = this.evCrack;
    e.id = id;
    e.pos.copy(point);
    e.dir.copy(dir);
    e.crack = p.damage / p.hp;
    this.bus.emit('glassHit', e);
  }
  private shatter(p: Pane, at: Vector3, dir: Vector3, force: number): void {
    if (p.broken) return;
    p.broken = true;
    p.handle.take();
    const { pos, size } = p.data;
    this.stir(pos[0], pos[1], pos[2], Math.abs(p.x[0]!) * size[0] / 2 + 0.3, size[1] / 2 + 0.3, Math.abs(p.x[2]!) * size[0] / 2 + 0.3);
    const e = this.evGlass;
    e.id = p.data.id;
    e.pos.copy(at);
    e.dir.copy(dir);
    e.force = force;
    this.bus.emit('glassBreak', e);
  }
  setGate(id: string, open: boolean): void {
    const g = this.gates.get(id);
    if (!g || g.open === open) return;
    g.open = open;
    if (open) {
      g.handle.take();
      const { c, h } = g.data.collider;
      this.stir(c[0], c[1], c[2], h[0] + 0.3, h[1] + 0.3, h[2] + 0.3);
    } else g.handle.add(false);
  }

  /* ------------------------------------------------------------------ explosions */
  blast(pos: Vector3, radius: number, push: number, lift: number): void {
    if (!(radius > 0) || !Number.isFinite(pos.x + pos.y + pos.z + push + lift)) return;
    const px = pos.x, py = pos.y, pz = pos.z; // copied: callers may pass a reused vector
    for (const r of this.ragdolls) {
      const k = this.exposure(px, py, pz, r.com[0]!, r.com[1]!, r.com[2]!, radius, BL.bodySize);
      if (k > 0) r.blast(px, py, pz, k, push, lift);
    }
    const { rng } = this;
    for (const p of this.props) {
      if (!p.alive) continue;
      const k = this.exposure(px, py, pz, p.pos.x, p.pos.y, p.pos.z, radius, Math.max(...p.def.half));
      if (k <= 0) continue;
      p.loosen();
      let dx = p.pos.x - px, dy = p.pos.y - py, dz = p.pos.z - pz;
      const d = len3(dx, dy, dz) || 1, yaw = rng.range(-BL.scatter, BL.scatter) * 1.3, c = Math.cos(yaw), s = Math.sin(yaw);
      dx /= d; dy = Math.max(0, dy / d) + BL.upBias; dz /= d;
      const v = k * push * Math.min(BL.propMost, Math.max(BL.propLeast, Math.sqrt(BL.propMass / p.def.mass))) * rng.range(BL.vary[0]!, BL.vary[1]!), sp = BL.propSpin * k;
      p.shove((dx * c + dz * s) * v, dy * v + lift * k * 0.6, (dz * c - dx * s) * v, rng.range(-sp, sp), rng.range(-sp, sp), rng.range(-sp, sp));
      if (p.def.breaks === 'explode' && p.hp > 0) {
        p.hp = 0;
        this.light(p, P.fuse * rng.range(1.2, 2.6)); // one after another, never all at once
      } else this.damageProp(p, BL.damage * k);
    }
    for (const g of this.paneList) {
      if (g.broken) continue;
      const out = g.project(px, py, pz, this.tmp);
      const d = this.tmp.distanceTo(this.tmp2.set(px, py, pz));
      if (d > radius * G.blastReach || out > radius) continue;
      const dir = this.tmp2.set(this.tmp.x - px, this.tmp.y - py, this.tmp.z - pz);
      if (dir.lengthSq() < 1e-6) dir.set(g.n[0]!, g.n[1]!, g.n[2]!);
      this.shatter(g, this.tmp, dir.normalize(), push * (1 - d / (radius * 1.2)));
    }
  }
  /** 0..1: how much of a blast reaches something. Walls take most of it, unless it is close enough not to care. */
  private exposure(px: number, py: number, pz: number, x: number, y: number, z: number, radius: number, size: number): number {
    const d = Math.max(0, len3(x - px, y - py, z - pz) - size);
    if (d >= radius) return 0;
    const k = Math.pow(1 - d / radius, BL.falloff);
    if (d < 1) return k;
    const from = this.rayA.set(px, py + 0.15, pz), to = this.rayB.set(x, y, z);
    this.rayA2.copy(to).sub(from);
    const len = this.rayA2.length();
    return this.raycast(from, this.rayA2, len, 1, this.rayHit) && this.rayHit.dist < len - size ? k * BL.behindCover : k;
  }
  private readonly rayA = new Vector3();
  private readonly rayB = new Vector3();
  private readonly rayA2 = new Vector3();
}
