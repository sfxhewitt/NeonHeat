/**
 * Runs the game's own assembler in Node on the shipped files (decoded by ffmpeg) and writes the three stems and their sum
 * as raw float files, so the Python meters can judge exactly what players hear.   npx tsx assemble-check.ts lantern ...
 */
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { assemble } from '../../src/audio/assemble';
import { clipsOf, findClick } from '../../src/audio/bank';
import type { AudioIndex, Clip, Score } from '../../src/audio/types';

const here = dirname(fileURLToPath(import.meta.url));
const dir = join(here, '../../public/assets/audio');
const out = process.env.NH_AUDIO_TMP ?? '/tmp/nh/audio';
const index = JSON.parse(readFileSync(join(dir, 'index.json'), 'utf8')) as AudioIndex;

function decode(file: string, channels: number): Float32Array[] {
  const raw = execFileSync('ffmpeg', ['-v', 'error', '-i', join(dir, file), '-f', 'f32le', '-ac', String(channels), '-ar', '48000', '-'], { maxBuffer: 1 << 30 });
  const all = new Float32Array(raw.buffer, raw.byteOffset, raw.byteLength / 4);
  return Array.from({ length: channels }, (_, c) => Float32Array.from({ length: all.length / channels }, (_v, i) => all[i * channels + c]!));
}

for (const id of process.argv.slice(2)) {
  const score = JSON.parse(readFileSync(join(dir, index.scores[id]!), 'utf8')) as Score;
  const packs = new Map<string, Map<string, Clip[]>>();
  for (const p of new Set(score.clips.map((c) => c.pack))) {
    const info = index.packs[p]!;
    const data = decode(info.file, info.channels);
    packs.set(p, clipsOf(info, data, findClick(data[0]!, info.marker)));
  }
  const t0 = performance.now();
  const ch = Array.from({ length: 6 }, () => new Float32Array(score.length));
  const r = await assemble(score, (i) => packs.get(score.clips[i]!.pack)?.get(score.clips[i]!.name)?.[0] ?? null, ch);
  const ms = performance.now() - t0;
  const sum = new Float32Array(score.length * 2);
  for (let i = 0; i < score.length; i++) {
    sum[i * 2] = ch[0]![i]! + ch[2]![i]! + ch[4]![i]!;
    sum[i * 2 + 1] = ch[1]![i]! + ch[3]![i]! + ch[5]![i]!;
  }
  writeFileSync(join(out, `${id}.game.f32`), Buffer.from(sum.buffer));
  console.info(`${id}: assembled ${(score.length / 48000).toFixed(1)} s in ${ms.toFixed(0)} ms, limiter ${(20 * Math.log10(r.limited)).toFixed(1)} dB`);
}
