/** Turns a parsed level.glb into drawable meshes: which node is what, where the gates slide, which materials are used. */
import { Group, Mesh, Vector3, type BufferGeometry, type Object3D } from 'three';
import type { LoadedLevel } from '../core/contracts';
import { ensureAttribute, meshesOf } from '../assets/load';
import { CellMesh, fuse, sortCells, type Sight } from './cells';
import { CFG } from './config';
import type { NeonTable } from './groups';
import type { PassMaterials, PassName, Registry } from './materials';

export interface LevelMaterials {
  level: PassMaterials;
  solid: PassMaterials;
  emit: PassMaterials;
  /** For glowing parts that move with a gate. */
  loose: () => PassMaterials;
  decal: PassMaterials;
  glass: PassMaterials;
}
interface GateView {
  nodes: Object3D[];
  home: Vector3[];
  move: Vector3;
  t: number;
}
type Kind = 'static' | 'emit' | 'decal' | 'gate' | 'glass';
const KINDS: Kind[] = ['static', 'emit', 'decal', 'gate', 'glass'];

/** A mesh is named by itself or by the node above it (several materials under one node). */
function kindOf(o: Object3D | null, root: Object3D): { kind: Kind; name: string } | null {
  for (let n = o; n && n !== root.parent; n = n.parent) {
    for (const k of KINDS) if (n.name.startsWith(`${k}_`)) return { kind: k, name: n.name };
  }
  return null;
}

/** Give a mesh every attribute the shaders read. */
export function dress(g: BufferGeometry): void {
  if (!g.getAttribute('normal')) g.computeVertexNormals();
  ensureAttribute(g, 'uv', 2, [0, 0]);
  ensureAttribute(g, 'color', 4, [1, 1, 1, 0]);
  if (g.getAttribute('_fx') || g.getAttribute('_grp') || g.getAttribute('_neon')) {
    ensureAttribute(g, '_fx', 1, [0]);
    ensureAttribute(g, '_grp', 1, [-1]);
    ensureAttribute(g, '_neon', 1, [-1]);
  } else ensureAttribute(g, '_mat', 1, [5]);
}
export const isEmitter = (g: BufferGeometry): boolean => !!(g.getAttribute('_fx') || g.getAttribute('_neon'));

export function layersIn(g: BufferGeometry, into: Set<number>): void {
  const m = g.getAttribute('_mat');
  if (!m) return;
  let last = -1;
  for (let i = 0; i < m.count; i++) {
    const v = m.getX(i);
    if (v !== last) {
      last = v;
      into.add(Math.min(19, Math.max(0, Math.round(v))));
    }
  }
}

export class LevelView {
  readonly root = new Group();
  readonly layers = new Set<number>();
  private readonly gates = new Map<string, GateView>();
  private readonly meshes: Mesh[] = [];
  readonly counts: Record<string, number> = {};
  triangles = 0;

