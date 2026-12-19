"""Training only. Yield experiments and export of models/yield_v1.json (served with NumPy only).

    python -m app.ml.prepare_yield     # first: clean yield table
    python -m app.ml.fetch_weather     # only for step 1b (CHIRPS v3 + NASA POWER temperature)
    python -m app.ml.train_yield       # experiments, metrics, export

Every model predicts one district's yield (t/ha per harvested hectare) for one crop and harvest year.
Everything learned from data (district means, trend, weather normals, scaling, coefficients) is fitted on
training years only, inside each fold.
  district_average  mean of the district's training years
  district_trend    district mean plus one pooled linear trend per crop
  ridge             district_trend plus season rain anomaly (%), its square and temperature anomaly (deg C)
  lightgbm/xgboost  same inputs plus the district mean and the raw season values (reported, never served)
Validation: leave one harvest year out, and forward (train on earlier years, test each of the last 3 years).

Serving conditions: future weather is unknown, so a served Ridge sees normal weather (anomalies 0, normals from
training years). The served harvest year is several years after the last data year, so models are also tested
h = 1..5 years ahead (train on years <= Y - h, last training year exactly Y - h) and ranges come from those errors.
"""
import json
import warnings
from datetime import date, datetime, timezone

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.config import ROOT
from app.ml import prepare_yield as prep
from app.ml.yield_model import MAX_SERVE_H, target_year

MODELS = ROOT / "models"
G = prep.RAW / "growing_season/inner/Growing_Season_Climate_Rice_Bangladesh_Replication/00_raw"
DS3 = next(prep.RAW.glob("rice_yield_pred/*/data/Phase5_Final_Merged_Primary_2015_2024.csv"), None)
WX = prep.RAW / "weather"
VERSION = "yield_v1"
WEATHER_CROPS = ("aus", "aman", "boro", "wheat")  # mustard and mung: year rule unverified -> baselines only
# Growing months by harvest year: (year offset, month). Aus/Aman/Boro match dataset 2's primary windows.
WINDOWS = {"aus": [(0, m) for m in range(3, 9)], "aman": [(0, m) for m in range(7, 13)],
           "boro": [(-1, 12)] + [(0, m) for m in range(1, 6)], "wheat": [(-1, 11), (-1, 12), (0, 1), (0, 2), (0, 3)]}
WINDOW_TEXT = {"aus": "March-August", "aman": "July-December", "boro": "December-May", "wheat": "November-March"}
ORDER = ["district_average", "district_trend", "ridge", "lightgbm", "xgboost"]
FORWARD_YEARS = 3
ALPHA = 1.0
PHI = 0.8             # damped-trend factor, fixed before testing, never tuned
MIN_TRAIN_YEARS = 3   # a fit needs at least this many harvest years
MIN_TEST_YEARS = 2    # a horizon counts as tested with at least this many test years
GAIN = 0.02           # a more complex model must cut RMSE by >= 2% (set after the first results; see docs)
MAX_H = 5
# Candidates as served: (fitted kind, trend variant). ridge_normal = Ridge with weather anomalies at 0.
CANDS = {"district_average": ("district_average", "full"), "trend_full": ("district_trend", "full"),
         "trend_damped": ("district_trend", "damped"), "trend_flat": ("district_trend", "flat"),
         "ridge_normal": ("ridge", "full")}
SOURCE_TEXT = {
    "fews": "FEWS NET Data Warehouse, crop production facts (from Bangladesh Bureau of Statistics)",
    "dataset2": "Islam (2026), Growing-Season Climate replication data, Mendeley, doi:10.17632/h94z4ftts2.1, CC BY 4.0 (BRRI/BBS)",
    "dataset4": "Mumu & Karim (2026), bd-boro-data-framework, doi:10.5281/zenodo.23795046, MIT (BBS Yearbooks)",
}


# --- weather ------------------------------------------------------------------------------------

def weather_1a() -> pd.DataFrame:
    """Dataset 2 district-month CHIRPS rain and ERA5-Land temperature, 2015 onward."""
    r = pd.read_csv(G / "chirps_v3_district_month_2015_2025.csv")
    t = pd.read_csv(G / "Bangladesh_ERA5Land_Climate_District_Month_2015_2026Jun.csv")
    r = pd.DataFrame({"district": r["ADM2_NAME"].map(prep.canon), "year": r["year"], "month": r["month"], "rain_mm": r["rain_total_mm_mean"]})
    t = pd.DataFrame({"district": t["ADM2_NAME"].map(prep.canon), "year": t["year"], "month": t["month"], "temp_c": t["temp2m_mean_c"]})
    return r.merge(t, on=["district", "year", "month"])


