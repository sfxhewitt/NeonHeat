/** A scripted fight: the same events the game would send, on the same bus, at sixty frames a second. Used live and offline. */
import { Vector3 } from 'three';
import type { EnemyType, EventBus, Surface, TimeState, WeaponId } from '../src/core/contracts';
import { damp, Rng } from '../src/core/math';
import type { SlowburnAudio } from '../src/audio';

const FEEL = { worldScale: 0.16, easeIn: 26, snapHold: 0.075, snapScale: 0.035, easeOut: 16 };

export class Fight {
  readonly time: TimeState = { real: 0, realDt: 0, world: 0, worldDt: 0, heroDt: 0, scale: 1, burn: 0 };
  private readonly rng = new Rng(77);
  private readonly cam = new Vector3(0, 1.7, -2.7);
  private readonly fwd = new Vector3(0, 0, 1);
  private phase: 'off' | 'on' | 'snap' = 'off';
  private snap = 0;
  private gun: WeaponId = 'twins';
  private cool = 0;
  private stack = 0;
  private foeCool = [0.3, 0.9, 1.4, 2.2];
  private step = 0;
  private id = 1;
  private readonly at = new Map<string, boolean>();
  level: 'lantern' | 'choir' | 'tower' | 'helipad' = 'lantern';
  intensity = 0.25;
  /** What the hero is doing: a list of [from, to, weapon] in seconds. */
  readonly plan: [number, number, WeaponId][] = [
    [4.6, 9.4, 'twins'], [10.5, 14.8, 'hornet'], [16.3, 21.5, 'loudhailer'], [23.6, 26.6, 'longshot'], [27.6, 33.6, 'twins'],
  ];

  constructor(private readonly bus: EventBus, private readonly audio: SlowburnAudio) {}

  private v(x: number, y: number, z: number): Vector3 {
    return new Vector3(x, y, z);
  }
  private spot(near = 5, far = 13): Vector3 {
    const a = this.rng.range(-0.9, 0.9), d = this.rng.range(near, far);
    return this.v(Math.sin(a) * d, this.rng.range(0.4, 1.8), Math.cos(a) * d);
  }
  private once(key: string, t: number, fn: () => void): void {
    if (this.time.real >= t && !this.at.get(key)) {
      this.at.set(key, true);
      fn();
    }
  }
  private burnOn(dive: boolean): void {
    this.phase = 'on';
    this.stack = 0;
    this.bus.emit('slowburn', { on: true, dive, pos: this.v(0, 1.2, 0) });
    if (dive) this.bus.emit('dive', { pos: this.v(0, 0.8, 0), dir: this.v(1, 0, 0) });
  }

