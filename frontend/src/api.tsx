import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { CropId, Drop } from './data';

/** The AgroOrbit API on Render. Override with VITE_API_URL for local work, e.g. http://127.0.0.1:8000. */
export const API_URL = (import.meta.env.VITE_API_URL ?? 'https://agroorbit-api-drgu.onrender.com').replace(/\/$/, '');

export type ApiStatus = 'waking' | 'online' | 'offline';

export async function call<T>(path: string, init?: RequestInit & { json?: unknown }, timeoutMs = 30000): Promise<T> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const { json, ...rest } = init ?? {};
    const res = await fetch(API_URL + path, {
      ...rest,
      signal: ctl.signal,
      headers: json !== undefined ? { 'content-type': 'application/json', ...rest.headers } : rest.headers,
      body: json !== undefined ? JSON.stringify(json) : rest.body,
    });
    if (!res.ok) throw new Error(`${res.status} ${path}`);
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

// --- shapes returned by the API -----------------------------------------------------------------

export interface Check { name: string; passed: boolean | null; reason_en: string; reason_bn: string }
export interface Source { name: string; url: string }
export interface AgentReply {
  id: number; route: string; language: 'en' | 'bn'; answer: string; sources: Source[]; used_llm: boolean;
  checks: { attempt: number; results: { name: string; passed: boolean; detail: string }[] }[];
}
export interface ServerPlot { id: number; name_en: string; land_type: string; irrigation: boolean; area_ha: number }
export interface ScoredRotation { id: string; score: number; after: number; method: string }
export interface CropCheck { crop: CropId; start: number; end: number; allowed: boolean; checks: Check[] }
export interface RotationCheck { fits: boolean; misfit: CropId | null; allowed?: boolean; scores: number[] | null; crops: CropCheck[] }
export interface Proposal { crop: CropId | 'fallow'; rule_score?: number; allowed: boolean; checks: Check[] }
export interface PlanStep { crop: CropId | 'fallow'; start_slot: number; end_slot: number }
export interface ProposeReply {
  policy: string; simulated: boolean; proposals: Proposal[]; refused_by_rules: { crop: CropId; checks: Check[] }[];
  plan?: PlanStep[]; plan_value?: number; worst_case?: number; max_crops_per_year?: number; n_crops?: number;
}
export interface NextCrop { crop: CropId; name_en: string; name_bn: string; slot: number; opens: string; closes: string; open_now: boolean; allowed: boolean; status: 'allowed' | 'risky' | 'refused'; checks: Check[] }
export interface NextReply { today: string; slot: number; plot: { id: number; name_en: string; name_bn: string } | null; crops: NextCrop[] }
export interface YieldReply {
  label_en: string; label_bn: string; district: string; crop: CropId; target_year: number;
  estimate: number; low: number; high: number; confidence: 'low' | 'normal'; unit: string;
}
export interface SoilSaved { id: number; confirmed: boolean; photo_path: string | null }
export interface LeafReply {
  label: string; not_sure: boolean; top3: { class: string; probability: number }[];
  scope: string; advice: string; model: { version: string; status: 'ship' | 'experimental'; served_as?: 'experimental' }; warning?: string;
  notice?: { en: string; bn: string };
  confusion?: { en: string; bn: string };
}

