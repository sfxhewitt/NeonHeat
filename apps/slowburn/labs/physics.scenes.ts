/**
 * The physics scenes: small staged moments that show what the bodies do. Shared by labs/physics.html and by headless scripts,
 * so nothing here touches the DOM. Time in a scene is *real* time; Slowburn slows the world the way the game does.
 */
import { Quaternion, Vector3 } from 'three';
import feel from '../content/feel.json';
import weapons from '../content/weapons.json';
import type { EventBus, GameEvents, HitOptions, Mover, Ragdoll, WeaponId, WorldPose } from '../src/core/contracts';
import { BONES } from '../src/core/contracts';
import type { PhysicsImpl } from '../src/physics';

export interface Person {
  id: number;
  pos: Vector3;
  yaw: number;
  pose: WorldPose;
  mover: Mover | null;
  ragdoll: Ragdoll | null;
  heavy: boolean;
}
export type PoseSource = (clip: string, t: number, pos: Vector3, yaw: number) => WorldPose;
export interface Cam {
  pos: [number, number, number];
  target: [number, number, number];
  fov: number;
}

export const bone = (name: (typeof BONES)[number]): number => BONES.indexOf(name);

export class Stage {
  readonly people: Person[] = [];
  /** Real seconds, and how slow the world is. */
  now = 0;
  slow = false;
  burn = 0;
  scale = 1;
  private readonly cues: { t: number; fn: () => void }[] = [];
  readonly log: string[] = [];
  private readonly offs: (() => void)[] = [];

  constructor(readonly ph: PhysicsImpl, readonly bus: EventBus, private readonly source: PoseSource) {
    ph.onActorStruck = (id, vel, by) => {
      // Stand-in for the AI module: whoever is hit goes with it.
      const p = this.people.find((x) => x.id === id && x.mover);
      if (!p) return;
      const v = vel.clone().multiplyScalar(0.72);
      v.y += 1.8;
      this.note(`struck ${id} by ${by.kind} at ${vel.length().toFixed(1)}`);
      this.down(p, v);
      const point = this.bonePoint(p, 'spine2');
      p.ragdoll!.hit(bone('spine2'), point, vel, { push: 0.8, lift: 0.4, spin: 6, stack: 0 });
    };
  }
  note(s: string): void {
    this.log.push(`${this.now.toFixed(2)}s ${s}`);
  }
  /** Listens for as long as this scene is on. */
  on<K extends keyof GameEvents>(name: K, fn: (e: GameEvents[K]) => void): void {
    this.offs.push(this.bus.on(name, fn));
  }
  dispose(): void {
    for (const off of this.offs.splice(0)) off();
  }
  at(t: number, fn: () => void): void {
    this.cues.push({ t, fn });
    this.cues.sort((a, b) => a.t - b.t);
  }
  person(x: number, y: number, z: number, yaw: number, o: { clip?: string; t?: number; heavy?: boolean } = {}): Person {
    const pos = new Vector3(x, y, z), id = this.people.length + 1;
    const p: Person = { id, pos, yaw, pose: this.source(o.clip ?? 'Pistol_Idle_Loop', o.t ?? id * 0.23, pos, yaw), mover: this.ph.createMover(id, 0.32, 1.8, pos), ragdoll: null, heavy: o.heavy ?? false };
    this.people.push(p);
    return p;
  }
  /** Living person becomes a ragdoll. */
  down(p: Person, vel: Vector3): Ragdoll {
    if (p.ragdoll) return p.ragdoll;
    if (p.mover) this.ph.removeMover(p.id);
    p.mover = null;
    p.ragdoll = this.ph.spawnRagdoll(p.id, p.pose, vel, { heavy: p.heavy });
    p.pose = p.ragdoll.pose;
    return p.ragdoll;
  }
  bonePoint(p: Person, name: (typeof BONES)[number]): Vector3 {
    const b = bone(name), next = name === 'head' ? new Vector3(0, 0.1, 0) : name === 'hips' ? new Vector3(0, 0.03, 0) : name === 'thigh_l' || name === 'thigh_r' ? new Vector3(0, -0.15, 0) : new Vector3(0, 0.07, 0);
    const q = new Quaternion().fromArray(p.pose.q, b * 4);
    return next.applyQuaternion(q).add(new Vector3().fromArray(p.pose.p, b * 3));
  }
  /** A bullet from `from` into a bone, the way the game would do it. */
  shoot(p: Person, from: Vector3, at: (typeof BONES)[number], weapon: WeaponId, scatter = 0): void {
    const w = weapons[weapon], aim = this.bonePoint(p, at);
    if (scatter) aim.add(new Vector3(Math.sin(this.now * 91 + p.id) * scatter, Math.cos(this.now * 57 + p.id) * scatter, 0));
    const dir = aim.clone().sub(from).normalize();
    const point = aim.clone().addScaledVector(dir, -0.09);
    const h = feel.hits, b = this.slow ? 1 : 0; // the game's own Slowburn factors
    const o: HitOptions = { push: w.push * (b ? h.burnPush : 1), lift: w.lift * (b ? h.burnLift : 1), spin: w.spin * (b ? h.burnSpin : 1), stack: b ? w.stack : 0 };
    this.down(p, new Vector3());
    p.ragdoll!.hit(bone(at), point, dir, o);
    this.bus.emit('shot', { owner: 'hero', weapon, pos: from, dir });
  }
  slowburn(on: boolean): void {
    if (this.slow && !on) this.ph.releaseStacks();
    this.slow = on;
  }
  /** Advances real time, in frames of 1/60 s. */
  advance(sec: number): void {
    let left = sec;
    while (left > 1e-6) {
      const dt = Math.min(left, 1 / 60);
      left -= dt;
      this.now += dt;
      while (this.cues.length && this.cues[0]!.t <= this.now + 1e-6) this.cues.shift()!.fn();
      const target = this.slow ? 1 : 0, rate = this.slow ? 1 / 0.12 : 1 / 0.25;
      this.burn = target > this.burn ? Math.min(target, this.burn + dt * rate) : Math.max(target, this.burn - dt * rate);
      const e = this.burn * this.burn * (3 - 2 * this.burn);
      this.scale = 1 + (0.16 - 1) * e;
      this.ph.step(dt * this.scale, e);
    }
  }
}

