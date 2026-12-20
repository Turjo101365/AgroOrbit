import { CloudRain, CloudSun, Droplets, ImageUp, RotateCw, Sun, Trash2, Wind } from 'lucide-react';
import { useEffect, useRef, useState, type DragEvent } from 'react';
import { api, type LeafReply } from '../api';
import { Note, PageHead } from '../components/ui';
import type { Pair } from '../data';
import { useApp } from '../state';
import { fetchForecast, heavyDays, HEAVY_MM, weekday, type Forecast as Live } from '../weather';

type CaseId = 'blast' | 'blight' | 'brown';
interface Case { name: Pair; latin: string; look: Pair; steps: Pair[]; spots: 'diamond' | 'edge' | 'oval' }
/** Sample results only. Symptoms and first steps follow common BRRI / IRRI Rice Knowledge Bank guidance. */
const CASES: Record<CaseId, Case> = {
  blast: { name: ['Rice blast', 'ধানের ব্লাস্ট'], latin: 'Magnaporthe oryzae', spots: 'diamond',
    look: ['Diamond-shaped spots with grey centres and brown edges.', 'পাতায় মাকু আকৃতির দাগ, মাঝখানে ধূসর, কিনারা বাদামি।'],
    steps: [['Do not add extra urea now. Too much nitrogen helps blast spread.', 'এখন বাড়তি ইউরিয়া দেবেন না। বেশি নাইট্রোজেনে ব্লাস্ট ছড়ায়।'], ['Keep water standing in the field if you can.', 'সম্ভব হলে জমিতে পানি ধরে রাখুন।'], ['Show the plant to your agriculture officer before buying any fungicide.', 'ছত্রাকনাশক কেনার আগে কৃষি কর্মকর্তাকে গাছটি দেখান।']] },
  blight: { name: ['Bacterial leaf blight', 'ব্যাকটেরিয়াজনিত পাতা পোড়া'], latin: 'Xanthomonas oryzae', spots: 'edge',
    look: ['Yellow to straw-coloured stripes that start at the leaf tip and edges.', 'পাতার আগা ও কিনারা থেকে হলুদ থেকে খড়ের রঙের দাগ নামে।'],
    steps: [['Drain the field for a few days, then refill.', 'কয়েক দিন জমির পানি সরিয়ে আবার দিন।'], ['Stop extra nitrogen; add potash if your soil report shows it is low.', 'বাড়তি নাইট্রোজেন বন্ধ রাখুন; মাটিতে পটাশ কম হলে পটাশ দিন।'], ['Sprays rarely help with this disease. Ask your officer before spending money.', 'এই রোগে স্প্রে খুব কমই কাজ করে। টাকা খরচের আগে কর্মকর্তাকে জিজ্ঞেস করুন।']] },
  brown: { name: ['Brown spot', 'বাদামি দাগ'], latin: 'Bipolaris oryzae', spots: 'oval',
    look: ['Small oval brown spots, often on weak plants in poor soil.', 'ছোট ডিম্বাকার বাদামি দাগ, প্রায়ই দুর্বল মাটির দুর্বল গাছে।'],
    steps: [['Check your soil report: this disease often follows low potash or silicon.', 'মাটির রিপোর্ট দেখুন: পটাশ বা সিলিকন কম হলে এই রোগ বেশি হয়।'], ['Use clean, healthy seed next season.', 'পরের মৌসুমে পরিষ্কার, সুস্থ বীজ ব্যবহার করুন।'], ['Feed the soil first; spray only if your officer advises it.', 'আগে মাটির পুষ্টি ঠিক করুন; কর্মকর্তা বললে তবেই স্প্রে করুন।']] },
};
/** Bangla names for the leaf model's classes. Every sentence shown with a real result is fixed here: no doses. */
const LEAF_NAMES: Record<string, Pair> = {
  'Bacterial Leaf Blight': ['Bacterial leaf blight', 'ব্যাকটেরিয়াজনিত পাতা পোড়া'], 'Brown Spot': ['Brown spot', 'বাদামি দাগ'],
  'Healthy Rice Leaf': ['Healthy rice leaf', 'সুস্থ ধানপাতা'], 'Leaf Blast': ['Leaf blast', 'পাতার ব্লাস্ট'],
  'Leaf scald': ['Leaf scald', 'পাতা ঝলসানো'], 'Narrow Brown Leaf Spot': ['Narrow brown leaf spot', 'সরু বাদামি দাগ'],
  'Rice Hispa': ['Rice hispa (insect)', 'পামরি পোকা'], 'Sheath Blight': ['Sheath blight', 'খোলপোড়া'],
  'Tungro Virus': ['Tungro (virus)', 'টুংরো ভাইরাস'], 'Not a Rice Leaf': ['Not a rice leaf', 'ধানপাতা নয়'],
};
const LEAF_ADVICE: Record<'disease' | 'healthy' | 'unsure' | 'notrice', Pair> = {
  notrice: ['This does not look like a rice leaf. Take a clear daylight photo of one rice leaf.', 'এটি ধানপাতা মনে হচ্ছে না। দিনের আলোয় একটি ধানপাতার পরিষ্কার ছবি তুলুন।'],
  disease: ['This is a photo estimate, not a diagnosis. Show the plant to your local agriculture officer before you buy or spray anything.', 'এটি ছবি দেখে অনুমান, রোগ নির্ণয় নয়। কিছু কেনা বা স্প্রে করার আগে স্থানীয় কৃষি কর্মকর্তাকে গাছটি দেখান।'],
  healthy: ['The leaf looks healthy in this photo. If other plants show spots or yellowing, ask your local agriculture officer.', 'ছবিতে পাতাটি সুস্থ দেখাচ্ছে। অন্য গাছে দাগ বা হলুদ ভাব দেখলে স্থানীয় কৃষি কর্মকর্তাকে জিজ্ঞেস করুন।'],
  unsure: ['The model is not sure. Take a clear daylight photo of one rice leaf, or show the plant to your local agriculture officer.', 'মডেল নিশ্চিত নয়। দিনের আলোয় একটি ধানপাতার পরিষ্কার ছবি তুলুন, অথবা স্থানীয় কৃষি কর্মকর্তাকে গাছটি দেখান।'],
};
/** Added after the v1 test run: on field photos it called most bacterial leaf blight "sheath blight". */
const BLIGHTS = new Set(['Sheath Blight', 'Bacterial Leaf Blight']);
const name = (c: string): Pair => LEAF_NAMES[c] ?? ['Unknown class', 'অজানা শ্রেণি']; // never show unlisted server text


