/**
 * FX lab. ?tier=max|high|mid|low &rain=0..1 &still &plain (skip POST) &body (a stand-in person for scale)
 * window.__lab: ready, step(real s), world(world s), slow(on, now?), render(), go(name), cam(...), shoot(...), fx, bus, r, report().
 * Every effect of the module can be set off with go(name); names are the keys of `scenes` below.
 */
import { Quaternion, Vector3 } from 'three';
import rig from '../content/rig.json';
import { greybox, greyProps } from '../src/assets/greybox';
import type { BulletView, EnemyType, GameEvents, LoadedLevel, Surface, Tier, TimeState, Vec3Tuple, WeaponId, WorldPose } from '../src/core/contracts';
import { createBus } from '../src/core/events';
import { Rng } from '../src/core/math';
import { createFx } from '../src/fx';
import { createRenderer, qualityFor } from '../src/render';

const params = new URLSearchParams(location.search);
const still = params.has('still');
if (params.has('plain')) (globalThis as { __plainPost?: boolean }).__plainPost = true;
const rain = Number(params.get('rain') ?? 0);

const canvas = document.getElementById('c') as HTMLCanvasElement;
const hud = document.getElementById('hud')!;
const r = createRenderer(canvas, qualityFor((params.get('tier') ?? 'max') as Tier));
const size = (): void => r.resize(innerWidth, innerHeight, Math.min(Number(params.get('dpr') ?? devicePixelRatio), r.quality.pixelRatio));
size();
addEventListener('resize', size);

const bus = createBus();
const fx = createFx(r, bus);
const rng = new Rng(3);
const v3 = (a: Vec3Tuple): Vector3 => new Vector3(...a);

const time: TimeState = { real: 0, realDt: 0, world: 0, worldDt: 0, heroDt: 0, scale: 1, burn: 0 };
r.look.time = time;
let slowWanted = false;

/* ---- bullets with the simplest possible flight and boxes to hit ---- */
interface Round extends BulletView { left: number }
const rounds: Round[] = Array.from({ length: 96 }, () => ({ active: false, hero: true, weapon: 'twins' as WeaponId | EnemyType, pos: new Vector3(), prev: new Vector3(), dir: new Vector3(0, 0, 1), age: 0, speed: 0, left: 0 }));
fx.bullets = rounds;
let level: LoadedLevel;
const hitE = { pos: new Vector3(), normal: new Vector3(), dir: new Vector3(), surface: 'concrete' as Surface, weapon: 'twins' as WeaponId | EnemyType, heroShot: true };
function trace(o: Vector3, d: Vector3, max: number): number {
  let best = max;
  for (const c of level.data.colliders) {
    let lo = 0;
    let hi = best;
    let axis = 0;
    for (let a = 0; a < 3 && lo <= hi; a++) {
      const p = o.getComponent(a) - c.c[a]!, q = d.getComponent(a);
      if (Math.abs(q) < 1e-6) {
        if (Math.abs(p) > c.h[a]!) hi = -1;
        continue;
      }
      const t0 = (-Math.sign(q) * c.h[a]! - p) / q, t1 = (Math.sign(q) * c.h[a]! - p) / q;
      if (t0 > lo) {
        lo = t0;
        axis = a;
      }
      hi = Math.min(hi, t1);
    }
    if (lo > 1e-4 && lo <= hi && lo < best) {
      best = lo;
      hitE.normal.set(0, 0, 0).setComponent(axis, -Math.sign(d.getComponent(axis)));
      hitE.surface = c.mat;
    }
  }
  return best;
}
function fly(dt: number): void {
  for (const b of rounds) {
    if (!b.active) continue;
    b.age += dt;
    b.prev.copy(b.pos);
    const step = b.speed * dt;
    const got = trace(b.pos, b.dir, Math.min(step, b.left));
    b.pos.addScaledVector(b.dir, got);
    b.left -= got;
    if (got < step - 1e-6) {
      b.active = false;
      if (b.left > 0) {
        hitE.pos.copy(b.pos);
        hitE.dir.copy(b.dir);
        hitE.weapon = b.weapon;
        hitE.heroShot = b.hero;
        bus.emit('bulletWorld', hitE);
      }
    }
  }
}

