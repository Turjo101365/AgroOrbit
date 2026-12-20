// Run: npm test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cleanPlans, loadPlans, MAX_PLANS, savePlans, withoutPlan, withPlan } from '../src/plans.ts';

const IDS = ['aman', 'boro', 'mung'];
const store = (v: string | null, throws = false) => {
  const s = { v, getItem: () => { if (throws) throw new Error('blocked'); return s.v; }, setItem: (_k: string, x: string) => { if (throws) throw new Error('blocked'); s.v = x; } };
  return s;
};

test('keeps good plans and drops broken, old or unknown entries', () => {
  const raw = [{ name: 'A', crops: ['aman', 'boro'] }, { name: '', crops: ['aman'] }, { name: 'B', crops: ['rice?'] }, { name: 'C' }, 'x', null, { name: 'D', crops: [] }];
  assert.deepEqual(cleanPlans(raw, IDS), [{ name: 'A', crops: ['aman', 'boro'] }, { name: 'D', crops: [] }]);
  assert.deepEqual(cleanPlans({ name: 'A' }, IDS), []);
  assert.deepEqual(cleanPlans([{ name: 'A', crops: [] }, { name: 'A ', crops: ['mung'] }], IDS), [{ name: 'A', crops: [] }]);
  assert.equal(cleanPlans(Array.from({ length: 9 }, (_, i) => ({ name: `P${i}`, crops: [] })), IDS).length, MAX_PLANS);
});

test('save replaces the same name, refuses a sixth, and delete removes', () => {
  let list = withPlan([], 'A', ['aman'])!;
  list = withPlan(list, 'A', ['boro'])!;
  assert.deepEqual(list, [{ name: 'A', crops: ['boro'] }]);
  for (const n of ['B', 'C', 'D', 'E']) list = withPlan(list, n, [])!;
  assert.equal(list.length, 5);
  assert.equal(withPlan(list, 'F', []), null);
  assert.equal(withPlan(list, 'C', ['mung'])!.length, 5);
  assert.deepEqual(withoutPlan(list, 'A').map(p => p.name), ['B', 'C', 'D', 'E']);
  assert.equal(withPlan(list, '   ', []), null);
});

test('broken JSON or blocked storage never throws', () => {
  assert.deepEqual(loadPlans(store('{not json'), IDS), []);
  assert.deepEqual(loadPlans(store(null), IDS), []);
  assert.deepEqual(loadPlans(store(null, true), IDS), []);
  assert.equal(savePlans(store(null, true), []), false);
  const s = store(null);
  assert.equal(savePlans(s, [{ name: 'A', crops: ['aman'] }]), true);
  assert.deepEqual(loadPlans(s, IDS), [{ name: 'A', crops: ['aman'] }]);
});
