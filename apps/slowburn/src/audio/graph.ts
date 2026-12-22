/** The mixing desk: buses, two reverbs, the master chain. Built on any BaseAudioContext, so tests can render it offline. */
import { lerp } from '../core/math';
import { cfg, type BusName } from './config';
import { growRoom, roomNow } from './mixer';

/**
 * Glide a parameter without letting its automation list grow: some engines walk the whole list every 128 samples, and we
 * steer these sixty times a second.
 */
export function to(p: AudioParam, v: number, t: number, tau: number): void {
  const now = p.value;
  p.cancelScheduledValues(0);
  p.setValueAtTime(now, t);
  p.setTargetAtTime(v, t, Math.max(tau, 0.001));
}
export function jump(p: AudioParam, v: number, t: number): void {
  p.cancelScheduledValues(0);
  p.setValueAtTime(v, t);
}

export interface Volumes { master: number; music: number; sfx: number }

export class Graph {
  /** Pre-master sum. */
  readonly sum: GainNode;
  readonly master: GainNode;
  readonly bus: Record<BusName, GainNode>;
  readonly worldLp: BiquadFilterNode;
  readonly heroLp: BiquadFilterNode;
  readonly ambience: GainNode;
  /** The world and its echoes: what falls silent in the held breath before time lands. */
  private readonly air: GainNode;
  /** Everything that stops when the game is paused. */
  readonly live: GainNode;
  readonly sfx: GainNode;
  readonly roomIn: GainNode;
  private readonly room: ConvolverNode;
  private readonly roomOut: GainNode;
  private readonly burnSend: GainNode;
  private readonly musicBurn: GainNode;
  /** Decks plug in here. */
  readonly musicIn: GainNode;
  readonly musicLp: BiquadFilterNode;
  readonly musicDuck: GainNode;
  private readonly musicPause: GainNode;
  private readonly musicVol: GainNode;
  private readonly impulses = new Map<string, AudioBuffer>();
  private roomName = '';
  private duckUntil = 0;
  private duckNow = 1;
  /** Meters for the lab. */
  readonly tap: AnalyserNode | null;

  constructor(readonly ctx: BaseAudioContext, meter = false) {
    const gain = (v: number, dest?: AudioNode): GainNode => {
      const g = ctx.createGain();
      g.gain.value = v;
      if (dest) g.connect(dest);
      return g;
    };
    const lowpass = (dest: AudioNode, q = 0.5): BiquadFilterNode => {
      const f = ctx.createBiquadFilter();
      f.type = 'lowpass';
      f.frequency.value = 20000;
      f.Q.value = q;
      f.connect(dest);
      return f;
    };
    // ---- master: rumble filter, limiter, a last soft knee so nothing ever clips, then the volume slider
    this.master = gain(1, ctx.destination);
    const shape = ctx.createWaveShaper();
    shape.curve = softKnee(cfg.master.knee, cfg.master.ceiling);
    shape.connect(this.master);
    const trim = gain(cfg.master.trim / 2, shape); // the curve covers -2..2
    const lim = ctx.createDynamicsCompressor();
    const l = cfg.master.limiter;
    lim.threshold.value = l.threshold;
    lim.knee.value = l.knee;
    lim.ratio.value = l.ratio;
    lim.attack.value = l.attack;
    lim.release.value = l.release;
    lim.connect(trim);
    const hp = ctx.createBiquadFilter();
    hp.type = 'highpass';
    hp.frequency.value = cfg.master.highpass;
    hp.Q.value = 0.6;
    hp.connect(lim);
    this.sum = gain(1, hp);
    this.tap = meter ? ctx.createAnalyser() : null;
    if (this.tap) this.master.connect(this.tap);

    // ---- effects
    this.sfx = gain(1, this.sum);
    this.live = gain(1, this.sfx);
    this.air = gain(1, this.live);
    const burnOut = gain(cfg.wet.burn!, this.air);
    const burn = ctx.createConvolver();
    burn.normalize = false;
    burn.connect(burnOut);
    this.hang('burn', burn);
    const burnTone = ctx.createBiquadFilter(); // keep the low end of the long tail out of the way of the kick and the drop
    burnTone.type = 'highpass';
    burnTone.frequency.value = 190;
    burnTone.connect(burn);
    this.burnSend = gain(0, burnTone);
    this.musicBurn = gain(0, burnTone);
    this.worldLp = lowpass(this.air);
    this.heroLp = lowpass(this.air);
    this.worldLp.connect(this.burnSend);
    this.heroLp.connect(this.burnSend);
    const b = cfg.buses;
    this.bus = { world: gain(b.world, this.worldLp), hero: gain(b.hero, this.heroLp), over: gain(b.over, this.live), ui: gain(b.ui, this.sfx) };
    this.ambience = gain(b.ambience, this.bus.world);
    this.roomOut = gain(0.3, this.air);
    this.room = ctx.createConvolver();
    this.room.normalize = false;
    this.room.connect(this.roomOut);
    const roomTone = ctx.createBiquadFilter();
    roomTone.type = 'highpass';
    roomTone.frequency.value = 140;
    roomTone.connect(this.room);
    this.roomIn = gain(1, roomTone);

    // ---- music
    this.musicVol = gain(b.music, this.sum);
    this.musicPause = gain(1, this.musicVol);
    this.musicDuck = gain(1, this.musicPause);
    this.musicLp = lowpass(this.musicDuck, 0.6);
    this.musicIn = gain(1, this.musicLp);
    this.musicPause.connect(this.musicBurn);
    const musicRoom = gain(cfg.wet.music!, this.roomIn);
    this.musicDuck.connect(musicRoom);
    this.setRoom('street');
  }

