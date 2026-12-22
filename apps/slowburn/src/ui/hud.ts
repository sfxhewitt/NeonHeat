/**
 * The HUD: light on glass, at the edges. Writes to the page only when a value changes, moves things with transforms and
 * opacity, and never reads layout during a frame.
 */
import type { EventBus, HudState, LevelId } from '../core/contracts';
import { clamp01, damp } from '../core/math';
import type { SlowburnInput } from '../input';
import { haptic } from '../input/haptics';
import content from '../../content/ui.json';
import { Call } from './call';
import { Controls } from './controls';
import { Fuse, Pen, count, html, n, nice, q } from './dom';
import { Hints } from './hints';
import { FACTION, LEVEL_FACTION, markSvg } from './icons';
import { Pops, type Project } from './pops';
import { Reticle } from './reticle';

const H = content.hud;
const DEG = 180 / Math.PI;
const FOES = 12;

interface Sniper {
  id: number;
  x: number;
  y: number;
  z: number;
  charge: number;
  ttl: number;
}

export class Hud {
  readonly el: HTMLElement;
  readonly controls: Controls;
  readonly pops: Pops;
  readonly hints: Hints;
  readonly call: Call;
  private readonly reticle: Reticle;
  private readonly score: HTMLElement;
  private readonly scoreBump: Pen;
  private readonly combo: HTMLElement;
  private readonly comboPen: Pen;
  private readonly comboNum: HTMLElement;
  private readonly comboFuse = new Fuse('is-combo');
  private readonly body: HTMLElement;
  private readonly bodyNow: Pen;
  private readonly bodyLag: Pen;
  private readonly bodyShake: Pen;
  private readonly heat: SVGElement[];
  private readonly foes: HTMLElement;
  private readonly pips: HTMLElement[] = [];
  private readonly more: HTMLElement;
  private readonly goal: HTMLElement;
  private readonly boss: HTMLElement;
  private readonly bossName: HTMLElement;
  private readonly bossNow: Pen;
  private readonly bossLag: Pen;
  private readonly threats: { pen: Pen; shown: number }[] = [];
  private readonly way: Pen;
  private readonly snipe: { el: HTMLElement; pen: Pen; a: Pen; b: Pen };
  private readonly fps: HTMLElement;

  width = 956;
  height = 440;
  project: Project | null = null;
  showFps = false;
  private shown = 0;
  private paidAt = 9;
  private scoreText = '';
  private scoreWait = 0;
  private comboWas = 1;
  private comboT = 9;
  private hpWas = -1;
  private hpLag = 1;
  private hpCalm = 9;
  private heatWas = -1;
  private leftWas = -1;
  private goalWas = '';
  private goalT = 0;
  private bossWas = '';
  private bossLagV = 1;
  private slowWas = false;
  private cineWas = false;
  private wayIn = 0;
  private wayA = 0;
  private hits = { hit: false, head: false, kill: false };
  private readonly snipers: Sniper[] = [];
  private readonly at = { x: 0, y: 0 };
  private fpsT = 0;
  private fpsN = 0;
  private time = 0;
  private ammo = 1;

