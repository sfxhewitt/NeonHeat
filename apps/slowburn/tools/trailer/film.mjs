// Films one shot of the trailer, frame by frame, at a fixed 1/60 s a frame.
//   node tools/trailer/film.mjs <shot> --size 1920x1080 --ss 1 --tier max --from 0 --to 90 --out dir [--every 1] [--hud]
// The simulation is deterministic, so a long shot can be cut into slices filmed on different machines: everything before
// --from is played without being drawn.
import { chromium } from '@playwright/test';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { spawn } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const a = process.argv.slice(2);
const name = a.shift();
const o = { size: '640x360', ss: '1', tier: 'low', from: '0', to: '', out: '/tmp/film', every: '1', base: process.env.BASE ?? 'http://localhost:4199', fps: '60', warm: '3' };
while (a.length) { const k = a.shift().slice(2); if (k === 'hud' || k === 'png') o[k] = true; else o[k] = a.shift(); }
const [w, h] = o.size.split('x').map(Number);
const shots = readFileSync(join(here, 'shots.js'), 'utf8');
const info = new Function(`${shots}; return SHOTS;`)()[name];
if (!info) throw new Error(`no shot called ${name}`);
const frames = Math.round(info.seconds * 60) + 12;
const from = Number(o.from), to = o.to === '' ? frames : Math.min(frames, Number(o.to));
const every = Number(o.every);
mkdirSync(o.out, { recursive: true });

const gpu = process.env.GPU === 'metal' ? ['--use-angle=metal', '--enable-gpu', '--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'];
const browser = await chromium.launch({ args: [...gpu, '--disable-dev-shm-usage', '--mute-audio', '--force-color-profile=srgb', '--js-flags=--expose-gc'] });
const t0 = Date.now();
try {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: Number(o.ss) });
  // The live soundtrack is mixed in the background while frames are drawn, and fills a small machine's memory. The film has its own sound.
  await ctx.addInitScript(() => { const W = window.Worker; window.Worker = function (url, opt) { return opt?.name === 'slowburn-mixer' ? { postMessage() {}, terminate() {} } : new W(url, opt); }; });
  const page = await ctx.newPage();
  page.setDefaultTimeout(1_200_000);
  page.on('console', (m) => { if (m.type() === 'error') console.info('[error]', m.text().slice(0, 500)); });
  page.on('pageerror', (e) => console.info('[pageerror]', String(e.stack ?? e).slice(0, 900)));
  await page.goto(`${o.base}/?still&play&tier=${o.tier}&level=${info.level}&seed=${info.seed ?? 20261222}`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__lab?.ready === true);
  if (process.env.GPU) console.info(await page.evaluate(() => { const g = document.querySelector('canvas').getContext('webgl2'); const x = g.getExtension('WEBGL_debug_renderer_info'); return g.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : g.RENDERER); }));
  await page.addScriptTag({ path: join(here, 'stage.js') });
  await page.addScriptTag({ path: join(here, 'shots.js') });
  await page.addStyleTag({ content: o.hud ? '.sb-hints{display:none!important}' : '#overlay{display:none!important}' });
  await page.evaluate((n) => { const s = SHOTS[n]; s.stage(S); S.settle(s.settle ?? 1.5); s.begin?.(S); }, name);
  console.info(`staged after ${((Date.now() - t0) / 1000).toFixed(1)}s; ${from}..${to} of ${frames}`);
  if (o.hud) await page.evaluate(() => { window.__an = () => { for (const x of document.getAnimations()) { if (x.__t === undefined) { x.pause(); x.__t = 0; } else x.__t += 1000 / 60; try { x.currentTime = Math.min(x.__t, (x.effect?.getComputedTiming().endTime ?? 1e9)); if (x.__t >= (x.effect?.getComputedTiming().endTime ?? 1e9)) x.finish(); } catch { /* endless */ } } }; });
  const out = join(o.out, `${name}-${String(from).padStart(4, '0')}.mp4`);
  const ff = o.png ? null : spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(Number(o.fps) / every), '-c:v', 'png', '-i', '-', '-vf', `scale=${w}:${h}:flags=lanczos+accurate_rnd+full_chroma_int:out_color_matrix=bt709:out_range=tv,format=yuv444p`, '-c:v', 'libx264', '-profile:v', 'high444', '-preset', 'medium', '-crf', o.crf ?? '6', '-g', '30', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  if (o.hud) await page.evaluate(() => { for (let i = 0; i < 120; i++) window.__an(); });
  const skip = Math.max(0, from - Number(o.warm));
  // Undrawn frames still send work to the graphics driver. Drain it as we go, or a long skip fills the machine's memory.
  for (let n = 0; n < skip; n += 4) await page.evaluate((k) => {
    const gl = document.querySelector('canvas').getContext('webgl2');
    for (let i = 0; i < k; i++) { S.tick(); window.__an?.(); gl.finish(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4)); }
    window.gc?.();
  }, Math.min(4, skip - n));
  const t1 = Date.now();
  let drawn = 0;
  for (let f = skip; f < to; f++) {
    const keep = f >= from && (f - from) % every === 0;
    let data = null;
    if (keep && o.hud) {
      await page.evaluate(() => { S.tick(); window.__an(); S.render(); });
      data = await page.screenshot({ type: 'png', animations: 'allow' });
    } else data = await page.evaluate((k) => { S.tick(); window.__an?.(); window.gc?.(); if (k === 0) return null; S.render(); return k === 2 ? document.querySelector('canvas').toDataURL('image/png').slice(22) : null; }, keep ? 2 : f < from ? 1 : 0);
    if (!keep) continue;
    const buf = typeof data === 'string' ? Buffer.from(data, 'base64') : data;
    if (ff) { if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r)); } else writeFileSync(join(o.out, `${name}-${String(f).padStart(4, '0')}.png`), buf);
    drawn++;
    if (drawn % 30 === 0) console.info(`${drawn} drawn, ${((Date.now() - t1) / drawn / 1000).toFixed(2)} s each`);
  }
  if (ff) { ff.stdin.end(); const code = await new Promise((r) => ff.on('close', r)); if (code) throw new Error(`ffmpeg said ${code}`); }
  writeFileSync(join(o.out, `${name}-${String(from).padStart(4, '0')}.json`), JSON.stringify(await page.evaluate(() => S.log)));
  console.info(`${name}: ${drawn} frames in ${((Date.now() - t0) / 1000).toFixed(0)}s, ${((Date.now() - t1) / Math.max(1, drawn) / 1000).toFixed(2)} s each`);
} catch (e) {
  console.info('[fail]', String(e.stack ?? e).slice(0, 2500));
  process.exitCode = 1;
} finally { await browser.close(); }
