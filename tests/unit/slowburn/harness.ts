/** Runs the real game (rules, physics, animation, AI) in Node with silent, invisible stand-ins for the rest. */
import { readFileSync } from 'node:fs';
import { Group, PerspectiveCamera, Scene, Vector3 } from 'three';
import type { AudioApi, CharacterView, FrameLook, FxApi, InputApi, InputFrame, LevelId, LoadedLevel, PropDef, RenderApi, ScreenId, Settings, UiAction, UiApi, WeaponView } from '../../../apps/slowburn/src/core/contracts';
import { createBus } from '../../../apps/slowburn/src/core/events';
import { createAi } from '../../../apps/slowburn/src/ai';
import { createAnimator, parseClips, type ExtraBones } from '../../../apps/slowburn/src/anim';
import { greybox, greyProps } from '../../../apps/slowburn/src/assets/greybox';
import { Game } from '../../../apps/slowburn/src/game/game';
import { createPhysics } from '../../../apps/slowburn/src/physics';

export const root = new URL('../../../apps/slowburn/', import.meta.url).pathname;

const weapon = (): WeaponView => ({ object: new Group(), muzzle: new Vector3(0, 0.05, 0.22), eject: new Vector3(), support: new Vector3(0, 0, 0.2) });
const character = (): CharacterView => ({ object: new Group(), setPose() {}, setGlow() {}, setFlash() {}, setDissolve() {}, setVisible() {}, dispose() {} });

export function fakeRender(): RenderApi {
  const time = { real: 0, realDt: 0, world: 0, worldDt: 0, heroDt: 0, scale: 1, burn: 0 };
  const look: FrameLook = { time, exposure: 1, damage: 0, lowHealth: 0, flash: 0, dead: 0, dof: 0, focus: 3, beat: 0, shocks: [], letterbox: 0, fade: 0 };
  const camera = new PerspectiveCamera(52, 956 / 440, 0.05, 200);
  camera.updateProjectionMatrix();
  return {
    gl: null as never, scene: new Scene(), fxScene: new Scene(), camera, quality: { tier: 'low' } as never, look,
    lights: { flash() {}, acquire: () => ({ pos: new Vector3(), color: [1, 1, 1], intensity: 0, range: 1, on: false }), release() {} },
    shared: {} as never, async init() {}, async loadLevel() {}, unloadLevel() {}, createCharacter: async () => character(), createWeapon: weapon,
    setProps() {}, setNeon() {}, setGateOpen() {}, resize() {}, render() {}, stats: { calls: 0, triangles: 0, ms: 0 },
  };
}

export interface Harness {
  game: Game;
  physics: ReturnType<typeof createPhysics>;
  log: string[];
  screens: ScreenId[];
  act(a: UiAction): void;
  run(seconds: number, until?: () => boolean): number;
  counts: Record<string, number>;
}

export async function harness(level: LoadedLevel | null = null, seed = 1): Promise<Harness> {
  const bus = createBus();
  const counts: Record<string, number> = {};
  for (const n of ['shot', 'bulletActor', 'enemyDown', 'launch', 'glassBreak', 'bodyImpact', 'style', 'encounterStart', 'encounterClear', 'heroHurt', 'heroDown', 'slowburn', 'dive', 'nearMiss', 'levelComplete'] as const) bus.on(n, () => void (counts[n] = (counts[n] ?? 0) + 1));
  const frame: InputFrame = { device: 'touch', moveX: 0, moveY: 0, lookYaw: 0, lookPitch: 0, fire: false, taps: [], paint: null, slowburn: false, jump: false, reload: false, nextWeapon: false, slot: 0, pause: false, skip: false };
  const input: InputApi = {
    attach() {}, pick: () => false, setEnabled() {}, touch: { stick: { active: false, x: 0, y: 0, dx: 0, dy: 0 }, lastDevice: 'touch' },
    sample() {
      Object.assign(frame, { moveX: 0, moveY: 0, lookYaw: 0, lookPitch: 0, fire: false, paint: null, slowburn: false, jump: false, reload: false, nextWeapon: false, slot: 0, pause: false, skip: false });
      frame.taps.length = 0;
      return frame;
    },
  };
  const settings: Settings = { sensitivity: 1, invertY: false, autoFire: true, aimAssist: 1, leftHanded: false, shake: 1, haptics: false, quality: 'auto', showFps: false, volumes: { master: 1, music: 1, sfx: 1 } };
  const screens: ScreenId[] = [];
  let act: (a: UiAction) => void = () => undefined;
  const ui: UiApi = { async init() {}, screen: 'hud', settings, show: (s) => void screens.push(s), setLoading() {}, hud() {}, onAction: (f) => void (act = f) };
  const fx: FxApi = { async init() {}, loadLevel() {}, clear() {}, update() {}, bullets: [] };
  const audio: AudioApi = { unlock() {}, async load() {}, music() {}, update() {}, attach() {}, ui() {}, setPaused() {}, setVolumes() {}, beat: 0 };
  const buf = readFileSync(`${root}public/assets/anim/clips.bin`);
  const bank = parseClips(JSON.parse(readFileSync(`${root}public/assets/anim/clips.json`, 'utf8')), buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) as ArrayBuffer);
  const physics = createPhysics(bus, { node: true });
  await physics.init();
  let props: Record<string, PropDef> = greyProps;
  try {
    props = { ...greyProps, ...(JSON.parse(readFileSync(`${root}public/assets/props/props.json`, 'utf8')) as Record<string, PropDef>) };
  } catch {
    /* no art yet */
  }
  // Coat tails and hoods: the same loose bones the real models carry.
  const loose = new Map<string, ExtraBones | undefined>();
  const extra = (m: string): ExtraBones | undefined => {
    if (!loose.has(m)) {
      try {
        loose.set(m, JSON.parse(readFileSync(`${root}public/assets/characters/${m}.json`, 'utf8')) as ExtraBones);
      } catch {
        loose.set(m, undefined);
      }
    }
    return loose.get(m);
  };
  const render = fakeRender();
  const game = new Game({
    render, physics, bus, fx, audio, ui, input, props, seed, createAi,
    createAnimator: (m) => createAnimator(bank, { style: m, extra: extra(m) }),
    loadLevel: async (_id: LevelId) => level ?? greybox(),
  });
  await game.start();
  await game.load((level?.data.id ?? 'testroom') as LevelId, '');
  const log: string[] = [];
  return {
    game, physics, log, screens, counts, act: (a) => act(a),
    run(seconds, until) {
      const n = Math.round(seconds * 60);
      for (let i = 0; i < n; i++) {
        game.frame(1 / 60);
        const p = game.runner.pos;
        if (!Number.isFinite(p.x + p.y + p.z)) throw new Error(`Runner position is not a number at ${(i / 60).toFixed(2)} s`);
        if (until?.()) return i / 60;
      }
      return seconds;
    },
  };
}
