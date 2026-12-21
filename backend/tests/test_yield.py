"""Phase 1: year rules, cleaning rules, weather helpers, leakage and the /ml/yield API."""
import json

import numpy as np
import pytest

from app.ml import fetch_weather as fw
from app.ml import yield_model
from app.ml.districts import canon

pd = pytest.importorskip("pandas")
prep = pytest.importorskip("app.ml.prepare_yield")


# --- year rules (one per crop, never one shift for all) ---------------------------------------------

@pytest.mark.parametrize("crop,period,expected", [
    ("boro", 2018, ("2016-17", 2017)),   # harvested in Y-1
    ("aman", 2018, ("2017-18", 2017)),   # crop year (Y-1)-Y, harvested in Y-1
    ("aus", 2018, ("2017-18", 2017)),
    ("wheat", 2018, ("2017-18", 2018)),  # no shift: harvested early in Y
    ("mustard", 2018, ("2017-18", 2018)),
    ("mung", 2018, ("2017-18", 2018)),
])
def test_fews_year_rule_per_crop(crop, period, expected):
    assert prep.fews_years(crop, period) == expected


def test_fews_year_rule_unknown_crop():
    with pytest.raises(ValueError):
        prep.fews_years("jute", 2018)


@pytest.mark.parametrize("crop,cy,harvest", [
    ("aman", "2020-21", 2020), ("aus", "2020-21", 2020), ("boro", "2020-21", 2021), ("wheat", "2020-21", 2021)])
def test_harvest_from_crop_year(crop, cy, harvest):
    assert prep.harvest_from_crop_year(crop, cy) == harvest


def test_crop_year_wraps_century():
    assert prep.crop_year(1999) == "1999-00"


def test_unverified_year_rules_are_marked():
    assert prep.YEAR_RULE["mustard"] != "verified" and prep.YEAR_RULE["mung"] != "verified"
    assert all(prep.YEAR_RULE[c] == "verified" for c in ("aman", "aus", "boro", "wheat"))


# --- cleaning rules ----------------------------------------------------------------------------------

def _fews_csv(tmp_path, rows):
    cols = ["fnid", "admin_2", "product", "crop_production_system", "indicator", "status", "value",
            "period_date", "publication_name"]
    p = tmp_path / "fews.csv"
    pd.DataFrame(rows, columns=cols).to_csv(p, index=False)
    return p


def _key(crop):
    return next(k for k, v in prep.FEWS_CROPS.items() if v == crop)


def test_load_fews_drops_old_greater_and_corrupt_years(tmp_path):
    rows = [
        ["BD1983A1", "Dhaka", *_key("wheat"), "Yield", "Collected", "2.5", "2010-01-01", "pub"],        # old codes
        ["BD2015A1", "Gazipur", *_key("mustard"), "Yield", "Collected", "5.0", "2021-01-01", "pub"],    # 2021
        ["BD2015A1", "Jhalokati", *_key("wheat"), "Yield", "Collected", "3.1", "2018-01-01", "pub"],    # kept
        ["BD2015A1", "Pabna", *_key("wheat"), "Yield", "Not Collected", "", "2018-01-01", "pub"],       # empty
    ]
    out, counts = prep.load_fews(_fews_csv(tmp_path, rows))
    assert counts["drop_old_greater_districts"] == 1
    assert counts["drop_mustard_mung_2021"] == 1
    assert counts["drop_not_collected_or_empty"] == 1
    assert out.to_dict("records") == [{"district": "Jhalakathi", "crop": "wheat", "crop_year": "2017-18",
                                       "harvest_year": 2018, "yield_t_ha": 3.1, "source": "fews", "publication": "pub"}]


def test_load_fews_drops_greater_districts_under_new_codes(tmp_path):
    greater = sorted(prep.GREATER_DISTRICTS)[:2]
    rows = [["BD2015A1", d, *_key("wheat"), "Yield", "Collected", "2.0", "2008-01-01", "pub"] for d in greater]
    rows.append(["BD2015A1", "Gazipur", *_key("wheat"), "Yield", "Collected", "2.0", "2009-01-01", "pub"])
    out, counts = prep.load_fews(_fews_csv(tmp_path, rows))
    assert counts["drop_greater_districts_under_new_codes"] == 2
    assert list(out["harvest_year"]) == [2009]


