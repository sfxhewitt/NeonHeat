import { expect, test, type Page } from '@playwright/test';

/* A PC with a mouse: the browser may refuse the pointer (for a second after Esc it always does), and looking must survive that. */
test.use({ isMobile: false, hasTouch: false, viewport: { width: 1280, height: 720 }, userAgent: undefined });

interface Lab {
  ready: boolean;
  step(sec: number): void;
  game: { mode: string; aim: { yaw: number }; slow: { on: boolean }; runner: { state: string } };
}
type LabWindow = Window & { __lab?: Lab; __refuse?: number; __asked?: number };
const lab = <T>(page: Page, f: (l: Lab) => T): Promise<T> => page.evaluate(`(${f.toString()})(window.__lab)`) as Promise<T>;

test('the mouse keeps looking when the browser refuses the pointer, and gets it back', async ({ page }) => {
  await page.addInitScript(() => {
    const w = window as LabWindow;
    w.__refuse = 0;
    w.__asked = 0;
    const real = Element.prototype.requestPointerLock;
    Element.prototype.requestPointerLock = function (this: Element, ...a: []) {
      w.__asked!++;
      if (w.__refuse! > 0) {
        w.__refuse!--;
        document.dispatchEvent(new Event('pointerlockerror'));
        return Promise.reject(new DOMException('The user has exited the lock', 'SecurityError'));
      }
      return real.apply(this, a) as unknown as Promise<void>;
    } as typeof real;
  });
  await page.goto('/?tier=low&still&level=testroom&play&god');
  await page.waitForFunction(() => (window as LabWindow).__lab?.ready === true, undefined, { timeout: 240_000 });
  const turned = async (dx: number): Promise<number> => {
    const before = await lab(page, (l) => l.game.aim.yaw);
    await page.mouse.move(640, 360);
    await lab(page, (l) => l.step(1 / 60));
    const at = await lab(page, (l) => l.game.aim.yaw);
    void before;
    await page.mouse.move(640 + dx, 360, { steps: 6 });
    await lab(page, (l) => l.step(1 / 60));
    return Math.abs((await lab(page, (l) => l.game.aim.yaw)) - at);
  };

  // Twice refused, as after Esc: the camera still turns, and the pointer is taken without another click.
  await page.evaluate(() => void ((window as LabWindow).__refuse = 2));
  await page.mouse.move(640, 360);
  await page.mouse.click(640, 360);
  expect(await page.evaluate(() => document.pointerLockElement === null)).toBe(true);
  expect(await turned(220)).toBeGreaterThan(0.2);
  await expect.poll(() => page.evaluate(() => document.pointerLockElement !== null), { timeout: 5000 }).toBe(true);

  // Refused for good, then the player clicks again.
  await page.evaluate(() => {
    (window as LabWindow).__refuse = 99;
    document.exitPointerLock();
  });
  await expect.poll(() => page.evaluate(() => document.pointerLockElement === null)).toBe(true);
  await lab(page, (l) => l.step(0.1));
  expect(await lab(page, (l) => l.game.mode)).toBe('pause');
  await page.locator('#overlay button:visible', { hasText: 'Resume' }).click();
  await lab(page, (l) => l.step(0.1));
  expect(await lab(page, (l) => l.game.mode)).toBe('play');
  await page.waitForTimeout(2600);
  expect(await turned(-200)).toBeGreaterThan(0.2);
  await page.evaluate(() => void ((window as LabWindow).__refuse = 0));
  await page.mouse.click(640, 360);
  await expect.poll(() => page.evaluate(() => document.pointerLockElement !== null), { timeout: 5000 }).toBe(true);
});

test('right click slows time without a dive; Space dives without slowing time', async ({ page }) => {
  await page.goto('/?tier=low&still&level=testroom&play&god');
  await page.waitForFunction(() => (window as LabWindow).__lab?.ready === true, undefined, { timeout: 240_000 });
  await page.mouse.move(640, 360);
  await page.mouse.click(640, 360);
  await page.keyboard.down('KeyW');
  await lab(page, (l) => l.step(0.3));
  await page.mouse.click(640, 360, { button: 'right' });
  await lab(page, (l) => l.step(0.1));
  expect(await lab(page, (l) => [l.game.slow.on, l.game.runner.state])).toEqual([true, 'move']);
  await page.mouse.click(640, 360, { button: 'right' });
  await lab(page, (l) => l.step(0.6));
  await page.keyboard.press('Space');
  await lab(page, (l) => l.step(0.1));
  expect(await lab(page, (l) => [l.game.slow.on, l.game.runner.state])).toEqual([false, 'dive']);
});
