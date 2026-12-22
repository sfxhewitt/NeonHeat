/** Keyboard, mouse and gamepad: the same intents from a desk. Presses are latched exactly like touch. */
import type { InputFrame } from '../core/contracts';
import { clamp01 } from '../core/math';
import content from '../../content/ui.json';

const M = content.input.mouse;
const P = content.input.pad;

const MOVE: Record<string, readonly [number, number]> = {
  KeyW: [0, 1], ArrowUp: [0, 1], KeyS: [0, -1], ArrowDown: [0, -1], KeyA: [-1, 0], ArrowLeft: [-1, 0], KeyD: [1, 0], ArrowRight: [1, 0],
};

export class Desk {
  sensitivity = 1;
  invertY = false;
  enabled = true;
  readonly keys = new Set<string>();
  /** Left mouse button is held on the game. */
  trigger = false;
  private yaw = 0;
  private pitch = 0;
  private lFire = false;
  private lSlow = false;
  private lJump = false;
  private lReload = false;
  private lNext = false;
  private lPause = false;
  private lSkip = false;
  private lSlot = 0;
  private wheelAt = -1e9;
  private readonly padWas: boolean[] = [];

  /* -------------------------------------------------------------- keyboard */
  /** Returns true when the game used the key, so the page should not. */
  keyDown(code: string, repeat = false): boolean {
    if (code === 'Enter' || code === 'NumpadEnter' || code === 'Space' || code === 'Escape') this.lSkip = this.lSkip || !repeat;
    if (!this.enabled) return false;
    if (repeat) return code in MOVE || code === 'Space';
    this.keys.add(code);
    switch (code) {
      case 'Space': this.lJump = true; return true;
      case 'KeyR': this.lReload = true; return true;
      case 'KeyQ': case 'Tab': this.lNext = true; return true;
      case 'Escape': case 'KeyP': this.lPause = true; return true;
      default:
    }
    const n = /^(?:Digit|Numpad)([1-5])$/.exec(code);
    if (n) this.lSlot = Number(n[1]);
    return n !== null || code in MOVE;
  }
  keyUp(code: string): void {
    this.keys.delete(code);
  }

  /* -------------------------------------------------------------- mouse */
  mouseDown(button: number): void {
    this.lSkip = true;
    if (!this.enabled) return;
    if (button === 0) this.trigger = this.lFire = true;
    else if (button === 2) this.lSlow = true;
    else if (button === 1) this.lNext = true;
  }
  mouseUp(button: number): void {
    if (button === 0) this.trigger = false;
  }
  mouseMove(dx: number, dy: number): void {
    if (!this.enabled) return;
    this.yaw += dx * M.gain * this.sensitivity;
    this.pitch += -dy * M.gain * M.pitch * this.sensitivity * (this.invertY ? -1 : 1);
  }
  wheel(now: number): void {
    if (!this.enabled || now - this.wheelAt < M.wheelMs) return;
    this.wheelAt = now;
    this.lNext = true;
  }
  /** Losing the pointer lock is how a browser reports Esc. */
  pause(): void {
    if (this.enabled) this.lPause = true;
  }

  release(): void {
    this.keys.clear();
    this.trigger = false;
    this.yaw = this.pitch = 0;
    this.lFire = this.lSlow = this.lJump = this.lReload = this.lNext = this.lPause = this.lSkip = false;
    this.lSlot = 0;
  }

  /* -------------------------------------------------------------- frame */
  sample(o: InputFrame): void {
    let x = 0;
    let y = 0;
    for (const k of this.keys) {
      const m = MOVE[k];
      if (m) {
        x += m[0];
        y += m[1];
      }
    }
    const l = Math.hypot(x, y);
    if (l > 0 && Math.hypot(o.moveX, o.moveY) < 0.01) {
      o.moveX = x / Math.max(1, l);
      o.moveY = y / Math.max(1, l);
    }
    o.lookYaw += this.yaw;
    o.lookPitch += this.pitch;
    this.yaw = this.pitch = 0;
    if (this.trigger || this.lFire) o.fire = true;
    if (this.lSlow) o.slowburn = true;
    if (this.lJump) o.jump = true;
    if (this.lReload) o.reload = true;
    if (this.lNext) o.nextWeapon = true;
    if (this.lPause) o.pause = true;
    if (this.lSkip) o.skip = true;
    if (this.lSlot > 0) o.slot = this.lSlot;
    this.lFire = this.lSlow = this.lJump = this.lReload = this.lNext = this.lPause = this.lSkip = false;
    this.lSlot = 0;
  }

  /** Reads the first live gamepad. Returns true if it was touched this frame. */
  samplePad(pad: { axes: readonly number[]; buttons: readonly { pressed: boolean; value: number }[] } | null, dt: number, o: InputFrame): boolean {
    if (!pad) return false;
    const btn = (i: number): boolean => pad.buttons[i]?.pressed ?? false;
    const edge = (i: number): boolean => {
      const d = btn(i);
      const was = this.padWas[i] ?? false;
      this.padWas[i] = d;
      return d && !was;
    };
    const lx = pad.axes[0] ?? 0;
    const ly = pad.axes[1] ?? 0;
    const rx = pad.axes[2] ?? 0;
    const ry = pad.axes[3] ?? 0;
    const move = stickAmount(lx, ly, 1.15);
    const look = stickAmount(rx, ry, P.curve);
    const fire = (pad.buttons[7]?.value ?? 0) > P.trigger;
    // Read every edge each frame, or a press while disabled would fire later.
    const slow = edge(4);
    const jump = edge(0);
    const next = edge(3);
    const reload = edge(2);
    const start = edge(9);
    const used = move > 0 || look > 0 || fire || slow || jump || next || reload || start;
    if (slow || jump || start) o.skip = true;
    if (!this.enabled) return used;
    if (move > 0) {
      const l = Math.hypot(lx, ly);
      o.moveX = (lx / l) * move;
      o.moveY = (-ly / l) * move;
    }
    if (look > 0) {
      const l = Math.hypot(rx, ry);
      o.lookYaw += (rx / l) * look * P.yaw * this.sensitivity * dt;
      o.lookPitch += (-ry / l) * look * P.pitch * this.sensitivity * dt * (this.invertY ? -1 : 1);
    }
    if (fire) o.fire = true;
    if (slow) o.slowburn = true;
    if (jump) o.jump = true;
    if (next) o.nextWeapon = true;
    if (reload) o.reload = true;
    if (start) o.pause = true;
    return used;
  }
}

/** Round dead zone, then a curve: 0..1. */
function stickAmount(x: number, y: number, curve: number): number {
  const l = Math.hypot(x, y);
  return l < P.dead ? 0 : Math.pow(clamp01((l - P.dead) / (0.96 - P.dead)), curve);
}
