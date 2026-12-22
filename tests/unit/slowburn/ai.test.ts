/** Foes, their squad and the director, fought headlessly with the stand-in physics and animator from labs/ai.fakes.ts. */
import { beforeAll, describe, expect, it } from 'vitest';
import { arena, EXPERT, fighter, Sim, Vector3, type Pilot, type SimOptions } from '../../../apps/slowburn/labs/ai.sim';
import type { FakePhysics } from '../../../apps/slowburn/labs/ai.fakes';
import { heatOfWave } from '../../../apps/slowburn/src/ai';
import { CFG, DIR } from '../../../apps/slowburn/src/ai/config';
import type { Foe } from '../../../apps/slowburn/src/ai/foe';
import { initNav, Nav, NavPath } from '../../../apps/slowburn/src/ai/nav';
import { bakeNav, buildNav, checkNav } from '../../../apps/slowburn/src/ai/navbuild';
import { goTo, steer, walk } from '../../../apps/slowburn/src/ai/steer';
import { greybox, greyProps } from '../../../apps/slowburn/src/assets/greybox';
import type { ActorHit, BoxCollider, EnemyType, HitOptions, LevelData, LoadedLevel } from '../../../apps/slowburn/src/core/contracts';

const v = (x: number, y: number, z: number): Vector3 => new Vector3(x, y, z);
/** The greybox with its mesh already baked, so every fight here starts at once. */
let baked = new Uint8Array(0);
const hall = (): LoadedLevel => ({ ...greybox(), nav: baked });
const fight = (o: Partial<SimOptions> = {}): Promise<Sim> => new Sim({ level: hall(), props: greyProps, seed: 1, ...o }).init();
/** Walks to a spot and looks at whoever is nearest; harmless. */
const stand = (x: number, z: number): Pilot => (s) => {
  const n = s.living[0], h = s.hero;
  if (n) h.yaw = Math.atan2(n.pos.x - h.pos.x, n.pos.z - h.pos.z);
  h.move.set(x - h.pos.x, 0, z - h.pos.z);
};
const hitAt = (f: Foe, zone: ActorHit['zone'] = 'torso', bone = 3): ActorHit => ({ id: f.id, bone, zone, point: f.chest.clone(), dist: 5 });
const PUSH: HitOptions = { push: 2.6, lift: 1.5, spin: 5, stack: 0 };

/** Two rooms and one doorway of the given width. */
function doorway(gap: number, gate = false): LoadedLevel {
  const g = greybox(), w = (8 - gap / 2) / 2;
  const wall = (c: BoxCollider['c'], h: BoxCollider['h']): BoxCollider => ({ c, h, mat: 'concrete' });
  const data: LevelData = {
    ...g.data, glass: [], props: [], covers: [], encounters: [], bounds: { min: [-8, 0, -8], max: [8, 3, 8] }, playerStart: { pos: [7, 0, -7], yaw: 0 },
    colliders: [
      wall([0, -0.25, 0], [8, 0.25, 8]), wall([0, 1.5, 8.15], [8, 1.5, 0.15]), wall([0, 1.5, -8.15], [8, 1.5, 0.15]), wall([8.15, 1.5, 0], [0.15, 1.5, 8]), wall([-8.15, 1.5, 0], [0.15, 1.5, 8]),
      wall([gap / 2 + w, 1.5, 0], [w, 1.5, 0.15]), wall([-gap / 2 - w, 1.5, 0], [w, 1.5, 0.15]),
    ],
    gates: gate ? [{ id: 'door', collider: wall([0, 1.1, 0], [gap / 2, 1.1, 0.08]), node: 'gate_door', move: [gap, 0, 0], start: 'open' }] : [],
    spawns: Array.from({ length: 6 }, (_, i) => ({ id: `s${i}`, pos: [-3 + (i % 3) * 3, 0, i < 3 ? -5 : 5] as [number, number, number], yaw: 0 })),
  };
  return { ...g, data };
}

