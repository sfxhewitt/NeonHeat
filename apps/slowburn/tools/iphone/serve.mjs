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
      send('beat', g ? { mode: g.mode, level: g.levelId, tier: r.quality.tier, size: [r.w, r.h], calls: r.stats.calls, tris: r.stats.triangles, codec: r.squeeze.codec, err: r.squeeze.error, frames: window.__frames, gpu: Math.round(M.tex) } : b);
    }
  }, 200);
  // What the GPU is asked for: textures in MB, and every program by name as it is linked and as it is first used.
  const G = WebGL2RenderingContext.prototype, wrap = (n, f) => { const o = G[n]; G[n] = function (...a) { return f.call(this, o, a); }; };
  const M = window.__gpu = { tex: 0, made: 0, programs: 0 }, held = new WeakMap(), cur = {}, names = new WeakMap(), src = new WeakMap(), used = new WeakSet();
  const bytes = { 0x881a: 8, 0x8814: 16, 0x8d70: 16, 0x8d7c: 4, 0x8229: 1, 0x822b: 2 };
  wrap('bindTexture', function (o, a) { cur[a[0]] = a[1]; return o.apply(this, a); });
  const put = (t, f, w, h, d, l) => { let b = 0; for (let i = 0; i < l; i++) b += Math.max(1, w >> i) * Math.max(1, h >> i) * (f >= 0x93b0 && f < 0x9400 ? 1 : bytes[f] || 4); b = b * d / 1e6; held.set(t, b); M.tex += b; M.made += b; };
  wrap('texStorage2D', function (o, a) { put(cur[a[0]], a[2], a[3], a[4], a[0] === 0x8513 ? 6 : 1, a[1]); return o.apply(this, a); });
  wrap('texStorage3D', function (o, a) { put(cur[a[0]], a[2], a[3], a[4], a[5], a[1]); return o.apply(this, a); });
  wrap('deleteTexture', function (o, a) { if (a[0]) M.tex -= held.get(a[0]) || 0; return o.apply(this, a); });
  wrap('shaderSource', function (o, a) { if (a[0]) src.set(a[0], a[1]); return o.apply(this, a); });
  wrap('attachShader', function (o, a) { const s = a[1] && src.get(a[1]); if (a[0] && s) { const n = names.get(a[0]) || { n: '', kb: 0 }; n.n = (/SHADER_NAME ([^ \\n]+)/.exec(s) || [0, n.n])[1]; n.kb += s.length / 1000; names.set(a[0], n); } return o.apply(this, a); });
  wrap('linkProgram', function (o, a) { M.programs++; const n = names.get(a[0]) || {}; send('link', M.programs + ' ' + n.n + ' ' + Math.round(n.kb || 0) + 'kB tex ' + Math.round(M.tex) + '/' + Math.round(M.made)); return o.apply(this, a); });
  wrap('useProgram', function (o, a) { if (a[0] && !used.has(a[0])) { used.add(a[0]); send('use', (names.get(a[0]) || {}).n + ' tex ' + Math.round(M.tex) + '/' + Math.round(M.made)); } return o.apply(this, a); });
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
