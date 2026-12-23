// Records one staged moment of the browser game (every joint, gun, bullet and the camera, 60 times a second), so Unreal can film the very same moment.
//   node dive.mjs <folder with stage.js and shots.js> <out.json> [shot] [frames]     needs the game served on localhost:4199
import { createRequire } from 'node:module';
import { join, resolve } from 'node:path';
import { writeFileSync, readFileSync } from 'node:fs';
const [tools, out, shot = 'row', frames = '212'] = process.argv.slice(2);
const { chromium } = createRequire(join(resolve(tools), 'x.js'))('@playwright/test');
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--mute-audio'] });
const page = await b.newPage({ viewport: { width: 320, height: 180 } });
page.setDefaultTimeout(600000);
page.on('pageerror', (e) => console.info('[err]', String(e).slice(0, 400)));
await page.goto('http://localhost:4199/?still&play&tier=low&level=lantern&seed=20261222');
await page.waitForFunction(() => window.__lab?.ready === true);
await page.addScriptTag({ path: join(tools, 'stage.js') });
await page.addScriptTag({ path: join(tools, 'shots.js') });
await page.evaluate((n) => {
  const s = SHOTS[n]; s.stage(S); S.settle(s.settle ?? 1.5); s.begin?.(S);
  const r = (a, k = 1e4) => Array.from(a, (x) => Math.round(x * k) / k);
  window.__rec = () => {
    const g = S.g, c = S.cam, h = g.runner, P = new S.V(), Q = new S.lab.Quaternion();
    const pose = h.ragdoll ? h.ragdoll.pose : h.animator.pose;
    const hand = (k) => { h.animator.weaponSocket(k, P, Q); return [...r(P.toArray()), ...r(Q.toArray())]; };
    const t = g.slow.time, def = g.guns.def;
    return {
      scale: +t.scale.toFixed(4), burn: +t.burn.toFixed(3), dt: +t.worldDt.toFixed(5),
      cam: [...r(c.position.toArray()), ...r(c.quaternion.toArray(), 1e6), c.fov],
      hero: { p: r(pose.p), q: r(pose.q), gun: g.guns.current, hands: def.dual ? [hand('r'), hand('l')] : [hand('r')] },
      foes: S.f.filter((f) => f.present).map((f) => ({ id: f.id, model: f.model, v: f.variant, p: r(f.pose.p), q: r(f.pose.q), gun: f.weapon, at: [...r(f.weaponPos.toArray()), ...r(f.weaponQuat.toArray())], glow: +f.glow.toFixed(2), flash: +f.flash.toFixed(2) })),
      shots: g.guns.bullets.filter((x) => x.active).map((x) => ({ p: r(x.pos.toArray()), d: r(x.dir.toArray()), hero: x.hero, w: x.weapon, v: +x.speed.toFixed(1), age: +x.age.toFixed(4) })),
      ev: S.log[S.log.length - 1]?.e ?? [],
    };
  };
}, shot);
const all = [];
for (let i = 0; i < Number(frames); i++) {
  all.push(await page.evaluate(() => { S.tick(); const gl = document.querySelector('canvas').getContext('webgl2'); gl?.finish(); return window.__rec(); }));
  if (i % 40 === 0) console.info(i, all[i].scale, all[i].shots.length, 'rounds');
}
await b.close();
const rig = JSON.parse(readFileSync(new URL('../Content/Data/rig.json', import.meta.url)));
writeFileSync(out, JSON.stringify({ bones: rig.bones.map((x) => x.name), parents: rig.bones.map((x) => x.parent), frames: all }));
console.info(all.length, 'frames');
