/** Fetching and parsing of everything under public/assets: levels, characters, weapons, props and pictures. */
import {
  BufferAttribute, ClampToEdgeWrapping, CylinderGeometry, LinearFilter, LinearMipmapLinearFilter, Mesh, NoColorSpace, RepeatWrapping, SphereGeometry, SRGBColorSpace, Texture, TorusGeometry, Vector3,
  type BufferGeometry, type Group, type Object3D,
} from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import type { LevelData, LoadedLevel, PropDef, Vec3Tuple } from '../core/contracts';
import type { SkinTextures } from '../render/materials';

export const assetBase = (): string => `${import.meta.env.BASE_URL}assets/`;

async function get(url: string): Promise<Response> {
  const r = await fetch(url);
  // A dev server or a static host may answer an unknown path with its index page: treat that as missing too.
  if (!r.ok || (r.headers.get('content-type') ?? '').startsWith('text/html')) throw new Error(`Missing asset: ${url}`);
  return r;
}
const jsons = new Map<string, Promise<unknown>>();
export function loadJson<T>(url: string): Promise<T> {
  let p = jsons.get(url);
  if (!p) {
    p = get(url).then((r) => r.json());
    p.catch(() => jsons.delete(url));
    jsons.set(url, p);
  }
  return p as Promise<T>;
}
export const loadBytes = (url: string): Promise<ArrayBuffer> => get(url).then((r) => r.arrayBuffer());

/** At most a few pictures are in flight at once: a 2048 one takes 16 MB decoded, and thirty together would hurt a phone. */
let flying = 0;
const waiting: (() => void)[] = [];
async function slot<T>(job: () => Promise<T>): Promise<T> {
  if (flying >= 4) await new Promise<void>((r) => waiting.push(r));
  flying++;
  try {
    return await job();
  } finally {
    flying--;
    waiting.shift()?.();
  }
}

/** Decoded off the main thread, bytes untouched (no colour conversion, no premultiply). A picture that will not decode at
 *  once (memory pressure, a browser hiccup) is fetched and tried again before we give up on it. */
export const loadBitmap = (url: string, size?: number): Promise<ImageBitmap> => slot(() => decode(url, size));
async function decode(url: string, size?: number): Promise<ImageBitmap> {
  const o: ImageBitmapOptions = { premultiplyAlpha: 'none', colorSpaceConversion: 'none' };
  if (size) Object.assign(o, { resizeWidth: size, resizeHeight: size, resizeQuality: 'medium' });
  let last: unknown;
  for (let n = 0; n < 3; n++) {
    const blob = await get(n ? `${url}?retry=${n}` : url).then((r) => r.blob());
    try {
      return await createImageBitmap(blob, n < 2 ? o : undefined);
    } catch (e) {
      last = e;
      await new Promise((r) => setTimeout(r, 150 * (n + 1)));
    }
  }
  throw new Error(`Cannot decode ${url}: ${String(last)}`);
}

export interface TextureOptions {
  /** Scale to this many pixels square while decoding. */
  size?: number;
  srgb?: boolean;
  mips?: boolean;
  repeat?: boolean;
  aniso?: number;
}
export function bitmapTexture(img: ImageBitmap, o: TextureOptions, url: string): Texture {
  const t = new Texture(img);
  t.name = url;
  // Remembered because the picture itself is let go below.
  t.userData.width = img.width;
  t.userData.height = img.height;
  t.flipY = false;
  t.colorSpace = o.srgb ? SRGBColorSpace : NoColorSpace;
  t.generateMipmaps = o.mips ?? true;
  t.minFilter = o.mips === false ? LinearFilter : LinearMipmapLinearFilter;
  t.magFilter = LinearFilter;
  t.wrapS = t.wrapT = o.repeat ? RepeatWrapping : ClampToEdgeWrapping;
  t.anisotropy = o.aniso ?? 1;
  t.needsUpdate = true;
  // Once the GPU has its copy, let go of the decoded picture (16 MB for a 2048 map). A lost context reloads it.
  const letGo = (): void => {
    (t.image as ImageBitmap).close?.();
    t.onUpdate = null;
  };
  t.onUpdate = letGo;
  t.userData.reload = async (): Promise<void> => {
    t.image = await loadBitmap(url, o.size);
    t.onUpdate = letGo;
    t.needsUpdate = true;
  };
  return t;
}
export async function loadTexture(url: string, o: TextureOptions = {}): Promise<Texture> {
  return bitmapTexture(await loadBitmap(url, o.size), o, url);
}
/** First of several candidate files that exists (AVIF first, then what older phones read). */
export async function loadTextureAny(urls: readonly string[], o: TextureOptions = {}): Promise<Texture> {
  let last: unknown;
  for (const u of urls) {
    try {
      return await loadTexture(u, o);
    } catch (e) {
      last = e;
    }
  }
  throw last instanceof Error ? last : new Error(`Missing asset: ${urls.join(', ')}`);
}

