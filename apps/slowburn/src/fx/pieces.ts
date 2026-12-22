/**
 * What props really break into: the piece_* meshes of props.glb with the props' own textures, flown like the rest of the
 * debris. Which prop makes which pieces is its own `breaks` field in props.json, by way of `breaks` in content/fx.json. Two
 * pools, so never more than two draw calls, and none when nothing is broken. Glass props have no pieces: they make shards.
 */
import { BufferAttribute, BufferGeometry, DoubleSide, GLSL3, Mesh, NoBlending, ShaderMaterial, type Object3D, type Texture } from 'three';
import type { RenderApi } from '../core/contracts';
import type { Rng } from '../core/math';
import type { Env } from './env';
import { landing, speedAt } from './flight';
import { FRAG, VERT } from './glsl';
import { Pool, type Layout } from './pool';

const LAYOUT: Layout = [['aP', 4], ['aV', 4], ['aR', 4], ['aB', 4], ['aS', 4]];
const DRAG = 0.15;
const KEEP = 0.5;
const CAPACITY = 48;
const GROUPS = [['plank', 'card'], ['plastic', 'metal', 'stone']];

const VS = VERT + /* glsl */ `
in vec3 normal2;
in vec2 uv2;
in float which;
in vec4 aP; /* birth place and time */
in vec4 aV; /* velocity, life */
in vec4 aR; /* tumble axis, speed */
in vec4 aB; /* first landing, second after it, floor, seed */
in vec4 aS; /* scale, which piece, half thickness, bounce */
out vec3 vP; out vec3 vN; out vec2 vUv;
flat out vec3 vC; flat out vec3 vX; flat out vec3 vY; flat out vec3 vZ;
void main() {
  float age = uNow - aP.w;
  if (age < 0.0 || age >= aV.w || abs(which - aS.y) > 0.5) GONE
  vec3 v; float rest, hops;
  vec3 at = tumble(aP.xyz, aV.xyz, ${DRAG}, 9.81, age, aB.x, aB.y, vec2(aS.w, ${KEEP}), aB.z, v, rest, hops);
  float air = min(age, aB.x), low = max(age - aB.x, 0.0), a = aR.w * (air + low * 0.5 * (1.0 - rest)) + aB.w * 6.2832;
  /* lands on its flat side: turn the tumble into a plain heading as it settles */
  vec4 q = vec4(aR.xyz * sin(a * 0.5), cos(a * 0.5));
  float y = aB.w * 9.0;
  vec4 f = vec4(0.0, sin(y), 0.0, cos(y));
  if (dot(f, q) < 0.0) f = -f;
  q = normalize(mix(q, f, smoothstep(0.0, 0.9, rest)));
  vec3 up = qrot(q, vec3(0.0, 1.0, 0.0));
  float gone = smoothstep(aV.w, aV.w - 0.8, age), k = aS.x * mix(0.15, 1.0, gone);
  at.y = max(at.y, aB.z + aS.z * k + 0.09 * aS.x * sqrt(max(1.0 - up.y * up.y, 0.0)));
  vP = at + qrot(q, position * k);
  vN = qrot(q, normal2);
  vUv = uv2;
  Light l = lightAt(at);
  addFlashes(l, at);
  vC = l.c; vX = l.x; vY = l.y; vZ = l.z;
  gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.0);
}
`;
const FS = FRAG + /* glsl */ `
in vec3 vP; in vec3 vN; in vec2 vUv;
flat in vec3 vC; flat in vec3 vX; flat in vec3 vY; flat in vec3 vZ;
uniform sampler2D tBase;
uniform sampler2D tNr;
uniform sampler2D tMask;
void main() {
  vec3 V = cameraPosition - vP;
  float dist = length(V);
  V /= dist;
  vec3 N = normalize(vN);
  if (dot(N, V) < 0.0) N = -N;
  vec3 alb = texture(tBase, vUv).rgb, mask = texture(tMask, vUv).rgb;
  float rough = clamp(texture(tNr, vUv).b, 0.2, 1.0), metal = mask.r;
  Light l = Light(vC, vX, vY, vZ);
  vec3 kd, ke = keyAt(vP, kd) * 0.7;
  vec3 diff = (shine(l, N) + ke * max(dot(N, kd), 0.0)) * mask.b;
  vec3 R = reflect(-V, N), f0 = mix(vec3(0.04), alb, metal);
  vec3 F = f0 + (max(vec3(1.0 - rough), f0) - f0) * pow(1.0 - max(dot(N, V), 0.0), 5.0);
  vec3 col = alb * diff * (1.0 - metal) + (shine(l, R) * mix(0.35, 1.1, metal) + lamps(vP, R, rough * rough + 0.03)) * F;
  oColor = vec4(toScene(col * fogAt(dist)), 1.0);
}
`;

interface Family {
  pool: Pool;
  /** Its pieces: number in the merged mesh and half thickness. */
  first: number;
  half: number[];
}