  constructor(private readonly loaded: LoadedLevel, m: LevelMaterials, private readonly reg: Registry, neon: NeonTable, detail: readonly number[]) {
    const src = loaded.scene;
    this.root.name = 'level';
    this.root.add(src);
    this.root.updateMatrixWorld(true);
    const fixed: Mesh[] = [];
    const signs: Mesh[] = [];
    const decals: Mesh[] = [];
    for (const mesh of meshesOf(src)) {
      const k = kindOf(mesh, src);
      if (!k) {
        mesh.visible = false;
        console.warn(`SLOWBURN render: level node "${mesh.name}" has no known class`);
        continue;
      }
      dress(mesh.geometry);
      const n = (mesh.geometry.getIndex()?.count ?? mesh.geometry.getAttribute('position').count) / 3;
      this.triangles += n;
      this.counts[k.kind] = (this.counts[k.kind] ?? 0) + 1;
      switch (k.kind) {
        case 'static':
          ensureAttribute(mesh.geometry, 'uv1', 2, [0.5, 0.5]);
          layersIn(mesh.geometry, this.layers);
          fixed.push(mesh);
          break;
        case 'emit':
          neon.measure(mesh.geometry);
          signs.push(mesh);
          break;
        case 'decal':
          decals.push(mesh);
          break;
        case 'glass':
          mesh.renderOrder = 20;
          reg.add(mesh, m.glass);
          this.meshes.push(mesh);
          break;
        case 'gate':
          layersIn(mesh.geometry, this.layers);
          reg.add(mesh, isEmitter(mesh.geometry) ? m.loose() : m.solid);
          this.meshes.push(mesh);
          break;
      }
      mesh.updateMatrix();
      mesh.matrixAutoUpdate = false;
    }
    // Everything that stays put becomes one mesh per material, cut into cells (cells.ts).
    const c = CFG.cells;
    this.join('static', fixed, ['position', 'normal', 'uv', 'uv1', 'color', '_mat'], (g) => {
      const mesh = new CellMesh(g, sortCells(g, { cell: c.size, cubes: c.cubes, sink: c.sink, thread: c.thread, bold: c.bold }), this.sights(detail, c.cubes.length + 1, [c.blurFar]));
      reg.add(mesh, m.level, { staticCaster: true });
      return mesh;
    });
    // Letters are thin tubes and signs are flat boxes: any simplification eats them, so they only get culled.
    this.join('emit', signs, ['position', 'normal', 'color', 'uv', '_fx', '_grp', '_neon'], (g) => {
      const mesh = new CellMesh(g, sortCells(g, { cell: c.size, cubes: [], sink: [], thread: [] }), this.sights([], 0, []));
      reg.add(mesh, m.emit);
      return mesh;
    });
    this.join('decal', decals, ['position', 'normal', 'color', 'uv'], (g) => {
      const mesh = new Mesh(g);
      mesh.renderOrder = 10;
      reg.add(mesh, m.decal);
      return mesh;
    });
    for (const g of loaded.data.gates) {
      const nodes: Object3D[] = [];
      src.traverse((o) => {
        if (o.name === g.node || o.name === `gate_${g.id}`) nodes.push(o);
      });
      if (!nodes.length) continue;
      for (const n of nodes) n.matrixAutoUpdate = true;
      this.gates.set(g.id, { nodes, home: nodes.map((n) => n.position.clone()), move: new Vector3().fromArray(g.move), t: 0 });
    }
  }

  private join(name: string, parts: Mesh[], names: readonly string[], make: (g: BufferGeometry) => Mesh): void {
    if (!parts.length) return;
    const mesh = make(fuse(parts, names));
    mesh.name = `level:${name}`;
    mesh.matrixAutoUpdate = false;
    this.root.add(mesh);
    this.meshes.push(mesh);
    for (const p of parts) p.visible = false;
    this.parts.push(...parts);
  }
  private readonly parts: Mesh[] = [];
  /** What each pass needs to see: detail falls with distance in the picture itself, blurred passes start with the least. */
  private sights(detail: readonly number[], blurred: number, steps: readonly number[]): () => Sight {
    const sharp: Sight = { first: 0, steps: detail, end: Infinity };
    const all: Sight = { first: 0, steps: [], end: Infinity };
    const soft: Sight = { first: blurred, steps, end: Infinity };
    const by: Record<PassName, Sight> = { main: sharp, mirror: { ...soft, end: CFG.mirror.reach }, capture: soft, depth: all, ground: all };
    return () => by[this.reg.current];
  }

  /** 0 closed .. 1 open. */
  setGate(id: string, t: number): void {
    const g = this.gates.get(id);
    if (!g || g.t === t) return;
    g.t = t;
    g.nodes.forEach((n, i) => n.position.copy(g.home[i]!).addScaledVector(g.move, t));
  }

  dispose(): void {
    for (const m of this.meshes) {
      this.reg.remove(m);
      m.geometry.dispose();
    }
    for (const p of this.parts) p.visible = true;
    this.root.removeFromParent();
    this.loaded.lightmap.dispose();
    this.loaded.groupmap.dispose();
  }
}
