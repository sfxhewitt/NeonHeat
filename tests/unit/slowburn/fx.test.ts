import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import data from '../../../apps/slowburn/content/fx.json';
import { cfg } from '../../../apps/slowburn/src/fx/config';
import { heightAt, landing, speedAt } from '../../../apps/slowburn/src/fx/flight';
import { createFracture, fracture, MAX_PIECES, pieceCount } from '../../../apps/slowburn/src/fx/fracture';
import { Ground, hullPlanes } from '../../../apps/slowburn/src/fx/ground';
import { Rng } from '../../../apps/slowburn/src/core/math';
import type { BoxCollider } from '../../../apps/slowburn/src/core/contracts';

describe('fx: closed-form flight', () => {
  it('lands where a small-step simulation lands, with and without drag', () => {
    const rng = new Rng(4);
    for (let n = 0; n < 24; n++) {
      const y = rng.range(0, 4), vy = rng.range(-8, 12), k = rng.range(0.03, 4), g = rng.range(3, 12);
      const t = landing(y, vy, k, g, 0);
      let h = y;
      let v = vy;
      let s = 0;
      const dt = 1 / 2500;
      while ((h > 0 || v > 0) && s < 30) {
        v += (-g - k * v) * dt;
        h += v * dt;
        s += dt;
      }
      expect(Math.abs(t - s)).toBeLessThan(0.01);
      expect(Math.abs(heightAt(y, vy, k, g, t))).toBeLessThan(2e-3);
      expect(speedAt(vy, k, g, t)).toBeLessThanOrEqual(1e-6);
    }
  });

  it('never lands what floats away', () => {
    expect(landing(1, 2, 1, 0, 0)).toBe(60);
    expect(landing(5, -1, 4, 0, 0)).toBe(60); // drag stops it first
    expect(landing(1, -3, 0.5, 0, 0)).toBeGreaterThan(0.3);
  });
});

describe('fx: fractured glass', () => {
  const out = createFracture();
  const panes: [number, number][] = [[3, 2.6], [2, 1.55], [1.96, 0.85], [4, 1.1], [0.6, 0.6], [3, 3.6]];
  it('covers the pane exactly, wherever it is hit, with the number of pieces asked for', () => {
    const rng = new Rng(11);
    for (const [w, h] of panes) {
      for (let i = 0; i < 12; i++) {
        const want = pieceCount(w, h);
        const n = fracture(w, h, rng.range(-0.7, 0.7) * w, rng.range(-0.7, 0.7) * h, want, rng, out);
        expect(want).toBeGreaterThanOrEqual(60);
        expect(want).toBeLessThanOrEqual(140);
        expect(n).toBeGreaterThanOrEqual(60);
        expect(n).toBeLessThanOrEqual(MAX_PIECES);
        let area = 0;
        for (let p = 0; p < n; p++) {
          area += out.info[p * 3 + 2]!;
          expect(out.start[p + 1]! - out.start[p]!).toBeGreaterThanOrEqual(3);
          for (let j = out.start[p]!; j < out.start[p + 1]!; j++) {
            expect(Math.abs(out.xy[j * 2]!)).toBeLessThanOrEqual(w / 2 + 1e-4);
            expect(Math.abs(out.xy[j * 2 + 1]!)).toBeLessThanOrEqual(h / 2 + 1e-4);
          }
        }
        expect(Math.abs(area - w * h) / (w * h)).toBeLessThan(0.004);
      }
    }
  });
});

describe('fx: ground and roofs', () => {
  const box = (c: [number, number, number], h: [number, number, number], q?: [number, number, number, number]): BoxCollider => ({ c, h, mat: 'concrete', ...(q ? { q } : {}) });
  const turned: [number, number, number, number] = [0, Math.sin(Math.PI / 8), 0, Math.cos(Math.PI / 8)];
  const g = new Ground({
    bounds: { min: [-10, 0, -10], max: [10, 7, 10] },
    colliders: [box([0, -0.25, 0], [10, 0.25, 10]), box([5, 3, 5], [3, 0.1, 3]), box([-5, 0.5, -5], [2, 0.5, 0.5], turned)],
    hulls: [{ mat: 'concrete', points: [-6, 0, 4, -2, 0, 4, -6, 0, 8, -2, 0, 8, -6, 2, 8, -2, 2, 8] }],
  });
  it('finds the surface below a point, not the one above', () => {
    expect(g.floorBelow(5, 1, 5)).toBeCloseTo(0, 5);
    expect(g.floorBelow(5, 4, 5)).toBeCloseTo(3.1, 5);
    expect(g.floorBelow(0, 2, 0)).toBeCloseTo(0, 5);
    expect(g.floorBelow(-5, 3, -5)).toBeCloseTo(1, 5);
    expect(g.floorBelow(-3.4, 3, -5)).toBeCloseTo(0, 5); // beside the turned box
  });
  it('knows what is out in the rain', () => {
    expect(g.openSky(0, 0, 0)).toBe(true);
    expect(g.openSky(5, 0, 5)).toBe(false);
    expect(g.openSky(5, 3.1, 5)).toBe(true);
  });
  it('follows a sloping hull', () => {
    expect(hullPlanes([0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]).length / 4).toBe(4);
    expect(g.floorBelow(-4, 3, 6)).toBeCloseTo(1, 0);
    expect(g.floorBelow(-4, 3, 7.6)).toBeGreaterThan(g.floorBelow(-4, 3, 4.6));
  });
});

