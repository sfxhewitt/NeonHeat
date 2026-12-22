/**
 * The controls you see. They are only drawings: touches are recognised in src/input, which this file tells where each
 * button is. Everything sits where a resting thumb is not: the ring and the gun follow the edge of the glass.
 */
import type { HudState, WeaponId } from '../core/contracts';
import { clamp01, damp } from '../core/math';
import type { SlowburnInput } from '../input';
import content from '../../content/ui.json';
import weapons from '../../content/weapons.json';
import { Pen, html, n, q } from './dom';
import { WEAPON_ORDER, gunSvg } from './icons';

const H = content.hud;
const DEG = 180 / Math.PI;
const NAME = weapons as unknown as Record<WeaponId, { name: string; mag: number }>;

/** The band the fan of guns opens on: a slice of ring round the gun. */
const BAND = ((): string => {
  const at = (r: number, deg: number): string => `${(-Math.sin(deg / DEG) * r).toFixed(1)} ${(-Math.cos(deg / DEG) * r).toFixed(1)}`;
  return `<svg class="sb-fan__band" viewBox="-210 -210 420 420"><path d="M${at(104, -14)}A104 104 0 0 0 ${at(104, 128)}L${at(196, 124)}A196 196 0 0 1 ${at(196, -10)}Z"/><path class="rim" d="M${at(104, -14)}A104 104 0 0 0 ${at(104, 128)}"/></svg>`;
})();

/** Half a ring, drawn once; the meter turns two of these behind windows, so filling it never repaints. */
const half = (side: 'l' | 'r'): string => {
  const d = side === 'r' ? 'M0 -39A39 39 0 0 1 0 39' : 'M0 39A39 39 0 0 1 0 -39';
  return `<i class="sb-ring__half is-${side}"><i class="sb-ring__turn"><svg viewBox="-56 -56 112 112"><path class="halo" d="${d}"/><path class="core" d="${d}"/></svg></i></i>`;
};
/** A flame cut like the type: straight sides, clipped corners. */
const FLAME = 'M2 -19L11 -7 13.5 3 11 12.5 4.5 18H-4.5L-11 12.5 -13.5 4.5 -11 -3 -6.5 -8 -4 -1.5 1.5 -8.5Z';
const FLAME_IN = 'M0.8 2.5L6 9.5 4.4 15 1.6 18H-1.6L-4.6 15 -6 10.5 -3.4 6.6 -1.8 9Z';

export class Controls {
  readonly el: HTMLElement;
  /** Centre of the gun and of the Slowburn button in app pixels. */
  readonly gunAt = { x: 0, y: 0 };
  readonly slowAt = { x: 0, y: 0 };
  leftHanded = false;
  fireButton = false;
  private readonly slow: HTMLElement;
  private readonly turnR: Pen;
  private readonly turnL: Pen;
  private readonly head: Pen;
  private readonly glow: Pen;
  private readonly aim: Pen;
  private readonly wave: Pen;
  private readonly press: Pen;
  private readonly stick: Pen;
  private readonly knob: Pen;
  private readonly rim: Pen;
  private readonly gun: HTMLElement;
  private readonly guns = new Map<WeaponId, SVGElement>();
  private readonly ammo: HTMLElement;
  private readonly reserve: HTMLElement;
  private readonly name: HTMLElement;
  private readonly mag: Pen;
  private readonly magEl: HTMLElement;
  private readonly fan: HTMLElement;
  private readonly fire: HTMLElement;
  private readonly pause: HTMLElement;
  private readonly touchRing: Pen;
  private readonly ripple: Pen;
  private items: { slot: number; el: HTMLElement }[] = [];

  private burn = 1;
  private flags = '';
  private owned = '';
  private weapon: WeaponId | '' = '';
  private ammoShown = '';
  private reserveShown = '';
  private readonly magMax = new Map<WeaponId, number>();
  private nameT = 0;
  private waveT = 9;
  private pressed = 0;
  private denyT = 0;
  private rippleT = 9;
  private taps = 0;
  private fanWas = false;
  private hoverWas = 0;
  private device = '';
  private stickIn = 0;
  private paintIn = 0;
  private radius = 54;

