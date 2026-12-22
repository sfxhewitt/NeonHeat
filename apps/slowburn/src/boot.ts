/** Wires every module together and runs the loop. */
import { Quaternion, Vector3 } from 'three';
import type { AudioApi, InputFrame, LevelId, ModelId, PropDef, Quality, RenderApi, Tier } from './core/contracts';
import { createBus } from './core/events';
import { createAnimator, loadClips, type ExtraBones } from './anim';
import { createAi } from './ai';
import { loadJson, loadLevel } from './assets/load';
import { greybox, greyProps } from './assets/greybox';
import { createFx } from './fx';
import { createInput } from './input';
import { createPhysics } from './physics';
import { createRenderer, pickTier, qualityFor } from './render';
import { createUi } from './ui';
import { createBot } from './game/bot';
import { Game } from './game/game';
import { setStory } from './game/progress';
import { appSize } from './ui/screen';
import story from '../content/story.json';

type Scalable = RenderApi & { setScale?(s: number): void };

/** Keeps the frame rate by trading resolution, slowly enough that nobody sees it. */
class Governor {
  private avg = 16;
  private hold = 2;
  scale = 1;
  constructor(private readonly render: Scalable) {}
  tick(ms: number, dt: number): void {
    if (!this.render.setScale) return;
    this.avg += (Math.min(ms, 60) - this.avg) * 0.05;
    this.hold -= dt;
    if (this.hold > 0) return;
    if (this.avg > 18.6 && this.scale > 0.55) {
      this.scale = Math.max(0.55, this.scale - (this.avg > 24 ? 0.12 : 0.06));
      this.render.setScale(this.scale);
      this.hold = 1.2;
    } else if (this.avg < 17.1 && this.scale < 1) {
      this.scale = Math.min(1, this.scale + 0.04);
      this.render.setScale(this.scale);
      this.hold = 2.5;
    }
  }
}

/** Where start-up has got to, for tests and for bug reports from real phones. */
const mark = (step: string): void => {
  (window as unknown as { __boot: string }).__boot = step;
};

export async function boot(createAudio: (baseUrl: string) => AudioApi): Promise<void> {
  const params = new URLSearchParams(location.search);
  const base = `${import.meta.env.BASE_URL}assets/`;
  const canvas = document.getElementById('game') as HTMLCanvasElement;
  const overlay = document.getElementById('overlay') as HTMLElement;
  const still = params.has('still');
  const bus = createBus();
  const input = createInput();
  const ui = createUi();
  mark('ui');
  await ui.init(overlay, input, bus);
  ui.show('loading');
  ui.setLoading(0.02, '');
  input.attach(document.getElementById('app') as HTMLElement);

  const forced = (params.get('tier') ?? (ui.settings.quality === 'auto' ? null : ui.settings.quality)) as Tier | null;
  mark('tier');
  const tier: Tier = forced ?? (await pickTier());
  const quality: Quality = qualityFor(tier);
  const render = createRenderer(canvas, quality) as Scalable;
  const physics = createPhysics(bus);
  const audio = createAudio(`${base}audio/`);
  mark('assets');
  const [bank, propFile, runnerExtra, index] = await Promise.all([
    loadClips(`${base}anim/`),
    loadJson<Record<string, PropDef>>(`${base}props/props.json`).catch(() => greyProps),
    loadJson<ExtraBones>(`${base}characters/runner.json`).catch(() => undefined),
    loadJson<{ levels: LevelId[] }>(`${base}levels/index.json`).catch(() => ({ levels: [] as LevelId[] })),
    render.init(),
    physics.init(),
  ]);
  // Sound can only decode after the first tap on a phone, so nothing ever waits for it.
  void audio.load('title').catch(() => undefined);
  const fx = createFx(render, bus);
  setStory(index.levels);
  mark('fx');
  await fx.init();
  ui.setLoading(0.1, '');

  const extras = new Map<ModelId, ExtraBones | undefined>([['runner', runnerExtra]]);
  for (const m of ['scrapper', 'chorister', 'guard', 'heavy', 'boss'] as ModelId[]) {
    void loadJson<ExtraBones>(`${base}characters/${m}.json`).then((x) => extras.set(m, x)).catch(() => undefined);
  }
  const lines = story as unknown as Record<string, { at: string; speaker: string; text: string }[]>;
  const game = new Game({
    render, physics, bus, fx, audio, ui, input, props: { ...greyProps, ...propFile }, seed: Number(params.get('seed') ?? 20261222),
    createAnimator: (m) => createAnimator(bank, { style: m, extra: extras.get(m) }),
    createAi,
    loadLevel: async (id: LevelId, onProgress) => {
      const l = id === 'testroom' && params.get('level') === 'greybox' ? greybox() : await loadLevel(`${base}levels/${id}/`, onProgress);
      if (lines[id]) l.data.story = lines[id]!;
      return l;
    },
  });
  mark('game');
  await game.start();

  // Call-outs sit on the bodies they are about; menus click.
  const eye = new Vector3();
  const hooks = ui as typeof ui & { project?: ((p: Vector3, out: { x: number; y: number }) => boolean) | null; sound?: ((n: Parameters<AudioApi['ui']>[0]) => void) | null };
  hooks.project = (p, out) => {
    eye.copy(p).project(render.camera);
    out.x = eye.x;
    out.y = eye.y;
    return eye.z < 1;
  };
  hooks.sound = (n) => audio.ui(n);

  const resize = (): void => {
    const s = appSize();
    render.resize(s.width, s.height, Math.min(window.devicePixelRatio || 1, quality.pixelRatio));
  };
  resize();
  window.addEventListener('resize', resize);
  window.addEventListener('orientationchange', () => setTimeout(resize, 250));

  if (params.has('bot')) game.pilot = createBot({ god: params.has('god'), slow: params.get('bot') !== 'plain' });
  mark('level');
  const want = params.get('level') as LevelId | null;
  if (want) {
    await game.load((want as string) === 'greybox' ? 'testroom' : want, '');
    if (params.has('play')) game.jumpIn(params.has('heatwave'));
  } else await game.title();

  mark('ready');
  const gov = new Governor(render);
  let last = 0;
  let script: ((i: InputFrame, t: number) => void) | null = null;
  let t = 0;
  const step = (sec: number, draw = false): void => {
    const n = Math.max(1, Math.round(sec * 60));
    for (let k = 0; k < n; k++) {
      t += 1 / 60;
      if (script) game.pilot = (_g, i) => script?.(i, t);
      game.frame(1 / 60);
      if (draw && k === n - 1) render.render();
    }
  };
  const lab = { ready: true, step, render: () => render.render(), game, bus, physics, ui, render3d: render, Vector3, Quaternion, bot: createBot, script: (f: typeof script) => void (script = f) };
  (window as unknown as { __lab: typeof lab }).__lab = lab;
  if (still) return;
  const loop = (now: number): void => {
    requestAnimationFrame(loop);
    const ms = last ? now - last : 16.7;
    last = now;
    game.frame(ms / 1000);
    render.render();
    if (game.mode === 'play') gov.tick(ms, ms / 1000);
  };
  requestAnimationFrame(loop);
}
