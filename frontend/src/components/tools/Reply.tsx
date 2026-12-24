import { speechOf, speak, stopSpeech } from '../../speech';
import { Square, Volume2, BookOpen, Check, X } from 'lucide-react';
import { useState } from 'react';
import { useApp, type Message } from '../../state';

const CHECK_NAMES: Record<string, [string, string]> = {
  numbers_from_tools: ['Numbers from the rule engine', 'নিয়ম ইঞ্জিনের সংখ্যা'],
  source_present: ['Source shown', 'উৎস দেখানো'],
  language_matches: ['Same language', 'একই ভাষা'],
};

export const SPEECH = typeof window === 'undefined' ? null : speechOf(window);

/** Listen / Stop for one finished answer, in the answer's own language. Never plays by itself. */
function Listen({ text, lang, on, toggle }: { text: string; lang: 'en' | 'bn'; on: boolean; toggle: (on: boolean) => void }) {
  const [noVoice, setNoVoice] = useState(false);
  if (!SPEECH) return null;
  const say = (en: string, bn: string) => (lang === 'bn' ? bn : en);
  const press = async () => {
    if (on) { stopSpeech(SPEECH.synth); return toggle(false); }
    toggle(true);
    const r = await speak(SPEECH.synth, SPEECH.Utt, text, lang, () => toggle(false));
    if (r === 'no-voice') { setNoVoice(true); toggle(false); }
  };
  return <>
    <button type="button" className="btn ghost small" aria-pressed={on} onClick={press}>{on ? <Square size={14} aria-hidden /> : <Volume2 size={14} aria-hidden />} {on ? say('Stop', 'থামুন') : say('Listen', 'শুনুন')}</button>
    {noVoice && <small className="msg-note" role="status">{say('No Bangla voice in this browser. Try Microsoft Edge.', 'এই ব্রাউজারে বাংলা কণ্ঠ নেই। Microsoft Edge ব্যবহার করে দেখুন।')}</small>}
  </>;
}

export function Reply({ m, on = false, toggle = () => {} }: { m: Message; on?: boolean; toggle?: (on: boolean) => void }) {
  const { t } = useApp();
  if (!m.live) return <p className="msg app">{m.text}{m.fallback && <small className="msg-note">{t('The server did not answer, so this is the built-in reply.', 'সার্ভার উত্তর দেয়নি, তাই এটি ভেতরের উত্তর।')}</small>}</p>;
  const say = (en: string, bn: string) => (m.live!.language === 'bn' ? bn : en); // the answer's language, not the page's
  return (
    <div className="msg app live" lang={m.live.language}>
      <p>{m.text}</p>
      <Listen text={m.text} lang={m.live.language} on={on} toggle={toggle} />
      {m.live.sources.length > 0 && <ul className="chips" aria-label={say('Sources', 'উৎস')}>{m.live.sources.map(s => <li key={s.name}>{s.url ? <a href={s.url} target="_blank" rel="noreferrer"><BookOpen size={13} aria-hidden /> {s.name}</a> : <span><BookOpen size={13} aria-hidden /> {s.name}</span>}</li>)}</ul>}
      <ul className="checks-row">
        {m.live.checks.map(c => <li key={c.name} className={c.passed ? 'ok' : 'bad'}>{c.passed ? <Check size={13} aria-hidden /> : <X size={13} aria-hidden />} {say(...(CHECK_NAMES[c.name] ?? [c.name, c.name]))}</li>)}
        <li className="by">{m.live.model ? say('Written by Nemotron', 'নেমোট্রন লিখেছে') : say('Written by the rule engine template', 'নিয়ম ইঞ্জিনের ছাঁচে লেখা')}</li>
      </ul>
    </div>
  );
}
