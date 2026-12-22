import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { createAudio } from '../../../apps/slowburn/src/audio';
import { assemble, limitTogether } from '../../../apps/slowburn/src/audio/assemble';
import { clipsOf, findClick } from '../../../apps/slowburn/src/audio/bank';
import { cfg } from '../../../apps/slowburn/src/audio/config';
import { softKnee } from '../../../apps/slowburn/src/audio/graph';
import { landing, pulseAt, Tape } from '../../../apps/slowburn/src/audio/music';
import { impulse } from '../../../apps/slowburn/src/audio/reverb';
import { RATE, type AudioIndex, type Score } from '../../../apps/slowburn/src/audio/types';
import { createBus } from '../../../apps/slowburn/src/core/events';
import type { EnemyType, EventName, GameEvents, Surface, TimeState, WeaponId } from '../../../apps/slowburn/src/core/contracts';

const DIR = new URL('../../../apps/slowburn/public/assets/audio/', import.meta.url).pathname;
const index = JSON.parse(readFileSync(join(DIR, 'index.json'), 'utf8')) as AudioIndex;
const score = (id: string): Score => JSON.parse(readFileSync(join(DIR, index.scores[id]!), 'utf8')) as Score;
const TRACKS = ['title', 'lantern', 'choir', 'tower', 'helipad'];
const takes = new Map<string, number>();
for (const p of Object.values(index.packs)) for (const [n, t] of Object.entries(p.clips)) takes.set(n, (takes.get(n) ?? 0) + t.length);

const WEAPONS: WeaponId[] = ['twins', 'hornet', 'loudhailer', 'longshot', 'shunt'];
const FOES: EnemyType[] = ['gunner', 'rusher', 'shotgunner', 'heavy', 'sniper', 'drone', 'boss'];
const SURFACES: Surface[] = ['concrete', 'asphalt', 'metal', 'glass', 'wood', 'marble', 'plastic', 'fabric', 'water', 'armour', 'tile', 'dirt'];

describe('audio content', () => {
  it('every sound in the tuning file is made of clips that ship', () => {
    for (const [name, d] of Object.entries(cfg.sounds)) for (const [clip] of d.use ?? [[name]]) expect(takes.has(clip!), `${name} -> ${clip}`).toBe(true);
  });
  it('covers every surface, gun and foe', () => {
    for (const s of SURFACES) for (const n of [cfg.surfaces[s].hit, cfg.surfaces[s].step, cfg.surfaces[s].slam, cfg.surfaces[s].shell]) expect(cfg.sounds[n], `${s} ${n}`).toBeDefined();
    for (const w of WEAPONS) {
      expect(cfg.sounds[`gun.${w}`]).toBeDefined();
      for (const [n] of [...cfg.reload[w].start, ...cfg.reload[w].done, ...cfg.switch[w]]) expect(cfg.sounds[n], n).toBeDefined();
    }
    for (const f of FOES) expect(cfg.sounds[cfg.foes[f]], f).toBeDefined();
  });
  it('has enough takes that nothing repeats like a machine', () => {
    for (const w of WEAPONS) expect(takes.get(`gun.${w}`), w).toBeGreaterThanOrEqual(3);
    for (const n of ['hit.armour', 'hit.ko', 'hit.head', 'hit.concrete', 'hit.metal', 'hit.wood', 'glass.small', 'glass.mid', 'glass.big', 'body.fall', 'body.launch', 'slam.wood', 'slam.metal', 'slam.glass', 'slam.concrete', 'step.hard', 'step.wet', 'miss.fast', 'miss.slow', 'boom.near']) {
      expect(takes.get(n), n).toBeGreaterThanOrEqual(3);
    }
  });
  it('fits the download budget', () => {
    const size = (f: string): number => statSync(join(DIR, f)).size;
    const all = readdirSync(DIR).reduce((a, f) => a + size(f), 0);
    expect(all).toBeLessThan(6e6);
    const first = new Set(['index.json', index.scores.title!, index.scores.lantern!, ...[...index.levels.title!, ...index.levels.lantern!].map((p) => index.packs[p]!.file)]);
    expect([...first].reduce((a, f) => a + size(f), 0)).toBeLessThan(2.2 * 1024 * 1024);
  });
  it('the index matches the sprites on disk', () => {
    for (const [name, p] of Object.entries(index.packs)) {
      expect(existsSync(join(DIR, p.file)), name).toBe(true);
      expect(statSync(join(DIR, p.file)).size, name).toBe(p.bytes);
      const cuts = Object.values(p.clips).flat().sort((a, b) => a[0] - b[0]);
      let end = p.marker * 3;
      for (const [s, l] of cuts) {
        expect(s).toBeGreaterThanOrEqual(end);
        end = s + l;
      }
    }
  });
});

