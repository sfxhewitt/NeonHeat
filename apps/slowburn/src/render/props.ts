/** Loose things: one instanced draw per prop type, transforms read straight from the physics bodies. */
import { BoxGeometry, CylinderGeometry, DynamicDrawUsage, InstancedBufferAttribute, InstancedBufferGeometry, Matrix4, Mesh, SphereGeometry, type BufferGeometry, type Object3D, type Scene, type Vector3 } from 'three';
import { ensureAttribute, meshesOf, type PropPack } from '../assets/load';
import type { PropBody, PropDef } from '../core/contracts';
import { CFG } from './config';
import { dress, isEmitter, layersIn } from './level';
import type { HeldLight, LightPool } from './lights';
import type { PassMaterials, Registry } from './materials';

/** The three kinds of thing a prop can be made of. */
export interface PropMaterials {
  solid: PassMaterials;
  glow: PassMaterials;
  painted: PassMaterials | null;
}
interface Shape {
  geo: BufferGeometry;
  kind: keyof PropMaterials;
}
interface Part {
  mesh: Mesh;
  geo: InstancedBufferGeometry;
}
interface Batch {
  type: string;
  parts: Part[];
  pos: InstancedBufferAttribute;
  quat: InstancedBufferAttribute;
  count: number;
  cap: number;
}
const IDENTITY = new Matrix4();
/** Lamps that props may keep lit at once: the nearest few, faded in and out. */
const GLOWS = 3;

/** A node's meshes with its own transform baked in, so that instances only carry the body's. */
export function flatten(node: Object3D): BufferGeometry[] {
  const inv = node.matrixWorld.clone().invert();
  return meshesOf(node).map((m) => {
    const t = m.matrixWorld.clone().premultiply(inv);
    if (t.equals(IDENTITY)) return m.geometry;
    const g = m.geometry.clone();
    g.applyMatrix4(t);
    return g;
  });
}
function fallback(d: PropDef): BufferGeometry {
  const [x, y, z] = d.half;
  const g = d.shape === 'cylinder' ? new CylinderGeometry(x, x, y * 2, 20) : d.shape === 'sphere' ? new SphereGeometry(x, 18, 12) : new BoxGeometry(x * 2, y * 2, z * 2);
  const layer = { wood: 11, metal: 5, plastic: 16, fabric: 19, glass: 13, concrete: 1, marble: 10 }[d.surface as string] ?? 5;
  ensureAttribute(g, '_mat', 1, [layer]);
  return g;
}

export class PropViews {
  private readonly batches = new Map<string, Batch>();
  private bodies: readonly PropBody[] = [];
  private defs: Record<string, PropDef> = {};
  private readonly shapes = new Map<string, Shape[]>();
  private readonly glows: { light: HeldLight; body: number; level: number }[] = [];

  constructor(private readonly scene: Scene, private readonly reg: Registry, private readonly mats: () => PropMaterials, private readonly pack: () => PropPack | null, private readonly lights: LightPool) {}

  /** Geometry of a type: its node in props.glb, or a plain shape of the right size. */
  private shape(type: string, d: PropDef): Shape[] {
    const had = this.shapes.get(type);
    if (had) return had;
    const pack = this.pack();
    const node = pack?.scene.getObjectByName(d.mesh);
    const painted = !!pack?.atlas;
    const out = node
      ? flatten(node).map((geo): Shape => {
          if (isEmitter(geo)) return { geo, kind: 'glow' };
          return { geo, kind: painted && !geo.getAttribute('_mat') ? 'painted' : 'solid' };
        })
      : [{ geo: fallback(d), kind: 'solid' as const }];
    for (const s of out) if (s.kind !== 'painted') dress(s.geo);
    this.shapes.set(type, out);
    return out;
  }
  /** Material layers of the level arrays that these types need. */
  layers(types: Iterable<string>, defs: Record<string, PropDef>, into: Set<number>): void {
    for (const t of types) {
      const d = defs[t];
      if (d) for (const s of this.shape(t, d)) if (s.kind === 'solid') layersIn(s.geo, into);
    }
  }

  set(bodies: readonly PropBody[], defs: Record<string, PropDef>): void {
    this.clear();
    this.bodies = bodies;
    this.defs = defs;
    const count = new Map<string, number>();
    for (const b of bodies) count.set(b.type, (count.get(b.type) ?? 0) + 1);
    for (const [t, n] of count) this.batch(t, n + 6);
  }

