/**
 * What Slowburn does to the scene itself, before any lens or film: cold air behind everyone, light on the Runner, foes
 * inked in. Shared by the picture pass and the depth-of-field prefilter, so soft things are softened with it applied.
 */
export const SLOW = /* glsl */ `
uniform vec4 uSlow;     // strength, pinch, zoom, kick
uniform vec4 uFront;    // radius, strength, width, edge softness
uniform vec3 uOrigin;   // the Runner, eye-relative
uniform vec4 uHeld;     // depth dim, range start, range end, how clear of haze foes stay
uniform vec3 uAir;      // cold air between the Runner and the far world
uniform float uHero;    // extra light on the Runner
uniform vec2 uInk;      // foes: how much darker their dark parts, how much brighter their lights
uniform float uEyeY;

float frontX(vec3 p) { return (length(p - uOrigin) - uFront.x) / (uFront.z * (0.3 + 0.075 * uFront.x)); }
// Strength at an eye-relative point: slow inside the travelling front, normal outside.
float slowAt(vec3 p) {
  return uFront.y > 0.0 ? uSlow.x * smoothstep(uFront.w, -uFront.w, frontX(p)) : uSlow.x;
}
vec3 slowScene(vec3 c, float alpha, vec3 p, float z, float slow) {
  // The far world sinks, loses contrast and drowns in cold air; whoever stands in front of it becomes a clean shape.
  float deep = smoothstep(uHeld.y, uHeld.z, z) * slow;
  // The renderer leaves alpha 0 where a foe is and 1 everywhere else. The haze stays behind them, their dark parts are
  // inked in (far ones most, close ones keep their modelling), and their own lights burn brighter.
  float foe = 1.0 - clamp(alpha, 0.0, 1.0), own = smoothstep(0.12, 0.6, max(c.r, max(c.g, c.b)));
  deep *= 1.0 - uHeld.w * foe;
  c *= 1.0 + foe * slow * mix(-uInk.x * smoothstep(3.0, 12.0, z), uInk.y, own);
  float hug = exp(-max(uEyeY + p.y * min(1.0, 45.0 / z) - 3.2, 0.0) * 0.14); // the air lies in the street, not in the sky
  c = c * (1.0 - uHeld.x * deep * (0.35 + 0.65 * hug)) + uAir * deep * hug;
  // A follow-spot on the Runner: whatever stands within arm's reach of their upright axis, but not the floor.
  // It fills in a dark coat and leaves a bright one alone.
  vec3 h = p - uOrigin;
  float need = 1.0 - smoothstep(0.12, 0.45, dot(c, vec3(0.2126, 0.7152, 0.0722)));
  return c * (1.0 + uHero * need * slow * (1.0 - smoothstep(0.45, 0.85, length(h.xz))) * smoothstep(-1.16, -1.0, h.y));
}`;
