/** Loose things: all of a level's props in one mesh per material, transforms read straight from the physics bodies. */
import { BoxGeometry, CylinderGeometry, Matrix4, Mesh, SphereGeometry, type BufferGeometry, type Object3D, type Scene, type Vector3 } from 'three';
import { ensureAttribute, meshesOf, type PropPack } from '../assets/load';
import type { PropBody, PropDef } from '../core/contracts';
import { CFG } from './config';
import { dress, isEmitter, layersIn } from './level';
import type { HeldLight, LightPool } from './lights';
import { simplify } from './lod';
import type { PassMaterials, Registry } from './materials';
import { herd, type Rows } from './rigid';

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
/** The places the mesh has for one type of prop: any of them can be any body of that type. */
interface Batch {
  rows: number[];
  count: number;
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
  private readonly meshes: { mesh: Mesh; geos: BufferGeometry[] }[] = [];
  private readonly coarse = new Map<BufferGeometry, [BufferGeometry, BufferGeometry]>();

  constructor(private readonly scene: Scene, private readonly reg: Registry, private readonly mats: () => PropMaterials, private readonly pack: () => PropPack | null, private readonly lights: LightPool, private readonly rows: Rows) {}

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
    this.build();
  }

  /** Copies for the mirror and for shadows: small parts folded away. Painted props only, the stand-ins are plain already. */
  private lods(s: Shape): [BufferGeometry, BufferGeometry] {
    if (s.kind !== 'painted') return [s.geo, s.geo];
    let l = this.coarse.get(s.geo);
    if (!l) this.coarse.set(s.geo, (l = [simplify(s.geo, s.geo.getIndex(), CFG.props.lod[0], true), simplify(s.geo, s.geo.getIndex(), CFG.props.lod[1], false)]));
    return l;
  }

  /** One mesh per material with a copy of every prop, plus room for the ones that have turned up since. */
  private build(): void {
    this.scrap();
    const want = new Map<string, number>();
    for (const b of this.bodies) if (this.defs[b.type]) want.set(b.type, (want.get(b.type) ?? 0) + 1);
    const lists = new Map<keyof PropMaterials, { shape: Shape; row: number }[]>();
    for (const [type, n] of want) {
      const rows: number[] = [];
      for (let i = 0; i < n; i++) {
        const row = this.rows.take();
        if (row < 0) break;
        this.rows.hide(row);
        rows.push(row);
        for (const shape of this.shape(type, this.defs[type]!)) {
          const l = lists.get(shape.kind) ?? [];
          l.push({ shape, row });
          lists.set(shape.kind, l);
        }
      }
      this.batches.set(type, { rows, count: 0 });
    }
    const mats = this.mats();
    for (const [kind, list] of lists) {
      const full = herd(list.map((x) => ({ geo: x.shape.geo, row: x.row })));
      const mirror = herd(list.map((x) => ({ geo: this.lods(x.shape)[0], row: x.row })));
      const shade = herd(list.map((x) => ({ geo: this.lods(x.shape)[1], row: x.row })));
      const mesh = new Mesh(full);
      mesh.frustumCulled = false;
      mesh.matrixAutoUpdate = false;
      mesh.name = `props:${kind}`;
      this.reg.add(mesh, mats[kind] ?? mats.solid, { shapes: { mirror, depth: shade, ground: shade }, reach: { mirror: CFG.props.reach[0], depth: CFG.props.reach[1] } });
      this.scene.add(mesh);
      this.meshes.push({ mesh, geos: [full, mirror, shade] });
    }
  }

  update(eye: Vector3, realDt: number): void {
    let near = Infinity;
    let short = false;
    for (const b of this.batches.values()) b.count = 0;
    for (let i = 0; i < this.bodies.length; i++) {
      const p = this.bodies[i]!;
      if (!p.alive) continue;
      const b = this.batches.get(p.type);
      if (!b || b.count >= b.rows.length) {
        // Dropped guns are bodies too, but the game shows those itself.
        if (this.defs[p.type]) short = true;
        continue;
      }
      this.rows.put(b.rows[b.count++]!, p.pos, p.quat, 1);
      near = Math.min(near, p.pos.distanceToSquared(eye));
    }
    for (const b of this.batches.values()) for (let i = b.count; i < b.rows.length; i++) this.rows.hide(b.rows[i]!);
    near = Math.sqrt(near) - 0.5;
    for (const m of this.meshes) {
      m.mesh.visible = near < Infinity;
      m.mesh.userData.near = near;
    }
    // Something new was thrown in: it shows from the next frame.
    if (short) this.build();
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

  private scrap(): void {
    for (const { mesh, geos } of this.meshes) {
      this.reg.remove(mesh);
      mesh.removeFromParent();
      for (const g of geos) g.dispose();
    }
    this.meshes.length = 0;
    for (const b of this.batches.values()) for (const r of b.rows) this.rows.give(r);
    this.batches.clear();
  }
  clear(): void {
    this.scrap();
    this.bodies = [];
    for (const g of this.glows) {
      g.body = -1;
      g.level = 0;
      g.light.intensity = 0;
    }
  }
}
