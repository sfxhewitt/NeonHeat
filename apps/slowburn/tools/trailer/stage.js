/* Runs inside the game page (opened with ?still&level=..&play). Stages an encounter, drives the Runner with scripted
   intents and logs what happened, so the sound can be rendered later from exactly the same events. */
(() => {
  const lab = window.__lab;
  const g = lab.game;
  const V = lab.Vector3;
  const cam = lab.render3d.camera;
  const EVENTS = ['shot', 'bulletWorld', 'bulletActor', 'nearMiss', 'heroHurt', 'heroDown', 'heroHeal', 'enemyDown', 'launch', 'bodyImpact', 'propImpact', 'propBreak', 'glassHit', 'glassBreak', 'neonBreak', 'explosion', 'slowburn', 'dive', 'land', 'footstep', 'weaponSwitch', 'reload', 'dryFire', 'pickup', 'encounterStart', 'encounterClear', 'gate', 'enemyAlert', 'sniperAim', 'bossPhase', 'levelStart', 'style'];
  const plain = (v) => (v && typeof v === 'object' ? (v.isVector3 ? [+v.x.toFixed(3), +v.y.toFixed(3), +v.z.toFixed(3)] : Array.isArray(v) ? v.map(plain) : Object.fromEntries(Object.entries(v).map(([k, x]) => [k, plain(x)]))) : typeof v === 'number' ? +v.toFixed(4) : v);
  let events = [];
  for (const n of EVENTS) lab.bus.on(n, (e) => events.push([n, plain(e)]));

  const lerp = (a, b, k) => a + (b - a) * k;
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const ease = (x) => { x = clamp(x, 0, 1); return x * x * (3 - 2 * x); };
  const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
  const v3 = (a) => (a.isVector3 ? a.clone() : new V(a[0], a[1], a[2]));

  const S = { g, lab, V, cam, lerp, clamp, ease, wrap, v3, t: 0, n: 0, slowScale: 1, log: [], god: true, cine: null, act: null, late: null, hero: g.runner };

  // Nobody but us starts a fight, and nothing ends one with a camera shot of its own.
  const ctx = g.ai.debug;
  ctx.director.list = [];
  ctx.director.fighting = true;
  ctx.director.endless = true;
  ctx.director.runEndless = () => undefined;
  ctx.director.onDown = () => undefined;
  g.guns.onHeroHit = () => undefined;
  S.ctx = ctx;
  // Bodies stay where they fall for as long as a shot lasts.
  S.foe = (type, faction, pos, yaw, o = {}) => {
    const f = g.ai.spawn(type, faction, v3(pos), yaw, o.idle ?? false, false);
    if (!f) throw new Error('no free slot');
    f.dissolve = 0;
    if (!o.idle) { f.notice = o.notice ?? 0; }
    if (o.hp) f.hp = f.maxHp = o.hp;
    if (o.variant !== undefined) f.variant = o.variant;
    return f;
  };
  /** Keeps somebody on their mark: they still see, aim and shoot, but they do not go anywhere. */
  S.pin = (f) => { f.cfg = { ...f.cfg, walk: 0.02, combat: 0.02, run: 0.02, turn: f.cfg.turn }; return f; };
  /** Stands there and takes it. */
  S.freeze = (f) => { f.thinkT = 1e9; return f; };
  /** The HUD and the Runner's guns believe there is a fight on. */
  S.fight = (title = '') => { ctx.director.state = { id: 'x', title, active: true, left: 0, index: 0, total: 4 }; };
  S.place = (pos, yaw, pitch = -0.05) => {
    g.runner.spawn(v3(pos), yaw);
    g.safe.copy(g.runner.pos);
    g.aim.reset(yaw);
    g.aim.pitch = pitch;
    g.rig.snap(g.runner);
  };
  S.gun = (id) => { g.guns.give(id); g.guns.current = id; g.guns.reloadT = 0; g.guns.cooldown = 0; g.held = null; };
  S.angles = (to) => { const p = S.playerCam.pos; return [Math.atan2(to.x - p.x, to.z - p.z), Math.atan2(to.y - p.y, Math.hypot(to.x - p.x, to.z - p.z))]; };

  // Bent air behind a bullet: at a quarter of the game's slowest speed it sits still long enough to look like a stain on a sleeve.
  const air = g.d.fx.distort, wake = air.wake.bind(air);
  S.wake = 1;
  air.wake = (...a) => { a[7] *= S.wake; wake(...a); };
  // The player's camera always runs, because the guns aim with it. A shot may put a second one in its place for the picture.
  S.playerCam = { pos: new V(), q: cam.quaternion.clone(), fov: cam.fov };
  const keep = () => { S.playerCam.pos.copy(cam.position); S.playerCam.q.copy(cam.quaternion); S.playerCam.fov = cam.fov; };
  const back = () => { cam.position.copy(S.playerCam.pos); cam.quaternion.copy(S.playerCam.q); cam.fov = S.playerCam.fov; cam.updateProjectionMatrix(); cam.updateMatrixWorld(); };
  const rigUpdate = g.rig.update.bind(g.rig);
  const hides = g.rig.hides.bind(g.rig);
  g.rig.hides = (r) => (S.cine ? false : hides(r));
  const at = new V();
  S.look = (from, to, fov = 40, roll = 0) => {
    cam.position.copy(from);
    cam.up.set(0, 1, 0);
    at.copy(to);
    cam.lookAt(at);
    if (roll) cam.rotateZ(roll);
    if (cam.fov !== fov) { cam.fov = fov; cam.updateProjectionMatrix(); }
  };
  g.rig.update = (time, runner, yaw, pitch) => {
    rigUpdate(time, runner, yaw, pitch);
    keep();
    if (S.cine) S.cine(S.t, S);
  };
  // Slower than the game's own Slowburn when a shot asks for it (the last-one-down camera does the same).
  const slowUpdate = g.slow.update.bind(g.slow);
  // S.ramp: the shot's own factor is laid over the game's clock instead of feeding back into it.
  S.ramp = false;
  let held = 1;
  g.slow.update = (dt, frozen) => {
    if (S.ramp) g.slow.time.scale = held;
    slowUpdate(dt, frozen);
    held = g.slow.time.scale;
    if (S.slowScale !== 1) {
      const t = g.slow.time;
      t.world -= t.worldDt * (1 - S.slowScale);
      t.worldDt *= S.slowScale; t.heroDt *= S.slowScale; t.scale *= S.slowScale; g.slow.gunDt *= S.gunSlow ?? S.slowScale;
    }
  };

  // The guns go to an exact point when a shot needs one (a barrel with people round it).
  const aimUpdate = g.aim.update.bind(g.aim);
  g.aim.update = (...a) => { aimUpdate(...a); if (S.hands.exact) g.aim.point.copy(S.hands.exact); };
  /* ---- hands */
  const h = { exact: null, lookAt: null, lookSpeed: 7, move: [0, 0], shoot: null };
  S.hands = h;
  const p = new V();
  g.pilot = (_g, i) => {
    i.device = 'mouse';
    if (S.god) { g.runner.hp = g.runner.maxHp; g.runner.hurt = 0; }
    if (S.full) g.slow.meter = 1;
    const dt = g.slow.time.realDt || 1 / 60;
    if (h.lookAt) {
      const to = typeof h.lookAt === 'function' ? h.lookAt() : h.lookAt;
      const [yaw, pitch] = S.angles(to);
      const k = 1 - Math.exp(-h.lookSpeed * dt);
      g.aim.yaw += wrap(yaw - g.aim.yaw) * k;
      g.aim.pitch += (pitch - g.aim.pitch) * k;
    }
    i.moveX = h.move[0]; i.moveY = h.move[1];
    if (h.exact) i.fire = true;
    if (h.shoot) {
      // A touch on the target itself: the same thing a finger does.
      const to = typeof h.shoot === 'function' ? h.shoot() : h.shoot;
      if (to) {
        p.copy(to).project(cam);
        if (p.z < 1 && Math.abs(p.x) < 1.6 && Math.abs(p.y) < 1.6) i.paint = { x: p.x, y: p.y };
      }
    }
    S.act?.(S.t, i, S);
  };
  S.settings = g.settings;
  g.settings.autoFire = false;
  g.settings.aimAssist = 0;
  /** Bone of a foe, wherever it is. */
  S.bone = (f, b = 3) => new V(f.pose.p[b * 3], f.pose.p[b * 3 + 1], f.pose.p[b * 3 + 2]);
  S.press = { slow: false, jump: false };

  g.story.length = 0;
  S.start = () => { g.story.length = 0; events = []; S.log.length = 0; S.t = 0; S.n = 0; };
  S.tick = () => {
    back();
    lab.game.frame(1 / 60);
    const t = g.slow.time;
    const d = new V(0, 0, -1).applyQuaternion(cam.quaternion);
    S.log.push({ s: +t.scale.toFixed(4), b: +t.burn.toFixed(4), d: +t.worldDt.toFixed(6), h: +t.heroDt.toFixed(6), p: plain(cam.position), f: plain(d), e: events });
    events = [];
    S.t += 1 / 60;
    S.n++;
    S.late?.(S.t, S);
  };
  S.render = () => lab.render3d.render();
  /** Settle: let coats, idle poses and rain get going before the first frame. */
  S.settle = (sec) => { for (let i = 0; i < sec * 60; i++) S.tick(); S.start(); };
  keep();
  window.S = S;
})();
