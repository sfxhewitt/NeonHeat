/**
 * FX: everything that flies, burns, breaks, rains or glows. createFx(render, bus) listens to the game's events and turns
 * them into pooled GPU particles; update(time) moves the clock. Look and numbers: content/fx.json. Test page: labs/fx.html.
 *
 * Draw calls: lit world: debris, marks, panes, pieces of glass. After it: weather, smoke, sparks, glows, bullets.
 * Distortion buffer: bent air, bent glass, rain lenses (Slowburn only). Twelve when everything happens at once.
 */
import { Mesh, Scene, Vector3 } from 'three';
import { assetBase, loadJson } from '../assets/load';
import type { BulletView, EventBus, FactionId, FxApi, GameEvents, LevelData, PropDef, RenderApi, Surface, TimeState } from '../core/contracts';
import { clamp, clamp01, Rng } from '../core/math';
import { Bullets } from './bullets';
import { Burst } from './burst';
import { cfg } from './config';
import { Decals } from './decals';
import { Distort } from './distort';
import { Env } from './env';
import { Glass } from './glass';
import { Glows } from './glows';
import { makeGrain } from './grain';
import { Pieces } from './pieces';
import type { Pool } from './pool';
import { Puffs } from './puffs';
import { Solids } from './solids';
import { Sparks } from './sparks';
import { loadTextures } from './textures';
import { Weather } from './weather';

const UP = new Vector3(0, 1, 0);
const _p = new Vector3();
const _d = new Vector3();
const _s = new Vector3();
const _n = new Vector3();

const CYAN: readonly number[] = [0.17, 0.9, 1.0];
const PICKUP: Record<string, readonly number[]> = { health: [0.25, 1.0, 0.45], burn: CYAN };

interface Vent {
  p: Vector3;
  d: Vector3;
  power: number;
  next: number;
}

export interface FxStats {
  /** Instances alive or waiting per pool, and the most there have been. */
  live: Record<string, number>;
  peak: Record<string, number>;
  calls: number;
}

export class Fx implements FxApi {
  bullets: readonly BulletView[] = [];
  /** Optional: the Runner's chest, so the dive trail follows the real path. Without it the path is guessed. */
  hero: Vector3 | null = null;
  readonly stats: FxStats = { live: {}, peak: {}, calls: 0 };

  private env!: Env;
  private burst!: Burst;
  private puffs!: Puffs;
  private sparks!: Sparks;
  private glows!: Glows;
  private solids!: Solids;
  private pieces!: Pieces;
  private decals!: Decals;
  private distort!: Distort;
  private rounds!: Bullets;
  private glass!: Glass;
  private weather!: Weather;
  private readonly rng = new Rng(9091);
  private props: Record<string, Pick<PropDef, 'breaks' | 'half' | 'surface'>> = {};
  private ready = false;
  private level: LevelData | null = null;

  private readonly factionOf = new Map<number, readonly number[]>();
  private common: readonly number[] = cfg.factions.kurogane!;
  private readonly pickups: { p: Vector3; slots: number[] }[] = [];
  private vents: Vent[] = [];

  /* a barrel that has been working hard smokes when it stops */
  private readonly muzzle = new Vector3();
  private barrelHeat = 0;
  private lastShot = -99;
  private threads = 0;
  private side = 1;

  /* the dive */
  private readonly from = new Vector3();
  private readonly along = new Vector3();
  private readonly lastTrail = new Vector3();
  private diveAt = -99;
  private laserAt = -99;
  /** The Runner's velocity as the world sees it (they are quicker than the world in Slowburn). */
  private readonly drift = new Vector3();
  private readonly was = new Vector3();

  constructor(private readonly render: RenderApi, private readonly bus: EventBus) {}

