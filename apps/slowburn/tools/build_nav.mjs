// Bakes the walkable mesh of a level.
//   node tools/build_nav.mjs <level.json> <out nav.bin> [--props props.json] [--preview out.png] [--strict]
// Reads colliders and hulls (agent radius 0.38, height 1.85, step 0.32, slope 46 degrees), marks gates and floor-standing
// glass so the game can open and shut them, and drops everything nobody can reach. Then it checks the level: spawns, covers,
// checkpoints and the exit must stand on the mesh and be reachable from the start. --strict exits 1 on any problem.
// The preview is a plan view: green = low floor to violet = high floor, amber = gate, blue = glass, white = spawns,
// yellow ticks = covers (pointing at the threat side), cyan = start, magenta = exit.
// Rebuild nav.bin whenever colliders, hulls, gates or glass change: area ids follow their order in level.json.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { deflateSync } from 'node:zlib';
import { tsImport } from 'tsx/esm/api';

const args = process.argv.slice(2);
const opt = (name) => {
  const i = args.indexOf(name);
  return i < 0 ? null : args.splice(i, 2)[1];
};
const strict = args.includes('--strict') && !!args.splice(args.indexOf('--strict'), 1);
const propsArg = opt('--props');
const preview = opt('--preview');
const [src, out] = args;
if (!src || !out) {
  console.error('usage: node tools/build_nav.mjs <level.json> <out nav.bin> [--props props.json] [--preview out.png] [--strict]');
  process.exit(2);
}
const here = dirname(fileURLToPath(import.meta.url));
const level = JSON.parse(readFileSync(resolve(src), 'utf8'));
const propsFile = propsArg ?? join(here, '../public/assets/props/props.json');
let props;
if (existsSync(propsFile)) {
  const raw = JSON.parse(readFileSync(propsFile, 'utf8'));
  props = raw.props ?? raw;
}
const { bakeNav, navTriangles } = await tsImport('../src/ai/navbuild.ts', import.meta.url);
const { bytes, report, build } = await bakeNav(level, props);
writeFileSync(resolve(out), bytes);
console.info(`${level.id}: ${(bytes.length / 1024).toFixed(1)} KB, ${report.polys} triangles, ${report.area.toFixed(0)} m2 walkable, ${build.areas.length} gates and panes, ${build.planks} cracks bridged, ${build.ms.toFixed(0)} ms`);
for (const p of report.problems) console.info(`  ! ${p}`);
if (!report.problems.length) console.info('  spawns, covers, checkpoints and exit: all reachable');
if (preview) writeFileSync(resolve(preview), plan(level, navTriangles(build.mesh), build.areas));
if (strict && report.problems.length) process.exitCode = 1;

