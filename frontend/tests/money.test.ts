// Run: npm test  (Node 24 runs TypeScript directly; outside src so the build ignores it)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { amount, maundsPerBigha, money } from '../src/money.ts';

test('3 t/ha of paddy is about 10 maunds per bigha', () => {
  assert.equal(maundsPerBigha(3).toFixed(4), '10.0125'); // 3000 kg/ha x 0.1335 ha / 40 kg
});

test('income, cost and what is left, in Tk per bigha', () => {
  assert.deepEqual(money(3, 10000, 1200), { income: 12015, cost: 10000, left: 2015 });
  assert.equal(money(1, 10000, 1200).left < 0, true); // a loss stays a loss
});

test('empty, negative or non-numbers count as not entered', () => {
  for (const s of ['', '  ', '-5', 'abc', undefined]) assert.equal(amount(s), null);
  assert.equal(amount('0'), 0);
  assert.equal(amount('1250.5'), 1250.5);
});
