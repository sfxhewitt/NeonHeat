/**
 * The thin layer over the Jolt WASM build: types, collision layers, and direct reads of body state from the WASM heap.
 * Reading the heap avoids thousands of small calls per frame; the offsets are checked once at start-up against a probe
 * body, so a different Jolt build fails loudly instead of quietly returning rubbish.
 */
import type Jolt from 'jolt-physics';

export type JoltModule = typeof Jolt;
export type JoltLoader = () => Promise<JoltModule>;
export type { Jolt };

/** Object layers. Query layers for ray masks follow (QUERY + mask). */
export const Layer = { Static: 0, Glass: 1, Prop: 2, Ragdoll: 3, Actor: 4, Mover: 5, None: 6, Query: 7 } as const;
export const LAYERS = Layer.Query + 32;

/** Word (4-byte) offsets inside Body and MotionProperties. Positions are centres of mass. */
export const B = { pos: 0, rot: 4, mp: 17, user: 18, id: 25 } as const;
export const M = { lin: 0, ang: 4, active: 28 } as const;
const INACTIVE = 0xffffffff;

export interface World {
  readonly j: JoltModule;
  readonly jolt: Jolt.JoltInterface;
  readonly sys: Jolt.PhysicsSystem;
  readonly bodies: Jolt.BodyInterface;
  /** Scratch values for calls into Jolt. */
  readonly v: Jolt.Vec3;
  readonly v2: Jolt.Vec3;
  readonly r: Jolt.RVec3;
  readonly q: Jolt.Quat;
  readonly noBodyFilter: Jolt.BodyFilter;
  readonly noShapeFilter: Jolt.ShapeFilter;
  /** Filters by layer (movers and rays). */
  objectFilter(layer: number): Jolt.ObjectLayerFilter;
  broadFilter(layer: number): Jolt.BroadPhaseLayerFilter;
}

export interface WorldSettings {
  maxBodies: number;
  maxPairs: number;
  maxContacts: number;
  gravity: number;
  velocitySteps: number;
  positionSteps: number;
  baumgarte: number;
  speculative: number;
  slop: number;
  timeToSleep: number;
  sleepSpeed: number;
  minBounceSpeed: number;
}

export function createWorld(j: JoltModule, o: WorldSettings): World {
  const s = new j.JoltSettings();
  s.mMaxBodies = o.maxBodies;
  s.mMaxBodyPairs = o.maxPairs;
  s.mMaxContactConstraints = o.maxContacts;
  s.mMaxWorkerThreads = 0;
  const pairs = new j.ObjectLayerPairFilterTable(LAYERS);
  const on = (a: number, b: number): void => pairs.EnableCollision(a, b);
  on(Layer.Static, Layer.Prop);
  on(Layer.Static, Layer.Ragdoll);
  on(Layer.Glass, Layer.Prop);
  on(Layer.Glass, Layer.Ragdoll);
  on(Layer.Prop, Layer.Prop);
  on(Layer.Prop, Layer.Ragdoll);
  on(Layer.Ragdoll, Layer.Ragdoll);
  on(Layer.Actor, Layer.Prop);
  on(Layer.Actor, Layer.Ragdoll);
  on(Layer.Mover, Layer.Static);
  on(Layer.Mover, Layer.Glass);
  on(Layer.Mover, Layer.Prop);
  on(Layer.Mover, Layer.Actor);
  // Mask bits of the contracts: Static 1, Prop 2, Glass 4, Ragdoll 8, Actor 16.
  const bits: [number, number][] = [[1, Layer.Static], [2, Layer.Prop], [4, Layer.Glass], [8, Layer.Ragdoll], [16, Layer.Actor]];
  for (let mask = 1; mask < 32; mask++) for (const [bit, layer] of bits) if (mask & bit) on(Layer.Query + mask, layer);
  const still = new j.BroadPhaseLayer(0), moving = new j.BroadPhaseLayer(1);
  const table = new j.BroadPhaseLayerInterfaceTable(LAYERS, 2);
  for (let i = 0; i < LAYERS; i++) table.MapObjectToBroadPhaseLayer(i, i === Layer.Static || i === Layer.Glass ? still : moving);
  const broad = new j.ObjectVsBroadPhaseLayerFilterTable(table, 2, pairs, LAYERS);
  s.mObjectLayerPairFilter = pairs;
  s.mBroadPhaseLayerInterface = table;
  s.mObjectVsBroadPhaseLayerFilter = broad;
  const jolt = new j.JoltInterface(s); // owns the three filters from here on
  j.destroy(s);
  j.destroy(still);
  j.destroy(moving);

  const sys = jolt.GetPhysicsSystem();
  const v = new j.Vec3(0, -o.gravity, 0);
  sys.SetGravity(v);
  const ps = sys.GetPhysicsSettings();
  ps.mNumVelocitySteps = o.velocitySteps;
  ps.mNumPositionSteps = o.positionSteps;
  ps.mBaumgarte = o.baumgarte;
  ps.mSpeculativeContactDistance = o.speculative;
  ps.mPenetrationSlop = o.slop;
  ps.mTimeBeforeSleep = o.timeToSleep;
  ps.mPointVelocitySleepThreshold = o.sleepSpeed;
  ps.mMinVelocityForRestitution = o.minBounceSpeed;
  sys.SetPhysicsSettings(ps);

  const objectFilters: Jolt.ObjectLayerFilter[] = [];
  const broadFilters: Jolt.BroadPhaseLayerFilter[] = [];
  for (let i = 0; i < LAYERS; i++) {
    objectFilters.push(new j.DefaultObjectLayerFilter(pairs, i));
    broadFilters.push(new j.DefaultBroadPhaseLayerFilter(broad, i));
  }
  const w: World = {
    j, jolt, sys,
    bodies: sys.GetBodyInterface(),
    v, v2: new j.Vec3(0, 0, 0), r: new j.RVec3(0, 0, 0), q: new j.Quat(0, 0, 0, 1),
    noBodyFilter: new j.BodyFilter(), noShapeFilter: new j.ShapeFilter(),
    objectFilter: (layer) => objectFilters[layer]!,
    broadFilter: (layer) => broadFilters[layer]!,
  };
  checkLayout(w);
  return w;
}

