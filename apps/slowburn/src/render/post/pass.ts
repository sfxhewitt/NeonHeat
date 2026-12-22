/** Full-screen passes: one triangle, one camera, three.js only for state tracking. */
import {
  AddEquation, BufferAttribute, BufferGeometry, Camera, ClampToEdgeWrapping, CustomBlending, GLSL3, HalfFloatType, LinearFilter, Mesh,
  NoBlending, OneFactor, RawShaderMaterial, RGBAFormat, Sphere, SrcAlphaFactor, Vector3, WebGLRenderTarget, ZeroFactor,
  type IUniform, type TextureDataType, type WebGLRenderer,
} from 'three';
import { VERT } from './glsl/common';

export type Uniforms = Record<string, IUniform>;

export class Screen {
  private readonly geo = new BufferGeometry();
  private readonly mesh: Mesh;
  private readonly cam = new Camera();
  passes = 0;

  constructor(private readonly gl: WebGLRenderer) {
    this.geo.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 3, -1, -1, 3]), 2));
    this.geo.boundingSphere = new Sphere(new Vector3(), 4); // three.js would try to measure a third coordinate
    this.mesh = new Mesh(this.geo);
    this.mesh.frustumCulled = false;
    this.mesh.matrixAutoUpdate = this.mesh.matrixWorldAutoUpdate = false;
    this.cam.matrixWorldAutoUpdate = false;
  }

  /** `over` keeps what the target holds (blended passes); otherwise it is cleared first, which spares tile GPUs a load. */
  draw(mat: RawShaderMaterial, target: WebGLRenderTarget | null, over = false): void {
    this.mesh.material = mat;
    this.gl.autoClear = !over;
    this.gl.setRenderTarget(target);
    this.gl.render(this.mesh, this.cam);
    this.passes++;
  }

  dispose(): void {
    this.geo.dispose();
  }
}

/** blend = result is  source + destination * source alpha;  the target's own alpha is left alone. */
export function material(name: string, frag: string, uniforms: Uniforms, blend = false): RawShaderMaterial {
  // three.js leaves a uniform nobody supplies at zero without a word. Once at start-up, say it out loud.
  for (const m of (VERT + frag).matchAll(/^\s*uniform\s+(?:(?:lowp|mediump|highp)\s+)?\w+\s+(\w+)/gm)) if (!(m[1]! in uniforms)) throw new Error(`post.${name}: uniform ${m[1]} is not supplied`);
  const m = new RawShaderMaterial({
    name: `post.${name}`, glslVersion: GLSL3, vertexShader: VERT, fragmentShader: frag, uniforms,
    depthTest: false, depthWrite: false, toneMapped: false, fog: false, lights: false,
    blending: blend ? CustomBlending : NoBlending,
  });
  if (blend) {
    m.transparent = true;
    m.blendEquation = AddEquation;
    m.blendSrc = OneFactor;
    m.blendDst = SrcAlphaFactor;
    m.blendSrcAlpha = ZeroFactor;
    m.blendDstAlpha = OneFactor;
  }
  return m;
}

const base = {
  minFilter: LinearFilter, magFilter: LinearFilter, wrapS: ClampToEdgeWrapping, wrapT: ClampToEdgeWrapping,
  format: RGBAFormat, depthBuffer: false, stencilBuffer: false, generateMipmaps: false,
} as const;

export function hdrTarget(name: string): WebGLRenderTarget {
  const t = new WebGLRenderTarget(1, 1, { ...base, type: HalfFloatType });
  t.texture.name = `post.${name}`;
  return t;
}

/** Ten bits a channel for the finished picture: smooth gradients at the price of eight. Core WebGL 2, no extension. */
export function ldrTarget(name: string): WebGLRenderTarget {
  const t = new WebGLRenderTarget(1, 1, { ...base, internalFormat: 'RGB10_A2', type: 'UNSIGNED_INT_2_10_10_10_REV' as unknown as TextureDataType });
  t.texture.name = `post.${name}`;
  return t;
}