describe('scores', () => {
  it.each(TRACKS)('%s sits on its grid and plays only what it ships', (id) => {
    const s = score(id);
    expect(s.length).toBe(s.step * 16 * s.bars);
    for (const c of s.clips) expect(index.packs[c.pack]?.clips[c.name], `${c.pack}/${c.name}`).toBeDefined();
    for (const l of s.layers) {
      let pos = 0;
      for (let i = 0; i < l.c.length; i++) {
        pos += l.p[i]! * 8;
        expect(l.c[i]).toBeLessThan(s.clips.length);
      }
      expect(pos).toBeLessThan(s.length);
      for (const k of ['p', 'g', 'n', 'l', 's', 'o'] as const) if (l[k]) expect(l[k]!.length, `${l.name}.${k}`).toBe(l.c.length);
    }
    for (let i = 2; i < s.pulses.length; i += 2) expect(s.pulses[i]!).toBeGreaterThan(s.pulses[i - 2]!);
    if (id !== 'title') {
      expect(s.length / RATE).toBeGreaterThanOrEqual(90);
      expect(s.length / RATE).toBeLessThanOrEqual(140);
      for (const stem of [0, 1, 2]) expect(s.layers.some((l) => l.stem === stem)).toBe(true);
    }
  });
});

/** One layer, one clip: a lone sample of 1, so positions can be read straight off the output. */
const tiny = (o: Partial<Score['layers'][number]>, extra: Partial<Score> = {}): Score => ({
  id: 't', bpm: 120, step: 100, bars: 1, length: 1600, clips: [{ name: 'x', pack: 'p' }], kicks: [], release: 200, pulses: [], sections: [], ceiling: 0.9,
  layers: [{ name: 'l', stem: 0, gain: 1, rel: 32, c: [0], p: [0], g: [100], ...o }], ...extra,
});
const six = (n: number): Float32Array[] => Array.from({ length: 6 }, () => new Float32Array(n));

