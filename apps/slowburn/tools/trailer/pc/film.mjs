// Films shots of the trailer on this PC's own graphics card, with nothing on screen, and stops.
//   node film.mjs                      every shot in trailer/edit.json that has not been filmed yet
//   node film.mjs row,wait --size 1920x1080 --ss 2
// It serves the game from ./dist on this machine only (127.0.0.1), opens it in the installed Chrome (or Edge) without a
// window and with a throwaway profile, and writes numbered pictures to ./film/<shot>/ and a log to ./film/film.log.
import { chromium } from 'playwright-core';
import { createServer } from 'node:http';
import { appendFileSync, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { extname, join, normalize, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
const here = dirname(fileURLToPath(import.meta.url));
const a = process.argv.slice(2);
const o = { size: '1920x1080', ss: '2', tier: 'max' };
let only = null;
while (a.length) { const k = a.shift(); if (k.startsWith('--')) o[k.slice(2)] = a.shift(); else only = k.split(','); }
const [w, h] = o.size.split('x').map(Number);
const root = join(here, 'film');
mkdirSync(root, { recursive: true });
const say = (...x) => { const l = `${new Date().toTimeString().slice(0, 8)} ${x.join(' ')}`; console.info(l); appendFileSync(join(root, 'film.log'), l + '\n'); };
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.avif': 'image/avif', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
const server = createServer((q, r) => {
  const p = normalize(decodeURIComponent(new URL(q.url, 'http://x').pathname)).replace(/^([\\/]|\.\.)+/, '');
  const f = join(here, 'dist', p || 'index.html');
  if (!f.startsWith(join(here, 'dist')) || !existsSync(f)) { r.writeHead(404).end(); return; }
  r.writeHead(200, { 'content-type': TYPES[extname(f)] ?? 'application/octet-stream' }).end(readFileSync(f));
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));
const base = `http://127.0.0.1:${server.address().port}`;
const { shots } = JSON.parse(readFileSync(join(here, 'trailer/edit.json')));
const SHOTS = new Function(`${readFileSync(join(here, 'trailer/shots.js'), 'utf8')}; return SHOTS;`)();
const exe = [process.env.SB_CHROME, 'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find((x) => x && existsSync(x));
say('begin', only ?? 'all', o.size, 'x', o.ss, exe);
for (const s of shots) {
  if (only && !only.includes(s.shot)) continue;
  const dir = join(root, s.shot), info = SHOTS[s.shot];
  mkdirSync(dir, { recursive: true });
  if (!only && readdirSync(dir).length >= s.out - s.in) continue;
  const b = await chromium.launch({ executablePath: exe, headless: true, args: [...(process.env.SB_GPU ? process.env.SB_GPU.split(' ') : ['--use-angle=d3d11', '--enable-gpu']), '--ignore-gpu-blocklist', '--mute-audio', '--force-color-profile=srgb', '--js-flags=--expose-gc', '--disable-background-timer-throttling'] });
  try {
    const t0 = Date.now();
    const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: Number(o.ss) });
    // The live soundtrack is not wanted here: the film has its own.
    await ctx.addInitScript(() => { const W = window.Worker; window.Worker = function (url, opt) { return opt?.name === 'slowburn-mixer' ? { postMessage() {}, terminate() {} } : new W(url, opt); }; });
    const page = await ctx.newPage();
    page.setDefaultTimeout(600000);
    page.on('pageerror', (e) => say('[page]', String(e).slice(0, 300)));
    await page.goto(`${base}/?still&play&tier=${o.tier}&level=${info.level}&seed=${info.seed ?? 20261222}`, { waitUntil: 'load' });
    await page.waitForFunction(() => window.__lab?.ready === true);
    say(s.shot, await page.evaluate(() => { const g = document.querySelector('canvas').getContext('webgl2'); const x = g.getExtension('WEBGL_debug_renderer_info'); return g.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : g.RENDERER); }));
    await page.addScriptTag({ path: join(here, 'trailer/stage.js') });
    await page.addScriptTag({ path: join(here, 'trailer/shots.js') });
    await page.addStyleTag({ content: s.hud ? '.sb-hints{display:none!important}' : '#overlay{display:none!important}' });
    await page.evaluate((n) => { const x = SHOTS[n]; x.stage(S); S.settle(x.settle ?? 1.5); x.begin?.(S); }, s.shot);
    if (s.hud) await page.evaluate(() => { window.__an = () => { for (const x of document.getAnimations()) { if (x.__t === undefined) { x.pause(); x.__t = 0; } else x.__t += 1000 / 60; const e = x.effect?.getComputedTiming().endTime ?? 1e9; try { x.currentTime = Math.min(x.__t, e); if (x.__t >= e) x.finish(); } catch { /* endless */ } } }; for (let i = 0; i < 120; i++) window.__an(); });
    for (let f = 0; f < s.out + 2; f++) {
      const file = join(dir, `${String(f).padStart(4, '0')}.png`);
      if (s.hud) {
        await page.evaluate(() => { S.tick(); window.__an(); S.render(); });
        if (f >= s.in) writeFileSync(file, await page.screenshot({ type: 'png', animations: 'allow', scale: 'css' }));
        continue;
      }
      const data = await page.evaluate(([keep, w, h]) => {
        S.tick();
        S.render();
        if (!keep) return null;
        // Drawn at twice the size, then brought down: smooth edges without softening the picture.
        const c = (window.__small ??= new OffscreenCanvas(w, h)), g = c.getContext('2d', { alpha: false });
        g.imageSmoothingQuality = 'high';
        g.drawImage(document.querySelector('canvas'), 0, 0, w, h);
        return c.convertToBlob({ type: 'image/png' }).then((x) => new Promise((r) => { const q = new FileReader(); q.onload = () => r(q.result.slice(22)); q.readAsDataURL(x); }));
      }, [f >= s.in, w, h]);
      if (data) writeFileSync(file, Buffer.from(data, 'base64'));
    }
    writeFileSync(join(root, `${s.shot}.json`), JSON.stringify(await page.evaluate(() => S.log)));
    say(s.shot, `${s.out - s.in} pictures in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  } catch (e) { say('[fail]', s.shot, String(e.stack ?? e).slice(0, 1200)); } finally { await b.close(); }
}
server.close();
say('finished');
process.exit(0);