function Leaf({ kind }: { kind: Case['spots'] }) {
  const spots = { diamond: [[70, 40], [140, 52], [205, 38], [250, 50]].map(([x, y], i) => <g key={i}><path d={`M${x - 22} ${y}L${x} ${y - 9}L${x + 22} ${y}L${x} ${y + 9}Z`} fill="#8a5a2b" /><path d={`M${x - 12} ${y}L${x} ${y - 4}L${x + 12} ${y}L${x} ${y + 4}Z`} fill="#c9c3b3" /></g>),
    edge: [<path key="e" d="M300 46C250 30 200 24 150 26L160 34C210 34 250 40 300 46Z" fill="#e6d27a" />, <path key="f" d="M300 46C260 56 220 62 180 64L190 56C230 54 262 50 300 46Z" fill="#efe1a0" />],
    oval: [[60, 44], [96, 38], [130, 52], [170, 40], [204, 50], [236, 42], [112, 58]].map(([x, y], i) => <ellipse key={i} cx={x} cy={y} rx="8" ry="5" fill="#7a4a22" stroke="#c9a46a" strokeWidth="2" />) }[kind];
  return <svg className="leaf" viewBox="0 0 320 92" aria-hidden><path d="M10 46C90 6 220 10 310 46C220 82 90 86 10 46Z" fill="#5f9440" /><path d="M14 46H306" stroke="#3f6e2c" strokeWidth="2" />{spots}</svg>;
}

