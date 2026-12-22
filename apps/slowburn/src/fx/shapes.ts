/** Base geometry for the pooled layers. */
import { BufferAttribute, BufferGeometry } from 'three';

const geo = (attrs: Record<string, [number[], number]>, index: number[]): BufferGeometry => {
  const g = new BufferGeometry();
  for (const [k, [a, n]] of Object.entries(attrs)) g.setAttribute(k, new BufferAttribute(new Float32Array(a), n));
  g.setIndex(index);
  return g;
};

/** corner = -1..1 both ways. */
export const quad = (): BufferGeometry => geo({ corner: [[-1, -1, 1, -1, 1, 1, -1, 1], 2] }, [0, 1, 2, 0, 2, 3]);

/** corner.x = 0..1 from tail to head, corner.y = -1..1 across. */
export const ribbon = (n = 1): BufferGeometry => {
  const p: number[] = [];
  const ix: number[] = [];
  for (let i = 0; i <= n; i++) {
    p.push(i / n, -1, i / n, 1);
    if (i < n) ix.push(i * 2, i * 2 + 2, i * 2 + 1, i * 2 + 1, i * 2 + 2, i * 2 + 3);
  }
  return geo({ corner: [p, 2] }, ix);
};

/**
 * A closed eight-sided drum the vertex shader turns into chips, planks, plates, card or cartridge cases.
 * peg.x = angle 0..1, peg.y = ring 0..RINGS-1 (0 and the last are the caps), peg.z = 1 on the rim of a cap, 0 at its centre.
 */
export const RINGS = 5;
export const drum = (sides = 8): BufferGeometry => {
  const p: number[] = [];
  const ix: number[] = [];
  for (let r = 0; r < RINGS; r++) for (let s = 0; s < sides; s++) p.push(s / sides, r, 1);
  for (let r = 0; r + 1 < RINGS; r++) {
    for (let s = 0; s < sides; s++) {
      const a = r * sides + s, b = r * sides + ((s + 1) % sides), c = a + sides, d = b + sides;
      ix.push(a, b, c, b, d, c);
    }
  }
  const lo = p.length / 3;
  p.push(0, 0, 0, 0, RINGS - 1, 0);
  const top = (RINGS - 1) * sides;
  for (let s = 0; s < sides; s++) {
    ix.push(lo, (s + 1) % sides, s);
    ix.push(lo + 1, top + s, top + ((s + 1) % sides));
  }
  return geo({ peg: [p, 3] }, ix);
};
