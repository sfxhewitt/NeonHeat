import { defineConfig, devices } from '@playwright/test';
import { chromiumArgs } from './playwright.config';

/** NEON HEAT: SLOWBURN on an emulated iPhone 17 Pro Max held sideways, software WebGL. `pnpm slowburn:e2e` */
const port = Number(process.env.SLOWBURN_PORT ?? 4199);
export default defineConfig({
  testDir: 'tests/slowburn',
  timeout: 300_000,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    ...devices['iPhone 13 landscape'],
    defaultBrowserType: 'chromium',
    viewport: { width: 956, height: 440 },
    deviceScaleFactor: 1, // the renderer picks its own; software WebGL cannot draw 3x
    baseURL: `http://localhost:${port}`,
    trace: 'off',
    launchOptions: { args: [...chromiumArgs, '--autoplay-policy=no-user-gesture-required'] },
  },
  webServer: {
    command: `pnpm --filter @neonheat/slowburn build && pnpm --filter @neonheat/slowburn preview --port ${port} --strictPort`,
    port,
    reuseExistingServer: false,
    timeout: 240_000,
  },
});
