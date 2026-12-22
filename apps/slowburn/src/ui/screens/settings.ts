/** Settings: twelve lines in two columns, everything live. Sliders are fuses too, so they look and drag like the rest. */
import content from '../../../content/ui.json';
import type { Settings } from '../../core/contracts';
import { clamp } from '../../core/math';
import { esc, html, q } from '../dom';
import { ICON } from '../icons';
import { appPoint } from '../screen';
import { heading, type Ctx, type Screen } from './base';

interface Row {
  label: string;
  note?: string;
  el: HTMLElement;
  sync(): void;
}
let uid = 0;

/** Pointer-driven rather than a native range input, so it also drags correctly when the app is drawn turned. */
function slider(ctx: Ctx, label: string, o: { min: number; max: number; step: number; get: () => number; set: (v: number) => void; show: (v: number) => string; mid?: number }): Row {
  const el = html(`<div class="sb-slider" role="slider" tabindex="0" aria-label="${esc(label)}"><i class="sb-slider__track"><i class="sb-slider__lit"></i>${o.mid !== undefined ? '<i class="sb-slider__mid"></i>' : ''}<i class="sb-slider__run"><i class="sb-slider__head"></i></i></i><output></output></div>`);
  const track = q(el, '.sb-slider__track');
  const lit = q(el, '.sb-slider__lit');
  const run = q(el, '.sb-slider__run');
  const out = q(el, 'output');
  // With a middle value, each half of the track covers its own half of the range (0.4 to 1 to 2.5 reads naturally).
  const toT = (v: number): number => (o.mid === undefined ? (v - o.min) / (o.max - o.min) : v <= o.mid ? ((v - o.min) / (o.mid - o.min)) * 0.5 : 0.5 + ((v - o.mid) / (o.max - o.mid)) * 0.5);
  const toV = (t: number): number => (o.mid === undefined ? o.min + t * (o.max - o.min) : t <= 0.5 ? o.min + t * 2 * (o.mid - o.min) : o.mid + (t - 0.5) * 2 * (o.max - o.mid));
  const sync = (): void => {
    const v = o.get();
    const t = clamp(toT(v), 0, 1);
    lit.style.transform = `scaleX(${t})`;
    run.style.transform = `translateX(${t * 100}%)`;
    out.textContent = o.show(v);
    el.setAttribute('aria-valuemin', String(o.min));
    el.setAttribute('aria-valuemax', String(o.max));
    el.setAttribute('aria-valuenow', String(v));
    el.setAttribute('aria-valuetext', o.show(v));
  };
  const put = (v: number, final: boolean): void => {
    const s = clamp(Math.round(v / o.step) * o.step, o.min, o.max);
    const was = o.get();
    o.set(Number(s.toFixed(3)));
    sync();
    if (o.get() !== was || final) ctx.changed(final);
  };
  let id: number | null = null;
  const at = (e: PointerEvent): number => {
    const x = appPoint(e.clientX, e.clientY).x;
    let left = 0;
    for (let n: HTMLElement | null = track; n; n = n.offsetParent as HTMLElement | null) left += n.offsetLeft - n.scrollLeft;
    return toV(clamp((x - left) / track.offsetWidth, 0, 1));
  };
  el.addEventListener('pointerdown', (e) => {
    id = e.pointerId;
    el.setPointerCapture(id);
    el.classList.add('is-down');
    put(at(e), false);
  });
  el.addEventListener('pointermove', (e) => {
    if (e.pointerId === id) put(at(e), false);
  });
  const end = (e: PointerEvent): void => {
    if (e.pointerId !== id) return;
    id = null;
    el.classList.remove('is-down');
    ctx.sound('tick');
    ctx.changed(true);
  };
  el.addEventListener('pointerup', end);
  el.addEventListener('pointercancel', end);
  el.addEventListener('keydown', (e) => {
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    e.stopPropagation();
    put(o.get() + d * o.step * (o.step < 0.05 ? 2 : 1), true);
  });
  return { label, el, sync };
}

function toggle(ctx: Ctx, label: string, get: () => boolean, set: (v: boolean) => void, note?: string): Row {
  const el = html(`<button type="button" class="sb-toggle" role="switch" aria-label="${esc(label)}"><i></i></button>`);
  const sync = (): void => {
    el.classList.toggle('is-on', get());
    el.setAttribute('aria-checked', String(get()));
  };
  el.addEventListener('click', () => {
    set(!get());
    sync();
    ctx.sound('tick');
    ctx.changed(true);
  });
  return { label, note, el, sync };
}

