/** Front desk for the mixing worker, with a main-thread fallback for the few browsers (and tests) that have none. */
import { assemble } from './assemble';
import type { Done, Job } from './mixer.worker';
import { impulse, type RoomDef } from './reverb';
import type { Clip, Score } from './types';

type Ask = Extract<Job, { kind: 'mix' }> extends infer M ? Omit<M & object, 'id'> | Omit<Extract<Job, { kind: 'room' }>, 'id'> : never;

let worker: Worker | null = null;
let broken = typeof Worker === 'undefined';
let next = 1;
const waiting = new Map<number, { resolve(d: Float32Array[]): void; reject(e: Error): void }>();

function hire(): Worker | null {
  if (worker || broken) return worker;
  try {
    worker = new Worker(new URL('./mixer.worker.ts', import.meta.url), { type: 'module', name: 'slowburn-mixer' });
    worker.onmessage = (e: MessageEvent<Done>) => {
      const w = waiting.get(e.data.id);
      waiting.delete(e.data.id);
      if (e.data.ok) w?.resolve(e.data.data);
      else w?.reject(new Error(e.data.error));
    };
    worker.onerror = (e) => {
      // It never started (blocked, or an old browser): everyone waiting gets served on the main thread instead.
      e.preventDefault();
      broken = true;
      worker = null;
      for (const w of waiting.values()) w.reject(new Error('mixing worker failed'));
      waiting.clear();
    };
  } catch {
    broken = true;
  }
  return worker;
}
function ask(job: Ask, transfer: Transferable[]): Promise<Float32Array[]> | null {
  const w = hire();
  if (!w) return null;
  const id = next++;
  return new Promise((resolve, reject) => {
    waiting.set(id, { resolve, reject });
    w.postMessage({ ...job, id }, transfer);
  });
}

/** A turn for everybody else. */
export const pause = (): Promise<void> => new Promise((r) => setTimeout(r, 0));

/** Six channels; an unused stem comes back as two empty ones. Clips are copied, never taken: tracks share some of them. */
export async function mix(score: Score, clips: (Clip | null)[]): Promise<Float32Array[]> {
  try {
    const p = ask({ kind: 'mix', score, clips } as Ask, []);
    if (p) return await p;
  } catch {
    /* fall through to doing it here */
  }
  const used = [0, 1, 2].map((i) => score.layers.some((l) => l.stem === i));
  const out = used.flatMap((u) => [new Float32Array(u ? score.length : 0), new Float32Array(u ? score.length : 0)]);
  const spare = new Float32Array(used.every(Boolean) ? 0 : score.length);
  let last = performance.now();
  await assemble(score, (i) => clips[i] ?? null, out.map((c) => (c.length ? c : spare)), async () => {
    if (performance.now() - last < 6) return;
    await pause();
    last = performance.now();
  });
  return out;
}

const rooms = new Map<string, Promise<[Float32Array, Float32Array]>>();
const grown = new Map<string, [Float32Array, Float32Array]>();
/** Ask for a reverb ahead of time. */
export function growRoom(name: string, def: RoomDef, rate: number): Promise<[Float32Array, Float32Array]> {
  const key = `${name}@${rate}`;
  let p = rooms.get(key);
  if (!p) {
    const seed = name.length * 131 + 7;
    p = (ask({ kind: 'room', def, rate, seed } as Ask, []) ?? Promise.reject(new Error('no worker'))).catch(() => impulse(def, rate, seed)).then((d) => {
      const r = d as [Float32Array, Float32Array];
      grown.set(key, r);
      return r;
    });
    rooms.set(key, p);
  }
  return p;
}
/** The reverb if it is ready now. */
export const roomNow = (name: string, rate: number): [Float32Array, Float32Array] | null => grown.get(`${name}@${rate}`) ?? null;
