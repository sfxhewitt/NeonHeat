/** Style: turns what happened into points, a combo and call-outs. */
import feel from '../../content/feel.json';
import type { EventBus, StyleKind } from '../core/contracts';
import { Vector3 } from 'three';

const S = feel.score;
interface BodyTrack {
  id: number;
  start: Vector3;
  last: number;
  splat: boolean;
  thrown: boolean;
  glass: boolean;
  juggle: number;
}

export class Score {
  total = 0;
  combo = 1;
  comboT = 0;
  bestCombo = 1;
  knockouts = 0;
  headshots = 0;
  longest = 0;
  bestJuggle = 0;
  shots = 0;
  hits = 0;
  private recent: number[] = [];
  private readonly bodies = new Map<number, BodyTrack>();
  private world = 0;
  private diving = false;
  private readonly e = { kind: 'multi' as StyleKind, label: '', points: 0, pos: new Vector3(), count: 0 };

  constructor(private readonly bus: EventBus) {
    bus.on('shot', (e) => void (e.owner === 'hero' && this.shots++));
    bus.on('bulletActor', (e) => {
      this.hits++;
      const b = this.bodies.get(e.id);
      if (b && e.airborne && !e.killed) {
        b.juggle++;
        this.bestJuggle = Math.max(this.bestJuggle, b.juggle);
        if (b.juggle >= 2) this.style('juggle', `JUGGLE x${b.juggle}`, S.juggle * b.juggle, e.pos, b.juggle);
      }
      if (e.killed && e.zone === 'head') {
        this.headshots++;
        this.style('headshot', 'HEADSHOT', S.headshot, e.pos, 1);
      }
    });
    bus.on('enemyDown', (e) => {
      this.knockouts++;
      this.bodies.set(e.id, { id: e.id, start: e.pos.clone(), last: this.world, splat: false, thrown: false, glass: false, juggle: 0 });
      this.combo = Math.min(S.comboMax, this.combo + S.comboStep);
      this.bestCombo = Math.max(this.bestCombo, this.combo);
      this.comboT = S.comboWindow;
      this.add(S.knockout);
      if (e.weapon === 'explosion') this.style('explosive', 'BLOWN AWAY', S.explosive, e.pos, 1);
      if (e.weapon === 'physics') this.style('bowled', 'BOWLED OVER', S.bowled, e.pos, 1);
      if (this.diving) this.style('dive', 'IN FLIGHT', S.dive, e.pos, 1);
      this.recent.push(this.world);
      this.recent = this.recent.filter((t) => this.world - t < 1.2);
      const n = this.recent.length;
      if (n >= 2) this.style('multi', n === 2 ? 'DOUBLE' : n === 3 ? 'TRIPLE' : n === 4 ? 'QUADRUPLE' : `${n} AT ONCE`, S.multi * (n - 1), e.pos, n);
    });
    bus.on('bodyImpact', (e) => {
      const b = this.bodies.get(e.id);
      if (!b || b.splat || e.speed < S.splatSpeed || Math.abs(e.normal.y) > 0.6) return;
      b.splat = true;
      this.style('wallsplat', 'WALLPAPERED', S.wallsplat, e.pos, 1);
    });
    bus.on('launch', (e) => {
      if (e.hits >= 3) this.style('airborne', `${e.hits} HITS BANKED`, 25 * e.hits, e.pos, e.hits);
    });
  }

  /** A body went through a pane. */
  throughGlass(id: number, pos: Vector3): void {
    const b = this.bodies.get(id);
    if (!b || b.glass) return;
    b.glass = true;
    this.style('throughglass', 'THROUGH THE GLASS', S.throughglass, pos, 1);
  }

  track(id: number, pos: Vector3): void {
    const b = this.bodies.get(id);
    if (!b || b.thrown) return;
    const d = Math.hypot(pos.x - b.start.x, pos.z - b.start.z);
    if (d > this.longest) this.longest = d;
    if (d > S.longThrow) {
      b.thrown = true;
      this.style('longthrow', `${Math.round(d)} METRES`, S.longthrow, pos, Math.round(d));
    }
  }

  lastDown(pos: Vector3): void {
    this.style('lastdown', 'LAST ONE DOWN', S.lastdown, pos, 1);
  }

  setDiving(v: boolean): void {
    this.diving = v;
  }

  update(worldDt: number): void {
    this.world += worldDt;
    if (this.comboT > 0) {
      this.comboT -= worldDt;
      if (this.comboT <= 0) this.combo = 1;
    }
  }

  reset(): void {
    this.total = this.knockouts = this.headshots = this.longest = this.bestJuggle = this.shots = this.hits = 0;
    this.combo = this.bestCombo = 1;
    this.comboT = 0;
    this.recent.length = 0;
    this.bodies.clear();
  }

  private add(p: number): void {
    this.total += Math.round(p * this.combo);
  }

  private style(kind: StyleKind, label: string, points: number, pos: Vector3, count: number): void {
    this.add(points);
    this.comboT = Math.max(this.comboT, S.comboWindow * 0.6);
    const e = this.e;
    e.kind = kind;
    e.label = label;
    e.points = Math.round(points * this.combo);
    e.pos.copy(pos);
    e.count = count;
    this.bus.emit('style', e);
  }
}
