/**
 * Input: every device ends up in one InputFrame. This file only listens and forwards; the thinking is in gestures.ts
 * (touch) and desk.ts (keyboard, mouse, gamepad), which are plain logic and unit-tested.
 *
 * All touches in play land on one element that never goes away, and the on-screen buttons are areas here rather than
 * DOM buttons. So any mix of fingers works, and no press is lost because something on screen moved or was hidden.
 */
import type { InputApi, InputFrame } from '../core/contracts';
import { Desk } from './desk';
import { Gestures, type ButtonId, type TouchView } from './gestures';
import { haptic } from './haptics';
import { blockPageZoom } from './no-zoom';
import { appPoint, appSize } from './screen';

type Device = InputFrame['device'];

/** What the UI module uses beyond the contract. */
export interface SlowburnInput extends InputApi {
  readonly touch: TouchView & { lastDevice: Device };
  /** What the player has done since the start, whatever the device: the first-run hints watch these. */
  readonly did: { moved: number; turned: number; shots: number; touched: number; swaps: number };
  configure(o: { sensitivity: number; invertY: boolean; leftHanded: boolean }): void;
  /** Place an on-screen button (centre and hit radius in app pixels). */
  setRegion(id: ButtonId, x: number, y: number, r: number, on: boolean, corner?: number): void;
  setSlots(slots: { slot: number; x: number; y: number }[]): void;
  /** The app changed size or turned. */
  resize(): void;
  /** Playing with a mouse the browser has not handed over: it takes a click. */
  readonly loose: boolean;
  /** Ignore "skip" for a moment, so a player still tapping away does not skip a scene they have not seen start. */
  muteSkip(seconds: number): void;
}

const isUi = (t: EventTarget | null): boolean => t instanceof Element && t.closest('[data-ui]') !== null;