  private batch(type: string, cap: number): Batch | null {
    const d = this.defs[type];
    if (!d) return null;
    const old = this.batches.get(type);
    if (old) this.drop(old);
    const pos = new InstancedBufferAttribute(new Float32Array(cap * 4), 4);
    const quat = new InstancedBufferAttribute(new Float32Array(cap * 4), 4);
    pos.setUsage(DynamicDrawUsage);
    quat.setUsage(DynamicDrawUsage);
    const mats = this.mats();
    const parts = this.shape(type, d).map((s): Part => {
      const geo = new InstancedBufferGeometry();
      geo.setIndex(s.geo.getIndex());
      for (const k of Object.keys(s.geo.attributes)) geo.setAttribute(k, s.geo.getAttribute(k));
      geo.setAttribute('iPos', pos);
      geo.setAttribute('iQuat', quat);
      geo.instanceCount = 0;
      const mesh = new Mesh(geo);
      mesh.frustumCulled = false;
      mesh.matrixAutoUpdate = false;
      mesh.name = `props:${type}`;
      this.reg.add(mesh, mats[s.kind] ?? mats.solid);
      this.scene.add(mesh);
      return { mesh, geo };
    });
    const b: Batch = { type, parts, pos, quat, count: 0, cap };
    this.batches.set(type, b);
    return b;
  }

  update(eye: Vector3, realDt: number): void {
    for (const b of this.batches.values()) b.count = 0;
    for (let i = 0; i < this.bodies.length; i++) {
      const p = this.bodies[i]!;
      if (!p.alive) continue;
      let b: Batch | null | undefined = this.batches.get(p.type);
      if (!b || b.count >= b.cap) {
        const had = b?.count ?? 0;
        const grown = this.batch(p.type, Math.max(8, had * 2));
        if (!grown) continue;
        if (b) {
          (grown.pos.array as Float32Array).set(b.pos.array as Float32Array);
          (grown.quat.array as Float32Array).set(b.quat.array as Float32Array);
        }
        grown.count = had;
        b = grown;
      }
      const o = b.count++ * 4;
      const a = b.pos.array as Float32Array;
      const q = b.quat.array as Float32Array;
      a[o] = p.pos.x;
      a[o + 1] = p.pos.y;
      a[o + 2] = p.pos.z;
      a[o + 3] = 1;
      q[o] = p.quat.x;
      q[o + 1] = p.quat.y;
      q[o + 2] = p.quat.z;
      q[o + 3] = p.quat.w;
    }
    for (const b of this.batches.values()) {
      for (let i = 0; i < b.parts.length; i++) {
        const p = b.parts[i]!;
        p.geo.instanceCount = b.count;
        p.mesh.visible = b.count > 0;
      }
      if (b.count) b.pos.needsUpdate = b.quat.needsUpdate = true;
    }
    this.shine(eye, realDt);
  }

  /** A lantern or a burning drum lights what is around it, wherever it has been kicked to. */
  private shine(eye: Vector3, realDt: number): void {
    while (this.glows.length < GLOWS) {
      const light = this.lights.acquire();
      light.intensity = 0;
      this.glows.push({ light, body: -1, level: 0 });
    }
    // Each lamp stays with its prop until a clearly nearer one is dark.
    for (const g of this.glows) {
      const b = g.body >= 0 ? this.bodies[g.body] : undefined;
      const def = b ? this.defs[b.type] : undefined;
      const far = b ? b.pos.distanceToSquared(eye) : Infinity;
      let next = -1;
      let near = Math.min(far * 0.6, 196);
      for (let i = 0; i < this.bodies.length; i++) {
        const p = this.bodies[i]!;
        if (!p.alive || !this.defs[p.type]?.glow) continue;
        const d = p.pos.distanceToSquared(eye);
        if (d < near && !this.taken(i)) {
          near = d;
          next = i;
        }
      }
      const keep = !!b?.alive && !!def?.glow && next < 0 && far < 225;
      const want = keep ? 1 : 0;
      g.level += (want - g.level) * Math.min(1, realDt * 7);
      if (!keep && g.level < 0.04) {
        g.level = 0;
        g.body = next;
      }
      const l = g.light;
      if (b && def?.glow) {
        l.pos.copy(b.pos);
        l.pos.y += this.defs[b.type]!.half[1] * 0.4;
        l.color[0] = def.glow[0];
        l.color[1] = def.glow[1];
        l.color[2] = def.glow[2];
      }
      l.range = 4.2;
      l.intensity = g.level * CFG.body.propLight;
    }
  }

  private taken(body: number): boolean {
    for (let i = 0; i < this.glows.length; i++) if (this.glows[i]!.body === body) return true;
    return false;
  }

  private drop(b: Batch): void {
    for (const p of b.parts) {
      this.reg.remove(p.mesh);
      p.mesh.removeFromParent();
      p.geo.dispose();
    }
    this.batches.delete(b.type);
  }
  clear(): void {
    for (const b of [...this.batches.values()]) this.drop(b);
    this.bodies = [];
    for (const g of this.glows) {
      g.body = -1;
      g.level = 0;
      g.light.intensity = 0;
    }
  }
}
