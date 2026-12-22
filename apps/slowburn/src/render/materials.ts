/** Builds the shader variants of each kind of surface and swaps them in per pass. */
import {
  AddEquation, CustomBlending, DoubleSide, FrontSide, GLSL3, MaxEquation, NoBlending, NormalBlending, OneFactor, OneMinusSrcAlphaFactor, RawShaderMaterial, Vector3,
  type BufferGeometry, type IUniform, type Material, type Mesh, type Object3D, type ShaderMaterialParameters, type Texture,
} from 'three';
import type { Quality } from '../core/contracts';
import { CFG, ENV_LEVELS, ENV_MAX, LAYER, type Features } from './config';
import * as E from './glsl/emit';
import * as K from './glsl/skin';
import * as W from './glsl/world';
import { asUniforms, type Shared } from './shared';

/** One material per pass a mesh takes part in. */
export interface PassMaterials {
  main?: Material;
  mirror?: Material;
  depth?: Material;
  ground?: Material;
  capture?: Material;
}
export type PassName = keyof PassMaterials;
type Defines = Record<string, string | number | boolean>;
/** The three maps of anything with its own painted skin: albedo; normal xy and roughness; metal, glow and occlusion. */
export interface SkinTextures {
  base: Texture;
  nr: Texture;
  mask: Texture;
  /** The pictures these were squeezed from, if they were (squeeze.ts). */
  from?: SkinTextures;
  /** Shared by every material that wears them, so they can be swapped after a lost context. */
  uniforms?: { tBase: IUniform; tNr: IUniform; tMask: IUniform };
}
const texturesOf = (t: SkinTextures): Record<string, IUniform> => (t.uniforms ??= { tBase: { value: t.base }, tNr: { value: t.nr }, tMask: { value: t.mask } });

export class Materials {
  private readonly base: Defines;
  private readonly heavy: Defines;
  private readonly lite: Defines;
  private readonly all: RawShaderMaterial[] = [];
  private readonly mirrors: boolean;
  /** Materials worn by cell meshes: three.js keeps separate programs for those, so warm them on the right kind of mesh. */
  readonly celled = new Set<Material>();

  /** `packed`: defines for textures that were squeezed, empty when nothing is. */
  constructor(private readonly s: Shared, q: Quality, f: Features, private readonly packed: Record<string, string>) {
    this.base = {
      DYN_LIGHTS: q.dynamicLights,
      ENV_MAX,
      ENV_LEVELS: `${ENV_LEVELS}.0`,
      ENV_SIZE: `${f.envSize}.0`,
    };
    const on = (k: string, v: boolean): Defines => (v ? { [k]: 1 } : {});
    this.heavy = {
      ...this.base,
      SHADOW_TAPS: f.shadowTaps, SHADOW_SEARCH: f.shadowSearch, GROUND_STEPS: f.groundSteps,
      ...on('HDR_LINEAR', q.msaa === 0), ...on('TILE_BREAK', f.tileBreak), ...on('ENV_GROUPS', f.envGroups), ...on('LM_SMOOTH', f.lmSmooth),
      ...on('WET_COAT', f.wetCoat), ...on('LEAN', f.lean), ...(f.lampGlints > 0 ? { LAMP_COUNT: f.lampGlints } : {}), ...on('RIPPLES', f.ripples),
      ...(q.reflections > 0 && f.planarTaps > 0 ? { PLANAR_TAPS: f.planarTaps } : {}),
      ...on('DEBUG_VIEW', !!(globalThis as { __renderDebug?: boolean }).__renderDebug),
    };
    this.lite = { ...this.base, SHADOW_TAPS: 4, SHADOW_SEARCH: 4 };
    this.mirrors = q.reflections > 0;
  }

  private make(name: string, vertexShader: string, fragmentShader: string, defines: Defines, own: Record<string, IUniform> = {}, o: Partial<ShaderMaterialParameters> = {}): RawShaderMaterial {
    const m = new RawShaderMaterial({
      name: `sb-${name}`, glslVersion: GLSL3, vertexShader, fragmentShader, defines, uniforms: { ...asUniforms(this.s), ...own }, blending: NoBlending, side: FrontSide, ...o,
    });
    this.all.push(m);
    return m;
  }
  private depth(name: string, vs: string, defines: Defines, own?: Record<string, IUniform>): RawShaderMaterial {
    return this.make(`${name}-depth`, vs, W.DEPTH_FRAGMENT, { ...defines, DEPTH_ONLY: 1 }, own, {
      side: DoubleSide, polygonOffset: true, polygonOffsetFactor: CFG.shadow.bias[0], polygonOffsetUnits: CFG.shadow.bias[1],
    });
  }
  private groundMap(name: string, vs: string, defines: Defines, own?: Record<string, IUniform>): RawShaderMaterial {
    return this.make(`${name}-ground`, vs, W.GROUND_FRAGMENT, { ...defines, DEPTH_ONLY: 1, GROUND_PASS: 1 }, own, {
      side: DoubleSide, depthTest: false, depthWrite: false, blending: CustomBlending, blendEquation: MaxEquation, blendSrc: OneFactor, blendDst: OneFactor,
    });
  }

