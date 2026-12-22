/** SLOWBURN physics, headless: the promises the game relies on, checked in Node against the greybox hall. */
import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { greybox, greyProps } from '../../../apps/slowburn/src/assets/greybox';
import { createBus } from '../../../apps/slowburn/src/core/events';
import { BONES, Mask } from '../../../apps/slowburn/src/core/contracts';
import type { EventBus, GameEvents, LevelData, RayHit, Ragdoll, WorldPose } from '../../../apps/slowburn/src/core/contracts';
import { createPhysics } from '../../../apps/slowburn/src/physics';
import type { PhysicsImpl } from '../../../apps/slowburn/src/physics';
import { loadJoltNode } from '../../../apps/slowburn/src/physics/load-node';
import { jointLimits, vec3 as V, quat } from '../../../apps/slowburn/src/physics/testkit';
import rig from '../../../apps/slowburn/content/rig.json';

const bone = (n: (typeof BONES)[number]): number => BONES.indexOf(n);
type Vec = ReturnType<typeof V>;

/** A relaxed standing pose (the bind pose with the arms down) at a place, facing `yaw`. */
function stand(x: number, y: number, z: number, yaw = 0): WorldPose {
  const p = new Float32Array(BONES.length * 3), q = new Float32Array(BONES.length * 4);
  const turn = quat().setFromAxisAngle(V(0, 1, 0), yaw);
  const world: { p: Vec; q: ReturnType<typeof quat> }[] = [];
  rig.bones.forEach((b, i) => {
    const local = quat();
    if (b.name === 'uarm_l') local.setFromAxisAngle(V(0, 0, 1), -1.2);
    if (b.name === 'uarm_r') local.setFromAxisAngle(V(0, 0, 1), 1.2);
    const up = b.parent < 0 ? null : world[b.parent]!, h = V(...(b.head as [number, number, number]));
    const wq = (up ? up.q.clone() : turn.clone()).multiply(local);
    const wp = up ? h.sub(V(...(rig.bones[b.parent]!.head as [number, number, number]))).applyQuaternion(up.q).add(up.p) : h.applyQuaternion(turn).add(V(x, y, z));
    world.push({ p: wp, q: wq });
    wp.toArray(p, i * 3);
    wq.toArray(q, i * 4);
  });
  return { p, q };
}
const at = (r: Ragdoll, b: number): Vec => V(r.pose.p[b * 3], r.pose.p[b * 3 + 1], r.pose.p[b * 3 + 2]);
const lowest = (r: Ragdoll): number => Math.min(...BONES.map((_, b) => r.pose.p[b * 3 + 1]!));

let bus: EventBus, ph: PhysicsImpl, level: LevelData;
const made: PhysicsImpl[] = [];
async function world(edit?: (l: LevelData) => void, seed = 5): Promise<void> {
  bus = createBus();
  ph = createPhysics(bus, { load: loadJoltNode, seed });
  await ph.init();
  level = greybox().data;
  edit?.(level);
  ph.loadLevel(level, greyProps);
  made.push(ph);
}
function gather<K extends keyof GameEvents>(name: K): GameEvents[K][] {
  const out: GameEvents[K][] = [];
  bus.on(name, (e) => out.push({ ...e, ...('pos' in e ? { pos: (e.pos as Vec).clone() } : {}), ...('dir' in e ? { dir: (e.dir as Vec).clone() } : {}) }));
  return out;
}
const run = (sec: number, burn = 0, dt = 1 / 60, each?: () => void): void => {
  for (let t = 0; t < sec - 1e-9; t += dt) {
    ph.step(dt, burn);
    each?.();
  }
};

beforeAll(async () => {
  await loadJoltNode();
});
afterEach(() => {
  for (const p of made.splice(0)) p.dispose();
});

