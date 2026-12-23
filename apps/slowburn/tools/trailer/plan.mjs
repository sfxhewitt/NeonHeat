// Cuts the edit into slices for the render farm. Prints a GitHub matrix. usage: plan.mjs [only,these:fromFrame,shots]
// Indoor levels go to Macs, which draw on a real graphics chip. Lantern Row and the Helipad make Chrome on those Macs lose
// its graphics context while they load, so they are drawn in software on Linux, in many small slices.
import { readFileSync } from 'node:fs';
const { shots } = JSON.parse(readFileSync(new URL('./edit.json', import.meta.url)));
const SHOTS = new Function(`${readFileSync(new URL('./shots.js', import.meta.url), 'utf8')}; return SHOTS;`)();
const only = new Map((process.argv[2] || '').split(',').filter(Boolean).map((x) => { const [n, from] = x.split(':'); return [n, from === undefined ? -1 : Number(from)]; }));
const HANDLE = 6; // a few spare frames either side, for the cutting room
const include = [];
for (const s of shots) {
  if (only.size && !only.has(s.shot)) continue;
  const soft = ['lantern', 'helipad'].includes(SHOTS[s.shot].level);
  const a = only.get(s.shot) > 0 ? only.get(s.shot) : Math.max(0, s.in - HANDLE), b = s.out + HANDLE;
  const n = s.hud ? 1 : Math.max(1, Math.round((b - a) / (soft ? (s.ss === 1 ? 75 : 55) : 100)));
  for (let i = 0; i < n; i++) include.push({ shot: s.shot, from: Math.round(a + ((b - a) * i) / n), to: Math.round(a + ((b - a) * (i + 1)) / n), ss: s.ss ?? 1.5, hud: s.hud ? '--hud' : '', os: soft ? 'ubuntu-latest' : 'macos-15', gpu: soft ? '' : 'metal' });
}
console.info(JSON.stringify({ include }));
