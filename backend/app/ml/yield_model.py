"""Serves models/yield_v1.json with plain Python. No pandas, scikit-learn or tree libraries at run time.

The estimate is an ML estimate of yield per harvested hectare. It is separate from the rule score and never
changes it. Estimates are precomputed per district for the next harvest after training (see train_yield).
"""
import json
from functools import lru_cache

from app.config import ROOT
from app.ml.districts import canon

PATH = ROOT / "models" / "yield_v1.json"
METRICS = ROOT / "models" / "yield_v1_metrics.json"
CROPS = ("aman", "aus", "boro", "wheat", "mustard", "mung")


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


def estimate(district: str, crop: str) -> dict:
    """Normal-season estimate for the crop's target harvest year. Raises KeyError for unknown crop or district.

    Rain-drop response is not applied here; it comes from AquaCrop in Phase 5.
    """
    m = load()
    c = m["crops"][crop]
    name = canon(district)
    est = c["districts"][name]["estimate"]
    warnings = [f"Future weather is unknown, so this is a normal-season estimate from {MODEL_TEXT[c['variant']]}.",
                f"Estimate for the {c['target_year']} harvest, {c['years_ahead']} year(s) after the latest data "
                f"({c['last_data_year']})."]
    if c.get("horizon_warning"):
        warnings.append(c["horizon_warning"] + " The range may be too narrow.")
    if c.get("coverage_test_years", 3) < 3:
        warnings.append(f"The 80% range was checked on only {c['coverage_test_years']} years.")
    if c["year_rule"] != "verified":
        warnings.append("The harvest year of this crop's source rows could not be verified and could be off by one year.")
    return {
        "kind": "ml_estimate",
        "label_en": "ML estimate. Separate from the rule score, which it does not change.",
        "label_bn": "এমএল অনুমান। নিয়মভিত্তিক স্কোর থেকে আলাদা; স্কোর বদলায় না।",
        "district": name, "crop": crop,
        "target_year": c["target_year"], "last_data_year": c["last_data_year"], "years_ahead": c["years_ahead"],
        "estimate": round(est, 2), "low": round(max(est + c["interval"]["q10"], 0.0), 2),
        "high": round(est + c["interval"]["q90"], 2), "range": "80% range from errors made the same number of years ahead",
        "range_coverage_checked": c.get("coverage_80"), "unit": "t/ha (per harvested hectare)",
        "model": c["variant"], "model_version": m["version"], "training_years": c["training_years"],
        "sources": c["sources"], "warning": " ".join(warnings), "warnings": warnings,
    }


def metrics() -> dict:
    return json.loads(METRICS.read_text(encoding="utf-8"))
