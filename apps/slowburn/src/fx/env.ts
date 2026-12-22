/**
 * What every effect shares: one set of uniforms, the fx clock, our own copy of recent flashes (so smoke and debris light
 * up with the guns), the brightest neon tubes near the camera for reflections, the key light, and the ground below.
 */
import { DataTexture, FloatType, NearestFilter, Quaternion, RedFormat, Vector2, Vector3, Vector4, type IUniform, type Texture } from 'three';
import type { LevelData, RenderApi, TimeState, Vec3Tuple } from '../core/contracts';
import { FLASHES, TUBES } from './glsl';
import { Ground } from './ground';

interface Flash {
  pos: Vector3;
  r: number;
  g: number;
  b: number;
  range: number;
  born: number;
  life: number;
}
interface Lamp {
  at: Vector3;
  half: Vector3;
  thick: number;
  range: number;
  color: Vector3;
  group: number;
  /** Peak channel of its group's colour, to turn uGroupColors back into a brightness. */
  norm: number;
  neon: number;
  on: boolean;
  score: number;
}

const _d = new Vector3();
const _s = new Vector2();
const _q = new Quaternion();
/** Size of a pooled light squared: how the renderer softens its falloff close up. */
const SOURCE = 0.12;

export class Env {
  /** Fx clock: world seconds since the last rebase (kept small so floats stay sharp). */
  now = 0;
  dt = 0;
  burn = 0;
  scale = 1;
  readonly u: Record<string, IUniform>;
  readonly eye = new Vector3();
  readonly ahead = new Vector3(0, 0, 1);
  level: LevelData | null = null;
  ground: Ground;
  /** rgb of the haze, for dimming far particles. */
  private readonly flashes: Flash[] = [];
  private lamps: Lamp[] = [];
  private readonly near: (Lamp | null)[] = Array.from({ length: TUBES }, () => null);
  private roof: DataTexture | null = null;

  constructor(readonly render: RenderApi, grain: Texture) {
    const s = render.shared;
    const v4 = (n: number): Vector4[] => Array.from({ length: n }, () => new Vector4());
    for (let i = 0; i < FLASHES; i++) this.flashes.push({ pos: new Vector3(), r: 0, g: 0, b: 0, range: 1, born: -99, life: 1 });
    this.ground = new Ground({ bounds: { min: [-1, 0, -1], max: [1, 1, 1] }, colliders: [], hulls: [] });
    this.u = {
      tDepth: s.tDepth, uDepthParams: s.uDepthParams, uBurn: s.uBurn, uTimeScale: s.uTimeScale,
      tProbeR: s.tProbeR, tProbeG: s.tProbeG, tProbeB: s.tProbeB, tProbeGroups: s.tProbeGroups,
      uProbeMin: s.uProbeMin, uProbeSize: s.uProbeSize, uGroupColors: s.uGroupColors,
      uNow: { value: 0 }, uPx: { value: 0.001 }, uHaze: { value: 0 },
      uFlashPos: { value: v4(FLASHES) }, uFlashCol: { value: v4(FLASHES) },
      uTubePos: { value: v4(TUBES) }, uTubeHalf: { value: v4(TUBES) }, uTubeCol: { value: Array.from({ length: TUBES }, () => new Vector3()) },
      uKeyAt: { value: new Vector4(0, 0, 0, -1) }, uKeyTo: { value: new Vector4(0, -1, 0, 0) }, uKeyLit: { value: new Vector4(0, 0, 0, 1) }, uKeyFar: { value: 10 },
      tGrain: { value: grain }, tRoof: { value: null }, uRoof: { value: new Vector4(0, 0, 1, 1) },
      uWind: { value: new Vector2() }, uSky: { value: new Vector3() }, uEye: { value: this.eye },
    };
  }

