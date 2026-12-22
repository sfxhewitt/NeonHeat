import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { DataTexture, Group } from 'three';
import { describe, expect, it } from 'vitest';
import type { LevelData, LoadedLevel, PropDef } from '../../../apps/slowburn/src/core/contracts';
import { createBot } from '../../../apps/slowburn/src/game/bot';
import { harness, root } from './harness';

const dir = `${root}public/assets/levels/`;
const ids = existsSync(dir) ? readdirSync(dir).filter((d) => existsSync(`${dir}${d}/level.json`)) : [];
const STORY = ['lantern', 'choir', 'tower', 'helipad'];
const story = JSON.parse(readFileSync(`${root}content/story.json`, 'utf8')) as Record<string, { at: string }[]>;
const props = existsSync(`${root}public/assets/props/props.json`) ? (JSON.parse(readFileSync(`${root}public/assets/props/props.json`, 'utf8')) as Record<string, PropDef>) : {};

function load(id: string): LoadedLevel {
  const data = JSON.parse(readFileSync(`${dir}${id}/level.json`, 'utf8')) as LevelData;
  const nav = data.nav && existsSync(`${dir}${id}/${data.nav}`) ? new Uint8Array(readFileSync(`${dir}${id}/${data.nav}`)) : new Uint8Array(0);
  return { data, scene: new Group(), lightmap: new DataTexture(), groupmap: new DataTexture(), probes: new ArrayBuffer(0), nav };
}

describe.each(ids)('level %s', (id) => {
  const data = load(id).data;

  it('has everything the rules need, and every file it names', () => {
    for (const f of [data.lightmap.base, data.lightmap.groups, data.probes.file, data.nav]) expect(existsSync(`${dir}${id}/${f}`), f).toBe(true);
    expect(data.encounters.length).toBeGreaterThan(0);
    const spawns = new Set(data.spawns.map((s) => s.id));
    for (const e of data.encounters) for (const w of e.waves) for (const x of w.enemies) expect(spawns.has(x.spawn), `${e.id}: ${x.spawn}`).toBe(true);
    const gates = new Set(data.gates.map((g) => g.id));
    for (const e of data.encounters) for (const g of e.gates) expect(gates.has(g), `${e.id}: gate ${g}`).toBe(true);
    for (const p of data.props) expect(props[p.type], `prop ${p.type}`).toBeTruthy();
    // The story lines hang on these encounter ids.
    if (STORY.includes(id)) for (const l of story[id] ?? []) if (l.at.includes(':')) expect(data.encounters.some((e) => l.at.endsWith(`:${e.id}`)), l.at).toBe(true);
  });

  it('can be played from start to finish', async () => {
    const h = await harness(load(id), 11);
    h.game.pilot = createBot({ god: true });
    h.game.jumpIn();
    const took = h.run(420, () => h.game.mode === 'results' || h.game.mode === 'upgrade' && (h.act({ type: 'upgrade', id: 'burn' }), false));
    const enc = h.game.ai.encounter;
    const p = h.game.runner.pos;
    expect(h.counts.encounterClear ?? 0, `stopped after ${took.toFixed(0)} s in ${enc?.id} (${enc?.left} left) at ${p.x.toFixed(1)}, ${p.y.toFixed(1)}, ${p.z.toFixed(1)}`).toBe(data.encounters.length);
    if (STORY.includes(id)) expect(h.game.mode).toBe('results');
    expect(p.y).toBeGreaterThan(data.bounds.min[1] - 1);
  }, 240_000);
});

it('Heatwave has no end: wave after wave, never a results screen, no story upgrades', async () => {
  const id = ids.includes('helipad') ? 'helipad' : ids[0]!;
  const h = await harness(load(id), 5);
  h.game.pilot = createBot({ god: true });
  h.game.jumpIn(true);
  h.run(110, () => h.game.mode !== 'play');
  expect(h.game.mode).toBe('play');
  expect(h.game.ai.wave).toBeGreaterThanOrEqual(5);
}, 120_000);

it('there is at least one exported level to check', () => {
  expect(ids.length).toBeGreaterThan(0);
});
