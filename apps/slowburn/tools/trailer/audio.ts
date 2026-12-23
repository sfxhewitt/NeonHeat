/** The trailer's sound: the game's own audio engine, fed the very events the filmed shots logged, rendered offline to match them. */
import { Vector3 } from 'three';
import type { EventName, GameEvents, LevelId, TimeState } from '../../src/core/contracts';
import { createBus } from '../../src/core/events';
import { createAudio } from '../../src/audio';
import { RATE } from '../../src/audio/types';

interface Row { s: number; b: number; d: number; h: number; p: number[]; f: number[]; e: [string, Record<string, unknown>][] }
interface Cut { level: LevelId; rows: Row[]; music?: { slow?: boolean; level?: number[] } }
const BASE = `${import.meta.env.BASE_URL}assets/audio/`;

const revive = (o: Record<string, unknown>): Record<string, unknown> => {
  const r: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(o)) r[k] = Array.isArray(v) && v.length === 3 && k !== 'color' ? new Vector3(v[0] as number, v[1] as number, v[2] as number) : v;
  return r;
};

async function render(o: { cuts: Cut[]; mode: 'sfx' | 'music'; heart?: boolean; track?: LevelId | 'title'; fromBar?: number; tail?: number }): Promise<{ pcm: string; frames: number }> {
  const frames = o.cuts.reduce((n, c) => n + c.rows.length, 0) + Math.round((o.tail ?? 1) * 60);
  const ctx = new OfflineAudioContext(2, Math.round((frames / 60) * RATE), RATE);
  const audio = createAudio(BASE, { context: ctx });
  audio.setVolumes({ master: 1, music: o.mode === 'music' ? 1 : 0, sfx: o.mode === 'sfx' ? 1 : 0 });
  const bus = createBus();
  audio.attach(bus);
  const inner = audio as unknown as { enter(id: string): void; describe(id: string): Promise<void> };
  const levels = o.mode === 'music' ? [o.track as LevelId] : [...new Set(o.cuts.map((c) => c.level))];
  for (const l of levels) { await audio.load(l); await (audio as unknown as { building: Map<string, Promise<void>> }).building.get(l); }
  const ix = audio.inside.bank.index!;
  await Promise.all(ix.later.map((p) => audio.inside.bank.effects(p)));
  if (o.fromBar) {
    const m = audio.inside.music as unknown as { start(t: unknown, when: number, offset: number, rate: number): unknown };
    const start = m.start.bind(m);
    let first = true;
    m.start = (t, when, offset, rate) => {
      const at = first ? (o.fromBar! * 240) / (o.track === 'title' ? 72 : 96) : offset;
      first = false;
      return start(t, when, at, rate);
    };
  }
  const time: TimeState = { real: 0, realDt: 1 / 60, world: 0, worldDt: 0, heroDt: 0, scale: 1, burn: 0 };
  const cam = new Vector3(), fwd = new Vector3(0, 0, 1);
  const flat: { c: Cut; r: Row; first: boolean; k: number; after: boolean; snap: boolean }[] = [];
  for (const c of o.cuts) {
    let after = false;
    c.rows.forEach((r, k) => {
      if (r.e.some((e) => e[0] === 'slowburn' && !(e[1] as { on: boolean }).on)) after = true;
      // The held breath belongs to the last few frames before time comes back, however slow a shot runs before that.
      const snap = c.rows.slice(k, k + 5).some((x) => x.e.some((e) => e[0] === 'slowburn' && !(e[1] as { on: boolean }).on));
      flat.push({ c, r, first: k === 0, k, after, snap });
    });
  }
  let i = 0;
  const frame = (): void => {
    const f = flat[i++];
    if (!f) { audio.update(time, cam, fwd); return; }
    const { c, r } = f;
    if (o.mode === 'sfx' && f.first) { void inner.describe(c.level); inner.enter(c.level); }
    const slow = (o.mode === 'sfx' && !o.heart) || !!c.music?.slow;
    time.real += 1 / 60;
    time.scale = slow && !f.after ? (f.snap ? r.s : Math.max(0.12, r.s)) : 1;
    time.burn = slow && !f.after ? r.b : 0;
    time.worldDt = r.d; time.world += r.d; time.heroDt = r.h;
    cam.fromArray(r.p); fwd.fromArray(r.f);
    for (const [n, e] of r.e) if (o.heart ? n === 'slowburn' && !!c.music?.slow : o.mode === 'sfx' ? n !== 'levelStart' : n === 'slowburn' && slow) bus.emit(n as EventName, revive(e) as unknown as GameEvents[EventName]);
    if (o.mode === 'music') {
      const l = c.music?.level ?? [0.8, 0.8];
      audio.music(o.track!, l[0]! + ((l[1]! - l[0]!) * f.k) / Math.max(1, c.rows.length - 1));
    }
    audio.update(time, cam, fwd);
  };
  // Panes and props are looked up from files: have them all before the clock starts.
  if (o.mode === 'sfx') for (const l of levels) await inner.describe(l);
  frame();
  for (let k = 1; k < frames; k++) void ctx.suspend(k / 60).then(() => { frame(); void ctx.resume(); });
  const out = await ctx.startRendering();
  const l = out.getChannelData(0), r = out.getChannelData(1), all = new Float32Array(l.length * 2);
  for (let k = 0; k < l.length; k++) { all[k * 2] = l[k]!; all[k * 2 + 1] = r[k]!; }
  const b = new Uint8Array(all.buffer);
  let s = '';
  for (let k = 0; k < b.length; k += 32768) s += String.fromCharCode(...b.subarray(k, k + 32768));
  return { pcm: btoa(s), frames };
}
(window as unknown as { __sound: unknown }).__sound = { render };
