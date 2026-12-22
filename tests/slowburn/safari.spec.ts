import { expect, test } from '@playwright/test';

/* Safari's engine, because the owner plays on an iPhone: it must boot, draw, start its sound from a tap and decode it.
 * Slow in software, so one short pass on the low tier. Needs `pnpm exec playwright install webkit` once. */
test.use({ browserName: 'webkit', launchOptions: {}, isMobile: true, hasTouch: true });

interface Lab {
  ready: boolean;
  step(sec: number): void;
  render(): void;
  game: { mode: string; d: { audio: { ctx?: AudioContext; failed?: boolean } } };
}
type LabWindow = Window & { __lab?: Lab };

test('Safari: title, first tap, sound and a drawn street', async ({ page }) => {
  const bad: string[] = [];
  page.on('pageerror', (e) => bad.push(String(e)));
  page.on('console', (m) => {
    if (m.type() === 'error' && !/favicon/.test(m.text())) bad.push(m.text());
  });
  await page.goto('/?tier=low&still');
  await page.waitForFunction(() => (window as LabWindow).__lab?.ready === true, undefined, { timeout: 240_000 });
  await page.evaluate(() => (window as LabWindow).__lab!.step(0.5));
  await page.locator('#overlay button:visible').first().tap({ force: true });
  await expect.poll(() => page.evaluate(() => (window as LabWindow).__lab!.game.d.audio.ctx?.state), { timeout: 30_000 }).toBe('running');
  expect(await page.evaluate(() => (window as LabWindow).__lab!.game.d.audio.failed ?? false)).toBe(false);
  // Read the canvas in the same breath as the draw: afterwards the browser may already have cleared it.
  const spread = await page.evaluate(() => {
    const l = (window as LabWindow).__lab!;
    l.step(0.5);
    l.render();
    const d = document.createElement('canvas');
    d.width = 64;
    d.height = 32;
    const x = d.getContext('2d')!;
    x.drawImage(document.querySelector<HTMLCanvasElement>('#game')!, 0, 0, 64, 32);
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
