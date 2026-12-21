import { BookOpen, Check, Loader, Minus, Monitor, Plus, Send, ServerCog, Square, Volume2, X } from 'lucide-react';
import { api, serverPlot, useApi, useServer } from '../api';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ByMonth, Note, PageHead, RainByYear, RankList, SampleNote, Sequence, Timeline } from '../components/ui';
import { SoilReport } from '../components/SoilReport';
import { VoiceButton } from '../components/VoiceButton';
import { CLIMATE, CROP_IDS, CROPS, DROPS, FACTORS, PLOTS, ROTATIONS, type CropId, type Drop } from '../data';
import { after, answer, margin, place, ranked, score, SLOTS } from '../lib';
import { amount, money } from '../money';
import { speak, speechOf, stopSpeech } from '../speech';
import { loadPlans, MAX_PLANS, savePlans, withoutPlan, withPlan, type Saved } from '../plans';
import { motionOn, Num, Rain, useFlip } from '../motion';
import { DEFAULT_WEIGHTS, useApp, type Message } from '../state';

const LAND: Record<string, [string, string]> = { high: ['High', 'উঁচু'], 'medium-high': ['Medium-high', 'মাঝারি উঁচু'], 'medium-low': ['Medium-low', 'মাঝারি নিচু'], low: ['Low (floods in monsoon)', 'নিচু (বর্ষায় ডোবে)'] };

/** Shows where a number came from: the server's rule engine, or this browser. */
function ScoredBy({ server, loading }: { server: boolean; loading: boolean }) {
  const { t } = useApp();
  if (loading && !server) return <span className="src-pill wait"><Loader size={13} aria-hidden className="spin" /> {t('Checking with the server…', 'সার্ভারে যাচাই হচ্ছে…')}</span>;
  return server
    ? <span className="src-pill live"><ServerCog size={13} aria-hidden /> {t('Scored by the server rule engine', 'সার্ভারের নিয়ম ইঞ্জিনে স্কোর')}</span>
    : <span className="src-pill"><Monitor size={13} aria-hidden /> {t('Scored in this browser', 'এই ব্রাউজারে স্কোর')}</span>;
}

export function Field() {
  const { t, L, n, plot, setPlot } = useApp();
  const { plots, status } = useApi();
  const p = PLOTS[plot];
  const sp = serverPlot(plots, p.name[0]);
  return (
    <>
      <PageHead art="field" title={t('Your field', 'আপনার জমি')}>{t('Choose a plot and add a photo of its soil report.', 'জমি বেছে নিন এবং তার মাটির রিপোর্টের ছবি দিন।')}</PageHead>
      <div className="wrap grid2">
        <section className="panel">
          <svg className="plots" viewBox="-4 -4 628 348" role="group" aria-label={t('Sample plot map', 'নমুনা জমির মানচিত্র')}>
            {PLOTS.map((q, i) => {
              const cx = q.points.reduce((a, b) => a + b[0], 0) / 4, cy = q.points.reduce((a, b) => a + b[1], 0) / 4;
              return <g key={q.name[0]} role="button" tabIndex={0} aria-pressed={i === plot} aria-label={L(q.name)} onClick={() => setPlot(i)} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setPlot(i); } }}>
                <polygon points={q.points.map(x => x.join()).join(' ')} /><text x={cx} y={cy + 6} textAnchor="middle">{L(q.name)}</text></g>;
            })}
          </svg>
          <dl className="facts">
            <dt>{t('Plot', 'জমি')}</dt><dd>{L(p.name)}</dd><dt>{t('Area', 'আয়তন')}</dt><dd>{n(p.area)} {t('ha', 'হেক্টর')}</dd>
            <dt>{t('District', 'জেলা')}</dt><dd>{t('Sunamganj', 'সুনামগঞ্জ')}</dd><dt>{t('Land type', 'জমির ধরন')}</dt><dd>{sp ? L(LAND[sp.land_type] ?? [sp.land_type, sp.land_type]) : status === 'offline' ? t('Unavailable: the server is not connected', 'পাওয়া যাচ্ছে না: সার্ভার যুক্ত নেই') : t('Loading land type…', 'জমির ধরন লোড হচ্ছে…')}</dd>
            {sp && <><dt>{t('Irrigation', 'সেচ')}</dt><dd>{sp.irrigation ? t('Yes', 'আছে') : t('No', 'নেই')}</dd></>}
          </dl>
          <p className="src">{t('Plots and field details are examples.', 'জমি ও তথ্যগুলো উদাহরণ।')}</p>
        </section>
        <section className="panel">
          <h2>{t('Soil report', 'মাটির রিপোর্ট')} · {L(p.name)}</h2>
          <SoilReport key={plot} />
        </section>
      </div>
    </>
  );
}

