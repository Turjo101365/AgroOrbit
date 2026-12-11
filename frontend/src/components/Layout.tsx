import { CloudOff, Loader, RefreshCw, ServerCog } from 'lucide-react';
import { useApi } from '../api';
import { useEffect, useRef } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { useReveal } from '../motion';
import { useApp } from '../state';
import { Footer } from './Footer';
import { Header } from './Header';
import { NAV } from './nav';

/** Live connection to the AgroOrbit API. The site keeps working from built-in data when the server is away. */
function Status() {
  const { t } = useApp();
  const { status, retry } = useApi();
  const Icon = { waking: Loader, online: ServerCog, offline: CloudOff }[status];
  return (
    <div className={`notice ${status}`} role="status" aria-live="polite"><div className="wrap">
      <Icon size={18} aria-hidden className={status === 'waking' ? 'spin' : undefined} />
      <span>{{
        waking: <><b>{t('Connecting to the AgroOrbit server…', 'অ্যাগ্রোঅরবিট সার্ভারে যুক্ত হচ্ছে…')}</b> <small>{t('The free server sleeps when idle; waking it can take up to a minute.', 'বিনামূল্যের সার্ভার অলস থাকলে ঘুমায়; জাগতে এক মিনিট পর্যন্ত লাগতে পারে।')}</small></>,
        online: <><b>{t('Live: server rule engine and agent connected.', 'চালু: সার্ভারের নিয়ম ইঞ্জিন ও এজেন্ট যুক্ত।')}</b> <small>{t('Rotation scores are still sample values; RL results are simulated.', 'রোটেশনের স্কোর এখনও নমুনা মান; আরএল ফলাফল সিমুলেশন।')}</small></>,
        offline: <><b>{t('Server not reachable. Using the built-in copy.', 'সার্ভারে পৌঁছানো যাচ্ছে না। ভেতরের কপি চলছে।')}</b> <small>{t('Answers are scripted and nothing is saved.', 'উত্তর আগে লেখা, কিছু সংরক্ষণ হয় না।')}</small></>,
      }[status]}</span>
      {status === 'offline' && <button type="button" className="notice-retry" onClick={retry}><RefreshCw size={15} aria-hidden /> {t('Try again', 'আবার চেষ্টা')}</button>}
    </div></div>
  );
}

export function Layout() {
  const { t, L } = useApp();
  const main = useRef<HTMLElement>(null);
  const { pathname, hash, key } = useLocation();
  useReveal(main, pathname);
  // `key` changes on every link click, so choosing the current page again also returns to the top.
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [pathname, hash, key]);
  useEffect(() => {
    const page = NAV.find(x => x.to === pathname);
    document.title = `${page && pathname !== '/' ? `${L(page.name)} · ` : ''}${t('AgroOrbit', 'অ্যাগ্রোঅরবিট')}`;
  }, [pathname, t, L]);

  return (
    <>
      <a className="skip" href="#main">{t('Skip to content', 'মূল অংশে যান')}</a>
      <Status />
      <Header />
      <main id="main" ref={main} tabIndex={-1}><div key={pathname} className={`page p-${pathname.slice(1) || 'home'}`}><Outlet /></div></main>
      <Footer />
    </>
  );
}
