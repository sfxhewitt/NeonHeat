import type { EventBus, EventName, GameEvents } from './contracts';

type Handler = (e: never) => void;

/** Synchronous typed event bus. Handlers run in subscription order; payloads may be reused by the sender. */
export function createBus(): EventBus {
  const map = new Map<EventName, Handler[]>();
  return {
    on(name, fn) {
      const list = map.get(name) ?? [];
      list.push(fn as Handler);
      map.set(name, list);
      return () => {
        const i = list.indexOf(fn as Handler);
        if (i >= 0) list.splice(i, 1);
      };
    },
    emit<K extends EventName>(name: K, e: GameEvents[K]) {
      const list = map.get(name);
      if (!list) return;
      for (let i = 0; i < list.length; i++) (list[i] as (e: GameEvents[K]) => void)(e);
    },
  };
}
