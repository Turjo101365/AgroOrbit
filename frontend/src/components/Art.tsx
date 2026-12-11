import type { CSSProperties } from 'react';
import { CLIMATE, CROP_MONTHS, CROPS, DROPS, MONTHS, PLOTS, ROTATIONS } from '../data';
import { after, place, ranked, score } from '../lib';
import { useApp } from '../state';

export type ArtName = 'field' | 'climate' | 'planner' | 'compare' | 'stress' | 'ask' | 'health';
const TINTS = ['#8fca7c', '#edc94c', '#b5d67a', '#5fb37a', '#dcb37a', '#7fc4b0'];
const LINES = { now: '#8a8f86', a: '#2f9e63', b: '#d49320', c: '#9574c4' };
const order = (i: number) => ({ '--i': i }) as CSSProperties;
const polar = (r: number, turn: number): [number, number] => [200 + r * Math.sin(turn * 2 * Math.PI), 160 - r * Math.cos(turn * 2 * Math.PI)];
const sector = (r0: number, r1: number, a: number, b: number) => {
  const p = [polar(r1, a), polar(r1, b), polar(r0, b), polar(r0, a)].map(x => x.map(v => v.toFixed(1)).join(' ')), big = b - a > 0.5 ? 1 : 0;
  return `M${p[0]}A${r1} ${r1} 0 ${big} 1 ${p[1]}L${p[2]}A${r0} ${r0} 0 ${big} 0 ${p[3]}Z`;
};

/** The plot chosen on this page, lifted out of the land. */
function FieldArt() {
  const { plot } = useApp();
  const iso = ([x, y]: [number, number], z = 0): string => `${(200 + (x - 310) * 0.36 - (y - 170) * 0.42).toFixed(1)},${(170 + (x - 310) * 0.19 + (y - 170) * 0.3 - z).toFixed(1)}`;
  return <>
    <ellipse cx="200" cy="200" rx="185" ry="88" fill="#1f5a3c" opacity=".14" />
    {PLOTS.map((p, i) => {
      const up = i === plot, cx = p.points.reduce((a, q) => a + q[0], 0) / 4, cy = p.points.reduce((a, q) => a + q[1], 0) / 4;
      return <g key={p.name[0]} className="art-pop" style={order(i)}><g className={up ? 'lift on' : 'lift'}>
        <polygon points={p.points.map(q => iso(q, -13)).join(' ')} fill="#6b4c2d" />
        {p.points.map((q, k) => { const r = p.points[(k + 1) % 4]; return <polygon key={k} points={[iso(q), iso(r), iso(r, -13), iso(q, -13)].join(' ')} fill="#82603a" />; })}
        <polygon points={p.points.map(q => iso(q)).join(' ')} fill={TINTS[i]} stroke="#fffbe8" strokeWidth={up ? 3 : 1} />
        {Array.from({ length: 9 }, (_, k) => { const [x, y] = iso([cx + ((k % 3) - 1) * 44, cy + (Math.floor(k / 3) - 1) * 34]).split(',').map(Number); return <path key={k} d={`M${x} ${y}v-13M${x} ${y - 4}l-5 -7M${x} ${y - 4}l5 -7`} stroke="#1f6038" strokeWidth="2.2" strokeLinecap="round" />; })}
      </g></g>;
    })}
  </>;
}

/** Average rain as twelve petals. Longer petals are wetter months. */
function ClimateArt() {
  const { L, n } = useApp();
  return <>
    <circle cx="200" cy="160" r="140" fill="none" stroke="currentColor" strokeOpacity=".15" strokeDasharray="3 7" />
    {CLIMATE.monthRain.map((v, i) => { const [x, y] = polar(149, (i + 0.5) / 12); return <g key={i}>
      <path className="art-bloom" style={order(i)} d={sector(54, 58 + (v / 696) * 78, i / 12 + 0.006, (i + 1) / 12 - 0.006)} fill={`color-mix(in srgb, #1f72ac ${Math.round((v / 696) * 100)}%, #a5dbe2)`} />
      <text x={x} y={y + 4} textAnchor="middle">{L(MONTHS[i])}</text></g>; })}
    <text className="art-big" x="200" y="172" textAnchor="middle">{n(CLIMATE.monthRain.reduce((a, b) => a + b, 0))}</text>
  </>;
}

