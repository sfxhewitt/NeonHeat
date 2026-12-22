import { defineConfig } from 'vite';

export default defineConfig({
  // GitHub Pages serves this app from /<repo>/slowburn/; CI sets BASE_PATH.
  base: process.env.BASE_PATH ?? '/',
  // No hot reload: several headless test pages share this server and must not refresh each other.
  server: { host: true, port: 5199, strictPort: true, hmr: false },
  preview: { host: true, port: 4199 },
  build: { target: 'es2022', chunkSizeWarningLimit: 6000, sourcemap: false, assetsInlineLimit: 0 },
  optimizeDeps: { exclude: ['jolt-physics', '@recast-navigation/core', '@recast-navigation/generators', '@recast-navigation/wasm'] },
});
