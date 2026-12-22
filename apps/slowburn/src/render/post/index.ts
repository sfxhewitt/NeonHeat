/**
 * POST: everything between the lit HDR scene and the canvas. Numbers: content/post.json. Test page: labs/post.html.
 *
 * What it expects from the renderer
 *  - `color`: RGBA16F, linear filtering, clamped. `depth`: ordinary 0..1 perspective depth, no compare mode.
 *  - `volumetrics(i, target)`: `target` holds the resolved scene and must NOT have that depth texture attached (we read it).
 *  - `finish(i)` draws to the canvas with the renderer's own viewport. Call both once a frame, in that order.
 *  - `key.map` may be a plain depth texture or one with a compare function; both work.
 *  - Lights are read live from `level.lights`: set `intensity` to 0 when a sign is shot out and its halo goes with it.
 *  - `look.exposure` is the only exposure used here (start it from level.exposure).
 *  - Optional: alpha of `color` = 0 on foes (body and weapon), 1 everywhere else. Slowburn then keeps its haze off them, inks
 *    them in and lets their lights burn: 2 to 6 times the contrast. Always 1 is fine too.
 *  - Optional `look.hero` (Vector3, the Runner's chest): where the Slowburn ring starts. Without it a fixed spot in front of
 *    the follow camera is used (`anchor`).
 *
 * Passes at tier max: haze 3 (two at 1/3 size), bloom 6 down + 4 up, streak 2, picture 1, final 1; depth of field adds 3.
 */
import {
  Data3DTexture, DataTexture, DataUtils, Frustum, HalfFloatType, LinearFilter, Matrix3, Matrix4, RGBAFormat, Vector2, Vector3, Vector4,
  type DepthTexture, type RawShaderMaterial, type Texture, type WebGLRenderer, type WebGLRenderTarget,
} from 'three';
import type { FrameLook, LevelId, PostApi, PostInputs, Quality, TimeState } from '../../core/contracts';
import { clamp01, lerp, smooth } from '../../core/math';
import { BurnTimeline } from './burn';
import { gradeFor, postConfig, type PostConfig } from './config';
import { bakeFilm, createFilm, type Gamut } from './grade';
import { DOWN, STREAK_BLUR, STREAK_PICK, UP } from './glsl/bloom';
import { DOF_FILL, DOF_GATHER, DOF_PREP } from './glsl/dof';
import { FINAL } from './glsl/final';
import { MAX_SHOCKS, UBER } from './glsl/uber';
import { BLUR, COMPOSE, SCATTER } from './glsl/volumetric';
import { LightPicker, updateFrustum } from './lights';
import { noiseTexture, smokeTexture } from './noise';
import { hdrTarget, ldrTarget, material, Screen, type Uniforms } from './pass';

const LUT_N = 32;
const _v = new Vector3();
const _m = new Matrix4();

const u = <T>(value: T): { value: T } => ({ value });

export class Post implements PostApi {
  readonly timeline: BurnTimeline;
  private readonly screen: Screen;
  private readonly c: PostConfig = postConfig;
  private readonly picker: LightPicker;
  private readonly frustum = new Frustum();
  private readonly low: boolean;

  private readonly noise = noiseTexture();
  private readonly smoke: Data3DTexture | null;
  private readonly black: DataTexture;
  private readonly film = lut();
  private readonly slow = lut();
  private bakedFor: LevelId | null | undefined = undefined;
  private gamut: Gamut = 'srgb';

  /* targets */
  private readonly volA = hdrTarget('volA');
  private readonly volB = hdrTarget('volB');
  private readonly mips: WebGLRenderTarget[] = [];
  private readonly streakA = hdrTarget('streakA');
  private readonly streakB = hdrTarget('streakB');
  private readonly dofA = hdrTarget('dofA');
  private readonly dofB = hdrTarget('dofB');
  private readonly ldr = ldrTarget('ldr');
  private w = 1;
  private h = 1;
  private outH = 1;

  /* camera state shared by every pass */
  private readonly cam = { uProj: u(new Vector4()), uCamRot: u(new Matrix3()), uLin: u(new Vector2()), uCam: u(new Vector3()) };
  private readonly fog = u(new Vector4());
  private readonly fogCol = u(new Vector3());
  private readonly prevVP = new Matrix4();
  private readonly prevPos = new Vector3();
  private readonly prevDir = new Vector3();
  private hasPrev = false;
  private lastLevel: PostInputs['level'] = null;
  private lastReal = 0;

