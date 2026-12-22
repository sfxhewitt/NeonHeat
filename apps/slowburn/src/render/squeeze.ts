/**
 * Squeezes painted surfaces to a quarter of their size in GPU memory where the device can sample ASTC. The encoder proves
 * itself on a small picture at start-up; any doubt and textures simply stay as they are. Shaders see PACKED then: roughness
 * in the paint's alpha, normals in a channel pair. See glsl/squeeze.ts.
 */
import { BufferAttribute, BufferGeometry, GLSL3, Mesh, NoBlending, RawShaderMaterial, WebGLRenderTarget, type Texture } from 'three';
import type { Gfx, GpuTexture, Pass } from './gfx';
import { PACK_COLOUR, PLAIN_COPY, SQUEEZE } from './glsl/squeeze';
import type { SkinTextures } from './materials';

export type Codec = 'astc' | 'bc' | null;
/** 0 paint + roughness, 1 normal xy, 2 metal + glow + shade. */
export type Kind = 0 | 1 | 2;

const VERTEX = /* glsl */ `
in vec3 position;
void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }
`;
type XY = { x: number; y: number };

export class Squeezer {
  codec: Codec = null;
  /** Mean error of the self-test, 0..1; for the lab. */
  error = 0;
  private readonly tri = new BufferGeometry();
  private readonly passes = new Map<Kind, Mesh<BufferGeometry, RawShaderMaterial>>();
  private readonly pack: Pass;
  private readonly made: GpuTexture[] = [];

  constructor(private readonly gfx: Gfx) {
    this.tri.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this.pack = gfx.pass('pack', PACK_COLOUR, { tA: { value: null }, tB: { value: null } });
  }

  init(want: 'auto' | 'bc' | 'off'): void {
    const g = this.gfx.gl;
    this.codec = null;
    const can: Codec = want === 'auto' && g.getExtension('WEBGL_compressed_texture_astc') ? 'astc'
      : want === 'bc' && g.getExtension('WEBGL_compressed_texture_s3tc_srgb') && g.getExtension('WEBGL_compressed_texture_s3tc') && g.getExtension('EXT_texture_compression_rgtc') ? 'bc' : null;
    if (!can) return;
    this.codec = can;
    try {
      this.error = this.selfTest();
    } catch {
      this.error = 9;
    }
    if (this.error > 0.035) {
      console.warn(`SLOWBURN render: ${can} self-test failed (${this.error.toFixed(3)}), textures stay uncompressed`);
      this.codec = null;
    }
  }

  /** What shaders need to know. */
  get defines(): Record<string, string> {
    return this.codec ? { PACKED: this.codec === 'astc' ? 'ra' : 'rg' } : {};
  }

  private format(kind: Kind): number {
    const g = this.gfx.gl;
    if (this.codec === 'astc') {
      const e = g.getExtension('WEBGL_compressed_texture_astc')!;
      return kind === 0 ? e.COMPRESSED_SRGB8_ALPHA8_ASTC_4x4_KHR : e.COMPRESSED_RGBA_ASTC_4x4_KHR;
    }
    if (kind === 1) return g.getExtension('EXT_texture_compression_rgtc')!.COMPRESSED_RED_GREEN_RGTC2_EXT;
    return kind === 0 ? g.getExtension('WEBGL_compressed_texture_s3tc_srgb')!.COMPRESSED_SRGB_ALPHA_S3TC_DXT5_EXT : g.getExtension('WEBGL_compressed_texture_s3tc')!.COMPRESSED_RGBA_S3TC_DXT5_EXT;
  }

  /** Room for one map with all its mip levels; layers > 0 makes an array. */
  room(kind: Kind, size: number, layers: number, repeat: boolean, aniso: number): GpuTexture {
    return this.gfx.texCompressed(size, layers, this.format(kind), { levels: Math.log2(size) + 1, filter: 'mip', repeat, aniso });
  }

  private mesh(kind: Kind): Mesh<BufferGeometry, RawShaderMaterial> {
    let m = this.passes.get(kind);
    if (!m) {
      m = new Mesh(this.tri, new RawShaderMaterial({
        name: `sb-squeeze${kind}`, glslVersion: GLSL3, vertexShader: VERTEX, fragmentShader: SQUEEZE, defines: { KIND: kind, ...(this.codec === 'astc' ? { ASTC: 1 } : {}) },
        depthTest: false, depthWrite: false, blending: NoBlending, uniforms: { tSrc: { value: null }, uLevel: { value: 0 }, uSize: { value: { x: 1, y: 1 } }, uAt: { value: { x: 0, y: 0 } } },
      }));
      m.frustumCulled = false;
      this.passes.set(kind, m);
    }
    return m;
  }

