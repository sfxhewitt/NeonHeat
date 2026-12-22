/**
 * Touch as pure logic: fingers in, intents out. No DOM in here, so it runs in Node tests.
 *
 * One rule everywhere: touch a foe to shoot them; drag anywhere else on the right to look; the left thumb is a floating
 * stick. A finger gets its job when it lands and keeps it until it lifts, so nothing changes meaning under a thumb.
 */
import type { InputFrame } from '../core/contracts';
import { angleDelta, clamp, clamp01, lerp, smooth } from '../core/math';
import content from '../../content/ui.json';

const T = content.input;

export const BUTTONS = ['slowburn', 'weapon', 'fire', 'ammo', 'pause'] as const;
export type ButtonId = (typeof BUTTONS)[number];
type Role = 'idle' | 'stick' | 'look' | 'paint' | 'button';

interface Region {
  x: number;
  y: number;
  r: number;
  on: boolean;
  /** 1 or -1: also owns everything between itself and the bottom right (left) corner, where a thumb rolls to. */
  corner: number;
}
interface Slot {
  slot: number;
  x: number;
  y: number;
}
interface Finger {
  used: boolean;
  id: number;
  role: Role;
  button: ButtonId | null;
  /** Where and when it landed, where it is, and the furthest it has been from where it landed. */
  sx: number;
  sy: number;
  t0: number;
  x: number;
  y: number;
  t: number;
  far: number;
  /** Stick: the centre, which trails along when pulled past its rim. */
  ox: number;
  oy: number;
  /** Look: movement held back until we know this is not a tap, then handed over in full. */
  hx: number;
  hy: number;
  free: boolean;
  /** Fading sums of distance and time: their ratio is a steady speed, whatever the event rate. */
  dist: number;
  time: number;
  /** Landed on a foe. */
  foe: boolean;
  age: number;
}

/** What the UI draws the controls from. App pixels. */
export interface TouchView {
  readonly stick: { active: boolean; x: number; y: number; dx: number; dy: number };
  readonly down: Record<ButtonId, boolean>;
  /** Goes up by one on every press: the UI plays its press when this changes. */
  readonly presses: Record<ButtonId, number>;
  readonly fan: { open: boolean; hover: number };
  /** The finger that is shooting a foe, and the last quick tap. */
  readonly paint: { on: boolean; x: number; y: number };
  readonly tap: { n: number; x: number; y: number };
  readonly looking: boolean;
}

const finger = (): Finger => ({
  used: false, id: 0, role: 'idle', button: null, sx: 0, sy: 0, t0: 0, x: 0, y: 0, t: 0, far: 0, ox: 0, oy: 0, hx: 0, hy: 0, free: false, dist: 0, time: 0, foe: false, age: 0,
});
const each = <V>(v: V): Record<ButtonId, V> => ({ slowburn: v, weapon: v, fire: v, ammo: v, pause: v });

/** How far through the acceleration curve a finger speed (px/s) is, 0..1. */
export const lookPace = (speed: number): number => smooth((speed - T.look.slowAt) / (T.look.fastAt - T.look.slowAt));
/** Radians per pixel at a finger speed: fine when slow, a quarter turn in one swipe when fast. */
export const lookGain = (speed: number): number => lerp(T.look.slow, T.look.fast, lookPace(speed));

export class Gestures {
  width = 956;
  height = 440;
  leftHanded = false;
  sensitivity = 1;
  invertY = false;
  enabled = true;
  /** Is there a foe under this NDC point? */
  pick: (x: number, y: number) => boolean = () => false;
  /** A button went down (0..1 strength): for haptics. */
  onPress: ((b: ButtonId | 'slot') => void) | null = null;

  readonly view: TouchView = {
    stick: { active: false, x: 0, y: 0, dx: 0, dy: 0 }, down: each(false), presses: each(0), fan: { open: false, hover: 0 }, paint: { on: false, x: 0, y: 0 }, tap: { n: 0, x: 0, y: 0 }, looking: false,
  };

