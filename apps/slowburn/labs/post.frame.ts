/**
 * Real frames for the post lab. In any page that has PostInputs at hand (the renderer's lab, the game):
 *   const { grabFrame } = await import('/labs/post.frame.ts'); const f = await grabFrame(gl, inputs)
 * then here: /labs/post.html?frame=<url of that JSON>, or __lab.frame(f). The whole chain runs on it as if it were live.
 */
import {
  BufferAttribute, BufferGeometry, Camera, ClampToEdgeWrapping, DataTexture, FloatType, GLSL3, HalfFloatType, LinearFilter, Mesh, NearestFilter, RawShaderMaterial,
  RGBAFormat, RedFormat, Sphere, Vector3, WebGLRenderTarget, type Texture, type WebGLRenderer,
} from 'three';
import type { LevelData, PostInputs } from '../src/core/contracts';

export interface FrameDump {
  w: number;
  h: number;
  fov: number;
  aspect: number;
  near: number;
  far: number;
  matrix: number[];
  exposure: number;
  groups: number[][];
  level: LevelData | null;
  /** base64: RGBA half floats, and window depth as 32-bit floats; bottom row first, as WebGL has them. */
  color: string;
  depth: string;
  /** The key light's shadow map, reduced to at most 1024 texels a side, and its matrix. */
  key: { size: number; map: string; matrix: number[] } | null;
}

const to64 = (b: ArrayBufferLike): string => {
  const u = new Uint8Array(b);
  let s = '';
  for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000));
  return btoa(s);
};
const from64 = (s: string): ArrayBuffer => Uint8Array.from(atob(s), (c) => c.charCodeAt(0)).buffer;

export function grabFrame(gl: WebGLRenderer, i: PostInputs, w: number, h: number): FrameDump {
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 3, -1, -1, 3]), 2));
  g.boundingSphere = new Sphere(new Vector3(), 4);
  const cam = new Camera();
  const read = (src: Texture, rw: number, rh: number, one: boolean): string => {
    const t = new WebGLRenderTarget(rw, rh, { type: FloatType, format: RGBAFormat, depthBuffer: false, minFilter: NearestFilter, magFilter: NearestFilter });
    const m = new RawShaderMaterial({
      glslVersion: GLSL3, uniforms: { t: { value: src } }, depthTest: false, depthWrite: false,
      vertexShader: 'in vec2 position; out vec2 v; void main(){ v = position*.5+.5; gl_Position = vec4(position,0.,1.); }',
      fragmentShader: 'precision highp float; precision highp sampler2D; in vec2 v; out vec4 o; uniform sampler2D t; void main(){ o = texture(t, v); }',
    });
    const mesh = new Mesh(g, m);
    mesh.frustumCulled = false;
    const was = gl.getRenderTarget();
    gl.setRenderTarget(t);
    gl.render(mesh, cam);
    const px = new Float32Array(rw * rh * 4);
    gl.readRenderTargetPixels(t, 0, 0, rw, rh, px);
    gl.setRenderTarget(was);
    t.dispose();
    m.dispose();
    if (one) return to64(px.filter((_, k) => k % 4 === 0).buffer);
    const half = new Float16(px);
    return to64(half.data.buffer);
  };
  const c = i.camera;
  c.updateMatrixWorld();
  const size = 1024;
  return {
    w, h, fov: c.fov, aspect: c.aspect, near: c.near, far: c.far, matrix: c.matrixWorld.toArray(), exposure: i.look.exposure,
    groups: i.groups.map((v) => v.toArray()), level: i.level ? { ...i.level, colliders: [], hulls: [], props: [], covers: [] } : null,
    color: read(i.color, w, h, false), depth: read(i.depth, w, h, true),
    key: i.key ? { size, map: read(i.key.map, size, size, true), matrix: [...i.key.matrix] } : null,
  };
}

/** Float32 to half floats without three's table (values here are never negative or huge). */
class Float16 {
  readonly data: Uint16Array;
  constructor(src: Float32Array) {
    const f = new Float32Array(1);
    const b = new Uint32Array(f.buffer);
    this.data = new Uint16Array(src.length);
    for (let i = 0; i < src.length; i++) {
      f[0] = Math.min(65000, Math.max(0, src[i]! || 0));
      const x = b[0]!;
      const e = ((x >>> 23) & 255) - 112;
      this.data[i] = e <= 0 ? 0 : (e << 10) | ((x >>> 13) & 1023);
    }
  }
}

export interface LiveFrame { color: Texture; depth: Texture; key: { map: Texture; matrix: Float32Array } | null }
export function loadFrame(f: FrameDump): LiveFrame {
  const tex = (data: Uint16Array<ArrayBuffer> | Float32Array<ArrayBuffer>, w: number, h: number, one: boolean): DataTexture => {
    const t = new DataTexture(data, w, h, one ? RedFormat : RGBAFormat, one ? FloatType : HalfFloatType);
    t.minFilter = t.magFilter = one ? NearestFilter : LinearFilter;
    t.wrapS = t.wrapT = ClampToEdgeWrapping;
    t.needsUpdate = true;
    return t;
  };
  return {
    color: tex(new Uint16Array(from64(f.color)), f.w, f.h, false),
    depth: tex(new Float32Array(from64(f.depth)), f.w, f.h, true),
    key: f.key ? { map: tex(new Float32Array(from64(f.key.map)), f.key.size, f.key.size, true), matrix: new Float32Array(f.key.matrix) } : null,
  };
}