  /* materials */
  private readonly scatter = new Map<number, RawShaderMaterial>();
  private readonly uScatter: Uniforms;
  private readonly blur: RawShaderMaterial;
  private readonly compose: RawShaderMaterial;
  private readonly down0: RawShaderMaterial;
  private readonly down: RawShaderMaterial;
  private readonly up: RawShaderMaterial;
  private readonly pick: RawShaderMaterial;
  private readonly draw: RawShaderMaterial;
  private readonly dofPrep: RawShaderMaterial;
  private readonly dofGather: RawShaderMaterial;
  private readonly dofFill: RawShaderMaterial;
  private readonly uber: RawShaderMaterial;
  private readonly final: RawShaderMaterial;
  private readonly coc = u(new Vector4());
  /** Slowburn in the scene, shared by the picture and the depth-of-field prefilter. */
  private readonly air = { uSlow: u(new Vector4()), uFront: u(new Vector4()), uOrigin: u(new Vector3()), uHeld: u(new Vector4()), uAir: u(new Vector3()), uHero: u(0), uInk: u(new Vector2()), uEyeY: u(0) };
  private readonly keyDir = new Vector3();
  private warm = false;

  constructor(private readonly gl: WebGLRenderer, private readonly q: Quality) {
    const c = this.c;
    this.low = q.tier === 'low';
    this.screen = new Screen(gl);
    this.timeline = new BurnTimeline(c.burn);
    this.picker = new LightPicker(c.volumetrics);
    this.black = new DataTexture(new Uint8Array(4), 1, 1);
    this.black.needsUpdate = true;
    this.smoke = q.volumetrics > 1 ? smokeTexture() : null;
    for (let i = 0; i < Math.max(2, Math.min(7, q.bloomMips)); i++) this.mips.push(hdrTarget(`bloom${i}`));

    const cam = this.cam;
    const p = this.picker;
    this.uScatter = {
      ...cam, uFog: this.fog, tDepth: u(null), uFull: u(new Vector2()), uBlock: u(4), uSoft: u(c.volumetrics.soft),
      uCount: u(0), uLPos: u(p.pos), uLDir: u(p.dir), uLCol: u(p.col),
      tKey: u(null), tSmoke: u(this.smoke), uKeyMat: u(new Matrix4()), uKeyPos: u(new Vector4()), uKeyDir: u(new Vector4()), uKeyCol: u(new Vector3()), uBoxMin: u(new Vector3(-60, -5, -60)), uBoxMax: u(new Vector3(60, 30, 60)),
      uSmoke: u(new Vector4()), uPuff: u(new Vector4(c.volumetrics.smoke, c.volumetrics.forward, c.volumetrics.cut, c.volumetrics.saturate)),
    };
    this.blur = material('hazeBlur', BLUR, { ...cam, tVol: u(this.volA.texture) });
    this.compose = material('hazeCompose', COMPOSE, { ...cam, uFog: this.fog, tDepth: u(null), tVol: u(this.volB.texture), uFogCol: this.fogCol, uMaxFog: u(c.volumetrics.maxFog) }, true);

    const src = (): Uniforms => ({ ...cam, tSrc: u(null), uTexel: u(new Vector2()) });
    this.down0 = material('bloomDown0', DOWN(true), { ...src(), uKaris: u(c.bloom.karis) });
    this.down = material('bloomDown', DOWN(false), { ...src(), uKaris: u(0) });
    this.up = material('bloomUp', UP, { ...src(), uGain: u(new Vector3()), uKeep: u(0) }, true);
    this.pick = material('streakPick', STREAK_PICK, { ...src(), uPick: u(new Vector3(c.streak.start, c.streak.full, c.streak.compact)) });
    this.draw = material('streakBlur', STREAK_BLUR, { ...src(), uFall: u(c.streak.falloff) });
    this.dofPrep = material('dofPrep', DOF_PREP, { ...cam, ...this.air, tColor: u(null), tDepth: u(null), uCoc: this.coc });
    this.dofGather = material('dofGather', DOF_GATHER, { ...src(), uDisc: u(new Vector2()), uEdge: u(0.1), uRimGlow: u(c.dof.rim) });
    this.dofFill = material('dofFill', DOF_FILL, src());

    const shock = (): Vector4[] => Array.from({ length: MAX_SHOCKS }, () => new Vector4());
    this.uber = material('picture', UBER({
      taps: this.low ? 3 : q.tier === 'mid' ? 5 : q.tier === 'high' ? 8 : 10,
      motion: q.motionBlur, dof: q.dof, streak: !this.low && q.tier !== 'mid', direct: this.low,
    }), {
      ...cam, ...this.air, uFog: this.fog, uFogCol: this.fogCol, uMaxFog: u(c.volumetrics.maxFog), uCoc: this.coc, tColor: u(null), tDepth: u(null), tDistort: u(this.black), tBloom: u(this.mips[1]!.texture), tTight: u(this.mips[0]!.texture),
      tStreak: u(this.black), tDof: u(this.black), tNoise: u(this.noise), tFilm: u(this.film), tSlow: u(this.slow),
      uRes: u(new Vector4()), uLut: u(new Vector2((LUT_N - 1) / LUT_N, 0.5 / LUT_N)), uFocal: u(1), uDistort: u(c.distort), uPrev: u(new Matrix4()),
      uMotion: u(new Vector4()), uBloom: u(new Vector4()), uStreakTint: u(new Vector3(...c.streak.tint)), uVig: u(new Vector4()),
      uShocks: u(0), uShock: u(shock()), uShockK: u(shock()), uShockLook: u(new Vector4()), uMost: u(c.shock.most),
      uOriginUv: u(new Vector2(0.5, 0.5)), uFrontLook: u(new Vector4()), uRing: u(new Vector4()), uBlast: u(new Vector4()),
      uCrestCol: u(new Vector3(...c.burn.crestColour)), uWakeCol: u(new Vector3(...c.burn.wakeColour)), uRim: u(new Vector4()),
      uHurt: u(new Vector4()), uHurtCol: u(new Vector3(...c.damage.colour)),
      uFlash: u(new Vector2()), uDead: u(new Vector4()), uFrame: u(new Vector4()),
    });
    this.final = material('final', FINAL, { ...cam, tSrc: u(this.ldr.texture), tNoise: u(this.noise), uRes: u(new Vector4()), uGrain: u(new Vector4()), uGrainAt: u(new Vector2()), uBars: u(new Vector2()) });
  }

