"""Backtest of rotation methods on real district yields and national harvest prices (overnight Task 2).

  python -m app.rl.backtest     writes models/backtest_v1.json and docs/backtest_chart.svg

Income before costs = district yield (BBS, t/ha) x that crop year's national harvest-time price (BBS Yearbook,
Tk per quintal of paddy), in Tk per bigha (1 bigha = 33 decimals). Each plan is chosen before its period starts,
with information from earlier years only. The exact search optimises the sample rule scores, NOT income: this
backtest asks whether plans chosen that way also earn well. Results are district averages, before costs.
"""
from __future__ import annotations

import csv
import itertools
import json
import random
import statistics
from datetime import date
from functools import lru_cache
from pathlib import Path

from app import data
from app.rl import search

ROOT = Path(__file__).resolve().parents[2]
DERIVED = ROOT / "data" / "raw" / "derived"
OUT = ROOT / "models" / "backtest_v1.json"
CHART = ROOT.parent / "docs" / "backtest_chart.svg"
BIGHA_HA = 0.33 * 0.40468564224  # 33 decimals = 0.33 acre
MAIN = ("aman", "aus", "boro", "wheat")
LIMITS = (2, 3)
METHODS = ("exact", "aman_boro", "fixed_best", "greedy")
STATS = {"mean": statistics.mean, "low": min, "high": max}
DIVISION = {d: v for v, ds in {
    "Barishal": "Barguna Barishal Bhola Jhalakathi Patuakhali Pirojpur",
    "Chattogram": "Bandarban Brahmanbaria Chandpur Chattogram Cumilla Cox's_Bazar Feni Khagrachhari Lakshmipur "
                  "Noakhali Rangamati",
    "Dhaka": "Dhaka Faridpur Gazipur Gopalganj Kishoreganj Madaripur Manikganj Munshiganj Narayanganj Narsingdi "
             "Rajbari Shariatpur Tangail",
    "Khulna": "Bagerhat Chuadanga Jashore Jhenaidah Khulna Kushtia Magura Meherpur Narail Satkhira",
    "Mymensingh": "Jamalpur Mymensingh Netrakona Sherpur",
    "Rajshahi": "Bogura Chapainawabganj Joypurhat Naogaon Natore Pabna Rajshahi Sirajganj",
    "Rangpur": "Dinajpur Gaibandha Kurigram Lalmonirhat Nilphamari Panchagarh Rangpur Thakurgaon",
    "Sylhet": "Habiganj Moulvibazar Sunamganj Sylhet",
}.items() for d in (x.replace("_", " ") for x in ds.split())}


def fy_label(y: int) -> str:
    return f"{y}-{(y + 1) % 100:02d}"


def fy_start(label: str) -> int:
    return int(label[:4])


def shift(label: str, k: int) -> str:
    return fy_label(fy_start(label) + k)


PERIODS = tuple((fy_label(y), fy_label(y + 1)) for y in range(2008, 2018, 2))  # 2008-09 ... 2017-18
MUSTARD_PERIODS = (("2014-15", "2015-16"), ("2016-17", "2017-18"))


def income_per_bigha(yield_t_ha: float, tk_per_quintal: float) -> float:
    return yield_t_ha * 10 * tk_per_quintal * BIGHA_HA


