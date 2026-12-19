import { ArrowRight, ArrowUp, FolderGit2, Pause, Play, Scale } from 'lucide-react';
import { Link } from 'react-router-dom';
import { SOURCES, type Pair } from '../data';
import { motionOn } from '../motion';
import { useApp } from '../state';
import { Brand } from './Header';
import { NAV } from './nav';

const REPO = 'https://github.com/Turjo101365/AgroOrbit';
const TEAM: Pair[] = [['Tanmoy Chowdhury Turjo', 'তন্ময় চৌধুরী তূর্য'], ['Prottoy Saha Dip', 'প্রত্যয় সাহা দীপ'], ['S.M. Sao Mio Rashid Sakin', 'এস.এম. সাও মিও রশিদ সাকিন'], ['Md. Thouhidul Islam', 'মো. তৌহিদুল ইসলাম']];
const GOALS = [['1', '#E5243B', '#fff'], ['2', '#DDA63A', '#10241a'], ['6', '#26BDE2', '#10241a'], ['13', '#3F7E44', '#fff'], ['15', '#56C02B', '#10241a']];

/** A row of rice standing on the footer's edge. */
function Crops() {
  return <svg className="foot-crops" viewBox="0 0 1440 74" preserveAspectRatio="xMidYMax slice" aria-hidden>
    {Array.from({ length: 66 }, (_, i) => { const x = i * 22 + 4, h = 34 + ((i * 17) % 26), k = ((i * 7) % 5) - 2; return <g key={i} className="foot-stalk" style={{ animationDelay: `${-(i % 9) * 0.4}s` }}>
      <path d={`M${x} 74Q${x + k} ${74 - h * 0.6} ${x + k * 3} ${74 - h}M${x} 74Q${x - 5} ${74 - h * 0.4} ${x - 10} ${74 - h * 0.62}M${x} 74Q${x + 6} ${74 - h * 0.4} ${x + 11} ${74 - h * 0.58}`} fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
      {i % 2 === 0 && <path d={`M${x + k * 3} ${74 - h}q${k < 0 ? -7 : 7} 1 ${k < 0 ? -10 : 10} 11`} fill="none" stroke="#d9ab3f" strokeWidth="4" strokeLinecap="round" />}
    </g>; })}
    <path d="M0 70H1440V74H0Z" fill="currentColor" />
  </svg>;
}

export function Footer() {
  const { t, L, n, motion, setMotion } = useApp();
  return (
    <footer className="site-foot">
      <Crops />
      <div className="foot-body"><div className="wrap">
        <div className="foot-cta">
          <h2>{t('Test your next rotation before you plant it.', 'বোনার আগেই পরের ফসল-চক্র যাচাই করুন।')}</h2>
          <div className="actions"><Link className="foot-btn" to="/planner">{t('Plan a rotation', 'চক্র সাজান')} <ArrowRight size={18} aria-hidden /></Link><Link className="foot-btn line" to="/field">{t('Pick your plot', 'জমি বেছে নিন')}</Link></div>
        </div>
        <div className="foot-grid">
          <div className="foot-about">
            <Brand />
            <p>{t('A crop-rotation planner with a rule engine, a checked AI helper and an experimental leaf photo check. Scores are samples: rules score, AI explains, and the farmer decides.', 'নিয়ম ইঞ্জিন, যাচাই করা এআই সহকারী ও পরীক্ষামূলক পাতার ছবি পরীক্ষাসহ ফসল-চক্র পরিকল্পনাকারী। স্কোরগুলো নমুনা; নিয়ম স্কোর দেয়, এআই ব্যাখ্যা করে, সিদ্ধান্ত কৃষকের।')}</p>
            <div className="foot-goals"><span>{t('UN goals it aims to support', 'জাতিসংঘের যে লক্ষ্যে সহায়তা করতে চায়')}</span><ul>{GOALS.map(([no, bg, fg]) => <li key={no} style={{ background: bg, color: fg }} aria-label={t(`SDG ${no}`, `এসডিজি ${n(no)}`)}>{n(no)}</li>)}</ul></div>
          </div>
          <nav aria-labelledby="foot-pages"><h3 id="foot-pages">{t('Explore', 'ঘুরে দেখুন')}</h3><ul>{NAV.map(x => <li key={x.to}><Link to={x.to}>{L(x.name)}</Link></li>)}</ul></nav>
          <nav aria-labelledby="foot-data"><h3 id="foot-data">{t('Data sources', 'তথ্যের উৎস')}</h3><ul>{SOURCES.map(s => <li key={s.url}><a href={s.url} target="_blank" rel="noreferrer">{L(s.name)}</a></li>)}</ul></nav>
          <div><h3>{t('Team Last Call', 'টিম লাস্ট কল')}</h3><ul>{TEAM.map((p, i) => <li key={p[0]}>{L(p)}{i === 0 && <small>{t('Team leader', 'দলনেতা')}</small>}</li>)}</ul>
            <div className="foot-event"><b>{t('Aethermind 2026', 'এথারমাইন্ড ২০২৬')}</b><span>{t('BRAC University', 'ব্র্যাক বিশ্ববিদ্যালয়')}</span></div></div>
        </div>
        <div className="foot-end">
          <p>© {n(2026)} {t('Tanmoy Chowdhury Turjo', 'তন্ময় চৌধুরী তূর্য')}</p>
          <div className="foot-links">
            <a href={REPO} target="_blank" rel="noreferrer"><FolderGit2 size={16} aria-hidden /> {t('Source code', 'সোর্স কোড')}</a>
            <a href={`${REPO}/blob/main/LICENSE`} target="_blank" rel="noreferrer"><Scale size={16} aria-hidden /> {t('MIT License', 'এমআইটি লাইসেন্স')}</a>
            <button onClick={() => setMotion(m => !m)}>{motion ? <Pause size={16} aria-hidden /> : <Play size={16} aria-hidden />} {motion ? t('Stop animations', 'অ্যানিমেশন থামান') : t('Play animations', 'অ্যানিমেশন চালান')}</button>
            <button className="foot-top" onClick={() => { scrollTo({ top: 0, behavior: motionOn() ? 'smooth' : 'auto' }); document.getElementById('main')?.focus({ preventScroll: true }); }}><ArrowUp size={16} aria-hidden /> {t('Back to top', 'উপরে যান')}</button>
          </div>
        </div>
      </div></div>
    </footer>
  );
}
