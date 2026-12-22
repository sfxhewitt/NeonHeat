/** Thirty-two reusable channel strips for one-shots, and named loops that live as long as whatever makes the noise. */
import { cfg, type BusName } from './config';
import { jump, to, type Graph } from './graph';

/** How a voice follows time: not at all, with the world, or with the Runner (slowed less). */
export type Follow = 0 | 1 | 2;

export interface Voice {
  readonly lp: BiquadFilterNode;
  readonly gain: GainNode;
  readonly pan: StereoPannerNode;
  readonly send: GainNode;
  src: AudioBufferSourceNode | null;
  bus: BusName | null;
  /** Buffer seconds left at `since`, to know when it ends as its speed changes. */
  left: number;
  since: number;
  rate: number;
  speed: number;
  follow: Follow;
  prio: number;
  level: number;
  tag: string;
}

export interface Shot {
  buffer: AudioBuffer;
  bus: BusName;
  gain: number;
  pan: number;
  hz: number;
  send: number;
  rate: number;
  delay: number;
  prio: number;
  follow: Follow;
  tag: string;
}

export interface Loop {
  readonly src: AudioBufferSourceNode;
  readonly lp: BiquadFilterNode;
  readonly gain: GainNode;
  readonly pan: StereoPannerNode;
  rate: number;
  follow: Follow;
  seen: number;
}

export class Voices {
  readonly pool: Voice[] = [];
  readonly loops = new Map<string, Loop>();
  world = 1;
  hero = 1;
  /** Counters for tests and the lab. */
  played = 0;
  dropped = 0;
  stolen = 0;

  constructor(private readonly g: Graph, size = cfg.voices) {
    const ctx = g.ctx;
    for (let i = 0; i < size; i++) {
      const lp = ctx.createBiquadFilter();
      lp.type = 'lowpass';
      lp.Q.value = 0.5;
      const gain = ctx.createGain(), pan = ctx.createStereoPanner(), send = ctx.createGain();
      lp.connect(gain).connect(pan);
      pan.connect(send).connect(g.roomIn);
      this.pool.push({ lp, gain, pan, send, src: null, bus: null, left: 0, since: 0, rate: 1, speed: 1, follow: 0, prio: 0, level: 0, tag: '' });
    }
  }

  private factor(f: Follow): number {
    return f === 1 ? this.world : f === 2 ? this.hero : 1;
  }
  private remaining(v: Voice, t: number): number {
    return v.src ? v.left - Math.max(0, t - v.since) * v.speed : 0;
  }
  active(t: number): number {
    let n = 0;
    for (const v of this.pool) if (this.remaining(v, t) > 0) n++;
    return n;
  }

  play(s: Shot): Voice | null {
    const t = this.g.ctx.currentTime;
    if (s.gain < 0.0015) return null;
    let pick: Voice | null = null;
    let worst = Infinity;
    for (const v of this.pool) {
      const left = this.remaining(v, t);
      if (left <= 0) {
        pick = v;
        break;
      }
      // Nearly finished and quiet voices go first.
      const worth = v.prio + 14 * Math.min(1, v.level) + 10 * Math.min(1, left);
      if (worth < worst) {
        worst = worth;
        pick = v;
      }
    }
    if (!pick) return null;
    if (this.remaining(pick, t) > 0) {
      if (worst > s.prio + 14 * Math.min(1, s.gain) + 10) {
        this.dropped++;
        return null;
      }
      this.stolen++;
    }
    this.stop(pick);
    const ctx = this.g.ctx;
    const at = t + s.delay;
    const src = ctx.createBufferSource();
    src.buffer = s.buffer;
    const speed = s.rate * this.factor(s.follow);
    src.playbackRate.value = speed;
    src.connect(pick.lp);
    jump(pick.lp.frequency, Math.min(20000, s.hz), t);
    jump(pick.gain.gain, s.gain, t);
    jump(pick.pan.pan, s.pan, t);
    jump(pick.send.gain, s.send, t);
    if (pick.bus !== s.bus) {
      pick.pan.disconnect();
      pick.pan.connect(pick.send);
      pick.pan.connect(this.g.bus[s.bus]);
      pick.bus = s.bus;
    }
    src.start(at);
    pick.src = src;
    pick.left = s.buffer.duration;
    pick.since = at;
    pick.rate = s.rate;
    pick.speed = speed;
    pick.follow = s.follow;
    pick.prio = s.prio;
    pick.level = s.gain;
    pick.tag = s.tag;
    this.played++;
    return pick;
  }