beforeAll(async () => {
  await initNav();
  baked = new Uint8Array((await bakeNav(greybox().data)).bytes);
});

describe('navigation', () => {
  it('builds the greybox, stands everyone on it, and climbs the stairs to the balcony', () => {
    const { data } = greybox();
    const b = buildNav(data), r = checkNav(data, b.mesh);
    expect(r.problems).toEqual([]);
    expect(r.area).toBeGreaterThan(450);
    const nav = new Nav(), p = new NavPath();
    nav.load(data, new Uint8Array(0));
    expect(nav.path(v(0, 0, -8), v(2, 3.2, 8.2), p)).toBe(true);
    expect(p.partial).toBe(false);
    expect(p.pts[(p.n - 1) * 3 + 1]!).toBeGreaterThan(3);
    let onStairs = 0;
    for (let i = 0; i < p.n; i++) if (p.pts[i * 3]! < -11.5) onStairs++;
    expect(onStairs).toBeGreaterThanOrEqual(2);
  });

  it('bakes to bytes that import to the same mesh', () => {
    const { data } = greybox(), a = new Nav(), b = new Nav(), p = new NavPath(), q = new NavPath();
    a.load(data, baked);
    b.load(data, new Uint8Array(0));
    expect(baked.length).toBeGreaterThan(2000);
    expect(a.path(v(6, 0, -6), v(-3, 3.2, 8.2), p) && b.path(v(6, 0, -6), v(-3, 3.2, 8.2), q)).toBe(true);
    expect(p.length).toBeCloseTo(q.length, 1);
  });

  it('shut gates and whole windows close a route, open and broken ones clear it', () => {
    const nav = new Nav(), p = new NavPath(), room = doorway(1.1, true).data;
    nav.load(room, new Uint8Array(0));
    expect(nav.path(v(0, 0, -4), v(0, 0, 4), p) && !p.partial).toBe(true);
    nav.setOpen('gate', 'door', false);
    expect(nav.path(v(0, 0, -4), v(0, 0, 4), p) && !p.partial).toBe(false);
    nav.load(greybox().data, new Uint8Array(0));
    nav.path(v(-2, 0, 1.2), v(-2, 0, 4), p);
    const round = p.length;
    nav.setOpen('glass', 'g0', true);
    nav.path(v(-2, 0, 1.2), v(-2, 0, 4), p);
    expect(round).toBeGreaterThan(4);
    expect(p.length).toBeLessThan(3);
  });

  it('three a side cross one 1.1 m doorway both ways without jamming or walking through each other', async () => {
    const s = await fight({ level: doorway(1.1), seed: 3 }), c = s.ctx;
    s.hero.alive = false;
    for (const p of c.level!.spawns) c.director.spawn('gunner', 'kurogane', v(...p.pos), 0, true, false);
    const foes = s.living, goals = foes.map((f) => v(-f.pos.x, 0, -f.pos.z)), done = foes.map(() => false);
    let t = 0, closest = 9;
    for (; t < 20 && done.includes(false); t += 1 / 60) {
      c.dt = 1 / 60; c.now += c.dt; c.pathBudget = 3;
      c.doors.update(c);
      foes.forEach((f, i) => { f.act = 'move'; goTo(f, goals[i]!.x, 0, goals[i]!.z, 4.2, 0.3); steer(c, f); walk(c, f); if (f.pos.distanceTo(goals[i]!) < 0.6) done[i] = true; });
      for (let i = 0; i < foes.length; i++) for (let j = 0; j < i; j++) closest = Math.min(closest, foes[i]!.pos.distanceTo(foes[j]!.pos));
    }
    expect(done).not.toContain(false);
    expect(t).toBeLessThan(15);
    expect(closest).toBeGreaterThan(0.55);
  });
});

