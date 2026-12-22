/**
 * Style call-outs. They appear beside what happened, stay with it as the camera moves, then fly to the score and are paid
 * in. A run of the same thing (JUGGLE x2, x3, x4) is one call-out that grows, not a pile.
 */
import type { Vector3 } from 'three';
import type { StyleKind } from '../core/contracts';
import { clamp, clamp01 } from '../core/math';
import content from '../../content/ui.json';
import { Pen, count, html, n, q } from './dom';

const P = content.hud.pop;
export type Project = (p: Vector3, out: { x: number; y: number }) => boolean;

interface Pop {
  used: boolean;
  kind: StyleKind;
  el: HTMLElement;
  pen: Pen;
  word: HTMLElement;
  pay: HTMLElement;
  streak: Pen;
  points: number;
  /** Seconds since it appeared, since it last grew, and since it set off for the score. */
  age: number;
  since: number;
  fly: number;
  world: { x: number; y: number; z: number } | null;
  x: number;
  y: number;
  /** Fixed nudge so neighbours do not overlap. */
  ox: number;
  oy: number;
  w: number;
  big: boolean;
  /** Where it was last drawn. */
  hx: number;
  hy: number;
  /** Which side of the reticle it keeps to: -1 above, 1 below. */
  side: number;
}
/** Half size of the space kept for the reticle and the Slowburn ring. */
const CLEAR = { x: 66, y: 68 };
/** Places to try, in half widths and rows from what happened: above, higher, beside, below. */
const SPOTS: readonly (readonly [number, number])[] = [[0, -1], [0, -2.15], [0, 1.2], [1, -0.7], [-1, -0.7], [1, 0.5], [-1, 0.5], [0, -3.3], [0, 2.3], [1.4, -1.8], [-1.4, -1.8]];

export class Pops {
  readonly el = html('<div class="sb-pops" aria-hidden="true"></div>');
  project: Project | null = null;
  /** Where the score is, in app pixels. */
  readonly target = { x: 800, y: 28 };
  width = 956;
  height = 440;
  unit = 1;
  /** Controls on the left instead of the right. */
  flip = false;
  /** Safe area: nothing pops outside it. */
  readonly pad = { l: 76, r: 76, t: 50, b: 60 };
  onPaid: ((points: number) => void) | null = null;
  /** Points shown on screen but not yet in the score. */
  owed = 0;
  private readonly list: Pop[] = [];
  private readonly at = { x: 0, y: 0 };
  private readonly v = { x: 0, y: 0, z: 0 };
  private turn = 0;

  constructor(parent: HTMLElement) {
    parent.appendChild(this.el);
    for (let i = 0; i < P.pool; i++) {
      const el = html('<div class="sb-pop"><div class="sb-pop__in"><b></b><i class="sb-pop__streak"></i><span></span></div></div>');
      this.el.appendChild(el);
      const pop: Pop = {
        used: false, kind: 'multi', el, pen: new Pen(el), word: q(el, 'b'), pay: q(el, 'span'), streak: new Pen(q(el, '.sb-pop__streak')), points: 0, age: 0, since: 0, fly: -1, world: null,
        x: 0, y: 0, ox: 0, oy: 0, w: 0, big: false, hx: 0, hy: 0, side: -1,
      };
      pop.pen.fade(0);
      this.list.push(pop);
    }
  }

  add(kind: StyleKind, label: string, points: number, pos: Vector3): void {
    this.owed += points;
    let p = this.list.find((q0) => q0.used && q0.fly < 0 && q0.kind === kind);
    const fresh = !p;
    if (!p) {
      // Two at a time: more than that and nobody reads any of them. The older one goes to be counted.
      const up = this.list.filter((q0) => q0.used && q0.fly < 0).sort((a, b) => b.age - a.age);
      for (let i = 0; i <= up.length - P.show; i++) up[i]!.fly = 0;
      p = this.list.find((q0) => !q0.used);
      if (!p) {
        // All busy: the oldest pays out now.
        p = this.list.reduce((a, b) => (a.age > b.age ? a : b));
        this.pay(p);
      }
      p.used = true;
      p.kind = kind;
      p.points = 0;
      p.age = 0;
      p.fly = -1;
      p.big = P.big.includes(kind);
      p.el.className = `sb-pop${p.big ? ' is-big' : ''}`;
    }
    p.points += points;
    p.since = 0;
    p.word.textContent = label.replace(/\bx(\d)/, '\u00d7$1');
    p.pay.textContent = `+${count(p.points)}`;
    p.world = this.project ? { x: pos.x, y: pos.y, z: pos.z } : null;
    // Text width without measuring: the italic face averages just over half its size per character.
    p.w = label.length * (p.big ? 18 : 14.5) * this.unit;
    this.locate(p);
    if (fresh) this.settle(p);
  }

  clear(): void {
    for (const p of this.list) if (p.used) this.free(p);
    this.owed = 0;
  }

  private free(p: Pop): void {
    p.used = false;
    p.pen.fade(0);
  }
  private pay(p: Pop): void {
    this.owed = Math.max(0, this.owed - p.points);
    this.onPaid?.(p.points);
    this.free(p);
  }

