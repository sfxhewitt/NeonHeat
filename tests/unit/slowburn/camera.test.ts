import { readFileSync } from 'node:fs';
import { DataTexture, Group, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { harness, root } from './harness';
import { createBot } from '../../../apps/slowburn/src/game/bot';
import { Mask, type RayHit } from '../../../apps/slowburn/src/core/contracts';

describe('the camera', () => {
  it('never ends up on the far side of a wall, whatever the Runner backs into', async () => {
    // The tower's front door: security arches, pillars and planters, the tightest place in the game.
    const dir0 = `${root}public/assets/levels/tower/`;
    const data = JSON.parse(readFileSync(dir0 + 'level.json', 'utf8')) as { nav: string };
    const nav = new Uint8Array(readFileSync(dir0 + data.nav));
    const h = await harness({ data, scene: new Group(), lightmap: new DataTexture(), groupmap: new DataTexture(), probes: new ArrayBuffer(0), nav } as never, 11);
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
});
