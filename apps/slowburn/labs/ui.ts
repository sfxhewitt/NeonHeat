/**
 * UI and input on their own, over painted stand-in scenes.
 *   /labs/ui.html              playable: figures to touch, a small fight that answers the controls
 *   /labs/ui.html?still        frozen; drive it with __lab (see the bottom of this file)
 *   &bg=bright|dark|title  &phone (notch, corners, home bar)  &thumbs (where hands rest)  &hints (first run)
 */
import { Vector3 } from 'three';
import type { HudState, LevelId, ScreenId, WeaponId } from '../src/core/contracts';
import { createBus } from '../src/core/events';
import { Rng, clamp, clamp01, lerp } from '../src/core/math';
import { createInput } from '../src/input';
import { appSize, isRotated, toClient } from '../src/ui/screen';
import { createUi } from '../src/ui';

const params = new URLSearchParams(location.search);
const still = params.has('still');
const canvas = document.getElementById('game') as HTMLCanvasElement;
const app = document.getElementById('app') as HTMLElement;
const overlay = document.getElementById('overlay') as HTMLElement;
if (!params.has('hints')) localStorage.setItem('neonheat.slowburn.hints', JSON.stringify(['move', 'look', 'shoot', 'burn', 'juggle', 'dive', 'swap']));
else localStorage.removeItem('neonheat.slowburn.hints');

/* ------------------------------------------------------------------ painted scenes */
type Bg = 'dark' | 'bright' | 'title';
let bg = (params.get('bg') ?? 'dark') as Bg;
interface Foe { x: number; y: number; s: number; hue: string; vx: number; vy: number; spin: number; a: number; down: number; hp: number }
const foes: Foe[] = [];

function person(c: CanvasRenderingContext2D, x: number, y: number, h: number, coat: string, light: string, angle = 0): void {
  c.save();
  c.translate(x, y);
  c.rotate(angle);
  c.scale(h / 100, h / 100);
  c.fillStyle = coat;
  c.beginPath(); c.arc(0, -90, 7, 0, 7); c.fill();
  c.beginPath(); c.moveTo(-13, -80); c.lineTo(13, -80); c.lineTo(11, -46); c.lineTo(19, -6); c.lineTo(4, -10); c.lineTo(0, -40); c.lineTo(-5, -10); c.lineTo(-19, -4); c.lineTo(-11, -46); c.closePath(); c.fill();
  c.fillRect(-9, -12, 6, 12); c.fillRect(4, -12, 6, 12);
  c.strokeStyle = coat; c.lineWidth = 6; c.lineCap = 'round';
  c.beginPath(); c.moveTo(11, -76); c.lineTo(27, -66); c.lineTo(40, -70); c.moveTo(-11, -76); c.lineTo(-18, -58); c.lineTo(-4, -56); c.stroke();
  c.shadowColor = light; c.shadowBlur = 10; c.strokeStyle = light; c.lineWidth = 2;
  c.beginPath(); c.moveTo(-6, -77); c.lineTo(-6, -52); c.moveTo(-4, -92); c.lineTo(5, -92); c.stroke();
  c.restore();
}

