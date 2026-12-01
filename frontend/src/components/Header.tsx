import { Menu, Moon, Sun, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { Orbit } from '../motion';
import { useApp } from '../state';
import { NAV } from './nav';

export function Brand() {
  const { t } = useApp();
  return <Link to="/" className="brand"><span className="mark"><Orbit className="logo" /></span><span className="brand-text"><b>{t('AgroOrbit', 'অ্যাগ্রোঅরবিট')}</b><small>{t('Crop rotation planner', 'ফসল-চক্র পরিকল্পনা')}</small></span></Link>;
}

function LangSwitch() {
  const { lang, setLang, t } = useApp();
  return <div className="langs" role="group" aria-label={t('Language', 'ভাষা')}>
    {/* Each language is named in itself, so anyone can find theirs. */}
    <button lang="en" aria-pressed={lang === 'en'} onClick={() => setLang('en')}>EN</button>
    <button lang="bn" aria-pressed={lang === 'bn'} onClick={() => setLang('bn')}>বাং</button>
  </div>;
}

export function Header() {
  const { theme, setTheme, t, L } = useApp();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const bar = useRef<HTMLElement>(null);
  const drawer = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    const update = () => {
      const el = bar.current;
      if (!el) return;
      const room = document.documentElement.scrollHeight - innerHeight;
      el.style.setProperty('--read', String(room > 0 ? Math.min(1, scrollY / room) : 0));
      el.classList.toggle('raised', scrollY > 40);
    };
    update();
    addEventListener('scroll', update, { passive: true });
    addEventListener('resize', update);
    return () => { removeEventListener('scroll', update); removeEventListener('resize', update); };
  }, [pathname]);

  // The open menu is modal: it takes focus, keeps it, closes on Escape and stops the page scrolling behind it.
  useEffect(() => {
    if (!open) return;
    const panel = drawer.current!, back = button.current;
    panel.querySelector<HTMLElement>('a')?.focus();
    document.body.style.overflow = 'hidden';
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
      if (e.key !== 'Tab') return;
      const all = [...panel.querySelectorAll<HTMLElement>('a, button')], first = all[0], last = all[all.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    };
    const wide = matchMedia('(min-width: 1181px)');
    const close = () => { if (wide.matches) setOpen(false); };
    addEventListener('keydown', key);
    wide.addEventListener('change', close);
    return () => { removeEventListener('keydown', key); wide.removeEventListener('change', close); document.body.style.overflow = ''; back?.focus({ preventScroll: true }); };
  }, [open]);

  const themeButton = (
    <button className="round" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label={theme === 'dark' ? t('Switch to light theme', 'উজ্জ্বল থিম') : t('Switch to dark theme', 'গাঢ় থিম')}>
      {theme === 'dark' ? <Sun key="s" className="turn" size={18} aria-hidden /> : <Moon key="m" className="turn" size={18} aria-hidden />}
    </button>
  );

  return <>
    <header className="site-head" ref={bar}>
      <div className="wrap head-in">
        <Brand />
        <nav className="head-nav" aria-label={t('Main', 'প্রধান')}>{NAV.map(x => <NavLink key={x.to} to={x.to} end>{L(x.name)}</NavLink>)}</nav>
        <div className="tools">
          <LangSwitch />
          {themeButton}
          <button ref={button} className="round menu-button" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-expanded={open} aria-label={t('Open menu', 'মেনু খুলুন')}><Menu size={20} aria-hidden /></button>
        </div>
      </div>
      <i className="read" aria-hidden />
    </header>
    {open && <div className="drawer-back" onClick={e => { if (e.target === e.currentTarget) setOpen(false); }}>
      <div className="drawer" ref={drawer} role="dialog" aria-modal="true" aria-label={t('Menu', 'মেনু')}>
        <div className="drawer-top"><b>{t('Menu', 'মেনু')}</b><button className="round" onClick={() => setOpen(false)} aria-label={t('Close menu', 'মেনু বন্ধ করুন')}><X size={20} aria-hidden /></button></div>
        <nav aria-label={t('Main', 'প্রধান')}>{NAV.map(x => <NavLink key={x.to} to={x.to} end onClick={() => setOpen(false)}><x.icon size={20} aria-hidden /> {L(x.name)}</NavLink>)}</nav>
      </div>
    </div>}
  </>;
}
