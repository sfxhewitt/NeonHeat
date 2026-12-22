// Renders the scripted fight through the game's real audio graph in headless Chrome and saves float samples for measuring.
//   tools/heavy.sh chrome node tools/audio/fight.mjs lantern [choir ...] [--split] [--only-music 0.8]
// --split also renders the same fight with only the music and only the effects, for masking checks.
import { chromium } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';

const args = process.argv.slice(2);
const out = process.env.NH_AUDIO_TMP ?? '/tmp/nh/audio';
mkdirSync(out, { recursive: true });
const split = args.includes('--split');
const levels = args.filter((a) => !a.startsWith('--'));
const browser = await chromium.launch({ args: ['--mute-audio', '--autoplay-policy=no-user-gesture-required', '--disable-dev-shm-usage'] });
let bad = 0;
try {
  const page = await (await browser.newContext()).newPage();
  page.setDefaultTimeout(500_000);
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') { bad++; console.info(`[${m.type()}]`, m.text().slice(0, 600)); } });
  page.on('pageerror', (e) => { bad++; console.info('[pageerror]', String(e.stack ?? e).slice(0, 1200)); });
  await page.goto(`${process.env.BASE ?? 'http://localhost:5199'}/labs/audio.html?still`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__lab?.ready === true);
  for (const level of levels.length ? levels : ['lantern']) {
    const jobs = [['mix', {}]];
    if (split) jobs.push(['music', { sfx: 0 }], ['sfx', { music: 0 }]);
    for (const [name, o] of jobs) {
      const r = await page.evaluate((x) => window.__lab.fight(x), { level, ...o });
      writeFileSync(`${out}/fight.${level}.${name}.f32`, Buffer.from(r.pcm, 'base64'));
      if (name === 'mix') writeFileSync(`${out}/fight.${level}.json`, JSON.stringify({ beat: r.beat, marks: r.marks }));
      console.info(`${level} ${name}: ${(r.frames / 48000).toFixed(1)} s rendered in ${(r.ms / 1000).toFixed(1)} s, voices ${JSON.stringify(r.stats)}`);
    }
  }
} catch (e) {
  console.info('[fail]', String(e).slice(0, 1500));
  process.exitCode = 1;
} finally {
  await browser.close();
}
if (bad) console.info(`${bad} console problem(s)`);