  constructor(parent: HTMLElement, input: SlowburnInput, bus: EventBus) {
    const chev = '<svg viewBox="0 0 18 13" aria-hidden="true"><path d="M2 11L9 3l7 8"/></svg>';
    const arrow = '<svg viewBox="-12 -10 24 20" aria-hidden="true"><path class="halo" d="M-8 5L0 -5 8 5"/><path class="core" d="M-8 5L0 -5 8 5"/></svg>';
    // Drawings are hidden from screen readers; the goal and the call are not.
    this.el = html(`<div class="sb-hud">
      <i class="sb-shade"></i>
      <div class="sb-calm">
        <div class="sb-heat" aria-hidden="true">${chev.repeat(5)}</div>
        <div class="sb-foes" aria-hidden="true"><b></b></div>
        <p class="sb-goal" role="status"></p>
      </div>
      <div class="sb-score" aria-hidden="true"><b>0</b></div>
      <div class="sb-combo" aria-hidden="true"><b></b></div>
      <div class="sb-body" aria-hidden="true">${markSvg('diamond')}<i class="sb-body__bar"><i class="lag"></i><i class="now"></i></i></div>
      <div class="sb-boss" aria-hidden="true"><b></b><i class="sb-body__bar"><i class="lag"></i><i class="now"></i></i></div>
      <div class="sb-round" aria-hidden="true">${`<i class="sb-threat">${arrow}</i>`.repeat(6)}<i class="sb-way">${arrow}</i></div>
      <div class="sb-snipe" aria-hidden="true"><i class="a"></i><i class="b"></i></div>
      <small class="sb-fps" aria-hidden="true"></small>
    </div>`);
    parent.appendChild(this.el);
    const el = this.el;
    this.reticle = new Reticle(el);
    this.controls = new Controls(el, input);
    this.call = new Call(el);
    this.pops = new Pops(el);
    this.hints = new Hints(el, input, bus);
    this.score = q(el, '.sb-score b');
    this.scoreBump = new Pen(q(el, '.sb-score'));
    this.combo = q(el, '.sb-combo');
    this.comboPen = new Pen(this.combo);
    this.comboNum = q(el, '.sb-combo b');
    this.combo.appendChild(this.comboFuse.el);
    this.body = q(el, '.sb-body');
    this.bodyShake = new Pen(this.body);
    this.bodyNow = new Pen(q(this.body, '.now'));
    this.bodyLag = new Pen(q(this.body, '.lag'));
    this.heat = [...el.querySelectorAll<SVGElement>('.sb-heat svg')];
    this.foes = q(el, '.sb-foes');
    this.more = q(el, '.sb-foes b');
    this.goal = q(el, '.sb-goal');
    this.boss = q(el, '.sb-boss');
    this.bossName = q(el, '.sb-boss b');
    this.bossNow = new Pen(q(this.boss, '.now'));
    this.bossLag = new Pen(q(this.boss, '.lag'));
    for (const e of el.querySelectorAll<HTMLElement>('.sb-threat')) {
      const pen = new Pen(e);
      pen.fade(0);
      this.threats.push({ pen, shown: 0 });
    }
    this.way = new Pen(q(el, '.sb-way'));
    this.way.fade(0);
    const sn = q<HTMLElement>(el, '.sb-snipe');
    this.snipe = { el: sn, pen: new Pen(sn), a: new Pen(q(sn, '.a')), b: new Pen(q(sn, '.b')) };
    this.snipe.pen.fade(0);
    this.fps = q(el, '.sb-fps');
    this.comboPen.fade(0);
    this.pops.onPaid = () => void (this.paidAt = 0);
    this.setFaction('testroom');
    this.wire(bus, input);
  }

  private wire(bus: EventBus, input: SlowburnInput): void {
    bus.on('bulletActor', (e) => {
      this.hits.hit = true;
      if (e.zone === 'head' && e.killed) this.hits.head = true;
      if (e.killed) this.hits.kill = true;
    });
    bus.on('enemyDown', () => {
      this.hits.kill = true;
      haptic(0.5);
    });
    bus.on('style', (e) => {
      this.pops.add(e.kind, e.label, e.points, e.pos);
      // The last one down starts a slow camera; players are usually still tapping.
      if (e.kind === 'lastdown') input.muteSkip(0.8);
    });
    bus.on('story', (e) => this.call.say(e.speaker, e.text));
    bus.on('heroHurt', () => {
      this.hpCalm = 0;
      haptic(1);
    });
    // Two things say "nothing left": an empty gun, and Slowburn pressed on an empty meter.
    bus.on('dryFire', () => (this.ammo > 0 ? this.controls.deny() : this.controls.dry()));
    bus.on('pickup', (e) => void (e.kind !== 'health' && e.kind !== 'burn' && this.controls.showName()));
    bus.on('levelStart', (e) => {
      this.reset();
      this.setFaction(e.id);
    });
    bus.on('sniperAim', (e) => {
      let s = this.snipers.find((q0) => q0.id === e.id) ?? this.snipers.find((q0) => q0.ttl <= 0);
      if (!s) this.snipers.push((s = { id: 0, x: 0, y: 0, z: 0, charge: 0, ttl: 0 }));
      s.id = e.id;
      s.x = e.from.x;
      s.y = e.from.y;
      s.z = e.from.z;
      s.charge = e.charge;
      s.ttl = 0.25;
    });
    bus.on('enemyDown', (e) => {
      for (const s of this.snipers) if (s.id === e.id) s.ttl = 0;
    });
  }