/* ---- scenes ---- */
const cam = (px: number, py: number, pz: number, tx: number, ty: number, tz: number, fov = 52): void => {
  r.camera.position.set(px, py, pz);
  r.camera.lookAt(tx, ty, tz);
  r.camera.fov = fov;
  r.camera.updateProjectionMatrix();
};
const hit = (surface: Surface, pos: Vec3Tuple, normal: Vec3Tuple, dir: Vec3Tuple, weapon: WeaponId = 'twins'): void =>
  bus.emit('bulletWorld', { pos: v3(pos), normal: v3(normal), dir: v3(dir).normalize(), surface, weapon, heroShot: true });
const shoot = (from: Vec3Tuple, at: Vec3Tuple, weapon: WeaponId | EnemyType = 'twins', hero = true, speed = hero ? 150 : 38, flash = true): void => {
  const b = rounds.find((x) => !x.active);
  if (!b) return;
  b.active = true;
  b.hero = hero;
  b.weapon = weapon;
  b.pos.set(...from);
  b.prev.copy(b.pos);
  b.dir.set(at[0] - from[0], at[1] - from[1], at[2] - from[2]).normalize();
  b.age = 0;
  b.speed = speed;
  b.left = 60;
  if (flash) bus.emit('shot', { owner: hero ? 'hero' : 1, weapon, pos: b.pos, dir: b.dir });
};
const body = (zone: 'head' | 'torso' = 'torso', killed = false, id = 1, weapon: WeaponId = 'twins'): void =>
  bus.emit('bulletActor', { id, bone: 3, zone, pos: new Vector3(0, zone === 'head' ? 1.72 : 1.35, 0), dir: new Vector3(0.15, 0, 1).normalize(), damage: 30, killed, weapon, stack: 1, airborne: false });
const wall = (s: Surface, w: WeaponId = 'twins') => (): void => {
  cam(-1.9, 1.75, -8.0, -0.2, 1.42, -9.9, 46);
  hit(s, [0, 1.4, -10], [0, 0, 1], [0.35, -0.12, -1], w);
};
const side = (): void => cam(1.9, 1.5, -0.6, 0, 1.3, 0.25, 46);
const boom = (kind: GameEvents['explosion']['kind'], radius: number, y = 0.5) => (): void => {
  cam(-4.6, 1.7, -7.6, 0.3, 1.5, -1.2, 54);
  bus.emit('explosion', { pos: new Vector3(0.3, y, -1.2), radius, power: 1, kind });
};
const muzzle = (w: WeaponId | EnemyType, front = false) => (): void => {
  if (front) cam(0.5, 1.5, 2.4, 0, 1.4, 0, 40);
  else cam(1.25, 1.55, 0.2, 0.05, 1.42, 0.35, 48);
  shoot([0, 1.42, 0], [0, 1.42, 9], w, !['gunner', 'heavy', 'sniper', 'shotgunner', 'boss', 'drone'].includes(w));
};
const pane = (id: string, at: Vec3Tuple, dir: Vec3Tuple, force: number) => (): void => bus.emit('glassBreak', { id, pos: v3(at), dir: v3(dir).normalize(), force });

