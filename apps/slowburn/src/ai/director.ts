/** Runs the fights: authored encounters with their waves, gates and checkpoints, and the endless mode. */
import { Vector3 } from 'three';
import { Mask, type Encounter, type EnemyType, type FactionId, type SpawnPoint, type Vec3Tuple } from '../core/contracts';
import { clamp } from '../core/math';
import { CFG, DIR, heatOfWave, type HeatEnemy } from './config';
import { range, T, UP, type Ctx, type Foe } from './foe';
import { NavPath } from './nav';

interface Ticket { type: EnemyType; faction: FactionId; spawn: string }
export interface EncounterState { id: string; title: string; active: boolean; left: number; index: number; total: number }
/** Puts a new foe on the floor; supplied by the pool in index.ts. `idle` ones hang about until somebody raises the alarm. */
export type Spawner = (type: EnemyType, faction: FactionId, pos: Vector3, yaw: number, idle: boolean, fade: boolean) => Foe | null;

const at = new Vector3();
const eye = new Vector3();
const START = { id: '', title: '' };
const CLEAR = { id: '', pos: new Vector3(), lastId: 0 };
const GATE = { id: '', open: false, pos: new Vector3() };
const route = new NavPath();

export class Director {
  /** What the HUD reads: the fight that is on, or the last one won (inactive). Null before the first. */
  state: EncounterState | null = null;
  /** A fight is on: bodies stay where they fell. */
  fighting = false;
  endless = false;
  wave = 0;
  /** Everyone who still has to arrive. */
  private queue: Ticket[] = [];
  private list: Encounter[] = [];
  private at = 0;
  private next = 0; // next wave of the current encounter
  private waveT = 0;
  private queueT = 0;
  private grace = 0;
  /** Knocked out since the last wave was sent. */
  private fallen = 0;
  /** Seconds left in which nobody is looking (level start, retry): people may simply be there. */
  private unseen = 0;
  /** Which of the next fight's first wave are already in place, waiting for the Runner to walk in. */
  private readonly placed = new Set<number>();
  private gates = new Map<string, boolean>();
  private closing: { id: string; wait: number }[] = [];
  private lastUse = new Map<string, number>();
  private info: EncounterState = { id: '', title: '', active: false, left: 0, index: 0, total: 0 };
  private breather = 0;
  private baseDifficulty = 1;
  private goes = 0;
  spawn: Spawner = () => null;

  load(c: Ctx): void {
    this.list = c.level?.encounters ?? [];
    this.at = 0;
    this.endless = false;
    this.wave = 0;
    this.baseDifficulty = c.difficulty;
    this.goes = 0;
    this.gates.clear();
    for (const g of c.level?.gates ?? []) this.gates.set(g.id, g.start === 'open');
    this.unseen = 0.3;
    this.standBy();
  }

  private standBy(): void {
    this.queue.length = 0;
    this.closing.length = 0;
    this.lastUse.clear();
    this.fighting = false;
    this.next = 0;
    this.waveT = this.queueT = 0;
    this.placed.clear();
    const done = this.list[this.at - 1];
    this.state = done ? this.show(done, this.at - 1, false) : null;
  }
  private show(e: Encounter, index: number, active: boolean): EncounterState {
    const s = this.info;
    s.id = e.id; s.title = e.title; s.active = active; s.index = index; s.total = this.list.length; s.left = 0;
    return s;
  }

  /** Living, waiting outside, and still to be sent. */
  left(c: Ctx): number {
    let n = this.queue.length;
    for (const f of c.foes) if (f.present && f.alive) n++;
    if (!this.endless && this.fighting) { const e = this.list[this.at]!; for (let i = this.next; i < e.waves.length; i++) n += e.waves[i]!.enemies.length; }
    return n;
  }

  update(c: Ctx): void {
    const { dt } = c;
    this.grace -= dt;
    this.unseen -= dt;
    for (let i = this.closing.length - 1; i >= 0; i--) {
      const g = this.closing[i]!;
      g.wait -= dt;
      // Never shut the Runner out of their own fight, and give anyone in the doorway a moment to clear it.
      const e = this.list[this.at];
      if ((e && !this.inside(c, e)) || (g.wait > 0 && !this.gateFree(c, g.id))) continue;
      this.closing.splice(i, 1);
      this.gate(c, g.id, false);
    }
    if (this.endless) this.runEndless(c);
    else if (this.fighting) this.runWaves(c);
    else this.watch(c);
    if (this.queue.length) this.send(c);
    if (this.state && this.fighting) this.state.left = this.left(c);
  }