export function Health() {
  const { t, L, n } = useApp();
  const [photo, setPhoto] = useState('');
  const [over, setOver] = useState(false);
  const [pick, setPick] = useState<CaseId>('blast');
  const [checking, setChecking] = useState(false);
  const [leaf, setLeaf] = useState<LeafReply | null>(null);
  const [failed, setFailed] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const turn = useRef(0);
  const last = useRef<File | null>(null);
  useEffect(() => () => { if (photo) URL.revokeObjectURL(photo); }, [photo]);
  const load = (file?: File) => {
    if (!file || (file.type && !file.type.startsWith('image/'))) return;
    const mine = ++turn.current; // only the latest photo's answer is shown
    if (file !== last.current) setPhoto(URL.createObjectURL(file));
    last.current = file; setChecking(true); setLeaf(null); setFailed(false);
    api.leaf(file, file.name)
      .then(r => { if (mine === turn.current) setLeaf(r); })
      .catch(() => { if (mine === turn.current) setFailed(true); })
      .finally(() => { if (mine === turn.current) setChecking(false); });
  };
  const stop = () => { turn.current++; setLeaf(null); setFailed(false); setChecking(false); }; // a late answer is ignored
  const clear = () => { stop(); setPhoto(''); last.current = null; };
  const drop = { onDragOver: (e: DragEvent) => { e.preventDefault(); setOver(true); }, onDragLeave: () => setOver(false), onDrop: (e: DragEvent) => { e.preventDefault(); setOver(false); load(e.dataTransfer.files[0]); } };
  const c = CASES[pick];
  return (
    <>
      <PageHead art="health" title={t('Crop health and weather', 'ফসলের স্বাস্থ্য ও আবহাওয়া')}>{t('Upload a photo of one rice leaf. A small model names the likely disease, says it is not a rice leaf, or says it is not sure. It is not a diagnosis: always confirm with your agriculture officer.', 'একটি ধানপাতার ছবি দিন। একটি ছোট মডেল সম্ভাব্য রোগের নাম বলবে, ধানপাতা নয় বলবে, অথবা বলবে সে নিশ্চিত নয়। এটি রোগ নির্ণয় নয়: সবসময় কৃষি কর্মকর্তার সঙ্গে মিলিয়ে নিন।')}</PageHead>
      <div className="wrap grid2">
        <section className="panel">
          <h2>{t('1. Photo of the sick plant', '১. অসুস্থ গাছের ছবি')}</h2>
          <input ref={input} id="leaf-photo" className="sr" type="file" accept="image/*" aria-label={t('Leaf photo', 'পাতার ছবি')} onChange={e => { load(e.target.files?.[0]); e.target.value = ''; }} />
          {photo ? <figure className="shot"><img src={photo} alt={t('Your leaf photo', 'আপনার পাতার ছবি')} /><figcaption><span className="wrap">{t('Sent to the AgroOrbit server to be checked, then forgotten; never stored', 'পরীক্ষার জন্য অ্যাগ্রোঅরবিট সার্ভারে যায়, তারপর মুছে যায়; কখনো রাখা হয় না')}</span><button className="btn ghost" onClick={clear}><Trash2 size={16} aria-hidden /> {t('Remove', 'মুছুন')}</button></figcaption></figure>
            : <label htmlFor="leaf-photo" className={over ? 'drop over' : 'drop'} {...drop}><ImageUp size={40} aria-hidden /><b>{t('Upload a photo of a rice leaf', 'ধানপাতার ছবি আপলোড করুন')}</b><span>{t('One leaf, in daylight. JPEG, PNG or WebP up to 10 MB. On a phone you can take it in the field.', 'একটি পাতা, দিনের আলোয়। জেপিইজি, পিএনজি বা ওয়েবপি, ১০ মেগাবাইট পর্যন্ত। ফোনে মাঠেই তুলতে পারবেন।')}</span><span className="btn">{t('Choose picture', 'ছবি বাছুন')}</span></label>}
          {!photo && <><h2>{t('2. Or see a sample result', '২. অথবা নমুনা ফলাফল দেখুন')}</h2>
          <div className="actions" role="group" aria-label={t('Sample disease', 'নমুনা রোগ')}>{(Object.keys(CASES) as CaseId[]).map(k => <button key={k} className="btn ghost" aria-pressed={k === pick} onClick={() => setPick(k)}>{L(CASES[k].name)}</button>)}</div></>}
          <Note>{t('Trained on two public sets of rice leaf photos and checked once on held-out field photos from Bangladesh. Field photos exist only for bacterial leaf blight, brown spot, tungro and healthy leaves, so for sheath blight, blast, scald, hispa and narrow brown spot its field accuracy is unknown.', 'দুটি উন্মুক্ত ধানপাতার ছবির সংগ্রহে শেখানো, এবং বাংলাদেশের মাঠের আলাদা রাখা ছবিতে একবার যাচাই করা। মাঠের ছবি আছে শুধু ব্যাকটেরিয়াজনিত পাতা পোড়া, বাদামি দাগ, টুংরো ও সুস্থ পাতার, তাই খোলপোড়া, ব্লাস্ট, পাতা ঝলসানো, পামরি পোকা ও সরু বাদামি দাগে মাঠে এর নির্ভুলতা অজানা।')}</Note>
        </section>
        <section className="panel result" aria-live="polite" aria-busy={checking}>
          {checking ? <p className="checking"><i /><i /><i /> {t('Checking the photo (a sleeping server can take a minute)', 'ছবি পরীক্ষা হচ্ছে (ঘুমন্ত সার্ভারে এক মিনিট লাগতে পারে)')}</p> : leaf ? <>
            {(leaf.warning || leaf.model.status !== 'ship') && <p className="leaf-warn" role="alert"><b>{t('Experimental model', 'পরীক্ষামূলক মডেল')}</b> {t('It has not met AgroOrbit\'s accuracy marks. Do not rely on it alone.', 'এটি অ্যাগ্রোঅরবিটের নির্ভুলতার মান পূরণ করেনি। শুধু এর ওপর নির্ভর করবেন না।')}</p>}
            <p className="leaf-warn"><b>{L(leaf.notice ? [leaf.notice.en, leaf.notice.bn] : ['Experimental: not yet tested on independent farm photos.', 'পরীক্ষামূলক: স্বাধীনভাবে সংগ্রহ করা খামারের ছবিতে এখনও পরীক্ষা হয়নি।'])}</b></p>
            <div className="res-head"><span className="badge warn">{t('Photo estimate, not a diagnosis', 'ছবি দেখে অনুমান, রোগ নির্ণয় নয়')}</span><h2>{leaf.not_sure ? t('Not sure', 'নিশ্চিত নয়') : L(name(leaf.label))}</h2></div>
            {(leaf.confusion || BLIGHTS.has(leaf.top3[0]?.class)) && <p className="leaf-warn"><b>{t('Sheath blight or bacterial leaf blight: this model cannot tell them apart.', 'খোলপোড়া নাকি ব্যাকটেরিয়াজনিত পাতা পোড়া: এই মডেল দুটিকে আলাদা করতে পারে না।')}</b></p>}
            {leaf.label !== 'Not a Rice Leaf' && <><h3>{t('Closest matches', 'সবচেয়ে কাছের মিল')}</h3>
            <ol className="top3">{leaf.top3.map(m => <li key={m.class}><span>{L(name(m.class))}</span><meter min={0} max={1} value={m.probability} aria-label={L(name(m.class))} /><b>{n(Math.round(m.probability * 100))}%</b></li>)}</ol></>}
            <p>{L(LEAF_ADVICE[leaf.not_sure ? 'unsure' : leaf.label === 'Healthy Rice Leaf' ? 'healthy' : leaf.label === 'Not a Rice Leaf' ? 'notrice' : 'disease'])}</p>
            <div className="spray"><b>{t('No chemical doses', 'রাসায়নিকের মাত্রা নয়')}</b><span>{t('AgroOrbit will never name a chemical dose. Too many sprays cost money and harm the soil and fish in the haor.', 'অ্যাগ্রোঅরবিট কখনো রাসায়নিকের মাত্রা বলবে না। বেশি স্প্রেতে টাকা নষ্ট হয়, মাটি ও হাওরের মাছের ক্ষতি হয়।')}</span></div>
            <p className="src">{t('Rice leaves only. Other plants and objects are usually answered "not a rice leaf" or "not sure", but not always.', 'শুধু ধানপাতা। অন্য গাছ বা জিনিসের ছবিতে সাধারণত "ধানপাতা নয়" বা "নিশ্চিত নয়" বলে, তবে সবসময় নয়।')}</p></> : failed ? <>
            <p className="leaf-warn" role="alert">{t('The server could not check this photo. It may be asleep, or the file is not a clear JPEG, PNG or WebP under 10 MB.', 'সার্ভার এই ছবি পরীক্ষা করতে পারেনি। সার্ভার ঘুমিয়ে থাকতে পারে, অথবা ফাইলটি ১০ মেগাবাইটের কম পরিষ্কার জেপিইজি, পিএনজি বা ওয়েবপি নয়।')}</p>
            <button className="btn" onClick={() => load(last.current ?? undefined)}><RotateCw size={16} aria-hidden /> {t('Try again', 'আবার চেষ্টা করুন')}</button></> : photo ? null : <>
            <div className="res-head"><span className="badge warn">{t('Sample result, not a diagnosis', 'নমুনা ফলাফল, রোগ নির্ণয় নয়')}</span><h2>{L(c.name)}</h2><i>{c.latin}</i></div>
            <Leaf kind={c.spots} />
            <p>{L(c.look)}</p>
            <h3>{t('What to do first', 'প্রথমে যা করবেন')}</h3>
            <ol className="todo">{c.steps.map((s, i) => <li key={i}><b>{n(i + 1)}</b>{L(s)}</li>)}</ol>
            <div className="spray"><b>{t('Spray only if needed', 'প্রয়োজন হলেই স্প্রে')}</b><span>{t('AgroOrbit will never name a chemical dose. Too many sprays cost money and harm the soil and fish in the haor.', 'অ্যাগ্রোঅরবিট কখনো রাসায়নিকের মাত্রা বলবে না। বেশি স্প্রেতে টাকা নষ্ট হয়, মাটি ও হাওরের মাছের ক্ষতি হয়।')}</span></div>
            <p className="src">{t('Based on BRRI and IRRI Rice Knowledge Bank guidance. Confirm with your local agriculture officer.', 'ব্রি ও ইরি রাইস নলেজ ব্যাংকের নির্দেশনা অনুযায়ী। স্থানীয় কৃষি কর্মকর্তার সঙ্গে মিলিয়ে নিন।')}</p></>}
        </section>
      </div>
      <div className="wrap stack weather-wrap">
        <Forecast />
      </div>
    </>
  );
}