const gltf = new GLTFLoader();
gltf.setMeshoptDecoder(MeshoptDecoder);
export async function loadGlb(url: string): Promise<Group> {
  const g = await gltf.parseAsync(await loadBytes(url), '');
  g.scene.updateMatrixWorld(true);
  return g.scene;
}

/** Runs jobs side by side and reports how much of the total weight is done. */
export class Progress {
  private done = 0;
  private total = 0;
  constructor(private readonly report?: (f: number) => void) {}
  add<T>(weight: number, p: Promise<T>): Promise<T> {
    this.total += weight;
    return p.then((v) => {
      this.done += weight;
      this.report?.(Math.min(1, this.done / this.total));
      return v;
    });
  }
}

/** Everything of one level. `dir` ends in a slash, e.g. `${assetBase()}levels/lantern/`. */
export async function loadLevel(dir: string, onProgress?: (f: number) => void): Promise<LoadedLevel> {
  const p = new Progress(onProgress);
  const data = await loadJson<LevelData>(`${dir}level.json`);
  const [scene, lightmap, groupmap, probes, nav] = await Promise.all([
    p.add(5, loadGlb(`${dir}level.glb`)),
    // No mip levels: charts lie three texels apart and would bleed into each other.
    p.add(2, loadTexture(dir + data.lightmap.base, { mips: false })),
    p.add(1, loadTexture(dir + data.lightmap.groups, { mips: false })),
    p.add(1, loadBytes(dir + data.probes.file)),
    p.add(1, data.nav ? loadBytes(dir + data.nav).then((b) => new Uint8Array(b)).catch(() => new Uint8Array(0)) : Promise.resolve(new Uint8Array(0))),
  ]);
  return { data, scene, lightmap, groupmap, probes, nav };
}

/** Fill in vertex attributes a mesh was exported without, so one shader serves all. */
export function ensureAttribute(g: BufferGeometry, name: string, size: number, fill: readonly number[]): void {
  if (g.getAttribute(name)) return;
  const n = g.getAttribute('position').count;
  const a = new Float32Array(n * size);
  for (let i = 0; i < n; i++) for (let k = 0; k < size; k++) a[i * size + k] = fill[k] ?? 0;
  g.setAttribute(name, new BufferAttribute(a, size));
}
export function meshesOf(root: Object3D): Mesh[] {
  const out: Mesh[] = [];
  root.traverse((o) => {
    if ((o as Mesh).isMesh) out.push(o as Mesh);
  });
  return out;
}

/* ------------------------------------------------------------------ characters */
export interface ExtraBone {
  name: string;
  parent: string;
  head: Vec3Tuple;
}
export interface CharacterFile {
  extraBones?: ExtraBone[];
  chains?: string[][];
  /** Texture file names when they are not <id>_albedo.avif, <id>_nrm.avif, <id>_mask.avif. */
  textures?: { albedo?: string; nrm?: string; mask?: string };
  /** Per outfit 0..3: mesh names left out (besides the `_kit` attribute, see characters.ts) and a dye. */
  variants?: { hide?: string[]; tint?: Vec3Tuple }[];
}
export interface CharacterAsset {
  id: string;
  meshes: Mesh[];
  file: CharacterFile;
  albedo: Texture | null;
  nrm: Texture | null;
  mask: Texture | null;
  /** True for the plain body used until the real model exists. */
  standin: boolean;
}
async function maybe<T>(p: Promise<T>): Promise<T | null> {
  try {
    return await p;
  } catch {
    return null;
  }
}
/** A hull, four ducted fans and one eye, nose along +Z: stands in for characters/drone.glb. */
function plainDrone(): Mesh[] {
  const hull = new SphereGeometry(0.17, 20, 12).scale(1, 0.55, 1.35);
  const parts: BufferGeometry[] = [hull];
  for (const x of [-1, 1]) for (const z of [-1, 1]) parts.push(new TorusGeometry(0.13, 0.018, 8, 22).rotateX(Math.PI / 2).translate(x * 0.28, 0.01, z * 0.21));
  parts.push(new CylinderGeometry(0.014, 0.014, 0.26, 10).rotateX(Math.PI / 2).translate(0, -0.12, 0.2));
  const body = new Mesh(mergeGeometries(parts));
  body.name = 'body';
  const eye = new Mesh(new SphereGeometry(0.05, 14, 10).translate(0, 0, 0.21));
  eye.name = 'glow';
  return [body, eye];
}

