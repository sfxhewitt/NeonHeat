/**
 * Free flight in closed form: linear drag plus gravity. The vertex shaders use the same formula (glsl.ts, FLIGHT), so a
 * particle is written once at birth and never touched again. All that has to be solved here is when it meets the floor.
 */

/** Height after t seconds. k = drag per second (> 0), g = gravity (positive down). */
export function heightAt(y: number, vy: number, k: number, g: number, t: number): number {
  const q = (1 - Math.exp(-k * t)) / k;
  return y + (vy + g / k) * q - (g / k) * t;
}
export function speedAt(vy: number, k: number, g: number, t: number): number {
  return (vy + g / k) * Math.exp(-k * t) - g / k;
}

/** Seconds until something thrown from y with vy falls to `floor`; `never` when it does not within that time. */
export function landing(y: number, vy: number, k: number, g: number, floor: number, never = 60): number {
  if (g < 1e-3) {
    if (vy >= -1e-4 || y <= floor) return never;
    // No gravity: drag alone decides whether it gets there.
    const left = 1 - ((y - floor) * k) / -vy;
    return left <= 1e-4 ? never : Math.min(never, -Math.log(left) / k);
  }
  const drop = Math.max(0, y - floor);
  if (drop < 1e-4 && vy <= 0) return 0;
  // Start from the drag-free answer and polish with Newton, kept between the top of the arc and `never`.
  const top = vy > 0 ? Math.log(1 + (k * vy) / g) / k : 0;
  let lo = top;
  let hi = never;
  let t = Math.max(top + 1e-3, (vy + Math.sqrt(vy * vy + 2 * g * drop)) / g);
  for (let i = 0; i < 12; i++) {
    const f = heightAt(y, vy, k, g, t) - floor;
    if (f > 0) lo = t;
    else hi = t;
    if (Math.abs(f) < 1e-4) break;
    const d = speedAt(vy, k, g, t);
    let n = d < -1e-4 ? t - f / d : (lo + hi) / 2;
    if (!(n > lo && n < hi)) n = hi < never ? (lo + hi) / 2 : lo * 2 + 0.1;
    t = Math.min(n, never);
    if (t >= never) return never;
  }
  return t;
}