describe('ragdolls', () => {
  it('start exactly in the pose they were given, joints closed', async () => {
    await world();
    const pose = stand(0, 0, -6, 0.7), r = ph.spawnRagdoll(3, pose, V(), {});
    for (let i = 0; i < pose.p.length; i++) expect(r.pose.p[i]).toBeCloseTo(pose.p[i]!, 4);
    for (let b = 0; b < BONES.length; b++) {
      let d = 0;
      for (let k = 0; k < 4; k++) d += r.pose.q[b * 4 + k]! * pose.q[b * 4 + k]!;
      expect(Math.abs(d)).toBeGreaterThan(0.99999);
    }
    expect(ph.jointGap(r)).toBeLessThan(0.001);
    expect(ph.ragdolls).toHaveLength(1);
    r.remove();
    expect(ph.ragdolls).toHaveLength(0);
  });

  it('keep their joints and their limits through ten 16 m/s hits in 0.3 s, wherever they are', async () => {
    const places: [number, number, number, Vec][] = [[0, 0, 9, V(0, 0, 1)], [6.9, 0, 1.2, V(0, 0, 1)], [13, 0, -9, V(1, 0, -0.6)], [0, 0, -6, V(0, -1, 0.2)], [-2, 0, 1.4, V(0, 0, 1)]];
    const struck = [3, 5, 8, 12, 15, 19, 0, 2, 16, 7];
    await world();
    for (const dt of [1 / 60, 1 / 20]) {
      for (const [x, y, z, d] of places) {
        const r = ph.spawnRagdoll(1, stand(x, y, z), V(), {});
        const dir = d.clone().normalize();
        let t = 0, k = 0, gap = 0, low = 1, over = 0;
        while (t < 0.8) {
          for (; k < 10 && t >= k * 0.03; k++) r.hit(struck[k]!, at(r, struck[k]!), dir, { push: 16, lift: 2, spin: 9, stack: 0 });
          ph.step(dt, 0);
          t += dt;
          gap = Math.max(gap, ph.jointGap(r));
          low = Math.min(low, lowest(r));
          if (t > 0.5) over = Math.max(over, jointLimits(r).over);
        }
        expect(gap).toBeLessThan(0.03);
        expect(low).toBeGreaterThan(-0.12); // nothing through the floor
        expect(Math.abs(r.pelvis.x)).toBeLessThan(14);
        expect(Math.abs(r.pelvis.z)).toBeLessThan(10);
        expect(over).toBeLessThan(0.45); // radians past a limit, at worst, for a moment
        r.remove();
      }
    }
  });

  it('push is a change of speed for the whole body, whatever it weighs', async () => {
    await world();
    for (const [heavy, mass] of [[false, 75], [true, 130]] as const) {
      const r = ph.spawnRagdoll(1, stand(0, 3, -4), V(), { heavy, mass });
      r.hit(bone('spine3'), at(r, bone('spine3')), V(0, 0, -1), { push: 4, lift: 0, spin: 0, stack: 0 });
      ph.step(1 / 1000, 0);
      expect(r.velocity.z).toBeGreaterThan(-4.3);
      expect(r.velocity.z).toBeLessThan(-3.7);
      r.remove();
    }
  });

  it('come to rest, go to sleep and stay finite', async () => {
    await world();
    for (let i = 0; i < 4; i++) {
      const r = ph.spawnRagdoll(i + 1, stand(-4 + i * 2.4, 0, -6, i), V(), {});
      r.hit(bone('spine3'), at(r, bone('spine3')), V(Math.sin(i), 0, Math.cos(i)), { push: 5, lift: 2, spin: 5, stack: 0 });
    }
    run(5);
    for (const r of ph.ragdolls) {
      expect(r.restTime).toBeGreaterThan(0.5);
      expect(r.airborne).toBe(false);
      expect(r.pelvis.y).toBeLessThan(0.6);
      expect(r.pose.p.every(Number.isFinite)).toBe(true);
    }
    expect(ph.stats.active).toBe(0);
    // No creeping once it is down.
    const before = ph.ragdolls.map((r) => r.pelvis.clone());
    run(0.5);
    ph.ragdolls.forEach((r, i) => expect(r.pelvis.distanceTo(before[i]!)).toBeLessThan(0.002));
  });

  it('does not gain energy on its own', async () => {
    await world();
    const r = ph.spawnRagdoll(1, stand(0, 0, -5), V(), {});
    r.hit(bone('spine3'), at(r, bone('spine3')), V(0, 0, 1), { push: 7, lift: 3, spin: 6, stack: 0 });
    ph.step(1 / 60, 0);
    const energy = (): number => 0.5 * r.velocity.lengthSq() + 11.58 * r.pelvis.y;
    const e0 = energy();
    let most = 0;
    run(2.5, 0, 1 / 60, () => (most = Math.max(most, energy())));
    expect(most).toBeLessThan(e0 * 1.12 + 1.5);
  });

  it('survives rubbish input and a poisoned body', async () => {
    await world();
    const r = ph.spawnRagdoll(1, stand(0, 0, -5), V(), {});
    r.hit(2, V(NaN, 0, 0), V(0, 0, 1), { push: 5, lift: 1, spin: 1, stack: 0 });
    r.hit(2, at(r, 2), V(0, 0, 0), { push: 5, lift: 1, spin: 1, stack: 0 });
    r.hit(2, at(r, 2), V(0, 0, 1), { push: Infinity, lift: 1, spin: 1, stack: 0 });
    run(0.2);
    ph.poison(r);
    run(1);
    expect(r.pose.p.every(Number.isFinite)).toBe(true);
    expect(r.pelvis.length()).toBeLessThan(20);
  });
});

