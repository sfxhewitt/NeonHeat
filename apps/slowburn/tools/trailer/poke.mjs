// Runs an expression inside a staged level and prints it. usage: poke.mjs <level> "<js using S>"
import { chromium } from '@playwright/test';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
const here = dirname(fileURLToPath(import.meta.url));
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--mute-audio'] });
const page = await b.newPage({ viewport: { width: 320, height: 180 } });
page.on('pageerror', (e) => console.info('[pageerror]', String(e.stack ?? e).slice(0, 900)));
await page.goto(`http://localhost:4199/?still&play&tier=low&level=${process.argv[2]}`);
await page.waitForFunction(() => window.__lab?.ready === true);
await page.addScriptTag({ path: join(here, 'stage.js') });
await page.addScriptTag({ path: join(here, 'shots.js') });
console.info(JSON.stringify(await page.evaluate(`(async()=>{${process.argv[3]}})()`), null, 0));
await b.close();