export async function loadCharacter(id: string, base = assetBase()): Promise<CharacterAsset> {
  const dir = `${base}characters/`;
  const file = await maybe(loadJson<CharacterFile>(`${dir}${id}.json`));
  const scene = file ? await maybe(loadGlb(`${dir}${id}.glb`)) : null;
  if (!scene || !file) {
    if (id === 'drone') return { id, meshes: plainDrone(), file: {}, albedo: null, nrm: null, mask: null, standin: true };
    const m = await loadGlb(`${dir}mannequin.glb`);
    return { id, meshes: meshesOf(m), file: { extraBones: [], chains: [] }, albedo: null, nrm: null, mask: null, standin: true };
  }
  const t = file.textures ?? {};
  const pick = (name: string | undefined, kind: string, srgb: boolean): Promise<Texture | null> =>
    maybe(loadTextureAny(name ? [dir + name] : [`${dir}${id}_${kind}.avif`, `${dir}${id}_${kind}.png`], { srgb, aniso: 4 }));
  const [albedo, nrm, mask] = await Promise.all([pick(t.albedo, 'albedo', true), pick(t.nrm, 'nrm', false), pick(t.mask, 'mask', false)]);
  return { id, meshes: meshesOf(scene), file, albedo, nrm, mask, standin: false };
}

/* ------------------------------------------------------------------ props and guns */
/** The painted atlas shared by all guns, or by all props. */
export type Atlas = SkinTextures;
async function loadAtlas(stem: string): Promise<Atlas | null> {
  const one = (kind: string, srgb: boolean, size?: number): Promise<Texture> => loadTextureAny([`${stem}_${kind}.avif`, `${stem}_${kind}.png`], { srgb, aniso: 4, size });
  // The mask (metal, glow, shade) at half size: it carries little detail and would cost as much memory as the paint.
  const all = await maybe(Promise.all([one('albedo', true), one('nrm', false), one('mask', false, 1024)]));
  return all ? { base: all[0], nr: all[1], mask: all[2] } : null;
}
export interface PropPack {
  scene: Object3D;
  defs: Record<string, PropDef>;
  atlas: Atlas | null;
}
export async function loadProps(base = assetBase()): Promise<PropPack | null> {
  const defs = await maybe(loadJson<Record<string, PropDef>>(`${base}props/props.json`));
  if (!defs) return null;
  const [scene, atlas] = await Promise.all([maybe(loadGlb(`${base}props/props.glb`)), loadAtlas(`${base}props/props`)]);
  return scene ? { scene, defs, atlas } : null;
}
export interface WeaponInfo {
  node?: string;
  muzzle?: Vec3Tuple;
  eject?: Vec3Tuple;
  support?: Vec3Tuple;
}
export interface WeaponPack {
  scene: Object3D;
  info: Record<string, WeaponInfo>;
  atlas: Atlas | null;
}
export async function loadWeapons(base = assetBase()): Promise<WeaponPack | null> {
  const info = await maybe(loadJson<Record<string, WeaponInfo>>(`${base}weapons/weapons.json`));
  if (!info) return null;
  const [scene, atlas] = await Promise.all([maybe(loadGlb(`${base}weapons/weapons.glb`)), loadAtlas(`${base}weapons/weapons`)]);
  return scene ? { scene, info, atlas } : null;
}
export const vec3 = (a: readonly number[] | undefined, d: readonly [number, number, number]): Vector3 => new Vector3(a?.[0] ?? d[0], a?.[1] ?? d[1], a?.[2] ?? d[2]);
