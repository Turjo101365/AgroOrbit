"""Backtest (overnight Task 2): income before costs, past-only information, fair comparison, period resampling."""
import random

import pytest

from app.rl import backtest as bt

FARM = ("medium-high", True, None)


def test_units_and_labels():
    assert bt.BIGHA_HA == pytest.approx(0.33 * 0.40468564224)
    # 4 t/ha x 10 quintal/t x 2000 Tk/quintal x 0.13355 ha per bigha
    assert bt.income_per_bigha(4.0, 2000) == pytest.approx(4 * 10 * 2000 * bt.BIGHA_HA)
    assert bt.shift("2009-10", 1) == "2010-11" and bt.shift("2000-01", -1) == "1999-00"
    assert bt.harvest_fy("2010-11", 10) == "2010-11"  # aman harvested in November
    assert bt.harvest_fy("2010-11", 26) == "2011-12"  # aus planted in April, harvested in July: next crop year


def test_periods_are_non_overlapping_two_year_blocks():
    years = [y for p in bt.PERIODS for y in p]
    assert len(years) == len(set(years))
    assert all(bt.shift(a, 1) == b for a, b in bt.PERIODS)


def test_price_uses_that_editions_own_grades():
    prices = {("aman", "2010-11"): [2082, 2201], ("boro", "2021-22"): [2356, 2559, 2703]}
    assert bt.price(prices, "aman", "2010-11", "mean") == pytest.approx(2141.5)
    assert bt.price(prices, "boro", "2021-22", "low") == 2356
    assert bt.price(prices, "boro", "2021-22", "high") == 2703
    assert bt.price(prices, "aus", "2010-11", "mean") is None


def test_past_rain_uses_only_years_before_the_plan():
    rain = {"first_year": 2003, "rain": [100, 50, 100, 100, 100, 999, 999]}
    assert len(bt.past_drops("2008-09", rain)) == 5  # calendar years 2003-2007
    assert bt.past_drops("2008-09", rain) == bt.past_drops("2008-09", {**rain, "rain": rain["rain"][:5] + [0, 0]})


def test_allowed_crops_are_the_same_for_every_method_and_need_prices():
    prices = {(c, y): [1000] for c in ("aman", "boro", "wheat") for y in ("2010-11", "2011-12")}
    prices[("aus", "2011-12")] = [900]
    assert bt.allowed_for(("2010-11", "2011-12"), prices) == {"aman", "boro", "wheat"}


def synthetic(seed=0):
    rng = random.Random(seed)
    years = [bt.fy_label(y) for y in range(2003, 2026)]
    yields = {(d, c, y): round(rng.uniform(1, 6), 2) for d in ("A", "B") for c in bt.MAIN for y in years}
    prices = {(c, y): [rng.randint(1200, 3000), rng.randint(1200, 3000)] for c in bt.MAIN for y in years}
    rain = {"first_year": 2003, "rain": [rng.randint(4000, 8000) for _ in range(23)]}
    return yields, prices, rain


def test_no_future_data_leaks_into_any_plan():
    yields, prices, rain = synthetic()
    start = "2012-13"
    base = bt.choose(start, FARM, 2, set(bt.MAIN), ["A", "B"], yields, prices, "mean", None, rain)
    first = bt.fy_start(start)
    rng = random.Random(1)
    y2 = {k: (v if bt.fy_start(k[2]) < first else rng.uniform(0, 50)) for k, v in yields.items()}
    p2 = {k: (v if bt.fy_start(k[1]) < first else [rng.randint(1, 99999)]) for k, v in prices.items()}
    r2 = {**rain, "rain": [v if rain["first_year"] + i < first else rng.randint(0, 20000)
                           for i, v in enumerate(rain["rain"])]}
    assert bt.choose(start, FARM, 2, set(bt.MAIN), ["A", "B"], y2, p2, "mean", None, r2) == base


def test_past_data_does_change_the_fixed_choice():
    """The leak test above would pass trivially if choose() ignored data; past data must matter."""
    yields, prices, rain = synthetic()
    start = "2012-13"
    base = bt.choose(start, FARM, 2, set(bt.MAIN), ["A"], yields, prices, "mean", None, rain)["fixed_best"]["A"]
    crop = next(c for c in bt.MAIN if c not in base[0])
    boosted = {k: (v * 20 if k[1] == crop and bt.fy_start(k[2]) < bt.fy_start(start) else v)
               for k, v in yields.items()}
    pick = bt.choose(start, FARM, 2, set(bt.MAIN), ["A"], boosted, prices, "mean", None, rain)["fixed_best"]["A"]
    assert crop in pick[0]


def test_every_method_respects_the_crop_limit_and_allowed_crops():
    yields, prices, rain = synthetic()
    allowed = {"aman", "boro", "wheat"}
    out = bt.choose("2010-11", FARM, 2, allowed, ["A"], yields, prices, "mean", None, rain)
    plans = [out["exact"], out["aman_boro"], out["greedy"], out["fixed_best"]["A"][1]]
    for acts in plans:
        placed = bt.placements(acts, FARM, 2)
        assert {c for c, _, _ in placed} <= allowed
        per_year = {}
        for _, s, _ in placed:
            per_year[s // 24] = per_year.get(s // 24, 0) + 1
        assert max(per_year.values(), default=0) <= 2


def test_plan_income_adds_crops_by_harvest_year_and_subtracts_costs():
    yields = {("A", "aman", "2010-11"): 2.0, ("A", "boro", "2010-11"): 4.0}
    prices = {("aman", "2010-11"): [2000], ("boro", "2010-11"): [1500]}
    placed = [("aman", 2, 10), ("boro", 11, 21)]
    inc = bt.plan_income(placed, "2010-11", "A", yields, prices, "mean")
    assert inc == pytest.approx(bt.income_per_bigha(2, 2000) + bt.income_per_bigha(4, 1500))
    costs = {("aman", "A"): 100.0, ("boro", "A"): 200.0}
    assert bt.plan_income(placed, "2010-11", "A", yields, prices, "mean", costs) == pytest.approx(inc - 300)
    assert bt.plan_income([("wheat", 12, 18)], "2010-11", "A", yields, prices, "mean") is None  # no data: no number


def test_bootstrap_resamples_whole_periods():
    lo, hi = bt.bootstrap_periods({"p1": 1.0, "p2": 1.0, "p3": 1.0})
    assert lo == hi == 1.0
    lo, hi = bt.bootstrap_periods({"p1": -5.0, "p2": 5.0, "p3": 0.0}, n=2000, seed=0)
    assert lo < 0 < hi


def test_search_and_greedy_see_only_past_rain(monkeypatch):
    yields, prices, rain = synthetic()
    seen = []
    real_solve, real_greedy = bt.search.solve, bt.search.greedy_actions
    monkeypatch.setattr(bt.search, "solve", lambda *a, **k: seen.append(k["scenarios"]) or real_solve(*a, **k))
    monkeypatch.setattr(bt.search, "greedy_actions", lambda *a, **k: seen.append(k["scenarios"]) or real_greedy(*a, **k))
    bt.choose("2012-13", FARM, 2, set(bt.MAIN), ["A"], yields, prices, "mean", None, rain)
    past = bt.data.rain_drops(rain["rain"][:2012 - 2003])
    assert seen == [past, past]


def test_every_district_has_one_of_eight_divisions():
    assert len(bt.DIVISION) == 64 and len(set(bt.DIVISION.values())) == 8
    assert bt.DIVISION["Cox's Bazar"] == "Chattogram" and bt.DIVISION["Sunamganj"] == "Sylhet"
