/**
 * Bodies in motion. `loadClips` once, then one `createAnimator` per character:
 *
 *   const bank = await loadClips(`${import.meta.env.BASE_URL}assets/anim/`);
 *   const anim = createAnimator(bank, { extra: runnerJson, style: 'runner' });
 *   anim.play('dive'); anim.update(input); view.setPose(anim.pose); anim.weaponSocket('r', pos, quat);
 *
 * All tuning lives in content/anim.json; call `retune()` after changing dive, land or grip numbers at runtime.
 */
import { BodyAnimator, type AnimatorOptions } from './animator';
import { retuneArms } from './arms';
import type { ClipBank } from './clips';
import { retuneShapes } from './shapes';

export { loadClips, parseClips, type ClipBank } from './clips';
export { BodyAnimator, type AnimatorOptions, type StyleId } from './animator';
export type { ExtraBones } from './chains';
export type { HoldId } from './arms';

export function createAnimator(bank: ClipBank, o: AnimatorOptions = {}): BodyAnimator {
  return new BodyAnimator(bank, o);
}
export function retune(): void {
  retuneArms();
  retuneShapes();
}
