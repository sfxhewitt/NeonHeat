/**
 * The clip bank: public/assets/anim/clips.{json,bin} (see tools/convert_anims.py) unpacked to floats, sampling, and the
 * gait analysis that lets forward-only cycles be driven at any speed and direction without skating.
 */
import { B, N, OFF, fk } from './rig';
import { qCopy, qMulInvA, qNlerp, qNorm, qRot, qYaw, type F32 } from './quat';

export interface Clip {
  name: string;
  frames: number;
  fps: number;
  dur: number;
  loop: boolean;
  p: F32; // hips, frames x 3
  q: F32; // parent-relative rotations, frames x 22 x 4
}
/** What a walk, run or crouch cycle does to the ground. Phase 0.25 = middle of the left foot's stance, 0.75 = right. */
export interface Gait {
  clip: Clip;
  /** Metres per second at which the planted feet really move back, and metres per cycle. */
  speed: number;
  stride: number;
  /** Clip time (0..1) of each foot's mid-stance, and how long before / after it the toe stays down, in cycles. */
  mid: [number, number];
  before: [number, number];
  after: [number, number];
  /** Mean hips position over the cycle. */
  hips: [number, number, number];
  /** Per frame: toe position (hips-centred x/z, height above the floor) and foot rotation, left then right. */
  toe: F32; // frames x 2 x 3
  foot: F32; // frames x 2 x 4
}
export type GaitId = 'walk' | 'formal' | 'jog' | 'sprint' | 'crouch';
const GAITS: Record<GaitId, string> = { walk: 'Walk_Loop', formal: 'Walk_Formal_Loop', jog: 'Jog_Fwd_Loop', sprint: 'Sprint_Loop', crouch: 'Crouch_Fwd_Loop' };

interface ClipJson {
  clips: { name: string; src: string; frames: number; fps: number; dur: number; loop: boolean; off: number }[];
}
const FEET = [[B.footL, B.toeL], [B.footR, B.toeR]] as const;

export class ClipBank {
  readonly clips = new Map<string, Clip>();
  readonly gaits: Record<GaitId, Gait>;
  constructor(json: ClipJson, bin: ArrayBuffer) {
    for (const c of json.clips) {
      if (this.clips.has(c.name)) continue; // both libraries carry a T pose
      const p = new Float32Array(bin.slice(c.off, c.off + c.frames * 12));
      const raw = new Int16Array(bin.slice(c.off + c.frames * 12, c.off + c.frames * (12 + N * 8)));
      const q = new Float32Array(raw.length);
      for (let i = 0; i < raw.length; i++) q[i] = raw[i]! / 32767;
      for (let i = 0; i < q.length; i += 4) qNorm(q, i);
      this.clips.set(c.name, { name: c.name, frames: c.frames, fps: c.fps, dur: c.dur, loop: c.loop, p, q });
    }
    const g = {} as Record<GaitId, Gait>;
    for (const id of Object.keys(GAITS) as GaitId[]) g[id] = analyse(this.get(GAITS[id]));
    this.gaits = g;
  }
  get(name: string): Clip {
    const c = this.clips.get(name);
    if (!c) throw new Error(`anim: no clip "${name}"`);
    return c;
  }
}

/** Node and tests: hand over the two files. */
export function parseClips(json: unknown, bin: ArrayBuffer | Uint8Array): ClipBank {
  const buf = bin instanceof Uint8Array ? (bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer) : bin;
  return new ClipBank(json as ClipJson, buf);
}
/** `baseUrl` is the folder that holds clips.json and clips.bin (public/assets/anim). */
export async function loadClips(baseUrl: string): Promise<ClipBank> {
  const base = `${baseUrl}${baseUrl === '' || baseUrl.endsWith('/') ? '' : '/'}clips`;
  const [json, bin] = await Promise.all([fetch(`${base}.json`), fetch(`${base}.bin`)]);
  if (!json.ok || !bin.ok) throw new Error(`anim: clips failed to load from ${base}`);
  return new ClipBank((await json.json()) as ClipJson, await bin.arrayBuffer());
}

const F = { a: 0, b: 0, t: 0 };
function at(c: Clip, time: number): void {
  let f = (time / c.dur) * (c.frames - 1);
  if (c.loop) { const m = c.frames - 1; f -= Math.floor(f / m) * m; } else f = Math.min(Math.max(f, 0), c.frames - 1);
  F.a = Math.min(Math.floor(f), c.frames - 1);
  F.b = Math.min(F.a + 1, c.frames - 1);
  F.t = f - F.a;
}
/** Pose at `time` seconds (loops wrap, others hold): rotations into l[0..88), hips into h[0..3). */
export function sample(c: Clip, time: number, l: F32, h: F32): void {
  at(c, time);
  const { a, b, t } = F, oa = a * N * 4, ob = b * N * 4;
  for (let i = 0; i < N * 4; i += 4) qNlerp(l, i, c.q, oa + i, c.q, ob + i, t);
  for (let k = 0; k < 3; k++) h[k] = c.p[a * 3 + k]! * (1 - t) + c.p[b * 3 + k]! * t;
}
/** Add `w` of a pose to running sums (start from zeros, finish with qNorm on each bone). Nearest frames, no slerp: cheap. */
export function accumulate(c: Clip, time: number, w: number, l: F32, h: F32): void {
  at(c, time);
  const { a, b, t } = F, oa = a * N * 4, ob = b * N * 4, wa = w * (1 - t), wb = w * t;
  for (let i = 0; i < N * 4; i += 4) {
    const x = c.q[oa + i]! * wa + c.q[ob + i]! * wb, y = c.q[oa + i + 1]! * wa + c.q[ob + i + 1]! * wb, z = c.q[oa + i + 2]! * wa + c.q[ob + i + 2]! * wb, v = c.q[oa + i + 3]! * wa + c.q[ob + i + 3]! * wb;
    const s = l[i]! * x + l[i + 1]! * y + l[i + 2]! * z + l[i + 3]! * v < 0 ? -1 : 1;
    l[i]! += x * s; l[i + 1]! += y * s; l[i + 2]! += z * s; l[i + 3]! += v * s;
  }
  for (let k = 0; k < 3; k++) h[k]! += c.p[a * 3 + k]! * wa + c.p[b * 3 + k]! * wb;
}