export function Climate() {
  const { t } = useApp();
  return (
    <>
      <PageHead art="climate" title={t('Climate record', 'জলবায়ুর রেকর্ড')}>{t('NASA POWER, 25.07°N 91.40°E, 1995 to 2024. Area estimates, not a gauge in your field.', 'নাসা পাওয়ার, ২৫.০৭°উ ৯১.৪০°পূ, ১৯৯৫ থেকে ২০২৪। এলাকার অনুমান, জমির যন্ত্রের মাপ নয়।')}</PageHead>
      <div className="wrap stack">
        <section className="panel"><h2>{t('Yearly rainfall, mm', 'বার্ষিক বৃষ্টি, মিমি')}</h2><RainByYear /><Note>{t('Values jump after 2015. Part of this rise may come from a change in the data source, so check it against local gauges before calling it a trend.', '২০১৫ সালের পর মান হঠাৎ বেড়েছে। এর কিছু অংশ ডেটার উৎস বদলের কারণে হতে পারে, তাই প্রবণতা বলার আগে স্থানীয় মাপে মেলান।')}</Note></section>
        <div className="grid2 flush">
          <section className="panel"><h2>{t('Average rain by month, mm', 'মাসভিত্তিক গড় বৃষ্টি, মিমি')}</h2><ByMonth values={CLIMATE.monthRain} max={696} digits={0} label={t('Average rainfall by month', 'মাসভিত্তিক গড় বৃষ্টি')} /></section>
          <section className="panel"><h2>{t('Root-zone wetness, 0 to 1', 'মাটির গভীরের আর্দ্রতা, ০ থেকে ১')}</h2><ByMonth values={CLIMATE.monthWetness} max={1} digits={2} label={t('Average root-zone wetness by month', 'মাসভিত্তিক মাটির আর্দ্রতা')} /></section>
        </div>
        <section className="panel"><h2>{t('Temperature', 'তাপমাত্রা')}</h2><p>{t('Average 24.9 °C. No significant trend over these 30 years (Mann–Kendall p = 0.40).', 'গড় ২৪.৯ °সে। এই ৩০ বছরে উল্লেখযোগ্য প্রবণতা নেই (মান-কেন্ডাল পি = ০.৪০)।')}</p></section>
      </div>
    </>
  );
}

export function Planner() {
  const { t, L, n, plan, setPlan } = useApp();
  const [refused, setRefused] = useState<CropId | null>(null);
  const change = (next: CropId[]) => { setRefused(null); setPlan(next); };
  const add = (c: CropId) => (place([...plan, c]) ? change([...plan, c]) : setRefused(c));
  const used = (place(plan) ?? []).reduce((a, p) => a + p.end - p.start, 0);
  return (
    <>
      <PageHead art="planner" title={t('Rotation planner', 'ফসল-চক্র প্ল্যানার')}>{t('Add crops in order. Each goes into its next open season.', 'ক্রম অনুযায়ী ফসল যোগ করুন। প্রতিটি পরের খালি মৌসুমে বসবে।')}</PageHead>
      <div className="wrap stack">
        <section className="panel">
          <Timeline crops={plan} />
          <div role="status" className={refused ? 'shake' : ''} key={refused}>{refused && <Note>{L(CROPS[refused].name)}{t(' has no open season left in these two years. Remove a crop first.', ': এই দুই বছরে আর খালি মৌসুম নেই। আগে একটি ফসল বাদ দিন।')}</Note>}</div>
          <div className="actions">{CROP_IDS.map(c => <button key={c} className="btn ghost" onClick={() => add(c)}><Plus size={16} aria-hidden /> {L(CROPS[c].name)}</button>)}</div>
          <div className="actions"><button className="btn ghost" disabled={!plan.length} onClick={() => change(plan.slice(0, -1))}>{t('Remove last', 'শেষটি বাদ দিন')}</button><button className="btn ghost" disabled={!plan.length} onClick={() => change([])}>{t('Clear plan', 'সব মুছুন')}</button></div>
        </section>
        <div className="grid2 flush">
          <section className="panel"><h2>{t('This plan', 'এই পরিকল্পনা')}</h2><dl className="facts"><dt>{t('Crops', 'ফসল')}</dt><dd>{n(plan.length)}</dd><dt>{t('Different crops', 'ভিন্ন ফসল')}</dt><dd>{n(new Set(plan).size)}</dd><dt>{t('Open time', 'খালি সময়')}</dt><dd>{n((SLOTS - used) / 2)} {t('months of 24', 'মাস, ২৪ মাসে')}</dd><dt>{t('Nitrogen-fixing crop', 'নাইট্রোজেন বন্ধনকারী ফসল')}</dt><dd>{plan.includes('mung') ? t('Yes', 'আছে') : t('No', 'নেই')}</dd></dl></section>
          <section className="panel"><h2>{t('Load a rotation', 'একটি চক্র আনুন')}</h2><div className="actions">{ROTATIONS.map(r => <button key={r.id} className="btn ghost" onClick={() => change([...r.crops])}>{L(r.name)}</button>)}</div><p className="src">{t('Season windows are simplified. Confirm variety dates with BRRI or BARI.', 'মৌসুমের সময় সরলীকৃত। ব্রি বা বারি থেকে জাতের তারিখ নিশ্চিত করুন।')}</p></section>
        </div>
        <SavedPlans />
        <PlantNow />
        <PlotCheck />
        <MyCosts />
        <Backtest />
      </div>
    </>
  );
}

