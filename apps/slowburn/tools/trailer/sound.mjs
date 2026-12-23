// Renders the stems of the trailer from the logs of the filmed shots. usage: sound.mjs <folder with <shot>.json logs> <out folder>
import { chromium } from '@playwright/test';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
const [logs, out] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const edit = JSON.parse(readFileSync(new URL('./edit.json', import.meta.url)));
const LEVEL = new Function(`${readFileSync(new URL('./shots.js', import.meta.url), 'utf8')}; return SHOTS;`)();
const cuts = edit.shots.map((s) => ({ level: LEVEL[s.shot].level, music: s.music, rows: JSON.parse(readFileSync(join(logs, `${s.shot}.json`))).slice(s.in, s.out) }));
const b = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
const page = await b.newPage();
page.setDefaultTimeout(600000);
page.on('pageerror', (e) => console.info('[pageerror]', String(e.stack ?? e).slice(0, 900)));
page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') console.info(m.text().slice(0, 300)); });
await page.goto(`${process.env.DEV ?? 'http://localhost:5299'}/tools/trailer/audio.html`);
await page.waitForFunction(() => !!window.__sound);
const save = async (name, o) => {
  const r = await page.evaluate((x) => window.__sound.render(x), o);
  const raw = Buffer.from(r.pcm, 'base64');
  const head = Buffer.alloc(44);
  head.write('RIFF', 0); head.writeUInt32LE(36 + raw.length, 4); head.write('WAVEfmt ', 8); head.writeUInt32LE(16, 16); head.writeUInt16LE(3, 20); head.writeUInt16LE(2, 22); head.writeUInt32LE(48000, 24); head.writeUInt32LE(48000 * 8, 28); head.writeUInt16LE(8, 32); head.writeUInt16LE(32, 34); head.write('data', 36); head.writeUInt32LE(raw.length, 40);
  writeFileSync(join(out, `${name}.wav`), Buffer.concat([head, raw]));
  console.info(name, r.frames, 'frames');
};
const n = cuts.findIndex((c, i) => edit.shots[i].shot === 'end');
await save('sfx', { cuts, mode: 'sfx', tail: 1 });
await save('music', { cuts: n < 0 ? cuts : cuts.slice(0, n), mode: 'music', track: 'lantern', fromBar: edit.fromBar ?? 28.86, tail: 3 });
if (n >= 0) await save('title', { cuts: cuts.slice(n).map((c) => ({ ...c, music: { level: [0.62, 0.62] } })), mode: 'music', track: 'title', fromBar: edit.titleBar ?? 0, tail: 2 });
await b.close();
