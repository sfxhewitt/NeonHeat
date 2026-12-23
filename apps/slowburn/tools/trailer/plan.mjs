// Cuts the edit into slices for the render farm. Prints a GitHub matrix. usage: plan.mjs [slices] [only,these:fromFrame,shots]
import { readFileSync } from 'node:fs';
const { shots } = JSON.parse(readFileSync(new URL('./edit.json', import.meta.url)));
const want = Number(process.argv[2] || 20), only = new Map((process.argv[3] || '').split(',').filter(Boolean).map((x) => { const [n, from] = x.split(':'); return [n, from === undefined ? -1 : Number(from)]; }));
const HANDLE = 6; // a few spare frames either side, for the cutting room
const list = shots.filter((s) => !only.size || only.has(s.shot)).map((s) => ({ ...s, a: only.get(s.shot) > 0 ? only.get(s.shot) : Math.max(0, s.in - HANDLE), b: s.out + HANDLE, w: s.hud ? 1.25 : s.ss === 1 ? 0.5 : 1 }));
const total = list.reduce((n, s) => n + (s.b - s.a) * s.w, 0);
const include = [];
for (const s of list) {
  const n = s.hud ? 1 : Math.max(1, Math.min(Math.round(((s.b - s.a) * s.w * want) / total), Math.ceil((s.b - s.a) / 100)));
  for (let i = 0; i < n; i++) include.push({ shot: s.shot, from: Math.round(s.a + ((s.b - s.a) * i) / n), to: Math.round(s.a + ((s.b - s.a) * (i + 1)) / n), ss: s.ss ?? 1.5, hud: s.hud ? '--hud' : '' });
}
console.info(JSON.stringify({ include }));
