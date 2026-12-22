/** Puts bodies and guns on screen: pools one skinned view per foe slot and keeps it in step with the simulation. */
import { Quaternion, Vector3 } from 'three';
import type { AiApi, CharacterView, Enemy, FactionId, ModelId, RenderApi, Vec3Tuple, WeaponId, WeaponView } from '../core/contracts';

export const FACTION_LIGHT: Record<FactionId, Vec3Tuple> = {
  rustmouth: [0.78, 1, 0.03],
  choir: [1, 0.03, 0.66],
  kurogane: [1, 0.05, 0.07],
};
export const RUNNER_LIGHT: Vec3Tuple = [0.03, 0.86, 1];

type ViewModel = ModelId | 'drone';
interface Slot {
  id: number;
  model: ViewModel;
  view: CharacterView;
  gun: WeaponView | null;
  gunId: string;
}
/** Optional extras some views offer beyond the contract. */
type Extra = CharacterView & { setVariant?(n: number): void };

export class ActorViews {
  private readonly slots = new Map<number, Slot>();
  private readonly free = new Map<ViewModel, CharacterView[]>();
  private readonly guns = new Map<string, WeaponView[]>();
  private readonly waiting = new Set<ViewModel>();

  constructor(private readonly render: RenderApi) {}

  /** Build views up front so a wave never waits for a model. */
  async warm(models: Map<ViewModel, number>): Promise<void> {
    for (const [m, n] of models) {
      const list = this.free.get(m) ?? [];
      this.free.set(m, list);
      while (list.length < n) {
        const v = await this.render.createCharacter(m as ModelId);
        v.setVisible(false);
        list.push(v);
      }
    }
  }

  private take(m: ViewModel): CharacterView | null {
    const list = this.free.get(m);
    const v = list?.pop();
    if (v) return v;
    if (!this.waiting.has(m)) {
      this.waiting.add(m);
      void this.render.createCharacter(m as ModelId).then((x) => {
        x.setVisible(false);
        const l = this.free.get(m) ?? [];
        l.push(x);
        this.free.set(m, l);
        this.waiting.delete(m);
      });
    }
    return null;
  }

  private takeGun(id: NonNullable<Enemy['weapon']>): WeaponView {
    const g = this.guns.get(id)?.pop() ?? this.render.createWeapon(id);
    g.object.visible = true;
    return g;
  }

  private drop(s: Slot): void {
    s.view.setVisible(false);
    s.view.setDissolve(0);
    const l = this.free.get(s.model) ?? [];
    l.push(s.view);
    this.free.set(s.model, l);
    if (s.gun) {
      s.gun.object.visible = false;
      const g = this.guns.get(s.gunId) ?? [];
      g.push(s.gun);
      this.guns.set(s.gunId, g);
    }
    this.slots.delete(s.id);
  }

  clear(): void {
    for (const s of [...this.slots.values()]) this.drop(s);
  }

  update(ai: AiApi): void {
    for (const s of this.slots.values()) {
      let live = false;
      for (const e of ai.enemies) if (e.id === s.id && e.present) live = true;
      if (!live) this.drop(s);
    }
    for (const e of ai.enemies) {
      if (!e.present) continue;
      let s = this.slots.get(e.id);
      if (!s) {
        const view = this.take(e.model);
        if (!view) continue;
        view.setVisible(true);
        (view as Extra).setVariant?.(e.variant);
        const gun = e.weapon && e.model !== 'drone' ? this.takeGun(e.weapon) : null;
        s = { id: e.id, model: e.model, view, gun, gunId: e.weapon ?? '' };
        this.slots.set(e.id, s);
      }
      s.view.setPose(e.pose);
      if (e.model === 'drone') {
        s.view.object.position.copy(e.pos);
        s.view.object.quaternion.set(e.pose.q[0]!, e.pose.q[1]!, e.pose.q[2]!, e.pose.q[3]!);
      }
      s.view.setGlow(FACTION_LIGHT[e.faction], e.glow * 6);
      s.view.setFlash(e.flash);
      s.view.setDissolve(e.dissolve);
      if (s.gun) {
        s.gun.object.position.copy(e.weaponPos);
        s.gun.object.quaternion.copy(e.weaponQuat);
        s.gun.object.visible = e.dissolve < 0.5;
      }
    }
  }
}

/** The Runner's guns: one view per weapon (two for Twins), shown when held. */
export class RunnerGuns {
  private readonly views = new Map<string, WeaponView>();
  private shown = '';
  private readonly p = new Vector3();
  private readonly q = new Quaternion();
  constructor(private readonly render: RenderApi) {}

  view(id: WeaponId, side: 'l' | 'r' = 'r'): WeaponView {
    const k = `${id}:${side}`;
    let v = this.views.get(k);
    if (!v) {
      v = this.render.createWeapon(id);
      v.object.visible = false;
      this.views.set(k, v);
    }
    return v;
  }

  update(id: WeaponId, dual: boolean, socket: (side: 'l' | 'r', p: Vector3, q: Quaternion) => void, visible: boolean): void {
    const key = visible ? id : '';
    if (key !== this.shown) {
      for (const v of this.views.values()) v.object.visible = false;
      this.shown = key;
    }
    if (!visible) return;
    for (const side of dual ? (['r', 'l'] as const) : (['r'] as const)) {
      const v = this.view(id, side);
      socket(side, this.p, this.q);
      v.object.position.copy(this.p);
      v.object.quaternion.copy(this.q);
      v.object.visible = true;
    }
  }
}
