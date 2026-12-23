// Plays every shot without drawing it and saves what happened, for the sound. usage: logs.mjs <out folder> [shot,shot]
import { chromium } from '@playwright/test';
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
const here = dirname(fileURLToPath(import.meta.url));
const [out, only] = process.argv.slice(2);
mkdirSync(out, { recursive: true });
const { shots } = JSON.parse(readFileSync(join(here, 'edit.json')));
const SHOTS = new Function(`${readFileSync(join(here, 'shots.js'), 'utf8')}; return SHOTS;`)();
for (const s of shots) {
  if (only && !only.split(',').includes(s.shot)) continue;
  const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--mute-audio'] });
  const page = await b.newPage({ viewport: { width: 320, height: 180 } });
  page.setDefaultTimeout(600000);
  const info = SHOTS[s.shot];
  await page.goto(`${process.env.BASE ?? 'http://localhost:4199'}/?still&play&tier=low&level=${info.level}&seed=${info.seed ?? 20261222}`);
  await page.waitForFunction(() => window.__lab?.ready === true);
  await page.addScriptTag({ path: join(here, 'stage.js') });
  await page.addScriptTag({ path: join(here, 'shots.js') });
  await page.evaluate((n) => { const x = SHOTS[n]; x.stage(S); S.settle(x.settle ?? 1.5); x.begin?.(S); }, s.shot);
  for (let i = 0; i < s.out + 2; i++) await page.evaluate(() => { S.tick(); document.querySelector('canvas').getContext('webgl2').finish(); });
  writeFileSync(join(out, `${s.shot}.json`), JSON.stringify(await page.evaluate(() => S.log)));
  console.info(s.shot, s.out);
  await b.close();
}
