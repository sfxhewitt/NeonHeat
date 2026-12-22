/**
 * A thin WebGL 2 layer that lives beside three.js: textures and framebuffers this renderer allocates itself, so that one
 * texture can be the resolve target of the multisampled pass, a plain colour target and a shader input without copies.
 * three.js draws into them through ordinary WebGLRenderTarget handles, and its state cache is kept coherent.
 */
import {
  BufferAttribute, BufferGeometry, Camera, ClampToEdgeWrapping, GLSL3, HalfFloatType, Mesh, NoBlending, RawShaderMaterial, RGBAFormat, Texture, WebGLRenderTarget,
  type IUniform, type ShaderMaterialParameters, type WebGLRenderer,
} from 'three';

export type Fmt = 'rgba16f' | 'rg16f' | 'r11g11b10f' | 'rgba8' | 'srgba8' | 'rg8' | 'r8' | 'depth24' | 'depth16' | 'depth32f' | 'block';
export type Filter = 'nearest' | 'linear' | 'mip';

const BYTES: Record<Fmt, number> = { rgba16f: 8, rg16f: 4, r11g11b10f: 4, rgba8: 4, srgba8: 4, rg8: 2, r8: 1, depth24: 4, depth16: 2, depth32f: 4, block: 1 };

/** One GPU texture and the three.js handle that lets materials sample it. */
export interface GpuTexture {
  gl: WebGLTexture;
  kind: number;
  fmt: Fmt;
  w: number;
  h: number;
  layers: number;
  levels: number;
  handle: Texture;
  bytes: number;
}
/** One framebuffer and the three.js handle that lets the renderer draw into it. */
export interface Target {
  fbo: WebGLFramebuffer;
  rt: WebGLRenderTarget;
  w: number;
  h: number;
  color: GpuTexture | null;
  buffers: WebGLRenderbuffer[];
  bytes: number;
}

export class Gfx {
  readonly gl: WebGL2RenderingContext;
  readonly maxAniso: number;
  private readonly textures = new Set<GpuTexture>();
  private readonly targets = new Set<Target>();
  private readonly camera = new Camera();
  private readonly tri: BufferGeometry;

  constructor(readonly three: WebGLRenderer) {
    this.gl = three.getContext() as WebGL2RenderingContext;
    this.maxAniso = three.capabilities.getMaxAnisotropy();
    this.tri = new BufferGeometry();
    this.tri.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  }

  /** Bytes of GPU memory in textures and buffers this module created. */
  get bytes(): number {
    let n = 0;
    for (const t of this.textures) n += t.bytes;
    for (const t of this.targets) n += t.bytes;
    return n;
  }

  private formats(f: Fmt): [internal: number, format: number, type: number] {
    const g = this.gl;
    switch (f) {
      case 'rgba16f': return [g.RGBA16F, g.RGBA, g.HALF_FLOAT];
      case 'rg16f': return [g.RG16F, g.RG, g.HALF_FLOAT];
      case 'r11g11b10f': return [g.R11F_G11F_B10F, g.RGB, g.HALF_FLOAT];
      case 'rgba8': return [g.RGBA8, g.RGBA, g.UNSIGNED_BYTE];
      case 'srgba8': return [g.SRGB8_ALPHA8, g.RGBA, g.UNSIGNED_BYTE];
      case 'rg8': return [g.RG8, g.RG, g.UNSIGNED_BYTE];
      case 'r8': return [g.R8, g.RED, g.UNSIGNED_BYTE];
      case 'depth24': return [g.DEPTH_COMPONENT24, g.DEPTH_COMPONENT, g.UNSIGNED_INT];
      case 'depth16': return [g.DEPTH_COMPONENT16, g.DEPTH_COMPONENT, g.UNSIGNED_SHORT];
      case 'depth32f': return [g.DEPTH_COMPONENT32F, g.DEPTH_COMPONENT, g.FLOAT];
      case 'block': return [0, 0, 0];
    }
  }

