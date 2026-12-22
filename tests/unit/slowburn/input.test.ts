import { afterAll, beforeAll, beforeEach, describe, expect, it } from 'vitest';
import type { InputFrame } from '../../../apps/slowburn/src/core/contracts';
import { Desk } from '../../../apps/slowburn/src/input/desk';
import { Gestures, lookGain } from '../../../apps/slowburn/src/input/gestures';
import { toApp, toClient } from '../../../apps/slowburn/src/input/screen';
import { Pops } from '../../../apps/slowburn/src/ui/pops';
import { DEFAULTS, parseSettings } from '../../../apps/slowburn/src/ui/settings';

const W = 956;
const H = 440;
const FRAME = 1000 / 60;

const empty = (): InputFrame => ({
  device: 'touch', moveX: 0, moveY: 0, lookYaw: 0, lookPitch: 0, fire: false, taps: [], paint: null, slowburn: false, jump: false, reload: false, nextWeapon: false, slot: 0, pause: false, skip: false,
});

/** A pair of hands and a clock. Buttons sit where the phone layout puts them. */
class Hands {
  readonly g = new Gestures();
  t = 1000;
  constructor() {
    this.g.width = W;
    this.g.height = H;
    this.g.setRegion('slowburn', 838, 345, 54, true, 1);
    this.g.setRegion('weapon', 850, 234, 32, true);
    this.g.setRegion('ammo', 795, 234, 24, true);
    this.g.setRegion('pause', 866, 26, 28, true);
    this.g.setSlots([{ slot: 1, x: 850, y: 120 }, { slot: 2, x: 790, y: 140 }, { slot: 4, x: 750, y: 190 }]);
  }
  down(id: number, x: number, y: number): void {
    this.g.down(id, x, y, this.t);
  }
  move(id: number, x: number, y: number): void {
    this.g.move(id, x, y, this.t);
  }
  up(id: number): void {
    this.g.up(id, this.t);
  }
  wait(ms: number): void {
    this.t += ms;
  }
  frame(ms = FRAME): InputFrame {
    this.t += ms;
    const f = empty();
    this.g.sample(ms / 1000, this.t, f);
    f.taps = f.taps.map((p) => ({ ...p }));
    f.paint = f.paint && { ...f.paint };
    return f;
  }
  /** Drags at a steady speed with 60 Hz events, then lets the smoothing finish. Returns the total turn. */
  swipe(id: number, x: number, y: number, dx: number, dy: number, ms: number, frameMs = FRAME): { yaw: number; pitch: number; first: number } {
    this.down(id, x, y);
    const n = Math.round(ms / FRAME);
    let yaw = 0;
    let pitch = 0;
    let first = -1;
    let owed = 0;
    for (let i = 1; i <= n; i++) {
      this.t += FRAME;
      this.move(id, x + (dx * i) / n, y + (dy * i) / n);
      owed += FRAME;
      while (owed >= frameMs - 1e-6) {
        const f = empty();
        this.g.sample(frameMs / 1000, this.t, f);
        yaw += f.lookYaw;
        pitch += f.lookPitch;
        if (first < 0 && f.lookYaw !== 0) first = i;
        owed -= frameMs;
      }
    }
    this.up(id);
    for (let i = 0; i < 60; i++) {
      const f = empty();
      this.g.sample(frameMs / 1000, (this.t += frameMs), f);
      yaw += f.lookYaw;
      pitch += f.lookPitch;
    }
    return { yaw, pitch, first };
  }
}
const ndc = (x: number, y: number): { x: number; y: number } => ({ x: (x / W) * 2 - 1, y: 1 - (y / H) * 2 });

let h: Hands;
beforeEach(() => {
  h = new Hands();
});

