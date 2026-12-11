import { Check, CloudUpload, ImageUp, Loader, Pencil, Trash2 } from 'lucide-react';
import { api, serverPlot, useApi } from '../api';
import { useRef, useState, type DragEvent, type FormEvent } from 'react';
import { PLOTS, type Pair } from '../data';
import { enDigits } from '../lib';
import { useApp, type Soil } from '../state';
import { Note } from './ui';

const TEXTURES: Pair[] = [['Sandy', 'বেলে'], ['Sandy loam', 'বেলে দোআঁশ'], ['Loam', 'দোআঁশ'], ['Silt loam', 'পলি দোআঁশ'], ['Silty clay loam', 'পলি এঁটেল দোআঁশ'], ['Clay loam', 'এঁটেল দোআঁশ'], ['Clay', 'এঁটেল']];
const MAX_MB = 10;
const EMPTY: Soil = { photo: '', name: '', ph: '', carbon: '', texture: '', done: false };
type Problem = 'type' | 'size' | 'open' | null;

/** The photo stays in this browser tab. Nothing reads it, so the values are typed by the farmer. */
export function SoilReport() {
  const { t, L, n, plot, soil, setSoil } = useApp();
  const { status, plots } = useApi();
  const [problem, setProblem] = useState<Problem>(null);
  const [over, setOver] = useState(false);
  const [checked, setChecked] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const pick = useRef(0);
  const s = soil[plot];
  const save = (next: Partial<Soil>) => setSoil(all => ({ ...all, [plot]: { ...(all[plot] ?? EMPTY), ...next } }));

  const load = async (file: File | undefined) => {
    if (!file) return;
    const turn = ++pick.current;
    if (file.type && !file.type.startsWith('image/')) return setProblem('type');
    if (file.size > MAX_MB * 1024 * 1024) return setProblem('size');
    const url = URL.createObjectURL(file), img = new Image();
    img.src = url;
    const ok = await img.decode().then(() => true, () => false);
    if (!ok || turn !== pick.current) { URL.revokeObjectURL(url); if (!ok && turn === pick.current) setProblem('open'); return; }
    if (s?.photo) URL.revokeObjectURL(s.photo);
    setProblem(null); setChecked(false);
    // A new photo is a new report, so old values never carry over to it.
    setSoil(all => ({ ...all, [plot]: { ...EMPTY, photo: url, name: file.name } }));
  };
  const remove = () => {
    if (s?.photo) URL.revokeObjectURL(s.photo);
    pick.current++; setProblem(null); setChecked(false);
    setSoil(all => { const rest = { ...all }; delete rest[plot]; return rest; });
  };
  const drop = (e: DragEvent) => { e.preventDefault(); setOver(false); void load(e.dataTransfer.files[0]); };

  const num = (v: string) => (/^\d+(\.\d+)?$/.test(enDigits(v.trim())) ? Number(enDigits(v.trim())) : NaN);
  const badPh = !s || !(num(s.ph) >= 3.5 && num(s.ph) <= 9.5);
  const badCarbon = !!s?.carbon.trim() && !(num(s.carbon) >= 0 && num(s.carbon) <= 10);
  const upload = async (v: Soil) => {
    const sp = serverPlot(plots, PLOTS[plot].name[0]);
    if (status !== 'online' || !sp) return;
    save({ server: 'saving' });
    try {
      const blob = v.photo ? await fetch(v.photo).then(r => r.blob()) : null;
      await api.saveSoil(sp.id, blob, v.name, v.ph, v.carbon, v.texture);
      save({ server: 'saved' });
    } catch { save({ server: 'failed' }); }
  };
  const submit = (e: FormEvent) => {
    e.preventDefault(); setChecked(true);
    if (badPh || badCarbon || !s) return;
    const v = { ...s, done: true, ph: String(num(s.ph)), carbon: s.carbon.trim() ? String(num(s.carbon)) : '', server: undefined };
    save(v); void upload(v);
  };

  const picker = <input ref={input} id="soil-photo" className="sr" type="file" accept="image/*" aria-label={t('Soil report photo', 'মাটির রিপোর্টের ছবি')} onChange={e => { void load(e.target.files?.[0]); e.target.value = ''; }} />;
  const error = <div role="alert">{problem && <Note>{{
    type: t('That file is not a picture. Choose a JPG, PNG or WebP photo.', 'ফাইলটি ছবি নয়। একটি জেপিজি, পিএনজি বা ওয়েবপি ছবি বাছুন।'),
    size: t(`That picture is larger than ${MAX_MB} MB. Choose a smaller one.`, `ছবিটি ${n(MAX_MB)} এমবির চেয়ে বড়। ছোট একটি ছবি বাছুন।`),
    open: t('This browser could not open that picture. Try a JPG or PNG.', 'এই ব্রাউজার ছবিটি খুলতে পারেনি। জেপিজি বা পিএনজি দিয়ে চেষ্টা করুন।'),
  }[problem]}</Note>}</div>;
  const dropProps = { onDragOver: (e: DragEvent) => { e.preventDefault(); setOver(true); }, onDragLeave: () => setOver(false), onDrop: drop };

  if (!s) return <>
    {picker}
    <label htmlFor="soil-photo" className={over ? 'drop over' : 'drop'} {...dropProps}>
      <ImageUp size={44} strokeWidth={1.5} aria-hidden />
      <b>{t('Upload a photo of your soil report', 'মাটির রিপোর্টের ছবি আপলোড করুন')}</b>
      <span>{t('Drag a picture here, or choose one. On a phone you can take a photo.', 'এখানে ছবি টেনে আনুন বা বেছে নিন। ফোনে ছবি তুলতেও পারবেন।')}</span>
      <span className="btn">{t('Choose picture', 'ছবি বাছুন')}</span>
      <small>{t(`JPG, PNG or WebP, up to ${MAX_MB} MB`, `জেপিজি, পিএনজি বা ওয়েবপি, সর্বোচ্চ ${n(MAX_MB)} এমবি`)}</small>
    </label>
    {error}
    <p className="src">{status === 'online'
      ? t('When you save the values, the photo and values are sent to the AgroOrbit server for this plot.', 'তথ্য রাখলে ছবি ও তথ্য এই জমির জন্য অ্যাগ্রোঅরবিট সার্ভারে পাঠানো হয়।')
      : t('The photo stays in this browser tab. It is not sent anywhere.', 'ছবিটি এই ব্রাউজার ট্যাবেই থাকে। কোথাও পাঠানো হয় না।')}</p>
  </>;

  return <>
    {picker}
    <figure className={over ? 'shot over' : 'shot'} {...dropProps}>
      <img key={s.photo} src={s.photo} alt={t('Your soil report', 'আপনার মাটির রিপোর্ট')} />
      <figcaption><span>{s.name}</span>
        <button type="button" className="icon" onClick={() => input.current?.click()}><ImageUp size={15} aria-hidden /> {t('Change', 'বদলান')}</button>
        <button type="button" className="icon" onClick={remove}><Trash2 size={15} aria-hidden /> {t('Remove', 'মুছুন')}</button></figcaption>
    </figure>
    {error}
    {s.done ? <>
      <div className="actions"><span className="badge ok pop">{t('Entered by you', 'আপনার দেওয়া তথ্য')}</span>
        {s.server === 'saving' && <span className="src-pill wait"><Loader size={13} aria-hidden className="spin" /> {t('Saving to the server…', 'সার্ভারে রাখা হচ্ছে…')}</span>}
        {s.server === 'saved' && <span className="src-pill live pop"><CloudUpload size={13} aria-hidden /> {t('Saved and confirmed on the server', 'সার্ভারে রাখা ও নিশ্চিত')}</span>}
        {s.server === 'failed' && <button type="button" className="src-pill bad" onClick={() => void upload(s)}>{t('Not saved. Try again', 'রাখা যায়নি। আবার চেষ্টা')}</button>}
      </div>
      <dl className="facts">
        <dt>{t('pH', 'পিএইচ')}</dt><dd>{n(s.ph)}</dd>
        {s.texture && <><dt>{t('Texture', 'বুনট')}</dt><dd>{L(TEXTURES.find(x => x[0] === s.texture)!)}</dd></>}
        {s.carbon && <><dt>{t('Organic carbon', 'জৈব কার্বন')}</dt><dd>{n(s.carbon)}%</dd></>}
      </dl>
      <button type="button" className="btn ghost" onClick={() => save({ done: false })}><Pencil size={16} aria-hidden /> {t('Edit values', 'তথ্য বদলান')}</button>
    </> : <form className="soil-form" onSubmit={submit} noValidate>
      <p>{t('Copy the values printed on your report.', 'আপনার রিপোর্টে লেখা মানগুলো লিখুন।')}</p>
      <label><span>{t('pH', 'পিএইচ')} *</span><input id="soil-ph" inputMode="decimal" autoComplete="off" value={s.ph} onChange={e => save({ ph: e.target.value })} aria-required aria-invalid={checked && badPh} aria-describedby="soil-ph-err" /></label>
      <small id="soil-ph-err" className="err">{checked && badPh && t('Enter a pH between 3.5 and 9.5.', '৩.৫ থেকে ৯.৫-এর মধ্যে পিএইচ লিখুন।')}</small>
      <label><span>{t('Texture', 'বুনট')}</span><select id="soil-texture" value={s.texture} onChange={e => save({ texture: e.target.value })}><option value="">{t('Not on my report', 'রিপোর্টে নেই')}</option>{TEXTURES.map(x => <option key={x[0]} value={x[0]}>{L(x)}</option>)}</select></label>
      <label><span>{t('Organic carbon, %', 'জৈব কার্বন, %')}</span><input id="soil-carbon" inputMode="decimal" autoComplete="off" value={s.carbon} onChange={e => save({ carbon: e.target.value })} aria-invalid={checked && badCarbon} aria-describedby="soil-carbon-err" /></label>
      <small id="soil-carbon-err" className="err">{checked && badCarbon && t('Enter a percentage between 0 and 10, or leave it empty.', '০ থেকে ১০-এর মধ্যে শতাংশ লিখুন, বা খালি রাখুন।')}</small>
      <button className="btn"><Check size={17} aria-hidden /> {t('Save values', 'তথ্য রাখুন')}</button>
    </form>}
    <p className="src">{status === 'online'
      ? t('Saved values feed the soil check on the Planner page. Automatic photo reading is not connected yet.', 'রাখা তথ্য প্ল্যানার পাতার মাটি যাচাইয়ে ব্যবহার হয়। ছবি থেকে নিজে পড়া এখনও চালু নেই।')
      : t('Automatic photo reading is not connected. Without the server these values are cleared when you reload.', 'ছবি থেকে নিজে পড়া চালু নেই। সার্ভার ছাড়া পাতা রিলোড করলে এই তথ্য মুছে যায়।')}</p>
  </>;
}
