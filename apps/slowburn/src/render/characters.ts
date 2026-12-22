/** Bodies: every figure of one model is a single instanced draw, posed from one shared bone texture. */
import {
  BufferAttribute, DataTexture, FloatType, Frustum, InstancedBufferAttribute, InstancedBufferGeometry, DynamicDrawUsage, LinearFilter, Matrix4, Mesh, NearestFilter, Object3D, RGBAFormat, SRGBColorSpace, Sphere,
  UnsignedByteType, Vector3, type BufferGeometry, type PerspectiveCamera, type Scene, type SkinnedMesh, type Texture,
} from 'three';
import rig from '../../content/rig.json';
import { loadCharacter, type CharacterAsset } from '../assets/load';
import { CFG } from './config';
import type { CharacterView, LevelData, ModelId, Vec3Tuple, WorldPose } from '../core/contracts';
import type { LightField } from './field';
import { SKIN_HEAD } from './glsl/skin';
import { simplify } from './lod';
import type { Materials, PassMaterials, Registry, SkinTextures } from './materials';
import type { Shared } from './shared';
import type { Squeezer } from './squeeze';

/** Texels per row: a head of per-body values (state, then where its light comes from) and two per bone. */
const WIDTH = 128;
const ROWS = 48;
const MAX_BONES = (WIDTH - SKIN_HEAD) / 2;
export type BodyId = ModelId | 'drone';

function dot(r: number, g: number, b: number, srgb: boolean): Texture {
  const t = new DataTexture(new Uint8Array([r, g, b, 255]), 1, 1, RGBAFormat, UnsignedByteType);
  if (srgb) t.colorSpace = SRGBColorSpace;
  t.minFilter = t.magFilter = LinearFilter;
  t.needsUpdate = true;
  return t;
}

interface Piece {
  name: string;
  /** 0 = always worn, 1..4 = only by outfit kit - 1. */
  kit: number;
  mesh: Mesh;
  /** Full shape, then the mirror's and the shadow's: all drawn for the same bodies. */
  geos: InstancedBufferGeometry[];
  count: number;
  rows: InstancedBufferAttribute;
  /** How many of the listed bodies wear the full mesh, and how many are near enough for the mirror, shadows and grounding. */
  near: number;
  within: [number, number, number];
  far: { mesh: Mesh; geo: InstancedBufferGeometry; rows: InstancedBufferAttribute; count: number } | null;
}
interface Model {
  id: BodyId;
  pieces: Piece[];
  rest: Float32Array;
  bones: number;
  rigid: boolean;
  views: BodyView[];
  asset: CharacterAsset;
  tint: Vec3Tuple;
  radius: number;
  /** Its textures were let go to save memory. */
  asleep: boolean;
  skin: SkinTextures;
}

/**
 * Kit parts are marked per vertex by `_kit` (0 = everyone, n + 1 = outfit n). One index list per value turns that into
 * separate draws over the same vertices, so the shaders never look at parts nobody wears.
 */
export function splitKits(g: BufferGeometry): [number, BufferAttribute | null][] {
  const kit = g.getAttribute('_kit');
  const index = g.getIndex();
  if (!kit) return [[0, index]];
  const n = index ? index.count : kit.count;
  const lists = new Map<number, number[]>();
  for (let i = 0; i + 2 < n; i += 3) {
    const a = index ? index.getX(i) : i;
    const k = Math.round(kit.getX(a));
    let l = lists.get(k);
    if (!l) lists.set(k, (l = []));
    l.push(a, index ? index.getX(i + 1) : i + 1, index ? index.getX(i + 2) : i + 2);
  }
  if (lists.size === 1) return [[[...lists.keys()][0]!, index]];
  const big = kit.count > 65535;
  return [...lists].sort((x, y) => x[0] - y[0]).map(([k, l]) => [k, new BufferAttribute(big ? new Uint32Array(l) : new Uint16Array(l), 1)]);
}