  resize(w: number, h: number, outW: number, outH: number): void {
    this.w = Math.max(1, Math.round(w));
    this.h = Math.max(1, Math.round(h));
    this.outH = Math.max(1, outH);
    void outW;
    const part = (d: number): [number, number] => [Math.max(1, Math.ceil(this.w / d)), Math.max(1, Math.ceil(this.h / d))];
    if (this.q.volumetrics > 0) {
      const d = this.c.volumetrics.divisor[this.q.tier];
      this.volA.setSize(...part(d));
      this.volB.setSize(...part(d));
    }
    this.mips.forEach((m, i) => m.setSize(...part(2 << i)));
    if (!this.low) {
      const s: [number, number] = [part(32)[0], part(4)[1]];
      this.streakA.setSize(...s);
      this.streakB.setSize(...s);
      this.ldr.setSize(this.w, this.h);
    }
    if (this.q.dof) {
      this.dofA.setSize(...part(2));
      this.dofB.setSize(...part(2));
    }
    this.uber.uniforms.uRes!.value.set(this.w, this.h, 1 / this.w, 1 / this.h);
    this.final.uniforms.uRes!.value.set(this.w, this.h, 1 / this.w, 1 / this.h);
    this.hasPrev = false;
  }

  /** Re-bakes the film after post.json values were changed at run time (lab sliders). */
  regrade(): void {
    this.bakedFor = undefined;
  }

