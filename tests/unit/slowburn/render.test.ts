import { BoxGeometry, BufferAttribute, BufferGeometry, DataUtils, Matrix4, Mesh, PerspectiveCamera, Quaternion, Scene, SphereGeometry, Vector3, Vector4, type WebGLRenderer } from 'three';
import { describe, expect, it } from 'vitest';
import { greybox } from '../../../apps/slowburn/src/assets/greybox';
import type { LevelData, LightGroup, LoadedLevel, PropBody, PropDef, Tier } from '../../../apps/slowburn/src/core/contracts';
import { tierFor } from '../../../apps/slowburn/src/render/bench';
import { CellMesh, collapse, fuse, sortCells, type Sight } from '../../../apps/slowburn/src/render/cells';
import { CFG, featuresFor, LAYER_COUNT, qualityFor } from '../../../apps/slowburn/src/render/config';
import { probeLevel } from '../../../apps/slowburn/src/render/env';
import { BODY_LIGHT, fillProbes, LightField } from '../../../apps/slowburn/src/render/field';
import { animateGroups, groupLevel, NeonTable, turnHue } from '../../../apps/slowburn/src/render/groups';
import { dress, layersIn } from '../../../apps/slowburn/src/render/level';
import { LightPool } from '../../../apps/slowburn/src/render/lights';
import { Registry } from '../../../apps/slowburn/src/render/materials';
import { PropViews } from '../../../apps/slowburn/src/render/props';
import { herd, Rows } from '../../../apps/slowburn/src/render/rigid';

const group = (mode: LightGroup['mode'], o: Partial<LightGroup> = {}): LightGroup => ({ channel: 0, color: [1, 0.1, 0.6], mode, speed: 1, min: 0.2, max: 1, ...o });

describe('light groups', () => {
  it('stay inside min..max in every mode, at any time and beat', () => {
    for (const mode of ['steady', 'flicker', 'pulse', 'beat', 'strobe', 'sweep'] as const) {
      for (let i = 0; i < 4000; i++) {
        const v = groupLevel(group(mode), i * 0.013, (i % 10) / 9);
        expect(v).toBeGreaterThanOrEqual(0.2 - 1e-6);
        expect(v).toBeLessThanOrEqual(1 + 1e-6);
      }
    }
  });
  it('flicker is lit most of the time but does stutter; strobe is dark most of the time but does flash', () => {
    const share = (mode: LightGroup['mode'], over: number): number => {
      let n = 0;
      for (let i = 0; i < 12000; i++) if (groupLevel(group(mode), i / 60, 0) > over) n++;
      return n / 12000;
    };
    expect(share('flicker', 0.9)).toBeGreaterThan(0.4);
    expect(share('flicker', 0.9)).toBeLessThan(0.97);
    expect(share('strobe', 0.6)).toBeGreaterThan(0.003);
    expect(share('strobe', 0.6)).toBeLessThan(0.15);
  });
  it('turning a hue keeps grey grey and comes back round', () => {
    const v = new Vector3();
    turnHue(0.5, 0.5, 0.5, 0.37, v);
    expect(v.distanceTo(new Vector3(0.5, 0.5, 0.5))).toBeLessThan(1e-6);
    turnHue(1, 0.1, 0.3, 1, v);
    expect(v.distanceTo(new Vector3(1, 0.1, 0.3))).toBeLessThan(1e-6);
  });
  it('a shot-out sign goes dark and takes a little of its group with it', () => {
    const l = greybox();
    const neon = new NeonTable();
    neon.measure((l.scene.getObjectByName('emit_neon') as Mesh).geometry);
    const colors = [new Vector3(), new Vector3(), new Vector3()];
    const tints = [new Vector4(), new Vector4(), new Vector4()];
    animateGroups(l.data, 1, 0, neon.gain, colors, tints);
    const before = colors[1]!.y;
    neon.set(1, false);
    for (let i = 0; i < 60; i++) neon.update(1 / 60);
    animateGroups(l.data, 1, 0, neon.gain, colors, tints);
    expect((neon.texture.image.data as Float32Array)[4]).toBe(0);
    expect(colors[1]!.y).toBeLessThan(before);
    expect(colors[1]!.y).toBeGreaterThan(before * 0.3);
    neon.set(1, true);
    neon.update(1 / 60);
    expect(neon.gain[1]).toBe(1);
  });
});

