/** The armoury's shipped files: every gun and prop the game asks for is there, sits where its table says, and fits its budget. */
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { Box3, Vector3, type Mesh, type Object3D } from 'three';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { beforeAll, describe, expect, it } from 'vitest';
import type { LevelData, PropDef, Vec3Tuple } from '../../../apps/slowburn/src/core/contracts';

const DIR = new URL('../../../apps/slowburn/public/assets/', import.meta.url).pathname;
const GUNS = ['twins', 'hornet', 'loudhailer', 'longshot', 'shunt', 'enemy_smg', 'enemy_shotgun', 'enemy_rifle', 'enemy_cannon', 'enemy_pistol'];
const PIECES = ['plank_a', 'plank_b', 'plank_c', 'plastic_a', 'plastic_b', 'metal_a', 'metal_b', 'stone_a', 'stone_b', 'stone_c', 'stone_d', 'card_a', 'card_b'];
interface GunInfo {
  muzzle: Vec3Tuple;
  eject: Vec3Tuple;
  support: Vec3Tuple;
  mag: Vec3Tuple;
  length: number;
}

const json = <T>(p: string): T => JSON.parse(readFileSync(DIR + p, 'utf8')) as T;
async function scene(p: string): Promise<Object3D> {
  const b = readFileSync(DIR + p);
  const g = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).parseAsync(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer, '');
  g.scene.updateMatrixWorld(true);
  return g.scene;
}
const triangles = (o: Object3D): number => {
  let n = 0;
  o.traverse((c) => {
    const g = (c as Mesh).geometry;
    if (g) n += (g.index?.count ?? 0) / 3;
  });
  return n;
};
const kilobytes = (dir: string): number => readdirSync(DIR + dir).reduce((n, f) => n + statSync(`${DIR}${dir}/${f}`).size, 0) / 1024;

let guns: Object3D;
let props: Object3D;
const info = json<Record<string, GunInfo>>('weapons/weapons.json');
const defs = json<Record<string, PropDef>>('props/props.json');
beforeAll(async () => {
  guns = await scene('weapons/weapons.glb');
  props = await scene('props/props.glb');
});

describe('guns', () => {
  it.each(GUNS)('%s: barrel along +Z from the grip, marks on the gun, at most 3000 triangles', (id) => {
    const o = guns.getObjectByName(`wpn_${id}`)!;
    const d = info[`wpn_${id}`]!;
    const box = new Box3().setFromObject(o, true);
    expect(triangles(o)).toBeLessThanOrEqual(3000);
    expect(box.max.z - box.min.z).toBeCloseTo(d.length, 2);
    expect(d.muzzle[2] - box.max.z).toBeGreaterThan(-0.002);
    expect(d.muzzle[2] - box.max.z).toBeLessThan(0.015);
    expect(Math.abs(d.muzzle[0])).toBeLessThan(0.003);
    expect(d.eject[0]).toBeLessThan(0); // brass goes out to the right, away from the Runner's face
    const near = box.clone().expandByScalar(0.03);
    for (const p of [d.support, d.eject, d.mag]) expect(near.containsPoint(new Vector3(...p))).toBe(true);
    expect(near.containsPoint(new Vector3())).toBe(true);
  });
});

describe('props', () => {
  it('match their table: size, centre, shape', () => {
    for (const [type, d] of Object.entries(defs)) {
      const o = props.getObjectByName(d.mesh);
      expect(o, type).toBeDefined();
      const box = new Box3().setFromObject(o!, true);
      const s = box.getSize(new Vector3()).multiplyScalar(0.5);
      if (d.shape === 'cylinder') s.x = s.z = Math.max(s.x, s.z);
      expect(box.getCenter(new Vector3()).length(), `${type} is off centre`).toBeLessThan(0.003);
      expect(s.distanceTo(new Vector3(...d.half)), `${type} box`).toBeLessThan(0.003);
      expect(d.mass, type).toBeGreaterThan(0);
      expect(triangles(o!), type).toBeLessThanOrEqual(1200);
    }
  });
  it('include everything the exported levels put down', () => {
    const dir = `${DIR}levels/`;
    for (const l of existsSync(dir) ? readdirSync(dir) : []) {
      const f = `${dir}${l}/level.json`;
      if (!existsSync(f)) continue;
      const missing = new Set((JSON.parse(readFileSync(f, 'utf8')) as LevelData).props.map((p) => p.type).filter((t) => !defs[t]));
      expect([...missing], l).toEqual([]);
    }
  });
  it('come with break pieces', () => {
    for (const p of PIECES) expect(props.getObjectByName(`piece_${p}`), p).toBeDefined();
  });
});

it('stays inside the download budget', () => {
  expect(kilobytes('weapons')).toBeLessThan(1.6 * 1024);
  expect(kilobytes('props')).toBeLessThan(2.2 * 1024);
});
