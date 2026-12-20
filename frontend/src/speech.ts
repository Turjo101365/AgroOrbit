/** Reads an answer aloud with the browser's own voice (speechSynthesis). Dependency-free so `npm test` can run it. */
type Voices = Pick<SpeechSynthesis, 'getVoices' | 'speak' | 'cancel' | 'addEventListener' | 'removeEventListener'>;
type UttClass = new (text: string) => SpeechSynthesisUtterance;

/** The browser's speech parts, or null when speech is not supported (then the button is hidden). */
export function speechOf(w: unknown): { synth: Voices; Utt: UttClass } | null {
  const x = w as { speechSynthesis?: Partial<Voices>; SpeechSynthesisUtterance?: UttClass };
  return typeof x?.speechSynthesis?.speak === 'function' && typeof x.SpeechSynthesisUtterance === 'function'
    ? { synth: x.speechSynthesis as Voices, Utt: x.SpeechSynthesisUtterance } : null;
}

/** One sentence at a time (some browsers cut off long speech). A dot between digits (2.89, ২.৮৯) is not an end. */
export function sentences(text: string): string[] {
  return text.replace(/[*#_`~|•→←↑↓►▶]+/g, ' ').replace(/\s+/g, ' ').trim()
    .split(/(?<=[।?!])\s*|(?<=\.)(?![0-9০-৯])\s*/)
    .map(s => s.trim()).filter(s => /[\p{L}\p{N}]/u.test(s));
}

/** Bangla: bn-BD, then bn-IN, then any Bangla voice; never an English voice. English: any English voice. */
export function pickVoice(voices: readonly SpeechSynthesisVoice[], lang: 'en' | 'bn'): SpeechSynthesisVoice | null {
  const tag = (v: SpeechSynthesisVoice) => v.lang.toLowerCase().replace('_', '-');
  for (const want of lang === 'bn' ? ['bn-bd', 'bn-in', 'bn'] : ['en-us', 'en-gb', 'en']) {
    const hit = voices.find(v => tag(v) === want || (want.length === 2 && tag(v).startsWith(`${want}-`)));
    if (hit) return hit;
  }
  return null;
}

let turn = 0; // each start or stop takes a new turn, so a late end from an old answer is ignored

export function stopSpeech(synth: Voices | null | undefined) { turn++; synth?.cancel(); }

/** Voices often load after the page: wait briefly for voiceschanged. */
const voicesOf = (synth: Voices) => new Promise<SpeechSynthesisVoice[]>(done => {
  const now = synth.getVoices();
  if (now.length) return done(now);
  const ready = () => { synth.removeEventListener('voiceschanged', ready); clearTimeout(timer); done(synth.getVoices()); };
  const timer = setTimeout(ready, 1500);
  synth.addEventListener('voiceschanged', ready);
});

export async function speak(synth: Voices, Utt: UttClass, text: string, lang: 'en' | 'bn', onDone: () => void): Promise<'speaking' | 'no-voice' | 'stopped'> {
  stopSpeech(synth);
  const me = turn;
  const voice = pickVoice(await voicesOf(synth), lang);
  if (me !== turn) return 'stopped';
  if (!voice) return 'no-voice';
  const parts = sentences(text);
  parts.forEach((s, i) => {
    const u = new Utt(s);
    u.voice = voice; u.lang = voice.lang;
    if (i === parts.length - 1) u.onend = u.onerror = () => { if (me === turn) onDone(); };
    synth.speak(u);
  });
  if (!parts.length) onDone();
  return 'speaking';
}