/** A calendar date like "16 Jan" in the page's language; ISO dates are read as calendar days, not times. */
function day(iso: string, lang: 'en' | 'bn') {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString(lang === 'bn' ? 'bn-BD' : 'en-GB', { day: 'numeric', month: lang === 'bn' ? 'long' : 'short', timeZone: 'UTC' });
}

/** What the rules allow on this plot from today's date: open windows in the next 4 months, and refused crops. */
function PlantNow() {
  const { t, L, n, lang, plot } = useApp();
  const { status, plots } = useApi();
  const sp = serverPlot(plots, PLOTS[plot].name[0]);
  const next = useServer(() => api.next(sp?.id), [sp?.id], 0);
  const title = <h2>{t('What can I plant next?', 'এরপর কী লাগাতে পারি?')}</h2>;
  if (status !== 'online' || !sp) return <section className="panel muted-panel">{title}<p className="src">{status !== 'offline' ? t('Waiting for the server…', 'সার্ভারের অপেক্ষা…') : t('The server is not connected, so planting dates cannot be checked now.', 'সার্ভার যুক্ত নেই, তাই এখন লাগানোর তারিখ যাচাই করা যাচ্ছে না।')}</p></section>;
  const d = next.data?.plot?.id === sp.id ? next.data : null;  // never show the last plot's crops under this plot's name
  const soon = d?.crops.filter(c => c.status !== 'refused' && c.slot - d.slot <= 8) ?? [];
  const refused = d?.crops.filter(c => c.status === 'refused') ?? [];
  return (
    <section className="panel" aria-busy={next.loading}>
      {title}
      {next.failed ? <Note>{t('The server could not load planting dates.', 'সার্ভার লাগানোর তারিখ আনতে পারেনি।')}</Note> : !d ? <div className="skeleton" aria-label={t('Loading', 'লোড হচ্ছে')}><i /><i /><i /></div> : <>
        <p className="src">{t('Today', 'আজ')} {day(d.today, lang)} · {L(PLOTS[plot].name)}</p>
        <h3>{t('Opening in the next 4 months', 'আগামী ৪ মাসে যা লাগানো যায়')}</h3>
        {soon.length ? <ul className="rule-list">{soon.map(c => (
          <li key={c.crop} className={c.status === 'risky' ? '' : 'ok'}><div className="rule-head"><span className="dot" style={{ background: CROPS[c.crop].color }} /><b>{L(CROPS[c.crop].name)}</b>
            <span className={`badge ${c.open_now ? 'ok' : ''}`}>{c.open_now ? t(`Open now, until ${day(c.closes, lang)}`, `এখন লাগানো যায়, ${day(c.closes, lang)} পর্যন্ত`) : t(`From ${day(c.opens, lang)} to ${day(c.closes, lang)}`, `${day(c.opens, lang)} থেকে ${day(c.closes, lang)}`)}</span>
            {c.status === 'risky' && <span className="badge warn">{t('Risky', 'ঝুঁকিপূর্ণ')}</span>}</div>
            {c.status === 'risky' && <ul>{c.checks.filter(k => k.name === 'water').map(k => <li key={k.name} className="skip"><Minus size={14} aria-hidden /><span>{n(L([k.reason_en, k.reason_bn]))}</span></li>)}</ul>}</li>))}</ul>
          : <p className="src">{t('No allowed crop opens in the next 4 months.', 'আগামী ৪ মাসে কোনো অনুমোদিত ফসল নেই।')}</p>}
        {refused.length > 0 && <><h3>{t('Refused on this plot', 'এই জমিতে বাতিল')}</h3><ul className="rule-list">{refused.map(c => <li key={c.crop} className="bad"><div className="rule-head"><span className="dot" style={{ background: CROPS[c.crop].color }} /><b>{L(CROPS[c.crop].name)}</b><span className="badge bad">{t(`From ${day(c.opens, lang)}`, `${day(c.opens, lang)} থেকে`)}</span></div><ul>{c.checks.filter(k => k.passed === false).map(k => <li key={k.name} className="bad"><X size={14} aria-hidden /><span>{n(L([k.reason_en, k.reason_bn]))}</span></li>)}</ul></li>)}</ul></>}
        <p className="src">{t('Simplified calendar. Confirm dates with your agriculture officer.', 'সরলীকৃত ক্যালেন্ডার। তারিখ আপনার কৃষি কর্মকর্তার কাছে নিশ্চিত করুন।')}</p>
      </>}
    </section>
  );
}

