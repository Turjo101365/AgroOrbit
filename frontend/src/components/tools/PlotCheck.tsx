import { Check, Minus, Plus, X } from 'lucide-react';
import { api, serverPlot, useApi, useServer } from '../../api';
import { useState } from 'react';
import { Note } from '../ui';
import { CROPS, PLOTS, type CropId } from '../../data';
import { place } from '../../lib';
import { useApp } from '../../state';
import { YieldEstimate } from './YieldEstimate';

/** The server checks this plan on the chosen plot and suggests what to plant next. */
export function PlotCheck() {
  const { t, L, n, plan, plot, setPlan } = useApp();
  const { status, plots } = useApi();
  const sp = serverPlot(plots, PLOTS[plot].name[0]);
  const check = useServer(() => api.check(plan, sp?.id), [plan.join(), sp?.id], 300);
  const [perYear, setPerYear] = useState(2);
  const next = useServer(() => api.propose(sp?.id, plan, perYear), [plan.join(), sp?.id, perYear], 300);
  const firstCrop = next.data?.proposals.find(p => p.crop !== 'fallow')?.crop as CropId | undefined;
  if (status !== 'online') return <section className="panel muted-panel"><h2>{t('Check this plan on your plot', 'আপনার জমিতে এই পরিকল্পনা যাচাই')}</h2><p className="src">{status === 'waking' ? t('Waiting for the server…', 'সার্ভারের অপেক্ষা…') : t('Connect to the server to check flood, water and soil for this plot.', 'এই জমির বন্যা, পানি ও মাটি যাচাই করতে সার্ভারে যুক্ত হন।')}</p><p className="src">{t('Yield estimate unavailable: the server is not connected.', 'ফলনের অনুমান পাওয়া যাচ্ছে না: সার্ভার যুক্ত নেই।')}</p></section>;
  const crops = check.data?.crops ?? [];
  return (
    <div className="grid2 flush">
      <section className="panel" aria-busy={check.loading}>
        <h2>{t('Rule check on', 'নিয়ম যাচাই:')} {L(PLOTS[plot].name)}</h2>
        {!plan.length ? <p className="src">{t('Add a crop to check it.', 'যাচাই করতে একটি ফসল যোগ করুন।')}</p> : check.failed ? <Note>{t('The server could not check this plan.', 'সার্ভার এই পরিকল্পনা যাচাই করতে পারেনি।')}</Note> : !check.data ? <div className="skeleton" aria-label={t('Loading', 'লোড হচ্ছে')}><i /><i /><i /></div> : (
          <ul className="rule-list">{crops.map((c, i) => (
            <li key={i} className={c.allowed ? 'ok' : 'bad'}>
              <div className="rule-head"><span className="dot" style={{ background: CROPS[c.crop].color }} /><b>{L(CROPS[c.crop].name)}</b><span className={`badge ${c.allowed ? 'ok' : 'bad'}`}>{c.allowed ? t('Allowed', 'অনুমোদিত') : t('Refused', 'বাতিল')}</span></div>
              <ul>{c.checks.map(k => <li key={k.name} className={k.passed === false ? 'bad' : k.passed ? 'ok' : 'skip'}>{k.passed === false ? <X size={14} aria-hidden /> : k.passed ? <Check size={14} aria-hidden /> : <Minus size={14} aria-hidden />}<span>{n(L([k.reason_en, k.reason_bn]))}</span></li>)}</ul>
            </li>))}</ul>
        )}
        <p className="src">{t('Checks: monsoon flood on this land type, rain plus irrigation against the crop’s need, and soil pH from a confirmed report.', 'যাচাই: এই জমিতে বর্ষার বন্যা, ফসলের প্রয়োজনের তুলনায় বৃষ্টি ও সেচ, এবং নিশ্চিত রিপোর্টের মাটির পিএইচ।')}</p>
      </section>
      <section className="panel" aria-busy={next.loading}>
        <h2>{t('Best two-year plan', 'সেরা দুই বছরের পরিকল্পনা')}</h2>
        <div className="actions" role="group" aria-label={t('Crops per year', 'বছরে কয়টি ফসল')}><span className="src">{t('Crops per year', 'বছরে কয়টি ফসল')}</span>{[1, 2, 3].map(k => <button key={k} type="button" className="btn ghost small" aria-pressed={k === perYear} onClick={() => setPerYear(k)}>{n(k)}</button>)}</div>
        {perYear === 3 && <Note>{t('Three crops a year usually means more cost and labour. Our backtest did not show higher earnings after costs.', 'বছরে তিন ফসলে সাধারণত খরচ ও শ্রম বেশি লাগে। আমাদের অতীত-পরীক্ষায় খরচ বাদ দিলে বেশি আয় দেখা যায়নি।')}</Note>}
        {next.failed ? <Note>{t('The server could not suggest a crop.', 'সার্ভার ফসল প্রস্তাব করতে পারেনি।')}</Note> : !next.data ? <div className="skeleton"><i /><i /><i /></div> : <>
          <ol className="proposals">{next.data.proposals.map((p, i) => (
            <li key={p.crop}><span className="rank-no">{n(i + 1)}</span>
              <b>{p.crop === 'fallow' ? t('Leave fallow', 'পতিত রাখুন') : L(CROPS[p.crop].name)}</b>
              {p.rule_score !== undefined && <span className="mono">{n(p.rule_score)}</span>}
              {p.crop !== 'fallow' && place([...plan, p.crop]) && <button type="button" className="btn ghost small" onClick={() => setPlan([...plan, p.crop as CropId])}><Plus size={14} aria-hidden /> {t('Add', 'যোগ')}</button>}
            </li>))}</ol>
          {firstCrop && <YieldEstimate crop={firstCrop} />}
          {next.data.plan && <><h3>{t('Chosen plan (crop years start 1 July)', 'বাছাই করা পরিকল্পনা (ফসল-বছর শুরু ১ জুলাই)')}</h3>
            <ul className="plan-years">{[0, 1].map(y => <li key={y}><b>{y ? t('Plan year 2', 'পরিকল্পনার ২য় বছর') : t('Plan year 1 (from July)', 'পরিকল্পনার ১ম বছর (জুলাই থেকে)')}:</b> {next.data!.plan!.filter(s => s.crop !== 'fallow' && Math.floor(s.start_slot / 24) === y).map(s => L(CROPS[s.crop as CropId].name)).join(', ') || t('no more crops', 'আর কোনো ফসল নয়')}</li>)}</ul>
            {next.data.worst_case !== undefined && next.data.plan_value !== undefined && <p className="src">{t(`Plan total of sample rule scores: ${next.data.plan_value.toFixed(2)} on average; ${next.data.worst_case.toFixed(2)} in the worst of the 23 past years (each plan year may get any past year's rain, CHIRPS 2003–2025).`, `নমুনা নিয়ম-স্কোরের মোট: গড়ে ${n(next.data.plan_value.toFixed(2))}; অতীতের ২৩ বছরের সবচেয়ে খারাপটিতে ${n(next.data.worst_case.toFixed(2))} (প্রতিটি বছরে অতীতের যেকোনো বছরের বৃষ্টি হতে পারে, CHIRPS ২০০৩–২০২৫)।`)}</p>}</>}
          {next.data.refused_by_rules.length > 0 && <><h3>{t('Refused by the rules here', 'এখানে নিয়মে বাতিল')}</h3><ul className="rule-list">{next.data.refused_by_rules.map(r => <li key={r.crop} className="bad"><div className="rule-head"><span className="dot" style={{ background: CROPS[r.crop].color }} /><b>{L(CROPS[r.crop].name)}</b></div><ul>{r.checks.map(k => <li key={k.name} className="bad"><X size={14} aria-hidden /><span>{n(L([k.reason_en, k.reason_bn]))}</span></li>)}</ul></li>)}</ul></>}
          <p className="src">{next.data.policy === 'exact_search' ? t('Ranked by an exact search over a two-year simulated plan, averaged over past rain years. The rules still decide; results are simulated.', 'অতীতের বৃষ্টির বছরগুলোর গড়ে, দুই বছরের সিমুলেটেড পরিকল্পনার পূর্ণ অনুসন্ধানে সাজানো। সিদ্ধান্ত এখনও নিয়মের; ফলাফল সিমুলেশনের।') : next.data.policy === 'rules_only' ? t('Ranked by the rule engine. RL policies are trained offline and are not on this server yet.', 'নিয়ম ইঞ্জিনে সাজানো। আরএল পলিসি অফলাইনে প্রশিক্ষিত, এখনও এই সার্ভারে নেই।') : t('Proposed by a simulated RL policy; the rules still decide.', 'সিমুলেশনে প্রশিক্ষিত আরএল পলিসির প্রস্তাব; সিদ্ধান্ত নিয়মের।')}</p>
        </>}
      </section>
    </div>
  );
}