  volumetrics(i: PostInputs, target: WebGLRenderTarget): void {
    if (this.q.volumetrics === 0 || this.low) return; // tier low does its fog inside the picture pass
    const { c, gl } = this;
    const v = c.volumetrics;
    const keep = gl.autoClear;
    this.setCamera(i);
    this.setFog(i);
    const L = i.level;
    updateFrustum(this.frustum, i.camera);
    if (L) this.picker.pick(L.lights, i.groups, i.camera, this.frustum, v.lights[this.q.tier], i.look.time.realDt);
    else this.picker.count = 0;

    const s = this.uScatter;
    s.tDepth!.value = i.depth;
    s.uFull!.value.set(this.w, this.h);
    s.uBlock!.value = v.divisor[this.q.tier];
    s.uCount!.value = this.picker.count;
    const k = i.key;
    const beams = this.q.volumetrics > 1 && k !== null && k.light.volumetric > 0 && k.light.intensity > 0;
    let compare = false;
    if (beams) {
      const l = k.light;
      compare = !!(k.map as DepthTexture).compareFunction;
      s.tKey!.value = k.map;
      (s.uKeyMat!.value as Matrix4).fromArray(k.matrix);
      this.keyDir.set(l.target[0] - l.pos[0], l.target[1] - l.pos[1], l.target[2] - l.pos[2]).normalize();
      s.uKeyPos!.value.set(l.pos[0], l.pos[1], l.pos[2], l.type === 'spot' ? l.range : 0);
      s.uKeyDir!.value.set(this.keyDir.x, this.keyDir.y, this.keyDir.z, Math.cos(l.angle));
      const g = l.intensity * l.volumetric * v.key * (l.type === 'spot' ? 1 : v.sun);
      s.uKeyCol!.value.set(l.color[0] * g, l.color[1] * g, l.color[2] * g);
      if (L) {
        const { min, max } = L.bounds;
        s.uBoxMin!.value.set(min[0] - 0.5, min[1] - 0.5, min[2] - 0.5);
        s.uBoxMax!.value.set(max[0] + 0.5, max[1] + 0.5, max[2] + 0.5);
      }
      const t = i.look.time.world;
      s.uSmoke!.value.set((t * v.smokeDrift[0] * v.smokeScale) % 1, (t * v.smokeDrift[1] * v.smokeScale) % 1, (t * v.smokeDrift[2] * v.smokeScale) % 1, v.smokeScale);
    }
    const id = (beams ? 1 : 0) | (compare ? 2 : 0);
    let mat = this.scatter.get(id);
    if (!mat) this.scatter.set(id, (mat = material(`haze${id}`, SCATTER({ shafts: beams, compare, steps: v.steps[this.q.tier] }), s)));
    this.screen.draw(mat, this.volA);
    this.screen.draw(this.blur, this.volB);
    const o = this.compose.uniforms;
    o.tDepth!.value = i.depth;
    this.screen.draw(this.compose, target, true);
    gl.autoClear = keep;
  }

  finish(i: PostInputs): void {
    const { c, gl, screen } = this;
    const look = i.look;
    const keep = gl.autoClear;
    const t = look.time;
    this.setCamera(i);
    this.setFog(i);
    this.bake(i.level?.id ?? null);
    this.advance(t);
    const held = this.timeline.held;

    this.bloom(i, held);
    const dof = this.q.dof && look.dof > 0.001;
    this.coc.value.set(Math.max(0.2, look.focus), c.dof.slope, c.dof.near, dof ? look.dof : 0);
    this.setPicture(i);
    if (dof || (!this.warm && this.q.dof)) this.depthOfField(i);
    if (this.low) screen.draw(this.uber, null);
    else {
      screen.draw(this.uber, this.ldr);
      this.setFinal(look, held);
      screen.draw(this.final, null);
    }
    this.warm = true;
    gl.autoClear = keep;
    this.remember(i);
  }

  /** Moves the Slowburn timeline to `t`. finish() does this; only pages that skip frames on purpose call it themselves. */
  advance(t: TimeState): void {
    // From the clock itself, not from a frame's delta: skipped renders and hitches must not stretch the effect.
    this.timeline.update(t.burn, t.scale, Math.min(5, Math.max(0, t.real - this.lastReal)));
    this.lastReal = t.real;
  }

  dispose(): void {
    for (const t of [this.volA, this.volB, this.streakA, this.streakB, this.dofA, this.dofB, this.ldr, ...this.mips]) t.dispose();
    for (const t of [this.noise, this.smoke, this.black, this.film, this.slow]) t?.dispose();
    for (const m of [this.blur, this.compose, this.down0, this.down, this.up, this.pick, this.draw, this.dofPrep, this.dofGather, this.dofFill, this.uber, this.final, ...this.scatter.values()]) m.dispose();
    this.screen.dispose();
  }

  /** Full-screen passes drawn since the last call (lab read-out). */
  countPasses(): number {
    const n = this.screen.passes;
    this.screen.passes = 0;
    return n;
  }

  /* ------------------------------------------------------------------ internals */

