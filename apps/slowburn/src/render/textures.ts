/** Textures the renderer makes or streams itself: the material arrays, the noise tile, the signage atlas, rain rings. */
import type { Texture } from 'three';
import { assetBase, loadBitmap, loadJson, loadTextureAny } from '../assets/load';
import { CFG, LAYER_COUNT, type Features, type LayerDef } from './config';
import type { Gfx, GpuTexture, Pass, Target } from './gfx';
import * as P from './glsl/passes';
import type { Shared } from './shared';
import type { Squeezer } from './squeeze';

interface MaterialFile {
  layers: (LayerDef & { albedo: string; nrm: string; metres: number })[];
}
interface SignEntry {
  u0: number;
  v0: number;
  u1: number;
  v1: number;
  kind: string;
}

export class TextureBank {
  private albedo: GpuTexture | null = null;
  private nrm: GpuTexture | null = null;
  private noise: GpuTexture | null = null;
  private ripple: GpuTexture | null = null;
  private ripplePass: Pass | null = null;
  private rippleTarget: Target | null = null;
  private slots: number[] = [];
  private sign: Texture | null = null;
  signage: Record<string, SignEntry> = {};
  /** Which layers came from files; the rest are stand-ins. */
  real = 0;

  constructor(private readonly gfx: Gfx, private readonly s: Shared, private readonly f: Features, private readonly squeeze: Squeezer) {
    this.setLayers(CFG.layers);
  }

  private setLayers(defs: readonly LayerDef[]): void {
    for (let i = 0; i < LAYER_COUNT; i++) {
      const d = defs[i] ?? CFG.layers[i]!;
      this.s.uLayers.value[i]!.set(d.metal, d.normal, d.wetness, CFG.looseLayers.includes(d.name) ? 1 : 0);
    }
  }

  /** Things that never change: noise, ring map. */
  init(): void {
    const g = this.gfx;
    const n = (this.noise = g.tex2D(512, 512, 'rgba8', { levels: 10, filter: 'mip', repeat: true, aniso: 2 }));
    const t = g.target(512, 512, { color: n });
    const p = g.pass('noise', P.NOISE, {});
    g.run(p, t);
    g.mips(n);
    p.dispose();
    g.freeTarget(t);
    this.s.tNoise.value = n.handle;
    if (this.f.ripples) {
      this.ripple = g.tex2D(256, 256, 'rg16f', { levels: 9, filter: 'mip', repeat: true });
      this.rippleTarget = g.target(256, 256, { color: this.ripple });
      this.ripplePass = g.pass('ripple', P.RIPPLE, { uTime: this.s.uTime, uRain: { value: 0 } });
      this.s.tRipple.value = this.ripple.handle;
    }
  }

  /** Rings for this frame. Skipped when it is dry. */
  updateRipples(rain: number): void {
    if (!this.ripplePass || !this.rippleTarget || !this.ripple || rain <= 0.01) return;
    this.ripplePass.uniforms.uRain!.value = 0.25 + 0.75 * rain;
    this.gfx.run(this.ripplePass, this.rippleTarget);
    this.gfx.mips(this.ripple);
  }