describe('assembler', () => {
  const tick = [new Float32Array(64)];
  tick[0]![0] = 1;
  it('places events on the exact sample, with gain and pan', async () => {
    const r = await assemble(tiny({ c: [0, 0], p: [10, 40], g: [100, 50], n: [0, -5] }), () => tick, six(1600));
    expect(r.ch[0]![80]).toBeCloseTo(0.5);
    expect(r.ch[1]![80]).toBeCloseTo(0.5);
    expect(r.ch[0]![400]).toBeCloseTo(0.25);
    expect(r.ch[1]![400]).toBeCloseTo(0.125);
    expect(r.ch[2]!.every((v) => v === 0)).toBe(true);
  });
  it('wraps tails round the loop, so there is no seam', async () => {
    const long = [new Float32Array(400).fill(0.5)];
    const r = await assemble(tiny({ p: [190], g: [200] }), () => long, six(1600));
    expect(r.ch[0]![1599]).toBeCloseTo(0.5);
    expect(r.ch[0]![0]).toBeCloseTo(0.5);
    expect(r.ch[0]![300]).toBeCloseTo(0.5);
    expect(r.ch[0]![320]).toBe(0);
  });
  it('bends notes by semitones and cuts them to length', async () => {
    const wave = [Float32Array.from({ length: 1200 }, (_, i) => Math.sin((i * Math.PI) / 50))];
    const r = await assemble(tiny({ g: [200], s: [12], l: [10] }), () => wave, six(1600));
    let ups = 0;
    for (let i = 1; i < 320; i++) if (r.ch[0]![i - 1]! < 0 && r.ch[0]![i]! >= 0) ups++;
    expect(ups).toBe(6); // twice the pitch: a cycle every 50 samples
    expect(r.ch[0]![360]).toBe(0);
  });
  it('ducks under the kick and recovers', async () => {
    const pad = [new Float32Array(9600).fill(0.4)];
    const r = await assemble(tiny({ duck: 1, g: [200] }, { step: 600, length: 9600, kicks: [0, 100], release: 2400 }), () => pad, six(9600));
    expect(Math.abs(r.ch[0]![1500]!)).toBeLessThan(0.01);
    expect(r.ch[0]![7000]).toBeCloseTo(0.4, 2);
  });
  it('limits every step of the build, not only the full mix, and keeps the stems in proportion', () => {
    const ch = six(4096);
    for (let i = 1000; i < 1100; i++) {
      ch[0]![i] = 0.9;
      ch[2]![i] = 0.9;
      ch[4]![i] = -1.4; // the full mix is quiet here; bed + drive is not
    }
    limitTogether(ch, 4096, 0.8);
    for (let i = 1000; i < 1100; i++) {
      expect(ch[0]![i]! + ch[2]![i]!).toBeLessThanOrEqual(0.8001);
      expect(ch[4]![i]! / ch[0]![i]!).toBeCloseTo(-1.4 / 0.9, 4);
    }
  });
});

describe('sprites', () => {
  it.each([0, 1024, 2112])('finds the sync click when the decoder pads by %i', (pad) => {
    const x = new Float32Array(12000);
    [0.2, 0.6, 0.85, 0.6, 0.2].forEach((v, i) => (x[2400 + pad - 2 + i] = v));
    x[9600 + pad] = 1;
    const at = findClick(x, 2400);
    expect(at).toBe(2400 + pad);
    const c = clipsOf({ file: '', bytes: 0, channels: 1, marker: 2400, clips: { a: [[9600, 500]] } }, [x], at);
    expect(c.get('a')![0]![0]![0]).toBe(1);
  });
});

describe('tape and beat', () => {
  it('knows where the music is while it slows down', () => {
    const t = new Tape().set(0, 0, 1, 1, 0).bend(2, 0.5, 0.36);
    let sum = 0;
    for (let i = 0; i < 40000; i++) sum += t.rate(i / 10000) / 10000;
    expect(t.pos(4)).toBeCloseTo(sum, 3);
    expect(t.rate(9)).toBe(0.5);
  });
  it('pulses on the beat and dies away', () => {
    const s = tiny({}, { pulses: [0, 100, 48000, 50], length: 96000 });
    expect(pulseAt(s, 0, 0.15)).toBeCloseTo(1);
    expect(pulseAt(s, 0.15, 0.15)).toBeCloseTo(Math.exp(-1));
    expect(pulseAt(s, 1, 0.15)).toBeCloseTo(0.5, 1);
    expect(pulseAt(s, 2.001, 0.15)).toBeGreaterThan(0.98); // round the loop
  });
  it.each(['lantern', 'choir', 'tower', 'helipad'])('%s comes back from Slowburn on a strong pulse, drums and all', (id) => {
    const s = score(id);
    const bar = (s.step * 16) / RATE;
    for (let x = 0; x < s.length / RATE; x += 1.7) {
      const at = Math.round(landing(s, x) * RATE);
      let near = 0;
      for (let i = 0; i < s.pulses.length; i += 2) if (Math.abs(s.pulses[i]! - at) < 480) near = Math.max(near, s.pulses[i + 1]!);
      expect(near, `${id} from ${x.toFixed(1)} s`).toBeGreaterThanOrEqual(60);
      let sum = 0;
      for (let i = 0; i < s.pulses.length; i += 2) if (s.pulses[i]! >= at - 480 && s.pulses[i]! < at + bar * RATE) sum += s.pulses[i + 1]! / 100;
      expect(sum).toBeGreaterThan(1.4);
    }
  });
});

