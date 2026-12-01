import { CROPS, DROPS, ROTATIONS, rotation, type CropId, type Drop, type Pair, type Rotation } from './data';

export const score = (r: Rotation, weights: number[]): number => {
  const total = weights.reduce((a, b) => a + b, 0);
  return total ? r.scores.reduce((sum, v, i) => sum + v * weights[i], 0) / total : 0;
};
export const after = (r: Rotation, weights: number[], drop: Drop): number => Math.max(0, score(r, weights) - r.loss[drop]);
export const ranked = (weights: number[], drop: Drop = 0): Rotation[] =>
  [...ROTATIONS].sort((a, b) => after(b, weights, drop) - after(a, weights, drop));

/** Largest tested rain loss a rotation survives, or null if it is under the line already. */
export const margin = (r: Rotation, weights: number[], line: number): Drop | null => {
  let kept: Drop | null = null;
  for (const d of DROPS) {
    if (after(r, weights, d) < line) break;
    kept = d;
  }
  return kept;
};

export interface Placed { crop: CropId; start: number; end: number }
export const SLOTS = 48;
/** Puts each crop in its next open season over two years. Null when one does not fit. */
export function place(crops: CropId[]): Placed[] | null {
  const out: Placed[] = [];
  let free = 0;
  for (const crop of crops) {
    const { early, late, length } = CROPS[crop];
    let start: number | null = null;
    for (let y = 0; y < 2 && start === null; y++)
      for (let s = early + 24 * y; s <= late + 24 * y; s++) if (s >= free) { start = s; break; }
    if (start === null) return null;
    free = start + length;
    out.push({ crop, start, end: free });
  }
  return out;
}
/** Crop in the ground in the middle of a month (0 = July of year 1). */
export const cropAt = (crops: CropId[], month: number): CropId | null =>
  place(crops)?.find(p => p.start <= month * 2 + 1 && month * 2 + 1 < p.end)?.crop ?? null;

export interface Growth { crop: CropId; progress: number; stage: Pair }
/** Growth estimated only from how far through its calendar slot a crop is. */
export function growthAt(crops: CropId[], month: number): Growth | null {
  const p = place(crops)?.find(x => x.start <= month * 2 + 1 && month * 2 + 1 < x.end);
  if (!p) return null;
  const progress = (month * 2 + 1 - p.start) / (p.end - p.start);
  const stage: Pair = progress < 0.25 ? ['Seedling', 'চারা'] : progress < 0.55 ? ['Growing', 'বাড়ন্ত'] : progress <= 0.8 ? ['Flowering', 'ফুল'] : ['Ripening', 'পাকছে'];
  return { crop: p.crop, progress, stage };
}

export const isBangla = (s: string): boolean => /[ঀ-৿]/.test(s);
export const bnDigits = (s: string | number): string => String(s).replace(/\d/g, d => '০১২৩৪৫৬৭৮৯'[+d]);
export const enDigits = (s: string) => s.replace(/[০-৯]/g, d => String('০১২৩৪৫৬৭৮৯'.indexOf(d)));

/** Scripted reply. It reads the same sample scores as the screens; no AI model is involved. */
export function answer(question: string, weights: number[]): string {
  const bn = isBangla(question);
  const L = (p: Pair) => p[bn ? 1 : 0];
  const n = (x: number | string) => (bn ? bnDigits(x) : String(x));
  const pick = (en: string, b: string) => (bn ? b : en);
  const q = enDigits(question.toLowerCase());
  const now = rotation('now');
  const top = ranked(weights)[0];
  if (!weights.some(w => w > 0)) return pick('Every priority is at zero. Raise at least one slider on the Compare page.', 'সব অগ্রাধিকার শূন্য। তুলনা পাতায় অন্তত একটি স্লাইডার বাড়ান।');

  if (/rain|drought|dry|বৃষ্টি|খরা/.test(q)) {
    const asked = Number(q.match(/(\d+)\s*(%|percent|শতাংশ)/)?.[1] ?? 20);
    const d = DROPS.find(x => x === asked);
    if (d === undefined || d === 0) return pick('I can test 10, 20, 30 or 40% less rain.', 'আমি ১০, ২০, ৩০ বা ৪০% কম বৃষ্টি পরীক্ষা করতে পারি।');
    const best = ranked(weights, d)[0];
    const worst = [...ROTATIONS].sort((x, y) => y.loss[d] - x.loss[d])[0];
    return pick(`With ${d}% less rain, ${L(best.name)} ranks first at ${after(best, weights, d).toFixed(1)}. ${L(worst.name)} loses the most, ${worst.loss[d]} points.`,
      `বৃষ্টি ${n(d)}% কমলে ${L(best.name)} প্রথম, স্কোর ${n(after(best, weights, d).toFixed(1))}। ${L(worst.name)} সবচেয়ে বেশি হারায়, ${n(worst.loss[d])} পয়েন্ট।`);
  }
  if (/water|irrigat|পানি|সেচ/.test(q)) {
    const best = [...ROTATIONS].sort((x, y) => y.scores[1] - x.scores[1])[0];
    return pick(`${L(best.name)} has the best water score, ${best.scores[1]}. Your current rotation has ${now.scores[1]}.`,
      `${L(best.name)}-এর পানির স্কোর সবচেয়ে ভালো, ${n(best.scores[1])}। বর্তমান চক্রের ${n(now.scores[1])}।`);
  }
  if (/source|data|তথ্য|উৎস/.test(q))
    return pick('The climate record is NASA POWER, 1995 to 2024. Rotation scores and field details are sample values.', 'জলবায়ুর রেকর্ড নাসা পাওয়ার, ১৯৯৫ থেকে ২০২৪। রোটেশনের স্কোর ও জমির তথ্য নমুনা মান।');
  if (/why|first|best|rank|compare|current|কেন|প্রথম|ভালো|সেরা/.test(q))
    return pick(`${L(top.name)} ranks first at ${score(top, weights).toFixed(1)}. Your current rotation has ${score(now, weights).toFixed(1)}. On soil it is ${top.scores[2]} against ${now.scores[2]}, and on water ${top.scores[1]} against ${now.scores[1]}.`,
      `${L(top.name)} প্রথম, স্কোর ${n(score(top, weights).toFixed(1))}। বর্তমান চক্রের ${n(score(now, weights).toFixed(1))}। মাটিতে ${n(top.scores[2])} বনাম ${n(now.scores[2])}, পানিতে ${n(top.scores[1])} বনাম ${n(now.scores[1])}।`);
  return pick('I can answer about the ranking, water, less rain and data sources.', 'আমি ক্রম, পানি, কম বৃষ্টি ও তথ্যের উৎস নিয়ে উত্তর দিতে পারি।');
}