  /** Compress every mip level of a square picture into `out`. All levels share one integer target: a single read-back. */
  encode(src: Texture, size: number, kind: Kind, out: GpuTexture, layer = 0): void {
    const { gfx } = this;
    const g = gfx.gl;
    const st = gfx.three.state;
    const tw = Math.max(1, size >> 2);
    const th = tw + Math.max(1, tw >> 1) + 2;
    const tex = g.createTexture()!;
    st.activeTexture(g.TEXTURE0);
    st.bindTexture(g.TEXTURE_2D, tex);
    g.texStorage2D(g.TEXTURE_2D, 1, g.RGBA32UI, tw, th);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.NEAREST);
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.NEAREST);
    const fbo = g.createFramebuffer()!;
    st.bindFramebuffer(g.FRAMEBUFFER, fbo);
    g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, tex, 0);
    const rt = new WebGLRenderTarget(tw, th, { depthBuffer: false });
    (gfx.three as unknown as { setRenderTargetFramebuffer(rt: WebGLRenderTarget, fbo: WebGLFramebuffer): void }).setRenderTargetFramebuffer(rt, fbo);
    const mesh = this.mesh(kind);
    const u = mesh.material.uniforms;
    u.tSrc!.value = src;
    const spots: { x: number; y: number; bw: number; w: number }[] = [];
    // Level 0 on top, the smaller ones side by side below it; the one-block levels at the end get a row of their own.
    let x = 0;
    for (let l = 0; l < out.levels; l++) {
      const w = Math.max(1, size >> l);
      const bw = Math.ceil(w / 4);
      let y = l === 0 ? 0 : tw;
      if (l > 0 && x + bw > tw) {
        x = 0;
        y = th - 1;
      }
      if (l > 0 && spots.some((s) => s.y === th - 1)) y = th - 1;
      const at = l === 0 ? 0 : x;
      spots.push({ x: at, y, bw, w });
      if (l > 0) x += bw;
      rt.viewport.set(at, y, bw, bw);
      u.uLevel!.value = l;
      (u.uSize!.value as XY).x = (u.uSize!.value as XY).y = w;
      (u.uAt!.value as XY).x = at;
      (u.uAt!.value as XY).y = y;
      gfx.three.setRenderTarget(rt);
      gfx.three.render(mesh, gfx.dummyCamera);
    }
    const all = new Uint32Array(tw * th * 4);
    st.bindFramebuffer(g.FRAMEBUFFER, fbo);
    g.bindBuffer(g.PIXEL_PACK_BUFFER, null);
    g.readPixels(0, 0, tw, th, g.RGBA_INTEGER, g.UNSIGNED_INT, all);
    gfx.three.setRenderTarget(null);
    g.deleteFramebuffer(fbo);
    st.bindTexture(g.TEXTURE_2D, null);
    g.deleteTexture(tex);
    gfx.three.properties.remove(rt);
    gfx.bind(out);
    g.bindBuffer(g.PIXEL_UNPACK_BUFFER, null);
    const fmt = this.format(kind);
    for (const [l, s] of spots.entries()) {
      const part = new Uint32Array(s.bw * s.bw * 4);
      for (let r = 0; r < s.bw; r++) part.set(all.subarray(((s.y + r) * tw + s.x) * 4, ((s.y + r) * tw + s.x + s.bw) * 4), r * s.bw * 4);
      const bytes = new Uint8Array(part.buffer);
      if (out.kind === g.TEXTURE_2D) g.compressedTexSubImage2D(g.TEXTURE_2D, l, 0, 0, s.w, s.w, fmt, bytes);
      else g.compressedTexSubImage3D(out.kind, l, 0, 0, layer, s.w, s.w, 1, fmt, bytes);
    }
  }

  /** Paint and roughness of one surface into `base`, normals into `nr`. Sources need mip levels on the normal map only. */
  surface(albedo: Texture, nrm: Texture, size: number, base: GpuTexture, nr: GpuTexture, layer = 0): void {
    const g = this.gfx;
    const both = g.tex2D(size, size, 'srgba8', { levels: Math.log2(size) + 1, filter: 'mip' });
    const t = g.target(size, size, { color: both });
    this.pack.uniforms.tA!.value = albedo;
    this.pack.uniforms.tB!.value = nrm;
    g.run(this.pack, t);
    g.freeTarget(t);
    g.mips(both);
    this.encode(both.handle, size, 0, base, layer);
    this.encode(nrm, size, 1, nr, layer);
    g.free(both);
  }

  /** The squeezed twins of three loaded pictures; the originals leave the GPU. */
  adopt(maps: SkinTextures): SkinTextures {
    if (!this.codec) return maps;
    const width = (t: Texture): number => (t.userData.width as number | undefined) ?? 0;
    const s = width(maps.base), m = width(maps.mask);
    if (s < 4 || s !== width(maps.nr) || m < 4 || Math.log2(s) % 1 || Math.log2(m) % 1) return maps;
    for (const t of [maps.base, maps.nr, maps.mask]) this.gfx.three.initTexture(t);
    const base = this.room(0, s, 0, false, 4), nr = this.room(1, s, 0, false, 4), mask = this.room(2, m, 0, false, 2);
    this.made.push(base, nr, mask);
    this.surface(maps.base, maps.nr, s, base, nr);
    this.encode(maps.mask, m, 2, mask);
    for (const t of [maps.base, maps.nr, maps.mask]) t.dispose();
    return { base: base.handle, nr: nr.handle, mask: mask.handle, from: maps };
  }
  /** After a lost context: fetch the pictures again and squeeze them again, into the same uniforms. */
  async renew(t: SkinTextures): Promise<void> {
    if (!t.from) return;
    const old = [t.from.base, t.from.nr, t.from.mask];
    await Promise.all(old.map((x) => (x.userData.reload as (() => Promise<void>) | undefined)?.()));
    const n = this.adopt(t.from);
    t.base = n.base;
    t.nr = n.nr;
    t.mask = n.mask;
    if (t.uniforms) {
      t.uniforms.tBase.value = n.base;
      t.uniforms.tNr.value = n.nr;
      t.uniforms.tMask.value = n.mask;
    }
  }

  /** Mean error after a round trip of all three kinds, or 9 when the GPU complains. */
  private selfTest(): number {
    const { gfx } = this;
    const g = gfx.gl;
    for (let i = 0; i < 8 && g.getError() !== g.NO_ERROR; i++);
    const N = 32;
    const src = new Uint8Array(N * N * 4);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) src.set([30 + x * 6, 40 + y * 5 + ((x >> 2) % 2) * 20, 200 - x * 3 - y * 2, 60 + ((x + y) >> 1) * 4], (y * N + x) * 4);
    let worst = 0;
    for (const kind of [0, 1, 2] as const) {
      const fmt = kind === 0 ? 'srgba8' : 'rgba8';
      const s = gfx.tex2D(N, N, fmt, { levels: 6, filter: 'mip' });
      gfx.uploadData(s, 0, N, N, src);
      gfx.mips(s);
      const c = this.room(kind, N, 0, false, 1);
      this.encode(s.handle, N, kind, c);
      const back = gfx.tex2D(N, N, fmt);
      const t = gfx.target(N, N, { color: back });
      const p = gfx.pass('squeeze-test', PLAIN_COPY, { tA: { value: c.handle } });
      gfx.run(p, t);
      const px = new Uint8Array(N * N * 4);
      gfx.three.state.bindFramebuffer(g.FRAMEBUFFER, t.fbo);
      g.readPixels(0, 0, N, N, g.RGBA, g.UNSIGNED_BYTE, px);
      gfx.three.setRenderTarget(null);
      const pairs: [number, number][] = kind === 1 ? [[0, 0], [1, this.codec === 'astc' ? 3 : 1]] : kind === 0 ? [[0, 0], [1, 1], [2, 2], [3, 3]] : [[0, 0], [1, 1], [2, 2]];
      let sum = 0;
      for (let i = 0; i < N * N; i++) for (const [a, b] of pairs) sum += Math.abs(src[i * 4 + a]! - px[i * 4 + b]!);
      worst = Math.max(worst, sum / (N * N * pairs.length * 255));
      p.dispose();
      gfx.freeTarget(t);
      for (const x of [s, c, back]) gfx.free(x);
    }
    return g.getError() === g.NO_ERROR ? worst : 9;
  }

  forget(): void {
    this.made.length = 0;
    for (const m of this.passes.values()) m.material.dispose();
    this.passes.clear();
  }
}
