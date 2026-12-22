/**
 * Sound for SLOWBURN. `createAudio(base)` returns the AudioApi of the contracts; `base` is the folder that holds
 * index.json. Nothing here throws without a context: before the first gesture every call simply remembers what it was told.
 */
import type { Vector3 } from 'three';
import type { AudioApi, EnemyType, EventBus, EventName, GameEvents, LevelId, PropDef, StyleKind, Surface, TimeState, WeaponId } from '../core/contracts';
import { clamp, clamp01, lerp, Rng, smooth } from '../core/math';
import { Bank, type Progress } from './bank';
import { cfg, dB, type Layer, type LevelDef, type SoundDef } from './config';
import { Graph, type Volumes } from './graph';
import { growRoom, mix, pause } from './mixer';
import { Music, pulseAt } from './music';
import { silentKeeper, ignoreSilentSwitch } from './silent';
import { RATE, type Clip, type Score } from './types';
import { Voices, type Follow, type Shot, type Voice } from './voices';

type Vec = { x: number; y: number; z: number };
type Machine = { readonly id: number; readonly type: EnemyType; alive: boolean; present: boolean; readonly pos: Vec };

export interface SlowburnAudio extends AudioApi {
  /** Optional, every frame: pass the AI's enemies and rotors, servos and spinning barrels stay on the machines that make them.
   *  Without it they are placed from the events alone. */
  machines(list: readonly Machine[]): void;
  /** For the lab and tests. */
  readonly inside: { voices: Voices | null; music: Music | null; graph: Graph | null; bank: Bank };
}
export interface AudioOptions {
  /** Render somewhere other than the speakers (tests). */
  context?: BaseAudioContext;
  meter?: boolean;
}

interface Limit { last: number; tokens: number; run: number; take: number }
interface Foe { type: EnemyType | null; x: number; y: number; z: number; t: number }
interface Pane { area: number; kind: string }

const HERO_FLOOR: Record<string, Surface> = { lantern: 'asphalt', choir: 'wood', tower: 'marble', helipad: 'concrete' };
const WETTABLE: Partial<Record<Surface, 1>> = { asphalt: 1, concrete: 1, tile: 1, metal: 1, dirt: 1, wood: 1 };
const BIG: Partial<Record<StyleKind, 1>> = { throughglass: 1, bowled: 1, lastdown: 1, longthrow: 1, multi: 1 };
const ZERO: Vec = { x: 0, y: 0, z: 0 };

class Sound implements SlowburnAudio {
  private readonly bank: Bank;
  private readonly root: string;
  private ctx: AudioContext | null = null;
  private g: Graph | null = null;
  private v: Voices | null = null;
  private m: Music | null = null;
  private failed = false;
  private hidden = false;
  private paused = false;
  private woken = false;
  private stuckAt = -1;
  private stuckFor = 0;
  private vol: Volumes = { master: 1, music: 1, sfx: 1 };
  private readonly rng = new Rng(0x51b0);

  private level = 'title';
  private def: LevelDef = cfg.levels.title!;
  private wantTrack: string | null = null;
  private wantLevel = 0;
  private readonly scores = new Map<string, Score>();
  private readonly building = new Map<string, Promise<void>>();
  private props: Record<string, PropDef> = {};
  private panes = new Map<string, Pane>();

  // listener: the camera
  private lx = 0;
  private ly = 0;
  private lz = 0;
  private fx = 0;
  private fz = 1;
  private rx = -1;
  private rz = 0;

  private burn = 0;
  private burnSent = -1;
  private slowOn = false;
  private softSlow = false;
  private snapping = false;
  private enteredAt = -9;
  private heartAt = 0;
  private breathAt = 0;
  private breathOut = false;
  private lowUntil = -1;
  private low = 0;
  private lowBeatAt = 0;
  private downAt = -9;
  private floor: Surface = 'concrete';
  private twinSide = 0;
  private readonly foes = new Map<number, Foe>();
  private readonly limits = new Map<string, Limit>();
  private spotAt: number[] = [];
  private fallback = 0;
  private pulse = 0;
  private readonly off: (() => void)[] = [];
  private readonly shot: Shot = { buffer: null as unknown as AudioBuffer, bus: 'world', gain: 1, pan: 0, hz: 20000, send: 0, rate: 1, delay: 0, prio: 0, follow: 0, tag: '' };

  constructor(base: string, private readonly opt: AudioOptions) {
    const b = base === '' || base.endsWith('/') ? base : `${base}/`;
    this.bank = new Bank(b);
    this.root = b.replace(/audio\/$/, '');
    // Grown in the worker while the title loads, so the first tap has nothing to compute.
    if (!opt.context && typeof Worker !== 'undefined') for (const r of ['burn', 'street']) growRoom(r, cfg.rooms[r]!, RATE).catch(() => undefined);
    if (opt.context) this.bind(opt.context);
    if (typeof document !== 'undefined' && !opt.context) {
      document.addEventListener('visibilitychange', () => this.setHidden(document.hidden));
      window.addEventListener('pageshow', () => this.setHidden(document.hidden));
    }
  }

  get inside(): SlowburnAudio['inside'] {
    return { voices: this.v, music: this.m, graph: this.g, bank: this.bank };
  }
  get beat(): number {
    return this.pulse;
  }

