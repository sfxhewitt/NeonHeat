/**
 * The coat (and any other hanging chains): particles in world space with drag, weight, a memory of the cut, seams to the
 * neighbouring chains and capsules for the legs. Works the same whether the animator or a ragdoll owns the body.
 */
import tune from '../../content/anim.json';
import { clamp } from '../core/math';
import { qFrame, qMul, qMulInvB, qNlerp, qNorm, qRot, type F32 } from './quat';
import { B, N, REST } from './rig';

/** The part of public/assets/characters/<id>.json this module reads. */
export interface ExtraBones {
  extraBones: { name: string; parent: string | number; head: number[] }[];
  chains: string[][];
}
interface Chain {
  bones: number[]; // pose indices
  at: number; // first particle
  n: number; // particles = bones + tip
  parent: number; // core bone the first joint hangs from
  phase: number;
  left: number; // neighbouring chains, -1 = open edge
  right: number;
  edge: number; // open front edge: +1 on the left, -1 on the right, else 0
}
const S = new Float32Array(40);
const O3 = new Float32Array(3);
const LAT = new Float32Array(3); // the pelvis's left, world
// Capsules: bone a to b, radius at each end.
const CAPS = [
  [B.thighL, B.calfL, 0.096, 0.07], [B.thighR, B.calfR, 0.096, 0.07], [B.calfL, B.footL, 0.072, 0.05], [B.calfR, B.footR, 0.072, 0.05], [B.thighL, B.thighR, 0.112, 0.112],
] as const;

export class Chains {
  readonly count: number;
  private readonly list: Chain[] = [];
  /** Extra bones that hang from nothing: carried stiffly. [pose index, parent pose index] */
  private readonly stiff: [number, number][] = [];
  private readonly head: F32; // rest heads of the extra bones
  private readonly x: F32;
  private readonly v: F32;
  private readonly old: F32;
  private readonly rest: F32; // rest position of every particle, model space
  private readonly len: F32;
  private readonly hem: F32; // rest distance to the same joint of the left neighbour
  private readonly rf: F32; // rest frames of the chain bones
  private readonly rl: F32; // rest lateral direction of the chain bones
  private readonly pin: F32; // pinned joints last frame
  private readonly hipWas = new Float32Array(7);
  /** Per capsule: a, axis, 1 / length squared, radius at a, change of radius. */
  private readonly cap = new Float32Array(CAPS.length * 9);
  private ready = false;
  private t = 0;
  private wave = 0; // phase of the ripple: runs faster in fast air, never jumps

