import { type CropId, CROP_IDS, CROPS } from '../../data';
import { useState } from 'react';
import { amount, money } from '../../money';
import { useApp } from '../../state';
import { api, useServer } from '../../api';

const LOW_CONF: CropId[] = ['wheat', 'mustard', 'mung'];

const COSTS_KEY = 'myCosts';

/** The farmer's own cost and price, kept only in this browser. Never prefilled; never changes a rule score or the order of suggestions. */
export function MyCosts() {
  const { t, L } = useApp();
  const [vals, setVals] = useState<Record<string, string>>(() => {
    try { const v = JSON.parse(localStorage.getItem(COSTS_KEY) ?? '{}'); return v && typeof v === 'object' ? v : {}; } catch { return {}; }
  });
  const set = (k: string, v: string) => setVals(old => {
    const next = { ...old, [k]: v };
    try { localStorage.setItem(COSTS_KEY, JSON.stringify(next)); } catch { /* storage blocked: values last for this visit only */ }
    return next;
  });
  return (
    <details className="panel my-costs">
      <summary><h2>{t('My costs and price (optional)', 'আমার খরচ ও দাম (ঐচ্ছিক)')}</h2></summary>
      <p className="src">{t('Enter your own cost per bigha and the price you expect per maund (40 kg). The result is an estimate from your own numbers and the yield estimate for Sunamganj. Kept only in this browser. It does not change rule scores or the order of suggestions.', 'বিঘাপ্রতি আপনার নিজের খরচ ও মণপ্রতি (৪০ কেজি) প্রত্যাশিত দাম লিখুন। ফলাফল আপনার নিজের সংখ্যা ও সুনামগঞ্জের ফলনের অনুমান থেকে হিসাব। শুধু এই ব্রাউজারে থাকে। এটি নিয়মের স্কোর বা প্রস্তাবের ক্রম বদলায় না।')}</p>
      <ul className="cost-list">{CROP_IDS.map(c => {
        const cost = amount(vals[`${c}.cost`]), price = amount(vals[`${c}.price`]);
        return <li key={c}>
          <b>{L(CROPS[c].name)}</b>{LOW_CONF.includes(c) && <span className="badge bad">{t('Low confidence', 'কম নির্ভরযোগ্য')}</span>}
          <div className="cost-fields">
            <label><span>{t('Cost, Tk per bigha', 'খরচ, বিঘাপ্রতি টাকা')}</span><input type="number" inputMode="decimal" min={0} step="any" value={vals[`${c}.cost`] ?? ''} onChange={e => set(`${c}.cost`, e.target.value)} /></label>
            <label><span>{t('Price, Tk per maund', 'দাম, মণপ্রতি টাকা')}</span><input type="number" inputMode="decimal" min={0} step="any" value={vals[`${c}.price`] ?? ''} onChange={e => set(`${c}.price`, e.target.value)} /></label>
          </div>
          {cost !== null && price !== null && <CostResult crop={c} cost={cost} price={price} />}
        </li>;
      })}</ul>
    </details>
  );
}

function CostResult({ crop, cost, price }: { crop: CropId; cost: number; price: number }) {
  const { t, n } = useApp();
  const y = useServer(() => api.yieldEstimate('Sunamganj', crop), [crop], 300);
  if (y.loading && y.data?.crop !== crop) return <p className="src">{t('Loading the yield estimate…', 'ফলনের অনুমান আসছে…')}</p>;
  if (!y.data) return <p className="src">{t('Yield estimate unavailable, so there is no money estimate.', 'ফলনের অনুমান পাওয়া যাচ্ছে না, তাই টাকার হিসাব নেই।')}</p>;
  const cols = [y.data.low, y.data.estimate, y.data.high].map(v => money(v, cost, price));
  const tk = (v: number) => n(v.toLocaleString('en-US'));
  return (
    <div className="estimate">
      <p className="src"><b>{t('Estimate from your own numbers', 'আপনার নিজের সংখ্যা থেকে অনুমান')}</b> · {t('Tk per bigha, from the low, middle and high yield estimate', 'বিঘাপ্রতি টাকা, ফলনের কম, মাঝামাঝি ও বেশি অনুমান থেকে')}</p>
      {(LOW_CONF.includes(crop) || y.data.confidence === 'low') && <p className="src">{t('Low confidence: the yield estimate for this crop is less reliable.', 'কম নির্ভরযোগ্য: এই ফসলের ফলনের অনুমান কম নির্ভরযোগ্য।')}</p>}
      <div className="scroll"><table><thead><tr><th /><th>{t('Low', 'কম')}</th><th>{t('Middle', 'মাঝামাঝি')}</th><th>{t('High', 'বেশি')}</th></tr></thead>
        <tbody>
          <tr><th scope="row">{t('Income', 'আয়')}</th>{cols.map((m, i) => <td key={i}>{tk(m.income)}</td>)}</tr>
          <tr><th scope="row">{t('Cost', 'খরচ')}</th>{cols.map((m, i) => <td key={i}>{tk(m.cost)}</td>)}</tr>
          <tr><th scope="row">{t('Left', 'যা থাকে')}</th>{cols.map((m, i) => <td key={i}>{tk(m.left)}</td>)}</tr>
        </tbody></table></div>
    </div>
  );
}
