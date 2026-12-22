/* eslint-disable @typescript-eslint/no-explicit-any -- a small offline tool that pokes at the animator's insides */
/** Dumps real poses from the game's animator (coat solver and gun sockets included) for runner/review.py.
 *  npx tsx apps/slowburn/blender/characters/runner/poses.mts [folder with runner.json] [out.json]   (from the repo root) */
import { readFileSync, writeFileSync } from 'node:fs';
const A = new URL('../../../', import.meta.url).pathname;
const { Vector3, Quaternion } = await import(A + 'node_modules/three/build/three.module.js');
const { createAnimator, parseClips } = await import(A + 'src/anim/index.ts');
const dir = A + 'public/assets/';
const bank = parseClips(JSON.parse(readFileSync(dir + 'anim/clips.json', 'utf8')), readFileSync(dir + 'anim/clips.bin'));
const extra = JSON.parse(readFileSync((process.argv[2] ?? dir + 'characters') + '/runner.json', 'utf8'));
const out: Record<string, unknown> = {};
class Pup {
  a: any; i: any = { dt: 1 / 60, pos: new Vector3(), yaw: 0, vel: new Vector3(), grounded: true, aiming: 1, aimYaw: 0, aimPitch: 0, weapon: 'twins', crouch: 0, diveDir: new Vector3(0, 0, 1), diveT: 0 };
  constructor() { this.a = createAnimator(bank, { style: 'runner', extra }); this.a.update(this.i); }
  run(s: number, dt = 1 / 60) { for (let k = Math.round(s / dt); k > 0; k--) { this.i.dt = dt; this.i.pos.addScaledVector(this.i.vel, dt); this.a.update(this.i); } return this; }
  aim(yaw: number, pitch: number) { this.i.aimYaw = this.i.yaw = yaw; this.i.aimPitch = pitch; return this; }
  move(h: number, v: number) { this.i.vel.set(Math.sin(h) * v, 0, Math.cos(h) * v); return this; }
  dive(h: number, until: number) {
    const { i } = this, up = 3.7, g = 9.6, T = (2 * up) / g, dt = 1 / 120;
    i.diveDir.set(Math.sin(h), 0, Math.cos(h)); i.diveT = 0; i.grounded = false; this.move(h, 7.4); i.vel.y = up; this.a.play('dive');
    for (let t = dt; t < T * until; t += dt) { i.dt = dt; i.vel.y = up - g * t; i.pos.addScaledVector(i.vel, dt); i.pos.y = Math.max(0, i.pos.y); i.diveT = t / T; this.a.update(i); }
    return this;
  }
  save(name: string) {
    const p = Array.from(this.a.pose.p as Float32Array), q = Array.from(this.a.pose.q as Float32Array), o = this.i.pos;
    for (let k = 0; k < p.length; k += 3) { p[k] -= o.x; p[k + 2] -= o.z; }
    const g: number[][] = [];
    for (const s of ['l', 'r'] as const) { const P = new Vector3(), Q = new Quaternion(); this.a.weaponSocket(s, P, Q); g.push([P.x - o.x, P.y, P.z - o.z, Q.x, Q.y, Q.z, Q.w]); }
    out[name] = { p, q, guns: g };
    return this;
  }
}
const L = Math.PI / 2;
new Pup().run(1.6).save('ready');
{ const d = new Pup(); d.i.aiming = 0; d.run(2.0).save('idle'); }
{ const d = new Pup().move(0, 5.6).run(1.4); for (let k = 0; k < 4; k++) d.run(0.12).save('run' + k); }
{ const d = new Pup(); d.i.aiming = 0; d.move(0, 6.2).run(1.4); d.save('sprint0'); d.run(0.17).save('sprint1'); }
new Pup().move(L, 4.5).run(1.2).save('strafeL');
new Pup().move(Math.PI, 4.0).run(1.2).save('back');
new Pup().aim(0, 0.6).run(1.0).save('aimup');
new Pup().aim(0, -0.5).run(1.0).save('aimdown');
for (const [n, h] of [['F', 0], ['L', L], ['R', -L], ['B', Math.PI]] as const) { new Pup().run(0.8).dive(h, 0.3).save('dive' + n + '0'); new Pup().run(0.8).dive(h, 0.62).save('dive' + n + '1'); }
{ const d = new Pup().run(0.8).dive(-L, 1); d.i.pos.y = 0; d.i.vel.y = 0; d.i.grounded = true; d.i.diveT = 1; d.a.play('diveland'); d.move(-L, 3).run(0.15).save('land0'); d.move(0, 0).run(0.35).save('land1'); }
{ const d = new Pup().run(0.6); d.a.play('roll'); d.move(0, 4).run(0.35).save('roll'); }
{ const d = new Pup().run(0.6); d.a.play('slide'); d.move(0, 6).run(0.45).save('slide'); }
{ const d = new Pup(); d.i.crouch = 1; d.run(1.0).save('crouch'); }
{ const d = new Pup().run(0.6); d.a.flinch(3, new Vector3(0, 0, -1), 2.2); d.run(0.10).save('flinch'); }
{ const d = new Pup().run(0.6); d.a.play('knockdown'); d.run(0.45).save('knock'); }
writeFileSync(process.argv[3] ?? '/tmp/nh/runner/pose/poses.json', JSON.stringify(out));
console.info(Object.keys(out).join(' '), 'bones', (out as any).ready.q.length / 4);