  /**
   * Fill the arrays with just the layers in use: 20 layers at 1024 would take 220 MB, a level needs half of them.
   * Stand-ins first (so something is always there), then the files.
   */
  async materials(used: readonly number[], onProgress?: (f: number) => void): Promise<void> {
    const same = used.length === this.slots.length && used.every((l, i) => l === this.slots[i]);
    if (same && this.albedo) return;
    const g = this.gfx;
    g.free(this.albedo);
    g.free(this.nrm);
    this.slots = [...used];
    const file = await loadJson<MaterialFile>(`${assetBase()}textures/materials.json`).catch(() => null);
    if (file) this.setLayers(file.layers);
    const size = this.f.textureSize;
    const levels = Math.log2(size) + 1;
    const o = { levels, filter: 'mip', repeat: true, aniso: this.f.aniso } as const;
    const small = this.squeeze.codec !== null;
    const albedo = (this.albedo = small ? this.squeeze.room(0, size, used.length, true, this.f.aniso) : g.texArray(size, size, used.length, 'srgba8', o));
    const nrm = (this.nrm = small ? this.squeeze.room(1, size, used.length, true, this.f.aniso) : g.texArray(size, size, used.length, 'rgba8', o));
    this.s.uSlots.value.fill(0);
    used.forEach((l, i) => (this.s.uSlots.value[l] = i));
    this.s.tAlbedo.value = albedo.handle;
    this.s.tNrm.value = nrm.handle;
    this.real = 0;
    let done = 0;
    const missing: number[] = [];
    await Promise.all(
      used.map(async (layer, slot) => {
        const d = file?.layers[layer];
        try {
          if (!d) throw new Error('no entry');
          const dir = `${assetBase()}textures/`;
          const resize = size === 1024 ? undefined : size;
          const [a, n] = await Promise.all([loadBitmap(dir + d.albedo, resize), loadBitmap(dir + d.nrm, resize)]);
          if (a.width !== size || n.width !== size) throw new Error(`size ${a.width}`);
          if (this.albedo !== albedo) return; // another level was asked for meanwhile
          if (small) {
            const ta = g.tex2D(size, size, 'srgba8'), tn = g.tex2D(size, size, 'rgba8', { levels, filter: 'mip' });
            g.uploadImage(ta, 0, a, size, size);
            g.uploadImage(tn, 0, n, size, size);
            g.mips(tn);
            this.squeeze.surface(ta.handle, tn.handle, size, albedo, nrm, slot);
            g.free(ta);
            g.free(tn);
          } else {
            g.uploadImage(albedo, slot, a, size, size);
            g.uploadImage(nrm, slot, n, size, size);
          }
          a.close();
          n.close();
          this.real++;
        } catch {
          missing.push(slot);
        }
        onProgress?.(++done / used.length);
      }),
    );
    if (this.albedo !== albedo) return;
    if (missing.length) this.standins(missing);
    if (small) return;
    g.mips(albedo);
    g.mips(nrm);
  }

  private standins(slots: readonly number[]): void {
    const g = this.gfx;
    const size = this.f.textureSize;
    const u = { uLayer: { value: 0 }, uWhat: { value: 0 }, uTexel: { value: 1 / size } };
    const p = g.pass('standin', P.STANDIN, u);
    for (const slot of slots) {
      u.uLayer.value = this.slots[slot]!;
      if (this.squeeze.codec) {
        const levels = Math.log2(size) + 1;
        const pair = [g.tex2D(size, size, 'srgba8'), g.tex2D(size, size, 'rgba8', { levels, filter: 'mip' })] as const;
        pair.forEach((tex, what) => {
          u.uWhat.value = what;
          const t = g.target(size, size, { color: tex });
          g.run(p, t);
          g.freeTarget(t);
        });
        g.mips(pair[1]);
        this.squeeze.surface(pair[0].handle, pair[1].handle, size, this.albedo!, this.nrm!, slot);
        g.free(pair[0]);
        g.free(pair[1]);
        continue;
      }
      for (const [what, tex] of [[0, this.albedo!], [1, this.nrm!]] as const) {
        u.uWhat.value = what;
        const t = g.target(size, size, { color: tex, layer: slot });
        g.run(p, t);
        g.freeTarget(t);
      }
    }
    p.dispose();
  }

  /** Posters, screens and stickers. A drawn stand-in until the real atlas is there. */
  async loadSignage(): Promise<void> {
    if (this.sign) return;
    const dir = `${assetBase()}textures/`;
    const table = await loadJson<Record<string, SignEntry>>(`${dir}signage.json`).catch(() => null);
    if (table) {
      this.signage = table;
      this.sign = await loadTextureAny([`${dir}signage.avif`, `${dir}signage.png`], { srgb: true, aniso: Math.min(4, this.f.aniso), repeat: true }).catch(() => null);
    }
    this.s.tSign.value = this.sign ?? this.s.tNoise.value;
  }

  async restore(): Promise<void> {
    this.albedo = this.nrm = null;
    const used = this.slots;
    this.slots = [];
    this.init();
    const reload = this.sign?.userData.reload as (() => Promise<void>) | undefined;
    await reload?.();
    this.s.tSign.value = this.sign ?? this.s.tNoise.value;
    if (used.length) await this.materials(used);
  }

  /** For the lab: look at what is in the arrays. */
  get used(): readonly number[] {
    return this.slots;
  }
}