/** The plan being built on this page, as a ring of two years. */
function PlannerArt() {
  const { L, n, t, plan } = useApp();
  return <>
    {[0, 1].map(y => <circle key={y} cx="200" cy="160" r={y ? 70 : 112} fill="none" stroke="currentColor" strokeOpacity=".12" strokeWidth="32" />)}
    {(place(plan) ?? []).map(p => { const y = Math.floor(p.start / 24), r = y ? 70 : 112; return <path key={p.start} className="art-pop" d={sector(r - 16, r + 16, (p.start % 24) / 24, ((p.start % 24) + p.end - p.start) / 24)} fill={CROPS[p.crop].color} stroke="#fffbe8" strokeWidth="2" />; })}
    {CROP_MONTHS.map((m, i) => { const [x, y] = polar(148, (i + 0.5) / 12); return <text key={i} x={x} y={y + 4} textAnchor="middle">{L(m)}</text>; })}
    <text className="art-big" x="200" y="160" textAnchor="middle">{n(plan.length)}</text><text x="200" y="182" textAnchor="middle">{t('crops', 'ফসল')}</text>
  </>;
}

/** Live podium: order and height follow the sliders. */
function CompareArt() {
  const { L, n, weights } = useApp();
  const list = ranked(weights);
  return <>
    <line x1="28" x2="372" y1="282" y2="282" stroke="currentColor" strokeOpacity=".3" strokeWidth="2" />
    {ROTATIONS.map(r => { const i = list.indexOf(r), s = score(r, weights), h = s * 2.1; return (
      <g key={r.id} className="slide" style={{ transform: `translateX(${36 + i * 86}px)` }}>
        <rect className="rise-bar" width="70" height="210" rx="10" y="72" fill={LINES[r.id]} style={{ transform: `scaleY(${h / 210})` }} />
        <g className="slide" style={{ transform: `translateY(${272 - h}px)` }}><text className="art-num" x="35" y="0" textAnchor="middle">{n(s.toFixed(0))}</text>{i === 0 && s > 0 && <path d="M18 -26l-4 -22 12 9 9 -14 9 14 12 -9 -4 22z" fill="#f2b52e" stroke="#b97d10" strokeWidth="1.5" />}</g>
        <text x="35" y="304" textAnchor="middle">{L(r.name)}</text>
      </g>); })}
  </>;
}

/** How each rotation's sample score falls as rain is taken away. */
function StressArt() {
  const { L, n, weights } = useApp();
  const x = (i: number) => 56 + i * 78, y = (v: number) => 268 - (v / 100) * 240;
  return <>
    {[25, 50, 75, 100].map(v => <g key={v}><line x1="56" x2="368" y1={y(v)} y2={y(v)} stroke="currentColor" strokeOpacity=".15" /><text x="46" y={y(v) + 4} textAnchor="end">{n(v)}</text></g>)}
    {DROPS.map((d, i) => <text key={d} x={x(i)} y="292" textAnchor="middle">{d ? `−${n(d)}%` : n(0)}</text>)}
    {ROTATIONS.map((r, k) => { const pts = DROPS.map((d, i) => `${x(i)},${y(after(r, weights, d))}`); return <g key={r.id}>
      <polyline className="art-line" style={order(k)} points={pts.join(' ')} pathLength={1} fill="none" stroke={LINES[r.id]} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      <circle className="art-pop" style={order(8 + k)} cx={x(4)} cy={y(after(r, weights, 40))} r="7" fill={LINES[r.id]} /></g>; })}
    {ROTATIONS.map((r, k) => <g key={r.id} transform={`translate(${20 + k * 92} 315)`}><circle r="5" cy="-4" fill={LINES[r.id]} /><text x="10">{L(r.name)}</text></g>)}
  </>;
}

