// Headless captures of a lab page (or the game) on software WebGL.
//   tools/shot.sh "/labs/render.html?still=1" --size 956x440 --do "__lab.step(0.5)" --out /tmp/nh/x.png [--do ... --out ...]
// Every page under test exposes window.__lab = { ready: boolean, step(sec), render() } and, with ?still in the URL,
// never runs its own loop: only what you ask for is drawn. --do runs (await is allowed) before each capture.
// --dom captures the whole page (HTML overlay included) instead of just the first canvas.
// --touch emulates an iPhone 17 Pro Max in landscape. --eval "expr" prints a JSON result. --film N --dt S --out dir/ saves a strip.
import { chromium } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';

const a = process.argv.slice(2);
const opt = { size: '956x440', dpr: 1, timeout: 240, dom: false, touch: false, base: process.env.BASE ?? 'http://localhost:5199' };
const url = a.shift();
const jobs = [];
let cur = {};
while (a.length) {
  const k = a.shift();
  if (k === '--dom') opt.dom = true;
  else if (k === '--touch') opt.touch = true;
  else if (k === '--do') cur.do = a.shift();
  else if (k === '--eval') jobs.push({ eval: a.shift() });
  else if (k === '--film') cur.film = Number(a.shift());
  else if (k === '--dt') cur.dt = Number(a.shift());
  else if (k === '--out') { cur.out = a.shift(); jobs.push(cur); cur = {}; }
  else if (k.startsWith('--')) opt[k.slice(2)] = a.shift();
}
const [w, h] = opt.size.split('x').map(Number);
const t0 = Date.now();
const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--disable-dev-shm-usage', '--mute-audio', '--autoplay-policy=no-user-gesture-required'] });
let bad = 0;
try {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: Number(opt.dpr), hasTouch: opt.touch, isMobile: opt.touch });
  const page = await ctx.newPage();
  page.setDefaultTimeout(Number(opt.timeout) * 1000);
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') { bad++; if (bad < 25) console.info(`[${m.type()}]`, m.text().slice(0, 900)); } });
  page.on('pageerror', (e) => { bad++; console.info('[pageerror]', String(e.stack ?? e).slice(0, 1200)); });
  await page.goto(opt.base + url, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__lab && window.__lab.ready === true);
  console.info(`ready after ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  const grab = async (code, out) => {
    mkdirSync(dirname(out), { recursive: true });
    const s = Date.now();
    if (opt.dom) {
      await page.evaluate(`(async()=>{${code ?? ''}; await window.__lab.render?.();})()`);
      await page.screenshot({ path: out });
    } else {
      const data = await page.evaluate(`(async()=>{${code ?? ''}; await window.__lab.render(); return document.querySelector('canvas').toDataURL('image/png');})()`);
      writeFileSync(out, Buffer.from(data.split(',')[1], 'base64'));
    }
    console.info(`${out} (${((Date.now() - s) / 1000).toFixed(1)}s)`);
  };
  for (const j of jobs) {
    if (j.eval) console.info(JSON.stringify(await page.evaluate(`(async()=>(${j.eval}))()`)));
    else if (j.film) {
      if (j.do) await page.evaluate(`(async()=>{${j.do}})()`);
      for (let i = 0; i < j.film; i++) await grab(i ? `await __lab.step(${j.dt ?? 0.1})` : '', `${j.out}/${String(i).padStart(3, '0')}.png`);
    } else await grab(j.do, j.out);
  }
} catch (e) {
  console.info('[fail]', String(e).slice(0, 1500));
  process.exitCode = 1;
} finally {
  await browser.close();
}
if (bad) console.info(`${bad} console problem(s)`);
