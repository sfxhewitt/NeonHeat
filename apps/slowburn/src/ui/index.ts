/**
 * The UI module: one HUD, eleven screens and the few rules that tie them together. The game says what to show and hears
 * back through actions; moving between title, levels, settings, credits and the ending is the UI's own business.
 */
import './ui.css';
import type { EventBus, HudState, InputApi, ScreenId, UiAction, UiApi } from '../core/contracts';
import type { SlowburnInput } from '../input';
import { setHaptics } from '../input/haptics';
import { PadMenus, moveFocus } from './focus';
import { Hud } from './hud';
import type { Project } from './pops';
import type { Ctx, Screen, ShowData, UiSound } from './screens/base';
import { Levels } from './screens/levels';
import { Loading } from './screens/loading';
import { Down, Pause, Upgrade } from './screens/play';
import { Ending, Results } from './screens/results';
import { Credits, SettingsScreen } from './screens/settings';
import { Title } from './screens/title';
import { loadSettings, storeSettings } from './settings';

export type { UiSound } from './screens/base';

/** Two hooks beyond the contract. Both are optional: without them call-outs sit beside the reticle and menus are silent. */
export interface SlowburnUi extends UiApi {
  /** World position to NDC (-1..1, y up); false when it is behind the camera. Lets call-outs appear where things happen. */
  project: Project | null;
  /** Menu sounds: point it at AudioApi.ui. */
  sound: ((name: UiSound) => void) | null;
  /** For labs and tests. */
  readonly parts: { hud: Hud; title: Title; levels: Levels; results: Results };
}

const NAVIGABLE: ReadonlySet<ScreenId> = new Set(['levels', 'settings', 'credits']);
/** These arrive while someone is still tapping at the fight: they ignore fingers until they have been seen. */
const SUDDEN: ReadonlySet<ScreenId> = new Set(['upgrade', 'down', 'results']);
const SUDDEN_MS = 450;

