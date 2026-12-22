/**
 * The wordmark. NEON HEAT is the original game's logotype (same paths: neon-tube NEON over a solid, chevron-crowned HEAT).
 * SLOWBURN is drawn for this game: one thin line of light on a wide grid, lit by a fuse that arrives from the left edge of
 * the screen. The same letters make the result grades.
 */

/** NEON: open strokes on a 40 x 60 grid. */
const NEON = ['M0 60V0L40 60V0', 'M40 0H0V60H40M0 30H28', 'M10 0H30L40 10V50L30 60H10L0 50V10Z', 'M0 60V0L40 60V0'];
/** HEAT: solid blocks 100 high, with their widths. */
const HEAT: readonly (readonly [string, number])[] = [
  ['M0 0H19V40H43V0H62V100H43V59H19V100H0Z', 62],
  ['M12 0H58V19H19V40H50V59H19V81H58V100H0V12Z', 58],
  ['M0 100L31 0H45L76 100H56L38 40L20 100ZM25 100L38 60L51 100H43L38 84L33 100Z', 76],
  ['M0 0H62V19H40.5V100H21.5V19H0Z', 62],
];

/** Wide single-line capitals on a 54 x 40 grid with cut corners. */
const LINE: Record<string, string> = {
  S: 'M54 0H9L0 9V12L8 20H46L54 28V31L45 40H0',
  L: 'M0 0V31L9 40H50',
  O: 'M9 0H45L54 9V31L45 40H9L0 31V9Z',
  W: 'M0 0V31L9 40H18L27 31V12M27 31L36 40H45L54 31V0',
  B: 'M0 20H46L53 13V8L45 0H0V40H46L54 32V27L46 20',
  U: 'M0 0V31L9 40H45L54 31V0',
  R: 'M0 40V0H45L54 9V14L46 22H0M31 22L54 40',
  N: 'M0 40V0L54 40V0',
};
/** Tall ones for the grades, on NEON's 48 x 60 grid. The A is HEAT's: a chevron inside a chevron. */
const GRADE: Record<string, string> = {
  S: 'M46 0H12L2 10V20L12 30H36L46 40V50L36 60H2',
  A: 'M0 60L20 0H28L48 60M13.4 60L24 28L34.6 60',
  B: 'M2 30H33L42 22V9L33 0H2V60H35L46 50V39L36 30',
  C: 'M46 0H12L2 10V50L12 60H46',
  D: 'M2 0H32L46 14V46L32 60H2Z',
};

const ADVANCE = 76;
export const WORD = 'SLOWBURN';
export const WORD_WIDTH = ADVANCE * (WORD.length - 1) + 54;

/** The word as separate letters, so each can catch as the fuse passes. */
function wordPaths(cls: string): string {
  let s = '';
  for (let i = 0; i < WORD.length; i++) s += `<path class="${cls}" style="--i:${i}" d="${LINE[WORD[i]!]!}" transform="translate(${i * ADVANCE} 0)"/>`;
  return s;
}

export function slowburnSvg(): string {
  // Two copies: the cold tube, and the lit one that a sliding window uncovers.
  const box = `viewBox="-14 -14 ${WORD_WIDTH + 28} 68"`;
  return `<div class="sb-word" role="img" aria-label="Slowburn">
    <div class="sb-word__win is-cold"><div class="sb-word__slide"><svg class="sb-word__cold" ${box} aria-hidden="true">${wordPaths('t')}</svg></div></div>
    <svg class="sb-word__room" ${box} aria-hidden="true"></svg>
    <div class="sb-word__win is-lit"><div class="sb-word__slide"><svg class="sb-word__lit" ${box} aria-hidden="true">
      <g class="halo">${wordPaths('t')}</g><g class="core">${wordPaths('t')}</g></svg></div></div>
    <i class="sb-word__front"></i>
  </div>`;
}

export function neonHeatSvg(): string {
  let neon = '';
  NEON.forEach((d, i) => (neon += `<path d="${d}" transform="translate(${i * 56} 0)"/>`));
  let heat = '';
  let x = 0;
  HEAT.forEach(([d, w], i) => {
    heat += `<path d="${d}" transform="translate(${x} 0)"/>`;
    x += w + (i === 2 ? 4 : 12); // the A's feet leave room for the T
  });
  return `<svg class="sb-nh" viewBox="-6 -6 306 190" role="img" aria-label="Neon Heat">
    <defs>
      <linearGradient id="sbHeat" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#ff2bd6"/><stop offset=".45" stop-color="#ff3b6b"/><stop offset=".8" stop-color="#ff9a3c"/><stop offset="1" stop-color="#ffd23b"/></linearGradient>
      <linearGradient id="sbTube" x1="0" x2="1"><stop offset="0" stop-color="#7ff8ff"/><stop offset="1" stop-color="#21f0ff"/></linearGradient>
      <filter id="sbGlow" x="-20%" y="-30%" width="140%" height="160%"><feGaussianBlur stdDeviation="3.4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
      <filter id="sbSoft" x="-20%" y="-30%" width="140%" height="160%"><feGaussianBlur stdDeviation="6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    </defs>
    <g transform="translate(24 4) scale(.78)" filter="url(#sbGlow)">
      <g fill="none" stroke="url(#sbTube)" stroke-width="7" stroke-linecap="square">${neon}</g>
      <g fill="none" stroke="#e8feff" stroke-width="2.2" stroke-linecap="square">${neon}</g>
    </g>
    <g transform="translate(20 72) skewX(-10)">
      <g fill="#05060e" transform="translate(4 5)" opacity=".85">${heat}</g>
      <g fill="url(#sbHeat)" filter="url(#sbSoft)">${heat}</g>
    </g>
  </svg>`;
}

/** A result grade: one of the line letters, drawn by light. */
export function gradeSvg(g: string): string {
  const d = GRADE[g] ?? GRADE.D!;
  return `<svg class="sb-grade__svg" viewBox="-10 -8 68 76" aria-hidden="true"><path class="halo" d="${d}" pathLength="1"/><path class="core" d="${d}" pathLength="1"/></svg>`;
}
