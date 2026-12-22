/**
 * The game is an app, not a page. iOS ignores `user-scalable=no`, and its double-tap zoom can still fire on overlays, so
 * pinch and double-tap are blocked in script too. Menu buttons keep working: a cancelled second tap is handed its click.
 */
const DOUBLE_TAP_MS = 350;

export function blockPageZoom(doc: Document = document): void {
  const stop = (e: Event): void => e.preventDefault();
  for (const type of ['gesturestart', 'gesturechange', 'gestureend', 'dblclick']) doc.addEventListener(type, stop, { passive: false });
  doc.addEventListener(
    'touchmove',
    (e) => {
      if (e.cancelable && (e.touches.length > 1 || ((e as TouchEvent & { scale?: number }).scale ?? 1) !== 1)) e.preventDefault();
    },
    { passive: false },
  );
  let last = 0;
  doc.addEventListener(
    'touchend',
    (e) => {
      const quick = e.timeStamp - last < DOUBLE_TAP_MS;
      last = e.timeStamp;
      if (!quick || !e.cancelable || e.touches.length > 0 || e.changedTouches.length !== 1) return;
      const t = e.target as Element | null;
      // Only menus need their click back; the game surface reads pointer events.
      const hit = t?.closest?.('button, a, [data-tap]');
      if (!hit || t?.closest('input, select, textarea')) return;
      const p = e.changedTouches[0]!;
      const now = doc.elementFromPoint(p.clientX, p.clientY);
      e.preventDefault();
      // A finger that slid off a button before lifting did not press it.
      if (now && (hit === now || hit.contains(now))) hit.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, view: window, clientX: p.clientX, clientY: p.clientY }));
    },
    { passive: false },
  );
}