describe('being shot', () => {
  it('tells head from torso from limb, takes the nearest body, and misses fairly', async () => {
    const s = await fight();
    s.step(1 / 60);
    const [a, b] = s.living as [Foe, Foe], out: ActorHit = { id: 0, bone: -1, zone: 'torso', point: v(0, 0, 0), dist: 0 };
    const front = v(Math.sin(a.yaw), 0, Math.cos(a.yaw)), shoot = (at: Vector3, fat = 0): boolean => s.ai.hitTest(at.clone().addScaledVector(front, 3), at.clone().addScaledVector(front, -3), fat, out);
    expect(shoot(a.head)).toBe(true);
    expect([out.id, out.zone, out.bone]).toEqual([a.id, 'head', 5]);
    expect(out.dist).toBeGreaterThan(2.7);
    expect(out.dist).toBeLessThan(3);
    expect(shoot(a.chest)).toBe(true);
    expect(out.zone).toBe('torso');
    const p = a.pose.p, knee = v(p[45]!, p[46]!, p[47]!);
    expect(shoot(knee)).toBe(true);
    expect(out.zone).toBe('limb');
    expect([14, 15]).toContain(out.bone);
    const over = a.head.clone().add(v(0, 0.3, 0));
    expect(shoot(over)).toBe(false);
    expect(shoot(over, 0.3)).toBe(true); // a fat finger forgives
    expect(out.zone).not.toBe('head'); // but does not hand out head shots
    // Two in a row: the first one stops it.
    const line = b.chest.clone().sub(a.chest), from = a.chest.clone().addScaledVector(line, -0.5), to = b.chest.clone().addScaledVector(line, 0.5);
    from.y = to.y = a.chest.y;
    expect(s.ai.hitTest(from, to, 0.02, out)).toBe(true);
    expect(out.id).toBe(a.id);
  });

  it('kills into a ragdoll that carries the last hit, drops the gun, and reports who is left', async () => {
    const s = await fight();
    s.step(1 / 60);
    const f = s.living[0]!;
    let left = -1;
    s.on('enemyDown', (e) => { left = e.left; expect(e.id).toBe(f.id); });
    expect(s.ai.damage(hitAt(f), v(0, 0, 1), 60, PUSH, 'twins', 0).killed).toBe(false);
    expect(s.ai.damage(hitAt(f), v(0, 0, 1), 60, PUSH, 'twins', 0).killed).toBe(true);
    expect(f.alive).toBe(false);
    expect(f.ragdoll!.velocity.z).toBeGreaterThan(2);
    expect(left).toBe(9);
    s.run(1.5);
    expect(f.pose).toBe(f.ragdoll!.pose);
    expect(f.weaponPos.y).toBeLessThan(0.4);
  });

  it('a hard but survivable hit knocks them down, and they get back up', async () => {
    const s = await fight();
    s.pilot = stand(0, -5);
    s.run(1);
    const f = s.living[0]!;
    s.ai.damage(hitAt(f), v(0, 0, 1), 20, { push: 9, lift: 3, spin: 4, stack: 0 }, 'loudhailer', 0);
    expect(f.alive && !!f.ragdoll).toBe(true);
    expect(s.run(9, () => f.up && f.act !== 'getup')).toBeLessThan(8);
    expect(f.hp).toBeGreaterThan(0);
    expect(s.ctx.nav.nearest(f.pos.x, f.pos.y, f.pos.z, null, 0.6, 0.6)).not.toBe(0);
  });

  it('a body in flight bowls over whoever it meets', async () => {
    const s = await fight();
    s.step(1 / 60);
    const [a, b] = s.living as [Foe, Foe], d = b.chest.clone().sub(a.chest).setY(0).normalize();
    s.ai.damage(hitAt(a), d, 500, { push: 11, lift: 1.2, spin: 4, stack: 0 }, 'shunt', 0);
    s.run(1.2, () => !b.up);
    expect(b.up).toBe(false);
  });

  it('banks Slowburn hits on the living and lets go of them when time comes back', async () => {
    const s = await fight();
    s.step(1 / 60);
    const f = s.living[0]!;
    s.setSlow(true);
    s.run(0.6);
    for (let i = 0; i < 2; i++) { s.ai.damage(hitAt(f), v(0, 0, 1), 25, { ...PUSH, push: 1.3, stack: 1.7 }, 'twins', 1); s.step(1 / 60); }
    expect(f.up).toBe(true);
    s.setSlow(false);
    s.run(1, () => !f.up);
    expect(f.alive && !f.up).toBe(true);
    expect(f.ragdoll!.velocity.length()).toBeGreaterThan(1.5);
  });

  it('a heavy loses his plates before he staggers, and flies furthest at the end', async () => {
    const s = await fight({ level: arena(hall(), [['heavy', 'gunner']]) });
    s.step(1 / 60);
    const h = s.living.find((f) => f.type === 'heavy')!, g = s.living.find((f) => f.type === 'gunner')!;
    s.ai.damage(hitAt(h), v(0, 0, 1), 150, PUSH, 'twins', 0);
    expect(h.armour).toBeGreaterThan(0);
    expect(h.act).not.toBe('stagger');
    s.ai.damage(hitAt(h), v(0, 0, 1), 90, PUSH, 'twins', 0);
    expect([h.armour, h.act]).toEqual([0, 'stagger']);
    s.ai.damage(hitAt(h), v(0, 0, 1), 900, PUSH, 'twins', 0);
    s.ai.damage(hitAt(g), v(0, 0, 1), 900, PUSH, 'twins', 0);
    expect(h.ragdoll!.velocity.z).toBeGreaterThan(g.ragdoll!.velocity.z * 1.3);
  });
});

