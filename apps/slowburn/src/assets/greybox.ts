/**
 * The proving ground: a code-built level in exactly the format the Blender pipeline exports, so every module can be
 * tested before (and without) real art. 28 x 20 m hall, balcony with stairs at the back, columns, low walls, glass.
 */
import { BufferAttribute, BufferGeometry, DataTexture, Group, HalfFloatType, Mesh, MeshBasicMaterial, NearestFilter, RGBAFormat, UnsignedByteType, DataUtils } from 'three';
import type { BoxCollider, LevelData, LoadedLevel, PropDef, Surface, Vec3Tuple } from '../core/contracts';

interface Soup {
  pos: number[]; nor: number[]; uv: number[]; uv1: number[]; col: number[]; mat: number[]; fx: number[]; grp: number[]; neon: number[]; idx: number[];
}
const soup = (): Soup => ({ pos: [], nor: [], uv: [], uv1: [], col: [], mat: [], fx: [], grp: [], neon: [], idx: [] });
const FACES: [Vec3Tuple, Vec3Tuple, Vec3Tuple][] = [
  [[1, 0, 0], [0, 0, -1], [0, 1, 0]], [[-1, 0, 0], [0, 0, 1], [0, 1, 0]],
  [[0, 1, 0], [1, 0, 0], [0, 0, -1]], [[0, -1, 0], [1, 0, 0], [0, 0, 1]],
  [[0, 0, 1], [1, 0, 0], [0, 1, 0]], [[0, 0, -1], [-1, 0, 0], [0, 1, 0]],
];
function box(s: Soup, c: Vec3Tuple, h: Vec3Tuple, rgb: Vec3Tuple, o: { a?: number; mat?: number; fx?: number; grp?: number; neon?: number } = {}): void {
  for (const [n, u, v] of FACES) {
    const b = s.pos.length / 3;
    for (const [su, sv] of [[-1, -1], [1, -1], [1, 1], [-1, 1]] as const) {
      const p = [0, 1, 2].map((i) => c[i]! + n[i]! * h[i]! + u[i]! * su * h[i]! + v[i]! * sv * h[i]!);
      s.pos.push(p[0]!, p[1]!, p[2]!);
      s.nor.push(...n);
      const du = Math.abs(u[0] * p[0]! + u[1] * p[1]! + u[2] * p[2]!) * Math.sign(su);
      const dv = v[0] * p[0]! + v[1] * p[1]! + v[2] * p[2]!;
      s.uv.push(du * 0.5, dv * 0.5);
      s.uv1.push(0.5, 0.5);
      s.col.push(rgb[0], rgb[1], rgb[2], o.a ?? 0);
      s.mat.push(o.mat ?? 0);
      s.fx.push(o.fx ?? 0);
      s.grp.push(o.grp ?? -1);
      s.neon.push(o.neon ?? -1);
    }
    s.idx.push(b, b + 1, b + 2, b, b + 2, b + 3);
  }
}
function mesh(name: string, s: Soup, emit: boolean): Mesh {
  const g = new BufferGeometry();
  const f = (n: string, a: number[], k: number): void => void g.setAttribute(n, new BufferAttribute(new Float32Array(a), k));
  f('position', s.pos, 3); f('normal', s.nor, 3); f('uv', s.uv, 2); f('color', s.col, 4);
  if (emit) { f('_fx', s.fx, 1); f('_grp', s.grp, 1); f('_neon', s.neon, 1); } else { f('uv1', s.uv1, 2); f('_mat', s.mat, 1); }
  g.setIndex(s.idx);
  const m = new Mesh(g, new MeshBasicMaterial({ color: 0x888899 }));
  m.name = name;
  return m;
}