const scenes: Record<string, () => void> = {
  concrete: wall('concrete'), metal: wall('metal'), marble: wall('marble'), wood: wall('wood'), tile: wall('tile'), plastic: wall('plastic'), fabric: wall('fabric'),
  longshotHit: wall('concrete', 'longshot'),
  water: () => {
    cam(-1.3, 0.75, -7.6, 0, 0.32, -5.9, 46);
    hit('water', [0, 0.01, -5.9], [0, 1, 0], [0.3, -1, 0.4]);
  },
  armour: () => { side(); body(); },
  head: () => { side(); body('head'); },
  kill: () => { side(); body('torso', true); bus.emit('enemyDown', { id: 1, type: 'gunner', faction: 'kurogane', pos: new Vector3(0, 0, 0), weapon: 'twins', airborne: false, left: 2 }); },
  choirHit: () => { bus.emit('enemyAlert', { id: 7, pos: new Vector3(), faction: 'choir' }); side(); body('torso', true, 7); },
  scrapHit: () => { bus.emit('enemyAlert', { id: 8, pos: new Vector3(), faction: 'rustmouth' }); side(); body('torso', true, 8, 'loudhailer'); },
  muzzleTwins: muzzle('twins'), muzzleHornet: muzzle('hornet'), muzzleLoud: muzzle('loudhailer'), muzzleRail: muzzle('longshot'), muzzleShunt: muzzle('shunt'), muzzleFoe: muzzle('gunner'),
  muzzleFront: muzzle('twins', true),
  bullets: () => {
    cam(1.7, 1.55, -3.4, -0.2, 1.35, -0.6, 48);
    for (let i = 0; i < 4; i++) shoot([-0.5 + i * 0.22, 1.2 + (i % 2) * 0.28, -6.5 - i * 1.4], [-0.5 + i * 0.22, 1.25 + (i % 2) * 0.25, 9], i === 3 ? 'longshot' : 'twins', true, 150, false);
    for (let i = 0; i < 5; i++) shoot([-1.4 + i * 0.5, 1.0 + (i % 3) * 0.3, 3.0 + i * 0.5], [-1.4 + i * 0.5, 1.0 + (i % 3) * 0.3, -9], i === 4 ? 'heavy' : 'gunner', false, 38, false);
  },
  incoming: () => {
    cam(0, 1.6, -7, 0, 1.4, 0, 52);
    for (let i = 0; i < 6; i++) shoot([-3 + i * 1.2, 1.4 + (i % 2) * 0.2, 5 + (i % 3)], [-0.8 + i * 0.35, 1.3, -7], i === 5 ? 'sniper' : 'gunner', false, 38, false);
  },
  crack: () => { cam(-3.1, 1.7, 0.5, -2, 1.5, 2.4, 50); bus.emit('glassHit', { id: 'g0', pos: new Vector3(-2.3, 1.65, 2.39), dir: new Vector3(0, 0, 1), crack: 0.3 }); },
  crack2: () => bus.emit('glassHit', { id: 'g0', pos: new Vector3(-1.45, 1.25, 2.39), dir: new Vector3(0, 0, 1), crack: 0.7 }),
  glass: () => { cam(-3.7, 1.65, 5.2, -1.95, 1.25, 2.4, 54); pane('g0', [-2, 1.45, 2.4], [0.05, 0.06, 1], 9)(); },
  glassSide: () => { cam(1.0, 1.5, 4.6, -2.0, 1.3, 2.9, 52); pane('g0', [-2, 1.45, 2.4], [0.05, 0.06, 1], 9)(); },
  glassShot: () => { cam(3.7, 1.65, 5.0, 2.2, 1.35, 2.4, 54); pane('g1', [2.9, 1.9, 2.4], [0, 0, 1], 3)(); },
  glassBack: () => { cam(-1.0, 1.6, -1.1, -2, 1.3, 2.4, 52); pane('g0', [-2, 1.45, 2.4], [0.05, 0.06, 1], 9)(); },
  rail: () => { cam(3.2, 2.1, 2.6, 5, 3.0, 6.6, 54); pane('g2', [5.2, 3.7, 6.6], [0, 0.05, -1], 8)(); },
  mirror: () => { cam(-9.6, 1.7, -5.6, -13.9, 1.6, -6.8, 52); pane('m0', [-13.9, 1.6, -6.6], [-1, 0, 0.1], 7)(); },
  tank: () => { cam(8.6, 1.6, -4.4, 12.3, 1.2, -6.5, 52); pane('t0', [12.3, 1.3, -6.5], [-1, 0, 0], 8)(); },
  barrel: boom('barrel', 4.6), shunt: boom('shunt', 4.2, 1.1), drone: boom('drone', 3, 2.6), boss: boom('boss', 5.5, 1.2),
  slam: () => { cam(-2.4, 1.7, -7.0, 0.1, 1.35, -9.9, 50); bus.emit('bodyImpact', { id: 1, pos: new Vector3(0, 1.5, -10), normal: new Vector3(0, 0, 1), speed: 13, surface: 'concrete' }); },
  slamFloor: () => { cam(-2.6, 1.6, -7.6, 0, 0.4, -5.4, 50); bus.emit('bodyImpact', { id: 1, pos: new Vector3(0, 0, -5.4), normal: new Vector3(0, 1, 0), speed: 12, surface: 'concrete' }); },
  knock: () => { cam(-2.4, 1.7, -7.0, 0.1, 1.35, -9.9, 50); bus.emit('bodyImpact', { id: 1, pos: new Vector3(0, 1.3, -10), normal: new Vector3(0, 0, 1), speed: 4.6, surface: 'concrete' }); },
  launch: () => { cam(3.4, 1.5, -1.4, 0.4, 1.2, 0.6, 52); bus.emit('launch', { id: 1, pos: new Vector3(0, 1.3, 0), dir: new Vector3(0.12, 0.2, 1).normalize(), speed: 15, hits: 5 }); },
  neon: () => { cam(-9.4, 1.9, -4.6, -13.8, 2.8, -3, 52); r.setNeon(0, false); bus.emit('neonBreak', { id: 0, pos: new Vector3(-13.85, 3.2, -2.6), color: [1, 0.08, 0.62] }); },
  slowOn: () => { cam(-1.6, 1.7, -6.6, 0, 1.1, -3.4, 54); bus.emit('slowburn', { on: true, dive: true, pos: new Vector3(0, 1.3, -3.4) }); bus.emit('dive', { pos: new Vector3(0, 0, -3.4), dir: new Vector3(1, 0, 0.4).normalize() }); },
  slowOff: () => { cam(-1.6, 1.7, -6.6, 0, 1.1, -3.4, 54); bus.emit('slowburn', { on: false, dive: false, pos: new Vector3(0, 1.3, -3.4) }); },
  land: () => { cam(-1.7, 0.95, -6.0, 0, 0.3, -4.2, 50); bus.emit('land', { pos: new Vector3(0, 0, -4.2), speed: 7, surface: 'concrete', who: 'hero' }); },
  pickup: () => { cam(-4.4, 1.5, -8.6, -6, 0.6, -6, 46); bus.emit('pickup', { kind: 'burn', pos: new Vector3(-6, 0, -6) }); },
  planks: () => { cam(3.5, 1.3, -5.0, 5.2, 0.5, -3, 48); bus.emit('propBreak', { index: 0, type: 'crate', pos: new Vector3(5.2, 0.5, -3), vel: new Vector3(0.5, 0.5, 2) }); },
  sniper: () => { cam(-2.5, 1.7, -8, 0, 1.6, 0, 54); bus.emit('sniperAim', { id: 3, from: new Vector3(5, 4.2, 8.2), to: new Vector3(-0.5, 1.4, -7), charge: 0.8 }); },
};
for (const k of ['card', 'plastic', 'metal', 'stone', 'glass'] as const) scenes[`break_${k}`] = () => {
  cam(3.5, 1.3, -5.0, 5.2, 0.5, -3, 48);
  fx.setPropDefs({ probe: { ...greyProps.crate!, breaks: k } });
  bus.emit('propBreak', { index: 0, type: 'probe', pos: new Vector3(5.2, 0.6, -3), vel: new Vector3(0, 0.5, 1) });
};