describe('Slowburn', () => {
  it('juggles: a hit every half second keeps a body in the air for the whole meter', async () => {
    await world();
    const r = ph.spawnRagdoll(1, stand(0, 0, -7), V(), {});
    const dt = 1 / 60, scale = 0.16;
    let low = 9, high = 0, flying = 0, frames = 0;
    for (let f = 0; f < 300; f++) {
      if (f % 30 === 0) r.hit(f % 60 ? bone('spine2') : bone('spine3'), at(r, bone('spine2')), V(0, 0.05, 1), { push: 2.6, lift: 1.5, spin: 5, stack: 1.7 });
      ph.step(dt * scale, 1);
      if (f < 60) continue;
      frames++;
      if (r.airborne) flying++;
      low = Math.min(low, r.pelvis.y);
      high = Math.max(high, r.pelvis.y);
    }
    expect(flying / frames).toBeGreaterThan(0.97);
    expect(low).toBeGreaterThan(0.9);
    expect(high).toBeLessThan(2.4); // in shot, not on the ceiling
    expect(r.stacked).toBeCloseTo(17, 0);
  });

  it('lets banked hits go: fast, along the shots, upwards, capped', async () => {
    await world();
    const launches = gather('launch');
    const a = ph.spawnRagdoll(1, stand(-3, 0, -7), V(), {}), b = ph.spawnRagdoll(2, stand(3, 0, -7), V(), {}), c = ph.spawnRagdoll(3, stand(0, 0, -7), V(), {});
    for (let i = 0; i < 12; i++) {
      a.hit(3, at(a, 3), V(0, 0, 1), { push: 2.6, lift: 1.5, spin: 5, stack: 1.7 });
      if (i < 3) b.hit(3, at(b, 3), V(0, 0, 1), { push: 2.6, lift: 1.5, spin: 5, stack: 1.7 });
      ph.step(0.0027 * 4, 1);
    }
    expect(a.stacked).toBeCloseTo(20.4, 1);
    ph.releaseStacks();
    ph.step(1 / 240, 0);
    expect(launches.map((l) => l.id)).toEqual([1, 2]);
    expect(launches[0]!.speed).toBeCloseTo(16, 1);
    expect(launches[0]!.hits).toBe(12);
    expect(a.velocity.length()).toBeGreaterThan(14.5);
    expect(a.velocity.length()).toBeLessThan(16.6);
    expect(b.velocity.length()).toBeLessThan(a.velocity.length() - 4);
    expect(a.velocity.z / a.velocity.length()).toBeGreaterThan(0.85);
    expect(a.velocity.y).toBeGreaterThan(1.5);
    expect(a.stacked).toBe(0);
    expect(c.velocity.length()).toBeLessThan(1);
    ph.releaseStacks();
    expect(launches).toHaveLength(2);
  });

  it('is the same throw at 1/60 s and in tiny slow-motion steps', async () => {
    const ends: Vec[] = [], tops: number[] = [];
    for (const dt of [1 / 60, 1 / 375, 1 / 2000]) {
      await world(undefined, 9);
      const r = ph.spawnRagdoll(1, stand(0, 0, -7), V(), {});
      r.hit(3, at(r, 3), V(0, 0, 1), { push: 7, lift: 3, spin: 5, stack: 0 });
      let top = 0;
      run(0.5, 0, dt, () => (top = Math.max(top, r.pelvis.y)));
      ends.push(r.pelvis.clone());
      tops.push(top);
    }
    expect(ends[0]!.distanceTo(ends[1]!)).toBeLessThan(0.35);
    expect(ends[1]!.distanceTo(ends[2]!)).toBeLessThan(0.35);
    expect(Math.abs(tops[0]! - tops[2]!)).toBeLessThan(0.12);
  });
});