describe('the squad', () => {
  it('never has more than three shooting at once, moves between covers, and keeps the pressure on', async () => {
    const s = await fight({ level: arena(hall(), [Array<EnemyType>(8).fill('gunner')]) });
    s.god = true;
    s.pilot = stand(0, -4.5);
    let most = 0, still = 0, worst = 0;
    const covers = new Set<number>(), since = new Map<number, number>(), last = new Map<number, Vector3>();
    s.run(30, () => {
      const busy = s.living.filter((f) => f.act === 'aim' || f.act === 'fire' || f.act === 'hold' || f.act === 'dash').length;
      most = Math.max(most, busy);
      for (const f of s.living) {
        if (f.act === 'hide') covers.add(f.cover);
        // Nobody stands about in the open.
        const p = last.get(f.id) ?? f.pos.clone();
        if (f.cover < 0 && f.act !== 'spawn' && p.distanceTo(f.pos) < 0.35) still = since.get(f.id) ?? s.time.world; else { still = s.time.world; last.set(f.id, f.pos.clone()); }
        since.set(f.id, still);
        worst = Math.max(worst, s.time.world - still);
      }
      return false;
    });
    expect(most).toBeLessThanOrEqual(CFG.difficulty.shooters[1]);
    expect(most).toBeGreaterThanOrEqual(2);
    expect(covers.size).toBeGreaterThanOrEqual(4);
    expect(worst).toBeLessThan(2.6);
    expect(s.shotsBy.gunner).toBeGreaterThan(40);
    expect(s.hurtTotal).toBeGreaterThan(20);
  });

  it('opens with warning shots: the first burst of a fight does not touch a Runner who stands still', async () => {
    for (const seed of [2, 5, 9]) {
      const s = await fight({ seed });
      s.pilot = stand(0, -5);
      s.run(25, () => (s.shotsBy.gunner ?? 0) >= 4);
      s.run(0.2);
      expect(s.shotsBy.gunner).toBeGreaterThanOrEqual(4);
      expect(s.hurtTotal).toBe(0);
    }
  });

  it('somebody on the charge goes through a shop window, not round it', async () => {
    const base = hall(), s = await fight({ level: arena({ ...base, data: { ...base.data, spawns: [{ id: 'bar', pos: [-2, 0, 4.2], yaw: Math.PI }] } }, [['rusher']]) });
    s.god = true;
    s.pilot = stand(-2, -5);
    s.run(8, () => (s.counts.glassBreak ?? 0) > 0);
    expect(s.counts.glassBreak).toBe(1);
    expect(s.living[0]!.act).toBe('rush');
    s.run(4, () => (s.hitsBy.rusher ?? 0) > 0);
    expect(s.hitsBy.rusher ?? 0).toBeGreaterThan(0);
  });

  it('rushers reach a Runner who stands still, and hit; the sniper shows his laser first', async () => {
    const s = await fight({ level: arena(hall(), [['rusher', 'rusher', 'sniper']]) });
    s.god = true;
    s.pilot = stand(0, -5);
    let aimed = 0, held = 0;
    s.on('sniperAim', (e) => { if (e.charge > 0) aimed++; if (e.charge > 0.8) held++; });
    s.run(22);
    expect(s.hitsBy.rusher ?? 0).toBeGreaterThan(10);
    expect(s.shotsBy.sniper ?? 0).toBeGreaterThan(0);
    expect(aimed).toBeGreaterThan(60);
    expect(held).toBeGreaterThan(10);
  });
});

