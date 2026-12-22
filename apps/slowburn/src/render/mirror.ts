/** Planar reflection of the floor that matters most, rendered small and blurred into ever wider levels. */
import { PerspectiveCamera, Plane, Vector3, Vector4, type Scene } from 'three';
import type { LevelData } from '../core/contracts';
import { CFG, LAYER } from './config';
import type { Gfx, GpuTexture, Pass, Target } from './gfx';
import * as P from './glsl/passes';
import type { Registry } from './materials';
import type { Shared } from './shared';

const _f = new Vector3();
const _u = new Vector3();
const _d = new Vector3();
const _p = new Vector4();
const _q = new Vector4();
const _plane = new Plane();

export class Mirror {
  private out: GpuTexture | null = null;
  private top: Target | null = null;
  /** Multisampled twin of the top level: thin neon tubes would crawl in the puddles without it. */
  private ms: Target | null = null;
  private levels: { size: [number, number]; temp: GpuTexture; tempT: Target; outT: Target }[] = [];
  private blur: Pass | null = null;
  private readonly camera = new PerspectiveCamera();
  private readonly votes: number[] = [];
  private chosen = -1;
  active = false;

  constructor(private readonly gfx: Gfx, private readonly s: Shared, private readonly scale: number, private readonly samples: number) {
    this.camera.layers.set(LAYER.mirror);
    this.camera.matrixAutoUpdate = true;
  }

  resize(w: number, h: number): void {
    if (this.scale <= 0) return;
    const g = this.gfx;
    const rw = Math.max(64, Math.round(w * this.scale));
    const rh = Math.max(32, Math.round(h * this.scale));
    if (this.out && this.out.w === rw && this.out.h === rh) return;
    this.free();
    const n = CFG.mirror.levels;
    this.out = g.tex2D(rw, rh, 'rgba16f', { levels: n, filter: 'mip' });
    this.top = g.target(rw, rh, this.samples > 0 ? { color: this.out } : { color: this.out, depthBuffer: 'depth24' });
    if (this.samples > 0) this.ms = g.target(rw, rh, { samples: this.samples, msColor: 'rgba16f', depthBuffer: 'depth24' });
    for (let i = 1; i < n; i++) {
      const lw = Math.max(1, rw >> i);
      const lh = Math.max(1, rh >> i);
      const temp = g.tex2D(lw, lh, 'rgba16f');
      this.levels.push({ size: [lw, lh], temp, tempT: g.target(lw, lh, { color: temp }), outT: g.target(lw, lh, { color: this.out, level: i }) });
    }
    this.blur ??= g.pass('mirror-blur', P.BLUR, { tSrc: { value: null }, uStep: { value: { x: 0, y: 0 } }, uLod: { value: 0 } });
    this.s.tRefl.value = this.out.handle;
    this.s.uReflSize.value.set(rw, rh, 1 / rw, 1 / rh);
  }
  private free(): void {
    const g = this.gfx;
    g.freeTarget(this.top);
    g.freeTarget(this.ms);
    g.free(this.out);
    for (const l of this.levels) {
      g.freeTarget(l.tempT);
      g.freeTarget(l.outT);
      g.free(l.temp);
    }
    this.levels = [];
    this.out = null;
    this.top = this.ms = null;
  }

  /** The floor that fills most of the view, with some reluctance to switch. */
  private choose(eye: PerspectiveCamera, level: LevelData): number {
    const f = level.floors;
    if (!f.length) return -1;
    const v = this.votes;
    v.length = f.length;
    v.fill(0);
    const ty = Math.tan((eye.fov * Math.PI) / 360) / eye.zoom;
    const tx = ty * eye.aspect;
    const o = eye.position;
    for (let y = 0; y < 5; y++) for (let x = 0; x < 5; x++) {
      _d.set((x / 2 - 1) * 0.9 * tx, (y / 3.2 - 1) * ty, -1).applyQuaternion(eye.quaternion);
      if (_d.y > -1e-3) continue;
      let best = -1;
      let near = Infinity;
      for (let i = 0; i < f.length; i++) {
        const p = f[i]!;
        const t = (p.y - o.y) / _d.y;
        if (t <= 0 || t >= near || t > 60) continue;
        const px = o.x + _d.x * t, pz = o.z + _d.z * t;
        if (px < p.min[0] || pz < p.min[1] || px > p.max[0] || pz > p.max[1]) continue;
        near = t;
        best = i;
      }
      if (best >= 0) v[best]! += 1;
    }
    let win = -1;
    let top = 0;
    for (let i = 0; i < v.length; i++) {
      const n = v[i]! * (i === this.chosen ? 1.35 : 1);
      if (n > top) {
        top = n;
        win = i;
      }
    }
    return win;
  }