  /** The row of foes still standing uses their own mark and colour. */
  private setFaction(level: LevelId): void {
    const f = FACTION[LEVEL_FACTION[level]];
    this.foes.style.color = f.colour;
    for (const p of this.pips) p.remove();
    this.pips.length = 0;
    for (let i = 0; i < FOES; i++) {
      const p = html(`<i>${markSvg(f.mark)}</i>`);
      this.foes.insertBefore(p, this.more);
      this.pips.push(p);
    }
    this.leftWas = -1;
  }

  /** A new level or a retry: nothing old on screen. */
  reset(): void {
    this.pops.clear();
    this.call.clear();
    this.reticle.clear();
    this.shown = 0;
    this.scoreText = '';
    this.goalWas = '';
    this.goalT = 0;
    this.comboWas = 1;
    this.hpWas = -1;
    this.hpLag = 1;
    for (const s of this.snipers) s.ttl = 0;
  }

  /** Up again after going down: the fight's leftovers go, the score stays. */
  revive(): void {
    this.pops.clear();
    this.reticle.clear();
    this.hpWas = -1;
    this.hpLag = 1;
    this.hpCalm = 9;
    for (const s of this.snipers) s.ttl = 0;
  }

  /** Read the stylesheet's placement once, after a change of size. */
  layout(): void {
    const w = this.el.offsetWidth;
    const h = this.el.offsetHeight;
    if (w === 0 || h === 0) return;
    this.width = this.pops.width = w;
    this.height = this.pops.height = h;
    const u = this.goal.offsetHeight > 0 ? parseFloat(getComputedStyle(this.goal).fontSize) / 15 : 1;
    this.reticle.unit = this.pops.unit = Math.max(0.86, u);
    this.controls.layout();
    this.pops.flip = this.controls.leftHanded;
    const s = this.score.parentElement!;
    this.pops.target.x = s.offsetLeft + s.offsetWidth - 24;
    this.pops.target.y = s.offsetTop + s.offsetHeight / 2;
    const left = this.goal.offsetLeft;
    this.pops.pad.l = left;
    this.pops.pad.r = left;
    this.pops.pad.t = s.offsetTop + s.offsetHeight + 34 * u;
    this.pops.pad.b = 100 * u; // the hint line and your light live below this
  }

  update(s: HudState, dt: number): void {
    this.time += dt;
    this.ammo = s.ammo;
    const cine = !s.reticle.visible;
    if (s.slowOn !== this.slowWas || cine !== this.cineWas) {
      this.slowWas = s.slowOn;
      this.cineWas = cine;
      this.el.classList.toggle('is-slow', s.slowOn);
      this.el.classList.toggle('is-cine', cine);
    }
    if (this.hits.hit || this.hits.kill) {
      this.reticle.strike(this.hits.head, this.hits.kill);
      this.hits.hit = this.hits.head = this.hits.kill = false;
    }
    this.controls.update(s, dt);
    this.reticle.update(s, this.controls.burn, dt);
    this.call.update(dt);
    this.pops.project = this.project;
    this.pops.update(dt);
    this.updateScore(s, dt);
    this.updateBody(s, dt);
    this.updateCorner(s, dt);
    this.updateBoss(s, dt);
    this.updateRound(s, dt);
    this.updateSnipe(dt);
    this.hints.update(s, dt, !cine);
    if (this.showFps) this.updateFps(dt);
  }

