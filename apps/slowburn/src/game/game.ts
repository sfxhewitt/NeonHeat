/**
 * The game: owns the rules and the order things happen in a frame. Everything else is a module behind a contract, so
 * this file also runs headless in Node with stand-ins for picture and sound.
 */
import { Vector3 } from 'three';
import feel from '../../content/feel.json';
import type {
  AiApi, AiDeps, Animator, AudioApi, EventBus, FrameLook, FxApi, HudState, InputApi, InputFrame, LevelData, LevelId, LoadedLevel, ModelId, PhysicsApi, PropDef,
  RenderApi, ScreenId, Settings, UiAction, UiApi, WeaponId, WeaponView,
} from '../core/contracts';
import { Rng, clamp, clamp01, damp } from '../core/math';
import { ActorViews, RUNNER_LIGHT, RunnerGuns } from './actors-view';
import { Aim } from './aim';
import { CameraRig } from './camera';
import { Guns, WEAPONS } from './guns';
import { Progress, STORY } from './progress';
import { Runner } from './runner';
import { Score } from './score';
import { Slowburn } from './slowburn';

export interface GameDeps {
  render: RenderApi;
  physics: PhysicsApi;
  bus: EventBus;
  fx: FxApi;
  audio: AudioApi;
  ui: UiApi;
  input: InputApi;
  createAnimator(model: ModelId): Animator;
  createAi(d: AiDeps): AiApi;
  loadLevel(id: LevelId, onProgress: (f: number) => void): Promise<LoadedLevel>;
  props: Record<string, PropDef>;
  seed: number;
}
export type Mode = 'loading' | 'title' | 'play' | 'pause' | 'upgrade' | 'down' | 'results' | 'ending';

interface PickupView {
  kind: string;
  pos: Vector3;
  taken: boolean;
  view: WeaponView | null;
}
const _v = new Vector3();
const _w = new Vector3();

export class Game {
  mode: Mode = 'loading';
  readonly slow = new Slowburn();
  readonly progress = new Progress();
  readonly score: Score;
  readonly rig: CameraRig;
  readonly aim: Aim;
  runner!: Runner;
  guns!: Guns;
  ai!: AiApi;
  level: LevelData | null = null;
  levelId: LevelId = 'lantern';
  heatwave = false;
  firing = false;
  /** Set by tests: replaces the player's hands. */
  pilot: ((g: Game, i: InputFrame) => void) | null = null;
  private readonly views: ActorViews;
  private readonly heroGuns: RunnerGuns;
  private heroView: Awaited<ReturnType<RenderApi['createCharacter']>> | null = null;
  private readonly rng: Rng;
  private readonly hud: HudState;
  private readonly gates = new Map<string, { open: number; want: number }>();
  private readonly pickups: PickupView[] = [];
  private readonly story: { at: number; speaker: string; text: string }[] = [];
  private storyClock = 0;
  private after: { t: number; fn: () => void }[] = [];
  private heat = 1;
  private exitOpen = false;
  private upgradeDue = false;
  private playTime = 0;
  private titleT = 0;
  private hits = 0;
  private readonly spin = new Vector3();
  private held: WeaponId | null = null;
  private readonly goal: [number, number, number] = [0, 0, 0];
  private readonly goalAt = new Vector3();
  private goalT = 0;

  constructor(private readonly d: GameDeps) {
    this.rng = new Rng(d.seed);
    this.score = new Score(d.bus);
    this.rig = new CameraRig(d.render.camera, d.physics);
    this.aim = new Aim(d.physics, d.render.camera);
    this.views = new ActorViews(d.render);
    this.heroGuns = new RunnerGuns(d.render);
    this.hud = {
      hp: 1, burn: 1, slowOn: false, weapon: 'twins', ammo: 0, reserve: -1, reloading: 0, owned: ['twins'], score: 0, combo: 1, comboTime: 0, enemiesLeft: 0, heat: 1,
      objective: '', objectiveDir: null, reticle: { visible: true, spread: 0, onTarget: false }, boss: null, threats: [],
    };
  }

  /** Real seconds of play in this level. */
  get playClock(): number {
    return this.playTime;
  }

  /** Next point on the way to somewhere, using the nav mesh when the AI module offers one. */
  route(to: readonly [number, number, number]): Vector3 {
    const ai = this.ai as AiApi & { nextStep?(from: Vector3, to: Vector3, out: Vector3): boolean };
    this.routeTo.fromArray(to);
    if (ai.nextStep?.(this.runner.pos, this.routeTo, this.routeOut)) return this.routeOut;
    return this.routeTo;
  }
  private readonly routeTo = new Vector3();
  private readonly routeOut = new Vector3();

  get settings(): Settings {
    return this.d.ui.settings;
  }

