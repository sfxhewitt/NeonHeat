/** Line drawings. Shapes carry meaning (a faction is a shape as well as a colour), so they are kept plain. */
import type { FactionId, LevelId, WeaponId } from '../core/contracts';

export type Mark = 'diamond' | 'triangle' | 'circle' | 'square' | 'cross';

const MARKS: Record<Mark, string> = {
  diamond: 'M8 1L15 8 8 15 1 8z',
  triangle: 'M8 1.6L15.2 14.2H.8z',
  circle: 'M8 1.4a6.6 6.6 0 1 1 0 13.2A6.6 6.6 0 0 1 8 1.4z',
  square: 'M2 2h12v12H2z',
  cross: 'M5.6 1h4.8v4.6H15v4.8h-4.6V15H5.6v-4.6H1V5.6h4.6z',
};
export const FACTION: Record<FactionId, { mark: Mark; colour: string }> = {
  rustmouth: { mark: 'triangle', colour: '#e6ff2b' },
  choir: { mark: 'circle', colour: '#ff2bd6' },
  kurogane: { mark: 'square', colour: '#ff3b4e' },
};
/** Who you fight where. */
export const LEVEL_FACTION: Record<LevelId, FactionId> = { lantern: 'rustmouth', choir: 'choir', tower: 'kurogane', helipad: 'kurogane', testroom: 'kurogane' };

export function markSvg(m: Mark, cls = ''): string {
  return `<svg class="sb-mark ${cls}" viewBox="0 0 16 16" aria-hidden="true"><path d="${MARKS[m]}"/></svg>`;
}

/**
 * The guns, muzzles to the left (towards the fight). `solid` is the silhouette, `cut` the lines let into it.
 * All on a 72 x 32 grid so they swap without jumping.
 */
const GUNS: Record<WeaponId, { solid: string; cut: string; front?: string }> = {
  twins: {
    solid: 'M30 1H63L65 3V9H64L69 22H60L56.5 13H54L53 17H46.5L45.5 12H34L32 9H28V3Z',
    front: 'M4 10H37L39 12V18H38L43 31H34L30.5 22H28L27 26H20.5L19.5 21H8L6 18H2V12Z',
    cut: 'M38 5H50M57.6 3.4V6.6M60.4 3.4V6.6M12 14H24M31.6 12.4V15.6M34.4 12.4V15.6',
  },
  hornet: {
    solid: 'M2 10H15V7.4H24L27 5H43V2.6H48V5H57L59 8H70V20H66.4V12.4H60L62 24.6H54.4L51.6 16.4H42.6L44 29.6H35.4L33.4 16.4H20L17.6 13.8H2Z',
    cut: 'M20 10.6H31M35 10.6H37M40 10.6H42M45 10.6H54M46.6 16.6L45.6 20.4H50.6',
  },
  loudhailer: {
    solid: 'M2 3.4L13 8H44L47.6 6H56L70 13V22.4L55 17.6 52 19.6 54 27H46.6L44.4 18.6H37.4V21H20.6V18.6H16L13 17.2 2 21.8Z',
    cut: 'M7.6 8.6V16.6M16 12.4H41M24 18.8V16M28 18.8V16M32 18.8V16M47 12H53',
  },
  longshot: {
    solid: 'M1 11H40V9.4H29.4V4.8H47.6V9.4H45V11H56L70 14.6V22.4L57.4 18.4 54 20 56 28H48.6L46.4 19.6H40L38 23.4H32.4L31 19H22.8L20.4 27.4H16.6L18.6 19H12.6V17.4H1V15.4H30V13.4H1Z',
    cut: 'M32.6 7.1H44.4M34 15.2H42M45 15.2H53',
  },
  shunt: {
    solid: 'M4 4.6H8.4V7H26.6L30 4.4H45.4L49.4 8H56L70 12.6V21.6L57 18 53.4 19.8 55.6 28H48L45.4 21.4 43 23.6H31.4L27 20H8.4V22.4H4Z',
    cut: 'M12 10.6H24M12 16.4H24M37.6 8.6A5.4 5.4 0 1 1 37.5 8.6ZM37.6 11.8V16.2M35.4 14H39.8',
  },
};
export const WEAPON_ORDER: readonly WeaponId[] = ['twins', 'hornet', 'loudhailer', 'longshot', 'shunt'];

export function gunSvg(id: WeaponId, cls = ''): string {
  const g = GUNS[id];
  return `<svg class="sb-gun__svg ${cls}" viewBox="0 0 72 32" aria-hidden="true">${g.front ? `<mask id="sbGap"><path fill="#fff" d="M-9 -9H90V50H-9Z"/><path d="${g.front}" stroke="#000" stroke-width="3.6"/></mask><path class="solid" d="${g.solid}" mask="url(#sbGap)"/><path class="solid" d="${g.front}"/>` : `<path class="solid" d="${g.solid}"/>`}<path class="cut" d="${g.cut}"/></svg>`;
}

/** What each chip does, as a small diagram. 48 x 48, lines only. Unknown ids get the plain chip. */
const CHIPS: Record<string, string> = {
  // A long, wound fuse with its spark.
  burn: 'M6 40H34A7 7 0 0 0 34 26H16A7 7 0 0 1 16 12H36M42 6V10M42 14V18M37 12H38M46 12H47',
  // A body leaving at speed.
  force: 'M30 12L44 24 30 36M4 24H36M4 15H20M4 33H20',
  // Plates over plates.
  plate: 'M24 5L41 13V25C41 34 33 40 24 44C15 40 7 34 7 25V13ZM24 13V36M14 18L24 13 34 18',
  // Two rounds in the time of one.
  hands: 'M8 34L20 24 8 14M20 34L32 24 20 14M32 34L44 24 32 14',
  // Goes down, comes back as charge.
  rebound: 'M8 8L22 36 40 14M40 14V26M40 14H28M4 42H44',
  // A long low arc.
  wings: 'M4 38C12 12 36 12 44 38M44 38L42 28M44 38L34 35M4 44H16M20 44H28M32 44H44',
  // Deep stacks of rounds.
  mags: 'M9 42V14L13 8 17 14V42ZM20 42V14L24 8 28 14V42ZM31 42V14L35 8 39 14V42ZM9 34H39',
  // Past the ear.
  nerves: 'M4 14H30M30 14L24 9M30 14L24 19M40 14H44M31 28A9 9 0 1 0 31 28.1M22 37V44',
};
export function chipGlyph(id: string): string {
  return CHIPS[id] ?? 'M24 8L40 24 24 40 8 24ZM24 18L30 24 24 30 18 24Z';
}

export const ICON = {
  back: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 4L7 12l8 8"/></svg>',
  lock: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 11h14v10H5zM8 11V7.5a4 4 0 0 1 8 0V11M12 15v2.5"/></svg>',
  share: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V3M8 6.6L12 2.6l4 4M7 10H5v11h14V10h-2"/></svg>',
  close: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
};
