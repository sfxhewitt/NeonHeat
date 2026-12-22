/**
 * FX scenes for the game lab: sets off any effect in the real test room, with the real renderer, people and camera.
 *   /labs/game.html?still&level=testroom&play&god&tier=high
 *   const fx = (await import('/labs/fx.scenes.ts')).attach(__lab); fx.slow(true); fx.go('glass'); fx.world(0.1);
 */
import { Vector3, type PerspectiveCamera } from 'three';
import type { BulletView, EnemyType, EventBus, GameEvents, LevelData, PropDef, RenderApi, Surface, TimeState, Vec3Tuple, WeaponId } from '../src/core/contracts';

interface Round extends BulletView { owner?: 'hero' | number; damage?: number; pierce?: number; left?: number; passed?: number; whizzed?: boolean }
interface Lab {
  bus: EventBus;
  render3d: RenderApi & { camera: PerspectiveCamera };
  game: {
    frame(dt: number): void;
    placeCamera(dt: number): void;
    slow: { time: TimeState; meter: number; phase: string };
    guns: { bullets: Round[] };
    runner: { pos: Vector3; chest: Vector3; dive(x: number, z: number): void };
    d: { fx: FxLike };
    level: unknown;
  };
}
interface FxLike {
  setPropDefs?(d: Record<string, PropDef>): void;
  measure?(): unknown;
  loadLevel(l: unknown): void;
}
const v = (a: Vec3Tuple): Vector3 => new Vector3(...a);
const unit = (a: Vec3Tuple): Vector3 => new Vector3(...a).normalize();