  private watch(c: Ctx): void {
    const e = this.list[this.at];
    if (!e) return;
    this.takePlaces(c, e);
    if (this.grace <= 0 && c.hero.alive && this.inside(c, e)) this.start(c, e);
  }
  private inside(c: Ctx, e: Encounter): boolean {
    const p = c.hero.pos, { min, max } = e.trigger;
    return p.x >= min[0] && p.x <= max[0] && p.y >= min[1] && p.y <= max[1] && p.z >= min[2] && p.z <= max[2];
  }
  /** The first wave of the next fight is standing about before the Runner gets there, put in place while nobody can see. */
  private takePlaces(c: Ctx, e: Encounter): void {
    const wave = e.waves[0]!.enemies;
    if (this.placed.size >= wave.length) return;
    for (let i = 0; i < wave.length; i++) {
      if (this.placed.has(i)) continue;
      const x = wave[i]!, s = c.level!.spawns.find((k) => k.id === x.spawn) ?? c.level!.spawns[0];
      if (!s) return;
      if (this.unseen <= 0 && (this.visible(c, s.pos) || Math.hypot(s.pos[0] - c.hero.pos.x, s.pos[2] - c.hero.pos.z) < 6)) continue;
      this.stand(c, s, x.type);
      if (this.spawn(x.type, x.faction, at, s.yaw, true, false)) this.placed.add(i);
      if (this.unseen <= 0) return; // one a frame is plenty
    }
  }
  /** Somebody was shot at, or saw something: the fight is on, wherever the Runner is. */
  alarm(c: Ctx): void {
    const e = this.list[this.at];
    if (e && !this.fighting) this.start(c, e);
  }
  private start(c: Ctx, e: Encounter): void {
    this.fighting = true;
    this.state = this.show(e, this.at, true);
    for (const g of e.gates) if (this.gates.get(g) !== false) this.closing.push({ id: g, wait: DIR.spawn.gateWait });
    START.id = e.id; START.title = e.title;
    c.bus.emit('encounterStart', START);
    c.squad.reset();
    for (const f of c.foes) if (f.up && f.act === 'spawn') f.notice = f.actT + range(c.rng, CFG.senses.noticeFirst);
    e.waves[0]!.enemies.forEach((x, i) => { if (!this.placed.has(i)) this.queue.push({ type: x.type, faction: x.faction, spawn: x.spawn }); });
    this.next = 1;
    this.waveT = 0;
    this.fallen = 0;
  }
  private sendWave(c: Ctx, e: Encounter): void {
    c.squad.openers = 1;
    for (const x of e.waves[this.next++]!.enemies) this.queue.push({ type: x.type, faction: x.faction, spawn: x.spawn });
    this.waveT = 0;
    this.fallen = 0;
  }
  private runWaves(c: Ctx): void {
    const e = this.list[this.at]!;
    this.waveT += c.dt;
    if (this.next >= e.waves.length) return;
    const w = e.waves[this.next]!;
    let here = this.queue.length;
    for (const f of c.foes) if (f.present && f.alive) here++;
    // After the previous wave started, or as soon as few enough are left, whichever is first. "Left" means somebody has
    // gone: a boss who arrives alone is not a wave that is nearly over.
    if (this.waveT < w.delay && (here > w.whenLeft || (this.fallen === 0 && here > 0))) return;
    this.sendWave(c, e);
  }

  /* ---------------------------------------------------------------- arrivals */
  private send(c: Ctx): void {
    this.queueT -= c.dt;
    if (this.queueT > 0) return;
    let alive = 0;
    for (const f of c.foes) if (f.present && f.alive) alive++;
    const cap = this.endless ? Math.min(DIR.maxAlive, DIR.heatwave.aliveByHeat[heatOfWave(this.wave) - 1] ?? DIR.maxAlive) : DIR.maxAlive;
    if (alive >= cap) return;
    const t = this.queue[0]!;
    const s = this.doorway(c, t);
    if (!s) { this.queueT = 0.15; return; }
    const seen = this.visible(c, s.pos);
    this.stand(c, s, t.type);
    const f = this.spawn(t.type, t.faction, at, s.yaw, false, seen);
    if (!f) { this.queueT = 0.25; return; }
    this.lastUse.set(s.id, c.now);
    this.queue.shift();
    this.queueT = range(c.rng, DIR.spawn.stagger);
  }