  private readonly fingers: Finger[] = Array.from({ length: 12 }, finger);
  private readonly regions: Record<ButtonId, Region> = {
    slowburn: { x: 0, y: 0, r: 0, on: false, corner: 0 }, weapon: { x: 0, y: 0, r: 0, on: false, corner: 0 }, fire: { x: 0, y: 0, r: 0, on: false, corner: 0 },
    ammo: { x: 0, y: 0, r: 0, on: false, corner: 0 }, pause: { x: 0, y: 0, r: 0, on: false, corner: 0 },
  };
  private slots: Slot[] = [];
  private fanUntil = 0;
  private serial = 0;
  // Look not yet handed out, and how gently to hand it out.
  private pendYaw = 0;
  private pendPitch = 0;
  private tau: number = T.look.smoothSlow;
  // Latches: a press that starts and ends between two frames still counts.
  private lSlow = false;
  private lNext = false;
  private lReload = false;
  private lPause = false;
  private lFire = false;
  private lSkip = false;
  private lSlot = 0;
  private tapCount = 0;
  private readonly tapPool = Array.from({ length: T.tap.max }, () => ({ x: 0, y: 0 }));
  private readonly paintOut = { x: 0, y: 0 };
  private swapT = 0;
  private swapId = -1;

  /* -------------------------------------------------------------- set-up */
  setRegion(id: ButtonId, x: number, y: number, r: number, on: boolean, corner = 0): void {
    const g = this.regions[id];
    g.x = x;
    g.y = y;
    g.r = r;
    g.on = on;
    g.corner = corner;
  }
  /** Where the fan of owned weapons opens. */
  setSlots(slots: Slot[]): void {
    this.slots = slots;
  }
  get slotCount(): number {
    return this.slots.length;
  }
  get count(): number {
    let n = 0;
    for (const f of this.fingers) if (f.used) n++;
    return n;
  }

  /* -------------------------------------------------------------- fingers */
  down(id: number, x: number, y: number, t: number): void {
    this.cancel(id);
    const f = this.fingers.find((q) => !q.used);
    if (!f) return;
    f.used = true;
    f.id = id;
    f.sx = f.x = f.ox = x;
    f.sy = f.y = f.oy = y;
    f.t0 = f.t = t;
    f.far = f.hx = f.hy = f.dist = f.time = 0;
    f.free = f.foe = false;
    f.button = null;
    f.role = 'idle';
    f.age = ++this.serial;
    if (!this.enabled) return;

    if (this.view.fan.open && !this.fingers.some((q) => q.used && q !== f && q.button === 'weapon')) {
      // The fan stayed open after a long press: this touch picks from it, or puts it away.
      const s = this.slotAt(x, y);
      this.closeFan();
      if (s > 0) {
        this.choose(s);
        return;
      }
    }
    const b = this.buttonAt(x, y);
    if (b) {
      f.role = 'button';
      f.button = b;
      this.view.down[b] = true;
      if (b === 'slowburn') this.lSlow = true;
      if (b === 'fire') this.lFire = true;
      if (b === 'slowburn' || b === 'fire') this.view.presses[b]++;
      this.onPress?.(b);
      return;
    }
    const zone = this.width * T.stick.zone;
    const left = this.leftHanded ? x > this.width - zone : x < zone;
    f.foe = this.pick(this.ndcX(x), this.ndcY(y));
    if (left && !this.fingers.some((q) => q.used && q.role === 'stick')) f.role = 'stick';
    else f.role = f.foe ? 'paint' : 'look';
  }

