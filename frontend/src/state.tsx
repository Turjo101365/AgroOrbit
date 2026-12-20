import { createContext, useContext, useEffect, useMemo, useState, type Dispatch, type ReactNode, type SetStateAction } from 'react';
import { bnDigits } from './lib';
import type { CropId, Pair } from './data';

type Lang = 'en' | 'bn';
type Theme = 'light' | 'dark';
type Setter<T> = Dispatch<SetStateAction<T>>;
export interface Message {
  from: 'me' | 'app'; text: string;
  /** Set on replies from the server agent. */
  live?: { sources: { name: string; url: string }[]; checks: { name: string; passed: boolean }[]; model: boolean; language: Lang };
  fallback?: boolean;
}

/** A farmer's own report for one plot. Values are text exactly as typed until saved. */
export interface Soil { photo: string; name: string; ph: string; carbon: string; texture: string; done: boolean; server?: 'saving' | 'saved' | 'failed' }

interface App {
  lang: Lang; setLang: Setter<Lang>;
  theme: Theme; setTheme: Setter<Theme>;
  weights: number[]; setWeights: Setter<number[]>;
  motion: boolean; setMotion: Setter<boolean>;
  plot: number; setPlot: Setter<number>;
  soil: Partial<Record<number, Soil>>; setSoil: Setter<Partial<Record<number, Soil>>>;
  plan: CropId[]; setPlan: Setter<CropId[]>;
  chat: Message[]; setChat: Setter<Message[]>;
  t: (en: string, bn: string) => string;
  L: (p: Pair) => string;
  n: (x: number | string) => string;
}
const Ctx = createContext<App | null>(null);
export const DEFAULT_WEIGHTS = [25, 20, 25, 20, 10];

// Storage can be blocked, so it is only ever a convenience.
const load = (k: string): string | null => { try { return localStorage.getItem(k); } catch { return null; } };
const save = (k: string, v: string) => { try { localStorage.setItem(k, v); } catch { /* ignore */ } };

export function AppProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => (load('lang') === 'bn' ? 'bn' : 'en'));
  // Always opens in light, whatever the device setting; the choice is not remembered.
  const [theme, setTheme] = useState<Theme>('light');
  const [motion, setMotion] = useState(() => load('motion') !== 'off');
  const [weights, setWeights] = useState(DEFAULT_WEIGHTS);
  const [plot, setPlot] = useState(1);
  const [soil, setSoil] = useState<Partial<Record<number, Soil>>>({});
  const [plan, setPlan] = useState<CropId[]>(['aman', 'mung', 'boro']);
  const [chat, setChat] = useState<Message[]>([]);

  useEffect(() => { document.documentElement.lang = lang; save('lang', lang); }, [lang]);
  useEffect(() => { document.documentElement.dataset.theme = theme; }, [theme]);

  // Set during render so children read it in their first effects.
  document.documentElement.dataset.motion = motion ? 'on' : 'off';
  useEffect(() => {
    save('motion', motion ? 'on' : 'off');
    if (!motion) document.getAnimations().forEach(a => a.cancel());
  }, [motion]);

  const value = useMemo<App>(() => ({
    lang, setLang, theme, setTheme, motion, setMotion, weights, setWeights, plot, setPlot, soil, setSoil, plan, setPlan, chat, setChat,
    t: (en, bn) => (lang === 'bn' ? bn : en),
    L: p => p[lang === 'bn' ? 1 : 0],
    n: x => (lang === 'bn' ? bnDigits(x) : String(x)),
  }), [lang, theme, motion, weights, plot, soil, plan, chat]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useApp(): App {
  const v = useContext(Ctx);
  if (!v) throw new Error('useApp needs AppProvider');
  return v;
}