export class BodyView implements CharacterView {
  readonly object = new Object3D();
  visible = true;
  variant = 0;
  gone = false;
  /** Metres from the eye, this frame. */
  away = 0;
  constructor(readonly model: Model, readonly row: number, private readonly data: Float32Array, private readonly owner: Bodies) {
    this.object.name = `body:${model.id}`;
    const o = this.at(0);
    data.set([0.1, 0.9, 1, 0, 0, 0, 0, (row * 0.37) % 1, ...model.tint, model.id === 'runner' ? 1 : 0, 0, 0, 0, 0], o);
    for (let i = 0; i < MAX_BONES; i++) data.set([0, -100, 0, 0, 0, 0, 0, 1], o + (SKIN_HEAD + i * 2) * 4);
  }
  private at(texel: number): number {
    return (this.row * WIDTH + texel) * 4;
  }

  /** Bones are stored ready to use: v' = R v + t, with t = p - R * rest. */
  setPose(pose: WorldPose): void {
    const { rest, bones, rigid } = this.model;
    if (rigid) return;
    const d = this.data;
    const n = Math.min(bones, pose.q.length >> 2, (pose.p.length / 3) | 0);
    let o = this.at(SKIN_HEAD);
    for (let i = 0; i < bones; i++, o += 8) {
      // Extra bones without a pose of their own ride on the hips.
      const k = i < n ? i : 0;
      const x = pose.q[k * 4]!, y = pose.q[k * 4 + 1]!, z = pose.q[k * 4 + 2]!, w = pose.q[k * 4 + 3]!;
      const rx = rest[k * 3]!, ry = rest[k * 3 + 1]!, rz = rest[k * 3 + 2]!;
      const cx = y * rz - z * ry + w * rx, cy = z * rx - x * rz + w * ry, cz = x * ry - y * rx + w * rz;
      d[o] = pose.p[k * 3]! - rx - 2 * (y * cz - z * cy);
      d[o + 1] = pose.p[k * 3 + 1]! - ry - 2 * (z * cx - x * cz);
      d[o + 2] = pose.p[k * 3 + 2]! - rz - 2 * (x * cy - y * cx);
      d[o + 4] = x;
      d[o + 5] = y;
      d[o + 6] = z;
      d[o + 7] = w;
    }
    this.object.position.set(pose.p[0]!, pose.p[1]!, pose.p[2]!);
  }
  setGlow(color: Vec3Tuple, intensity: number): void {
    const o = this.at(0);
    this.data[o] = color[0];
    this.data[o + 1] = color[1];
    this.data[o + 2] = color[2];
    this.data[o + 3] = intensity;
  }
  setFlash(v: number): void {
    this.data[this.at(1)] = v;
  }
  setDissolve(v: number): void {
    this.data[this.at(1) + 1] = v;
  }
  setWet(v: number): void {
    this.data[this.at(1) + 2] = v;
  }
  /** Outfit variation 0..3: shows the parts whose `_kit` is 0 or n + 1, and changes the dye a little. */
  setVariant(n: number): void {
    this.variant = n;
    const v = this.model.asset.file.variants?.[n];
    const t = v?.tint ?? [1, 1, 1];
    const o = this.at(2);
    for (let i = 0; i < 3; i++) this.data[o + i] = this.model.tint[i]! * t[i]!;
  }
  setVisible(v: boolean): void {
    this.visible = v;
  }
  get dissolved(): number {
    return this.data[this.at(1) + 1]!;
  }
  /** Rigid models follow their object's transform. */
  sync(): void {
    if (!this.model.rigid) return;
    const o = this.at(SKIN_HEAD);
    const p = this.object.position;
    const q = this.object.quaternion;
    this.data[o] = p.x;
    this.data[o + 1] = p.y;
    this.data[o + 2] = p.z;
    this.data[o + 4] = q.x;
    this.data[o + 5] = q.y;
    this.data[o + 6] = q.z;
    this.data[o + 7] = q.w;
  }
  dispose(): void {
    if (this.gone) return;
    this.gone = true;
    this.owner.drop(this);
  }
}

