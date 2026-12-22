/**
 * The film stock. Pure maths (runs in Node): white balance, a hue-stable filmic curve, burn-out to white, split tone,
 * lift/gamma/gain and the Slowburn variant, baked into small 3D tables so the frame pays for one texture read.
 *
 * Why not a per-channel curve: it drags amber to yellow, magenta to pink and cyan to pale blue as they get bright.
 * Here one curve is applied to the *size* of the colour and the ratios between channels are kept, so neon stays the
 * neon it is; far above white it then burns out along a line of constant perceived hue (Oklab), like film.
 */
import type { Grade } from './config';

export type Rgb = [number, number, number];
export type Gamut = 'srgb' | 'p3';

/** Table input: log2 of scene light from 2^-10 to 2^6. */
export const LUT_MIN = -10;
export const LUT_RANGE = 16;

const smoothstep = (a: number, b: number, x: number): number => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
/** Smoothstep with flat curvature at both ends: no visible start to a long ramp. */
const smootherstep = (a: number, b: number, x: number): number => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * t * (t * (6 * t - 15) + 10);
};
const mix = (a: number, b: number, t: number): number => a + (b - a) * t;
export const luma = (r: number, g: number, b: number): number => 0.2126 * r + 0.7152 * g + 0.0722 * b;

/* ---- Oklab (Bjorn Ottosson, public domain) */
export function toOklab(r: number, g: number, b: number, out: Rgb): Rgb {
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  out[0] = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s;
  out[1] = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  out[2] = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return out;
}
export function fromOklab(L: number, a: number, b: number, out: Rgb): Rgb {
  let l = L + 0.3963377774 * a + 0.2158037573 * b;
  let m = L - 0.1055613458 * a - 0.0638541728 * b;
  let s = L - 0.0894841775 * a - 1.291485548 * b;
  l *= l * l;
  m *= m * m;
  s *= s * s;
  out[0] = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s;
  out[1] = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s;
  out[2] = -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s;
  return out;
}
const encode = (v: number): number => (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055);
const decode = (v: number): number => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);

/** Filmic curve x^a / (x^(a d) b + c), solved so that 0.18 lands on `mid` and `white` reaches 1. */
export function filmic(g: Pick<Grade, 'contrast' | 'mid' | 'white' | 'shoulder'>): (x: number) => number {
  const a = g.contrast;
  const ad = a * g.shoulder;
  const m = 0.18;
  const h = g.white;
  const b = (g.mid * h ** a - m ** a) / (g.mid * (h ** ad - m ** ad));
  const c = h ** a - b * h ** ad;
  return (x) => (x <= 0 ? 0 : Math.min(1, x ** a / (x ** ad * b + c)));
}

/** Smooth stand-in for max(r,g,b): exact for greys, no crease where two channels cross. */
function size(r: number, g: number, b: number): number {
  const m = Math.max(r, g, b);
  if (m <= 0) return 0;
  const i = 1 / m;
  const x = r * i * r * i;
  const y = g * i * g * i;
  const z = b * i * b * i;
  return m * Math.sqrt(Math.cbrt((x * x * x + y * y * y + z * z * z) / 3)) * 0.5 + m * 0.5;
}

const lab: Rgb = [0, 0, 0];
const tmp: Rgb = [0, 0, 0];

/** Oklab to the screen's own linear primaries, into tmp. True when the screen can show it. */
function shown(L: number, a: number, b: number, p3: boolean): boolean {
  fromOklab(L, a, b, tmp);
  let [x, y, z] = tmp;
  if (p3) {
    const r = 0.8224621 * x + 0.177538 * y;
    const g = 0.0331941 * x + 0.9668058 * y;
    z = 0.0170827 * x + 0.0723974 * y + 0.9105199 * z;
    x = r;
    y = g;
    tmp[0] = x;
    tmp[1] = y;
    tmp[2] = z;
  }
  return x > -1e-4 && y > -1e-4 && z > -1e-4 && x < 1.0001 && y < 1.0001 && z < 1.0001;
}

export interface Film {
  /** Scene-linear in, display-encoded out (0..1). */
  (r: number, g: number, b: number, out: Rgb): Rgb;
}