  private updateScore(s: HudState, dt: number): void {
    // Points still flying are not in the total yet.
    const to = Math.max(0, s.score - this.pops.owed);
    if (to < this.shown) this.shown = to;
    this.shown = to - this.shown < 1 ? to : damp(this.shown, to, 11, dt);
    this.scoreWait -= dt;
    if (this.scoreWait <= 0) {
      const t = count(this.shown);
      if (t !== this.scoreText) {
        this.scoreText = t;
        this.score.textContent = t;
        this.scoreWait = 0.045;
      }
    }
    this.paidAt += dt;
    const k = clamp01(this.paidAt / 0.22);
    this.scoreBump.move(`scale(${n(1 + 0.16 * (1 - k) ** 2)})`);
    if (s.combo !== this.comboWas) {
      if (s.combo > this.comboWas) this.comboT = 0;
      this.comboWas = s.combo;
      if (s.combo > 1) this.comboNum.textContent = `\u00d7${s.combo}`;
      this.combo.classList.toggle('is-hot', s.combo >= 4);
    }
    this.comboT += dt;
    const c = clamp01(this.comboT / 0.2);
    this.comboPen.move(`scale(${n(1 + 0.32 * (1 - c) ** 2)})`);
    this.comboPen.fade(s.combo > 1 ? 1 : 0);
    this.comboFuse.set(s.comboTime);
  }

  private updateBody(s: HudState, dt: number): void {
    if (s.hp !== this.hpWas) {
      if (this.hpWas >= 0 && s.hp < this.hpWas - 0.005) this.hpCalm = 0;
      this.hpWas = s.hp;
      this.body.classList.toggle('is-low', s.hp < H.lowBody);
    }
    this.hpCalm += dt;
    this.hpLag = s.hp > this.hpLag ? s.hp : this.hpCalm > 0.35 ? damp(this.hpLag, s.hp, 7, dt) : this.hpLag;
    this.bodyNow.move(`scaleX(${n(s.hp)})`);
    this.bodyLag.move(`scaleX(${n(this.hpLag)})`);
    // Untouched and full: step back.
    this.bodyShake.fade(s.hp > 0.985 && this.hpCalm > 2 ? 0.55 : 1);
    const k = clamp01(this.hpCalm / 0.3);
    this.bodyShake.move(`translateX(${n(Math.sin(this.hpCalm * 70) * 6 * (1 - k))}px)`);
  }

  private updateCorner(s: HudState, dt: number): void {
    if (s.heat !== this.heatWas) {
      const up = s.heat > this.heatWas && this.heatWas > 0;
      this.heat.forEach((e, i) => {
        e.classList.toggle('is-on', i < s.heat);
        e.classList.toggle('is-new', up && i === s.heat - 1);
      });
      this.heatWas = s.heat;
    }
    if (s.enemiesLeft !== this.leftWas) {
      this.leftWas = s.enemiesLeft;
      this.pips.forEach((e, i) => e.classList.toggle('is-on', i < s.enemiesLeft));
      this.more.textContent = s.enemiesLeft > FOES ? `+${s.enemiesLeft - FOES}` : '';
    }
    if (s.objective !== this.goalWas) {
      this.goalWas = s.objective;
      this.goal.textContent = nice(s.objective);
      this.goalT = H.goalSeconds;
      this.goal.classList.toggle('is-on', s.objective !== '');
    }
    if (this.goalT > 0) {
      this.goalT -= dt;
      if (this.goalT <= 0) this.goal.classList.remove('is-on');
    }
  }

  private updateBoss(s: HudState, dt: number): void {
    const name = s.boss?.name ?? '';
    if (name !== this.bossWas) {
      this.bossWas = name;
      if (name) {
        this.bossName.textContent = name;
        this.bossLagV = s.boss!.hp;
      }
      this.boss.classList.toggle('is-on', name !== '');
    }
    if (!s.boss) return;
    this.bossLagV = damp(this.bossLagV, s.boss.hp, 3, dt);
    this.bossNow.move(`scaleX(${n(s.boss.hp)})`);
    this.bossLag.move(`scaleX(${n(Math.max(this.bossLagV, s.boss.hp))})`);
  }

