/**
 * Three stems on one tape. A deck is three looping sources started on the same sample; Slowburn bends all three with the
 * same curve, and because that curve is known exactly, so is the position in the bar at any moment: that is what the
 * lights follow, and how the music can come back with a kick drum on the very instant time does.
 */
import { at, cfg } from './config';
import { to, type Graph } from './graph';
import { RATE, type Score } from './types';

export interface Track {
  id: string;
  score: Score;
  /** Per stem; null when a track has nothing on it. */
  stems: (AudioBuffer | null)[];
}

/** Speed over time: hold r0, glide exponentially to r1 over `dur` from t0, hold r1. */
export class Tape {
  t0 = 0;
  p0 = 0;
  r0 = 1;
  r1 = 1;
  dur = 0;
  set(t0: number, p0: number, r0: number, r1: number, dur: number): this {
    this.t0 = t0;
    this.p0 = p0;
    this.r0 = r0;
    this.r1 = r1;
    this.dur = dur;
    return this;
  }
  rate(t: number): number {
    if (t <= this.t0 || this.dur <= 0) return t < this.t0 ? this.r0 : this.r1;
    return t >= this.t0 + this.dur ? this.r1 : this.r0 * Math.pow(this.r1 / this.r0, (t - this.t0) / this.dur);
  }
  /** Seconds of tape that have gone past the head (not wrapped). */
  pos(t: number): number {
    const d = t - this.t0;
    if (d <= 0) return this.p0 + d * this.r0;
    if (this.dur <= 0) return this.p0 + d * this.r1;
    const x = Math.min(d, this.dur);
    const k = Math.log(this.r1 / this.r0);
    const ramp = Math.abs(k) < 1e-6 ? this.r0 * x : ((this.r0 * this.dur) / k) * (Math.pow(this.r1 / this.r0, x / this.dur) - 1);
    return this.p0 + ramp + Math.max(0, d - this.dur) * this.r1;
  }
  /** Bend to a new speed from wherever it is now. */
  bend(t: number, rate: number, dur: number): this {
    return this.set(t, this.pos(t), this.rate(t), rate, dur);
  }
}

interface Deck {
  track: Track;
  out: GainNode;
  srcs: AudioBufferSourceNode[];
  gains: (GainNode | null)[];
  tape: Tape;
}

/** Strength and age of the last pulse at or before `pos` (seconds into the loop): a light that flares and dies. */
export function pulseAt(score: Score, pos: number, decay: number): number {
  const p = score.pulses;
  const n = p.length / 2;
  if (!n) return 0;
  const len = score.length;
  const x = ((((pos * RATE) % len) + len) % len);
  let lo = 0, hi = n - 1, k = -1;
  while (lo <= hi) {
    const m = (lo + hi) >> 1;
    if (p[m * 2]! <= x) {
      k = m;
      lo = m + 1;
    } else hi = m - 1;
  }
  // A weak pulse must not cut a strong one short: take the brightest of the last few.
  let best = 0;
  for (let j = 0; j < 3; j++) {
    const i = k - j;
    const q = ((i % n) + n) % n;
    let age = x - p[q * 2]!;
    if (i < 0) age += len;
    if (age < 0) continue;
    const v = (p[q * 2 + 1]! / 100) * Math.exp(-age / RATE / decay);
    if (v > best) best = v;
  }
  return best;
}

/** Added pulse strength over the bar that starts at sample `from`, round the loop. Under about 2.2 the drums are resting. */
function weight(score: Score, from: number): number {
  const bar = score.step * 16, slack = RATE / 200;
  let sum = 0;
  for (let i = 0; i < score.pulses.length; i += 2) {
    let d = score.pulses[i]! - from;
    if (d < -slack) d += score.length;
    if (d < bar - slack) sum += score.pulses[i + 1]! / 100;
  }
  return sum;
}

/**
 * Where to drop the needle so that something lands: the next strong pulse, preferring the start of a bar. If what follows
 * is a breakdown, skip to where the drums come back, so time returns with the drop. Seconds into the loop.
 */