describe('the world', () => {
  it('glass cracks, breaks, and lets a body through at most of its speed', async () => {
    await world();
    const cracks = gather('glassHit'), breaks = gather('glassBreak');
    ph.hitGlass('g1', V(2, 1.4, 2.4), V(0, 0, 1), 20);
    expect(cracks).toHaveLength(1);
    expect(cracks[0]!.crack).toBeGreaterThan(0.2);
    ph.hitGlass('g1', V(2, 1.4, 2.4), V(0, 0, 1), 40);
    expect(breaks.map((b) => b.id)).toEqual(['g1']);
    const r = ph.spawnRagdoll(1, stand(-2, 0.2, 1), V(0, 2, 9), {});
    run(0.35);
    expect(breaks.map((b) => b.id)).toEqual(['g1', 'g0']);
    expect(Math.abs(breaks[1]!.pos.z - 2.4)).toBeLessThan(0.05);
    expect(breaks[1]!.force).toBeGreaterThan(5);
    expect(r.pelvis.z).toBeGreaterThan(2.9);
    expect(r.velocity.z).toBeGreaterThan(6);
  });

  it('holds a slow body and a 30 m/s one alike: no tunnelling through panes, walls or the balcony', async () => {
    await world();
    const breaks = gather('glassBreak');
    const slow = ph.spawnRagdoll(1, stand(2.2, 0, 1.8), V(0, 0, 0.6), {});
    run(1);
    expect(breaks).toHaveLength(0);
    expect(slow.pelvis.z).toBeLessThan(2.7);
    slow.remove();
    for (const [p, v] of [[stand(-2, 0.4, 0), V(0, 0, 30)], [stand(9, 1, -4), V(30, 0, 0)], [stand(-9, 5, 8), V(0, -30, 0)]] as const) {
      const r = ph.spawnRagdoll(2, p, v, {});
      run(0.8, 0, 1 / 20);
      expect(Math.abs(r.pelvis.x)).toBeLessThan(14);
      expect(Math.abs(r.pelvis.z)).toBeLessThan(10);
      if (v.y < 0) expect(r.pelvis.y).toBeGreaterThan(3.1);
      r.remove();
    }
    expect(breaks.map((b) => b.id)).toContain('g0');
  });

  it('a slam into a wall above 9 m/s sticks for a beat, then slides down; a bump does not, and a bullet frees it', async () => {
    await world();
    const impacts = gather('bodyImpact');
    /** Seconds spent flat against the wall, and how far down it came after. */
    const slam = (speed: number, stuck?: (r: Ragdoll) => void): [number, number] => {
      const r = ph.spawnRagdoll(1, stand(10.4, 0.5, -6.6, -Math.PI / 2), V(speed, 2.4, 0), {});
      let still = 0, top = 0;
      run(1.1, 0, 1 / 120, () => {
        if (r.pelvis.x < 12.9 || r.pelvis.y < 0.6 || r.velocity.length() > 0.7) return;
        if (still === 0) stuck?.(r);
        still += 1 / 120;
        top = Math.max(top, r.pelvis.y);
      });
      const drop = top - r.pelvis.y;
      r.remove();
      return [still, drop];
    };
    for (const speed of [10.5, 14]) {
      const [beat, drop] = slam(speed);
      expect(beat).toBeGreaterThan(0.08);
      expect(beat).toBeLessThan(0.33);
      expect(drop).toBeGreaterThan(0.6);
    }
    expect(impacts.some((e) => e.speed > 9 && e.surface === 'concrete')).toBe(true);
    expect(slam(5.5)[0]).toBeLessThan(0.08);
    let away = 0;
    slam(14, (r) => {
      r.hit(bone('spine3'), at(r, bone('spine3')), V(0, 0, 1), { push: 6, lift: 1, spin: 3, stack: 0 });
      ph.step(1 / 120, 0);
      away = r.velocity.z;
    });
    expect(away).toBeGreaterThan(4);
  });

  it('props sleep in their stacks until something touches them, break, and go off', async () => {
    await world();
    const broken = gather('propBreak'), booms = gather('explosion');
    run(0.5);
    expect(ph.stats.active).toBe(0);
    expect(ph.props.every((p) => p.asleep && p.alive)).toBe(true);
    const top = ph.props[2]!;
    ph.hitProp(0, V(5, 0.35, -3.3), V(0, 0, 1), 60, 10);
    run(0.3);
    expect(ph.props[0]!.asleep && top.asleep).toBe(false);
    ph.hitProp(0, V(5, 0.35, -3.3), V(0, 0, 1), 10, 60);
    expect(broken[0]!.type).toBe('crate');
    expect(ph.props[0]!.alive).toBe(false);
    run(1);
    expect(top.pos.y).toBeLessThan(1); // lost its support
    const r = ph.spawnRagdoll(1, stand(-5.5, 0, 0), V(), {});
    ph.hitProp(3, V(-5.5, 0.5, 1.2), V(0, 0, 1), 5, 50);
    expect(booms).toHaveLength(0); // a very short fuse
    run(0.15);
    expect(booms).toHaveLength(1);
    expect(booms[0]!.kind).toBe('barrel');
    expect(r.velocity.z).toBeLessThan(-3);
  });

  it('a blast throws people outwards and up, each their own way', async () => {
    await world();
    const rs = [0, 1, 2, 3, 4].map((i) => ph.spawnRagdoll(i + 1, stand(Math.sin(i * 1.257) * 1.6, 0, -5 + Math.cos(i * 1.257) * 1.6), V(), {}));
    ph.blast(V(0, 0.3, -5), 4.2, 14, 6);
    ph.step(1 / 240, 0);
    for (const r of rs) {
      const out = r.pelvis.clone().sub(V(0, 0, -5)).setY(0).normalize();
      expect(r.velocity.dot(out)).toBeGreaterThan(3);
      expect(r.velocity.y).toBeGreaterThan(2);
      expect(r.velocity.y).toBeLessThan(7);
    }
    const speeds = rs.map((r) => r.velocity.length());
    expect(Math.max(...speeds) - Math.min(...speeds)).toBeGreaterThan(0.4);
  });

  it('rays know what they hit, and clearLine sees walls and glass', async () => {
    await world();
    const hit: RayHit = { point: V(), normal: V(), dist: 0, surface: 'dirt', ref: { kind: 'static' } };
    expect(ph.raycast(V(0, 1, -8), V(0, -1, 0), 5, Mask.World, hit)).toBe(true);
    expect(hit.dist).toBeCloseTo(1, 3);
    expect(hit.normal.y).toBeCloseTo(1, 3);
    expect(hit.surface).toBe('concrete');
    expect(ph.raycast(V(-2, 1.4, 0.9), V(0, 0, 2), 10, Mask.World, hit)).toBe(true);
    expect(hit.ref).toEqual({ kind: 'glass', id: 'g0' });
    expect(ph.raycast(V(-2, 1.4, 0.9), V(0, 0, 2), 10, Mask.Static, hit)).toBe(true);
    expect(hit.ref.kind).toBe('static');
    expect(ph.raycast(V(9, 0.45, 3), V(0, 0, 1), 10, Mask.Prop, hit)).toBe(true);
    expect(hit.ref).toEqual({ kind: 'prop', index: 4 });
    const r = ph.spawnRagdoll(12, stand(0, 0, -6), V(), {});
    ph.step(1 / 60, 0);
    expect(ph.raycast(V(0, 1.68, -9), V(0, 0, 1), 10, Mask.Bullet, hit)).toBe(true);
    expect(hit.ref).toEqual({ kind: 'ragdoll', id: 12, bone: bone('head') });
    r.remove();
    ph.createMover(7, 0.3, 1.8, V(0, 0, -6));
    expect(ph.raycast(V(0, 1, -9), V(0, 0, 1), 10, Mask.Actor, hit)).toBe(true);
    expect(hit.ref).toEqual({ kind: 'actor', id: 7 });
    expect(ph.raycast(V(0, 1, -9), V(0, 0, 1), 10, 0, hit)).toBe(false);
    expect(ph.clearLine(V(0, 1.5, -8), V(0, 1.5, 0))).toBe(true);
    expect(ph.clearLine(V(-2, 1.5, 0), V(-2, 1.5, 4))).toBe(false);
  });

  it('gates block, then do not', async () => {
    await world((l) => l.gates.push({ id: 'door', collider: { c: [0, 1.1, -5], h: [2, 1.1, 0.06], mat: 'metal' }, node: '', move: [0, 2.2, 0], start: 'closed' }));
    expect(ph.clearLine(V(0, 1, -7), V(0, 1, -3))).toBe(false);
    ph.setGate('door', true);
    expect(ph.clearLine(V(0, 1, -7), V(0, 1, -3))).toBe(true);
    ph.setGate('door', false);
    expect(ph.clearLine(V(0, 1, -7), V(0, 1, -3))).toBe(false);
  });
});