describe('dynamic lights', () => {
  const eye = new Vector3(0, 1.6, 0);
  const ahead = new Vector3(0, 0, 1);
  const arrays = (n: number): [Vector4[], Vector4[]] => [Array.from({ length: n }, () => new Vector4()), Array.from({ length: n }, () => new Vector4())];
  it('hands over the strongest few, brightest first, and forgets them when their life is over', () => {
    const pool = new LightPool(3);
    for (let i = 0; i < 8; i++) pool.flash(new Vector3(i, 1, 4), [1, 1, 1], 1 + i, 5, 0.1);
    const [p, c] = arrays(3);
    expect(pool.write(eye, ahead, p, c)).toBe(3);
    expect(c[0]!.x).toBeGreaterThanOrEqual(c[1]!.x);
    expect(c[1]!.x).toBeGreaterThanOrEqual(c[2]!.x);
    pool.update(0.2);
    expect(pool.write(eye, ahead, p, c)).toBe(0);
  });
  it('ignores what is well behind the camera and keeps held lights until released', () => {
    const pool = new LightPool(4);
    const h = pool.acquire();
    h.pos.set(0, 1, 6);
    h.intensity = 2;
    h.range = 5;
    pool.flash(new Vector3(0, 1, -20), [1, 1, 1], 50, 5, 1);
    const [p, c] = arrays(4);
    expect(pool.write(eye, ahead, p, c)).toBe(1);
    pool.release(h);
    expect(pool.write(eye, ahead, p, c)).toBe(0);
  });
  it('never runs out: more flashes than the pool holds replace the oldest', () => {
    const pool = new LightPool(2, 4);
    for (let i = 0; i < 50; i++) pool.flash(new Vector3(0, 1, 3), [1, 1, 1], 1, 5, 1);
    const [p, c] = arrays(2);
    expect(pool.write(eye, ahead, p, c)).toBe(2);
  });
});

describe('probe volume', () => {
  const level = (dims: [number, number, number], fill: (x: number, y: number, z: number) => number[]): LoadedLevel => {
    const n = dims[0] * dims[1] * dims[2];
    const half = new Uint16Array(n * 16);
    for (let z = 0; z < dims[2]; z++) for (let y = 0; y < dims[1]; y++) for (let x = 0; x < dims[0]; x++) {
      const i = x + dims[0] * (y + dims[1] * z);
      const v = fill(x, y, z); // base, g0, g1, g2, valid
      for (let k = 0; k < 3; k++) half[(k * n + i) * 4] = DataUtils.toHalfFloat(v[0]!);
      for (let k = 0; k < 4; k++) half[(3 * n + i) * 4 + k] = DataUtils.toHalfFloat(v[k + 1]!);
    }
    const l = greybox();
    return { ...l, probes: half.buffer, data: { ...l.data, probes: { file: '', min: [0, 0, 0], step: [1, 1, 1], dims } } as LevelData };
  };
  it('fills probes inside walls from their neighbours and leaves the rest alone', () => {
    const l = level([3, 1, 1], (x) => (x === 1 ? [0, 0, 0, 0, 0] : [x === 0 ? 1 : 3, 0.5, 0, 0, 1]));
    const d = fillProbes(l);
    expect(DataUtils.fromHalfFloat(d[4]!)).toBeCloseTo(2, 2);
    expect(DataUtils.fromHalfFloat(d[0]!)).toBeCloseTo(1, 2);
  });
  it('tells a body which way its group lamp is, and how much of the light each lamp makes', () => {
    const l = level([5, 3, 5], () => [0.2, 0.3, 0.1, 0, 1]);
    l.data.lights = [
      { id: 'a', type: 'tube', pos: [10, 1, 2], dir: [0, 0, 1], color: [1, 0, 1], intensity: 5, range: 20, group: 0, volumetric: false },
      { id: 'b', type: 'point', pos: [2, 1, 3], color: [1, 1, 1], intensity: 1, range: 6, group: -1, volumetric: false },
    ];
    const f = new LightField(l.data, fillProbes(l));
    const out = new Float32Array(BODY_LIGHT);
    f.describe(new Vector3(2, 1, 2), out, 0);
    expect(out[0]).toBeGreaterThan(0.99); // group 0 shines from +x
    expect(out[3]).toBeGreaterThan(0.8); // one lamp: one-sided
    expect(out[7]).toBeLessThan(0.05); // group 1 has no lamp and an even field: no direction
    expect(out[12 + 3]).toBe(-1); // the near steady lamp comes first
    expect(out[12 + 7]! + out[20 + 7]!).toBeCloseTo(1, 2);
    expect(out[28 + 3]).toBe(-2); // no third lamp
  });
  it('reads the light level at a reflection point', () => {
    const l = level([3, 3, 3], () => [0.25, 0.1, 0.4, 0, 1]);
    const v = probeLevel(l, [1, 1, 1]);
    expect(v.base).toBeCloseTo(0.25, 2);
    expect(v.groups).toBeCloseTo(0.4, 2);
  });
});