  private make(kind: number, w: number, h: number, layers: number, fmt: Fmt, levels: number, filter: Filter, repeat: boolean, aniso: number, internalFormat = 0): GpuTexture {
    const g = this.gl;
    const tex = g.createTexture()!;
    this.three.state.activeTexture(g.TEXTURE0);
    this.three.state.bindTexture(kind, tex);
    const internal = internalFormat || this.formats(fmt)[0];
    if (kind === g.TEXTURE_2D || kind === g.TEXTURE_CUBE_MAP) g.texStorage2D(kind, levels, internal, w, h);
    else g.texStorage3D(kind, levels, internal, w, h, layers);
    const wrap = repeat ? g.REPEAT : g.CLAMP_TO_EDGE;
    g.texParameteri(kind, g.TEXTURE_WRAP_S, wrap);
    g.texParameteri(kind, g.TEXTURE_WRAP_T, wrap);
    if (kind === g.TEXTURE_3D || kind === g.TEXTURE_2D_ARRAY || kind === g.TEXTURE_CUBE_MAP) g.texParameteri(kind, g.TEXTURE_WRAP_R, g.CLAMP_TO_EDGE);
    g.texParameteri(kind, g.TEXTURE_MAG_FILTER, filter === 'nearest' ? g.NEAREST : g.LINEAR);
    g.texParameteri(kind, g.TEXTURE_MIN_FILTER, filter === 'nearest' ? g.NEAREST : filter === 'mip' ? g.LINEAR_MIPMAP_LINEAR : g.LINEAR);
    if (aniso > 1 && this.maxAniso > 1) {
      const ext = g.getExtension('EXT_texture_filter_anisotropic');
      if (ext) g.texParameterf(kind, ext.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(aniso, this.maxAniso));
    }
    let bytes = 0;
    for (let i = 0; i < levels; i++) bytes += Math.max(1, w >> i) * Math.max(1, h >> i) * (kind === g.TEXTURE_CUBE_MAP ? 6 : layers) * BYTES[fmt];
    const handle = new Texture();
    // Tells three.js that the storage is somebody else's: it binds, it never uploads or deletes.
    handle.isRenderTargetTexture = true;
    handle.image = { width: w, height: h };
    handle.generateMipmaps = false;
    handle.type = HalfFloatType;
    handle.format = RGBAFormat;
    handle.wrapS = handle.wrapT = ClampToEdgeWrapping;
    (this.three.properties.get(handle) as { __webglTexture: WebGLTexture }).__webglTexture = tex;
    const t: GpuTexture = { gl: tex, kind, fmt, w, h, layers, levels, handle, bytes };
    this.textures.add(t);
    return t;
  }

  tex2D(w: number, h: number, fmt: Fmt, o: { levels?: number; filter?: Filter; repeat?: boolean; aniso?: number } = {}): GpuTexture {
    return this.make(this.gl.TEXTURE_2D, w, h, 1, fmt, o.levels ?? 1, o.filter ?? 'linear', o.repeat ?? false, o.aniso ?? 1);
  }
  texArray(w: number, h: number, layers: number, fmt: Fmt, o: { levels?: number; filter?: Filter; repeat?: boolean; aniso?: number } = {}): GpuTexture {
    return this.make(this.gl.TEXTURE_2D_ARRAY, w, h, layers, fmt, o.levels ?? 1, o.filter ?? 'linear', o.repeat ?? false, o.aniso ?? 1);
  }
  tex3D(w: number, h: number, d: number, fmt: Fmt, data: ArrayBufferView | null): GpuTexture {
    const g = this.gl;
    const t = this.make(g.TEXTURE_3D, w, h, d, fmt, 1, 'linear', false, 1);
    if (data) {
      const [, format, type] = this.formats(fmt);
      this.unpack(1);
      g.texSubImage3D(g.TEXTURE_3D, 0, 0, 0, 0, w, h, d, format, type, data);
    }
    return t;
  }
  texCube(size: number, fmt: Fmt, levels: number): GpuTexture {
    return this.make(this.gl.TEXTURE_CUBE_MAP, size, size, 1, fmt, levels, 'mip', false, 1);
  }

  /** Storage for 4 x 4 blocks of 128 bits: one byte a pixel. layers 0 = a plain 2D texture. */
  texCompressed(size: number, layers: number, internal: number, o: { levels: number; filter: Filter; repeat: boolean; aniso: number }): GpuTexture {
    return this.make(layers > 0 ? this.gl.TEXTURE_2D_ARRAY : this.gl.TEXTURE_2D, size, size, Math.max(1, layers), 'block', o.levels, o.filter, o.repeat, o.aniso, internal);
  }