def weather_1b() -> pd.DataFrame:
    """CHIRPS v3.0 monthly (every year) and NASA POWER T2M, from app.ml.fetch_weather."""
    r = pd.read_csv(WX / "chirps_v3_district_month.csv")
    t = pd.read_csv(WX / "power_t2m_district_month.csv")
    r = pd.DataFrame({"district": r["district"].map(prep.canon), "year": r["year"], "month": r["month"], "rain_mm": r["rain_mm"]})
    t = pd.DataFrame({"district": t["district"].map(prep.canon), "year": t["year"], "month": t["month"], "temp_c": t["t2m_c"]})
    return r.merge(t, on=["district", "year", "month"])


def season(wx: pd.DataFrame, crop: str) -> pd.DataFrame:
    """Season rain total and mean temperature per district and harvest year, from the crop's growing months."""
    parts = []
    for off, m in WINDOWS[crop]:
        p = wx[wx["month"] == m].copy()
        p["harvest_year"] = p["year"] - off
        parts.append(p)
    a = pd.concat(parts)
    g = a.groupby(["district", "harvest_year"]).agg(rain=("rain_mm", "sum"), temp=("temp_c", "mean"), n=("month", "size")).reset_index()
    return g[g["n"] == len(WINDOWS[crop])].drop(columns="n")


# --- models -------------------------------------------------------------------------------------

def district_stats(tr: pd.DataFrame, weather: bool) -> pd.DataFrame:
    agg = {"y_d": ("y", "mean"), "t_d": ("harvest_year", "mean")}
    if weather:
        agg |= {"r_d": ("rain", "mean"), "T_d": ("temp", "mean")}
    return tr.groupby("district").agg(**agg)


def features(df: pd.DataFrame, st: pd.DataFrame, weather: bool) -> tuple[pd.DataFrame, np.ndarray]:
    j = df.join(st, on="district")
    X = pd.DataFrame({"trend": df["harvest_year"] - j["t_d"]}, index=df.index)
    if weather:
        X["rain_anom_pct"] = 100 * (df["rain"] - j["r_d"]) / j["r_d"]
        X["rain_anom_pct2"] = X["rain_anom_pct"] ** 2
        X["temp_anom"] = df["temp"] - j["T_d"]
    return X, j["y_d"].to_numpy()


def fit(kind: str, tr: pd.DataFrame) -> dict:
    weather = kind not in ("district_average", "district_trend")
    st = district_stats(tr, weather)
    X, yd = features(tr, st, weather)
    resid = tr["y"].to_numpy() - yd
    p = {"kind": kind, "stats": st, "weather": weather}
    if kind == "district_trend":
        tc = X["trend"].to_numpy()
        p["slope"] = float((tc * resid).sum() / (tc ** 2).sum()) if (tc ** 2).sum() > 0 else 0.0
    elif kind == "ridge":
        p["model"] = make_pipeline(StandardScaler(), Ridge(alpha=ALPHA)).fit(X, resid)
    elif kind in ("lightgbm", "xgboost"):
        Xt = X.assign(y_d=yd, rain=tr["rain"].to_numpy(), temp=tr["temp"].to_numpy())
        if kind == "lightgbm":
            import lightgbm as lgb
            m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=10, verbose=-1, random_state=0)
        else:
            import xgboost as xgb
            m = xgb.XGBRegressor(n_estimators=300, learning_rate=0.03, max_depth=3, subsample=0.8, random_state=0)
        p["model"] = m.fit(Xt, resid)
    return p