  constructor(extra: ExtraBones | undefined) {
    const eb = extra?.extraBones ?? [], names = eb.map((b) => b.name);
    this.count = eb.length;
    this.head = new Float32Array(eb.flatMap((b) => b.head));
    const core = Object.fromEntries(CORE.map((n, i) => [n, i]));
    const index = (p: string | number): number => (typeof p === 'number' ? p : names.includes(p) ? N + names.indexOf(p) : (core[p] ?? 0));
    const used = new Set<string>(), rest: number[] = [];
    for (const c of extra?.chains ?? []) {
      const ids = c.map((n) => names.indexOf(n)).filter((k) => k >= 0);
      if (!ids.length) continue;
      c.forEach((n) => used.add(n));
      const at = rest.length / 3, h = ids.map((k) => eb[k]!.head);
      const last = h[h.length - 1]!, prev = h[h.length - 2] ?? [last[0]!, last[1]! + 0.2, last[2]!];
      for (const p of h) rest.push(p[0]!, p[1]!, p[2]!);
      rest.push(last[0]! + (last[0]! - prev[0]!) * 0.92, last[1]! + (last[1]! - prev[1]!) * 0.92, last[2]! + (last[2]! - prev[2]!) * 0.92);
      const root = index(eb[ids[0]!]!.parent);
      this.list.push({ bones: ids.map((k) => N + k), at, n: ids.length + 1, parent: root < N ? root : 0, phase: 0, left: -1, right: -1, edge: 0 });
    }
    eb.forEach((b, k) => { if (!used.has(b.name)) this.stiff.push([N + k, index(b.parent)]); });
    this.rest = new Float32Array(rest);
    const P = rest.length / 3;
    this.x = new Float32Array(rest); this.v = new Float32Array(P * 3); this.old = new Float32Array(P * 3);
    this.len = new Float32Array(P); this.hem = new Float32Array(P); this.rf = new Float32Array(P * 4); this.rl = new Float32Array(P * 3); this.pin = new Float32Array(this.list.length * 3);
    // Seams: walk round the body and join neighbours that are close enough; the wide gap at the front stays open.
    const ang = this.list.map((c, i) => ({ i, a: Math.atan2(rest[c.at * 3]!, rest[c.at * 3 + 2]!) })).sort((a, b) => a.a - b.a);
    for (let k = 0; k < ang.length && ang.length > 1; k++) {
      const a = ang[k]!, b = ang[(k + 1) % ang.length]!;
      let gap = b.a - a.a;
      if (gap <= 0) gap += Math.PI * 2;
      if (gap < 1.25) { this.list[a.i]!.left = b.i; this.list[b.i]!.right = a.i; }
    }
    // The ripple also runs round the hem, so neighbouring panels move together instead of crumpling.
    ang.forEach((e, k) => { this.list[e.i]!.phase = k * 0.8; });
    for (const c of this.list) if ((c.left < 0) !== (c.right < 0) && this.rest[c.at * 3 + 2]! > 0.02) c.edge = Math.sign(this.rest[c.at * 3]!); // open at the front only: tails at the back just hang
    for (const c of this.list) for (let k = 0; k < c.n; k++) {
      const i = c.at + k;
      const gap = (j: number): number => Math.hypot(...[0, 1, 2].map((d) => this.rest[i * 3 + d]! - this.rest[j * 3 + d]!));
      if (k) this.len[i] = gap(i - 1);
      if (c.left >= 0) this.hem[i] = gap(this.list[c.left]!.at + k);
      if (k === c.n - 1) continue;
      this.lateral(c, k, this.rest, 0);
      let l = Math.hypot(S[0]!, S[1]!, S[2]!);
      if (l < 1e-4) { S[0] = this.rest[i * 3 + 2]!; S[1] = 0; S[2] = -this.rest[i * 3]!; l = Math.hypot(S[0]!, S[2]!) || 1; }
      for (let d = 0; d < 3; d++) this.rl[i * 3 + d] = S[d]! / l;
      qFrame(this.rf, i * 4, this.rest[i * 3 + 3]! - this.rest[i * 3]!, this.rest[i * 3 + 4]! - this.rest[i * 3 + 1]!, this.rest[i * 3 + 5]! - this.rest[i * 3 + 2]!, S[0]!, S[1]!, S[2]!);
    }
  }
  /** Direction along the hem at joint k (towards the body's left), from the neighbours: S[o..]. */
  private lateral(c: Chain, k: number, x: F32, o: number): void {
    S[o] = 0; S[o + 1] = 0; S[o + 2] = 0;
    for (let e = 0; e < 2; e++) {
      const i = (c.at + k + e) * 3;
      if (c.left >= 0) { const j = (this.list[c.left]!.at + k + e) * 3; for (let d = 0; d < 3; d++) S[o + d]! += x[j + d]! - x[i + d]!; }
      if (c.right >= 0) { const j = (this.list[c.right]!.at + k + e) * 3; for (let d = 0; d < 3; d++) S[o + d]! += x[i + d]! - x[j + d]!; }
    }
  }
  /** Forget the motion: hang the coat in its rest shape on the next step. */
  reset(): void {
    this.ready = false;
  }

