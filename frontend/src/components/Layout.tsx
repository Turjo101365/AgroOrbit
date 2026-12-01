import { Info } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { useReveal } from '../motion';
import { useApp } from '../state';
import { Footer } from './Footer';
import { Header } from './Header';
import { NAV } from './nav';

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
      <div className="notice"><div className="wrap"><Info size={15} aria-hidden /><span><b>{t('Prototype', 'প্রোটোটাইপ')}</b> {t('Sample scores, no AI model connected', 'নমুনা স্কোর, কোনো এআই মডেল যুক্ত নেই')}</span></div></div>
      <Header />
      <main id="main" ref={main} tabIndex={-1}><div key={pathname} className={`page p-${pathname.slice(1) || 'home'}`}><Outlet /></div></main>
      <Footer />
    </>
  );
}
