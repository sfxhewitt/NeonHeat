/**
 * RENDER: the lit world. createRenderer(canvas, quality) gives the RenderApi of the contract, plus setScale(s) for dynamic
 * resolution. One frame: key light shadows, grounding map, rain rings, mirror floor, multisampled main pass, resolve,
 * post.volumetrics, fxScene, distortion, post.finish. Numbers: content/render.json. Test page: labs/render.html.
 */
import {
  BufferAttribute, BufferGeometry, Mesh, PerspectiveCamera, Scene, Vector3, WebGLRenderer, type Material, type Texture,
} from 'three';
import { loadProps, loadWeapons, type PropPack, type WeaponPack } from '../assets/load';
import type { CharacterView, FrameLook, LevelData, LevelLight, LoadedLevel, ModelId, PostApi, PostInputs, PropBody, PropDef, Quality, RenderApi, WeaponView } from '../core/contracts';
import { clamp } from '../core/math';
import { Bodies, modelsOf, type BodyId } from './characters';
import { CellMesh, type Sight } from './cells';
import { CFG, featuresFor, type Features } from './config';
import { EnvMaps } from './env';
import { PlainPost, type PostModule } from './fallback-post';
import { BODY_LIGHT, fillProbes, LightField } from './field';
import { Gfx, type GpuTexture, type Pass, type Target } from './gfx';
import { DECODE } from './glsl/passes';
import { GroundMap } from './ground';
import { animateGroups, NeonTable } from './groups';
import { LevelView } from './level';
import { LightPool } from './lights';
import { Materials, Registry, type PassMaterials } from './materials';
import { Mirror } from './mirror';
import { PropViews } from './props';
import { Rows } from './rigid';
import { KeyShadow } from './shadow';
import { asUniforms, createShared } from './shared';
import { Squeezer } from './squeeze';
import { TextureBank } from './textures';
import { Weapons } from './weapons';

export { qualityFor } from './config';
export { pickTier } from './bench';

const _v = new Vector3();
const _p = new Vector3();

const newLook = (): FrameLook => ({
  time: { real: 0, realDt: 0, world: 0, worldDt: 0, heroDt: 0, scale: 1, burn: 0 },
  exposure: 1, damage: 0, lowHealth: 0, flash: 0, dead: 0, dof: 0, focus: 5, beat: 0, shocks: [], letterbox: 0, fade: 0,
});

interface SignLight {
  id: number;
  light: LevelLight;
  full: number;
}

const SEE_ALL: Sight = { first: 0, steps: [], end: Infinity };

export class SlowburnRenderer implements RenderApi {
  readonly gl: WebGLRenderer;
  readonly scene = new Scene();
  readonly fxScene = new Scene();
  readonly camera = new PerspectiveCamera(52, 2, 0.08, 200);
  readonly look = newLook();
  readonly lights: LightPool;
  readonly shared: RenderApi['shared'];
  readonly stats = { calls: 0, triangles: 0, ms: 0 };
  /** Draw calls and triangles per pass of the last frame, for the lab and the budget checks. */
  readonly passes: Record<string, { calls: number; triangles: number }> = {};

  readonly gfx: Gfx;
  readonly squeeze: Squeezer;
  private readonly s;
  private readonly f: Features;
  private readonly reg = new Registry();
  private readonly mats: Materials;
  private readonly rows = new Rows();
  private readonly sets: { level: PassMaterials; solid: PassMaterials; props: PassMaterials; emit: PassMaterials; emitProps: PassMaterials; decal: PassMaterials; glass: PassMaterials; sky: PassMaterials };
  private readonly bank: TextureBank;
  private readonly neon = new NeonTable();
  private readonly key: KeyShadow;
  private readonly ground: GroundMap;
  private readonly mirror: Mirror;
  private readonly env: EnvMaps;
  private readonly bodies: Bodies;
  private readonly props: PropViews;
  private readonly guns: Weapons;
  private propPack: PropPack | null = null;
  private gunPack: WeaponPack | null = null;
  private propPaint: PassMaterials | null = null;
  private gunPaint: PassMaterials | null = null;
  private post: PostApi;
  private readonly plain: PlainPost;
  private loaded: LoadedLevel | null = null;
  private view: LevelView | null = null;
  private probeTex: GpuTexture[] = [];
  private signLights: SignLight[] = [];
  private readonly lampData = new Float32Array(BODY_LIGHT);

