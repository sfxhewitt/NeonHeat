import { describe, expect, it } from 'vitest';
import post from '../../../apps/slowburn/content/post.json';
import { BurnTimeline } from '../../../apps/slowburn/src/render/post/burn';
import { gradeFor, postConfig } from '../../../apps/slowburn/src/render/post/config';
import { bakeFilm, createFilm, displayToLinear, filmic, luma, toOklab, type Rgb } from '../../../apps/slowburn/src/render/post/grade';
import { LightPicker, lineLobe, pointLobe, updateFrustum } from '../../../apps/slowburn/src/render/post/lights';
import { blueNoise, grainNoise } from '../../../apps/slowburn/src/render/post/noise';
import type { LevelId, LevelLight } from '../../../apps/slowburn/src/core/contracts';
import { Frustum, PerspectiveCamera, Vector3 } from 'three';

const LEVELS: LevelId[] = ['lantern', 'choir', 'tower', 'helipad', 'testroom'];
const NEON: Record<string, Rgb> = { magenta: [1, 0.03, 0.42], cyan: [0.03, 0.72, 1], amber: [1, 0.4, 0.1], acid: [0.78, 1, 0.03], red: [1, 0.035, 0.06], blue: [0.05, 0.12, 1] };
const lab: Rgb = [0, 0, 0];
const hueOf = (c: Rgb): { h: number; c: number; L: number } => {
  toOklab(c[0], c[1], c[2], lab);
  return { h: (Math.atan2(lab[2], lab[1]) * 180) / Math.PI, c: Math.hypot(lab[1], lab[2]), L: lab[0] };
};
const turn = (a: number, b: number): number => Math.abs(((a - b + 540) % 360) - 180);

describe('film', () => {
  it('puts middle grey and white where asked and never turns back', () => {
    for (const id of LEVELS) {
      const g = gradeFor(id);
      const f = filmic(g);
      expect(f(0.18)).toBeCloseTo(g.mid, 5);
      expect(f(g.white)).toBeCloseTo(1, 5);
      let last = -1;
      for (let e = -10; e <= 6; e += 0.25) {
        const v = f(2 ** e);
        expect(v).toBeGreaterThanOrEqual(last);
        last = v;
      }
    }
  });

  it('keeps every neon its own hue from deep shadow to burning white', () => {
    // Neutral stock, no split tone: what is left is the behaviour of the curve itself.
    const film = createFilm({ ...gradeFor('testroom'), shadows: [1, 1, 1], highlights: [1, 1, 1] }, false);
    const o: Rgb = [0, 0, 0];
    for (const [name, c] of Object.entries(NEON)) {
      const want = hueOf(c).h;
      let L = -1;
      for (let e = -4; e <= 6; e += 0.5) {
        film(c[0] * 2 ** e, c[1] * 2 ** e, c[2] * 2 ** e, o);
        const got = hueOf(o.map(displayToLinear) as Rgb);
        if (got.c > 0.03) expect(turn(got.h, want), `${name} at ${e} stops`).toBeLessThan(5);
        expect(got.L, `${name} gets brighter at ${e} stops`).toBeGreaterThanOrEqual(L - 1e-3);
        L = got.L;
      }
      // At working brightness it is as vivid as it came in, far above it is close to white.
      film(c[0] * 0.8, c[1] * 0.8, c[2] * 0.8, o);
      const [got, from] = [hueOf(o.map(displayToLinear) as Rgb), hueOf(c)];
      const src = from.c / from.L;
      expect(got.c / got.L, name).toBeGreaterThan(src * 0.85);
      film(c[0] * 40, c[1] * 40, c[2] * 40, o);
      expect(Math.min(...o), `${name} core`).toBeGreaterThan(0.93);
    }
  });

  it('gives finite display values for every level, in both states', () => {
    const n = 9;
    const t = new Uint16Array(n ** 3 * 4);
    for (const id of LEVELS)
      for (const slow of [false, true]) {
        let bad = 0;
        bakeFilm(createFilm(gradeFor(id), slow, 'p3'), n, t, (v) => {
          if (!(v >= 0 && v <= 1)) bad++;
          return 0;
        });
        expect(bad, `${id} ${slow}`).toBe(0);
      }
  });

  it('Slowburn sinks the dull world, cools it, and lifts neon and clean white', () => {
    for (const id of LEVELS) {
      const a: Rgb = [0, 0, 0];
      const b: Rgb = [0, 0, 0];
      const g = gradeFor(id);
      const normal = createFilm(g, false);
      const slow = createFilm(g, true);
      const both = (r: number, gr: number, bl: number): [number, number] => {
        normal(r, gr, bl, a);
        slow(r, gr, bl, b);
        return [luma(...a), luma(...b)];
      };
      const [wall, wallSlow] = both(0.07, 0.055, 0.045);
      expect(wallSlow, `${id} wall`).toBeLessThan(wall * 0.85);
      expect(b[2] / b[0], `${id} cool`).toBeGreaterThan(1.15);
      const [coat, coatSlow] = both(0.55, 0.56, 0.6);
      expect(coatSlow, `${id} coat`).toBeGreaterThan(coat);
      both(0.7, 0.03, 0.3);
      const [n, s] = [a, b].map((c) => hueOf(c.map(displayToLinear) as Rgb));
      expect(s!.L, `${id} neon brighter`).toBeGreaterThan(n!.L);
      expect(s!.c, `${id} neon more vivid`).toBeGreaterThan(n!.c);
    }
  });
});

