/**
 * The bit of the brain they share: who may attack right now, the rhythm of the fight (pin, push, breathe), who goes
 * round the side, who shouts, and what seeing a friend go through a window does to a person.
 */
import type { Vector3 } from 'three';
import { angleDelta, clamp } from '../core/math';
import { atDifficulty, CFG } from './config';
import { range, T, type Ctx, type Foe } from './foe';

export type Beat = 'pin' | 'push' | 'breathe';

export class Squad {
  beat: Beat = 'pin';
  shooters = 0;
  swingers = 0;
  maxShooters = 3;
  maxSwingers = 2;
  living = 0;
  /** How many of the next to notice the Runner shoot first and find cover later. */
  openers = 0;
  /** Bursts so far in this fight: the first couple are only a warning. */
  warned = 0;
  /** World seconds since anyone last had eyes on the Runner. */
  unseen = 0;
  private beatT = 0;
  private gap = 0;
  private flankT = 0;
  private callT = 0;
  private fewT = 0;
  private dirX = 0;
  private dirZ = 0;
  private readonly alert = { id: 0, pos: null as unknown as Vector3, faction: 'kurogane' as Foe['faction'] };

  reset(): void {
    this.beat = 'pin';
    this.shooters = this.swingers = this.warned = 0;
    this.beatT = this.gap = this.callT = this.fewT = this.unseen = 0;
    this.flankT = CFG.squad.flankEvery * 0.6;
    this.openers = CFG.squad.openers;
  }

  update(c: Ctx): void {
    const { dt, foes, hero } = c, S = CFG.squad;
    this.gap -= dt;
    this.callT -= dt;
    this.flankT -= dt;
    this.beatT -= dt;
    this.unseen += dt;
    let n = 0, x = 0, z = 0, shoot = 0, swing = 0, boss = false;
    for (const f of foes) {
      if (!f.present || !f.alive) continue;
      n++;
      const dx = f.pos.x - hero.pos.x, dz = f.pos.z - hero.pos.z, d = Math.hypot(dx, dz) || 1;
      x += dx / d; z += dz / d;
      if (f.type === 'boss') boss = true;
      if (f.token === 1) shoot++;
      if (f.token === 2) swing++;
      if (f.sees) this.unseen = 0;
    }
    this.living = n;
    this.shooters = shoot;
    this.swingers = swing;
    const l = Math.hypot(x, z) || 1;
    this.dirX = x / l; this.dirZ = z / l;
    if (this.unseen > CFG.aim.firstMissAfter) this.warned = 0;

    if (this.beatT <= 0) this.nextBeat(c);
    this.maxShooters = Math.max(1, Math.round(atDifficulty(CFG.difficulty.shooters, c.difficulty)) - (this.beat === 'breathe' ? S.breatheTokens : 0));
    if (boss) this.maxShooters = Math.min(this.maxShooters, S.withBoss); // it is his show
    this.maxSwingers = Math.max(1, Math.round(atDifficulty(CFG.difficulty.swingers, c.difficulty)));

    // The last couple stop hiding and come looking: nobody enjoys a game of hide and seek.
    this.fewT = n > 0 && c.director.left(c) <= S.huntWhenLeft ? this.fewT + dt : 0;
    if (this.fewT > S.huntAfter) for (const f of foes) if (f.up && f.role === 'none' && f.type !== 'sniper') f.role = 'hunt';

    if (this.flankT <= 0 && n >= 3) this.sendFlanker(c);
    if (!hero.alive) return;
    if (this.gap <= 0 && shoot < this.maxShooters && c.heroHurtT > 0.35) this.grant(c, 1);
    if (swing < this.maxSwingers) this.grant(c, 2);
  }