export function createFilm(g: Grade, slow: boolean, gamut: Gamut = 'srgb'): Film {
  const s = g.slow;
  const p3 = gamut === 'p3';
  const curve = filmic(slow ? { ...g, contrast: g.contrast * s.contrast } : g);
  const ev = 2 ** g.exposure;
  let wr = ev * 2 ** (0.5 * g.temp + 0.25 * g.tint);
  let wg = ev * 2 ** (-0.25 * g.tint);
  let wb = ev * 2 ** (-0.5 * g.temp + 0.25 * g.tint);
  const wl = luma(wr, wg, wb) / ev;
  wr /= wl; wg /= wl; wb /= wl;
  const saturation = g.saturation * (slow ? s.saturation : 1);
  const lift = slow ? s.lift : 1;
  const coolL = luma(s.cool[0], s.cool[1], s.cool[2]);
  const lo = g.shadows.map((v) => v / luma(...g.shadows)) as Rgb;
  const hi = g.highlights.map((v) => v / luma(...g.highlights)) as Rgb;

  return (r0, g0, b0, out) => {
    let r = r0 * wr;
    let gr = g0 * wg;
    let b = b0 * wb;
    if (slow) {
      // Dull and dim things sink and lose their colour to a cold wash; neon and clean whites come up.
      const pk = Math.max(r, gr, b, 1e-6);
      const sat = 1 - Math.min(r, gr, b) / pk;
      const e = Math.log2(pk);
      const neon = smoothstep(0.38, 0.82, sat) * smoothstep(-3.4, -0.4, e);
      const white = (1 - smoothstep(0.25, 0.65, sat)) * smoothstep(-2.4, -0.2, e);
      const k = Math.max(neon, white);
      const y = luma(r, gr, b) / coolL;
      const keep = mix(s.keep, 1, Math.max(neon, white * 0.7));
      const m = 2 ** mix(s.dark, s.bright, k);
      r = mix(y * s.cool[0], r, keep) * m;
      gr = mix(y * s.cool[1], gr, keep) * m;
      b = mix(y * s.cool[2], b, keep) * m;
    }
    const n = size(r, gr, b);
    if (n <= 0) {
      r = gr = b = 0;
    } else {
      const t = curve(n);
      const k = t / n;
      const e = Math.log2(n);
      const w = smootherstep(g.burnout[0], g.burnout[1], e);
      toOklab(r * k, gr * k, b * k, lab);
      const c = Math.sqrt(lab[1] * lab[1] + lab[2] * lab[2]);
      const dull = mix(g.mute, 1, smoothstep(0.04, 0.16, c));
      const keep = (1 - w) * (1 - 0.12 * w) * saturation * dull;
      const L = mix(lab[0], Math.cbrt(t), w);
      if (!shown(L, lab[1] * keep, lab[2] * keep, p3)) {
        // Outside what the screen can show: give up chroma, never hue.
        let a0 = 0;
        let f = keep;
        for (let i = 0; i < 8; i++) {
          const q = (a0 + f) / 2;
          if (shown(L, lab[1] * q, lab[2] * q, p3)) a0 = q;
          else f = q;
        }
        shown(L, lab[1] * a0, lab[2] * a0, p3);
      }
      r = Math.min(1, Math.max(0, tmp[0]));
      gr = Math.min(1, Math.max(0, tmp[1]));
      b = Math.min(1, Math.max(0, tmp[2]));
      const y = luma(r, gr, b);
      // The tint lets go near white, so a burnt-out core is white and not cream.
      const h = smoothstep(0.08, 0.7, y) * (1 - smoothstep(0.78, 0.98, y));
      const sh = 1 - smoothstep(0.0, 0.22, y);
      r *= mix(1, hi[0], h) * mix(1, lo[0], sh);
      gr *= mix(1, hi[1], h) * mix(1, lo[1], sh);
      b *= mix(1, hi[2], h) * mix(1, lo[2], sh);
    }
    out[0] = wheel(r, g.lift[0] * lift, g.gamma[0], g.gain[0]);
    out[1] = wheel(gr, g.lift[1] * lift, g.gamma[1], g.gain[1]);
    out[2] = wheel(b, g.lift[2] * lift, g.gamma[2], g.gain[2]);
    return out;
  };
}

function wheel(v: number, lift: number, gamma: number, gain: number): number {
  const e = encode(v) * gain;
  const l = Math.min(1, Math.max(0, e + lift * (1 - e)));
  return gamma === 1 ? l : l ** (1 / gamma);
}

/** Fills `out` (n^3 RGBA) with the film, red fastest. `half` converts to the texel type. */
export function bakeFilm(film: Film, n: number, out: Uint16Array, half: (v: number) => number): void {
  const axis = Array.from({ length: n }, (_, i) => (i === 0 ? 0 : 2 ** (LUT_MIN + (LUT_RANGE * i) / (n - 1))));
  const c: Rgb = [0, 0, 0];
  const one = half(1);
  let o = 0;
  for (let k = 0; k < n; k++)
    for (let j = 0; j < n; j++)
      for (let i = 0; i < n; i++) {
        film(axis[i]!, axis[j]!, axis[k]!, c);
        out[o++] = half(c[0]);
        out[o++] = half(c[1]);
        out[o++] = half(c[2]);
        out[o++] = one;
      }
}

/** Display-encoded colour back to linear light, for tests and tools. */
export const displayToLinear = decode;