export function attach(lab: Lab) {
  const { bus, game } = lab;
  const cam3 = lab.render3d.camera;
  const own = game.placeCamera.bind(game);
  let held: (() => void) | null = null;
  game.placeCamera = (dt: number) => (held ? held() : own(dt));

  const cam = (px: number, py: number, pz: number, tx: number, ty: number, tz: number, fov = 52): void => {
    held = () => {
      cam3.position.set(px, py, pz);
      cam3.up.set(0, 1, 0);
      cam3.lookAt(tx, ty, tz);
      if (cam3.fov !== fov) {
        cam3.fov = fov;
        cam3.updateProjectionMatrix();
      }
    };
    held();
  };
  const hit = (surface: Surface, pos: Vec3Tuple, normal: Vec3Tuple, dir: Vec3Tuple, weapon: WeaponId = 'twins'): void => bus.emit('bulletWorld', { pos: v(pos), normal: v(normal), dir: unit(dir), surface, weapon, heroShot: true });
  const shoot = (from: Vec3Tuple, at: Vec3Tuple, weapon: WeaponId | EnemyType = 'twins', hero = true, speed = hero ? 150 : 38, flash = true): void => {
    const b = game.guns.bullets.find((x) => !x.active);
    if (!b) return;
    Object.assign(b, { active: true, hero, owner: hero ? 'hero' : 99, weapon, age: 0, speed, damage: hero ? 34 : 0, pierce: 0, left: 60, passed: -1, whizzed: true });
    b.pos.set(...from);
    b.prev.copy(b.pos);
    b.dir.set(at[0] - from[0], at[1] - from[1], at[2] - from[2]).normalize();
    if (flash) bus.emit('shot', { owner: hero ? 'hero' : 99, weapon, pos: b.pos, dir: b.dir });
  };
  /* the front of the column on the left: normal +z */
  const column = (s: Surface, w: WeaponId = 'twins') => (): void => {
    cam(-4.15, 1.62, 6.0, -5.32, 1.42, 3.8, 44);
    hit(s, [-5.42, 1.45, 3.8], [0, 0, 1], [-0.35, -0.12, -1], w);
  };
  const body = (at: Vec3Tuple, zone: 'head' | 'torso' = 'torso', killed = false, id = 901, weapon: WeaponId = 'twins'): void =>
    bus.emit('bulletActor', { id, bone: 3, zone, pos: v(at), dir: unit([0.15, 0, -1]), damage: 30, killed, weapon, stack: 1, airborne: false });
  const boom = (kind: GameEvents['explosion']['kind'], radius: number, at: Vec3Tuple) => (): void => {
    cam(0.9, 1.75, 5.6, -2.7, 1.35, 0.2, 52);
    bus.emit('explosion', { pos: v(at), radius, power: 1, kind });
  };
  const muzzle = (w: WeaponId | EnemyType, front = false) => (): void => {
    if (front) cam(0.5, 1.5, 0.4, 0, 1.42, 3.0, 40);
    else cam(1.2, 1.56, 3.6, 0.0, 1.42, 2.75, 48);
    shoot([0, 1.42, 3.0], [0, 1.42, -9], w, !['gunner', 'heavy', 'sniper', 'shotgunner', 'boss', 'drone'].includes(w));
  };
  const pane = (id: string, at: Vec3Tuple, dir: Vec3Tuple, force: number): void => bus.emit('glassBreak', { id, pos: v(at), dir: unit(dir), force });
  const broken = (breaks: PropDef['breaks']) => (): void => {
    cam(1.6, 1.35, 3.1, 0.2, 0.5, 1.0, 48);
    game.d.fx.setPropDefs?.({ probe: { mesh: '', shape: 'box', half: [0.35, 0.35, 0.35], mass: 10, surface: 'wood', friction: 1, restitution: 0, hp: 1, breaks } });
    bus.emit('propBreak', { index: 999, type: 'probe', pos: new Vector3(0.2, 0.6, 1.0), vel: new Vector3(0, 0.5, -1.5) });
  };

  const scenes: Record<string, () => void> = {
    concrete: column('concrete'), metal: column('metal'), marble: column('marble'), wood: column('wood'), tile: column('tile'), plastic: column('plastic'), fabric: column('fabric'), longshotHit: column('concrete', 'longshot'),
    water: () => { cam(-1.2, 0.95, 3.4, -0.2, 0.35, 1.4, 46); hit('water', [-0.2, 0.01, 1.4], [0, 1, 0], [0.3, -1, -0.4]); },
    armour: () => { cam(1.5, 1.5, 2.9, 0, 1.3, 1.6, 46); body([0, 1.35, 1.6]); },
    head: () => { cam(1.5, 1.5, 2.9, 0, 1.4, 1.6, 46); body([0, 1.7, 1.6], 'head'); },
    kill: () => { cam(1.5, 1.5, 2.9, 0, 1.3, 1.6, 46); body([0, 1.35, 1.6], 'torso', true); bus.emit('enemyDown', { id: 901, type: 'gunner', faction: 'kurogane', pos: new Vector3(0, 0, 1.6), weapon: 'twins', airborne: false, left: 2 }); },
    muzzleTwins: muzzle('twins'), muzzleHornet: muzzle('hornet'), muzzleLoud: muzzle('loudhailer'), muzzleRail: muzzle('longshot'), muzzleShunt: muzzle('shunt'), muzzleFoe: muzzle('gunner'), muzzleFront: muzzle('twins', true),
    bullets: () => {
      cam(1.9, 1.55, 3.6, -0.3, 1.35, 1.0, 48);
      for (let i = 0; i < 4; i++) shoot([-0.5 + i * 0.22, 1.2 + (i % 2) * 0.28, 7.2 + i * 1.2], [-0.5 + i * 0.22, 1.25 + (i % 2) * 0.25, -9], i === 3 ? 'longshot' : 'twins', true, 150, false);
      for (let i = 0; i < 5; i++) shoot([-1.4 + i * 0.5, 1.0 + (i % 3) * 0.3, -2.0 - i * 0.5], [-1.4 + i * 0.5, 1.0 + (i % 3) * 0.3, 9], i === 4 ? 'heavy' : 'gunner', false, 38, false);
    },
    incoming: () => {
      cam(0.7, 1.7, 8.6, 0, 1.3, 0, 52);
      for (let i = 0; i < 6; i++) shoot([-3 + i * 1.2, 1.4 + (i % 2) * 0.2, -4 - (i % 3)], [-0.8 + i * 0.35, 1.3, 8], i === 5 ? 'sniper' : 'gunner', false, 38, false);
    },
    crack: () => { cam(1.0, 1.65, -3.9, 0.05, 1.7, -6.35, 48); bus.emit('glassHit', { id: 'g4', pos: new Vector3(-0.3, 1.9, -6.34), dir: new Vector3(0, 0, -1), crack: 0.3 }); },
    crack2: () => bus.emit('glassHit', { id: 'g4', pos: new Vector3(0.5, 1.55, -6.34), dir: new Vector3(0, 0, -1), crack: 0.7 }),
    /* from inside the office: they come through towards us */
    glass: () => { cam(1.55, 1.55, -8.55, 0, 1.45, -6.5, 56); pane('g4', [0.05, 1.7, -6.35], [0.03, 0.05, -1], 9); },
    glassOut: () => { cam(1.9, 1.6, -3.2, 0, 1.5, -6.5, 50); pane('g4', [0.05, 1.7, -6.35], [0.03, 0.05, -1], 9); },
    glassShot: () => { cam(1.9, 1.6, -3.4, 0, 1.6, -6.4, 48); pane('g4', [0.45, 2.0, -6.35], [0, 0, -1], 3); },
    rail: () => { cam(1.4, 1.9, -1.6, 0, 3.1, -5.4, 54); pane('g1', [0.1, 3.75, -5.4], [0, 0.05, 1], 8); },
    barrel: boom('barrel', 4.6, [-3.9, 0.5, -0.4]), shunt: boom('shunt', 4.2, [-2.9, 1.0, 0.3]), drone: boom('drone', 3, [-2.6, 2.4, 0.6]), boss: boom('boss', 5.5, [-3.2, 1.2, -0.4]),
    slam: () => { cam(-2.7, 1.65, 5.0, -4.9, 1.45, 3.4, 50); bus.emit('bodyImpact', { id: 901, pos: new Vector3(-5.0, 1.55, 3.4), normal: new Vector3(1, 0, 0), speed: 13, surface: 'concrete' }); },
    slamFloor: () => { cam(1.9, 1.55, 3.7, -0.2, 0.35, 1.2, 50); bus.emit('bodyImpact', { id: 901, pos: new Vector3(-0.2, 0, 1.2), normal: new Vector3(0, 1, 0), speed: 12, surface: 'concrete' }); },
    knock: () => { cam(-2.7, 1.65, 5.0, -4.9, 1.45, 3.4, 50); bus.emit('bodyImpact', { id: 901, pos: new Vector3(-5.0, 1.4, 3.4), normal: new Vector3(1, 0, 0), speed: 4.6, surface: 'concrete' }); },
    launch: () => { cam(2.9, 1.5, 3.2, 0.2, 1.25, 0.9, 52); bus.emit('launch', { id: 901, pos: new Vector3(0, 1.3, 1.6), dir: unit([-0.1, 0.2, -1]), speed: 15, hits: 5 }); },
    /** The nearest sign to (-11.9, 3.2, 3.4), or to any point passed in window.near. */
    neon: () => {
      const near = (globalThis as { near?: Vec3Tuple }).near ?? [-11.9, 3.2, 3.4];
      const n = [...(game.level as LevelData).neon].sort((p, q) => v(p.pos).distanceTo(v(near)) - v(q.pos).distanceTo(v(near)))[0]!;
      bus.emit('neonBreak', { id: n.id, pos: v(n.pos), color: n.color });
    },
    land: () => { cam(1.6, 0.95, 3.2, 0, 0.3, 1.5, 50); bus.emit('land', { pos: new Vector3(0, 0, 1.5), speed: 7, surface: 'concrete', who: 99 }); },
    planks: broken('planks'), card: broken('card'), plasticBreak: broken('plastic'), metalBreak: broken('metal'), stone: broken('stone'), glassBreak: broken('glass'),
    pickup: () => { cam(-4.6, 1.5, 5.4, -6.0, 0.7, 7.4, 46); bus.emit('pickup', { kind: 'hornet', pos: new Vector3(-6, 0, 7.4) }); },
  };

  const api = {
    scenes, cam, shoot, hit, body,
    /** Give the camera back to the game. */
    free(): void {
      held = null;
    },
    slow(on: boolean): void {
      const s = game.slow;
      s.phase = on ? 'on' : 'off';
      s.meter = 1;
      s.time.scale = on ? 0.16 : 1;
      s.time.burn = on ? 1 : 0;
    },
    tick(dt: number): void {
      if (game.slow.phase === 'on') game.slow.meter = 1;
      game.frame(dt);
    },
    /** World seconds. */
    world(sec: number): void {
      const t = game.slow.time;
      const end = t.world + sec;
      for (let i = 0; i < 4000 && t.world < end - 1e-6; i++) api.tick(Math.min(1 / 60, (end - t.world) / Math.max(t.scale, 0.02)));
    },
    /** Real seconds. */
    real(sec: number): void {
      for (let i = Math.max(1, Math.round(sec * 60)); i > 0; i--) api.tick(1 / 60);
    },
    go(name: string): void {
      scenes[name]!();
      api.tick(1e-4);
    },
    /** The same room with its roof off and rain coming in: what an outdoor level gets. The balcony still keeps you dry. */
    rain(amount: number, wind: [number, number] = [0.5, 0.2]): void {
      const l = game.level as { weather: unknown; colliders: { c: number[] }[] };
      game.d.fx.loadLevel({ ...l, weather: { rain: amount, wind }, colliders: l.colliders.filter((c) => c.c[1]! < 6.5) });
    },
    /** Everything whole again. */
    clear(): void {
      for (const b of game.guns.bullets) b.active = false;
      game.d.fx.loadLevel(game.level);
    },
    report: () => ({ fx: game.d.fx.measure?.(), render: (lab.render3d as RenderApi).stats }),
  };
  return api;
}
