/**
 * RENDER lab. ?level=room|greybox|testroom|lantern|...  &rain=0..1  &tier=max|high|mid|low  &still  &plain (skip POST)  &debug (then lab.debug(1..8))  &bc (squeeze textures the desktop way)  &foes=5  &view=hall
 * Drag to look, WASD to move, F flashes a gun, N shoots out sign 0.
 * window.__lab: ready, step(sec), render(), cam(px,py,pz, tx,ty,tz, fov?), view(name), flash(x,y,z,...), r (the renderer), poses.
 */
import { Quaternion, Vector3 } from 'three';
import rig from '../content/rig.json';
import { assetBase, loadBytes, loadJson, loadLevel, loadProps } from '../src/assets/load';
import { greybox, greyProps } from '../src/assets/greybox';
import type { CharacterView, LoadedLevel, ModelId, PropBody, PropDef, Tier, Vec3Tuple, WeaponView, WorldPose } from '../src/core/contracts';
import { createRenderer, qualityFor } from '../src/render';
import { room } from './render.room';

const params = new URLSearchParams(location.search);
const still = params.has('still');
if (params.has('debug')) (globalThis as { __renderDebug?: boolean }).__renderDebug = true;
if (params.has('bc')) (globalThis as { __squeeze?: string }).__squeeze = 'bc';
if (params.has('plain')) (globalThis as { __plainPost?: boolean }).__plainPost = true;
const levelId = params.get('level') ?? 'room';
const tier = (params.get('tier') ?? 'max') as Tier;

/* ---- the smallest clip player that can pose a mannequin ---- */
interface Clip { name: string; frames: number; fps: number; dur: number; off: number }
class Clips {
  private readonly map = new Map<string, Clip>();
  constructor(list: Clip[], private readonly bin: ArrayBuffer) {
    for (const c of list) this.map.set(c.name, c);
  }
  static async load(): Promise<Clips> {
    const [j, b] = await Promise.all([loadJson<{ clips: Clip[] }>(`${assetBase()}anim/clips.json`), loadBytes(`${assetBase()}anim/clips.bin`)]);
    return new Clips(j.clips, b);
  }
  get names(): string[] {
    return [...this.map.keys()];
  }
  pose(name: string, t: number, at: Vector3, yaw: number, out: WorldPose): void {
    const c = this.map.get(name) ?? [...this.map.values()][0]!;
    const f = Math.floor((((t % c.dur) + c.dur) % c.dur) * c.fps) % c.frames;
    const hip = new Float32Array(this.bin.slice(c.off + f * 12, c.off + f * 12 + 12));
    const q = new Int16Array(this.bin.slice(c.off + c.frames * 12 + f * 176, c.off + c.frames * 12 + f * 176 + 176));
    const Q: Quaternion[] = [];
    const P: Vector3[] = [];
    const turn = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), yaw);
    rig.bones.forEach((b, i) => {
      const l = new Quaternion(q[i * 4]! / 32767, q[i * 4 + 1]! / 32767, q[i * 4 + 2]! / 32767, q[i * 4 + 3]! / 32767).normalize();
      if (b.parent < 0) {
        Q.push(turn.clone().multiply(l));
        P.push(new Vector3(hip[0]!, hip[1]!, hip[2]!).applyQuaternion(turn).add(at));
      } else {
        const h = rig.bones[b.parent]!.head;
        const o = new Vector3(b.head[0]! - h[0]!, b.head[1]! - h[1]!, b.head[2]! - h[2]!);
        P.push(o.applyQuaternion(Q[b.parent]!).add(P[b.parent]!));
        Q.push(Q[b.parent]!.clone().multiply(l));
      }
    });
    P.forEach((v, i) => v.toArray(out.p, i * 3));
    Q.forEach((v, i) => v.toArray(out.q, i * 4));
  }
}

interface Actor { view: CharacterView; pose: WorldPose; clip: string; at: Vector3; yaw: number; t: number; gun: WeaponView | null; spin: number }
const newPose = (): WorldPose => ({ p: new Float32Array(66), q: new Float32Array(88) });

const canvas = document.getElementById('c') as HTMLCanvasElement;
const hud = document.getElementById('hud')!;
const r = createRenderer(canvas, qualityFor(tier));
const dpr = Math.min(Number(params.get('dpr') ?? devicePixelRatio), r.quality.pixelRatio);
const size = (): void => r.resize(innerWidth, innerHeight, dpr);
size();
addEventListener('resize', size);

const VIEWS: Record<string, [Vec3Tuple, Vec3Tuple, number?]> = {
  hall: [[0.6, 1.6, -10.4 + 1.2], [0, 1.25, 2]],
  low: [[-2.4, 0.5, -5.2], [1, 0.9, 4]],
  side: [[-11.5, 1.7, -7], [4, 1.0, 3]],
  close: [[0.7, 1.55, -5.9], [0.05, 1.3, -3.3], 40],
  up: [[0, 5.0, 8.2], [0, 0, -4]],
};

