import { Vector3 } from 'three';
import { createBus } from '../src/core/events';
import type { LevelId, TimeState } from '../src/core/contracts';
import { createAudio, type SlowburnAudio } from '../src/audio';
import { cfg } from '../src/audio/config';
import { RATE } from '../src/audio/types';
import { Fight } from './audio.fight';

const BASE = `${import.meta.env.BASE_URL}assets/audio/`;
const canvas = document.querySelector('canvas')!;
const c2 = canvas.getContext('2d')!;
const note = document.getElementById('note')!;
const still = new URLSearchParams(location.search).has('still');

type Level = 'lantern' | 'choir' | 'tower' | 'helipad';
interface FightOptions { level?: Level; seconds?: number; music?: number; sfx?: number; events?: boolean; intensity?: number; plan?: string }

/** Plays the scripted fight through the real graph, faster than real time, and hands back the samples. */
async function render(o: FightOptions = {}): Promise<{ pcm: string; frames: number; ms: number; stats: Record<string, number>; beat: number[]; marks: number[] }> {
  const seconds = o.seconds ?? 40;
  const ctx = new OfflineAudioContext(2, Math.round(seconds * RATE), RATE);
  const audio = createAudio(BASE, { context: ctx });
  audio.setVolumes({ master: 1, music: o.music ?? 1, sfx: o.sfx ?? 1 });
  const bus = createBus();
  audio.attach(bus);
  await audio.load(o.level ?? 'lantern');
  // The later packs too, so the test hears every take.
  const ix = audio.inside.bank.index!;
  await Promise.all(ix.later.map((p) => audio.inside.bank.effects(p)));
  const f = new Fight(bus, audio);
  f.level = o.level ?? 'lantern';
  const beat: number[] = [], marks: number[] = [];
  bus.on('shot', (e) => void (e.owner === 'hero' && marks.push(ctx.currentTime)));
  let peak = 0;
  const time: TimeState = { real: 0, realDt: 1 / 60, world: 0, worldDt: 0, heroDt: 0, scale: 1, burn: 0 };
  const cam = new Vector3(), fwd = new Vector3(0, 0, 1);
  const frame = (): void => {
    if (o.events === false) {
      audio.music(f.level, o.intensity ?? 1);
      time.real += 1 / 60;
      audio.update(time, cam, fwd);
    } else f.frame(1 / 60);
    beat.push(audio.beat);
    peak = Math.max(peak, audio.inside.voices!.active(ctx.currentTime));
  };
  frame();
  for (let i = 1; i < seconds * 60; i++) {
    void ctx.suspend(i / 60).then(() => {
      frame();
      void ctx.resume();
    });
  }
  const t0 = performance.now();
  const out = await ctx.startRendering();
  const ms = performance.now() - t0;
  const l = out.getChannelData(0), r = out.getChannelData(1);
  const all = new Float32Array(l.length * 2);
  for (let i = 0; i < l.length; i++) {
    all[i * 2] = l[i]!;
    all[i * 2 + 1] = r[i]!;
  }
  draw(l, r);
  const v = audio.inside.voices!;
  return { pcm: b64(new Uint8Array(all.buffer)), frames: l.length, ms, stats: { played: v.played, dropped: v.dropped, stolen: v.stolen, peakVoices: peak }, beat, marks };
}
function b64(b: Uint8Array): string {
  let s = '';
  for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode(...b.subarray(i, i + 32768));
  return btoa(s);
}
function draw(l: Float32Array, r: Float32Array): void {
  const w = canvas.width, h = canvas.height;
  c2.fillStyle = '#05060d';
  c2.fillRect(0, 0, w, h);
  for (const [ch, mid, col] of [[l, h * 0.25, '#2bf0ff'], [r, h * 0.75, '#ff2bd6']] as const) {
    c2.fillStyle = col;
    for (let x = 0; x < w; x++) {
      const a = Math.floor((x / w) * ch.length), z = Math.floor(((x + 1) / w) * ch.length);
      let hi = 0, lo = 0;
      for (let i = a; i < z; i += 7) {
        if (ch[i]! > hi) hi = ch[i]!;
        if (ch[i]! < lo) lo = ch[i]!;
      }
      c2.fillRect(x, mid - hi * h * 0.24, 1, Math.max(1, (hi - lo) * h * 0.24));
    }
  }
}

const lab = { ready: true, step: async () => undefined, render: () => undefined, fight: render };
(window as unknown as { __lab: typeof lab }).__lab = lab;