  /** Where the action is on screen; beside the reticle when nobody told us how to look. */
  private locate(p: Pop): void {
    if (p.world && this.project) {
      this.v.x = p.world.x;
      this.v.y = p.world.y;
      this.v.z = p.world.z;
      if (this.project(this.v as Vector3, this.at)) {
        p.x = ((this.at.x + 1) / 2) * this.width;
        p.y = ((1 - this.at.y) / 2) * this.height;
        return;
      }
      if (p.age > 0) return;
    }
    const side = this.turn++ % 2 === 0 ? 1 : -1;
    p.x = this.width * 0.5 + side * this.width * 0.13;
    p.y = this.height * 0.4;
  }

  /** Lower down, the side with the ammo and the Slowburn button is out of bounds; the edge slopes in so nothing jumps. */
  private inX(p: Pop, x: number, y: number): number {
    const u = this.unit;
    const k = clamp01((y - (this.height - 275 * u)) / (55 * u));
    const l = this.flip ? Math.max(this.pad.l, k * 205 * u) : this.pad.l;
    const r = this.flip ? this.pad.r : Math.max(this.pad.r, k * 205 * u);
    return clamp(x, l + p.w / 2, this.width - r - p.w / 2);
  }
  private inY(y: number): number {
    return clamp(y, this.pad.t, this.height - this.pad.b);
  }
  /** Clear of the reticle, the call, the controls and each other; otherwise as close to the action as it can be. */
  private settle(p: Pop): void {
    const u = this.unit;
    const row = P.lift * u;
    let best = Infinity;
    for (const [sx, sy] of SPOTS) {
      const y = this.inY(p.y + sy * row);
      const x = this.inX(p, p.x + sx * (p.w / 2 + 40 * u), y);
      let cost = Math.abs(x - p.x) * 0.5 + Math.abs(y - p.y);
      const hits = (cx: number, cy: number, hw: number, hh: number): boolean => Math.abs(x - cx) < p.w / 2 + hw && Math.abs(y - cy) < 24 * u + hh;
      for (const o of this.list) if (o !== p && o.used && o.fly < 0 && hits(o.hx, o.hy, o.w / 2 + 8 * u, 22 * u)) cost += 900;
      if (hits(this.width / 2, this.height / 2, CLEAR.x * u, CLEAR.y * u)) cost += 5000;
      if (hits(this.flip ? 0 : this.width, this.height, 230 * u, 230 * u)) cost += 320;
      if (hits(0, 0, 370 * u, 140 * u)) cost += 200;
      if (cost < best) {
        best = cost;
        p.ox = x - p.x;
        p.oy = y - p.y;
      }
    }
    p.hx = p.x + p.ox;
    p.hy = p.y + p.oy;
    p.side = p.hy < this.height / 2 ? -1 : 1;
  }
  /** The camera moves under a call-out: how far to hold it off so it never crosses the reticle or the ring round it. */
  private hold(p: Pop, x: number, y: number): number {
    const u = this.unit;
    // Eases in with distance, not time, so a fast turn cannot outrun it.
    const near = clamp01(1 - (Math.abs(x - this.width / 2) - p.w / 2 - CLEAR.x * u) / (80 * u));
    if (near <= 0) return 0;
    const line = this.height / 2 + p.side * (CLEAR.y + 24) * u;
    return near * (p.side < 0 ? Math.min(0, line - y) : Math.max(0, line - y));
  }

  update(dt: number): void {
    for (const p of this.list) {
      if (!p.used) continue;
      p.age += dt;
      p.since += dt;
      if (p.fly < 0) {
        this.locate(p);
        if (p.since > P.hold) p.fly = 0;
      } else p.fly += dt;
      const y0 = this.inY(p.y + p.oy - p.since * 5 * this.unit);
      const hx = this.inX(p, p.x + p.ox, y0);
      const hy = y0 + this.hold(p, hx, y0);
      p.hx = hx;
      p.hy = hy;
      if (p.fly >= 0) {
        const k = clamp01(p.fly / P.fly);
        const e = k * k * (1.35 * k - 0.35); // a small wind-up, then away
        this.place(p, hx + (this.target.x - hx) * e, hy + (this.target.y - hy) * e, 1 - 0.66 * k * k, 1 - k ** 4 * 0.8);
        p.streak.fade(0);
        if (k >= 1) this.pay(p);
        continue;
      }
      // Lands large and settles like a lens finding focus; every repeat gives it another knock.
      const a = clamp01(p.age / 0.13);
      const b = clamp01(p.since / 0.16);
      const s = p.age < 0.14 ? 1.5 - 0.5 * (1 - (1 - a) ** 3) : 1.22 - 0.22 * (1 - (1 - b) ** 3);
      this.place(p, hx, hy, s, clamp01(p.age / 0.05));
      p.streak.move(`scaleX(${n(1.7 - 0.7 * (1 - (1 - clamp01(p.since / 0.3)) ** 3))})`);
      p.streak.fade(0.9 - 0.55 * clamp01(p.since / P.hold));
    }
  }

  private place(p: Pop, x: number, y: number, s: number, o: number): void {
    p.pen.move(`translate3d(${n(x)}px,${n(y)}px,0) scale(${n(s)})`);
    p.pen.fade(o);
  }
}
