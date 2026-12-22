/** A fraction of a second of honest work at start-up to guess what the phone can take. */
import type { Tier } from '../core/contracts';
import { CFG } from './config';

const VS = `#version 300 es
in vec2 p; out vec2 v; void main(){ v = p * 0.5 + 0.5; gl_Position = vec4(p, 0.0, 1.0); }`;
/** Roughly the mix of a lit pixel in the real thing: texture reads into a half-float target, normal maths, highlights. */
const FS = `#version 300 es
precision highp float; precision highp sampler2D;
in vec2 v; out vec4 o; uniform sampler2D t; uniform float k;
void main(){
  vec3 a = vec3(0.0); vec2 q = v;
  for (int i = 0; i < 14; i++) { vec4 s = texture(t, q); a += s.rgb; q = v + (s.xy - 0.5) * 0.11 + vec2(k, float(i) * 0.013); }
  vec3 n = normalize(a - 6.9); vec3 c = vec3(0.0);
  for (int i = 0; i < 6; i++) { vec3 l = normalize(vec3(sin(float(i) + k), 0.7, cos(float(i) * 1.7))); float d = max(dot(n, l), 0.0); float h = max(dot(n, normalize(l + vec3(0.0, 0.0, 1.0))), 0.0); c += vec3(0.3, 0.5, 0.8) * d + pow(h, 60.0); }
  o = vec4(c * 0.1 + a * 0.02, 1.0);
}`;

/** Average milliseconds per pass, or null when it cannot be measured. */
export function measure(): number | null {
  const cv = document.createElement('canvas');
  cv.width = cv.height = 4;
  const g = cv.getContext('webgl2', { antialias: false, depth: false, powerPreference: 'high-performance' });
  if (!g) return null;
  try {
    if (!g.getExtension('EXT_color_buffer_half_float') && !g.getExtension('EXT_color_buffer_float')) return null;
    const [w, h] = CFG.benchmark.size;
    const sh = (type: number, src: string): WebGLShader => {
      const s = g.createShader(type)!;
      g.shaderSource(s, src);
      g.compileShader(s);
      return s;
    };
    const p = g.createProgram()!;
    g.attachShader(p, sh(g.VERTEX_SHADER, VS));
    g.attachShader(p, sh(g.FRAGMENT_SHADER, FS));
    g.linkProgram(p);
    if (!g.getProgramParameter(p, g.LINK_STATUS)) return null;
    g.useProgram(p);
    const tex = (): WebGLTexture => {
      const t = g.createTexture()!;
      g.bindTexture(g.TEXTURE_2D, t);
      g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR);
      return t;
    };
    const src = tex();
    const noise = new Uint8Array(256 * 256 * 4);
    for (let i = 0; i < noise.length; i++) noise[i] = (Math.imul(i + 1, 2654435761) >>> 23) & 255;
    g.texImage2D(g.TEXTURE_2D, 0, g.RGBA8, 256, 256, 0, g.RGBA, g.UNSIGNED_BYTE, noise);
    const dst = tex();
    g.texImage2D(g.TEXTURE_2D, 0, g.RGBA16F, w, h, 0, g.RGBA, g.HALF_FLOAT, null);
    const f = g.createFramebuffer();
    g.bindFramebuffer(g.FRAMEBUFFER, f);
    g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, dst, 0);
    g.bindTexture(g.TEXTURE_2D, src);
    const b = g.createBuffer();
    g.bindBuffer(g.ARRAY_BUFFER, b);
    g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW);
    const at = g.getAttribLocation(p, 'p');
    g.enableVertexAttribArray(at);
    g.vertexAttribPointer(at, 2, g.FLOAT, false, 0, 0);
    g.viewport(0, 0, w, h);
    const k = g.getUniformLocation(p, 'k');
    const px = new Float32Array(4);
    // Reading a pixel back is the only wait that every browser honours.
    const run = (n: number): number => {
      const t0 = performance.now();
      for (let i = 0; i < n; i++) {
        g.uniform1f(k, i * 0.01);
        g.drawArrays(g.TRIANGLES, 0, 3);
      }
      g.readPixels(0, 0, 1, 1, g.RGBA, g.FLOAT, px);
      return performance.now() - t0;
    };
    const warm = run(CFG.benchmark.warm);
    // A machine this slow does not need a second opinion.
    if (warm / CFG.benchmark.warm > 40) return warm / CFG.benchmark.warm;
    return run(CFG.benchmark.passes) / CFG.benchmark.passes;
  } catch {
    return null;
  } finally {
    g.getExtension('WEBGL_lose_context')?.loseContext();
  }
}

/** Milliseconds per pass to tier; exported for the tests. */
export function tierFor(ms: number | null, memory: number, touch: boolean): Tier {
  if (ms === null) return 'mid';
  const b = CFG.benchmark.budgetMs;
  let t: Tier = ms < b.max ? 'max' : ms < b.high ? 'high' : ms < b.mid ? 'mid' : 'low';
  // Browsers that tell report at most 8 GB; little memory means textures would not fit.
  if (memory <= 3 && (t === 'max' || t === 'high')) t = 'mid';
  if (touch && memory <= 2) t = 'low';
  return t;
}

export async function pickTier(): Promise<Tier> {
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory ?? 8;
  const touch = navigator.maxTouchPoints > 0;
  // Let the page paint its loading screen first.
  await new Promise((r) => setTimeout(r, 30));
  const tier = tierFor(measure(), memory, touch);
  // Phones idle at low clocks and measure slow. The 6.9 inch iPhones (956 points) are what `max` was built for.
  const long = Math.max(screen.width, screen.height);
  if (/iPhone/.test(navigator.userAgent) && devicePixelRatio >= 3) {
    if (long >= 956) return 'max';
    if (long >= 844 && (tier === 'mid' || tier === 'low')) return 'high';
  }
  return tier;
}
