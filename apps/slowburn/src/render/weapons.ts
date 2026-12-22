/** Guns: a mesh with three marked points, all guns of a kind in one draw. Drawn stand-ins until the armoury arrives. */
import { BoxGeometry, CylinderGeometry, DynamicDrawUsage, Group, InstancedBufferAttribute, InstancedBufferGeometry, Matrix4, Mesh, Quaternion, Vector3, type BufferGeometry, type Object3D, type Scene } from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { ensureAttribute, vec3, type WeaponPack } from '../assets/load';
import type { WeaponView } from '../core/contracts';
import { CFG } from './config';
import { dress, isEmitter, layersIn } from './level';
import { simplify } from './lod';
import type { PassShapes, Registry } from './materials';
import { flatten, type PropMaterials } from './props';
import type { Rows } from './rigid';

type Bit = { box?: [number, number, number]; tube?: [number, number]; at: [number, number, number]; mat?: number; rgb?: [number, number, number]; glow?: [number, number, number]; tilt?: number };
const steel = 6;
const paint = 5;
const rubber = 16;
/** Barrel along +Z, top +Y, grip near the origin. Sizes in metres. */
const SHAPES: Record<string, { bits: Bit[]; muzzle: [number, number, number]; eject: [number, number, number]; support: [number, number, number] }> = {
  pistol: {
    bits: [
      { box: [0.030, 0.040, 0.205], at: [0, 0.055, 0.055], mat: steel, rgb: [0.5, 0.5, 0.54] }, { box: [0.028, 0.030, 0.17], at: [0, 0.024, 0.05], mat: paint, rgb: [0.2, 0.2, 0.22] },
      { box: [0.030, 0.115, 0.044], at: [0, -0.035, -0.02], mat: rubber, tilt: 0.24 }, { tube: [0.009, 0.03], at: [0, 0.058, 0.168], mat: steel }, { box: [0.006, 0.006, 0.12], at: [0.017, 0.055, 0.06], glow: [0.1, 0.9, 1] },
    ],
    muzzle: [0, 0.058, 0.185], eject: [0.02, 0.07, 0.03], support: [0, 0, 0.02],
  },
  smg: {
    bits: [
      { box: [0.044, 0.075, 0.30], at: [0, 0.05, 0.08], mat: paint, rgb: [0.24, 0.25, 0.28] }, { tube: [0.014, 0.14], at: [0, 0.058, 0.29], mat: steel }, { box: [0.032, 0.17, 0.05], at: [0, -0.075, 0.13], mat: steel, rgb: [0.4, 0.4, 0.43], tilt: -0.12 },
      { box: [0.034, 0.11, 0.048], at: [0, -0.035, -0.02], mat: rubber, tilt: 0.24 }, { box: [0.03, 0.05, 0.16], at: [0, 0.045, -0.14], mat: rubber }, { box: [0.006, 0.008, 0.2], at: [0.024, 0.065, 0.1], glow: [0.1, 0.9, 1] },
    ],
    muzzle: [0, 0.058, 0.365], eject: [0.03, 0.07, 0.05], support: [0, 0.0, 0.22],
  },
  shotgun: {
    bits: [
      { box: [0.055, 0.08, 0.26], at: [0, 0.045, 0.02], mat: paint, rgb: [0.3, 0.28, 0.26] }, { tube: [0.021, 0.42], at: [0, 0.066, 0.34], mat: steel }, { tube: [0.017, 0.36], at: [0, 0.026, 0.31], mat: steel, rgb: [0.5, 0.5, 0.5] },
      { box: [0.052, 0.05, 0.14], at: [0, 0.022, 0.3], mat: rubber }, { box: [0.036, 0.11, 0.05], at: [0, -0.04, -0.06], mat: rubber, tilt: 0.3 }, { box: [0.042, 0.09, 0.22], at: [0, 0.02, -0.21], mat: 11 }, { box: [0.006, 0.01, 0.16], at: [0.03, 0.06, 0.03], glow: [1, 0.35, 0.05] },
    ],
    muzzle: [0, 0.066, 0.56], eject: [0.035, 0.06, 0.04], support: [0, 0.01, 0.3],
  },
  rifle: {
    bits: [
      { box: [0.05, 0.085, 0.42], at: [0, 0.05, 0.08], mat: paint, rgb: [0.22, 0.23, 0.26] }, { tube: [0.015, 0.52], at: [0, 0.062, 0.54], mat: steel }, { box: [0.036, 0.05, 0.3], at: [0, 0.03, 0.36], mat: rubber }, { tube: [0.026, 0.2], at: [0, 0.125, 0.05], mat: steel, rgb: [0.3, 0.3, 0.32] },
      { box: [0.036, 0.115, 0.05], at: [0, -0.035, -0.05], mat: rubber, tilt: 0.26 }, { box: [0.04, 0.09, 0.24], at: [0, 0.03, -0.24], mat: rubber }, { box: [0.007, 0.012, 0.34], at: [0.027, 0.066, 0.12], glow: [0.55, 0.3, 1] },
    ],
    muzzle: [0, 0.062, 0.81], eject: [0.03, 0.08, 0.02], support: [0, 0.01, 0.38],
  },
  cannon: {
    bits: [
      { box: [0.10, 0.12, 0.34], at: [0, 0.04, 0.06], mat: paint, rgb: [0.3, 0.3, 0.33] }, { tube: [0.044, 0.34], at: [0, 0.055, 0.38], mat: steel }, { tube: [0.06, 0.09], at: [0, 0.055, 0.53], mat: 7 }, { box: [0.04, 0.12, 0.055], at: [0, -0.06, -0.03], mat: rubber, tilt: 0.2 },
      { box: [0.06, 0.09, 0.2], at: [0, 0.03, -0.2], mat: rubber }, { box: [0.012, 0.03, 0.2], at: [0.054, 0.06, 0.08], glow: [1, 0.4, 0.05] },
    ],
    muzzle: [0, 0.055, 0.59], eject: [0.06, 0.08, 0.05], support: [0, -0.02, 0.3],
  },
};
const USES: Record<string, keyof typeof SHAPES> = {
  twins: 'pistol', enemy_pistol: 'pistol', hornet: 'smg', enemy_smg: 'smg', loudhailer: 'shotgun', enemy_shotgun: 'shotgun', longshot: 'rifle', enemy_rifle: 'rifle', shunt: 'cannon', enemy_cannon: 'cannon',
};