  // ================================================================ context
  private bind(ctx: BaseAudioContext): void {
    this.g = new Graph(ctx, this.opt.meter);
    this.v = new Voices(this.g);
    this.m = new Music(this.g);
    this.g.setVolumes(this.vol);
    if (this.paused) this.g.setPaused(true);
    this.enter(this.level);
    this.m.set(this.wantTrack, this.wantLevel);
  }

  unlock(): void {
    if (this.failed || this.hidden || this.opt.context) return;
    try {
      if (!this.ctx) {
        const w = window as unknown as { AudioContext?: typeof AudioContext; webkitAudioContext?: typeof AudioContext };
        const C = w.AudioContext ?? w.webkitAudioContext;
        if (!C) {
          this.failed = true;
          return;
        }
        const ctx = new C({ latencyHint: 'interactive' });
        this.ctx = ctx;
        ctx.onstatechange = () => {
          // iOS says 'interrupted' for calls, alarms and Siri. Try now, and again on the next touch.
          if ((ctx.state as string) === 'interrupted' && !this.hidden) ctx.resume().catch(() => undefined);
        };
        this.bind(ctx);
        this.bank.awake();
        this.failedAt.clear();
        for (const l of [...this.again]) this.load(l).catch(() => undefined);
        if (this.wantTrack && this.bank.index && !this.building.has(this.wantTrack)) this.build(this.wantTrack).catch(() => undefined);
      }
      const ctx = this.ctx;
      if (ctx.state !== 'running') ctx.resume().catch(() => undefined);
      else if (this.stuckFor > 1) {
        // Running, but the clock is not moving: iOS after some interruptions. Off and on again, inside this gesture.
        this.stuckFor = 0;
        ctx.suspend().then(() => ctx.resume()).catch(() => undefined);
      }
      if (!this.woken) {
        this.woken = true;
        ignoreSilentSwitch();
        // Playing something, anything, inside the gesture is what really opens the output on iOS.
        const s = ctx.createBufferSource();
        s.buffer = ctx.createBuffer(1, 1, ctx.sampleRate);
        s.connect(ctx.destination);
        s.start();
      }
    } catch (err) {
      this.failed = true;
      console.warn('Sound is off:', err);
    }
  }

  private setHidden(h: boolean): void {
    if (h === this.hidden) return;
    this.hidden = h;
    silentKeeper(h);
    const ctx = this.ctx;
    if (!ctx) return;
    if (h) ctx.suspend().catch(() => undefined);
    else if (this.woken) ctx.resume().catch(() => undefined);
  }

  setPaused(p: boolean): void {
    this.paused = p;
    this.g?.setPaused(p);
  }
  setVolumes(v: Volumes): void {
    this.vol = { master: clamp01(v.master), music: clamp01(v.music), sfx: clamp01(v.sfx) };
    this.g?.setVolumes(this.vol);
  }

  // ================================================================ loading
  /** Loads that failed, perhaps because the phone would not decode yet: asked for again at the first touch. */
  private readonly again = new Set<LevelId | 'title'>();
  async load(level: LevelId | 'title', onProgress?: Progress): Promise<void> {
    try {
      await this.fetch(level, onProgress);
      this.again.delete(level);
    } catch (err) {
      this.again.add(level);
      throw err;
    }
  }
  private async fetch(level: LevelId | 'title', onProgress?: Progress): Promise<void> {
    const id = cfg.alias[level] ?? level;
    const ix = await this.bank.open();
    const packs = ix.levels[id] ?? [];
    const track = cfg.levels[id]?.music ?? id;
    const score = this.scoreOf(track);
    const need = packs.map((p) => ix.packs[p]!.bytes);
    const total = need.reduce((a, b) => a + b, 0) || 1;
    let got = 0;
    const count = (n: number): void => {
      got += n;
      onProgress?.(Math.min(0.9, (got / total) * 0.9));
    };
    const tune = new Set((await score).clips.map((c) => c.pack));
    const effects = Promise.all(packs.filter((p) => !tune.has(p) && !p.startsWith('kit')).map((p) => this.bank.effects(p, count)));
    const music = this.build(track, count);
    music.catch(() => undefined);
    if (level !== 'title') void this.describe(level);
    await effects;
    if (id === 'title') {
      // The menu must not wait for its music; it begins by itself when it is ready.
      onProgress?.(1);
      return;
    }
    this.enter(id);
    await music;
    onProgress?.(1);
    for (const t of [...(this.m?.tracks.keys() ?? []), ...this.scores.keys()]) {
      if (t === track || t === 'title') continue;
      this.m?.drop(t);
      this.scores.delete(t);
      this.building.delete(t);
      this.ready.delete(t);
    }
    // More takes and the rarer foes come in quietly behind the game, one at a time.
    if (this.trickling) return;
    this.trickling = true;
    void (async () => {
      if (!this.opt.context) await new Promise((r) => setTimeout(r, 2500));
      for (const p of ix.later) if (ix.packs[p]) await this.bank.effects(p).catch(() => undefined);
      this.trickling = false;
    })();
  }
  private trickling = false;

  private async scoreOf(track: string): Promise<Score> {
    let s = this.scores.get(track);
    if (!s) {
      s = await this.bank.score(track);
      this.scores.set(track, s);
    }
    return s;
  }