  constructor(
    parent: HTMLElement,
    private readonly input: SlowburnInput,
  ) {
    this.el = html(`<div class="sb-ctl">
      <div class="sb-stick"><svg viewBox="-60 -60 120 120"><circle class="base" r="54"/></svg>
        <i class="sb-stick__rim"><svg viewBox="-60 -60 120 120"><path class="halo" d="M-27 -46.8A54 54 0 0 1 27 -46.8"/><path class="core" d="M-27 -46.8A54 54 0 0 1 27 -46.8"/></svg></i>
        <i class="sb-stick__knob"></i></div>
      <div class="sb-paint"><svg viewBox="-50 -50 100 100"><path d="M-9 -35L0 -44 9 -35M35 -9L44 0 35 9M9 35L0 44 -9 35M-35 9L-44 0 -35 -9"/></svg></div>
      <i class="sb-ripple"></i>
      <div class="sb-slow">
        <i class="sb-slow__glass"></i><i class="sb-slow__glow"></i><i class="sb-slow__wave"></i>
        <div class="sb-slow__in">
          <svg class="sb-slow__track" viewBox="-56 -56 112 112"><circle r="39"/></svg>
          <div class="sb-ring">${half('r')}${half('l')}<i class="sb-ring__arm"><i class="sb-ring__head"></i></i></div>
          <svg class="sb-slow__flame" viewBox="-24 -24 48 48"><path class="out" d="${FLAME}"/><path class="in" d="${FLAME_IN}"/></svg>
        </div>
        <i class="sb-slow__aim"><svg viewBox="0 0 20 12"><path d="M2 10L10 2 18 10"/></svg></i>
      </div>
      <div class="sb-gun"><b class="sb-gun__name"></b><div class="sb-gun__ammo"><b></b><small></small></div>
        <div class="sb-gun__pic">${WEAPON_ORDER.map((w) => gunSvg(w)).join('')}</div><i class="sb-gun__mag"><i></i></i></div>
      <div class="sb-fan"></div>
      <div class="sb-firebtn"><svg viewBox="-40 -40 80 80"><circle r="34"/><path d="M0 -20V-8M0 20V8M-20 0H-8M20 0H8"/></svg></div>
      <div class="sb-pausebtn"><i></i><i></i></div>
    </div>`);
    parent.appendChild(this.el);
    const el = this.el;
    this.slow = q(el, '.sb-slow');
    this.turnR = new Pen(q(el, '.sb-ring__half.is-r .sb-ring__turn'));
    this.turnL = new Pen(q(el, '.sb-ring__half.is-l .sb-ring__turn'));
    this.head = new Pen(q(el, '.sb-ring__arm'));
    this.glow = new Pen(q(el, '.sb-slow__glow'));
    this.aim = new Pen(q(el, '.sb-slow__aim'));
    this.wave = new Pen(q(el, '.sb-slow__wave'));
    this.press = new Pen(q(el, '.sb-slow__in'));
    this.stick = new Pen(q(el, '.sb-stick'));
    this.knob = new Pen(q(el, '.sb-stick__knob'));
    this.rim = new Pen(q(el, '.sb-stick__rim'));
    this.gun = q(el, '.sb-gun');
    el.querySelectorAll<SVGElement>('.sb-gun__pic svg').forEach((s, i) => this.guns.set(WEAPON_ORDER[i]!, s));
    this.ammo = q(el, '.sb-gun__ammo b');
    this.reserve = q(el, '.sb-gun__ammo small');
    this.name = q(el, '.sb-gun__name');
    this.magEl = q(el, '.sb-gun__mag');
    this.mag = new Pen(q(el, '.sb-gun__mag i'));
    this.fan = q(el, '.sb-fan');
    this.fire = q(el, '.sb-firebtn');
    this.pause = q(el, '.sb-pausebtn');
    this.touchRing = new Pen(q(el, '.sb-paint'));
    this.ripple = new Pen(q(el, '.sb-ripple'));
    this.wave.fade(0);
    this.ripple.fade(0);
    this.touchRing.fade(0);
    this.stick.fade(0);
  }

  /** Measure what the stylesheet placed and hand the hit areas to the input module. Call after any change of size or hand. */
  layout(): void {
    const at = (e: HTMLElement): { x: number; y: number; r: number } => ({ x: e.offsetLeft + e.offsetWidth / 2, y: e.offsetTop + e.offsetHeight / 2, r: e.offsetWidth / 2 });
    const s = at(this.slow);
    this.slowAt.x = s.x;
    this.slowAt.y = s.y;
    this.input.setRegion('slowburn', s.x, s.y, s.r + 13, true, this.leftHanded ? -1 : 1);
    const pic = q<HTMLElement>(this.gun, '.sb-gun__pic');
    const gx = this.gun.offsetLeft + pic.offsetLeft + pic.offsetWidth / 2;
    const gy = this.gun.offsetTop + pic.offsetTop + pic.offsetHeight / 2;
    this.gunAt.x = gx;
    this.gunAt.y = gy;
    this.input.setRegion('weapon', gx, gy, Math.max(34, pic.offsetWidth * 0.56), true);
    const am = this.ammo.parentElement!;
    this.input.setRegion('ammo', this.gun.offsetLeft + am.offsetLeft + am.offsetWidth / 2, this.gun.offsetTop + am.offsetTop + am.offsetHeight / 2, 26, true);
    const f = at(this.fire);
    this.input.setRegion('fire', f.x, f.y, f.r + 8, this.fireButton);
    const p = at(this.pause);
    this.input.setRegion('pause', p.x, p.y, Math.max(27, p.r), true);
    this.placeFan();
  }