describe('haze integrals', () => {
  const brute = (f: (s: number) => number, a: number, b: number): number => {
    const n = 20000;
    let s = 0;
    for (let i = 0; i < n; i++) s += f(a + ((i + 0.5) * (b - a)) / n);
    return (s * (b - a)) / n;
  };
  it('match brute force for points and lines', () => {
    const R = 5;
    for (const d of [0.1, 0.6, 2.5]) {
      const h = Math.sqrt(R * R - d * d);
      const w = (q2: number): number => (1 - q2 / (R * R)) ** 2;
      for (const [a, b] of [[-h, h], [-1, 0.4], [0.2, h]] as const) {
        expect(pointLobe(b, d * d, R) - pointLobe(a, d * d, R)).toBeCloseTo(brute((s) => w(d * d + s * s) / (d * d + s * s), a, b), 3);
        expect(lineLobe(b, d * d, R) - lineLobe(a, d * d, R)).toBeCloseTo(brute((s) => w(d * d + s * s) / Math.sqrt(d * d + s * s), a, b), 3);
      }
    }
  });
});

describe('Slowburn timeline', () => {
  const run = (t: BurnTimeline, burn: (s: number) => number, sec: number, scale = 0.16): void => {
    for (let i = 1; i <= Math.round(sec * 60); i++) t.update(burn(i / 60), scale, 1 / 60);
  };
  const rise = (s: number): number => 1 - Math.exp(-9 * s);

  it('adopts whatever it first sees without fireworks', () => {
    const t = new BurnTimeline(postConfig.burn);
    t.update(1, 0.16, 1 / 60);
    expect(t.on).toBe(true);
    expect(t.front).toBe(0);
    expect(t.held).toBeGreaterThan(0.9);
  });

  it('shows the ring in the very frame the button lands, then settles', () => {
    const t = new BurnTimeline(postConfig.burn);
    t.update(0, 1, 1 / 60);
    expect(t.mask).toBe(0);
    t.update(rise(1 / 60), 0.6, 1 / 60);
    expect(t.front).toBeGreaterThan(0.8);
    expect(t.ringPower).toBeGreaterThan(0.8);
    let r = 0;
    for (let i = 2; i < 24; i++) {
      t.update(rise(i / 60), 0.16, 1 / 60);
      expect(t.radius).toBeGreaterThan(r);
      r = t.radius;
      expect(t.mask).toBeGreaterThan(0.9);
    }
    run(t, () => 1, 0.6);
    expect(t.front).toBe(0);
    expect(t.radius).toBeGreaterThan(1000);
    expect(t.held).toBeGreaterThan(0.95);
    expect(t.kick).toBe(0);
  });

  it('closes in at the rim during the near-freeze, then snaps: one punch, all calm after 80 ms', () => {
    const t = new BurnTimeline(postConfig.burn);
    t.update(0, 1, 1 / 60);
    run(t, rise, 1);
    const calm = t.held;
    t.update(1, 0.035, 1 / 60);
    expect(t.held, 'the rim closes in').toBeGreaterThan(calm * 1.3);
    expect(t.pinch, 'the middle is not touched').toBe(0);
    let b = Math.exp(-11 / 60);
    t.update(b, 0.3, 1 / 60);
    expect(t.on).toBe(false);
    expect(t.out).toBe(true);
    expect(t.punch).toBeGreaterThan(0.9);
    expect(t.front, 'no front, so no veil of light on the way out').toBe(0);
    expect(t.kick).toBe(0);
    for (let i = 1; i <= 5; i++) {
      b *= Math.exp(-11 / 60);
      t.update(b, 1, 1 / 60);
      if (i === 2) expect(t.mask, 'the grade is back two frames later').toBeLessThan(0.05);
    }
    expect(t.punch).toBe(0);
    expect(t.rim).toBe(0);
    run(t, () => 0, 0.2);
    expect(t.ringPower).toBe(0);
  });

  it('catches up when renders are skipped, instead of starting the show late', () => {
    // 0.12 s after the snap, seen for the first time: the punch is over, the ring has all but left.
    const out = new BurnTimeline(postConfig.burn);
    out.update(1, 0.16, 1 / 60);
    out.update(1, 0.16, 1 / 60);
    out.update(Math.exp(-11 * 0.12), 0.9, 0.5);
    expect(out.on).toBe(false);
    expect(out.t).toBeGreaterThan(0.09);
    expect(out.t).toBeLessThan(0.13);
    expect(out.punch).toBe(0);
    expect(out.rim).toBe(0);
    // Switched on again long ago, unseen: settled, no ring.
    out.update(1 - Math.exp(-9 * 1.1), 0.11, 1.6);
    expect(out.ringPower).toBe(0);
    expect(out.front).toBe(0);
    expect(out.held).toBeGreaterThan(0.95);
  });

  it('keeps to the limits for what may bend and split', () => {
    const b = postConfig.burn;
    expect(postConfig.shock.bend).toBeLessThanOrEqual(0.015);
    expect(postConfig.shock.split).toBeLessThanOrEqual(0.004);
    expect(b.ringOutLook[0]).toBeLessThanOrEqual(0.015);
    expect(postConfig.shock.most).toBeLessThanOrEqual(0.015);
    // Steepest slope of the lens profile: above 1 it folds the picture over itself and signs fall to pieces.
    const slope = (bend: number, width: number): number => (2.33 * bend) / width;
    expect(slope(postConfig.shock.bend, postConfig.shock.width)).toBeLessThan(1);
    expect(slope(b.ringInLook[0], b.ringInLook[2])).toBeLessThan(1);
    expect(slope(b.ringOutLook[0], b.ringOutLook[2])).toBeLessThan(1);
    expect(b.rimKick[1] * 440, 'about 3 px on a 440 px high frame').toBeLessThanOrEqual(3);
    expect(b.middle).toBeGreaterThanOrEqual(0.6);
    expect(b.snapRim).toBeLessThanOrEqual(0.085);
  });

  it('survives being toggled quickly', () => {
    const t = new BurnTimeline(postConfig.burn);
    let b = 0;
    for (let i = 0; i < 400; i++) {
      const up = Math.floor(i / 7) % 2 === 0;
      b += ((up ? 1 : 0) - b) * 0.14;
      t.update(b, up ? 0.16 : 1, i % 50 === 0 ? 0 : 1 / 60);
      for (const v of [t.radius, t.mask, t.front, t.ring, t.ringPower, t.pinch, t.kick, t.punch, t.rim, t.held, t.breath]) expect(Number.isFinite(v)).toBe(true);
    }
  });
});