function paint(): void {
  const { width: w, height: h } = appSize();
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  if (canvas.width !== Math.round(w * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
  const c = canvas.getContext('2d')!;
  c.setTransform((canvas.width / 956), 0, 0, canvas.height / 440, 0, 0);
  const r = new Rng(5);
  const grad = (x0: number, y0: number, x1: number, y1: number, ...s: [number, string][]): CanvasGradient => {
    const g = c.createLinearGradient(x0, y0, x1, y1);
    for (const [k, v] of s) g.addColorStop(k, v);
    return g;
  };
  c.filter = 'none';
  if (bg === 'bright') {
    // White marble, glass and shafts of light: the worst case for pale type.
    c.fillStyle = grad(0, 0, 0, 440, [0, '#cfd6e4'], [0.5, '#eef1f7'], [0.56, '#8d95a6'], [1, '#c3cad8']);
    c.fillRect(0, 0, 956, 440);
    for (let i = 0; i < 17; i++) { c.fillStyle = `rgba(255,255,255,${r.range(0.3, 0.95)})`; c.fillRect(i * 58 + 3, 0, 50, 92); c.fillRect(i * 58 + 3, 98, 50, 84); }
    c.fillStyle = 'rgba(40,46,60,.55)'; for (let i = 0; i <= 17; i++) c.fillRect(i * 58 - 1, 0, 3, 200); c.fillRect(0, 92, 956, 5); c.fillRect(0, 184, 956, 6);
    for (const x of [40, 250, 640, 850]) { c.fillStyle = grad(x, 0, x + 66, 0, [0, '#fafcff'], [0.25, '#4a5164'], [0.8, '#1d212e'], [1, '#6c7488']); c.fillRect(x, 0, 66, 262); }
    c.globalCompositeOperation = 'lighter';
    for (const x of [90, 330, 560]) { c.fillStyle = grad(x, 0, x + 260, 440, [0, 'rgba(255,255,255,.5)'], [1, 'rgba(210,225,255,.08)']); c.beginPath(); c.moveTo(x, 0); c.lineTo(x + 90, 0); c.lineTo(x + 370, 440); c.lineTo(x + 230, 440); c.fill(); }
    c.globalCompositeOperation = 'source-over';
    c.fillStyle = '#ff2338'; c.fillRect(454, 120, 44, 44); c.fillRect(360, 216, 230, 5);
    for (let i = 0; i < 26; i++) { c.fillStyle = r.next() < 0.5 ? 'rgba(20,24,34,.45)' : 'rgba(255,255,255,.7)'; const x = r.range(0, 956); const y = 262 + r.next() ** 1.4 * 180; const s = 8 + (y - 250) * 0.24; c.fillRect(x, y, s * 2.6, s * 0.42); }
  } else {
    c.fillStyle = grad(0, 0, 0, 440, [0, '#070814'], [0.52, '#15132c'], [0.6, '#0b0b1a'], [1, '#121126']);
    c.fillRect(0, 0, 956, 440);
    c.fillStyle = '#0a0a18'; c.beginPath(); c.moveTo(0, 0); c.lineTo(300, 90); c.lineTo(300, 250); c.lineTo(0, 400); c.fill(); c.beginPath(); c.moveTo(956, 0); c.lineTo(650, 80); c.lineTo(650, 250); c.lineTo(956, 390); c.fill();
    const lamp = (x: number, y: number, ww: number, hh: number, col: string, blur: number, a = 1): void => { c.save(); c.globalAlpha = a; c.shadowColor = col; c.shadowBlur = blur; c.fillStyle = col; c.fillRect(x, y, ww, hh); c.fillStyle = 'rgba(255,255,255,.55)'; c.fillRect(x + ww * 0.3, y + hh * 0.1, ww * 0.4, hh * 0.8); c.restore(); };
    c.globalCompositeOperation = 'lighter';
    lamp(120, 60, 9, 150, '#ff2bd6', 40); lamp(210, 95, 6, 104, '#2bf0ff', 30); lamp(786, 40, 10, 170, '#2bf0ff', 44); lamp(700, 96, 74, 14, '#ff8a2f', 34); lamp(330, 118, 60, 26, '#ff2bd6', 26, 0.7);
    for (let i = 0; i < 9; i++) { const x = 300 + i * 44; const y = 70 + Math.sin((i / 8) * Math.PI) * 34; const g = c.createRadialGradient(x, y, 1, x, y, 26); g.addColorStop(0, 'rgba(255,220,160,.95)'); g.addColorStop(0.3, 'rgba(255,140,50,.6)'); g.addColorStop(1, 'rgba(255,90,20,0)'); c.fillStyle = g; c.fillRect(x - 30, y - 30, 60, 60); }
    for (let i = 0; i < 34; i++) { const x = r.range(0, 956); const col = r.pick(['255,43,214', '43,240,255', '255,150,60']); c.fillStyle = grad(0, 270, 0, 440, [0, `rgba(${col},${r.range(0.05, 0.26)})`], [1, `rgba(${col},0)`]); c.fillRect(x, 262 + r.range(0, 50), r.range(6, 38), r.range(60, 180)); }
    c.strokeStyle = 'rgba(190,210,255,.16)'; c.lineWidth = 1; for (let i = 0; i < 170; i++) { const x = r.range(-20, 976); const y = r.range(-20, 440); c.beginPath(); c.moveTo(x, y); c.lineTo(x - 4, y + r.range(14, 34)); c.stroke(); }
    c.globalCompositeOperation = 'source-over';
  }
  const dark = bg === 'bright' ? '#12141d' : '#1a1a2b';
  if (bg === 'title') person(c, 620, 452, 372, '#e9ecf8', '#2bf0ff');
  else {
    for (const f of foes) person(c, f.x, f.y, f.s, dark, f.hue, f.a);
    person(c, 388, 470, 300, '#e6e9f6', '#2bf0ff');
  }
}

/* ------------------------------------------------------------------ a phone, and the hands holding it */
const deco = document.createElement('div');
deco.style.cssText = 'position:absolute;inset:0;pointer-events:none;z-index:9';
app.appendChild(deco);
function decorate(phone: boolean, thumbs: boolean): void {
  if (phone) {
    const s = document.documentElement.style;
    s.setProperty('--sim-l', '62px'); s.setProperty('--sim-r', isRotated() ? '34px' : '62px'); s.setProperty('--sim-b', isRotated() ? '0px' : '21px');
  }
  const { width: w, height: h } = appSize();
  const thumb = (x: number, y: number, bx: number, by: number): string => {
    // A capsule 17 mm wide at the pad and 22 mm at the knuckle, at 6.4 CSS px to the millimetre.
    const a = Math.atan2(by - y, bx - x);
    const nx = -Math.sin(a), ny = Math.cos(a), r0 = 54, r1 = 72;
    return `<path d="M${x + nx * r0} ${y + ny * r0}A${r0} ${r0} 0 0 1 ${x - nx * r0} ${y - ny * r0}L${bx - nx * r1} ${by - ny * r1}L${bx + nx * r1} ${by + ny * r1}Z" fill="rgba(255,190,160,.36)" stroke="rgba(255,210,190,.9)" stroke-width="1.5"/>`;
  };
  deco.innerHTML = `<svg width="${w}" height="${h}" style="position:absolute;inset:0">${thumbs ? thumb(186, h - 136, -40, h + 6) + thumb(w - 206, h - 138, w + 40, h + 6) : ''}
    ${phone ? `<path fill="#000" fill-rule="evenodd" d="M0 0H${w}V${h}H0ZM62 0A62 62 0 0 0 0 62V${h - 62}A62 62 0 0 0 62 ${h}H${w - 62}A62 62 0 0 0 ${w} ${h - 62}V62A62 62 0 0 0 ${w - 62} 0Z"/><rect x="14" y="${h / 2 - 63}" width="37" height="126" rx="18.5" fill="#000"/>${isRotated() ? `<rect x="${w - 13}" y="${h / 2 - 75}" width="5" height="150" rx="2.5" fill="rgba(255,255,255,.85)"/>` : `<rect x="${w / 2 - 165}" y="${h - 13}" width="330" height="5" rx="2.5" fill="rgba(255,255,255,.85)"/>`}` : ''}</svg>`;
}

/* ------------------------------------------------------------------ the modules */
const bus = createBus();
const input = createInput();
const ui = createUi();
const hud: HudState = {
  hp: 1, burn: 1, slowOn: false, weapon: 'twins', ammo: 24, reserve: -1, reloading: 0, owned: ['twins', 'hornet', 'loudhailer', 'longshot', 'shunt'], score: 12450, combo: 2.5, comboTime: 0.7, enemiesLeft: 5, heat: 2,
  objective: 'Clear the market', objectiveDir: null, reticle: { visible: true, spread: 0.1, onTarget: false }, boss: null, threats: [],
};
const v = new Vector3();
/** Stand-in camera: a "world" position is x, y in screen pixels at 956 x 440. */
const at = (x: number, y: number): Vector3 => v.set(x, y, 0);
const pop = (kind: 'juggle' | 'throughglass' | 'multi' | 'headshot' | 'bowled' | 'wallsplat' | 'lastdown' | 'airborne', label: string, points: number, x: number, y: number, count = 1): void => {
  hud.score += points;
  bus.emit('style', { kind, label, points, pos: at(x, y), count });
};
const SAVE = { canContinue: true, unlocked: ['lantern', 'choir', 'tower'] as LevelId[], bests: { lantern: 48210, choir: 61380 }, waves: 9 };
const CARDS = [
  { id: 'burn', name: 'Long Fuse', text: 'Slowburn lasts longer.', level: 1, max: 3 }, { id: 'force', name: 'Heavy Rounds', text: 'Everyone flies further.', level: 0, max: 3 },
  { id: 'nerves', name: 'Cold Nerves', text: 'Near misses fill your Slowburn.', level: 0, max: 2 },
];
const RESULTS = { level: 'lantern' as LevelId, title: 'Lantern Row', score: 48210, best: 48210, grade: 'A' as const, last: false, stats: [{ label: 'Knocked out', value: '37' }, { label: 'Longest throw', value: '14.2 m' }, { label: 'Best juggle', value: '9 hits' }, { label: 'Best combo', value: 'x6.5' }, { label: 'Time', value: '4:12' }] };
const DATA: Partial<Record<ScreenId, object>> = { title: SAVE, levels: SAVE, loading: { level: 'choir' }, pause: { level: 'lantern' }, upgrade: { cards: CARDS }, down: { waves: 0 }, results: { results: RESULTS } };

/** Freeze every CSS and script animation, then move them on by hand. */
function advance(sec: number): void {
  void overlay.offsetWidth;
  for (const a of document.getAnimations()) {
    if (a.playState === 'finished') continue;
    a.pause();
    const end = Number(a.effect?.getComputedTiming().endTime ?? 0);
    const t = Number(a.currentTime ?? 0) + sec * 1000;
    if (Number.isFinite(end) && t >= end) a.finish();
    else a.currentTime = t;
  }
}
function reseed(n = 3): void {
  foes.length = 0;
  const r = new Rng(11);
  for (let i = 0; i < n; i++) foes.push({ x: 520 + i * 92 + r.range(-10, 10), y: 296 + (i % 2) * 18, s: 116 + (i % 2) * 26, hue: bg === 'bright' ? '#ff3b4e' : '#e6ff2b', vx: 0, vy: 0, spin: 0, a: 0, down: 0, hp: 3 });
}

/** What the live loop has received so far: tests with real touches read this. */
const seen = { move: 0, yaw: 0, pitch: 0, taps: 0, paint: 0, slow: 0, dive: 0, next: 0, slot: 0, pause: 0, frames: 0 };
const lab = {
  ready: false, ui, input, bus, hud, foes, pop, at, seen,
  step(sec: number): void {
    const n = Math.max(1, Math.round(sec * 60));
    for (let i = 0; i < n; i++) { input.sample(1 / 60); ui.hud(hud, 1 / 60); }
    advance(sec);
  },
  render(): Promise<unknown> { paint(); advance(0); return Promise.all([...document.images].map((i) => i.decode().catch(() => undefined))); },
  bg(b: Bg): void { bg = b; reseed(); },
  thumbs(on: boolean): void { decorate(params.has('phone'), on); },
  /** Show a screen as it looks after `sec` seconds. */
  show(s: ScreenId, sec = 1.5, data: object = {}): void {
    if (s === 'loading') { ui.parts.title.skipIntro(); document.getElementById('overlay')!.dispatchEvent(new Event('lab')); }
    ui.show(s, { ...(DATA[s] ?? {}), ...data });
    for (let t = 0; t < sec; t += 0.1) advance(0.1);
    if (s === 'results') ui.parts.results.finish();
  },
  /** Real pointer events at app positions, whichever way the app is turned. */
  touch(type: 'down' | 'move' | 'up' | 'cancel', id: number, x: number, y: number): void {
    const p = toClient(x, y, window.innerWidth, isRotated(), { x: 0, y: 0 });
    const t = type === 'down' ? canvas : window;
    t.dispatchEvent(new PointerEvent(`pointer${type}`, { pointerId: id, pointerType: 'touch', clientX: p.x, clientY: p.y, bubbles: true, cancelable: true }));
  },
};
(window as unknown as { __lab: typeof lab }).__lab = lab;

async function start(): Promise<void> {
  await ui.init(overlay, input, bus);
  input.attach(app);
  ui.project = (p, o) => {
    o.x = (p.x / 956) * 2 - 1;
    o.y = 1 - (p.y / 440) * 2;
    return true;
  };
  input.pick = (x, y) => foes.some((f) => Math.abs(((x + 1) / 2) * 956 - f.x) < f.s * 0.24 && Math.abs(((1 - y) / 2) * 440 - (f.y - f.s / 2)) < f.s * 0.62);
  decorate(params.has('phone'), params.has('thumbs'));
  reseed();
  ui.parts.hud.hints.enabled = params.has('hints');
  ui.onAction((a) => {
    if (a.type === 'play' || a.type === 'continue') { ui.show('loading', { level: a.type === 'play' ? a.level : 'tower' }); let f = 0; const t = setInterval(() => { ui.setLoading((f += 0.06), ''); if (f >= 1) { clearInterval(t); ui.show('hud'); } }, 60); }
    if (a.type === 'resume' || a.type === 'retry' || a.type === 'restart' || a.type === 'upgrade') ui.show('hud');
    if (a.type === 'quit') ui.show('title', SAVE);
  });
  await new Promise((r) => requestAnimationFrame(r));
  ui.parts.hud.layout();
  lab.ready = true;
  if (still) return;
  if (params.has('play')) { bg = params.get('bg') === 'bright' ? 'bright' : 'dark'; ui.show('hud'); } else { bg = 'title'; ui.show('title', SAVE); }
  loop(performance.now());
}

/* ------------------------------------------------------------------ a toy fight, to feel the controls */
let last = 0;
let slow = 1;
let cam = 0;
function loop(now: number): void {
  requestAnimationFrame(loop);
  const dt = Math.min(0.05, last ? (now - last) / 1000 : 1 / 60);
  last = now;
  const f = input.sample(dt);
  const push = Math.hypot(f.moveX, f.moveY);
  seen.frames++; seen.move = Math.max(seen.move, push); seen.yaw += f.lookYaw; seen.pitch += f.lookPitch; seen.taps += f.taps.length; seen.paint += f.paint ? 1 : 0;
  seen.slow += f.slowburn ? 1 : 0; seen.dive += f.slowburn && push > 0.3 ? 1 : 0; seen.next += f.nextWeapon ? 1 : 0; seen.slot = f.slot || seen.slot; seen.pause += f.pause ? 1 : 0;
  if (ui.screen === 'hud') {
    if (f.pause) ui.show('pause', { level: 'lantern' });
    if (f.slowburn) { hud.slowOn = !hud.slowOn && hud.burn > 0.12; bus.emit('slowburn', { on: hud.slowOn, dive: Math.hypot(f.moveX, f.moveY) > 0.3, pos: at(0, 0) }); }
    if (f.nextWeapon) hud.weapon = hud.owned[(hud.owned.indexOf(hud.weapon) + 1) % hud.owned.length]!;
    if (f.slot) hud.weapon = (['twins', 'hornet', 'loudhailer', 'longshot', 'shunt'] as WeaponId[])[f.slot - 1]!;
    if (hud.slowOn && (hud.burn -= dt / 5.2) <= 0) hud.slowOn = false;
    if (!hud.slowOn) hud.burn = Math.min(1, hud.burn + dt * 0.12);
    slow = lerp(slow, hud.slowOn ? 0.16 : 1, 0.2);
    cam = f.lookYaw * 470;
    const shoot = (x: number, y: number): void => {
      for (const q of foes) {
        if (Math.abs(x - q.x) > q.s * 0.34 || Math.abs(y - (q.y - q.s / 2)) > q.s * 0.7) continue;
        bus.emit('bulletActor', { id: 1, bone: 3, zone: 'torso', pos: at(q.x, q.y), dir: v, damage: 30, killed: q.hp === 1, weapon: 'twins', stack: 1, airborne: q.down > 0 });
        if (--q.hp === 0) pop('multi', 'DOUBLE', 100, q.x, q.y - q.s);
        if (q.hp <= 0) { q.down += 1; q.vy = -170; q.vx += 60; q.spin = 3; if (q.down > 1) pop('juggle', `JUGGLE x${q.down}`, 20 * q.down, q.x, q.y - q.s, q.down); }
      }
    };
    for (const t of f.taps) shoot(((t.x + 1) / 2) * 956, ((1 - t.y) / 2) * 440);
    if (f.paint && now % 140 < 17) shoot(((f.paint.x + 1) / 2) * 956, ((1 - f.paint.y) / 2) * 440);
    for (const q of foes) {
      q.x = ((q.x - cam + 1156) % 1156 + 1156) % 1156;
      if (q.hp > 0) continue;
      q.vy += 420 * dt * slow; q.x += q.vx * dt * slow; q.y += q.vy * dt * slow; q.a += q.spin * dt * slow;
      if (q.y > 310) { q.y = 310; q.vy = q.vx = q.spin = 0; if (!hud.slowOn) { q.hp = 3; q.a = q.down = 0; } }
    }
    hud.reticle.onTarget = foes.some((q) => Math.abs(q.x - 478) < q.s * 0.2 && q.hp > 0);
    hud.reticle.spread = clamp01(hud.reticle.spread + (f.fire || f.paint ? dt * 3 : -dt * 2));
    hud.comboTime = clamp(hud.comboTime - dt * 0.2 * slow, 0, 1);
  }
  ui.hud(hud, dt);
  paint();
}
void start();
