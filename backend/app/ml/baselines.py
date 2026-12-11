"""LightGBM and XGBoost baselines, with logistic regression as the floor to beat.

Task: flag seasons whose rule score is likely to fall below the safe line.
Data: one row per (NASA POWER year, crop, land type, irrigation, soil pH). The label is the rule engine's
season score after that year's rain shortfall plus simulated field noise, so these are SIMULATED results.
Validation: leave one year out, so a model is never tested on a year it saw.
These models do not set scores. They only flag risky seasons for the rule engine to explain.

    python -m app.ml.baselines
"""
import json
import warnings

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app import data
from app.config import ROOT
from app.rules import engine

RESULTS = ROOT / "ml_results.json"
CROPS = list(data.CROPS)


def build(seed: int = 0):
    rng = np.random.default_rng(seed)
    rain = np.array(data.CLIMATE["rain"], float)
    median = float(np.median(rain))
    X, y, groups = [], [], []
    for yi, r in enumerate(rain):
        short = max(0.0, (median - r) / median * 100)
        for ci, crop in enumerate(CROPS):
            start = data.CROPS[crop]["early"]
            for li, land in enumerate(data.LAND_TYPES):
                for irr in (0, 1):
                    for ph in (5.2, 6.0, 6.8, 7.4):
                        cr = engine.crop_result(crop, start, land, bool(irr), engine.Soil(ph=ph, confirmed=True))
                        if not cr.allowed:
                            continue
                        base = engine.score(cr.factors, list(data.DEFAULT_WEIGHTS))
                        slope = cr.loss[10] / 10
                        noisy = base - slope * short * rng.uniform(0.6, 1.4) + rng.normal(0, 4)
                        X.append([r / median - 1, short, ci, li, irr, ph, engine.season_rain(start, start + data.CROPS[crop]["length"])])
                        y.append(int(noisy < data.SAFE_LINE))
                        groups.append(1995 + yi)
    return np.array(X), np.array(y), np.array(groups)


def models():
    import lightgbm as lgb
    import xgboost as xgb
    return {
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        "lightgbm": lgb.LGBMClassifier(n_estimators=150, learning_rate=0.05, num_leaves=15, verbose=-1),
        "xgboost": xgb.XGBClassifier(n_estimators=150, learning_rate=0.05, max_depth=4, eval_metric="logloss"),
    }


def run(seed: int = 0, save: bool = True) -> dict:
    X, y, g = build(seed)
    out = {"task": "flag seasons below the safe line of 70", "rows": int(len(y)), "risky_share": round(float(y.mean()), 3),
           "validation": "leave one year out (30 folds)", "note": "Simulated labels from the rule engine plus noise. Not field results.",
           "models": {}}
    for name, model in models().items():
        prob = np.zeros(len(y))
        for tr, te in LeaveOneGroupOut().split(X, y, g):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model.fit(X[tr], y[tr])
                prob[te] = model.predict_proba(X[te])[:, 1]
        out["models"][name] = {"auc": round(float(roc_auc_score(y, prob)), 3),
                               "accuracy": round(float(accuracy_score(y, prob > 0.5)), 3)}
    if save:
        RESULTS.write_text(json.dumps(out, indent=2))
    return out


def load() -> dict | None:
    return json.loads(RESULTS.read_text()) if RESULTS.exists() else None


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