  frame(dt: number): void {
    const t = this.time, b = this.bus, r = this.rng;
    // ---- the clock, as src/game/slowburn.ts runs it
    let target = 1, rate = FEEL.easeOut;
    if (this.phase === 'on') {
      target = FEEL.worldScale;
      rate = FEEL.easeIn;
    } else if (this.phase === 'snap') {
      target = FEEL.snapScale;
      rate = 60;
      this.snap -= dt;
      if (this.snap <= 0) {
        this.phase = 'off';
        const n = 3;
        for (let i = 0; i < n; i++) b.emit('launch', { id: i + 1, pos: this.spot(4, 8), dir: this.v(0, 0.3, 1), speed: r.range(9, 16), hits: 6 });
        b.emit('slowburn', { on: false, dive: false, pos: this.v(0, 1.2, 0) });
        this.at.set('splat', false);
        this.splatAt = t.real + 0.28;
      }
    }
    t.scale = damp(t.scale, target, rate, dt);
    t.burn = damp(t.burn, this.phase === 'off' ? 0 : 1, this.phase === 'off' ? 11 : 9, dt);
    if (t.burn < 0.002) t.burn = 0;
    t.real += dt;
    t.realDt = dt;
    t.worldDt = dt * t.scale;
    t.world += t.worldDt;
    t.heroDt = dt * (1 - 0.54 * t.burn);
    const now = t.real;
    const S: Surface[] = ['asphalt', 'metal', 'wood', 'concrete', 'metal', 'plastic'];

    // ---- the script
    this.once('start', 0, () => b.emit('levelStart', { id: this.level }));
    this.once('story', 1.2, () => b.emit('story', { speaker: 'LITANY', text: 'Evening.' }));
    this.once('enc', 4, () => {
      this.intensity = 0.8;
      b.emit('encounterStart', { id: 'row', title: 'Clear the row' });
      b.emit('gate', { id: 'g', open: false, pos: this.v(6, 1, 12) });
      for (let i = 0; i < 3; i++) b.emit('enemyAlert', { id: 10 + i, pos: this.spot(), faction: 'rustmouth' });
    });
    for (const [a, z, w] of this.plan) {
      if (now < a || now >= z) continue;
      if (this.gun !== w) {
        this.gun = w;
        b.emit('weaponSwitch', { weapon: w });
        this.cool = 0.25;
      }
      const rpm = { twins: 420, hornet: 900, loudhailer: 95, longshot: 60, shunt: 75 }[w];
      this.cool -= dt * (this.phase === 'on' ? 0.62 : 1);
      if (this.cool <= 0) {
        this.cool += 60 / rpm;
        // Bursts, as a thumb would do it.
        if (w === 'twins' && r.next() < 0.16) this.cool += 0.35;
        if (w === 'hornet' && r.next() < 0.10) this.cool += 0.3;
        b.emit('shot', { owner: 'hero', weapon: w, pos: this.v(0.2, 1.4, 0.4), dir: this.v(0, 0, 1) });
        const pellets = w === 'loudhailer' ? 9 : 1;
        for (let p = 0; p < pellets; p++) {
          if (r.next() < 0.6) {
            if (this.phase === 'on') this.stack++;
            b.emit('bulletActor', { id: 3, bone: 3, zone: r.next() < 0.14 ? 'head' : 'torso', pos: this.spot(5, 11), dir: this.v(0, 0, 1), damage: w === 'longshot' ? 170 : w === 'loudhailer' ? 17 : 30, killed: false, weapon: w, stack: this.phase === 'on' ? this.stack : 0, airborne: this.phase === 'on' });
          } else b.emit('bulletWorld', { pos: this.spot(6, 16), normal: this.v(0, 0.3, -1).normalize(), dir: this.v(r.range(-0.5, 0.5), 0, 1).normalize(), surface: r.pick(S), weapon: w, heroShot: true });
        }
      }
    }
    // ---- the other side
    if (now > 4.8 && now < 34) {
      const kinds: EnemyType[] = this.level === 'tower' ? ['gunner', 'gunner', 'heavy', 'sniper'] : this.level === 'helipad' ? ['drone', 'boss', 'drone', 'boss'] : ['gunner', 'gunner', 'shotgunner', 'rusher'];
      for (let i = 0; i < 4; i++) {
        this.foeCool[i]! -= t.worldDt;
        if (this.foeCool[i]! > 0) continue;
        const k = kinds[i]!;
        const burst = k === 'gunner' ? 0.11 : k === 'boss' ? 0.045 : 0;
        this.foeCool[i] = burst && r.next() < (k === 'boss' ? 0.94 : 0.75) ? burst : r.range(0.9, 2.4);
        const p = this.v([-6, 5, -3, 8][i]!, 1.4, [9, 11, 7, 14][i]!);
        b.emit('shot', { owner: 20 + i, weapon: k, pos: p, dir: this.v(0, 0, -1) });
        if (r.next() < 0.45) b.emit('bulletWorld', { pos: this.v(r.range(-4, 4), 1, r.range(-1, 3)), normal: this.v(0, 1, 0), dir: this.v(0, -0.3, -1).normalize(), surface: r.pick(S), weapon: k, heroShot: false });
        if (r.next() < 0.22) b.emit('nearMiss', { pos: this.v(r.range(-0.6, 0.6), 1.6, 0), dir: this.v(r.range(-0.3, 0.3), 0, -1).normalize() });
      }
    }
    // ---- feet
    if (this.phase !== 'on') {
      this.step += dt * 5.2;
      if (this.step > 1.75) {
        this.step = 0;
        b.emit('footstep', { pos: this.v(0, 0, 0), surface: this.level === 'tower' ? 'marble' : this.level === 'choir' ? 'wood' : 'asphalt', speed: 5.2, who: 'hero' });
      }
    }
    // ---- moments
    this.once('hurt1', 7.1, () => b.emit('heroHurt', { amount: 12, hp: 0.7, dir: this.v(0, 0, -1) }));
    for (const [i, k] of [6.2, 8.4, 12.2, 13.9, 17.1, 18.6, 20.1, 25.2, 29.4, 31.3].entries()) {
      this.once(`ko${i}`, k, () => {
        const p = this.spot(5, 10);
        b.emit('enemyDown', { id: 40 + i, type: 'gunner', faction: 'rustmouth', pos: p, weapon: this.gun, airborne: this.phase === 'on', left: 4 });
        b.emit('style', { kind: 'multi', label: '', points: 100, pos: p, count: 1 + (i % 5) });
        if (this.phase !== 'on') this.falls.push([now + 0.35, p, r.range(2.4, 4.4)]);
      });
    }
    this.once('crack', 5.6, () => b.emit('glassHit', { id: 'a', pos: this.v(3, 1.5, 6), dir: this.v(0, 0, 1), crack: 0.5 }));
    this.once('pane', 9.0, () => b.emit('glassBreak', { id: 'a', pos: this.v(3, 1.5, 6), dir: this.v(0, 0, 1), force: 9 }));
    this.once('burn1', 10, () => this.burnOn(true));
    this.once('neon', 12.8, () => b.emit('neonBreak', { id: 1, pos: this.v(-4, 3, 7), color: [1, 0, 1] }));
    this.once('snap1', 15, () => {
      this.phase = 'snap';
      this.snap = FEEL.snapHold;
    });
    this.once('slide', 11.5, () => b.emit('land', { pos: this.v(0, 0, 0), speed: 7, surface: 'asphalt', who: 'hero' }));
    this.once('boom', 20.6, () => b.emit('explosion', { pos: this.v(4, 1, 10), radius: 5, power: 1, kind: 'barrel' }));
    this.once('hurt2', 22.0, () => b.emit('heroHurt', { amount: 24, hp: 0.28, dir: this.v(0, 0, -1) }));
    this.once('burn2', 23, () => this.burnOn(false));
    this.once('shunt', 25.8, () => b.emit('explosion', { pos: this.v(-3, 1, 9), radius: 4.2, power: 1, kind: 'shunt' }));
    this.once('snap2', 27, () => {
      this.phase = 'snap';
      this.snap = FEEL.snapHold;
    });
    this.once('reload', 22.4, () => b.emit('reload', { weapon: 'loudhailer', phase: 'start' }));
    this.once('last', 34, () => {
      b.emit('enemyDown', { id: 60, type: 'gunner', faction: 'rustmouth', pos: this.v(2, 1, 7), weapon: 'twins', airborne: true, left: 0 });
      b.emit('encounterClear', { id: 'row', pos: this.v(2, 1, 7), lastId: 60 });
      this.phase = 'on'; // the slow look: nobody sends an event for this one
      this.intensity = 0.25;
    });
    this.once('snap3', 36.4, () => {
      this.phase = 'snap';
      this.snap = FEEL.snapHold;
    });
    this.once('health', 38, () => b.emit('pickup', { kind: 'health', pos: this.v(0, 0, 0) }));
    if (now >= this.splatAt && this.at.get('splat') === false) {
      this.at.set('splat', true);
      b.emit('bodyImpact', { id: 1, pos: this.spot(6, 11), normal: this.v(0, 0, -1), speed: 13, surface: 'wood' });
      b.emit('glassBreak', { id: 'big', pos: this.v(-4, 1.6, 9), dir: this.v(0, 0, 1), force: 14 });
      b.emit('propBreak', { index: 1, type: 'crate', pos: this.spot(5, 9), vel: this.v(0, 0, 3) });
      b.emit('style', { kind: 'throughglass', label: '', points: 120, pos: this.v(-4, 1, 9), count: 2 });
      this.falls.push([now + 0.4, this.spot(6, 11), 7], [now + 0.62, this.spot(6, 11), 3.4]);
    }
    for (let i = this.falls.length - 1; i >= 0; i--) {
      const f = this.falls[i]!;
      if (now < f[0]) continue;
      this.falls.splice(i, 1);
      b.emit('bodyImpact', { id: this.id++, pos: f[1], normal: this.v(0, 1, 0), speed: f[2], surface: 'asphalt' });
    }
    this.audio.music(this.level, this.intensity);
    this.audio.update(t, this.cam, this.fwd);
  }
  private splatAt = 1e9;
  private readonly falls: [number, Vector3, number][] = [];
}