  /** p, q: world pose, core bones in, extra bones out. wind: m/s. floor: ground height, or -Infinity. */
  step(p: F32, q: F32, dt: number, wx: number, wy: number, wz: number, floor: number): void {
    if (!this.count) return;
    const T = tune.coat, X = this.x, V = this.v, O = this.old, L = this.list;
    let jump = false;
    if (this.ready) {
      const dx = p[0]! - this.hipWas[0]!, dy = p[1]! - this.hipWas[1]!, dz = p[2]! - this.hipWas[2]!;
      jump = dx * dx + dy * dy + dz * dz > 1.4;
    }
    if (!this.ready || jump || !Number.isFinite(X[0]! + X[X.length - 1]! + X[X.length >> 1]!)) {
      for (const c of L) for (let k = 0; k < c.n; k++) { const i = (c.at + k) * 3; this.place(p, q, c.parent, this.rest, i, X, i); }
      V.fill(0);
      for (let c = 0; c < L.length; c++) for (let d = 0; d < 3; d++) this.pin[c * 3 + d] = X[L[c]!.at * 3 + d]!;
      for (let k = 0; k < 3; k++) this.hipWas[k] = p[k]!;
      for (let k = 0; k < 4; k++) this.hipWas[3 + k] = q[k]!;
      this.ready = true;
    }
    const n = dt > 0.0105 ? 2 : 1, h = dt / n, openX = Math.tan(T.open[0]! * 0.01745), openZ = Math.tan(T.open[1]! * 0.01745), openY = 1 / Math.sqrt(1 + openX * openX + openZ * openZ);
    if (dt > 1e-5) {
      const bvx = (p[0]! - this.hipWas[0]!) / dt, bvy = (p[1]! - this.hipWas[1]!) / dt, bvz = (p[2]! - this.hipWas[2]!) / dt;
      for (let s = 1; s <= n; s++) {
        this.t += h;
        const body = Math.sqrt((wx - bvx) * (wx - bvx) + (wy - bvy) * (wy - bvy) + (wz - bvz) * (wz - bvz));
        this.wave += 6.283 * (T.beat + T.flutterRate * body) * h;
        const a = s / n, back = (1 - a) * dt, t = this.t;
        qNlerp(S, 36, this.hipWas, 3, q, 0, a);
        qRot(LAT, 0, S, 36, 1, 0, 0);
        for (let k = 0; k < CAPS.length; k++) {
          const c = CAPS[k]!, o = k * 9, a3 = c[0] * 3, b3 = c[1] * 3, C = this.cap;
          C[o] = p[a3]! - bvx * back; C[o + 1] = p[a3 + 1]! - bvy * back; C[o + 2] = p[a3 + 2]! - bvz * back;
          C[o + 3] = p[b3]! - p[a3]!; C[o + 4] = p[b3 + 1]! - p[a3 + 1]!; C[o + 5] = p[b3 + 2]! - p[a3 + 2]!;
          C[o + 6] = 1 / Math.max(1e-6, C[o + 3]! * C[o + 3]! + C[o + 4]! * C[o + 4]! + C[o + 5]! * C[o + 5]!); C[o + 7] = c[2] + T.skin; C[o + 8] = c[3] - c[2];
        }
        const g1 = 1 + T.gust * Math.sin(t * 1.31) * Math.sin(t * 0.47 + 1), damp = Math.exp(-(T.airDamp + T.restDamp * Math.max(0, 1 - body / 2.5)) * h);
        for (let ci = 0; ci < L.length; ci++) {
          const c = L[ci]!;
          // Pinned joint, moving smoothly over the frame.
          this.place(p, q, c.parent, this.rest, c.at * 3, S, 0);
          for (let d = 0; d < 3; d++) X[c.at * 3 + d] = this.pin[ci * 3 + d]! + (S[d]! - this.pin[ci * 3 + d]!) * a;
          for (let k = 1; k < c.n; k++) {
            const i = (c.at + k) * 3, j = i - 3, along = k / (c.n - 1);
            let vx = V[i]!, vy = V[i + 1]! - T.gravity * h, vz = V[i + 2]!;
            const rx = wx * g1 - vx, ry = wy - vy, rz = wz * g1 - vz, rv = Math.sqrt(rx * rx + ry * ry + rz * rz);
            const kd = 1 - Math.exp(-T.drag * rv * h);
            vx += rx * kd; vy += ry * kd; vz += rz * kd;
            // How hard the air pulls on the body as a whole: loosens the cut and drives the waves.
            const gale = Math.min(1, body / T.gale);
            // A wave running down the cloth, square to it, faster and bigger the harder the air pulls.
            if (body > 0.5) {
              const ax = X[i]! - X[j]!, ay = X[i + 1]! - X[j + 1]!, az = X[i + 2]! - X[j + 2]!;
              const w = T.flutter * body * body * along * h * (Math.sin(this.wave - k * 1.35 + c.phase) + 0.5 * Math.sin(this.wave * 1.73 - k * 2.2 + c.phase * 2.3) - T.spread * gale) * (c.left < 0 || c.right < 0 ? T.edge : 1);
              qRot(S, 0, S, 36, this.rl[(c.at + Math.min(k, c.n - 2)) * 3]!, this.rl[(c.at + Math.min(k, c.n - 2)) * 3 + 1]!, this.rl[(c.at + Math.min(k, c.n - 2)) * 3 + 2]!);
              const nx = S[1]! * az - S[2]! * ay, ny = S[2]! * ax - S[0]! * az, nz = S[0]! * ay - S[1]! * ax, nl = Math.sqrt(nx * nx + ny * ny + nz * nz);
              if (nl > 1e-4) { const u = w / nl; vx += nx * u; vy += ny * u; vz += nz * u; }
            }
            // Never much faster than the body it hangs on.
            const ox = vx - bvx, oy = vy - bvy, oz = vz - bvz, ov = Math.sqrt(ox * ox + oy * oy + oz * oz);
            if (ov > T.maxSpeed) { const m = T.maxSpeed / ov; vx = bvx + ox * m; vy = bvy + oy * m; vz = bvz + oz * m; }
            O[i] = X[i]!; O[i + 1] = X[i + 1]!; O[i + 2] = X[i + 2]!;
            X[i]! += vx * h; X[i + 1]! += vy * h; X[i + 2]! += vz * h;
            // The cut of the cloth: stiff at the waist, soft at the hem.
            const st = 1 - Math.exp(-T.shape[Math.min(k - 1, T.shape.length - 1)]! * (1 + (T.blown - 1) * gale) * h);
            let hx = this.rest[i]! - this.rest[j]!, hy = this.rest[i + 1]! - this.rest[j + 1]!, hz = this.rest[i + 2]! - this.rest[j + 2]!;
            if (c.edge !== 0) { const l = -hy; hx += c.edge * l * openX; hz -= l * openZ; hy *= openY; }
            qRot(S, 0, S, 36, hx, hy, hz);
            for (let d = 0; d < 3; d++) X[i + d]! += (X[j + d]! + S[d]! - X[i + d]!) * st;
          }
        }
        for (let it = 0; it < T.iterations; it++) {
          for (let ci = 0; ci < L.length; ci++) {
            const c = L[ci]!;
            if (c.left >= 0) for (let k = 1; k < c.n; k++) { const j = L[c.left]!.at + k; this.seam(c.at + k, j, T.gather, T.lateral); this.between((c.at + k) * 3, j * 3); }
            for (let k = 1; k < c.n; k++) {
              const i = (c.at + k) * 3;
              if (k > 1) this.between(i, i - 3); else this.below(i);
              this.outside(i, c.edge);
              this.length(c.at + k);
              if (X[i + 1]! < floor + T.floor) {
                X[i + 1] = floor + T.floor;
                X[i]! += (O[i]! - X[i]!) * T.friction; X[i + 2]! += (O[i + 2]! - X[i + 2]!) * T.friction;
              }
            }
          }
        }
        // Length has the last word: the floor may hold a hem back, but cloth never stretches.
        for (let ci = 0; ci < L.length; ci++) { const c = L[ci]!; for (let k = 1; k < c.n; k++) this.length(c.at + k); }
        const ih = 1 / h;
        for (let ci = 0; ci < L.length; ci++) { const c = L[ci]!; for (let i = (c.at + 1) * 3; i < (c.at + c.n) * 3; i++) V[i] = (X[i]! - O[i]!) * ih * damp; }
      }
    }
    // Joints to bones: along the chain, and turned with the neighbours so the cloth faces the right way.
    for (let ci = 0; ci < L.length; ci++) {
      const c = L[ci]!;
      for (let d = 0; d < 3; d++) this.pin[ci * 3 + d] = X[c.at * 3 + d]!;
      let up = c.parent * 4;
      for (let k = 0; k < c.n - 1; k++) {
        const i = c.at + k, i3 = i * 3, b = c.bones[k]!;
        this.lateral(c, k, X, 4);
        const l = 1 / Math.max(1e-4, Math.hypot(S[4]!, S[5]!, S[6]!));
        qRot(S, 0, q, up, this.rl[i3]!, this.rl[i3 + 1]!, this.rl[i3 + 2]!);
        qFrame(S, 8, X[i3 + 3]! - X[i3]!, X[i3 + 4]! - X[i3 + 1]!, X[i3 + 5]! - X[i3 + 2]!, S[4]! * l + S[0]! * 0.5, S[5]! * l + S[1]! * 0.5, S[6]! * l + S[2]! * 0.5);
        qMulInvB(q, b * 4, S, 8, this.rf, i * 4);
        qNorm(q, b * 4);
        p[b * 3] = X[i3]!; p[b * 3 + 1] = X[i3 + 1]!; p[b * 3 + 2] = X[i3 + 2]!;
        up = b * 4;
      }
    }
    for (const [b, a] of this.stiff) {
      const hb = (b - N) * 3;
      qMul(q, b * 4, q, a * 4, ID, 0);
      const ax = a < N ? REST[a * 3]! : this.head[(a - N) * 3]!, ay = a < N ? REST[a * 3 + 1]! : this.head[(a - N) * 3 + 1]!, az = a < N ? REST[a * 3 + 2]! : this.head[(a - N) * 3 + 2]!;
      qRot(p, b * 3, q, a * 4, this.head[hb]! - ax, this.head[hb + 1]! - ay, this.head[hb + 2]! - az);
      for (let d = 0; d < 3; d++) p[b * 3 + d]! += p[a * 3 + d]!;
    }
    for (let k = 0; k < 3; k++) this.hipWas[k] = p[k]!;
    for (let k = 0; k < 4; k++) this.hipWas[3 + k] = q[k]!;
  }
  /** Model-space rest point carried by core bone `b`. */
  private place(p: F32, q: F32, b: number, r: F32, i: number, o: F32, oi: number): void {
    qRot(o, oi, q, b * 4, r[i]! - REST[b * 3]!, r[i + 1]! - REST[b * 3 + 1]!, r[i + 2]! - REST[b * 3 + 2]!);
    for (let d = 0; d < 3; d++) o[oi + d]! += p[b * 3 + d]!;
  }
  private length(k: number): void {
    const X = this.x, i = k * 3, j = i - 3, dx = X[i]! - X[j]!, dy = X[i + 1]! - X[j + 1]!, dz = X[i + 2]! - X[j + 2]!;
    const m = this.len[k]! / Math.max(1e-5, Math.sqrt(dx * dx + dy * dy + dz * dz));
    X[i] = X[j]! + dx * m; X[i + 1] = X[j + 1]! + dy * m; X[i + 2] = X[j + 2]! + dz * m;
  }
  private seam(a: number, b: number, min: number, max: number): void {
    const X = this.x, i = a * 3, j = b * 3, r = this.hem[a]!;
    const dx = X[j]! - X[i]!, dy = X[j + 1]! - X[i + 1]!, dz = X[j + 2]! - X[i + 2]!, d = Math.max(1e-5, Math.sqrt(dx * dx + dy * dy + dz * dz)), w = clamp(d, r * min, r * max);
    if (w === d) return;
    const m = (0.5 * (d - w)) / d;
    X[i]! += dx * m; X[i + 1]! += dy * m; X[i + 2]! += dz * m; X[j]! -= dx * m; X[j + 1]! -= dy * m; X[j + 2]! -= dz * m;
  }
  /** Push joint i out of the legs. */
  private outside(i: number, edge: number): void {
    const X = this.x, x = X[i]!, y = X[i + 1]!, z = X[i + 2]!;
    for (let k = 0; k < CAPS.length; k++) if (this.depth(k * 9, x, y, z)) {
      // A leg stepping forward comes out of the open front: the edge gives way sideways, it is not worn on the shin.
      const m = edge !== 0 && k < 4 && (k & 1) === (edge > 0 ? 0 : 1) ? edge * Math.sqrt(O3[0]! * O3[0]! + O3[1]! * O3[1]! + O3[2]! * O3[2]!) * 1.3 : 0;
      X[i]! += O3[0]! + LAT[0]! * m; X[i + 1]! += O3[1]! + LAT[1]! * m; X[i + 2]! += O3[2]! + LAT[2]! * m;
    }
  }
  /** The cloth half-way between joints i and j is kept out of the thighs and calves too: that is where knees poke through. */
  private between(i: number, j: number): void {
    const X = this.x, x = (X[i]! + X[j]!) * 0.5, y = (X[i + 1]! + X[j + 1]!) * 0.5, z = (X[i + 2]! + X[j + 2]!) * 0.5;
    for (let k = 0; k < 4; k++) if (this.depth(k * 9, x, y, z)) { X[i]! += O3[0]!; X[i + 1]! += O3[1]!; X[i + 2]! += O3[2]!; X[j]! += O3[0]!; X[j + 1]! += O3[1]!; X[j + 2]! += O3[2]!; }
  }
  /** The same just under the waistband, where only the lower joint can give way. */
  private below(i: number): void {
    const X = this.x, j = i - 3;
    for (let k = 0; k < 2; k++) if (this.depth(k * 9, X[i]! * 0.6 + X[j]! * 0.4, X[i + 1]! * 0.6 + X[j + 1]! * 0.4, X[i + 2]! * 0.6 + X[j + 2]! * 0.4)) { X[i]! += O3[0]! * 1.6; X[i + 1]! += O3[1]! * 1.6; X[i + 2]! += O3[2]! * 1.6; }
  }
  /** Way out of capsule o for a point, into O3; false if it is outside already. */
  private depth(o: number, x: number, y: number, z: number): boolean {
    const C = this.cap, bx = C[o + 3]!, by = C[o + 4]!, bz = C[o + 5]!, px = x - C[o]!, py = y - C[o + 1]!, pz = z - C[o + 2]!;
    let u = (px * bx + py * by + pz * bz) * C[o + 6]!;
    u = u < 0 ? 0 : u > 1 ? 1 : u;
    const r = C[o + 7]! + C[o + 8]! * u, dx = px - bx * u, dy = py - by * u, dz = pz - bz * u, d2 = dx * dx + dy * dy + dz * dz;
    if (d2 >= r * r || d2 < 1e-8) return false;
    const m = r / Math.sqrt(d2) - 1;
    O3[0] = dx * m; O3[1] = dy * m; O3[2] = dz * m;
    return true;
  }
  /** For tests: largest particle speed relative to the hips' last motion. */
  get speed(): number {
    let m = 0;
    for (let i = 0; i < this.v.length; i += 3) m = Math.max(m, Math.hypot(this.v[i]!, this.v[i + 1]!, this.v[i + 2]!));
    return m;
  }
}
const ID = new Float32Array([0, 0, 0, 1]);
const CORE = ['hips', 'spine1', 'spine2', 'spine3', 'neck', 'head', 'clav_l', 'uarm_l', 'farm_l', 'hand_l', 'clav_r', 'uarm_r', 'farm_r', 'hand_r', 'thigh_l', 'calf_l', 'foot_l', 'toe_l', 'thigh_r', 'calf_r', 'foot_r', 'toe_r'];