const actors: Actor[] = [];
const lab = {
  ready: false,
  r,
  actors,
  clips: null as Clips | null,
  level: null as LoadedLevel | null,
  step(sec: number): void {
    const n = Math.max(1, Math.round(sec * 60));
    const t = r.look.time;
    for (let i = 0; i < n; i++) {
      const dt = 1 / 60;
      t.realDt = dt;
      t.real += dt;
      t.worldDt = dt * t.scale;
      t.world += t.worldDt;
      r.look.beat = Math.max(0, 1 - ((t.world * 2) % 1) * 1.6);
      for (const a of actors) a.t += t.worldDt;
      if (i < n - 1) r.lights.update(t.worldDt);
    }
    this.pose();
  },
  pose(): void {
    for (const a of actors) {
      this.clips!.pose(a.clip, a.t, a.at, a.yaw, a.pose);
      if (a.spin) tumble(a.pose, a.at, a.spin);
      a.view.setPose(a.pose);
      if (a.gun) {
        // hand_r: palm forward along the forearm; good enough to judge the light on steel
        const q = new Quaternion().fromArray(a.pose.q, 13 * 4);
        const fix = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), -Math.PI / 2);
        a.gun.object.quaternion.copy(q).multiply(fix);
        a.gun.object.position.fromArray(a.pose.p, 13 * 3).add(new Vector3(-0.09, -0.02, 0).applyQuaternion(q));
      }
    }
  },
  render(): void {
    r.render();
    r.look.time.realDt = 0;
    r.look.time.worldDt = 0;
  },
  cam(px: number, py: number, pz: number, tx: number, ty: number, tz: number, fov = 52): void {
    r.camera.position.set(px, py, pz);
    r.camera.lookAt(tx, ty, tz);
    r.camera.fov = fov;
    r.camera.updateProjectionMatrix();
  },
  view(name: string): void {
    const v = VIEWS[name] ?? VIEWS.hall!;
    this.cam(...v[0], ...v[1], v[2]);
  },
  flash(x: number, y: number, z: number, rgb: Vec3Tuple = [1, 0.62, 0.25], intensity = 9, range = 7, life = 0.09): void {
    r.lights.flash(new Vector3(x, y, z), rgb, intensity, range, life);
  },
  async add(model: ModelId, clip: string, at: Vec3Tuple, yaw: number, t = 0, gun: Parameters<typeof r.createWeapon>[0] | null = null, glow: Vec3Tuple = [1, 0.05, 0.07]): Promise<Actor> {
    const a: Actor = { view: await r.createCharacter(model), pose: newPose(), clip, at: new Vector3(...at), yaw, t, gun: gun ? r.createWeapon(gun) : null, spin: 0 };
    a.view.setGlow(glow, 7);
    actors.push(a);
    return a;
  },
  /** With &debug: 1 contact shadow, 2 baked light, 3 mirror, 4 reflection maps, 5 normals, 6 roughness, 7 albedo, 8 direct light, 0 off. */
  debug(k: number): void {
    r.tune.uDebug!.value = k;
  },
  report: () => ({ codec: r.squeeze.codec, squeezeError: r.squeeze.error, ...r.report(), passes: r.passes, stats: r.stats, size: [r.gl.domElement.width, r.gl.domElement.height] }),
  Vector3,
};
export type RenderLab = typeof lab;
(window as unknown as { __lab: RenderLab }).__lab = lab;

/** Throw a pose into the air: turn it about its hips. */
function tumble(p: WorldPose, at: Vector3, spin: number): void {
  const q = new Quaternion().setFromAxisAngle(new Vector3(0.8, 0.2, 0.55).normalize(), spin);
  const c = new Vector3().fromArray(p.p, 0);
  const v = new Vector3();
  const w = new Quaternion();
  for (let i = 0; i < 22; i++) {
    v.fromArray(p.p, i * 3).sub(c).applyQuaternion(q).add(c).toArray(p.p, i * 3);
    w.fromArray(p.q, i * 4).premultiply(q).toArray(p.q, i * 4);
  }
  void at;
}

/** Prop bodies without physics: exactly where the level put them. */
function placed(l: LoadedLevel): PropBody[] {
  return l.data.props.map((p, index) => ({ index, type: p.type, pos: new Vector3(...p.pos), quat: new Quaternion(...p.q), vel: new Vector3(), alive: true, asleep: true }));
}

