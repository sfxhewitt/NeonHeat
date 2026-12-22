/**
 * Test scene for the post lab: a wet alley lit by tubes, lanterns and one shadowed spotlight, with skinned figures.
 * A stand-in for the real renderer, just good enough to give post honest HDR light, depth, shadow map and distortion.
 */
import {
  AddEquation, BufferAttribute, BufferGeometry, Camera, CustomBlending, DepthTexture, FloatType, GLSL3, HalfFloatType, LessEqualCompare, LinearFilter,
  LinearMipmapLinearFilter, Matrix4, Mesh, NoBlending, OneFactor, PerspectiveCamera, Quaternion, RawShaderMaterial, RGBAFormat, Scene, Sphere, SphereGeometry,
  UnsignedIntType, Vector2, Vector3, Vector4, WebGLRenderTarget, type BufferAttribute as Attr, type IUniform, type Texture, type WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { KeyLight, LevelLight, Vec3Tuple } from '../src/core/contracts';
import rig from '../content/rig.json';

type V3 = Vec3Tuple;
const MAX_L = 20;

/* ------------------------------------------------------------------ geometry: boxes with shader-rounded edges */
class Soup {
  p: number[] = []; n: number[] = []; l: number[] = []; h: number[] = []; c: number[] = []; m: number[] = []; i: number[] = [];
  /** kind: 0 concrete, 1 asphalt, 2 painted metal, 3 tiles, 4 glowing, 5 shutter */
  box(c: V3, h: V3, rgb: V3, kind: number, glow = 1, rot?: Quaternion): void {
    const F: [V3, V3, V3][] = [[[1, 0, 0], [0, 0, -1], [0, 1, 0]], [[-1, 0, 0], [0, 0, 1], [0, 1, 0]], [[0, 1, 0], [1, 0, 0], [0, 0, -1]], [[0, -1, 0], [1, 0, 0], [0, 0, 1]], [[0, 0, 1], [1, 0, 0], [0, 1, 0]], [[0, 0, -1], [-1, 0, 0], [0, 1, 0]]];
    const v = new Vector3();
    for (const [n, a, b] of F) {
      const k = this.p.length / 3;
      for (const [s, t] of [[-1, -1], [1, -1], [1, 1], [-1, 1]] as const) {
        const q = [0, 1, 2].map((j) => (n[j]! + a[j]! * s + b[j]! * t) * h[j]!) as V3;
        v.set(...q);
        if (rot) v.applyQuaternion(rot);
        this.p.push(c[0] + v.x, c[1] + v.y, c[2] + v.z);
        v.set(...n);
        if (rot) v.applyQuaternion(rot);
        this.n.push(v.x, v.y, v.z);
        this.l.push(...q);
        this.h.push(...h);
        this.c.push(...rgb);
        this.m.push(kind, glow);
      }
      this.i.push(k, k + 1, k + 2, k, k + 2, k + 3);
    }
  }
  ball(c: V3, r: V3, rgb: V3, glow: number): void {
    const g = new SphereGeometry(1, 20, 14);
    const P = g.getAttribute('position') as Attr;
    const k = this.p.length / 3;
    for (let j = 0; j < P.count; j++) {
      const [x, y, z] = [P.getX(j), P.getY(j), P.getZ(j)];
      this.p.push(c[0] + x * r[0], c[1] + y * r[1], c[2] + z * r[2]);
      this.n.push(x, y, z);
      this.l.push(x, y, z);
      this.h.push(9, 9, 9);
      this.c.push(...rgb);
      this.m.push(6, glow);
    }
    for (const j of g.index!.array) this.i.push(k + j);
  }
  build(): BufferGeometry {
    const g = new BufferGeometry();
    const f = (n: string, a: number[], k: number): void => void g.setAttribute(n, new BufferAttribute(new Float32Array(a), k));
    f('position', this.p, 3); f('normal', this.n, 3); f('aLocal', this.l, 3); f('aHalf', this.h, 3); f('aColor', this.c, 3); f('aMat', this.m, 2);
    g.setIndex(this.i);
    return g;
  }
}

/* ------------------------------------------------------------------ shaders */
const VS = (skinned: boolean, depth: boolean): string => /* glsl */ `
in vec3 position; in vec3 normal;
${skinned ? 'in vec4 skinIndex; in vec4 skinWeight; uniform mat4 uBones[22];' : 'in vec3 aLocal; in vec3 aHalf; in vec3 aColor; in vec2 aMat;'}
uniform mat4 uVP;
out vec3 vP; out vec3 vN; out vec3 vL; out vec3 vH; out vec3 vC; out vec2 vM;
void main() {
  vec3 p = position, n = normal;
${skinned ? `  mat4 B = uBones[int(skinIndex.x)] * skinWeight.x + uBones[int(skinIndex.y)] * skinWeight.y + uBones[int(skinIndex.z)] * skinWeight.z + uBones[int(skinIndex.w)] * skinWeight.w;
  p = (B * vec4(p, 1.0)).xyz; n = mat3(B) * n; vL = position; vH = vec3(9.0); vC = vec3(0.0); vM = vec2(7.0, 0.0);` : '  vL = aLocal; vH = aHalf; vC = aColor; vM = aMat;'}
  vP = p; vN = n;
  gl_Position = uVP * vec4(p, 1.0);
${depth ? '' : ''}}`;
const FS_DEPTH = 'precision highp float; out vec4 o; void main(){ o = vec4(1.0); }';
const FS = (skinned: boolean, mirror: boolean): string => /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler2DShadow;
in vec3 vP; in vec3 vN; in vec3 vL; in vec3 vH; in vec3 vC; in vec2 vM;
out vec4 o;
uniform vec3 uEye; uniform float uT; uniform vec2 uRes;
uniform int uN; uniform vec4 uLP[${MAX_L}]; uniform vec4 uLD[${MAX_L}]; uniform vec4 uLC[${MAX_L}];
uniform vec4 uKP; uniform vec4 uKD; uniform vec3 uKC; uniform mat4 uKM; uniform sampler2DShadow tKey; uniform sampler2D tMirror;
uniform vec4 uTint; // figure: rgb accent, a = 1 for the Runner
uniform vec3 uAmb; uniform float uMark;
float h1(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(h1(i), h1(i+vec2(1,0)), f.x), mix(h1(i+vec2(0,1)), h1(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 p){ return vn(p)*0.5 + vn(p*2.03+7.1)*0.27 + vn(p*4.1+3.3)*0.15 + vn(p*8.3)*0.08; }
void main() {
  if (${mirror ? 'vP.y < -0.02 || (vM.x > 0.5 && vM.x < 1.5)' : 'false'}) discard;
  vec3 N = normalize(vN), V = normalize(uEye - vP);
  float kind = vM.x;
  vec3 alb = vC, emi = vec3(0.0); float rough = 0.5, metal = 0.0, wet = 0.0;
  vec3 e = max(abs(vL) - (vH - 0.018), 0.0);
  if (kind < 5.5 && dot(e, e) > 0.0) N = normalize(N + (N * 0.0 + sign(vL) * e / 0.018) * 0.55);
  vec2 uv = abs(N.y) > 0.6 ? vP.xz : abs(N.x) > 0.6 ? vP.zy : vP.xy;
  if (kind < 0.5) {
    float n = fbm(uv * 1.7), s = fbm(vec2(uv.x * 3.0, uv.y * 0.35));
    vec2 pn = abs(fract(uv / vec2(1.6, 1.2)) - 0.5); float seam = smoothstep(0.492, 0.5, max(pn.x, pn.y));
    alb *= (0.55 + 0.7 * n) * mix(1.0, 0.35, seam) * mix(0.55, 1.0, smoothstep(0.2, 0.62, s));
    rough = mix(0.62, 0.22, smoothstep(0.5, 0.3, s)); wet = smoothstep(0.5, 0.3, s);
  } else if (kind < 1.5) {
    float pud = smoothstep(0.46, 0.56, fbm(uv * 0.55 + 3.0) + 0.1 * vn(uv * 3.0));
    float g = vn(uv * 34.0), g2 = vn(uv * 71.0);
    alb *= mix(0.75 + 0.5 * g, 0.45, pud); rough = mix(0.34 + 0.2 * g2, 0.035, pud); wet = pud;
    vec2 bump = (vec2(vn(uv * 34.0 + 0.4), vn(uv * 34.0 + 9.0)) - 0.5) * 0.3 * (1.0 - pud);
    vec2 cell = floor(uv * 3.0), f = fract(uv * 3.0) - 0.5; float ph = h1(cell), age = fract(uT * 1.1 + ph), d = length(f - (vec2(h1(cell + 3.0), h1(cell + 5.0)) - 0.5) * 0.5);
    bump += normalize(f + 1e-4) * sin((d - age * 0.45) * 60.0) * smoothstep(0.1, 0.0, abs(d - age * 0.45)) * (1.0 - age) * 0.16;
    N = normalize(N + vec3(bump.x, 0.0, bump.y));
  } else if (kind < 2.5) { rough = 0.3 + 0.3 * fbm(uv * 5.0); metal = 0.25; alb *= 0.7 + 0.5 * fbm(uv * 3.0); }
  else if (kind < 3.5) {
    vec2 t = uv / vec2(0.2, 0.1); t.x += 0.5 * mod(floor(t.y), 2.0); vec2 f = abs(fract(t) - 0.5); float gr = smoothstep(0.43, 0.48, max(f.x * 1.0, f.y - 0.02 + 0.02));
    alb *= mix(0.7 + 0.5 * h1(floor(t)), 0.3, gr); rough = mix(0.2, 0.7, gr); N = normalize(N + 0.05 * vec3(h1(floor(t)) - 0.5, h1(floor(t) + 2.0) - 0.5, 0.0));
  } else if (kind < 4.5) { emi = vC * vM.y; alb = vec3(0.02); }
  else if (kind < 5.5) { N = normalize(N + vec3(0.0, 0.55 * cos(vP.y * 42.0), 0.0)); rough = 0.38; metal = 0.35; alb *= 0.6 + 0.6 * fbm(uv * vec2(1.0, 4.0)); }
  else if (kind < 6.5) { float f = max(dot(N, V), 0.0); float rib = 0.75 + 0.25 * cos(vL.y * 26.0); emi = vC * vM.y * (0.35 + 0.65 * f) * rib * (0.75 + 0.5 * vn(vec2(atan(vL.x, vL.z) * 3.0, vL.y * 3.0))); alb = vC * 0.2; }
  else {
    bool hero = uTint.a > 0.5;
    float y = vL.y, ax = abs(vL.x);
    alb = hero ? vec3(0.8, 0.81, 0.84) : vec3(0.035, 0.036, 0.045);
    rough = hero ? 0.32 : 0.42;
    if (hero && y < 0.62) { alb = vec3(0.05); rough = 0.3; }
    if (y > 1.56) { alb = hero ? vec3(0.09, 0.07, 0.07) : vec3(0.03); rough = 0.38; }
    float band = smoothstep(0.014, 0.008, abs(y - (hero ? 1.12 : 1.33))) * step(ax, 0.2) + smoothstep(0.014, 0.009, abs(ax - 0.36)) * step(1.2, y);
    float visor = hero ? 0.0 : smoothstep(0.022, 0.014, abs(y - 1.655)) * step(0.06, vL.z);
    emi = uTint.rgb * (band * (hero ? 2.5 : 9.0) + visor * 12.0);
  }
  if (wet > 0.0 && kind < 0.5) alb *= 0.6;
  vec3 F0 = mix(vec3(0.04), alb, metal), dif = alb * (1.0 - metal), L = vec3(0.0);
  float a = max(rough * rough, 0.002), nv = max(dot(N, V), 0.02);
  vec3 R = reflect(-V, N);
  L += dif * uAmb * (0.7 + 0.3 * N.y);
  for (int i = 0; i < uN; i++) {
    vec3 c = uLP[i].xyz, H = uLD[i].xyz; float rad = uLP[i].w, hl = length(H);
    vec3 U = hl > 0.001 ? H / hl : vec3(0, 1, 0);
    float v = clamp(dot(vP - c, U), -hl, hl);
    vec3 l = c + U * v - vP; float d2 = dot(l, l), d = sqrt(d2); l /= d;
    float w = max(1.0 - (d2 * d2) / (rad * rad * rad * rad), 0.0); w *= w; if (w <= 0.0) continue;
    float s = dot(vP - c, U), ang = hl > 0.001 ? (atan((hl - s) / d) + atan((hl + s) / d)) / max(2.0 * hl, 0.6) : 1.0 / max(d, 0.15);
    vec3 E = uLC[i].rgb * w * ang / max(d, 0.12);
    float cone = 1.0; if (uLD[i].w > 0.0) { cone = 0.0; }
    L += dif * E * max(dot(N, l), 0.0) * 0.32;
    // Representative point on the tube for the reflection.
    vec3 q = c - vP; float ru = dot(R, U), rq = dot(R, q), t = hl > 0.001 ? clamp((ru * rq - dot(q, U)) / max(1.0 - ru * ru, 0.02), -hl, hl) : 0.0;
    vec3 sl = q + U * t; float sd = length(sl); sl /= sd; vec3 Hh = normalize(sl + V);
    float nl = max(dot(N, sl), 0.0), nh = max(dot(N, Hh), 0.0), a2 = clamp(a + 0.04 / sd, 0.0, 1.0); float aa = a2 * a2, dn = nh * nh * (aa - 1.0) + 1.0;
    float D = aa / (3.1416 * dn * dn) * (a * a) / aa * (a / a2), k = a * 0.5, G = 0.25 / ((nl * (1.0 - k) + k) * (nv * (1.0 - k) + k) + 0.05);
    L += E * D * G * nl * (F0 + (1.0 - F0) * pow(1.0 - max(dot(V, Hh), 0.0), 5.0)) * 0.35;
  }
  { // key spotlight with its shadow map
    vec3 l = uKP.xyz - vP; float d2 = dot(l, l); l *= inversesqrt(d2);
    float cs = smoothstep(uKD.w, mix(uKD.w, 1.0, 0.3), dot(-l, uKD.xyz)), w = max(1.0 - d2 / (uKP.w * uKP.w), 0.0);
    if (cs > 0.0) {
      vec4 s = uKM * vec4(vP + N * 0.03, 1.0); s.xyz /= s.w; float sh = 0.0; vec2 t = vec2(1.2 / 1024.0);
      for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) sh += texture(tKey, vec3(s.xy + vec2(x, y) * t, s.z - 0.0008));
      vec3 E = uKC * cs * w * w / d2 * sh / 9.0, Hh = normalize(l + V); float nl = max(dot(N, l), 0.0), nh = max(dot(N, Hh), 0.0), dn = nh * nh * (a * a - 1.0) + 1.0;
      L += dif * E * nl * 0.32 + E * nl * a * a / (3.1416 * dn * dn) * 0.25 / (nl * nv + a * 0.5 + 0.05) * (F0 + (1.0 - F0) * pow(1.0 - max(dot(V, Hh), 0.0), 5.0)) * 0.3;
    }
  }
${mirror ? '' : `  if (kind > 0.5 && kind < 1.5) {
    vec2 su = gl_FragCoord.xy / uRes + N.xz * vec2(0.09, 0.22) * (0.4 + 0.6 * wet);
    float fr = 0.03 + 0.97 * pow(1.0 - nv, 5.0), lod = mix(4.2, 0.6, wet);
    vec3 m = textureLod(tMirror, vec2(su.x, su.y), lod).rgb * 0.6 + textureLod(tMirror, vec2(su.x, su.y - 0.03 * (1.0 - wet)), lod + 1.0).rgb * 0.4;
    L += m * fr * mix(0.55, 1.0, wet);
  }`}
  o = vec4(L + emi, kind > 6.5 && uTint.a < 0.5 ? uMark : 1.0); // alpha 0 marks foes, as the real renderer may
}`;
const FS_COPY = 'precision highp float; precision highp sampler2D; in vec2 vUv; uniform sampler2D tSrc; out vec4 o; void main(){ o = texture(tSrc, vUv); }';
const VS_FULL = 'in vec2 position; out vec2 vUv; void main(){ vUv = position*.5+.5; gl_Position = vec4(position,0.,1.); }';
/** Bullet wakes (screen-space capsules that push the picture aside) and a patch of heat haze. */
const FS_WAKE = /* glsl */ `precision highp float; precision highp sampler2D; in vec2 vUv; out vec4 o; uniform vec4 uSeg[6]; uniform vec4 uW[6]; uniform int uCount; uniform float uAspect; uniform vec4 uHeat; uniform float uT;
void main(){ vec2 off = vec2(0.0); vec2 p = vUv * vec2(uAspect, 1.0);
  for (int i=0;i<uCount;i++){ vec2 a=uSeg[i].xy*vec2(uAspect,1.0), b=uSeg[i].zw*vec2(uAspect,1.0), d=b-a; float t=clamp(dot(p-a,d)/dot(d,d),0.0,1.0); vec2 n=p-(a+d*t); float w=mix(uW[i].x,uW[i].y,t), r=length(n)/w;
    if(r<1.0){ float k=(1.0-r*r); off += normalize(n+1e-5)*k*k*sin(r*3.1416)*w*uW[i].z*mix(1.0,0.15,t) + normalize(d)*0.0; } }
  if(uHeat.w>0.0){ vec2 q=(vUv-uHeat.xy)/uHeat.z; float k=exp(-dot(q,q)*2.0)*uHeat.w; off += vec2(sin(vUv.y*90.0-uT*9.0+sin(vUv.x*60.0)*2.0), cos(vUv.x*70.0+uT*7.0))*k*0.0035; }
  o = vec4(off/vec2(uAspect,1.0),0.0,1.0); }`;
const VS_RAIN = /* glsl */ `in vec3 position; uniform mat4 uVP; uniform vec3 uEye; uniform float uT; uniform float uLen; out float vA; out float vZ; out vec2 vQ;
float h(float n){ return fract(sin(n*127.1)*43758.5453); }
void main(){ float id=position.z; vec3 b=vec3(h(id)*14.0-7.0, 0.0, h(id+0.37)*22.0-3.0); float sp=8.5+2.0*h(id+0.7); b.y=mod(h(id+0.11)*9.0-uT*sp,9.0); vec3 up=normalize(vec3(0.06,1.0,0.02)); vec3 v=normalize(b-uEye), s=normalize(cross(v,up));
  vec3 p=b+up*position.y*uLen+s*position.x*0.0035; vA=smoothstep(0.8,2.5,distance(b,uEye))*(0.5+0.5*h(id+0.9)); vQ=position.xy; gl_Position=uVP*vec4(p,1.0); vZ=gl_Position.w; }`;
const FS_RAIN = /* glsl */ `precision highp float; precision highp sampler2D; in float vA; in float vZ; in vec2 vQ; out vec4 o; uniform sampler2D tDepth; uniform vec2 uLin; uniform vec2 uRes; uniform float uGain;
void main(){ float d=uLin.x/(2.0*texture(tDepth,gl_FragCoord.xy/uRes).r-1.0+uLin.y); if(vZ>d) discard; o=vec4(vec3(0.55,0.7,1.0)*vA*uGain*(1.0-abs(vQ.x))*smoothstep(-1.0,0.6,vQ.y),1.0); }`;

/* ------------------------------------------------------------------ figures */
interface Clip { name: string; frames: number; fps: number; dur: number; loop: boolean; off: number }
export interface Figure {
  clip: string; time: number; rate: number;
  pos: Vector3; yaw: number; tilt: number; lift: number;
  tint: V3; hero: boolean; visible: boolean;
}
const heads = rig.bones.map((b) => new Vector3(...(b.head as V3)));
const parents = rig.bones.map((b) => b.parent);
const offs = heads.map((h, i) => (parents[i]! < 0 ? h.clone() : h.clone().sub(heads[parents[i]!]!)));

export interface AlleyState {
  lights: LevelLight[];
  groups: Vector3[];
  key: KeyLight;
  time: number;
  slow: number;
  rain: number;
  wakes: { a: Vector3; b: Vector3; w0: number; w1: number; bend: number }[];
  heat: { pos: Vector3; size: number; amount: number };
}

export class Alley {
  readonly figures: Figure[] = [];
  readonly keyMatrix = new Float32Array(16);
  readonly keyMap: DepthTexture;
  readonly depth = new DepthTexture(1, 1);
  main!: WebGLRenderTarget;
  resolved!: WebGLRenderTarget;
  distort!: WebGLRenderTarget;
  private mirror!: WebGLRenderTarget;
  private readonly shadow: WebGLRenderTarget;
  private readonly scene = new Scene();
  private readonly meshes: Mesh[] = [];
  private readonly figs: Mesh[] = [];
  private readonly full: Mesh;
  private readonly rain: Mesh;
  private readonly fullCam = new Camera();
  private readonly keyCam = new PerspectiveCamera();
  private readonly U: Record<string, IUniform>;
  private readonly mats: Record<string, RawShaderMaterial> = {};
  private bodyGeo!: BufferGeometry;
  private clips = new Map<string, Clip>();
  private bin!: ArrayBuffer;

  constructor(private readonly gl: WebGLRenderer) {
    const sh = 1024;
    this.keyMap = new DepthTexture(sh, sh, UnsignedIntType);
    this.keyMap.compareFunction = LessEqualCompare;
    this.keyMap.minFilter = this.keyMap.magFilter = LinearFilter;
    this.shadow = new WebGLRenderTarget(sh, sh, { depthTexture: this.keyMap });
    const v4 = (n: number): Vector4[] => Array.from({ length: n }, () => new Vector4());
    this.U = {
      uVP: { value: new Matrix4() }, uEye: { value: new Vector3() }, uT: { value: 0 }, uRes: { value: new Vector2() }, uN: { value: 0 }, uLP: { value: v4(MAX_L) }, uLD: { value: v4(MAX_L) }, uLC: { value: v4(MAX_L) },
      uKP: { value: new Vector4() }, uKD: { value: new Vector4() }, uKC: { value: new Vector3() }, uKM: { value: new Matrix4() }, tKey: { value: this.keyMap }, tMirror: { value: null }, uAmb: { value: new Vector3(0.03, 0.032, 0.05) },
      uMark: { value: 1 }, uBones: { value: null }, uTint: { value: new Vector4() }, tDepth: { value: this.depth }, uLin: { value: new Vector2() }, uLen: { value: 0.2 }, uGain: { value: 0.1 },
      uSeg: { value: v4(6) }, uW: { value: v4(6) }, uCount: { value: 0 }, uAspect: { value: 1 }, uHeat: { value: new Vector4() }, tSrc: { value: null },
    };
    const mk = (n: string, vs: string, fs: string, o: object = {}): RawShaderMaterial => (this.mats[n] = new RawShaderMaterial({ name: `lab.${n}`, glslVersion: GLSL3, vertexShader: vs, fragmentShader: fs, uniforms: this.U, blending: NoBlending, ...o }));
    mk('static', VS(false, false), FS(false, false)); mk('skin', VS(true, false), FS(true, false)); mk('staticM', VS(false, false), FS(false, true)); mk('skinM', VS(true, false), FS(true, true));
    mk('staticD', VS(false, true), FS_DEPTH); mk('skinD', VS(true, true), FS_DEPTH);
    const flat = { depthTest: false, depthWrite: false };
    mk('copy', VS_FULL, FS_COPY, flat); mk('wake', VS_FULL, FS_WAKE, flat);
    mk('rain', VS_RAIN, FS_RAIN, { ...flat, blending: CustomBlending, blendEquation: AddEquation, blendSrc: OneFactor, blendDst: OneFactor, transparent: true });
    const tri = new BufferGeometry();
    tri.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 3, -1, -1, 3]), 2));
    tri.boundingSphere = new Sphere(new Vector3(), 4);
    this.full = new Mesh(tri, this.mats.copy);
    this.full.frustumCulled = false;
    const rp: number[] = [];
    for (let i = 0; i < 900; i++) for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]] as const) rp.push(x, y, i);
    const rg = new BufferGeometry();
    rg.setAttribute('position', new BufferAttribute(new Float32Array(rp), 3));
    this.rain = new Mesh(rg, this.mats.rain);
    this.rain.frustumCulled = false;
    this.fullCam.matrixWorldAutoUpdate = false;
  }

  async load(): Promise<void> {
    const [gltf, meta, bin] = await Promise.all([
      new GLTFLoader().loadAsync('/assets/characters/mannequin.glb'),
      fetch('/assets/anim/clips.json').then((r) => r.json()) as Promise<{ clips: Clip[] }>,
      fetch('/assets/anim/clips.bin').then((r) => r.arrayBuffer()),
    ]);
    gltf.scene.traverse((o) => { if ((o as Mesh).isMesh) this.bodyGeo = (o as Mesh).geometry; });
    for (const c of meta.clips) if (!this.clips.has(c.name) || c.name !== 'A_TPose') this.clips.set(c.name, c);
    this.bin = bin;
  }

  setStatic(s: Soup): void {
    const m = new Mesh(s.build(), this.mats.static);
    m.frustumCulled = false;
    this.meshes.push(m);
    this.scene.add(m);
  }

  addFigure(f: Partial<Omit<Figure, 'pos'>> & { clip: string; pos: V3 }): Figure {
    const fig: Figure = { time: 0, rate: 1, yaw: Math.PI, tilt: 0, lift: 0, tint: [1, 0, 0.1], hero: false, visible: true, ...f, pos: new Vector3(...f.pos) };
    const m = new Mesh(this.bodyGeo, this.mats.skin);
    m.frustumCulled = false;
    const bones = Array.from({ length: 22 }, () => new Matrix4());
    const tint = new Vector4(...fig.tint, fig.hero ? 1 : 0);
    m.onBeforeRender = (_r, _s, _c, _g, mat) => {
      const x = mat as RawShaderMaterial;
      this.U.uBones!.value = bones;
      this.U.uTint!.value = tint;
      x.uniformsNeedUpdate = true;
    };
    m.userData.bones = bones;
    this.figures.push(fig);
    this.figs.push(m);
    this.scene.add(m);
    return fig;
  }

  resize(w: number, h: number): void {
    for (const t of [this.main, this.resolved, this.distort, this.mirror]) t?.dispose();
    const o = { type: HalfFloatType, format: RGBAFormat, minFilter: LinearFilter, magFilter: LinearFilter };
    this.depth.image.width = w;
    this.depth.image.height = h;
    this.depth.type = FloatType;
    this.depth.needsUpdate = true;
    this.main = new WebGLRenderTarget(w, h, { ...o, samples: 4, depthTexture: this.depth });
    this.resolved = new WebGLRenderTarget(w, h, { ...o, depthBuffer: false });
    this.distort = new WebGLRenderTarget(Math.ceil(w / 2), Math.ceil(h / 2), { ...o, depthBuffer: false });
    this.mirror = new WebGLRenderTarget(Math.ceil(w / 2), Math.ceil(h / 2), { ...o, generateMipmaps: true, minFilter: LinearMipmapLinearFilter });
    this.U.uRes!.value.set(w, h);
    this.U.uAspect!.value = w / h;
  }

  advance(worldDt: number, heroDt: number): void {
    for (const f of this.figures) f.time += (f.hero ? heroDt : worldDt) * f.rate;
  }

  private pose(f: Figure, out: Matrix4[]): void {
    const c = this.clips.get(f.clip);
    if (!c) throw new Error(`no clip ${f.clip}`);
    const t = c.loop ? ((f.time % c.dur) + c.dur) % c.dur : Math.min(f.time, c.dur - 1e-3);
    const x = t * c.fps;
    const i0 = Math.min(c.frames - 1, Math.floor(x));
    const i1 = Math.min(c.frames - 1, i0 + 1);
    const k = x - i0;
    const hip = new Float32Array(this.bin, c.off, c.frames * 3);
    const rot = new Int16Array(this.bin, c.off + c.frames * 12, c.frames * 88);
    const base = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), f.yaw).multiply(new Quaternion().setFromAxisAngle(new Vector3(1, 0, 0), f.tilt));
    const Q: Quaternion[] = [];
    const P: Vector3[] = [];
    const a = new Quaternion();
    const b = new Quaternion();
    for (let j = 0; j < 22; j++) {
      const o0 = (i0 * 22 + j) * 4;
      const o1 = (i1 * 22 + j) * 4;
      a.set(rot[o0]!, rot[o0 + 1]!, rot[o0 + 2]!, rot[o0 + 3]!).normalize();
      b.set(rot[o1]!, rot[o1 + 1]!, rot[o1 + 2]!, rot[o1 + 3]!).normalize();
      a.slerp(b, k);
      const p = parents[j]!;
      if (p < 0) {
        const h = new Vector3(hip[i0 * 3]! * (1 - k) + hip[i1 * 3]! * k, hip[i0 * 3 + 1]! * (1 - k) + hip[i1 * 3 + 1]! * k, hip[i0 * 3 + 2]! * (1 - k) + hip[i1 * 3 + 2]! * k);
        h.y -= 0.92;
        h.applyQuaternion(base);
        h.y += 0.92;
        Q.push(base.clone().multiply(a));
        P.push(h.add(f.pos).add(new Vector3(0, f.lift, 0)));
      } else {
        P.push(offs[j]!.clone().applyQuaternion(Q[p]!).add(P[p]!));
        Q.push(Q[p]!.clone().multiply(a));
      }
      out[j]!.compose(P[j]!, Q[j]!, new Vector3(1, 1, 1)).multiply(new Matrix4().makeTranslation(-heads[j]!.x, -heads[j]!.y, -heads[j]!.z));
    }
  }

  private use(kind: '' | 'M' | 'D'): void {
    for (const m of this.meshes) m.material = this.mats[`static${kind}`]!;
    this.figs.forEach((m, i) => { m.material = this.mats[`skin${kind}`]!; m.visible = this.figures[i]!.visible; });
  }

  private pass(mat: string, target: WebGLRenderTarget, clear: boolean, mesh = this.full): void {
    mesh.material = this.mats[mat]!;
    this.gl.autoClear = clear;
    this.gl.setRenderTarget(target);
    this.gl.render(mesh, this.fullCam);
  }

  /** Everything up to the resolved HDR picture, its depth, the shadow map and the distortion buffer. */
  render(cam: PerspectiveCamera, s: AlleyState): void {
    const { gl, U } = this;
    this.figures.forEach((f, i) => this.pose(f, this.figs[i]!.userData.bones as Matrix4[]));
    U.uT!.value = s.time;
    // key light
    const k = s.key;
    const kc = this.keyCam;
    kc.fov = (k.angle * 2 * 180) / Math.PI + 1;
    kc.aspect = 1; kc.near = 0.5; kc.far = k.range;
    kc.position.set(...k.pos);
    kc.up.set(0, 0, 1);
    kc.lookAt(...k.target);
    kc.updateMatrixWorld(true);
    kc.updateProjectionMatrix();
    const vp = U.uVP!.value as Matrix4;
    vp.multiplyMatrices(kc.projectionMatrix, kc.matrixWorldInverse);
    const bias = new Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
    (U.uKM!.value as Matrix4).multiplyMatrices(bias, vp).toArray(this.keyMatrix);
    const kd = new Vector3(...k.target).sub(kc.position).normalize();
    U.uKP!.value.set(...k.pos, k.range);
    U.uKD!.value.set(kd.x, kd.y, kd.z, Math.cos(k.angle));
    U.uKC!.value.set(k.color[0] * k.intensity, k.color[1] * k.intensity, k.color[2] * k.intensity);
    s.lights.slice(0, MAX_L).forEach((l, i) => {
      const g = l.group >= 0 ? s.groups[l.group]! : null;
      U.uLP!.value[i].set(...l.pos, l.range);
      U.uLD!.value[i].set(...(l.type === 'tube' ? l.dir ?? [0, 0, 0] : [0, 0, 0]), 0);
      if (g) U.uLC!.value[i].set(g.x * l.intensity, g.y * l.intensity, g.z * l.intensity, 0);
      else U.uLC!.value[i].set(l.color[0] * l.intensity, l.color[1] * l.intensity, l.color[2] * l.intensity, 0);
    });
    U.uN!.value = Math.min(MAX_L, s.lights.length);
    gl.autoClear = true;
    this.use('D');
    gl.setRenderTarget(this.shadow);
    gl.render(this.scene, this.fullCam);
    // mirror
    cam.updateMatrixWorld(true);
    cam.updateProjectionMatrix();
    const flip = new Matrix4().makeScale(1, -1, 1);
    vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse).multiply(flip);
    U.uEye!.value.setFromMatrixPosition(cam.matrixWorld);
    U.uEye!.value.y *= -1;
    U.tMirror!.value = null;
    this.use('M');
    for (const n of ['staticM', 'skinM']) this.mats[n]!.side = 1; // mirrored winding
    gl.setRenderTarget(this.mirror);
    gl.render(this.scene, this.fullCam);
    // main
    vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse);
    U.uEye!.value.setFromMatrixPosition(cam.matrixWorld);
    U.tMirror!.value = this.mirror.texture;
    this.use('');
    gl.setRenderTarget(this.main);
    gl.render(this.scene, this.fullCam);
    U.tSrc!.value = this.main.texture;
    this.pass('copy', this.resolved, true);
    // distortion
    const P = cam.projectionMatrix.elements;
    U.uLin!.value.set(P[14]!, P[10]!);
    const a = new Vector3();
    s.wakes.slice(0, 6).forEach((w, i) => {
      a.copy(w.a).project(cam);
      const b = w.b.clone().project(cam);
      U.uSeg!.value[i].set(a.x * 0.5 + 0.5, a.y * 0.5 + 0.5, b.x * 0.5 + 0.5, b.y * 0.5 + 0.5);
      const za = Math.max(0.3, w.a.distanceTo(cam.position)), zb = Math.max(0.3, w.b.distanceTo(cam.position));
      U.uW!.value[i].set((w.w0 * P[5]! * 0.5) / za, (w.w1 * P[5]! * 0.5) / zb, w.bend, 0);
    });
    U.uCount!.value = Math.min(6, s.wakes.length);
    a.copy(s.heat.pos).project(cam);
    U.uHeat!.value.set(a.x * 0.5 + 0.5, a.y * 0.5 + 0.5, s.heat.size, a.z < 1 ? s.heat.amount : 0);
    this.pass('wake', this.distort, true);
  }

  /** Somebody else's picture instead of ours. */
  copy(src: Texture): void {
    this.U.tSrc!.value = src;
    this.pass('copy', this.resolved, true);
  }

  /** Particles stand-in, drawn over the haze: rain. */
  effects(s: AlleyState): void {
    if (s.rain <= 0) return;
    this.U.uLen!.value = 0.16 * (1 - 0.7 * s.slow);
    this.U.uGain!.value = 0.11 * s.rain * (1 + 1.2 * s.slow);
    this.pass('rain', this.resolved, false, this.rain);
  }

  /** Write the foe mask into alpha, or not. */
  mark(on: boolean): void {
    this.U.uMark!.value = on ? 0 : 1;
  }

  get distortTexture(): Texture {
    return this.distort.texture;
  }
}
export { Soup };