  async init(): Promise<void> {
    const { render, rng } = this;
    const q = render.quality;
    const linear = q.msaa === 0;
    const extra = render.shared as unknown as Record<string, unknown>;
    const shadow = !!extra.tShadow && !!extra.uKeyMatrix;
    const [tex, props] = await Promise.all([
      loadTextures(render.gl),
      loadJson<Record<string, PropDef>>(`${assetBase()}props/props.json`).catch(() => ({}) as Record<string, PropDef>),
    ]);
    this.props = props;
    const env = (this.env = new Env(render, makeGrain()));
    const k = clamp(q.particles, 0.35, 1);
    const n = (x: number): number => Math.max(8, Math.round(x * k));
    const P = cfg.pools;
    this.puffs = new Puffs(env, tex, n(P.puffs), rng, { shadow });
    this.sparks = new Sparks(env, n(P.sparks), rng);
    this.glows = new Glows(env, P.glows, rng);
    this.solids = new Solids(env, n(P.solids), rng, linear);
    this.pieces = new Pieces(env, rng, linear);
    this.decals = new Decals(env, tex, n(P.decals), rng, linear);
    this.distort = new Distort(env, P.warps);
    this.rounds = new Bullets(env, this.distort);
    this.glass = new Glass(env, this.decals, this.distort.uvPerM, rng, linear);
    this.weather = new Weather(env, this.distort.uvPerM, shadow);
    this.burst = new Burst(env, { puffs: this.puffs, sparks: this.sparks, glows: this.glows, solids: this.solids, warps: this.distort, decals: this.decals, pieces: this.pieces }, rng);
    this.all = [this.puffs.pool, this.sparks.pool, this.glows.pool, this.solids.pool, this.decals.pool, this.distort.pool, this.rounds.pool, ...[...this.pieces.families.values()].map((f) => f.pool)];
    this.listen();
    await this.warm();
    this.ready = true;
    if (this.level) this.loadLevel(this.level);
  }

  /** Builds every shader now, so the first shot of a fight does not hitch. */
  private async warm(): Promise<void> {
    const s = new Scene();
    for (const m of [...this.all.map((p) => p.mesh), ...this.glass.meshes, this.weather.mesh, this.weather.lens]) s.add(new Mesh(m.geometry, m.material));
    await this.render.gl.compileAsync(s, this.render.camera);
  }

  /** Prop table for break pieces when it is not in props.json (labs). */
  setPropDefs(defs: Record<string, PropDef>): void {
    this.props = { ...this.props, ...defs };
  }

  loadLevel(level: LevelData): void {
    this.level = level;
    if (!this.ready) return;
    this.clear();
    this.env.loadLevel(level);
    this.decals.loadLevel(level);
    this.glass.loadLevel(level);
    this.weather.loadLevel(level);
    this.factionOf.clear();
    const count = new Map<FactionId, number>();
    for (const e of level.encounters) for (const w of e.waves) for (const x of w.enemies) count.set(x.faction, (count.get(x.faction) ?? 0) + 1);
    let best = 0;
    for (const [f, c] of count) if (c > best) {
      best = c;
      this.common = cfg.factions[f]!;
    }
    this.pickups.length = 0;
    for (const p of level.pickups) this.addPickup(p.kind, new Vector3(...p.pos));
    this.vents = (cfg.vents[level.id] ?? []).map((v) => ({ p: new Vector3(v[0], v[1], v[2]), d: new Vector3(v[3], v[4], v[5]).normalize(), power: v[6], next: this.rng.next() }));
    for (const p of level.props) if (/vent|grate|steam|manhole|kettle|pot_|urn/.test(p.type)) this.vents.push({ p: new Vector3(p.pos[0], p.pos[1] + 0.1, p.pos[2]), d: new Vector3(0, 1, 0), power: 0.8, next: this.rng.next() });
  }

  clear(): void {
    if (!this.ready) return;
    for (const p of this.all) p.clear();
    this.glass.clear();
    this.rounds.clear();
    this.env.clear();
    this.weather.hide();
    this.pickups.length = 0;
    this.barrelHeat = 0;
    this.threads = 0;
    this.diveAt = -99;
    if (this.level) this.weather.mesh.visible = this.weather.count > 0;
  }

  /** Every pool, in the order `measure` names them. */
  private all: Pool[] = [];