describe('light picking', () => {
  const light = (i: number, z: number, x = 0, group: -1 | 0 = -1): LevelLight => ({ id: `l${i}`, type: i % 2 ? 'tube' : 'point', pos: [x, 2, z], dir: [0, 0, 1], color: [1, 0.2, 0.6], intensity: 5, range: 6, group, volumetric: true });
  const cam = new PerspectiveCamera(52, 2, 0.1, 100);
  const see = (p: LightPicker, lights: LevelLight[], z: number, groups: Vector3[] = [], max = 8, dt = 1): number => {
    cam.position.set(0, 1.6, z);
    cam.rotation.set(0, Math.PI, 0);
    cam.updateMatrixWorld(true);
    const f = new Frustum();
    updateFrustum(f, cam);
    p.pick(lights, groups, cam, f, max, dt);
    let sum = 0;
    for (let i = 0; i < p.count; i++) sum += p.col[i]!.x;
    return sum;
  };

  it('takes the ones that matter, skips what is dark, behind or not volumetric', () => {
    const p = new LightPicker(postConfig.volumetrics);
    const all = [light(0, 6), light(1, -40), { ...light(2, 8), volumetric: false }, { ...light(3, 8), intensity: 0 }, light(4, 9, 0, 0)];
    see(p, all, 0, [new Vector3(0, 0, 0)]);
    expect(p.count).toBe(1);
    see(p, all, 0, [new Vector3(0, 0.5, 1)]);
    expect(p.count).toBe(2);
    expect(p.col[1]!.x + p.col[0]!.x).toBeCloseTo(5 * postConfig.volumetrics.point, 5); // the group is cyan now
  });

  it('a long strip glows by the metre, and no halo fills a hall', () => {
    const p = new LightPicker(postConfig.volumetrics);
    const tube = (half: number, intensity: number): LevelLight => ({ ...light(1, 5), dir: [half, 0, 0], intensity, range: 18 });
    expect(p.power(tube(10.6, 16))).toBeLessThan(p.power(tube(1.5, 7.9)) * 0.4); // from the first real level
    expect(p.power(tube(1.5, 5))).toBeCloseTo(5, 5);
    expect(p.reach(tube(1.5, 8))).toBeLessThanOrEqual(6);
  });

  it('never pops: what stays on screen changes strength smoothly while others come and go', () => {
    const p = new LightPicker(postConfig.volumetrics);
    const all = Array.from({ length: 40 }, (_, i) => light(i, i * 1.7, (i % 3) * 2 - 2));
    const strengths = (): Map<number, number> => new Map(Array.from({ length: p.count }, (_, k) => [p.index[k]!, p.strength[k]!]));
    const f = new Frustum();
    const sees = (i: number): boolean => {
      updateFrustum(f, cam);
      const l = all[i]!;
      return f.intersectsSphere({ center: new Vector3(...l.pos), radius: l.range * postConfig.volumetrics.haloRange + (l.type === 'tube' ? 1 : 0) } as never);
    };
    see(p, all, 0);
    let last = strengths();
    let view = all.map((_, i) => sees(i));
    let worst = 0;
    for (let z = 0.06; z < 40; z += 0.06) {
      see(p, all, z, [], 8, 1 / 60);
      const now = strengths();
      const shown = all.map((_, i) => sees(i));
      for (let i = 0; i < all.length; i++) if (view[i] && shown[i]) worst = Math.max(worst, Math.abs((now.get(i) ?? 0) - (last.get(i) ?? 0)));
      expect(p.count).toBeLessThanOrEqual(8);
      last = now;
      view = shown;
    }
    expect(worst).toBeLessThan(0.12);
  });
});