describe('reverb and master curve', () => {
  it('grows rooms that ring and die', () => {
    const [l, r] = impulse(cfg.rooms.club!, 24000);
    const e = (a: number, b: number): number => l.slice(a, b).reduce((s, v) => s + v * v, 0);
    expect(l.every(Number.isFinite) && r.every(Number.isFinite)).toBe(true);
    expect(e(24000, 28000)).toBeLessThan(e(1000, 5000) * 0.05);
  });
  it('never lets the output past the ceiling', () => {
    const c = softKnee(0.8, 0.875);
    expect(Math.max(...c)).toBeLessThanOrEqual(0.8751);
    expect(c[2048 + 512]).toBeCloseTo(0.5, 3); // straight in the middle
  });
});

// ---------------------------------------------------------------- the live part, on a context made of cardboard
class Param {
  value = 1;
  events = 0;
  cancelScheduledValues(): this { this.events = 0; return this; }
  setValueAtTime(v: number): this { if (!Number.isFinite(v)) throw new Error('not finite'); this.value = v; this.events++; return this; }
  setTargetAtTime(v: number): this { if (!Number.isFinite(v)) throw new Error('not finite'); this.value = v; this.events++; return this; }
  linearRampToValueAtTime(v: number): this { return this.setValueAtTime(v); }
  exponentialRampToValueAtTime(v: number): this { return this.setValueAtTime(v); }
}
const node = (): Record<string, unknown> => {
  const n: Record<string, unknown> = { connect: (d: unknown) => d, disconnect: () => undefined, start: () => undefined, stop: () => undefined };
  for (const k of ['gain', 'frequency', 'Q', 'pan', 'playbackRate', 'threshold', 'knee', 'ratio', 'attack', 'release']) n[k] = new Param();
  return n;
};
class FakeContext {
  currentTime = 1;
  sampleRate = 48000;
  state = 'running';
  destination = node();
  createGain = node;
  createBiquadFilter = node;
  createStereoPanner = node;
  createConvolver = node;
  createDynamicsCompressor = node;
  createWaveShaper = node;
  createBufferSource = node;
  createBuffer = (): object => ({ copyToChannel: () => undefined, duration: 1 });
}
const V = (x = 0, y = 1, z = 6): never => ({ x, y, z }) as never;
const EVENTS: { [K in EventName]: GameEvents[K] } = {
  shot: { owner: 'hero', weapon: 'twins', pos: V(), dir: V(0, 0, 1) },
  bulletWorld: { pos: V(), normal: V(0, 0, -1), dir: V(0, 0, 1), surface: 'metal', weapon: 'twins', heroShot: true },
  bulletActor: { id: 1, bone: 3, zone: 'head', pos: V(), dir: V(0, 0, 1), damage: 30, killed: true, weapon: 'twins', stack: 3, airborne: true },
  nearMiss: { pos: V(0.3), dir: V(0, 0, -1) }, heroHurt: { amount: 20, hp: 0.2, dir: V() }, heroDown: { pos: V() }, heroHeal: { amount: 40 },
  enemyDown: { id: 1, type: 'gunner', faction: 'rustmouth', pos: V(), weapon: 'physics', airborne: true, left: 0 },
  launch: { id: 1, pos: V(), dir: V(), speed: 14, hits: 5 }, bodyImpact: { id: 1, pos: V(), normal: V(), speed: 12, surface: 'wood' },
  propImpact: { type: 'crate', pos: V(), speed: 6, surface: 'concrete' }, propBreak: { index: 0, type: 'bottle', pos: V(), vel: V() },
  glassHit: { id: 'g', pos: V(), dir: V(), crack: 0.4 }, glassBreak: { id: 'g', pos: V(), dir: V(), force: 9 }, neonBreak: { id: 0, pos: V(), color: [1, 0, 1] },
  explosion: { pos: V(0, 0, 12), radius: 5, power: 1, kind: 'barrel' }, slowburn: { on: true, dive: false, pos: V() }, dive: { pos: V(), dir: V() },
  land: { pos: V(), speed: 6, surface: 'asphalt', who: 'hero' }, footstep: { pos: V(), surface: 'marble', speed: 5, who: 'hero' }, weaponSwitch: { weapon: 'hornet' },
  reload: { weapon: 'loudhailer', phase: 'start' }, dryFire: { weapon: 'twins' }, pickup: { kind: 'burn', pos: V() }, style: { kind: 'multi', label: '', points: 1, pos: V(), count: 3 },
  encounterStart: { id: 'e', title: '' }, encounterClear: { id: 'e', pos: V(), lastId: 1 }, gate: { id: 'g', open: true, pos: V() }, enemyAlert: { id: 4, pos: V(), faction: 'choir' },
  sniperAim: { id: 5, from: V(), to: V(), charge: 0.9 }, bossPhase: { phase: 2 }, story: { speaker: '', text: '' }, levelStart: { id: 'lantern' }, levelComplete: { id: 'lantern' },
};
const time = (o: Partial<TimeState> = {}): TimeState => ({ real: 1, realDt: 1 / 60, world: 1, worldDt: 1 / 60, heroDt: 1 / 60, scale: 1, burn: 0, ...o });
const stage = () => {
  const ctx = new FakeContext();
  const audio = createAudio('/none/', { context: ctx as unknown as BaseAudioContext });
  for (const [n, k] of takes) audio.inside.bank.buffers.set(n, Array.from({ length: k }, () => ({ duration: 0.5 }) as AudioBuffer));
  const bus = createBus();
  audio.attach(bus);
  return { ctx, audio, bus, v: audio.inside.voices!, m: audio.inside.music! };
};
const send = (bus: ReturnType<typeof createBus>, n: EventName): void => bus.emit(n, EVENTS[n] as never);

