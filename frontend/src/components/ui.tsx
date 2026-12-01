import { TriangleAlert } from 'lucide-react';
import { useRef, type CSSProperties, type ReactNode } from 'react';
import { CLIMATE, CROP_MONTHS, CROPS, MONTHS, type CropId, type Rotation } from '../data';
import { place, ranked, score } from '../lib';
import { Num, useFlip } from '../motion';
import { useApp } from '../state';
import { Art, type ArtName } from './Art';
import { Dawn } from './Dawn';

export function PageHead({ art, title, children }: { art: ArtName; title: string; children: ReactNode }) {
  return <><Dawn fixed /><div className="page-head"><div className="wrap"><div><h1>{title}</h1><p>{children}</p></div><Art name={art} /></div></div></>;
}

/** Reference layout: heading on the left, content on the right. */
export function Split({ id, title, lead, tint, children }: { id?: string; title: string; lead?: ReactNode; tint?: 'soft' | 'warm'; children: ReactNode }) {
  return (
    <section id={id} className={`band ${tint ?? ''}`}>
      <div className="wrap split"><div className="split-head"><h2>{title}</h2>{lead && <p>{lead}</p>}</div><div className="split-body">{children}</div></div>
    </section>
  );
}

export function Note({ children }: { children: ReactNode }) {
  return <p className="note"><TriangleAlert size={18} aria-hidden /><span>{children}</span></p>;
}

export function SampleNote() {
  const { t } = useApp();
  return <Note>{t('Rotation scores are sample values for this prototype. They are not field results.', 'রোটেশনের স্কোরগুলো প্রোটোটাইপের নমুনা মান, মাঠের ফলাফল নয়।')}</Note>;
}

export function Sequence({ crops }: { crops: CropId[] }) {
  const { L } = useApp();
  return <ol className="seq">{crops.map((c, i) => <li key={i} style={{ background: CROPS[c].color }}>{L(CROPS[c].name)}</li>)}</ol>;
}

export function Timeline({ crops }: { crops: CropId[] }) {
  const { t, L, n } = useApp();
  const placed = place(crops) ?? [];
  return (
    <div className="timeline">
      {[0, 1].map(y => (
        <div key={y}>
          <span className="mono">{t('Year', 'বছর')} {n(y + 1)}</span>
          <div className="track">
            {placed.filter(p => Math.floor(p.start / 24) === y).map(p => (
              <div key={p.start} className="blk" style={{ background: CROPS[p.crop].color, left: `${((p.start % 24) / 24) * 100}%`, width: `${((p.end - p.start) / 24) * 100}%` }}>{L(CROPS[p.crop].name)}</div>
            ))}
          </div>
          <div className="months">{CROP_MONTHS.map(m => <span key={m[0]}>{L(m)}</span>)}</div>
        </div>
      ))}
    </div>
  );
}

export function RankList({ limit }: { limit?: number }) {
  const { t, L, weights } = useApp();
  const list = useRef<HTMLOListElement>(null);
  useFlip(list, ranked(weights).map(r => r.id).join());
  if (!weights.some(w => w > 0)) return <Note>{t('Every priority is at zero, so there is nothing to rank by. Raise at least one slider.', 'সব অগ্রাধিকার শূন্য, তাই ক্রম করা যাচ্ছে না। অন্তত একটি স্লাইডার বাড়ান।')}</Note>;
  return (
    <ol className="rank" ref={list}>
      {ranked(weights).slice(0, limit).map((r: Rotation) => {
        const s = score(r, weights);
        return <li key={r.id} data-k={r.id}><div className="rank-top"><h3>{L(r.name)}</h3><b><Num value={s} digits={1} /></b></div><Sequence crops={r.crops} /><div className="bar"><i style={{ width: `${s}%` }} /></div></li>;
      })}
    </ol>
  );
}

export function RainByYear() {
  const { t, n } = useApp();
  const x = (i: number) => 56 + (i * 634) / 29, y = (v: number) => 250 - (v / 8000) * 225;
  return (
    <div className="scroll"><svg className="chart" viewBox="0 0 720 285" role="img" aria-label={t('Yearly rainfall from 1995 to 2024, in millimetres. It rises from 1,844 to 5,378.', '১৯৯৫ থেকে ২০২৪ সালের বার্ষিক বৃষ্টি, মিমি। ১৮৪৪ থেকে বেড়ে ৫৩৭৮।')}>
      {[0, 2000, 4000, 6000, 8000].map(k => <g key={k}><line x1="56" x2="690" y1={y(k)} y2={y(k)} /><text x="46" y={y(k) + 4} textAnchor="end">{n(k)}</text></g>)}
      <polygon points={`${x(0)},250 ${CLIMATE.rain.map((v, i) => `${x(i)},${y(v)}`).join(' ')} ${x(29)},250`} className="area" />
      <polyline points={CLIMATE.rain.map((v, i) => `${x(i)},${y(v)}`).join(' ')} className="line" pathLength={1} />
      {CLIMATE.rain.map((v, i) => <circle key={i} style={{ '--i': i } as CSSProperties} cx={x(i)} cy={y(v)} r="4"><title>{`${n(CLIMATE.firstYear + i)}: ${n(v)} ${t('mm', 'মিমি')}`}</title></circle>)}
      {[0, 5, 10, 15, 20, 25, 29].map(i => <text key={i} x={x(i)} y="275" textAnchor="middle">{n(CLIMATE.firstYear + i)}</text>)}
    </svg></div>
  );
}

export function ByMonth({ values, max, digits, label }: { values: number[]; max: number; digits: number; label: string }) {
  const { L, n } = useApp();
  return (
    <div className="scroll"><svg className="chart" viewBox="0 0 660 230" role="img" aria-label={label}>
      {values.map((v, i) => {
        const h = (v / max) * 165, x = 10 + i * 54;
        return <g key={i}><rect style={{ '--i': i } as CSSProperties} x={x} y={195 - h} width="40" height={h} /><text x={x + 20} y={188 - h} textAnchor="middle">{n(v.toFixed(digits))}</text><text x={x + 20} y="217" textAnchor="middle">{L(MONTHS[i])}</text></g>;
      })}
    </svg></div>
  );
}