  /** A new level starts clean: no smear across the cut, no Slowburn ring because the clock was reset, no fading lamps. */
  private enter(i: PostInputs): void {
    if (i.level === this.lastLevel) return;
    this.lastLevel = i.level;
    this.picker.reset();
    this.timeline.reset();
    this.hasPrev = false;
  }

  private setCamera(i: PostInputs): void {
    this.enter(i);
    const P = i.camera.projectionMatrix.elements;
    const { uProj, uCamRot, uLin, uCam } = this.cam;
    uProj.value.set(1 / P[0]!, 1 / P[5]!, P[8]!, P[9]!);
    uCamRot.value.setFromMatrix4(i.camera.matrixWorld);
    uLin.value.set(P[14]!, P[10]!);
    uCam.value.setFromMatrixPosition(i.camera.matrixWorld);
  }

  private setFog(i: PostInputs): void {
    const f = i.level?.fog;
    this.fogCol.value.set(f?.color[0] ?? 0, f?.color[1] ?? 0, f?.color[2] ?? 0);
    if (!f) this.fog.value.set(0, 0.1, 0, 1);
    else this.fog.value.set(f.density, f.heightFalloff, f.heightBase, 1 + this.c.volumetrics.burnAir * this.timeline.held);
  }

  private bake(id: LevelId | null): void {
    const ctx = this.gl.getContext() as WebGL2RenderingContext & { drawingBufferColorSpace?: string };
    let gamut: Gamut = 'srgb';
    if (this.c.wideGamut && 'drawingBufferColorSpace' in ctx && wideScreen()) {
      if (ctx.drawingBufferColorSpace !== 'display-p3') ctx.drawingBufferColorSpace = 'display-p3';
      gamut = 'p3';
    }
    if (this.bakedFor === id && this.gamut === gamut) return;
    this.bakedFor = id;
    this.gamut = gamut;
    const g = gradeFor(id, this.c);
    bakeFilm(createFilm(g, false, gamut), LUT_N, this.film.image.data as Uint16Array, DataUtils.toHalfFloat);
    bakeFilm(createFilm(g, true, gamut), LUT_N, this.slow.image.data as Uint16Array, DataUtils.toHalfFloat);
    this.film.needsUpdate = this.slow.needsUpdate = true;
  }

  private bloom(i: PostInputs, held: number): void {
    const { c, screen, mips } = this;
    const n = mips.length;
    let from: Texture = i.color;
    let w = this.w;
    let h = this.h;
    for (let k = 0; k < n; k++) {
      const m = k === 0 ? this.down0 : this.down;
      m.uniforms.tSrc!.value = from;
      m.uniforms.uTexel!.value.set(1 / w, 1 / h);
      screen.draw(m, mips[k]!);
      from = mips[k]!.texture;
      w = mips[k]!.width;
      h = mips[k]!.height;
    }
    if (!this.low && this.q.tier !== 'mid') {
      // Before the pyramid is folded up again, while level 1 still holds plain quarter-size light.
      const p = this.pick.uniforms;
      p.tSrc!.value = mips[1]!.texture;
      p.uTexel!.value.set(1 / mips[1]!.width, 1 / mips[1]!.height);
      screen.draw(this.pick, this.streakA);
      const d = this.draw.uniforms;
      d.tSrc!.value = this.streakA.texture;
      d.uTexel!.value.set(1 / this.streakA.width, 1 / this.streakA.height);
      d.uFall!.value = c.streak.falloff * (1 - 0.35 * clamp01(held));
      screen.draw(this.draw, this.streakB);
      this.uber.uniforms.tStreak!.value = this.streakB.texture;
    }
    const weight = (k: number): number => c.bloom.weights[Math.min(k, c.bloom.weights.length - 1)]!;
    let total = 0;
    for (let k = 1; k < n; k++) total += weight(k);
    const tint = c.bloom.tint;
    const up = this.up.uniforms;
    for (let k = n - 2; k >= 1; k--) {
      const s = k === n - 2 ? weight(n - 1) / total : 1;
      up.tSrc!.value = mips[k + 1]!.texture;
      up.uTexel!.value.set(1 / mips[k + 1]!.width, 1 / mips[k + 1]!.height);
      up.uGain!.value.set(s * tint[0], s * tint[1], s * tint[2]);
      up.uKeep!.value = weight(k) / total;
      screen.draw(this.up, mips[k]!, true);
    }
  }

