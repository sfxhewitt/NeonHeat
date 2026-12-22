/**
 * Boot and title are one picture. While the game loads, a fuse burns in from the left edge of the glass towards a dark
 * SLOWBURN. When it arrives it waits, smouldering. The first tap lets it run: the letters catch, and the menu hangs below.
 */
import content from '../../../content/ui.json';
import { Fuse, count, html, q } from '../dom';
import { ICON } from '../icons';
import { neonHeatSvg, slowburnSvg } from '../logo';
import { recall, remember } from '../settings';
import { menu, type Ctx, type Screen } from './base';

const LEVELS = content.levels;

/** iOS Safari in a tab: the only place a page cannot go full screen by itself. */
export function wantsHomeScreen(nav: Navigator = navigator): boolean {
  const n = nav as Navigator & { standalone?: boolean };
  return n.standalone === false && /Safari/.test(n.userAgent) && !/CriOS|FxiOS|EdgiOS|OPiOS|GSA|DuckDuckGo/.test(n.userAgent);
}

export class Title implements Screen {
  readonly el: HTMLElement;
  private readonly fuse = new Fuse('is-edge');
  private readonly nav: HTMLElement;
  private readonly pen = html('<i class="sb-word__pen"></i>');
  private lit = false;
  private booting = false;
  private progress = 0;

  constructor(private readonly ctx: Ctx) {
    this.el = html(`<section class="sb-screen sb-title" data-ui aria-label="Title">
      <i class="sb-title__night"></i><i class="sb-scrim"></i>
      <div class="sb-brand"><div class="sb-brand__nh">${neonHeatSvg()}</div><div class="sb-brand__word">${slowburnSvg()}</div></div>
      <button type="button" class="sb-start">Tap to start</button>
      <div class="sb-title__menu"></div>
      <aside class="sb-tip" hidden>${ICON.share}<span>For full screen: Share, then<br>Add to Home Screen</span><button type="button" aria-label="Dismiss">${ICON.close}</button></aside>
    </section>`);
    q(this.el, '.sb-brand__word').prepend(this.fuse.el);
    q(this.el, '.sb-word').appendChild(this.pen);
    this.nav = q(this.el, '.sb-title__menu');
    this.write(0);
    this.el.addEventListener('click', (e) => {
      if (this.booting || this.lit || (e.target as Element).closest('.sb-tip')) return;
      this.light();
    });
    q(this.el, '.sb-tip button').addEventListener('click', () => {
      q(this.el, '.sb-tip').hidden = true;
      remember('tip', 99);
    });
  }

  /** Loading before there is anything to look at. Once lit, the word stays lit for the rest of the session. */
  boot(): void {
    if (this.booting) return; // loading comes in stages; the player sees one
    this.booting = true;
    this.progress = this.lit ? 1 : 0;
    this.el.classList.add('is-boot');
    this.el.classList.remove('is-menu');
    this.fuse.set(0.985);
    this.write(this.progress);
  }
  /** Loading writes the word in cold glass, behind a travelling ember. Lighting it is the player's job. */
  load(f: number): void {
    this.progress = Math.max(this.progress, f);
    this.write(this.progress);
  }
  private write(f: number): void {
    const win = q(this.el, '.is-cold');
    win.style.transform = `translateX(${(f - 1) * 100}%)`;
    (win.firstElementChild as HTMLElement).style.transform = `translateX(calc(${1 - f} * (100% + 60 * var(--u))))`;
    this.pen.style.transform = `translateX(calc(${f} * 334 * var(--u)))`;
  }

  enter(): void {
    this.booting = false;
    this.el.classList.remove('is-boot');
    this.fuse.set(0.985);
    this.write(1);
    this.build();
    q(this.el, '.sb-start').textContent = this.ctx.device() === 'touch' ? 'Tap to start' : this.ctx.device() === 'pad' ? 'Press A to start' : 'Click to start';
    if (this.lit) this.el.classList.add('is-lit', 'is-menu');
    const seen = recall<number>('tip', 0);
    const tip = q(this.el, '.sb-tip');
    tip.hidden = !(wantsHomeScreen() && seen < 6);
    if (!tip.hidden) remember('tip', seen + 1);
  }

  private light(): void {
    this.lit = true;
    this.ctx.sound('start');
    this.el.classList.add('is-lit', 'is-lighting');
    window.setTimeout(() => this.el.classList.remove('is-lighting'), 950);
    window.setTimeout(() => {
      this.el.classList.add('is-menu');
      if (this.ctx.device() !== 'touch') this.nav.querySelector<HTMLElement>('.sb-item')?.focus({ preventScroll: true });
    }, 560);
  }
  /** Straight to the menu (coming back from a game, and labs). */
  skipIntro(): void {
    this.lit = true;
    this.el.classList.add('is-lit', 'is-menu');
  }

  private build(): void {
    const d = this.ctx.data;
    const unlocked = d.unlocked ?? ['lantern'];
    const at = unlocked[unlocked.length - 1] ?? 'lantern';
    const cleared = Object.keys(d.bests ?? {}).length > 0;
    const items = d.canContinue
      ? [{ id: 'continue', label: 'Continue', note: LEVELS[at].name, primary: true, pick: () => this.ctx.emit({ type: 'continue' }) }]
      : [{ id: 'play', label: 'Play', note: LEVELS.lantern.name, primary: true, pick: () => this.ctx.emit({ type: 'play', level: 'lantern', mode: 'story' }) }];
    this.nav.replaceChildren(menu(this.ctx, [
      ...items,
      { id: 'levels', label: 'Levels', pick: () => this.ctx.go('levels') },
      { id: 'heatwave', label: 'Heatwave', note: d.waves ? `Best: wave ${count(d.waves)}` : cleared ? 'Endless' : 'Clear a level to open', pick: () => {
        this.onHeatwave?.();
        this.ctx.go('levels');
      } },
      { id: 'settings', label: 'Settings', pick: () => this.ctx.go('settings') },
    ]));
  }
  onHeatwave: (() => void) | null = null;

  key(code: string): boolean {
    if (this.booting || this.lit) return false;
    if (code === 'Enter' || code === 'Space') {
      this.light();
      return true;
    }
    return false;
  }
}
