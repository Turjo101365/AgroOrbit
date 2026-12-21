import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Dawn } from '../components/Dawn';
import { FieldSwipe } from '../components/FieldSwipe';
import { Impact } from '../components/Impact';
import { Note, RankList, SampleNote, Split } from '../components/ui';
import { SOURCES, type Pair } from '../data';
import { Num } from '../motion';
import { useApp } from '../state';

const STEPS: { title: Pair; text: Pair; link: Pair; to: string }[] = [
  { title: ['Pick your plot', 'জমি বেছে নিন'], text: ['Choose a plot, upload a photo of its soil report and enter the values.', 'জমি বাছুন, মাটির রিপোর্টের ছবি আপলোড করুন এবং মানগুলো লিখুন।'], link: ['Open Field', 'জমি খুলুন'], to: '/field' },
  { title: ['Lay out the seasons', 'মৌসুম সাজান'], text: ['Add crops to a two-year calendar. A crop with no open season left is refused.', 'দুই বছরের পঞ্জিকায় ফসল যোগ করুন। খালি মৌসুম না থাকলে ফসল বসবে না।'], link: ['Open Planner', 'প্ল্যানার খুলুন'], to: '/planner' },
  { title: ['Say what matters', 'অগ্রাধিকার ঠিক করুন'], text: ['Weigh climate, water, soil, crop fit and income. The ranking follows you.', 'জলবায়ু, পানি, মাটি, উপযোগিতা ও আয়ের গুরুত্ব দিন। ক্রম সেই অনুযায়ী বদলাবে।'], link: ['Compare rotations', 'চক্র তুলনা করুন'], to: '/compare' },
  { title: ['Take away the rain', 'বৃষ্টি কমিয়ে দেখুন'], text: ['Cut rainfall by 10 to 40% and see which plans stay above your safe line.', 'বৃষ্টি ১০ থেকে ৪০% কমিয়ে দেখুন কোন পরিকল্পনা নিরাপদ সীমার উপরে থাকে।'], link: ['Run the stress test', 'ঝুঁকি পরীক্ষা করুন'], to: '/stress' },
];
const LIMITS: { title: Pair; text: Pair }[] = [
  { title: ['Sample scores', 'নমুনা স্কোর'], text: ['Rotation scores and rain losses are examples, not field results.', 'রোটেশনের স্কোর ও বৃষ্টির ক্ষতি উদাহরণ, মাঠের ফলাফল নয়।'] },
  { title: ['Area climate', 'এলাকার জলবায়ু'], text: ['NASA POWER describes a wide area, not one field. The jump after 2015 needs checking against gauges.', 'নাসা পাওয়ার বড় এলাকার হিসাব দেয়, একটি জমির নয়। ২০১৫ সালের পরের বৃদ্ধি স্থানীয় মাপে যাচাই দরকার।'] },
  { title: ['Simplified calendar', 'সরলীকৃত পঞ্জিকা'], text: ['Season windows do not cover every variety. Confirm dates with BRRI, BARI or an extension officer.', 'সব জাতের সময় এতে নেই। ব্রি, বারি বা কৃষি কর্মকর্তার কাছে তারিখ নিশ্চিত করুন।'] },
  { title: ['Floods are simplified', 'বন্যা সরলীকৃত'], text: ['We check land type and season, not real flood forecasts. Deep haor land floods in the monsoon.', 'আমরা জমির ধরন ও মৌসুম দেখি, আসল বন্যার পূর্বাভাস নয়। গভীর হাওর বর্ষায় ডুবে যায়।'] },
];
const SDGS: { no: number; name: Pair; text: Pair }[] = [
  { no: 1, name: ['No poverty', 'দারিদ্র্য বিলোপ'], text: ['Target 1.5', 'লক্ষ্য ১.৫'] }, { no: 2, name: ['Zero hunger', 'ক্ষুধা মুক্তি'], text: ['Target 2.4', 'লক্ষ্য ২.৪'] },
  { no: 6, name: ['Clean water', 'নিরাপদ পানি'], text: ['Target 6.4', 'লক্ষ্য ৬.৪'] }, { no: 13, name: ['Climate action', 'জলবায়ু কার্যক্রম'], text: ['Target 13.1', 'লক্ষ্য ১৩.১'] }, { no: 15, name: ['Life on land', 'স্থলজ জীবন'], text: ['Target 15.3', 'লক্ষ্য ১৫.৩'] },
];