  loadLevel(l: LevelData): void {
    this.level = l;
    this.now = 0;
    for (const f of this.flashes) f.born = -99;
    const u = this.u;
    u.uHaze!.value = l.fog.density;
    (u.uSky!.value as Vector3).set(...l.fog.color).multiplyScalar(1.6);
    (u.uWind!.value as Vector2).set(l.weather.wind[0], l.weather.wind[1]);
    this.ground = new Ground(l);
    this.roof?.dispose();
    this.roof = new DataTexture(this.ground.roof, this.ground.nx, this.ground.nz, RedFormat, FloatType);
    this.roof.minFilter = this.roof.magFilter = NearestFilter;
    this.roof.needsUpdate = true;
    u.tRoof!.value = this.roof;
    const g = this.ground;
    (u.uRoof!.value as Vector4).set(g.minX, g.minZ, 1 / (g.nx * g.cell), 1 / (g.nz * g.cell));

    const k = l.keyLight;
    const at = u.uKeyAt!.value as Vector4;
    if (!k) at.set(0, 0, 0, -1);
    else {
      at.set(k.pos[0], k.pos[1], k.pos[2], k.type === 'spot' ? 1 : 0);
      _d.set(k.target[0] - k.pos[0], k.target[1] - k.pos[1], k.target[2] - k.pos[2]).normalize();
      (u.uKeyTo!.value as Vector4).set(_d.x, _d.y, _d.z, Math.cos(k.angle));
      (u.uKeyLit!.value as Vector4).set(k.color[0] * k.intensity, k.color[1] * k.intensity, k.color[2] * k.intensity, Math.cos(k.angle * 0.72));
      u.uKeyFar!.value = k.range;
    }
    this.lamps = l.lights.map((q) => {
      const grp = q.group >= 0 ? l.groups.find((x) => x.channel === q.group) : undefined;
      const neon = l.neon.find((n) => [0, 1, 2].every((i) => Math.abs(q.pos[i]! - n.pos[i]!) <= n.half[i]! + 0.35));
      const half = new Vector3(...(q.type === 'tube' && q.dir ? q.dir : [0, 0.02, 0]));
      return {
        at: new Vector3(...q.pos), half, thick: q.type === 'tube' ? 0.045 : 0.09, range: Math.max(q.range, 4),
        color: new Vector3(q.color[0] * q.intensity, q.color[1] * q.intensity, q.color[2] * q.intensity),
        group: q.group, norm: grp ? Math.max(...grp.color, 1e-3) : 1, neon: neon ? neon.id : -1, on: true, score: 0,
      };
    });
  }

  clear(): void {
    for (const f of this.flashes) f.born = -99;
    for (const l of this.lamps) l.on = true;
  }

  /** A sign went dark: it stops showing up in glass and chrome. */
  neonOff(id: number): void {
    for (const l of this.lamps) if (l.neon === id) l.on = false;
  }

  /** Metres from p to the nearest wall, floor or counter, at most `far`. */
  clearance(p: Vector3, far = 3): number {
    let best = far;
    for (const c of this.level?.colliders ?? []) {
      _d.set(p.x - c.c[0], p.y - c.c[1], p.z - c.c[2]);
      if (Math.abs(_d.x) > far + c.h[0] + c.h[1] + c.h[2] || Math.abs(_d.z) > far + c.h[0] + c.h[1] + c.h[2]) continue;
      if (c.q) _d.applyQuaternion(_q.set(-c.q[0], -c.q[1], -c.q[2], c.q[3]));
      const x = Math.max(0, Math.abs(_d.x) - c.h[0]), y = Math.max(0, Math.abs(_d.y) - c.h[1]), z = Math.max(0, Math.abs(_d.z) - c.h[2]);
      const d = Math.sqrt(x * x + y * y + z * z);
      if (d < best) best = d;
    }
    return best;
  }