const mapsOf = (m: Model): (Texture | null)[] => [m.asset.albedo, m.asset.nrm, m.asset.mask];
const STANDIN_TINT: Partial<Record<BodyId, Vec3Tuple>> = {
  runner: [0.78, 0.79, 0.83], scrapper: [0.16, 0.13, 0.09], chorister: [0.10, 0.05, 0.13], guard: [0.055, 0.058, 0.07], heavy: [0.09, 0.085, 0.085], boss: [0.12, 0.12, 0.14], drone: [0.1, 0.1, 0.12],
};
/** Which model stands for a foe of a level's encounters. */
export function modelsOf(d: LevelData): Set<string> {
  const out = new Set<string>(['runner']);
  for (const e of d.encounters) for (const w of e.waves) for (const x of w.enemies) {
    out.add(x.type === 'drone' ? 'drone' : x.type === 'boss' ? 'boss' : x.type === 'heavy' ? 'heavy' : x.faction === 'rustmouth' ? 'scrapper' : x.faction === 'choir' ? 'chorister' : 'guard');
  }
  return out;
}
const _s = new Sphere();
const _m = new Matrix4();
const _f = new Frustum();
const _c = new Vector3();

export class Bodies {
  private readonly data = new Float32Array(WIDTH * ROWS * 4);
  private readonly texture: DataTexture;
  private readonly models = new Map<string, Promise<Model>>();
  private readonly ready: Model[] = [];
  private readonly freeRows = Array.from({ length: ROWS }, (_, i) => ROWS - 1 - i);
  private readonly white = dot(150, 150, 156, true);
  private readonly flat = dot(128, 128, 140, false);
  private readonly plain = dot(0, 0, 255, false);
  private readonly allGlow = dot(0, 255, 255, false);
  private rain = 0;
  /** Where light comes from in the loaded level. */
  field: LightField | null = null;
  /** Compile hook set by the renderer, so a model that arrives mid-level does not hitch. */
  onModel: (() => Promise<void>) | null = null;

  constructor(private readonly scene: Scene, private readonly reg: Registry, private readonly mats: Materials, s: Shared, private readonly squeeze: Squeezer) {
    this.texture = new DataTexture(this.data, WIDTH, ROWS, RGBAFormat, FloatType);
    this.texture.minFilter = this.texture.magFilter = NearestFilter;
    for (let r = 0; r < ROWS; r++) for (let i = 0; i < MAX_BONES; i++) this.data.set([0, -100, 0, 0, 0, 0, 0, 1], (r * WIDTH + SKIN_HEAD + i * 2) * 4);
    this.texture.needsUpdate = true;
    s.tBones.value = this.texture;
  }

  async create(id: BodyId): Promise<BodyView> {
    let p = this.models.get(id);
    if (!p) this.models.set(id, (p = this.load(id)));
    const m = await p;
    const row = this.freeRows.pop();
    if (row === undefined) throw new Error('Too many bodies');
    const v = new BodyView(m, row, this.data, this);
    v.setWet(this.rain);
    m.views.push(v);
    this.scene.add(v.object);
    return v;
  }
  drop(v: BodyView): void {
    const i = v.model.views.indexOf(v);
    if (i >= 0) v.model.views.splice(i, 1);
    v.object.removeFromParent();
    this.freeRows.push(v.row);
  }