describe('events', () => {
  it('never throws before the first touch, and the lights still pulse', () => {
    const audio = createAudio('/none/');
    const bus = createBus();
    audio.attach(bus);
    audio.music('choir', 0.8);
    for (const n of Object.keys(EVENTS) as EventName[]) send(bus, n);
    let top = 0;
    for (let i = 0; i < 90; i++) {
      audio.update(time({ real: i / 60 }), V(), V(0, 0, 1));
      top = Math.max(top, audio.beat);
    }
    audio.ui('tap');
    audio.setPaused(true);
    audio.setVolumes({ master: 0.5, music: 0, sfx: 1 });
    expect(top).toBeGreaterThan(0.2);
    expect(top).toBeLessThanOrEqual(1);
  });

  it('every event that should make a sound makes one', () => {
    const quiet: EventName[] = ['levelStart', 'sniperAim'];
    for (const n of Object.keys(EVENTS) as EventName[]) {
      const { audio, bus, v } = stage();
      audio.update(time(), V(0, 1.7, 0), V(0, 0, 1));
      const was = v.played;
      send(bus, n);
      if (!quiet.includes(n)) expect(v.played, n).toBeGreaterThan(was);
    }
    const { bus, v } = stage();
    send(bus, 'sniperAim');
    expect(v.loops.has('sniper5')).toBe(true);
    bus.emit('sniperAim', { ...EVENTS.sniperAim, charge: 0 });
    expect(v.loops.has('sniper5')).toBe(false);
  });

  it('survives a storm of impacts without a storm of voices', () => {
    const { ctx, audio, bus, v } = stage();
    audio.update(time(), V(0, 1.7, 0), V(0, 0, 1));
    for (let f = 0; f < 30; f++) {
      ctx.currentTime += 1 / 60;
      for (let i = 0; i < 60; i++) send(bus, 'bulletWorld');
    }
    expect(v.played).toBeGreaterThan(5);
    expect(v.played).toBeLessThan(40);
    expect(v.active(ctx.currentTime)).toBeLessThanOrEqual(cfg.voices);
  });

  it('gives the gun a voice when all of them are busy with less', () => {
    const { ctx, audio, bus, v } = stage();
    audio.update(time(), V(0, 1.7, 0), V(0, 0, 1));
    for (let i = 0; i < 200; i++) {
      ctx.currentTime += 0.004;
      bus.emit('footstep', { ...EVENTS.footstep, who: 3 });
    }
    expect(v.active(ctx.currentTime)).toBe(cfg.voices);
    const was = v.played;
    send(bus, 'shot');
    expect(v.played).toBeGreaterThan(was);
  });
});

