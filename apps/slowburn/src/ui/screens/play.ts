/** The screens that interrupt play: pause, a new chip, going down. */
import content from '../../../content/ui.json';
import type { UpgradeCard } from '../../core/contracts';
import { count, esc, html, q } from '../dom';
import { chipGlyph } from '../icons';
import { menu, pick, type Ctx, type Screen } from './base';

export class Pause implements Screen {
  readonly el: HTMLElement;
  constructor(private readonly ctx: Ctx) {
    this.el = html('<section class="sb-screen sb-pause" data-ui role="dialog" aria-label="Paused"><i class="sb-dim"></i><i class="sb-scrim"></i><div class="sb-col"><h1>Paused</h1><p class="sb-sub"></p></div></section>');
    q(this.el, '.sb-col').appendChild(menu(ctx, [
      { id: 'resume', label: 'Resume', primary: true, pick: () => ctx.emit({ type: 'resume' }) },
      { id: 'restart', label: 'Restart level', confirm: 'Start this level again?', pick: () => ctx.emit({ type: 'restart' }) },
      { id: 'settings', label: 'Settings', pick: () => ctx.go('settings') },
      { id: 'quit', label: 'Leave', confirm: 'Leave for the title?', pick: () => ctx.emit({ type: 'quit' }) },
    ]));
  }
  enter(): void {
    const id = this.ctx.data.level;
    q(this.el, '.sb-sub').textContent = id ? content.levels[id].name : '';
  }
  key(code: string): boolean {
    if (code !== 'Escape' && code !== 'KeyP') return false;
    this.ctx.emit({ type: 'resume' });
    return true;
  }
}

/** Circuit traces round a chip, grown from its name: every chip looks different and always the same. */
function traces(id: string): string {
  let s = 2166136261;
  for (let i = 0; i < id.length; i++) s = Math.imul(s ^ id.charCodeAt(i), 16777619);
  const r = (): number => {
    s = Math.imul(s ^ (s >>> 15), 2246822507) + 0x9e3779b9;
    return ((s ^ (s >>> 13)) >>> 0) / 4294967296;
  };
  let d = '';
  let pads = '';
  for (let side = 0; side < 4; side++) {
    for (let i = -2; i <= 2; i++) {
      if (r() < 0.12) continue;
      const a = i * 9;
      const out = 44 + r() * 10;
      const bend = 52 + r() * 14;
      const drift = i * (7 + r() * 9) + (r() - 0.5) * 8;
      const end = bend + Math.abs(drift - a) * 0.6 + 6 + r() * 20;
      const p = (x: number, y: number): string => {
        const [X, Y] = side === 0 ? [x, -y] : side === 1 ? [y, x] : side === 2 ? [-x, y] : [-y, -x];
        return `${X.toFixed(1)} ${Y.toFixed(1)}`;
      };
      d += `M${p(a, 38)}L${p(a, out)}L${p(drift, out + Math.abs(drift - a))}L${p(drift, Math.max(end, out + Math.abs(drift - a) + 4))}`;
      const [cx, cy] = p(drift, Math.max(end, out + Math.abs(drift - a) + 4)).split(' ');
      pads += `<circle cx="${cx}" cy="${cy}" r="2.4"/>`;
    }
  }
  return `<g class="tr"><path d="${d}"/>${pads}</g>`;
}

export class Upgrade implements Screen {
  readonly el: HTMLElement;
  private taken = false;
  constructor(private readonly ctx: Ctx) {
    this.el = html('<section class="sb-screen sb-upgrade" data-ui role="dialog" aria-label="Choose a chip"><i class="sb-dim"></i><h1>Take one</h1><div class="sb-chips"></div></section>');
    q(this.el, '.sb-chips').addEventListener('click', (e) => {
      const b = (e.target as Element).closest<HTMLElement>('.sb-chip');
      if (b) this.take(b);
    });
  }
  enter(): void {
    this.taken = false;
    this.el.classList.remove('is-taken');
    const cards = this.ctx.data.cards ?? [];
    q(this.el, '.sb-chips').innerHTML = cards.map((c, i) => this.card(c, i)).join('');
    this.ctx.sound('card');
  }
  private card(c: UpgradeCard, i: number): string {
    let pips = '';
    for (let k = 0; k < c.max; k++) pips += `<i class="${k < c.level ? 'is-had' : k === c.level ? 'is-next' : ''}"></i>`;
    return `<button type="button" class="sb-chip" style="--i:${i}" data-id="${esc(c.id)}" aria-label="${esc(`${c.name}. ${c.text} Level ${c.level + 1} of ${c.max}`)}">
      <svg class="sb-chip__pic" viewBox="-92 -92 184 184" aria-hidden="true">${traces(c.id)}<path class="die" d="M-28 -38H28L38 -28V28L28 38H-28L-38 28V-28Z"/><path class="glyph" transform="translate(-24 -24)" d="${chipGlyph(c.id)}"/></svg>
      <b>${esc(c.name)}</b><span>${esc(c.text)}</span><em class="sb-pips">${pips}</em></button>`;
  }
  private take(b: HTMLElement): void {
    if (this.taken) return;
    this.taken = true;
    b.classList.add('is-mine');
    this.el.classList.add('is-taken');
    this.ctx.sound('upgrade');
    window.setTimeout(() => this.ctx.emit({ type: 'upgrade', id: b.dataset.id! }), 420);
  }
  key(code: string): boolean {
    const n = /^(?:Digit|Numpad)([1-3])$/.exec(code);
    const b = n && this.el.querySelectorAll<HTMLElement>('.sb-chip')[Number(n[1]) - 1];
    if (b) this.take(b);
    return !!b;
  }
}

export class Down implements Screen {
  readonly el: HTMLElement;
  private since = 0;
  private tries = 0;
  constructor(private readonly ctx: Ctx) {
    this.el = html(`<section class="sb-screen sb-down" data-ui role="dialog" aria-label="Flatlined"><i class="sb-dim"></i>
      <button type="button" class="sb-again"><span class="sb-flat"><svg viewBox="0 0 330 100" aria-hidden="true"><path pathLength="1" d="M-900 50H40L50 50 58 38 66 50H84L92 58 104 6 118 92 128 50H150L162 40 174 50H206L214 57 223 30 234 68 242 50H330"/></svg><strong>FLATLINED</strong><i></i></span>
      <span class="sb-down__line"></span><b></b></button>
      <button type="button" class="sb-leave">Leave</button></section>`);
    q(this.el, '.sb-again').addEventListener('click', () => this.again());
    q(this.el, '.sb-leave').addEventListener('click', () => {
      ctx.sound('back');
      ctx.emit({ type: 'quit' });
    });
  }
  enter(): void {
    this.since = performance.now();
    const w = this.ctx.data.waves ?? 0;
    q(this.el, '.sb-down__line').textContent = w > 0 ? `You reached wave ${count(w)}.` : pick(content.down, this.tries++);
    const d = this.ctx.device();
    q(this.el, 'b').textContent = d === 'touch' ? 'Tap to go again' : d === 'pad' ? 'Press A to go again' : 'Press Space to go again';
  }
  private again(): void {
    // Whoever just went down was still tapping: give them a moment to see it.
    if (performance.now() - this.since < 420) return;
    this.ctx.sound('start');
    this.ctx.emit({ type: 'retry' });
  }
  key(code: string): boolean {
    if (code !== 'Enter' && code !== 'Space' && code !== 'KeyR') return false;
    this.again();
    return true;
  }
}
