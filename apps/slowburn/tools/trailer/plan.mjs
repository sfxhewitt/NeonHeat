// Cuts the edit into slices for the render farm. Prints a GitHub matrix. usage: plan.mjs [slices] [only,these,shots]
import { readFileSync } from 'node:fs';
const { shots } = JSON.parse(readFileSync(new URL('./edit.json', import.meta.url)));
const want = Number(process.argv[2] || 20), only = (process.argv[3] || '').split(',').filter(Boolean);
const HANDLE = 6; // a few spare frames either side, for the cutting room
const list = shots.filter((s) => !only.length || only.includes(s.shot)).map((s) => ({ ...s, a: Math.max(0, s.in - HANDLE), b: s.out + HANDLE, w: s.hud ? 1.25 : s.ss === 1 ? 0.5 : 1 }));
const total = list.reduce((n, s) => n + (s.b - s.a) * s.w, 0);
const include = [];
for (const s of list) {
  const n = s.hud ? 1 : Math.max(1, Math.round(((s.b - s.a) * s.w * want) / total));
  for (let i = 0; i < n; i++) include.push({ shot: s.shot, from: Math.round(s.a + ((s.b - s.a) * i) / n), to: Math.round(s.a + ((s.b - s.a) * (i + 1)) / n), ss: s.ss ?? 1.5, hud: s.hud ? '--hud' : '' });
}
console.info(JSON.stringify({ include }));