  private async load(id: BodyId): Promise<Model> {
    const asset = await loadCharacter(id);
    const names = rig.bones.map((b) => b.name);
    const heads: number[][] = rig.bones.map((b) => b.head);
    for (const b of asset.file.extraBones ?? []) {
      names.push(b.name);
      heads.push(b.head);
    }
    if (names.length > MAX_BONES) console.warn(`SLOWBURN render: ${id} has ${names.length} bones, only ${MAX_BONES} fit`);
    const skinned = asset.meshes.some((m) => m.geometry.getAttribute('skinIndex'));
    const skin = this.squeeze.adopt({ base: asset.albedo ?? this.white, nr: asset.nrm ?? this.flat, mask: asset.mask ?? this.plain });
    const mats: PassMaterials = this.mats.body(
      skin,
      { standin: asset.standin && skinned, rigid: !skinned, tangents: asset.meshes.every((m) => m.geometry.getAttribute('tangent')) },
    );
    // Something that only glows (the eye of the plain drone) has its own flat maps.
    const lit = asset.meshes.some((m) => m.name === 'glow') ? this.mats.body({ base: this.white, nr: this.flat, mask: this.allGlow }, { standin: false, rigid: !skinned, tangents: false }) : mats;
    const pieces: Piece[] = [];
    for (const src of asset.meshes) {
      const g = src.geometry;
      if (!g.getAttribute('normal')) g.computeVertexNormals();
      if (skinned) this.remap(src as SkinnedMesh, names);
      else g.applyMatrix4(src.matrixWorld);
      for (const [kit, index] of splitKits(g)) {
        const rows = new InstancedBufferAttribute(new Float32Array(ROWS), 1);
        rows.setUsage(DynamicDrawUsage);
        const farRows = new InstancedBufferAttribute(new Float32Array(ROWS), 1);
        farRows.setUsage(DynamicDrawUsage);
        const instanced = (from: BufferGeometry, idx: BufferAttribute | null, list = rows): InstancedBufferGeometry => {
          const geo = new InstancedBufferGeometry();
          geo.setIndex(idx);
          for (const k of ['position', 'normal', 'tangent', 'uv', 'skinIndex', 'skinWeight']) {
            const at = from.getAttribute(k);
            if (at) geo.setAttribute(k, at);
          }
          geo.setAttribute('iRow', list);
          geo.instanceCount = 0;
          return geo;
        };
        const full = instanced(g, index);
        const mirror = simplify(g, index, CFG.body.lod[0], true);
        const shade = simplify(g, index, CFG.body.lod[1], false);
        const blot = simplify(g, index, CFG.body.lod[2], false);
        const geos = [full, ...[mirror, shade, blot].map((x) => instanced(x, x.getIndex()))];
        const mesh = new Mesh<BufferGeometry>(full);
        mesh.name = `${id}:${src.name}${kit ? `:${kit}` : ''}`;
        mesh.frustumCulled = false;
        mesh.matrixAutoUpdate = false;
        const worn = src.name === 'glow' ? lit : mats;
        // Pads and pouches are too small to matter in shadows and puddles: one draw each, not four.
        this.reg.add(mesh, kit ? { main: worn.main } : worn, { shapes: { mirror: geos[1], depth: geos[2], ground: geos[3] } });
        this.scene.add(mesh);
        // Those across the street wear a lighter copy: same skin, small folds gone.
        let far: Piece['far'] = null;
        if (!kit && id !== 'runner') {
          const light = simplify(g, index, CFG.body.farCube, true);
          const geo = instanced(light, light.getIndex(), farRows);
          const twin = new Mesh<BufferGeometry>(geo);
          twin.name = `${mesh.name}:far`;
          twin.frustumCulled = false;
          twin.matrixAutoUpdate = false;
          this.reg.add(twin, { main: worn.main });
          this.scene.add(twin);
          far = { mesh: twin, geo, rows: farRows, count: 0 };
        }
        pieces.push({ name: src.name, kit, mesh, geos, count: 0, near: 0, within: [0, 0, 0], rows, far });
      }
    }
    const m: Model = {
      id, asset, pieces, rest: new Float32Array(heads.flat()), bones: Math.min(names.length, MAX_BONES), rigid: !skinned, views: [],
      tint: asset.standin ? (STANDIN_TINT[id] ?? [0.1, 0.1, 0.1]) : [1, 1, 1], radius: id === 'boss' || id === 'heavy' ? 2.2 : 1.6, asleep: false, skin,
    };
    await this.onModel?.();
    this.ready.push(m);
    return m;
  }

  /** The file lists its joints in its own order: rewrite vertex joints to the rig's. Names decide. */
  private remap(mesh: SkinnedMesh, names: readonly string[]): void {
    const bones = mesh.skeleton?.bones;
    const idx = mesh.geometry.getAttribute('skinIndex');
    if (!bones || !idx || mesh.geometry.userData.remapped) return;
    const map = bones.map((b) => Math.max(0, names.indexOf(b.name)));
    for (let i = 0; i < idx.count; i++) idx.setXYZW(i, map[idx.getX(i)] ?? 0, map[idx.getY(i)] ?? 0, map[idx.getZ(i)] ?? 0, map[idx.getW(i)] ?? 0);
    mesh.geometry.userData.remapped = true;
  }

  setRain(v: number): void {
    this.rain = v;
    for (const m of this.ready) for (const b of m.views) b.setWet(v);
  }