def predict(p: dict, df: pd.DataFrame, normal: bool = False) -> np.ndarray:
    """normal=True: weather anomalies set to 0, i.e. the district's training-years normal season (as served)."""
    X, yd = features(df, p["stats"], p["weather"])
    if normal and p["weather"]:
        X[["rain_anom_pct", "rain_anom_pct2", "temp_anom"]] = 0.0
    if p["kind"] == "district_average":
        return yd
    if p["kind"] == "district_trend":
        return yd + p["slope"] * X["trend"].to_numpy()
    if p["kind"] == "ridge":
        return yd + p["model"].predict(X)
    Xt = X.assign(y_d=yd, rain=df["rain"].to_numpy(), temp=df["temp"].to_numpy())
    return yd + p["model"].predict(Xt)


def oof(kind: str, pool: pd.DataFrame, test_years, how: str, normal: bool = False) -> pd.DataFrame:
    """Out-of-fold predictions. how='loyo': train on every other year; 'forward': train on earlier years only."""
    out = []
    for y in test_years:
        tr = pool[pool["harvest_year"] != y] if how == "loyo" else pool[pool["harvest_year"] < y]
        te = pool[pool["harvest_year"] == y]
        te = te[te["district"].isin(tr["district"])]  # a district needs training rows for its own mean
        if tr.empty or te.empty:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out.append(te.assign(pred=predict(fit(kind, tr), te, normal), kind=kind, fold=y))
    return pd.concat(out) if out else pd.DataFrame()


def score(o: pd.DataFrame) -> dict | None:
    if o is None or o.empty:
        return None
    return {"rmse": round(float(np.sqrt(mean_squared_error(o["y"], o["pred"]))), 4),
            "mae": round(float(mean_absolute_error(o["y"], o["pred"])), 4), "n": int(len(o)),
            "years": sorted(int(y) for y in o["fold"].unique())}


def per_year(o: pd.DataFrame) -> dict:
    return {int(y): round(float(np.sqrt(mean_squared_error(g["y"], g["pred"]))), 4) for y, g in o.groupby("fold")}


# --- serving conditions -------------------------------------------------------------------------

def steps_ahead(variant: str, h: int) -> float:
    """Trend years added beyond the last data year: full h, damped sum(PHI^k), flat 0."""
    return {"full": float(h), "damped": sum(PHI ** k for k in range(1, h + 1)), "flat": 0.0}[variant]


def forecast(p: dict, df: pd.DataFrame, last: int, h: int, variant: str = "full") -> np.ndarray:
    """Prediction h years after the last training year, as served: normal weather, trend per variant."""
    j = df.join(p["stats"], on="district")
    yd = j["y_d"].to_numpy()
    if p["kind"] == "district_average":
        return yd
    if p["kind"] == "district_trend":
        return yd + p["slope"] * ((last - j["t_d"].to_numpy()) + steps_ahead(variant, h))
    return predict(p, df.assign(harvest_year=last + h), normal=True)


def horizon_oof(kind: str, pool: pd.DataFrame, h: int, variant: str = "full") -> pd.DataFrame:
    """Errors h years ahead: train on years <= Y - h whose last year is exactly Y - h, predict Y."""
    out = []
    for y in sorted(int(v) for v in pool["harvest_year"].unique()):
        tr = pool[pool["harvest_year"] <= y - h]
        if tr["harvest_year"].nunique() < MIN_TRAIN_YEARS or int(tr["harvest_year"].max()) != y - h:
            continue
        te = pool[(pool["harvest_year"] == y) & pool["district"].isin(tr["district"])]
        if te.empty:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out.append(te.assign(pred=forecast(fit(kind, tr), te, y - h, h, variant), fold=y))
    return pd.concat(out) if out else pd.DataFrame()


def resid(o: pd.DataFrame) -> np.ndarray:
    return (o["y"] - o["pred"]).to_numpy()


def build_range(o_h: pd.DataFrame, o_1: pd.DataFrame) -> tuple[float, float]:
    """80% range from errors at the served horizon, never narrower than the 1-year-ahead forward errors."""
    lo, hi = np.quantile(resid(o_h), [0.1, 0.9])
    if len(o_1):
        lo1, hi1 = np.quantile(resid(o_1), [0.1, 0.9])
        lo, hi = min(lo, lo1), max(hi, hi1)
    return float(lo), float(hi)


