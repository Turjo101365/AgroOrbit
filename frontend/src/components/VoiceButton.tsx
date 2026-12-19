import { Mic, MicOff } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useApp } from '../state';

/* The browser's own speech recognition (Chrome, Edge, Safari). NVIDIA hosts no Bangla speech-to-text that
   our key can use, so the words are recognised here and the server's NVIDIA model writes the answer. */
type Rec = {
  lang: string; interimResults: boolean; continuous: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onerror: ((e: { error: string }) => void) | null; onend: (() => void) | null;
  start(): void; stop(): void;
};
type RecClass = new () => Rec;
const SpeechRec = (window as unknown as { SpeechRecognition?: RecClass; webkitSpeechRecognition?: RecClass }).SpeechRecognition
  ?? (window as unknown as { webkitSpeechRecognition?: RecClass }).webkitSpeechRecognition;

/** Mic button that writes what you say into the question box. You still press Ask, so you can check it first. */
export function VoiceButton({ value, onText }: { value: string; onText: (text: string) => void }) {
  const { t, lang } = useApp();
  const [on, setOn] = useState(false);
  const [error, setError] = useState('');
  const rec = useRef<Rec | null>(null);
  useEffect(() => () => rec.current?.stop(), []);
  if (!SpeechRec) return null; // e.g. Firefox: typing still works
  const toggle = () => {
    if (on) { rec.current?.stop(); return; }
    const r = new SpeechRec();
    r.lang = lang === 'bn' ? 'bn-BD' : 'en-US';
    r.interimResults = true;
    r.continuous = false;
    const base = value.trim(); // speech is added after what was already typed, not over it
    r.onresult = e => onText([base, Array.from(e.results, res => res[0].transcript).join(' ').trim()].filter(Boolean).join(' '));
    r.onerror = e => setError(e.error === 'not-allowed' || e.error === 'service-not-allowed'
      ? t('Microphone permission was refused.', 'মাইক্রোফোনের অনুমতি দেওয়া হয়নি।')
      : e.error === 'network'
        ? t('Speech needs the internet in this browser. Please type instead.', 'এই ব্রাউজারে কথা চিনতে ইন্টারনেট লাগে। দয়া করে লিখুন।')
        : t('Could not hear that. Try again or type.', 'শোনা যায়নি। আবার চেষ্টা করুন বা লিখুন।'));
    r.onend = () => setOn(false);
    rec.current = r;
    setError('');
    setOn(true);
    r.start();
  };
  return (
    <>
      <button type="button" className={`btn ghost mic${on ? ' on' : ''}`} onClick={toggle} aria-pressed={on}
        aria-label={t('Speak your question', 'প্রশ্নটি বলুন')}>
        {on ? <MicOff size={16} aria-hidden /> : <Mic size={16} aria-hidden />}
      </button>
      <p className="mic-note" role="status">{error || (on ? t(
        'Listening… Your browser turns speech into text (Chrome uses Google’s speech service).',
        'শুনছি… আপনার ব্রাউজার কথাকে লেখায় রূপ দেয় (ক্রোম গুগলের সেবা ব্যবহার করে)।') : '')}</p>
    </>
  );
}
