/**
 * The Slowburn timeline. The game eases `time.burn` 0..1; this turns its edges into a staged effect on the real clock:
 *   in    a pinch of the picture, then a sphere races out from the Runner: behind it the world is already slow
 *   held  everything slow; only the breathing rim moves
 *   wind  the near-freeze just before time snaps back (scale far below Slowburn's own): the rim draws a breath in
 *   out   one crisp punch: contrast and a thin clean ring; the rim of the frame kicks for 80 ms, the middle, where people
 *         are being hurled about, is sharp in every frame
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

  /** Radius in metres of the travelling front; the slow look lives inside it. */
  radius = 0;
  /** 0..1 strength of the slow look, and of the front's light where it crosses things. */
  mask = 0;
  front = 0;
  /** The lens ring on screen: radius in screen heights and strength; `out` tells the ring of the snap from the ring of the entry. */
  ring = 0;
  ringPower = 0;
  out = false;
  /** Picture drawn in towards the Runner, for the first few frames of the entry. */
  pinch = 0;
  /** Entry: afterglow behind the front. */
  kick = 0;
  /** Exit: contrast punch, and the outward kick at the rim of the frame. */
  punch = 0;
  rim = 0;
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

  /** dt: real seconds since the last call. More than a frame or two (a hitch, a skipped render) is caught up with. */
  update(burn: number, scale: number, dt: number): void {
    const c = this.c;
    if (this.last < 0) {
      // First frame ever seen: adopt the state, no fireworks.
      this.on = burn > 0.5;
      this.t = 99;
    } else if (!this.on && burn > this.last + 1e-5 && burn > 0.004) {
      this.on = true;
      this.t = late(dt, Math.log((1 - this.last) / Math.max(1e-9, 1 - burn)) / c.rise);
    } else if (this.on && burn < this.last - 1e-5) {
      this.on = false;
      this.wasDeep = clamp01(this.last * 1.3);
      this.t = late(dt, burn > 0 ? Math.log(this.last / burn) / c.fall : dt);
    } else {
      this.t += dt;
    }
    this.last = burn;
    this.clock += dt;
    const t = this.t;
    this.breath = 1 + c.breathDepth * Math.sin(this.clock * c.breath * Math.PI * 2);

    if (this.on) {
      // The edge frame itself already shows the start of the ring: a button press must be seen at once.
      const u = clamp01((t + 0.016) / c.travel);
      this.radius = u >= 1 ? 1e4 : 0.25 + c.reach * u ** c.power;
      this.front = u >= 1 ? 0 : (1 - u) ** 0.6;
      const v = clamp01((t + 0.016) / c.ringIn);
      this.ring = 0.04 + 1.5 * v ** 0.9;
      this.ringPower = v >= 1 ? 0 : (1 - v) ** 0.8;
      this.out = false;
      this.mask = lerp(1, clamp01(burn * 1.25), smooth((t - 0.3) / 0.3));
      this.kick = Math.max(0, 1 - t / c.kickTime) ** 2;
      const inhale = clamp01(1 - Math.abs(t - 0.02) / 0.07);
      const wind = this.t > 0.2 ? smooth((0.1 - scale) / 0.055) : 0;
      this.pinch = inhale * inhale;
      // Only the rim closes in: the middle is where people hang in the air, waiting to be thrown.
      this.held = smooth(t / 0.45) * this.mask * (1 + 0.6 * wind);
      this.punch = this.rim = 0;
    } else {
      const k = this.wasDeep;
      this.mask = t > 1 ? 0 : k * (1 - smooth((t + 0.012) / c.snapTime));
      this.radius = 1e4;
      this.front = this.kick = this.pinch = 0;
      const v = clamp01((t + 0.016) / c.ringOut);
      this.ring = 0.04 + 1.5 * v ** 0.85;
      this.ringPower = v >= 1 ? 0 : k * (1 - v) ** 0.6;
      this.out = true;
      const w = Math.max(0, 1 - t / c.snapRim);
      this.punch = k * w ** 1.5;
      this.rim = k * w * w;
      this.held = this.mask;
    }
  }
}

/** How long ago the edge was: nothing at full frame rate, else what the eased value itself says, at most the gap. */
const late = (dt: number, est: number): number => (dt < 0.034 ? 0 : Math.max(0, Math.min(dt, est) - 0.016));