describe('floating stick', () => {
  it('appears under the thumb and answers within a few pixels', () => {
    h.down(1, 180, 300);
    expect(h.frame().moveY).toBe(0);
    expect(h.g.view.stick).toMatchObject({ active: true, x: 180, y: 300 });
    h.move(1, 180, 292); // 8 px up: already walking
    const f = h.frame();
    expect(f.moveY).toBeGreaterThan(0.1);
    expect(f.moveX).toBeCloseTo(0, 5);
    h.move(1, 180, 252); // 48 px: flat out before the rim
    expect(h.frame().moveY).toBeCloseTo(1, 5);
  });

  it('trails along past its rim, so turning back is instant', () => {
    h.down(1, 150, 300);
    h.move(1, 290, 300);
    expect(h.frame().moveX).toBeCloseTo(1, 5);
    expect(h.g.view.stick.x).toBeCloseTo(290 - 54, 3);
    h.move(1, 226, 300); // 64 px back from the far point is already left of the centre
    expect(h.frame().moveX).toBeLessThan(-0.1);
  });

  it('reaches full push even where the screen ends', () => {
    h.down(1, 40, 300);
    h.move(1, 6, 300);
    expect(h.frame().moveX).toBeCloseTo(-1, 5);
  });

  it('lets go when lifted or cancelled', () => {
    h.down(1, 180, 300);
    h.move(1, 180, 240);
    expect(h.frame().moveY).toBeGreaterThan(0.9);
    h.g.cancel(1);
    const f = h.frame();
    expect([f.moveX, f.moveY, h.g.view.stick.active]).toEqual([0, 0, false]);
  });

  it('is mirrored for left-handed players', () => {
    h.g.leftHanded = true;
    h.down(1, 700, 300);
    h.move(1, 700, 250);
    expect(h.frame().moveY).toBeGreaterThan(0.9);
    const { yaw } = h.swipe(2, 200, 200, 60, 0, 100);
    expect(yaw).toBeGreaterThan(0);
  });
});

describe('tap, drag or paint', () => {
  it('a quick still touch is a tap where it landed, on either side', () => {
    for (const [x, y] of [[600, 150], [200, 120]] as const) {
      h.down(1, x, y);
      h.wait(90);
      h.move(1, x + 3, y - 2);
      h.up(1);
      const f = h.frame();
      expect(f.taps).toHaveLength(1);
      expect(f.taps[0]!.x).toBeCloseTo(ndc(x, y).x, 6);
      expect(f.taps[0]!.y).toBeCloseTo(ndc(x, y).y, 6);
      expect(f.skip).toBe(true);
      expect(h.frame().taps).toHaveLength(0);
    }
  });

  it('too slow or too far is not a tap', () => {
    h.down(1, 600, 150);
    h.wait(240);
    h.up(1);
    expect(h.frame().taps).toHaveLength(0);
    h.down(1, 600, 150);
    h.wait(60);
    h.move(1, 630, 150);
    h.up(1);
    const f = h.frame();
    expect(f.taps).toHaveLength(0);
    expect(f.lookYaw).toBeGreaterThan(0);
    expect(f.skip).toBe(false);
  });

  it('a tap does not nudge the camera', () => {
    h.down(1, 600, 150);
    h.wait(30);
    h.move(1, 601.5, 151);
    let yaw = h.frame().lookYaw;
    h.wait(30);
    h.up(1);
    for (let i = 0; i < 10; i++) yaw += h.frame().lookYaw;
    expect(yaw).toBe(0);
  });

  it('landing on a foe shoots under the finger at once and follows it', () => {
    h.g.pick = (x) => x > 0.2 && x < 0.4;
    h.down(1, 620, 200);
    let f = h.frame();
    expect(f.paint!.x).toBeCloseTo(ndc(620, 200).x, 6);
    for (let i = 1; i <= 20; i++) {
      h.move(1, 620 + i * 6, 200 - i * 4);
      f = h.frame();
      expect(f.lookYaw).toBe(0);
    }
    // Well off the foe by now, and still firing under the finger.
    expect(f.paint!.x).toBeCloseTo(ndc(740, 120).x, 6);
    h.up(1);
    expect(h.frame().paint).toBeNull();
  });

  it('a look that crosses a foe stays a look', () => {
    h.g.pick = (x) => x > 0.4;
    h.down(1, 560, 200);
    let yaw = 0;
    for (let i = 1; i <= 20; i++) {
      h.move(1, 560 + i * 12, 200);
      const f = h.frame();
      expect(f.paint).toBeNull();
      yaw += f.lookYaw;
    }
    expect(yaw).toBeGreaterThan(0.5);
  });

  it('a flick that happens to start on someone turns the camera, with nothing lost', () => {
    const plain = h.swipe(1, 600, 200, 160, 0, 100).yaw;
    h.g.pick = () => true;
    const over = h.swipe(2, 600, 200, 160, 0, 100).yaw;
    expect(over).toBeGreaterThan(plain * 0.85);
  });

  it('a thumb that rests on a foe on the stick side shoots, until it moves', () => {
    h.g.pick = () => true;
    h.down(1, 200, 200);
    expect(h.frame().paint).toBeNull();
    h.wait(220);
    expect(h.frame().paint).not.toBeNull();
    h.move(1, 200, 150);
    const f = h.frame();
    expect(f.paint).toBeNull();
    expect(f.moveY).toBeGreaterThan(0.9);
  });

  it('a tap on a foe that comes and goes between two frames is still a shot', () => {
    h.g.pick = () => true;
    h.down(1, 620, 200);
    h.wait(12);
    h.up(1);
    expect(h.frame().taps).toHaveLength(1);
  });
});

