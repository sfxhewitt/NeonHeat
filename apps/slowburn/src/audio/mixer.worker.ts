/** Mixes tracks and grows reverbs away from the main thread. One job at a time, in the order asked. */
import { assemble } from './assemble';
import { impulse, type RoomDef } from './reverb';
import type { Clip, Score } from './types';

export type Job =
  | { id: number; kind: 'mix'; score: Score; clips: (Clip | null)[] }
  | { id: number; kind: 'room'; def: RoomDef; rate: number; seed: number };
export type Done = { id: number; ok: true; data: Float32Array[] } | { id: number; ok: false; error: string };

const port = self as unknown as { onmessage: ((e: MessageEvent<Job>) => void) | null; postMessage(m: Done, transfer: Transferable[]): void };
let queue: Promise<void> = Promise.resolve();

async function run(job: Job): Promise<void> {
  try {
    let data: Float32Array[];
    if (job.kind === 'room') data = impulse(job.def, job.rate, job.seed);
    else {
      const { score, clips } = job;
      const used = [0, 1, 2].map((i) => score.layers.some((l) => l.stem === i));
      // An empty stem costs nothing: its two channels share one scratch line and are sent back empty.
      const out = used.flatMap((u) => [new Float32Array(u ? score.length : 0), new Float32Array(u ? score.length : 0)]);
      const spare = used.every(Boolean) ? null : new Float32Array(score.length);
      await assemble(score, (i) => clips[i] ?? null, out.map((c) => (c.length ? c : spare!)));
      data = out;
    }
    port.postMessage({ id: job.id, ok: true, data }, data.map((d) => d.buffer as ArrayBuffer));
  } catch (e) {
    port.postMessage({ id: job.id, ok: false, error: String(e) }, []);
  }
}
port.onmessage = (e) => {
  const job = e.data;
  queue = queue.then(() => run(job));
};