const lab = {
  ready: false, r, fx, bus, scenes, cam, shoot, hit, body, Vector3, time,
  /** Real seconds, 60 steps each. */
  step(sec: number): void {
    const n = Math.max(1, Math.round(sec * 60));
    for (let i = 0; i < n; i++) this.tick(sec / n);
  },
  tick(dt: number): void {
    // Same easing as the game: in over 0.12 s, out over 0.25 s.
    time.burn = Math.min(1, Math.max(0, time.burn + (slowWanted ? dt / 0.12 : -dt / 0.25)));
    const e = time.burn * time.burn * (3 - 2 * time.burn);
    time.scale = 1 + (0.16 - 1) * e;
    time.realDt = dt;
    time.real += dt;
    time.worldDt = dt * time.scale;
    time.heroDt = dt * (1 + (0.45 - 1) * e);
    time.world += time.worldDt;
    fly(time.worldDt);
    fx.update(time);
    r.lights.update(time.worldDt);
  },
  /** World seconds, whatever the speed. */
  world(sec: number): void {
    const end = time.world + sec;
    while (time.world < end - 1e-6) this.tick(Math.min(1 / 60, (end - time.world) / time.scale));
  },
  slow(on: boolean, now = true): void {
    slowWanted = on;
    if (now) {
      time.burn = on ? 1 : 0;
      time.scale = on ? 0.16 : 1;
    }
  },
  go(name: string): void {
    scenes[name]!();
    this.tick(1e-4);
  },
  clear(): void {
    this.slow(false);
    for (const b of rounds) b.active = false;
    fx.loadLevel(level.data);
    for (const n of level.data.neon) r.setNeon(n.id, true);
  },
  render(): void {
    const w = time.worldDt;
    time.worldDt = 0;
    r.render();
    time.worldDt = w;
  },
  report: () => ({ ...fx.measure(), render: r.stats, passes: r.passes }),
};
export type FxLab = typeof lab;
(window as unknown as { __lab: FxLab }).__lab = lab;

