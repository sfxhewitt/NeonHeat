/** Picks the lights whose haze is worth drawing this frame and packs them for the shader. No allocation. */
import { Matrix4, Vector3, Vector4, type Frustum, type PerspectiveCamera } from 'three';
import type { LevelLight } from '../../core/contracts';
import type { PostConfig } from './config';

export const MAX_LIGHTS = 16;
const KIND = { tube: 0, point: 1, spot: 2 } as const;

export class LightPicker {
  /** xyz position, w = reach of its haze. */
  readonly pos = Array.from({ length: MAX_LIGHTS }, () => new Vector4());
  /** xyz half vector (tube) or unit direction (spot), w = cosine of the half angle (spot). */
  readonly dir = Array.from({ length: MAX_LIGHTS }, () => new Vector4());
  /** rgb light, w = kind: 0 tube, 1 point, 2 spot. */
  readonly col = Array.from({ length: MAX_LIGHTS }, () => new Vector4());
  count = 0;
  /** Index into the level's lights of each picked one, and the strength it was given, 0..1. */
  readonly index = new Int32Array(MAX_LIGHTS);
  readonly strength = new Float32Array(MAX_LIGHTS);
  /** Per light of the level: how far it has faded in, and whether the camera could see its haze last time. */
  private fade = new Float32Array(0);
  private seen = new Uint8Array(0);
  private readonly best = new Float32Array(MAX_LIGHTS + 1);
  private readonly who = new Int32Array(MAX_LIGHTS + 1);
  private readonly sphere = { center: new Vector3(), radius: 0 };

  constructor(private readonly c: PostConfig['volumetrics']) {}

  pick(lights: readonly LevelLight[], groups: readonly Vector3[], cam: PerspectiveCamera, frustum: Frustum, max: number, realDt = 1): void {
    const n = Math.min(max, MAX_LIGHTS);
    const { best, who, sphere } = this;
    best.fill(0);
    who.fill(-1);
    if (this.fade.length < lights.length) {
      this.fade = new Float32Array(lights.length);
      this.seen = new Uint8Array(lights.length);
    }
    const { fade, seen } = this;
    const e = cam.matrixWorld.elements;
    for (let i = 0; i < lights.length; i++) {
      const l = lights[i]!;
      if (!l.volumetric || l.intensity <= 0) {
        seen[i] = 0;
        continue;
      }
      const g = l.group >= 0 ? groups[l.group] : undefined;
      const lum = this.power(l) * (g ? Math.max(g.x, g.y, g.z) : Math.max(l.color[0], l.color[1], l.color[2]));
      if (lum < 0.002) continue;
      const reach = this.reach(l);
      const half = l.type === 'tube' && l.dir ? Math.hypot(l.dir[0], l.dir[1], l.dir[2]) : 0;
      sphere.center.set(l.pos[0], l.pos[1], l.pos[2]);
      sphere.radius = reach + half;
      if (!frustum.intersectsSphere(sphere as never)) {
        seen[i] = 0;
        continue;
      }
      // 1 = came into view just now (may start at full strength), 2 = was there already (has to ease in).
      seen[i] = seen[i] ? 2 : 1;
      const dx = l.pos[0] - e[12]!;
      const dy = l.pos[1] - e[13]!;
      const dz = l.pos[2] - e[14]!;
      const near = Math.max(0, Math.sqrt(dx * dx + dy * dy + dz * dz) - half);
      const score = (lum * reach * reach) / (near * near + reach * reach);
      // Insertion into a short sorted list; one extra place tells how close the first loser came.
      if (score <= best[n]!) continue;
      let k = n;
      while (k > 0 && best[k - 1]! < score) {
        best[k] = best[k - 1]!;
        who[k] = who[k - 1]!;
        k--;
      }
      best[k] = score;
      who[k] = i;
    }
    const cut = best[n]!;
    const { index: kept, strength: gain } = this;
    let m = 0;
    for (let k = 0; k < n; k++) {
      const i = who[k]!;
      if (i < 0) break;
      const l = lights[i]!;
      // Fades out before it loses its place, and eases in if its place comes free while we are looking: nothing pops.
      let f = cut > 0 ? Math.min(1, Math.max(0, (best[k]! / cut - 1) / 0.35)) : 1;
      if (seen[i] === 2) f = Math.min(f, fade[i]! + realDt * 3);
      kept[m] = i;
      gain[m] = f;
      if (f <= 0) continue;
      const g = l.group >= 0 ? groups[l.group] : undefined;
      const s = this.power(l) * f * this.c[l.type];
      this.pos[m]!.set(l.pos[0], l.pos[1], l.pos[2], this.reach(l));
      const d = l.dir;
      if (l.type === 'spot' && d) {
        const q = 1 / Math.max(1e-6, Math.hypot(d[0], d[1], d[2]));
        this.dir[m]!.set(d[0] * q, d[1] * q, d[2] * q, Math.cos(l.cone ?? 0.5));
      } else if (d) this.dir[m]!.set(d[0], d[1], d[2], 0);
      else this.dir[m]!.set(0, -1, 0, 0);
      if (g) this.col[m]!.set(g.x * s, g.y * s, g.z * s, KIND[l.type]);
      else this.col[m]!.set(l.color[0] * s, l.color[1] * s, l.color[2] * s, KIND[l.type]);
      m++;
    }
    this.count = m;
    for (let i = 0; i < lights.length; i++) fade[i] = 0;
    for (let k = 0; k < m; k++) fade[kept[k]!] = gain[k]!;
  }

  /** How far the haze of a light goes. Capped: a halo hangs around its lamp, it does not fill the hall. */
  reach(l: LevelLight): number {
    return Math.min(l.range * this.c.haloRange, l.type === 'spot' ? this.c.beamMost : this.c.haloMost);
  }
  /** Strength of its haze: for tubes power per metre, or a 20 m strip would glow like a furnace. */
  power(l: LevelLight): number {
    if (l.type !== 'tube' || !l.dir) return l.intensity;
    return (l.intensity * this.c.tubeMetres) / Math.max(1.5, 2 * Math.hypot(l.dir[0], l.dir[1], l.dir[2]));
  }

  /** New level: forget who was on screen. */
  reset(): void {
    this.fade.fill(0);
    this.seen.fill(0);
  }
}

const vp = new Matrix4();
export function updateFrustum(f: Frustum, cam: PerspectiveCamera): void {
  f.setFromProjectionMatrix(vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
}

/* ---- closed forms, mirrored from glsl/volumetric.ts so they can be checked against brute force in Node */

/** Windowed inverse-square light along a ray: antiderivative of (1-(d2+s2)/R2)^2 / (d2+s2). */
export function pointLobe(s: number, d2: number, R: number): number {
  const d = Math.sqrt(d2);
  const i = 1 / (R * R);
  return Math.atan(s / d) / d - s * i * (2 - i * (d2 + (s * s) / 3));
}
/** The same for an endless line light: antiderivative of (1-q2/R2)^2 / q with q = sqrt(d2+u2). */
export function lineLobe(u: number, d2: number, R: number): number {
  const q = Math.sqrt(d2 + u * u);
  const a = Math.asinh(u / Math.sqrt(d2));
  const i = 1 / (R * R);
  return a - i * (u * q + d2 * a) + i * i * (0.25 * u * q * q * q + 0.375 * d2 * (u * q + d2 * a));
}