  /** Neutral pixel-store state: three.js sets what it needs before each of its own uploads. */
  private unpack(alignment: number): void {
    const g = this.gl;
    g.bindBuffer(g.PIXEL_UNPACK_BUFFER, null);
    g.pixelStorei(g.UNPACK_ALIGNMENT, alignment);
    g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL, false);
    g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    g.pixelStorei(g.UNPACK_COLORSPACE_CONVERSION_WEBGL, g.NONE);
  }
  uploadData(t: GpuTexture, level: number, w: number, h: number, data: ArrayBufferView, layer = 0): void {
    const g = this.gl;
    const [, format, type] = this.formats(t.fmt);
    this.bind(t);
    this.unpack(1);
    if (t.kind === g.TEXTURE_2D) g.texSubImage2D(g.TEXTURE_2D, level, 0, 0, w, h, format, type, data);
    else g.texSubImage3D(t.kind, level, 0, 0, layer, w, h, 1, format, type, data);
  }
  uploadImage(t: GpuTexture, layer: number, img: TexImageSource, w: number, h: number): void {
    const g = this.gl;
    const [, format, type] = this.formats(t.fmt);
    this.bind(t);
    this.unpack(4);
    if (t.kind === g.TEXTURE_2D) g.texSubImage2D(g.TEXTURE_2D, 0, 0, 0, w, h, format, type, img);
    else g.texSubImage3D(t.kind, 0, 0, 0, layer, w, h, 1, format, type, img);
  }
  bind(t: GpuTexture): void {
    this.three.state.activeTexture(this.gl.TEXTURE0);
    this.three.state.bindTexture(t.kind, t.gl);
  }
  mips(t: GpuTexture): void {
    this.bind(t);
    this.gl.generateMipmap(t.kind);
  }
  free(t: GpuTexture | null | undefined): void {
    if (!t || !this.textures.delete(t)) return;
    this.gl.deleteTexture(t.gl);
    this.three.properties.remove(t.handle);
  }

  /** A framebuffer over existing textures. `samples` > 0 makes multisampled buffers instead (resolve with `resolve`). */
  target(w: number, h: number, o: { color?: GpuTexture | null; level?: number; layer?: number; depth?: GpuTexture | null; depthBuffer?: 'depth24' | 'depth16' | 'depth32f' | 'block'; samples?: number; msColor?: Fmt }): Target {
    const g = this.gl;
    const st = this.three.state;
    const fbo = g.createFramebuffer()!;
    st.bindFramebuffer(g.FRAMEBUFFER, fbo);
    const buffers: WebGLRenderbuffer[] = [];
    let bytes = 0;
    const samples = o.samples ?? 0;
    const buffer = (fmt: Fmt, at: number): void => {
      const rb = g.createRenderbuffer()!;
      g.bindRenderbuffer(g.RENDERBUFFER, rb);
      const [internal] = this.formats(fmt);
      if (samples > 0) g.renderbufferStorageMultisample(g.RENDERBUFFER, samples, internal, w, h);
      else g.renderbufferStorage(g.RENDERBUFFER, internal, w, h);
      g.framebufferRenderbuffer(g.FRAMEBUFFER, at, g.RENDERBUFFER, rb);
      g.bindRenderbuffer(g.RENDERBUFFER, null);
      buffers.push(rb);
      bytes += w * h * BYTES[fmt] * Math.max(1, samples);
    };
    if (samples > 0 && o.msColor) buffer(o.msColor, g.COLOR_ATTACHMENT0);
    else if (o.color) {
      const c = o.color;
      if (c.kind === g.TEXTURE_2D) g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, c.gl, o.level ?? 0);
      else if (c.kind === g.TEXTURE_CUBE_MAP) g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_CUBE_MAP_POSITIVE_X + (o.layer ?? 0), c.gl, o.level ?? 0);
      else g.framebufferTextureLayer(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, c.gl, o.level ?? 0, o.layer ?? 0);
    } else {
      g.drawBuffers([g.NONE]);
      g.readBuffer(g.NONE);
    }
    if (o.depth) g.framebufferTexture2D(g.FRAMEBUFFER, g.DEPTH_ATTACHMENT, g.TEXTURE_2D, o.depth.gl, 0);
    else if (o.depthBuffer) buffer(o.depthBuffer, g.DEPTH_ATTACHMENT);
    const status = g.checkFramebufferStatus(g.FRAMEBUFFER);
    if (status !== g.FRAMEBUFFER_COMPLETE && !g.isContextLost()) console.warn(`SLOWBURN render: framebuffer ${w}x${h} incomplete (0x${status.toString(16)})`);
    st.bindFramebuffer(g.FRAMEBUFFER, null);
    const rt = new WebGLRenderTarget(w, h, { depthBuffer: !!(o.depth || o.depthBuffer), type: HalfFloatType });
    if (o.color) rt.texture = o.color.handle;
    // Public in three.js, missing from its typings.
    (this.three as unknown as { setRenderTargetFramebuffer(rt: WebGLRenderTarget, fbo: WebGLFramebuffer): void }).setRenderTargetFramebuffer(rt, fbo);
    const t: Target = { fbo, rt, w, h, color: o.color ?? null, buffers, bytes };
    this.targets.add(t);
    return t;
  }
  freeTarget(t: Target | null | undefined): void {
    if (!t || !this.targets.delete(t)) return;
    const g = this.gl;
    this.three.state.bindFramebuffer(g.FRAMEBUFFER, null);
    g.deleteFramebuffer(t.fbo);
    for (const b of t.buffers) g.deleteRenderbuffer(b);
    this.three.properties.remove(t.rt);
  }

  /** Bind for drawing (viewport included) and optionally clear. */
  begin(t: Target, color: readonly [number, number, number, number] | null, depth: boolean): void {
    const g = this.gl;
    this.three.setRenderTarget(t.rt);
    if (color) {
      this.three.state.buffers.color.setMask(true);
      _c[0] = color[0]; _c[1] = color[1]; _c[2] = color[2]; _c[3] = color[3];
      g.clearBufferfv(g.COLOR, 0, _c);
    }
    if (depth) {
      this.three.state.buffers.depth.setMask(true);
      g.clearBufferfv(g.DEPTH, 0, _one);
    }
  }

  /** Copy (or resolve) one framebuffer into another of the same size; the source contents are thrown away when `drop`. */
  blit(from: Target, to: Target, color: boolean, depth: boolean, drop: boolean): void {
    const g = this.gl;
    const st = this.three.state;
    st.bindFramebuffer(g.READ_FRAMEBUFFER, from.fbo);
    st.bindFramebuffer(g.DRAW_FRAMEBUFFER, to.fbo);
    if (color) g.blitFramebuffer(0, 0, from.w, from.h, 0, 0, to.w, to.h, g.COLOR_BUFFER_BIT, g.NEAREST);
    if (depth) g.blitFramebuffer(0, 0, from.w, from.h, 0, 0, to.w, to.h, g.DEPTH_BUFFER_BIT, g.NEAREST);
    if (drop) {
      _drop.length = 0;
      if (color) _drop.push(g.COLOR_ATTACHMENT0);
      if (depth) _drop.push(g.DEPTH_ATTACHMENT);
      g.invalidateFramebuffer(g.READ_FRAMEBUFFER, _drop);
    }
    st.bindFramebuffer(g.READ_FRAMEBUFFER, null);
    st.bindFramebuffer(g.DRAW_FRAMEBUFFER, null);
  }

  /** A full-screen shader pass. */
  pass(name: string, fragment: string, uniforms: Record<string, IUniform>, o: Partial<ShaderMaterialParameters> = {}): Pass {
    return new Pass(this, name, this.tri, fragment, uniforms, o);
  }

  run(p: Pass, to: Target): void {
    this.three.setRenderTarget(to.rt);
    this.three.render(p.mesh, this.camera);
  }
  runToCanvas(p: Pass): void {
    this.three.setRenderTarget(null);
    this.three.render(p.mesh, this.camera);
  }
  get dummyCamera(): Camera {
    return this.camera;
  }

  /** After a context loss every GL object is gone: forget them without deleting. */
  forget(): void {
    this.textures.clear();
    this.targets.clear();
  }
}
const _c = new Float32Array(4);
const _one = new Float32Array([1]);
const _drop: number[] = [];

const PASS_VERTEX = /* glsl */ `
in vec3 position;
out vec2 vUv;
void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

export class Pass {
  readonly mesh: Mesh<BufferGeometry, RawShaderMaterial>;
  readonly material: RawShaderMaterial;
  constructor(_g: Gfx, name: string, tri: BufferGeometry, fragment: string, readonly uniforms: Record<string, IUniform>, o: Partial<ShaderMaterialParameters>) {
    this.material = new RawShaderMaterial({
      name: `sb-${name}`, glslVersion: GLSL3, vertexShader: PASS_VERTEX, fragmentShader: fragment, uniforms,
      depthTest: false, depthWrite: false, blending: NoBlending, ...o,
    });
    this.mesh = new Mesh(tri, this.material);
    this.mesh.frustumCulled = false;
    this.mesh.matrixAutoUpdate = false;
  }
  dispose(): void {
    this.material.dispose();
  }
}