describe('living people', () => {
  const walk = (m: ReturnType<PhysicsImpl['createMover']>, vx: number, vz: number, sec: number, dt = 1 / 60): void => {
    let vy = 0;
    for (let t = 0; t < sec; t += dt) {
      vy = m.grounded ? 0 : vy - 12 * dt;
      m.move(V(vx, vy, vz), dt);
    }
  };
  it('climb the stairs, slide along walls and stop at cover', async () => {
    await world();
    const m = ph.createMover(0, 0.32, 1.8, V(-13, 0, 0));
    walk(m, 0, 3, 2.4);
    expect(m.pos.y).toBeCloseTo(3.2, 1);
    expect(m.grounded).toBe(true);
    m.teleport(V(12, 0, -8));
    walk(m, 3, 3, 1.5);
    expect(m.pos.x).toBeLessThan(13.7);
    expect(m.pos.z).toBeGreaterThan(-4.5);
    expect(m.floor).toBe('concrete');
    m.teleport(V(-3, 0, -1.5));
    walk(m, 0, 3, 1.2);
    expect(m.pos.z).toBeLessThan(0);
    expect(m.vel.length()).toBeLessThan(0.3);
  });

  it('manage a 0.3 m step but not a 0.5 m one, a 40 degree slope but not a 55 degree one', async () => {
    const ramp = (deg: number, x: number): LevelData['colliders'][number] => {
      const a = (deg * Math.PI) / 180, q = quat().setFromAxisAngle(V(1, 0, 0), -a);
      return { c: [x, Math.sin(a) * 2 - 0.1 * Math.cos(a), -5 + Math.cos(a) * 2], h: [1, 0.1, 2.4], q: [q.x, q.y, q.z, q.w], mat: 'concrete' };
    };
    await world((l) => l.colliders.push({ c: [0, 0.15, -4], h: [1, 0.15, 1], mat: 'wood' }, { c: [3, 0.25, -4], h: [1, 0.25, 1], mat: 'wood' }, ramp(40, -4), ramp(55, 11)));
    const go = (x: number): number => {
      const m = ph.createMover(4, 0.32, 1.8, V(x, 0, -6.4));
      walk(m, 0, 2.5, 0.9);
      return m.pos.y;
    };
    expect(go(0)).toBeCloseTo(0.3, 1);
    expect(go(3)).toBeLessThan(0.1);
    expect(go(-4)).toBeGreaterThan(0.6);
    expect(go(11)).toBeLessThan(0.35);
  });

  it('get low under things and cannot stand up until there is room', async () => {
    await world((l) => l.colliders.push({ c: [0, 1.4, -4], h: [2, 0.4, 1], mat: 'metal' }));
    const m = ph.createMover(0, 0.32, 1.8, V(0, 0, -6));
    walk(m, 0, 3, 1);
    expect(m.pos.z).toBeLessThan(-5.2);
    m.setLow(true);
    walk(m, 0, 3, 0.55);
    expect(m.pos.z).toBeGreaterThan(-4.8);
    const hit: RayHit = { point: V(), normal: V(), dist: 0, surface: 'dirt', ref: { kind: 'static' } };
    m.setLow(false);
    walk(m, 0, 0.5, 0.1);
    expect(ph.raycast(V(m.pos.x, 0.85, m.pos.z - 2), V(0, 0, 1), 3, Mask.Actor, hit)).toBe(false); // still down
    walk(m, 0, 3, 1);
    expect(ph.raycast(V(m.pos.x, 1.4, m.pos.z - 1), V(0, 0, 1), 3, Mask.Actor, hit)).toBe(true); // up again
  });

  it('dive through windows', async () => {
    await world();
    const breaks = gather('glassBreak'), m = ph.createMover(0, 0.32, 1.8, V(-2, 0, 1.2));
    walk(m, 0, 2, 0.8);
    expect(m.pos.z).toBeLessThan(2.2);
    expect(breaks).toHaveLength(0);
    walk(m, 0, 6, 0.4);
    expect(breaks.map((b) => b.id)).toEqual(['g0']);
    expect(m.pos.z).toBeGreaterThan(2.8);
  });

  it('are bowled over: the callback comes once, with the speed, and the body carries on', async () => {
    await world();
    const calls: { id: number; speed: number; kind: string }[] = [];
    ph.createMover(8, 0.32, 1.8, V(0, 0, -4));
    ph.createMover(9, 0.32, 1.8, V(0.2, 0, -2));
    ph.onActorStruck = (id, vel, by) => {
      calls.push({ id, speed: vel.length(), kind: by.kind });
      const z = id === 8 ? -4 : -2;
      ph.removeMover(id);
      ph.spawnRagdoll(id, stand(0, 0, z), vel.clone().multiplyScalar(0.7), {});
    };
    const r = ph.spawnRagdoll(1, stand(0, 0.1, -7), V(0, 1.5, 11), {});
    run(0.8);
    expect(calls.map((c) => c.id)).toEqual([8, 9]);
    expect(calls[0]!.kind).toBe('ragdoll');
    expect(calls[0]!.speed).toBeGreaterThan(8);
    expect(r.pelvis.z).toBeGreaterThan(-3);
    const second = ph.ragdolls.find((x) => x.id === 9)!;
    expect(second.pelvis.z).toBeGreaterThan(-1.6);
  });

  it('who are left standing are solid', async () => {
    await world();
    let calls = 0;
    ph.createMover(0, 0.32, 1.8, V(0, 0, -4));
    ph.onActorStruck = () => void calls++;
    const r = ph.spawnRagdoll(1, stand(0, 0.1, -6.4), V(0, 0.5, 7), {});
    run(1.2);
    expect(calls).toBe(1);
    expect(r.pelvis.z).toBeLessThan(-3.2);
  });
});