  /** Off-screen foes and the way on sit on one ring round the middle, clear of both thumbs. */
  private updateRound(s: HudState, dt: number): void {
    const rx = this.width * H.ring.x;
    const ry = this.height * H.ring.y;
    for (let i = 0; i < this.threats.length; i++) {
      const t = this.threats[i]!;
      const f = s.threats[i];
      if (!f) {
        if (t.shown > 0) {
          t.shown = Math.max(0, t.shown - dt * 6);
          t.pen.fade(t.shown);
        }
        continue;
      }
      const a = Math.atan2(f.x * this.width, f.y * this.height); // clockwise from up
      const beat = f.level > 0.8 ? 0.75 + 0.25 * Math.sin(this.time * 26) : 1;
      t.shown = (0.3 + 0.7 * f.level) * beat;
      t.pen.fade(t.shown);
      t.pen.move(`translate3d(${n(Math.sin(a) * rx)}px,${n(-Math.cos(a) * ry)}px,0) rotate(${n(a * DEG)}deg) scale(${n(0.85 + 0.45 * f.level)})`);
    }
    const d = s.objectiveDir;
    this.wayIn = damp(this.wayIn, d === null ? 0 : 1, 8, dt);
    if (this.wayIn < 0.02) this.wayIn = 0;
    if (d !== null) this.wayA = Math.PI / 2 - d;
    this.way.fade(this.wayIn * (0.72 + 0.28 * Math.sin(this.time * 4)));
    if (this.wayIn > 0) {
      const k = 1.02 + 0.03 * Math.sin(this.time * 4);
      this.way.move(`translate3d(${n(Math.sin(this.wayA) * rx * k)}px,${n(-Math.cos(this.wayA) * ry * k)}px,0) rotate(${n(this.wayA * DEG)}deg)`);
    }
  }

  /** Two brackets close on whoever is lining up a shot. */
  private updateSnipe(dt: number): void {
    let worst: Sniper | null = null;
    for (const s of this.snipers) {
      if (s.ttl <= 0) continue;
      s.ttl -= dt;
      if (s.ttl > 0 && (!worst || s.charge > worst.charge)) worst = s;
    }
    if (!worst) {
      this.snipe.pen.fade(0);
      return;
    }
    let x = this.width / 2;
    let y = this.height * 0.2;
    if (this.project) {
      const front = this.project(worst as unknown as Parameters<Project>[0], this.at);
      if (front && Math.abs(this.at.x) < 0.9 && Math.abs(this.at.y) < 0.86) {
        x = ((this.at.x + 1) / 2) * this.width;
        y = ((1 - this.at.y) / 2) * this.height;
      } else {
        const k = front ? 1 : -1;
        const a = Math.atan2(this.at.x * k * this.width, this.at.y * k * this.height);
        x = this.width / 2 + Math.sin(a) * this.width * H.ring.x;
        y = this.height / 2 - Math.cos(a) * this.height * H.ring.y;
      }
    }
    const c = clamp01(worst.charge);
    this.snipe.pen.move(`translate3d(${n(x)}px,${n(y)}px,0)`);
    this.snipe.pen.fade(c > 0.8 ? 0.7 + 0.3 * Math.sin(this.time * 40) : 0.55 + 0.45 * c);
    const g = n(30 - 20 * c);
    this.snipe.a.move(`translateX(${-g}px)`);
    this.snipe.b.move(`translateX(${g}px)`);
  }

  private updateFps(dt: number): void {
    this.fpsT += dt;
    this.fpsN++;
    if (this.fpsT < 0.5) return;
    this.fps.textContent = `${Math.round(this.fpsN / this.fpsT)}`;
    this.fpsT = this.fpsN = 0;
  }
}