  private readonly ready = new Map<string, (AudioBuffer | null)[]>();
  /** When a track last failed to load: tried again after a while or at the first touch, never every frame. */
  private readonly failedAt = new Map<string, number>();
  /** Fetch a track's clips and have its stems mixed (in the worker). */
  private build(track: string, count?: (n: number) => void): Promise<void> {
    let p = this.building.get(track);
    if (p) return p;
    p = (async () => {
      const score = await this.scoreOf(track);
      const names = [...new Set(score.clips.map((c) => c.pack))];
      const packs = new Map<string, Map<string, Clip[]>>();
      await Promise.all(names.map(async (n) => void packs.set(n, await this.bank.clips(n, count))));
      const ch = await mix(score, score.clips.map((c) => packs.get(c.pack)?.get(c.name)?.[0] ?? null));
      for (const n of names) if (!n.startsWith('kit')) this.bank.release(n);
      const stems: (AudioBuffer | null)[] = [];
      for (let i = 0; i < 3; i++) {
        if (!ch[i * 2]!.length) {
          stems.push(null);
          continue;
        }
        const b = new AudioBuffer({ length: score.length, numberOfChannels: 2, sampleRate: RATE });
        for (const c of [0, 1]) {
          b.copyToChannel(ch[i * 2 + c]! as Float32Array<ArrayBuffer>, c);
          ch[i * 2 + c] = new Float32Array(0); // let go of each piece as soon as it is copied
          await pause();
        }
        stems.push(b);
      }
      this.ready.set(track, stems);
      this.m?.add({ id: track, score, stems });
    })();
    p.catch(() => {
      this.building.delete(track);
      this.failedAt.set(track, performance.now());
    });
    this.building.set(track, p);
    return p;
  }

  /** What props are made of and how big the panes are, from the same files the game uses. */
  private async describe(level: string): Promise<void> {
    const json = async <T>(url: string): Promise<T | null> => {
      try {
        const r = await fetch(url);
        return r.ok && !(r.headers.get('content-type') ?? '').startsWith('text/html') ? ((await r.json()) as T) : null;
      } catch {
        return null;
      }
    };
    const props = await json<Record<string, PropDef>>(`${this.root}props/props.json`);
    if (props) this.props = props;
    const data = await json<{ glass?: { id: string; size: [number, number, number]; kind: string }[] }>(`${this.root}levels/${level}/level.json`);
    this.panes = new Map((data?.glass ?? []).map((p) => [p.id, { area: p.size[0] * p.size[1], kind: p.kind }]));
  }

  /** Move into a place: its reverb, its air, its wall. */
  private enter(id: string): void {
    this.level = id;
    this.def = cfg.levels[id] ?? cfg.levels.title!;
    this.floor = HERO_FLOOR[id] ?? 'concrete';
    this.foes.clear();
    this.spotAt = (this.def.spots ?? []).map((s) => this.clock() + this.rng.range(s[1], s[2]));
    if (!this.g || !this.v || !this.m) return;
    this.g.setRoom(this.def.room);
    for (const id2 of [...this.v.loops.keys()]) this.v.endLoop(id2, 0.4);
    for (const [t, stems] of this.ready) if (!this.m.tracks.has(t) && this.scores.has(t)) this.m.add({ id: t, score: this.scores.get(t)!, stems });
    this.m.setMuffle(this.def.muffle);
    this.beds(1.2);
  }
  private beds(tau: number): void {
    const v = this.v, g = this.g;
    if (!v || !g) return;
    const out = this.def.outside && !this.m?.inside;
    for (const [name, db] of this.def.beds) this.bed(name, db - (out ? 9 : 0), tau);
    for (const [name, db] of this.def.outside ?? []) {
      if (out) this.bed(name, db, tau);
      else v.endLoop(name, tau);
    }
  }
  private bed(name: string, db: number, tau: number): void {
    this.v!.loop(name, this.take(name, -1), this.g!.ambience, { gain: dB(db), follow: 1, tau });
  }

  // ================================================================ playing
  private clock(): number {
    return this.g ? this.g.ctx.currentTime : this.fallback;
  }
  private take(name: string, which: number): AudioBuffer | null {
    const list = this.bank.buffers.get(name);
    if (!list || !list.length) return null;
    return list[which < 0 ? 0 : which % list.length]!;
  }

