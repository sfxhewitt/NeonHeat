/** Titles over the trailer, drawn for one exact moment at a time: draw(what, seconds, length). Same logotype and type as the game. */
import { neonHeatSvg, slowburnSvg, WORD_WIDTH } from '../../src/ui/logo';

const stage = document.getElementById('stage')!;
const clamp = (x: number): number => Math.min(1, Math.max(0, x));
const ease = (x: number): number => { const k = clamp(x); return k * k * (3 - 2 * k); };
const out = (x: number): number => 1 - Math.pow(1 - clamp(x), 3);
let shown = '';

const letters = ((): string[] => {
  const d = document.createElement('div');
  d.innerHTML = slowburnSvg();
  return [...d.querySelectorAll('.core path')].map((p) => `d="${p.getAttribute('d')}" transform="${p.getAttribute('transform')}"`);
})();

function say(text: string, t: number, len: number): void {
  if (shown !== text) { stage.innerHTML = `<div class="say"><i></i><span>${text}</span></div>`; shown = text; }
  const el = stage.firstElementChild as HTMLElement, fuse = el.querySelector('i')!, words = el.querySelector('span')!;
  const a = ease(t / 0.28) * (1 - ease((t - len + 0.3) / 0.3));
  words.style.opacity = String(a);
  words.style.letterSpacing = `${0.01 + 0.012 * (t / len)}em`;
  // The line under the words burns down while they are up: time is a fuse.
  fuse.style.opacity = String(a);
  fuse.style.transform = `scaleX(${(1 - ease((t - 0.1) / (len - 0.1)) * 0.94) * out(t / 0.3)})`;
}

function end(t: number, len: number): void {
  if (shown !== 'end') {
    shown = 'end';
    const g = (cls: string, w: number, c: string, extra = ''): string => `<g class="${cls}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="square" stroke-linejoin="miter" ${extra}>${letters.map((l) => `<path ${l}/>`).join('')}</g>`;
    stage.innerHTML = `<div id="end"><div id="shade"></div><div id="nh">${neonHeatSvg()}</div>
      <svg id="word" viewBox="-8 -30 ${WORD_WIDTH + 16} 100"><defs><filter id="gl" x="-10%" y="-120%" width="120%" height="340%"><feGaussianBlur stdDeviation="7"/></filter><filter id="spark" x="-150%" y="-150%" width="400%" height="400%"><feGaussianBlur stdDeviation="7"/></filter></defs>
      ${g('cold', 2.4, '#59608c')}${g('halo', 9, '#ff7a2f', 'filter="url(#gl)"')}${g('warm', 5.4, '#ffb45a')}${g('core', 2.6, '#fff6e6')}<circle id="ember2" r="15" fill="#ff9a3c" filter="url(#spark)"/><circle id="ember" r="3.6" fill="#fffdf6"/></svg>
      <div id="play">Play it in your browser</div><div id="url">sfxhewitt.github.io/NeonHeat/slowburn</div><div id="black"></div></div>`;
  }
  const $ = (id: string): HTMLElement => document.getElementById(id)!;
  $('shade').style.opacity = String(ease(t / 0.5));
  // Neon strikes: on, off, on.
  const strike = t < 0.1 ? 0 : t < 0.16 ? 0.8 : t < 0.24 ? 0.12 : t < 0.3 ? 1 : t < 0.36 ? 0.45 : 1;
  $('nh').style.opacity = String(strike);
  const front = ease((t - 0.45) / 1.0) * (WORD_WIDTH + 40) - 20;
  for (const cls of ['cold', 'halo', 'warm', 'core']) {
    stage.querySelectorAll(`.${cls} path`).forEach((p, i) => {
      const lit = clamp((front - i * 76) / 54);
      const age = (front - i * 76) / 76;
      (p as SVGElement).style.opacity = String(cls === 'cold' ? 0.75 * ease((t - 0.3) / 0.3) : lit * (cls === 'halo' ? 0.75 + 0.5 * Math.exp(-Math.max(0, age - 0.7) * 1.4) : 1));
    });
  }
  const burning = ease((t - 0.42) / 0.16) * (1 - ease((t - 1.34) / 0.16));
  for (const id of ['ember', 'ember2']) { const e = $(id); e.setAttribute('cx', String(front)); e.setAttribute('cy', '20'); e.style.opacity = String(burning); }
  $('play').style.opacity = String(ease((t - 1.6) / 0.35));
  $('url').style.opacity = String(ease((t - 1.8) / 0.35));
  $('black').style.opacity = String(ease((t - len + 0.55) / 0.5));
}
(window as unknown as { __title: unknown }).__title = { ready: document.fonts.load('500 60px "Chakra Petch"').then(() => document.fonts.load('700 60px "Chakra Petch"')).then(() => true), say, end, clear: () => { stage.innerHTML = ''; shown = ''; } };
