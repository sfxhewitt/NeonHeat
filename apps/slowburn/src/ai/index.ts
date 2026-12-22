/**
 * Foes, their squad brain and the encounter director. One factory: createAi(deps) -> AiApi (see core/contracts.ts).
 *
 * Order per frame: physics.step(), then ai.update(time). Load physics before ai.loadLevel(), so cover can be sized up.
 * A foe thinks ten times a second (staggered) and moves every frame, all on world time.
 */
import { Matrix4, Quaternion, Vector3 } from 'three';
import animJson from '../../content/anim.json';
import { Mask, type ActorHit, type AiApi, type AiDeps, type Animator, type BodyRef, type EnemyType, type FactionId, type HitOptions, type LevelData, type ModelId, type PhysicsApi, type Surface, type TimeState, type Vec3Tuple, type WeaponId } from '../core/contracts';
import { clamp, damp, Rng } from '../core/math';
import { Bodies, bowl, releaseBank, stagger, type Cause } from './bodies';
import { actBoss, hurtBoss, thinkBoss } from './boss';
import { atDifficulty, CFG, DIR } from './config';
import { Covers } from './cover';
import { Director } from './director';
import { Doors } from './doors';
import { flyDrone, hurtDrone, thinkDrone } from './drone';
import { act, think } from './fighters';
import { Foe, range, T, UP, type Ctx } from './foe';
import { laser } from './gun';
import { headCentre, hitFoes, onBone } from './hit';
import { initNav, Nav, NavPath } from './nav';
import { Squad } from './squad';
import { steer, walk } from './steer';

export { heatOfWave } from './config';

const SLOTS = DIR.maxAlive + DIR.maxBodies + 6;
/** The physics module calls this when a flying body or prop runs into someone; it is not part of the contract. */
type Striker = PhysicsApi & { onActorStruck?: ((actorId: number, vel: Vector3, by: BodyRef) => void) | null };
/** The right fist: where a weapon's origin sits in the hand's own axes, and which way its barrel and top point. */
const HAND_R = 13;
const GRIP = animJson.grip.r;
const IN_FIST = new Quaternion().setFromRotationMatrix(new Matrix4().makeBasis(
  new Vector3().fromArray(GRIP.up).cross(new Vector3().fromArray(GRIP.barrel)), new Vector3().fromArray(GRIP.up), new Vector3().fromArray(GRIP.barrel)));
type Stepper = Animator & { onStep: Foe['onStep'] };
const NONE: HitOptions = { push: 0, lift: 0, spin: 0, stack: 0 };
/** Which of the Runner's gun poses fits a foe's weapon. The boss carries his on his shoulders: hands free. */
const HOLD: Record<EnemyType, WeaponId | null> = { gunner: 'hornet', rusher: null, shotgunner: 'loudhailer', heavy: 'shunt', sniper: 'longshot', drone: null, boss: null };

class Ai implements AiApi {
  readonly enemies: Foe[] = [];
  private readonly c: Ctx;
  private readonly spare = new Map<ModelId, Animator[]>();
  private ids = 0;
  private lastHero = new Vector3();
  private heroKnown = false;
  private wasDiving = false;
  private readonly result = { killed: false };
  private readonly bossBar = { name: CFG.boss.name, hp: 1 };
  private readonly boomAt = new Vector3(0, -999, 0);
  private boomT = -9;

  constructor(private readonly deps: AiDeps) {
    for (let i = 0; i < SLOTS; i++) this.enemies.push(new Foe(i));
    const director = new Director();
    director.spawn = (type, faction, pos, yaw, idle, fade) => this.spawn(type, faction, pos, yaw, idle, fade);
    this.c = {
      deps, physics: deps.physics, bus: deps.bus, hero: deps.hero, rng: new Rng(deps.seed), nav: new Nav(), level: null, difficulty: 1, foes: this.enemies,
      covers: new Covers(), doors: new Doors(), squad: new Squad(), bodies: new Bodies(), director, now: 0, dt: 0, burn: 0, heroVel: new Vector3(), heroSpeed: 0, heroHurtT: 9, pressure: 0, heroHp: 1, pathBudget: 0,
      boom: (pos, radius, damage, push, lift, not) => { this.boomAt.copy(pos); this.boomT = this.c.now; this.burst(pos, radius, damage, push, lift, 'explosion', not); },
    };
    this.listen();
  }