function build(bits: readonly Bit[], glowing: boolean): BufferGeometry | null {
  const parts: BufferGeometry[] = [];
  for (const b of bits) {
    if (!!b.glow !== glowing) continue;
    const g: BufferGeometry = b.box ? new BoxGeometry(...b.box) : new CylinderGeometry(b.tube![0], b.tube![0], b.tube![1], 14).rotateX(Math.PI / 2);
    if (b.tilt) g.applyMatrix4(new Matrix4().makeRotationX(b.tilt));
    g.translate(...b.at);
    const c = b.glow ?? b.rgb ?? [1, 1, 1];
    ensureAttribute(g, 'color', 4, [c[0]!, c[1]!, c[2]!, glowing ? 0.22 : 0]);
    if (glowing) ensureAttribute(g, '_fx', 1, [0]);
    else ensureAttribute(g, '_mat', 1, [b.mat ?? steel]);
    dress(g);
    parts.push(g);
  }
  return parts.length ? mergeGeometries(parts) : null;
}

interface Pattern {
  parts: { geo: BufferGeometry; kind: keyof PropMaterials }[];
  muzzle: Vector3;
  eject: Vector3;
  support: Vector3;
}
interface Gun {
  object: Group;
  row: number;
}
/** All guns of one kind: one instanced mesh per part, listing the rows of those in sight. */
interface Rack {
  meshes: Mesh[];
  /** Per mesh, what it wears in each pass: `main` is set while all are far away. */
  shapes: { all: PassShapes; light: BufferGeometry }[];
  geos: InstancedBufferGeometry[];
  list: InstancedBufferAttribute;
  guns: Gun[];
}
const SHOWN = 32;
const _p = new Vector3();
const _q = new Quaternion();
const _s = new Vector3();

export class Weapons {
  private readonly patterns = new Map<string, Pattern>();
  private readonly racks = new Map<string, Rack>();
  constructor(private readonly scene: Scene, private readonly reg: Registry, private readonly mats: () => PropMaterials, private readonly pack: () => WeaponPack | null, private readonly rows: Rows) {}

  private pattern(id: string): Pattern {
    const had = this.patterns.get(id);
    if (had) return had;
    const real = this.pack();
    // The armoury calls its nodes wpn_<id>.
    const name = real ? [id, `wpn_${id}`].find((n) => real.info[n]) : undefined;
    const info = name ? real!.info[name] : undefined;
    const node = info ? real!.scene.getObjectByName(info.node ?? name!) : undefined;
    const s = SHAPES[USES[id] ?? 'pistol']!;
    let p: Pattern;
    if (node && info) {
      const parts = flatten(node).map((geo) => {
        const kind = isEmitter(geo) ? ('glow' as const) : real!.atlas && !geo.getAttribute('_mat') ? ('painted' as const) : ('solid' as const);
        if (kind !== 'painted') dress(geo);
        return { geo, kind };
      });
      p = { parts, muzzle: vec3(info.muzzle, s.muzzle), eject: vec3(info.eject, s.eject), support: vec3(info.support, s.support) };
    } else {
      const parts: Pattern['parts'] = [];
      for (const kind of ['solid', 'glow'] as const) {
        const geo = build(s.bits, kind === 'glow');
        if (geo) parts.push({ geo, kind });
      }
      p = { parts, muzzle: vec3(s.muzzle, s.muzzle), eject: vec3(s.eject, s.eject), support: vec3(s.support, s.support) };
    }
    this.patterns.set(id, p);
    return p;
  }