function choice<T extends string>(ctx: Ctx, label: string, opts: readonly (readonly [T, string])[], get: () => T, set: (v: T) => void): Row {
  const el = html(`<div class="sb-choice" role="radiogroup" aria-label="${esc(label)}">${opts.map(([v, l]) => `<button type="button" role="radio" data-v="${v}">${l}</button>`).join('')}</div>`);
  const sync = (): void =>
    el.querySelectorAll<HTMLElement>('button').forEach((b) => {
      b.classList.toggle('is-on', b.dataset.v === get());
      b.setAttribute('aria-checked', String(b.dataset.v === get()));
    });
  el.addEventListener('click', (e) => {
    const v = (e.target as Element).closest<HTMLElement>('[data-v]')?.dataset.v as T | undefined;
    if (!v) return;
    set(v);
    sync();
    ctx.sound('tick');
    ctx.changed(true);
  });
  return { label, el, sync };
}

export class SettingsScreen implements Screen {
  readonly el: HTMLElement;
  private readonly rows: Row[];
  constructor(ctx: Ctx) {
    const s: Settings = ctx.settings;
    const pct = (v: number): string => `${Math.round(v * 100)}`;
    this.rows = [
      slider(ctx, 'Look speed', { min: 0.4, max: 2.5, mid: 1, step: 0.05, get: () => s.sensitivity, set: (v) => void (s.sensitivity = v), show: (v) => `\u00d7${v.toFixed(2).replace(/0$/, '')}` }),
      toggle(ctx, 'Auto-fire', () => s.autoFire, (v) => void (s.autoFire = v), 'Shoots when the reticle rests on someone'),
      slider(ctx, 'Aim help', { min: 0, max: 1, step: 0.05, get: () => s.aimAssist, set: (v) => void (s.aimAssist = v), show: pct }),
      toggle(ctx, 'Invert look', () => s.invertY, (v) => void (s.invertY = v)),
      toggle(ctx, 'Left-handed', () => s.leftHanded, (v) => void (s.leftHanded = v), 'Swaps the two thumbs'),
      toggle(ctx, 'Haptics', () => s.haptics, (v) => void (s.haptics = v)),
      choice(ctx, 'Picture', [['auto', 'Auto'], ['low', 'Low'], ['mid', 'Mid'], ['high', 'High'], ['max', 'Max']] as const, () => s.quality, (v) => void (s.quality = v)),
      slider(ctx, 'Camera shake', { min: 0, max: 1, step: 0.05, get: () => s.shake, set: (v) => void (s.shake = v), show: pct }),
      toggle(ctx, 'Frame rate', () => s.showFps, (v) => void (s.showFps = v)),
      slider(ctx, 'Volume', { min: 0, max: 1, step: 0.05, get: () => s.volumes.master, set: (v) => void (s.volumes.master = v), show: pct }),
      slider(ctx, 'Music', { min: 0, max: 1, step: 0.05, get: () => s.volumes.music, set: (v) => void (s.volumes.music = v), show: pct }),
      slider(ctx, 'Effects', { min: 0, max: 1, step: 0.05, get: () => s.volumes.sfx, set: (v) => void (s.volumes.sfx = v), show: pct }),
    ];
    this.el = html('<section class="sb-screen sb-settings" data-ui role="dialog" aria-label="Settings"><i class="sb-solid"></i><div class="sb-rows" data-scroll><div></div><div></div></div></section>');
    const head = heading(ctx, 'Settings', ICON.back);
    const more = html('<button type="button" class="sb-more">Credits</button>');
    more.addEventListener('click', () => {
      ctx.sound('tap');
      ctx.go('credits');
    });
    head.appendChild(more);
    this.el.appendChild(head);
    const cols = this.el.querySelectorAll<HTMLElement>('.sb-rows > div');
    this.rows.forEach((r, i) => {
      const id = `sb-row-${uid++}`;
      const row = html(`<div class="sb-row"><label id="${id}">${esc(r.label)}${r.note ? `<small>${esc(r.note)}</small>` : ''}</label></div>`);
      row.appendChild(r.el);
      cols[i < 6 ? 0 : 1]!.appendChild(row);
      // A toggle's whole row is its target.
      if (r.el.classList.contains('sb-toggle')) row.addEventListener('click', (e) => {
        if (!(e.target as Element).closest('.sb-toggle')) r.el.click();
      });
    });
  }
  enter(): void {
    for (const r of this.rows) r.sync();
  }
}

export class Credits implements Screen {
  readonly el: HTMLElement;
  constructor(ctx: Ctx) {
    this.el = html(`<section class="sb-screen sb-credits" data-ui role="dialog" aria-label="Credits"><i class="sb-solid"></i><div class="sb-credits__body" data-scroll>
      <dl>${content.credits.map((c) => `<div><dt>${esc(c.what)}</dt><dd>${esc(c.who)}</dd></div>`).join('')}</dl><p>${esc(content.creditsNote)}</p></div></section>`);
    this.el.appendChild(heading(ctx, 'Credits', ICON.back));
  }
}
