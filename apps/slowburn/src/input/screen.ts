/**
 * Landscape everywhere. A web page cannot lock an iPhone's orientation, and a phone with rotation lock on never reports
 * landscape, so in portrait the whole app (#app) is drawn turned a quarter clockwise and the player holds the phone on
 * its side. These helpers give the app's landscape size and turn screen points into app points.
 */
const PORTRAIT_QUERY = '(orientation: portrait) and (pointer: coarse)';

export interface Point {
  x: number;
  y: number;
}

let mq: MediaQueryList | null = null;

/** True while the app is drawn turned (a touch screen held or locked in portrait). */
export function isRotated(): boolean {
  if (typeof matchMedia !== 'function') return false;
  mq ??= matchMedia(PORTRAIT_QUERY);
  return mq.matches;
}

/** The app's landscape size in CSS pixels. */
export function appSize(): { width: number; height: number } {
  const w = window.innerWidth;
  const h = window.innerHeight;
  return isRotated() ? { width: h, height: w } : { width: w, height: h };
}

/** Pure mapping: a client point to app pixels. The turned app is `rotate(90deg) translateY(-100vw)` about the top left. */
export function toApp(clientX: number, clientY: number, viewportWidth: number, rotated: boolean, out: Point): Point {
  out.x = rotated ? clientY : clientX;
  out.y = rotated ? viewportWidth - clientX : clientY;
  return out;
}

/** The way back: where an app pixel is on the glass (tests and labs use it to aim real touches). */
export function toClient(x: number, y: number, viewportWidth: number, rotated: boolean, out: Point): Point {
  out.x = rotated ? viewportWidth - y : x;
  out.y = rotated ? x : y;
  return out;
}

export function appPoint(clientX: number, clientY: number, out: Point = { x: 0, y: 0 }): Point {
  return toApp(clientX, clientY, window.innerWidth, isRotated(), out);
}