describe('tiers', () => {
  const order: Tier[] = ['low', 'mid', 'high', 'max'];
  it('get heavier step by step and fill in the whole contract', () => {
    for (let i = 1; i < order.length; i++) {
      const a = qualityFor(order[i - 1]!), b = qualityFor(order[i]!);
      for (const k of ['pixelRatio', 'msaa', 'reflections', 'shadowSize', 'volumetrics', 'bloomMips', 'dynamicLights', 'particles', 'rain'] as const) expect(b[k], `${k} ${order[i]}`).toBeGreaterThanOrEqual(a[k]);
      expect(featuresFor(order[i]!).shadowTaps).toBeGreaterThanOrEqual(featuresFor(order[i - 1]!).shadowTaps);
    }
    expect(CFG.layers).toHaveLength(LAYER_COUNT);
  });
  it('are picked by speed, with memory as a brake', () => {
    expect(tierFor(0.5, 8, true)).toBe('max');
    expect(tierFor(CFG.benchmark.budgetMs.high * 0.9, 8, true)).toBe('high');
    expect(tierFor(500, 8, false)).toBe('low');
    expect(tierFor(0.5, 3, true)).toBe('mid');
    expect(tierFor(null, 8, true)).toBe('mid');
  });
});

describe('level parsing', () => {
  it('knows which material layers a mesh uses and gives bare meshes what the shaders read', () => {
    const l = greybox();
    const g = (l.scene.getObjectByName('static_hall') as Mesh).geometry;
    const used = new Set<number>();
    layersIn(g, used);
    expect([...used]).toEqual([0]);
    g.deleteAttribute('uv');
    g.deleteAttribute('color');
    dress(g);
    expect(g.getAttribute('uv').itemSize).toBe(2);
    expect(g.getAttribute('color').itemSize).toBe(4);
  });
});

describe('models of a level', () => {
  it('are the Runner and whoever the encounters send', async () => {
    const { modelsOf } = await import('../../../apps/slowburn/src/render/characters');
    const l = greybox();
    expect([...modelsOf(l.data)].sort()).toEqual(['guard', 'runner']);
    l.data.encounters[0]!.waves[0]!.enemies.push({ type: 'gunner', faction: 'choir', spawn: 's0' }, { type: 'boss', faction: 'kurogane', spawn: 's0' }, { type: 'drone', faction: 'kurogane', spawn: 's0' });
    expect([...modelsOf(l.data)].sort()).toEqual(['boss', 'chorister', 'drone', 'guard', 'runner']);
  });
});

describe('outfits', () => {
  it('splits a mesh by its _kit attribute without losing a triangle', async () => {
    const { splitKits } = await import('../../../apps/slowburn/src/render/characters');
    const g = new BufferGeometry();
    g.setAttribute('_kit', new BufferAttribute(new Float32Array([0, 0, 0, 2, 2, 2, 4, 4, 4]), 1));
    g.setIndex([0, 1, 2, 3, 4, 5, 6, 7, 8, 2, 1, 0]);
    const parts = splitKits(g);
    expect(parts.map((p) => p[0])).toEqual([0, 2, 4]);
    expect(Array.from(parts[0]![1]!.array)).toEqual([0, 1, 2, 2, 1, 0]);
    expect(parts.reduce((n, p) => n + p[1]!.count, 0)).toBe(12);
    g.deleteAttribute('_kit');
    expect(splitKits(g)).toEqual([[0, g.getIndex()]]);
  });
});