  /** One-time set-up after every module's init(). */
  async start(): Promise<void> {
    const { physics, bus, render, input, ui } = this.d;
    const mover = physics.createMover(0, feel.runner.radius, feel.runner.height, new Vector3());
    this.runner = new Runner(physics, mover, this.d.createAnimator('runner'), bus);
    this.guns = new Guns(physics, () => this.ai, this.runner, bus, this.rng);
    this.guns.muzzle = (id) => this.heroGuns.view(id, 'r').muzzle;
    this.guns.onHeroHit = (a, dir) => {
      if (this.rig.mode === 'play' && this.mode === 'play') this.runner.damage(a, dir, this.slow.time);
    };
    this.guns.onNearMiss = () => this.slow.refill(feel.slowburn.nearMiss * (1 + this.progress.has('nerves')));
    this.ai = this.d.createAi({ physics, bus, hero: this.runner, createAnimator: this.d.createAnimator, fire: (o) => this.guns.enemyShot(o), seed: this.d.seed + 7 });
    await this.ai.init();
    this.d.fx.bullets = this.guns.bullets;
    // The effects follow the Runner's real path through a dive.
    (this.d.fx as FxApi & { hero?: Vector3 }).hero = this.runner.chest;
    this.heroView = await render.createCharacter('runner');
    this.heroView.setGlow(RUNNER_LIGHT, 5);
    // The Slowburn picture is centred on the Runner.
    (render.look as FrameLook & { hero?: Vector3 }).hero = this.runner.chest;
    input.pick = (x, y) => this.mode === 'play' && this.aim.pickAt(this.ai, x, y, this.slow.time.burn);
    this.slow.onSnap = () => {
      physics.releaseStacks();
      bus.emit('slowburn', { on: false, dive: false, pos: this.runner.chest });
      this.rig.shake(0.35);
    };
    this.wire();
    ui.onAction((a) => void this.action(a));
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', () => {
        if (document.hidden && this.mode === 'play') this.pause();
      });
    }
  }

  private wire(): void {
    const { bus, render, audio } = this.d;
    audio.attach(bus);
    bus.on('enemyDown', (e) => {
      const s = feel.slowburn;
      this.slow.refill(s.knockout);
      this.runner.heal(feel.runner.healOnKnockout);
      if (e.weapon === 'loudhailer' || e.weapon === 'shunt' || e.weapon === 'longshot') this.slow.hitStop(0.055, 0.12);
      this.rig.shake(0.16);
    });
    bus.on('bulletActor', (e) => {
      if (e.killed && e.zone === 'head') this.slow.refill(feel.slowburn.headshot);
      if (e.airborne) this.slow.refill(feel.slowburn.juggle);
    });
    bus.on('explosion', (e) => {
      const d = e.pos.distanceTo(render.camera.position);
      this.rig.shake(clamp01(1.25 - d / 16) * 0.9);
      this.shock(e.pos, 1, e.radius * 1.7);
      render.look.flash = Math.max(render.look.flash, clamp01(1 - d / 12) * 0.5);
      if (this.runner.alive && e.kind !== 'shunt') {
        const r = e.pos.distanceTo(this.runner.chest);
        if (r < e.radius) this.runner.damage(34 * (1 - r / e.radius), _v.subVectors(this.runner.chest, e.pos).normalize(), this.slow.time);
      }
      if (e.kind === 'barrel') this.ai.blast(e.pos, e.radius, 130, 13, 6, 'explosion');
    });
    bus.on('launch', (e) => {
      this.shock(e.pos, 0.35, 3.2);
      this.rig.shake(0.2);
    });
    bus.on('bodyImpact', (e) => {
      if (e.speed > 9) this.rig.shake(clamp01(1 - e.pos.distanceTo(render.camera.position) / 14) * 0.3);
    });
    bus.on('glassBreak', (e) => {
      for (const r of this.d.physics.ragdolls) if (r.pelvis.distanceTo(e.pos) < 1.5) this.score.throughGlass(r.id, e.pos);
    });
    bus.on('heroHurt', () => this.rig.shake(0.42));
    bus.on('heroDown', () => {
      this.slow.cinematic(1.7);
      this.rig.cinematic(() => this.runner.ragdoll?.pelvis ?? this.runner.pos, 'down');
      this.later(1.5, () => {
        if (this.mode !== 'play') return;
        this.mode = 'down';
        this.d.ui.show('down', { level: this.levelId, waves: this.ai.wave });
        if (this.heatwave) this.finishHeatwave();
      });
    });
    bus.on('neonBreak', (e) => render.setNeon(e.id, false));
    bus.on('gate', (e) => {
      const g = this.gates.get(e.id);
      if (g) g.want = e.open ? 1 : 0;
      this.d.physics.setGate(e.id, e.open);
    });
    bus.on('encounterStart', (e) => {
      if (this.heatwave) return;
      this.say(`enc:${e.id}`);
      this.heat = clamp((this.ai.encounter?.index ?? 0) + 1 + STORY.indexOf(this.levelId), 1, 5);
    });
    bus.on('encounterClear', (e) => {
      // Heatwave has no last fight: it goes on until the Runner is down.
      if (this.heatwave) return;
      this.say(`clear:${e.id}`);
      const last = this.d.physics.ragdolls.find((r) => r.id === e.lastId);
      if (last && this.runner.alive) {
        this.score.lastDown(last.pelvis);
        this.slow.cinematic();
        this.rig.cinematic(() => last.pelvis, 'last');
      }
      const enc = this.ai.encounter;
      const total = this.level?.encounters.length ?? 1;
      const index = enc?.index ?? 0;
      if (index >= total - 1) this.exitOpen = true;
      else if (index === Math.floor((total - 1) / 2)) this.upgradeDue = true;
      if (this.levelId === 'helipad' && index >= total - 1) this.later(4.5, () => this.finishLevel());
    });
    bus.on('story', (e) => void e);
  }

  /** Runs fn after some real seconds of play. */
  later(t: number, fn: () => void): void {
    this.after.push({ t, fn });
  }

  private shock(pos: Vector3, strength: number, radius: number): void {
    const list = this.d.render.look.shocks;
    let s = list.find((x) => x.age >= 1);
    if (!s) {
      if (list.length >= 6) s = list[0]!;
      else list.push((s = { pos: new Vector3(), age: 1, strength: 0, radius: 1 }));
    }
    s.pos.copy(pos);
    s.age = 0;
    s.strength = strength;
    s.radius = radius;
  }

  private say(at: string): void {
    for (const l of this.level?.story ?? []) {
      if (l.at !== at) continue;
      const last = this.story[this.story.length - 1];
      const t = Math.max(this.storyClock + 0.6, last ? last.at + 1.6 + last.text.length * 0.05 : 0);
      this.story.push({ at: t, speaker: l.speaker, text: l.text });
    }
  }

  /* ---------------------------------------------------------------- levels */
  async load(id: LevelId, label: string): Promise<void> {
    const { render, physics, fx, audio, ui } = this.d;
    this.mode = 'loading';
    ui.show('loading', { level: id });
    ui.setLoading(0, label);
    if (this.levelId !== id || !this.level) {
      this.views.clear();
      this.ai.clear();
      fx.clear();
      physics.clear();
      if (this.level) render.unloadLevel();
      this.level = null;
      // Phones only decode sound after the first tap, so it loads alongside and joins in when it is ready.
      void audio.load(id).catch(() => undefined);
      const lvl = await this.d.loadLevel(id, (f) => ui.setLoading(f * 0.6, label));
      await render.loadLevel(lvl, (f) => ui.setLoading(0.6 + f * 0.35, label));
      this.level = lvl.data;
      this.levelId = id;
      this.nav = lvl.nav;
      await this.warm(lvl.data);
    }
    this.restart();
    ui.setLoading(1, label);
  }
  private nav: Uint8Array = new Uint8Array(0);

  private async warm(l: LevelData): Promise<void> {
    const need = new Map<ModelId | 'drone', number>();
    for (const e of l.encounters) for (const w of e.waves) {
      const now = new Map<ModelId | 'drone', number>();
      for (const x of w.enemies) {
        const m: ModelId | 'drone' = x.type === 'drone' ? 'drone' : x.type === 'boss' ? 'boss' : x.type === 'heavy' ? 'heavy' : x.faction === 'rustmouth' ? 'scrapper' : x.faction === 'choir' ? 'chorister' : 'guard';
        now.set(m, (now.get(m) ?? 0) + 1);
      }
      for (const [m, n] of now) need.set(m, Math.max(need.get(m) ?? 0, Math.min(10, n * 2)));
    }
    await this.views.warm(need);
    for (const w of ['twins', 'hornet', 'loudhailer', 'longshot', 'shunt'] as WeaponId[]) this.heroGuns.view(w, 'r');
    this.heroGuns.view('twins', 'l');
  }

  /** Put the loaded level back to its first moment. */
  private restart(): void {
    const { physics, fx, render } = this.d;
    const l = this.level!;
    this.views.clear();
    this.ai.clear();
    fx.clear();
    this.guns.clearBullets();
    physics.clear();
    physics.loadLevel(l, this.d.props);
    // clear() also removes movers, so the Runner gets a fresh one.
    const mover = physics.createMover(0, feel.runner.radius, feel.runner.height, _v.fromArray(l.playerStart.pos));
    (this.runner as { mover: typeof mover }).mover = mover;
    this.ai.loadLevel(l, this.nav, 1 + STORY.indexOf(l.id) * 0.12);
    fx.loadLevel(l);
    render.setProps(physics.props, this.d.props);
    this.guns.neon = l.neon;
    for (const n of l.neon) render.setNeon(n.id, true);
    this.gates.clear();
    for (const g of l.gates) {
      const open = g.start === 'open' ? 1 : 0;
      this.gates.set(g.id, { open, want: open });
      physics.setGate(g.id, open === 1);
      render.setGateOpen(g.id, open);
    }
    for (const p of this.pickups) if (p.view) p.view.object.removeFromParent();
    this.pickups.length = 0;
    for (const p of l.pickups) {
      const gun = p.kind in WEAPONS;
      const view = gun ? render.createWeapon(p.kind as WeaponId) : null;
      if (view) view.object.visible = true;
      this.pickups.push({ kind: p.kind, pos: new Vector3().fromArray(p.pos), taken: false, view });
    }
    this.apply();
    this.runner.spawn(_v.fromArray(l.playerStart.pos), l.playerStart.yaw);
    this.safe.copy(this.runner.pos);
    this.aim.reset(l.playerStart.yaw);
    this.rig.snap(this.runner);
    this.slow.reset(1);
    this.score.reset();
    this.story.length = 0;
    this.storyClock = 0;
    this.after.length = 0;
    this.exitOpen = l.encounters.length === 0;
    this.upgradeDue = false;
    this.playTime = 0;
    this.heat = 1;
    this.hits = 0;
  }

  /** Chip upgrades and guns from the save. */
  private apply(): void {
    const p = this.progress;
    this.slow.seconds = feel.slowburn.seconds * (1 + 0.28 * p.has('burn'));
    this.slow.gain = 1 + 0.3 * p.has('rebound');
    this.guns.force = 1 + 0.24 * p.has('force');
    this.guns.hands = 1 + 0.25 * p.has('hands');
    this.guns.magScale = 1 + 0.35 * p.has('mags');
    this.runner.maxHp = feel.runner.hp + 28 * p.has('plate');
    this.runner.diveSpeed = feel.runner.dive.speed * (1 + 0.16 * p.has('wings'));
    this.runner.diveUp = feel.runner.dive.up * (1 + 0.14 * p.has('wings'));
    for (const g of p.data.guns) this.guns.give(g);
    for (const [id, m] of this.guns.ammo) {
      m.mag = this.guns.magSize(id);
      if (m.reserve >= 0) m.reserve = Math.round(WEAPONS[id].reserve * this.guns.magScale);
    }
  }

  async title(): Promise<void> {
    await this.load(this.progress.data.level, 'Vey City');
    this.mode = 'title';
    this.titleT = 0;
    // Turn the Runner round so the camera in front looks past them, down the lit route ahead.
    const l = this.level!;
    this.runner.spawn(_v.fromArray(l.playerStart.pos), l.playerStart.yaw + Math.PI);
    this.aim.reset(l.playerStart.yaw + Math.PI);
    this.d.ui.show('title', { canContinue: this.progress.started, unlocked: this.progress.data.unlocked, bests: this.progress.data.best, waves: this.progress.data.bestWave });
    this.d.audio.music('title', 0.5);
  }

  private begin(): void {
    this.mode = 'play';
    this.d.ui.show('hud');
    this.d.bus.emit('levelStart', { id: this.levelId });
    this.rig.release();
    if (this.heatwave) this.ai.startHeatwave();
    else this.say('start');
  }

  /** Straight into the loaded level (tests and links). */
  jumpIn(heatwave = false): void {
    this.heatwave = heatwave;
    this.begin();
  }

  pause(): void {
    if (this.mode !== 'play') return;
    this.mode = 'pause';
    this.d.audio.setPaused(true);
    this.d.input.setEnabled(false);
    this.d.ui.show('pause', { level: this.levelId });
  }

  private resume(): void {
    this.mode = 'play';
    this.d.audio.setPaused(false);
    this.d.input.setEnabled(true);
    this.d.ui.show('hud');
  }

  private async action(a: UiAction): Promise<void> {
    const { ui, audio } = this.d;
    switch (a.type) {
      case 'gesture':
        audio.unlock();
        break;
      case 'play':
        this.heatwave = a.mode === 'heatwave';
        if (this.mode === 'title' && a.level === this.levelId) this.restart();
        else await this.load(a.level, '');
        this.begin();
        break;
      case 'continue':
        this.heatwave = false;
        if (this.levelId !== this.progress.data.level) await this.load(this.progress.data.level, '');
        else this.restart();
        this.begin();
        break;
      case 'pause':
        this.pause();
        break;
      case 'resume':
        this.resume();
        break;
      case 'retry':
        this.retry();
        break;
      case 'restart':
        audio.setPaused(false);
        this.d.input.setEnabled(true);
        this.restart();
        this.begin();
        break;
      case 'quit':
        audio.setPaused(false);
        this.d.input.setEnabled(true);
        this.heatwave = false;
        await this.title();
        break;
      case 'next':
        // After the last level this build has, back to the title rather than round again.
        if (this.mode === 'results') this.offer(() => void (STORY.indexOf(this.levelId) < STORY.length - 1 ? this.nextLevel() : this.title()));
        else if (this.mode === 'ending') await this.title();
        break;
      case 'upgrade':
        this.progress.take(a.id);
        this.apply();
        this.chosen?.();
        this.chosen = null;
        break;
      case 'settings':
        audio.setVolumes(a.settings.volumes);
        this.rig.shakeScale = a.settings.shake;
        break;
      case 'slowburn':
      case 'weapon':
        break; // these reach us through the input frame
    }
    void ui;
  }

  private chosen: (() => void) | null = null;
  private offer(then: () => void): void {
    const cards = this.progress.offer(this.rng);
    if (cards.length === 0) {
      then();
      return;
    }
    this.mode = 'upgrade';
    this.d.input.setEnabled(false);
    this.chosen = () => {
      this.d.input.setEnabled(true);
      then();
    };
    this.d.ui.show('upgrade', { cards });
  }

  private async nextLevel(): Promise<void> {
    await this.load(this.progress.data.level, '');
    this.begin();
  }

  private retry(): void {
    if (this.heatwave) {
      this.restart();
      this.begin();
      return;
    }
    const at = this.ai.retry();
    this.guns.clearBullets();
    this.d.fx.clear();
    this.d.fx.loadLevel(this.level!);
    this.runner.spawn(_v.fromArray(at.pos), at.yaw);
    this.safe.copy(this.runner.pos);
    this.apply();
    this.runner.hp = this.runner.maxHp;
    this.aim.reset(at.yaw);
    this.rig.snap(this.runner);
    this.slow.reset(1);
    this.after.length = 0;
    this.mode = 'play';
    this.d.ui.show('hud');
  }

  private finishHeatwave(): void {
    this.progress.data.bestWave = Math.max(this.progress.data.bestWave, this.ai.wave);
    this.progress.save();
  }

  private finishLevel(): void {
    if (this.mode !== 'play') return;
    const s = this.score;
    const par = Math.max(1, (this.level?.encounters.reduce((n, e) => n + e.waves.reduce((m, w) => m + w.enemies.length, 0), 0) ?? 10) * 420);
    const ratio = s.total / par;
    const grade = ratio > 1.25 ? 'S' : ratio > 0.9 ? 'A' : ratio > 0.6 ? 'B' : ratio > 0.35 ? 'C' : 'D';
    const best = Math.max(s.total, this.progress.data.best[this.levelId] ?? 0);
    this.progress.complete(this.levelId, s.total);
    this.mode = 'results';
    this.say('end');
    const mins = Math.floor(this.playTime / 60);
    this.d.bus.emit('levelComplete', { id: this.levelId });
    this.d.ui.show('results', {
      results: {
        level: this.levelId, title: this.level?.title ?? '', score: s.total, best, grade, last: STORY.indexOf(this.levelId) >= STORY.length - 1,
        stats: [
          { label: 'Knocked out', value: String(s.knockouts) },
          { label: 'Longest throw', value: `${s.longest.toFixed(1)} m` },
          { label: 'Best juggle', value: `${s.bestJuggle} hits` },
          { label: 'Best combo', value: `x${s.bestCombo}` },
          { label: 'Time', value: `${mins}:${String(Math.floor(this.playTime % 60)).padStart(2, '0')}` },
        ],
      },
    });
  }

  /* ---------------------------------------------------------------- frame */
  frame(realDt: number): void {
    const dt = Math.min(realDt, 0.05);
    const { input, ui, render, audio, fx, physics } = this.d;
    const f = input.sample(dt);
    const playing = this.mode === 'play';
    if (playing && this.pilot) this.pilot(this, f);
    if (playing && f.pause) {
      this.pause();
      return;
    }
    const live = playing || this.mode === 'title' || this.mode === 'results' || this.mode === 'down' || this.mode === 'ending';
    this.slow.diving = this.runner.state === 'dive';
    this.slow.update(dt, !live);
    const time = this.slow.time;
    if (!this.level) return;

    if (playing) this.play(f, dt);
    else this.idle(dt);

    if (live) {
      this.ai.update(time);
      physics.step(time.worldDt, time.burn);
      for (const r of physics.ragdolls) if (r.id > 0) this.score.track(r.id, r.pelvis);
      this.score.update(time.worldDt);
    }
    this.placeCamera(dt);
    this.pushViews(time.worldDt, time.heroDt);
    this.pushLook(dt);
    fx.update(time);
    render.camera.updateMatrixWorld();
    _v.set(0, 0, -1).applyQuaternion(render.camera.quaternion);
    (audio as AudioApi & { machines?(list: AiApi['enemies']): void }).machines?.(this.ai.enemies);
    audio.update(time, render.camera.position, _v);
    if (playing || this.mode === 'down') this.pushHud(dt);
    void ui;
  }

  private play(f: InputFrame, dt: number): void {
    const { bus } = this.d;
    const time = this.slow.time;
    const g = this.guns;
    const r = this.runner;
    this.playTime += dt;
    this.storyClock += dt;
    while (this.story.length > 0 && this.story[0]!.at <= this.storyClock) {
      const l = this.story.shift()!;
      bus.emit('story', { speaker: l.speaker, text: l.text });
    }
    for (let i = this.after.length - 1; i >= 0; i--) {
      const a = this.after[i]!;
      a.t -= dt;
      if (a.t <= 0) {
        this.after.splice(i, 1);
        a.fn();
      }
    }
    if (this.mode !== 'play') return;

    // A chip upgrade is due once the dust has settled, whether or not the fight ended with the camera shot.
    if (this.upgradeDue && this.rig.mode === 'play' && this.slow.phase === 'off' && r.alive) {
      this.upgradeDue = false;
      this.later(0.9, () => this.offer(() => this.resume()));
    }
    // The last-one-down shot: hands off. A tap skips it, but not the tap that won the fight.
    if (this.rig.mode === 'last') {
      const skip = f.skip && this.rig.watched > 0.9 && this.slow.phase === 'cine';
      if (skip) this.slow.stop();
      if (this.slow.phase === 'off' || skip) this.rig.release();
      r.update(time, 0, 0, this.aim.yaw, 0, false, g.current);
      g.tick(this.slow.gunDt);
      g.update(time);
      return;
    }
    if (!r.alive) {
      r.update(time, 0, 0, this.aim.yaw, 0, false, g.current);
      g.update(time);
      return;
    }

    if (f.nextWeapon) g.next();
    if (f.slot > 0) {
      const id = (['twins', 'hornet', 'loudhailer', 'longshot', 'shunt'] as WeaponId[])[f.slot - 1];
      if (id) g.switchTo(id);
    }
    if (f.reload) g.reload();

    this.aim.look(f, this.settings, this.ai, dt, this.firing);
    // Stick to world: forward is where the camera faces; right is a quarter turn clockwise from above.
    const sy = Math.sin(this.aim.yaw);
    const cy = Math.cos(this.aim.yaw);
    const mx = sy * f.moveY - cy * f.moveX;
    const mz = cy * f.moveY + sy * f.moveX;
    const len = Math.hypot(f.moveX, f.moveY);

    if (f.slowburn) this.burnPressed(mx, mz, f.device === 'touch' ? len : 0);
    // A press just before landing counts: nobody times it to the frame.
    this.jumpT = f.jump ? feel.runner.jump.early : Math.max(0, this.jumpT - dt);
    if (this.jumpT > 0 && r.canDive()) {
      this.jumpT = 0;
      if (len > feel.runner.dive.minStick) r.dive(mx, mz);
      else r.hop();
    }

    const burst = (feel.aim.burst as Record<WeaponId, number>)[g.current];
    this.aim.update(f, this.settings, this.ai, this.d.physics.ragdolls, time, burst);
    r.combat = this.ai.encounter?.active || this.heatwave ? 1 : 0;
    _w.subVectors(this.aim.point, r.chest);
    const aimYaw = Math.atan2(_w.x, _w.z);
    const aimPitch = Math.atan2(_w.y, Math.hypot(_w.x, _w.z));
    this.firing = f.fire || this.aim.painting || this.aim.pending > 0 || this.aim.autoFire;
    r.update(time, mx, mz, aimYaw, aimPitch, this.firing, g.current);
    g.tick(this.slow.gunDt);
    if (this.firing && r.aiming > 0.45 && g.fireAt(this.aim.point, time.burn)) {
      if (this.aim.pending > 0) this.aim.pending--;
      this.rig.recoil(g.def.recoil);
      if (g.def.recoil > 1) this.rig.shake(0.22);
      this.hits++;
    }
    g.update(time);
    this.collect(dt);
    this.rescue();
    this.score.setDiving(r.state === 'dive');

    if (this.exitOpen && !this.heatwave && this.levelId !== 'helipad' && this.level) {
      _v.fromArray(this.level.exit.pos);
      if (Math.hypot(_v.x - r.pos.x, _v.z - r.pos.z) < this.level.exit.radius && Math.abs(_v.y - r.pos.y) < 2.5) this.finishLevel();
    }
  }

  private jumpT = 0;
  /** Slow motion on or off. `len` > 0 (touch only: one button does both) also dives that way. */
  private burnPressed(mx: number, mz: number, len: number): void {
    const { bus } = this.d;
    const r = this.runner;
    const wantsDive = len > feel.runner.dive.minStick && r.canDive();
    if (this.slow.phase === 'on') {
      if (wantsDive && this.slow.meter > 0.08) {
        this.slow.meter -= 0.05;
        r.dive(mx, mz);
      } else this.slow.stop();
      return;
    }
    if (!this.slow.canStart()) {
      bus.emit('dryFire', { weapon: this.guns.current });
      return;
    }
    this.slow.start();
    if (wantsDive) r.dive(mx, mz);
    bus.emit('slowburn', { on: true, dive: wantsDive, pos: r.chest });
  }

  /** Over the edge (a dive off a roof): back to the last safe footing, a little worse for it. */
  private rescue(): void {
    const r = this.runner;
    if (r.mover.grounded && r.state === 'move') {
      this.safeT += this.slow.time.heroDt;
      if (this.safeT > 0.5) {
        this.safeT = 0;
        this.safe.copy(r.pos);
      }
      return;
    }
    if (r.pos.y > this.safe.y - 7 && r.pos.y > (this.level?.bounds.min[1] ?? 0) - 2.5) return;
    const hp = r.hp;
    if (this.slow.on) this.slow.stop();
    r.spawn(this.safe, r.yaw);
    r.hp = Math.max(1, hp - 18);
    r.hurt = 0.8;
    this.rig.snap(r);
  }
  private readonly safe = new Vector3();
  private safeT = 0;

  private collect(dt: number): void {
    for (const p of this.pickups) {
      if (p.taken) continue;
      if (p.view) {
        this.spin.y += dt;
        p.view.object.position.set(p.pos.x, p.pos.y + 1.0 + Math.sin(this.spin.y * 1.4) * 0.06, p.pos.z);
        p.view.object.rotation.set(0.25, this.spin.y * 0.8, 0);
      }
      if (p.pos.distanceTo(this.runner.pos) > 1.35) continue;
      if (p.kind === 'health' && this.runner.hp >= this.runner.maxHp - 1) continue;
      p.taken = true;
      if (p.view) p.view.object.visible = false;
      if (p.kind === 'health') this.runner.heal(60);
      else if (p.kind === 'burn') this.slow.refill(1);
      else {
        const id = p.kind as WeaponId;
        if (this.guns.give(id)) {
          if (!this.progress.data.guns.includes(id)) {
            this.progress.data.guns.push(id);
            this.progress.save();
          }
          this.guns.switchTo(id);
        }
      }
      this.d.bus.emit('pickup', { kind: p.kind, pos: p.pos });
    }
  }

  private idle(dt: number): void {
    const time = this.slow.time;
    if (this.mode === 'title') this.titleT += dt;
    this.firing = false;
    this.runner.combat = 0;
    this.runner.update(time, 0, 0, this.aim.yaw, 0, false, this.guns.current);
    this.guns.tick(this.slow.gunDt);
    this.guns.update(time);
  }

  private placeCamera(dt: number): void {
    if (this.mode === 'title' && this.level) this.rig.title(this.titleT + 4, this.runner.pos, this.runner.yaw);
    else this.rig.update(this.slow.time, this.runner, this.aim.yaw, this.aim.pitch);
    void dt;
  }

  private heroSeen = true;
  private pushViews(worldDt: number, heroDt: number): void {
    const r = this.runner;
    const { render } = this.d;
    if (this.heroView) {
      const pose = r.ragdoll ? r.ragdoll.pose : r.animator.pose;
      if (r.ragdoll) r.animator.updateExtras(pose, worldDt, _v.set(0.3, 0, 0.1));
      this.heroView.setPose(pose);
      if (this.held !== this.guns.current) {
        this.held = this.guns.current;
        (r.animator as Animator & { setSupport?(p: Vector3 | null): void }).setSupport?.(this.guns.def.dual ? null : this.heroGuns.view(this.held, 'r').support);
      }
      this.heroView.setFlash(r.hurt * 0.5);
      this.heroView.setGlow(RUNNER_LIGHT, 4 + 5 * this.slow.time.burn);
      const seen = !this.rig.hides(r);
      if (seen !== this.heroSeen) this.heroView.setVisible((this.heroSeen = seen));
      this.heroGuns.update(this.guns.current, this.guns.def.dual, (s, p, q) => r.animator.weaponSocket(s, p, q), r.alive && seen);
    }
    this.views.update(this.ai);
    for (const [id, g] of this.gates) {
      if (g.open === g.want) continue;
      g.open = damp(g.open, g.want, 5, worldDt);
      if (Math.abs(g.open - g.want) < 0.004) g.open = g.want;
      render.setGateOpen(id, g.open);
    }
    void heroDt;
  }

  private pushLook(dt: number): void {
    const l = this.d.render.look;
    l.time = this.slow.time;
    l.damage = this.runner.hurt;
    const hp = this.runner.hp / this.runner.maxHp;
    l.lowHealth = damp(l.lowHealth, this.runner.alive ? clamp01((0.38 - hp) / 0.38) : 0, 4, dt);
    l.flash = damp(l.flash, 0, 9, dt);
    l.dead = damp(l.dead, this.mode === 'down' || !this.runner.alive ? 1 : 0, 2.2, dt);
    l.beat = this.d.audio.beat;
    l.dof = this.rig.dof;
    l.focus = this.rig.mode === 'last' || this.rig.mode === 'down' ? this.rig.focus.distanceTo(this.d.render.camera.position) : this.runner.chest.distanceTo(this.d.render.camera.position);
    const cine = this.rig.mode === 'last' || this.rig.mode === 'down';
    l.letterbox = damp(l.letterbox, cine ? 1 : 0, 6, dt);
    l.fade = damp(l.fade, this.mode === 'loading' ? 1 : 0, 5, dt);
    for (const s of l.shocks) if (s.age < 1) s.age = Math.min(1, s.age + dt / (0.55 + s.radius * 0.05));
    const a = this.d.audio;
    const active = this.ai.encounter?.active || this.heatwave;
    if (this.mode === 'play') a.music(this.levelId, active ? clamp(0.55 + this.hud.enemiesLeft * 0.06 + (this.score.combo - 1) * 0.05, 0.55, 1) : 0.25);
  }

  private pushHud(dt: number): void {
    const h = this.hud;
    const g = this.guns;
    const r = this.runner;
    const enc = this.ai.encounter;
    h.hp = clamp01(r.hp / r.maxHp);
    h.burn = this.slow.meter;
    h.slowOn = this.slow.phase === 'on';
    h.weapon = g.current;
    h.ammo = g.mag.mag;
    h.reserve = g.mag.reserve;
    h.reloading = g.reloadT > 0 ? 1 - g.reloadT / g.reloadLen : 0;
    const own = g.owned();
    if (own.length !== h.owned.length) h.owned = own;
    h.score = this.score.total;
    h.combo = this.score.combo;
    h.comboTime = clamp01(this.score.comboT / feel.score.comboWindow);
    h.enemiesLeft = enc?.active || this.heatwave ? (enc?.left ?? 0) : 0;
    h.heat = this.heatwave ? clamp(1 + Math.floor(this.ai.wave / 2), 1, 5) : this.heat;
    h.objective = this.heatwave ? `Wave ${this.ai.wave}` : enc?.active ? enc.title : this.exitOpen ? 'Get to the way out' : 'Keep moving';
    h.reticle.visible = this.rig.mode === 'play' && r.alive;
    h.reticle.spread = g.heat;
    h.reticle.onTarget = this.aim.onTarget;
    h.boss = this.ai.bossInfo;
    h.objectiveDir = null;
    if (!enc?.active && !this.heatwave && this.level) {
      const next = this.exitOpen ? null : this.level.encounters[Math.max(0, (enc?.index ?? -1) + 1)];
      // Point along the way there, not through the walls.
      if (next) this.goal.splice(0, 3, (next.trigger.min[0] + next.trigger.max[0]) / 2, next.trigger.min[1] + 0.1, (next.trigger.min[2] + next.trigger.max[2]) / 2);
      else this.goal.splice(0, 3, ...this.level.exit.pos);
      this.goalT -= dt;
      if (this.goalT <= 0) {
        this.goalT = 0.4;
        this.goalAt.copy(this.route(this.goal));
        this.goalAt.y = Math.max(this.goalAt.y, r.pos.y) + 1.2;
      }
      h.objectiveDir = this.edgeAngle(this.goalAt);
    }
    h.threats.length = 0;
    for (const e of this.ai.enemies) {
      if (!e.present || !e.alive || !e.aware) continue;
      _w.copy(e.chest).project(this.d.render.camera);
      const behind = _w.z > 1;
      if (!behind && Math.abs(_w.x) < 0.95 && Math.abs(_w.y) < 0.95) continue;
      const k = behind ? -1 : 1;
      const m = Math.max(Math.abs(_w.x), Math.abs(_w.y), 1e-3);
      h.threats.push({ x: (_w.x * k) / m, y: (_w.y * k) / m, level: e.threat });
      if (h.threats.length >= 6) break;
    }
    this.d.ui.hud(h, dt);
  }

  private edgeAngle(p: Vector3): number | null {
    _w.copy(p).project(this.d.render.camera);
    const behind = _w.z > 1;
    if (!behind && Math.abs(_w.x) < 0.85 && Math.abs(_w.y) < 0.85) return null;
    const k = behind ? -1 : 1;
    return Math.atan2(_w.y * k, _w.x * k * this.d.render.camera.aspect);
  }

  get screen(): ScreenId {
    return this.d.ui.screen;
  }
}
