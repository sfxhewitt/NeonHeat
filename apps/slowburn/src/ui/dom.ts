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
