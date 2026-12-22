/** Four windows onto the night, slashed side by side. The picture is the button. */
import type { LevelId } from '../../core/contracts';
import content from '../../../content/ui.json';
import { ART } from '../art';
import { count, html, nice, q } from '../dom';
import { ICON } from '../icons';
import { heading, type Ctx, type Screen } from './base';

const IDS: LevelId[] = ['lantern', 'choir', 'tower', 'helipad'];
const L = content.levels;

export class Levels implements Screen {
  readonly el: HTMLElement;
  mode: 'story' | 'heatwave' = 'story';
  private readonly tabs: HTMLElement;

  constructor(private readonly ctx: Ctx) {
    this.el = html(`<section class="sb-screen sb-levels" data-ui aria-label="Levels"><i class="sb-solid"></i><div class="sb-strips"></div></section>`);
    const head = heading(ctx, 'Levels', ICON.back);
    this.tabs = html('<div class="sb-tabs" role="tablist"><button type="button" role="tab" data-mode="story">Story</button><button type="button" role="tab" data-mode="heatwave">Heatwave</button></div>');
    this.tabs.addEventListener('click', (e) => {
      const m = (e.target as Element).closest<HTMLElement>('[data-mode]')?.dataset.mode as typeof this.mode | undefined;
      if (!m || m === this.mode) return;
      this.mode = m;
      ctx.sound('tick');
      this.enter();
    });
    head.appendChild(this.tabs);
    this.el.appendChild(head);
    const strips = q(this.el, '.sb-strips');
    for (const id of IDS) {
      const s = html(`<button type="button" class="sb-strip" data-id="${id}"><span class="sb-strip__win"><img src="${ART[id].src}" alt="" style="object-position:${ART[id].at}% 50%" draggable="false"></span>
        <span class="sb-strip__text"><b>${L[id].name}</b><small></small></span></button>`);
      strips.appendChild(s);
    }
    strips.addEventListener('click', (e) => {
      const b = (e.target as Element).closest<HTMLElement>('.sb-strip');
      if (!b) return;
      if (b.getAttribute('aria-disabled') === 'true') {
        ctx.sound('denied');
        b.classList.remove('is-no');
        void b.offsetWidth;
        b.classList.add('is-no');
        return;
      }
      ctx.sound('start');
      ctx.emit({ type: 'play', level: b.dataset.id as LevelId, mode: this.mode });
    });
  }

  enter(): void {
    const { unlocked = ['lantern'], bests = {}, waves = 0 } = this.ctx.data;
    this.tabs.querySelectorAll<HTMLElement>('button').forEach((b) => {
      const on = b.dataset.mode === this.mode;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-selected', String(on));
    });
    this.el.querySelectorAll<HTMLElement>('.sb-strip').forEach((b, i) => {
      const id = b.dataset.id as LevelId;
      const best = bests[id];
      const open = this.mode === 'story' ? unlocked.includes(id) : best !== undefined;
      b.setAttribute('aria-disabled', String(!open));
      b.classList.toggle('is-locked', !open);
      const prev = IDS[i - 1];
      q(b, 'small').innerHTML = open
        ? this.mode === 'story'
          ? best !== undefined ? `Best ${count(best)}` : nice(L[id].line)
          : waves > 0 ? `Best: wave ${count(waves)}` : 'As long as you last'
        : `${ICON.lock}${this.mode === 'story' && prev ? `After ${L[prev].name}` : 'Clear the level first'}`;
    });
  }
}
