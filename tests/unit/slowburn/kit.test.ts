import { existsSync, mkdtempSync, readFileSync, cpSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import type { LevelData } from '../../../apps/slowburn/src/core/contracts';

const app = join(__dirname, '../../../apps/slowburn');
const room = join(app, 'public/assets/levels/testroom');
const check = (dir: string): { code: number | null; out: string } => {
  const r = spawnSync('node', [join(app, 'tools/level_check.mjs'), dir], { encoding: 'utf8' });
  return { code: r.status, out: r.stdout + r.stderr };
};
/** A copy of the testroom with something changed. */
const spoiled = (change: (l: LevelData) => void): string => {
  const dir = mkdtempSync(join(tmpdir(), 'nh-level-'));
  cpSync(room, dir, { recursive: true });
  const l = JSON.parse(readFileSync(join(dir, 'level.json'), 'utf8')) as LevelData;
  change(l);
  writeFileSync(join(dir, 'level.json'), JSON.stringify(l));
  return dir;
};
const half = (h: number): number => {
  const s = h & 0x8000 ? -1 : 1;
  const e = (h >> 10) & 31;
  const m = h & 1023;
  return e === 31 ? NaN : s * (e ? 2 ** (e - 15) * (1 + m / 1024) : 2 ** -14 * (m / 1024));
};

describe.skipIf(!existsSync(join(room, 'level.json')))('level pipeline', () => {
  it('ships a testroom that passes its own checker', () => {
    const r = check(room);
    expect(r.out).not.toMatch(/ ! /);
    expect(r.code).toBe(0);
  });

  it('writes probes in runtime order, finite and lit', () => {
    const l = JSON.parse(readFileSync(join(room, 'level.json'), 'utf8')) as LevelData;
    const b = readFileSync(join(room, l.probes.file));
    const n = l.probes.dims[0] * l.probes.dims[1] * l.probes.dims[2];
    expect(b.byteLength).toBe(n * 4 * 4 * 2);
    const v = new Uint16Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
    expect([...v].every((x) => Number.isFinite(half(x)))).toBe(true);
    for (let i = 0; i < 3; i++) {
      const end = l.probes.min[i]! + l.probes.step[i]! * (l.probes.dims[i]! - 1);
      expect(l.probes.min[i]!).toBeGreaterThanOrEqual(l.bounds.min[i]! - 0.01);
      expect(end).toBeLessThanOrEqual(l.bounds.max[i]! + 0.01);
    }
  });

  it('notices broken levels', () => {
    const cases: [string, (l: LevelData) => void, RegExp][] = [
      ['a missing spawn', (l) => void (l.encounters[0]!.waves[0]!.enemies[0]!.spawn = 'nowhere'), /spawn nowhere, which does not exist/],
      ['an exit in mid-air outside', (l) => void (l.exit.pos = [40, 0, 0]), /exit .* outside the bounds/],
      ['a bad rotation', (l) => void (l.props[0]!.q = [1, 1, 1, 1]), /props\[0\]\.q is not valid/],
      ['a prop sunk to its middle', (l) => void (l.props.find((x) => x.type === 'crate')!.pos[1] = 0), /\(crate\) .* starts 35 cm inside collider/],
      ['an unknown prop', (l) => void (l.props[0]!.type = 'gazebo'), /gazebo, which props\.json does not have/],
      ['a wall across the hall', (l) => void l.colliders.push({ c: [0, 2, 0], h: [14, 4, 0.2], mat: 'concrete' }), /no way from the start to the exit/],
    ];
    for (const [name, change, message] of cases) {
      const r = check(spoiled(change));
      expect(r.out, name).toMatch(message);
      expect(r.code, name).toBe(1);
    }
  });
});
