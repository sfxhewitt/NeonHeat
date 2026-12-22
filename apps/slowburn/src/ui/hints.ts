/**
 * First run: one gesture at a time, shown by a ghost thumb at the moment it is useful, gone once done. Nothing stops for
 * it, and each is only ever taught until the player has done it (or ignored it twice).
 */
import type { EventBus, HudState } from '../core/contracts';
import type { SlowburnInput } from '../input';
import content from '../../content/ui.json';
import { html, q } from './dom';
import { recall, remember } from './settings';

const T = content.hints;
const ORDER = ['move', 'look', 'shoot', 'burn', 'juggle', 'dive', 'swap'] as const;
export type HintId = (typeof ORDER)[number];
/** A new name whenever the controls change, so everyone is shown the new ones once. */
const KEY = 'hints2';
/** Longest each stays up, in seconds. */
const STAY: Record<HintId, number> = { move: 9, look: 8, shoot: 7, burn: 6, juggle: 2.6, dive: 5, swap: 5 };

const THUMB = `<svg class="sb-thumb" viewBox="0 0 150 190" aria-hidden="true"><defs>
  <linearGradient id="sbThumbFill" x1=".2" y1="0" x2=".8" y2="1"><stop offset="0" stop-color="#f2f4ff" stop-opacity=".22"/><stop offset=".85" stop-color="#f2f4ff" stop-opacity="0"/></linearGradient>
  <linearGradient id="sbThumbLine" x1=".2" y1="0" x2=".8" y2="1"><stop offset=".1" stop-color="#f2f4ff" stop-opacity=".8"/><stop offset=".8" stop-color="#f2f4ff" stop-opacity="0"/></linearGradient></defs>
  <path d="M14 47C9 22 24 5 44 5C63 5 76 18 78 38C80 58 92 80 112 104L146 146L92 190L58 142C40 112 19 78 14 47Z" fill="url(#sbThumbFill)" stroke="url(#sbThumbLine)" stroke-width="2.4"/>
  <path d="M29 30C29 17 38 12 47 13C58 14 65 21 65 32C65 40 60 45 52 46C40 47 30 42 29 30Z" fill="none" stroke="url(#sbThumbLine)" stroke-width="1.8"/></svg>`;
const ghost = (cls: string): string => `<div class="sb-ghost ${cls}"><i class="sb-ghost__touch"></i><div class="sb-ghost__hand">${THUMB}</div></div>`;

export class Hints {
  readonly el = html(`<div class="sb-hints" aria-hidden="true">${ghost('is-left')}${ghost('is-right')}<p class="sb-hints__text"></p></div>`);
  private readonly text = q(this.el, '.sb-hints__text');
  private done = new Set<HintId>(recall<HintId[]>(KEY, []));
  private readonly ignored = new Map<HintId, number>();
  now: HintId | null = null;
  private t = 0;
  private gap = 0;
  private still = 0;
  private fight = 0;
  private airborne = 0;
  private diveAfter = 0;
  private free = 0;
  private asking = false;
  private from = { moved: 0, turned: 0, shots: 0, touched: 0, swaps: 0 };
  /** Off for labs and replays. */
  enabled = true;

  constructor(
    parent: HTMLElement,
    private readonly input: SlowburnInput,
    bus: EventBus,
  ) {
    parent.appendChild(this.el);
    bus.on('slowburn', (e) => void (e.on && this.finish('burn')));
    bus.on('dive', () => this.finish('dive'));
    bus.on('style', (e) => void (e.kind === 'juggle' && this.finish('juggle')));
    bus.on('enemyDown', () => {
      this.airborne = 1.1;
      if (this.now === 'shoot') this.finish('shoot'); // whatever they did, it worked
    });
    this.mark();
  }

  get complete(): boolean {
    return ORDER.every((h) => this.done.has(h));
  }
  /** Teach everything again. */
  reset(): void {
    this.done.clear();
    this.ignored.clear();
    remember(KEY, []);
    this.hide();
  }
  private mark(): void {
    Object.assign(this.from, this.input.did);
  }

  private finish(h: HintId): void {
    if (this.done.has(h)) return;
    this.done.add(h);
    remember(KEY, [...this.done]);
    if (this.now === h) this.hide();
  }
  hide(): void {
    this.now = null;
    this.gap = T.next;
    this.el.classList.remove('is-on'); // it fades where it is
    this.mark();
  }
  show(h: HintId): void {
    this.now = h;
    this.t = 0;
    const d = this.input.touch.lastDevice;
    this.text.textContent = T[h][d];
    this.el.className = `sb-hints is-on is-${h} is-${d}`;
    this.mark();
  }

  /** `calm`: the HUD is up, nothing cinematic is running. */
  update(s: HudState, dt: number, calm: boolean): void {
    if (!this.enabled) return;
    // The browser took the mouse back and wants a click before it hands it over.
    this.free = calm && this.input.loose ? this.free + dt : 0;
    if (this.free > 0.8) {
      if (this.now) this.hide();
      this.text.textContent = T.loose;
      this.el.className = 'sb-hints is-on is-loose is-mouse';
      this.asking = true;
      return;
    }
    if (this.asking) {
      this.asking = false;
      this.el.classList.remove('is-on');
    }
    if (this.complete) return;
    const did = this.input.did;
    if (did.moved - this.from.moved > 0.35) this.finish('move');
    if (did.turned - this.from.turned > 0.5) this.finish('look');
    if (this.now === 'shoot' && did.touched > this.from.touched) this.finish('shoot');
    if (this.now === 'swap' && did.swaps > this.from.swaps) this.finish('swap');
    this.fight = s.enemiesLeft > 0 ? this.fight + dt : 0;
    this.airborne = Math.max(0, this.airborne - dt);
    this.diveAfter = this.done.has('burn') && !s.slowOn ? this.diveAfter + dt : 0;

    if (this.now) {
      this.t += dt;
      if (!calm || (this.now === 'juggle' && !s.slowOn)) this.hide();
      else if (this.t > STAY[this.now]) {
        const h = this.now;
        const k = (this.ignored.get(h) ?? 0) + 1;
        this.ignored.set(h, k);
        if (k >= 2) this.finish(h);
        else this.hide();
      }
      return;
    }
    if (!calm) return;
    this.gap -= dt;
    this.still += dt;
    if (this.gap > 0) return;
    const want = (h: HintId): boolean => !this.done.has(h);
    if (want('shoot') && this.fight > 0.5) this.show('shoot');
    else if (want('juggle') && s.slowOn && this.airborne > 0) this.show('juggle');
    else if (want('burn') && !want('shoot') && this.fight > 2 && s.burn > 0.6) this.show('burn');
    else if (want('dive') && this.diveAfter > 5 && this.fight > 1.5 && s.burn > 0.5) this.show('dive');
    else if (this.fight === 0) {
      if (want('move') && this.still > T.idle) this.show('move');
      else if (want('look') && !want('move')) this.show('look');
      else if (want('swap') && s.owned.length > 1) this.show('swap');
    }
  }
}
