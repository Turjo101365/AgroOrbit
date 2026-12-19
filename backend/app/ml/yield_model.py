"""Serves models/yield_v1.json with plain Python. No pandas, scikit-learn or tree libraries at run time.

The estimate is an ML estimate of yield per harvested hectare. It is separate from the rule score and never
changes it. Estimates are precomputed per district for 1..MAX_SERVE_H years after the last data year; the
request date picks one (see target_year).
"""
import json
from datetime import date
from functools import lru_cache

from app.config import ROOT
from app.ml.districts import canon

PATH = ROOT / "models" / "yield_v1.json"
METRICS = ROOT / "models" / "yield_v1_metrics.json"
CROPS = ("aman", "aus", "boro", "wheat", "mustard", "mung")
HARVEST_MONTH = {"aus": 8, "aman": 12, "boro": 5, "wheat": 3, "mustard": 2, "mung": 5}  # last harvest month
MAX_SERVE_H = 10
LOW_RMSE_SHARE = 0.20  # set after seeing the Phase 1 results: at the served horizon wheat 30%, mung 27%, mustard 18%, others <= 13%


class StaleModel(ValueError):
    """The request date is outside the years the served file covers; retrain."""


def target_year(crop: str, today: date) -> int:
    """Date rule: the crop's next harvest still ahead of today. The harvest month itself counts as passed."""
    return today.year if today.month < HARVEST_MONTH[crop] else today.year + 1


@lru_cache
def load() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))


def districts(crop: str) -> list[str]:
    return sorted(load()["crops"][crop]["districts"])


MODEL_TEXT = {"district_average": "the district's average yield",
              "trend_full": "the district's average plus its yield trend",
              "trend_damped": "the district's average plus its yield trend, damped further ahead",
              "trend_flat": "the district's yield trend up to the last data year, held flat after it",
              "ridge_normal": "a weather model run with a normal season"}


def _range_for(c: dict, h: int) -> tuple[int, dict]:
    """Range tested at h, else the next wider tested horizon, else the widest tested one."""
    tested = sorted(int(k) for k in c["ranges"])
    hr = min((t for t in tested if t >= h), default=tested[-1])
    return hr, c["ranges"][str(hr)]


def estimate(district: str, crop: str, today: date | None = None) -> dict:
    """Normal-season estimate for the crop's next harvest after `today`. KeyError: unknown crop or district.

    Rain-drop response is not applied here; it comes from AquaCrop in Phase 5.
    """
    m = load()
    c = m["crops"][crop]
    if "ranges" not in c:
        raise StaleModel(f"{crop}: the served model file is in an old format; retrain the model.")
    name = canon(district)
    by_h = c["districts"][name]["by_h"]
    target = target_year(crop, today or date.today())
    h = target - c["last_data_year"]
    if not 1 <= h <= len(by_h):
        raise StaleModel(f"{crop}: the {target} harvest is {h} years after the latest data; retrain the model.")
    est = by_h[h - 1]
    hr, r = _range_for(c, h)
    tested_max = max(int(k) for k in c["ranges"])
    warnings = [f"Future weather is unknown, so this is a normal-season estimate from {MODEL_TEXT[c['variant']]}.",
                f"Estimate for the {target} harvest, {h} year(s) after the latest data ({c['last_data_year']})."]
    reasons = []
    if h > tested_max:
        warnings.append(f"Served {h} years ahead but errors could only be tested up to {tested_max} years ahead. "
                        "The range may be too narrow.")
        reasons.append(f"{h} years ahead is beyond the tested horizon ({tested_max} years)")
    if r["test_years"] < 3:
        warnings.append(f"The 80% range was checked on only {r['test_years']} years.")
        reasons.append(f"the range was checked on only {r['test_years']} test years")
    if c["year_rule"] != "verified":
        warnings.append("The harvest year of this crop's source rows could not be verified and could be off by one year.")
        reasons.append("the harvest year of the source rows is unverified")
    share = r["rmse"] / c["mean_yield"]
    if share >= LOW_RMSE_SHARE:
        reasons.append(f"the typical error ({r['rmse']:.2f} t/ha) is {share:.0%} of the average yield")
    return {
        "kind": "ml_estimate",
        "label_en": "ML estimate. Separate from the rule score, which it does not change.",
        "label_bn": "এমএল অনুমান। নিয়মভিত্তিক স্কোর থেকে আলাদা; স্কোর বদলায় না।",
        "district": name, "crop": crop,
        "target_year": target, "last_data_year": c["last_data_year"], "years_ahead": h,
        "estimate": round(est, 2), "low": round(max(est + r["q10"], 0.0), 2), "high": round(est + r["q90"], 2),
        "range": f"80% range from errors made {hr} year(s) ahead", "range_coverage_checked": r["coverage"],
        "confidence": "low" if reasons else "normal", "confidence_reasons": reasons,
        "unit": "t/ha (per harvested hectare)",
        "model": c["variant"], "model_version": m["version"], "training_years": c["training_years"],
        "sources": c["sources"], "warning": " ".join(warnings), "warnings": warnings,
    }


def metrics() -> dict:
    return json.loads(METRICS.read_text(encoding="utf-8"))
