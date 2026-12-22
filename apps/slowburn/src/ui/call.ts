/** Story lines arrive as a call in the ear: who it is, a voice moving, and the words. */
import content from '../../content/ui.json';
import { html, nice } from './dom';
import { markSvg, type Mark } from './icons';

const C = content.hud.call;
interface Speaker {
  name: string;
  mark: Mark;
  colour: string;
}
const SPEAKERS = content.speakers as Record<string, Speaker>;

export function speaker(id: string): Speaker {
  return SPEAKERS[id.toUpperCase()] ?? { name: id.charAt(0).toUpperCase() + id.slice(1).toLowerCase(), mark: 'circle', colour: '#f2f4ff' };
}
export function callHtml(id: string, text: string): string {
  const s = speaker(id);
  const t = document.createElement('p');
  t.textContent = nice(text);
  const b = document.createElement('b');
  b.textContent = s.name;
  return `<div class="sb-call__who" style="color:${s.colour}">${markSvg(s.mark)}${b.outerHTML}<i class="sb-wave"><i></i><i></i><i></i><i></i><i></i></i></div>${t.outerHTML}`;
}

export class Call {
  readonly el = html('<div class="sb-call" role="status" aria-live="polite"></div>');
  private left = 0;
  private talking = 0;

  constructor(parent: HTMLElement) {
    parent.appendChild(this.el);
  }
  say(id: string, text: string): void {
    this.el.innerHTML = `<div class="sb-call__in">${callHtml(id, text)}</div>`;
    this.talking = text.length * C.perChar;
    this.left = C.base + this.talking;
    this.el.classList.add('is-on', 'is-talking');
  }
  clear(): void {
    this.left = this.talking = 0;
    this.el.classList.remove('is-on', 'is-talking');
  }
  update(dt: number): void {
    if (this.left <= 0) return;
    this.left -= dt;
    if (this.talking > 0) {
      this.talking -= dt;
      if (this.talking <= 0) this.el.classList.remove('is-talking');
    }
    if (this.left <= 0) this.el.classList.remove('is-on');
  }
}

