/** Turns a parsed level.glb into drawable meshes: which node is what, where the gates slide, which materials are used. */
import { Group, Vector3, type BufferGeometry, type Mesh, type Object3D } from 'three';
import type { LoadedLevel } from '../core/contracts';
import { ensureAttribute, meshesOf } from '../assets/load';
import { CFG } from './config';
import type { NeonTable } from './groups';
import { thin } from './lod';
import type { PassMaterials, Registry } from './materials';

export interface LevelMaterials {
  level: PassMaterials;
  solid: PassMaterials;
  emit: PassMaterials;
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
  private readonly extra: BufferGeometry[] = [];
  readonly counts: Record<string, number> = {};
  triangles = 0;

  constructor(private readonly loaded: LoadedLevel, m: LevelMaterials, private readonly reg: Registry, neon: NeonTable) {
    const src = loaded.scene;
    this.root.name = 'level';
    this.root.add(src);
    this.root.updateMatrixWorld(true);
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
      this.meshes.push(mesh);
      switch (k.kind) {
        case 'static':
          ensureAttribute(mesh.geometry, 'uv1', 2, [0.5, 0.5]);
          layersIn(mesh.geometry, this.layers);
          {
            // The mirror and the reflection maps get the same walls without their slivers: a fifth of the triangles.
            const plain = thin(mesh.geometry, CFG.mirror.thin[0], CFG.mirror.thin[1]);
            this.extra.push(plain);
            reg.add(mesh, m.level, { staticCaster: true, shapes: { mirror: plain, capture: plain }, reach: { mirror: CFG.mirror.reach, depth: Infinity } });
          }
          break;
        case 'emit':
          neon.measure(mesh.geometry);
          reg.add(mesh, m.emit, { reach: { mirror: CFG.mirror.reach * 2, depth: Infinity } });
          break;
        case 'decal':
          mesh.renderOrder = 10;
          reg.add(mesh, m.decal);
          break;
        case 'glass':
          mesh.renderOrder = 20;
          reg.add(mesh, m.glass);
          break;
        case 'gate':
          layersIn(mesh.geometry, this.layers);
          reg.add(mesh, isEmitter(mesh.geometry) ? m.emit : m.solid);
          break;
      }
      mesh.updateMatrix();
      mesh.matrixAutoUpdate = false;
    }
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
    for (const g of this.extra) g.dispose();
    this.root.removeFromParent();
    this.loaded.lightmap.dispose();
    this.loaded.groupmap.dispose();
  }
}