async function start(): Promise<void> {
  await r.init();
  const l = levelId === 'greybox' ? greybox() : levelId === 'room' ? room(Number(params.get('rain') ?? 0)) : await loadLevel(`${assetBase()}levels/${levelId}/`);
  lab.level = l;
  lab.clips = await Clips.load();
  await r.loadLevel(l);
  const defs: Record<string, PropDef> = { ...greyProps, ...((await loadProps())?.defs ?? {}) };
  r.setProps(placed(l), defs);
  const s = l.data.playerStart;
  const fwd: Vec3Tuple = [Math.sin(s.yaw), 0, Math.cos(s.yaw)];
  const at = (ahead: number, side: number): Vec3Tuple => [s.pos[0] + fwd[0] * ahead - fwd[2] * side, s.pos[1], s.pos[2] + fwd[2] * ahead + fwd[0] * side];
  if (levelId === 'greybox' || levelId === 'room') {
    await lab.add('runner', 'Pistol_Idle_Loop', [0, 0, -4.4], 0, 0.3, 'twins', [0.03, 0.86, 1]);
    const n = Number(params.get('foes') ?? 5);
    const foes: [string, Vec3Tuple, number][] = [['Pistol_Aim_Neutral', [-2.4, 0, -0.6], Math.PI * 0.95], ['Jog_Fwd_Loop', [2.6, 0, 1.4], Math.PI * 0.8], ['Idle_Loop', [5.6, 0, 3.6], Math.PI * 1.1], ['Hit_Chest', [-5.2, 0, 3.4], Math.PI * 0.8], ['Jump_Loop', [0.8, 1.5, 0.2], 2.4]];
    for (const [i, f] of foes.slice(0, n).entries()) {
      const a = await lab.add('guard', f[0], f[1], f[2], i * 0.31, i < 3 ? 'enemy_smg' : null);
      if (i === 4) a.spin = 1.9;
    }
    lab.view(params.get('view') ?? 'hall');
  } else {
    // The camera stands on the spawn point, the Runner a little ahead: start points often have a wall right behind them.
    await lab.add('runner', 'Pistol_Idle_Loop', at(2.8, 0), s.yaw, 0.3, 'twins', [0.03, 0.86, 1]);
    const side = l.data.encounters[0]?.waves[0]?.enemies[0]?.faction ?? 'kurogane';
    const [model, glow] = side === 'rustmouth' ? (['scrapper', [0.78, 1, 0.03]] as const) : side === 'choir' ? (['chorister', [1, 0.03, 0.66]] as const) : (['guard', [1, 0.05, 0.07]] as const);
    for (let i = 0; i < Number(params.get('foes') ?? 3); i++) await lab.add(model, i % 2 ? 'Jog_Fwd_Loop' : 'Pistol_Aim_Neutral', at(7 + i * 2.2, (i % 3) * 1.6 - 1.4), s.yaw + Math.PI, i * 0.3, 'enemy_smg', [...glow]);
    const p = at(0, 0.6);
    const q = at(9, 0);
    lab.cam(p[0], s.pos[1] + 1.75, p[2], q[0], s.pos[1] + 1.2, q[2]);
  }
  lab.step(0.5);
  lab.ready = true;
  if (still) return;

  const keys = new Set<string>();
  addEventListener('keydown', (e) => {
    keys.add(e.code);
    if (e.code === 'KeyF') lab.flash(r.camera.position.x, 1.4, r.camera.position.z + 3);
    if (e.code === 'KeyN') r.setNeon(0, false);
    if (e.code === 'KeyT') r.look.time.scale = r.look.time.scale < 1 ? 1 : 0.16;
  });
  addEventListener('keyup', (e) => keys.delete(e.code));
  const e = r.camera.rotation;
  e.order = 'YXZ';
  addEventListener('pointermove', (m) => {
    if (!m.buttons) return;
    e.y -= m.movementX * 0.004;
    e.x -= m.movementY * 0.004;
  });
  let last = performance.now();
  let avg = 16;
  const loop = (now: number): void => {
    requestAnimationFrame(loop);
    const dt = Math.min(0.05, (now - last) / 1000);
    avg += (now - last - avg) * 0.05;
    last = now;
    const v = new Vector3((keys.has('KeyD') ? 1 : 0) - (keys.has('KeyA') ? 1 : 0), 0, (keys.has('KeyS') ? 1 : 0) - (keys.has('KeyW') ? 1 : 0)).multiplyScalar(dt * 5).applyQuaternion(r.camera.quaternion);
    r.camera.position.add(v);
    lab.step(dt);
    r.render();
    hud.textContent = `${levelId} ${tier} ${r.gl.domElement.width}x${r.gl.domElement.height}  ${avg.toFixed(1)} ms  cpu ${r.stats.ms.toFixed(1)}  calls ${r.stats.calls}  tris ${(r.stats.triangles / 1000).toFixed(0)}k`;
  };
  requestAnimationFrame(loop);
}
start().catch((err: unknown) => {
  console.error(err);
  hud.textContent = String(err);
});
