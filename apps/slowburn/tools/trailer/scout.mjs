// Stills from chosen cameras. usage: scout.mjs <level> out.jpg "x,y,z>x,y,z@fov" ...
import { chromium } from '@playwright/test';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { writeFileSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
const here = dirname(fileURLToPath(import.meta.url));
const [level, out, ...views] = process.argv.slice(2);
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--mute-audio'] });
const page = await b.newPage({ viewport: { width: 640, height: 360 } });
await page.goto(`http://localhost:4199/?still&play&tier=mid&level=${level}`);
await page.waitForFunction(() => window.__lab?.ready === true);
await page.addScriptTag({ path: join(here, 'stage.js') });
await page.evaluate(() => { for (let i = 0; i < 60; i++) S.tick(); });
mkdirSync('/tmp/film/scout', { recursive: true });
const files = [];
for (const [i, v] of views.entries()) {
  const [p, r] = v.split('>'); const [l, f] = r.split('@');
  const d = await page.evaluate(([p, l, f]) => { S.cine = () => S.look(new S.V(...p), new S.V(...l), f); S.tick(); S.tick(); S.render(); return document.querySelector('canvas').toDataURL('image/jpeg', 0.92).slice(23); }, [p.split(',').map(Number), l.split(',').map(Number), Number(f ?? 55)]);
  const file = `/tmp/film/scout/${level}-${i}.jpg`; writeFileSync(file, Buffer.from(d, 'base64')); files.push(file);
}
await b.close();
const n = files.length, c = Math.min(3, n);
execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...files.flatMap((f) => ['-i', f]), '-filter_complex', n === 1 ? 'null' : `xstack=inputs=${n}:fill=black:layout=${files.map((_, i) => `${(i % c) * 640}_${Math.floor(i / c) * 360}`).join('|')}`, out]);