  move(id: number, x: number, y: number, t: number): void {
    const f = this.find(id);
    if (!f) return;
    const dx = x - f.x;
    const dy = y - f.y;
    // A still finger sends no events, so after a gap this movement is recent: do not dilute its speed.
    const dt = Math.max(0, (t - f.t) / 1000);
    const k = Math.exp(-dt / T.look.window);
    f.dist = f.dist * k + Math.hypot(dx, dy);
    f.time = f.time * k + clamp(dt, 0.001, T.look.gap);
    f.x = x;
    f.y = y;
    f.t = t;
    f.far = Math.max(f.far, Math.hypot(x - f.sx, y - f.sy));
    if (!this.enabled || f.role === 'idle') return;

    if (f.role === 'stick') {
      const lx = x - f.ox;
      const ly = y - f.oy;
      const len = Math.hypot(lx, ly);
      if (len > T.stick.radius) {
        f.ox = x - (lx / len) * T.stick.radius;
        f.oy = y - (ly / len) * T.stick.radius;
      }
      return;
    }
    if (f.role === 'paint') {
      // Someone's standing in the way of a swipe: a flick from the first instant is a look, not a shot.
      if (t - f.t0 < T.paint.flickMs && f.far > T.paint.flickPx) {
        f.role = 'look';
        f.free = true;
        this.turn(f, x - f.sx, y - f.sy);
      }
      return;
    }
    if (f.role === 'button') {
      if (f.button === 'slowburn' || f.button === 'fire') {
        // Press, then slide off to aim, without lifting.
        if (f.free) this.turn(f, dx, dy);
        else if (f.far > T.look.buttonSlop) f.free = true;
        return;
      }
      if (f.button === 'weapon' && this.view.fan.open) {
        const s = this.slotToward(x, y);
        if (s !== this.view.fan.hover) {
          (this.view.fan as { hover: number }).hover = s;
          if (s > 0) this.onPress?.('slot');
        }
        return;
      }
      if (f.far <= T.tap.px + 4) return;
      // Dragged off a small button: it was a look all along.
      this.view.down[f.button!] = false;
      f.button = null;
      f.role = 'look';
      f.free = true;
      this.turn(f, x - f.sx, y - f.sy);
      return;
    }
    f.hx += dx;
    f.hy += dy;
    if (!f.free && (f.far > T.look.slop || t - f.t0 > T.look.slopMs)) f.free = true;
    if (f.free) {
      this.turn(f, f.hx, f.hy);
      f.hx = f.hy = 0;
    }
  }

  up(id: number, t: number): void {
    const f = this.find(id);
    if (!f) return;
    const quick = t - f.t0 < T.tap.ms && f.far < T.tap.px;
    const role = f.role;
    const b = f.button;
    f.used = false;
    if (quick) this.lSkip = true;
    if (!this.enabled) return;
    if (role === 'button' && b) {
      this.view.down[b] = false;
      if (b === 'weapon') {
        if (this.view.fan.open) {
          if (this.view.fan.hover > 0) {
            this.choose(this.view.fan.hover);
            this.closeFan();
          } else this.fanUntil = t + T.fan.stay;
        } else {
          this.lNext = true;
          this.view.presses.weapon++;
        }
      } else if (b === 'pause') {
        this.lPause = true;
        this.view.presses.pause++;
      } else if (b === 'ammo' && quick) {
        this.lReload = true;
        this.view.presses.ammo++;
      }
      return;
    }
    if (role !== 'idle' && quick && this.tapCount < T.tap.max) {
      const p = this.tapPool[this.tapCount++]!;
      p.x = this.ndcX(f.sx);
      p.y = this.ndcY(f.sy);
      const v = this.view.tap;
      v.n++;
      v.x = f.sx;
      v.y = f.sy;
    }
  }

  /** The system took this finger away (a call, a swipe from the edge): let go of everything, shoot nothing. */
  cancel(id: number): void {
    const f = this.find(id);
    if (!f) return;
    f.used = false;
    if (f.button) {
      this.view.down[f.button] = false;
      if (f.button === 'weapon') this.closeFan();
    }
  }

  /** `at` holds the x, y of the `n` fingers really on the glass: forget any finger of ours that is not among them. */
  reconcile(at: ArrayLike<number>, n: number): void {
    for (const f of this.fingers) {
      if (!f.used) continue;
      let near = false;
      for (let i = 0; i < n && !near; i++) near = Math.hypot(at[i * 2]! - f.x, at[i * 2 + 1]! - f.y) < 48;
      if (!near) this.cancel(f.id);
    }
  }

