/**
 * The physical body under the 22-bone rig: 14 parts, their shapes, masses and joints, read from content/physics.json
 * and content/rig.json. Only left limbs are authored; right ones are mirrored here. All numbers are bind-pose (T-pose)
 * model space, where every bone rotation is identity, so a part's rotation is simply its bone's rotation.
 */
import tuning from '../../content/physics.json';
import rig from '../../content/rig.json';
import { BONES } from '../core/contracts';
import { qaxis, qfromTo, qmul, RAD } from './vec';

export type Tuning = typeof tuning;
export { tuning };
export type Triple = [number, number, number];

export interface JointDef {
  at: Triple;
  /** Relative rotation (child in parent) at the middle of the allowed range. */
  rest: [number, number, number, number];
  twistAxis: Triple;
  planeAxis: Triple;
  twistMin: number;
  twistMax: number;
  plane: number;
  normal: number;
  torque: number;
  hz: number;
  drag: number;
}
export interface PartDef {
  name: string;
  bone: number;
  parent: number;
  side: -1 | 0 | 1;
  shape: 'box' | 'capsule';
  com: Triple;
  half: Triple; // box half extents (an equivalent box for capsules)
  round: number;
  radius: number;
  halfCyl: number;
  axis: Triple;
  mass: number; // fraction of the whole body
  joint: JointDef | null;
  depth: number;
}

interface RawPart { bone: string; parent?: string; side?: boolean; shape: string; at?: number[]; size?: number[]; round?: number; from?: number[]; to?: number[]; radius?: number; mass: number }
interface RawJoint { at: number[]; rest?: number[]; restDir?: number[]; hinge?: boolean; twistAxis: number[]; planeAxis: number[]; twist: number[]; plane: number; normal: number; torque: number; hz: number; drag: number }

export const HEADS: readonly Triple[] = rig.bones.map((b) => b.head as Triple);
export const PARENTS: readonly number[] = rig.bones.map((b) => b.parent);
export const boneIndex = (name: string): number => (BONES as readonly string[]).indexOf(name);

const mirror = (v: number[], s: number): Triple => [v[0]! * s, v[1]!, v[2]!];

function joint(raw: RawJoint, s: number): JointDef {
  const flip = s < 0;
  const twistAxis = raw.hinge && flip ? ([raw.twistAxis[0]!, -raw.twistAxis[1]!, -raw.twistAxis[2]!] as Triple) : mirror(raw.twistAxis, s);
  const swap = flip && !raw.hinge;
  const rest = [0, 0, 0, 1] as [number, number, number, number];
  if (raw.restDir) {
    const d = mirror(raw.restDir, s), l = Math.hypot(...d);
    qfromTo(rest, 0, twistAxis[0], twistAxis[1], twistAxis[2], d[0] / l, d[1] / l, d[2] / l);
  } else if (raw.rest) {
    const a = [0, 0, 0, 1], b = [0, 0, 0, 1], c = [0, 0, 0, 1];
    qaxis(a, 0, 1, 0, 0, raw.rest[0]! * RAD);
    qaxis(b, 0, 0, 1, 0, raw.rest[1]! * RAD * s);
    qaxis(c, 0, 0, 0, 1, raw.rest[2]! * RAD * s);
    qmul(a, 0, a, 0, b, 0);
    qmul(rest, 0, a, 0, c, 0);
  }
  return {
    at: mirror(raw.at, s), rest, twistAxis, planeAxis: mirror(raw.planeAxis, s),
    twistMin: (swap ? -raw.twist[1]! : raw.twist[0]!) * RAD, twistMax: (swap ? -raw.twist[0]! : raw.twist[1]!) * RAD,
    plane: raw.plane * RAD, normal: raw.normal * RAD, torque: raw.torque, hz: raw.hz, drag: raw.drag,
  };
}

function build(): PartDef[] {
  const out: PartDef[] = [];
  const raws = tuning.parts as unknown as Record<string, RawPart>;
  const joints = tuning.joints as unknown as Record<string, RawJoint>;
  const add = (key: string, raw: RawPart, side: -1 | 0 | 1): void => {
    const tag = side === 0 ? '' : side > 0 ? '_l' : '_r', s = side || 1;
    const parent = raw.parent ? out.findIndex((p) => p.name === raw.parent || p.name === raw.parent + tag) : -1;
    let com: Triple, half: Triple, radius = 0, halfCyl = 0, axis: Triple = [0, 1, 0];
    if (raw.shape === 'capsule') {
      const a = mirror(raw.from!, s), b = mirror(raw.to!, s);
      com = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];
      const d: Triple = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], l = Math.hypot(...d);
      axis = [d[0] / l, d[1] / l, d[2] / l];
      radius = raw.radius!;
      halfCyl = l / 2;
      half = [0, 1, 2].map((i) => radius + Math.abs(axis[i]!) * halfCyl) as Triple;
    } else {
      com = mirror(raw.at!, s);
      half = raw.size as Triple;
    }
    out.push({
      name: key + tag, bone: boneIndex(raw.bone + tag), parent, side, shape: raw.shape as 'box' | 'capsule', com, half,
      round: raw.round ?? 0, radius, halfCyl, axis, mass: raw.mass, joint: joints[key] ? joint(joints[key], s) : null,
      depth: parent < 0 ? 0 : out[parent]!.depth + 1,
    });
  };
  for (const [key, raw] of Object.entries(raws)) if (!raw.side) add(key, raw, 0);
  for (const side of [1, -1] as const) for (const [key, raw] of Object.entries(raws)) if (raw.side) add(key, raw, side);
  const total = out.reduce((n, p) => n + p.mass, 0);
  for (const p of out) p.mass /= total;
  return out;
}

export const PARTS: readonly PartDef[] = build();
export const PART_COUNT = PARTS.length;
export const partIndex = (name: string): number => PARTS.findIndex((p) => p.name === name);

/** Which part carries each bone (bones without a part belong to the nearest one up the chain, or down for the lower spine). */
export const BONE_PART: readonly number[] = BONES.map((name, i) => {
  if (name === 'spine1') return partIndex('abdomen');
  if (name === 'neck') return partIndex('head');
  for (let b = i; b >= 0; b = PARENTS[b]!) {
    const p = PARTS.findIndex((x) => x.bone === b);
    if (p >= 0) return p;
  }
  return 0;
});
/** Limb chains: upper part, lower part, and the bone at the far end of the lower one. */
export const LIMBS: readonly { upper: number; lower: number; end: number; axis: Triple; hinge: Triple }[] = [
  { upper: partIndex('uarm_l'), lower: partIndex('farm_l'), end: boneIndex('hand_l'), axis: [1, 0, 0], hinge: [0, -1, 0] },
  { upper: partIndex('uarm_r'), lower: partIndex('farm_r'), end: boneIndex('hand_r'), axis: [-1, 0, 0], hinge: [0, 1, 0] },
  { upper: partIndex('thigh_l'), lower: partIndex('calf_l'), end: boneIndex('foot_l'), axis: [0, -1, 0], hinge: [1, 0, 0] },
  { upper: partIndex('thigh_r'), lower: partIndex('calf_r'), end: boneIndex('foot_r'), axis: [0, -1, 0], hinge: [1, 0, 0] },
];
