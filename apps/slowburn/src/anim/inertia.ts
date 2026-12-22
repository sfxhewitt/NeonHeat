/**
 * Pop-free changes of plan. When the source of the pose changes, the gap between what was on screen and what is now
 * asked for is measured once and then springs away; nothing has to be played twice.
 */
import { qExp, qLog, qMul, qMulInvB, springStep, type F32 } from './quat';
import { N } from './rig';

const T = new Float32Array(8);
export class Inertia {
  /** Gaps as rotation vectors: bones (hips first, world axes), then the hips position. */
  private readonly x = new Float32Array(N * 3 + 3);
  private readonly v = new Float32Array(N * 3 + 3);
  /** Closing rate per bone (last: the hips' place): a wide gap closes more slowly, so nothing whips across the screen. */
  private readonly w = new Float32Array(N + 1);
  private live = false;
  /** Widest gap still open, radians: above a tenth or so the body is visibly between two plans. */
  gap = 0;
  clear(): void {
    this.x.fill(0); this.v.fill(0);
    this.live = false; this.gap = 0;
  }
  /** `q`: hips world rotation then parent-relative ones; `h`: hips offset. was: shown last frame, was2: the frame before. */
  begin(was: F32, wasH: F32, was2: F32, was2H: F32, now: F32, nowH: F32, dt: number, blend: number, from = 0, to = N): void {
    const rate = 1.68 / Math.max(blend, 0.01);
    this.live = true;
    const inv = dt > 1e-4 ? 1 / dt : 0;
    for (let b = from; b < to; b++) {
      qMulInvB(T, 0, was, b * 4, now, b * 4); qLog(this.x, b * 3, T, 0);
      qMulInvB(T, 0, was, b * 4, was2, b * 4); qLog(this.v, b * 3, T, 0);
      for (let k = b * 3; k < b * 3 + 3; k++) this.v[k] = Math.max(-9, Math.min(9, this.v[k]! * inv));
      this.w[b] = Math.min(rate, ((b === 0 ? 8 : 9) * Math.E) / Math.max(1e-3, Math.hypot(this.x[b * 3]!, this.x[b * 3 + 1]!, this.x[b * 3 + 2]!)));
    }
    if (from > 0) return;
    const i = N * 3;
    for (let k = 0; k < 3; k++) { this.x[i + k] = wasH[k]! - nowH[k]!; this.v[i + k] = Math.max(-2.5, Math.min(2.5, (wasH[k]! - was2H[k]!) * inv)); }
    this.w[N] = Math.min(rate, (3.6 * Math.E) / Math.max(1e-3, Math.hypot(this.x[i]!, this.x[i + 1]!, this.x[i + 2]!)));
  }
  /** Forget the gap of some bones (their pose now comes from somewhere else). */
  drop(from: number, to: number): void {
    this.x.fill(0, from * 3, to * 3); this.v.fill(0, from * 3, to * 3);
  }
  apply(q: F32, h: F32, dt: number): void {
    if (!this.live) return;
    let most = 0; // of anything
    for (let k = 0; k < N * 3 + 3; k++) { springStep(this.x, this.v, k, 0, this.w[(k / 3) | 0]!, dt); const a = Math.abs(this.x[k]!); if (a > most) most = a; }
    for (let b = 0; b < N; b++) { const i = b * 3; if (this.x[i] === 0 && this.x[i + 1] === 0 && this.x[i + 2] === 0) continue; qExp(T, 0, this.x[i]!, this.x[i + 1]!, this.x[i + 2]!); qMul(q, b * 4, T, 0, q, b * 4); }
    for (let k = 0; k < 3; k++) h[k]! += this.x[N * 3 + k]!;
    this.gap = most;
    if (most < 1e-5) this.clear();
  }
}