  private nextBeat(c: Ctx): void {
    const S = CFG.squad;
    this.beat = this.living < 3 ? 'pin' : this.beat === 'pin' ? 'push' : this.beat === 'push' ? 'breathe' : 'pin';
    this.beatT = range(c.rng, S[this.beat]);
    if (this.beat !== 'push') return;
    // Two or three leave cover together: loud, brave, and exactly what Slowburn is for.
    let sent = 0;
    for (let k = 0; k < S.pushers; k++) {
      let best: Foe | null = null, v = 1e9;
      for (const f of c.foes) {
        if (!f.up || f.token || f.pushDelay >= 0 || f.role !== 'none' || (f.act !== 'hide' && f.act !== 'open') || f.type === 'sniper' || f.type === 'drone' || f.type === 'heavy') continue;
        const s = f.heroDist + (f.inView ? 0 : 4) + c.rng.range(0, 3);
        if (s < v) { v = s; best = f; }
      }
      if (!best) break;
      best.pushDelay = sent * 0.16 + c.rng.range(0, 0.12);
      if (sent++ === 0) this.call(c, best);
    }
  }

  private sendFlanker(c: Ctx): void {
    this.flankT = CFG.squad.flankEvery * c.rng.range(0.8, 1.3);
    let best: Foe | null = null, v = 0;
    for (const f of c.foes) {
      if (!f.up || f.token || f.role !== 'none' || f.pushDelay >= 0 || (f.act !== 'hide' && f.act !== 'open' && f.act !== 'move') || (f.type !== 'gunner' && f.type !== 'shotgunner')) continue;
      const s = c.rng.range(0.3, 1) * f.fac.flank + (f.act === 'move' ? 0.3 : 0);
      if (s > v) { v = s; best = f; }
    }
    if (!best) return;
    best.role = 'flank';
    best.pushDelay = 0;
    this.call(c, best);
  }

  private grant(c: Ctx, kind: 1 | 2): void {
    let best: Foe | null = null, v = -1e9;
    let onScreen = false;
    for (const f of c.foes) if (f.present && f.alive && f.wants && f.inView && !f.token && (kind === 2) === (f.type === 'rusher')) onScreen = true;
    for (const f of c.foes) {
      if (!f.present || !f.alive || !f.wants || f.token || (kind === 2) !== (f.type === 'rusher')) continue;
      // Being shot from off screen is no fun; those wait their turn.
      if (!f.inView && (onScreen || f.wantT < CFG.squad.offscreenPenalty)) continue;
      const s = f.cfg.attackWeight + f.wantT * 0.5 + (f.inView ? 1 : 0) - f.heroDist * 0.05 + (f.role === 'flank' ? 0.5 : 0);
      if (s > v) { v = s; best = f; }
    }
    if (!best) return;
    best.token = kind;
    best.wants = false;
    best.wantT = 0;
    if (kind === 1) { this.shooters++; this.gap = CFG.squad.shotGap * atDifficulty(CFG.difficulty.pace, c.difficulty); } else this.swingers++;
  }
  release(f: Foe): void {
    if (f.token === 1) this.shooters--;
    if (f.token === 2) this.swingers--;
    f.token = 0;
    f.wants = false;
    f.wantT = 0;
  }

  /** Settles, as a burst begins, how it will be aimed. Nobody is hurt by the opening shots, or by the first from behind. */
  brief(c: Ctx, f: Foe): void {
    f.warning = this.warned < CFG.aim.warnings || (!f.inView && f.spotBursts === 0);
    this.warned++;
    f.leadK = range(c.rng, f.cfg.lead);
  }

  /** A shout: "there!", "going round!", "move up!". */
  call(c: Ctx, f: Foe): void {
    if (this.callT > 0 || !f.present) return;
    this.callT = CFG.senses.callGap;
    this.alert.id = f.id;
    this.alert.pos = f.head;
    this.alert.faction = f.faction;
    c.bus.emit('enemyAlert', this.alert);
  }

  /** Would the player see something here? The camera sits a few steps behind the Runner. */
  inView(c: Ctx, x: number, z: number): boolean {
    const { pos, yaw } = c.hero, fx = Math.sin(yaw), fz = Math.cos(yaw), dx = x - pos.x + fx * 3.2, dz = z - pos.z + fz * 3.2;
    return dx * fx + dz * fz > Math.cos(CFG.senses.viewCone) * Math.hypot(dx, dz);
  }
  /** 0..1: how far round the side of the fight a place is, seen from the Runner. */
  flankOf(c: Ctx, _f: Foe, x: number, z: number): number {
    const a = Math.atan2(x - c.hero.pos.x, z - c.hero.pos.z), b = Math.atan2(this.dirX, this.dirZ);
    return clamp(Math.abs(angleDelta(b, a)) / (CFG.squad.flankAngle * 1.4), 0, 1);
  }

