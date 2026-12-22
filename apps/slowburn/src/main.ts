import { createAudio } from './audio';
import { boot } from './boot';

boot(createAudio).catch((err: unknown) => {
  console.error(err);
  const el = document.getElementById('overlay');
  if (el) {
    el.style.cssText = 'display:grid;place-items:center;color:#cfe;font:15px system-ui;text-align:center;padding:24px;pointer-events:auto';
    el.textContent = `SLOWBURN could not start on this device. ${String(err instanceof Error ? err.message : err)}`;
  }
});
