/**
 * The baked pictures (src/fx/bake): simulated smoke and fire flipbooks and the decal atlas. They travel as small AVIF
 * files with related channels together and are packed on the GPU at start-up into three RGBA8 textures.
 */
import {
  BufferAttribute, BufferGeometry, ClampToEdgeWrapping, GLSL3, LinearFilter, LinearMipmapLinearFilter, Mesh, NoBlending, NoColorSpace, OrthographicCamera, RGBAFormat, Scene,
  ShaderMaterial, Texture, UnsignedByteType, WebGLRenderTarget, type WebGLRenderer,
} from 'three';
import lookUrl from './tex/flip_look.avif';
import massUrl from './tex/flip_mass.avif';
import heatUrl from './tex/flip_heat.avif';
import flowUrl from './tex/flip_flow.avif';
import reliefUrl from './tex/marks_relief.avif';
import coverUrl from './tex/marks_cover.avif';

export interface FxTextures {
  /** 2048: light slope x, y, average, alpha. 2 x 2 books of 8 x 8 frames, row 0 at the top. */
  smoke: Texture;
  /** 1024, same layout: heat, front-to-back slope, motion x, y. */
  motion: Texture;
  /** 1024, 4 x 4 cells: normal x, y, tone, coverage. */
  marks: Texture;
  /** 1024: bright edge, height. */
  marks2: Texture;
}

async function load(url: string): Promise<Texture> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`fx: ${url} ${res.status}`);
  const blob = await res.blob();
  let img: ImageBitmap;
  try {
    img = await createImageBitmap(blob, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  } catch {
    img = await createImageBitmap(blob);
  }
  const t = new Texture(img);
  t.flipY = false;
  t.colorSpace = NoColorSpace;
  t.generateMipmaps = false;
  t.minFilter = t.magFilter = LinearFilter;
  t.needsUpdate = true;
  return t;
}

export async function loadTextures(gl: WebGLRenderer): Promise<FxTextures> {
  const targets: WebGLRenderTarget[] = [];
  const out = await bake(gl, targets);
  // A phone may take the graphics away while the game is in the background: paint the same targets again afterwards.
  gl.domElement.addEventListener('webglcontextrestored', () => void bake(gl, targets).catch(() => undefined));
  return out;
}

async function bake(gl: WebGLRenderer, targets: WebGLRenderTarget[]): Promise<FxTextures> {
  const [look, mass, heat, flow, relief, cover] = await Promise.all([lookUrl, massUrl, heatUrl, flowUrl, reliefUrl, coverUrl].map(load));
  const tri = new BufferGeometry();
  tri.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  const scene = new Scene();
  const cam = new OrthographicCamera();
  const mat = new ShaderMaterial({
    glslVersion: GLSL3, blending: NoBlending, depthTest: false, depthWrite: false,
    uniforms: { a: { value: null }, b: { value: null }, uPick: { value: 0 } },
    vertexShader: 'out vec2 vUv; void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }',
    fragmentShader: `in vec2 vUv; layout(location = 0) out highp vec4 o; uniform highp sampler2D a; uniform highp sampler2D b; uniform int uPick;
void main() {
  vec4 p = textureLod(a, vUv, 0.0), q = textureLod(b, vUv, 0.0);
  o = uPick == 0 ? vec4(p.rgb, q.r) : uPick == 1 ? vec4(p.rg, q.rg) : vec4(q.g, q.b, 0.0, 1.0);
}`,
  });
  const mesh = new Mesh(tri, mat);
  mesh.frustumCulled = false;
  scene.add(mesh);
  const before = gl.getRenderTarget();
  let next = 0;
  const pack = (a: Texture, b: Texture, pick: number, size: number, mips: boolean): Texture => {
    const rt = (targets[next++] ??= new WebGLRenderTarget(size, size, { depthBuffer: false, type: UnsignedByteType, format: RGBAFormat, colorSpace: NoColorSpace, generateMipmaps: mips, minFilter: mips ? LinearMipmapLinearFilter : LinearFilter, magFilter: LinearFilter, wrapS: ClampToEdgeWrapping, wrapT: ClampToEdgeWrapping }));
    rt.dispose(); // painting over: whatever stood in for it since the loss goes first
    mat.uniforms.a!.value = a;
    mat.uniforms.b!.value = b;
    mat.uniforms.uPick!.value = pick;
    gl.setRenderTarget(rt);
    gl.render(scene, cam);
    return rt.texture;
  };
  const out: FxTextures = {
    smoke: pack(look!, mass!, 0, 2048, false),
    motion: pack(heat!, flow!, 1, 1024, false),
    marks: pack(relief!, cover!, 0, 1024, true),
    marks2: pack(relief!, cover!, 2, 1024, true),
  };
  gl.setRenderTarget(before);
  for (const t of [look, mass, heat, flow, relief, cover]) {
    (t!.image as ImageBitmap).close?.();
    t!.dispose();
  }
  mat.dispose();
  tri.dispose();
  return out;
}