describe('look', () => {
  it('right is right and up is up', () => {
    const a = h.swipe(1, 600, 220, 80, -40, 200);
    expect(a.yaw).toBeGreaterThan(0);
    expect(a.pitch).toBeGreaterThan(0);
    h.g.invertY = true;
    expect(h.swipe(2, 600, 220, 0, -40, 200).pitch).toBeLessThan(0);
  });

  it('hands over every pixel of a slow drag, however small the steps', () => {
    // 0.4 px a frame, far below a whole pixel and slower than the acceleration curve starts.
    const { yaw } = h.swipe(1, 600, 220, 24, 0, 1000);
    expect(yaw).toBeCloseTo(24 * lookGain(0), 5);
  });

  it('turns by the same amount at 30, 60 and 120 frames a second', () => {
    const at = [30, 60, 120].map((fps) => new Hands().swipe(1, 600, 220, 200, 0, 250, 1000 / fps).yaw);
    expect(at[0]! / at[1]!).toBeCloseTo(1, 2);
    expect(at[2]! / at[1]!).toBeCloseTo(1, 2);
  });

  it('is fine when slow and quick when fast', () => {
    const slow = h.swipe(1, 600, 220, 100, 0, 1000).yaw / 100;
    const fast = h.swipe(2, 600, 220, 230, 0, 120).yaw / 230;
    expect(fast / slow).toBeGreaterThan(2.4);
    // One comfortable swipe is about a quarter turn and a bit; two and a bit turn you right round.
    expect(fast * 230).toBeGreaterThan(1.4);
    expect(fast * 230).toBeLessThan(2.2);
  });

  it('responds in the frame the finger moves, also after a rest', () => {
    h.down(1, 600, 220);
    h.wait(500);
    h.frame();
    h.move(1, 616, 220);
    const f = h.frame();
    expect(f.lookYaw).toBeGreaterThan(16 * lookGain(400) * 0.5);
  });

  it('scales with sensitivity', () => {
    const one = h.swipe(1, 600, 220, 100, 0, 200).yaw;
    h.g.sensitivity = 2;
    expect(h.swipe(2, 600, 220, 100, 0, 200).yaw / one).toBeCloseTo(2, 3);
  });
});