export function greybox(): LoadedLevel {
  const colliders: BoxCollider[] = [];
  const st = soup();
  const em = soup();
  const grey: Vec3Tuple = [0.5, 0.5, 0.55];
  const solid = (c: Vec3Tuple, h: Vec3Tuple, surface: Surface = 'concrete', rgb = grey, wet = 0): void => {
    colliders.push({ c, h, mat: surface });
    box(st, c, h, rgb, { a: wet });
  };
  solid([0, -0.25, 0], [14, 0.25, 10], 'concrete', [0.32, 0.32, 0.36], 1); // floor, wet
  solid([0, 3.5, 10.25], [14, 3.5, 0.25]); solid([0, 3.5, -10.25], [14, 3.5, 0.25]);
  solid([14.25, 3.5, 0], [0.25, 3.5, 10]); solid([-14.25, 3.5, 0], [0.25, 3.5, 10]);
  for (const x of [-7, 7]) for (const z of [-2.5, 3]) solid([x, 3.5, z], [0.45, 3.5, 0.45], 'marble', [0.7, 0.68, 0.72]);
  solid([0, 3.05, 8.25], [14, 0.15, 1.75], 'concrete'); // balcony
  for (let i = 0; i < 16; i++) solid([-13 + 0, 0.1 + i * 0.1, 1.2 + i * 0.32], [1, 0.1 + i * 0.1, 0.16], 'metal', [0.35, 0.36, 0.42]); // stairs, 0.2 m risers
  solid([-3, 0.55, 0.5], [1.6, 0.55, 0.2]); solid([3.4, 0.55, -1], [1.6, 0.55, 0.2]); solid([0, 0.55, 4.6], [2.2, 0.55, 0.2]); solid([10.5, 0.55, 1], [0.2, 0.55, 1.5]);
  const neon = [
    { id: 0, c: [-13.9, 3.2, -3] as Vec3Tuple, h: [0.05, 0.12, 2.4] as Vec3Tuple, rgb: [1, 0.08, 0.62] as Vec3Tuple },
    { id: 1, c: [13.9, 3.2, 2] as Vec3Tuple, h: [0.05, 0.12, 2.6] as Vec3Tuple, rgb: [0.05, 0.85, 1] as Vec3Tuple },
    { id: 2, c: [0, 2.75, 6.45] as Vec3Tuple, h: [6, 0.05, 0.05] as Vec3Tuple, rgb: [1, 0.42, 0.08] as Vec3Tuple },
  ];
  for (const n of neon) box(em, n.c, n.h, n.rgb, { a: 0.35, neon: n.id, grp: n.id });
  const scene = new Group();
  scene.add(mesh('static_hall', st, false), mesh('emit_neon', em, true));
  const enemies = (n: number): { type: 'gunner'; faction: 'kurogane'; spawn: string }[] => Array.from({ length: n }, (_, i) => ({ type: 'gunner', faction: 'kurogane', spawn: `s${i}` }));
  const data: LevelData = {
    id: 'testroom', title: 'Proving Ground', subtitle: 'Greybox',
    bounds: { min: [-14, 0, -10], max: [14, 7, 10] },
    playerStart: { pos: [0, 0, -8], yaw: 0 }, exit: { pos: [0, 0, 9], radius: 1.5 },
    floors: [{ y: 0, min: [-14, -10], max: [14, 10] }],
    groups: [
      { channel: 0, color: [1, 0.08, 0.62], mode: 'flicker', speed: 1, min: 0.25, max: 1 },
      { channel: 1, color: [0.05, 0.85, 1], mode: 'steady', speed: 1, min: 1, max: 1 },
      { channel: 2, color: [1, 0.42, 0.08], mode: 'pulse', speed: 0.5, min: 0.4, max: 1 },
    ],
    lights: neon.map((n) => ({ id: `n${n.id}`, type: 'tube' as const, pos: n.c, dir: n.h, color: n.rgb, intensity: 6, range: 10, group: n.id as 0 | 1 | 2, volumetric: true })),
    keyLight: { type: 'spot', pos: [4, 6.8, -4], target: [-1, 0, 2.5], color: [0.75, 0.85, 1], intensity: 60, angle: 0.62, range: 16, volumetric: 1 },
    lightmap: { base: '', groups: '', size: 4, range: 1, groupRange: 1 },
    probes: { file: '', min: [-14, 0, -10], step: [28, 7, 20], dims: [2, 2, 2] },
    reflectionProbes: [{ pos: [0, 2, 0], min: [-14, 0, -10], max: [14, 7, 10] }],
    fog: { color: [0.02, 0.02, 0.05], density: 0.02, heightBase: 0, heightFalloff: 0.2 },
    exposure: 1, weather: { rain: 0, wind: [0.4, 0.1] }, audio: { ambience: 'lobby', music: 'tower' },
    colliders, hulls: [], gates: [],
    glass: [
      { id: 'g0', pos: [-2, 1.4, 2.4], q: [0, 0, 0, 1], size: [3, 2.6, 0.02], kind: 'window', tint: [0.7, 0.95, 1] },
      { id: 'g1', pos: [2.2, 1.4, 2.4], q: [0, 0, 0, 1], size: [3, 2.6, 0.02], kind: 'window', tint: [0.7, 0.95, 1] },
      { id: 'g2', pos: [5, 3.75, 6.6], q: [0, 0, 0, 1], size: [4, 1.1, 0.02], kind: 'rail', tint: [0.7, 0.95, 1] },
    ],
    props: ([['crate', 5, 0.35, -3], ['crate', 5.8, 0.35, -3.1], ['crate', 5.4, 1.05, -3], ['barrel', -5.5, 0.45, 1.5], ['barrel', 9, 0.45, 5.4], ['chair', -1, 0.45, -3], ['chair', 1.2, 0.45, 3.6]] as const).map(([type, x, y, z]) => ({ type, pos: [x, y, z] as Vec3Tuple, q: [0, 0, 0, 1] as [number, number, number, number] })),
    neon: neon.map((n) => ({ id: n.id, pos: n.c, half: n.h, color: n.rgb })),
    covers: [
      { pos: [-3, 0, 1.1], dir: [0, 0, -1], height: 'low' }, { pos: [3.4, 0, -0.4], dir: [0, 0, -1], height: 'low' }, { pos: [0, 0, 5.2], dir: [0, 0, -1], height: 'low' },
      { pos: [-7, 0, 3.9], dir: [0, 0, -1], height: 'high' }, { pos: [7, 0, 3.9], dir: [0, 0, -1], height: 'high' }, { pos: [7, 0, -1.6], dir: [0, 0, -1], height: 'high' },
    ],
    spawns: [['s0', -4, 0, 6], ['s1', 4, 0, 6], ['s2', 0, 0, 8.5], ['s3', 9, 0, 7], ['s4', -9, 0, 7], ['s5', 2, 3.2, 8.2], ['s6', -3, 3.2, 8.2], ['s7', 12, 0, 4]].map(([id, x, y, z]) => ({ id: id as string, pos: [x, y, z] as Vec3Tuple, yaw: Math.PI })),
    encounters: [{ id: 'e0', title: 'Clear the hall', trigger: { min: [-14, -1, -7.5], max: [14, 3, 10] }, waves: [{ delay: 0, whenLeft: 0, enemies: enemies(4) }, { delay: 14, whenLeft: 1, enemies: enemies(6) }], gates: [], checkpoint: { pos: [0, 0, -8], yaw: 0 } }],
    pickups: [{ kind: 'hornet', pos: [-6, 0, -6] }, { kind: 'loudhailer', pos: [6, 0, -6] }],
    story: [], nav: '',
  };
  const tex = (v: number): DataTexture => {
    const t = new DataTexture(new Uint8Array(4 * 16).fill(v), 4, 4, RGBAFormat, UnsignedByteType);
    t.magFilter = t.minFilter = NearestFilter;
    t.needsUpdate = true;
    return t;
  };
  // Probes: 2x2x2, four half floats (constant, x, y, z) per colour, then the three group scalars. See SPEC "probes.bin".
  const n = 8;
  const half = new Uint16Array(n * 4 * 4);
  const set = (vol: number, i: number, v: number[]): void => v.forEach((x, k) => void (half[(vol * n + i) * 4 + k] = DataUtils.toHalfFloat(x)));
  for (let i = 0; i < n; i++) {
    set(0, i, [0.1, 0, 0.04, 0]); set(1, i, [0.1, 0, 0.04, 0]); set(2, i, [0.14, 0, 0.05, 0]);
    set(3, i, [i % 2 ? 0.02 : 0.2, i % 2 ? 0.2 : 0.02, 0.06, 0]);
  }
  void HalfFloatType;
  return { data, scene, lightmap: tex(110), groupmap: tex(60), probes: half.buffer, nav: new Uint8Array(0) };
}

/** Prop table for the greybox (real props come from public/assets/props/props.json). */
export const greyProps: Record<string, PropDef> = {
  crate: { mesh: 'prop_crate', shape: 'box', half: [0.35, 0.35, 0.35], mass: 14, surface: 'wood', friction: 0.6, restitution: 0.15, hp: 40, breaks: 'planks' },
  barrel: { mesh: 'prop_barrel', shape: 'cylinder', half: [0.29, 0.45, 0.29], mass: 40, surface: 'metal', friction: 0.5, restitution: 0.2, hp: 30, breaks: 'explode', glow: [1, 0.35, 0.05] },
  chair: { mesh: 'prop_chair', shape: 'box', half: [0.22, 0.45, 0.22], mass: 6, surface: 'metal', friction: 0.5, restitution: 0.3, hp: 0, breaks: 'none' },
};