  /** Put a reverb in a convolver: now if it has been grown already, otherwise the moment it is. */
  private hang(name: string, into: ConvolverNode): void {
    const rate = this.ctx.sampleRate;
    const put = ([l, r]: [Float32Array, Float32Array]): void => {
      if (into === this.room && this.roomName !== name) return;
      let b = this.impulses.get(name);
      if (!b) {
        b = this.ctx.createBuffer(2, l.length, rate);
        b.copyToChannel(l as Float32Array<ArrayBuffer>, 0);
        b.copyToChannel(r as Float32Array<ArrayBuffer>, 1);
        this.impulses.set(name, b);
      }
      into.buffer = b;
    };
    const ready = roomNow(name, rate);
    if (ready) put(ready);
    else void growRoom(name, cfg.rooms[name]!, rate).then(put).catch(() => undefined);
  }

  setRoom(name: string): void {
    if (name === this.roomName || !cfg.rooms[name]) return;
    this.roomName = name;
    this.hang(name, this.room);
    jump(this.roomOut.gain, cfg.wet[name] ?? 0.3, this.ctx.currentTime);
  }

  /** burn 0..1: muffle the world and move it back, open the long reverb. Slowed sounds overlap far more, so they must be quieter. */
  setBurn(burn: number, t: number): void {
    const b = cfg.burn;
    const mix = (hz: number): number => 20000 * Math.pow(hz / 20000, burn);
    to(this.worldLp.frequency, mix(b.worldHz), t, 0.02);
    to(this.heroLp.frequency, mix(b.heroHz), t, 0.02);
    to(this.bus.world.gain, cfg.buses.world * lerp(1, b.worldLevel, burn), t, 0.03);
    to(this.bus.hero.gain, cfg.buses.hero * lerp(1, b.heroLevel, burn), t, 0.03);
    to(this.burnSend.gain, burn * cfg.wet.sfxBurn!, t, 0.03);
    to(this.musicBurn.gain, burn * cfg.wet.musicBurn!, t, 0.05);
  }

  /** All the air goes out of the room... */
  hush(t: number): void {
    to(this.air.gain, 0.07, t, 0.010);
  }
  /** ...and comes back. */
  breathe(t: number, tau: number): void {
    to(this.air.gain, 1, t, tau);
  }

  /** The music steps back for a moment. Overlapping calls keep the deepest. */
  duck(amount: number, hold: number, t: number): void {
    const want = 1 - Math.min(cfg.duck.max, amount);
    if (t < this.duckUntil && want >= this.duckNow) return;
    this.duckNow = want;
    this.duckUntil = t + hold;
    const p = this.musicDuck.gain;
    const now = p.value;
    p.cancelScheduledValues(0);
    p.setValueAtTime(now, t);
    p.setTargetAtTime(want, t, cfg.duck.attack);
    p.setTargetAtTime(1, t + hold, cfg.duck.release * (1 + amount));
  }

  setPaused(p: boolean): void {
    const t = this.ctx.currentTime;
    to(this.live.gain, p ? 0 : 1, t, p ? 0.03 : 0.05);
    to(this.musicPause.gain, p ? 0.34 : 1, t, 0.12);
  }

  setVolumes(v: Volumes): void {
    const t = this.ctx.currentTime;
    // The ear hears level in decibels: a squared slider feels even all the way down.
    to(this.master.gain, v.master * v.master, t, 0.03);
    to(this.musicVol.gain, cfg.buses.music * v.music * v.music, t, 0.03);
    to(this.sfx.gain, v.sfx * v.sfx, t, 0.03);
  }
}

/** Straight up to `knee`, then bends over and never passes `ceiling`. Input -2..2 is mapped onto the curve's -1..1. */
export function softKnee(knee: number, ceiling: number): Float32Array<ArrayBuffer> {
  const n = 4097;
  const c = new Float32Array(n);
  const room = ceiling - knee;
  for (let i = 0; i < n; i++) {
    const x = ((i / (n - 1)) * 2 - 1) * 2;
    const a = Math.abs(x);
    const y = a <= knee ? a : knee + room * Math.tanh((a - knee) / room);
    c[i] = x < 0 ? -y : y;
  }
  return c;
}