describe('the director', () => {
  it('a scripted Runner who shoots the nearest foe clears the greybox from start to finish', async () => {
    const s = await fight({ seed: 4 }), order: string[] = [];
    s.pilot = fighter(EXPERT);
    let last = 0;
    s.on('encounterStart', (e) => order.push(`start ${e.id}`));
    s.on('enemyDown', (e) => { last = e.id; order.push(`${e.left}`); });
    s.on('encounterClear', (e) => { order.push(`clear ${e.id}`); expect(e.lastId).toBe(last); });
    expect(s.ai.encounter).toBeNull();
    s.step(1 / 60);
    expect(s.living).toHaveLength(4); // the first wave is already there, minding its own business
    expect(s.living.every((f) => !f.aware)).toBe(true);
    s.run(90, () => (s.counts.encounterClear ?? 0) > 0 || !s.hero.alive);
    expect(order).toEqual(['start e0', '9', '8', '7', '6', '5', '4', '3', '2', '1', '0', 'clear e0']);
    expect(s.ai.encounter).toMatchObject({ id: 'e0', active: false, left: 0 });
    const lying = (): number => s.foes.filter((f) => f.present).length;
    expect(lying()).toBeGreaterThan(5); // bodies lie where they fell
    s.pilot = null;
    s.place([0, 0, -9], Math.PI); // and are cleared up: first the ones nobody is looking at, then the rest
    s.run(DIR.bodies.minAge + DIR.bodies.dissolve + 2);
    expect(lying()).toBeLessThan(3);
    s.run(DIR.bodies.keep, undefined, 1 / 20);
    expect(lying()).toBe(0);
    expect((s.physics as FakePhysics).ragdolls).toHaveLength(0);
  });

  it('retry empties the room, puts the gates back, and the fight can be had again', async () => {
    const lvl = arena(doorwayFight(), [['gunner', 'gunner'], ['gunner']], { whenLeft: 0 });
    const s = await fight({ level: lvl, seed: 6 }), gates: boolean[] = [];
    s.on('gate', (e) => gates.push(e.open));
    s.pilot = (x) => x.hero.move.set(0 - x.hero.pos.x, 0, 3 - x.hero.pos.z);
    s.run(8, () => gates.length > 0);
    expect(gates).toEqual([false]);
    s.run(1);
    s.hero.alive = false;
    const at = s.ai.retry();
    expect(gates).toEqual([false, true]);
    expect(at.pos).toEqual([0, 0, -6]);
    expect(s.foes.some((f) => f.present)).toBe(false);
    expect(s.ai.encounter).toBeNull();
    expect([...(s.physics as FakePhysics).movers.keys()]).toEqual([0]);
    expect((s.physics as FakePhysics).ragdolls).toHaveLength(0);
    s.place(at.pos, at.yaw);
    s.god = true;
    s.pilot = stand(0, 3); // in through the door again, and only then the shooting
    s.run(8, () => gates.length === 3);
    s.pilot = fighter(EXPERT);
    s.run(90, () => (s.counts.encounterClear ?? 0) > 0);
    expect(s.counts.encounterClear).toBe(1);
    expect(gates).toEqual([false, true, false, true]);
  });

  it('sends reinforcements in where the Runner cannot see them, and never more than ten at a time', async () => {
    const s = await fight({ level: arena(hall(), [['gunner'], Array<EnemyType>(14).fill('gunner')], { delay: 1 }) });
    s.god = true;
    s.pilot = stand(0, -5);
    let most = 0;
    s.run(14, () => { most = Math.max(most, s.living.length); return false; }, 1 / 30);
    expect(most).toBe(DIR.maxAlive);
    expect(s.ai.encounter!.left).toBe(15);
  });

  it('runs three minutes of Heatwave: waves grow, bodies stay within budget, nothing turns into NaN', async () => {
    const s = await fight({ seed: 8 });
    s.god = true;
    s.ai.startHeatwave();
    s.pilot = fighter({ ...EXPERT, react: 0.05, slowEvery: 1e9 });
    const seen = new Set<EnemyType>();
    let bodies = 0;
    s.on('enemyDown', (e) => seen.add(e.type));
    s.run(180, () => {
      let dead = 0;
      for (const f of s.foes) {
        if (!f.present) continue;
        if (!f.alive) dead++;
        const p = f.pose.p, q = f.pose.q;
        let sum = f.pos.x + f.pos.y + f.pos.z + f.yaw + f.aim + f.crouch + f.threat + f.weaponPos.x + f.glow;
        for (let i = 0; i < 66; i++) sum += p[i]!;
        for (let i = 0; i < 88; i++) sum += q[i]!;
        if (!Number.isFinite(sum)) throw new Error(`${f.type} ${f.id} (${f.act}) is not a number at ${s.time.world.toFixed(1)} s`);
      }
      bodies = Math.max(bodies, dead);
      return false;
    }, 1 / 20);
    expect(s.ai.wave).toBeGreaterThan(6);
    expect(heatOfWave(s.ai.wave)).toBeGreaterThanOrEqual(4);
    expect(bodies).toBeLessThanOrEqual(12);
    for (const t of ['gunner', 'rusher', 'shotgunner', 'drone'] as EnemyType[]) expect(seen).toContain(t);
  }, 60_000);
});

