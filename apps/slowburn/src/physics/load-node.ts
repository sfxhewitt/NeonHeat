import initJolt from 'jolt-physics/wasm-compat';
import type { JoltModule } from './jolt';

let cached: Promise<JoltModule> | null = null;
/** For tests and tools in Node: the WASM is embedded in the script. Pass as `createPhysics(bus, { load: loadJoltNode })`. */
export const loadJoltNode = (): Promise<JoltModule> => (cached ??= initJolt() as unknown as Promise<JoltModule>);