  async init(): Promise<void> {
    await initNav();
  }

  /** difficulty: 0 easy, 1 normal, 2 hard; anything between blends. */
  loadLevel(level: LevelData, nav: Uint8Array, difficulty: number): void {
    this.clear();
    const { c } = this;
    c.level = level;
    c.difficulty = difficulty;
    c.now = 0;
    c.rng = new Rng(this.deps.seed);
    c.nav.load(level, nav);
    c.covers.load(level);
    c.doors.reset();
    c.bodies.load(c);
    c.squad.reset();
    c.director.load(c);
    this.heroKnown = false;
    (c.physics as Striker).onActorStruck = this.struck;
    // Animators are the expensive part of a foe: have enough standing by before the first fight.
    const need = new Map<ModelId, number>();
    for (const e of level.encounters) {
      const here = new Map<ModelId, number>();
      for (const w of e.waves) for (const x of w.enemies) {
        const m = modelOf(x.type, x.faction);
        if (m !== 'drone') here.set(m, (here.get(m) ?? 0) + 1);
      }
      for (const [m, n] of here) need.set(m, Math.max(need.get(m) ?? 0, Math.min(n, DIR.maxAlive)));
    }
    for (const [m, n] of need) {
      const l = this.pool(m);
      while (l.length < n) l.push(this.deps.createAnimator(m));
    }
  }

  clear(): void {
    this.empty();
    const { c } = this;
    c.level = null;
    c.director.state = null;
    c.director.fighting = false;
    c.nav.dispose();
  }
  private empty(): void {
    for (const f of this.enemies) if (f.present) { if (f.lasing) laser(this.c, f, 0); this.c.bodies.remove(this.c, f); }
  }

  /* ---------------------------------------------------------------- the pool */
  private pool(m: ModelId): Animator[] {
    let l = this.spare.get(m);
    if (!l) this.spare.set(m, (l = []));
    return l;
  }