export function createUi(): SlowburnUi {
  const settings = loadSettings();
  const data: ShowData = {};
  const handlers: ((a: UiAction) => void)[] = [];
  const screens = new Map<ScreenId, Screen>();
  const trail: ScreenId[] = [];
  let hud!: Hud;
  let title!: Title;
  let loading!: Loading;
  let levels!: Levels;
  let results!: Results;
  let input!: SlowburnInput;
  let root!: HTMLElement;
  let screen: ScreenId = 'loading';
  let live: Screen | null = null;
  /** Loading before anyone has chosen to play is the title's own burning fuse; afterwards it is a journey to a level. */
  let playing = false;
  let pads!: PadMenus;

  const emit = (a: UiAction): void => {
    if (a.type === 'play' || a.type === 'continue' || a.type === 'next' || a.type === 'restart' || a.type === 'retry') playing = true;
    if (a.type === 'quit') playing = false;
    for (const h of handlers) h(a);
  };

  const apply = (): void => {
    setHaptics(settings.haptics);
    input.configure(settings);
    hud.controls.leftHanded = settings.leftHanded;
    hud.controls.fireButton = !settings.autoFire;
    hud.showFps = settings.showFps;
    hud.el.classList.toggle('is-lefty', settings.leftHanded);
    hud.el.classList.toggle('is-manual', !settings.autoFire);
    hud.el.classList.toggle('has-fps', settings.showFps);
    hud.layout();
  };

  const swap = (s: ScreenId, next: Screen | null): void => {
    if (live !== next) {
      live?.leave?.();
      live?.el.classList.remove('is-on');
      if (live && document.activeElement instanceof HTMLElement && live.el.contains(document.activeElement)) document.activeElement.blur();
    }
    live = next;
    if (next && screen === 'hud' && SUDDEN.has(s)) {
      next.el.style.pointerEvents = 'none';
      window.setTimeout(() => (next.el.style.pointerEvents = ''), SUDDEN_MS);
    }
    next?.el.classList.add('is-on');
    screen = s;
    const play = s === 'hud';
    hud.el.classList.toggle('is-on', play);
    input.setEnabled(play);
    pads.run(!play);
    if (!play && next && input.touch.lastDevice !== 'touch') window.setTimeout(() => live === next && next.el.querySelector<HTMLElement>('.is-primary')?.focus({ preventScroll: true }), 80);
  };

  const open = (s: ScreenId): void => {
    if (s === 'hud') {
      if (screen === 'down') hud.revive();
      swap('hud', null);
      hud.layout();
      return;
    }
    if (s === 'loading') {
      if (playing) {
        loading.enter();
        swap('loading', loading);
      } else {
        title.boot();
        swap('loading', title);
      }
      return;
    }
    const next = screens.get(s);
    if (!next) return;
    next.enter?.();
    swap(s, next);
  };

  const ctx: Ctx = {
    data, settings, emit,
    device: () => input.touch.lastDevice,
    go(s) {
      trail.push(screen);
      open(s);
    },
    back() {
      const s = trail.pop();
      if (s) open(s);
    },
    sound: (n) => ui.sound?.(n),
    changed(final) {
      apply();
      if (final) storeSettings(settings);
      emit({ type: 'settings', settings });
    },
  };

  const press = (code: string): boolean => {
    if (screen === 'hud' || !live) return false;
    if (live.key?.(code)) return true;
    const dir = ({ ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right' } as const)[code];
    if (dir) {
      const on = document.activeElement;
      if (on instanceof HTMLElement && on.getAttribute('role') === 'slider' && (dir === 'left' || dir === 'right')) return false;
      moveFocus(live.el, dir);
      return true;
    }
    if (code === 'Escape' && NAVIGABLE.has(screen)) {
      ctx.sound('back');
      ctx.back();
      return true;
    }
    return false;
  };

  const ui: SlowburnUi = {
    project: null,
    sound: null,
    settings,
    get screen() {
      return screen;
    },
    get parts() {
      return { hud, title, levels, results };
    },
    async init(at: HTMLElement, i: InputApi, bus: EventBus) {
      root = at;
      input = i as SlowburnInput;
      root.classList.add('sb');
      hud = new Hud(root, input, bus);
      pads = new PadMenus((code) => {
        if (press(code)) return;
        const on = document.activeElement;
        if (!(on instanceof HTMLElement) || on === document.body) {
          if (code === 'Enter' && live) moveFocus(live.el, 'down');
        } else if (code === 'Enter') on.click();
        else if (on.getAttribute('role') === 'slider') on.dispatchEvent(new KeyboardEvent('keydown', { key: code, bubbles: false }));
      });
      title = new Title(ctx);
      loading = new Loading(ctx);
      levels = new Levels(ctx);
      results = new Results(ctx);
      title.onHeatwave = () => void (levels.mode = 'heatwave');
      const settingsScreen = new SettingsScreen(ctx);
      for (const [id, s] of [['title', title], ['levels', levels], ['pause', new Pause(ctx)], ['upgrade', new Upgrade(ctx)], ['down', new Down(ctx)], ['results', results], ['ending', new Ending(ctx)], ['settings', settingsScreen], ['credits', new Credits(ctx)]] as const) {
        screens.set(id, s);
        root.appendChild(s.el);
      }
      root.appendChild(loading.el);
      apply();

      new ResizeObserver(() => {
        input.resize();
        hud.layout();
      }).observe(root);
      window.addEventListener('keydown', (e) => {
        if (press(e.code)) e.preventDefault();
      });
      window.addEventListener('gamepadconnected', () => pads.run(screen !== 'hud'));
      // iOS only opens (and re-opens) sound from inside a real gesture, so every one is offered.
      const gesture = (): void => emit({ type: 'gesture' });
      for (const t of ['pointerup', 'touchend', 'click', 'keydown']) document.addEventListener(t, gesture, { capture: true, passive: true });

      if (document.fonts) {
        const faces = ['500 16px', '600 16px', '700 16px', 'italic 700 16px'].map((f) => document.fonts.load(`${f} "Chakra Petch"`));
        await Promise.race([Promise.allSettled(faces), new Promise((r) => setTimeout(r, 1500))]);
      }
      hud.layout();
    },
    show(s, d) {
      for (const [k, v] of Object.entries(d ?? {})) if (v !== undefined) (data as Record<string, unknown>)[k] = v;
      trail.length = 0;
      if (s === 'title') levels.mode = 'story';
      open(s);
    },
    setLoading(f) {
      if (live === title) title.load(f);
      else loading.set(f);
    },
    hud(s: HudState, dt: number) {
      if (screen !== 'hud') return;
      hud.project = ui.project;
      hud.update(s, dt);
    },
    onAction(fn) {
      handlers.push(fn);
      // Whoever listens first also learns the saved settings: volume and shake are right from the start.
      queueMicrotask(() => fn({ type: 'settings', settings }));
    },
  };
  return ui;
}
