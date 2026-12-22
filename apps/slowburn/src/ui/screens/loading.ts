/** Between levels: the place you are going, one line from Litany, and the fuse. */
import story from '../../../content/story.json';
import content from '../../../content/ui.json';
import type { LevelId } from '../../core/contracts';
import { ART } from '../art';
import { callHtml } from '../call';
import { Fuse, html, nice, q } from '../dom';
import { pick, type Ctx, type Screen } from './base';

const LINES = (story as { loading?: string[] }).loading ?? [];

export class Loading implements Screen {
  readonly el: HTMLElement;
  private readonly fuse = new Fuse('is-wide');
  private at = 0;
  private n = Math.floor((typeof performance === 'undefined' ? 0 : performance.timeOrigin) / 1000) % 97;

  constructor(private readonly ctx: Ctx) {
    this.el = html(`<section class="sb-screen sb-loading" data-ui aria-label="Loading"><i class="sb-solid"></i><img class="sb-loading__art" alt="" draggable="false"><i class="sb-scrim"></i>
      <div class="sb-loading__text"><h1></h1><p></p></div><div class="sb-call is-on is-talking sb-loading__call"></div></section>`);
    this.el.appendChild(this.fuse.el);
  }

  enter(): void {
    const id: LevelId = this.ctx.data.level ?? 'lantern';
    const img = q<HTMLImageElement>(this.el, 'img');
    if (img.dataset.id !== id) {
      img.dataset.id = id;
      img.src = ART[id].src;
    }
    q(this.el, 'h1').textContent = content.levels[id].name;
    q(this.el, 'p').textContent = nice(content.levels[id].line);
    if (LINES.length > 0) q(this.el, '.sb-call').innerHTML = callHtml('LITANY', pick(LINES, this.n++));
    this.at = 0;
    this.fuse.set(0);
  }
  /** Never runs backwards: a load has several stages, but the player sees one. */
  set(f: number): void {
    this.at = Math.max(this.at, f);
    this.fuse.set(this.at);
  }
}