// ---------------------------------------------------------------- the soundboard
if (!still) {
  const audio: SlowburnAudio = createAudio(BASE, { meter: true });
  const bus = createBus();
  audio.attach(bus);
  void audio.load('title');
  audio.music('title', 0.5);
  let fight: Fight | null = null;
  let level: LevelId | 'title' = 'title';
  let intensity = 0.8;
  const time: TimeState = { real: 0, realDt: 0, world: 0, worldDt: 0, heroDt: 0, scale: 1, burn: 0 };
  let slow = false;
  const root = document.getElementById('ui')!;
  const row = (title: string): HTMLElement => {
    const h = document.createElement('h2');
    h.textContent = title;
    const d = document.createElement('div');
    d.className = 'row';
    root.append(h, d);
    return d;
  };
  const button = (to: HTMLElement, text: string, fn: (b: HTMLButtonElement) => void, big = false): HTMLButtonElement => {
    const b = document.createElement('button');
    b.textContent = text;
    if (big) b.className = 'big';
    b.onclick = () => {
      audio.unlock();
      fn(b);
    };
    to.append(b);
    return b;
  };
  const places = row('Level and music');
  for (const l of ['title', 'lantern', 'choir', 'tower', 'helipad'] as const) {
    button(places, l, async () => {
      note.textContent = `Loading ${l}…`;
      const t0 = performance.now();
      fight = null;
      await audio.load(l, (f) => (note.textContent = `Loading ${l}: ${Math.round(f * 100)}%`));
      level = l;
      audio.music(l, intensity);
      note.textContent = `${l} ready in ${((performance.now() - t0) / 1000).toFixed(1)} s`;
    }, true);
  }
  const s = document.createElement('label');
  s.innerHTML = 'Intensity <input type="range" min="0" max="1" step="0.05" value="0.8">';
  s.querySelector('input')!.oninput = (e) => {
    intensity = Number((e.target as HTMLInputElement).value);
    if (fight) fight.intensity = intensity;
  };
  places.append(s);
  const acts = row('Slowburn and the fight');
  button(acts, 'Slowburn', (b) => {
    slow = !slow;
    b.classList.toggle('on', slow);
    if (slow) bus.emit('slowburn', { on: true, dive: false, pos: new Vector3() });
    else snap = 0.075;
  }, true);
  button(acts, 'Play the 40 second fight', () => {
    if (level === 'title') return void (note.textContent = 'Pick a level first.');
    fight = new Fight(bus, audio);
    fight.level = level as Level;
  }, true);
  const names = Object.keys(cfg.sounds);
  for (const group of [...new Set(names.map((n) => n.split('.')[0]!))]) {
    const r = row(group);
    for (const n of names.filter((x) => x.split('.')[0] === group)) button(r, n, () => (audio as unknown as { play(n: string, p: null): void }).play(n, null));
  }
  let snap = -1;
  let last = 0;
  const cam = new Vector3(0, 1.7, -2.7), fwd = new Vector3(0, 0, 1);
  const wave = new Float32Array(2048);
  const loop = (now: number): void => {
    requestAnimationFrame(loop);
    const dt = Math.min(0.05, last ? (now - last) / 1000 : 0.016);
    last = now;
    if (fight) {
      fight.frame(dt);
      if (fight.time.real > 41) fight = null;
    } else {
      if (snap > 0 && (snap -= dt) <= 0) bus.emit('slowburn', { on: false, dive: false, pos: new Vector3() });
      const goal = snap > 0 ? 0.035 : slow ? 0.16 : 1;
      time.real += dt;
      time.realDt = dt;
      time.scale += (goal - time.scale) * (1 - Math.exp(-(snap > 0 ? 60 : slow ? 26 : 16) * dt));
      time.burn += ((slow || snap > 0 ? 1 : 0) - time.burn) * (1 - Math.exp(-10 * dt));
      if (time.burn < 0.002) time.burn = 0;
      audio.music(level, intensity);
      audio.update(time, cam, fwd);
    }
    const tap = audio.inside.graph?.tap;
    if (!tap) return;
    tap.getFloatTimeDomainData(wave);
    c2.fillStyle = 'rgba(5,6,13,.35)';
    c2.fillRect(0, 0, 1200, 300);
    c2.fillStyle = `rgba(255,43,214,${audio.beat})`;
    c2.fillRect(0, 286, 1200, 14);
    c2.strokeStyle = '#2bf0ff';
    c2.beginPath();
    for (let i = 0; i < 1200; i++) c2.lineTo(i, 150 - wave[Math.floor((i / 1200) * 2048)]! * 140);
    c2.stroke();
  };
  requestAnimationFrame(loop);
}