  private stop(v: Voice): void {
    if (!v.src) return;
    try {
      v.src.stop();
    } catch {
      /* it had not started, or had already ended */
    }
    v.src.disconnect();
    v.src = null;
  }
  /** Quick fade for everything with this tag (a reload that was interrupted, the inhale when the crack lands). */
  cut(tag: string, tau = 0.012): void {
    const t = this.g.ctx.currentTime;
    for (const v of this.pool) {
      if (v.tag !== tag || !v.src || this.remaining(v, t) <= 0) continue;
      if (v.since > t) this.stop(v);
      else {
        to(v.gain.gain, 0, t, tau);
        v.left = Math.min(v.left, (t - v.since + tau * 5) * v.speed);
        v.src.stop(t + tau * 6);
      }
    }
  }

  /** Bend everything that is sounding as time slows down or comes back. */
  bend(world: number, hero: number): void {
    if (Math.abs(world - this.world) < 0.004 && Math.abs(hero - this.hero) < 0.004) return;
    this.world = world;
    this.hero = hero;
    const t = this.g.ctx.currentTime;
    for (const v of this.pool) {
      if (!v.follow || !v.src) continue;
      const left = this.remaining(v, t);
      if (left <= 0) continue;
      const speed = v.rate * this.factor(v.follow);
      if (Math.abs(speed / v.speed - 1) < 0.01) continue;
      if (t > v.since) {
        v.left = left;
        v.since = t;
      }
      v.speed = speed;
      to(v.src.playbackRate, speed, t, 0.014);
    }
    for (const l of this.loops.values()) if (l.follow) to(l.src.playbackRate, l.rate * this.factor(l.follow), t, 0.02);
  }

  /** Start or steer a loop. */
  loop(id: string, buffer: AudioBuffer | null, bus: AudioNode, o: { gain: number; pan?: number; hz?: number; rate?: number; follow?: Follow; tau?: number; send?: number }): void {
    const ctx = this.g.ctx;
    const t = ctx.currentTime;
    const tau = o.tau ?? 0.08;
    let l = this.loops.get(id);
    if (!l) {
      if (!buffer) return;
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      src.loop = true;
      const lp = ctx.createBiquadFilter();
      lp.type = 'lowpass';
      lp.Q.value = 0.5;
      lp.frequency.value = o.hz ?? 20000;
      const gain = ctx.createGain(), pan = ctx.createStereoPanner();
      gain.gain.value = 0;
      src.connect(lp).connect(gain).connect(pan).connect(bus);
      if (o.send) {
        const send = ctx.createGain();
        send.gain.value = o.send;
        pan.connect(send).connect(this.g.roomIn);
      }
      l = { src, lp, gain, pan, rate: o.rate ?? 1, follow: o.follow ?? 0, seen: t };
      src.playbackRate.value = l.rate * this.factor(l.follow);
      src.start(t, Math.random() * buffer.duration);
      this.loops.set(id, l);
    }
    l.seen = t;
    to(l.gain.gain, o.gain, t, tau);
    if (o.pan !== undefined) to(l.pan.pan, o.pan, t, 0.05);
    if (o.hz !== undefined) to(l.lp.frequency, Math.min(20000, o.hz), t, 0.05);
    if (o.rate !== undefined && Math.abs(o.rate - l.rate) > 0.003) {
      l.rate = o.rate;
      to(l.src.playbackRate, l.rate * this.factor(l.follow), t, 0.05);
    }
  }
  endLoop(id: string, tau = 0.1): void {
    const l = this.loops.get(id);
    if (!l) return;
    const t = this.g.ctx.currentTime;
    to(l.gain.gain, 0, t, tau);
    l.src.stop(t + tau * 7);
    this.loops.delete(id);
  }
  /** Loops nobody has mentioned for a while fade out by themselves. */
  tidy(prefix: string, seconds: number): void {
    const t = this.g.ctx.currentTime;
    for (const [id, l] of this.loops) if (id.startsWith(prefix) && t - l.seen > seconds) this.endLoop(id, 0.3);
  }
  clear(): void {
    for (const v of this.pool) this.stop(v);
    for (const id of [...this.loops.keys()]) this.endLoop(id, 0.05);
  }
}