  cancelAll(): void {
    for (const f of this.fingers) if (f.used) this.cancel(f.id);
    this.closeFan();
    this.pendYaw = this.pendPitch = 0;
    this.clearLatches();
  }

  private clearLatches(): void {
    this.lSlow = this.lNext = this.lReload = this.lPause = this.lFire = this.lSkip = false;
    this.lSlot = this.tapCount = 0;
  }

  /* -------------------------------------------------------------- frame */
  /** Adds everything since the last call to `o`. `now` is on the same clock as the event times, in ms. */
  sample(dt: number, now: number, o: InputFrame): void {
    const v = this.view as { looking: boolean } & TouchView;
    let stick: Finger | null = null;
    let looking = false;
    let paints = 0;
    let newest: Finger | null = null;
    let current: Finger | null = null;
    for (const f of this.fingers) {
      if (!f.used) continue;
      if (f.role === 'stick') stick = f;
      else if (f.role === 'look') looking = true;
      else if (f.role === 'button' && f.button === 'weapon' && !v.fan.open && now - f.t0 > T.fan.holdMs && f.far <= T.fan.slack && this.slots.length > 1) {
        (v.fan as { open: boolean }).open = true;
        this.fanUntil = Infinity;
        this.onPress?.('weapon');
      }
      // A thumb that lands on a foe on the stick side and stays put is shooting too; once it moves it is the stick.
      if (f.role === 'paint' || (f.role === 'stick' && f.foe && f.far < T.tap.px && now - f.t0 > T.tap.ms)) {
        paints++;
        if (!newest || f.age > newest.age) newest = f;
        if (f.id === this.swapId) current = f;
      }
    }
    v.looking = looking;
    if (v.fan.open && now > this.fanUntil) this.closeFan();

    const s = v.stick;
    s.active = stick !== null;
    if (stick) this.push(stick, o);
    else s.dx = s.dy = 0;

    // Two fingers on two foes take turns: both get shot.
    if (newest) {
      this.swapT += dt;
      if (!current || newest.age > this.swapAge) {
        current = newest;
        this.swapT = 0;
      } else if (paints > 1 && this.swapT >= T.paint.swap) {
        current = this.after(current, now);
        this.swapT = 0;
      }
      this.swapId = current.id;
      this.swapAge = newest.age;
      this.paintOut.x = this.ndcX(current.x);
      this.paintOut.y = this.ndcY(current.y);
      o.paint = this.paintOut;
      v.paint.x = current.x;
      v.paint.y = current.y;
    } else this.swapId = -1;
    v.paint.on = newest !== null;

    // Light smoothing that never loses anything: hand out a share of what is pending, whatever the frame rate.
    const k = dt > 0 ? 1 - Math.exp(-dt / this.tau) : 0;
    o.lookYaw += this.pendYaw * k;
    o.lookPitch += this.pendPitch * k;
    this.pendYaw -= this.pendYaw * k;
    this.pendPitch -= this.pendPitch * k;
    if (Math.abs(this.pendYaw) < 1e-6) this.pendYaw = 0;
    if (Math.abs(this.pendPitch) < 1e-6) this.pendPitch = 0;

    for (let i = 0; i < this.tapCount; i++) o.taps.push(this.tapPool[i]!);
    if (this.lFire || v.down.fire) o.fire = true;
    if (this.lSlow) o.slowburn = true;
    if (this.lReload) o.reload = true;
    if (this.lNext) o.nextWeapon = true;
    if (this.lSlot > 0) o.slot = this.lSlot;
    if (this.lPause) o.pause = true;
    if (this.lSkip) o.skip = true;
    this.clearLatches();
  }
  private swapAge = -1;