export function landing(score: Score, pos: number): number {
  const len = score.length / RATE;
  const bar = (score.step * 16) / RATE;
  const x = ((pos % len) + len) % len;
  const p = score.pulses;
  let best = Math.ceil(x / bar - 1e-6) * bar, cost = best - x > bar * 0.5 ? 1.2 : 0;
  for (let i = 0; i < p.length; i += 2) {
    let a = p[i]! / RATE - x;
    if (a < -0.001) a += len;
    if (a > bar) continue;
    const c = a / bar + (1 - p[i + 1]! / 100) * 3;
    if (c < cost) {
      cost = c;
      best = x + a;
    }
  }
  const at = ((best % len) + len) % len;
  if (weight(score, at * RATE) >= 2.2) return at;
  for (let k = 1; k <= score.bars; k++) {
    const b = ((Math.floor(at / bar + 1e-6) + k) % score.bars) * bar;
    if (weight(score, b * RATE) >= 2.2) return b;
  }
  return at;
}

export class Music {
  readonly tracks = new Map<string, Track>();
  private deck: Deck | null = null;
  private wantId: string | null = null;
  private wantLevel = 0;
  private applied = -1;
  private pendingAt = 0;
  slow = false;
  /** The level's first fight has begun: whatever stood between you and the band is behind you. */
  inside = true;
  private lpHz = 20000;
  private muffle = 20000;

  constructor(private readonly g: Graph) {}

  get playing(): string | null {
    return this.deck?.track.id ?? null;
  }
  get tape(): Tape | null {
    return this.deck?.tape ?? null;
  }
  get score(): Score | null {
    return this.deck?.track.score ?? null;
  }

  add(track: Track): void {
    this.tracks.set(track.id, track);
  }
  drop(id: string): void {
    if (this.playing !== id) this.tracks.delete(id);
  }

  set(id: string | null, intensity: number): void {
    this.wantId = id;
    this.wantLevel = Math.min(1, Math.max(0, intensity));
    if (this.g.ctx.state === 'suspended' && !('startRendering' in this.g.ctx)) return;
    if ((this.deck?.track.id ?? null) !== id) this.change();
    else if (this.deck && Math.abs(this.wantLevel - this.applied) > 0.03) this.mix(false);
  }

  /** Wall between you and the band (Hz), until inside. */
  setMuffle(hz: number | undefined): void {
    this.muffle = hz ?? 20000;
    this.inside = hz === undefined;
    this.tone(0.02);
  }
  goInside(): void {
    if (this.inside) return;
    this.inside = true;
    this.applied = -1;
    this.tone(0.5);
    if (this.deck) this.mix(false);
  }

  private change(): void {
    const t = this.g.ctx.currentTime;
    const next = this.wantId ? this.tracks.get(this.wantId) : null;
    if (this.wantId && !next) {
      // Not assembled yet: let the old one go, start the new one the moment it is ready.
      if (this.deck) this.fade(this.deck, cfg.music.fade, t);
      this.deck = null;
      return;
    }
    if (this.deck) this.fade(this.deck, cfg.music.fade, t);
    this.deck = null;
    if (next) {
      this.deck = this.start(next, t + 0.03, 0, this.slow ? cfg.burn.rate : 1);
      this.applied = -1;
      this.mix(true);
      this.tone(0.01);
    }
  }

  private start(track: Track, when: number, offset: number, rate: number): Deck {
    const ctx = this.g.ctx;
    const out = ctx.createGain();
    out.connect(this.g.musicIn);
    const srcs: AudioBufferSourceNode[] = [];
    const gains = track.stems.map((b) => {
      if (!b) return null;
      const s = ctx.createBufferSource();
      s.buffer = b;
      s.loop = true;
      s.playbackRate.value = rate;
      const g = ctx.createGain();
      g.gain.value = 0;
      s.connect(g).connect(out);
      s.start(when, offset);
      srcs.push(s);
      return g;
    });
    return { track, out, srcs, gains, tape: new Tape().set(when, offset, rate, rate, 0) };
  }

  private fade(d: Deck, seconds: number, t: number): void {
    to(d.out.gain, 0, t, seconds / 4);
    for (const s of d.srcs) s.stop(t + seconds * 1.4);
  }