describe('fx.json', () => {
  it('has every spec a recipe names, and every recipe an event names', () => {
    const kinds = ['puffs', 'sparks', 'glows', 'solids', 'warps'] as const;
    for (const [name, r] of Object.entries(cfg.recipes)) {
      for (const k of kinds) for (const l of r[k] ?? []) expect(cfg[k][l.use], `${name}: ${k} "${l.use}"`).toBeDefined();
      for (const l of r.pieces ?? []) if (l.or) expect(cfg.solids[l.or], `${name}: stand-in "${l.or}"`).toBeDefined();
      for (const m of r.marks ?? []) expect(cfg.marks[m.use], `${name}: mark "${m.use}"`).toBeDefined();
    }
    for (const s of Object.values(cfg.surfaces)) for (const n of [s.hit, s.slam]) expect(cfg.recipes[n], n).toBeDefined();
    for (const w of Object.values(cfg.guns)) {
      expect(cfg.recipes[w.muzzle], w.muzzle).toBeDefined();
      if (w.case) expect(cfg.solids[w.case]).toBeDefined();
    }
    for (const n of Object.values(cfg.breaks)) expect(cfg.recipes[n], n).toBeDefined();
  });
  it('covers every weapon, foe and surface of the contract', () => {
    const shooters = ['twins', 'hornet', 'loudhailer', 'longshot', 'shunt', 'gunner', 'rusher', 'shotgunner', 'heavy', 'sniper', 'drone', 'boss'];
    for (const s of shooters) {
      expect(cfg.guns[s], s).toBeDefined();
      expect(cfg.tracers[s], s).toBeDefined();
    }
    for (const s of ['concrete', 'asphalt', 'metal', 'glass', 'wood', 'marble', 'plastic', 'fabric', 'water', 'armour', 'tile', 'dirt']) expect(cfg.surfaces[s], s).toBeDefined();
  });
  it('gives every kind of break in the props data a recipe, with real pieces for everything but glass', () => {
    const props = JSON.parse(readFileSync(new URL('../../../apps/slowburn/public/assets/props/props.json', import.meta.url), 'utf8')) as Record<string, { breaks: string }>;
    for (const [n, p] of Object.entries(props)) {
      const r = cfg.recipes[cfg.breaks[p.breaks]!];
      expect(r, `${n}: ${p.breaks}`).toBeDefined();
      if (p.breaks !== 'glass') expect(r!.pieces?.length, `${n}: pieces`).toBeGreaterThan(0);
    }
  });
  it('says for every puff how much it hides, and lets pale smoke only add light', () => {
    for (const [n, p] of Object.entries(cfg.puffs)) {
      expect(p.body, n).toBeGreaterThanOrEqual(0);
      expect(p.body, n).toBeLessThanOrEqual(1);
    }
    expect(cfg.puffs.thread!.body).toBe(0);
    expect(cfg.puffs.thread!.far).toBeLessThanOrEqual(15);
    expect(cfg.puffs.gunsmoke!.far).toBeLessThanOrEqual(15);
  });
  it('never puts two rings of light in one event, and caps every light', () => {
    for (const [name, r] of Object.entries(cfg.recipes)) {
      const rings = (r.glows ?? []).filter((l) => ['ring', 'floor'].includes(cfg.glows[l.use]!.shape)).reduce((n, l) => n + l.n, 0);
      expect(rings, name).toBeLessThanOrEqual(1);
      if (r.light) expect(r.light.cap, `${name}: light cap`).toBeGreaterThan(0);
    }
    expect(Object.keys(data.recipes).length).toBeGreaterThan(40);
  });
});