describe('buttons', () => {
  it('a Slowburn press shorter than a frame counts once', () => {
    h.down(1, 838, 345);
    h.wait(3);
    h.up(1);
    expect(h.frame().slowburn).toBe(true);
    expect(h.frame().slowburn).toBe(false);
    expect(h.g.view.presses.slowburn).toBe(1);
  });

  it('pressing it with the stick pushed gives both in the same frame: a dive', () => {
    h.down(1, 180, 300);
    h.move(1, 130, 300);
    h.down(2, 838, 345);
    const f = h.frame();
    expect(f.slowburn).toBe(true);
    expect(f.moveX).toBeLessThan(-0.9);
  });

  it('the corner behind Slowburn belongs to it', () => {
    h.down(1, 946, 430);
    expect(h.frame().slowburn).toBe(true);
  });

  it('sliding off Slowburn aims without lifting', () => {
    const { yaw } = h.swipe(1, 838, 345, -120, 0, 200);
    expect(yaw).toBeLessThan(-0.2);
  });

  it('fires while FIRE is held, and once for a tap between frames', () => {
    h.g.setRegion('fire', 734, 352, 44, true);
    h.down(1, 734, 352);
    expect(h.frame().fire).toBe(true);
    expect(h.frame().fire).toBe(true);
    h.up(1);
    expect(h.frame().fire).toBe(false);
    h.down(1, 734, 352);
    h.up(1);
    expect(h.frame().fire).toBe(true);
    expect(h.frame().fire).toBe(false);
  });

  it('a tap on the gun is the next weapon; a drag from it is a look', () => {
    h.down(1, 850, 234);
    h.wait(80);
    h.up(1);
    const f = h.frame();
    expect(f.nextWeapon).toBe(true);
    expect(f.taps).toHaveLength(0);
    const s = h.swipe(2, 850, 234, -80, 0, 120);
    expect(s.yaw).toBeLessThan(-0.1);
    expect(h.frame().nextWeapon).toBe(false);
  });

  it('a long press opens the fan; slide and lift to pick', () => {
    h.down(1, 850, 234);
    h.frame();
    h.wait(300);
    h.frame();
    expect(h.g.view.fan.open).toBe(true);
    h.move(1, 752, 188);
    expect(h.g.view.fan.hover).toBe(4);
    h.up(1);
    const f = h.frame();
    expect(f.slot).toBe(4);
    expect(f.nextWeapon).toBe(false);
    expect(h.g.view.fan.open).toBe(false);
  });

  it('the fan waits for a second touch if the finger lifts without choosing', () => {
    h.down(1, 850, 234);
    h.wait(300);
    h.frame();
    h.up(1);
    expect(h.g.view.fan.open).toBe(true);
    h.down(2, 790, 140);
    h.wait(50);
    h.up(2);
    const f = h.frame();
    expect(f.slot).toBe(2);
    expect(f.taps).toHaveLength(0);
    expect(h.g.view.fan.open).toBe(false);
  });

  it('pause acts on lift, and not if the thumb was only passing', () => {
    h.down(1, 866, 26);
    expect(h.frame().pause).toBe(false);
    h.up(1);
    expect(h.frame().pause).toBe(true);
    h.down(1, 866, 26);
    h.move(1, 800, 60);
    h.up(1);
    expect(h.frame().pause).toBe(false);
  });
});