def range_coverage(o_h: pd.DataFrame, o_1: pd.DataFrame) -> dict:
    """Coverage on each test year with the range rebuilt from the other years only."""
    hits = total = 0
    by_year = {}
    for y in sorted(int(v) for v in o_h["fold"].unique()):
        lo, hi = build_range(o_h[o_h["fold"] != y], o_1[o_1["fold"] != y] if len(o_1) else o_1)
        r = resid(o_h[o_h["fold"] == y])
        k = int(((r >= lo) & (r <= hi)).sum())
        by_year[y] = round(k / len(r), 3)
        hits, total = hits + k, total + len(r)
    n = len(by_year)
    return {"coverage": round(hits / total, 3) if total else None, "by_year": by_year, "test_years": n,
            "enough_years": n >= 3,
            "note": None if n >= 3 else f"Only {n} test years at this horizon: too few to trust the coverage figure."}


def gain(a: float, b: float) -> float:
    """Relative RMSE cut of a against b."""
    return (b - a) / b


def pick_family(val: dict) -> tuple[str, str]:
    """Tie rule: a more complex model must cut RMSE by >= GAIN against every simpler one in BOTH validations."""
    order = [n for n in ("district_average", "district_trend", "ridge_normal") if n in val]
    chosen, why = order[0], []
    for i, n in enumerate(order[1:], 1):
        ok = all(gain(val[n][h]["rmse"], val[s][h]["rmse"]) >= GAIN for s in order[:i] for h in ("loyo", "forward"))
        why.append(f"{n} {'cuts' if ok else 'does not cut'} RMSE by >= {GAIN:.0%} against every simpler model in both validations")
        chosen = n if ok else chosen
    return chosen, "; ".join(why)


def pick_served(family: str, hz: dict) -> tuple[str, str]:
    """At the served (or longest tested) horizon: lowest-error trend variant, kept only if it beats the average by GAIN."""
    if family == "district_average":
        return "district_average", "family is district_average"
    trends = [n for n in ("trend_full", "trend_damped", "trend_flat") if hz.get(n)]
    best = min(trends, key=lambda n: hz[n]["rmse"])
    if family == "ridge_normal" and hz.get("ridge_normal") and gain(hz["ridge_normal"]["rmse"], hz[best]["rmse"]) >= GAIN:
        return "ridge_normal", f"ridge_normal cuts RMSE by >= {GAIN:.0%} against {best} at this horizon"
    if gain(hz[best]["rmse"], hz["district_average"]["rmse"]) >= GAIN:
        return best, f"{best} has the lowest error of the trend variants at this horizon and beats the average by >= {GAIN:.0%}"
    return "district_average", f"no trend variant beats the average by >= {GAIN:.0%} at this horizon"


# --- dataset 3 reference ------------------------------------------------------------------------

def reproduce_reference() -> dict:
    """Dataset 3's notebook, exactly: pooled crops, dist_mean, crop dummies, year, 13 weather columns, Ridge(alpha=1)."""
    if DS3 is None:
        return {"status": "dataset 3 not found"}
    d = pd.read_csv(DS3)
    W = ["chirps_rain_total_mm", "chirps_rain_anom_mm", "chirps_heavy20_days", "chirps_max1d_mm", "era_temp_mean_c",
         "era_temp_max_mean_c", "era_temp_min_mean_c", "era_temp_anom_c", "era_rh_mean_pct", "era_sm_0_28_mean",
         "era_sm028_anom", "era_evap_total_mm", "era_runoff_total_mm"]
    d = pd.concat([d, pd.get_dummies(d["crop"], prefix="crop", dtype=float)], axis=1)
    cols = ["dist_mean"] + [c for c in d if c.startswith("crop_")] + ["year_start"] + W
    rows = []
    for y in sorted(d["year_start"].unique()):
        tr, te = d[d["year_start"] != y].copy(), d[d["year_start"] == y].copy()
        means = tr.groupby(["adm2_code", "crop"])["yield_t_ha"].mean().rename("dist_mean")
        tr, te = tr.join(means, on=["adm2_code", "crop"]), te.join(means, on=["adm2_code", "crop"])
        m = make_pipeline(StandardScaler(), Ridge(alpha=1.0)).fit(tr[cols], tr["yield_t_ha"])
        rows.append(te.assign(base=te["dist_mean"], ridge=m.predict(te[cols])))
    o = pd.concat(rows)
    rm = lambda a, b: round(float(np.sqrt(mean_squared_error(a, b))), 3)
    out = {"pooled_rmse": {"district_average": rm(o["yield_t_ha"], o["base"]), "ridge": rm(o["yield_t_ha"], o["ridge"])},
           "pooled_mae": {"district_average": round(float(mean_absolute_error(o["yield_t_ha"], o["base"])), 3),
                          "ridge": round(float(mean_absolute_error(o["yield_t_ha"], o["ridge"])), 3)},
           "published": {"district_average": 0.273, "ridge": 0.225},
           "by_crop_rmse": {c: {"district_average": rm(g["yield_t_ha"], g["base"]), "ridge": rm(g["yield_t_ha"], g["ridge"])}
                            for c, g in o.groupby("crop")}}
    # Their anomaly columns use each district's 2015-2024 mean, which includes the held-out year.
    return out