  /**
   * Play a named sound. pos null = at the listener.
   * Returns the last voice used, or null when it was too far, too soon, not loaded, or there is no context.
   */
  private play(name: string, pos: Vec | null, db = 0, rate = 1, delay = 0, tag = '', take = -1): Voice | null {
    const v = this.v, g = this.g;
    const def = cfg.sounds[name];
    if (!v || !g || !def || this.hidden) return null;
    const now = g.ctx.currentTime;
    let lim = this.limits.get(name);
    if (!lim) this.limits.set(name, (lim = { last: -9, tokens: def.burst ?? 0, run: 0, take: this.rng.int(8) }));
    if (def.gap && now - lim.last < def.gap) return null;
    if (def.burst) {
      lim.tokens = Math.min(def.burst, lim.tokens + ((now - lim.last) * def.burst) / 0.25);
      if (lim.tokens < 1) return null;
      lim.tokens--;
    }
    // A volley of the same thing: each next one steps back a little, so nine pellets are a texture and not a wall.
    lim.run = now - lim.last < 0.07 ? lim.run + 1 : 0;
    lim.last = now;

    const L = cfg.listener;
    let gain = dB(def.db + db - Math.min(7, lim.run * 1.9));
    let pan = 0, hz = 20000, near = 1;
    if (pos) {
      const dx = pos.x - this.lx, dy = pos.y - this.ly, dz = pos.z - this.lz;
      const d = Math.sqrt(dx * dx + dy * dy + dz * dz);
      const ref = def.near ?? L.near, far = def.far ?? L.far;
      if (d >= far) return null;
      if (d > ref) {
        gain *= ref / (ref + L.rolloff * (d - ref));
        gain *= smooth(clamp01((far - d) / (far * 0.25)));
        hz = 20000 * Math.exp(-L.air * (d - ref));
      }
      const flat = Math.sqrt(dx * dx + dz * dz);
      if (flat > 0.05) {
        pan = ((dx * this.rx + dz * this.rz) / flat) * L.pan * clamp01(flat / L.panNear);
        const back = -(dx * this.fx + dz * this.fz) / flat;
        if (back > 0) {
          gain *= lerp(1, L.behind, back);
          hz *= lerp(1, L.behindHz, back);
        }
      }
      near = clamp01(ref / Math.max(d, 0.01));
    }
    const bus = def.bus ?? 'world';
    const s = this.shot;
    s.bus = bus;
    s.pan = clamp(pan, -1, 1);
    s.hz = hz;
    // Distance is mostly reverb: the dry sound falls away faster than the room does.
    s.send = (def.send ?? 0) * lerp(1.7, 1, near);
    s.prio = def.prio;
    s.follow = (bus === 'world' ? 1 : bus === 'hero' ? 2 : 0) as Follow;
    s.tag = tag;
    const wobble = def.vary ? 1 + this.rng.range(-def.vary, def.vary) : 1;
    const layers: readonly Layer[] = def.use ?? [[name]];
    let last: Voice | null = null;
    for (const [clip, cdb, cdelay, crate] of layers) {
      const list = this.bank.buffers.get(clip);
      if (!list || !list.length) continue;
      // Never the same take twice running.
      const n = take >= 0 ? take : lim.take + 1 + (list.length > 2 ? this.rng.int(list.length - 1) : 0);
      lim.take = n % list.length;
      s.buffer = list[n % list.length]!;
      s.gain = gain * (cdb ? dB(cdb) : 1);
      s.rate = rate * wobble * (crate ?? 1);
      s.delay = delay + (cdelay ?? 0);
      last = v.play(s) ?? last;
    }
    if (last && def.duck) g.duck(def.duck * Math.min(1, gain), 0.10 + def.duck * 0.2, now);
    return last;
  }

  /** A sequence of small sounds: reloads, drawing a gun. */
  private sequence(layers: readonly Layer[], tag: string): void {
    for (const [name, db, delay, rate] of layers) this.play(name, null, db ?? 0, rate ?? 1, (delay ?? 0) / Math.max(0.4, this.v?.hero ?? 1), tag);
  }

  ui(name: 'tap' | 'back' | 'start' | 'upgrade' | 'denied' | 'card' | 'tick'): void {
    this.play(`ui.${name}`, null);
  }

  music(track: LevelId | 'title' | null, intensity: number): void {
    this.wantTrack = track === null ? null : (cfg.levels[cfg.alias[track] ?? track]?.music ?? null);
    this.wantLevel = clamp01(intensity);
    if (track === 'title' && this.level !== 'title') this.enter('title');
    else if (track && track !== 'title' && this.level === 'title') this.enter(cfg.alias[track] ?? track);
    if (this.wantTrack && !this.building.has(this.wantTrack) && this.bank.index && performance.now() - (this.failedAt.get(this.wantTrack) ?? -1e9) > 20000) this.build(this.wantTrack).catch(() => undefined);
    this.m?.set(this.wantTrack, this.wantLevel);
    // The title's stems are 40 MB nobody is listening to during a fight. They are mixed again on the way back.
    if (track !== 'title' && this.ready.has('title') && this.m && this.m.playing === this.wantTrack) {
      this.m.drop('title');
      this.ready.delete('title');
      this.building.delete('title');
    }
  }