/** The server checks this plan on the chosen plot and suggests what to plant next. */
function PlotCheck() {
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

/** A separate, labelled estimate from the statistical yield model. It never changes a rule score. */
function YieldEstimate({ crop }: { crop: CropId }) {
  const { t, L, n } = useApp();
  const y = useServer(() => api.yieldEstimate('Sunamganj', crop), [crop], 300);
  if (y.loading && y.data?.crop !== crop) return <p className="src">{t('Loading the yield estimate…', 'ফলনের অনুমান আসছে…')}</p>;
  if (!y.data) return <p className="src">{t('Yield estimate unavailable right now.', 'এখন ফলনের অনুমান পাওয়া যাচ্ছে না।')}</p>;
  const d = y.data;
  return (
    <div className="estimate">
      <p><b>{t('Yield estimate', 'ফলনের অনুমান')}</b> · {L(CROPS[d.crop].name)}, {t('Sunamganj', 'সুনামগঞ্জ')}, {t(`${d.target_year} harvest`, `${n(d.target_year)} সালের ফসল`)}: <b>{n(d.estimate.toFixed(2))}</b> {t('t/ha', 'টন/হেক্টর')} ({t('likely range', 'সম্ভাব্য সীমা')} {n(d.low.toFixed(2))}–{n(d.high.toFixed(2))})
        {d.confidence === 'low' && <span className="badge bad">{t('Low confidence', 'কম নির্ভরযোগ্য')}</span>}</p>
      <p className="src">{t('Estimate from a statistical model of past district yields, for a normal season. It does not change the rule score.', 'অতীতের জেলাভিত্তিক ফলনের পরিসংখ্যান মডেলের অনুমান, স্বাভাবিক মৌসুমের জন্য। এটি নিয়মের স্কোর বদলায় না।')}</p>
    </div>
  );
}

// localStorage is read inside the helpers' try, so blocked storage cannot crash the page.
const STORE = { getItem: (k: string) => localStorage.getItem(k), setItem: (k: string, v: string) => localStorage.setItem(k, v) };

/** Up to 5 named plans, kept only in this browser. */
function SavedPlans() {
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

const LOW_CONF: CropId[] = ['wheat', 'mustard', 'mung'];
const COSTS_KEY = 'myCosts';

/** The farmer's own cost and price, kept only in this browser. Never prefilled; never changes a rule score or the order of suggestions. */
function MyCosts() {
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

/** Numbers from docs/backtest.md (main check, 2 crops a year). Shown with the bad news, not only the win. */
function Backtest() {
  const { t, n } = useApp();
  const rows: [string, string, number][] = [['Exact search', 'পূর্ণ অনুসন্ধান', 26570], ['Aman-Boro', 'আমন-বোরো', 23473], ['Best fixed rotation (past data)', 'সেরা স্থির চক্র (অতীতের তথ্য)', 23313], ['Fair greedy', 'ন্যায্য লোভী পদ্ধতি', 23167]];
  return (
    <section className="panel">
      <h2>{t('Backtest on past years', 'অতীতের বছরে পরীক্ষা')}</h2>
      <p className="src">{t('District averages, before costs. Tk per bigha over two years; 64 districts, 5 two-year periods (2008–09 to 2017–18), Aman, Aus, Boro and wheat, 2 crops a year. Real BBS yields and harvest prices.', 'জেলার গড়, খরচ বাদের আগে। দুই বছরে বিঘাপ্রতি টাকা; ৬৪ জেলা, ৫টি দুই-বছরের সময় (২০০৮–০৯ থেকে ২০১৭–১৮), আমন, আউশ, বোরো ও গম, বছরে ২টি ফসল। বিবিএসের আসল ফলন ও কাটার সময়ের দাম।')}</p>
      <div className="scroll"><table><thead><tr><th>{t('Method', 'পদ্ধতি')}</th><th>{t('Tk per bigha', 'বিঘাপ্রতি টাকা')}</th></tr></thead>
        <tbody>{rows.map(([en, bn, v]) => <tr key={en}><th scope="row">{t(en, bn)}</th><td>{n(v.toLocaleString('en-US'))}</td></tr>)}</tbody></table></div>
      <Note>{t('The search optimises our sample rule scores, not income. Most of its lead comes from fitting one more crop into two years on rain-fed land. With 2020 BBS costs subtracted, it loses to every other method, so this does not show higher profit.', 'অনুসন্ধানটি আয় নয়, আমাদের নমুনা নিয়ম-স্কোর বাড়ায়। এর এগিয়ে থাকার বেশিরভাগ আসে বৃষ্টিনির্ভর জমিতে দুই বছরে একটি ফসল বেশি বসানো থেকে। ২০২০ সালের বিবিএস খরচ বাদ দিলে এটি অন্য সব পদ্ধতির কাছে হারে, তাই এতে বেশি লাভ প্রমাণ হয় না।')}</Note>
    </section>
  );
}

export function Compare() {
  const { t, L, n, weights, setWeights } = useApp();
  const total = weights.reduce((a, b) => a + b, 0) || 1;
  const presets: [string, number[]][] = [[t('Save water', 'পানি বাঁচাই'), [20, 40, 30, 0, 10]], [t('Earn more', 'বেশি আয়'), [20, 20, 20, 0, 40]], [t('Balanced', 'সুষম'), DEFAULT_WEIGHTS]];
  return (
    <>
      <PageHead art="compare" title={t('Compare rotations', 'ফসল-চক্র তুলনা')}>{t('Say how much each thing matters to you. The ranking updates as you move a slider.', 'কোনটি কত গুরুত্বপূর্ণ ঠিক করুন। স্লাইডার সরালেই ক্রম বদলাবে।')}</PageHead>
      <div className="wrap stack">
        <div className="grid2 flush">
          <section className="panel" aria-live="polite"><RankList /></section>
          <section className="panel"><h2>{t('What matters to you', 'আপনার কাছে কী গুরুত্বপূর্ণ')}</h2>
            {FACTORS.map((f, i) => <label key={f[0]} className="slider"><span>{L(f)}</span><input id={`w${i}`} type="range" min={0} max={50} value={weights[i]} onChange={e => setWeights(w => w.map((v, k) => (k === i ? +e.target.value : v)))} /><output>{n(Math.round((weights[i] / total) * 100))}%</output></label>)}
            <div className="actions">{presets.map(([name, w]) => <button key={name} className="btn ghost" onClick={() => setWeights([...w])}>{name}</button>)}</div>
          </section>
        </div>
        <section className="panel"><h2>{t('Score breakdown', 'স্কোরের বিবরণ')}</h2><div className="scroll"><table><thead><tr><th>{t('Rotation', 'চক্র')}</th>{FACTORS.map(f => <th key={f[0]}>{L(f)}</th>)}</tr></thead><tbody>{ROTATIONS.map(r => <tr key={r.id}><th scope="row">{L(r.name)}</th>{r.scores.map((v, i) => <td key={i}>{n(v)}</td>)}</tr>)}</tbody></table></div><SampleNote /></section>
      </div>
    </>
  );
}

export function Stress() {
  const { t, L, n, weights } = useApp();
  const [drop, setDrop] = useState<Drop>(20);
  const [line, setLine] = useState(70);
  const rows = useRef<HTMLTableSectionElement>(null);
  const server = useServer(() => api.score(weights, drop), [weights.join(), drop]);
  const fromServer = new Map(server.data?.rotations.map(r => [r.id, r.after]) ?? []);
  const afterOf = (r: (typeof ROTATIONS)[number]) => fromServer.get(r.id) ?? after(r, weights, drop);
  const order = [...ROTATIONS].sort((a, b) => afterOf(b) - afterOf(a));
  useFlip(rows, order.map(r => r.id).join());
  if (!weights.some(w => w > 0)) return <><PageHead art="stress" title={t('Stress test', 'ঝুঁকি পরীক্ষা')}>{t('Raise at least one priority on the Compare page first.', 'আগে তুলনা পাতায় অন্তত একটি অগ্রাধিকার বাড়ান।')}</PageHead><div className="wrap stack" /></>;
  return (
    <>
      <PageHead art="stress" title={t('Stress test', 'ঝুঁকি পরীক্ষা')}>{t('See what happens if rainfall drops. This is a what-if, not a forecast.', 'বৃষ্টি কমলে কী হয় দেখুন। এটি পূর্বাভাস নয়, কল্পিত পরিস্থিতি।')}</PageHead>
      <div className="wrap stack"><section className="panel">
        <div className="weather"><Rain count={Math.round(60 * (1 - drop / 100))} /><i className="sun" style={{ opacity: 0.25 + drop / 60 }} aria-hidden /><span className="mono">{drop ? `${t('Rain −', 'বৃষ্টি −')}${n(drop)}%` : t('Normal rain', 'স্বাভাবিক বৃষ্টি')}</span></div>
        <div className="actions" role="group" aria-label={t('Rainfall change', 'বৃষ্টির পরিবর্তন')}>{DROPS.map(d => <button key={d} className="btn ghost" aria-pressed={d === drop} onClick={() => setDrop(d)}>{d ? `${t('Rain −', 'বৃষ্টি −')}${n(d)}%` : t('Normal rain', 'স্বাভাবিক বৃষ্টি')}</button>)}</div>
        <label className="slider"><span>{t('Safe line', 'নিরাপদ সীমা')}</span><input id="line" type="range" min={40} max={85} value={line} onChange={e => setLine(+e.target.value)} /><output>{n(line)}</output></label>
        <ScoredBy server={!!server.data} loading={server.loading} />
        <div className="scroll"><table className="wide"><thead><tr>{[t('Rotation', 'চক্র'), t('Normal', 'স্বাভাবিক'), t('After', 'পরে'), t('Change', 'পরিবর্তন'), t('At this rain', 'এই বৃষ্টিতে'), t('Adaptation Margin', 'অভিযোজন সীমা')].map(h => <th key={h}>{h}</th>)}</tr></thead>
          <tbody ref={rows}>{order.map(r => { const v = afterOf(r), m = margin(r, weights, line), ok = v >= line; return (
            <tr key={r.id} data-k={r.id}><th scope="row">{L(r.name)}</th><td>{n(score(r, weights).toFixed(1))}</td><td><b><Num value={v} digits={1} /></b></td><td>{r.loss[drop] ? `−${n(r.loss[drop])}` : n(0)}</td><td><span key={String(ok)} className={`badge pop ${ok ? 'ok' : 'bad'}`}>{ok ? t('Above line', 'সীমার উপরে') : t('Below line', 'সীমার নিচে')}</span></td><td>{m === null ? t('Below at normal rain', 'স্বাভাবিকেই নিচে') : m === 40 ? t('40% or more', '৪০% বা বেশি') : `${n(m)}%`}</td></tr>); })}</tbody></table></div>
        <SampleNote />
      </section></div>
    </>
  );
}

const CHECK_NAMES: Record<string, [string, string]> = {
  numbers_from_tools: ['Numbers from the rule engine', 'নিয়ম ইঞ্জিনের সংখ্যা'],
  source_present: ['Source shown', 'উৎস দেখানো'],
  language_matches: ['Same language', 'একই ভাষা'],
};

const SPEECH = typeof window === 'undefined' ? null : speechOf(window);

/** Listen / Stop for one finished answer, in the answer's own language. Never plays by itself. */
function Listen({ text, lang, on, toggle }: { text: string; lang: 'en' | 'bn'; on: boolean; toggle: (on: boolean) => void }) {
  const [noVoice, setNoVoice] = useState(false);
  if (!SPEECH) return null;
  const say = (en: string, bn: string) => (lang === 'bn' ? bn : en);
  const press = async () => {
    if (on) { stopSpeech(SPEECH.synth); return toggle(false); }
    toggle(true);
    const r = await speak(SPEECH.synth, SPEECH.Utt, text, lang, () => toggle(false));
    if (r === 'no-voice') { setNoVoice(true); toggle(false); }
  };
  return <>
    <button type="button" className="btn ghost small" aria-pressed={on} onClick={press}>{on ? <Square size={14} aria-hidden /> : <Volume2 size={14} aria-hidden />} {on ? say('Stop', 'থামুন') : say('Listen', 'শুনুন')}</button>
    {noVoice && <small className="msg-note" role="status">{say('No Bangla voice in this browser. Try Microsoft Edge.', 'এই ব্রাউজারে বাংলা কণ্ঠ নেই। Microsoft Edge ব্যবহার করে দেখুন।')}</small>}
  </>;
}

function Reply({ m, on = false, toggle = () => {} }: { m: Message; on?: boolean; toggle?: (on: boolean) => void }) {
  const { t } = useApp();
  if (!m.live) return <p className="msg app">{m.text}{m.fallback && <small className="msg-note">{t('The server did not answer, so this is the built-in reply.', 'সার্ভার উত্তর দেয়নি, তাই এটি ভেতরের উত্তর।')}</small>}</p>;
  const say = (en: string, bn: string) => (m.live!.language === 'bn' ? bn : en); // the answer's language, not the page's
  return (
    <div className="msg app live" lang={m.live.language}>
      <p>{m.text}</p>
      <Listen text={m.text} lang={m.live.language} on={on} toggle={toggle} />
      {m.live.sources.length > 0 && <ul className="chips" aria-label={say('Sources', 'উৎস')}>{m.live.sources.map(s => <li key={s.name}>{s.url ? <a href={s.url} target="_blank" rel="noreferrer"><BookOpen size={13} aria-hidden /> {s.name}</a> : <span><BookOpen size={13} aria-hidden /> {s.name}</span>}</li>)}</ul>}
      <ul className="checks-row">
        {m.live.checks.map(c => <li key={c.name} className={c.passed ? 'ok' : 'bad'}>{c.passed ? <Check size={13} aria-hidden /> : <X size={13} aria-hidden />} {say(...(CHECK_NAMES[c.name] ?? [c.name, c.name]))}</li>)}
        <li className="by">{m.live.model ? say('Written by Nemotron', 'নেমোট্রন লিখেছে') : say('Written by the rule engine template', 'নিয়ম ইঞ্জিনের ছাঁচে লেখা')}</li>
      </ul>
    </div>
  );
}

export function Ask() {
  const { t, L, lang, weights, chat, setChat, plot } = useApp();
  const { status, plots } = useApi();
  const [text, setText] = useState('');
  const [waiting, setWaiting] = useState(0);
  const log = useRef<HTMLDivElement>(null);
  const [playing, setPlaying] = useState<number | null>(null); // one answer at a time
  useEffect(() => { stopSpeech(SPEECH?.synth); setPlaying(null); }, [lang]); // stop when the language changes
  useEffect(() => {
    const quit = () => stopSpeech(SPEECH?.synth);
    addEventListener('pagehide', quit);
    return () => { removeEventListener('pagehide', quit); quit(); }; // stop when leaving the page
  }, []);
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight; }, [chat, waiting]);
  const ask = async (q: string) => {
    setChat(c => [...c, { from: 'me', text: q }]);
    setWaiting(w => w + 1);
    let reply: Message;
    if (status === 'online') {
      try {
        const r = await api.ask(q, weights, lang, serverPlot(plots, PLOTS[plot].name[0])?.id);
        const last = r.checks[r.checks.length - 1]?.results ?? [];
        reply = { from: 'app', text: r.answer, live: { sources: r.sources, checks: last.map(c => ({ name: c.name, passed: c.passed })), model: r.used_llm, language: r.language } };
      } catch {
        reply = { from: 'app', text: answer(q, weights), fallback: true };
      }
    } else {
      if (motionOn()) await new Promise(res => setTimeout(res, 750));
      reply = { from: 'app', text: answer(q, weights) };
    }
    setWaiting(w => w - 1);
    setChat(c => [...c, reply]);
  };
  const submit = (e: FormEvent) => { e.preventDefault(); const q = text.trim(); if (q) { void ask(q); setText(''); } };
  const ideas = lang === 'bn' ? ['কেন এটি প্রথম?', 'বৃষ্টি ২০% কমলে কী হবে?', 'মুগডাল কখন লাগাব?', 'তথ্যের উৎস কী?'] : ['Why is this one first?', 'What if rain drops 20%?', 'When should I plant mungbean?', 'What is the data source?'];
  const top = ranked(weights)[0];
  const live = status === 'online';
  return (
    <>
      <PageHead art="ask" title={t('Ask AgroOrbit', 'অ্যাগ্রোঅরবিটকে জিজ্ঞাসা')}>{live
        ? t('Ask in English or Bangla. The server agent looks up the rule engine and crop guides, then checks every number before you see the answer.', 'বাংলা বা ইংরেজিতে জিজ্ঞাসা করুন। সার্ভারের এজেন্ট নিয়ম ইঞ্জিন ও ফসলের নির্দেশিকা দেখে, তারপর প্রতিটি সংখ্যা যাচাই করে উত্তর দেয়।')
        : t('Ask in English or Bangla. The server is not connected, so replies are scripted from the sample scores.', 'বাংলা বা ইংরেজিতে জিজ্ঞাসা করুন। সার্ভার যুক্ত নেই, তাই উত্তর নমুনা স্কোর থেকে আগে লেখা।')}</PageHead>
      <div className="wrap ask"><section className="panel">
        <div className="chat" ref={log} role="log" aria-live="polite">{chat.length ? chat.map((m, i) => m.from === 'me' ? <p key={i} className="msg me">{m.text}</p> : <Reply key={i} m={m} on={playing === i} toggle={on => setPlaying(p => (on ? i : p === i ? null : p))} />) : <p className="msg app">{t('Ask about the ranking, water, less rain, soil, crop seasons or data sources.', 'ক্রম, পানি, কম বৃষ্টি, মাটি, ফসলের মৌসুম বা তথ্যের উৎস নিয়ে জিজ্ঞাসা করুন।')}</p>}{waiting > 0 && <p className="msg app dots" aria-label={t('Replying', 'উত্তর আসছে')}><i /><i /><i /></p>}</div>
        <div className="actions">{ideas.map(q => <button key={q} className="btn ghost" onClick={() => void ask(q)}>{q}</button>)}</div>
        <form onSubmit={submit}><input id="q" value={text} onChange={e => setText(e.target.value)} aria-label={t('Your question', 'আপনার প্রশ্ন')} placeholder={t('Type a question', 'প্রশ্ন লিখুন')} autoComplete="off" /><VoiceButton value={text} onText={setText} /><button className="btn"><Send size={16} aria-hidden /> {t('Ask', 'জিজ্ঞাসা')}</button></form>
      </section>
      <aside className="panel"><h2>{t('Answering from', 'যা থেকে উত্তর')}</h2><h3>{L(top.name)}</h3><p className="huge"><Num value={score(top, weights)} digits={1} /></p><Sequence crops={top.crops} />
        <ol className="agent-steps" aria-label={t('How an answer is made', 'উত্তর যেভাবে তৈরি হয়')}>{[t('Detect language', 'ভাষা চেনা'), t('Pick a route', 'পথ বাছাই'), t('Call rule engine and guides', 'নিয়ম ইঞ্জিন ও নির্দেশিকা'), t('Draft', 'খসড়া'), t('Verify numbers, source, language', 'সংখ্যা, উৎস, ভাষা যাচাই'), t('Answer', 'উত্তর')].map((s, i) => <li key={i} className={live ? 'on' : ''}>{s}</li>)}</ol>
        <SampleNote /></aside></div>
    </>
  );
}
