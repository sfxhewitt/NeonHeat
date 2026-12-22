// Serves the built game and writes down what the page says about itself, for browsers nobody can attach to (Safari in the simulator).
// node serve.mjs <dist> <port> <logfile>
import { createServer } from 'node:http';
import { appendFileSync, readFileSync, statSync } from 'node:fs';
import { extname, join, normalize } from 'node:path';

const [root, port, log] = process.argv.slice(2);
const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.avif': 'image/avif', '.webp': 'image/webp', '.png': 'image/png', '.m4a': 'audio/mp4', '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json' };
const spy = `<script>(()=>{
  const id = Math.random().toString(36).slice(2, 6), t0 = Date.now();
  const send = (k, v) => { try { navigator.sendBeacon('/__log', JSON.stringify({ id, t: +((Date.now() - t0) / 1000).toFixed(2), k, v })); } catch {} };
  send('start', location.search + ' ' + innerWidth + 'x' + innerHeight + ' @' + devicePixelRatio + ' ' + navigator.userAgent);
  addEventListener('error', (e) => send('error', String(e.message) + ' ' + (e.filename || '') + ':' + e.lineno));
  addEventListener('unhandledrejection', (e) => send('reject', String(e.reason && (e.reason.stack || e.reason)).slice(0, 600)));
  for (const n of ['error', 'warn']) { const f = console[n]; console[n] = (...a) => { send(n, a.map(String).join(' ').slice(0, 900)); f.apply(console, a); }; }
  document.addEventListener('webglcontextlost', (e) => send('LOST', 'context lost ' + (e.statusMessage || '')), true);
  document.addEventListener('webglcontextrestored', () => send('restored', ''), true);
  let was = '', beat = 0;
  setInterval(() => {
    const b = window.__boot, l = window.__lab;
    if (b !== was) { was = b; send('boot', b); }
    if (++beat % 10 === 0) {
      const g = l && l.game, r = l && l.render3d;
      send('beat', g ? { mode: g.mode, level: g.levelId, tier: r.quality.tier, size: [r.w, r.h], calls: r.stats.calls, tris: r.stats.triangles, codec: r.squeeze.codec, err: r.squeeze.error, frames: window.__frames } : b);
    }
  }, 200);
  window.__frames = 0; const tick = () => { window.__frames++; requestAnimationFrame(tick); }; requestAnimationFrame(tick);
  const open = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (...a) { const c = open.apply(this, a); if (/webgl/.test(a[0])) send('context', a[0] + ' ' + (c ? (c.isContextLost() ? 'LOST' : 'ok') : 'null')); return c; };
})()</script>`;
createServer((req, res) => {
  const url = new URL(req.url, 'http://x');
  if (url.pathname === '/__log') {
    let b = '';
    req.on('data', (d) => (b += d));
    req.on('end', () => {
      appendFileSync(log, `${new Date().toISOString().slice(11, 23)} ${b}\n`);
      res.end('ok');
    });
    return;
  }
  let p = join(root, normalize(decodeURIComponent(url.pathname)));
  try {
    if (statSync(p).isDirectory()) p = join(p, 'index.html');
    let body = readFileSync(p);
    if (p.endsWith('.html')) body = String(body).replace('<head>', `<head>${spy}`);
    res.writeHead(200, { 'content-type': types[extname(p)] ?? 'application/octet-stream', 'cache-control': 'no-store' });
    res.end(body);
  } catch {
    res.writeHead(404);
    res.end();
  }
}).listen(Number(port), () => console.log(`http://localhost:${port}`));