def harvest_fy(start: str, end_slot: int) -> str:
    """BBS crop year of a crop harvested in the plan's last slot (slots count half-months from 1 July)."""
    return shift(start, (end_slot - 1) // 24)


def price(prices: dict, crop: str, label: str, stat: str) -> float | None:
    """Lowest, mean or highest of that edition's own paddy grades (our choice; grades are never mapped)."""
    v = prices.get((crop, label))
    return STATS[stat](v) if v else None


def past_drops(start: str, rain: dict = data.SCENARIO_RAIN) -> list[int]:
    """Rain scenarios from calendar years before the plan starts (1 July of its first crop year) only."""
    return data.rain_drops(rain["rain"][: fy_start(start) - rain["first_year"]])


def allowed_for(period: tuple, prices: dict, crops=MAIN) -> set[str]:
    """Crops with a price in both crop years; the same set for every method."""
    return {c for c in crops if all(prices.get((c, y)) for y in period)}


def placements(actions, farm, limit) -> list[tuple[str, int, int]]:
    e = search._env(farm, (0, 0), limit=limit)
    for a in actions:
        e.step(a)
    return [(p["crop"], p["start"], p["end"]) for p in e.plan if p["crop"] != "fallow"]


def crop_income(crop, label, district, yields, prices, stat, costs=None) -> float | None:
    y, p = yields.get((district, crop, label)), price(prices, crop, label, stat)
    if y is None or p is None:
        return None
    return income_per_bigha(y, p) - (costs[(crop, district)] if costs else 0.0)


def plan_income(placed, start, district, yields, prices, stat, costs=None) -> float | None:
    vals = [crop_income(c, harvest_fy(start, e), district, yields, prices, stat, costs) for c, _, e in placed]
    return None if any(v is None for v in vals) else sum(vals)


def rotations(allowed) -> list[tuple]:
    return [r for n in (1, 2, 3) for r in itertools.permutations(sorted(allowed), n)]


def past_value(placed, district, yields, prices, before, stat, costs=None) -> float | None:
    """Mean over earlier crop years with full data of the plan's crops, each valued at that year."""
    years = sorted({k[2] for k in yields if k[0] == district and fy_start(k[2]) < fy_start(before)})
    vals = []
    for t in years:
        v = [crop_income(c, t, district, yields, prices, stat, costs) for c, _, _ in placed]
        if placed and None not in v:
            vals.append(sum(v))
    return statistics.mean(vals) if vals else None


def choose(start, farm, limit, allowed, districts, yields, prices, stat, costs, rain=data.SCENARIO_RAIN) -> dict:
    """Every method's plan for a period starting at `start`, using only data from before it."""
    drops = past_drops(start, rain)
    out = {"exact": search.solve(*farm, max_crops_per_year=limit, allowed=allowed, scenarios=drops)["actions"],
           "aman_boro": search.fixed_actions(farm, ["aman", "boro"], skip=True, limit=limit)
           if {"aman", "boro"} <= allowed else (),
           "greedy": search.greedy_actions(farm, limit=limit, allowed=allowed, scenarios=drops)}
    cands, seen = [], set()
    for r in rotations(allowed):
        acts = search.fixed_actions(farm, list(r), skip=True, limit=limit)
        if acts not in seen:
            seen.add(acts)
            cands.append((r, acts, placements(acts, farm, limit)))
    out["fixed_best"] = {}
    for d in districts:
        best = None
        for r, acts, placed in cands:
            v = past_value(placed, d, yields, prices, start, stat, costs)
            if v is not None and (best is None or v > best[0]):
                best = (v, r, acts)
        out["fixed_best"][d] = (best[1], best[2]) if best else ((), ())
    return out


def run(periods, farms, limits, yields, prices, districts, stat="mean", costs=None, rain=data.SCENARIO_RAIN,
        crops=MAIN) -> list[dict]:
    rows = []
    place = lru_cache(maxsize=None)(placements)
    for period in periods:
        allowed = allowed_for(period, prices, crops)
        for farm in farms:
            for lim in limits:
                ch = choose(period[0], farm, lim, allowed, districts, yields, prices, stat, costs, rain)
                for d in districts:
                    acts = {m: ch[m] for m in ("exact", "aman_boro", "greedy")} | {"fixed_best": ch["fixed_best"][d][1]}
                    placed = {m: place(a, farm, lim) for m, a in acts.items()}
                    inc = {m: plan_income(p, period[0], d, yields, prices, stat, costs) if p else None
                           for m, p in placed.items()}
                    if None in inc.values():
                        continue  # the district-period is dropped for every method alike
                    rows.append({"period": period[0], "land": farm[0], "irrigation": farm[1], "limit": lim,
                                 "district": d, **inc, "plans": {m: [c for c, _, _ in p] for m, p in placed.items()}})
    return rows


def bootstrap_periods(diff_by_period: dict, n: int = 10_000, seed: int = 0) -> tuple[float, float]:
    """95 % interval of the mean difference, resampling whole periods (districts in a year are not independent)."""
    vals, rng = list(diff_by_period.values()), random.Random(seed)
    means = sorted(statistics.mean(rng.choices(vals, k=len(vals))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def summarise(rows: list[dict]) -> dict:
    out = {}
    for lim in sorted({r["limit"] for r in rows}):
        rs = [r for r in rows if r["limit"] == lim]
        periods = sorted({r["period"] for r in rs})
        mean = {m: statistics.mean(r[m] for r in rs) for m in METHODS}
        per = {p: {m: statistics.mean(r[m] for r in rs if r["period"] == p) for m in METHODS} for p in periods}
        vs = {}
        for b in METHODS[1:]:
            diff = {p: per[p]["exact"] - per[p][b] for p in periods}
            lo, hi = bootstrap_periods(diff)
            vs[b] = {"mean_diff": round(statistics.mean(diff.values())), "ci95_periods": [round(lo), round(hi)],
                     "periods_exact_ahead": sum(v > 0 for v in diff.values())}
        by_farm = {}
        for land in data.LAND_TYPES:
            for irr in (False, True):
                fr = [r for r in rs if r["land"] == land and r["irrigation"] == irr]
                if fr:
                    by_farm[f"{land}, {'irrigated' if irr else 'rain-fed'}"] = {
                        m: round(statistics.mean(r[m] for r in fr)) for m in METHODS}
        same = sum(len({tuple(v) for v in r["plans"].values()}) == 1 for r in rs)
        out[str(lim)] = {"rows": len(rs), "periods": periods, "districts": len({r["district"] for r in rs}),
                         "mean_tk_per_bigha_2_years": {m: round(v) for m, v in mean.items()},
                         "exact_vs": vs, "by_farm": by_farm, "rows_where_all_methods_same_plan": same,
                         "winner": max(mean, key=mean.get)}
    return out


# --- loading the local data (backend/data/raw/derived, not committed) ------------------------------------

def load_yields(mustard_shift: int | None = None) -> dict:
    out = {}
    with (DERIVED / "yield_clean.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["crop"] in MAIN:
                out[(r["district"], r["crop"], r["crop_year"])] = float(r["yield_t_ha"])
            elif r["crop"] == "mustard" and mustard_shift is not None and r["harvest_year"] != "2021":
                out[(r["district"], "mustard", shift(r["crop_year"], mustard_shift))] = float(r["yield_t_ha"])
    return out


def load_prices() -> dict:
    out: dict = {}
    with (DERIVED / "harvest_prices.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault((r["crop"], r["crop_year"]), []).append(float(r["tk_per_quintal"]))
    return out


def load_costs(districts) -> dict:
    """BBS 2020 division costs (HYV; wheat: all wheat), Tk per bigha."""
    per_acre = {}
    with (DERIVED / "costs_2020.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            per_acre[(r["crop"], r["division"])] = float(r["tk_per_acre_used"])
    return {(c, d): per_acre[(c, DIVISION[d])] * 0.33 for c in MAIN for d in districts}


def chart(summary: dict, path: Path = CHART) -> None:
    """One bar chart: mean income before costs per method, crop limit 2 and 3."""
    names = {"exact": "Exact search", "aman_boro": "Aman-Boro", "fixed_best": "Best fixed (past data)",
             "greedy": "Fair greedy"}
    colours = {"2": "#2f6f4f", "3": "#9cc5a1"}
    top = max(v for s in summary.values() for v in s["mean_tk_per_bigha_2_years"].values())
    w, h, left, bar = 640, 300, 170, 22
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
             'font-family="sans-serif" font-size="12">',
             '<title>Mean income before costs per method (Tk per bigha over 2 years, district averages)</title>',
             '<text x="10" y="18" font-size="13">Mean income before costs, Tk per bigha over 2 years '
             '(district averages)</text>']
    y = 40
    for m in METHODS:
        parts.append(f'<text x="10" y="{y + bar}">{names[m]}</text>')
        for lim in ("2", "3"):
            v = summary[lim]["mean_tk_per_bigha_2_years"][m]
            bw = (w - left - 80) * v / top
            parts.append(f'<rect x="{left}" y="{y}" width="{bw:.0f}" height="{bar - 4}" fill="{colours[lim]}"/>')
            parts.append(f'<text x="{left + bw + 6:.0f}" y="{y + bar - 8}">{v:,} ({lim}/yr)</text>')
            y += bar
        y += 12
    parts += [f'<rect x="{left}" y="{h - 22}" width="12" height="12" fill="{colours["2"]}"/>',
              f'<text x="{left + 16}" y="{h - 12}">up to 2 crops a year</text>',
              f'<rect x="{left + 170}" y="{h - 22}" width="12" height="12" fill="{colours["3"]}"/>',
              f'<text x="{left + 186}" y="{h - 12}">up to 3 crops a year</text>', "</svg>"]
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def main() -> dict:
    yields, prices = load_yields(), load_prices()
    districts = sorted({k[0] for k in yields})
    farms = [(land, irr, None) for land in data.LAND_TYPES for irr in (False, True)]
    report = {"version": "backtest_v1", "created": date.today().isoformat(),
              "label": "District averages, before costs. Exact search optimises sample rule scores, not income.",
              "periods": PERIODS, "bigha_ha": BIGHA_HA, "crops": MAIN}
    main_rows = run(PERIODS, farms, LIMITS, yields, prices, districts, "mean")
    report["main_mean_price"] = summarise(main_rows)
    for stat in ("low", "high"):
        report[f"sensitivity_{stat}_price"] = summarise(run(PERIODS, farms, LIMITS, yields, prices, districts, stat))
    report["cost_check_2020_costs"] = summarise(run(PERIODS, farms, LIMITS, yields, prices, districts, "mean",
                                                    load_costs(districts)))
    report["mustard_check"] = {}
    for k in (0, -1, 1):
        y_m = load_yields(mustard_shift=k)
        rows = run(MUSTARD_PERIODS, farms, (2,), y_m, prices, districts, "mean", crops=MAIN + ("mustard",))
        report["mustard_check"][f"harvest_year_shift_{k:+d}"] = summarise(rows) if rows else "no complete rows"
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    chart(report["main_mean_price"])
    return report


if __name__ == "__main__":
    print(json.dumps(main()["main_mean_price"], indent=2))