export interface Scene {
  title: string;
  /** Real seconds worth watching. */
  length: number;
  cam: Cam;
  /** Follow this person's pelvis with the camera target. */
  follow?: number;
  setup(s: Stage): void;
}

const gun = (x: number, y: number, z: number): Vector3 => new Vector3(x, y, z);

export const scenes: Record<string, Scene> = {
  tap: {
    title: 'One pistol round, chest, 4 m', length: 1.8, cam: { pos: [4.2, 1.3, -7], target: [0, 0.85, -4.9], fov: 42 },
    setup(s) {
      const p = s.person(0, 0, -5.8, Math.PI);
      s.at(0.1, () => s.shoot(p, gun(0.4, 1.5, -9.8), 'spine3', 'twins'));
    },
  },
  head: {
    title: 'One pistol round, head', length: 1.8, cam: { pos: [4.2, 1.3, -7], target: [0, 0.85, -4.9], fov: 42 },
    setup(s) {
      const p = s.person(0, 0, -5.8, Math.PI, { clip: 'Pistol_Aim_Neutral' });
      s.at(0.1, () => s.shoot(p, gun(-0.3, 1.5, -9.8), 'head', 'twins'));
    },
  },
  legs: {
    title: 'Running, three rounds: thigh, hip, chest', length: 2, cam: { pos: [4.6, 1.4, -7.4], target: [0, 0.8, -4.8], fov: 46 },
    setup(s) {
      const p = s.person(0, 0, -4, Math.PI, { clip: 'Sprint_Loop', t: 0.2 });
      s.at(0.1, () => {
        s.down(p, new Vector3(0, 0, -4.5));
        s.shoot(p, gun(0.4, 1.5, -9.8), 'thigh_l', 'twins');
      });
      s.at(0.24, () => s.shoot(p, gun(0.4, 1.5, -9.8), 'hips', 'twins'));
      s.at(0.38, () => s.shoot(p, gun(0.4, 1.5, -9.8), 'spine3', 'twins'));
    },
  },
  juggle: {
    title: 'Slowburn: eight rounds in the air, then let go through the glass', length: 5, cam: { pos: [4.4, 1.5, -2.2], target: [-1.6, 1.25, 0.6], fov: 52 },
    setup(s) {
      const p = s.person(-2, 0, -2.4, Math.PI), from = gun(-1.7, 1.45, -8.4);
      s.at(0.05, () => s.slowburn(true));
      const where = ['spine3', 'spine2', 'uarm_l', 'spine3', 'head', 'hips', 'uarm_r', 'spine3'] as const;
      where.forEach((b, i) => s.at(0.3 + i * 0.36, () => s.shoot(p, from, b, 'twins', 0.05)));
      s.at(3.5, () => s.slowburn(false));
    },
  },
  shotgun: {
    title: 'Shotgun at 3 m', length: 1.8, cam: { pos: [5.2, 1.5, -0.2], target: [0, 1.0, 1.9], fov: 54 },
    setup(s) {
      const p = s.person(0.4, 0, -2.4, Math.PI), from = gun(0.4, 1.45, -5.4);
      const where = ['spine3', 'spine2', 'spine3', 'uarm_l', 'hips', 'spine3', 'spine2', 'uarm_r', 'head'] as const;
      s.at(0.1, () => where.forEach((b) => s.shoot(p, from, b, 'loudhailer', 0.06)));
    },
  },
  blast: {
    title: 'Blast among five', length: 2.2, cam: { pos: [6.6, 3.4, -9.2], target: [0.2, 1.1, -5.6], fov: 58 },
    setup(s) {
      const c = gun(0, 0.3, -5.6);
      const spots: [number, number, string][] = [[-1.4, -5.2, 'Pistol_Idle_Loop'], [1.1, -4.6, 'Jog_Fwd_Loop'], [0.6, -7.1, 'Idle_Loop'], [2.3, -6.2, 'Pistol_Aim_Neutral'], [-1.0, -7.3, 'Crouch_Idle_Loop']];
      const ps = spots.map(([x, z, clip], i) => s.person(x, 0, z, Math.atan2(c.x - x, c.z - z) + (i - 2) * 0.5, { clip }));
      s.at(0.1, () => {
        for (const p of ps) s.down(p, new Vector3());
        s.ph.blast(c, 4.2, 14, 6);
      });
    },
  },
  balcony: {
    title: 'Off the balcony, through the rail', length: 2.4, cam: { pos: [0.2, 2.9, -0.8], target: [4.9, 2.3, 4.6], fov: 62 },
    setup(s) {
      const p = s.person(5, 3.2, 7.6, 0), from = gun(5.2, 4.7, 9.8);
      s.at(0.1, () => s.shoot(p, from, 'spine3', 'twins'));
      s.at(0.24, () => s.shoot(p, from, 'spine2', 'twins'));
      s.at(0.38, () => s.shoot(p, from, 'uarm_l', 'twins'));
    },
  },
  stairs: {
    title: 'Down the stairs', length: 3.4, cam: { pos: [-7.6, 2.6, 0.4], target: [-13, 1.3, 3.4], fov: 58 },
    setup(s) {
      const p = s.person(-13, 3.2, 6.7, Math.PI * 0.94), from = gun(-13, 4.8, 9.6);
      s.at(0.1, () => s.shoot(p, from, 'spine3', 'twins'));
      s.at(0.26, () => s.shoot(p, from, 'thigh_r', 'twins'));
    },
  },
  bowl: {
    title: 'One body, two living people in the way', length: 2.2, cam: { pos: [1.4, 2.2, -9.7], target: [1.4, 1.0, -5], fov: 74 },
    setup(s) {
      const a = s.person(-4.6, 0, -5.2, -Math.PI / 2);
      s.person(-0.6, 0, -5.0, -Math.PI / 2, { clip: 'Idle_Loop' });
      s.person(1.2, 0, -5.4, -Math.PI / 2, { clip: 'Pistol_Aim_Neutral' });
      s.at(0.1, () => {
        s.shoot(a, gun(-8, 1.5, -5.2), 'spine3', 'longshot');
        a.ragdoll!.hit(bone('spine2'), s.bonePoint(a, 'spine2'), gun(1, 0.05, 0), { push: 6, lift: 0.4, spin: 3, stack: 0 });
      });
    },
  },
  wall: {
    title: 'Into a column and down it', length: 2.4, cam: { pos: [-3.2, 1.8, -7.4], target: [-6.9, 1.2, -3.6], fov: 54 },
    setup(s) {
      const p = s.person(-6.9, 0, -5.4, Math.PI), from = gun(-6.9, 1.4, -9);
      s.at(0.05, () => {
        s.slow = true;
        for (const b of ['spine3', 'spine2', 'spine3', 'hips', 'uarm_l', 'spine3'] as const) s.shoot(p, from, b, 'twins');
        s.ph.releaseStacks();
        s.slow = false;
      });
    },
  },
  splat: {
    title: 'Hurled flat against the far wall', length: 2.2, cam: { pos: [9.6, 1.9, -9.2], target: [13.2, 1.5, -6.6], fov: 56 },
    setup(s) {
      const p = s.person(10.6, 0, -6.6, -Math.PI / 2), from = gun(5, 1.4, -6.6);
      s.at(0.05, () => {
        s.slow = true;
        for (const b of ['spine3', 'spine2', 'hips', 'spine3', 'uarm_l', 'spine2', 'spine3'] as const) s.shoot(p, from, b, 'twins');
        s.ph.releaseStacks();
        s.slow = false;
      });
    },
  },
  cover: {
    title: 'Backwards over low cover', length: 2.2, cam: { pos: [0.6, 1.7, -2.6], target: [-3, 0.9, 0.7], fov: 50 },
    setup(s) {
      const p = s.person(-3, 0, -0.35, Math.PI), from = gun(-3, 1.4, -5);
      s.at(0.1, () => s.shoot(p, from, 'spine3', 'twins'));
      s.at(0.24, () => s.shoot(p, from, 'spine2', 'twins'));
    },
  },
  sides: {
    title: 'Slowburn from the side and from behind', length: 4.6, cam: { pos: [0, 1.7, -9.4], target: [0, 1.2, -4.6], fov: 58 },
    setup(s) {
      const a = s.person(-1.7, 0, -4.9, Math.PI * 0.5), b = s.person(1.7, 0, -4.9, 0, { clip: 'Jog_Fwd_Loop' });
      s.at(0.05, () => s.slowburn(true));
      (['spine3', 'uarm_l', 'hips', 'spine3', 'thigh_l', 'head'] as const).forEach((n, i) => {
        s.at(0.3 + i * 0.4, () => s.shoot(a, gun(-1.4, 1.4, -9.6), n, 'hornet', 0.05));
        s.at(0.5 + i * 0.4, () => s.shoot(b, gun(1.5, 1.4, -9.6), n, 'twins', 0.05));
      });
      s.at(3.1, () => s.slowburn(false));
    },
  },
  heavy: {
    title: 'A heavy: rail gun, then two more in the air', length: 2.4, cam: { pos: [4.6, 1.6, -7.4], target: [0, 1.0, -4.4], fov: 50 },
    setup(s) {
      const p = s.person(0, 0, -5.8, Math.PI, { clip: 'Idle_Loop', heavy: true }), from = gun(0.3, 1.5, -9.6);
      s.at(0.1, () => s.shoot(p, from, 'spine3', 'longshot'));
      s.at(0.45, () => s.shoot(p, from, 'spine2', 'twins'));
      s.at(0.6, () => s.shoot(p, from, 'thigh_l', 'twins'));
    },
  },
  floor: {
    title: 'Shooting somebody who is already down', length: 3.4, cam: { pos: [3.2, 1.5, -7.6], target: [0, 0.4, -5], fov: 46 },
    setup(s) {
      const p = s.person(0, 0, -6, Math.PI), from = gun(0.6, 1.6, -9.6);
      s.at(0.1, () => s.shoot(p, from, 'head', 'twins'));
      s.at(2, () => s.shoot(p, from, 'spine2', 'twins'));
      s.at(2.5, () => s.shoot(p, from, 'thigh_r', 'twins'));
    },
  },
  fall: {
    title: 'A long fall: flailing, then reaching for the ground', length: 2.8, cam: { pos: [8.6, 4.6, -8.6], target: [0, 4.6, -5], fov: 78 },
    setup(s) {
      const p = s.person(-3, 11.5, -5, Math.PI * 0.5, { clip: 'Sprint_Loop' });
      s.at(0.05, () => s.down(p, new Vector3(3, 1.5, 0)));
    },
  },
  barrel: {
    title: 'A barrel, two people and a stack of crates', length: 2.4, cam: { pos: [5.4, 2.3, -9.6], target: [5.4, 1.0, -4.4], fov: 66 },
    setup(s) {
      s.person(3.4, 0, -4.4, Math.PI);
      s.person(6.6, 0, -5.2, -Math.PI * 0.6, { clip: 'Idle_Loop' });
      const b = s.ph.spawnProp('barrel', gun(4.9, 0.46, -4.4), new Quaternion(), new Vector3());
      s.on('explosion', () => s.people.forEach((p) => s.down(p, new Vector3())));
      s.at(0.12, () => {
        s.bus.emit('shot', { owner: 'hero', weapon: 'twins', pos: gun(4, 1.5, -9.4), dir: gun(0.9, -1, 5).normalize() });
        s.ph.hitProp(b.index, gun(4.8, 0.6, -4.7), gun(0, 0, 1), 20, 34);
      });
    },
  },
  props: {
    title: 'Thrown into a stack of crates', length: 2.4, cam: { pos: [6.6, 2.0, -8.4], target: [5.4, 0.8, -3.2], fov: 62 },
    setup(s) {
      const p = s.person(3, 0, -3.1, -Math.PI / 2);
      s.at(0.1, () => {
        s.down(p, new Vector3());
        p.ragdoll!.hit(bone('spine2'), s.bonePoint(p, 'spine2'), gun(1, 0.02, 0), { push: 9, lift: 0.7, spin: 4, stack: 0 });
      });
    },
  },
  twelve: {
    title: 'Twelve at once', length: 3, cam: { pos: [0.4, 4.6, -10], target: [0, 1.1, -2.6], fov: 62 },
    setup(s) {
      const ps: Person[] = [];
      const clips = ['Pistol_Idle_Loop', 'Jog_Fwd_Loop', 'Idle_Loop', 'Pistol_Aim_Neutral', 'Crouch_Idle_Loop', 'Sprint_Loop'];
      for (let i = 0; i < 12; i++) ps.push(s.person(-4.6 + (i % 4) * 3 + (Math.floor(i / 4) % 2) * 0.9, 0, -6.4 + Math.floor(i / 4) * 2.1, Math.PI + Math.sin(i * 2.1) * 0.6, { clip: clips[i % 6]!, heavy: i === 5 }));
      s.at(0.1, () => {
        for (const p of ps) s.down(p, new Vector3());
        s.ph.blast(gun(-1.6, 0.4, -5.2), 5, 13, 6);
      });
      s.at(0.3, () => {
        for (const p of ps.slice(6)) s.shoot(p, gun(0, 1.5, -9), 'spine3', 'longshot');
      });
    },
  },
};