describe('drones', () => {
  it('one that waits and is shot starts the fight, and a route to it runs along the floor', async () => {
    const s = await fight({ level: arena(hall(), [['drone', 'drone']]) });
    s.run(0.5);
    const f = s.living[0]!, out = v(0, 0, 0);
    expect([s.living.length, s.ai.encounter]).toEqual([2, null]);
    expect((s.ai as unknown as { nextStep(a: Vector3, b: Vector3, o: Vector3): boolean }).nextStep(s.hero.pos, f.pos, out)).toBe(true);
    expect(f.pos.y - out.y).toBeGreaterThan(1.5);
    s.ai.damage(hitAt(f, 'torso', 0), v(0, 0, 1), 5, PUSH, 'twins', 0);
    expect(s.ai.encounter!.active).toBe(true);
    s.run(1);
    expect(s.living.every((x) => x.aware)).toBe(true);
  });

  it('one that is boxed in climbs out and joins the fight', async () => {
    const base = arena(hall(), [['drone']]), id = base.data.encounters[0]!.waves[0]!.enemies[0]!.spawn, at = base.data.spawns.find((x) => x.id === id)!.pos;
    const side = (x: number, z: number): BoxCollider => ({ c: [at[0] + x * 1.3, at[1] + 1.7, at[2] + z * 1.3], h: [z ? 1.4 : 0.1, 1.7, x ? 1.4 : 0.1], mat: 'concrete' });
    const s = await fight({ level: { ...base, data: { ...base.data, colliders: [...base.data.colliders, side(1, 0), side(-1, 0), side(0, 1), side(0, -1)] } } });
    s.god = true;
    s.pilot = stand(0, -4.5);
    s.run(14, () => s.living.some((f) => Math.hypot(f.pos.x - at[0], f.pos.z - at[2]) > 2.5), 1 / 30);
    expect(Math.hypot(s.living[0]!.pos.x - at[0], s.living[0]!.pos.z - at[2])).toBeGreaterThan(2.5);
  });
});