# --- experiments --------------------------------------------------------------------------------

def crop_pool(rows: pd.DataFrame, crop: str, wx: pd.DataFrame | None) -> pd.DataFrame:
    df = rows[rows["crop"] == crop].rename(columns={"yield_t_ha": "y"})[["district", "harvest_year", "y", "source"]]
    if wx is None:
        return df.reset_index(drop=True)
    s = season(wx, crop)
    missing = sorted(set(df["district"]) - set(s["district"]))
    if missing:
        raise ValueError(f"No weather for districts {missing}")
    return df.merge(s, on=["district", "harvest_year"]).reset_index(drop=True)


def run_crop(pool: pd.DataFrame, kinds, loyo_years, fwd_years, train_pool: pd.DataFrame | None = None) -> dict:
    """Score each kind on the given test years. train_pool (1b) may hold extra history; test rows always come from pool."""
    res = {}
    src = pool if train_pool is None else train_pool
    for kind in kinds:
        r = {}
        for how, years in (("loyo", loyo_years), ("forward", fwd_years)):
            o = oof(kind, src, years, how)
            o = o.merge(pool[["district", "harvest_year"]], on=["district", "harvest_year"])  # identical test rows
            r[how] = score(o) if len(o) else None
            r[how + "_oof"] = o
        res[kind] = r
    return res


def strip(res: dict) -> dict:
    return {k: {h: v[h] for h in ("loyo", "forward")} for k, v in res.items()}


def export_crop(crop: str, served: str, pool: pd.DataFrame, last: int, h_eval: int, ranges: dict, why: str,
                weather_source: str | None) -> dict:
    """Served form: normal-season estimates per district for 1..MAX_SERVE_H years after the last data year.

    The serving side picks the year from the request date (yield_model.target_year). The variant was chosen at h_eval.
    """
    kind, variant = CANDS[served]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        p = fit(kind, pool)
    st = p["stats"]
    df = pd.DataFrame({"district": list(st.index), "rain": np.nan, "temp": np.nan})
    est = np.stack([np.maximum(forecast(p, df, last, h, variant), 0.0) for h in range(1, MAX_SERVE_H + 1)], axis=1)
    years = sorted(int(y) for y in pool["harvest_year"].unique())
    m = {"model": kind, "variant": served, "why": why, "unit": "t/ha", "last_data_year": last,
         "horizon_tested": h_eval, "training_years": years, "window": WINDOW_TEXT.get(crop),
         "weather_source": weather_source, "mean_yield": round(float(pool["y"].mean()), 4),
         "districts": {d: {"by_h": [round(float(x), 3) for x in e], "district_mean": round(float(st.loc[d, "y_d"]), 3)}
                       for d, e in zip(st.index, est)},
         "ranges": ranges,
         "sources": [SOURCE_TEXT[s] for s in sorted(pool["source"].unique())] + ([weather_source] if weather_source else [])}
    if kind == "district_trend":
        m["slope_per_year"], m["phi"] = round(p["slope"], 5), (PHI if variant == "damped" else None)
    return m