def test_load_fews_all_rows_dropped_keeps_columns(tmp_path):
    rows = [["BD2015A1", "Bogra", *_key("wheat"), "Yield", "Collected", "2.0", "2008-01-01", "pub"]]
    out, _ = prep.load_fews(_fews_csv(tmp_path, rows))
    assert out.empty and "harvest_year" in out.columns


def _row(district, crop, cy, y, source):
    return {"district": district, "crop": crop, "crop_year": cy, "harvest_year": prep.harvest_from_crop_year(crop, cy),
            "yield_t_ha": y, "source": source, "publication": "p"}


def test_clean_rules_and_source_priority():
    rows = pd.DataFrame([
        _row("Chandpur", "boro", "2016-17", 4.0, "dataset4"),     # known source error
        _row("Bogura", "boro", "2016-17", 9.5, "fews"),           # above 8.0 ceiling
        _row("Bogura", "aman", "2016-17", 0.0, "fews"),           # zero yield
        _row("Bogura", "boro", "2017-18", 4.1, "fews"),
        _row("Bogura", "boro", "2017-18", 4.2, "dataset4"),       # wins for boro
        _row("Bogura", "aman", "2017-18", 2.6, "dataset2"),       # wins for aman
        _row("Bogura", "aman", "2017-18", 2.5, "fews"),
    ])
    counts = {}
    out = prep.clean(rows, counts)
    assert counts["drop_known_source_error"] == 1
    assert counts["drop_above_ceiling"] == 1
    assert counts["drop_zero_yield"] == 1
    assert counts["merged_duplicate_source_rows"] == 2
    got = {(r.crop, r.source, r.yield_t_ha) for r in out.itertuples()}
    assert got == {("boro", "dataset4", 4.2), ("aman", "dataset2", 2.6)}
    assert set(out["year_rule"]) == {"verified"}


@pytest.mark.parametrize("raw,name", [("Bogra", "Bogura"), ("  chittagong ", "Chattogram"), ("Jhalokati", "Jhalakathi"),
                                      ("Chapai Nawabganj", "Chapainawabganj"), ("Dhaka", "Dhaka")])
def test_canon_aliases(raw, name):
    assert canon(raw) == name


# --- weather helpers ---------------------------------------------------------------------------------

def _lzw_encode(data: bytes) -> bytes:
    """Minimal TIFF LZW encoder (MSB-first, early change) used only to test the decoder."""
    table = {bytes([i]): i for i in range(256)}
    nxt, width, out, bits, nbits = 258, 9, [], 0, 0

    def emit(code):
        nonlocal bits, nbits
        bits = (bits << width) | code
        nbits += width
        while nbits >= 8:
            nbits -= 8
            out.append((bits >> nbits) & 0xFF)

    emit(256)
    w = b""
    for b in data:
        wc = w + bytes([b])
        if wc in table:
            w = wc
            continue
        emit(table[w])
        table[wc] = nxt
        nxt += 1
        if nxt >= (1 << width) and width < 12:
            width += 1
        w = bytes([b])
        if nxt >= 4094:  # table full: reset like libtiff
            emit(256)
            table = {bytes([i]): i for i in range(256)}
            nxt, width = 258, 9
    if w:
        emit(table[w])
    emit(257)
    if nbits:
        out.append((bits << (8 - nbits)) & 0xFF)
    return bytes(out)


def test_lzw_round_trip():
    data = np.linspace(0, 500, 4096, dtype=np.float32).tobytes() + b"abababababab" * 50
    assert fw.lzw_decode(_lzw_encode(data)) == data


def test_in_ring_square_with_hole():
    square = [(0, 0), (4, 0), (4, 4), (0, 4), (0, 0)]
    hole = [(1, 1), (3, 1), (3, 3), (1, 3), (1, 1)]
    x = np.array([0.5, 2.0, 5.0])
    y = np.array([0.5, 2.0, 2.0])
    assert list(fw.in_ring(x, y, square)) == [True, True, False]
    assert list(fw.in_ring(x, y, square) & ~fw.in_ring(x, y, hole)) == [True, False, False]


