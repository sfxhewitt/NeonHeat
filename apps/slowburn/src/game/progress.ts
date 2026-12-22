/** What the player keeps between sessions: unlocked levels, best scores, chip upgrades, guns. */
import upgradesJson from '../../content/upgrades.json';
import type { LevelId, UpgradeCard, WeaponId } from '../core/contracts';
import type { Rng } from '../core/math';

/** The story in order. Trimmed at start-up to the levels this build really has. */
export const STORY: LevelId[] = ['lantern', 'choir', 'tower', 'helipad'];
export function setStory(ids: readonly LevelId[]): void {
  if (ids.length > 0) STORY.splice(0, STORY.length, ...ids);
}
const KEY = 'neonheat.slowburn.save.v1';

export interface SaveData {
  v: 1;
  level: LevelId;
  unlocked: LevelId[];
  best: Partial<Record<LevelId, number>>;
  bestWave: number;
  upgrades: Record<string, number>;
  guns: WeaponId[];
  finished: boolean;
}

const fresh = (): SaveData => ({ v: 1, level: 'lantern', unlocked: ['lantern'], best: {}, bestWave: 0, upgrades: {}, guns: ['twins'], finished: false });

export class Progress {
  data: SaveData = fresh();
  constructor() {
    try {
      const raw = localStorage.getItem(KEY);
      if (raw) {
        const d = JSON.parse(raw) as SaveData;
        if (d && d.v === 1 && Array.isArray(d.unlocked)) this.data = { ...fresh(), ...d };
        // A save from a build with more levels than this one.
        this.data.unlocked = this.data.unlocked.filter((l) => STORY.includes(l));
        if (!STORY.includes(this.data.level)) this.data.level = this.data.unlocked[this.data.unlocked.length - 1] ?? 'lantern';
      }
    } catch {
      /* private mode or a damaged save: start fresh */
    }
  }
  save(): void {
    try {
      localStorage.setItem(KEY, JSON.stringify(this.data));
    } catch {
      /* storage full or blocked: play on without saving */
    }
  }
  get started(): boolean {
    return this.data.level !== 'lantern' || Object.keys(this.data.upgrades).length > 0 || this.data.finished;
  }
  reset(): void {
    const { best, bestWave } = this.data;
    this.data = { ...fresh(), best, bestWave };
    this.save();
  }
  has(id: string): number {
    return this.data.upgrades[id] ?? 0;
  }
  /** Three different upgrades that still have room. */
  offer(rng: Rng): UpgradeCard[] {
    const open = upgradesJson.filter((u) => this.has(u.id) < u.max);
    const out: UpgradeCard[] = [];
    while (out.length < 3 && open.length > 0) {
      const u = open.splice(rng.int(open.length), 1)[0]!;
      out.push({ id: u.id, name: u.name, text: u.text, level: this.has(u.id), max: u.max });
    }
    return out;
  }
  take(id: string): void {
    this.data.upgrades[id] = this.has(id) + 1;
    this.save();
  }
  complete(level: LevelId, score: number): LevelId | null {
    this.data.best[level] = Math.max(this.data.best[level] ?? 0, score);
    const i = STORY.indexOf(level);
    const next = STORY[i + 1] ?? null;
    if (next) {
      if (!this.data.unlocked.includes(next)) this.data.unlocked.push(next);
      this.data.level = next;
    } else if (level === 'helipad') this.data.finished = true;
    this.save();
    return next;
  }
}