describe('many fingers', () => {
  it('stick, look, paint and Slowburn all work at once', () => {
    h.g.pick = (x, y) => x > 0 && x < 0.1 && y > 0;
    h.down(1, 180, 300); // stick
    h.down(2, 640, 300); // look
    h.down(3, 500, 150); // on a foe
    h.down(4, 838, 345); // Slowburn
    h.move(1, 180, 240);
    h.move(2, 670, 300);
    const f = h.frame();
    expect(f.moveY).toBeGreaterThan(0.9);
    expect(f.lookYaw).toBeGreaterThan(0);
    expect(f.paint).not.toBeNull();
    expect(f.slowburn).toBe(true);
    h.up(2);
    h.up(4);
    const g = h.frame();
    expect(g.moveY).toBeGreaterThan(0.9);
    expect(g.paint).not.toBeNull();
  });

  it('a second finger on the stick side can shoot and look', () => {
    h.down(1, 120, 320);
    h.move(1, 120, 270);
    h.frame();
    h.down(2, 330, 150);
    h.wait(60);
    h.up(2);
    const f = h.frame();
    expect(f.taps).toHaveLength(1);
    expect(f.moveY).toBeGreaterThan(0.9);
  });

  it('two fingers on two foes take turns', () => {
    h.g.pick = () => true;
    h.down(1, 560, 150);
    h.frame();
    h.down(2, 760, 150);
    const seen = new Set<number>();
    expect(h.frame().paint!.x).toBeCloseTo(ndc(760, 0).x, 5); // the newest first
    for (let i = 0; i < 40; i++) seen.add(Math.round(h.frame().paint!.x * 100));
    expect(seen.size).toBe(2);
    h.up(2);
    h.frame();
    expect(h.frame().paint!.x).toBeCloseTo(ndc(560, 0).x, 5);
  });
});

describe('interruptions', () => {
  it('a call or an app switch leaves nothing pressed, moving or firing', () => {
    h.g.pick = (x) => x > 0.5;
    h.g.setRegion('fire', 734, 352, 44, true);
    h.down(1, 180, 300);
    h.move(1, 180, 240);
    h.down(2, 734, 352);
    h.down(3, 800, 120);
    h.down(4, 838, 345);
    h.g.cancelAll();
    const f = h.frame();
    expect(f).toMatchObject({ moveX: 0, moveY: 0, fire: false, slowburn: false, paint: null, lookYaw: 0 });
    expect(h.g.count).toBe(0);
    expect(Object.values(h.g.view.down).some(Boolean)).toBe(false);
  });

  it('forgets a finger the system swallowed, and keeps the ones still there', () => {
    h.down(1, 180, 300);
    h.move(1, 180, 240);
    h.down(2, 700, 200);
    h.g.reconcile([181, 241], 1);
    expect(h.g.count).toBe(1);
    expect(h.frame().moveY).toBeGreaterThan(0.9);
  });

  it('does nothing while disabled, except say someone tapped', () => {
    h.g.enabled = false;
    h.down(1, 838, 345);
    h.wait(50);
    h.up(1);
    const f = h.frame();
    expect(f.slowburn).toBe(false);
    expect(f.taps).toHaveLength(0);
    expect(f.skip).toBe(true);
  });
});

describe('a phone locked to portrait', () => {
  it('maps the corners of the glass to the turned app and back', () => {
    const o = { x: 0, y: 0 };
    // 440 x 956 held on its side: the app's top left is the glass's top right.
    expect({ ...toApp(440, 0, 440, true, o) }).toEqual({ x: 0, y: 0 });
    expect({ ...toApp(440, 956, 440, true, o) }).toEqual({ x: 956, y: 0 });
    expect({ ...toApp(0, 956, 440, true, o) }).toEqual({ x: 956, y: 440 });
    toClient(838, 345, 440, true, o);
    expect({ ...toApp(o.x, o.y, 440, true, { x: 0, y: 0 }) }).toEqual({ x: 838, y: 345 });
    expect({ ...toApp(12, 34, 956, false, o) }).toEqual({ x: 12, y: 34 });
  });

  it('a push away from the player walks forward, whichever way the phone is locked', () => {
    const a = { x: 0, y: 0 };
    // Up in the app is towards the right edge of the portrait glass.
    toApp(140, 180, 440, true, a);
    h.down(1, a.x, a.y);
    toApp(190, 180, 440, true, a);
    h.move(1, a.x, a.y);
    const f = h.frame();
    expect(f.moveY).toBeGreaterThan(0.9);
    expect(Math.abs(f.moveX)).toBeLessThan(0.01);
  });
});