  private placeFan(): void {
    const side = this.leftHanded ? -1 : 1;
    const r = Math.min(150, this.gunAt.y - 46);
    this.fan.style.transform = `translate(${n(this.gunAt.x)}px,${n(this.gunAt.y)}px)`;
    const slots: { slot: number; x: number; y: number }[] = [];
    this.items.forEach((it, i) => {
      const a = (4 + i * 27) / DEG;
      const x = -Math.sin(a) * r * side;
      const y = -Math.cos(a) * r;
      it.el.style.setProperty('--x', `${n(x)}px`);
      it.el.style.setProperty('--y', `${n(y)}px`);
      it.el.style.setProperty('--d', `${i * 16}ms`);
      slots.push({ slot: it.slot, x: this.gunAt.x + x, y: this.gunAt.y + y });
    });
    this.input.setSlots(slots);
  }

  private setOwned(list: readonly WeaponId[]): void {
    const key = list.join();
    if (key === this.owned) return;
    this.owned = key;
    this.fan.innerHTML = BAND;
    this.items = WEAPON_ORDER.filter((w) => list.includes(w)).map((w) => {
      const el = html(`<div class="sb-fan__item">${gunSvg(w)}<b>${NAME[w].name}</b></div>`);
      this.fan.appendChild(el);
      return { slot: WEAPON_ORDER.indexOf(w) + 1, el };
    });
    this.gun.classList.toggle('is-only', this.items.length < 2);
    this.placeFan();
  }

  /** Slowburn was pressed with nothing in the meter. */
  deny(): void {
    this.denyT = 0.3;
  }
  showName(): void {
    this.nameT = H.nameSeconds;
  }

  update(s: HudState, dt: number): void {
    const t = this.input.touch;
    if (t.lastDevice !== this.device) {
      this.device = t.lastDevice;
      this.el.dataset.device = this.device;
    }
    this.updateSlow(s, dt);
    this.updateGun(s, dt);
    this.updateFan(s);

    // The stick shows itself only under a thumb.
    const st = t.stick;
    this.stickIn = damp(this.stickIn, st.active ? 1 : 0, st.active ? 26 : 12, dt);
    if (this.stickIn < 0.01) this.stickIn = 0;
    this.stick.fade(this.stickIn);
    if (st.active) {
      this.stick.move(`translate3d(${n(st.x)}px,${n(st.y)}px,0)`);
      this.knob.move(`translate3d(${n(st.dx)}px,${n(st.dy)}px,0)`);
      const len = Math.hypot(st.dx, st.dy);
      this.rim.move(`rotate(${n(Math.atan2(st.dx, -st.dy) * DEG)}deg)`);
      this.rim.fade(clamp01((len - 8) / (this.radius * 0.7)));
    }

    // A ring wide enough to see round the finger that is shooting someone, and a ripple where a tap landed.
    this.paintIn = damp(this.paintIn, t.paint.on ? 1 : 0, t.paint.on ? 30 : 14, dt);
    if (this.paintIn < 0.01) this.paintIn = 0;
    this.touchRing.fade(this.paintIn);
    if (this.paintIn > 0) this.touchRing.move(`translate3d(${n(t.paint.x)}px,${n(t.paint.y)}px,0) scale(${n(1.35 - 0.35 * this.paintIn)})`);
    if (t.tap.n !== this.taps) {
      this.taps = t.tap.n;
      this.rippleT = 0;
    }
    if (this.rippleT < 0.3) {
      this.rippleT += dt;
      const k = clamp01(this.rippleT / 0.3);
      this.ripple.move(`translate3d(${n(t.tap.x)}px,${n(t.tap.y)}px,0) scale(${n(0.35 + 0.65 * (1 - (1 - k) ** 3))})`);
      this.ripple.fade((1 - k) * 0.8);
    }
  }

