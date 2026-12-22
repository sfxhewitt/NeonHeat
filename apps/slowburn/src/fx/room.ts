/**
 * What glass and chrome see: the renderer's captured reflection maps when it has them (they are extra entries in
 * RenderApi.shared, found at run time), else a soft guess from the probe volume.
 */
import type { IUniform } from 'three';
import type { RenderApi } from '../core/contracts';

/** Defines ROOM. Needs LIGHT (glsl.ts) before it. */
export const ROOM = /* glsl */ `
#ifdef ENV_MAP
uniform highp sampler2DArray tEnv;
uniform vec4 uEnvPos[8];
uniform vec4 uEnvMin[8];
uniform vec4 uEnvMax[8];
uniform int uEnvCount;
vec2 octo(vec3 d) {
  d /= abs(d.x) + abs(d.y) + abs(d.z);
  vec2 e = d.xz;
  if (d.y < 0.0) e = (1.0 - abs(e.yx)) * vec2(e.x >= 0.0 ? 1.0 : -1.0, e.y >= 0.0 ? 1.0 : -1.0);
  return e;
}
/* the map whose box holds p most deeply; the last one is the whole level */
int roomAt(vec3 p) {
  int best = max(uEnvCount - 1, 0);
  for (int i = 0; i < 8; i++) {
    if (i >= uEnvCount) break;
    vec3 q = min(p - uEnvMin[i].xyz, uEnvMax[i].xyz - p);
    if (min(q.x, min(q.y, q.z)) > 0.0) { best = i; break; }
  }
  return best;
}
vec3 room(int i, vec3 p, vec3 r, float level) {
  r += vec3(1e-5);
  vec3 lo = uEnvMin[i].xyz, hi = uEnvMax[i].xyz, q = clamp(p, lo + 0.05, hi - 0.05);
  vec3 m = max((hi - q) / r, (lo - q) / r);
  vec3 d = normalize(q + r * min(m.x, min(m.y, m.z)) - uEnvPos[i].xyz);
  float size = float(textureSize(tEnv, 0).x);
  vec2 u = octo(d) * (0.5 - exp2(level) / size) + 0.5;
  vec3 c = textureLod(tEnv, vec3(u, float(i * 2)), level).rgb;
#ifdef ENV_GROUPS
  vec3 g = textureLod(tEnv, vec3(u, float(i * 2 + 1)), level).rgb;
  c += g.r * uGroupColors[0] + g.g * uGroupColors[1] + g.b * uGroupColors[2];
#endif
  return c;
}
#else
int roomAt(vec3 p) { return 0; }
vec3 room(int i, vec3 p, vec3 r, float level) { return shine(lightAt(p + r * 1.2), r) * 0.55 + shine(lightAt(p + r * 3.5), r) * 0.35; }
#endif
`;

export interface RoomSource {
  uniforms: Record<string, IUniform>;
  defines: Record<string, number>;
}

/** Everything the renderer offers beyond the contract, by name; empty when it does not. */
export function roomSource(render: RenderApi): RoomSource {
  const s = render.shared as unknown as Record<string, IUniform | undefined>;
  const names = ['tEnv', 'uEnvPos', 'uEnvMin', 'uEnvMax', 'uEnvCount'];
  if (!names.every((n) => s[n])) return { uniforms: {}, defines: {} };
  const uniforms: Record<string, IUniform> = {};
  for (const n of names) uniforms[n] = s[n]!;
  return { uniforms, defines: { ENV_MAP: 1, ...(render.quality.tier === 'low' ? {} : { ENV_GROUPS: 1 }) } };
}
