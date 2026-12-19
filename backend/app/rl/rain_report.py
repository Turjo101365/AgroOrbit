"""Phase 3b rain report (report only: the simulator still uses yearly drops).

python -m app.rl.rain_report  ->  models/rain_scenarios_report.json

From the CHIRPS v3 district-month file already downloaded (backend/data/raw, not committed):
- yearly: calendar-year totals, drop against the median, as the simulator uses them;
- seasons: per crop, the rain from its earliest planting to its latest harvest in each crop year (July-June),
  with the same drop method.
"""
import csv
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from app import data
from app.config import ROOT

RAW = ROOT / "data" / "raw" / "weather" / "chirps_v3_district_month.csv"
OUT = ROOT / "models" / "rain_scenarios_report.json"
DISTRICTS = ("Sunamganj", "Rajshahi")


def month_of_slot(slot: int) -> int:
    """Slot 0 is the first half of July."""
    return (6 + (slot % 24) // 2) % 12 + 1


def season_months(crop: str) -> list[int]:
    c = data.CROPS[crop]
    return list(dict.fromkeys(month_of_slot(s) for s in range(c["early"], c["late"] + c["length"])))


def season_total(monthly: dict, y: int, months: list[int]) -> float | None:
    """Rain over the months of crop year y (July y to June y+1); None if a month is missing."""
    vals = [monthly.get((y if m >= 7 else y + 1, m)) for m in months]
    return None if any(v is None for v in vals) else sum(vals)


def _summary(totals: dict) -> dict:
    vals = list(totals.values())
    med = statistics.median(vals)
    drops = data.rain_drops(vals)
    return {"years": sorted(totals), "median_mm": round(med, 1),
            "drops": {str(k): v for k, v in sorted(Counter(drops).items())},
            "max_shortfall_pct": round(max(0.0, max((med - v) / med * 100 for v in vals)), 1),
            "by_year": {y: {"mm": round(t, 1), "drop": d} for (y, t), d in zip(sorted(totals.items()), drops)}}


def report(path: Path, districts) -> dict:
    monthly = defaultdict(dict)
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["district"] in districts:
                monthly[r["district"]][(int(r["year"]), int(r["month"]))] = float(r["rain_mm"])
    out = {}
    for d in districts:
        m = monthly[d]
        years = sorted({y for y, _ in m})
        yearly = {y: sum(m[(y, k)] for k in range(1, 13)) for y in years if all((y, k) in m for k in range(1, 13))}
        seasons = {}
        for crop in data.CROPS:
            months = season_months(crop)
            tot = {y: t for y in years if (t := season_total(m, y, months)) is not None}
            seasons[crop] = {"months": months} | _summary(tot)
        out[d] = {"yearly": _summary(yearly), "seasons": seasons}
    return out


if __name__ == "__main__":
    res = {"source": "CHIRPS v3.0 monthly, district means", "note": "Report only; the simulator is unchanged.",
           "districts": report(RAW, DISTRICTS)}
    OUT.write_text(json.dumps(res, indent=1))
    for d, r in res["districts"].items():
        print(d, "yearly", r["yearly"]["drops"], r["yearly"]["max_shortfall_pct"])
        for c, s in r["seasons"].items():
            print("  ", c, s["months"], s["drops"], "max shortfall", s["max_shortfall_pct"], "%")