  // ================================================================ every frame
  update(time: TimeState, pos: Vector3, forward: Vector3): void {
    this.lx = pos.x;
    this.ly = pos.y;
    this.lz = pos.z;
    const f = Math.hypot(forward.x, forward.z);
    if (f > 1e-4) {
      this.fx = forward.x / f;
      this.fz = forward.z / f;
      this.rx = -this.fz;
      this.rz = this.fx;
    }
    this.burn = time.burn;
    const g = this.g, v = this.v, m = this.m;
    this.fallback += time.realDt;
    if (!g || !v || !m) {
      this.blink(time);
      return;
    }
    const t = g.ctx.currentTime;
    if (this.ctx) {
      this.stuckFor = this.ctx.state === 'running' && t === this.stuckAt ? this.stuckFor + time.realDt : 0;
      this.stuckAt = t;
    }
    if (this.paused) return;
    const b = cfg.burn;
    // ---- time: bend whatever is sounding
    if (Math.abs(time.burn - this.burnSent) > 0.012 || (time.burn === 0 && this.burnSent !== 0) || (time.burn > 0.985 && this.burnSent < 0.985)) {
      this.burnSent = time.burn;
      g.setBurn(time.burn, t);
    }
    const deep = smooth(clamp01(time.burn * 2.2));
    const world = Math.max(this.snapping ? b.snap : b.worldFloor, Math.pow(Math.max(time.scale, 0.001), Math.log(b.world) / Math.log(0.16)));
    v.bend(lerp(1, world, deep), lerp(1, b.hero, deep));

    // ---- Slowburn that nobody announced: the slow look at the last one falling, or a restart in the middle of one
    if (!this.slowOn && time.burn > 0.35 && time.scale < 0.4) this.sink(true, t);
    else if (this.slowOn && time.burn < 0.05 && t - this.enteredAt > 0.4) this.surface(t);
    if (this.slowOn && !this.snapping && time.burn > 0.45 && time.scale < 0.095) this.gasp(t);
    if (this.slowOn && !this.snapping) {
      if (t >= this.heartAt) {
        this.heartAt = t + b.heart;
        this.play('slow.heart', null, this.softSlow ? -4 : 0);
      }
      if (t >= this.breathAt) {
        this.play('slow.breath', null, this.softSlow ? -5 : 0, 1, 0, '', this.breathOut ? 1 : 0);
        this.breathAt = t + b.breath * (this.breathOut ? 0.58 : 0.42);
        this.breathOut = !this.breathOut;
      }
    } else if (this.low > 0 && t < this.lowUntil && !this.slowOn) {
      if (t >= this.lowBeatAt) {
        this.lowBeatAt = t + lerp(0.86, 0.58, this.low);
        this.play('slow.heart', null, lerp(-7, -1, this.low), 1.22);
      }
    }
    // ---- the place
    const spots = this.def.spots;
    if (spots) {
      for (let i = 0; i < spots.length; i++) {
        if (t < this.spotAt[i]!) continue;
        const s = spots[i]!;
        this.spotAt[i] = t + this.rng.range(s[1], s[2]);
        const a = this.rng.range(0, 6.283);
        SPOT.x = this.lx + Math.cos(a) * s[4];
        SPOT.y = this.ly + 2;
        SPOT.z = this.lz + Math.sin(a) * s[4];
        this.play(s[0], SPOT, s[3]);
      }
    }
    v.tidy('drone', 5);
    v.tidy('sniper', 0.35);
    v.tidy('boss', 2.5);
    m.tick();
    // ---- lights follow what is leaving the speaker now, not what we have just queued
    if (m.playing && (g.ctx.state === 'running' || this.opt.context)) this.pulse = m.beat(t - this.latency());
    else this.blink(time);
  }

  private latency(): number {
    const c = this.ctx as (AudioContext & { outputLatency?: number }) | null;
    if (!c) return 0;
    const l = c.outputLatency || c.baseLatency || 0;
    return l > 0 && l < 0.4 ? l : 0;
  }

  /** Muted, locked or without Web Audio the club still pulses, on the game's own clock. */
  private blink(time: TimeState): void {
    const s = this.wantTrack ? this.scores.get(this.wantTrack) : undefined;
    this.pulse = s ? pulseAt(s, this.fallback, 0.15) * (0.55 + 0.45 * Math.min(1, this.wantLevel * 1.6)) : this.wantTrack ? Math.exp(-((time.real * 2) % 1) * 3.4) * 0.6 : 0;
  }

  // ================================================================ Slowburn
  private sink(soft: boolean, t: number): void {
    const g = this.g!, v = this.v!;
    this.slowOn = true;
    this.softSlow = soft;
    this.snapping = false;
    this.enteredAt = t;
    this.heartAt = t + (soft ? 0.45 : 0.62);
    this.breathAt = t + 1.15;
    this.breathOut = true;
    if (!soft) this.play('slow.enter', null);
    else if (t - this.downAt > 0.5) this.play('slow.enter', null, -8, 0.9);
    v.loop('hold', this.take('slow.hold', 0), g.live, { gain: dB(soft ? -3 : 0) * cfg.burn.hold, tau: 0.35 });
    this.m!.sink(soft);
  }
  /** The 75 ms of stillness before time lands. */
  private gasp(t: number): void {
    this.snapping = true;
    this.play('slow.gasp', null, this.softSlow ? -4 : 0, 1, 0, 'gasp');
    this.g!.hush(t);
    this.v!.endLoop('hold', 0.02);
    this.m!.vacuum();
  }
  private land(t: number): void {
    const g = this.g!, v = this.v!;
    v.cut('gasp', 0.006);
    this.play('slow.crack', null, this.softSlow ? -3 : 0);
    g.breathe(t, 0.004);
    v.endLoop('hold', 0.06);
    this.m!.slam();
    this.slowOn = this.snapping = false;
  }
  private surface(t: number): void {
    this.g!.breathe(t, 0.05);
    this.v!.endLoop('hold', 0.2);
    this.m!.rise();
    this.slowOn = this.snapping = false;
  }

