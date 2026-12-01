import { Languages, Menu, Moon, Pause, Play, Sun, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { Orbit, useReveal } from '../motion';
import { useApp } from '../state';

const NAV = [
  ['/', 'Overview', 'সারসংক্ষেপ'], ['/field', 'Field', 'জমি'], ['/climate', 'Climate', 'জলবায়ু'], ['/planner', 'Planner', 'প্ল্যানার'],
  ['/compare', 'Compare', 'তুলনা'], ['/stress', 'Stress test', 'ঝুঁকি পরীক্ষা'], ['/ask', 'Ask AgroOrbit', 'জিজ্ঞাসা'],
] as const;

export function Layout() {
  const { lang, setLang, theme, setTheme, motion, setMotion, t } = useApp();
  const main = useRef<HTMLElement>(null);
  const [open, setOpen] = useState(false);
  const { pathname, hash } = useLocation();
  useReveal(main, pathname);
  useEffect(() => {
    setOpen(false);
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [pathname, hash]);
  useEffect(() => {
    const page = NAV.find(x => x[0] === pathname);
    document.title = `${page && pathname !== '/' ? `${t(page[1], page[2])} · ` : ''}${t('AgroOrbit', 'অ্যাগ্রোঅরবিট')}`;
  }, [pathname, t]);

  return (
    <>
      <a className="skip" href="#main">{t('Skip to content', 'মূল অংশে যান')}</a>
      <header className="top">
        <div className="wrap top-in">
          <Link to="/" className="brand"><Orbit className="logo" /><span>{t('AgroOrbit', 'অ্যাগ্রোঅরবিট')}</span></Link>
          <nav id="nav" className={open ? 'open' : ''} aria-label={t('Main', 'প্রধান')}>
            {NAV.map(([to, en, bn]) => <NavLink key={to} to={to} end>{t(en, bn)}</NavLink>)}
          </nav>
          <div className="tools">
            <span className="badge warn">{t('Sample scores', 'নমুনা স্কোর')}</span>
            <button className="icon" onClick={() => setLang(lang === 'en' ? 'bn' : 'en')} aria-label={t('বাংলায় দেখুন', 'Switch to English')}>
              <Languages size={16} aria-hidden /> {t('বাং', 'EN')}
            </button>
            <button className="icon" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label={theme === 'dark' ? t('Switch to light theme', 'উজ্জ্বল থিম') : t('Switch to dark theme', 'গাঢ় থিম')}>
              {theme === 'dark' ? <Sun key="s" className="turn" size={17} aria-hidden /> : <Moon key="m" className="turn" size={17} aria-hidden />}
            </button>
            <button className="icon menu" onClick={() => setOpen(o => !o)} aria-expanded={open} aria-controls="nav" aria-label={t('Menu', 'মেনু')}>
              {open ? <X size={18} aria-hidden /> : <Menu size={18} aria-hidden />}
            </button>
          </div>
        </div>
      </header>
      <main id="main" ref={main}><div key={pathname} className={`page p-${pathname.slice(1) || 'home'}`}><Outlet /></div></main>
      <footer>
        <div className="wrap foot">
          <div><strong>{t('AgroOrbit', 'অ্যাগ্রোঅরবিট')}</strong><p>{t('Frontend prototype. Scores are samples and no AI model is connected.', 'ফ্রন্টএন্ড প্রোটোটাইপ। স্কোরগুলো নমুনা, কোনো এআই মডেল যুক্ত নেই।')}</p></div>
          <div><strong>{t('Team Last Call', 'টিম লাস্ট কল')}</strong><p>{t('Tanmoy Chowdhury Turjo, Prottoy Saha Dip, S.M. Sao Mio Rashid Sakin, Md. Thouhidul Islam', 'তন্ময় চৌধুরী তূর্য, প্রত্যয় সাহা দীপ, এস.এম. সাও মিও রশিদ সাকিন, মো. তৌহিদুল ইসলাম')}</p></div>
          <div><strong>{t('Aethermind 2026', 'এথারমাইন্ড ২০২৬')}</strong><p>{t('BRAC University', 'ব্র্যাক বিশ্ববিদ্যালয়')}</p><button className="icon" onClick={() => setMotion(m => !m)}>{motion ? <Pause size={15} aria-hidden /> : <Play size={15} aria-hidden />} {motion ? t('Stop animations', 'অ্যানিমেশন থামান') : t('Play animations', 'অ্যানিমেশন চালান')}</button></div>
        </div>
      </footer>
    </>
  );
}