# --- validation has no leakage -----------------------------------------------------------------------

def test_oof_never_trains_on_the_scored_year(monkeypatch):
    tr_mod = pytest.importorskip("app.ml.train_yield")
    pool = pd.DataFrame([{"district": d, "harvest_year": y, "y": 3 + 0.1 * (y - 2015) + (0.2 if d == "A" else 0)}
                         for d in ("A", "B") for y in range(2015, 2021)])
    seen = []
    real_fit = tr_mod.fit
    monkeypatch.setattr(tr_mod, "fit", lambda kind, tr: (seen.append(set(tr["harvest_year"])), real_fit(kind, tr))[1])
    tr_mod.oof("district_trend", pool, [2018, 2019, 2020], "loyo")
    assert [2018 in seen[0], 2019 in seen[1], 2020 in seen[2]] == [False, False, False]
    seen.clear()
    tr_mod.oof("district_trend", pool, [2019, 2020], "forward")
    assert max(seen[0]) == 2018 and max(seen[1]) == 2019


# --- serving-condition rules ---------------------------------------------------------------------------

def test_steps_ahead_variants():
    tr_mod = pytest.importorskip("app.ml.train_yield")
    assert tr_mod.steps_ahead("full", 3) == 3.0
    assert tr_mod.steps_ahead("flat", 3) == 0.0
    assert tr_mod.steps_ahead("damped", 2) == pytest.approx(tr_mod.PHI + tr_mod.PHI ** 2)


def test_target_year_is_next_harvest():
    from datetime import date
    assert yield_model.target_year("boro", date(2026, 12, 19)) == 2027
    assert yield_model.target_year("boro", date(2026, 3, 1)) == 2026
    assert yield_model.target_year("boro", date(2026, 5, 1)) == 2027  # harvest month itself counts as passed
    assert yield_model.target_year("aman", date(2026, 12, 1)) == 2027
    tr_mod = pytest.importorskip("app.ml.train_yield")
    assert tr_mod.target_year is yield_model.target_year  # one rule for training and serving


def test_pick_family_needs_two_percent_in_both_validations():
    tr_mod = pytest.importorskip("app.ml.train_yield")
    v = lambda lo, fw: {"loyo": {"rmse": lo}, "forward": {"rmse": fw}}
    # mung-like: trend 0.9% / 1.3% better -> average
    assert tr_mod.pick_family({"district_average": v(0.171, 0.2247), "district_trend": v(0.1695, 0.2218)})[0] == "district_average"
    assert tr_mod.pick_family({"district_average": v(1.0, 1.0), "district_trend": v(0.97, 0.97)})[0] == "district_trend"
    # ridge must beat the trend too, in both validations
    assert tr_mod.pick_family({"district_average": v(1.0, 1.0), "district_trend": v(0.9, 0.9),
                               "ridge_normal": v(0.85, 0.89)})[0] == "district_trend"


def test_pick_served_falls_back_to_average():
    tr_mod = pytest.importorskip("app.ml.train_yield")
    r = lambda x: {"rmse": x}
    hz = {"district_average": r(1.0), "trend_full": r(0.99), "trend_damped": r(0.995), "trend_flat": r(1.2)}
    assert tr_mod.pick_served("district_trend", hz)[0] == "district_average"
    hz["trend_damped"] = r(0.8)
    assert tr_mod.pick_served("district_trend", hz)[0] == "trend_damped"


def test_horizon_oof_uses_exact_gap_and_only_earlier_years():
    tr_mod = pytest.importorskip("app.ml.train_yield")
    years = [2014, 2015, 2016, 2017, 2018, 2020, 2022]  # mustard-like gaps
    pool = pd.DataFrame([{"district": d, "harvest_year": y, "y": 1.0 + 0.01 * (y - 2014)} for d in ("A", "B") for y in years])
    o = tr_mod.horizon_oof("district_trend", pool, 2, "full")
    # 2016/2017 have < 3 training years; 2018 trains on 2014-2016; 2020 on <=2018; 2022 on <=2020
    assert sorted(o["fold"].unique()) == [2018, 2020, 2022]
    assert tr_mod.horizon_oof("district_trend", pool, 3, "full")["fold"].unique().tolist() == [2020]  # 2022: last year 2018, gap 4
    for y in o["fold"].unique():
        assert y - 2 in years