def temperature_check(power: pd.DataFrame, era: pd.DataFrame) -> dict:
    """Looks for steps in POWER temperature: national yearly means, and POWER minus ERA5-Land by year."""
    yearly = power[power["year"] <= 2025].groupby("year")["temp_c"].mean()
    steps = {}
    yrs = list(yearly.index)
    for i in range(3, len(yrs) - 2):
        steps[int(yrs[i])] = round(float(yearly.iloc[i:i + 3].mean() - yearly.iloc[i - 3:i].mean()), 3)
    both = power.merge(era, on=["district", "year", "month"], suffixes=("_power", "_era"))
    gap = (both["temp_c_power"] - both["temp_c_era"]).groupby(both["year"]).mean().round(3)
    return {"national_yearly_mean_c": yearly.round(2).to_dict(), "largest_3yr_step_c": max(steps.values(), key=abs) if steps else None,
            "step_by_year_c": steps, "power_minus_era5_by_year_c": gap.to_dict(),
            "corr_monthly_power_era5": round(float(both["temp_c_power"].corr(both["temp_c_era"])), 3)}


def rain_version_check(mine: pd.DataFrame, ds2: pd.DataFrame) -> dict:
    both = mine.merge(ds2, on=["district", "year", "month"], suffixes=("_v3", "_ds2"))
    d = both["rain_mm_v3"] - both["rain_mm_ds2"]
    return {"months_compared": int(len(both)), "median_abs_diff_mm": round(float(d.abs().median()), 2),
            "share_within_5pct": round(float((d.abs() <= 0.05 * both["rain_mm_ds2"].clip(lower=10)).mean()), 3),
            "corr": round(float(both["rain_mm_v3"].corr(both["rain_mm_ds2"])), 4)}


def serving_eval(crop: str, pool: pd.DataFrame, weather: bool, today: date) -> tuple[dict, str, dict, int]:
    years = sorted(int(y) for y in pool["harvest_year"].unique())
    fwd = years[-FORWARD_YEARS:]
    out = {"pool_years": years, "rows": int(len(pool))}
    val, oofs = {}, {}
    for kind in ("district_average", "district_trend") + (("ridge",) if weather else ()):
        name = "ridge_normal" if kind == "ridge" else kind
        for how, ys in (("loyo", years), ("forward", fwd)):
            oofs[(name, how)] = oof(kind, pool, ys, how, normal=True)
        val[name] = {h: score(oofs[(name, h)]) for h in ("loyo", "forward")}
    if weather:  # item 1: observed vs normal weather, per year
        for how, ys in (("loyo", years), ("forward", fwd)):
            oofs[("ridge_observed", how)] = oof("ridge", pool, ys, how)
        val["ridge_observed"] = {h: score(oofs[("ridge_observed", h)]) for h in ("loyo", "forward")}
        out["per_year_rmse"] = {n: {h: per_year(oofs[(n, h)]) for h in ("loyo", "forward")}
                                for n in ("district_trend", "ridge_observed", "ridge_normal")}
    out["validation"] = val
    family, out["family_why"] = pick_family({k: v for k, v in val.items() if k != "ridge_observed"})
    out["family"] = family

    target = target_year(crop, today)
    last = years[-1]
    H = target - last
    cands = [n for n in CANDS if n != "ridge_normal" or weather]
    hor = {}
    for h in range(1, max(H, MAX_H) + 1):
        hor[h] = {}
        for n in cands:
            o = horizon_oof(CANDS[n][0], pool, h, CANDS[n][1])
            oofs[(n, h)] = o
            hor[h][n] = score(o) if len(o) and o["fold"].nunique() >= MIN_TEST_YEARS else None
    out["horizons"] = hor
    tested = [h for h in hor if h <= H and hor[h]["district_average"]]
    h_eval = max(tested) if tested else None
    out |= {"target_year": target, "last_data_year": last, "years_ahead": H, "horizon_tested": h_eval,
            "horizon_warning": None if h_eval == H else
            f"Served {H} years ahead but errors could only be tested up to {h_eval} years ahead."}
    if h_eval is None:
        raise ValueError(f"{crop}: no testable horizon")
    served, out["served_why"] = pick_served(family, hor[h_eval])
    out["served"] = served
    o_h, o_1 = oofs[(served, h_eval)], oofs[(served, 1)]
    q = build_range(o_h, o_1)
    out["range"] = {"q10": round(q[0], 4), "q90": round(q[1], 4), "from": f"errors {h_eval} year(s) ahead, widened to 1-year-ahead errors"}
    out["range_coverage"] = range_coverage(o_h, o_1)
    ranges = {}  # served variant at every horizon with >= MIN_TEST_YEARS test years, for request-date serving
    for h in hor:
        if hor[h][served]:
            lo, hi = build_range(oofs[(served, h)], o_1)
            cov = range_coverage(oofs[(served, h)], o_1)
            ranges[str(h)] = {"q10": round(lo, 4), "q90": round(hi, 4), "coverage": cov["coverage"],
                              "test_years": cov["test_years"], "rmse": hor[h][served]["rmse"]}
    out["ranges_by_horizon"] = ranges
    s_rmse, a_rmse = hor[h_eval][served]["rmse"], hor[h_eval]["district_average"]["rmse"]
    out["serving_rmse"], out["serving_mae"] = s_rmse, hor[h_eval][served]["mae"]
    out["improvement_over_average"] = round(gain(s_rmse, a_rmse), 4)
    return out, served, ranges, h_eval