  render(scene: Scene, reg: Registry, eye: PerspectiveCamera, level: LevelData | null): void {
    const s = this.s;
    this.active = false;
    s.uRefl.value.y = 0;
    if (!level || !this.top || !this.out || !this.blur) return;
    this.chosen = this.choose(eye, level);
    if (this.chosen < 0) return;
    const y = level.floors[this.chosen]!.y;
    if (eye.position.y < y + 0.02) return;
    this.active = true;

    // A second eye under the floor, looking up the way the first looks down. Its picture is the mirror image left to right.
    const c = this.camera;
    c.fov = eye.fov;
    c.aspect = eye.aspect;
    c.zoom = eye.zoom;
    c.near = eye.near;
    c.far = eye.far;
    _f.set(0, 0, -1).applyQuaternion(eye.quaternion);
    _u.set(0, 1, 0).applyQuaternion(eye.quaternion);
    c.position.set(eye.position.x, 2 * y - eye.position.y, eye.position.z);
    c.up.set(_u.x, -_u.y, _u.z);
    _d.set(c.position.x + _f.x, c.position.y - _f.y, c.position.z + _f.z);
    c.lookAt(_d);
    c.updateMatrixWorld();
    c.updateProjectionMatrix();
    // Near plane = the floor (Lengyel): nothing below it gets in.
    _plane.set(_u.set(0, 1, 0), -(y + CFG.mirror.clip)).applyMatrix4(c.matrixWorldInverse);
    _p.set(_plane.normal.x, _plane.normal.y, _plane.normal.z, _plane.constant);
    const m = c.projectionMatrix.elements;
    _q.set((Math.sign(_p.x) + m[8]!) / m[0]!, (Math.sign(_p.y) + m[9]!) / m[5]!, -1, (1 + m[10]!) / m[14]!);
    _p.multiplyScalar(2 / _p.dot(_q));
    m[2] = _p.x;
    m[6] = _p.y;
    m[10] = _p.z + 1;
    m[14] = _p.w;
    c.projectionMatrixInverse.copy(c.projectionMatrix).invert();

    const ty = Math.tan((eye.fov * Math.PI) / 360) / eye.zoom;
    s.uReflView.value.set(ty * eye.aspect, ty);
    s.uRefl.value.x = y;
    const g = this.gfx;
    reg.use('mirror');
    const fog = s.uFog.value;
    g.begin(this.ms ?? this.top, [fog.x, fog.y, fog.z, 60], true);
    g.three.render(scene, c);
    if (this.ms) g.blit(this.ms, this.top, true, false, true);

    const u = this.blur.uniforms;
    const step = u.uStep!.value as { x: number; y: number };
    let pw = this.out.w;
    for (let i = 0; i < this.levels.length; i++) {
      const l = this.levels[i]!;
      u.tSrc!.value = this.out.handle;
      u.uLod!.value = i;
      step.x = 1 / pw;
      step.y = 0;
      g.run(this.blur, l.tempT);
      u.tSrc!.value = l.temp.handle;
      u.uLod!.value = 0;
      step.x = 0;
      step.y = 1 / l.size[1];
      g.run(this.blur, l.outT);
      pw = l.size[0];
    }
    s.uRefl.value.y = CFG.mirror.strength;
  }

  forget(): void {
    this.out = null;
    this.top = this.ms = null;
    this.levels = [];
  }
}