/** Live 5-day forecast from Open-Meteo, straight from the browser. Never shows example numbers. */
function Forecast() {
  const { t, n, lang } = useApp();
  const [f, setF] = useState<Live | null | 'loading'>('loading');
  const load = (fresh = false) => { setF('loading'); fetchForecast(fetch, Date.now, fresh).then(setF); };
  useEffect(() => { load(); }, []);
  const head = <div className="res-head">{f && f !== 'loading' && f.saved ? <span className="badge warn">{t('Saved forecast', 'সংরক্ষিত পূর্বাভাস')}</span> : <span className="badge ok">{t('Live forecast', 'সরাসরি পূর্বাভাস')}</span>}<h2>{f && f !== 'loading' && f.days.length < 5 ? t(`Next ${f.days.length} days near Sunamganj, and what to do`, `সুনামগঞ্জের কাছে আগামী ${n(f.days.length)} দিন, এবং যা করবেন`) : t('Next five days near Sunamganj, and what to do', 'সুনামগঞ্জের কাছে আগামী পাঁচ দিন, এবং যা করবেন')}</h2></div>;
  if (f === 'loading') return <section className="panel" aria-busy="true">{head}<p className="checking"><i /><i /><i /> {t('Loading the forecast…', 'পূর্বাভাস আসছে…')}</p></section>;
  if (!f) return <section className="panel">{head}<p className="leaf-warn" role="alert">{t('Forecast unavailable.', 'পূর্বাভাস পাওয়া যাচ্ছে না।')}</p><button type="button" className="btn ghost" onClick={() => load(true)}><RotateCw size={16} aria-hidden /> {t('Try again', 'আবার চেষ্টা করুন')}</button></section>;
  const heavy = heavyDays(f.days);
  const names = heavy.map(d => weekday(d.date, lang)).join(', ');
  const when = new Date(f.at).toLocaleString(lang === 'bn' ? 'bn-BD' : 'en-GB', { timeZone: 'Asia/Dhaka', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', day: 'numeric', month: 'short' });
  return (
    <section className="panel">
      {head}
      <ol className="days">{f.days.map(d => { const Icon = d.rain >= HEAVY_MM ? CloudRain : d.rain >= 1 ? CloudSun : Sun; return <li key={d.date} className={d.rain >= HEAVY_MM ? 'wet' : ''}><span>{weekday(d.date, lang)}</span><Icon size={34} aria-hidden /><b>{n(d.rain.toFixed(1))} {t('mm', 'মিমি')}</b><small><Droplets size={14} aria-hidden /> {n(Math.round(d.hum))}%</small><small><Wind size={14} aria-hidden /> {n(Math.round(d.wind))} {t('km/h', 'কিমি/ঘ')}</small></li>; })}</ol>
      {f.saved && <div role="status"><p className="leaf-warn">{t(`Live forecast unavailable. Showing the forecast saved at ${when}.`, `সরাসরি পূর্বাভাস পাওয়া যাচ্ছে না। ${when}-এ সংরক্ষিত পূর্বাভাস দেখানো হচ্ছে।`)}</p><button type="button" className="btn ghost" onClick={() => load(true)}><RotateCw size={16} aria-hidden /> {t('Try again', 'আবার চেষ্টা করুন')}</button></div>}
      {heavy.length ? <ul className="advice">
        <li><b>{t(`Do not spray on ${names}.`, `${names} স্প্রে করবেন না।`)}</b> {t(`${HEAVY_MM} mm or more of rain is forecast; it would wash the spray off.`, `${n(HEAVY_MM)} মিমি বা বেশি বৃষ্টির পূর্বাভাস; স্প্রে ধুয়ে যাবে।`)}</li>
        <li><b>{t(`Clear the drains before ${weekday(heavy[0].date, 'en')}.`, `${weekday(heavy[0].date, 'bn')}-এর আগে নালা পরিষ্কার করুন।`)}</b> {t('Heavy rain can flood low plots.', 'ভারী বৃষ্টিতে নিচু জমি ডুবতে পারে।')}</li>
      </ul> : <p>{t(`No heavy rain (${HEAVY_MM} mm or more in a day) is expected in the next ${f.days.length === 5 ? 'five' : f.days.length} days.`, `আগামী ${n(f.days.length)} দিনে ভারী বৃষ্টি (দিনে ${n(HEAVY_MM)} মিমি বা বেশি) আশা করা হচ্ছে না।`)}</p>}
      <p className="src">{t(`This is a simple rule (${HEAVY_MM} mm of rain in a day). Confirm with your agriculture officer.`, `এটি একটি সরল নিয়ম (দিনে ${n(HEAVY_MM)} মিমি বৃষ্টি)। কৃষি কর্মকর্তার সঙ্গে মিলিয়ে নিন।`)}</p>
      <p className="src">{f.saved ? t('Saved', 'সংরক্ষিত') : t('Updated', 'হালনাগাদ')} {when} · <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">{t('Weather data by Open-Meteo.com', 'আবহাওয়ার তথ্য: Open-Meteo.com')}</a></p>
    </section>
  );
}
