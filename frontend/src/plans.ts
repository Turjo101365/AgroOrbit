/** Named plans saved in this browser only. Dependency-free so `npm test` can run it. */
export const MAX_PLANS = 5;
export const PLANS_KEY = 'savedPlans';
export type Saved = { name: string; crops: string[] };
type Store = { getItem(k: string): string | null; setItem(k: string, v: string): void };

/** Only well-formed plans with known crop ids survive; anything else (old, broken, edited) is dropped. */
export function cleanPlans(raw: unknown, ids: readonly string[]): Saved[] {
  if (!Array.isArray(raw)) return [];
  return raw.filter((p): p is Saved => !!p && typeof p === 'object' && typeof p.name === 'string' && p.name.trim() !== ''
    && Array.isArray(p.crops) && p.crops.every((c: unknown) => typeof c === 'string' && ids.includes(c)))
    .filter((p, i, all) => all.findIndex(q => q.name.trim() === p.name.trim()) === i) // hand-edited storage: first of a name wins
    .slice(0, MAX_PLANS).map(p => ({ name: p.name.trim().slice(0, 40), crops: [...p.crops] }));
}

/** Add or replace by name; null when the name is empty or the list is full. */
export function withPlan(list: Saved[], name: string, crops: string[]): Saved[] | null {
  const n = name.trim().slice(0, 40);
  if (!n) return null;
  if (list.some(p => p.name === n)) return list.map(p => (p.name === n ? { name: n, crops: [...crops] } : p));
  return list.length >= MAX_PLANS ? null : [...list, { name: n, crops: [...crops] }];
}

export const withoutPlan = (list: Saved[], name: string): Saved[] => list.filter(p => p.name !== name);

export function loadPlans(store: Store, ids: readonly string[]): Saved[] {
  try { return cleanPlans(JSON.parse(store.getItem(PLANS_KEY) ?? '[]'), ids); } catch { return []; }
}

/** false when storage is blocked or full. */
export function savePlans(store: Store, list: Saved[]): boolean {
  try { store.setItem(PLANS_KEY, JSON.stringify(list)); return true; } catch { return false; }
}