def test_range_never_narrower_than_one_year_errors():
    tr_mod = pytest.importorskip("app.ml.train_yield")
    o_h = pd.DataFrame({"y": [1.0, 1.1, 0.9, 1.0], "pred": [1.0] * 4, "fold": [1, 1, 2, 2]})
    o_1 = pd.DataFrame({"y": [2.0, 0.0, 1.0, 1.0], "pred": [1.0] * 4, "fold": [1, 1, 2, 2]})
    lo, hi = tr_mod.build_range(o_h, o_1)
    assert lo <= np.quantile([1.0, -1.0, 0, 0], 0.1) and hi >= np.quantile([1.0, -1.0, 0, 0], 0.9)


# --- API ---------------------------------------------------------------------------------------------

def _crop(variant, by_h, verified=True, ranges=None, **kw):
    ranges = ranges or {str(h): {"q10": -0.3, "q90": 0.25, "coverage": 0.8, "test_years": 6, "rmse": 0.3} for h in (1, 2, 3)}
    return {"model": "district_trend", "variant": variant, "last_data_year": 2025, "horizon_tested": 2,
            "year_rule": "verified" if verified else "unverified", "training_years": [2016, 2025], "mean_yield": 4.0,
            "ranges": ranges, "sources": ["test"], "districts": {"Bogura": {"by_h": by_h, "district_mean": 4.0}}} | kw


BY_H = [4.2 + 0.05 * k for k in range(10)]  # estimate h = k + 1 years after 2025
MODEL = {"version": "yield_v1", "crops": {
    "boro": _crop("trend_full", BY_H),
    "mung": _crop("district_average", [1.0] * 10, verified=False, mean_yield=1.0,
                  ranges={"1": {"q10": -0.2, "q90": 0.2, "coverage": 0.78, "test_years": 2, "rmse": 0.25}}),
}}


@pytest.fixture
def fake_model(tmp_path, monkeypatch):
    path, met = tmp_path / "yield_v1.json", tmp_path / "yield_v1_metrics.json"
    path.write_text(json.dumps(MODEL))
    met.write_text(json.dumps({"version": "yield_v1", "crops": {}}))
    monkeypatch.setattr(yield_model, "PATH", path)
    monkeypatch.setattr(yield_model, "METRICS", met)
    yield_model.load.cache_clear()
    yield
    yield_model.load.cache_clear()


def test_estimate_follows_request_date(fake_model):
    from datetime import date
    b = yield_model.estimate("Bogra", "boro", today=date(2026, 3, 1))  # Boro 2026 still ahead: 1 year after 2025
    assert (b["target_year"], b["years_ahead"]) == (2026, 1) and b["estimate"] == 4.2
    b = yield_model.estimate("Bogura", "boro", today=date(2026, 12, 19))
    assert (b["target_year"], b["last_data_year"], b["years_ahead"]) == (2027, 2025, 2)
    assert b["estimate"] == 4.25 and b["low"] == 3.95 and b["high"] == 4.5
    assert b["confidence"] == "normal" and b["confidence_reasons"] == []
    assert not any("tested" in w for w in b["warnings"])


def test_estimate_beyond_tested_horizon_warns(fake_model):
    from datetime import date
    b = yield_model.estimate("Bogura", "boro", today=date(2029, 6, 1))  # target 2030, 5 years ahead, tested up to 3
    assert (b["target_year"], b["years_ahead"]) == (2030, 5) and b["estimate"] == round(BY_H[4], 2)
    assert any("tested up to 3 years" in w and "too narrow" in w for w in b["warnings"])
    assert b["confidence"] == "low" and any("beyond" in r for r in b["confidence_reasons"])


def test_untested_gap_uses_next_wider_horizon(fake_model):
    from datetime import date
    c = MODEL["crops"]["boro"] | {"ranges": {"1": MODEL["crops"]["boro"]["ranges"]["1"],
                                             "3": {"q10": -0.5, "q90": 0.5, "coverage": 0.8, "test_years": 4, "rmse": 0.3}}}
    yield_model.PATH.write_text(json.dumps({"version": "yield_v1", "crops": {"boro": c}}))
    yield_model.load.cache_clear()
    b = yield_model.estimate("Bogura", "boro", today=date(2026, 12, 19))  # h=2 untested -> range from h=3
    assert b["low"] == round(BY_H[1] - 0.5, 2) and b["confidence"] == "normal"


