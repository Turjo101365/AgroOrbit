import { BookOpen, Check, Loader, Minus, Monitor, Plus, Send, ServerCog, X } from 'lucide-react';
import { api, serverPlot, useApi, useServer } from '../api';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ByMonth, Note, PageHead, RainByYear, RankList, SampleNote, Sequence, Timeline } from '../components/ui';
import { SoilReport } from '../components/SoilReport';
import { VoiceButton } from '../components/VoiceButton';
import { CLIMATE, CROP_IDS, CROPS, DROPS, FACTORS, PLOTS, ROTATIONS, type CropId, type Drop } from '../data';
import { after, answer, margin, place, ranked, score, SLOTS } from '../lib';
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
  const { plots } = useApi();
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
            <dt>{t('District', 'জেলা')}</dt><dd>{t('Sunamganj', 'সুনামগঞ্জ')}</dd><dt>{t('Land type', 'জমির ধরন')}</dt><dd>{sp ? L(LAND[sp.land_type] ?? [sp.land_type, sp.land_type]) : t('Medium-high', 'মাঝারি উঁচু')}</dd>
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
        <PlotCheck />
      </div>
    </>
  );
}

/** The server checks this plan on the chosen plot and suggests what to plant next. */
function PlotCheck() {
  const { t, L, n, plan, plot, setPlan } = useApp();
  const { status, plots } = useApi();
  const sp = serverPlot(plots, PLOTS[plot].name[0]);
  const check = useServer(() => api.check(plan, sp?.id), [plan.join(), sp?.id], 300);
  const next = useServer(() => api.propose(sp?.id, plan), [plan.join(), sp?.id], 300);
  if (status !== 'online') return <section className="panel muted-panel"><h2>{t('Check this plan on your plot', 'আপনার জমিতে এই পরিকল্পনা যাচাই')}</h2><p className="src">{status === 'waking' ? t('Waiting for the server…', 'সার্ভারের অপেক্ষা…') : t('Connect to the server to check flood, water and soil for this plot.', 'এই জমির বন্যা, পানি ও মাটি যাচাই করতে সার্ভারে যুক্ত হন।')}</p></section>;
  const crops = check.data?.crops ?? [];
  return (
    <div className="grid2 flush">
      <section className="panel" aria-busy={check.loading}>
        <h2>{t('Rule check on', 'নিয়ম যাচাই:')} {L(PLOTS[plot].name)}</h2>
        {!plan.length ? <p className="src">{t('Add a crop to check it.', 'যাচাই করতে একটি ফসল যোগ করুন।')}</p> : check.failed ? <Note>{t('The server could not check this plan.', 'সার্ভার এই পরিকল্পনা যাচাই করতে পারেনি।')}</Note> : !check.data ? <div className="skeleton" aria-label={t('Loading', 'লোড হচ্ছে')}><i /><i /><i /></div> : (
          <ul className="rule-list">{crops.map((c, i) => (
            <li key={i} className={c.allowed ? 'ok' : 'bad'}>
              <div className="rule-head"><span className="dot" style={{ background: CROPS[c.crop].color }} /><b>{L(CROPS[c.crop].name)}</b><span className={`badge ${c.allowed ? 'ok' : 'bad'}`}>{c.allowed ? t('Allowed', 'অনুমোদিত') : t('Refused', 'বাতিল')}</span></div>
              <ul>{c.checks.map(k => <li key={k.name} className={k.passed === false ? 'bad' : k.passed ? 'ok' : 'skip'}>{k.passed === false ? <X size={14} aria-hidden /> : k.passed ? <Check size={14} aria-hidden /> : <Minus size={14} aria-hidden />}<span>{L([k.reason_en, k.reason_bn])}</span></li>)}</ul>
            </li>))}</ul>
        )}
        <p className="src">{t('Checks: monsoon flood on this land type, rain plus irrigation against the crop’s need, and soil pH from a confirmed report.', 'যাচাই: এই জমিতে বর্ষার বন্যা, ফসলের প্রয়োজনের তুলনায় বৃষ্টি ও সেচ, এবং নিশ্চিত রিপোর্টের মাটির পিএইচ।')}</p>
      </section>
      <section className="panel" aria-busy={next.loading}>
        <h2>{t('What to plant next', 'এরপর কী লাগাবেন')}</h2>
        {next.failed ? <Note>{t('The server could not suggest a crop.', 'সার্ভার ফসল প্রস্তাব করতে পারেনি।')}</Note> : !next.data ? <div className="skeleton"><i /><i /><i /></div> : <>
          <ol className="proposals">{next.data.proposals.map((p, i) => (
            <li key={p.crop}><span className="rank-no">{n(i + 1)}</span>
              <b>{p.crop === 'fallow' ? t('Leave fallow', 'পতিত রাখুন') : L(CROPS[p.crop].name)}</b>
              {p.rule_score !== undefined && <span className="mono">{n(p.rule_score)}</span>}
              {p.crop !== 'fallow' && place([...plan, p.crop]) && <button type="button" className="btn ghost small" onClick={() => setPlan([...plan, p.crop as CropId])}><Plus size={14} aria-hidden /> {t('Add', 'যোগ')}</button>}
            </li>))}</ol>
          {next.data.refused_by_rules.length > 0 && <p className="src">{t('Refused by the rules here:', 'এখানে নিয়মে বাতিল:')} {next.data.refused_by_rules.map(r => L(CROPS[r.crop].name)).join(', ')}</p>}
          <p className="src">{next.data.policy === 'exact_search' ? t('Ranked by an exact search over a two-year simulated plan, averaged over past rain years. The rules still decide; results are simulated.', 'অতীতের বৃষ্টির বছরগুলোর গড়ে, দুই বছরের সিমুলেটেড পরিকল্পনার পূর্ণ অনুসন্ধানে সাজানো। সিদ্ধান্ত এখনও নিয়মের; ফলাফল সিমুলেশনের।') : next.data.policy === 'rules_only' ? t('Ranked by the rule engine. RL policies are trained offline and are not on this server yet.', 'নিয়ম ইঞ্জিনে সাজানো। আরএল পলিসি অফলাইনে প্রশিক্ষিত, এখনও এই সার্ভারে নেই।') : t('Proposed by a simulated RL policy; the rules still decide.', 'সিমুলেশনে প্রশিক্ষিত আরএল পলিসির প্রস্তাব; সিদ্ধান্ত নিয়মের।')}</p>
        </>}
      </section>
    </div>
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

function Reply({ m }: { m: Message }) {
  const { t } = useApp();
  if (!m.live) return <p className="msg app">{m.text}{m.fallback && <small className="msg-note">{t('The server did not answer, so this is the built-in reply.', 'সার্ভার উত্তর দেয়নি, তাই এটি ভেতরের উত্তর।')}</small>}</p>;
  return (
    <div className="msg app live">
      <p>{m.text}</p>
      {m.live.sources.length > 0 && <ul className="chips" aria-label={t('Sources', 'উৎস')}>{m.live.sources.map(s => <li key={s.name}>{s.url ? <a href={s.url} target="_blank" rel="noreferrer"><BookOpen size={13} aria-hidden /> {s.name}</a> : <span><BookOpen size={13} aria-hidden /> {s.name}</span>}</li>)}</ul>}
      <ul className="checks-row">
        {m.live.checks.map(c => <li key={c.name} className={c.passed ? 'ok' : 'bad'}>{c.passed ? <Check size={13} aria-hidden /> : <X size={13} aria-hidden />} {t(...(CHECK_NAMES[c.name] ?? [c.name, c.name]))}</li>)}
        <li className="by">{m.live.model ? t('Written by Nemotron', 'নেমোট্রন লিখেছে') : t('Written by the rule engine template', 'নিয়ম ইঞ্জিনের ছাঁচে লেখা')}</li>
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
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight; }, [chat, waiting]);
  const ask = async (q: string) => {
    setChat(c => [...c, { from: 'me', text: q }]);
    setWaiting(w => w + 1);
    let reply: Message;
    if (status === 'online') {
      try {
        const r = await api.ask(q, weights, lang, serverPlot(plots, PLOTS[plot].name[0])?.id);
        const last = r.checks[r.checks.length - 1]?.results ?? [];
        reply = { from: 'app', text: r.answer, live: { sources: r.sources, checks: last.map(c => ({ name: c.name, passed: c.passed })), model: r.used_llm } };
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
        <div className="chat" ref={log} role="log" aria-live="polite">{chat.length ? chat.map((m, i) => m.from === 'me' ? <p key={i} className="msg me">{m.text}</p> : <Reply key={i} m={m} />) : <p className="msg app">{t('Ask about the ranking, water, less rain, soil, crop seasons or data sources.', 'ক্রম, পানি, কম বৃষ্টি, মাটি, ফসলের মৌসুম বা তথ্যের উৎস নিয়ে জিজ্ঞাসা করুন।')}</p>}{waiting > 0 && <p className="msg app dots" aria-label={t('Replying', 'উত্তর আসছে')}><i /><i /><i /></p>}</div>
        <div className="actions">{ideas.map(q => <button key={q} className="btn ghost" onClick={() => void ask(q)}>{q}</button>)}</div>
        <form onSubmit={submit}><input id="q" value={text} onChange={e => setText(e.target.value)} aria-label={t('Your question', 'আপনার প্রশ্ন')} placeholder={t('Type a question', 'প্রশ্ন লিখুন')} autoComplete="off" /><VoiceButton onText={setText} /><button className="btn"><Send size={16} aria-hidden /> {t('Ask', 'জিজ্ঞাসা')}</button></form>
      </section>
      <aside className="panel"><h2>{t('Answering from', 'যা থেকে উত্তর')}</h2><h3>{L(top.name)}</h3><p className="huge"><Num value={score(top, weights)} digits={1} /></p><Sequence crops={top.crops} />
        <ol className="agent-steps" aria-label={t('How an answer is made', 'উত্তর যেভাবে তৈরি হয়')}>{[t('Detect language', 'ভাষা চেনা'), t('Pick a route', 'পথ বাছাই'), t('Call rule engine and guides', 'নিয়ম ইঞ্জিন ও নির্দেশিকা'), t('Draft', 'খসড়া'), t('Verify numbers, source, language', 'সংখ্যা, উৎস, ভাষা যাচাই'), t('Answer', 'উত্তর')].map((s, i) => <li key={i} className={live ? 'on' : ''}>{s}</li>)}</ol>
        <SampleNote /></aside></div>
    </>
  );
}