  /* ---------------------------------------------------------------- frame */
  update(time: TimeState): void {
    if (!this.ready) return;
    const { env } = this;
    this.render.camera.updateMatrixWorld();
    env.update(time);
    const res = this.render.shared.uResolution.value;
    const px = (env.u.uPx as { value: number }).value;
    this.distort.uvPerM.set(1 / (px * Math.max(1, res.x)), 1 / (px * Math.max(1, res.y)));
    const chest = this.chest;
    if (chest) {
      if (time.worldDt > 1e-5) this.drift.subVectors(chest, this.was).divideScalar(time.worldDt).clampLength(0, 30);
      this.was.copy(chest);
    }
    this.rounds.update(this.bullets);
    this.smokeBarrel(time.worldDt);
    this.trailDive();
    this.steam(time.worldDt);
    this.weather.update();
    this.glass.update();
    let calls = 0;
    for (const p of this.all) {
      p.flush(env.now);
      if (p.mesh.visible) calls++;
    }
    this.stats.calls = calls + this.glass.calls + (this.weather.mesh.visible ? 1 : 0) + (this.weather.lens.visible ? 1 : 0);
  }

  /** For the lab and budget checks. */
  measure(): FxStats {
    const { live, peak } = this.stats;
    const names = ['puffs', 'sparks', 'glows', 'solids', 'decals', 'warps', 'bullets', ...this.pieces.families.keys()];
    this.all.forEach((p, i) => {
      live[names[i]!] = p.live;
      peak[names[i]!] = p.peak;
    });
    live.pieces = this.glass.pieces;
    live.weather = this.weather.count;
    return this.stats;
  }