/** A small plan drawing, encoded by hand so the tool needs nothing but Node. */
function plan(level, tris, areas) {
  const { min, max } = level.bounds;
  const k = Math.min(40, 1500 / Math.max(max[0] - min[0], max[2] - min[2]));
  const w = Math.ceil((max[0] - min[0] + 2) * k), h = Math.ceil((max[2] - min[2] + 2) * k);
  const px = Buffer.alloc(w * h * 3, 14);
  // +X (a character's left) is drawn to the left and +Z up: the view from above with the Runner facing up the page.
  const X = (x) => (max[0] + 1 - x) * k, Z = (z) => (max[2] + 1 - z) * k;
  const dot = (x, y, c) => {
    x |= 0; y |= 0;
    if (x < 0 || y < 0 || x >= w || y >= h) return;
    px[(y * w + x) * 3] = c[0]; px[(y * w + x) * 3 + 1] = c[1]; px[(y * w + x) * 3 + 2] = c[2];
  };
  const line = (x0, y0, x1, y1, c) => {
    const n = Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0)));
    for (let i = 0; i <= n; i++) dot(x0 + ((x1 - x0) * i) / n, y0 + ((y1 - y0) * i) / n, c);
  };
  const disc = (x, y, r, c) => {
    for (let dy = -r; dy <= r; dy++) for (let dx = -r; dx <= r; dx++) if (dx * dx + dy * dy <= r * r) dot(x + dx, y + dy, c);
  };
  for (const b of level.colliders) {
    if (b.c[1] + b.h[1] < min[1] + 0.35 || b.c[1] - b.h[1] > min[1] + 1.6) continue;
    for (let z = -b.h[2]; z <= b.h[2]; z += 1 / k) for (let x = -b.h[0]; x <= b.h[0]; x += 1 / k) {
      const [qx, qy, qz, qw] = b.q ?? [0, 0, 0, 1];
      const c = 1 - 2 * (qy * qy + qz * qz), s = 2 * (qx * qz + qw * qy);
      dot(X(b.c[0] + c * x + s * z), Z(b.c[2] - s * x + c * z), [44, 44, 58]);
    }
  }
  const span = Math.max(1, max[1] - min[1]);
  for (const t of [...tris].sort((a, b) => a[1] - b[1])) {
    const p = [0, 1, 2].map((i) => [X(t[i * 3]), Z(t[i * 3 + 2])]);
    const f = Math.min(1, Math.max(0, (t[1] - min[1]) / (span * 0.6)));
    const kind = t[9] ? areas[t[9] - 1]?.kind : null;
    const c = kind === 'gate' ? [230, 150, 40] : kind === 'glass' ? [70, 130, 230] : [40 + 110 * f, 120 - 60 * f, 80 + 130 * f];
    const y0 = Math.max(0, Math.floor(Math.min(...p.map((q) => q[1])))), y1 = Math.min(h - 1, Math.ceil(Math.max(...p.map((q) => q[1]))));
    for (let y = y0; y <= y1; y++) {
      const xs = [];
      for (let i = 0; i < 3; i++) {
        const [ax, ay] = p[i], [bx, by] = p[(i + 1) % 3];
        if (ay <= y + 0.5 !== by <= y + 0.5) xs.push(ax + ((y + 0.5 - ay) / (by - ay)) * (bx - ax));
      }
      if (xs.length === 2) for (let x = Math.min(...xs); x < Math.max(...xs); x++) dot(x, y, c);
    }
    for (let i = 0; i < 3; i++) line(...p[i], ...p[(i + 1) % 3], c.map((v) => v * 0.72));
  }
  for (const c of level.covers) {
    disc(X(c.pos[0]), Z(c.pos[2]), 3, [250, 220, 60]);
    line(X(c.pos[0]), Z(c.pos[2]), X(c.pos[0] + c.dir[0] * 0.7), Z(c.pos[2] + c.dir[2] * 0.7), [250, 220, 60]);
  }
  for (const s of level.spawns) disc(X(s.pos[0]), Z(s.pos[2]), 5, [255, 255, 255]);
  for (const e of level.encounters) {
    const t = e.trigger, a = X(t.min[0]), b = X(t.max[0]), c = Z(t.min[2]), d = Z(t.max[2]);
    line(a, c, b, c, [200, 70, 70]); line(b, c, b, d, [200, 70, 70]); line(b, d, a, d, [200, 70, 70]); line(a, d, a, c, [200, 70, 70]);
  }
  disc(X(level.playerStart.pos[0]), Z(level.playerStart.pos[2]), 7, [40, 230, 255]);
  disc(X(level.exit.pos[0]), Z(level.exit.pos[2]), 7, [255, 60, 210]);

  const raw = Buffer.alloc(h * (w * 3 + 1));
  for (let y = 0; y < h; y++) px.copy(raw, y * (w * 3 + 1) + 1, y * w * 3, (y + 1) * w * 3);
  const crcT = Array.from({ length: 256 }, (_, n) => {
    let c = n;
    for (let i = 0; i < 8; i++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    return c >>> 0;
  });
  const chunk = (type, data) => {
    const b = Buffer.concat([Buffer.from(type), data]);
    let c = 0xffffffff;
    for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8);
    const o = Buffer.alloc(b.length + 8);
    o.writeUInt32BE(data.length, 0);
    b.copy(o, 4);
    o.writeUInt32BE((c ^ 0xffffffff) >>> 0, b.length + 4);
    return o;
  };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head[8] = 8; head[9] = 2;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', deflateSync(raw)), chunk('IEND', Buffer.alloc(0))]);
}
