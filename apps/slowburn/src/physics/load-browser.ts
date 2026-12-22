/// <reference types="vite/client" />
import initJolt from 'jolt-physics/wasm';
import wasmUrl from 'jolt-physics/jolt-physics.wasm.wasm?url';
import type { JoltModule } from './jolt';

let cached: Promise<JoltModule> | null = null;
/** The browser build: the .wasm is its own cacheable file next to the bundle. */
export const loadJolt = (): Promise<JoltModule> => (cached ??= initJolt({ locateFile: () => wasmUrl }) as unknown as Promise<JoltModule>);