  private updateSlow(s: HudState, dt: number): void {
    const t = this.input.touch;
    // Burning is shown as it is; a refill sweeps in.
    this.burn = s.burn < this.burn ? s.burn : damp(this.burn, s.burn, 12, dt);
    if (Math.abs(this.burn - s.burn) < 0.002) this.burn = s.burn;
    const p = this.burn;
    this.turnR.move(`rotate(${n(-180 + Math.min(p, 0.5) * 360)}deg)`);
    this.turnL.move(`rotate(${n(-180 + Math.max(p - 0.5, 0) * 360)}deg)`);
    this.turnL.fade(p > 0.5 ? 1 : 0);
    this.head.move(`rotate(${n(p * 360)}deg)`);
    this.head.fade(p > 0.01 && p < 0.995 ? 1 : 0);
    this.denyT = Math.max(0, this.denyT - dt);
    const flags = `${s.slowOn ? 'is-on ' : ''}${s.burn >= 0.995 ? 'is-full ' : ''}${s.burn < H.burnReady && !s.slowOn ? 'is-out ' : ''}${this.denyT > 0 ? 'is-denied' : ''}`;
    if (flags !== this.flags) {
      this.flags = flags;
      this.slow.className = `sb-slow ${flags}`;
    }
    this.glow.fade(s.slowOn ? 1 : t.down.slowburn ? 0.7 : 0);
    if (t.presses.slowburn !== this.pressed) {
      this.pressed = t.presses.slowburn;
      this.waveT = 0;
    }
    if (this.waveT < 0.5) {
      this.waveT += dt;
      const k = clamp01(this.waveT / 0.5);
      this.wave.move(`scale(${n(0.9 + 1.1 * (1 - (1 - k) ** 3))})`);
      this.wave.fade((1 - k) ** 2);
    }
    const shake = this.denyT > 0 ? Math.sin(this.denyT * 62) * 5 * (this.denyT / 0.3) : 0;
    this.press.move(`translateX(${n(shake)}px) scale(${t.down.slowburn ? 0.93 : 1})`);
    // With the stick pushed the press will be a dive: an arrow on the rim says which way.
    const st = t.stick;
    const len = Math.hypot(st.dx, st.dy) / this.radius;
    const dive = st.active && len > H.diveStick && s.burn >= H.burnReady;
    this.aim.fade(dive ? clamp01((len - H.diveStick) * 4) : 0);
    if (dive) this.aim.move(`rotate(${n(Math.atan2(st.dx, -st.dy) * DEG)}deg)`);
  }

  private updateGun(s: HudState, dt: number): void {
    this.setOwned(s.owned);
    if (s.weapon !== this.weapon) {
      for (const [w, e] of this.guns) e.classList.toggle('is-on', w === s.weapon);
      if (this.weapon !== '') this.nameT = H.nameSeconds;
      this.weapon = s.weapon;
      this.name.textContent = NAME[s.weapon].name;
      this.ammoShown = '';
    }
    const max = Math.max(this.magMax.get(s.weapon) ?? NAME[s.weapon].mag, s.ammo);
    this.magMax.set(s.weapon, max);
    const a = String(s.ammo);
    if (a !== this.ammoShown) {
      this.ammoShown = a;
      this.ammo.textContent = a;
      this.magEl.style.setProperty('--n', String(max));
      this.magEl.classList.toggle('is-few', max <= 8);
      this.gun.classList.toggle('is-low', s.ammo <= Math.max(1, Math.floor(max * 0.2)));
    }
    const r = s.reserve < 0 ? '' : String(s.reserve);
    if (r !== this.reserveShown) {
      this.reserveShown = r;
      this.reserve.textContent = r;
    }
    this.mag.move(`scaleX(${n(s.reloading > 0 ? s.reloading : s.ammo / max)})`);
    if (this.nameT > 0) {
      this.nameT -= dt;
      this.gun.classList.add('is-named');
      if (this.nameT <= 0) this.gun.classList.remove('is-named');
    }
  }

  private updateFan(s: HudState): void {
    const f = this.input.touch.fan;
    if (f.open !== this.fanWas) {
      this.fanWas = f.open;
      this.fan.classList.toggle('is-open', f.open);
      this.gun.classList.toggle('is-fanned', f.open);
      this.el.parentElement!.classList.toggle('is-fan', f.open);
      this.hoverWas = -1;
    }
    if (f.open && f.hover !== this.hoverWas) {
      this.hoverWas = f.hover;
      const now = WEAPON_ORDER.indexOf(s.weapon) + 1;
      for (const it of this.items) {
        it.el.classList.toggle('is-hover', it.slot === f.hover);
        it.el.classList.toggle('is-now', it.slot === now);
      }
    }
  }
}