describe('the Auditor', () => {
  it('goes through three phases, opens his pack after a sweep, and leaves with the biggest throw of the game', async () => {
    const s = await fight({ level: arena(hall(), [['boss']]), seed: 2 }), phases: number[] = [];
    s.god = true;
    s.pilot = stand(0, -5);
    s.on('bossPhase', (e) => phases.push(e.phase));
    s.run(3);
    const boss = s.living[0]!, acts = new Set<string>();
    expect(s.ai.bossInfo).toEqual({ name: CFG.boss.name, hp: 1 });
    s.run(25, () => { acts.add(boss.act); return boss.act === 'vent'; });
    expect([...acts]).toEqual(expect.arrayContaining(['aim', 'sweep']));
    expect(s.shotsBy.boss).toBeGreaterThan(20);
    // From behind, the pack takes the full weight of it.
    s.run(0.6);
    const out: ActorHit = { id: 0, bone: 0, zone: 'torso', point: v(0, 0, 0), dist: 0 }, p = boss.pose.p, back = v(-Math.sin(boss.yaw), 0, -Math.cos(boss.yaw));
    const pack = v(p[9]!, p[10]!, p[11]!).addScaledVector(back, 0.35);
    expect(s.ai.hitTest(pack.clone().addScaledVector(back, 3), pack, 0.03, out)).toBe(true);
    expect([out.zone, out.bone]).toEqual(['head', 3]);
    const wear = (share: number): void => { while (boss.hp / boss.maxHp > share) s.ai.damage(hitAt(boss), v(0, 0, 1), 60, PUSH, 'twins', 0); };
    wear(0.6);
    expect(boss.act).toBe('stagger');
    s.run(30, () => { acts.add(boss.act); return acts.has('slam') && acts.has('call'); });
    expect([...acts]).toEqual(expect.arrayContaining(['coil', 'leap', 'slam', 'call']));
    expect(s.living.some((f) => f.type === 'drone')).toBe(true);
    wear(0.3);
    expect(phases).toEqual([1, 2, 3]);
    s.run(1);
    wear(0);
    expect(boss.alive).toBe(false);
    expect(boss.ragdoll!.velocity.length()).toBeGreaterThan(18);
    expect(s.living).toHaveLength(0); // the drones go with him
    expect(s.counts.encounterClear).toBe(1);
  });
});

describe('cost', () => {
  it('ten foes think, walk, aim and pose in under 1.2 ms a tick', async () => {
    const s = await fight({ level: arena(hall(), [['gunner', 'gunner', 'gunner', 'gunner', 'rusher', 'rusher', 'shotgunner', 'shotgunner', 'heavy', 'sniper']]) });
    s.god = true;
    s.pilot = stand(0, -5);
    s.run(5); // warm up
    const ms: number[] = [];
    s.run(8, () => { ms.push(s.ms); return false; });
    expect(s.living).toHaveLength(10);
    ms.sort((a, b) => a - b);
    // The median: this machine has other things on its mind.
    expect(ms[ms.length >> 1]!).toBeLessThan(1.2);
  });
});

/** The two rooms again, with a gate in the door that shuts behind the Runner. */
function doorwayFight(): LoadedLevel {
  const l = doorway(1.4, true);
  l.data.playerStart = { pos: [0, 0, -6], yaw: 0 };
  l.data.spawns = [{ id: 's0', pos: [-4, 0, 6], yaw: Math.PI }, { id: 's1', pos: [4, 0, 6], yaw: Math.PI }, { id: 's2', pos: [6, 0, 6.5], yaw: Math.PI }];
  l.data.encounters = [{ id: 'room', title: 'The far room', trigger: { min: [-8, -1, 1], max: [8, 3, 8] }, waves: [], gates: ['door'], checkpoint: { pos: [0, 0, -6], yaw: 0 } }];
  return l;
}
