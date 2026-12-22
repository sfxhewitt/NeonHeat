/**
 * The iPhone's ring/silent switch. Web Audio counts as "ambient" sound, so the switch mutes the whole game, which nobody
 * expects of a game. iOS 17 and later let a page say what it is; older ones get the same treatment as a video by playing a
 * silent looping media element. Must run inside a user gesture.
 */
let keeper: HTMLAudioElement | null = null;

export function ignoreSilentSwitch(): 'session' | 'keeper' | 'none' {
  try {
    const nav = navigator as Navigator & { audioSession?: { type: string } };
    if (nav.audioSession) {
      nav.audioSession.type = 'playback';
      return 'session';
    }
    const apple = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Macintosh/.test(navigator.userAgent));
    if (!apple || keeper) return keeper ? 'keeper' : 'none';
    keeper = document.createElement('audio');
    keeper.setAttribute('x-webkit-airplay', 'deny');
    keeper.preload = 'auto';
    keeper.loop = true;
    keeper.src = silence();
    keeper.play().catch(() => undefined);
    return 'keeper';
  } catch {
    return 'none'; // sound still plays, with the switch off
  }
}

/** Paused in the background, so it never sits on the lock screen pretending to be a song. */
export function silentKeeper(hidden: boolean): void {
  if (!keeper) return;
  if (hidden) keeper.pause();
  else keeper.play().catch(() => undefined);
}

/** Half a second of 8 kHz 8-bit silence as a WAV data URI. */
function silence(): string {
  const n = 4000;
  const b = new Uint8Array(44 + n);
  const v = new DataView(b.buffer);
  const text = (o: number, s: string): void => {
    for (let i = 0; i < s.length; i++) b[o + i] = s.charCodeAt(i);
  };
  text(0, 'RIFF');
  v.setUint32(4, 36 + n, true);
  text(8, 'WAVEfmt ');
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, 8000, true);
  v.setUint32(28, 8000, true);
  v.setUint16(32, 1, true);
  v.setUint16(34, 8, true);
  text(36, 'data');
  v.setUint32(40, n, true);
  b.fill(128, 44);
  let s = '';
  for (const x of b) s += String.fromCharCode(x);
  return `data:audio/wav;base64,${btoa(s)}`;
}