  private spawn(type: EnemyType, faction: FactionId, pos: Vector3, yaw: number, idle: boolean, fade: boolean): Foe | null {
    const { c } = this;
    const f = this.enemies.find((x) => !x.present);
    if (!f) return null;
    const model = modelOf(type, faction);
    if (f.anim && f.model !== model) { this.pool(f.model as ModelId).push(f.anim); f.anim = null; }
    if (model !== 'drone' && !f.anim) f.anim = this.pool(model).pop() ?? this.deps.createAnimator(model);
    const g = CFG.types[type];
    f.id = ++this.ids;
    f.type = type; f.faction = faction; f.model = model; f.cfg = g; f.fac = CFG.factions[faction];
    f.variant = c.rng.int(4);
    f.present = f.alive = true;
    f.maxHp = g.hp * atDifficulty(CFG.difficulty.hp, c.difficulty);
    f.hp = f.maxHp;
    f.armour = f.maxArmour = g.armour;
    f.weapon = g.weapon;
    f.pos.copy(pos);
    f.yaw = f.faceYaw = f.aimYaw = yaw;
    f.aimPitch = 0;
    f.glow = 0; f.flash = 0; f.threat = 0;
    f.dissolve = fade ? 1 : 0;
    f.aware = false; f.sees = false; f.unseenT = 9; f.inView = false;
    f.ragdoll = null;
    f.v.set(0, 0, 0); f.moved.set(0, 0, 0);
    f.kickX = f.kickZ = f.wantX = f.wantZ = f.avoidX = f.avoidZ = 0;
    f.goal.copy(pos); f.hasGoal = f.arrived = f.blocked = false;
    f.path.n = 0; f.repath = 0; f.noPath = 0; f.speed = 0; f.weave = 0; f.brave = false;
    f.avoidT = c.rng.next() * 0.06; f.wallT = f.sideT = f.holdT = f.roomT = 0; f.pass = f.holdDoor = -1; f.stuckT = 0; f.stuckN = 0; f.stuckAt.copy(pos);
    f.airT = 0; f.stride = 0; f.footUp[0] = f.footUp[1] = false;
    f.face = 'yaw'; f.aim = f.aimW = f.crouch = f.crouchW = 0;
    f.aimAt.set(pos.x + Math.sin(yaw) * 4, pos.y + 1.3, pos.z + Math.cos(yaw) * 4);
    f.set('spawn');
    f.notice = idle ? Infinity : range(c.rng, CFG.senses.noticeLater);
    f.thinkT = (f.slot % 10) / CFG.senses.thinkHz / 10;
    f.role = 'none'; f.cover = f.lastCover = -1; f.spotBursts = 0;
    f.token = 0; f.wants = false; f.wantT = 0; f.cool = c.rng.range(0, 0.5);
    f.warning = false; f.missSide = c.rng.sign(); f.side = c.rng.sign(); f.shotsLeft = 0; f.blind = f.lasing = false;
    f.exposedT = 0; f.pushDelay = -1; f.suppress = f.hurt = f.impact = 0;
    f.banked = f.bankHits = 0; f.bankDir.set(0, 0, 0);
    f.swung = false; f.bowlT = 0; f.downT = f.deadT = 0; f.fades = false;
    f.gunHeld = true; f.gunProp = null; f.gunRest = false;
    f.tilt.setFromAxisAngle(UP, yaw);
    f.phase = 0; f.stagger = 0; f.staggerNeed = g.stagger; f.staggerT = 0; f.exposed = 0; f.ringR = -1; f.callT = 0; f.sweepsLeft = 0; f.lastMove = '';
    f.input.weapon = HOLD[type];
    if (type === 'drone') f.mover = c.physics.createMover(f.id, g.radius, g.height, T.a.set(pos.x, pos.y - g.height / 2, pos.z));
    else f.mover = c.physics.createMover(f.id, g.radius, g.height, pos);
    if (f.anim) {
      f.anim.play('none');
      f.pose = f.anim.pose;
      // The real animator knows when a foot lands; without it steps() works it out from the pose.
      f.stepsKnown = 'onStep' in f.anim;
      if (f.stepsKnown) (f.anim as Stepper).onStep = f.onStep ??= (_side, x, y, z, speed) => this.footfall(f, x, y, z, speed);
    } else f.pose = f.ownPose;
    this.animate(f, 1 / 60);
    return f;
  }
  private byId(id: number): Foe | null {
    for (const f of this.enemies) if (f.present && f.id === id) return f;
    return null;
  }

  /* ---------------------------------------------------------------- every frame */
  update(time: TimeState): void {
    const { c } = this, dt = Math.min(time.worldDt, 0.05);
    if (!c.level || !(dt > 0)) return;
    c.dt = dt;
    c.now += dt;
    c.burn = time.burn;
    if (time.burn < 0.05) this.letGo(); // in case nobody told us
    c.pathBudget = 3;
    this.watchHero(dt);
    this.settle();
    c.director.update(c);
    c.squad.update(c);
    c.doors.update(c);
    c.bodies.enforce(c);
    const step = 1 / CFG.senses.thinkHz;
    for (let i = 0; i < this.enemies.length; i++) {
      const f = this.enemies[i]!;
      if (!f.present) continue;
      if (f.lasing && (f.act !== 'aim' || !f.up)) laser(c, f, 0);
      f.flash = damp(f.flash, 0, 11, time.realDt); // a blink is a blink, however slow the world is
      f.bowlT -= dt;
      if (f.type === 'drone') {
        if (f.alive) { f.dissolve = Math.max(0, f.dissolve - dt / DIR.spawn.fadeIn); if ((f.thinkT -= dt) <= 0) { f.thinkT += step; thinkDrone(c, f, step); } }
        flyDrone(c, f);
        continue;
      }
      if (!f.alive) { c.bodies.updateDead(c, f); continue; }
      f.hurt = damp(f.hurt, 0, 3.2, dt);
      f.impact = damp(f.impact, 0, 6, dt);
      f.suppress = Math.max(0, f.suppress - CFG.react.suppressDecay * dt);
      f.dissolve = Math.max(0, f.dissolve - dt / DIR.spawn.fadeIn);
      if (f.ragdoll) { c.bodies.updateDown(c, f); this.socket(f); continue; }
      if ((f.thinkT -= dt) <= 0) {
        f.thinkT += step;
        if (f.thinkT < 0) f.thinkT = 0;
        if (f.type === 'boss') thinkBoss(c, f, step); else think(c, f, step);
      }
      if (f.act !== 'swing' && f.act !== 'react' && f.act !== 'stagger' && f.act !== 'getup' && f.act !== 'swipe' && f.act !== 'leap') steer(c, f);
      if (f.type === 'boss') actBoss(c, f); else { act(c, f); f.glow = damp(f.glow, (f.aware ? 0.7 : 0.4) + 0.3 * f.threat, 12, dt); }
      if (!f.up) continue;
      if (f.act !== 'leap') walk(c, f);
      if (f.airT > 0.45 && f.v.y < -5) { c.bodies.knock(c, f, UP, 0, 0, 2); continue; }
      this.animate(f, dt);
      this.steps(f);
    }
    this.sweepBodies();
  }

