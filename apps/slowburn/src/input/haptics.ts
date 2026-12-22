/**
 * A tick under the thumb. Android has navigator.vibrate. iOS Safari has nothing official, but flipping a native
 * `<input type="checkbox" switch>` through its label plays the system's own selection tick. Everything here may fail silently.
 */
let on = true;
let label: HTMLLabelElement | null = null;
let last = 0;

export function setHaptics(v: boolean): void {
  on = v;
}

function switchTick(): void {
  if (!label) {
    label = document.createElement('label');
    label.setAttribute('aria-hidden', 'true');
    label.style.display = 'none';
    const box = document.createElement('input');
    box.type = 'checkbox';
    box.tabIndex = -1;
    box.setAttribute('switch', '');
    label.appendChild(box);
    // Its click is ours alone: nothing on the page should hear it.
    label.addEventListener('click', (e) => e.stopPropagation());
    document.body.appendChild(label);
  }
  label.click();
}

/** strength 0..1: light tick to firm thud. */
export function haptic(strength = 0.4): void {
  if (!on || typeof document === 'undefined') return;
  const now = performance.now();
  if (now - last < 28) return;
  last = now;
  try {
    if (typeof navigator.vibrate === 'function') navigator.vibrate(Math.round(5 + 17 * strength));
    else switchTick();
  } catch {
    /* no haptics here: carry on */
  }
}