  private depthOfField(i: PostInputs): void {
    const { c, screen } = this;
    const p = this.dofPrep.uniforms;
    p.tColor!.value = i.color;
    p.tDepth!.value = i.depth;
    screen.draw(this.dofPrep, this.dofA);
    const g = this.dofGather.uniforms;
    g.tSrc!.value = this.dofA.texture;
    g.uDisc!.value.set((c.dof.radius * c.dof.squeeze * this.h) / this.w, c.dof.radius);
    g.uEdge!.value = Math.min(0.5, 1.6 / (this.dofA.height * c.dof.radius));
    screen.draw(this.dofGather, this.dofB);
    const f = this.dofFill.uniforms;
    f.tSrc!.value = this.dofB.texture;
    f.uTexel!.value.set(1 / this.dofB.width, 1 / this.dofB.height);
    screen.draw(this.dofFill, this.dofA);
    this.uber.uniforms.tDof!.value = this.dofA.texture;
  }

  private setPicture(i: PostInputs): void {
    const { c } = this;
    const look = i.look;
    const x = this.uber.uniforms;
    const tl = this.timeline;
    const b = c.burn;
    const held = tl.held;
    const cam = i.camera;
    const eye = this.cam.uCam.value;
    const P5 = cam.projectionMatrix.elements[5]!;
    x.tColor!.value = i.color;
    x.tDepth!.value = i.depth;
    x.tDistort!.value = i.distort ?? this.black;
    x.uFocal!.value = P5;

    // Camera motion since the last frame; none across a cut.
    let shutter = 0;
    cam.getWorldDirection(_v);
    if (this.hasPrev && this.q.motionBlur && look.time.realDt > 0) {
      const cut = this.prevPos.distanceTo(eye) > c.motion.cut || _v.dot(this.prevDir) < 0.8;
      if (!cut) shutter = c.motion.shutter * Math.min(1, 1 / 60 / look.time.realDt) * lerp(1, c.motion.burn, clamp01(held));
    }
    (x.uPrev!.value as Matrix4).copy(this.prevVP).multiply(_m.makeTranslation(eye.x, eye.y, eye.z));
    x.uMotion!.value.set(shutter, c.motion.maxPixels, c.motion.near[0], c.motion.near[1]);

    const beat = i.level?.id === 'choir' ? 1 + c.bloom.beat * look.beat : 1;
    x.uBloom!.value.set(
      Math.min(0.6, c.bloom.strength * beat * (1 + c.bloom.burn * held + 0.4 * tl.kick + 1.2 * look.flash)),
      c.bloom.weights[0]! / c.bloom.weights.reduce((a, v) => a + v, 0),
      c.streak.strength * (1 + c.streak.burn * held + 0.5 * tl.kick), 0);
    x.uVig!.value.set(c.vignette.amount + b.vignette * held, c.vignette.start, c.vignette.end, look.exposure);

    // Where the ring starts, eye-relative and on screen.
    const hero = (look as FrameLook & { hero?: Vector3 | null }).hero;
    const o = this.air.uOrigin.value;
    if (hero) o.copy(hero).sub(eye);
    else o.set(c.anchor[0], c.anchor[1], c.anchor[2]).applyMatrix3(this.cam.uCamRot.value);
    this.toScreen(o, cam, x.uOriginUv!.value as Vector2);

    let n = 0;
    for (const s of look.shocks) {
      if (n >= MAX_SHOCKS) break;
      if (s.age >= 1 || s.age < 0 || s.strength <= 0) continue;
      const at = x.uShock!.value[n] as Vector4;
      const kk = x.uShockK!.value[n] as Vector4;
      _v.copy(s.pos).sub(eye);
      const r = s.radius * (1 - (1 - s.age) ** 2.2);
      at.set(_v.x, _v.y, _v.z, r);
      if (!this.toScreen(_v, cam, _uv)) continue;
      const fade = (1 - s.age) ** 1.3 * smooth(s.age / 0.06);
      kk.set(_uv.x, _uv.y, s.strength * fade, 0);
      n++;
    }
    x.uShocks!.value = n;
    x.uShockLook!.value.set(c.shock.bend, c.shock.split, c.shock.glint, c.shock.width);

    this.air.uFront.value.set(tl.radius, tl.front, b.width, b.edge);
    x.uFrontLook!.value.set(b.bend, b.line, b.glow, b.wake);
    const lens = tl.out ? b.ringOutLook : b.ringInLook;
    x.uRing!.value.set(tl.ring, lens[0] * tl.ringPower, lens[1] * tl.ringPower, lens[2]);
    x.uBlast!.value.set(b.rimKick[0] * tl.rim, b.rimKick[1] * tl.rim, b.middle, b.punch * tl.punch);
    this.air.uSlow.value.set(tl.mask, b.pinch * tl.pinch, 0, b.kick * tl.kick);
    x.uRim!.value.set(b.rimStart, b.rimBlur * 4, b.rimSplit * tl.breath, clamp01(held));
    this.air.uHeld.value.set(b.depthDim, b.depthRange[0], b.depthRange[1], b.clear);
    this.air.uInk.value.set(b.ink, b.foeLight);
    this.air.uAir.value.set(b.air[0], b.air[1], b.air[2]);
    this.air.uHero.value = b.hero;
    this.air.uEyeY.value = eye.y;

    const beatT = look.time.real * c.damage.healthRate * lerp(1, 0.55, clamp01(held));
    const p = beatT - Math.floor(beatT);
    const thump = Math.exp(-((p - 0.12) ** 2) / 0.004) + 0.6 * Math.exp(-((p - 0.34) ** 2) / 0.006);
    x.uHurt!.value.set(look.damage * c.damage.edge, look.damage * c.damage.split * 4, look.lowHealth * c.damage.health, 0.7 + 0.45 * thump);
    x.uFlash!.value.set(2 ** (look.flash * c.flash.stops), look.flash * look.flash * c.flash.white);
    x.uDead!.value.set(c.dead.tint[0], c.dead.tint[1], c.dead.tint[2], look.dead * c.dead.desaturate);
    x.uFrame!.value.set(1 - look.dead * c.dead.darken, c.letterbox * smooth(look.letterbox), look.fade, 0);
  }

