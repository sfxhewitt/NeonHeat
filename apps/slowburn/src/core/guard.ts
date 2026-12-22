/**
 * Remembers how far a start or a session got, so that a phone which gave up on us starts lighter the next time instead of
 * giving up again. A page that is closed or left says so; one that the browser kills cannot, and that is how we know.
 */
import type { Tier } from './contracts';

const KEY = 'slowburn.run';
const ORDER: readonly Tier[] = ['low', 'mid', 'high', 'max'];
/** Every build gets a fresh chance: what killed the last one may be fixed. */
const BUILD = /[\w-]+\.\w+$/.exec(import.meta.url)?.[0] ?? 'dev';

interface Note {
  build: string;
  /** How far it got; empty when it ended properly. */
  step: string;
  tier: Tier;
  /** Never start above this again (until the next build). */
  cap: Tier | null;
  /** Starts in a row that died. */
  deaths: number;
}
export interface Past {
  /** Where the last run died, or null if it did not. */
  died: string | null;
  tier: Tier | null;
  cap: Tier | null;
  deaths: number;
}

let note: Note = { build: BUILD, step: '', tier: 'mid', cap: null, deaths: 0 };
const store = (): void => {
  try {
    localStorage.setItem(KEY, JSON.stringify(note));
  } catch {
    /* private browsing: nothing to remember with */
  }
};

export const lower = (t: Tier): Tier => ORDER[Math.max(0, ORDER.indexOf(t) - 1)]!;
export const capped = (t: Tier, cap: Tier | null): Tier => (cap && ORDER.indexOf(t) > ORDER.indexOf(cap) ? cap : t);

/** What happened last time. Call once, before anything heavy. */
export function openRun(): Past {
  let old: Partial<Note> = {};
  try {
    old = JSON.parse(localStorage.getItem(KEY) ?? '{}') as Partial<Note>;
  } catch {
    /* unreadable: start clean */
  }
  const same = old.build === BUILD;
  const died = same && old.step ? old.step : null;
  const tier = same && old.tier && ORDER.includes(old.tier) ? old.tier : null;
  let cap = same && old.cap && ORDER.includes(old.cap) ? old.cap : null;
  if (died && tier) cap = lower(capped(tier, cap));
  note = { build: BUILD, step: 'start', tier: tier ?? 'mid', cap, deaths: died ? (old.deaths ?? 0) + 1 : same ? old.deaths ?? 0 : 0 };
  store();
  const away = (): void => {
    if (!note.step) return;
    resting = note.step;
    note.step = '';
    store();
  };
  const back = (): void => {
    if (!resting) return;
    note.step = resting;
    resting = '';
    store();
  };
  addEventListener('pagehide', away);
  addEventListener('pageshow', back);
  document.addEventListener('visibilitychange', () => (document.hidden ? away() : back()));
  return { died, tier, cap, deaths: note.deaths };
}
let resting = '';

/** Where start-up or play has got to: for the next run, for tests and for bug reports from real phones. */
export function mark(step: string): void {
  (globalThis as { __boot?: string }).__boot = step;
  if (resting) resting = step;
  else if (note.step) {
    note.step = step;
    store();
  }
}
export function runTier(t: Tier): void {
  note.tier = t;
  store();
}
/** It has been running well for a while: earlier deaths no longer count. */
export function settled(): void {
  if (!note.deaths) return;
  note.deaths = 0;
  store();
}
/** The graphics went and did not come back: lighter next time. */
export function gaveUp(): void {
  note.cap = lower(note.tier);
  note.step = '';
  resting = '';
  store();
}
