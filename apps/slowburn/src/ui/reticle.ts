/** The middle of the screen: where the guns point, whether they are on someone, and what each round did. */
import type { HudState } from '../core/contracts';
import { clamp01, damp } from '../core/math';
import content from '../../content/ui.json';
import { Fuse, Pen, Ring, html, n, q } from './dom';

const R = content.hud.reticle;
const ARMS = [0, 90, 180, 270];

export class Reticle {
  readonly el: HTMLElement;
  private readonly root: Pen;
  private readonly arms: Pen[];
  private readonly dot: Pen;
  private readonly hit: Pen;
  private readonly head: Pen;
  private readonly kill: Pen;
  private readonly reload = new Fuse('is-reload');
  private readonly reloadPen: Pen;
  /** In Slowburn a thumb is usually on the button, so what is left of it is shown here, where the eyes are. */
  private readonly ring = new Ring('is-centre', 62, 150);
  private readonly ringPen: Pen;
  private ringIn = 0;
  private gap: number = R.gap;
  private on = 0;
  private hot = false;
  private hitT = 9;
  private headT = 9;
  private killT = 9;
  private vis = 1;
  unit = 1;

  constructor(parent: HTMLElement) {
    const arm = '<svg class="sb-arm" viewBox="-8 -7 16 9"><path class="edge" d="M-6 0L0 -5.4 6 0"/><path class="line" d="M-6 0L0 -5.4 6 0"/></svg>';
    const x = 'M-6 -6L-12 -12M6 -6L12 -12M-6 6L-12 12M6 6L12 12';
    this.el = html(`<div class="sb-ret" aria-hidden="true">${ARMS.map(() => arm).join('')}<i class="sb-ret__dot"></i>
      <svg class="sb-tick is-hit" viewBox="-20 -20 40 40"><path class="edge" d="${x}"/><path class="line" d="${x}"/></svg>
      <svg class="sb-tick is-kill" viewBox="-20 -20 40 40"><path class="edge" d="${x}"/><path class="line" d="${x}"/></svg>
      <svg class="sb-tick is-head" viewBox="-20 -20 40 40"><path class="line" d="M0 -16L16 0 0 16 -16 0Z"/></svg></div>`);
    parent.appendChild(this.el);
    this.el.appendChild(this.reload.el);
    this.el.prepend(this.ring.el);
    this.ringPen = new Pen(this.ring.el);
    this.ringPen.fade(0);
    this.root = new Pen(this.el);
    this.arms = [...this.el.querySelectorAll<SVGElement>('.sb-arm')].map((e) => new Pen(e));
    this.dot = new Pen(q(this.el, '.sb-ret__dot'));
    this.hit = new Pen(q<SVGElement>(this.el, '.is-hit'));
    this.kill = new Pen(q<SVGElement>(this.el, '.is-kill'));
    this.head = new Pen(q<SVGElement>(this.el, '.is-head'));
    this.reloadPen = new Pen(this.reload.el);
    for (const p of [this.hit, this.kill, this.head]) p.fade(0);
  }

  strike(head: boolean, killed: boolean): void {
    if (killed) this.killT = 0;
    else this.hitT = 0;
    if (head) this.headT = 0;
  }
  clear(): void {
    this.hitT = this.headT = this.killT = 9;
  }

  update(s: HudState, burn: number, dt: number): void {
    const r = s.reticle;
    this.ringIn = damp(this.ringIn, s.slowOn ? 1 : 0, s.slowOn ? 16 : 9, dt);
    if (this.ringIn < 0.02) this.ringIn = 0;
    this.ringPen.fade(this.ringIn);
    if (this.ringIn > 0) {
      // Closes in as time drops, flies open as it snaps back.
      this.ringPen.move(`scale(${n(s.slowOn ? 1.45 - 0.45 * this.ringIn : 1.9 - 0.9 * this.ringIn)})`);
      this.ring.set(burn);
    }
    this.vis = damp(this.vis, r.visible ? 1 : 0, 14, dt);
    this.root.fade(this.vis < 0.02 ? 0 : this.vis);
    this.on = damp(this.on, r.onTarget ? 1 : 0, 30, dt);
    if (r.onTarget !== this.hot) {
      this.hot = r.onTarget;
      this.el.classList.toggle('is-hot', this.hot);
    }
    this.gap = damp(this.gap, R.gap + r.spread * R.spread + this.on * R.onTarget, 28, dt);
    const g = n(Math.round(this.gap * this.unit * 4) / 4);
    for (let i = 0; i < 4; i++) this.arms[i]!.move(`rotate(${ARMS[i]}deg) translateY(${-g}px)`);
    this.dot.move(`rotate(45deg) scale(${n(1 + this.on * 0.7)})`);

    this.hitT += dt;
    this.headT += dt;
    this.killT += dt;
    // A round landed: four ticks snap in and go.
    let k = clamp01(this.hitT / 0.16);
    this.hit.fade(k < 1 ? 1 - k * k : 0);
    if (k < 1) this.hit.move(`scale(${n(1.2 - 0.3 * k)})`);
    // Someone went down: the same ticks, red, thrown outwards.
    k = clamp01(this.killT / 0.42);
    this.kill.fade(k < 1 ? 1 - k ** 3 : 0);
    if (k < 1) this.kill.move(`scale(${n(1.15 + 0.75 * (1 - (1 - k) ** 3))})`);
    k = clamp01(this.headT / 0.36);
    this.head.fade(k < 1 ? 1 - k * k : 0);
    if (k < 1) this.head.move(`scale(${n(0.7 + 0.9 * (1 - (1 - k) ** 3))})`);

    this.reloadPen.fade(s.reloading > 0 ? 1 : 0);
    if (s.reloading > 0) this.reload.set(s.reloading);
  }
}
