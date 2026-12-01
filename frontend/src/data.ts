// Frontend-only prototype: everything here is fixed. Rotation scores, stress drops,
// and plots are samples. Soil values come only from the user. Climate numbers are from NASA POWER.

export type Pair = readonly [en: string, bn: string];
export type CropId = 'aman' | 'boro' | 'aus' | 'mustard' | 'mung' | 'wheat';
export type RotationId = 'now' | 'a' | 'b' | 'c';

/** Start window and length are in half-months, counted from 1 July. Simplified calendar. */
export interface Crop { name: Pair; color: string; early: number; late: number; length: number }
export const CROPS: Record<CropId, Crop> = {
  aman: { name: ['Aman rice', 'আমন ধান'], color: '#8fca7c', early: 1, late: 3, length: 8 },
  boro: { name: ['Boro rice', 'বোরো ধান'], color: '#5fb37a', early: 13, late: 15, length: 8 },
  aus: { name: ['Aus rice', 'আউশ ধান'], color: '#b5d67a', early: 18, late: 18, length: 6 },
  mustard: { name: ['Mustard', 'সরিষা'], color: '#edc94c', early: 9, late: 10, length: 6 },
  mung: { name: ['Mungbean', 'মুগডাল'], color: '#b9a5dd', early: 16, late: 18, length: 5 },
  wheat: { name: ['Wheat', 'গম'], color: '#dcb37a', early: 9, late: 11, length: 8 },
};
export const CROP_IDS = Object.keys(CROPS) as CropId[];

export const FACTORS: readonly Pair[] = [['Climate', 'জলবায়ু'], ['Water', 'পানি'], ['Soil', 'মাটি'], ['Crop fit', 'উপযোগিতা'], ['Income', 'আয়']];
export const DROPS = [0, 10, 20, 30, 40] as const;
export type Drop = (typeof DROPS)[number];
export interface Rotation { id: RotationId; name: Pair; crops: CropId[]; scores: number[]; loss: Record<Drop, number> }
export const ROTATIONS: Rotation[] = [
  { id: 'now', name: ['Current', 'বর্তমান'], crops: ['boro', 'aman', 'boro'], scores: [62, 50, 35, 85, 70], loss: { 0: 0, 10: 3, 20: 9, 30: 20, 40: 34 } },
  { id: 'a', name: ['Rotation A', 'রোটেশন ক'], crops: ['aman', 'mung', 'boro'], scores: [80, 85, 88, 82, 72], loss: { 0: 0, 10: 2, 20: 6, 30: 18, 40: 34 } },
  { id: 'b', name: ['Rotation B', 'রোটেশন খ'], crops: ['aman', 'mustard', 'boro'], scores: [75, 65, 75, 90, 88], loss: { 0: 0, 10: 2, 20: 6, 30: 16, 40: 31 } },
  { id: 'c', name: ['Rotation C', 'রোটেশন গ'], crops: ['aman', 'wheat', 'mung'], scores: [58, 62, 78, 70, 78], loss: { 0: 0, 10: 7, 20: 17, 30: 28, 40: 40 } },
];
export const rotation = (id: RotationId): Rotation => ROTATIONS.find(r => r.id === id)!;

export interface Plot { name: Pair; area: number; points: [number, number][] }
export const PLOTS: Plot[] = [
  { name: ['North plot', 'উত্তর জমি'], area: 0.42, points: [[0, 0], [205, 0], [180, 150], [0, 165]] },
  { name: ['Canal plot', 'খালের জমি'], area: 0.36, points: [[217, 0], [440, 0], [408, 136], [192, 149]] },
  { name: ['Home plot', 'বাড়ির জমি'], area: 0.28, points: [[452, 0], [620, 0], [620, 122], [420, 135]] },
  { name: ['East plot', 'পূর্ব জমি'], area: 0.51, points: [[0, 177], [179, 162], [155, 340], [0, 340]] },
  { name: ['Road plot', 'রাস্তার জমি'], area: 0.33, points: [[191, 161], [407, 148], [382, 340], [167, 340]] },
  { name: ['Pond plot', 'পুকুর জমি'], area: 0.24, points: [[419, 147], [620, 134], [620, 340], [394, 340]] },
];

/** NASA POWER monthly data, 25.07 N 91.40 E, 1995-2024. */
export const CLIMATE = {
  firstYear: 1995,
  rain: [1844, 1535, 2255, 2751, 2284, 2989, 2788, 2909, 2839, 3330, 3064, 2580, 3328, 2307, 2681, 3332, 2441, 2928, 2718, 2722, 3420, 5005, 7157, 4479, 5614, 6043, 4095, 5219, 4781, 5378],
  monthRain: [10, 29, 94, 313, 503, 696, 632, 558, 389, 233, 21, 16],
  monthWetness: [0.6, 0.53, 0.48, 0.55, 0.68, 0.83, 0.91, 0.93, 0.93, 0.89, 0.78, 0.69],
};
export const MONTHS: readonly Pair[] = [['Jan', 'জান'], ['Feb', 'ফেব'], ['Mar', 'মার্চ'], ['Apr', 'এপ্রি'], ['May', 'মে'], ['Jun', 'জুন'], ['Jul', 'জুল'], ['Aug', 'আগ'], ['Sep', 'সেপ'], ['Oct', 'অক্ট'], ['Nov', 'নভ'], ['Dec', 'ডিস']];
/** Month names in crop-year order, July first. */
export const CROP_MONTHS = [...MONTHS.slice(6), ...MONTHS.slice(0, 6)];

export const SOURCES: { name: Pair; use: Pair; url: string }[] = [
  { name: ['NASA POWER', 'নাসা পাওয়ার'], use: ['Rain, temperature and soil wetness. Used on the Climate page.', 'বৃষ্টি, তাপমাত্রা ও মাটির আর্দ্রতা। জলবায়ু পাতায় ব্যবহৃত।'], url: 'https://power.larc.nasa.gov/' },
  { name: ['NASA GPM IMERG', 'নাসা জিপিএম আইমার্গ'], use: ['Satellite rainfall. Planned.', 'স্যাটেলাইট বৃষ্টি। পরিকল্পিত।'], url: 'https://gpm.nasa.gov/data/imerg' },
  { name: ['NASA SMAP', 'নাসা স্ম্যাপ'], use: ['Soil moisture. Planned.', 'মাটির আর্দ্রতা। পরিকল্পিত।'], url: 'https://smap.jpl.nasa.gov/' },
  { name: ['NASA MODIS', 'নাসা মোডিস'], use: ['Vegetation index. Planned.', 'উদ্ভিদ সূচক। পরিকল্পিত।'], url: 'https://modis.gsfc.nasa.gov/' },
  { name: ['SoilGrids', 'সয়েলগ্রিডস'], use: ['Soil properties. Planned, access to confirm.', 'মাটির বৈশিষ্ট্য। পরিকল্পিত, প্রবেশাধিকার যাচাই বাকি।'], url: 'https://soilgrids.org/' },
  { name: ['BRRI', 'ব্রি'], use: ['Rice guides. Planned, terms to confirm.', 'ধানের নির্দেশিকা। পরিকল্পিত, শর্ত যাচাই বাকি।'], url: 'https://brri.gov.bd/' },
  { name: ['BARI', 'বারি'], use: ['Other crop guides. Planned, terms to confirm.', 'অন্য ফসলের নির্দেশিকা। পরিকল্পিত, শর্ত যাচাই বাকি।'], url: 'https://bari.gov.bd/' },
];