/** Arms down, weight even: enough to show scale. */
function standing(at: Vector3, yaw: number): WorldPose {
  const p = new Float32Array(66), q = new Float32Array(88);
  const turn = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), yaw);
  const bone = (name: string): number => rig.bones.findIndex((b) => b.name === name);
  const Q: Quaternion[] = [];
  const P: Vector3[] = [];
  rig.bones.forEach((b, i) => {
    const l = new Quaternion();
    if (i === bone('uarm_l')) l.setFromAxisAngle(new Vector3(0, 0, 1), -1.2);
    if (i === bone('uarm_r')) l.setFromAxisAngle(new Vector3(0, 0, 1), 1.2);
    const h = v3(b.head as Vec3Tuple);
    if (b.parent < 0) {
      Q.push(turn.clone());
      P.push(h.applyQuaternion(turn).add(at));
    } else {
      P.push(h.sub(v3(rig.bones[b.parent]!.head as Vec3Tuple)).applyQuaternion(Q[b.parent]!).add(P[b.parent]!));
      Q.push(Q[b.parent]!.clone().multiply(l));
    }
    P[i]!.toArray(p, i * 3);
    Q[i]!.toArray(q, i * 4);
  });
  return { p, q };
}

async function start(): Promise<void> {
  await r.init();
  level = greybox();
  const d = level.data;
  d.weather = { ...d.weather, rain };
  d.exposure = Number(params.get('ev') ?? 1.5);
  // The key light on the wall where the impacts are, instead of on the middle of the hall.
  if (params.has('wall')) d.keyLight = { ...d.keyLight!, pos: [4.6, 5.2, -4.4], target: [-0.6, 0.8, -10], intensity: 55, angle: 0.5 };
  d.glass.push(
    { id: 'm0', pos: [-13.95, 1.6, -6.6], q: [0, Math.SQRT1_2, 0, Math.SQRT1_2], size: [3, 2.6, 0.02], kind: 'mirror', tint: [1, 1, 1] },
    { id: 't0', pos: [12.3, 1.2, -6.5], q: [0, Math.SQRT1_2, 0, Math.SQRT1_2], size: [3.2, 1.8, 0.03], kind: 'tank', tint: [0.1, 0.55, 0.8] },
  );
  await r.loadLevel(level);
  await fx.init();
  fx.setPropDefs(greyProps);
  fx.loadLevel(d);
  if (params.has('body')) {
    const c = await r.createCharacter('guard');
    c.setPose(standing(new Vector3(0, 0, 0.32), Math.PI));
    c.setGlow([1, 0.05, 0.07], 7);
    const h = await r.createCharacter('runner');
    h.setPose(standing(new Vector3(0, 0, -3.4), 0));
  }
  cam(-1.6, 1.7, -7.6, 0, 1.2, 0, 54);
  lab.step(0.2);
  lab.render();
  lab.ready = true;
  if (still) return;

  const pad = document.getElementById('pad')!;
  const button = (t: string, fn: () => void): void => {
    const b = document.createElement('button');
    b.textContent = t;
    b.onclick = fn;
    pad.append(b);
  };
  button('SLOW', () => lab.slow(!slowWanted, false));
  button('reset', () => lab.clear());
  for (const k of Object.keys(scenes)) button(k, () => lab.go(k));
  let yaw = 0;
  let pitch = 0;
  const turned = new Quaternion();
  addEventListener('pointermove', (m) => {
    if (!m.buttons || m.target !== canvas) return;
    yaw -= m.movementX * 0.004;
    pitch -= m.movementY * 0.004;
  });
  let last = performance.now();
  let avg = 16;
  const loop = (now: number): void => {
    requestAnimationFrame(loop);
    const dt = Math.min(0.05, (now - last) / 1000);
    avg += (now - last - avg) * 0.05;
    last = now;
    const keep = r.camera.quaternion.clone();
    r.camera.quaternion.premultiply(turned.setFromAxisAngle(new Vector3(0, 1, 0), yaw)).multiply(new Quaternion().setFromAxisAngle(new Vector3(1, 0, 0), pitch));
    lab.tick(dt);
    lab.render();
    r.camera.quaternion.copy(keep);
    hud.textContent = `${r.quality.tier} ${canvas.width}x${canvas.height} ${avg.toFixed(1)} ms  fx calls ${fx.stats.calls}  all ${r.stats.calls}`;
  };
  requestAnimationFrame(loop);
  void rng;
}
start().catch((err: unknown) => {
  console.error(err);
  hud.textContent = String(err);
});