def main(today: date | None = None) -> dict:
    today = today or date.today()
    rows, data_report = prep.build()
    metrics = {"version": VERSION, "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "rules": {"gain": GAIN, "gain_note": "2% threshold set after seeing the first results", "phi": PHI,
                         "min_train_years": MIN_TRAIN_YEARS, "min_test_years": MIN_TEST_YEARS},
               "data": data_report, "reference_dataset3": reproduce_reference(), "crops": {}, "step_1b": {}}
    serve = {"version": VERSION, "trained_at": metrics["trained_at"], "crops": {}}
    wx_a = weather_1a()
    try:
        wx_b = weather_1b()
    except FileNotFoundError:
        wx_b = None
        metrics["step_1b"]["status"] = "not run: weather files missing (python -m app.ml.fetch_weather)"
    if wx_b is not None:
        metrics["step_1b"]["temperature_check"] = temperature_check(wx_b[["district", "year", "month", "temp_c"]],
                                                                    wx_a[["district", "year", "month", "temp_c"]])
        metrics["step_1b"]["rain_version_check_vs_dataset2"] = rain_version_check(
            wx_b[["district", "year", "month", "rain_mm"]], wx_a[["district", "year", "month", "rain_mm"]])

    for crop in prep.CROPS:
        weather = crop in WEATHER_CROPS
        pool = crop_pool(rows, crop, wx_a if weather else None)
        years = sorted(int(y) for y in pool["harvest_year"].unique())
        fwd = years[-FORWARD_YEARS:]
        entry = {"experiments_observed_weather": strip(run_crop(pool, ORDER if weather else ORDER[:2], years, fwd))}
        if weather and wx_b is not None:
            long = crop_pool(rows, crop, wx_b)
            metrics["step_1b"][crop] = {"long_history_years": sorted(int(y) for y in long["harvest_year"].unique()),
                                        "rows": int(len(long)),
                                        "models_on_1a_test_years": strip(run_crop(pool, ORDER[:3], years, fwd, train_pool=long))}
        # Served pool: wheat uses its full 2004-2022 history without weather (1b won; POWER temperature excluded).
        # Aus, Aman, Boro: the 2015+ window (1a), which beat the long history on the same test rows.
        if crop == "wheat":
            spool, sweather, entry["served_pool"] = crop_pool(rows, crop, None), False, "full history, no weather (1b years)"
        else:
            spool, sweather = pool, weather
            entry["served_pool"] = "dataset 2 weather years (1a)" if weather else "full history, no weather"
        ev, served, ranges, h_eval = serving_eval(crop, spool, sweather, today)
        entry |= ev
        wsrc = "dataset 2: CHIRPS + ERA5-Land" if served == "ridge_normal" else None
        serve["crops"][crop] = export_crop(crop, served, spool, ev["last_data_year"], h_eval, ranges,
                                           ev["served_why"], wsrc)
        serve["crops"][crop]["year_rule"] = prep.YEAR_RULE[crop]
        metrics["crops"][crop] = entry
        print(crop, served, ev["serving_rmse"], ev["improvement_over_average"], ev["range_coverage"]["coverage"], flush=True)
    MODELS.mkdir(exist_ok=True)
    (MODELS / f"{VERSION}.json").write_text(json.dumps(serve, indent=1))
    (MODELS / f"{VERSION}_metrics.json").write_text(json.dumps(metrics, indent=1, default=str))
    return metrics


if __name__ == "__main__":
    m = main()
    print(json.dumps({"reference": m["reference_dataset3"]["pooled_rmse"]}, indent=1))
