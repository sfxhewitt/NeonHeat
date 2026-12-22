/**
 * The Slowburn timeline. The game eases `time.burn` 0..1; this turns its edges into a staged effect on the real clock:
 *   in    a pinch of the picture, then a sphere races out from the Runner: behind it the world is already slow
 *   held  everything slow; only the breathing rim moves
 *   wind  the near-freeze just before time snaps back (scale far below Slowburn's own): the picture draws a breath in
 *   out   the look is gone within a few frames, thrown outwards with a flash
 * Pure and allocation-free, so film strips are repeatable and it can be tested in Node.
 */
import { clamp01, lerp, smooth } from '../../core/math';
import type { PostConfig } from './config';

export class BurnTimeline {
  on = false;
  /** Seconds of real time since Slowburn last went on or off. */
  t = 99;
  private last = -1;
  private wasDeep = 0;

  /** Radius in metres of the travelling front; the slow look lives inside it. 1e4 = everywhere, 0 = nowhere. */
  radius = 0;
  /** 0..1 strength of the slow look inside the front. */
  mask = 0;
  /** 0..1 strength of the front itself: refraction, dispersion, light. */
  front = 0;
  /** Same for the ring thrown out on exit, and its radius. */
  snapFront = 0;
  snapRadius = 0;
  /** Picture drawn in towards the Runner (positive) or thrown outwards as a smear (zoom). */
  pinch = 0;
  zoom = 0;
  /** Extra light, 0..1: afterglow on entry, flash on exit. */
  kick = 0;
  flash = 0;
  /** 0..1 how settled the held state is, and the slow breathing of its rim (about 1). */
  held = 0;
  breath = 1;
  private clock = 0;

  constructor(private readonly c: PostConfig['burn']) {}

  reset(): void {
    this.last = -1;
    this.t = 99;
    this.on = false;
  }

  update(burn: number, scale: number, realDt: number): void {
    const c = this.c;
    if (this.last < 0) {
      // First frame ever seen: adopt the state, no fireworks.
      this.on = burn > 0.5;
      this.t = 99;
    } else if (!this.on && burn > this.last + 1e-5 && burn > 0.004) {
      this.on = true;
      this.t = 0;
    } else if (this.on && burn < this.last - 1e-5) {
      this.on = false;
      this.wasDeep = clamp01(this.last * 1.3);
      this.t = 0;
    } else {
      this.t += realDt;
    }
    this.last = burn;
    this.clock += realDt;
    const t = this.t;
    this.breath = 1 + c.breathDepth * Math.sin(this.clock * c.breath * Math.PI * 2);

    if (this.on) {
      // The edge frame itself already shows the start of the ring: a button press must be seen at once.
      const u = clamp01((t + 0.016) / c.travel);
      this.radius = u >= 1 ? 1e4 : 0.25 + c.reach * u ** c.power;
      this.mask = lerp(1, clamp01(burn * 1.25), smooth((t - 0.3) / 0.3));
      this.front = u >= 1 ? 0 : (1 - u) ** 0.6;
      this.kick = Math.max(0, 1 - t / c.kickTime) ** 2;
      const inhale = clamp01(1 - Math.abs(t - 0.02) / 0.07);
      const wind = this.t > 0.2 ? smooth((0.1 - scale) / 0.055) : 0;
      this.pinch = Math.max(inhale * inhale, wind * 0.8);
      this.held = smooth(t / 0.45) * this.mask * (1 + 0.6 * wind);
      this.zoom = this.flash = this.snapFront = this.snapRadius = 0;
    } else {
      const k = this.wasDeep;
      const gone = clamp01((t + 0.012) / c.snapTime);
      this.mask = k * (1 - smooth(gone));
      this.radius = 1e4;
      this.front = 0;
      this.kick = 0;
      this.pinch = 0;
      const e = t > 1.2 ? 0 : Math.exp(-t * c.snapFade);
      this.zoom = k * e;
      this.flash = k * (t > 1.2 ? 0 : Math.exp(-t * c.snapFade * 1.5));
      const u = clamp01((t + 0.016) / c.snapRing);
      this.snapFront = u >= 1 ? 0 : k * (1 - u);
      this.snapRadius = u >= 1 ? 0 : 0.3 + 14 * u ** 1.2;
      this.held = this.mask;
      if (this.mask <= 0) this.radius = 0;
    }
  }
}
