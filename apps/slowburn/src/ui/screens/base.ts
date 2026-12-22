/** What every screen shares: how it talks to the rest, and the menu whose items hang off the fuse. */
import type { ResultsData, ScreenId, Settings, UiAction, UpgradeCard, LevelId } from '../../core/contracts';
import { esc, html } from '../dom';

export interface ShowData {
  progress?: number;
  level?: LevelId;
  cards?: UpgradeCard[];
  results?: ResultsData;
  unlocked?: LevelId[];
  bests?: Partial<Record<LevelId, number>>;
  canContinue?: boolean;
  waves?: number;
}
export type UiSound = 'tap' | 'back' | 'start' | 'upgrade' | 'denied' | 'card' | 'tick';

export interface Ctx {
  /** Everything the game has told us so far (later calls add to it). */
  readonly data: ShowData;
  readonly settings: Settings;
  /** The device in the player's hands now. */
  device(): 'touch' | 'mouse' | 'pad';
  emit(a: UiAction): void;
  /** Move between screens the UI owns (levels, settings, credits, ending). */
  go(s: ScreenId): void;
  back(): void;
  sound(n: UiSound): void;
  /** Settings changed: apply, save and tell the game. */
  changed(final: boolean): void;
}
export interface Screen {
  readonly el: HTMLElement;
  enter?(): void;
  leave?(): void;
  /** Returns true if the key was used. */
  key?(code: string): boolean;
}

export interface Item {
  id: string;
  label: string;
  note?: string;
  primary?: boolean;
  /** Ask once more with this label before doing it. */
  confirm?: string;
  pick: () => void;
}

/** A plain list. The fuse reaches the item that is ready to go: the first by default, or whichever is under a finger or focus. */
export function menu(ctx: Ctx, items: Item[]): HTMLElement {
  const el = html(`<nav class="sb-menu">${items.map((i) => `<button type="button" class="sb-item${i.primary ? ' is-primary' : ''}" data-id="${i.id}"><i class="sb-item__fuse"></i><span>${esc(i.label)}</span><small>${esc(i.note ?? '')}</small></button>`).join('')}</nav>`);
  let armed: HTMLElement | null = null;
  const disarm = (): void => {
    if (!armed) return;
    const it = items.find((i) => i.id === armed!.dataset.id)!;
    armed.classList.remove('is-armed');
    armed.querySelector('span')!.textContent = it.label;
    armed = null;
  };
  el.addEventListener('click', (e) => {
    const b = (e.target as Element).closest<HTMLElement>('.sb-item');
    const it = items.find((i) => i.id === b?.dataset.id);
    if (!b || !it) return;
    if (it.confirm && armed !== b) {
      disarm();
      armed = b;
      b.classList.add('is-armed');
      b.querySelector('span')!.textContent = it.confirm;
      ctx.sound('tap');
      return;
    }
    disarm();
    ctx.sound(it.primary ? 'start' : 'tap');
    it.pick();
  });
  el.addEventListener('focusout', disarm);
  return el;
}

/** Back button and a title, top left. */
export function heading(ctx: Ctx, title: string, icon: string): HTMLElement {
  const el = html(`<header class="sb-head"><button type="button" class="sb-back" aria-label="Back">${icon}</button><h1>${esc(title)}</h1></header>`);
  el.querySelector('button')!.addEventListener('click', () => {
    ctx.sound('back');
    ctx.back();
  });
  return el;
}

export const pick = <T>(list: readonly T[], i: number): T => list[((i % list.length) + list.length) % list.length]!;