  /** Stem faders for the current intensity. New layers come in on the next beat; leaving is slower. */
  private mix(now: boolean): void {
    const d = this.deck;
    if (!d) return;
    const m = cfg.music, i = this.wantLevel;
    const ctx = this.g.ctx;
    const t = ctx.currentTime;
    const calm = m.calm[d.track.id];
    const want = [at(m.bed, i), Math.max(at(m.drive, i), i > 0.02 ? (calm?.drive ?? 0) : 0), at(m.peak, i)];
    const beat = (d.track.score.step * 4) / RATE;
    const wait = now ? 0 : ((beat - (d.tape.pos(t) % beat)) % beat) / Math.max(0.2, d.tape.rate(t));
    d.gains.forEach((g, k) => {
      if (!g) return;
      const v = want[k]!;
      const p = g.gain;
      if (now) {
        p.cancelScheduledValues(0);
        p.setValueAtTime(v, t);
        return;
      }
      const cur = p.value;
      if (Math.abs(cur - v) < 0.01) return;
      p.cancelScheduledValues(0);
      p.setValueAtTime(cur, t);
      p.setTargetAtTime(v, t + (v > cur ? wait : 0), v > cur ? m.up : m.down);
    });
    this.applied = i;
    this.tone(0.4);
  }

  private tone(tau: number): void {
    const calm = this.deck ? cfg.music.calm[this.deck.track.id] : undefined;
    const open = this.wantLevel > 0.45 || !calm?.hz ? 20000 : calm.hz;
    const base = this.inside ? open : Math.min(open, this.muffle);
    const hz = this.slow ? Math.min(base, cfg.burn.hz) : base;
    if (Math.abs(hz - this.lpHz) < 1) return;
    this.lpHz = hz;
    to(this.g.musicLp.frequency, hz, this.g.ctx.currentTime, tau);
  }

  // ---------------------------------------------------------------- Slowburn
  /** A thumb on the tape. `soft` for the slow look at the last one falling. */
  sink(soft: boolean): void {
    if (this.slow) return;
    this.slow = true;
    const t = this.g.ctx.currentTime;
    const b = cfg.burn;
    const dur = b.sink * (soft ? 1.6 : 1);
    if (this.deck) {
      this.turn(this.deck, t, b.rate, dur);
      to(this.deck.out.gain, b.level, t, 0.1);
    }
    this.tone(soft ? 0.16 : 0.09);
  }
  private turn(d: Deck, t: number, rate: number, dur: number): void {
    const from = d.tape.rate(t);
    d.tape.bend(t, rate, dur);
    for (const s of d.srcs) {
      const p = s.playbackRate;
      p.cancelScheduledValues(0);
      p.setValueAtTime(from, t);
      p.exponentialRampToValueAtTime(rate, t + dur);
    }
  }
  /** The held breath before the snap: the music is sucked out of the room. */
  vacuum(): void {
    if (this.deck && this.slow) to(this.deck.out.gain, cfg.burn.vacuum, this.g.ctx.currentTime, 0.016);
  }
  /** Time lands: a second machine starts at full speed exactly on a strong beat, the slow one is cut. */
  slam(): void {
    if (!this.slow) return;
    this.slow = false;
    const t = this.g.ctx.currentTime;
    const d = this.deck;
    if (!d) return this.tone(0.004);
    const when = t + 0.004;
    const next = this.start(d.track, when, landing(d.track.score, d.tape.pos(when)), 1);
    next.gains.forEach((g, i) => {
      const from = d.gains[i];
      if (g && from) g.gain.value = from.gain.value;
    });
    this.fade(d, 0.03, t);
    this.deck = next;
    this.applied = -1;
    this.mix(false);
    this.tone(0.004);
  }
  /** Slowburn went away without a snap (a restart, a menu): spin back up quietly. */
  rise(): void {
    if (!this.slow) return;
    this.slow = false;
    const t = this.g.ctx.currentTime;
    if (this.deck) {
      this.turn(this.deck, t, 1, 0.5);
      to(this.deck.out.gain, 1, t, 0.15);
    }
    this.tone(0.15);
  }

  /** Called every frame: starts a track that was asked for before it was ready. */
  tick(): void {
    if (this.wantId && !this.deck && this.tracks.has(this.wantId)) {
      const t = this.g.ctx.currentTime;
      if (t >= this.pendingAt) this.change();
    }
  }

  /** What the lights should do for sound that is leaving the speaker at context time t. */
  beat(t: number): number {
    const d = this.deck;
    if (!d) return 0;
    const rate = d.tape.rate(t);
    return pulseAt(d.track.score, d.tape.pos(t), 0.15) * (0.55 + 0.45 * Math.min(1, this.wantLevel * 1.6)) * (rate < 0.7 ? 0.85 : 1);
  }
}