  /**
   * Lights the world through the renderer and our own particles through uniforms. `cap` is the brightest it may make the
   * surface next to it: a flash an arm's length from a counter must not burn the counter white.
   */
  flash(pos: Vector3, color: Vec3Tuple, intensity: number, range: number, life: number, cap = 3): void {
    const d = this.clearance(pos);
    intensity = Math.min(intensity, cap * (d * d + SOURCE));
    if (intensity > 0.02) this.render.lights.flash(pos, color, intensity, range, life);
    let slot = this.flashes[0]!;
    let worst = Infinity;
    for (const f of this.flashes) {
      const left = this.now - f.born >= f.life ? -1 : (f.r + f.g + f.b) * (1 - (this.now - f.born) / f.life);
      if (left < worst) {
        worst = left;
        slot = f;
      }
    }
    slot.pos.copy(pos);
    slot.r = color[0] * intensity;
    slot.g = color[1] * intensity;
    slot.b = color[2] * intensity;
    slot.range = range;
    slot.born = this.now;
    slot.life = life;
  }

  update(time: TimeState): void {
    const { u, render } = this;
    this.dt = time.worldDt;
    this.now += time.worldDt;
    this.burn = time.burn;
    this.scale = time.scale;
    u.uNow!.value = this.now;
    const cam = render.camera;
    this.eye.setFromMatrixPosition(cam.matrixWorld);
    this.ahead.set(0, 0, -1).transformDirection(cam.matrixWorld);
    const res = render.shared.uResolution.value;
    u.uPx!.value = (2 * Math.tan((cam.fov * Math.PI) / 360)) / Math.max(1, res.y || render.gl.getDrawingBufferSize(_s).y);

    const fp = u.uFlashPos!.value as Vector4[];
    const fc = u.uFlashCol!.value as Vector4[];
    for (let i = 0; i < FLASHES; i++) {
      const f = this.flashes[i]!;
      const n = (this.now - f.born) / f.life;
      const k = n >= 0 && n < 1 ? (1 - n) * (1 - n) : 0;
      fp[i]!.set(f.pos.x, f.pos.y, f.pos.z, 1 / (f.range * f.range));
      fc[i]!.set(f.r * k, f.g * k, f.b * k, SOURCE);
    }
    this.pickLamps();
  }

  /** The lamps that matter most for whatever is in front of the camera. */
  private pickLamps(): void {
    const { near, lamps, eye, ahead, u } = this;
    near.fill(null);
    for (const l of lamps) {
      const dx = l.at.x - eye.x - ahead.x * 4, dy = l.at.y - eye.y - ahead.y * 4, dz = l.at.z - eye.z - ahead.z * 4;
      const reach = Math.max(0, Math.sqrt(dx * dx + dy * dy + dz * dz) - l.half.length());
      l.score = l.on ? ((l.color.x + l.color.y + l.color.z) * (l.half.length() + 0.3)) / (2 + reach * reach) : 0;
      if (l.score <= 0) continue;
      for (let i = 0, c: Lamp | null = l; i < TUBES && c; i++) {
        const q: Lamp | null = near[i]!;
        if (!q || q.score < c.score) {
          near[i] = c;
          c = q;
        }
      }
    }
    const groups = this.render.shared.uGroupColors.value;
    const p = u.uTubePos!.value as Vector4[];
    const h = u.uTubeHalf!.value as Vector4[];
    const col = u.uTubeCol!.value as Vector3[];
    for (let i = 0; i < TUBES; i++) {
      const l = near[i];
      if (!l) {
        p[i]!.set(0, -999, 0, 0.01);
        h[i]!.set(0, 0.01, 0, 1);
        col[i]!.set(0, 0, 0);
        continue;
      }
      p[i]!.set(l.at.x, l.at.y, l.at.z, l.thick);
      h[i]!.set(l.half.x, l.half.y, l.half.z, 1 / (l.range * 2.5));
      const g = l.group >= 0 ? groups[l.group] : undefined;
      const k = g ? Math.min(1.5, Math.max(g.x, g.y, g.z) / l.norm) : 1;
      col[i]!.copy(l.color).multiplyScalar(k);
    }
  }
}