def test_confidence_low_with_reasons(fake_model):
    from datetime import date
    b = yield_model.estimate("Bogura", "mung", today=date(2026, 12, 19))
    assert b["confidence"] == "low"
    text = " ".join(b["confidence_reasons"])
    assert "harvest year" in text and "only 2 test years" in text and "25%" in text and "beyond" in text


def test_stale_model_refuses(fake_model):
    from datetime import date
    with pytest.raises(yield_model.StaleModel):
        yield_model.estimate("Bogura", "boro", today=date(2040, 1, 1))


def test_old_format_file_is_stale(fake_model):
    old = {k: v for k, v in MODEL["crops"]["boro"].items() if k != "ranges"}
    yield_model.PATH.write_text(json.dumps({"version": "yield_v1", "crops": {"boro": old}}))
    yield_model.load.cache_clear()
    with pytest.raises(yield_model.StaleModel):
        yield_model.estimate("Bogura", "boro")


def test_ml_yield_api(client, fake_model):
    r = client.post("/ml/yield", json={"district": "Bogra", "crop": "boro"})
    assert r.status_code == 200
    b = r.json()
    assert b["district"] == "Bogura" and b["model"] == "trend_full" and b["kind"] == "ml_estimate"
    assert {"unit", "model_version", "training_years", "sources", "warnings", "confidence", "confidence_reasons",
            "target_year", "years_ahead"} <= b.keys()
    assert "rain_drop" not in b


def test_ml_yield_unknowns(client, fake_model):
    assert client.post("/ml/yield", json={"district": "Nowhere", "crop": "boro"}).status_code == 404
    assert client.post("/ml/yield", json={"district": "Bogura", "crop": "jute"}).status_code == 422
    assert client.post("/ml/yield", json={"district": "Bogura", "crop": "wheat"}).status_code == 404


def test_shipped_model_confidence():
    """The trained file, on the training date: low for wheat, mustard and mung only."""
    from datetime import date
    if not yield_model.PATH.exists():
        pytest.skip("model not trained")
    yield_model.load.cache_clear()
    low = {c for c in yield_model.CROPS
           if yield_model.estimate(yield_model.districts(c)[0], c, today=date(2026, 12, 19))["confidence"] == "low"}
    assert low == {"wheat", "mustard", "mung"}
    assert all(len(d["by_h"]) == yield_model.MAX_SERVE_H for d in yield_model.load()["crops"]["boro"]["districts"].values())


def test_ml_yield_metrics(client, fake_model):
    assert client.get("/ml/yield/metrics").json()["version"] == "yield_v1"


def test_ml_baselines_labelled_simulated(client, monkeypatch, tmp_path):
    from app import config
    (tmp_path / "ml_results.json").write_text(json.dumps({"models": {}}))
    monkeypatch.setattr(config, "ROOT", tmp_path)
    b = client.get("/ml/baselines").json()
    assert b["simulated"] is True and "rules" in b["label"]


def test_ml_baselines_missing_file_is_200_with_note(client, monkeypatch, tmp_path):
    from app import config
    monkeypatch.setattr(config, "ROOT", tmp_path)
    r = client.get("/ml/baselines")
    assert r.status_code == 200 and r.json()["available"] is False and "/ml/yield/metrics" in r.json()["note"]


def test_openapi_has_summaries_and_marks_writes(client):
    paths = client.get("/openapi.json").json()["paths"]
    ops = [(p, mth, op) for p, v in paths.items() for mth, op in v.items()]
    assert ops and all(op.get("summary") and op.get("description") for _, _, op in ops)
    for p, mth in [("/plots", "post"), ("/plots/{plot_id}/soil", "post"), ("/soil/{soil_id}", "patch"), ("/plans", "post")]:
        assert "WRITES" in paths[p][mth]["description"]
    assert "exact search at POST /rl/propose" in paths["/rl/policies"]["get"]["description"]