  /* -------------------------------------------------------------- inside */
  private find(id: number): Finger | null {
    for (const f of this.fingers) if (f.used && f.id === id) return f;
    return null;
  }
  private ndcX(x: number): number {
    return (x / this.width) * 2 - 1;
  }
  private ndcY(y: number): number {
    return 1 - (y / this.height) * 2;
  }

  private after(c: Finger, now: number): Finger {
    const n = this.fingers.length;
    const i = this.fingers.indexOf(c);
    for (let k = 1; k < n; k++) {
      const f = this.fingers[(i + k) % n]!;
      if (f.used && (f.role === 'paint' || (f.role === 'stick' && f.foe && f.far < T.tap.px && now - f.t0 > T.tap.ms))) return f;
    }
    return c;
  }

  private turn(f: Finger, dx: number, dy: number): void {
    const speed = f.time > 0 ? f.dist / f.time : 0;
    const g = lookGain(speed) * this.sensitivity;
    this.pendYaw += dx * g;
    this.pendPitch += -dy * g * T.look.pitch * (this.invertY ? -1 : 1);
    this.tau = lerp(T.look.smoothSlow, T.look.smoothFast, lookPace(speed));
  }

  /** Stick position to a push: small dead spot, quick to respond, full before the rim, and scaled down where the screen ends. */
  private push(f: Finger, o: InputFrame): void {
    const S = T.stick;
    const s = this.view.stick;
    const dx = f.x - f.ox;
    const dy = f.y - f.oy;
    const len = Math.hypot(dx, dy);
    s.x = f.ox;
    s.y = f.oy;
    s.dx = dx;
    s.dy = dy;
    if (len <= S.dead) return;
    const ux = dx / len;
    const uy = dy / len;
    const tx = ux > 1e-4 ? (this.width - f.ox) / ux : ux < -1e-4 ? f.ox / -ux : Infinity;
    const ty = uy > 1e-4 ? (this.height - f.oy) / uy : uy < -1e-4 ? f.oy / -uy : Infinity;
    const r = clamp(Math.min(tx, ty) - 5, S.minRadius, S.radius);
    const m = Math.pow(clamp01((len - S.dead) / (r * S.full - S.dead)), S.curve);
    if (m > Math.hypot(o.moveX, o.moveY)) {
      o.moveX = ux * m;
      o.moveY = -uy * m;
    }
  }

  private buttonAt(x: number, y: number): ButtonId | null {
    let best: ButtonId | null = null;
    let bd = 0;
    for (const id of BUTTONS) {
      const g = this.regions[id];
      if (!g.on) continue;
      const d = Math.hypot(x - g.x, y - g.y) - g.r;
      if (d < bd) {
        bd = d;
        best = id;
      }
    }
    if (best) return best;
    for (const id of BUTTONS) {
      const g = this.regions[id];
      if (g.on && g.corner !== 0 && (x - g.x) * g.corner > 0 && y > g.y - g.r * 0.35) return id;
    }
    return null;
  }

  /** A finger sliding from the gun picks by direction, so a short flick is enough. */
  private slotToward(x: number, y: number): number {
    const g = this.regions.weapon;
    if (Math.hypot(x - g.x, y - g.y) < T.fan.from) return 0;
    const a = Math.atan2(y - g.y, x - g.x);
    let best = 0;
    let bd = 0.6;
    for (const s of this.slots) {
      const d = Math.abs(angleDelta(a, Math.atan2(s.y - g.y, s.x - g.x)));
      if (d < bd) {
        bd = d;
        best = s.slot;
      }
    }
    return best;
  }

  private slotAt(x: number, y: number): number {
    let best = 0;
    let bd: number = T.fan.reach;
    for (const s of this.slots) {
      const d = Math.hypot(x - s.x, y - s.y);
      if (d < bd) {
        bd = d;
        best = s.slot;
      }
    }
    return best;
  }

  private choose(slot: number): void {
    this.lSlot = slot;
    this.onPress?.('slot');
  }

  private closeFan(): void {
    const f = this.view.fan as { open: boolean; hover: number };
    f.open = false;
    f.hover = 0;
  }
}