describe('simplified bodies', () => {
  it('keep their size and bones at a fraction of the triangles, with no broken ones', async () => {
    const { simplify } = await import('../../../apps/slowburn/src/render/lod');
    const g = new SphereGeometry(0.5, 64, 48);
    const n = g.getAttribute('position').count;
    g.setAttribute('skinIndex', new BufferAttribute(new Uint8Array(n * 4).fill(3), 4));
    g.setAttribute('skinWeight', new BufferAttribute(new Float32Array(n * 4).map((_, i) => (i % 4 ? 0 : 1)), 4));
    for (const full of [true, false]) {
      const s = simplify(g, g.getIndex(), 0.08, full);
      s.computeBoundingSphere();
      expect(s.boundingSphere!.radius).toBeGreaterThan(0.45);
      expect(s.boundingSphere!.radius).toBeLessThan(0.53);
      const idx = s.getIndex()!;
      expect(idx.count).toBeLessThan(g.getIndex()!.count * 0.5);
      expect(idx.count).toBeGreaterThan(300);
      for (let i = 0; i < idx.count; i++) expect(idx.getX(i)).toBeLessThan(s.getAttribute('position').count);
      expect(s.getAttribute('skinIndex').getX(0)).toBe(3);
      expect(!!s.getAttribute('uv')).toBe(full);
    }
  });
});

describe('skinning', () => {
  it('stores each bone as v -> R v + t with t = p - R rest', async () => {
    const { BodyView } = await import('../../../apps/slowburn/src/render/characters');
    const rest = new Float32Array([0.1, 1.2, -0.3]);
    const data = new Float32Array(128 * 4);
    const model = { id: 'guard', rest, bones: 1, rigid: false, tint: [1, 1, 1], asset: { file: {} }, views: [], pieces: [], radius: 1 };
    const v = new BodyView(model as never, 0, data, {} as never);
    const q = new Quaternion(0.3, -0.2, 0.5, 0.7).normalize();
    const p = new Vector3(2, 1, -4);
    v.setPose({ p: new Float32Array([p.x, p.y, p.z]), q: new Float32Array([q.x, q.y, q.z, q.w]) });
    const vertex = new Vector3(0.25, 1.5, 0.05);
    const want = vertex.clone().applyMatrix4(new Matrix4().makeTranslation(p).multiply(new Matrix4().makeRotationFromQuaternion(q)).multiply(new Matrix4().makeTranslation(-rest[0]!, -rest[1]!, -rest[2]!)));
    const o = 12 * 4; // first bone after the head of the row
    const got = vertex.clone().applyQuaternion(new Quaternion(data[o + 4], data[o + 5], data[o + 6], data[o + 7])).add(new Vector3(data[o], data[o + 1], data[o + 2]));
    expect(got.distanceTo(want)).toBeLessThan(1e-5);
  });
});