  /** Lightmapped level geometry. */
  level(): PassMaterials {
    const d = { LIGHTMAP: 1 };
    return this.inCells({
      main: this.make('level', W.WORLD_VERTEX, W.WORLD_FRAGMENT, { ...this.heavy, ...d, ...this.packed }),
      ...(this.mirrors ? { mirror: this.make('level-mirror', W.WORLD_VERTEX, W.WORLD_LITE_FRAGMENT, { ...this.lite, ...d }) } : {}),
      capture: this.make('level-capture', W.WORLD_VERTEX, W.WORLD_LITE_FRAGMENT, { ...this.lite, ...d, CAPTURE: 1 }),
      depth: this.depth('level', W.WORLD_VERTEX, {}),
    });
  }
  private inCells(m: PassMaterials): PassMaterials {
    for (const x of Object.values(m)) if (x) this.celled.add(x as Material);
    return m;
  }
  /** Glowing parts of the level, all in one mesh. */
  signs(): PassMaterials {
    return this.inCells(this.emitter(false));
  }
  /**
   * Probe-lit things: gates and guns (one mesh each) or props (instanced). Made of the level's material layers, or
   * painted in one atlas of their own.
   */
  solid(instanced: boolean, atlas?: SkinTextures): PassMaterials {
    const d: Defines = { ...(instanced ? { INSTANCED: 1 } : {}), ...(atlas ? { ATLAS: 1 } : {}) };
    const n = `${instanced ? 'props' : 'solid'}${atlas ? '-atlas' : ''}`;
    const own = atlas ? texturesOf(atlas) : {};
    const heavy = { ...this.heavy, ...d, ...(!atlas || atlas.from ? this.packed : {}) } as Defines;
    delete heavy.PLANAR_TAPS;
    delete heavy.GROUND_STEPS;
    return {
      main: this.make(n, W.WORLD_VERTEX, W.WORLD_FRAGMENT, heavy, own),
      ...(this.mirrors ? { mirror: this.make(`${n}-mirror`, W.WORLD_VERTEX, W.WORLD_LITE_FRAGMENT, { ...this.lite, ...d }, own) } : {}),
      depth: this.depth(n, W.WORLD_VERTEX, d),
      ground: this.groundMap(n, W.WORLD_VERTEX, d),
    };
  }
  body(t: SkinTextures, o: { standin: boolean; rigid: boolean; tangents: boolean }): PassMaterials {
    const own = texturesOf(t);
    const d: Defines = { TAME: 1, ...(o.standin ? { STANDIN: 1 } : {}), ...(o.rigid ? { RIGID: 1 } : {}), ...(o.tangents ? { TANGENTS: 1 } : {}) };
    return {
      main: this.make('body', K.SKIN_VERTEX, K.SKIN_FRAGMENT, { ...this.heavy, ...d, ...(t.from ? this.packed : {}) }, own, { side: DoubleSide }),
      ...(this.mirrors ? { mirror: this.make('body-mirror', K.SKIN_VERTEX, K.SKIN_LITE_FRAGMENT, { ...this.lite, ...d }, own, { side: DoubleSide }) } : {}),
      depth: this.depth('body', K.SKIN_VERTEX, d),
      ground: this.groundMap('body', K.SKIN_VERTEX, d),
    };
  }
  emitter(instanced: boolean): PassMaterials {
    if (instanced) {
      const heavy = { ...this.heavy, INSTANCED: 1 } as Defines;
      delete heavy.PLANAR_TAPS;
      return {
        main: this.make('emit-props', E.EMIT_VERTEX, E.EMIT_FRAGMENT, heavy),
        ...(this.mirrors ? { mirror: this.make('emit-props-mirror', E.EMIT_VERTEX, E.EMIT_LITE_FRAGMENT, { ...this.lite, INSTANCED: 1 }) } : {}),
      };
    }
    return {
      main: this.make('emit', E.EMIT_VERTEX, E.EMIT_FRAGMENT, this.heavy),
      ...(this.mirrors ? { mirror: this.make('emit-mirror', E.EMIT_VERTEX, E.EMIT_LITE_FRAGMENT, this.lite) } : {}),
      capture: this.make('emit-capture', E.EMIT_VERTEX, E.EMIT_LITE_FRAGMENT, { ...this.lite, CAPTURE: 1 }),
    };
  }
  decal(): PassMaterials {
    return { main: this.make('decal', E.DECAL_VERTEX, E.DECAL_FRAGMENT, this.heavy, {}, { transparent: true, blending: NormalBlending, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1.5, polygonOffsetUnits: -2 }) };
  }
  glass(): PassMaterials {
    return {
      main: this.make('glass', E.GLASS_VERTEX, E.GLASS_FRAGMENT, this.heavy, {}, {
        transparent: true, depthWrite: false, side: DoubleSide, forceSinglePass: true, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor,
      }),
    };
  }
  sky(): PassMaterials {
    const o = { depthWrite: false, side: DoubleSide } as const;
    return {
      main: this.make('sky', E.SKY_VERTEX, E.SKY_FRAGMENT, this.heavy, {}, o),
      ...(this.mirrors ? { mirror: this.make('sky-mirror', E.SKY_VERTEX, E.SKY_FRAGMENT, { ...this.lite, MIRROR: 1 }, {}, o) } : {}),
      capture: this.make('sky-capture', E.SKY_VERTEX, E.SKY_FRAGMENT, { ...this.lite, MIRROR: 1 }, {}, o),
    };
  }
  get list(): readonly RawShaderMaterial[] {
    return this.all;
  }
  dispose(): void {
    for (const m of this.all) m.dispose();
    this.all.length = 0;
  }
}