  // ================================================================ events
  attach(bus: EventBus): void {
    for (const f of this.off.splice(0)) f();
    const on = <K extends EventName>(name: K, fn: (e: GameEvents[K]) => void): void => {
      this.off.push(bus.on(name, (e) => {
        if (this.v) fn(e);
      }));
    };
    const slow = (): boolean => this.burn > 0.4;

    on('shot', (e) => {
      if (e.owner === 'hero') return this.heroShot(e.weapon as WeaponId);
      const type = e.weapon as EnemyType;
      this.know(e.owner, type, e.pos);
      if (type === 'boss') this.barrels(e.pos);
      this.play(cfg.foes[type] ?? 'foe.smg', e.pos);
    });
    on('bulletWorld', (e) => {
      if (e.surface === 'glass') return; // glassHit says it better
      const s = cfg.surfaces[e.surface] ?? cfg.surfaces.concrete;
      this.play(s.hit, e.pos, e.heroShot ? 0 : -2.5);
      const graze = 1 - Math.abs(e.dir.x * e.normal.x + e.dir.y * e.normal.y + e.dir.z * e.normal.z);
      if (this.rng.next() < s.ricochet * (0.35 + 1.5 * graze)) this.play('ricochet', e.pos);
    });
    on('bulletActor', (e) => {
      // Banked hits climb the scale of the track; the first one starts an octave down in Slowburn, where there is room to climb.
      const key = this.def.key, n = Math.max(0, Math.round(e.stack));
      const step = n > 0 ? Math.min(n - 1, key.length * 2 - 1) : -1;
      const semis = step >= 0 ? key[step % key.length]! + 12 * Math.floor(step / key.length) - (slow() ? 12 : 0) : e.airborne ? 7 : slow() ? -12 : 0;
      this.play('hit.armour', e.pos, e.damage > 60 ? 1.5 : e.damage < 20 ? -2.5 : 0, Math.pow(2, semis / 12));
      if (e.zone === 'head') this.play('hit.head', e.pos, e.killed ? 1.5 : -3, slow() ? 0.75 : 1);
    });
    on('nearMiss', (e) => {
      if (!slow()) return void this.play('miss.fast', e.pos);
      const p = this.play('miss.slow', null);
      if (!p) return;
      // It crosses from where it came from to where it is going.
      const t = this.g!.ctx.currentTime, len = 1.0;
      p.pan.pan.cancelScheduledValues(0);
      p.pan.pan.setValueAtTime(this.side(e.pos.x - e.dir.x * 5, e.pos.z - e.dir.z * 5), t);
      p.pan.pan.linearRampToValueAtTime(this.side(e.pos.x + e.dir.x * 3, e.pos.z + e.dir.z * 3), t + len);
    });
    on('heroHurt', (e) => {
      this.play('hero.hurt', null, clamp(lerp(-6, 1.5, e.amount / 26), -6, 1.5));
      const hp = e.hp > 1.5 ? e.hp / 100 : e.hp;
      this.low = clamp01((0.42 - hp) / 0.42);
      this.lowUntil = this.clock() + 6;
    });
    on('heroHeal', (e) => {
      this.lowUntil = -1;
      if (e.amount >= 20) this.play('heal', null);
    });
    on('heroDown', () => {
      const t = this.clock();
      this.downAt = t;
      this.lowUntil = -1;
      this.play('hero.down', null);
      this.g!.duck(0.6, 1.6, t);
    });
    on('enemyDown', (e) => {
      const last = e.left === 0;
      this.play('hit.ko', e.pos, last ? 2.5 : e.airborne ? 1 : 0, last ? 0.82 : 1);
      if (e.weapon === 'physics') this.play('body.bowl', e.pos);
      if (e.type === 'drone') this.v!.endLoop(`drone${e.id}`, 0.08);
      if (e.type === 'boss') this.v!.endLoop('boss', 0.2);
      this.v!.endLoop(`sniper${e.id}`, 0.05);
      this.foes.delete(e.id);
    });
    on('launch', (e) => {
      const k = clamp01((e.speed - 3) / 12);
      this.play('body.launch', e.pos, lerp(-6, 2, k), lerp(1.16, 0.84, k), this.rng.range(0, 0.018));
    });
    on('bodyImpact', (e) => {
      if (e.speed < 1.8) return;
      const s = cfg.surfaces[e.surface] ?? cfg.surfaces.concrete;
      if (e.speed < 4.6) return void this.play('body.fall', e.pos, lerp(-10, -1, (e.speed - 1.8) / 2.8));
      const k = clamp01((e.speed - 4.6) / 9);
      this.play(s.slam, e.pos, lerp(-6, 2.5, k), lerp(1.12, 0.9, k));
      if (this.def.wet && e.surface !== 'wood') this.play('step.wet', e.pos, 7, 0.7);
    });
    on('propImpact', (e) => {
      if (e.speed < 1.2) return;
      const p = this.props[e.type];
      const s = cfg.surfaces[p?.surface ?? guess(e.type)];
      const heavy = clamp01((p?.mass ?? 12) / 60);
      this.play(s.hit, e.pos, lerp(-12, -1, clamp01((e.speed - 1.2) / 8)), lerp(0.92, 0.62, heavy));
    });
    on('propBreak', (e) => {
      const p = this.props[e.type];
      const how = p?.breaks ?? 'none';
      const kind = how === 'planks' ? 'wood' : how === 'none' || how === 'explode' ? guess(e.type) : how;
      if (how === 'explode') return void this.play('break.metal', e.pos, -3, 0.85); // the explosion event does the talking
      if (kind === 'glass') this.play('glass.small', e.pos);
      else this.play(cfg.sounds[`break.${kind}`] ? `break.${kind}` : 'break.wood', e.pos, 0, lerp(1.12, 0.84, clamp01((p?.mass ?? 12) / 50)));
    });
    on('glassHit', (e) => void this.play('glass.crack', e.pos, lerp(-3, 1.5, clamp01(e.crack))));
    on('glassBreak', (e) => {
      const p = this.panes.get(e.id);
      const area = p?.area ?? 2.2;
      const name = area < 0.9 ? 'glass.small' : area < 3.4 ? 'glass.mid' : 'glass.big';
      this.play(name, e.pos, clamp((e.force - 6) * 0.25, -2, 2), p?.kind === 'mirror' ? 1.1 : 1);
      if (p?.kind === 'tank') this.play('splash', e.pos, 3);
    });
    on('neonBreak', (e) => void this.play('neon.burst', e.pos));
    on('explosion', (e) => {
      const name = e.kind === 'shunt' ? 'boom.shunt' : e.kind === 'boss' ? 'boom.boss' : e.kind === 'drone' ? 'boom.drone' : 'boom.near';
      const db = clamp((e.power - 1) * 3 + (e.radius - 4) * 0.4, -4, 4);
      const d = Math.hypot(e.pos.x - this.lx, e.pos.z - this.lz);
      this.play(name, e.pos, db - clamp((d - 14) * 0.35, 0, 9));
      if (d > 9) this.play('boom.far', e.pos, db + clamp((d - 20) * 0.2, -4, 2));
    });
    on('slowburn', (e) => {
      const t = this.g!.ctx.currentTime;
      if (e.on) {
        if (this.slowOn && !this.softSlow) return;
        this.sink(false, t);
      } else if (this.slowOn) this.land(t);
    });
    on('dive', (e) => void this.play('dive', e.pos, 0, 1));
    on('land', (e) => {
      if (e.surface) this.floor = e.who === 'hero' ? e.surface : this.floor;
      if (e.who !== 'hero') return void this.play(this.foes.get(e.who)?.type === 'boss' ? 'boss.step' : 'body.fall', e.pos, clamp(e.speed * 0.4 - 3, -4, 4), 0.9);
      this.play('land', e.pos, clamp(lerp(-5, 1, e.speed / 9), -5, 2));
      if (this.def.wet && WETTABLE[e.surface]) this.play('splash', e.pos, -5, 1.1);
    });
    on('footstep', (e) => {
      const s = cfg.surfaces[e.surface] ?? cfg.surfaces.concrete;
      if (e.who === 'hero') this.floor = e.surface;
      const foe = e.who === 'hero' ? null : this.foes.get(e.who);
      if (foe) this.know(e.who as number, foe.type, e.pos);
      if (foe?.type === 'boss') {
        this.play('boss.step', e.pos);
        if (this.rng.next() < 0.45) this.play('boss.servo', e.pos, -5);
        return;
      }
      const db = clamp((e.speed - 3.2) * 1.4, -5, 3.5) - (e.who === 'hero' ? 0 : 3.5) + (foe?.type === 'heavy' ? 6 : 0);
      this.play(s.step, e.pos, db, foe?.type === 'heavy' ? 0.72 : 1);
      if (this.def.wet && WETTABLE[e.surface]) this.play('step.wet', e.pos, db);
    });
    on('weaponSwitch', (e) => {
      this.v!.cut('reload');
      this.sequence(cfg.switch[e.weapon] ?? [], 'switch');
    });
    on('reload', (e) => {
      const r = cfg.reload[e.weapon];
      if (r) this.sequence(e.phase === 'start' ? r.start : r.done, 'reload');
    });
    on('dryFire', () => void this.play('mech.dry', null));
    on('pickup', (e) => void this.play(e.kind === 'health' ? 'pickup.health' : e.kind === 'burn' ? 'pickup.burn' : 'pickup.weapon', null));
    on('style', (e) => {
      if (e.kind === 'headshot' || e.kind === 'juggle') return; // the hit already rang
      const key = this.def.key;
      const n = Math.max(0, Math.round(e.count) - 1);
      const r = Math.pow(2, (key[n % key.length]! + 12 * Math.min(1, Math.floor(n / key.length))) / 12);
      this.play('style.ping', null, BIG[e.kind] ? 1 : -4, r);
      if (BIG[e.kind]) this.play('style.ping', null, -1, r * 1.4983, 0.075);
      if (e.kind === 'bowled') this.play('body.bowl', e.pos);
    });
    on('encounterStart', () => {
      this.play('sting.start', null);
      if (this.m!.inside) return;
      this.m!.goInside();
      this.beds(0.5);
    });
    on('encounterClear', () => void this.play('sting.clear', null, 0, 1, 0.25));
    on('gate', (e) => void this.play(e.open ? 'gate.open' : 'gate.shut', e.pos));
    on('enemyAlert', (e) => {
      const f = this.foes.get(e.id);
      this.know(e.id, f?.type ?? null, e.pos);
      if (f?.type !== 'drone') this.play(`alert.${e.faction}`, e.pos);
    });
    on('sniperAim', (e) => {
      const id = `sniper${e.id}`;
      const v = this.v!;
      if (e.charge <= 0) return v.endLoop(id, 0.05);
      const lim = this.limits.get(id) ?? { last: 0, tokens: 0, run: 0, take: 0 };
      this.limits.set(id, lim);
      const pan = this.side(e.from.x, e.from.z);
      v.loop(id, this.take('sniper.loop', 0), this.g!.bus.over, { gain: dB(lerp(-20, -3, e.charge)), rate: lerp(0.62, 1.7, e.charge * e.charge), pan, hz: lerp(1800, 9000, e.charge), send: 0.35, tau: 0.05 });
      if (e.charge > 0.8 && lim.tokens < 0.8) this.play('sniper.lock', e.from, 0, 1);
      lim.tokens = e.charge;
    });
    on('bossPhase', (e) => {
      this.play('boss.phase', null, 0, 1 - 0.05 * Math.max(0, e.phase - 1));
      this.m!.goInside();
    });
    on('story', () => void this.play('story.blip', null));
    on('levelStart', (e) => {
      const id = cfg.alias[e.id] ?? e.id;
      if (id !== this.level || this.def.muffle) this.enter(id);
      this.lowUntil = -1;
      this.foes.clear();
    });
    on('levelComplete', () => {
      this.play('sting.clear', null, 1.5, 1);
      this.play('ui.start', null, -5, 1, 0.65);
    });
  }

