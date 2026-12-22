/** Shared GLSL. All passes are GLSL ES 3.00 fragment shaders on one full-screen triangle. */

/** vUv 0..1; vRay = world-space view ray with unit depth along the camera axis (position = uCam + vRay * depth). */
export const VERT = /* glsl */ `
in vec2 position;
uniform vec4 uProj; // 1/P0, 1/P5, P8, P9 of the projection matrix
uniform mat3 uCamRot;
out vec2 vUv;
out vec3 vRay;
void main() {
  vUv = position * 0.5 + 0.5;
  vRay = uCamRot * vec3((position + uProj.zw) * uProj.xy, -1.0);
  gl_Position = vec4(position, 0.0, 1.0);
}`;

export const HEAD = /* glsl */ `
precision highp float;
precision highp int;
precision highp sampler2D;
precision highp sampler3D;
precision highp sampler2DShadow;
in vec2 vUv;
in vec3 vRay;
layout(location = 0) out vec4 outColor;
float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float peak(vec3 c) { return max(c.r, max(c.g, c.b)); }
// One broken pixel would spread through the whole bloom pyramid: NaN and negatives become black, infinities a bright 200.
vec3 sane(vec3 c) { return mix(vec3(0.0), min(c, vec3(200.0)), greaterThan(c, vec3(0.0))); }
// Interleaved gradient noise (Jimenez): any 3x3 block of pixels covers 0..1 evenly.
float ign(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
`;

/** Window depth 0..1 to metres along the camera axis. uLin = P14, P10. */
export const DEPTH = /* glsl */ `
uniform vec2 uLin;
float metres(float d) { return uLin.x / (2.0 * d - 1.0 + uLin.y); }
`;

/** Height fog: density falls off exponentially above a base height. */
export const FOG = /* glsl */ `
uniform vec3 uCam;
uniform vec4 uFog; // density per metre at the base, fall-off per metre, base height, extra scattering
float airAt(float y) { return uFog.x * exp(clamp(-uFog.y * (y - uFog.z), -12.0, 1.0)); }
// Optical depth from the eye along unit direction D for t metres (closed form).
float airDepth(float dy, float t) {
  float k = uFog.y * dy * t;
  float f = abs(k) < 1e-3 ? 1.0 - 0.5 * k : (1.0 - exp(-k)) / k;
  return airAt(uCam.y) * t * f;
}
`;