describe('level cells', () => {
  /** A street of bevelled blocks: two rows along z, each its own mesh and one of them moved by its matrix. */
  const street = (): Mesh[] => [-6, 6].map((x) => {
    const parts: number[] = [], normals: number[] = [];
    for (let z = 0; z < 60; z += 3) for (const [size, off] of [[2, 0], [0.012, 1.02]] as const) {
      const g = new BoxGeometry(size, size, size).toNonIndexed().translate(off, 1 + off, z);
      parts.push(...(g.getAttribute('position').array as Float32Array));
      normals.push(...(g.getAttribute('normal').array as Float32Array));
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(new Float32Array(parts), 3));
    g.setAttribute('normal', new BufferAttribute(new Int16Array(normals.map((n) => Math.round(n * 32767))), 3, true));
    const m = new Mesh(g);
    m.position.x = x;
    m.updateMatrixWorld();
    return m;
  });
  const cut = (cubes: number[]): { g: BufferGeometry; cells: ReturnType<typeof sortCells>; tris: number } => {
    const g = fuse(street(), ['position', 'normal']);
    const tris = g.getIndex()!.count / 3;
    return { g, cells: sortCells(g, { cell: [4, 4], cubes, sink: cubes.map(() => 0.02), thread: cubes.map(() => 0.02), bold: [[0.04, 0.003]] }), tris };
  };
  const draw = (m: CellMesh, eye: PerspectiveCamera, multi = true): number => {
    m.onBeforeRender({ extensions: { has: () => multi } } as unknown as WebGLRenderer, null, eye);
    let n = 0;
    for (let i = 0; i < m._multiDrawCount; i++) n += m._multiDrawCounts[i]!;
    return n / 3;
  };
  const look = (z: number, to: number): PerspectiveCamera => {
    const c = new PerspectiveCamera(50, 2, 0.1, 200);
    c.position.set(0, 1.5, z);
    c.lookAt(0, 1.5, to);
    c.updateMatrixWorld();
    return c;
  };

  it('puts meshes together where they stand, with vertices on four-byte steps', () => {
    const g = fuse(street(), ['position', 'normal']);
    g.computeBoundingBox();
    expect(g.boundingBox!.min.x).toBeCloseTo(-7, 4);
    expect(g.boundingBox!.max.x).toBeGreaterThan(6.9);
    const n = g.getAttribute('normal');
    expect((n.itemSize * n.array.BYTES_PER_ELEMENT) % 4).toBe(0);
    expect(Math.hypot(n.getX(0), n.getY(0), n.getZ(0))).toBeCloseTo(1, 3);
  });
  it('keeps every triangle exactly once in the finest level, and only whole ones in the coarser', () => {
    const { g, cells, tris } = cut([0.03]);
    const sum = [0, 1, 2].map((l) => cells.reduce((n, c) => n + c.lods[l]![1] / 3, 0));
    expect(sum[0]).toBe(tris);
    // The big blocks are always there. Small studs fold away unless they straddle two cubes; the last level drops them all.
    expect(sum[1]).toBeGreaterThanOrEqual(tris / 2);
    expect(sum[1]).toBeLessThan(tris * 0.75);
    expect(sum[2]).toBe(tris / 2);
    const index = g.getIndex()!;
    const seen = new Uint8Array(index.count);
    for (const c of cells) for (const [from, n] of c.lods) for (let i = from; i < from + n; i++) seen[i]! += 1;
    expect(seen.every((x) => x === 1)).toBe(true);
    const p = g.getAttribute('position');
    for (let i = 0; i < index.count; i++) expect(index.getX(i)).toBeLessThan(p.count);
  });
  it('never brings a face forward, however coarse: a panel in a raised frame stays behind its sign', () => {
    // Panel at z = 0, frame 2 cm proud of it, a pipe across: everything the old version got wrong.
    const parts = [
      new BoxGeometry(1, 0.6, 0.1).translate(0, 0, -0.05), new BoxGeometry(1.04, 0.03, 0.14).translate(0, 0.315, -0.05), new BoxGeometry(0.03, 0.6, 0.14).translate(0.515, 0, -0.05),
      new SphereGeometry(0.05, 16, 12).translate(-0.3, 0.1, 0.02), new BoxGeometry(0.03, 0.03, 0.8).translate(0.1, 1, 0),
    ].map((g) => new Mesh(g));
    const g = fuse(parts, ['position', 'normal']);
    const pos = g.getAttribute('position').array as Float32Array;
    const src = g.getIndex()!.array;
    for (const [cube, sink, thread] of [[0.05, 0.004, 0.003], [0.08, 0.012, 0.006], [0.16, 0.03, 0.012]] as const) {
      const low = collapse(g, cube, sink, thread);
      const at = (i: number): Vector3 => (i < pos.length / 3 ? new Vector3().fromArray(pos, i * 3) : new Vector3().fromArray(low.to, (i - pos.length / 3) * 3));
      let left = 0;
      for (let i = 0; i < src.length; i += 3) {
        if (low.index[i]! < 0) continue;
        left++;
        const [a, b, c] = [0, 1, 2].map((k) => new Vector3().fromArray(pos, src[i + k]! * 3)) as [Vector3, Vector3, Vector3];
        const n = b.clone().sub(a).cross(c.clone().sub(a)).normalize();
        for (const [k, old] of [a, b, c].entries()) {
          const out = at(low.index[i + k]!).sub(old).dot(n);
          expect(out).toBeLessThan(0.0016);
          expect(out).toBeGreaterThan(-sink - 1e-4);
        }
      }
      expect(left).toBeGreaterThan(10);
      // The bar is 3 cm thick, more than any step may drop: its four long sides are still there.
      expect([...low.index.slice(-36)].filter((i) => i >= 0).length / 3).toBeGreaterThanOrEqual(8);
    }
  });
  it('draws what is in view, coarser far away, and everything when asked', () => {
    const { g, cells, tris } = cut([0.03]);
    let sight: Sight = { first: 0, steps: [], end: Infinity };
    const m = new CellMesh(g, cells, () => sight);
    const all = draw(m, look(-5, 60));
    const back = draw(m, look(-5, -60));
    expect(all).toBeGreaterThan(tris * 0.7);
    expect(back).toBe(0);
    sight = { first: 0, steps: [15], end: Infinity };
    expect(draw(m, look(-5, 60))).toBeLessThan(all * 0.8);
    sight = { first: 0, steps: [], end: 20 };
    expect(draw(m, look(-5, 60))).toBeLessThan(all * 0.6);
    m.userData.all = true;
    expect(draw(m, look(-5, -60))).toBe(tris);
  });
  it('needs far fewer ranges where every range is a call of its own', () => {
    const { g, cells } = cut([0.03]);
    const m = new CellMesh(g, cells, () => ({ first: 0, steps: [], end: Infinity }));
    draw(m, look(-5, 60));
    const many = m._multiDrawCount;
    draw(m, look(-5, 60), false);
    expect(m._multiDrawCount).toBeLessThan(many / 3);
  });
});

