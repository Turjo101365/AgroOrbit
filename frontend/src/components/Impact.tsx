import { ArrowUpRight, CheckCheck, Map, Sprout } from 'lucide-react';
import type { Pair } from '../data';
import { Num } from '../motion';
import { useApp } from '../state';
import { Note } from './ui';

const TARGETS: { value: number; unit: Pair; text: Pair; Icon: typeof Map }[] = [
  { value: 200, unit: [' ha', ' হেক্টর'], text: ['planned with a checked rotation', 'জমিতে যাচাই করা ফসল-চক্রের পরিকল্পনা'], Icon: Map },
  { value: 30, unit: ['%', '%'], text: ['of pilot farms plant a checked second crop', 'পাইলট খামারে যাচাই করা দ্বিতীয় ফসল'], Icon: Sprout },
  { value: 100, unit: ['%', '%'], text: ['of advice shows its water need and its source', 'পরামর্শে পানির চাহিদা ও উৎস দেখানো হবে'], Icon: CheckCheck },
];
const PATH: { stage: Pair; farms: Pair; text: Pair; size: number }[] = [
  { stage: ['Pilot', 'পাইলট'], farms: ['500 farms', '৫০০ খামার'], text: ['Three Sunamganj upazilas, with agriculture officers', 'সুনামগঞ্জের তিন উপজেলায়, কৃষি কর্মকর্তাদের সঙ্গে'], size: 1 },
  { stage: ['Break even', 'আয়-ব্যয় সমান'], farms: ['12,000 farms', '১২,০০০ খামার'], text: ['Across haor districts, through NGOs', 'হাওর জেলাগুলোতে, এনজিওর মাধ্যমে'], size: 2 },
  { stage: ['Scale', 'বিস্তার'], farms: ['50,000 farms', '৫০,০০০ খামার'], text: ['Add a district by loading its land and calendar data', 'নতুন জেলার জমি ও পঞ্জিকার তথ্য যোগ করে'], size: 3 },
];
const sprout = (x: number) => `M${x} 52V26m0 12c-7 0-8-6-8-9 5 0 8 3 8 9m0-4c7 0 8-6 8-9-5 0-8 3-8 9`;

/** The same SDG 2.4 targets and growth path as slide 7 of the pitch deck. */
export function Impact() {
  const { t, L, n } = useApp();
  return (
    <section id="impact" className="band impact"><div className="wrap">
      <div className="split-head"><h2>{t('SDG 2.4, measured, and the path to scale.', 'এসডিজি ২.৪: পরিমাপ ও বিস্তারের পথ।')}</h2></div>
      <div className="goal24 panel">
        <b aria-hidden>{n('2.4')}</b>
        <div>
          <h3>{t('Sustainable, resilient food production', 'টেকসই ও সহনশীল খাদ্য উৎপাদন')}</h3>
          <p>{t('Tracked by official indicator 2.4.1: the proportion of agricultural area under productive and sustainable agriculture.', 'আনুষ্ঠানিক সূচক ২.৪.১: উৎপাদনশীল ও টেকসই কৃষির আওতায় থাকা কৃষিজমির অনুপাত।')}</p>
          <a className="text-link" href="https://unstats.un.org/sdgs/metadata/?Text=&Goal=2&Target=2.4" target="_blank" rel="noreferrer">{t('UN indicator details', 'জাতিসংঘের সূচকের বিবরণ')} <ArrowUpRight size={15} aria-hidden /></a>
        </div>
      </div>
      <h3>{t('What the pilot will measure', 'পাইলটে যা মাপা হবে')}</h3>
      <ul className="targets">{TARGETS.map(x => <li className="panel" key={x.value}><x.Icon size={24} aria-hidden /><b><Num value={x.value} />{L(x.unit)}</b><span>{L(x.text)}</span></li>)}</ul>
      <h3>{t('Launch and growth', 'শুরু ও বিস্তার')}</h3>
      <ol className="path">{PATH.map(x => (
        <li className="panel" key={x.size}>
          <svg viewBox="0 0 120 54" aria-hidden>{Array.from({ length: x.size * 2 }, (_, i) => <path key={i} style={{ animationDelay: `${i * 0.2}s` }} d={sprout(12 + i * 19)} />)}</svg>
          <span className="mono">{L(x.stage)}</span><b>{L(x.farms)}</b><p>{L(x.text)}</p>
        </li>))}</ol>
      <Note>{t('These are our targets and planning assumptions, not results. No pilot has started.', 'এগুলো আমাদের লক্ষ্য ও পরিকল্পনার অনুমান, ফলাফল নয়। কোনো পাইলট শুরু হয়নি।')}</Note>
    </div></section>
  );
}