  /** Someone was hurled, blown up or put through something nearby. */
  shock(c: Ctx, pos: Vector3, dirX: number, dirZ: number, speed: number, not: number, scale = 1): void {
    const R = CFG.react;
    for (const f of c.foes) {
      if (!f.up || f.id === not || f.type === 'heavy' || f.type === 'boss' || f.type === 'drone' || !f.aware) continue;
      const dx = f.pos.x - pos.x, dz = f.pos.z - pos.z, d = Math.hypot(dx, dz);
      if (d > R.radius || Math.abs(f.pos.y - pos.y) > 3) continue;
      if (f.act === 'react' || f.act === 'stagger' || f.act === 'getup' || f.act === 'swing') continue;
      const near = 1 - d / R.radius;
      // Is it coming this way?
      if (speed > 3) {
        const along = dx * dirX + dz * dirZ, off = Math.abs(dx * dirZ - dz * dirX);
        if (along > 0.4 && along < speed * 0.8 && off < 1) {
          if (c.rng.next() < R.diveAside * scale) this.dodge(c, f, dirX, dirZ, dx * dirZ - dz * dirX);
          continue; // otherwise it is going to hurt
        }
      }
      const roll = c.rng.next() * (1 + (1 - near) * 0.8) * f.fac.nerve;
      if (roll < R.cower * scale) this.react(c, f, 'cower', 0, 0, range(c.rng, R.cowerTime));
      else if (roll < (R.cower + R.flinch) * scale) this.react(c, f, 'flinch', dx / (d || 1), dz / (d || 1), 0.24 + c.rng.next() * 0.2);
    }
  }
  /** The Runner throws themselves sideways, guns up. Aims are lost, and whoever is in the way gets out of it. */
  heroDives(c: Ctx): void {
    const R = CFG.react, { hero } = c, l = Math.hypot(hero.vel.x, hero.vel.z) || 1, dx = hero.vel.x / l, dz = hero.vel.z / l;
    for (const f of c.foes) {
      if (!f.up || !f.aware || f.type === 'boss' || f.type === 'drone' || f.type === 'heavy') continue;
      const x = f.pos.x - hero.pos.x, z = f.pos.z - hero.pos.z, along = x * dx + z * dz, side = x * dz - z * dx;
      if (along > 0 && along < 5 && Math.abs(side) < 1.1 && f.act !== 'react' && f.act !== 'swing' && c.rng.next() < 0.6) this.dodge(c, f, dx, dz, side);
      else if (f.act === 'aim' && c.rng.next() < R.diveFlinch) f.actT = Math.max(0, f.actT - 0.4);
    }
  }
  /** Rolls out of the way of something travelling along (dirX, dirZ). side says which side of it we are on. */
  dodge(c: Ctx, f: Foe, dirX: number, dirZ: number, side: number): boolean {
    const s = side >= 0 ? 1 : -1;
    for (const k of [s, -s]) {
      const x = dirZ * k, z = -dirX * k;
      if (c.nav.reachFrom(f.pos, x * 2.1, z * 2.1) < 1) continue;
      this.react(c, f, 'dive', x, z, 0.62);
      return true;
    }
    return false;
  }
  react(c: Ctx, f: Foe, kind: Foe['reactKind'], x: number, z: number, t: number): void {
    this.release(f);
    f.shotsLeft = 0;
    f.reactKind = kind;
    f.reactX = x;
    f.reactZ = z;
    f.reactFor = t;
    f.set('react');
    f.hasGoal = false;
    f.path.n = 0;
    if (kind === 'flinch') f.anim?.flinch(3, T.a.set(x, 0, z), 0.7);
    else f.anim?.play(kind === 'cower' ? 'cower' : 'roll');
    if (kind !== 'flinch') c.covers.release(f);
  }
}