  /** The authored spawn if the Runner cannot see it; else a hidden one nearby; else wait a moment; else the authored one anyway. */
  private doorway(c: Ctx, t: Ticket): SpawnPoint | null {
    const D = DIR.spawn, all = c.level!.spawns, own = all.find((s) => s.id === t.spawn) ?? all[0];
    if (!own) return null;
    const far = (s: SpawnPoint): number => Math.hypot(s.pos[0] - c.hero.pos.x, s.pos[2] - c.hero.pos.z);
    const busy = (s: SpawnPoint): boolean => c.now - (this.lastUse.get(s.id) ?? -9) < 0.8;
    const fits = (s: SpawnPoint): boolean => !this.visible(c, s.pos) && far(s) >= D.minDistance && !busy(s);
    if (fits(own)) return own;
    let best: SpawnPoint | null = null, v = D.hiddenSearch;
    for (const s of all) {
      if (s === own) continue;
      const d = Math.hypot(s.pos[0] - own.pos[0], s.pos[2] - own.pos[2]) + Math.abs(s.pos[1] - own.pos[1]) * 2;
      if (d >= v || !fits(s)) continue;
      // It has to lead to the fight, not to the other side of a shut gate.
      at.set(...s.pos);
      if (!c.nav.path(at, c.hero.pos, route) || route.partial) continue;
      v = d; best = s;
    }
    if (best) return best;
    return this.waveT < D.waitHidden || (busy(own) && this.waveT < D.waitHidden + 1.5) ? null : own;
  }
  private visible(c: Ctx, p: readonly number[]): boolean {
    if (!c.squad.inView(c, p[0]!, p[2]!)) return false;
    // From about where the camera is: above and behind the Runner's shoulder.
    eye.copy(c.hero.pos).addScaledVector(UP, 1.9);
    for (const h of [1.5, 0.5]) {
      const d = T.b.set(p[0]!, p[1]! + h, p[2]!).sub(eye), l = d.length();
      if (l < 0.5 || !c.physics.raycast(eye, d.multiplyScalar(1 / l), l - 0.1, Mask.Static, T.hit)) return true;
    }
    return false;
  }
  /** Writes `at`: the spawn itself, or a free bit of floor beside it. */
  private stand(c: Ctx, s: SpawnPoint, type: EnemyType): void {
    at.set(...s.pos);
    if (type === 'drone') { at.y += 2.4; return; }
    const free = (x: number, z: number): boolean => c.foes.every((f) => !f.present || !f.alive || Math.hypot(f.pos.x - x, f.pos.z - z) > 0.85 || Math.abs(f.pos.y - s.pos[1]) > 1.5);
    if (!free(at.x, at.z)) for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4 + s.yaw;
      if (c.nav.slide(at, Math.sin(a) * 1.1, Math.cos(a) * 1.1, T.c) && free(T.c.x, T.c.z)) { at.x = T.c.x; at.z = T.c.z; break; }
    }
    if (c.nav.nearest(at.x, at.y, at.z, T.c, 0.6, 0.8)) { at.x = T.c.x; at.z = T.c.z; }
  }

  /** The boss calls for help: arrives from above, counts towards the fight. */
  reinforce(c: Ctx, by: Foe, type: EnemyType, n: number): void {
    const b = c.level!.bounds, a = by.heroYaw + Math.PI * 0.5 + n * Math.PI * 0.75, r = 7 + n;
    at.set(clamp(by.pos.x + Math.sin(a) * r, b.min[0] + 1, b.max[0] - 1), Math.min(b.max[1] - 1, by.pos.y + 6), clamp(by.pos.z + Math.cos(a) * r, b.min[2] + 1, b.max[2] - 1));
    this.spawn(type, by.faction, at, by.heroYaw, false, true);
  }

  /* ---------------------------------------------------------------- endings */
  onDown(c: Ctx, f: Foe): void {
    if (!this.fighting) return;
    this.fallen++;
    const left = this.left(c);
    if (this.state) this.state.left = left;
    if (left > 0) return;
    if (this.endless) {
      const stop = this.wave % DIR.heatwave.breatherEvery === 0;
      this.breather = Math.max(this.breather, stop ? DIR.heatwave.breather : DIR.heatwave.gap);
      if (!stop) return;
      CLEAR.id = this.info.id; CLEAR.pos.copy(f.chest); CLEAR.lastId = f.id;
      c.bus.emit('encounterClear', CLEAR);
      return;
    }
    const e = this.list[this.at]!;
    this.fighting = false;
    this.info.active = false;
    this.closing.length = 0;
    for (const g of e.gates) this.gate(c, g, true);
    CLEAR.id = e.id; CLEAR.pos.copy(f.chest); CLEAR.lastId = f.id;
    c.bus.emit('encounterClear', CLEAR);
    this.at++;
    this.goes = 0;
    c.difficulty = this.baseDifficulty;
    this.standBy();
  }
  /** Back to before the trigger. The pool has already been emptied. */
  retry(c: Ctx): { pos: Vec3Tuple; yaw: number } {
    this.grace = DIR.retryGrace;
    this.unseen = 0.3;
    if (this.endless) {
      this.wave = Math.max(0, this.wave - 1);
      this.queue.length = 0;
      this.breather = DIR.heatwave.firstDelay;
      return c.level!.playerStart;
    }
    // Each go at the same fight is a little kinder than the last. Nobody needs to be told.
    this.goes++;
    c.difficulty = Math.max(0, this.baseDifficulty - Math.min(DIR.retryEase.most, this.goes * DIR.retryEase.step));
    const e = this.list[this.at] ?? this.list[this.list.length - 1];
    if (e) for (const g of e.gates) { const def = c.level!.gates.find((x) => x.id === g); if (def && this.at < this.list.length) this.gate(c, g, def.start === 'open'); }
    this.standBy();
    return e?.checkpoint ?? c.level!.playerStart;
  }

  /* ---------------------------------------------------------------- gates */
  private gate(c: Ctx, id: string, open: boolean): void {
    if (this.gates.get(id) === open) return;
    this.gates.set(id, open);
    c.physics.setGate(id, open);
    c.nav.setOpen('gate', id, open);
    const g = c.level!.gates.find((x) => x.id === id);
    GATE.id = id; GATE.open = open;
    if (g) GATE.pos.set(...g.collider.c);
    c.bus.emit('gate', GATE);
  }
  /** Nobody standing in it. */
  private gateFree(c: Ctx, id: string): boolean {
    const g = c.level!.gates.find((x) => x.id === id);
    if (!g) return true;
    const { c: p, h } = g.collider, r = DIR.spawn.gateClear, reach = Math.max(h[0], h[2]) + r;
    const near = (x: number, z: number): boolean => Math.abs(x - p[0]) < reach && Math.abs(z - p[2]) < reach && Math.hypot(Math.max(0, Math.abs(x - p[0]) - h[0]), Math.max(0, Math.abs(z - p[2]) - h[2])) < r;
    if (near(c.hero.pos.x, c.hero.pos.z)) return false;
    return !c.foes.some((f) => f.present && f.alive && near(f.pos.x, f.pos.z));
  }

  /* ---------------------------------------------------------------- endless */
  startEndless(c: Ctx): void {
    this.list = [];
    this.standBy();
    this.endless = true;
    this.fighting = true;
    this.wave = 0;
    this.breather = DIR.heatwave.firstDelay;
    this.info.id = 'heatwave'; this.info.title = DIR.heatwave.title; this.info.active = true; this.info.index = 0; this.info.total = 0; this.info.left = 0;
    this.state = this.info;
    for (const g of c.level?.gates ?? []) this.gate(c, g.id, true);
    c.squad.reset();
  }
  private runEndless(c: Ctx): void {
    const H = DIR.heatwave;
    this.waveT += c.dt;
    this.breather -= c.dt;
    if (!c.hero.alive || this.breather > 0) return;
    const left = this.left(c), fullStop = this.wave > 0 && this.wave % H.breatherEvery === 0;
    // Every third wave has to be finished; the others roll into each other.
    if (this.wave > 0 && left > (fullStop ? 0 : H.whenLeft) && this.waveT < H.timeLimit) return;
    this.wave++;
    this.waveT = 0;
    const heat = heatOfWave(this.wave), mix = H.mix[heat - 1]!, faction = H.faction[c.level!.id];
    c.difficulty = this.baseDifficulty + (heat - 1) * H.difficultyPerHeat;
    let budget = Math.min(H.budget.max, H.budget.base + H.budget.perWave * (this.wave - 1));
    const used: Partial<Record<HeatEnemy, number>> = {}, spawns = c.level!.spawns, kinds = Object.keys(mix) as HeatEnemy[];
    while (budget > 0.5 && this.queue.length < 24) {
      let total = 0;
      for (const k of kinds) if (H.cost[k] <= budget + 0.5 && (used[k] ?? 0) < (H.cap[k] ?? 99)) total += mix[k]!;
      if (total <= 0) break;
      let r = c.rng.next() * total, pick: HeatEnemy | null = null;
      for (const k of kinds) if (H.cost[k] <= budget + 0.5 && (used[k] ?? 0) < (H.cap[k] ?? 99)) { pick = k; r -= mix[k]!; if (r <= 0) break; }
      if (!pick) break;
      used[pick] = (used[pick] ?? 0) + 1;
      budget -= H.cost[pick];
      this.queue.push({ type: pick, faction, spawn: spawns.length ? spawns[c.rng.int(spawns.length)]!.id : '' });
    }
    this.info.id = `heatwave-${this.wave}`; this.info.index = heat - 1;
    this.info.title = `${H.title} ${this.wave}`;
    START.id = this.info.id; START.title = this.info.title;
    c.bus.emit('encounterStart', START);
  }
}
