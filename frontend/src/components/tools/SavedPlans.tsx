import { X } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Note } from '../ui';
import { CROP_IDS, CROPS, type CropId } from '../../data';
import { place } from '../../lib';
import { loadPlans, MAX_PLANS, savePlans, withoutPlan, withPlan, type Saved } from '../../plans';
import { useApp } from '../../state';

// localStorage is read inside the helpers' try, so blocked storage cannot crash the page.
const STORE = { getItem: (k: string) => localStorage.getItem(k), setItem: (k: string, v: string) => localStorage.setItem(k, v) };

/** Up to 5 named plans, kept only in this browser. */
export function SavedPlans() {
  const { t, L, n, plan, setPlan } = useApp();
  const [list, setList] = useState<Saved[]>(() => loadPlans(STORE, CROP_IDS));
  const [name, setName] = useState('');
  const [msg, setMsg] = useState('');
  const keep = (next: Saved[]) => { setList(next); setMsg(savePlans(STORE, next) ? '' : t('This browser blocks saving. The list lasts for this visit only.', 'এই ব্রাউজার সংরক্ষণ করতে দিচ্ছে না। তালিকাটি শুধু এই ভিজিটে থাকবে।')); };
  const save = (e: FormEvent) => {
    e.preventDefault();
    const next = withPlan(list, name, plan);
    if (!next) return setMsg(name.trim() ? t(`${MAX_PLANS} plans are saved. Delete one first.`, `${n(MAX_PLANS)}টি পরিকল্পনা সংরক্ষিত। আগে একটি মুছুন।`) : t('Give the plan a name.', 'পরিকল্পনার একটি নাম দিন।'));
    keep(next); setName('');
  };
  const load = (p: Saved) => (place(p.crops as CropId[]) ? (setMsg(''), setPlan(p.crops as CropId[])) : setMsg(t('This saved plan no longer fits the seasons.', 'এই সংরক্ষিত পরিকল্পনা আর মৌসুমে মেলে না।')));
  return (
    <section className="panel">
      <h2>{t('Saved plans', 'সংরক্ষিত পরিকল্পনা')}</h2>
      <p className="src">{t(`Saved on this device only. Up to ${MAX_PLANS} plans.`, `শুধু এই ডিভাইসে সংরক্ষিত। সর্বোচ্চ ${n(MAX_PLANS)}টি পরিকল্পনা।`)}</p>
      <form className="cost-fields" onSubmit={save}>
        <label><span>{t('Plan name', 'পরিকল্পনার নাম')}</span><input value={name} maxLength={40} onChange={e => setName(e.target.value)} /></label>
        <button type="submit" className="btn" disabled={!plan.length}>{t('Save this plan', 'এই পরিকল্পনা সংরক্ষণ')}</button>
      </form>
      <div role="status">{msg && <Note>{msg}</Note>}</div>
      {list.length ? <ul className="cost-list">{list.map(p => <li key={p.name}>
        <b>{p.name}</b>: {p.crops.map(c => L(CROPS[c as CropId].name)).join(' → ')}
        <div className="actions"><button type="button" className="btn ghost small" onClick={() => load(p)}>{t('Load', 'খুলুন')}</button><button type="button" className="btn ghost small" aria-label={t(`Delete ${p.name}`, `${p.name} মুছুন`)} onClick={() => keep(withoutPlan(list, p.name))}><X size={14} aria-hidden /> {t('Delete', 'মুছুন')}</button></div>
      </li>)}</ul> : <p className="src">{t('No saved plans yet.', 'এখনও কোনো পরিকল্পনা সংরক্ষিত নেই।')}</p>}
    </section>
  );
}
