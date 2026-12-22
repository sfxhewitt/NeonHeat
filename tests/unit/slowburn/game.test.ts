import { describe, expect, it } from 'vitest';
import { createBot } from '../../../apps/slowburn/src/game/bot';
import { Slowburn } from '../../../apps/slowburn/src/game/slowburn';
import { harness } from './harness';

describe('Slowburn clock', () => {
  it('slows the world to about a sixth, the Runner less, and drains the meter', () => {
    const s = new Slowburn();
    s.start();
    for (let i = 0; i < 30; i++) s.update(1 / 60, false);
    expect(s.time.scale).toBeLessThan(0.18);
    expect(s.time.heroDt).toBeGreaterThan(s.time.worldDt * 1.8);
    expect(s.time.burn).toBeGreaterThan(0.9);
    expect(s.meter).toBeLessThan(0.92);
  });
  it('snaps back once, releases what was banked, and returns to full speed', () => {
    const s = new Slowburn();
    let snaps = 0;
    s.onSnap = () => snaps++;
    s.start();
    for (let i = 0; i < 60; i++) s.update(1 / 60, false);
    s.stop();
    for (let i = 0; i < 60; i++) s.update(1 / 60, false);
    expect(snaps).toBe(1);
    expect(s.time.scale).toBe(1);
    expect(s.time.burn).toBeLessThan(0.01);
  });
  it('ends by itself when the meter runs dry', () => {
    const s = new Slowburn();
    s.start();
    for (let i = 0; i < 60 * 8; i++) s.update(1 / 60, false);
    expect(s.phase).toBe('off');
  });
});

describe('jump and slow motion at a desk', () => {
  const press = async (keys: { slowburn?: boolean; jump?: boolean; moveY?: number }): Promise<{ h: Awaited<ReturnType<typeof harness>>; top: number; states: Set<string>; slowed: boolean }> => {
    const h = await harness(null, 2);
    let n = 0;
    h.game.pilot = (_g, i) => {
      n++;
      i.device = 'mouse';
      i.moveY = keys.moveY ?? 0;
      if (n === 30) Object.assign(i, { slowburn: keys.slowburn ?? false, jump: keys.jump ?? false });
    };
    h.game.jumpIn();
    const floor = h.game.runner.pos.y;
    const states = new Set<string>();
    let top = 0;
    let slowed = false;
    h.run(2.2, () => {
      states.add(h.game.runner.state);
      top = Math.max(top, h.game.runner.pos.y - floor);
      slowed ||= h.game.slow.on;
      return false;
    });
    return { h, top, states, slowed };
  };

  it('right click on the run slows time and leaves the feet on the floor', async () => {
    const r = await press({ slowburn: true, moveY: 1 });
    expect(r.slowed).toBe(true);
    expect(r.states.has('dive')).toBe(false);
    expect(r.top).toBeLessThan(0.2);
  });
  it('Space on the run dives at full speed', async () => {
    const r = await press({ jump: true, moveY: 1 });
    expect(r.states.has('dive')).toBe(true);
    expect(r.slowed).toBe(false);
  });
  it('Space on the spot is a hop, and lands', async () => {
    const r = await press({ jump: true });
    expect(r.states.has('dive')).toBe(false);
    expect(r.top).toBeGreaterThan(0.55);
    expect(r.top).toBeLessThan(1.1);
    expect(r.h.game.runner.mover.grounded).toBe(true);
    expect(r.slowed).toBe(false);
  });
});

describe('the whole game, headless, in the proving ground', () => {
  it('the bot clears the fight with Slowburn, juggles bodies and gets the last-one-down shot', async () => {
    const h = await harness(null, 3);
    h.game.pilot = createBot({ god: true });
    h.game.jumpIn();
    // Nobody comes apart: every bone, coat tails included, stays within arm's reach of its own hips.
    let span = 0;
    h.run(150, () => {
      for (const e of h.game.ai!.enemies) {
        if (!e.present) continue;
        const p = e.pose.p;
        for (let i = 3; i < p.length; i += 3) span = Math.max(span, Math.hypot(p[i]! - p[0]!, p[i + 1]! - p[1]!, p[i + 2]! - p[2]!));
      }
      return (h.counts.encounterClear ?? 0) > 0;
    });
    expect(span).toBeGreaterThan(0.8);
    expect(span).toBeLessThan(1.6);
    expect(h.counts.encounterStart).toBeGreaterThan(0);
    expect(h.counts.encounterClear).toBe(1);
    expect(h.counts.enemyDown).toBeGreaterThanOrEqual(10);
    expect(h.counts.slowburn).toBeGreaterThan(1);
    expect(h.counts.launch ?? 0).toBeGreaterThan(0);
    expect(h.game.score.total).toBeGreaterThan(1000);
    expect(h.game.rig.mode).toBe('last');
    h.run(6);
    expect(h.game.rig.mode).toBe('play');
  }, 60_000);

  it('a Runner who stands still goes down, and retry puts everything back', async () => {
    const h = await harness(null, 5);
    h.game.pilot = (_g, i) => {
      i.moveY = _g.runner.pos.z < -4 ? 1 : 0;
    };
    h.game.jumpIn();
    h.game.runner.maxHp = h.game.runner.hp = 30;
    h.run(90, () => h.game.mode === 'down');
    expect(h.game.mode).toBe('down');
    h.act({ type: 'retry' });
    expect(h.game.mode).toBe('play');
    expect(h.game.runner.alive).toBe(true);
    expect(h.game.ai.enemies.filter((e) => e.present && e.alive).length).toBe(0);
  }, 60_000);
});

it('a rail round goes through one foe and still hits the next in line', async () => {
  const h = await harness(null, 9);
  h.game.jumpIn();
  h.game.pilot = (g, i) => void (i.moveY = g.runner.pos.z < -6.5 ? 1 : 0);
  h.run(3, () => h.game.ai.enemies.filter((e) => e.present && e.alive).length >= 2);
  const [a, b] = h.game.ai.enemies.filter((e) => e.present && e.alive);
  const out = { id: 0, bone: 0, zone: 'torso' as const, point: a!.chest.clone(), dist: 0 };
  const dir = b!.chest.clone().sub(a!.chest).normalize();
  const from = a!.chest.clone().addScaledVector(dir, -1);
  const to = b!.chest.clone().addScaledVector(dir, 1);
  expect(h.game.ai.hitTest(from, to, 0.03, out)).toBe(true);
  expect(out.id).toBe(a!.id);
  expect(h.game.ai.hitTest(out.point.clone(), to, 0.03, out, a!.id)).toBe(true);
  expect(out.id).not.toBe(a!.id);
}, 60_000);