describe('loose things', () => {
  it('share one mesh in which every vertex knows its row', () => {
    const a = new BoxGeometry(1, 1, 1), b = new SphereGeometry(1, 6, 4);
    const g = herd([{ geo: a, row: 7 }, { geo: b, row: 9 }]);
    const n = a.getAttribute('position').count;
    expect(g.getAttribute('aRow').getX(n - 1)).toBe(7);
    expect(g.getAttribute('aRow').getX(n)).toBe(9);
    expect(g.getIndex()!.count).toBe(a.getIndex()!.count + b.getIndex()!.count);
  });
  it('follow their bodies: broken ones vanish, and a reused place may hold another type', () => {
    const rows = new Rows();
    const scene = new Scene();
    const lights = new LightPool(4);
    const mats = { solid: {}, glow: {}, painted: null };
    for (const k of ['main', 'mirror', 'depth', 'ground'] as const) (mats.solid as Record<string, unknown>)[k] = { name: k };
    const v = new PropViews(scene, new Registry(), () => mats as never, () => null, lights, rows);
    const def = (shape: PropDef['shape']): PropDef => ({ mesh: 'none', shape, half: [0.2, 0.2, 0.2], mass: 1, surface: 'wood', friction: 1, restitution: 0, hp: 1, breaks: 'none' }) as PropDef;
    const defs = { crate: def('box'), drum: def('cylinder') };
    const body = (type: string, x: number): PropBody => ({ type, alive: true, pos: new Vector3(x, 0, 0), quat: new Quaternion() }) as unknown as PropBody;
    const list = [body('crate', 1), body('crate', 2)];
    const data = rows.texture.image.data as Float32Array;
    const shown = (): number[] => {
      const out: number[] = [];
      for (let i = 0; i < data.length; i += 8) if (data[i + 3]! > 0) out.push(data[i]!);
      return out.sort((p, q) => p - q);
    };
    v.set(list, defs);
    v.update(new Vector3(), 1 / 60);
    expect(shown()).toEqual([1, 2]);
    (list[0] as { alive: boolean }).alive = false;
    v.update(new Vector3(), 1 / 60);
    expect(shown()).toEqual([2]);
    list[0] = body('drum', 5);
    v.update(new Vector3(), 1 / 60);
    v.update(new Vector3(), 1 / 60);
    expect(shown()).toEqual([2, 5]);
    v.clear();
    expect(shown()).toEqual([]);
    expect(scene.children.length).toBe(0);
  });
});