describe('Slowburn', () => {
  const buf = { duration: 100 } as AudioBuffer;
  const play = () => {
    const s = stage();
    s.m.add({ id: 'lantern', score: score('lantern'), stems: [buf, buf, buf] });
    s.audio.music('lantern', 1);
    s.audio.update(time(), V(), V(0, 0, 1));
    return s;
  };
  it('sinks the tape, then slams back on a strong pulse the instant time returns', () => {
    const { ctx, audio, bus, m, v } = play();
    expect(m.playing).toBe('lantern');
    ctx.currentTime += 3.3;
    send(bus, 'slowburn');
    audio.update(time({ scale: 0.16, burn: 1 }), V(), V(0, 0, 1));
    ctx.currentTime += 3;
    expect(m.slow).toBe(true);
    expect(m.tape!.rate(ctx.currentTime)).toBeCloseTo(cfg.burn.rate);
    expect(v.world).toBeCloseTo(cfg.burn.world, 1);
    expect(v.loops.has('hold')).toBe(true);
    // the freeze before the snap
    audio.update(time({ scale: 0.05, burn: 1 }), V(), V(0, 0, 1));
    expect(v.loops.has('hold')).toBe(false);
    ctx.currentTime += 0.075;
    bus.emit('slowburn', { on: false, dive: false, pos: V() });
    expect(m.slow).toBe(false);
    const t = m.tape!;
    expect(t.rate(ctx.currentTime + 0.01)).toBe(1);
    expect(pulseAt(m.score!, t.pos(ctx.currentTime + 0.005), 0.15)).toBeGreaterThan(0.85);
  });
  it('follows a slow moment nobody announced, and one that is simply switched off', () => {
    const { ctx, audio, m } = play();
    audio.update(time({ scale: 0.12, burn: 0.8 }), V(), V(0, 0, 1));
    expect(m.slow).toBe(true);
    ctx.currentTime += 1;
    audio.update(time({ scale: 1, burn: 0 }), V(), V(0, 0, 1));
    expect(m.slow).toBe(false);
  });
  it('keeps automation lists short however long it runs', () => {
    const { ctx, audio } = play();
    for (let i = 0; i < 2000; i++) {
      ctx.currentTime += 1 / 60;
      audio.update(time({ scale: 0.16 + 0.1 * Math.sin(i), burn: 0.5 + 0.5 * Math.sin(i / 7) }), V(Math.sin(i)), V(0, 0, 1));
    }
    const p = audio.inside.graph!.worldLp.frequency as unknown as Param;
    expect(p.events).toBeLessThanOrEqual(3);
  });
});