export function Overview() {
  const { t, L, n } = useApp();
  return (
    <>
      <section className="hero"><Dawn /><div className="wrap hero-in">
        <div className="hero-text">
          <span className="badge">{t('Aethermind 2026 · BRAC University', 'এথারমাইন্ড ২০২৬ · ব্র্যাক বিশ্ববিদ্যালয়')}</span>
          <h1>{t('Test next season before you ', 'বোনার আগেই পরের মৌসুম ')}<em>{t('plant it.', 'যাচাই করুন।')}</em></h1>
          <p className="lead">{t('Compare crop rotations for your own field, set what matters to you, and see which plan holds up when the rain changes.', 'নিজের জমির ফসল-চক্র তুলনা করুন, অগ্রাধিকার ঠিক করুন, আর দেখুন বৃষ্টি বদলালে কোন পরিকল্পনা টেকে।')}</p>
          <div className="actions"><Link className="btn" to="/compare">{t('Compare rotations', 'চক্র তুলনা করুন')} <ArrowRight size={17} aria-hidden /></Link><Link className="text-link" to="/#how">{t('How to use it', 'কীভাবে ব্যবহার করবেন')}</Link></div>
        </div>
        <FieldSwipe />
      </div></section>

      <div className="strip"><span className="mono">{t('Data sources', 'তথ্যের উৎস')}</span><div className="strip-view"><div className="strip-run">
        {[0, 1].map(k => <span key={k} aria-hidden={k === 1}>{SOURCES.map(s => <span key={s.url}>{L(s.name)}</span>)}</span>)}
      </div></div></div>

      <Split title={t('Rain here comes all at once.', 'এখানে বৃষ্টি একসঙ্গে আসে।')}>
        <p className="lead">{t('In Sunamganj, June averages 696 mm. November, December and January together average 47 mm. A rotation has to survive both.', 'সুনামগঞ্জে জুনে গড়ে ৬৯৬ মিমি বৃষ্টি হয়। নভেম্বর, ডিসেম্বর ও জানুয়ারি মিলিয়ে গড়ে ৪৭ মিমি। ফসল-চক্রকে দুটোই সামলাতে হয়।')}</p>
        <dl className="stats"><div><dt>{t('June average', 'জুনের গড়')}</dt><dd><Num value={696} /> <small>{t('mm', 'মিমি')}</small></dd></div><div><dt>{t('Nov to Jan', 'নভ থেকে জান')}</dt><dd><Num value={47} /> <small>{t('mm', 'মিমি')}</small></dd></div><div><dt>{t('Years of record', 'রেকর্ডের বছর')}</dt><dd><Num value={30} /></dd></div></dl>
        <p className="src">{t('Source: NASA POWER, 25.07°N 91.40°E, 1995 to 2024.', 'উৎস: নাসা পাওয়ার, ২৫.০৭°উ ৯১.৪০°পূ, ১৯৯৫ থেকে ২০২৪।')} <Link to="/climate">{t('See the record', 'রেকর্ড দেখুন')}</Link></p>
      </Split>

      <Split title={t('Where the rotations stand now.', 'চক্রগুলো এখন কোথায়।')} lead={t('Ranked with your current priorities.', 'আপনার বর্তমান অগ্রাধিকার অনুযায়ী।')} tint="soft"><RankList /><SampleNote /></Split>

      <Split id="how" title={t('Four steps, from plot to plan.', 'জমি থেকে পরিকল্পনা, চার ধাপে।')} lead={t('Everything you set carries through to the next step.', 'এক ধাপে যা ঠিক করবেন, পরের ধাপেও তা থাকবে।')}>
        <ol className="steps">{STEPS.map((s, i) => <li key={s.to}><b>{n(i + 1)}</b><div><h3>{L(s.title)}</h3><p>{L(s.text)}</p><Link className="text-link" to={s.to}>{L(s.link)} <ArrowRight size={15} aria-hidden /></Link></div></li>)}</ol>
      </Split>

      <Split title={t('What it can’t do.', 'যা এটি পারে না।')} tint="warm">
        <Note>{t('A result here is a what-if, never a forecast or a recommendation. The farmer decides.', 'এখানকার ফলাফল কল্পিত পরিস্থিতি, পূর্বাভাস বা সুপারিশ নয়। সিদ্ধান্ত কৃষকের।')}</Note>
        <dl className="limits">{LIMITS.map(x => <div key={x.title[0]}><dt>{L(x.title)}</dt><dd>{L(x.text)}</dd></div>)}</dl>
      </Split>

      <Impact />

      <Split title={t('Goals it aims to support.', 'যে লক্ষ্যে সহায়তা করতে চায়।')} lead={t('UN Sustainable Development Goals', 'জাতিসংঘের টেকসই উন্নয়ন লক্ষ্য')}>
        <ul className="sdgs">{SDGS.map(s => <li key={s.no}><b>{n(s.no)}</b><span>{L(s.name)}</span><small>{L(s.text)}</small></li>)}</ul>
      </Split>

      <Split title={t('Sources.', 'উৎস।')} tint="soft">
        <ul className="sources">{SOURCES.map(s => <li key={s.url}><a href={s.url} target="_blank" rel="noreferrer">{L(s.name)}</a><span>{L(s.use)}</span></li>)}</ul>
      </Split>
    </>
  );
}