  /** Slowburn is over: everything banked on people still standing goes off at once. */
  private letGo(): void {
    for (const f of this.enemies) if (f.present && f.alive && f.bankHits > 0) releaseBank(this.c, f);
  }

  private watchHero(dt: number): void {
    const { c } = this, h = c.hero;
    if (h.diving && !this.wasDiving) c.squad.heroDives(c);
    this.wasDiving = h.diving;
    if (!this.heroKnown) { this.lastHero.copy(h.pos); this.heroKnown = true; }
    // What counts is how fast they cross the world on the world's clock, which in Slowburn is very fast indeed.
    const k = 1 / dt, x = (h.pos.x - this.lastHero.x) * k, y = (h.pos.y - this.lastHero.y) * k, z = (h.pos.z - this.lastHero.z) * k;
    this.lastHero.copy(h.pos);
    if (x * x + z * z < 900) { c.heroVel.x = damp(c.heroVel.x, x, 12, dt); c.heroVel.y = damp(c.heroVel.y, y, 12, dt); c.heroVel.z = damp(c.heroVel.z, z, 12, dt); }
    c.heroSpeed = Math.hypot(c.heroVel.x, c.heroVel.z);
    c.heroHurtT += dt;
    c.pressure = Math.max(0, c.pressure - CFG.aim.pressure.decay * dt);
  }

  private animate(f: Foe, dt: number): void {
    if (!f.anim) return;
    const i = f.input;
    i.dt = dt; i.yaw = f.yaw; i.grounded = f.act !== 'leap' && (f.mover?.grounded ?? true); i.aiming = f.aim; i.aimYaw = f.aimYaw; i.aimPitch = f.aimPitch; i.crouch = f.crouch;
    i.diveDir.set(f.reactX, 0, f.reactZ);
    if (i.diveDir.lengthSq() < 0.5) i.diveDir.set(Math.sin(f.yaw), 0, Math.cos(f.yaw));
    i.diveT = f.act === 'react' && f.reactKind === 'dive' ? clamp(f.actT / 0.62, 0, 1) : 0;
    f.anim.update(i);
    const { p } = f.pose;
    f.chest.set(p[9]!, p[10]! + 0.04, p[11]!);
    headCentre(f.pose, f.head);
    this.socket(f);
  }
  private socket(f: Foe): void {
    if (!f.weapon || !f.gunHeld) return;
    if (f.anim && !f.ragdoll) { f.anim.weaponSocket('r', f.weaponPos, f.weaponQuat); return; }
    // On the floor with the gun still in hand: it sits in the fist the way content/anim.json says.
    onBone(f.pose, HAND_R, GRIP.pos[0]!, GRIP.pos[1]!, GRIP.pos[2]!, f.weaponPos);
    f.weaponQuat.fromArray(f.pose.q, HAND_R * 4).multiply(IN_FIST);
  }

