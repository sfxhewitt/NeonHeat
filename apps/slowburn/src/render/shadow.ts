/** The key light's shadow map: the level drawn once and kept, everything that moves drawn on top each frame. */
import { Matrix4, OrthographicCamera, PerspectiveCamera, Vector3, type Scene } from 'three';
import type { KeyLight, LevelData } from '../core/contracts';
import { CFG, LAYER } from './config';
import type { Gfx, GpuTexture, Target } from './gfx';
import type { Registry } from './materials';
import type { Shared } from './shared';

const BIAS = new Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);
const _v = new Vector3();
const _up = new Vector3();

export class KeyShadow {
  private kept: GpuTexture | null = null;
  private live: GpuTexture | null = null;
  private keptT: Target | null = null;
  private liveT: Target | null = null;
  private camera: PerspectiveCamera | OrthographicCamera = new PerspectiveCamera();
  private stale = true;
  light: KeyLight | null = null;

  constructor(private readonly gfx: Gfx, private readonly s: Shared, private readonly size: number) {}

  init(): void {
    const g = this.gfx;
    this.kept = g.tex2D(this.size, this.size, 'depth16', { filter: 'nearest' });
    this.live = g.tex2D(this.size, this.size, 'depth16', { filter: 'nearest' });
    this.keptT = g.target(this.size, this.size, { depth: this.kept });
    this.liveT = g.target(this.size, this.size, { depth: this.live });
    this.s.tShadow.value = this.live.handle;
    g.begin(this.liveT, null, true);
    this.stale = true;
  }

  get map(): GpuTexture | null {
    return this.live;
  }
  /** World to shadow uv and depth, column major. */
  get matrix(): Float32Array {
    this.packed.set(this.s.uKeyMatrix.value.elements);
    return this.packed;
  }
  private readonly packed = new Float32Array(16);

  setLight(k: KeyLight | null, level: LevelData | null): void {
    this.light = k;
    this.stale = true;
    const s = this.s;
    if (!k) {
      s.uKeyPos.value.w = -1;
      s.uKeyColor.value.set(0, 0, 0, 1);
      return;
    }
    const dir = _v.set(k.target[0] - k.pos[0], k.target[1] - k.pos[1], k.target[2] - k.pos[2]).normalize();
    _up.set(0, 1, 0);
    if (Math.abs(dir.y) > 0.96) _up.set(0, 0, 1);
    s.uKeyColor.value.set(k.color[0] * k.intensity, k.color[1] * k.intensity, k.color[2] * k.intensity, Math.cos(k.angle * 0.7));
    s.uKeyDir.value.set(dir.x, dir.y, dir.z, Math.cos(k.angle));
    if (k.type === 'spot') {
      const half = Math.min(k.angle * CFG.shadow.margin, 1.45);
      // The nearest thing worth a shadow is a good way below the lamp; the later the near plane, the finer 16 bits get.
      const c = new PerspectiveCamera((half * 360) / Math.PI, 1, Math.max(0.3, k.range * 0.05), k.range);
      c.up.copy(_up);
      c.position.set(k.pos[0], k.pos[1], k.pos[2]);
      c.lookAt(k.target[0], k.target[1], k.target[2]);
      this.camera = c;
      s.uKeyPos.value.set(k.pos[0], k.pos[1], k.pos[2], 1);
      s.uKeyParams.value.set(c.near, c.far, CFG.shadow.softness / (2 * Math.tan(half)), 1 / this.size);
    } else {
      // Fit the whole level: a sun or a flash of lightning reaches everywhere.
      const b = level?.bounds ?? { min: [-20, -1, -20], max: [20, 10, 20] };
      const c = new OrthographicCamera(-1, 1, 1, -1, 0, 1);
      c.up.copy(_up);
      const mid = [(b.min[0] + b.max[0]) / 2, (b.min[1] + b.max[1]) / 2, (b.min[2] + b.max[2]) / 2] as const;
      const far = Math.hypot(b.max[0] - b.min[0], b.max[1] - b.min[1], b.max[2] - b.min[2]);
      c.position.set(mid[0] - dir.x * far * 0.6, mid[1] - dir.y * far * 0.6, mid[2] - dir.z * far * 0.6);
      c.lookAt(mid[0], mid[1], mid[2]);
      c.updateMatrixWorld();
      let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity, z0 = Infinity, z1 = -Infinity;
      for (let i = 0; i < 8; i++) {
        _v.set(i & 1 ? b.max[0] : b.min[0], i & 2 ? b.max[1] : b.min[1], i & 4 ? b.max[2] : b.min[2]).applyMatrix4(c.matrixWorldInverse);
        x0 = Math.min(x0, _v.x); x1 = Math.max(x1, _v.x);
        y0 = Math.min(y0, _v.y); y1 = Math.max(y1, _v.y);
        z0 = Math.min(z0, -_v.z); z1 = Math.max(z1, -_v.z);
      }
      Object.assign(c, { left: x0 - 0.5, right: x1 + 0.5, bottom: y0 - 0.5, top: y1 + 0.5, near: Math.max(0.05, z0 - 2), far: z1 + 1 });
      this.camera = c;
      s.uKeyPos.value.set(k.pos[0], k.pos[1], k.pos[2], 0);
      s.uKeyParams.value.set(c.near, c.far, CFG.shadow.directionalSoftness, 1 / this.size);
    }
    const c = this.camera;
    c.updateProjectionMatrix();
    c.updateMatrixWorld();
    s.uKeyMatrix.value.copy(BIAS).multiply(c.projectionMatrix).multiply(c.matrixWorldInverse);
  }
  /** Something fixed changed: draw the kept part again. */
  invalidate(): void {
    this.stale = true;
  }

  render(scene: Scene, reg: Registry): void {
    if (!this.light || !this.keptT || !this.liveT) return;
    const g = this.gfx;
    // The live map is a target now, so no shader may still hold it: depth materials do not read it.
    if (this.stale) {
      reg.use('depth');
      this.camera.layers.set(LAYER.castStatic);
      g.begin(this.keptT, null, true);
      g.three.render(scene, this.camera);
      this.stale = false;
    }
    g.blit(this.keptT, this.liveT, false, true, false);
    reg.use('depth');
    this.camera.layers.set(LAYER.castDynamic);
    g.three.setRenderTarget(this.liveT.rt);
    g.three.render(scene, this.camera);
  }

  forget(): void {
    this.kept = this.live = null;
    this.keptT = this.liveT = null;
  }
}