describe('housekeeping', () => {
  it('twenty reloads do not grow the heap', async () => {
    await world();
    const cycle = (): void => {
      ph.clear();
      ph.loadLevel(level, greyProps);
      for (let i = 0; i < 3; i++) ph.spawnRagdoll(i, stand(i * 2 - 4, 0, -6), V(0, 2, 5), { heavy: i === 2 });
      ph.createMover(0, 0.3, 1.8, V(0, 0, -8)).move(V(0, -1, 1), 1 / 60);
      ph.spawnProp('chair', V(0, 2, -5), quat(), V(1, 0, 0));
      ph.hitGlass('g0', V(-2, 1, 2.4), V(0, 0, 1), 999);
      ph.blast(V(0, 0.4, -6), 4, 10, 4);
      run(0.05);
    };
    for (let i = 0; i < 4; i++) cycle();
    ph.clear();
    const before = ph.memory();
    for (let i = 0; i < 20; i++) cycle();
    ph.clear();
    expect(ph.memory() - before).toBeLessThan(4096);
    expect(ph.stats.bodies).toBe(0);
  });

  it('a full house: the oldest body makes room, props recycle their places', async () => {
    await world();
    for (let i = 0; i < 18; i++) ph.spawnRagdoll(i + 1, stand(-8 + (i % 9) * 1.8, 0, -8 + Math.floor(i / 9) * 2), V(), {});
    expect(ph.ragdolls.length).toBeLessThanOrEqual(14);
    expect(ph.ragdolls.some((r) => r.id === 18)).toBe(true);
    for (let i = 0; i < 120; i++) ph.spawnProp('crate', V(-10 + (i % 20), 1 + Math.floor(i / 20), 0), quat(), V());
    expect(ph.props.length).toBeLessThanOrEqual(96);
    run(0.2);
    expect(ph.props.every((p, i) => p.index === i)).toBe(true);
  });
});