  /** Footsteps: when a foot that was up comes down. A gliding stand-in animator gets one every stride instead. */
  private footfall(f: Foe, x: number, y: number, z: number, speed: number): void {
    if (!f.up || speed < 0.5 || !f.mover?.grounded) return;
    STEP.pos.set(x, y, z); STEP.surface = f.mover.floor; STEP.speed = speed; STEP.who = f.id;
    this.c.bus.emit('footstep', STEP);
  }
  private steps(f: Foe): void {
    if (f.stepsKnown) return;
    const sp = Math.hypot(f.moved.x, f.moved.z);
    if (sp < 0.6 || !f.mover?.grounded || f.act === 'leap') return;
    f.stride += sp * this.c.dt;
    let down = false;
    for (let k = 0; k < 2; k++) {
      const y = f.pose.p[(k ? 20 : 16) * 3 + 1]! - f.pos.y;
      if (y > 0.19) f.footUp[k] = true;
      else if (y < 0.14 && f.footUp[k]) { f.footUp[k] = false; down = true; }
    }
    if (!down && f.stride < 1.7) return;
    f.stride = 0;
    this.footfall(f, f.pos.x, f.pos.y, f.pos.z, sp);
  }

  /** Bodies in flight against people on their feet, for when the physics has no opinion. */
  private sweepBodies(): void {
    const { c } = this, B = CFG.bowl;
    for (const r of c.physics.ragdolls) {
      const v = r.velocity;
      if (v.x * v.x + v.y * v.y + v.z * v.z < B.minSpeed * B.minSpeed) continue;
      for (const f of this.enemies) {
        if (!f.up || f.bowlT > 0 || f.id === r.id) continue;
        const dx = f.pos.x - r.pelvis.x, dz = f.pos.z - r.pelvis.z;
        if (dx * dx + dz * dz > B.radius * B.radius || r.pelvis.y < f.pos.y - 0.1 || r.pelvis.y > f.pos.y + f.cfg.height || dx * v.x + dz * v.z < 0) continue;
        bowl(c, f, v);
      }
    }
  }
  /** Called between physics sub-steps, which is the moment to swap a standing person for a falling one. */
  private readonly struck = (actorId: number, vel: Vector3): void => {
    const f = this.c.level ? this.byId(actorId) : null;
    if (f?.alive) bowl(this.c, f, vel);
  };
  /** Those whose fall was the end of them: noted while the physics reports, dealt with in update(). */
  private readonly pending: number[] = [];
  private settle(): void {
    for (const id of this.pending) {
      const f = this.byId(id);
      if (f?.alive && f.hp <= 0) this.c.bodies.kill(this.c, f, 0, f.chest, UP, NONE, 'physics');
    }
    this.pending.length = 0;
  }

  /* ---------------------------------------------------------------- being shot */
  hitTest(from: Vector3, to: Vector3, fat: number, out: ActorHit, skip = -1): boolean {
    return hitFoes(this.enemies, from, to, fat, out, skip);
  }

  damage(hit: ActorHit, dir: Vector3, amount: number, push: HitOptions, weapon: WeaponId, burn: number): { killed: boolean } {
    const f = this.byId(hit.id);
    this.result.killed = !!f?.alive && this.hurt(f, hit, dir, amount, push, weapon, burn);
    return this.result;
  }

  private hurt(f: Foe, hit: ActorHit, dir: Vector3, amount: number, o: HitOptions, cause: Cause, burn: number): boolean {
    const { c } = this;
    c.burn = burn;
    if (!f.aware && f.act === 'spawn') { c.director.alarm(c); f.notice = 0; } // that woke them all up, and this one first
    if (f.type === 'drone') return hurtDrone(c, f, dir, amount, o, cause);
    if (f.type === 'boss') return hurtBoss(c, f, hit, dir, amount, o, cause);
    f.flash = 1;
    if (burn > 0.5) { f.banked += o.stack; f.bankHits++; f.bankDir.addScaledVector(dir, o.stack); }
    if (f.armour > 0) { // plates chip off before anything gets through
      const soak = Math.min(f.armour, amount * (hit.zone === 'head' ? 0.55 : 0.88));
      f.armour -= soak;
      amount -= soak;
      if (f.armour <= 0 && f.hp > amount) { f.hp -= amount; f.anim?.flinch(hit.bone, dir, 1.4); if (f.ragdoll) f.ragdoll.hit(hit.bone, hit.point, dir, o); else stagger(c, f, dir, 1.6); return false; }
    }
    f.hp -= amount;
    f.hurt += amount;
    f.impact += o.push;
    if (f.hp <= 0) { c.bodies.kill(c, f, hit.bone, hit.point, dir, o, cause); return true; }
    if (f.ragdoll) { f.ragdoll.hit(hit.bone, hit.point, dir, o); f.downT = Math.min(f.downT, 0.5); return false; }
    // Still standing: the body gives, the aim goes off, and enough of it takes them off their feet.
    const heavy = f.type === 'heavy';
    f.anim?.flinch(hit.bone, dir, clamp(amount / 34, 0.35, 1.5) * (heavy ? 0.6 : 1));
    const k = heavy ? 0.12 : 0.32;
    f.kickX += dir.x * o.push * k; f.kickZ += dir.z * o.push * k;
    if (f.impact >= f.cfg.knock) c.bodies.knock(c, f, dir, f.impact * 0.75, o.lift + 1.4, o.spin, hit.bone, hit.point);
    else if (f.hurt >= f.cfg.stagger && f.act !== 'stagger' && f.act !== 'getup') stagger(c, f, dir);
    else if (f.act === 'aim' && !heavy) f.actT = Math.max(0, f.actT - 0.22);
    return false;
  }

