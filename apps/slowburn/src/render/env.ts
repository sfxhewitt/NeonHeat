/** Reflection maps: at load the fixed scene is photographed from each authored point and blurred for every roughness. */
import { DataUtils, PerspectiveCamera, Vector3, type Scene } from 'three';
import type { LevelData, LoadedLevel, Vec3Tuple } from '../core/contracts';
import { CFG, ENV_LEVELS, ENV_MAX, LAYER, type Features } from './config';
import type { Gfx, GpuTexture } from './gfx';
import * as P from './glsl/passes';
import type { Registry } from './materials';
import type { Shared } from './shared';

/** Camera directions whose pictures land the right way round in a cube map. */
const FACES: [Vec3Tuple, Vec3Tuple][] = [
  [[1, 0, 0], [0, -1, 0]], [[-1, 0, 0], [0, -1, 0]], [[0, 1, 0], [0, 0, 1]], [[0, -1, 0], [0, 0, -1]], [[0, 0, 1], [0, -1, 0]], [[0, 0, -1], [0, -1, 0]],
];

/** Mean probe light at a point: steady (luminance) and per group, used to match reflections to how dark a corner is. */
export function probeLevel(l: LoadedLevel, p: Vec3Tuple): { base: number; groups: number } {
  const d = l.data.probes;
  const [nx, ny, nz] = d.dims;
  const half = new Uint16Array(l.probes);
  const n = nx * ny * nz;
  const at = (a: number, i: number): number => Math.min(d.dims[i]! - 1, Math.max(0, Math.round((a - d.min[i]!) / d.step[i]!)));
  const i = at(p[0], 0) + nx * (at(p[1], 1) + ny * at(p[2], 2));
  if (half.length < n * 16) return { base: 0.1, groups: 0.1 };
  const v = (vol: number, k: number): number => DataUtils.fromHalfFloat(half[(vol * n + i) * 4 + k]!);
  return { base: Math.max(0, 0.2126 * v(0, 0) + 0.7152 * v(1, 0) + 0.0722 * v(2, 0)), groups: Math.max(0, v(3, 0), v(3, 1), v(3, 2)) };
}

export class EnvMaps {
  private tex: GpuTexture | null = null;
  constructor(private readonly gfx: Gfx, private readonly s: Shared, private readonly f: Features) {}

  /** Points used by a level; one in the middle when none are authored. Smallest rooms first, the biggest is the fallback. */
  private points(l: LevelData): LevelData['reflectionProbes'] {
    const b = l.bounds;
    const list = l.reflectionProbes.length
      ? [...l.reflectionProbes]
      : [{ pos: [(b.min[0] + b.max[0]) / 2, b.min[1] + 1.8, (b.min[2] + b.max[2]) / 2] as Vec3Tuple, min: b.min, max: b.max }];
    const vol = (p: LevelData['reflectionProbes'][number]): number => (p.max[0] - p.min[0]) * (p.max[1] - p.min[1]) * (p.max[2] - p.min[2]);
    list.sort((x, y) => vol(x) - vol(y));
    // The biggest rooms stay when there are more than this tier wants to pay for.
    return list.slice(-Math.min(ENV_MAX, this.f.envProbes));
  }

  capture(scene: Scene, reg: Registry, l: LoadedLevel, onProgress?: (f: number) => void): void {
    const g = this.gfx;
    const s = this.s;
    const pts = this.points(l.data);
    g.free(this.tex);
    const edge = this.f.envSize;
    this.tex = g.texArray(edge, edge, pts.length * 2, 'rgba16f', { levels: ENV_LEVELS, filter: 'mip' });
    // While capturing nothing may read the array being written: capture shaders do not sample reflections.
    const size = Math.min(CFG.env.size, edge);
    const cube = g.texCube(size, 'rgba16f', Math.log2(size) + 1);
    const faces = FACES.map((_, i) => g.target(size, size, { color: cube, layer: i, depthBuffer: 'depth24' }));
    const cam = new PerspectiveCamera(90, 1, 0.05, 150);
    cam.layers.set(LAYER.capture);
    const filter = g.pass('env-filter', P.ENV_FILTER(this.f.envSamples), { tCube: { value: cube.handle }, uRough: { value: 0 }, uSize: { value: 1 }, uCubeSize: { value: size } });
    const target = new Vector3();
    s.uEnvCount.value = pts.length;
    pts.forEach((p, i) => {
      const lv = probeLevel(l, p.pos);
      s.uEnvPos.value[i]!.set(p.pos[0], p.pos[1], p.pos[2], CFG.env.blend);
      s.uEnvMin.value[i]!.set(p.min[0], p.min[1], p.min[2], lv.base);
      s.uEnvMax.value[i]!.set(p.max[0], p.max[1], p.max[2], lv.groups);
      cam.position.set(p.pos[0], p.pos[1], p.pos[2]);
      for (let part = 0; part < (this.f.envGroups ? 2 : 1); part++) {
        s.uCapture.value = part;
        FACES.forEach(([f, u], k) => {
          cam.up.set(u[0], u[1], u[2]);
          cam.lookAt(target.set(p.pos[0] + f[0], p.pos[1] + f[1], p.pos[2] + f[2]));
          cam.updateMatrixWorld();
          reg.use('capture');
          g.begin(faces[k]!, [0, 0, 0, 1], true);
          g.three.render(scene, cam);
        });
        g.mips(cube);
        for (let m = 0; m < ENV_LEVELS; m++) {
          const n = edge >> m;
          filter.uniforms.uRough!.value = m / (ENV_LEVELS - 1);
          filter.uniforms.uSize!.value = n;
          const t = g.target(n, n, { color: this.tex, layer: i * 2 + part, level: m });
          g.run(filter, t);
          g.freeTarget(t);
        }
      }
      onProgress?.((i + 1) / pts.length);
    });
    s.uCapture.value = 0;
    for (const f of faces) g.freeTarget(f);
    g.free(cube);
    filter.dispose();
    s.tEnv.value = this.tex.handle;
  }

  release(): void {
    this.gfx.free(this.tex);
    this.tex = null;
    this.s.uEnvCount.value = 0;
  }
  forget(): void {
    this.tex = null;
  }
}
