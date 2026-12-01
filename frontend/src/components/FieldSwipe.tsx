import { Droplets, MoveHorizontal, Pause, Play, Sprout, Tractor } from 'lucide-react';
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';
import { CLIMATE, CROP_MONTHS, CROPS, rotation, type Rotation } from '../data';
import { cropAt, growthAt, ranked } from '../lib';
import { motionOn, tween } from '../motion';
import { useApp } from '../state';
import { FieldScene, Ribbon } from './FieldScene';

const STAGES = [['Seedling'], ['Growing'], ['Flowering'], ['Ripening']];

/** The same land under two rotations: drag the handle to compare, scrub the month below. */
export function FieldSwipe() {
  const { t, L, n, weights, motion } = useApp();
  const [pos, setPos] = useState(50);
  const [at, setAt] = useState(8);
  const [playing, setPlaying] = useState(() => motionOn());
  const stopIntro = useRef<() => void>(() => {});
  const box = useRef<HTMLDivElement>(null);
  const now = rotation('now');
  const top = ranked(weights).find(r => r.id !== 'now')!;
  // Months where both rotations look the same show nothing, so they are left out.
  const months = Array.from({ length: 24 }, (_, m) => m).filter(m => cropAt(now.crops, m) !== cropAt(top.crops, m));
  const month = months.reduce((best, m) => (Math.abs(m - at) < Math.abs(best - at) ? m : best), months[0]);
  const index = months.indexOf(month);
  const label = (r: Rotation) => { const c = cropAt(r.crops, month); return `${L(r.name)}: ${c ? L(CROPS[c].name) : t('no crop', 'ফসল নেই')}`; };

  // Opening sweep: the leading rotation slides over the current one, then rests half-way.
  useEffect(() => {
    if (!motionOn()) return;
    stopIntro.current = tween(1600, p => setPos(100 - 50 * p));
    return () => stopIntro.current();
  }, []);
  useEffect(() => { if (!motion) setPlaying(false); }, [motion]);
  useEffect(() => {
    if (!playing) return;
    const id = setTimeout(() => setAt(months[(index + 1) % months.length]), 2000);
    return () => clearTimeout(id);
  });
  const rain = CLIMATE.monthRain[(month + 6) % 12];
  const wetness = CLIMATE.monthWetness[(month + 6) % 12];
  const pick = (m: number) => { setPlaying(false); setAt(m); };

  const move = (e: PointerEvent) => {
    stopIntro.current();
    const r = box.current!.getBoundingClientRect();
    setPos(Math.max(0, Math.min(100, ((e.clientX - r.left) / r.width) * 100)));
  };
  const key = (e: KeyboardEvent) => {
    const step = { ArrowLeft: -5, ArrowRight: 5, Home: -100, End: 100 }[e.key];
    if (step === undefined) return;
    e.preventDefault();
    stopIntro.current();
    setPos(p => Math.max(0, Math.min(100, p + step)));
  };
  const when = `${L(CROP_MONTHS[month % 12])}, ${t('year', 'বছর')} ${n(Math.floor(month / 12) + 1)}`;

  return (
    <figure className="swipe">
      <div className="swipe-head"><span className="mono">{t('Sample field', 'নমুনা জমি')} · {t('Sunamganj', 'সুনামগঞ্জ')}</span><span className="mono">{when}</span></div>
      <div className="swipe-box" ref={box}
        onPointerDown={e => { e.currentTarget.setPointerCapture(e.pointerId); move(e); }}
        onPointerMove={e => { if (e.currentTarget.hasPointerCapture(e.pointerId)) move(e); }}>
        <FieldScene left={growthAt(now.crops, month)} right={growthAt(top.crops, month)} split={pos} rain={rain} wetness={wetness} />
        <span className="swipe-tag left">{label(now)}</span>
        <span className="swipe-tag right">{label(top)}</span>
        <div className="swipe-line" style={{ left: `${pos}%` }}>
          <button role="slider" aria-label={t('Compare current rotation with the leading one', 'বর্তমান ও এগিয়ে থাকা চক্র তুলনা')} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pos)} onKeyDown={key}><MoveHorizontal size={18} aria-hidden /></button>
        </div>
      </div>
      <div className="growth">
        {[now, top].map(r => { const g = growthAt(r.crops, month); const step = g ? STAGES.findIndex(s => s[0] === g.stage[0]) : -1; return (
          <div key={r.id}>
            <span>{g ? <Sprout size={15} aria-hidden /> : <Tractor size={15} aria-hidden />} {L(r.name)}</span><b>{g ? L(CROPS[g.crop].name) : t('No crop', 'ফসল নেই')}</b><small>{g ? L(g.stage) : t('Land open', 'জমি খালি')}</small>
            <div className="stages" aria-hidden>{STAGES.map((s, i) => <i key={s[0]} style={{ background: g && i <= step ? CROPS[g.crop].color : undefined }} />)}</div>
          </div>); })}
        <div><span><Droplets size={15} aria-hidden /> {t('Soil wetness', 'মাটির আর্দ্রতা')}</span><b>{n(Math.round(wetness * 100))}%</b><small>{t('Rain', 'বৃষ্টি')} {n(rain)} {t('mm', 'মিমি')}</small><div className="meter"><i className="water" style={{ width: `${wetness * 100}%` }} /></div></div>
      </div>
      <div className="ribbons">{[now, top].map(r => <div key={r.id}><span>{L(r.name)}</span><Ribbon crops={r.crops} month={month} pick={pick} /></div>)}</div>
      <div className="scrub-row"><button className="icon" onClick={() => setPlaying(p => !p)} aria-label={playing ? t('Pause months', 'মাস থামান') : t('Play months', 'মাস চালান')}>{playing ? <Pause size={16} aria-hidden /> : <Play size={16} aria-hidden />}</button>
      <label className="scrub"><span>{t('Month', 'মাস')}</span><input id="month" type="range" min={0} max={months.length - 1} value={index} aria-valuetext={when} onChange={e => { pick(months[+e.target.value]); }} /></label></div>
      <figcaption>{t('Only months where the two rotations differ are shown. Illustration: growth follows a simplified calendar; rain and root-zone wetness are NASA POWER monthly averages.', 'শুধু যে মাসে দুই চক্রে পার্থক্য আছে, সেগুলো দেখানো হয়। কল্পিত চিত্র: বৃদ্ধি সরলীকৃত পঞ্জিকা অনুযায়ী; বৃষ্টি ও মাটির গভীরের আর্দ্রতা নাসা পাওয়ারের মাসিক গড়।')}</figcaption>
    </figure>
  );
}