/** Merges pieces into one mesh; each vertex knows which piece it belongs to. */
function merge(meshes: Mesh[]): { geo: BufferGeometry; half: number[] } {
  const pos: number[] = [], nor: number[] = [], uv: number[] = [], which: number[] = [], index: number[] = [], half: number[] = [];
  meshes.forEach((m, k) => {
    const g = m.geometry;
    const base = pos.length / 3;
    const p = g.getAttribute('position'), n = g.getAttribute('normal'), t = g.getAttribute('uv');
    let h = 0;
    for (let i = 0; i < p.count; i++) {
      pos.push(p.getX(i), p.getY(i), p.getZ(i));
      nor.push(n.getX(i), n.getY(i), n.getZ(i));
      uv.push(t.getX(i), t.getY(i));
      which.push(k);
      h = Math.max(h, Math.abs(p.getY(i)));
    }
    const ix = g.getIndex();
    for (let i = 0; i < (ix ? ix.count : p.count); i++) index.push(base + (ix ? ix.getX(i) : i));
    half.push(h);
  });
  const geo = new BufferGeometry();
  geo.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  geo.setAttribute('normal2', new BufferAttribute(new Float32Array(nor), 3));
  geo.setAttribute('uv2', new BufferAttribute(new Float32Array(uv), 2));
  geo.setAttribute('which', new BufferAttribute(new Float32Array(which), 1));
  geo.setIndex(index);
  return { geo, half };
}

export class Pieces {
  readonly families = new Map<string, Family>();
  readonly pools: Pool[] = [];

  /** The renderer has already loaded the props: borrow its meshes and textures rather than load them twice. */
  constructor(private readonly env: Env, private readonly rng: Rng, linear: boolean) {
    const pack = (env.render as RenderApi & { propPack?: { scene: Object3D; atlas: { base: Texture; nr: Texture; mask: Texture } | null } | null }).propPack;
    if (!pack?.atlas) return;
    const found = new Map<string, Mesh[]>();
    pack.scene.traverse((o) => {
      const m = /^piece_([a-z]+)_/.exec(o.name);
      if (!m || !(o instanceof Mesh)) return;
      const list = found.get(m[1]!) ?? [];
      list.push(o as Mesh);
      found.set(m[1]!, list);
    });
    if (!found.size) return;
    const mat = new ShaderMaterial({
      glslVersion: GLSL3, name: 'fx-pieces', vertexShader: VS, fragmentShader: FS, defines: linear ? { HDR_LINEAR: 1 } : {},
      uniforms: { ...env.u, tBase: { value: pack.atlas.base }, tNr: { value: pack.atlas.nr }, tMask: { value: pack.atlas.mask } }, blending: NoBlending, side: DoubleSide,
    });
    for (const group of GROUPS) {
      const names = group.filter((n) => found.has(n));
      if (!names.length) continue;
      const { geo, half } = merge(names.flatMap((n) => found.get(n)!));
      const pool = new Pool(geo, CAPACITY, LAYOUT, mat, env.render.scene, 1);
      this.pools.push(pool);
      let first = 0;
      for (const n of names) {
        const count = found.get(n)!.length;
        this.families.set(n, { pool, first, half: half.slice(first, first + count) });
        first += count;
      }
    }
  }

  /** False when there are no such pieces: the caller throws something plainer. */
  emit(family: string, x: number, y: number, z: number, vx: number, vy: number, vz: number, floor: number, wait: number, scale: number): boolean {
    const f = this.families.get(family);
    if (!f) return false;
    const { rng, env } = this;
    const life = rng.range(8, 13);
    const born = env.now + wait;
    const o = f.pool.slot(born + life);
    const a = f.pool.a;
    const k = rng.int(f.half.length);
    const s = scale * rng.range(0.8, 1.2);
    const bounce = family === 'card' ? 0.08 : family === 'metal' ? 0.32 : 0.24;
    const fl = floor + f.half[k]! * s;
    const t1 = landing(y, vy, DRAG, 9.81, fl);
    const t2 = Math.max(landing(fl, Math.abs(speedAt(vy, DRAG, 9.81, t1)) * bounce, DRAG, 9.81, fl), 1e-3);
    a[o] = x; a[o + 1] = y; a[o + 2] = z; a[o + 3] = born;
    a[o + 4] = vx; a[o + 5] = vy; a[o + 6] = vz; a[o + 7] = life;
    let rx = rng.next() - 0.5, ry = rng.next() - 0.5, rz = rng.next() - 0.5;
    const l = Math.hypot(rx, ry, rz) || 1;
    rx /= l; ry /= l; rz /= l;
    a[o + 8] = rx; a[o + 9] = ry; a[o + 10] = rz; a[o + 11] = rng.sign() * rng.range(3, 11) / Math.max(0.5, scale);
    a[o + 12] = t1; a[o + 13] = t2; a[o + 14] = fl - f.half[k]! * s; a[o + 15] = rng.next();
    a[o + 16] = s; a[o + 17] = f.first + k; a[o + 18] = f.half[k]!; a[o + 19] = bounce;
    return true;
  }
}
