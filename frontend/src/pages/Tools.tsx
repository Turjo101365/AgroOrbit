import { Plus, Send } from 'lucide-react';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ByMonth, Note, PageHead, RainByYear, RankList, SampleNote, Sequence, Timeline } from '../components/ui';
import { CLIMATE, CROP_IDS, CROPS, DROPS, FACTORS, PLOTS, ROTATIONS, type CropId, type Drop } from '../data';
import { after, answer, margin, place, ranked, score, SLOTS } from '../lib';
import { motionOn, Num, Rain, useFlip } from '../motion';
import { DEFAULT_WEIGHTS, useApp } from '../state';

export function Field() {
  const { t, L, n, plot, setPlot, ph, setPh } = useApp();
  const p = PLOTS[plot];
  return (
    <>
      <PageHead art="field" title={t('Your field', 'আপনার জমি')}>{t('Choose a plot and confirm what the soil report says.', 'জমি বেছে নিন এবং মাটির রিপোর্ট নিশ্চিত করুন।')}</PageHead>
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
            <dt>{t('District', 'জেলা')}</dt><dd>{t('Sunamganj', 'সুনামগঞ্জ')}</dd><dt>{t('Land type', 'জমির ধরন')}</dt><dd>{t('Medium-high', 'মাঝারি উঁচু')}</dd>
          </dl>
          <p className="src">{t('Plots and field details are examples.', 'জমি ও তথ্যগুলো উদাহরণ।')}</p>
        </section>
        <section className="panel">
          <h2>{t('Soil report', 'মাটির রিপোর্ট')}</h2>
          {ph ? <><span className="badge ok">{t('Confirmed by you', 'আপনি নিশ্চিত করেছেন')}</span><p className="huge pop">{t('pH', 'পিএইচ')} {n(ph)}</p><button className="btn ghost" onClick={() => setPh(null)}>{t('Change pH', 'পিএইচ বদলান')}</button></>
            : <><Note>{t('Two readings of the photo disagree. Which value is printed on your report?', 'ছবির দুটি পাঠ মেলেনি। আপনার রিপোর্টে কোনটি লেখা আছে?')}</Note><div className="actions">{[5.8, 5.3].map(v => <button key={v} className="btn ghost" onClick={() => setPh(v)}>{t('pH', 'পিএইচ')} {n(v)}</button>)}</div></>}
          <dl className="facts"><dt>{t('Texture', 'বুনট')}</dt><dd>{t('Silty clay loam', 'পলি এঁটেল দোআঁশ')}</dd><dt>{t('Organic carbon', 'জৈব কার্বন')}</dt><dd>{n('1.1')}%</dd></dl>
          <p className="src">{t('Example report. Photo reading is not connected, and pH does not change the sample scores.', 'উদাহরণ রিপোর্ট। ছবি পড়া চালু নেই, এবং পিএইচ নমুনা স্কোর বদলায় না।')}</p>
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
      </div>
    </>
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
  useFlip(rows, ranked(weights, drop).map(r => r.id).join());
  if (!weights.some(w => w > 0)) return <><PageHead art="stress" title={t('Stress test', 'ঝুঁকি পরীক্ষা')}>{t('Raise at least one priority on the Compare page first.', 'আগে তুলনা পাতায় অন্তত একটি অগ্রাধিকার বাড়ান।')}</PageHead><div className="wrap stack" /></>;
  return (
    <>
      <PageHead art="stress" title={t('Stress test', 'ঝুঁকি পরীক্ষা')}>{t('See what happens if rainfall drops. This is a what-if, not a forecast.', 'বৃষ্টি কমলে কী হয় দেখুন। এটি পূর্বাভাস নয়, কল্পিত পরিস্থিতি।')}</PageHead>
      <div className="wrap stack"><section className="panel">
        <div className="weather"><Rain count={Math.round(60 * (1 - drop / 100))} /><i className="sun" style={{ opacity: 0.25 + drop / 60 }} aria-hidden /><span className="mono">{drop ? `${t('Rain −', 'বৃষ্টি −')}${n(drop)}%` : t('Normal rain', 'স্বাভাবিক বৃষ্টি')}</span></div>
        <div className="actions" role="group" aria-label={t('Rainfall change', 'বৃষ্টির পরিবর্তন')}>{DROPS.map(d => <button key={d} className="btn ghost" aria-pressed={d === drop} onClick={() => setDrop(d)}>{d ? `${t('Rain −', 'বৃষ্টি −')}${n(d)}%` : t('Normal rain', 'স্বাভাবিক বৃষ্টি')}</button>)}</div>
        <label className="slider"><span>{t('Safe line', 'নিরাপদ সীমা')}</span><input id="line" type="range" min={40} max={85} value={line} onChange={e => setLine(+e.target.value)} /><output>{n(line)}</output></label>
        <div className="scroll"><table className="wide"><thead><tr>{[t('Rotation', 'চক্র'), t('Normal', 'স্বাভাবিক'), t('After', 'পরে'), t('Change', 'পরিবর্তন'), t('At this rain', 'এই বৃষ্টিতে'), t('Adaptation Margin', 'অভিযোজন সীমা')].map(h => <th key={h}>{h}</th>)}</tr></thead>
          <tbody ref={rows}>{ranked(weights, drop).map(r => { const v = after(r, weights, drop), m = margin(r, weights, line), ok = v >= line; return (
            <tr key={r.id} data-k={r.id}><th scope="row">{L(r.name)}</th><td>{n(score(r, weights).toFixed(1))}</td><td><b><Num value={v} digits={1} /></b></td><td>{r.loss[drop] ? `−${n(r.loss[drop])}` : n(0)}</td><td><span key={String(ok)} className={`badge pop ${ok ? 'ok' : 'bad'}`}>{ok ? t('Above line', 'সীমার উপরে') : t('Below line', 'সীমার নিচে')}</span></td><td>{m === null ? t('Below at normal rain', 'স্বাভাবিকেই নিচে') : m === 40 ? t('40% or more', '৪০% বা বেশি') : `${n(m)}%`}</td></tr>); })}</tbody></table></div>
        <SampleNote />
      </section></div>
    </>
  );
}

export function Ask() {
  const { t, L, lang, weights, chat, setChat } = useApp();
  const [text, setText] = useState('');
  const [waiting, setWaiting] = useState(0);
  const log = useRef<HTMLDivElement>(null);
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight; }, [chat, waiting]);
  const ask = (q: string) => {
    const reply = { from: 'app', text: answer(q, weights) } as const;
    setChat(c => [...c, { from: 'me', text: q }]);
    if (!motionOn()) { setChat(c => [...c, reply]); return; }
    setWaiting(w => w + 1);
    setTimeout(() => { setWaiting(w => w - 1); setChat(c => [...c, reply]); }, 750);
  };
  const submit = (e: FormEvent) => { e.preventDefault(); const q = text.trim(); if (q) { ask(q); setText(''); } };
  const ideas = lang === 'bn' ? ['কেন এটি প্রথম?', 'বৃষ্টি ২০% কমলে কী হবে?', 'পানি কোনটিতে ভালো?', 'তথ্যের উৎস কী?'] : ['Why is this one first?', 'What if rain drops 20%?', 'Which uses water best?', 'What is the data source?'];
  const top = ranked(weights)[0];
  return (
    <>
      <PageHead art="ask" title={t('Ask AgroOrbit', 'অ্যাগ্রোঅরবিটকে জিজ্ঞাসা')}>{t('Ask in English or Bangla. Replies are scripted from the sample scores; no AI model is connected.', 'বাংলা বা ইংরেজিতে জিজ্ঞাসা করুন। উত্তর নমুনা স্কোর থেকে আগে লেখা; কোনো এআই মডেল যুক্ত নেই।')}</PageHead>
      <div className="wrap ask"><section className="panel">
        <div className="chat" ref={log} role="log" aria-live="polite">{chat.length ? chat.map((m, i) => <p key={i} className={`msg ${m.from}`}>{m.text}</p>) : <p className="msg app">{t('Ask about the ranking, water, less rain or data sources.', 'ক্রম, পানি, কম বৃষ্টি বা তথ্যের উৎস নিয়ে জিজ্ঞাসা করুন।')}</p>}{waiting > 0 && <p className="msg app dots" aria-label={t('Replying', 'উত্তর আসছে')}><i /><i /><i /></p>}</div>
        <div className="actions">{ideas.map(q => <button key={q} className="btn ghost" onClick={() => ask(q)}>{q}</button>)}</div>
        <form onSubmit={submit}><input id="q" value={text} onChange={e => setText(e.target.value)} aria-label={t('Your question', 'আপনার প্রশ্ন')} placeholder={t('Type a question', 'প্রশ্ন লিখুন')} autoComplete="off" /><button className="btn"><Send size={16} aria-hidden /> {t('Ask', 'জিজ্ঞাসা')}</button></form>
      </section>
      <aside className="panel"><h2>{t('Answering from', 'যা থেকে উত্তর')}</h2><h3>{L(top.name)}</h3><p className="huge"><Num value={score(top, weights)} digits={1} /></p><Sequence crops={top.crops} /><SampleNote /></aside></div>
    </>
  );
}
