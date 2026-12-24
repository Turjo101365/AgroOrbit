import { Minus, X } from 'lucide-react';
import { api, serverPlot, useApi, useServer } from '../../api';
import { Note } from '../ui';
import { CROPS, PLOTS } from '../../data';
import { useApp } from '../../state';

/** A calendar date like "16 Jan" in the page's language; ISO dates are read as calendar days, not times. */
function day(iso: string, lang: 'en' | 'bn') {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString(lang === 'bn' ? 'bn-BD' : 'en-GB', { day: 'numeric', month: lang === 'bn' ? 'long' : 'short', timeZone: 'UTC' });
}

/** What the rules allow on this plot from today's date: open windows in the next 4 months, and refused crops. */
export function PlantNow() {
  const { t, L, n, lang, plot } = useApp();
  const { status, plots } = useApi();
  const sp = serverPlot(plots, PLOTS[plot].name[0]);
  const next = useServer(() => api.next(sp?.id), [sp?.id], 0);
  const title = <h2>{t('What can I plant next?', 'এরপর কী লাগাতে পারি?')}</h2>;
  if (status !== 'online' || !sp) return <section className="panel muted-panel">{title}<p className="src">{status !== 'offline' ? t('Waiting for the server…', 'সার্ভারের অপেক্ষা…') : t('The server is not connected, so planting dates cannot be checked now.', 'সার্ভার যুক্ত নেই, তাই এখন লাগানোর তারিখ যাচাই করা যাচ্ছে না।')}</p></section>;
  const d = next.data?.plot?.id === sp.id ? next.data : null;  // never show the last plot's crops under this plot's name
  const soon = d?.crops.filter(c => c.status !== 'refused' && c.slot - d.slot <= 8) ?? [];
  const refused = d?.crops.filter(c => c.status === 'refused') ?? [];
  return (
    <section className="panel" aria-busy={next.loading}>
      {title}
      {next.failed ? <Note>{t('The server could not load planting dates.', 'সার্ভার লাগানোর তারিখ আনতে পারেনি।')}</Note> : !d ? <div className="skeleton" aria-label={t('Loading', 'লোড হচ্ছে')}><i /><i /><i /></div> : <>
        <p className="src">{t('Today', 'আজ')} {day(d.today, lang)} · {L(PLOTS[plot].name)}</p>
        <h3>{t('Opening in the next 4 months', 'আগামী ৪ মাসে যা লাগানো যায়')}</h3>
        {soon.length ? <ul className="rule-list">{soon.map(c => (
          <li key={c.crop} className={c.status === 'risky' ? '' : 'ok'}><div className="rule-head"><span className="dot" style={{ background: CROPS[c.crop].color }} /><b>{L(CROPS[c.crop].name)}</b>
            <span className={`badge ${c.open_now ? 'ok' : ''}`}>{c.open_now ? t(`Open now, until ${day(c.closes, lang)}`, `এখন লাগানো যায়, ${day(c.closes, lang)} পর্যন্ত`) : t(`From ${day(c.opens, lang)} to ${day(c.closes, lang)}`, `${day(c.opens, lang)} থেকে ${day(c.closes, lang)}`)}</span>
            {c.status === 'risky' && <span className="badge warn">{t('Risky', 'ঝুঁকিপূর্ণ')}</span>}</div>
            {c.status === 'risky' && <ul>{c.checks.filter(k => k.name === 'water').map(k => <li key={k.name} className="skip"><Minus size={14} aria-hidden /><span>{n(L([k.reason_en, k.reason_bn]))}</span></li>)}</ul>}</li>))}</ul>
          : <p className="src">{t('No allowed crop opens in the next 4 months.', 'আগামী ৪ মাসে কোনো অনুমোদিত ফসল নেই।')}</p>}
        {refused.length > 0 && <><h3>{t('Refused on this plot', 'এই জমিতে বাতিল')}</h3><ul className="rule-list">{refused.map(c => <li key={c.crop} className="bad"><div className="rule-head"><span className="dot" style={{ background: CROPS[c.crop].color }} /><b>{L(CROPS[c.crop].name)}</b><span className="badge bad">{t(`From ${day(c.opens, lang)}`, `${day(c.opens, lang)} থেকে`)}</span></div><ul>{c.checks.filter(k => k.passed === false).map(k => <li key={k.name} className="bad"><X size={14} aria-hidden /><span>{n(L([k.reason_en, k.reason_bn]))}</span></li>)}</ul></li>)}</ul></>}
        <p className="src">{t('Simplified calendar. Confirm dates with your agriculture officer.', 'সরলীকৃত ক্যালেন্ডার। তারিখ আপনার কৃষি কর্মকর্তার কাছে নিশ্চিত করুন।')}</p>
      </>}
    </section>
  );
}