  /* ---------------------------------------------------------------- events */
  private listen(): void {
    const on = <K extends keyof GameEvents>(name: K, fn: (e: GameEvents[K]) => void): void => void this.bus.on(name, fn);
    on('shot', (e) => this.shot(e));
    on('bulletWorld', (e) => this.hitWorld(e));
    on('bulletActor', (e) => this.hitBody(e));
    on('launch', (e) => this.launch(e));
    on('bodyImpact', (e) => this.slam(e));
    on('propImpact', (e) => {
      if (e.speed < 3.2) return;
      this.skin(e.surface);
      const f = this.env.ground.floorBelow(e.pos.x, e.pos.y, e.pos.z, 0.3);
      this.burst.at(e.pos, UP, null).play(Math.abs(e.pos.y - f) < 0.6 ? 'stepDust' : 'knock', clamp(e.speed / 6, 0.4, 1.2), 0.9);
    });
    on('propBreak', (e) => this.propBreak(e));
    on('glassHit', (e) => {
      this.glass.hit(e.id, e.pos, e.crack);
      const w = this.glass.panes.get(e.id);
      this.skin('glass');
      if (w) _n.copy(w.n).multiplyScalar(w.n.dot(e.dir) > 0 ? -1 : 1);
      else _n.copy(e.dir).negate();
      this.burst.at(e.pos, _n, e.dir).play('hitGlass', 0.9);
    });
    on('glassBreak', (e) => this.glassBreak(e));
    on('neonBreak', (e) => {
      this.env.neonOff(e.id);
      const peak = Math.max(...e.color, 1e-3);
      this.burst.light = [e.color[0] / peak, e.color[1] / peak, e.color[2] / peak];
      const s = this.level?.neon.find((n) => n.id === e.id);
      const h = s?.half ?? [1, 1, 1];
      // Towards whoever is watching, square to the length of the tube: that is always the open side.
      const long = h[0] >= h[1] && h[0] >= h[2] ? 0 : h[1] >= h[2] ? 1 : 2;
      _n.subVectors(this.env.eye, e.pos).setComponent(long, 0);
      _n.y *= 0.3;
      if (_n.lengthSq() < 1e-4) _n.set(0, -1, 0);
      _n.normalize();
      this.burst.at(_p.copy(e.pos).addScaledVector(_n, 0.07), _n, null).play('neonGo');
    });
    on('explosion', (e) => this.explode(e));
    on('slowburn', (e) => {
      const f = this.env.ground.floorBelow(e.pos.x, e.pos.y, e.pos.z);
      this.dustOf('concrete');
      this.burst.at(e.pos, UP, null).play(e.on ? 'slowOn' : 'slowOff', 1, e.pos.y - f > 2.2 ? 0.9 : 1);
    });
    on('dive', (e) => {
      this.from.copy(e.pos);
      this.along.copy(e.dir).setY(0).normalize();
      this.diveAt = this.env.now;
      this.lastTrail.copy(e.pos).setY(e.pos.y + 0.8);
      this.dustOf('concrete');
      this.burst.at(_p.copy(e.pos).setY(e.pos.y + 0.12), UP, this.along);
      this.burst.play('diveStart');
    });
    on('land', (e) => {
      if (e.speed < 1.5) return;
      const k = clamp(e.speed / 6, 0.4, 1.5);
      this.dustOf(e.surface);
      this.burst.at(e.pos, UP, null).play(this.wetAt(e.pos, e.surface) ? 'landWet' : 'land', k, 0.7 + 0.3 * k);
    });
    on('footstep', (e) => {
      if (e.speed < 2.6 || (e.who !== 'hero' && this.rng.next() < 0.5)) return;
      const wet = this.wetAt(e.pos, e.surface);
      if (!wet && (e.speed < 4.2 || e.surface === 'metal' || e.surface === 'marble' || e.surface === 'tile')) return;
      this.dustOf(e.surface);
      this.burst.at(e.pos, UP, null).play(wet ? 'stepWet' : 'stepDust', clamp(e.speed / 5, 0.5, 1.1), 0.9);
    });
    on('pickup', (e) => {
      this.burst.light = PICKUP[e.kind] ?? CYAN;
      let best = -1;
      let near = 4;
      this.pickups.forEach((p, i) => {
        const d = p.p.distanceTo(e.pos);
        if (d < near) {
          near = d;
          best = i;
        }
      });
      if (best >= 0) for (const s of this.pickups.splice(best, 1)[0]!.slots) this.glows.end(s);
      this.burst.at(_p.copy(e.pos).setY(e.pos.y + 0.6), UP, null).play('pick');
    });
    on('nearMiss', (e) => this.burst.at(e.pos, null, e.dir).play('near'));
    on('heroHurt', (e) => {
      const c = this.chest;
      if (!c) return;
      this.burst.at(c, _n.copy(e.dir).negate(), e.dir).play('hurt', clamp(e.amount / 14, 0.5, 1.4));
    });
    on('enemyAlert', (e) => void this.factionOf.set(e.id, cfg.factions[e.faction]!));
    on('enemyDown', (e) => {
      this.factionOf.set(e.id, cfg.factions[e.faction]!);
      this.burst.light = cfg.factions[e.faction]!;
      if (e.type !== 'drone') this.burst.at(_p.copy(e.pos).setY(e.pos.y + (e.airborne ? 0 : 1.1)), UP, null).play('lightsOut', 1);
    });
    on('sniperAim', (e) => {
      if (this.env.now - this.laserAt < 0.02 * this.env.scale) return;
      this.laserAt = this.env.now;
      _d.subVectors(e.to, e.from);
      const s = cfg.glows.laser!;
      this.glows.emit(s, e.from.x, e.from.y, e.from.z, _d.x, _d.y, _d.z, 0.8 + e.charge, 0, null, 0.35 + e.charge * e.charge * 2.2);
    });
  }

  /** Colours of what was hit. */
  private skin(s: Surface): (typeof cfg.surfaces)[string] {
    const x = cfg.surfaces[s] ?? cfg.surfaces.concrete!;
    this.burst.surface = x.bare;
    return x;
  }
  private dustOf(s: Surface): void {
    this.burst.surface = (cfg.surfaces[s] ?? cfg.surfaces.concrete!).bare;
  }
  private wetAt(p: Vector3, s: Surface): boolean {
    return s === 'water' || ((this.level?.weather.rain ?? 0) > 0.15 && this.env.ground.openSky(p.x, p.y, p.z));
  }