describe('noise and numbers', () => {
  it('dither noise has a flat histogram and little low-frequency energy', () => {
    const n = 64;
    const b = blueNoise(n);
    const h = new Array<number>(8).fill(0);
    for (const v of b) h[v >> 5]!++;
    for (const v of h) expect(Math.abs(v - (n * n) / 8)).toBeLessThan(8);
    // Averages over 4x4 blocks: white noise would spread by 74 / 4 = 18.
    let s = 0;
    for (let y = 0; y < n; y += 4) for (let x = 0; x < n; x += 4) {
      let m = 0;
      for (let k = 0; k < 16; k++) m += b[(y + (k >> 2)) * n + x + (k & 3)]!;
      s += (m / 16 - 127.5) ** 2;
    }
    expect(Math.sqrt(s / (n * n / 16))).toBeLessThan(8);
    const g = grainNoise(n);
    expect(Math.abs(g.reduce((a, v) => a + v, 0) / g.length - 127.5)).toBeLessThan(1.5);
  });

  it('post.json has a grade for every level and sane weights', () => {
    for (const id of LEVELS) expect(post.grades).toHaveProperty(id);
    expect(post.bloom.weights.every((w) => w > 0)).toBe(true);
    expect(post.volumetrics.lights.max).toBeLessThanOrEqual(16);
    expect(post.burn.snapTime).toBeLessThan(0.1);
  });
});
