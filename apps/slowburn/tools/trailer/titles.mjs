// Draws the titles as transparent PNGs, numbered by their frame in the finished film. usage: titles.mjs <out folder> [frame,frame..]
import { chromium } from '@playwright/test';
import { mkdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
const [out, only] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const edit = JSON.parse(readFileSync(new URL('./edit.json', import.meta.url)));
const at = {}; let n = 0;
for (const s of edit.shots) { at[s.shot] = n - s.in; n += s.out - s.in; }
const b = await chromium.launch();
const page = await b.newPage({ viewport: { width: 1920, height: 1080 } });
await page.goto(`${process.env.DEV ?? 'http://localhost:5299'}/tools/trailer/title.html`);
await page.waitForFunction(() => !!window.__title);
await page.evaluate(() => window.__title.ready);
const pick = only ? new Set(only.split(',').map(Number)) : null;
let made = 0;
const snap = async (f, fn, arg) => { if (pick && !pick.has(f)) return; await page.evaluate(fn, arg); await page.screenshot({ path: join(out, `${String(f).padStart(5, '0')}.png`), omitBackground: true }); made++; };
for (const w of edit.words) for (let f = w.from; f < w.to; f++) await snap(at[w.shot] + f, ([x, t, l]) => window.__title.say(x, t, l), [w.text, (f - w.from) / 60, (w.to - w.from) / 60]);
const e = edit.shots.find((s) => s.shot === 'end'), len = (e.out - e.in) / 60;
for (let f = 0; f < e.out - e.in; f++) await snap(at.end + e.in + f, ([t, l]) => window.__title.end(t, l), [f / 60, len]);
await b.close();
console.info(`${made} title frames`);
