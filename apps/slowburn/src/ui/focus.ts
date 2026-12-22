/** Menus without a finger: arrow keys, a d-pad or a stick move the focus to whatever lies that way. */
import { isRotated } from './screen';

type Dir = 'left' | 'right' | 'up' | 'down';
const SELECTOR = 'button:not([disabled]), [role="slider"]';

/** An element's box in app pixels, also when the app is drawn turned. */
function box(e: Element): { x: number; y: number; w: number; h: number } {
  const r = e.getBoundingClientRect();
  return isRotated() ? { x: r.top, y: window.innerWidth - r.right, w: r.height, h: r.width } : { x: r.left, y: r.top, w: r.width, h: r.height };
}

export function moveFocus(root: HTMLElement, dir: Dir): void {
  const all = [...root.querySelectorAll<HTMLElement>(SELECTOR)].filter((e) => e.offsetParent !== null);
  if (all.length === 0) return;
  const now = document.activeElement instanceof HTMLElement && root.contains(document.activeElement) ? document.activeElement : null;
  if (!now) {
    (root.querySelector<HTMLElement>('.is-primary') ?? all[0]!).focus({ preventScroll: true });
    return;
  }
  const a = box(now);
  let best: HTMLElement | null = null;
  let bd = Infinity;
  for (const e of all) {
    if (e === now) continue;
    const b = box(e);
    const dx = b.x + b.w / 2 - (a.x + a.w / 2);
    const dy = b.y + b.h / 2 - (a.y + a.h / 2);
    const along = dir === 'right' ? dx : dir === 'left' ? -dx : dir === 'down' ? dy : -dy;
    if (along < 6) continue;
    const across = dir === 'left' || dir === 'right' ? Math.max(0, Math.abs(dy) - a.h / 2) : Math.max(0, Math.abs(dx) - a.w / 2);
    const d = along + across * 3;
    if (d < bd) {
      bd = d;
      best = e;
    }
  }
  best?.focus();
  best?.scrollIntoView({ block: 'nearest' });
}

/** Turns a gamepad into key presses for the menus. Runs only while one is connected and a menu is up. */
export class PadMenus {
  private raf = 0;
  private readonly was: boolean[] = [];
  private held = 0;
  constructor(private readonly press: (code: string) => void) {}

  run(on: boolean): void {
    cancelAnimationFrame(this.raf);
    if (!on || typeof navigator.getGamepads !== 'function' || !navigator.getGamepads().some(Boolean)) return;
    // Whatever is down as the menu opens does not count as a press in it.
    this.read(false);
    const loop = (): void => {
      this.read(true);
      this.raf = requestAnimationFrame(loop);
    };
    this.raf = requestAnimationFrame(loop);
  }

  private read(act: boolean): void {
    const pad = navigator.getGamepads().find((p) => p?.connected);
    if (!pad) return;
    const x = pad.axes[0] ?? 0;
    const y = pad.axes[1] ?? 0;
    const down = (i: number): boolean => pad.buttons[i]?.pressed ?? false;
    const now: [string, boolean][] = [
      ['ArrowUp', down(12) || y < -0.6], ['ArrowDown', down(13) || y > 0.6], ['ArrowLeft', down(14) || x < -0.6], ['ArrowRight', down(15) || x > 0.6], ['Enter', down(0)], ['Escape', down(1) || down(9)],
    ];
    this.held = now.slice(0, 4).some(([, d]) => d) ? this.held + 1 : 0;
    now.forEach(([code, d], i) => {
      const again = i < 4 && this.held > 24 && this.held % 7 === 0;
      if (act && d && (!this.was[i] || again)) this.press(code);
      this.was[i] = d;
    });
  }
}
