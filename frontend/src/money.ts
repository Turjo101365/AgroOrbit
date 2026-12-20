/** The farmer's own money estimate, per bigha. Dependency-free so `npm test` can run it. */
export const HA_PER_BIGHA = 0.1335; // 1 bigha = 33 decimals, the same factor as docs/backtest.md
export const KG_PER_MAUND = 40;

export const maundsPerBigha = (tPerHa: number): number => (tPerHa * 1000 * HA_PER_BIGHA) / KG_PER_MAUND;

/** A box's number; null when empty, negative or not a number (so nothing is shown). */
export const amount = (s: string | undefined): number | null => {
  if (!s?.trim()) return null;
  const v = Number(s);
  return Number.isFinite(v) && v >= 0 ? v : null;
};

/** Tk per bigha: income from yield x the farmer's price, the farmer's cost, and what is left. */
export function money(tPerHa: number, cost: number, pricePerMaund: number) {
  const income = Math.round(maundsPerBigha(tPerHa) * pricePerMaund);
  return { income, cost: Math.round(cost), left: income - Math.round(cost) };
}