/** Makes sure Body and MotionProperties look the way the offsets above say. */
function checkLayout(w: World): void {
  const { j, bodies } = w;
  const half = new j.Vec3(0.5, 0.5, 0.5);
  const shape = new j.BoxShape(half, 0.05);
  const p = new j.RVec3(1.25, 2.5, 3.75), q = new j.Quat(0, 0.6, 0, 0.8);
  const c = new j.BodyCreationSettings(shape, p, q, j.EMotionType_Dynamic, Layer.None);
  c.mUserData = 0x1234567;
  const body = bodies.CreateBody(c);
  bodies.AddBody(body.GetID(), j.EActivation_Activate);
  w.v.Set(4.5, 5.5, 6.5);
  w.v2.Set(0.125, 0.25, 0.375);
  bodies.SetLinearAndAngularVelocity(body.GetID(), w.v, w.v2);
  const f = j.HEAPF32, u = j.HEAPU32, at = j.getPointer(body) >> 2, mp = u[at + B.mp]! >> 2;
  const near = (i: number, x: number): boolean => Math.abs(f[i]! - x) < 1e-4;
  const ok = near(at + B.pos, 1.25) && near(at + B.pos + 2, 3.75) && near(at + B.rot + 1, 0.6) && near(at + B.rot + 3, 0.8) && u[at + B.user] === 0x1234567
    && u[at + B.id] === body.GetID().GetIndexAndSequenceNumber() && near(mp + M.lin, 4.5) && near(mp + M.lin + 2, 6.5) && near(mp + M.ang + 1, 0.25)
    && u[mp + M.active] !== INACTIVE && bodies.IsActive(body.GetID());
  bodies.DeactivateBody(body.GetID());
  const ok2 = u[mp + M.active] === INACTIVE;
  bodies.RemoveBody(body.GetID());
  bodies.DestroyBody(body.GetID());
  for (const x of [half, p, q, c]) j.destroy(x);
  if (!ok || !ok2) throw new Error('physics: this Jolt build has an unexpected memory layout');
}

/** Handle on one Jolt body with its heap addresses worked out. */
export class BodyHandle {
  readonly id: Jolt.BodyID;
  /** Word addresses of the body and its motion properties. */
  readonly at: number;
  readonly mp: number;
  added = false;
  constructor(readonly w: World, readonly body: Jolt.Body) {
    this.id = body.GetID();
    this.at = w.j.getPointer(body) >> 2;
    this.mp = w.j.HEAPU32[this.at + B.mp]! >> 2;
  }
  get active(): boolean {
    return this.added && this.mp !== 0 && this.w.j.HEAPU32[this.mp + M.active] !== INACTIVE;
  }
  add(activate: boolean): void {
    if (this.added) return;
    this.w.bodies.AddBody(this.id, activate ? this.w.j.EActivation_Activate : this.w.j.EActivation_DontActivate);
    this.added = true;
  }
  take(): void {
    if (!this.added) return;
    this.w.bodies.RemoveBody(this.id);
    this.added = false;
  }
  destroy(): void {
    this.take();
    this.w.bodies.DestroyBody(this.id);
  }
}