  private shot(e: GameEvents['shot']): void {
    const g = cfg.guns[e.weapon] ?? cfg.guns.gunner!;
    const hero = e.owner === 'hero';
    this.burst.at(e.pos, e.dir, e.dir);
    if (hero) {
      this.burst.haste = 1 - 0.62 * this.env.burn;
      this.burst.carry.copy(this.drift);
    }
    this.burst.play(g.muzzle, 1);
    this.burst.carry.set(0, 0, 0);
    if (hero) {
      this.muzzle.copy(e.pos);
      this.lastShot = this.env.now;
      this.barrelHeat = Math.min(1.4, this.barrelHeat + g.smoke);
      this.threads = 0;
    }
    const d = e.pos.distanceTo(this.env.eye);
    if (!g.case || d > 16) return;
    // Out of the port: to the right (the left gun of a pair throws left), up and a little back.
    _s.crossVectors(e.dir, UP);
    if (_s.lengthSq() < 1e-4) _s.set(1, 0, 0);
    _s.normalize();
    if (e.weapon === 'twins') this.side = -this.side;
    else this.side = 1;
    const k = this.side * this.rng.range(1.5, 2.6);
    const spec = cfg.solids[g.case]!;
    const back = g.case === 'brass' ? 0.16 : 0.34;
    _p.copy(e.pos).addScaledVector(e.dir, -back).addScaledVector(_s, this.side * 0.03).addScaledVector(UP, 0.02);
    const floor = this.env.ground.floorBelow(_p.x, _p.y, _p.z);
    this.solids.emit(spec, _p.x, _p.y, _p.z, _s.x * k - e.dir.x * 0.5, 1.5 + this.rng.next() * 1.2, _s.z * k - e.dir.z * 0.5, floor);
  }

  /** A thread of smoke from the last place the barrel was, a moment after the shooting stops. Wind lays it over and tears it. */
  private smokeBarrel(dt: number): void {
    const since = this.env.now - this.lastShot;
    const wind = this.level?.weather.wind ?? [0, 0];
    const gale = Math.hypot(wind[0], wind[1]);
    if (since > 0.09 && since < 0.7 && this.barrelHeat > 0.32 && this.threads < (gale > 1 ? 1 : 2)) {
      this.threads++;
      const p = this.muzzle;
      this.puffs.emit(cfg.puffs.thread!, p.x, p.y, p.z, (this.rng.next() - 0.5) * 0.05 + wind[0] * 0.07, 0.08, (this.rng.next() - 0.5) * 0.05 + wind[1] * 0.07, 0.6 + this.barrelHeat * 0.4, (this.threads - 1) * 0.12);
    }
    if (since > 0.12) this.barrelHeat = Math.max(0, this.barrelHeat - dt * 1.4);
  }

  private hitWorld(e: GameEvents['bulletWorld']): void {
    if (e.weapon === 'shunt') return; // its blast says it all
    const x = this.skin(e.surface);
    const g = cfg.guns[e.weapon];
    const p = g?.power ?? 1;
    this.burst.at(e.pos, e.normal, e.dir).play(x.hit, p, 0.72 + 0.28 * p);
  }

  private hitBody(e: GameEvents['bulletActor']): void {
    this.burst.light = this.factionOf.get(e.id) ?? this.common;
    const p = cfg.guns[e.weapon]?.power ?? 1;
    _n.copy(e.dir).negate();
    this.burst.at(e.pos, _n, e.dir).play(e.zone === 'head' ? 'hitArmourHead' : 'hitArmour', p * (e.killed ? 1.5 : 1), (0.8 + 0.2 * p) * (e.killed ? 1.15 : 1));
  }

  private launch(e: GameEvents['launch']): void {
    this.burst.light = this.factionOf.get(e.id) ?? this.common;
    const k = clamp(e.speed / 11, 0.5, 1.5);
    this.dustOf('concrete');
    this.burst.at(e.pos, e.dir, e.dir).play('launch', k, 0.8 + 0.35 * k);
    const f = this.env.ground.floorBelow(e.pos.x, e.pos.y, e.pos.z);
    if (e.pos.y - f < 1.7) this.burst.at(_p.copy(e.pos).setY(f + 0.05), UP, e.dir).play('kickUp', k, 0.9);
  }