/** Cycle phase (0..1) to the clip's own time (0..1) for one foot: both mid-stances land where the phase says. */
export function gaitTime(g: Gait, phase: number): number {
  const u = phase - 0.25, k = u - Math.floor(u); // 0 at left mid-stance, 0.5 at right
  let d = g.mid[1] - g.mid[0];
  d -= Math.floor(d);
  return g.mid[0] + (k < 0.5 ? k * 2 * d : d + (k - 0.5) * 2 * (1 - d));
}
/** Toe track sample: writes x, y, z to o[oi..] and the foot rotation to q[qi..]. */
export function footTrack(g: Gait, foot: 0 | 1, t01: number, o: F32, oi: number, q: F32, qi: number): void {
  at(g.clip, t01 * g.clip.dur);
  const { a, b, t } = F, ia = (a * 2 + foot) * 3, ib = (b * 2 + foot) * 3;
  for (let k = 0; k < 3; k++) o[oi + k] = g.toe[ia + k]! * (1 - t) + g.toe[ib + k]! * t;
  qNlerp(q, qi, g.foot, (a * 2 + foot) * 4, g.foot, (b * 2 + foot) * 4, t);
}

function analyse(c: Clip): Gait {
  const p = new Float32Array(N * 3), q = new Float32Array(N * 4), l = new Float32Array(N * 4), n = c.frames, cycles = n - 1, dt = c.dur / cycles;
  const toe = new Float32Array(n * 6), foot = new Float32Array(n * 8);
  const hips: [number, number, number] = [0, 0, 0];
  for (let f = 0; f < cycles; f++) for (let k = 0; k < 3; k++) hips[k]! += c.p[f * 3 + k]! / cycles;
  for (let f = 0; f < n; f++) {
    for (let k = 0; k < 3; k++) p[k] = c.p[f * 3 + k]!;
    for (let k = 0; k < N * 4; k++) l[k] = c.q[f * N * 4 + k]!;
    qCopy(q, 0, l, 0);
    fk(l, p, q);
    for (const s of [0, 1] as const) {
      const [a, t] = FEET[s];
      toe[(f * 2 + s) * 3] = p[t * 3]! - hips[0]; toe[(f * 2 + s) * 3 + 1] = p[t * 3 + 1]!; toe[(f * 2 + s) * 3 + 2] = p[t * 3 + 2]! - hips[2];
      qCopy(foot, (f * 2 + s) * 4, q, a * 4);
    }
  }
  // A foot is planted while its toe is low and moving back at a steady rate: the median of that rate is the true speed.
  const mid: [number, number] = [0, 0], before: [number, number] = [0, 0], after: [number, number] = [0, 0], speeds: number[] = [];
  for (const s of [0, 1] as const) {
    const y = (f: number): number => toe[(((f + cycles) % cycles) * 2 + s) * 3 + 1]!, z = (f: number): number => toe[(((f + cycles) % cycles) * 2 + s) * 3 + 2]!;
    let low = Infinity;
    for (let f = 0; f < cycles; f++) low = Math.min(low, y(f));
    const v = Array.from({ length: cycles }, (_, f) => (z(f - 1) - z(f + 1)) / (2 * dt));
    const down = v.filter((r, f) => y(f) < low + 0.012 && r > 0.3).sort((a, b) => a - b);
    const speed = down[Math.floor(down.length / 2)] ?? 1;
    speeds.push(speed);
    const ok = v.map((r, f) => y(f) < low + 0.014 && r > speed * 0.6 && r < speed * 1.4);
    let best = 0, start = 0;
    for (let f = 0; f < cycles; f++) {
      if (!ok[f] || ok[(f + cycles - 1) % cycles]) continue;
      let len = 0;
      while (len < cycles && ok[(f + len) % cycles]) len++;
      if (len > best) { best = len; start = f; }
    }
    const m = start + (best - 1) / 2;
    mid[s] = (m / cycles) % 1;
    before[s] = after[s] = (best + 0.4) / 2 / cycles;
  }
  const speed = (speeds[0]! + speeds[1]!) / 2;
  return { clip: c, speed, stride: speed * c.dur, mid, before, after, hips, toe, foot };
}

/** A foot's toe offset turned by its rotation: ankle = toe - this. */
export function toeOffset(o: F32, oi: number, footQ: F32, qi: number): void {
  qRot(o, oi, footQ, qi, OFF[B.toeL * 3]!, OFF[B.toeL * 3 + 1]!, OFF[B.toeL * 3 + 2]!);
}
const Y = new Float32Array(4);
/**
 * Splits the heading (yaw) off a foot's rotation: returns the yaw, leaves the rest in q. Read from the sideways axis, which
 * stays level however far the toes point down or up.
 */
export function takeYaw(q: F32, qi: number): number {
  const x = q[qi]!, y = q[qi + 1]!, z = q[qi + 2]!, w = q[qi + 3]!;
  const yaw = Math.atan2(2 * (w * y - x * z), 1 - 2 * (y * y + z * z));
  qYaw(Y, 0, yaw);
  qMulInvA(q, qi, Y, 0, q, qi);
  return yaw;
}
