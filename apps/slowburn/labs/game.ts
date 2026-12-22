/** The whole game without sound: the lead's test page. Same URL options as the real one. */
import type { AudioApi } from '../src/core/contracts';
import { boot } from '../src/boot';

const silent = (): AudioApi => ({ unlock() {}, async load() {}, music() {}, update() {}, attach() {}, ui() {}, setPaused() {}, setVolumes() {}, beat: 0 });
boot(silent).catch((e: unknown) => {
  console.error(e);
});