  private slam(e: GameEvents['bodyImpact']): void {
    const x = this.skin(e.surface);
    const hard = e.speed;
    this.burst.at(e.pos, e.normal, null);
    if (hard > 6.2) {
      const k = clamp((hard - 4) / 7, 0.5, 1.4);
      this.burst.play(x.slam, k, 0.72 + 0.3 * k);
      if (e.surface === 'metal' || e.surface === 'marble' || e.surface === 'tile') return;
      if (Math.abs(e.normal.y) < 0.5) {
        // What comes off a wall lands at its foot.
        const f = this.env.ground.floorBelow(e.pos.x + e.normal.x * 0.4, e.pos.y, e.pos.z + e.normal.z * 0.4);
        if (e.pos.y - f < 3.5) {
          this.burst.at(_p.set(e.pos.x + e.normal.x * 0.3, f + 0.06, e.pos.z + e.normal.z * 0.3), UP, null);
          this.burst.wait = Math.sqrt((2 * Math.max(0.1, e.pos.y - f)) / 9.8);
          this.burst.play('stepDust', 1.2, 1.6);
        }
      }
    } else if (hard > 2.6) this.burst.play('knock', clamp(hard / 5, 0.5, 1.2), 0.7 + hard * 0.06);
  }

  private propBreak(e: GameEvents['propBreak']): void {
    const d = this.props[e.type];
    const kind = d?.breaks ?? (/crate|box|pallet|table|stool/.test(e.type) ? 'planks' : /card|paper|carton/.test(e.type) ? 'card' : /bottle|lamp|glass/.test(e.type) ? 'glass' : /stone|pot|planter|bust|vase/.test(e.type) ? 'stone' : /barrel|can|drum|gas/.test(e.type) ? 'metal' : 'plastic');
    this.skin(d?.surface ?? 'plastic');
    const size = d ? clamp(((d.half[0] + d.half[1] + d.half[2]) / 3) * 2.6, 0.45, 1.7) : 0.9;
    this.burst.at(e.pos, UP, null);
    this.burst.carry.copy(e.vel).multiplyScalar(0.55).clampLength(0, 7);
    this.burst.play(cfg.breaks[kind] ?? 'breakPlastic', 1, size);
    this.burst.carry.set(0, 0, 0);
  }

  private glassBreak(e: GameEvents['glassBreak']): void {
    const w = this.glass.break(e.id, e.pos, e.dir, e.force);
    if (!w) return;
    this.skin('glass');
    const k = clamp(e.force / 7, 0.5, 1.4);
    const { size, kind } = w.pane;
    this.burst.at(e.pos, w.n, e.dir).play('glassGo', k * clamp(Math.sqrt(size[0] * size[1]) / 2.2, 0.6, 1.3), 1);
    if (kind === 'tank') this.burst.play('tankGo', 1, 1);
    // A second, slower fall of dust from the whole sheet as the hanging pieces let go.
    const g = cfg.sparks.glitter!;
    const n = Math.round(46 * this.render.quality.particles);
    for (let i = 0; i < n; i++) {
      _p.set(w.pane.pos[0], w.pane.pos[1], w.pane.pos[2]).addScaledVector(w.x, (this.rng.next() - 0.5) * size[0]).addScaledVector(w.y, (this.rng.next() - 0.5) * size[1]);
      const f = this.env.ground.floorBelow(_p.x, _p.y, _p.z);
      this.sparks.emit(g, _p.x, _p.y, _p.z, (this.rng.next() - 0.5) * 0.9 + e.dir.x * 0.5 * k, (this.rng.next() - 0.3) * 0.8, (this.rng.next() - 0.5) * 0.9 + e.dir.z * 0.5 * k, f, 0.04 + this.rng.next() * 0.4);
    }
  }

