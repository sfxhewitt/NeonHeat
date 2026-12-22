/** After the last one: the grade drawn in light, what you did, and where next. */
import story from '../../../content/story.json';
import content from '../../../content/ui.json';
import type { LevelId, ResultsData } from '../../core/contracts';
import { callHtml } from '../call';
import { count, esc, html, nice, q } from '../dom';
import { gradeSvg } from '../logo';
import { menu, type Ctx, type Screen } from './base';

type Line = { at: string; speaker: string; text: string };
const ORDER: LevelId[] = ['lantern', 'choir', 'tower', 'helipad'];
const lastLine = (id: LevelId): Line | undefined => ((story as Record<string, unknown>)[id] as Line[] | undefined)?.find?.((l) => l.at === 'end');

export class Results implements Screen {
  readonly el: HTMLElement;
  private raf = 0;
  constructor(private readonly ctx: Ctx) {
    this.el = html(`<section class="sb-screen sb-results" data-ui role="dialog" aria-label="Results"><i class="sb-dim"></i>
      <div class="sb-results__left"><h1></h1><div class="sb-grade"></div><p class="sb-verdict"></p></div>
      <div class="sb-results__right"><div class="sb-total"><b>0</b><small></small></div><dl></dl><div class="sb-results__menu"></div></div>
      <div class="sb-call is-on is-talking sb-results__call"></div></section>`);
  }
  enter(): void {
    const r = this.ctx.data.results;
    if (!r) return;
    q(this.el, 'h1').textContent = r.title || content.levels[r.level].name;
    q(this.el, '.sb-grade').innerHTML = gradeSvg(r.grade);
    this.el.dataset.grade = r.grade;
    q(this.el, '.sb-verdict').textContent = content.results[r.grade];
    q(this.el, '.sb-total small').textContent = r.score >= r.best ? 'New best' : `Best ${count(r.best)}`;
    this.el.classList.toggle('is-best', r.score >= r.best);
    q(this.el, 'dl').innerHTML = r.stats.map((s, i) => `<div style="--i:${i}"><dt>${esc(s.label)}</dt><dd>${esc(s.value.replace(/^x(?=\d)/, '\u00d7'))}</dd></div>`).join('');
    const after = ORDER[ORDER.indexOf(r.level) + 1];
    q(this.el, '.sb-results__menu').replaceChildren(menu(this.ctx, [
      { id: 'next', label: r.last ? 'Finish' : 'Next', note: !r.last && after ? content.levels[after].name : '', primary: true, pick: () => (r.last ? this.ctx.go('ending') : this.ctx.emit({ type: 'next' })) },
      { id: 'restart', label: 'Play again', pick: () => this.ctx.emit({ type: 'restart' }) },
      { id: 'quit', label: 'Leave', pick: () => this.ctx.emit({ type: 'quit' }) },
    ]));
    const l = lastLine(r.level);
    const call = q(this.el, '.sb-call');
    call.hidden = !l;
    if (l) call.innerHTML = callHtml(l.speaker, l.text);
    this.roll(r);
  }
  /** The score counts up as the letter is drawn. */
  private roll(r: ResultsData): void {
    const out = q(this.el, '.sb-total b');
    const t0 = performance.now();
    cancelAnimationFrame(this.raf);
    const step = (): void => {
      const k = Math.min(1, (performance.now() - t0 - 250) / 1100);
      out.textContent = count(r.score * (k <= 0 ? 0 : 1 - (1 - k) ** 3));
      if (k < 1) this.raf = requestAnimationFrame(step);
    };
    step();
  }
  /** Labs and impatient players: everything as it ends up. */
  finish(): void {
    cancelAnimationFrame(this.raf);
    const r = this.ctx.data.results;
    if (r) q(this.el, '.sb-total b').textContent = count(r.score);
  }
  leave(): void {
    cancelAnimationFrame(this.raf);
  }
}

export class Ending implements Screen {
  readonly el: HTMLElement;
  constructor(private readonly ctx: Ctx) {
    const e = content.ending;
    this.el = html(`<section class="sb-screen sb-ending" data-ui aria-label="The end"><i class="sb-dim"></i><i class="sb-scrim"></i><div class="sb-col"><h1>${esc(nice(e.title))}</h1><p class="sb-ending__text">${esc(nice(e.text))}</p><p class="sb-sub">${esc(nice(e.after))}</p></div></section>`);
    q(this.el, '.sb-col').appendChild(menu(ctx, [
      { id: 'title', label: 'Back to the city', primary: true, pick: () => ctx.emit({ type: 'quit' }) },
      { id: 'credits', label: 'Credits', pick: () => ctx.go('credits') },
    ]));
  }
}
