/** The grounding map: moving things seen from straight above, as coverage and height, with ever blurrier levels. */
import { OrthographicCamera, Vector3, type PerspectiveCamera, type Scene } from 'three';
import { CFG, LAYER } from './config';
import type { Gfx, GpuTexture, Pass, Target } from './gfx';
import * as P from './glsl/passes';
import type { Registry } from './materials';
import type { Shared } from './shared';

const _f = new Vector3();

export class GroundMap {
  private raw: GpuTexture | null = null;
  private map: GpuTexture | null = null;
  private rawT: Target | null = null;
  private mapT: Target | null = null;
  private resolve: Pass | null = null;
  private readonly camera: OrthographicCamera;

  constructor(private readonly gfx: Gfx, private readonly s: Shared, private readonly size: number) {
    const h = CFG.ground.size / 2;
    this.camera = new OrthographicCamera(-h, h, h, -h, 0.1, 60);
    // It looks up from under the floor: that way u grows with x and v with z, and with MAX blending either side will do.
    this.camera.up.set(0, 0, 1);
    this.camera.layers.set(LAYER.ground);
  }

  init(): void {
    const g = this.gfx;
    const n = this.size;
    this.raw = g.tex2D(n, n, 'rgba16f', { filter: 'nearest' });
    this.map = g.tex2D(n, n, 'rgba16f', { levels: Math.log2(n) - 1, filter: 'mip' });
    this.rawT = g.target(n, n, { color: this.raw });
    this.mapT = g.target(n, n, { color: this.map });
    this.resolve = g.pass('ground-resolve', P.GROUND_RESOLVE, { tSrc: { value: this.raw.handle } });
    this.s.tGround.value = this.map.handle;
    g.begin(this.mapT, [0, 0, 0, 0], false);
    g.mips(this.map);
  }

  render(scene: Scene, reg: Registry, eye: PerspectiveCamera, refY: number): void {
    if (!this.rawT || !this.mapT || !this.map || !this.resolve) return;
    const size = CFG.ground.size;
    const g = this.gfx;
    _f.set(0, 0, -1).applyQuaternion(eye.quaternion);
    const flat = Math.max(Math.hypot(_f.x, _f.z), 1e-3);
    // Snap to the texel grid of the coarse levels: the map slides with the camera without its blurs shimmering.
    const snap = (size / this.size) * 32;
    const cx = Math.round((eye.position.x + (_f.x / flat) * CFG.ground.ahead) / snap) * snap;
    const cz = Math.round((eye.position.z + (_f.z / flat) * CFG.ground.ahead) / snap) * snap;
    this.camera.position.set(cx, refY - 30, cz);
    this.camera.lookAt(cx, refY, cz);
    this.camera.updateMatrixWorld();
    this.s.uGround.value.set(cx - size / 2, cz - size / 2, 1 / size, this.size / size);
    this.s.uGroundY.value.set(refY, CFG.ground.strength);
    reg.use('ground');
    g.begin(this.rawT, [0, 0, 0, 0], false);
    g.three.render(scene, this.camera);
    g.run(this.resolve, this.mapT);
    g.mips(this.map);
  }

  forget(): void {
    this.raw = this.map = null;
    this.rawT = this.mapT = null;
  }
}
