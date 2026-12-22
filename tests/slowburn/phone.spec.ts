import { expect, test, type CDPSession, type Page } from '@playwright/test';

/* The lab handle the game leaves on window: enough of it for these tests. */
interface Lab {
  ready: boolean;
  step(sec: number, draw?: boolean): void;
  render(): void;
  game: {
    mode: string; slow: { on: boolean; meter: number; time: { scale: number } };
    runner: { pos: { x: number; z: number }; state: string; alive: boolean };
    aim: { yaw: number }; score: { shots: number; knockouts: number };
    ai: { enemies: { present: boolean; alive: boolean }[]; encounter: { active: boolean } | null };
  };
}
declare global {
  interface Window {
    __lab?: Lab;
  }
}

const problems = (page: Page): string[] => {
  const list: string[] = [];
  page.on('pageerror', (e) => list.push(String(e)));
  page.on('console', (m) => {
    if (m.type() === 'error' && !/favicon|GPU stall/.test(m.text())) list.push(m.text());
  });
  return list;
};
const ready = (page: Page): Promise<unknown> => page.waitForFunction(() => window.__lab?.ready === true, undefined, { timeout: 240_000 });
async function touch(cdp: CDPSession, type: 'touchStart' | 'touchMove' | 'touchEnd', points: { x: number; y: number; id: number }[]): Promise<void> {
  await cdp.send('Input.dispatchTouchEvent', { type, touchPoints: points.map((p) => ({ ...p, radiusX: 12, radiusY: 12, force: 0.6 })) });
}

test('boots to the title, starts from a tap, and both thumbs work', async ({ page }) => {
  const bad = problems(page);
  await page.goto('/?tier=low&still');
  await ready(page);
  expect(await page.evaluate(() => window.__lab!.game.mode)).toBe('title');
  await page.evaluate(() => { window.__lab!.step(0.5); window.__lab!.render(); });
  // Two taps at most: "tap to start", then the first button on the menu.
  for (let i = 0; i < 4 && (await page.evaluate(() => window.__lab!.game.mode)) !== 'play'; i++) {
    const b = page.locator('#overlay button:visible').first();
    if (await b.count()) await b.tap({ force: true });
    else await page.touchscreen.tap(478, 330);
    await page.waitForTimeout(500);
    await page.evaluate(() => window.__lab!.step(0.2));
  }
  expect(await page.evaluate(() => window.__lab!.game.mode)).toBe('play');

  const cdp = await page.context().newCDPSession(page);
  const start = await page.evaluate(() => ({ ...window.__lab!.game.runner.pos, yaw: window.__lab!.game.aim.yaw }));
  await touch(cdp, 'touchStart', [{ x: 170, y: 300, id: 1 }]);
  await touch(cdp, 'touchMove', [{ x: 170, y: 240, id: 1 }]);
  await page.evaluate(() => window.__lab!.step(0.8));
  const walked = await page.evaluate(() => ({ ...window.__lab!.game.runner.pos }));
  expect(Math.hypot(walked.x - start.x, walked.z - start.z)).toBeGreaterThan(1.5);

  // Right thumb looks while the left one keeps walking.
  await touch(cdp, 'touchStart', [{ x: 170, y: 240, id: 1 }, { x: 640, y: 120, id: 2 }]);
  for (let i = 1; i <= 8; i++) {
    await touch(cdp, 'touchMove', [{ x: 170, y: 240, id: 1 }, { x: 640 + i * 14, y: 120, id: 2 }]);
    await page.evaluate(() => window.__lab!.step(1 / 60));
  }
  const yaw = await page.evaluate(() => window.__lab!.game.aim.yaw);
  expect(Math.abs(yaw - start.yaw)).toBeGreaterThan(0.1);
  await touch(cdp, 'touchEnd', []);
  expect(bad).toEqual([]);
});

test('a fight on the low tier: Slowburn slows the world, foes go down, nothing breaks', async ({ page }) => {
  const bad = problems(page);
  await page.goto('/?tier=low&still&level=testroom&play&bot&god&seed=4');
  await ready(page);
  const seen = await page.evaluate(() => {
    const l = window.__lab!;
    let slowest = 1;
    for (let i = 0; i < 60 * 40 && l.game.score.knockouts < 5; i++) {
      l.step(1 / 60);
      slowest = Math.min(slowest, l.game.slow.time.scale);
      if (i % 240 === 0) l.render();
    }
    l.render();
    return { slowest, knockouts: l.game.score.knockouts, mode: l.game.mode };
  });
  expect(seen.slowest).toBeLessThan(0.25);
  expect(seen.knockouts).toBeGreaterThanOrEqual(5);
  // The picture is not blank and not one flat colour.
  const spread = await page.evaluate(() => {
    window.__lab!.render();
    const c = document.querySelector('canvas')!;
    const d = document.createElement('canvas');
    d.width = 64;
    d.height = 32;
    const x = d.getContext('2d')!;
    x.drawImage(c, 0, 0, 64, 32);
    const p = x.getImageData(0, 0, 64, 32).data;
    let lo = 255;
    let hi = 0;
    for (let i = 0; i < p.length; i += 4) {
      const v = (p[i]! + p[i + 1]! + p[i + 2]!) / 3;
      lo = Math.min(lo, v);
      hi = Math.max(hi, v);
    }
    return hi - lo;
  });
  expect(spread).toBeGreaterThan(40);
  expect(bad).toEqual([]);
});