export const api = {
  ask: (question: string, weights: number[], language: 'en' | 'bn', plot_id?: number) =>
    call<AgentReply>('/agent/ask', { method: 'POST', json: { question, weights, language, plot_id } }, 45000),
  score: (weights: number[], drop: Drop) =>
    call<{ rotations: ScoredRotation[] }>('/rotations/score', { method: 'POST', json: { weights, drop } }),
  check: (crops: CropId[], plot_id?: number) =>
    call<RotationCheck>(`/rotations/check${plot_id ? `?plot_id=${plot_id}` : ''}`, { method: 'POST', json: { crops } }),
  propose: (plot_id: number | undefined, history: CropId[], max_crops_per_year = 2) =>
    call<ProposeReply>('/rl/propose', { method: 'POST', json: { plot_id, history: history.slice(-2), max_crops_per_year } }),
  yieldEstimate: (district: string, crop: CropId) =>
    call<YieldReply>('/ml/yield', { method: 'POST', json: { district, crop } }),
  plots: () => call<ServerPlot[]>('/plots'),
  next: (plot_id?: number) => call<NextReply>(`/crops/next${plot_id ? `?plot_id=${plot_id}` : ''}`),
  leaf(photo: Blob, name: string) {
    const form = new FormData();
    form.append('photo', photo, name || 'leaf.jpg');
    return call<LeafReply>('/health/leaf', { method: 'POST', body: form }, 75000);
  },
  async saveSoil(plot_id: number, photo: Blob | null, name: string, ph: string, carbon: string, texture: string): Promise<SoilSaved> {
    const form = new FormData();
    if (photo) form.append('photo', photo, name || 'soil-report.jpg');
    form.append('ph', ph);
    if (carbon) form.append('organic_carbon', carbon);
    const tx = TEXTURE_IDS[texture];
    if (tx) form.append('texture', tx);
    const saved = await call<SoilSaved>(`/plots/${plot_id}/soil`, { method: 'POST', body: form }, 45000);
    // Saving the form is the farmer confirming the values they typed.
    return call<SoilSaved>(`/soil/${saved.id}`, { method: 'PATCH', json: { confirmed: true } });
  },
};

/** Frontend texture names to the API's texture ids. */
const TEXTURE_IDS: Record<string, string> = {
  Sandy: 'sand', 'Sandy loam': 'sandy loam', Loam: 'loam', 'Silt loam': 'silt loam', 'Silty clay loam': 'silty clay',
  'Clay loam': 'clay loam', Clay: 'clay',
};

// --- connection state ---------------------------------------------------------------------------

interface ApiState { status: ApiStatus; plots: ServerPlot[]; retry: () => void }
const Ctx = createContext<ApiState>({ status: 'offline', plots: [], retry: () => {} });

/** Wakes the server once on load. A sleeping free Render service can take about a minute. */
export function ApiProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<ApiStatus>('waking');
  const [plots, setPlots] = useState<ServerPlot[]>([]);
  const turn = useRef(0);
  const connect = useCallback(() => {
    const me = ++turn.current;
    setStatus('waking');
    call<{ status: string }>('/health', undefined, 75000)
      .then(() => api.plots())
      .then(p => { if (me === turn.current) { setPlots(p); setStatus('online'); } })
      .catch(() => { if (me === turn.current) setStatus('offline'); });
  }, []);
  useEffect(connect, [connect]);
  const value = useMemo(() => ({ status, plots, retry: connect }), [status, plots, connect]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export const useApi = () => useContext(Ctx);

/** Server id for a frontend plot, matched by English name so the order never matters. */
export function serverPlot(plots: ServerPlot[], nameEn: string): ServerPlot | undefined {
  return plots.find(p => p.name_en === nameEn);
}

/** Runs `load` when online and `deps` change, keeping only the latest answer. Null while loading or offline. */
export function useServer<T>(load: () => Promise<T>, deps: unknown[], delay = 250): { data: T | null; loading: boolean; failed: boolean } {
  const { status } = useApi();
  const [state, setState] = useState<{ data: T | null; loading: boolean; failed: boolean }>({ data: null, loading: false, failed: false });
  useEffect(() => {
    if (status !== 'online') { setState({ data: null, loading: false, failed: false }); return; }
    let live = true;
    setState(s => ({ ...s, loading: true }));
    const timer = setTimeout(() => {
      load().then(d => live && setState({ data: d, loading: false, failed: false }))
        .catch(() => live && setState({ data: null, loading: false, failed: true }));
    }, delay);
    return () => { live = false; clearTimeout(timer); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status, ...deps]);
  return state;
}