describe('desk', () => {
  it('latches a key pressed and released between frames', () => {
    const d = new Desk();
    d.keyDown('Space');
    d.keyUp('Space');
    d.keyDown('Digit3');
    d.keyUp('Digit3');
    const f = empty();
    d.sample(f);
    expect(f).toMatchObject({ jump: true, slowburn: false, slot: 3, skip: true });
    const g = empty();
    d.sample(g);
    expect(g).toMatchObject({ jump: false, slot: 0, skip: false });
  });

  it('right click is slow motion and nothing else, Space is jump and nothing else', () => {
    const d = new Desk();
    d.keyDown('KeyW');
    d.mouseDown(2);
    const f = empty();
    d.sample(f);
    expect(f).toMatchObject({ slowburn: true, jump: false, fire: false, moveY: 1 });
    d.keyDown('Space');
    const g = empty();
    d.sample(g);
    expect(g).toMatchObject({ slowburn: false, jump: true, moveY: 1 });
    // No second key for either.
    for (const k of ['ShiftLeft', 'ShiftRight', 'KeyF', 'KeyE', 'ControlLeft']) d.keyDown(k);
    const h2 = empty();
    d.sample(h2);
    expect(h2).toMatchObject({ slowburn: false, jump: false });
  });

  it('walks no faster on the diagonal, and stops dead on release', () => {
    const d = new Desk();
    d.keyDown('KeyW');
    d.keyDown('KeyD');
    const f = empty();
    d.sample(f);
    expect(Math.hypot(f.moveX, f.moveY)).toBeCloseTo(1, 6);
    d.release();
    const g = empty();
    d.sample(g);
    expect([g.moveX, g.moveY]).toEqual([0, 0]);
  });

  it('looks with the mouse, fires with the button and steps weapons once per notch', () => {
    const d = new Desk();
    d.mouseMove(100, -50);
    d.mouseDown(0);
    d.mouseUp(0);
    d.wheel(1000);
    const f = empty();
    d.sample(f);
    expect(f.lookYaw).toBeGreaterThan(0);
    expect(f.lookPitch).toBeGreaterThan(0);
    expect(f).toMatchObject({ fire: true, nextWeapon: true });
    d.wheel(1040);
    const g = empty();
    d.sample(g);
    expect(g).toMatchObject({ fire: false, nextWeapon: false });
  });

  it('reads a gamepad with a dead zone and one press per press', () => {
    const d = new Desk();
    const pad = (axes: number[], down: number[]): Parameters<Desk['samplePad']>[0] => ({ axes, buttons: Array.from({ length: 17 }, (_, i) => ({ pressed: down.includes(i), value: down.includes(i) ? 1 : 0 })) });
    let f = empty();
    expect(d.samplePad(pad([0.08, 0.05, 0, 0], []), 1 / 60, f)).toBe(false);
    expect(f.moveX).toBe(0);
    f = empty();
    expect(d.samplePad(pad([0, -1, 1, 0], [4, 7]), 1 / 60, f)).toBe(true);
    expect(f.moveY).toBeCloseTo(1, 5);
    expect(f.lookYaw).toBeGreaterThan(0);
    expect(f).toMatchObject({ slowburn: true, jump: false, fire: true });
    f = empty();
    d.samplePad(pad([0, 0, 0, 0], [4, 7, 0]), 1 / 60, f);
    expect(f).toMatchObject({ slowburn: false, jump: true, fire: true });
  });
});

describe('saved settings', () => {
  it('survives nothing, nonsense and old saves', () => {
    expect(parseSettings(null)).toEqual(DEFAULTS);
    expect(parseSettings('{oops')).toEqual(DEFAULTS);
    expect(parseSettings('[1,2]')).toEqual(DEFAULTS);
    const s = parseSettings(JSON.stringify({ sensitivity: 99, autoFire: 'yes', quality: 'ultra', leftHanded: true, volumes: { music: -3 } }));
    expect(s).toMatchObject({ sensitivity: 2.5, autoFire: DEFAULTS.autoFire, quality: 'auto', leftHanded: true, volumes: { ...DEFAULTS.volumes, music: 0 } });
  });
});