const BIT: Record<PassName, number> = {
  main: 1 << LAYER.main,
  mirror: 1 << LAYER.mirror,
  depth: 1 << LAYER.castDynamic,
  ground: 1 << LAYER.ground,
  capture: 1 << LAYER.capture,
};

/** Cheaper geometry for some passes; the mesh's own is used for the rest. */
export type PassShapes = Partial<Record<PassName, BufferGeometry>>;
interface Entry {
  mesh: Mesh;
  mats: PassMaterials;
  own: BufferGeometry;
  shapes: PassShapes | null;
  culled: boolean;
  mask: number;
  reach: Reach | null;
}
/** Metres from the eye past which a thing drops out of the mirror, and out of moving shadows and grounding. */
export interface Reach {
  mirror: number;
  depth: number;
}
const _c = new Vector3();
/** Meshes the renderer owns, with the material each wears in each pass. Layers decide who shows up where. */
export class Registry {
  private readonly items: Entry[] = [];
  current: PassName = 'main';

  add(mesh: Mesh, mats: PassMaterials, o: { staticCaster?: boolean; noShadow?: boolean; shapes?: PassShapes; reach?: Reach } = {}): void {
    let mask = 0;
    for (const k of Object.keys(mats) as PassName[]) if (mats[k]) mask |= BIT[k];
    if (o.staticCaster && mats.depth) mask = (mask & ~BIT.depth) | (1 << LAYER.castStatic);
    if (o.noShadow) mask &= ~BIT.depth;
    mesh.layers.mask = mask;
    mesh.material = mats[this.current] ?? mats.main ?? Object.values(mats).find((m) => m)!;
    this.items.push({ mesh, mats, own: mesh.geometry, shapes: o.shapes ?? null, culled: mesh.frustumCulled, mask, reach: o.reach ?? null });
  }
  remove(mesh: Mesh): void {
    const i = this.items.findIndex((e) => e.mesh === mesh);
    if (i >= 0) this.items.splice(i, 1);
  }
  removeUnder(root: Object3D): void {
    root.traverse((o) => this.remove(o as Mesh));
  }
  use(pass: PassName): void {
    if (pass === this.current) return;
    this.current = pass;
    for (let i = 0; i < this.items.length; i++) {
      const e = this.items[i]!;
      const m = e.mats[pass];
      if (m) e.mesh.material = m;
      if (e.shapes) e.mesh.geometry = e.shapes[pass] ?? e.own;
    }
  }
  /** Decide who is near enough for the mirror and the shadows. Instanced meshes say how near they are in userData.near. */
  range(eye: Vector3): void {
    for (let i = 0; i < this.items.length; i++) {
      const e = this.items[i]!;
      const r = e.reach;
      if (!r) continue;
      let d = e.mesh.userData.near as number | undefined;
      if (d === undefined) {
        if (!e.own.boundingSphere) e.own.computeBoundingSphere();
        const s = e.own.boundingSphere!;
        d = _c.copy(s.center).applyMatrix4(e.mesh.matrixWorld).distanceTo(eye) - s.radius;
      }
      let m = e.mask;
      if (d > r.mirror) m &= ~BIT.mirror;
      if (d > r.depth) m &= ~(BIT.depth | BIT.ground);
      e.mesh.layers.mask = m;
    }
  }
  /** Turn frustum culling off for one frame, and back to what each mesh had. */
  cull(on: boolean): void {
    for (const e of this.items) {
      e.mesh.frustumCulled = on && e.culled;
      e.mesh.userData.all = !on;
      if (!on) e.mesh.layers.mask = e.mask;
    }
  }
  get entries(): readonly Entry[] {
    return this.items;
  }
}
