/** What tools/audio/build.py writes and the runtime reads. Positions and lengths are samples at 48 kHz. */
export const RATE = 48000;

export interface PackInfo {
  file: string;
  bytes: number;
  channels: 1 | 2;
  /** Sample position of the sync click in a perfect decode. Decoders pad AAC differently; the click tells us by how much. */
  marker: number;
  /** name -> takes: [start, length] */
  clips: Record<string, [number, number][]>;
}
export interface AudioIndex {
  v: number;
  rate: number;
  packs: Record<string, PackInfo>;
  /** Packs each level needs, in download order. */
  levels: Record<string, string[]>;
  /** Track name -> score file. */
  scores: Record<string, string>;
  loops: string[];
  /** Fetched in the background once a level is running: more takes, rarer foes. */
  later: string[];
  /** Loudest 50 ms of each clip, K-weighted: how loud it was built to feel. */
  loud: Record<string, number>;
}

export type StemIndex = 0 | 1 | 2;
export interface ScoreLayer {
  name: string;
  stem: StemIndex;
  gain: number;
  /** 0..1 how far the sidechain pulls this layer down under a kick. */
  duck?: number;
  /** Fade after a note is cut to length, samples. */
  rel: number;
  /** Low-pass automation [bar, Hz]. */
  lp?: [number, number][];
  /** Gain automation [bar, gain]. */
  auto?: [number, number][];
  /** One entry per event. */
  c: number[]; // clip index
  p: number[]; // position, in 8 samples, counted from the previous event
  g: number[]; // gain x 200
  n?: number[]; // pan x 10
  l?: number[]; // length in 32 samples, 0 = whole clip
  s?: number[]; // semitones
  o?: number[]; // start offset in the clip, in 32 samples
}
export interface Score {
  id: string;
  bpm: number;
  /** Samples per sixteenth note: everything sits on this grid. */
  step: number;
  bars: number;
  length: number;
  clips: { name: string; pack: string }[];
  layers: ScoreLayer[];
  /** Sidechain triggers: position, strength x 100. */
  kicks: number[];
  release: number;
  /** What the lights follow: position, strength x 100, sorted by position. */
  pulses: number[];
  sections: [number, string][];
  /** Limiter ceiling, linear. */
  ceiling: number;
}

/** One or two channels of samples. */
export type Clip = Float32Array[];
export const STEMS = ['bed', 'drive', 'peak'] as const;
export type StemName = (typeof STEMS)[number];