describe('call-outs', () => {
  /** Just enough page for the call-outs to write to. */
  class El {
    style: Record<string, string> = {};
    className = '';
    textContent = '';
    kids = new Map<string, El>();
    content = { firstElementChild: null as El | null };
    set innerHTML(_: string) {
      this.content.firstElementChild = new El();
    }
    querySelector(k: string): El {
      if (!this.kids.has(k)) this.kids.set(k, new El());
      return this.kids.get(k)!;
    }
    appendChild(): void {}
  }
  const g = globalThis as unknown as { document?: unknown };
  const before = g.document;
  beforeAll(() => void (g.document = { createElement: () => new El() }));
  afterAll(() => void (g.document = before));

  interface Seen { used: boolean; fly: number; w: number; hx: number; hy: number; kind: string; points: number }
  const make = (): { pops: Pops; up: () => Seen[]; paid: () => number } => {
    const pops = new Pops(new El() as unknown as HTMLElement);
    let paid = 0;
    pops.onPaid = (n) => void (paid += n);
    const list = (pops as unknown as { list: Seen[] }).list;
    return { pops, up: () => list.filter((q) => q.used && q.fly < 0), paid: () => paid };
  };
  const v = (x: number, y: number): never => ({ x, y, z: 0 }) as never;
  const KINDS = ['juggle', 'multi', 'bowled', 'throughglass', 'headshot', 'wallsplat', 'airborne'] as const;

  it('shows two at most, never on the reticle or its ring, however the camera swings, and pays every point', () => {
    const { pops, up, paid } = make();
    let t = 0;
    // The world slides and bobs, so things that happened at the side keep crossing the middle.
    pops.project = (p, o) => {
      o.x = p.x + 0.9 * Math.sin(t * 2.1);
      o.y = p.y + 0.5 * Math.sin(t * 1.3);
      return true;
    };
    let given = 0;
    let closest = Infinity;
    for (let i = 0; i < 3000; i++) {
      t += 1 / 60;
      if (i % 17 === 0 && i < 2800) {
        const k = KINDS[(i / 17) % KINDS.length]!;
        pops.add(k, k === 'throughglass' ? 'THROUGH THE GLASS' : 'WALLPAPERED', 50, v(((i * 37) % 100) / 60 - 0.8, ((i * 13) % 60) / 60 - 0.4));
        given += 50;
      }
      pops.update(1 / 60);
      expect(up().length).toBeLessThanOrEqual(2);
      for (const q of up()) {
        // Nearest corner or edge of the words to the middle; the ring's radius is 62.
        const near = Math.hypot(Math.max(0, Math.abs(q.hx - 478) - q.w / 2), Math.max(0, Math.abs(q.hy - 220) - 24));
        closest = Math.min(closest, near);
        const over = near < 60;
        expect(over, `${q.kind} at ${q.hx.toFixed()}, ${q.hy.toFixed()}`).toBe(false);
      }
    }
    expect(closest).toBeLessThan(90); // the camera really did carry some of them past the middle
    expect(up()).toHaveLength(0);
    expect(paid()).toBe(given);
    expect(pops.owed).toBe(0);
  });

  it('a run of the same thing is one call-out that adds up', () => {
    const { pops, up } = make();
    for (let k = 2; k <= 5; k++) {
      pops.add('juggle', `JUGGLE x${k}`, 20 * k, v(0.3, 0.3));
      for (let i = 0; i < 12; i++) pops.update(1 / 60);
    }
    expect(up()).toHaveLength(1);
    expect(up()[0]!.points).toBe(280);
  });
});
