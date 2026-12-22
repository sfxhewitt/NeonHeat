import { readFileSync } from 'node:fs';
import { DataTexture, Group, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { harness, root } from './harness';
import { createBot } from '../../../apps/slowburn/src/game/bot';
import { Mask, type RayHit } from '../../../apps/slowburn/src/core/contracts';

const level = (id: string): never => {
  const dir = `${root}public/assets/levels/${id}/`;
  const data = JSON.parse(readFileSync(dir + 'level.json', 'utf8')) as { nav: string };
  return { data, scene: new Group(), lightmap: new DataTexture(), groupmap: new DataTexture(), probes: new ArrayBuffer(0), nav: new Uint8Array(readFileSync(dir + data.nav)) } as never;
};

describe('the camera', () => {
  it('never ends up on the far side of a wall, whatever the Runner backs into', async () => {
    // The tower's front door: security arches, pillars and planters, the tightest place in the game.
    const h = await harness(level('tower'), 11);
    const g = h.game;
    g.pilot = createBot({ god: true });
    h.game.jumpIn();
    const hit: RayHit = { point: new Vector3(), normal: new Vector3(), dist: 0, surface: 'concrete', ref: { kind: 'static' } };
    const from = new Vector3();
    const dir = new Vector3();
    let through = 0;
    let frames = 0;
    let hidden = 0;
    h.run(60, () => {
      if (g.rig.mode !== 'play' || !g.runner.alive) return false;
      frames++;
      if (g.rig.hides(g.runner)) hidden++;
      from.set(g.runner.pos.x, Math.max(g.runner.pos.y + 0.35, Math.min(g.rig.camera.position.y, g.runner.pos.y + 1.5)), g.runner.pos.z);
      dir.copy(g.rig.camera.position).sub(from);
      const d = dir.length();
      if (d > 0.05 && h.physics.raycast(from, dir.multiplyScalar(1 / d), d - 0.02, Mask.Static, hit)) through++;
      return false;
    });
    expect(frames).toBeGreaterThan(1000);
    // A few frames look round the edge of a pillar the Runner is leaning on: that is fine, being inside one is not.
    expect(through / frames).toBeLessThan(0.05);
    expect(hidden / frames).toBeLessThan(0.12);
  }, 60_000);

  it('films the last one down from a proper distance, wall or no wall', async () => {
    const shots: number[] = [];
    for (const [id, seed] of [['lantern', 5], ['lantern', 11], ['tower', 7]] as const) {
      const h = await harness(level(id), seed);
      const g = h.game;
      g.pilot = createBot({ god: true });
      g.jumpIn();
      let near = 9;
      h.run(200, () => {
        if (g.mode === 'upgrade') h.act({ type: 'upgrade', id: 'burn' });
        if (g.rig.mode === 'last' && g.rig.watched > 0.7) near = Math.min(near, g.rig.camera.position.distanceTo(g.rig.focus));
        else if (near < 9) {
          shots.push(near);
          near = 9;
        }
        return g.mode === 'results';
      });
    }
    expect(shots.length).toBeGreaterThan(6);
    expect(Math.min(...shots)).toBeGreaterThan(1.4);
  }, 120_000);
});