export function createInput(): SlowburnInput {
  const g = new Gestures();
  const desk = new Desk();
  const frame: InputFrame = {
    device: 'touch', moveX: 0, moveY: 0, lookYaw: 0, lookPitch: 0, fire: false, taps: [], paint: null, slowburn: false, jump: false, reload: false, nextWeapon: false, slot: 0, pause: false, skip: false,
  };
  const coarse = typeof matchMedia !== 'function' || matchMedia('(pointer: coarse)').matches;
  const touch = Object.assign(Object.create(null) as object, g.view, { lastDevice: (coarse ? 'touch' : 'mouse') as Device }) as TouchView & { lastDevice: Device };
  // `looking` is a plain value on the view, so read it through.
  Object.defineProperty(touch, 'looking', { get: () => g.view.looking });
  let el: HTMLElement | null = null;
  let locked = false;
  /** The browser has pointer lock at all. A refusal is never final: see `lock`. */
  let canLock = true;
  /** We let go of the pointer ourselves (a menu), so losing it is not the player pressing Esc. */
  let leaving = false;
  let tries = 0;
  let again: ReturnType<typeof setTimeout> | null = null;
  /** Fingers on the glass according to the last touch event (-1 until one arrives), and where they are. */
  let onGlass = -1;
  const glass = new Float32Array(24);
  const p = { x: 0, y: 0 };
  let mute = 0;
  const did = { moved: 0, turned: 0, shots: 0, touched: 0, swaps: 0 };

  g.onPress = (b) => haptic(b === 'slowburn' ? 0.8 : b === 'slot' ? 0.15 : 0.35);

  /** Take the pointer. Browsers refuse for a second or so after Esc, or until the next click: keep asking a few times. */
  const lock = (): void => {
    if (!el || locked || !canLock || !g.enabled || touch.lastDevice !== 'mouse') return;
    try {
      const r = el.requestPointerLock() as Promise<void> | undefined;
      r?.catch?.(refused);
    } catch {
      refused();
    }
  };
  const refused = (): void => {
    if (again || tries >= 4) return;
    tries++;
    again = setTimeout(() => {
      again = null;
      lock();
    }, 450);
  };
  /** A real click or key: the browser listens again. */
  const relock = (): void => {
    if (locked) return;
    tries = 0;
    lock();
  };

  const api: SlowburnInput = {
    touch,
    did,
    get pick() {
      return g.pick;
    },
    set pick(fn: (x: number, y: number) => boolean) {
      g.pick = fn;
    },
    configure(o) {
      g.sensitivity = desk.sensitivity = o.sensitivity;
      g.invertY = desk.invertY = o.invertY;
      if (g.leftHanded !== o.leftHanded) g.cancelAll();
      g.leftHanded = o.leftHanded;
    },
    setRegion: (id, x, y, r, on, corner) => g.setRegion(id, x, y, r, on, corner),
    setSlots: (s) => g.setSlots(s),
    get loose() {
      return canLock && !locked && g.enabled && touch.lastDevice === 'mouse';
    },
    muteSkip: (s) => void (mute = s),
    resize() {
      const s = appSize();
      if (s.width !== g.width || s.height !== g.height) g.cancelAll();
      g.width = s.width;
      g.height = s.height;
    },
    setEnabled(on) {
      if (on === g.enabled) return;
      g.enabled = desk.enabled = on;
      g.cancelAll();
      desk.release();
      if (on) relock();
      else if (locked) {
        leaving = true;
        document.exitPointerLock?.();
      }
    },
    sample(realDt) {
      const now = performance.now();
      // The system can swallow a lift (a call, an edge swipe): drop any finger that is no longer on the glass.
      if (onGlass >= 0 && g.count > onGlass) g.reconcile(glass, onGlass);
      const f = frame;
      f.moveX = f.moveY = f.lookYaw = f.lookPitch = f.slot = 0;
      f.fire = f.slowburn = f.jump = f.reload = f.nextWeapon = f.pause = f.skip = false;
      f.taps.length = 0;
      f.paint = null;
      g.sample(realDt, now, f);
      desk.sample(f);
      const pads = typeof navigator !== 'undefined' && typeof navigator.getGamepads === 'function' ? navigator.getGamepads() : null;
      if (pads) {
        for (const pad of pads) {
          if (!pad?.connected) continue;
          if (desk.samplePad(pad, realDt, f)) touch.lastDevice = 'pad';
          break;
        }
      }
      if (Math.hypot(f.moveX, f.moveY) > 0.5) did.moved += realDt;
      did.turned += Math.abs(f.lookYaw) + Math.abs(f.lookPitch);
      if (f.fire || f.paint || f.taps.length > 0) did.shots++;
      // On glass the lesson is touching someone; on a desk it is the trigger.
      if (f.paint || f.taps.length > 0 || (f.fire && touch.lastDevice !== 'touch')) did.touched++;
      if (f.nextWeapon || f.slot > 0) did.swaps++;
      if (mute > 0) {
        mute -= realDt;
        f.skip = false;
      }
      f.device = touch.lastDevice;
      return f;
    },
    attach(target) {
      el = target;
      el.style.touchAction = 'none';
      blockPageZoom();
      api.resize();
      window.addEventListener('resize', api.resize);
      const at = (e: PointerEvent): void => void appPoint(e.clientX, e.clientY, p);

      el.addEventListener('pointerdown', (e) => {
        if (isUi(e.target)) return;
        if (e.pointerType === 'mouse') {
          touch.lastDevice = 'mouse';
          const free = !locked && canLock && g.enabled;
          if (free) relock();
          // The click that takes the pointer is not a shot; slow motion still is slow motion.
          if (!free || e.button !== 0) desk.mouseDown(e.button);
          return;
        }
        touch.lastDevice = 'touch';
        at(e);
        g.down(e.pointerId, p.x, p.y, e.timeStamp);
      });
      window.addEventListener('pointermove', (e) => {
        if (e.pointerType === 'mouse') {
          // Looking never waits for the lock: without it the pointer still turns the camera until it meets the edge of the screen.
          if (!locked && !g.enabled) return;
          if (e.movementX !== 0 || e.movementY !== 0) {
            touch.lastDevice = 'mouse';
            desk.mouseMove(e.movementX, e.movementY);
          }
          return;
        }
        at(e);
        g.move(e.pointerId, p.x, p.y, e.timeStamp);
      }, { passive: true });
      window.addEventListener('pointerup', (e) => {
        if (e.pointerType === 'mouse') desk.mouseUp(e.button);
        else g.up(e.pointerId, e.timeStamp);
      });
      window.addEventListener('pointercancel', (e) => {
        if (e.pointerType === 'mouse') desk.mouseUp(0);
        else g.cancel(e.pointerId);
      });

      // Touch events are only here to stop Safari's own ideas (edge swipes, the magnifier, scrolling) and to count fingers.
      const count = (e: TouchEvent): void => {
        onGlass = Math.min(e.touches.length, glass.length / 2);
        for (let i = 0; i < onGlass; i++) {
          const t = e.touches[i]!;
          appPoint(t.clientX, t.clientY, p);
          glass[i * 2] = p.x;
          glass[i * 2 + 1] = p.y;
        }
      };
      const quiet = (e: TouchEvent): void => {
        count(e);
        if (e.cancelable && !isUi(e.target)) e.preventDefault();
      };
      el.addEventListener('touchstart', quiet, { passive: false });
      el.addEventListener('touchmove', quiet, { passive: false });
      window.addEventListener('touchend', count, { passive: true });
      window.addEventListener('touchcancel', count, { passive: true });
      for (const t of ['contextmenu', 'dragstart', 'selectstart']) el.addEventListener(t, (e) => void (isUi(e.target) || e.preventDefault()));

      // Calls, notifications, app switches: nobody keeps running because a thumb was on the glass.
      const drop = (): void => {
        g.cancelAll();
        desk.release();
      };
      window.addEventListener('blur', drop);
      window.addEventListener('pagehide', drop);
      document.addEventListener('visibilitychange', drop);

      window.addEventListener('keydown', (e) => {
        const t = e.target;
        if (e.metaKey || e.ctrlKey || e.altKey || (t instanceof HTMLElement && t.matches('input, select, textarea'))) return;
        if (desk.keyDown(e.code, e.repeat)) {
          touch.lastDevice = 'mouse';
          e.preventDefault();
          if (!e.repeat && e.code !== 'Escape' && e.code !== 'KeyP') relock();
        }
      });
      window.addEventListener('keyup', (e) => desk.keyUp(e.code));
      el.addEventListener('wheel', (e) => {
        if (!isUi(e.target)) desk.wheel(e.timeStamp);
      }, { passive: true });
      canLock = typeof el.requestPointerLock === 'function';
      document.addEventListener('pointerlockerror', refused);
      document.addEventListener('pointerlockchange', () => {
        const was = locked;
        locked = document.pointerLockElement === el;
        if (locked) tries = 0;
        if (was && !locked) {
          desk.release();
          // Let go by us and wanted again already: a quick menu. Otherwise it was Esc or another window.
          if (leaving) relock();
          else desk.pause();
        }
        leaving = false;
      });
    },
  };
  return api;
}
