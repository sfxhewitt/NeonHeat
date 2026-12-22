/** Tiny DOM helpers. */
export function html(markup: string): HTMLElement {
  const t = document.createElement('template');
  t.innerHTML = markup.trim();
  return t.content.firstElementChild as HTMLElement;
}
export function q<T extends Element = HTMLElement>(root: ParentNode, sel: string): T {
  const e = root.querySelector<T>(sel);
  if (!e) throw new Error(`UI: ${sel} is missing`);
  return e;
}
/** Proper quotation marks, whatever the content files use. */
export const nice = (s: string): string => s.replace(/(\w)'/g, '$1\u2019').replace(/'(\w)/g, '\u2018$1').replace(/(^|\s)"/g, '$1\u201c').replace(/"/g, '\u201d');
const ESC: Record<string, string> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
export const esc = (s: string): string => s.replace(/[&<>"']/g, (c) => ESC[c]!);

/** Writes a style only when it changed: most frames touch nothing. */
export class Pen {
  private t = '';
  private o = -1;
  constructor(readonly el: HTMLElement | SVGElement) {}
  move(transform: string): void {
    if (transform === this.t) return;
    this.t = transform;
    this.el.style.transform = transform;
  }
  fade(v: number): void {
    const o = Math.round(v * 100) / 100;
    if (o === this.o) return;
    this.o = o;
    this.el.style.opacity = String(o);
  }
}
/** Two decimals are a third of a device pixel: enough, and it keeps the cache above useful. */
export const n = (v: number): number => Math.round(v * 100) / 100;

const FMT = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 0 });
export const count = (v: number): string => FMT.format(v);

/** The one ornament: a line with a lit part and an ember where it burns. `set` moves transforms only. */
export class Fuse {
  readonly el: HTMLElement;
  private readonly lit: Pen;
  private readonly head: Pen;
  constructor(cls = '') {
    this.el = html(`<i class="sb-fuse ${cls}"><i class="sb-fuse__lit"></i><i class="sb-fuse__run"><i class="sb-fuse__head"></i></i></i>`);
    this.lit = new Pen(q(this.el, '.sb-fuse__lit'));
    this.head = new Pen(q(this.el, '.sb-fuse__run'));
  }
  set(v: number): void {
    const x = Math.round(v * 1000) / 1000;
    this.lit.move(`scaleX(${x})`);
    this.head.move(`translateX(${n(x * 100)}%)`);
    this.head.fade(x > 0.004 && x < 0.998 ? 1 : 0);
  }
}

/**
 * A fuse bent into a ring: 0..1, clockwise from the top, burning back towards it. Each half is drawn once and turned behind
 * a window, so filling or draining it never repaints.
 */
export class Ring {
  readonly el: HTMLElement;
  private readonly r: Pen;
  private readonly l: Pen;
  private readonly head: Pen;
  /** `radius` within a box that is `size` across, in the same units. */
  constructor(cls: string, radius: number, size: number) {
    const b = `${-size / 2} ${-size / 2} ${size} ${size}`;
    const half = (side: 'l' | 'r'): string => {
      const d = side === 'r' ? `M0 ${-radius}A${radius} ${radius} 0 0 1 0 ${radius}` : `M0 ${radius}A${radius} ${radius} 0 0 1 0 ${-radius}`;
      return `<i class="sb-ring__half is-${side}"><i class="sb-ring__turn"><svg viewBox="${b}"><path class="halo" d="${d}"/><path class="core" d="${d}"/></svg></i></i>`;
    };
    this.el = html(`<div class="sb-ring ${cls}" style="--head:${((size / 2 - radius) / size) * 100}%"><svg class="sb-ring__track" viewBox="${b}"><circle r="${radius}"/></svg>${half('r')}${half('l')}<i class="sb-ring__arm"><i class="sb-ring__head"></i></i></div>`);
    this.r = new Pen(q(this.el, '.is-r .sb-ring__turn'));
    this.l = new Pen(q(this.el, '.is-l .sb-ring__turn'));
    this.head = new Pen(q(this.el, '.sb-ring__arm'));
  }
  set(p: number): void {
    this.r.move(`rotate(${n(-180 + Math.min(p, 0.5) * 360)}deg)`);
    this.l.move(`rotate(${n(-180 + Math.max(p - 0.5, 0) * 360)}deg)`);
    this.l.fade(p > 0.5 ? 1 : 0);
    this.head.move(`rotate(${n(p * 360)}deg)`);
    this.head.fade(p > 0.01 && p < 0.995 ? 1 : 0);
  }
}