  blast(pos: Vector3, radius: number, damage: number, push: number, lift: number, weapon: WeaponId | 'explosion'): void {
    // Our own explosions (drones, the boss) have already been dealt with; the game may well pass the event back to us.
    if (this.c.now - this.boomT < 0.12 && this.boomAt.distanceToSquared(pos) < 0.05) return;
    this.burst(pos, radius, damage, push, lift, weapon);
  }
  private burst(pos: Vector3, radius: number, damage: number, push: number, lift: number, cause: Cause, not?: Foe): void {
    const { c } = this, d = this.blastDir;
    for (const f of this.enemies) {
      if (!f.present || !f.alive || f === not) continue;
      d.copy(f.chest).sub(pos);
      const l = d.length();
      if (l > radius + 0.3) continue;
      d.multiplyScalar(1 / Math.max(l, 1e-3));
      if (l > 0.8 && c.physics.raycast(pos, d, l - 0.3, Mask.Static, T.hit)) continue;
      const k = 1 - 0.65 * clamp(l / radius, 0, 1), h = this.blastHit;
      if (d.y < 0.1) { d.y = 0.1; d.normalize(); }
      this.blastPush.push = push * k; this.blastPush.lift = lift * k; this.blastPush.spin = 7; this.blastPush.stack = c.burn > 0.5 ? push * 0.5 * k : 0;
      h.id = f.id; h.bone = 2; h.zone = 'torso'; h.dist = l;
      h.point.copy(f.chest);
      const up = f.up;
      if (this.hurt(f, h, d, damage * k, this.blastPush, cause, c.burn)) continue;
      if (up && f.up && f.type !== 'boss' && f.type !== 'drone' && push * k > (f.type === 'heavy' ? 6.5 : 2.5)) c.bodies.knock(c, f, d, push * k, lift * k, 6);
    }
    c.squad.shock(c, pos, 0, 0, 0, -1, 1);
  }
  private readonly blastDir = new Vector3();
  private readonly blastPush: HitOptions = { ...NONE };
  private readonly blastHit: ActorHit = { id: 0, bone: 0, zone: 'torso', point: new Vector3(), dist: 0 };

