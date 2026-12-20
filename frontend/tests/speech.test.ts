// Run: npm test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { pickVoice, sentences, speak, speechOf, stopSpeech } from '../src/speech.ts';

const v = (lang: string, name = lang) => ({ lang, name }) as SpeechSynthesisVoice;
class Utt { text: string; voice: unknown = null; lang = ''; onend: (() => void) | null = null; onerror: (() => void) | null = null; constructor(t: string) { this.text = t; } }
const synth = (voices: SpeechSynthesisVoice[]) => {
  const s = { spoken: [] as Utt[], cancels: 0, voices, getVoices: () => s.voices, speak: (u: Utt) => { s.spoken.push(u); }, cancel: () => { s.cancels++; }, addEventListener: () => {}, removeEventListener: () => {} };
  return s;
};

test('splits on । . ? ! but never inside 2.89 or ২.৮৯, and drops symbols', () => {
  assert.deepEqual(sentences('Yield is 2.89 t/ha. Good? Yes! আমন ভালো। স্কোর ৮২.৬ → ৭৬.৬।'),
    ['Yield is 2.89 t/ha.', 'Good?', 'Yes!', 'আমন ভালো।', 'স্কোর ৮২.৬ ৭৬.৬।']);
  assert.deepEqual(sentences('No end mark'), ['No end mark']);
  assert.deepEqual(sentences(' * → '), []);
});

test('voice choice: bn-BD, then bn-IN; English voice for English; never English for Bangla', () => {
  assert.equal(pickVoice([v('en-US'), v('bn-IN'), v('bn-BD')], 'bn')!.lang, 'bn-BD');
  assert.equal(pickVoice([v('en-US'), v('bn_IN')], 'bn')!.lang, 'bn_IN');
  assert.equal(pickVoice([v('en-US'), v('hi-IN')], 'bn'), null);
  assert.equal(pickVoice([v('bn-BD'), v('en-GB')], 'en')!.lang, 'en-GB');
});

test('reads one sentence per utterance in the answer language', async () => {
  const s = synth([v('en-US'), v('bn-BD')]);
  assert.equal(await speak(s, Utt as never, 'এক। দুই ২.৫।', 'bn', () => {}), 'speaking');
  assert.deepEqual(s.spoken.map(u => u.text), ['এক।', 'দুই ২.৫।']);
  assert.equal((s.spoken[0].voice as SpeechSynthesisVoice).lang, 'bn-BD');
});

test('no Bangla voice: nothing is spoken', async () => {
  const s = synth([v('en-US')]);
  assert.equal(await speak(s, Utt as never, 'এক।', 'bn', () => {}), 'no-voice');
  assert.equal(s.spoken.length, 0);
});

test('stop cancels, and starting one stops the other; a stopped answer never reports done', async () => {
  const s = synth([v('en-US')]);
  let done = 0;
  await speak(s, Utt as never, 'One. Two.', 'en', () => done++);
  const first = s.spoken.at(-1)!;
  await speak(s, Utt as never, 'Three.', 'en', () => done++);
  assert.ok(s.cancels >= 2);
  first.onend!(); // old answer's end arrives late: ignored
  assert.equal(done, 0);
  s.spoken.at(-1)!.onend!();
  assert.equal(done, 1);
  stopSpeech(s);
  assert.equal(s.cancels >= 3, true);
});

test('no speech support: speechOf gives null', () => {
  assert.equal(speechOf({}), null);
  assert.equal(speechOf({ speechSynthesis: {} }), null);
});
