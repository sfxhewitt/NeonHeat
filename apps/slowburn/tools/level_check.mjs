// Validates an exported level folder against src/core/contracts.ts, SPEC 3.1 and the budgets in SPEC 4.
//   node tools/level_check.mjs <level id or folder> [--strict]
// Errors are things the game would trip over; warnings are worth a look. --strict also fails on warnings.
import { existsSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const strict = args.includes('--strict');
const where = args.find((a) => !a.startsWith('--'));
if (!where) {
  console.error('usage: node tools/level_check.mjs <level id or folder> [--strict]');
  process.exit(2);
}
const dir = existsSync(resolve(where, 'level.json')) ? resolve(where) : join(here, '../public/assets/levels', where);
const errors = [];
const warnings = [];
const err = (m) => errors.push(m);
const warn = (m) => warnings.push(m);

const level = JSON.parse(readFileSync(join(dir, 'level.json'), 'utf8'));

/* ---------------------------------------------------------------- schema */
const SURFACES = ['concrete', 'asphalt', 'metal', 'glass', 'wood', 'marble', 'plastic', 'fabric', 'water', 'armour', 'tile', 'dirt'];
const ENEMIES = ['gunner', 'rusher', 'shotgunner', 'heavy', 'sniper', 'drone', 'boss'];
const FACTIONS = ['rustmouth', 'choir', 'kurogane'];
const WEAPONS = ['twins', 'hornet', 'loudhailer', 'longshot', 'shunt'];
const num = (v) => typeof v === 'number' && Number.isFinite(v);
const nums = (n) => (v) => Array.isArray(v) && v.length === n && v.every(num);
const v3 = nums(3);
const quat = (v) => nums(4)(v) && Math.abs(Math.hypot(...v) - 1) < 0.01;
const str = (v) => typeof v === 'string';
const text = (v) => str(v) && v.length > 0;
const bool = (v) => typeof v === 'boolean';
const oneOf = (...l) => (v) => l.includes(v);
const opt = (f) => (v) => v === undefined || f(v);
const list = (f) => (v, p) => Array.isArray(v) && v.every((x, i) => (typeof f === 'function' ? f(x) || (err(`${p}[${i}] is not valid: ${JSON.stringify(x)}`), true) : (shape(x, f, `${p}[${i}]`), true)));
function shape(v, s, path) {
  if (typeof v !== 'object' || v === null) return err(`${path} is missing`);
  for (const [k, f] of Object.entries(s)) {
    const p = path ? `${path}.${k}` : k;
    if (typeof f === 'function') {
      if (!f(v[k], p)) err(`${p} is not valid: ${JSON.stringify(v[k])?.slice(0, 90)}`);
    } else shape(v[k], f, p);
  }
}
const box = { c: v3, h: (v) => v3(v) && v.every((x) => x > 0), q: opt(quat), mat: oneOf(...SURFACES) };
shape(level, {
  id: oneOf('lantern', 'choir', 'tower', 'helipad', 'testroom'), title: text, subtitle: str, bounds: { min: v3, max: v3 },
  playerStart: { pos: v3, yaw: num }, exit: { pos: v3, radius: num }, floors: list({ y: num, min: nums(2), max: nums(2) }),
  groups: list({ channel: oneOf(0, 1, 2), color: v3, mode: oneOf('steady', 'flicker', 'pulse', 'beat', 'strobe', 'sweep'), speed: num, min: num, max: num }),
  lights: list({ id: text, type: oneOf('point', 'spot', 'tube'), pos: v3, dir: opt(v3), color: v3, intensity: num, range: num, cone: opt(num), group: oneOf(-1, 0, 1, 2), volumetric: bool }),
  lightmap: { base: text, groups: text, size: num, range: num, groupRange: num }, probes: { file: text, min: v3, step: v3, dims: v3 },
  reflectionProbes: list({ pos: v3, min: v3, max: v3 }), fog: { color: v3, density: num, heightBase: num, heightFalloff: num }, exposure: num,
  weather: { rain: num, wind: nums(2) }, audio: { ambience: oneOf('street', 'club', 'lobby', 'roof'), music: oneOf('lantern', 'choir', 'tower', 'helipad') },
  colliders: list(box), hulls: list({ points: (v) => Array.isArray(v) && v.length >= 12 && v.length % 3 === 0 && v.every(num), mat: oneOf(...SURFACES) }),
  gates: list({ id: text, collider: box, node: text, move: v3, start: oneOf('open', 'closed') }),
  glass: list({ id: text, pos: v3, q: quat, size: v3, kind: oneOf('window', 'mirror', 'tank', 'rail'), tint: v3 }), props: list({ type: text, pos: v3, q: quat }),
  neon: list({ id: num, pos: v3, half: v3, color: v3 }), covers: list({ pos: v3, dir: v3, height: oneOf('low', 'high') }), spawns: list({ id: text, pos: v3, yaw: num }),
  encounters: list({ id: text, title: text, trigger: { min: v3, max: v3 }, waves: list({ delay: num, whenLeft: num, enemies: list({ type: oneOf(...ENEMIES), faction: oneOf(...FACTIONS), spawn: text }) }), gates: list(text), checkpoint: { pos: v3, yaw: num } }),
  pickups: list({ kind: oneOf('health', 'burn', ...WEAPONS), pos: v3 }), story: list({ at: text, speaker: text, text }), nav: str,
}, '');
if (level.keyLight) shape(level.keyLight, { type: oneOf('spot', 'directional'), pos: v3, target: v3, color: v3, intensity: num, angle: num, range: num, volumetric: num }, 'keyLight');
for (const [name, items] of [['spawn', level.spawns], ['glass', level.glass], ['light', level.lights], ['gate', level.gates], ['encounter', level.encounters], ['neon', level.neon]]) {
  const seen = new Set();
  for (const x of items ?? []) if (seen.has(x.id)) err(`${name} id ${x.id} is used twice`); else seen.add(x.id);
}
for (const s of level.story) {
  const m = /^(start|end|(enc|clear):(.+))$/.exec(s.at);
  if (!m) err(`story line at "${s.at}": use start, end, enc:<id> or clear:<id>`);
  else if (m[3] && !level.encounters.some((e) => e.id === m[3])) err(`story line at "${s.at}": no such encounter`);
}

/* ---------------------------------------------------------------- the solid world */
const rot = (q, v, inv) => {
  const [x, y, z, w] = inv ? [-q[0], -q[1], -q[2], q[3]] : q;
  const tx = 2 * (y * v[2] - z * v[1]), ty = 2 * (z * v[0] - x * v[2]), tz = 2 * (x * v[1] - y * v[0]);
  return [v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx];
};
const ID = [0, 0, 0, 1];
/** Every solid as a set of planes: n.p <= d inside. */
const solids = [];
const fromBox = (b, tag) => {
  const q = b.q ?? ID;
  const planes = [];
  for (let a = 0; a < 3; a++) {
    const e = [0, 0, 0];
    e[a] = 1;
    const n = rot(q, e);
    const c = n[0] * b.c[0] + n[1] * b.c[1] + n[2] * b.c[2];
    planes.push([...n, c + b.h[a]], [-n[0], -n[1], -n[2], b.h[a] - c]);
  }
  const ex = [0, 1, 2].map((i) => [0, 1, 2].reduce((s, a) => { const e = [0, 0, 0]; e[a] = b.h[a]; return s + Math.abs(rot(q, e)[i]); }, 0));
  const axes = [0, 1, 2].map((a) => { const e = [0, 0, 0]; e[a] = 1; return rot(q, e); });
  const verts = [];
  for (const i of [-1, 1]) for (const j of [-1, 1]) for (const k of [-1, 1]) verts.push([0, 1, 2].map((m) => b.c[m] + i * b.h[0] * axes[0][m] + j * b.h[1] * axes[1][m] + k * b.h[2] * axes[2][m]));
  return { planes, min: b.c.map((c, i) => c - ex[i]), max: b.c.map((c, i) => c + ex[i]), tag, verts, edges: axes };
};
function fromHull(h, tag) {
  const p = [];
  for (let i = 0; i < h.points.length; i += 3) p.push(h.points.slice(i, i + 3));
  const planes = [];
  const c = [0, 1, 2].map((i) => p.reduce((s, x) => s + x[i], 0) / p.length);
  for (let i = 0; i < p.length; i++) for (let j = i + 1; j < p.length; j++) for (let k = j + 1; k < p.length; k++) {
    const a = p[i], u = p[j].map((x, m) => x - a[m]), v = p[k].map((x, m) => x - a[m]);
    let n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    const l = Math.hypot(...n);
    if (l < 1e-7) continue;
    n = n.map((x) => x / l);
    let d = n[0] * a[0] + n[1] * a[1] + n[2] * a[2];
    if (n[0] * c[0] + n[1] * c[1] + n[2] * c[2] > d) { n = n.map((x) => -x); d = -d; }
    if (p.every((q) => n[0] * q[0] + n[1] * q[1] + n[2] * q[2] <= d + 1e-3) && !planes.some((o) => o[0] * n[0] + o[1] * n[1] + o[2] * n[2] > 0.9999)) planes.push([...n, d]);
  }
  return { planes, min: [0, 1, 2].map((i) => Math.min(...p.map((x) => x[i]))), max: [0, 1, 2].map((i) => Math.max(...p.map((x) => x[i]))), tag, verts: p, edges: [] };
}
level.colliders.forEach((b, i) => solids.push(fromBox(b, `collider ${i}`)));
level.hulls.forEach((h, i) => solids.push(fromHull(h, `hull ${i}`)));
const doors = level.gates.filter((g) => g.start === 'closed').map((g) => fromBox(g.collider, `gate ${g.id}`));

/** Where a vertical line at (x, z) runs through a solid: [bottom, top] or null. */
function column(s, x, z) {
  if (x < s.min[0] || x > s.max[0] || z < s.min[2] || z > s.max[2]) return null;
  let lo = -Infinity, hi = Infinity;
  for (const [a, b, c, d] of s.planes) {
    const r = d - a * x - c * z;
    if (Math.abs(b) < 1e-6) { if (r < -1e-6) return null; } else if (b > 0) hi = Math.min(hi, r / b); else lo = Math.max(lo, r / b);
  }
  return hi > lo ? [lo, hi] : null;
}
const inside = (s, p, pad = 0) => s.planes.every(([a, b, c, d]) => a * p[0] + b * p[1] + c * p[2] <= d + pad);

/* Walkable cells: a body 0.3 m wide and 1.8 m tall that climbs 0.35 m. */
const CELL = 0.2, R = 0.3, TALL = 1.8, STEP = 0.35;
const { min, max } = level.bounds;
const nx = Math.ceil((max[0] - min[0]) / CELL) + 1, nz = Math.ceil((max[2] - min[2]) / CELL) + 1;
const all = solids; // gates open sooner or later: they do not count when looking for a way through
const spans = Array.from({ length: nx * nz }, () => []);
for (const s of all) {
  const i0 = Math.max(0, Math.floor((s.min[0] - min[0]) / CELL)), i1 = Math.min(nx - 1, Math.ceil((s.max[0] - min[0]) / CELL));
  const k0 = Math.max(0, Math.floor((s.min[2] - min[2]) / CELL)), k1 = Math.min(nz - 1, Math.ceil((s.max[2] - min[2]) / CELL));
  for (let k = k0; k <= k1; k++) for (let i = i0; i <= i1; i++) {
    const c = column(s, min[0] + i * CELL, min[2] + k * CELL);
    if (c) spans[k * nx + i].push(c);
  }
}
/** Floor heights with head room at each cell. */
const levels = spans.map((sp) => {
  const out = [];
  for (const [, top] of sp) if (top > min[1] - 1.5 && top < max[1] && !sp.some(([a, b]) => b > top + 1e-3 && a < top + TALL) && !out.some((h) => Math.abs(h - top) < 0.02)) out.push(top);
  return out;
});
const ring = [];
for (let a = 0; a < 8; a++) ring.push([Math.cos((a * Math.PI) / 4) * R, Math.sin((a * Math.PI) / 4) * R]);
/** Would a body standing here overlap anything between knee and head height? */
function blocked(x, y, z) {
  for (const s of all) {
    if (x + R < s.min[0] || x - R > s.max[0] || z + R < s.min[2] || z - R > s.max[2] || y + STEP > s.max[1] || y + TALL < s.min[1]) continue;
    for (const [dx, dz] of [[0, 0], ...ring]) {
      const c = column(s, x + dx, z + dz);
      if (c && c[1] > y + STEP && c[0] < y + TALL) return s;
    }
  }
  return null;
}
const free = new Map();
const ok = (i, k, h) => {
  const key = (k * nx + i) * 4096 + Math.round((h - min[1] + 2) * 50);
  if (!free.has(key)) free.set(key, !blocked(min[0] + i * CELL, h, min[2] + k * CELL));
  return free.get(key);
};
const floorAt = (p, up = 0.4, down = 1.2) => {
  const hs = solids.map((s) => column(s, p[0], p[2])).filter(Boolean).map((c) => c[1]).filter((h) => h <= p[1] + up && h >= p[1] - down);
  return hs.length ? Math.max(...hs) : null;
};
const reached = new Map();
{
  const [x, , z] = level.playerStart.pos;
  const h = floorAt(level.playerStart.pos);
  if (h !== null) {
    const q = [[Math.round((x - min[0]) / CELL), Math.round((z - min[2]) / CELL), h]];
    const id = (i, k, y) => (k * nx + i) * 4096 + Math.round((y - min[1] + 2) * 25);
    reached.set(id(...q[0]), 1);
    while (q.length) {
      const [i, k, y] = q.pop();
      for (const [di, dk] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        for (let far = 1; far <= 3; far++) { // a foot steps over cracks between floors
          const a = i + di * far, b = k + dk * far;
          if (a < 0 || b < 0 || a >= nx || b >= nz) break;
          let floor = false;
          for (const t of levels[b * nx + a]) {
            if (t - y > STEP || y - t > 1.0) continue;
            floor = true;
            if (reached.has(id(a, b, t)) || !ok(a, b, t)) continue;
            reached.set(id(a, b, t), 1);
            q.push([a, b, t]);
          }
          if (floor || blocked(min[0] + a * CELL, y, min[2] + b * CELL)) break;
        }
      }
    }
  }
}
const canReach = (p, r = 0.45, dy = 0.45) => {
  const n = Math.ceil(r / CELL), ci = Math.round((p[0] - min[0]) / CELL), ck = Math.round((p[2] - min[2]) / CELL);
  for (let k = ck - n; k <= ck + n; k++) for (let i = ci - n; i <= ci + n; i++) {
    if (i < 0 || k < 0 || i >= nx || k >= nz) continue;
    for (const t of levels[k * nx + i]) if (Math.abs(t - p[1]) < dy && reached.has((k * nx + i) * 4096 + Math.round((t - min[1] + 2) * 25))) return true;
  }
  return false;
};
const at = (p) => `(${p.map((x) => +x.toFixed(1)).join(', ')})`;
function standing(name, p, flying = false) {
  if (p.some((x, i) => x < min[i] - 0.6 || x > max[i] + 0.6)) return err(`${name} ${at(p)} is outside the bounds`);
  if (flying) return void (all.some((s) => inside(s, p, 0.3)) && err(`${name} ${at(p)} is inside a solid`));
  const h = floorAt(p);
  if (h === null) return err(`${name} ${at(p)} has no floor under it`);
  if (Math.abs(h - p[1]) > 0.15) warn(`${name} ${at(p)} is ${Math.abs(h - p[1]).toFixed(2)} m ${h < p[1] ? 'above' : 'below'} the floor`);
  const s = blocked(p[0], h, p[2]);
  if (s) return warn(`${name} ${at(p)} stands in ${s.tag}`);
  if (!canReach([p[0], h, p[2]])) warn(`${name} ${at(p)} cannot be reached from the start`);
}
standing('start', level.playerStart.pos);
standing('exit', level.exit.pos);
if (!canReach(level.exit.pos, level.exit.radius, 0.6)) err('there is no way from the start to the exit');
const airborne = new Set(level.encounters.flatMap((e) => e.waves.flatMap((w) => w.enemies.filter((x) => x.type === 'drone').map((x) => x.spawn))));
for (const s of level.spawns) standing(`spawn ${s.id}`, s.pos, airborne.has(s.id));
level.covers.forEach((c, i) => {
  standing(`cover ${i}`, c.pos);
  if (Math.abs(Math.hypot(...c.dir) - 1) > 0.02) err(`cover ${i} has a direction that is not a unit vector`);
  // Something solid within arm's reach towards the threat, of about the right height?
  const y = c.height === 'low' ? 0.7 : 1.6;
  let hit = false;
  for (let d = 0.2; d < 1.1 && !hit; d += 0.1) hit = all.some((s) => inside(s, [c.pos[0] + c.dir[0] * d, c.pos[1] + y, c.pos[2] + c.dir[2] * d]));
  if (!hit) warn(`cover ${i} ${at(c.pos)} (${c.height}) has nothing in front of it`);
});
level.pickups.forEach((p) => standing(`pickup ${p.kind}`, p.pos));
/* ---------------------------------------------------------------- props: where they start */
const propsFile = join(here, '../public/assets/props/props.json');
const raw = existsSync(propsFile) ? JSON.parse(readFileSync(propsFile, 'utf8')) : {};
const defs = { crate: { half: [0.35, 0.35, 0.35] }, barrel: { half: [0.29, 0.45, 0.29], shape: 'cylinder' }, chair: { half: [0.22, 0.45, 0.22] }, ...(raw.props ?? raw) };
const dot3 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
/** How deep two convex solids overlap (separating axes), or 0. */
function depth(a, b) {
  for (let i = 0; i < 3; i++) if (a.min[i] >= b.max[i] || b.min[i] >= a.max[i]) return 0;
  let best = Infinity;
  const normals = [...a.planes, ...b.planes];
  for (const u of a.edges) for (const v of b.edges) normals.push(cross(u, v));
  for (const n of normals) {
    const l = Math.hypot(n[0], n[1], n[2]);
    if (l < 1e-4) continue;
    let a0 = Infinity, a1 = -Infinity, b0 = Infinity, b1 = -Infinity;
    for (const v of a.verts) { const d = dot3(v, n) / l; a0 = Math.min(a0, d); a1 = Math.max(a1, d); }
    for (const v of b.verts) { const d = dot3(v, n) / l; b0 = Math.min(b0, d); b1 = Math.max(b1, d); }
    best = Math.min(best, a1 - b0, b1 - a0);
    if (best <= 0) return 0;
  }
  return best;
}
for (const g of level.gates) if (g.start === 'closed' && !level.encounters.some((e) => e.gates.includes(g.id))) err(`gate ${g.id} starts closed and no encounter ever opens it`);
const things = [];
level.props.forEach((p, i) => {
  const d = defs[p.type];
  if (!d) return err(`prop ${i} is a ${p.type}, which props.json does not have`);
  const round = d.shape === 'cylinder' || d.shape === 'sphere' ? 0.85 : 1; // a round thing does not fill the corners of its box
  things.push({ ...fromBox({ c: p.pos, h: [d.half[0] * round, d.half[1], d.half[2] * round], q: p.q }, `prop ${i} (${p.type})`), p, half: d.half });
});
for (const t of things) {
  let deep = 0, what = null;
  for (const s of [...all, ...doors]) {
    const k = depth(t, s);
    if (k > deep) { deep = k; what = s; }
  }
  if (deep > 0.03) {
    err(`${t.tag} ${at(t.p.pos)} starts ${(deep * 100).toFixed(0)} cm inside ${what.tag}`);
    continue;
  }
  const foot = t.min[1], [x, , z] = t.p.pos;
  let under = -Infinity; // the highest thing below its middle or its corners: a crate may bridge two others
  for (const [u, v] of [[0, 0], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
    const px = x + (t.edges[0][0] * u * t.half[0] + t.edges[2][0] * v * t.half[2]) * 0.8, pz = z + (t.edges[0][2] * u * t.half[0] + t.edges[2][2] * v * t.half[2]) * 0.8;
    for (const s of [...all, ...things]) if (s !== t) { const c = column(s, px, pz); if (c && c[1] <= foot + 0.12) under = Math.max(under, c[1]); }
  }
  if (foot - under > 0.1) warn(`${t.tag} ${at(t.p.pos)} starts ${foot - under > 50 ? 'over nothing' : `${(foot - under).toFixed(2)} m above whatever is below it`}`);
}
for (let i = 0; i < things.length; i++) for (let j = i + 1; j < things.length; j++) {
  const k = depth(things[i], things[j]);
  if (k > 0.03) warn(`${things[i].tag} and ${things[j].tag} start ${(k * 100).toFixed(0)} cm inside each other: they will jump apart`);
}

const spawnIds = new Set(level.spawns.map((s) => s.id)), gateIds = new Set(level.gates.map((g) => g.id));
for (const e of level.encounters) {
  for (const w of e.waves) for (const x of w.enemies) if (!spawnIds.has(x.spawn)) err(`encounter ${e.id} uses spawn ${x.spawn}, which does not exist`);
  for (const g of e.gates) if (!gateIds.has(g)) err(`encounter ${e.id} uses gate ${g}, which does not exist`);
  standing(`checkpoint of ${e.id}`, e.checkpoint.pos);
  if (e.trigger.min.some((v, i) => v >= e.trigger.max[i])) err(`encounter ${e.id} has an empty trigger`);
  const most = Math.max(0, ...e.waves.map((w) => w.enemies.length));
  if (most > 8) warn(`encounter ${e.id} sends ${most} foes at once`);
}

/* ---------------------------------------------------------------- files and budgets */
const size = (f) => (existsSync(join(dir, f)) ? statSync(join(dir, f)).size : (err(`${f} is missing`), 0));
const files = { mesh: size('level.glb'), light: size(level.lightmap.base), groups: size(level.lightmap.groups), probes: size(level.probes.file), nav: level.nav ? size(level.nav) : 0, json: size('level.json') };
const total = Object.values(files).reduce((a, b) => a + b, 0);
if (total > 6 * 1048576) err(`the level is ${(total / 1048576).toFixed(1)} MB: the budget is 6 MB`);
const cells = level.probes.dims.reduce((a, b) => a * b, 1);
if (files.probes && files.probes !== cells * 4 * 8) err(`${level.probes.file} holds ${files.probes} bytes, ${level.probes.dims.join(' x ')} probes need ${cells * 32}`);
if (files.probes === cells * 32) {
  const b = readFileSync(join(dir, level.probes.file));
  const h = new Uint16Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
  const f = (x) => (x & 0x7c00) === 0x7c00 ? NaN : ((x & 0x8000) ? -1 : 1) * ((x & 0x7c00) ? 2 ** (((x >> 10) & 31) - 15) * (1 + (x & 1023) / 1024) : 2 ** -14 * ((x & 1023) / 1024));
  let bad = 0, black = 0, buried = 0;
  for (let i = 0; i < cells; i++) {
    const c = [0, 1, 2].map((v) => f(h[(v * cells + i) * 4]));
    const g = [0, 1, 2].map((v) => f(h[(3 * cells + i) * 4 + v]));
    if ([...c, ...g].some((x) => !Number.isFinite(x))) bad++;
    else if (Math.max(...c) + Math.max(...g) < 1e-3) black++;
    if (f(h[(3 * cells + i) * 4 + 3]) < 0.5) buried++;
  }
  if (bad) err(`${bad} probes are not numbers`);
  if (black) warn(`${black} of ${cells} probes are black`);
  if (buried > cells * 0.5) warn(`${buried} of ${cells} probes are buried in solids: are the bounds too big?`);
}
let stats = '';
if (files.mesh) {
  const b = readFileSync(join(dir, 'level.glb'));
  const g = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12)).toString('utf8'));
  let tris = 0, calls = 0;
  const need = {
    static: ['POSITION', 'NORMAL', 'TEXCOORD_0', 'TEXCOORD_1', 'COLOR_0', '_MAT'], emit: ['POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0', '_FX', '_GRP', '_NEON'],
    decal: ['POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0'], gate: ['POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0', '_MAT'], glass: ['POSITION', 'NORMAL', 'TEXCOORD_0', 'COLOR_0'],
  };
  for (const n of g.nodes) {
    const kind = Object.keys(need).find((k) => n.name.startsWith(`${k}_`));
    if (!kind) { err(`mesh ${n.name} has no known class`); continue; }
    for (const p of g.meshes[n.mesh].primitives) {
      calls++;
      tris += g.accessors[p.indices].count / 3;
      for (const a of need[kind]) if (!(a in p.attributes)) err(`mesh ${n.name} lacks ${a}`);
    }
  }
  for (const x of level.gates) if (!g.nodes.some((n) => n.name === x.node)) err(`gate ${x.id}: there is no mesh called ${x.node}`);
  if (tris > 350000) err(`${tris} triangles: far over budget`); else if (tris > 200000) warn(`${tris} triangles: only 200000 may be in view at once`);
  if (calls > 40) warn(`${calls} meshes: use fewer chunks`);
  stats = `${tris} triangles in ${calls} meshes`;
}
if (level.neon.length > 256) err(`${level.neon.length} neons, the game tracks 256`);
if (level.lightmap.size > 2048) warn('the lightmap is larger than 2048');

/* ---------------------------------------------------------------- report */
const kb = (n) => `${(n / 1024).toFixed(0)} kB`;
console.info(`${level.id}: ${stats}, ${(total / 1048576).toFixed(2)} MB (${Object.entries(files).map(([k, v]) => `${k} ${kb(v)}`).join(', ')})`);
console.info(`  ${reached.size} walkable cells reached, ${level.colliders.length + level.hulls.length} colliders, ${level.spawns.length} spawns, ${level.covers.length} covers, ${level.lights.length} lights, ${level.neon.length} neons, ${cells} probes`);
for (const w of warnings.slice(0, 30)) console.info(`  ? ${w}`);
if (warnings.length > 30) console.info(`  ? ...and ${warnings.length - 30} more warnings`);
for (const e of errors.slice(0, 40)) console.info(`  ! ${e}`);
if (errors.length > 40) console.info(`  ! ...and ${errors.length - 40} more errors`);
console.info(errors.length ? `  ${errors.length} errors` : warnings.length ? '  valid, with warnings' : '  valid');
if (errors.length || (strict && warnings.length)) process.exitCode = 1;