  /* targets */
  private css: [number, number, number] = [956, 440, 1];
  private scale = 1;
  private w = 0;
  private h = 0;
  private ms: Target | null = null;
  private resolved: Target | null = null;
  private hdr: Target | null = null;
  private distort: Target | null = null;
  private packed: GpuTexture | null = null;
  private color: GpuTexture | null = null;
  private depth: GpuTexture | null = null;
  private bent: GpuTexture | null = null;
  private readonly decode: Pass;
  private readonly inputs: PostInputs;
  private readonly keyInput: NonNullable<PostInputs['key']>;
  private lost = false;
  /** Where the last loadLevel spent its time, ms. */
  loadMs = { materials: 0, shaders: 0, reflections: 0, firstFrame: 0 };
  private compiled = new WeakSet<Material>();
  /** Made only if some gate carries lamps. */
  private looseSigns: PassMaterials | null = null;

  constructor(canvas: HTMLCanvasElement, readonly quality: Quality) {
    const q = quality;
    const gl = (this.gl = new WebGLRenderer({ canvas, antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance' }));
    // Everything below is ours: three.js clears, converts and counts nothing on its own.
    gl.autoClear = false;
    gl.info.autoReset = false;
    gl.setPixelRatio(1);
    this.gfx = new Gfx(gl);
    this.f = featuresFor(q.tier);
    this.s = createShared(q.dynamicLights);
    this.shared = this.s;
    this.squeeze = new Squeezer(this.gfx);
    this.squeeze.init((globalThis as { __squeeze?: 'bc' | 'off' }).__squeeze ?? 'auto');
    this.mats = new Materials(this.s, q, this.f, this.squeeze.defines);
    const m = this.mats;
    this.sets = { level: m.level(), solid: m.solid(false), props: m.solid(true), emit: m.signs(), emitProps: m.emitter(true), decal: m.decal(), glass: m.glass(), sky: m.sky() };
    this.bank = new TextureBank(this.gfx, this.s, this.f, this.squeeze);
    this.lights = new LightPool(q.dynamicLights);
    this.key = new KeyShadow(this.gfx, this.s, q.shadowSize);
    this.ground = new GroundMap(this.gfx, this.s, this.f.groundSize);
    this.mirror = new Mirror(this.gfx, this.s, q.reflections, Math.min(q.msaa, 2, gl.capabilities.maxSamples));
    this.env = new EnvMaps(this.gfx, this.s, this.f);
    this.bodies = new Bodies(this.scene, this.reg, m, this.s, this.squeeze);
    this.bodies.onModel = () => this.compile();
    this.props = new PropViews(this.scene, this.reg, () => ({ solid: this.sets.props, glow: this.sets.emitProps, painted: this.propPaint }), () => this.propPack, this.lights, this.rows);
    this.guns = new Weapons(this.scene, this.reg, () => ({ solid: this.sets.props, glow: this.sets.emitProps, painted: this.gunPaint }), () => this.gunPack, this.rows);
    this.s.tRows.value = this.rows.texture;
    this.decode = this.gfx.pass('decode', DECODE, { tSrc: { value: null } });
    this.plain = new PlainPost(this.gfx);
    this.post = this.plain;
    this.s.tNeon.value = this.neon.texture;
    // World matrices are brought up to date once a frame, not once per pass.
    this.scene.matrixWorldAutoUpdate = false;
    this.addSky();
    this.keyInput = { light: null as never, map: null as never, matrix: new Float32Array(16) };
    this.inputs = { color: null as never, depth: null as never, distort: null, camera: this.camera, look: this.look, level: null, groups: this.s.uGroupColors.value, key: null };
    canvas.addEventListener('webglcontextlost', () => {
      this.lost = true;
      this.watch();
    });
    canvas.addEventListener('webglcontextrestored', () => void this.restore());
  }

  private addSky(): void {
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    const m = new Mesh(g);
    m.name = 'sky';
    m.frustumCulled = false;
    m.renderOrder = 5; // after all solid things: only what is left of the sky is shaded
    this.reg.add(m, this.sets.sky);
    this.scene.add(m);
  }

  async init(): Promise<void> {
    this.bank.init();
    this.key.init();
    this.ground.init();
    this.allocate();
    [this.propPack, this.gunPack] = await Promise.all([loadProps(), loadWeapons()]);
    if (this.propPack?.atlas) this.propPaint = this.mats.solid(true, (this.propPack.atlas = this.squeeze.adopt(this.propPack.atlas)));
    if (this.gunPack?.atlas) this.gunPaint = this.mats.solid(true, (this.gunPack.atlas = this.squeeze.adopt(this.gunPack.atlas)));
    await this.bank.loadSignage();
    // The POST module is optional at run time: without it, or if it throws, the plain tone map stays.
    const found = import.meta.glob<PostModule>('./post/index.ts');
    try {
      const load = found['./post/index.ts'];
      if (load && !(globalThis as { __plainPost?: boolean }).__plainPost) {
        const post = (await load()).createPost(this.gl, this.quality);
        post.resize(this.w, this.h, this.gl.domElement.width, this.gl.domElement.height);
        this.post = post;
      }
    } catch (e) {
      console.warn('SLOWBURN render: post failed to start, using the plain tone map', e);
    }
  }

  /** Build every shader now, off the main thread where the browser can, so nothing hitches in a fight. */
  private async compile(): Promise<void> {
    const warm = new Scene();
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array(9), 3));
    for (const m of this.mats.list) {
      if (this.compiled.has(m)) continue;
      this.compiled.add(m);
      const x = this.mats.celled.has(m) ? new CellMesh(g, [], () => SEE_ALL) : new Mesh<BufferGeometry>(g);
      x.material = m;
      warm.add(x);
    }
    // Other modules' materials (glass, casings, sparks) hang in the two scenes by now: theirs as well, on their own objects.
    const jobs: Promise<unknown>[] = [this.gl.compileAsync(this.scene, this.camera), this.gl.compileAsync(this.fxScene, this.camera)];
    if (warm.children.length) jobs.push(this.gl.compileAsync(warm, this.camera));
    await Promise.all(jobs);
    this.cold = true;
  }
  /** Set after new materials or models: the next frame skips culling, so the driver builds every pipeline before play. */
  private cold = false;

  /* ---------------------------------------------------------------- levels */
  async loadLevel(l: LoadedLevel, onProgress?: (f: number) => void): Promise<void> {
    this.unloadLevel();
    const say = (f: number): void => onProgress?.(clamp(f, 0, 1));
    this.loaded = l;
    const d = l.data;
    this.neon.reset();
    this.view = new LevelView(l, { ...this.sets, loose: () => (this.looseSigns ??= this.mats.emitter(false)) }, this.reg, this.neon, this.f.detail);
    this.scene.add(this.view.root);
    this.scene.updateMatrixWorld(true);

    const took = (this.loadMs = { materials: 0, shaders: 0, reflections: 0, firstFrame: 0 });
    let t = performance.now();
    const lap = (k: keyof typeof took): void => {
      const now = performance.now();
      took[k] = Math.round(now - t);
      t = now;
    };
    const used = new Set(this.view.layers);
    this.props.layers(new Set(d.props.map((p) => p.type)), this.propPack?.defs ?? {}, used);
    this.guns.layers(used);
    say(0.05);
    await Promise.all([this.bank.materials([...used].sort((a, b) => a - b), (f) => say(0.05 + f * 0.45)), this.bodies.keep(modelsOf(d))]);

    lap('materials');
    this.bindLevel();
    await this.compile();
    lap('shaders');
    say(0.7);
    this.key.setLight(d.keyLight, d);
    this.look.exposure = d.exposure;
    this.updateFrame();
    this.key.render(this.scene, this.reg);
    this.env.capture(this.scene, this.reg, l, (f) => say(0.7 + f * 0.25));
    lap('reflections');
    // One frame for real: drivers finish their pipelines on first use.
    this.render();
    lap('firstFrame');
    say(1);
  }

  /** Point the shared uniforms at the loaded level's data (also after a lost context). */
  private bindLevel(): void {
    const l = this.loaded!;
    const d = l.data;
    const s = this.s;
    s.tLightmap.value = l.lightmap;
    s.tGroupmap.value = l.groupmap;
    s.uLmRange.value.set(d.lightmap.range, d.lightmap.groupRange, d.lightmap.size, 1 / d.lightmap.size);
    this.uploadProbes(l);
    const p = d.probes;
    s.uProbeMin.value.set(p.min[0] - p.step[0] / 2, p.min[1] - p.step[1] / 2, p.min[2] - p.step[2] / 2);
    s.uProbeSize.value.set(p.step[0] * p.dims[0], p.step[1] * p.dims[1], p.step[2] * p.dims[2]);
    s.uFog.value.set(d.fog.color[0], d.fog.color[1], d.fog.color[2], d.fog.density);
    s.uSkyLow.value.set(d.fog.color[0] * 2.4, d.fog.color[1] * 2.2, d.fog.color[2] * 2.2, 1);
    s.uSkyHigh.value.set(d.fog.color[0] * 0.5, d.fog.color[1] * 0.55, d.fog.color[2] * 0.7, 0);
    const rain = d.weather.rain;
    s.uWet.value.set(CFG.wet.scale, CFG.wet.puddles, rain > 0 ? CFG.wet.ripple * (0.4 + 0.6 * rain) : 0, rain * CFG.wet.rainFloor);
    this.bodies.setRain(Math.min(1, rain * 1.1));
    this.signLights = [];
    for (const n of d.neon) for (const light of d.lights) {
      const inside = [0, 1, 2].every((i) => Math.abs(light.pos[i]! - n.pos[i]!) <= n.half[i]! + 0.35);
      if (inside && !this.signLights.some((x) => x.light === light)) this.signLights.push({ id: n.id, light, full: light.intensity });
    }
  }

  /** Probe volume to four 3D textures, and a copy the CPU can ask where light comes from. */
  private uploadProbes(l: LoadedLevel): void {
    for (const t of this.probeTex) this.gfx.free(t);
    const [nx, ny, nz] = l.data.probes.dims;
    const n = nx * ny * nz * 4;
    const data = fillProbes(l);
    this.bodies.field = new LightField(l.data, data);
    this.probeTex = [0, 1, 2, 3].map((v) => this.gfx.tex3D(nx, ny, nz, 'rgba16f', data.subarray(v * n, (v + 1) * n)));
    const s = this.s;
    s.tProbeR.value = this.probeTex[0]!.handle;
    s.tProbeG.value = this.probeTex[1]!.handle;
    s.tProbeB.value = this.probeTex[2]!.handle;
    s.tProbeGroups.value = this.probeTex[3]!.handle;
  }

  unloadLevel(): void {
    this.props.clear();
    this.lights.clear();
    for (const x of this.signLights) x.light.intensity = x.full;
    this.signLights = [];
    this.view?.dispose();
    this.view = null;
    this.env.release();
    this.bodies.field = null;
    this.key.setLight(null, null);
    this.loaded = null;
    this.s.tLightmap.value = this.s.tGroupmap.value = null;
  }

  createCharacter(model: ModelId): Promise<CharacterView> {
    return this.bodies.create(model as BodyId);
  }
  createWeapon(id: Parameters<RenderApi['createWeapon']>[0]): WeaponView {
    return this.guns.create(id);
  }
  setProps(bodies: readonly PropBody[], defs: Record<string, PropDef>): void {
    this.props.set(bodies, defs);
  }
  setNeon(id: number, alive: boolean): void {
    this.neon.set(id, alive);
  }
  setGateOpen(id: string, t: number): void {
    this.view?.setGate(id, t);
  }

  /* ---------------------------------------------------------------- sizes */
  resize(cssWidth: number, cssHeight: number, dpr: number): void {
    this.css = [cssWidth, cssHeight, dpr];
    this.allocate();
  }
  /** Dynamic resolution: 1 = full, 0.5 = half each way. The canvas keeps its size, only the scene is drawn smaller. */
  setScale(s: number): void {
    const v = Math.round(clamp(s, 0.4, 1) * 20) / 20;
    if (v === this.scale) return;
    this.scale = v;
    this.allocate();
  }

  private allocate(): void {
    const [cw, ch, dpr] = this.css;
    const outW = Math.max(16, Math.round(cw * dpr));
    const outH = Math.max(16, Math.round(ch * dpr));
    const el = this.gl.domElement;
    if (el.width !== outW || el.height !== outH) this.gl.setSize(outW, outH, false);
    el.style.width = `${cw}px`;
    el.style.height = `${ch}px`;
    const w = Math.max(16, Math.round(outW * this.scale * this.f.renderScale));
    const h = Math.max(16, Math.round(outH * this.scale * this.f.renderScale));
    if (w === this.w && h === this.h && this.hdr) return;
    this.w = w;
    this.h = h;
    this.freeTargets();
    const g = this.gfx;
    const aa = Math.min(this.quality.msaa, this.gl.capabilities.maxSamples);
    this.color = g.tex2D(w, h, 'rgba16f');
    this.depth = g.tex2D(w, h, 'depth24', { filter: 'nearest' });
    this.hdr = g.target(w, h, { color: this.color });
    if (aa > 0) {
      this.packed = g.tex2D(w, h, 'rgba16f', { filter: 'nearest' });
      this.resolved = g.target(w, h, { color: this.packed, depth: this.depth });
      this.ms = g.target(w, h, { samples: aa, msColor: 'rgba16f', depthBuffer: 'depth24' });
      this.decode.uniforms.tSrc!.value = this.packed.handle;
    } else this.ms = g.target(w, h, { color: this.color, depth: this.depth });
    this.bent = g.tex2D(Math.max(1, w >> 1), Math.max(1, h >> 1), 'rgba16f');
    this.distort = g.target(this.bent.w, this.bent.h, { color: this.bent });
    this.mirror.resize(w, h);
    const s = this.s;
    s.tDepth.value = this.depth.handle;
    s.uResolution.value.x = w;
    s.uResolution.value.y = h;
    this.inputs.color = this.color.handle;
    this.inputs.depth = this.depth.handle;
    this.post?.resize(w, h, outW, outH);
    this.camera.aspect = outW / outH;
    this.camera.updateProjectionMatrix();
  }
  private freeTargets(): void {
    const g = this.gfx;
    for (const t of [this.ms, this.resolved, this.hdr, this.distort]) g.freeTarget(t);
    for (const t of [this.packed, this.color, this.depth, this.bent]) g.free(t);
    this.ms = this.resolved = this.hdr = this.distort = null;
    this.packed = this.color = this.depth = this.bent = null;
  }

  /* ---------------------------------------------------------------- frame */
  private updateFrame(): void {
    const s = this.s;
    const t = this.look.time;
    s.uTime.value = t.world % 3600;
    s.uRealTime.value = t.real % 3600;
    s.uBurn.value = t.burn;
    s.uTimeScale.value = t.scale;
    s.uBeat.value = this.look.beat;
    s.uDepthParams.value.x = this.camera.near;
    s.uDepthParams.value.y = this.camera.far;
    this.neon.update(t.worldDt);
    const level: LevelData | null = this.loaded?.data ?? null;
    if (level) {
      animateGroups(level, t.world, this.look.beat, this.neon.gain, s.uGroupColors.value, s.uGroupTint.value);
      const lit = this.neon.texture.image.data as Float32Array;
      for (const x of this.signLights) x.light.intensity = x.full * lit[x.id * 4]!;
      // Lightning groups light the clouds as well.
      s.uSkyHigh.value.w = 0;
      for (const g of level.groups) if (g.mode === 'strobe' && level.weather.rain > 0) s.uSkyHigh.value.w = s.uGroupTint.value[g.channel]!.x * 0.5;
    }
    this.lights.update(t.worldDt);
    this.camera.updateMatrixWorld();
    this.camera.getWorldDirection(_v);
    // Guns and props catch the lamps around the player.
    const field = this.bodies.field;
    if (field) {
      field.describe(_p.copy(this.camera.position).addScaledVector(_v, 3.2), this.lampData, 0);
      for (let k = 0; k < 6; k++) s.uLamps.value[k]!.fromArray(this.lampData, 12 + k * 4);
    }
    this.bodies.update(this.camera, this.cold);
    this.props.update(this.camera.position, t.realDt);
    s.uDlCount.value = this.lights.write(this.camera.position, _v, s.uDlPos.value, s.uDlColor.value);
    this.scene.updateMatrixWorld();
    this.guns.update(this.camera.position, _v);
    this.rows.upload();
  }

  private mark(name: string): void {
    const r = this.gl.info.render;
    const p = (this.passes[name] ??= { calls: 0, triangles: 0 });
    p.calls = r.calls - this.seenCalls;
    p.triangles = r.triangles - this.seenTris;
    this.seenCalls = r.calls;
    this.seenTris = r.triangles;
  }
  private seenCalls = 0;
  private seenTris = 0;

  render(): void {
    if (this.lost || !this.ms || !this.hdr || !this.color) return;
    const t0 = performance.now();
    const { gl, gfx, scene, camera, reg } = this;
    gl.autoClear = false;
    gl.info.reset();
    this.seenCalls = this.seenTris = 0;
    this.updateFrame();
    const level = this.loaded?.data ?? null;
    const cold = this.cold;
    if (cold) this.reg.cull(false);
    else this.reg.range(camera.position);

    if (level) {
      this.key.render(scene, reg);
      this.mark('shadow');
      this.ground.render(scene, reg, camera, camera.position.y - 1.6);
      this.mark('ground');
      this.bank.updateRipples(level.weather.rain);
      if (this.quality.reflections > 0) this.mirror.render(scene, reg, camera, level);
      this.mark('mirror');
    }

    reg.use('main');
    const fog = this.s.uFog.value;
    gfx.begin(this.ms, [fog.x, fog.y, fog.z, 1], true);
    gl.render(scene, camera);
    this.mark('main');
    if (this.resolved) {
      gfx.blit(this.ms, this.resolved, true, true, true);
      gfx.run(this.decode, this.hdr);
    }

    const i = this.inputs;
    i.level = level;
    const k = this.key;
    if (k.light && k.map) {
      this.keyInput.light = k.light;
      this.keyInput.map = k.map.handle as Texture;
      this.keyInput.matrix = k.matrix;
      i.key = this.keyInput;
    } else i.key = null;
    i.distort = null;
    this.post.volumetrics(i, this.hdr.rt);
    this.mark('air');

    if (this.fxScene.children.length) {
      gl.autoClear = false;
      gl.setRenderTarget(this.hdr.rt);
      gl.render(this.fxScene, camera);
      if (this.distort && this.bent && this.hasDistortion()) {
        gfx.begin(this.distort, [0, 0, 0, 0], false);
        const mask = camera.layers.mask;
        camera.layers.set(2);
        gl.render(this.fxScene, camera);
        camera.layers.mask = mask;
        i.distort = this.bent.handle;
      }
    }
    this.mark('fx');
    this.post.finish(i);
    this.mark('post');
    if (cold) {
      this.reg.cull(true);
      this.cold = false;
    }
    this.stats.calls = gl.info.render.calls;
    this.stats.triangles = gl.info.render.triangles;
    this.stats.ms = performance.now() - t0;
  }

  private hasDistortion(): boolean {
    this.found = false;
    this.fxScene.traverseVisible(this.spot);
    return this.found;
  }
  private found = false;
  private readonly spot = (o: { layers: { mask: number } }): void => {
    if (o.layers.mask & 4) this.found = true;
  };

  /* ---------------------------------------------------------------- recovery and diagnostics */
  /**
   * Phones take the graphics context away from a page in the background and usually hand it back. When one does not, the
   * picture would stay black for good: after this many seconds in front of the player's eyes, start the page afresh.
   */
  onStuck: () => void = () => location.reload();
  private watching = false;
  private watch(): void {
    if (this.watching || typeof document === 'undefined') return;
    this.watching = true;
    let waited = 0;
    const id = setInterval(() => {
      if (!this.gl.getContext().isContextLost()) waited = 0;
      else if (!document.hidden) waited += 0.5;
      if (this.lost && waited < CFG.patience) return;
      clearInterval(id);
      this.watching = false;
      if (this.lost) this.onStuck();
    }, 500);
  }

  /** The GPU forgot everything: make our own textures and targets again; three.js looks after the rest. */
  private async restore(): Promise<void> {
    this.gfx.forget();
    this.squeeze.forget();
    this.key.forget();
    this.ground.forget();
    this.mirror.forget();
    this.env.forget();
    this.probeTex = [];
    this.ms = this.resolved = this.hdr = this.distort = null;
    this.packed = this.color = this.depth = this.bent = null;
    await this.bank.restore();
    await this.bodies.restore();
    for (const a of [this.propPack?.atlas, this.gunPack?.atlas]) if (a?.from) await this.squeeze.renew(a);
    for (const a of [this.propPack?.atlas, this.gunPack?.atlas]) for (const t of a && !a.from ? [a.base, a.nr, a.mask] : []) await (t.userData.reload as (() => Promise<void>) | undefined)?.();
    this.key.init();
    this.ground.init();
    this.allocate();
    this.compiled = new WeakSet();
    await this.compile();
    this.lost = false;
    const l = this.loaded;
    if (!l) return;
    for (const t of [l.lightmap, l.groupmap]) await (t.userData.reload as (() => Promise<void>) | undefined)?.();
    this.bindLevel();
    this.key.setLight(l.data.keyLight, l.data);
    this.updateFrame();
    this.key.render(this.scene, this.reg);
    this.env.capture(this.scene, this.reg, l);
    this.cold = true;
  }

  /** GPU memory this module holds, in MB, and the most textures any of its shaders reads. */
  report(): { ownMB: number; artMB: number; loadMs: Record<string, number>; samplers: Record<string, number>; maxSamplers: number; level: Record<string, number> | null; levelTriangles: number; textures: number; realLayers: number } {
    const g = this.gfx.gl;
    const samplers: Record<string, number> = {};
    let most = 0;
    for (const p of this.gl.info.programs ?? []) {
      const prog = p.program as WebGLProgram;
      let n = 0;
      const count = g.getProgramParameter(prog, g.ACTIVE_UNIFORMS) as number;
      for (let i = 0; i < count; i++) {
        const u = g.getActiveUniform(prog, i)!;
        const kinds: number[] = [g.SAMPLER_2D, g.SAMPLER_3D, g.SAMPLER_CUBE, g.SAMPLER_2D_ARRAY, g.SAMPLER_2D_SHADOW];
        if (kinds.includes(u.type)) n += u.size;
      }
      samplers[p.name] = Math.max(samplers[p.name] ?? 0, n);
      most = Math.max(most, n);
    }
    // Pictures three.js uploaded for us: guns, props, bodies, signage, lightmaps.
    const pics = new Set<Texture | null | undefined>([this.s.tSign.value, this.s.tLightmap.value, this.s.tGroupmap.value, ...this.bodies.textures()]);
    for (const a of [this.propPack?.atlas, this.gunPack?.atlas]) if (a && !a.from) for (const x of [a.base, a.nr, a.mask]) pics.add(x);
    let art = 0;
    for (const x of pics) {
      const i = x?.image as { width?: number; height?: number } | undefined;
      const w = (x?.userData.width as number | undefined) ?? i?.width ?? 0;
      const h = (x?.userData.height as number | undefined) ?? i?.height ?? 0;
      art += w * h * 4 * (x?.generateMipmaps ? 4 / 3 : 1);
    }
    return { ownMB: this.gfx.bytes / 1048576, artMB: art / 1048576, loadMs: { ...this.loadMs }, samplers, maxSamplers: most, level: this.view?.counts ?? null, levelTriangles: this.view?.triangles ?? 0, textures: this.gl.info.memory.textures, realLayers: this.bank.real };
  }
  /** Live tuning in the lab: the shared uniforms by name. */
  get tune(): ReturnType<typeof asUniforms> {
    return asUniforms(this.s);
  }
}

export function createRenderer(canvas: HTMLCanvasElement, q: Quality): SlowburnRenderer {
  return new SlowburnRenderer(canvas, q);
}
