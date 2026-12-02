import { CloudRain, CloudSun, Droplets, ImageUp, Sun, Trash2, Wind } from 'lucide-react';
import { useEffect, useRef, useState, type DragEvent } from 'react';
import { Note, PageHead } from '../components/ui';
import type { Pair } from '../data';
import { useApp } from '../state';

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
const DAYS: { day: Pair; Icon: typeof Sun; rain: number; hum: number; wind: number }[] = [
  { day: ['Today', 'আজ'], Icon: CloudSun, rain: 2, hum: 78, wind: 9 },
  { day: ['Tomorrow', 'আগামীকাল'], Icon: CloudRain, rain: 38, hum: 92, wind: 22 },
  { day: ['Day 3', 'তৃতীয় দিন'], Icon: CloudRain, rain: 24, hum: 94, wind: 14 },
  { day: ['Day 4', 'চতুর্থ দিন'], Icon: CloudSun, rain: 4, hum: 85, wind: 8 },
  { day: ['Day 5', 'পঞ্চম দিন'], Icon: Sun, rain: 0, hum: 70, wind: 7 },
];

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
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => () => { if (photo) URL.revokeObjectURL(photo); }, [photo]);
  const load = (file?: File) => {
    if (!file || (file.type && !file.type.startsWith('image/'))) return;
    setPhoto(URL.createObjectURL(file)); setChecking(true);
    window.setTimeout(() => setChecking(false), 900);
  };
  const drop = { onDragOver: (e: DragEvent) => { e.preventDefault(); setOver(true); }, onDragLeave: () => setOver(false), onDrop: (e: DragEvent) => { e.preventDefault(); setOver(false); load(e.dataTransfer.files[0]); } };
  const c = CASES[pick];
  const wet = DAYS.slice(1, 3).some(d => d.rain >= 20);
  return (
    <>
      <PageHead art="health" title={t('Crop health and weather', 'ফসলের স্বাস্থ্য ও আবহাওয়া')}>{t('Upload a photo of a sick leaf and see what a disease check will look like. This is a mockup: the photo is not analysed and every result is a sample.', 'অসুস্থ পাতার ছবি দিন এবং রোগ পরীক্ষা দেখতে কেমন হবে দেখুন। এটি নমুনা: ছবি বিশ্লেষণ হয় না, সব ফলাফল উদাহরণ।')}</PageHead>
      <div className="wrap grid2">
        <section className="panel">
          <h2>{t('1. Photo of the sick plant', '১. অসুস্থ গাছের ছবি')}</h2>
          <input ref={input} id="leaf-photo" className="sr" type="file" accept="image/*" aria-label={t('Leaf photo', 'পাতার ছবি')} onChange={e => { load(e.target.files?.[0]); e.target.value = ''; }} />
          {photo ? <figure className="shot"><img src={photo} alt={t('Your leaf photo', 'আপনার পাতার ছবি')} /><figcaption><span>{t('Stays in this browser tab, not sent anywhere', 'এই ট্যাবেই থাকে, কোথাও পাঠানো হয় না')}</span><button className="btn ghost" onClick={() => setPhoto('')}><Trash2 size={16} aria-hidden /> {t('Remove', 'মুছুন')}</button></figcaption></figure>
            : <label htmlFor="leaf-photo" className={over ? 'drop over' : 'drop'} {...drop}><ImageUp size={40} aria-hidden /><b>{t('Upload a photo of a sick leaf', 'অসুস্থ পাতার ছবি আপলোড করুন')}</b><span>{t('On a phone you can take the photo in the field.', 'ফোনে মাঠেই ছবি তুলতে পারবেন।')}</span><span className="btn">{t('Choose picture', 'ছবি বাছুন')}</span></label>}
          <h2>{t('2. See a sample result', '২. নমুনা ফলাফল দেখুন')}</h2>
          <div className="actions" role="group" aria-label={t('Sample disease', 'নমুনা রোগ')}>{(Object.keys(CASES) as CaseId[]).map(k => <button key={k} className="btn ghost" aria-pressed={k === pick} onClick={() => setPick(k)}>{L(CASES[k].name)}</button>)}</div>
          <Note>{t('Planned: Nemotron Super VL will read the photo and an agronomist will check unsure results. Nothing reads your photo today.', 'পরিকল্পনা: নিমোট্রন সুপার ভিএল ছবি পড়বে, অনিশ্চিত ফলাফল কৃষিবিদ দেখবেন। আজ কিছুই আপনার ছবি পড়ে না।')}</Note>
        </section>
        <section className="panel result" aria-live="polite" aria-busy={checking}>
          {checking ? <p className="checking"><i /><i /><i /> {t('Preparing a sample result', 'নমুনা ফলাফল তৈরি হচ্ছে')}</p> : <>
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
        <section className="panel">
          <div className="res-head"><span className="badge warn">{t('Sample forecast', 'নমুনা পূর্বাভাস')}</span><h2>{t('Next five days, and what to do', 'আগামী পাঁচ দিন, এবং যা করবেন')}</h2></div>
          <ol className="days">{DAYS.map(d => <li key={d.day[0]} className={d.rain >= 20 ? 'wet' : ''}><span>{L(d.day)}</span><d.Icon size={34} aria-hidden /><b>{n(d.rain)} {t('mm', 'মিমি')}</b><small><Droplets size={14} aria-hidden /> {n(d.hum)}%</small><small><Wind size={14} aria-hidden /> {n(d.wind)} {t('km/h', 'কিমি/ঘ')}</small></li>)}</ol>
          {wet && <ul className="advice">
            <li><b>{t('Do not spray tomorrow or on day 3.', 'আগামীকাল ও তৃতীয় দিনে স্প্রে করবেন না।')}</b> {t('Rain will wash it off, so the money is wasted.', 'বৃষ্টিতে ধুয়ে যাবে, টাকা নষ্ট হবে।')}</li>
            <li><b>{t('Clear the drains today.', 'আজই নালা পরিষ্কার করুন।')}</b> {t('Heavy rain can flood low plots.', 'ভারী বৃষ্টিতে নিচু জমি ডুবতে পারে।')}</li>
            <li><b>{t('Watch for blast after the rain.', 'বৃষ্টির পর ব্লাস্টের দিকে নজর রাখুন।')}</b> {t('Wet, humid days help it spread.', 'ভেজা, আর্দ্র দিনে এটি ছড়ায়।')}</li>
          </ul>}
          <p className="src">{t('Forecast numbers are examples. A live forecast source is still to be chosen; no weather data is fetched.', 'পূর্বাভাসের সংখ্যা উদাহরণ। সরাসরি পূর্বাভাসের উৎস এখনো ঠিক হয়নি; কোনো আবহাওয়ার তথ্য আনা হয় না।')}</p>
        </section>
      </div>
    </>
  );
}