  private heroShot(w: WeaponId): void {
    const gun = cfg.guns[w];
    const name = `gun.${w}`;
    if (!gun) return;
    let take = -1;
    if (w === 'twins') take = this.twinSide++; // left, right, left: the takes alternate too
    const slow = this.burn > 0.35;
    const got = this.play(name, null, slow ? gun.slowMain : 0, 1, 0, '', take);
    if (w === 'twins' && got) got.pan.pan.setValueAtTime(take % 2 ? 0.16 : -0.16, this.g!.ctx.currentTime);
    if (!got) this.play('gun.loudhailer', null, -2, 1.1); // its own voice is still on the way
    if (slow) this.play('gun.slow', null, gun.slow, gun.slowRate / cfg.burn.hero);
    this.g!.duck(gun.duck, 0.07 + gun.duck * 0.35, this.g!.ctx.currentTime);
    if (gun.shell > 0) this.play(cfg.surfaces[this.floor]?.shell ?? 'shell.hard', null, 0, 1, (gun.shell + this.rng.range(0, 0.12)) * (slow ? 2 : 1));
  }

  private know(id: number, type: EnemyType | null, p: Vec): void {
    let f = this.foes.get(id);
    if (!f) {
      if (this.foes.size > 64) this.foes.clear();
      this.foes.set(id, (f = { type, x: 0, y: 0, z: 0, t: 0 }));
    }
    f.type = type ?? f.type;
    f.x = p.x;
    f.y = p.y;
    f.z = p.z;
    f.t = this.clock();
    if (f.type === 'drone') this.rotor(id, f);
  }
  private rotor(id: number, p: Vec): void {
    const d = Math.hypot(p.x - this.lx, p.y - this.ly, p.z - this.lz);
    this.v!.loop(`drone${id}`, this.take('drone.loop', 0), this.g!.bus.world, { gain: dB(-2) * Math.min(1, 5 / (5 + 0.8 * Math.max(0, d - 5))), pan: this.side(p.x, p.z), hz: 16000 * Math.exp(-0.05 * d), rate: 0.96 + (id % 5) * 0.024, follow: 1, send: 0.2 });
  }
  private barrels(p: Vec): void {
    const d = Math.hypot(p.x - this.lx, p.z - this.lz);
    this.v!.loop('boss', this.take('boss.spin', 0), this.g!.bus.world, { gain: dB(-3) * Math.min(1, 9 / Math.max(9, d)), pan: this.side(p.x, p.z), follow: 1, send: 0.3, tau: 0.12 });
  }
  private side(x: number, z: number): number {
    const dx = x - this.lx, dz = z - this.lz;
    const f = Math.hypot(dx, dz);
    return f < 0.05 ? 0 : clamp(((dx * this.rx + dz * this.rz) / f) * cfg.listener.pan * clamp01(f / cfg.listener.panNear), -1, 1);
  }

  machines(list: readonly Machine[]): void {
    if (!this.v) return;
    for (const e of list) if (e.present && e.alive && (e.type === 'drone' || e.type === 'boss')) this.know(e.id, e.type, e.pos ?? ZERO);
  }
}

const SPOT: Vec = { x: 0, y: 0, z: 0 };

/** A prop we were told nothing about: its name usually gives it away. */
function guess(type: string): Surface {
  if (/glass|bottle|tank|mirror|cup/i.test(type)) return 'glass';
  if (/barrel|bin|can|keg|metal|drum|pan|vent|cart|locker/i.test(type)) return 'metal';
  if (/card|box|carton|paper|sack|bag|cloth|cushion|sofa/i.test(type)) return 'fabric';
  if (/cone|plastic|tray|bucket|monitor|screen/i.test(type)) return 'plastic';
  if (/stone|marble|vase|planter|statue|block/i.test(type)) return 'marble';
  return 'wood';
}

export function createAudio(baseUrl: string, options: AudioOptions = {}): SlowburnAudio {
  return new Sound(baseUrl, options);
}
export type { SoundDef };
