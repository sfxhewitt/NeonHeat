/* The shots of the trailer. stage() sets the scene, begin() runs after it has settled, then one S.tick() a frame. */
var SHOTS = {
  // 1. Walking in. Low camera, backing away in front of them, neon behind.
  arrive: {
    level: 'lantern', seconds: 4.8, settle: 1.6,
    stage(S) { S.place([0.35, 0, -12.5], 0, 0); S.hands.move = [0, 0.3]; },
    begin(S) {
      const { V, ease, lerp } = S;
      S.cine = (t) => {
        const k = ease(t / 4.8), p = S.hero.pos;
        S.look(new V(p.x - lerp(1.15, 0.55, k), lerp(0.3, 0.75, k), p.z + lerp(3.3, 2.2, k)), new V(p.x - lerp(0.6, 0.2, k), lerp(1.2, 1.38, k), p.z), lerp(42, 36, k));
      };
    },
  },
  // 2. Three of them, waiting. Past the Runner's gun hand.
  wait: {
    level: 'lantern', seconds: 2.2, settle: 1.6,
    stage(S) {
      S.place([0.9, 0, -2.2], Math.PI, 0);
      S.f = [S.foe('gunner', 'rustmouth', [-1.1, 0, -7.9], 0.15, { idle: true, variant: 0 }), S.foe('gunner', 'rustmouth', [0.35, 0, -8.9], 0, { idle: true, variant: 1 }), S.foe('shotgunner', 'rustmouth', [1.95, 0, -7.6], -0.2, { idle: true, variant: 2 })];
      S.hands.lookAt = () => S.bone(S.f[1]);
    },
    begin(S) {
      const { V, ease, lerp } = S;
      S.cine = (t) => {
        const k = ease(t / 2.2), p = S.hero.pos;
        S.look(new V(p.x + 0.62, lerp(0.86, 0.92, k), p.z + lerp(0.62, 0.46, k)), new V(lerp(0.95, 0.85, k), 1.12, -8), 42);
      };
    },
  },
  // 3. The row: run, dive, three of them on the way through the air, and time comes back.
  row: {
    level: 'lantern', seconds: 4.0, settle: 0.9,
    stage(S) {
      S.fight();
      S.place([-1.9, 0, -0.5], Math.PI, -0.03);
      S.g.guns.force = 1.5;
      S.f = [[-1.5, -10.0, 'gunner'], [0.0, -10.8, 'shotgunner'], [1.3, -9.8, 'gunner']].map(([x, z, k], i) => S.pin(S.foe(k, 'rustmouth', [x, 0, z], 0, { hp: 60, notice: 0, variant: i })));
      S.hands.lookAt = () => S.bone(S.f[1]);
    },
    begin(S) {
      const h = S.hands;
      S.full = true;
      S.act = (t, i) => {
        h.move = t < 0.6 ? [0, 1] : [0.96, 0.28];
        if (S.n === 24) { i.slowburn = true; i.jump = true; }
        const f = S.f[t < 1.3 ? 2 : t < 1.95 ? 1 : 0];
        h.lookSpeed = 5;
        h.lookAt = () => S.bone(t < 2.5 ? f : S.f[1]);
        h.shoot = t > 0.62 && t < 2.7 ? () => S.bone(f) : null;
        if (S.n === 164) i.slowburn = true;
      };
    },
  },
  // 4. The noodle bar, from the street: somebody leaves by the window.
  noodles: {
    level: 'lantern', seconds: 3.0, settle: 0.8,
    stage(S) {
      S.fight();
      S.place([-10.3, 0.1, -19.0], Math.PI / 2, 0);
      S.gun('loudhailer');
      S.g.guns.force = 1.5;
      S.f = [S.freeze(S.foe('gunner', 'rustmouth', [-7.0, 0.1, -18.9], -Math.PI / 2, { hp: 60, idle: true, variant: 1 }))];
      S.hands.lookAt = () => S.bone(S.f[0]);
      S.hands.lookSpeed = 20;
    },
    begin(S) {
      const { V, ease, lerp } = S, h = S.hands;
      S.full = true;
      S.act = (t, i) => {
        h.shoot = t > 0.35 && t < 0.42 ? () => S.bone(S.f[0]) : null;
        h.lookAt = new V(0, 1.2, -18.9);
        if (S.n === 27) i.slowburn = true;
        if (S.n === 150) i.slowburn = true;
      };
      S.cine = (t) => {
        const k = ease(t / 3);
        S.look(new V(lerp(-2.0, -1.6, k), lerp(0.62, 0.5, k), lerp(-16.3, -16.9, k)), new V(-5.4, lerp(1.35, 1.15, k), -18.9), 50);
      };
    },
  },
  // 5. Up close on the dance floor, at full speed.
  brawl: {
    level: 'choir', seconds: 1.9, settle: 0.9,
    stage(S) {
      S.fight('Clear the dance floor');
      S.place([-1.6, -0.25, -6.6], Math.PI, -0.06);
      S.gun('hornet');
      S.g.guns.force = 1.3;
      S.f = [[-0.6, -10.8, 'gunner'], [0.8, -11.4, 'shotgunner'], [2.1, -10.9, 'gunner'], [-1.9, -11.6, 'gunner']].map(([x, z, k], i) => S.pin(S.foe(k, 'choir', [x, -0.3, z], 0, { hp: 60, notice: 0, variant: i })));
      S.hands.lookAt = () => S.bone(S.f[0]);
    },
    begin(S) {
      const h = S.hands;
      S.act = (t) => {
        h.move = [0.75, 0.15];
        const f = S.f[t < 0.45 ? 0 : t < 0.9 ? 1 : t < 1.35 ? 2 : 1];
        h.lookSpeed = 7;
        h.lookAt = () => { const b = S.bone(f); b.x += 0.25; return b; };
        h.shoot = () => S.bone(f);
      };
    },
  },
  // 6. Kurogane Tower: over the rail and down to reception.
  rail: {
    level: 'tower', seconds: 2.8, settle: 0.8,
    stage(S) {
      S.fight();
      S.place([1.0, 4.25, -29.1], 0, 0);
      S.gun('loudhailer');
      S.g.guns.force = 1.0;
      S.f = [S.freeze(S.foe('gunner', 'kurogane', [1.35, 4.25, -26.75], Math.PI, { hp: 60, idle: true, variant: 0 }))];
      S.hands.lookAt = () => S.bone(S.f[0]);
      S.hands.lookSpeed = 20;
    },
    begin(S) {
      const h = S.hands, { V, ease, lerp } = S;
      S.full = true;
      const eye = new V(1.3, 5.2, -26.5);
      S.act = (t, i) => {
        h.shoot = t > 0.2 && t < 0.27 ? () => S.bone(S.f[0]) : null;
        h.lookAt = new V(1.35, 5, -20);
        if (S.n === 17) i.slowburn = true;
        if (S.n === 92) i.slowburn = true;
      };
      S.cine = (t) => {
        eye.lerp(S.f[0].chest, 0.16);
        const k = ease(t / 2.4);
        S.look(new V(lerp(3.6, 3.9, k), lerp(5.35, 4.6, k), lerp(-22.4, -21.7, k)), new V(lerp(1.2, eye.x, 0.8), eye.y, lerp(-27, eye.z, 0.75)), 48);
      };
    },
  },
  // 7. The Choir Loft: one round from the Shunt, seven people.
  club: {
    level: 'choir', seconds: 2.4, settle: 0.8,
    stage(S) {
      S.fight();
      S.place([0.4, 0, -4.2], Math.PI, -0.02);
      S.gun('shunt');
      S.f = [[-1.9, -10.2], [-1.0, -11.2], [-0.1, -10.5], [0.8, -11.4], [1.6, -10.4], [2.5, -11.1], [0.4, -12.6]].map(([x, z], i) => S.pin(S.foe(i % 3 === 1 ? 'shotgunner' : 'gunner', 'choir', [x, -0.3, z], 0, { hp: 60, notice: 0.1, variant: i % 4 })));
      S.hands.lookAt = () => S.bone(S.f[3]);
    },
    begin(S) {
      const h = S.hands, { V } = S;
      S.full = true;
      const spot = new V(0.35, -0.2, -9.6);
      S.act = (t, i) => {
        h.move = t < 0.3 ? [0, 1] : [0.25, 0.3];
        h.lookAt = () => (t < 0.36 ? new V(0.3, 0.7, -11.4) : new V(0.35, 1.9, -12.5));
        h.lookSpeed = 5;
        h.shoot = t > 0.25 && t < 0.35 ? () => spot : null;
        if (S.n === 26) i.slowburn = true;
        if (S.n === 116) i.slowburn = true;
      };
    },
  },
  // 8. Lantern Row again: never stand next to the red ones.
  barrel: {
    level: 'lantern', seconds: 2.4, settle: 0.7,
    stage(S) {
      S.fight();
      S.place([-0.4, 0, -16.9], Math.PI / 2 - 0.35, -0.08);
      S.g.guns.force = 1.4;
      S.f = [[3.5, -14.3, 'gunner'], [2.7, -14.2, 'shotgunner'], [3.3, -16.6, 'gunner']].map(([x, z, k], i) => S.pin(S.foe(k, 'rustmouth', [x, 0, z], -1.8, { hp: 60, notice: 0, variant: i % 4 })));
      S.can = S.g.d.physics.props.find((p) => p.type === 'barrel' && Math.abs(p.pos.z + 15) < 0.6);
      S.hands.lookAt = new S.V(4.0, 1.15, -15.4);
    },
    begin(S) {
      const h = S.hands, { V } = S;
      S.full = true;
      let boom = -1;
      const off = S.lab.bus.on('explosion', () => { if (boom < 0) boom = S.n; });
      void off;
      const a = new V(4.0, 1.15, -15.4), b = new V(4.0, 1.7, -15.4);
      S.act = (t, i) => {
        h.move = [-0.3, 0.35];
        h.lookSpeed = boom < 0 ? 7 : 3;
        h.lookAt = boom < 0 ? a : b;
h.exact = S.n >= 16 && boom < 0 ? S.v3([S.can.pos.x, S.can.pos.y + 0.12, S.can.pos.z]) : null;
        if (boom >= 0 && S.n === boom + 3) i.slowburn = true;
        if (boom >= 0 && S.n === boom + 85) i.slowburn = true;
      };
    },
  },
  // 9. The Auditor.
  auditor: {
    level: 'helipad', seconds: 2.4, settle: 2.75,
    stage(S) {
      S.fight();
      S.place([0.6, 1.7, -8.9], Math.PI, 0.02);
      S.gun('twins');
      S.boss = S.foe('boss', 'kurogane', [0.2, 1.65, -15.6], -0.3, { notice: 0 });
      S.hands.lookAt = () => S.boss.chest;
    },
    begin(S) {
      const h = S.hands;
      S.full = true;
      S.act = (t, i) => {
        h.move = t < 0.36 ? [-0.2, 0.9] : [-1, 0.2];
        h.shoot = () => S.boss.chest;
        h.lookSpeed = 8;
        if (S.n === 24) { i.slowburn = true; i.jump = true; }
      };
    },
  },
  // 10. The long quiet one.
  still: {
    level: 'tower', seconds: 6.4, settle: 0.8,
    stage(S) {
      S.fight();
      S.place([0, 0, -3.3], Math.PI, 0);
      S.g.guns.force = 1.6;
      const P = Math.PI / 2;
      S.f = [[-3.5, -7.3, P], [-4.4, -8.7, P], [3.5, -7.5, -P], [4.4, -8.9, -P], [-1.9, -12.7, 0]].map(([x, z, yaw], i) => S.pin(S.foe(i === 3 ? 'shotgunner' : 'gunner', 'kurogane', [x, 0, z], yaw, { hp: 30, notice: 0.4, variant: i % 4 })));
      S.hands.lookAt = () => S.bone(S.f[4]);
    },
    begin(S) {
      const h = S.hands, { V, ease, lerp } = S;
      S.full = true;
      S.gunSlow = 0.7;
      S.wake = 0.35;
      const SNAP = 262;
      S.act = (t, i) => {
        h.move = [0, 1];
        if (S.n === 9) { i.slowburn = true; i.jump = true; }
if (S.n === SNAP + 6) S.ramp = true;
        // Time lands at full speed, catches its breath as the glass goes, and lets go again.
        const u = S.n - SNAP;
        S.slowScale = t < 0.16 ? 1 : u > 5 ? (u < 17 ? 1 : u < 25 ? lerp(1, 0.16, ease((u - 17) / 8)) : u < 62 ? 0.16 : lerp(0.16, 1, ease((u - 62) / 12))) : lerp(1, 0.3, ease((t - 0.16) / 0.35));
        const f = S.f[t < 0.2 ? 4 : t < 1.15 ? 0 : t < 1.8 ? 1 : t < 2.7 ? 2 : t < 3.4 ? 3 : 4];
        h.lookSpeed = 9;
        h.lookAt = () => S.bone(f);
        h.shoot = t > 0.4 && t < 4.25 ? () => S.bone(f) : null;
        if (S.n === SNAP) i.slowburn = true;
      };
      S.cine = (t) => {
        const c = S.hero.chest;
        if (t < 3.7) {
          const k = ease(t / 3.7) * 0.7 + (t / 3.7) * 0.3, a = lerp(1.25, -1.35, k), r = lerp(2.75, 2.4, k);
          S.look(new V(c.x + Math.sin(a) * r, lerp(0.72, 0.5, k), c.z - Math.cos(a) * r), new V(c.x, c.y + 0.02, c.z), 42);
        } else if (S.n < SNAP + 16) {
          const k = ease((t - 3.7) / 2.6);
          S.look(new V(0.3, lerp(0.55, 0.7, k), lerp(-1.5, -1.9, k)), new V(0.05, 1.3, -9), 56);
        } else {
          // The far side of the glass.
          const k = ease((S.n - SNAP - 16) / 70);
          S.look(new V(lerp(10.3, 10.0, k), lerp(0.75, 0.62, k), lerp(-6.5, -6.75, k)), new V(6.2, lerp(1.35, 1.2, k), -8.05), 50);
        }
      };
    },
  },
  // 11. Under the title: the roof, the rain, the city, nobody left.
  end: {
    level: 'helipad', seconds: 5.4, settle: 1.5,
    stage(S) { S.place([0.0, 1.7, -19.4], 0, 0); },
    begin(S) {
      const { V, ease, lerp } = S;
      S.cine = (t) => {
        const k = t / 5.4;
        S.look(new V(lerp(-0.2, 0.2, k), 2.0, lerp(-28.5, -27.6, k)), new V(0, 7.5, -10), 46);
      };
      void ease;
    },
  },
};