  /* ---------------------------------------------------------------- the world talks to us */
  private listen(): void {
    const { c } = this, { bus } = c;
    const lit = (): boolean => c.level !== null;
    bus.on('launch', (e) => { if (lit()) c.squad.shock(c, e.pos, e.dir.x, e.dir.z, e.speed, e.id, 1.2); });
    bus.on('glassBreak', (e) => { if (!lit()) return; c.nav.setOpen('glass', e.id, true); c.squad.shock(c, e.pos, 0, 0, 0, -1, 0.35); });
    bus.on('slowburn', (e) => { if (lit() && !e.on) this.letGo(); });
    bus.on('explosion', (e) => { if (lit()) c.squad.shock(c, e.pos, 0, 0, 0, -1, 1); });
    bus.on('heroHurt', (e) => { c.heroHurtT = 0; c.pressure = Math.min(60, c.pressure + e.amount); c.heroHp = e.hp > 1.5 ? e.hp / 100 : e.hp; });
    bus.on('heroHeal', () => { c.heroHp = Math.max(c.heroHp, 0.5); });
    bus.on('levelStart', () => { c.heroHp = 1; c.heroHurtT = 9; c.pressure = 0; });
    bus.on('bulletWorld', (e) => { if (lit() && e.heroShot) this.whizz(e.pos, e.dir); });
    bus.on('bodyImpact', (e) => {
      if (!lit() || e.speed < CFG.down.fallDamageFrom) return;
      const f = this.byId(e.id);
      if (!f?.alive || !f.ragdoll || f.type === 'boss') return;
      // Thrown at something hard while still counting. Arms and heads whip about, so only the worst knock of a fall is charged.
      const hurt = (e.speed - CFG.down.fallDamageFrom) * CFG.down.fallDamagePerSpeed;
      if (hurt <= f.knocked) return;
      f.hp -= hurt - f.knocked;
      f.knocked = hurt;
      if (f.hp <= 0) this.pending.push(f.id);
    });
  }
  /** The Runner's rounds passing close by: heads go down. */
  private whizz(end: Vector3, dir: Vector3): void {
    const R = CFG.react;
    for (const f of this.enemies) {
      if (!f.up || f.type === 'drone' || f.type === 'boss') continue;
      const x = f.head.x - end.x, y = f.head.y - end.y, z = f.head.z - end.z, t = clamp(-(x * dir.x + y * dir.y + z * dir.z), 0, 25);
      const px = x + dir.x * t, py = y + dir.y * t, pz = z + dir.z * t;
      if (px * px + py * py + pz * pz > R.bulletRadius * R.bulletRadius) continue;
      f.suppress = Math.min(2, f.suppress + R.suppressPerBullet * (f.type === 'heavy' ? 0.2 : 1) / f.fac.nerve);
      if (!f.aware) { f.notice = Math.min(f.notice, f.actT + 0.15); this.c.director.alarm(this.c); }
    }
  }

  /* ---------------------------------------------------------------- the director's side */
  get encounter(): Director['state'] {
    return this.c.director.state;
  }
  get wave(): number {
    return this.c.director.wave;
  }
  get bossInfo(): { name: string; hp: number } | null {
    for (const f of this.enemies) if (f.present && f.alive && f.type === 'boss') { this.bossBar.hp = clamp(f.hp / f.maxHp, 0, 1); return this.bossBar; }
    return null;
  }
  retry(): { pos: Vec3Tuple; yaw: number } {
    this.empty();
    this.c.squad.reset();
    this.c.heroHp = 1;
    this.c.heroHurtT = 9;
    this.c.pressure = 0;
    this.heroKnown = false;
    return this.c.director.retry(this.c);
  }
  startHeatwave(): void {
    if (!this.c.level) return;
    this.empty();
    this.c.director.startEndless(this.c);
  }

  /** Next point on the walk from one place to another (for objective arrows and robot players). Drones count as the floor below them. */
  nextStep(from: Vector3, to: Vector3, out: Vector3): boolean {
    const p = this.route, { nav, level } = this.c;
    if (!level) return false;
    if (!nav.nearest(to.x, to.y, to.z, null, 1.2, 1.1) && nav.nearest(to.x, to.y - 3, to.z, this.below, 3, 3.1)) to = this.below;
    if (!nav.path(from, to, p) || p.n < 2) return false;
    let i = 1;
    while (i < p.n - 1 && Math.hypot(p.pts[i * 3]! - from.x, p.pts[i * 3 + 2]! - from.z) < 0.5) i++;
    out.set(p.pts[i * 3]!, p.pts[i * 3 + 1]!, p.pts[i * 3 + 2]!);
    return true;
  }
  private readonly route = new NavPath();
  private readonly below = new Vector3();

  /** For labs and tests only. */
  get debug(): Ctx {
    return this.c;
  }
}
const STEP = { pos: new Vector3(), surface: 'concrete' as Surface, speed: 0, who: 0 as number | 'hero' };

function modelOf(type: EnemyType, faction: FactionId): ModelId | 'drone' {
  return type === 'drone' ? 'drone' : type === 'boss' ? 'boss' : type === 'heavy' ? 'heavy' : CFG.factions[faction].model;
}

export function createAi(deps: AiDeps): AiApi {
  return new Ai(deps);
}