  private rack(id: string): Rack {
    const had = this.racks.get(id);
    if (had) return had;
    const list = new InstancedBufferAttribute(new Float32Array(SHOWN), 1);
    list.setUsage(DynamicDrawUsage);
    const r: Rack = { meshes: [], shapes: [], geos: [], list, guns: [] };
    const many = (from: BufferGeometry): InstancedBufferGeometry => {
      const g = new InstancedBufferGeometry();
      g.setIndex(from.getIndex());
      for (const k of Object.keys(from.attributes)) g.setAttribute(k, from.getAttribute(k));
      g.setAttribute('aRow', list);
      g.instanceCount = 0;
      r.geos.push(g);
      return g;
    };
    const mats = this.mats();
    for (const { geo, kind } of this.pattern(id).parts) {
      const full = many(geo);
      const plain = kind === 'painted';
      const mirror = plain ? many(simplify(geo, geo.getIndex(), CFG.guns.lod[0], true)) : full;
      const shade = plain ? many(simplify(geo, geo.getIndex(), CFG.guns.lod[1], false)) : full;
      const light = plain ? many(simplify(geo, geo.getIndex(), CFG.guns.lod[2], true)) : full;
      const all: PassShapes = { mirror, depth: shade, ground: shade };
      const mesh = new Mesh<BufferGeometry>(full);
      mesh.name = `gun:${id}`;
      mesh.frustumCulled = false;
      mesh.matrixAutoUpdate = false;
      mesh.visible = false;
      this.reg.add(mesh, mats[kind] ?? mats.solid, { shapes: all, reach: { mirror: CFG.guns.reach[0], depth: CFG.guns.reach[1] } });
      this.scene.add(mesh);
      r.meshes.push(mesh);
      r.shapes.push({ all, light });
    }
    this.racks.set(id, r);
    return r;
  }

  create(id: string): WeaponView {
    const p = this.pattern(id);
    const rack = this.rack(id);
    const object = new Group();
    object.name = `gun:${id}`;
    const gun: Gun = { object, row: -1 };
    // In the scene it has a row, wherever it hangs; taken out, it gives the row back.
    object.addEventListener('added', () => {
      if (gun.row >= 0) return;
      gun.row = this.rows.take();
      rack.guns.push(gun);
    });
    object.addEventListener('removed', () => {
      this.rows.give(gun.row);
      gun.row = -1;
      const i = rack.guns.indexOf(gun);
      if (i >= 0) rack.guns.splice(i, 1);
    });
    this.scene.add(object);
    return { object, muzzle: p.muzzle.clone(), eject: p.eject.clone(), support: p.support.clone() };
  }

  /** Where is every gun? After the scene's matrices are up to date. */
  update(eye: Vector3, forward: Vector3): void {
    for (const r of this.racks.values()) {
      let n = 0;
      let near = Infinity;
      for (let i = 0; i < r.guns.length && n < SHOWN; i++) {
        const g = r.guns[i]!;
        if (g.row < 0 || !this.shown(g.object)) continue;
        g.object.matrixWorld.decompose(_p, _q, _s);
        const d = _p.distanceTo(eye);
        // Behind the camera and too far for a shadow or a reflection.
        if (d > CFG.guns.reach[0] + 1 && (_p.x - eye.x) * forward.x + (_p.y - eye.y) * forward.y + (_p.z - eye.z) * forward.z < 0) continue;
        this.rows.put(g.row, _p, _q, _s.x);
        (r.list.array as Float32Array)[n++] = g.row;
        near = Math.min(near, d);
      }
      for (let i = 0; i < r.geos.length; i++) r.geos[i]!.instanceCount = n;
      for (let i = 0; i < r.meshes.length; i++) {
        r.meshes[i]!.visible = n > 0;
        r.meshes[i]!.userData.near = near;
        const s = r.shapes[i]!;
        s.all.main = near > CFG.guns.farAt ? s.light : undefined;
      }
      if (n) r.list.needsUpdate = true;
    }
  }
  private shown(o: Object3D): boolean {
    let p: Object3D | null = o;
    for (; p && p !== this.scene; p = p.parent) if (!p.visible) return false;
    return p !== null;
  }
  /** Material layers every gun together needs. */
  layers(into: Set<number>): void {
    for (const id of Object.keys(USES)) for (const g of this.pattern(id).parts) if (g.kind === 'solid') layersIn(g.geo, into);
  }
}
