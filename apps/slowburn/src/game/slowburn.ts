/** The clock. Decides how fast the world and the Runner move, and how much Slowburn is left. */
import feel from '../../content/feel.json';
import type { TimeState } from '../core/contracts';
import { clamp01, damp, lerp } from '../core/math';

const F = feel.slowburn;
type Phase = 'off' | 'on' | 'snap' | 'cine';

export class Slowburn {
  readonly time: TimeState = { real: 0, realDt: 0, world: 0, worldDt: 0, heroDt: 0, scale: 1, burn: 0 };
  /** 0..1 left in the chip. */
  meter = 1;
  phase: Phase = 'off';
  /** Clock the guns run on: faster than the Runner's legs in Slowburn. */
  gunDt = 0;
  diving = false;
  /** From upgrades. */
  seconds: number = F.seconds;
  gain = 1;
  private snapT = 0;
  private cineT = 0;
  private stopT = 0;
  private stopScale = 1;
  /** Called at the instant time comes back: everything banked is hurled. */
  onSnap: (() => void) | null = null;

  get on(): boolean {
    return this.phase === 'on' || this.phase === 'cine';
  }

  canStart(): boolean {
    return this.phase === 'off' && this.meter >= F.minToStart;
  }

  start(): void {
    this.phase = 'on';
  }

  /** Leave Slowburn: a beat of near-freeze, then the snap. */
  stop(): void {
    if (this.phase === 'on' || this.phase === 'cine') {
      this.phase = 'snap';
      this.snapT = F.snapHold;
    }
  }

  /** The last one down gets a free, slower look. */
  cinematic(seconds: number = F.lastSeconds): void {
    this.phase = 'cine';
    this.cineT = seconds;
  }

  /** A few hundredths of a second of drag on a heavy hit at normal speed. */
  hitStop(seconds: number, scale: number): void {
    if (this.phase !== 'off') return;
    this.stopT = Math.max(this.stopT, seconds);
    this.stopScale = scale;
  }

  refill(amount: number): void {
    this.meter = clamp01(this.meter + amount * this.gain);
  }

  reset(meter = 1): void {
    this.phase = 'off';
    this.meter = meter;
    this.time.scale = 1;
    this.time.burn = 0;
    this.stopT = 0;
  }

  update(realDt: number, frozen: boolean): void {
    const t = this.time;
    t.realDt = realDt;
    if (frozen) {
      t.worldDt = t.heroDt = this.gunDt = 0;
      return;
    }
    let target = 1;
    let rate = F.easeOut;
    if (this.phase === 'on') {
      target = F.worldScale;
      rate = F.easeIn;
      this.meter -= realDt / this.seconds;
      if (this.meter <= 0) {
        this.meter = 0;
        this.stop();
      }
    } else if (this.phase === 'cine') {
      target = F.lastScale;
      rate = F.easeIn;
      this.cineT -= realDt;
      if (this.cineT <= 0) this.stop();
    }
    if (this.phase === 'snap') {
      target = F.snapScale;
      rate = 60;
      this.snapT -= realDt;
      if (this.snapT <= 0) {
        this.phase = 'off';
        this.onSnap?.();
      }
    }
    if (this.phase === 'off') {
      if (this.meter < F.passiveCap) this.meter = Math.min(F.passiveCap, this.meter + F.passive * realDt);
      if (this.stopT > 0) {
        this.stopT -= realDt;
        target = this.stopScale;
        rate = 80;
      }
    }
    t.scale = damp(t.scale, target, rate, realDt);
    if (Math.abs(t.scale - target) < 0.002) t.scale = target;
    t.burn = damp(t.burn, this.phase === 'off' ? 0 : 1, this.phase === 'off' ? 11 : 9, realDt);
    if (t.burn < 0.002) t.burn = 0;
    const hero = lerp(1, this.diving ? F.diveHeroScale : F.heroScale, t.burn);
    t.real += realDt;
    t.worldDt = realDt * t.scale;
    t.world += t.worldDt;
    // The Runner shares hit-stop and the snap, but keeps more of their own speed in Slowburn.
    t.heroDt = realDt * (this.phase === 'off' || this.phase === 'snap' ? Math.max(t.scale, this.phase === 'snap' ? 0 : hero * t.scale) : hero);
    this.gunDt = realDt * (this.on ? F.gunScale : t.scale);
  }
}