  private explode(e: GameEvents['explosion']): void {
    const { burst } = this;
    this.dustOf('concrete');
    burst.at(e.pos, UP, null);
    const f = this.env.ground.floorBelow(e.pos.x, e.pos.y, e.pos.z, 0.3);
    const low = e.pos.y - f < 1.6;
    let wait = 0;
    if (e.kind === 'shunt') {
      const k = e.radius / 4.2;
      burst.play('blastShuntIn', 1, k);
      burst.wait = wait = 0.05;
      burst.play('blastShunt', e.power, k);
    } else if (e.kind === 'drone') burst.play('blastDrone', e.power, clamp(e.radius / 3, 0.7, 1.6));
    else if (e.kind === 'boss') {
      burst.play('blastBarrel', 1.3, (e.radius / 4.6) * 1.05);
      for (let i = 0; i < 4; i++) {
        _p.set(e.pos.x + (this.rng.next() - 0.5) * 2.6, e.pos.y + this.rng.next() * 1.6, e.pos.z + (this.rng.next() - 0.5) * 2.6);
        burst.at(_p, UP, null);
        burst.wait = 0.10 + i * 0.13 + this.rng.next() * 0.05;
        burst.play('blastDrone', 1, 1.2);
      }
    } else burst.play('blastBarrel', e.power, e.radius / 4.6);
    burst.wait = 0;
    if (low) {
      burst.at(_p.set(e.pos.x, f, e.pos.z), UP, null);
      burst.wait = wait;
      burst.play('scorched', 1, clamp(e.radius / 4.6, 0.4, 1.4));
      burst.wait = 0;
    }
  }

  /** Where the Runner's chest is, if anybody told us. */
  private get chest(): Vector3 | null {
    return this.hero ?? (this.render.look as { hero?: Vector3 | null }).hero ?? null;
  }

  /** Torn air, hair-thin streaks and shed water along the dive: on the Runner's real path, else on that of an ordinary dive. */
  private trailDive(): void {
    const t = this.env.now - this.diveAt;
    if (t < 0 || t > 0.42) return;
    const chest = this.chest;
    if (chest) _p.copy(chest);
    else {
      // The Runner is quicker than the world while it burns.
      const own = t * (1 + 1.8 * this.env.burn);
      if (own > 0.75) return;
      _p.copy(this.from).addScaledVector(this.along, own * 7.2);
      _p.y += 0.8 + 2.6 * own - 3.6 * own * own;
    }
    const gone = _p.distanceTo(this.lastTrail);
    if (gone < 0.22 || gone > 2) {
      if (gone > 2) this.lastTrail.copy(_p);
      return;
    }
    _d.subVectors(_p, this.lastTrail).divideScalar(gone);
    this.lastTrail.copy(_p);
    this.burst.at(_p, UP, _d);
    this.burst.carry.copy(_d).multiplyScalar(1.1);
    this.burst.play('diveTrail');
    this.burst.carry.set(0, 0, 0);
  }

  private addPickup(kind: string, p: Vector3): void {
    const c = PICKUP[kind] ?? CYAN;
    const slots = [
      this.glows.emit(cfg.glows.pickPool!, p.x, p.y + 0.02, p.z, 0, 1, 0, 1, 0, c),
      this.glows.emit(cfg.glows.pickBeam!, p.x, p.y + 0.02, p.z, 0, 1.7, 0, 1, 0, c),
    ];
    this.pickups.push({ p, slots });
  }

  /** Vents and manholes breathe; anything weaker than 0.4 is a hot bowl and gives a thread instead. */
  private steam(dt: number): void {
    for (const v of this.vents) {
      const small = v.power < 0.4;
      v.next -= dt * (small ? 1 : v.power);
      if (v.next > 0) continue;
      v.next = small ? 1.1 + this.rng.next() * 0.7 : 0.55 + this.rng.next() * 0.35;
      if (v.p.distanceTo(this.env.eye) > (small ? 11 : 30)) continue;
      const j = small ? 0.02 : 0.1;
      const k = small ? 0.12 : 0.5;
      this.puffs.emit(small ? cfg.puffs.thread! : cfg.puffs.steam!, v.p.x + (this.rng.next() - 0.5) * j, v.p.y, v.p.z + (this.rng.next() - 0.5) * j, v.d.x * k, v.d.y * k, v.d.z * k, small ? 0.8 : 0.5 + 0.75 * clamp01(v.power));
    }
  }
}

export function createFx(render: RenderApi, bus: EventBus): Fx {
  return new Fx(render, bus);
}