/** A question going out and the reply growing from it. Both lines are real replies' subjects. */
function AskArt() {
  const { L, n, t, weights, chat } = useApp();
  const top = ranked(weights)[0];
  return <>
    <g className="art-say" style={order(0)}><path d="M118 34h232a18 18 0 0 1 18 18v42a18 18 0 0 1 -18 18h-18l-4 20 -24 -20h-186a18 18 0 0 1 -18 -18v-42a18 18 0 0 1 18 -18z" fill="#22543b" /><text x="234" y="80" textAnchor="middle" className="say-a">{t('Which one leads?', 'কোনটি এগিয়ে?')}</text></g>
    <g className="art-say" style={order(4)} key={chat.length}><path d="M50 152h250a18 18 0 0 1 18 18v84a18 18 0 0 1 -18 18h-190l-26 22 -4 -22h-30a18 18 0 0 1 -18 -18v-84a18 18 0 0 1 18 -18z" fill="#fffdf4" stroke="#d8c48d" strokeWidth="2" /><text x="60" y="194" className="say-b">{L(top.name)}</text><text x="60" y="246" className="say-c">{n(score(top, weights).toFixed(1))}</text>
      <path d="M262 246v-40M262 226q-26 -2 -30 -24q26 0 30 24M262 214q24 -2 28 -22q-24 0 -28 22" fill="#69b36b" stroke="#2c7a46" strokeWidth="3" strokeLinecap="round" /></g>
  </>;
}

/** A rice leaf under a magnifier: a sample disease check. */
function HealthArt() {
  return <g className="health-art">
    <path d="M40 210C120 120 250 100 360 120C270 170 150 220 40 210Z" fill="#5f9440" /><path d="M44 208C150 170 260 135 356 121" stroke="#3f6e2c" strokeWidth="3" fill="none" />
    {[[120, 178], [175, 160], [230, 146], [285, 134]].map(([x, y], i) => <path key={i} style={order(i)} className="spot" d={`M${x - 16} ${y}L${x} ${y - 7}L${x + 16} ${y}L${x} ${y + 7}Z`} fill="#8a5a2b" />)}
    <g className="lens"><circle cx="230" cy="146" r="54" fill="#ffffff2e" stroke="currentColor" strokeWidth="9" /><path d="M268 184l52 52" stroke="currentColor" strokeWidth="16" strokeLinecap="round" /></g>
  </g>;
}

const ARTS = { field: FieldArt, climate: ClimateArt, planner: PlannerArt, compare: CompareArt, stress: StressArt, ask: AskArt, health: HealthArt };
export function Art({ name }: { name: ArtName }) {
  const { t, n } = useApp();
  const Draw = ARTS[name];
  // Everything drawn here is also on the page as text or a control, so it is hidden from screen readers.
  const note = { field: t('Your chosen plot', 'আপনার বাছাই করা জমি'), climate: t(`Average rain by month, ${n(3494)} mm a year`, `মাসভিত্তিক গড় বৃষ্টি, বছরে ${n(3494)} মিমি`), planner: t('Outer ring year 1, inner ring year 2', 'বাইরের বলয় বছর ১, ভেতরের বলয় বছর ২'), compare: t('Sample scores, live', 'নমুনা স্কোর, সঙ্গে সঙ্গে'), stress: t('Sample score as rain falls', 'বৃষ্টি কমলে নমুনা স্কোর'), ask: t('Checked answer, sample score', 'যাচাই করা উত্তর, নমুনা স্কোর'), health: t('Sample check, no photo is read', 'নমুনা পরীক্ষা, ছবি পড়া হয় না') }[name];
  return <figure className={`art art-${name}`} aria-hidden><svg viewBox="0 0 400 324"><Draw /></svg><figcaption>{note}</figcaption></figure>;
}
