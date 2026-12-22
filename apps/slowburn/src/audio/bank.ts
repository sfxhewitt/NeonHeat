/** Fetches sprites, decodes them and cuts them into clips. Works before the first gesture: decoding needs no live context. */
import { RATE, type AudioIndex, type Clip, type PackInfo, type Score } from './types';

/** Where the sync click really is in this decoder's output: the first thing louder than 0.3, then the top of it. */
export function findClick(x: Float32Array, expected: number): number {
  const end = Math.min(x.length - 48, expected * 3);
  for (let i = 0; i < end; i++) {
    if (Math.abs(x[i]!) <= 0.3) continue;
    let at = i;
    for (let k = i; k < i + 48; k++) if (Math.abs(x[k]!) > Math.abs(x[at]!)) at = k;
    return at;
  }
  return expected;
}

/** Cuts a decoded sprite. Every clip is copied so the sprite itself can be let go. */
export function clipsOf(info: PackInfo, data: readonly Float32Array[], click: number): Map<string, Clip[]> {
  const shift = click - info.marker;
  const out = new Map<string, Clip[]>();
  for (const [name, takes] of Object.entries(info.clips)) {
    out.set(name, takes.map(([start, length]) => data.map((ch) => {
      const a = Math.max(0, start + shift);
      const y = new Float32Array(length);
      y.set(ch.subarray(a, Math.min(ch.length, a + length)));
      // Two milliseconds of fade at the very end hides whatever the codec left there.
      for (let i = 0; i < 96 && i < length; i++) y[length - 1 - i] = y[length - 1 - i]! * (i / 96);
      return y;
    })));
  }
  return out;
}

export type Progress = (fraction: number) => void;

export class Bank {
  index: AudioIndex | null = null;
  /** Ready to play: takes per name. */
  readonly buffers = new Map<string, AudioBuffer[]>();
  /** Raw clips of music sprites, kept only until their track is assembled. */
  private readonly packs = new Map<string, Promise<Map<string, Clip[]>>>();
  private readonly loaded = new Set<string>();
  private readonly pending = new Map<string, Promise<void>>();
  private indexing: Promise<AudioIndex> | null = null;
  /** Resolves at the first touch. */
  private touch: () => void = () => undefined;
  private readonly touched = new Promise<void>((r) => (this.touch = r));

  constructor(private readonly base: string) {}

  awake(): void {
    this.touch();
  }

  private async get(file: string, onBytes?: (n: number) => void): Promise<ArrayBuffer> {
    const r = await fetch(this.base + file);
    if (!r.ok || (r.headers.get('content-type') ?? '').startsWith('text/html')) throw new Error(`Missing audio: ${file}`);
    if (!r.body || !onBytes) {
      const b = await r.arrayBuffer();
      onBytes?.(b.byteLength);
      return b;
    }
    const parts: Uint8Array[] = [];
    let n = 0;
    const reader = r.body.getReader();
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parts.push(value);
      n += value.byteLength;
      onBytes(value.byteLength);
    }
    const all = new Uint8Array(n);
    let o = 0;
    for (const p of parts) {
      all.set(p, o);
      o += p.byteLength;
    }
    return all.buffer;
  }

  open(): Promise<AudioIndex> {
    this.indexing ??= fetch(`${this.base}index.json`).then(async (r) => {
      if (!r.ok || (r.headers.get('content-type') ?? '').startsWith('text/html')) throw new Error('Missing audio index');
      this.index = (await r.json()) as AudioIndex;
      return this.index;
    });
    this.indexing.catch(() => (this.indexing = null));
    return this.indexing;
  }

  async score(id: string): Promise<Score> {
    const ix = await this.open();
    const r = await fetch(this.base + ix.scores[id]!);
    if (!r.ok) throw new Error(`Missing score: ${id}`);
    return (await r.json()) as Score;
  }

  /** Decoding at a fixed rate keeps every position in the index exact, whatever the phone's output runs at. */
  private async decode(info: PackInfo, onBytes?: (n: number) => void): Promise<Map<string, Clip[]>> {
    const bytes = await this.get(info.file, onBytes);
    // Phones may leave a decode hanging until the first touch, so whatever has not answered by then is asked again.
    const go = (): Promise<AudioBuffer> => new OfflineAudioContext(1, 1, RATE).decodeAudioData(bytes.slice(0));
    let done = false;
    const first = go().finally(() => (done = true));
    const buf = await Promise.race([first, this.touched.then(() => (done ? first : go()))]);
    const data = Array.from({ length: Math.min(info.channels, buf.numberOfChannels) }, (_, c) => buf.getChannelData(c));
    return clipsOf(info, data, findClick(data[0]!, info.marker));
  }

  /** Raw clips (for the assembler). */
  clips(pack: string, onBytes?: (n: number) => void): Promise<Map<string, Clip[]>> {
    let p = this.packs.get(pack);
    if (!p) {
      p = this.open().then((ix) => {
        const info = ix.packs[pack];
        if (!info) throw new Error(`Unknown audio pack: ${pack}`);
        return this.decode(info, onBytes);
      });
      p.catch(() => this.packs.delete(pack));
      this.packs.set(pack, p);
    } else onBytes?.(this.index?.packs[pack]?.bytes ?? 0);
    return p;
  }
  release(pack: string): void {
    this.packs.delete(pack);
  }

  /** Effects: decoded, cut and turned into buffers. Safe to call again. */
  effects(pack: string, onBytes?: (n: number) => void): Promise<void> {
    const known = this.pending.get(pack);
    if (known) {
      onBytes?.(this.index?.packs[pack]?.bytes ?? 0);
      return known;
    }
    const p = this.clips(pack, onBytes).then((map) => {
      for (const [name, takes] of map) {
        const list = this.buffers.get(name) ?? [];
        for (const c of takes) list.push(toBuffer(c));
        this.buffers.set(name, list);
      }
      this.loaded.add(pack);
      this.packs.delete(pack);
    });
    p.catch(() => this.pending.delete(pack));
    this.pending.set(pack, p);
    return p;
  }

  has(name: string): boolean {
    return this.buffers.has(name);
  }
  get loadedPacks(): ReadonlySet<string> {
    return this.loaded;
  }
}

export function toBuffer(clip: Clip): AudioBuffer {
  const b = new AudioBuffer({ length: Math.max(1, clip[0]!.length), numberOfChannels: clip.length, sampleRate: RATE });
  clip.forEach((c, i) => b.copyToChannel(c as Float32Array<ArrayBuffer>, i));
  return b;
}