  /** Decide who is drawn and hand the poses to the GPU. `all`: draw one of everything, out of sight (see index.ts). */
  private readonly seen: BodyView[] = [];
  update(eye: PerspectiveCamera, all = false): void {
    _f.setFromProjectionMatrix(_m.multiplyMatrices(eye.projectionMatrix, eye.matrixWorldInverse));
    for (const m of this.ready) {
      for (const p of m.pieces) {
        p.count = p.near = p.within[0] = p.within[1] = p.within[2] = 0;
        if (p.far) p.far.count = 0;
      }
      const seen = this.seen;
      seen.length = 0;
      for (const v of m.views) {
        if (!v.visible || !v.object.visible || v.dissolved >= 0.995) continue;
        if (m.asleep) void this.wake(m);
        v.sync();
        this.field?.describe(v.object.position, this.data, (v.row * WIDTH + 3) * 4);
        // Generous: a body just out of view may still throw a shadow or a reflection into it.
        _s.set(_c.copy(v.object.position), m.radius + 2.5);
        if (!_f.intersectsSphere(_s)) continue;
        v.away = _c.distanceTo(eye.position);
        let k = seen.length;
        seen.push(v);
        for (; k > 0 && seen[k - 1]!.away > v.away; k--) seen[k] = seen[k - 1]!;
        seen[k] = v;
      }
      // Nearest first, so that each pass can stop after those close enough to matter to it.
      for (let k = 0; k < seen.length; k++) {
        const v = seen[k]!;
        const hide = m.asset.file.variants?.[v.variant]?.hide;
        for (const p of m.pieces) {
          if ((p.kit > 0 && p.kit !== v.variant + 1) || hide?.includes(p.name)) continue;
          (p.rows.array as Float32Array)[p.count++] = v.row;
          for (let i = 0; i < 3; i++) if (v.away < CFG.body.reach[i]!) p.within[i] = p.count;
          if (!p.far) p.near = p.count;
          else if (v.away < CFG.body.farAt) p.near = p.count;
          else (p.far.rows.array as Float32Array)[p.far.count++] = v.row;
        }
      }
      for (const p of m.pieces) {
        // A row nobody uses lies a hundred metres down: enough to make the driver build its pipelines.
        if (all && this.freeRows.length) {
          if (p.count === 0) (p.rows.array as Float32Array)[p.count++] = this.freeRows[0]!;
          p.near = p.within[0] = p.within[1] = p.within[2] = p.count;
          if (p.far && p.far.count === 0) (p.far.rows.array as Float32Array)[p.far.count++] = this.freeRows[0]!;
        }
        p.geos[0]!.instanceCount = p.near;
        for (let i = 0; i < 3; i++) p.geos[i + 1]!.instanceCount = p.within[i]!;
        if (p.far) {
          p.far.geo.instanceCount = p.far.count;
          p.far.mesh.visible = p.far.count > 0;
          if (p.far.count) p.far.rows.needsUpdate = true;
        }
        p.mesh.visible = p.count > 0;
        if (p.count > 0) p.rows.needsUpdate = true;
      }
    }
    this.texture.needsUpdate = true;
  }

  textures(): (Texture | null)[] {
    return this.ready.filter((m) => !m.asleep && !m.skin.from).flatMap(mapsOf);
  }
  /**
   * Keep only the paint of the models a level uses: each costs 17 MB on the GPU and there are seven. The others drop
   * theirs and fetch it again (from the browser's cache) when a later level, or a surprise guest, needs them.
   */
  async keep(ids: ReadonlySet<string>): Promise<void> {
    for (const m of this.ready) {
      if (ids.has(m.id)) await this.wake(m);
      else if (!m.asleep && !m.asset.standin && !m.skin.from) {
        m.asleep = true;
        for (const t of mapsOf(m)) t?.dispose();
      }
    }
  }
  private async wake(m: Model): Promise<void> {
    if (!m.asleep) return;
    m.asleep = false;
    await Promise.all(mapsOf(m).map((t) => (t?.userData.reload as (() => Promise<void>) | undefined)?.()));
  }
  async restore(): Promise<void> {
    for (const m of this.ready) if (m.skin.from) await this.squeeze.renew(m.skin);
    for (const m of this.ready) if (!m.asleep && !m.skin.from) for (const t of mapsOf(m)) await (t?.userData.reload as (() => Promise<void>) | undefined)?.();
  }
}
