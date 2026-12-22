/** A robot player for tests: walks to the next fight, shoots who it can see, dives into trouble. */
import { Vector3 } from 'three';
import type { InputFrame } from '../core/contracts';
import { angleDelta, clamp } from '../core/math';
import type { Game } from './game';

const _v = new Vector3();

export function createBot(o: { slow?: boolean; god?: boolean } = {}): (g: Game, i: InputFrame) => void {
  let burnT = 3;
  let stuck = 0;
  let side = 1;
  let hidden = 0;
  const last = new Vector3();
  return (g, i) => {
    const r = g.runner;
    const dt = g.slow.time.realDt;
    if (o.god) r.hp = r.maxHp;
    burnT -= dt;
    // Closest living foe the game can see.
    let best: { d: number; x: number; y: number; z: number } | null = null;
    for (const e of g.ai.enemies) {
      if (!e.present || !e.alive) continue;
      const d = e.chest.distanceTo(r.chest);
      if (!best || d < best.d) best = { d, x: e.chest.x, y: e.chest.y, z: e.chest.z };
    }
    const cam = g.rig.camera.position;
    i.device = 'touch';
    const l = g.level;
    if (!l) return;
    const enc = g.ai.encounter;
    if (best && (enc?.active || g.heatwave)) {
      const wantYaw = Math.atan2(best.x - cam.x, best.z - cam.z);
      const wantPitch = Math.atan2(best.y - cam.y, Math.hypot(best.x - cam.x, best.z - cam.z));
      i.lookYaw = -clamp(angleDelta(g.aim.yaw, wantYaw), -5 * dt, 5 * dt);
      i.lookPitch = clamp(wantPitch - g.aim.pitch, -3 * dt, 3 * dt);
      i.moveX = side * 0.8;
      i.moveY = best.d > 9 ? 0.9 : best.d < 4 ? -0.6 : 0.1;
      // Up on a balcony with the floor in the way: walk back out into the middle of the room, still facing them.
      const room = enc && l.encounters[enc.index]?.trigger;
      if (best.y - r.chest.y > 2.5 && Math.hypot(best.x - r.pos.x, best.z - r.pos.z) < 22) hidden += dt;
      else hidden = Math.max(0, hidden - dt * 3);
      if (hidden > 4 && room) {
        const to = g.route([(room.min[0] + room.max[0]) / 2, r.pos.y, (room.min[2] + room.max[2]) / 2]);
        const x = to.x - r.pos.x, z = to.z - r.pos.z, d = Math.hypot(x, z) || 1, sin = Math.sin(g.aim.yaw), cos = Math.cos(g.aim.yaw);
        i.moveY = (x * sin + z * cos) / d;
        i.moveX = (-x * cos + z * sin) / d;
      }
      if (o.slow !== false && burnT < 0 && best.d < 14 && g.slow.meter > 0.5) {
        i.slowburn = true;
        burnT = 7;
      }
      if (g.slow.on && Math.abs(angleDelta(g.aim.yaw, wantYaw)) < 0.5 && g.playClock % 0.18 < dt) {
        _v.set(best.x, best.y, best.z).project(g.rig.camera);
        if (_v.z < 1 && Math.abs(_v.x) < 1 && Math.abs(_v.y) < 1) i.taps.push({ x: _v.x, y: _v.y });
      }
    } else {
      // Walk the route: the next trigger, then the exit.
      const next = l.encounters[(enc?.index ?? -1) + 1];
      const path = g.route(next ? [(next.trigger.min[0] + next.trigger.max[0]) / 2, next.trigger.min[1], (next.trigger.min[2] + next.trigger.max[2]) / 2] : l.exit.pos);
      const wantYaw = Math.atan2(path.x - r.pos.x, path.z - r.pos.z);
      i.lookYaw = -clamp(angleDelta(g.aim.yaw, wantYaw), -4 * dt, 4 * dt);
      i.lookPitch = clamp(-0.06 - g.aim.pitch, -dt, dt);
      i.moveY = Math.abs(angleDelta(g.aim.yaw, wantYaw)) < 0.8 ? 1 : 0.2;
      i.moveX = 0;
    }
    if (last.distanceTo(r.pos) < 0.4 * dt) stuck += dt;
    else stuck = Math.max(0, stuck - dt * 2);
    last.copy(r.pos);
    if (stuck > 0.8) {
      side = -side;
      stuck = 0;
      i.moveX = side;
    }
    if (g.rig.mode === 'last' && g.playClock % 1 < 0.02) i.skip = true;
  };
}