  private setFinal(look: FrameLook, held: number): void {
    const { c } = this;
    const x = this.final.uniforms;
    const px = Math.max(1, this.outH / c.grain.size);
    x.uGrain!.value.set(c.grain.amount * (1 + (c.burn.grain - 1) * held), 1 / (px * 128), c.grain.shadow, c.sharpen);
    const f = Math.floor(look.time.real * c.grain.rate);
    x.uGrainAt!.value.set((f * 0.754877666) % 1, (f * 0.569840291) % 1);
    x.uBars!.value.set(c.letterbox * smooth(look.letterbox), 1 - look.fade);
  }

  /** Eye-relative point to screen uv; false when it is behind the camera. */
  private toScreen(p: Vector3, cam: PostInputs['camera'], out: Vector2): boolean {
    const e = cam.matrixWorld.elements;
    const P = cam.projectionMatrix.elements;
    const x = p.x * e[0]! + p.y * e[1]! + p.z * e[2]!;
    const y = p.x * e[4]! + p.y * e[5]! + p.z * e[6]!;
    const z = p.x * e[8]! + p.y * e[9]! + p.z * e[10]!;
    if (z > -0.05) {
      out.set(0.5, 0.5);
      return false;
    }
    out.set(((P[0]! * x + P[8]! * z) / -z) * 0.5 + 0.5, ((P[5]! * y + P[9]! * z) / -z) * 0.5 + 0.5);
    return true;
  }

  private remember(i: PostInputs): void {
    _m.copy(i.camera.matrixWorld).invert();
    this.prevVP.multiplyMatrices(i.camera.projectionMatrix, _m);
    this.prevPos.copy(this.cam.uCam.value);
    i.camera.getWorldDirection(this.prevDir);
    this.hasPrev = true;
  }
}

const _uv = new Vector2();

function lut(): Data3DTexture {
  const t = new Data3DTexture(new Uint16Array(LUT_N ** 3 * 4), LUT_N, LUT_N, LUT_N);
  t.format = RGBAFormat;
  t.type = HalfFloatType;
  t.minFilter = t.magFilter = LinearFilter;
  t.needsUpdate = true;
  return t;
}

function wideScreen(): boolean {
  return typeof matchMedia === 'function' && matchMedia('(color-gamut: p3)').matches;
}

export function createPost(gl: WebGLRenderer, q: Quality): PostApi {
  return new Post(gl, q);
}
