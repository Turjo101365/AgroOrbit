"""Phase 3: rain scenarios and the exact rotation search, checked against brute force through the simulator itself."""
import subprocess
import sys
import time
from collections import Counter

import numpy as np
import pytest

from app import data
from app.rl import env as env_mod
from app.rl import search
from app.rl.env import CROP_IDS, FALLOW, FarmEnv, run_fixed
from app.rules import engine

SOIL = engine.Soil(ph=6.4, texture="loam", confirmed=True)


# --- rain scenarios -----------------------------------------------------------------------------------

def test_chirps_scenarios_replace_power_in_the_simulator():
    new = data.rain_drops(data.SCENARIO_RAIN["rain"])
    assert len(new) == 23 and Counter(new) == {0: 16, 10: 7}
    assert env_mod.RECORD_DROPS == new == search.SCENARIOS
    # the old series is unchanged and still available for the side-by-side
    assert data.rain_drops_from_record() == data.rain_drops(data.CLIMATE["rain"])
    assert Counter(data.rain_drops_from_record()) == {0: 18, 10: 6, 20: 4, 40: 2}


def test_rain_drop_method_rounds_shortfall_against_median():
    assert data.rain_drops([100, 100, 100]) == [0, 0, 0]
    assert data.rain_drops([60, 100, 100, 140]) == [40, 0, 0, 0]  # 40 % below the median of 100
    assert data.rain_drops([86, 100, 120]) == [10, 0, 0]  # 14 % -> nearest tested drop


# --- brute force through FarmEnv ----------------------------------------------------------------------

def _env(farm, drops, free, history, limit=None, used=0):
    e = FarmEnv(land_type=farm[0], irrigation=farm[1], soil=farm[2], drops=list(drops), max_crops_per_year=limit)
    e.reset(seed=0, options={"history": list(history), "soil": farm[2], "free": free, "year_counts": {free // 24: used}})
    return e


def _play(seq, farm, drops, free, history, limit=None, used=0):
    e, total = _env(farm, drops, free, history, limit, used), 0.0
    for a in seq:
        _, r, _, _, _ = e.step(a)
        total += r
    return total


def _sequences(farm, free, history, limit=None, used=0):
    """Every legal action sequence until the simulator says done. Placement does not depend on rain."""
    out = []

    def dfs(prefix):
        e = _env(farm, (0, 0), free, history, limit, used)
        done = False
        for a in prefix:
            _, _, done, _, _ = e.step(a)
        if prefix and done:
            out.append(tuple(prefix))
            return
        legal = np.flatnonzero(e.action_masks())
        if not len(legal):
            out.append(tuple(prefix))
            return
        for a in legal:
            dfs(prefix + [int(a)])

    dfs([])
    return out


def brute(farm, free=0, history=(), drop=None, limit=None, used=0):
    years = Counter([drop] if drop is not None else search.SCENARIOS)
    pairs = [((d1, d2), n1 * n2) for d1, n1 in years.items() for d2, n2 in years.items()]
    w = sum(n for _, n in pairs)
    vals = {s: sum(n * _play(s, farm, p, free, history, limit, used) for p, n in pairs) / w
            for s in _sequences(farm, free, history, limit, used)}
    best = max(vals.values())
    return best, sorted(s for s, v in vals.items() if v > best - 1e-6), vals


CASES = [  # (land, irrigation, soil), free, history
    (("medium-high", False, None), 30, ()),
    (("medium-high", True, SOIL), 24, ("boro",)),
    (("low", True, None), 26, ("aman", "boro")),
    (("high", False, SOIL), 33, ("mung",)),
    (("medium-low", True, None), 36, ()),
    (("high", True, None), 40, ("aman",)),
    (("medium-high", True, SOIL), 12, ()),  # 314 plans
    (("low", False, None), 0, ()),  # full two-year plan, 343 plans
    (("medium-high", True, SOIL), 0, ("aman",)),  # full two-year plan, 2087 plans
]


@pytest.mark.parametrize("farm,free,history", CASES)
def test_matches_brute_force_over_scenarios(farm, free, history):
    best, optimal, _ = brute(farm, free, history)
    s = search.solve(*farm, history=list(history), free=free)
    assert s["value"] == pytest.approx(best, abs=1e-5)
    assert s["actions"] == optimal[0]  # ties: the lexicographically smallest optimal plan


@pytest.mark.parametrize("drop", [0, 20, 40])
def test_matches_brute_force_fixed_drop(drop):
    farm, free, history = ("medium-high", True, SOIL), 24, ("aman",)
    best, optimal, _ = brute(farm, free, history, drop=drop)
    s = search.solve(*farm, history=list(history), free=free, drop=drop)
    assert s["value"] == pytest.approx(best, abs=1e-5) and s["actions"] == optimal[0]


def test_ties_resolve_the_same_way_every_time(monkeypatch):
    monkeypatch.setattr(engine, "season_score", lambda r, w, drop=0: 50.0)  # every crop scores the same
    farm, free = ("high", True, None), 24
    best, optimal, _ = brute(farm, free)
    assert len(optimal) > 1  # a real tie
    runs = {search.solve(*farm, free=free)["actions"] for _ in range(3)}
    assert runs == {optimal[0]}


def test_no_allowed_crop_gives_fallow(monkeypatch):
    real = engine.crop_result
    refuse = engine.Check("land", False, "refused in test", "")
    monkeypatch.setattr(engine, "crop_result", lambda *a, **k: (r := real(*a, **k)) and engine.CropResult(
        r.crop, r.start, r.end, r.factors, r.loss, r.checks + [refuse]))
    farm, free = ("medium-high", False, None), 30
    best, optimal, _ = brute(farm, free)
    s = search.solve(*farm, free=free)
    assert set(s["actions"]) == {FALLOW} and s["value"] == best == 0.0 and s["actions"] == optimal[0]


def test_crops_that_cannot_finish_are_never_placed():
    farm, free = ("high", True, None), 40
    s = search.solve(*farm, free=free)
    best, optimal, vals = brute(farm, free)
    assert s["actions"] == optimal[0]
    for step in s["plan"]:
        assert step["crop"] == "fallow" or step["end_slot"] <= data.SLOTS
    # aman could start at 40+ only in a later year that does not exist: never offered
    assert all(CROP_IDS.index("aman") not in seq for seq in vals)


# --- objective, reporting and baselines -------------------------------------------------------------

def test_plan_report_fields():
    s = search.solve("medium-high", True, SOIL)
    assert s["n_crops"] == sum(1 for p in s["plan"] if p["crop"] != "fallow")
    assert s["per_crop"] == pytest.approx(s["value"] / s["n_crops"])
    assert s["worst_case"] <= s["value"] + 1e-9
    assert s["rain"]["mode"] == "scenarios"


@pytest.mark.parametrize("seed", list(range(900_000, 900_300, 15)))
def test_never_worse_than_rain_blind_baselines_on_its_objective(seed):
    e = FarmEnv()
    e.reset(seed=seed)
    farm = (e.land, e.irrigation, e.soil)
    best = search.solve(*farm)["value"]
    for crops in [r["crops"] for r in data.ROTATIONS]:
        assert best >= search.expected(search.fixed_actions(farm, crops), farm) - 1e-9
    assert best >= search.expected(search.greedy_actions(farm), farm) - 1e-9


def test_fixed_actions_replays_run_fixed():
    e = FarmEnv()
    e.reset(seed=900_007)
    farm = (e.land, e.irrigation, e.soil)
    acts = search.fixed_actions(farm, ["boro", "aman", "boro"])
    assert _play(acts, farm, e.drops, 0, ()) == pytest.approx(run_fixed(FarmEnv(), ["boro", "aman", "boro"], 900_007))


def test_solve_is_fast():
    t = time.perf_counter()
    for land in data.LAND_TYPES:
        for irr in (False, True):
            search.solve(land, irr, SOIL)
    assert (time.perf_counter() - t) / 8 < 1.0


def test_search_runs_without_torch():
    code = "import sys, app.rl.propose, app.rl.search; sys.exit('torch' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


# --- API ---------------------------------------------------------------------------------------------

def test_propose_uses_exact_search(client):
    r = client.post("/rl/propose", json={"land_type": "low", "history": ["boro"]}).json()
    assert r["policy"] == "exact_search" and r["method"] == "exact_search" and r["simulated"] is True
    assert r["rain"]["mode"] == "scenarios" and r["plan"]
    assert all(p["allowed"] for p in r["proposals"])
    assert r["proposals"][0]["crop"] == r["plan"][0]["crop"]
    for x in r["refused_by_rules"]:
        assert x["checks"] and all(c["passed"] is False for c in x["checks"])


def test_propose_fixed_drop_is_labelled(client):
    r = client.post("/rl/propose", json={"land_type": "medium-high", "drop": 20}).json()
    assert r["rain"]["mode"] == "fixed_drop" and r["rain"]["drop"] == 20 and "20" in r["rain"]["label"]


# --- Phase 3b: fixed rotations ------------------------------------------------------------------------

def _farm(seed):
    e = FarmEnv()
    e.reset(seed=seed)
    return (e.land, e.irrigation, e.soil)


def _aman_refused_farm():
    """A farm that refuses aman but allows mustard or boro at the start."""
    for seed in range(900_000, 900_300):
        farm = _farm(seed)
        m = search._env(farm, (0, 0)).action_masks()
        if not m[CROP_IDS.index("aman")] and (m[CROP_IDS.index("mustard")] or m[CROP_IDS.index("boro")]):
            return farm
    pytest.fail("no farm refuses aman")


def test_original_rotation_gets_stuck_and_skip_version_does_not():
    farm = _aman_refused_farm()
    stuck = search.fixed_actions(farm, ["aman", "mustard", "boro"])
    assert set(stuck) == {FALLOW}  # the wanted crop never comes, so nothing is planted
    fixed = search.fixed_actions(farm, ["aman", "mustard", "boro"], skip=True)
    assert any(a != FALLOW for a in fixed)
    assert CROP_IDS.index("aman") not in fixed


def test_skip_takes_the_next_allowed_crop_in_order():
    farm = _aman_refused_farm()
    e = search._env(farm, (0, 0))
    mask = e.action_masks()
    want = [c for c in ("mustard", "boro") if mask[CROP_IDS.index(c)]]
    acts = search.fixed_actions(farm, ["aman", "mustard", "boro"], skip=True)
    if want:
        assert acts[0] == CROP_IDS.index(want[0])


def test_aman_boro_is_a_baseline():
    assert {"id": "aman_boro", "crops": ["aman", "boro"]} in search.BASELINE_ROTATIONS
    assert all(r in search.BASELINE_ROTATIONS for r in data.ROTATIONS)


# --- Phase 3b: crops per year -------------------------------------------------------------------------

def test_crop_year_is_the_planting_year():
    assert env_mod.crop_year(0) == 0 and env_mod.crop_year(23) == 0 and env_mod.crop_year(24) == 1
    # Aus is planted at slot 18 and harvested at 24, the first slot of the next crop year: it counts for year 0
    e = _env(("medium-high", True, None), (0, 0), 18, ())
    e.limit = 1
    e.step(CROP_IDS.index("aus"))
    assert e.year_counts == {0: 1}


def test_crop_crossing_the_year_boundary_counts_where_it_is_planted(monkeypatch):
    long_mung = dict(data.CROPS["mung"], early=20, late=20, length=8)  # planted slot 20, harvested slot 28
    monkeypatch.setitem(data.CROPS, "mung", long_mung)
    farm = ("high", True, None)
    e = FarmEnv(land_type="high", irrigation=True, max_crops_per_year=1, drops=[0, 0])
    e.reset(seed=0, options={"free": 20, "soil": None})
    mung = CROP_IDS.index("mung")
    assert e.action_masks()[mung]
    e.step(mung)
    assert e.year_counts == {0: 1} and e.free == 28
    assert any(e.action_masks()[:FALLOW])  # year 1 has room again
    best, optimal, _ = brute(farm, 20, (), limit=1)
    assert search.solve(*farm, free=20, max_crops_per_year=1)["actions"] == optimal[0]


def test_limit_masks_crops_in_a_full_year():
    e = FarmEnv(land_type="high", irrigation=True, max_crops_per_year=1, drops=[0, 0])
    e.reset(seed=0, options={"soil": None})
    first = next(a for a in range(FALLOW) if e.action_masks()[a] and e._try(a).start < 24)
    e.step(first)
    for a in range(FALLOW):
        r = e._try(a)
        if r is not None and r.start < 24:
            assert not e.action_masks()[a]


LIMIT_CASES = [  # farm, free, history, limit
    (("medium-high", True, SOIL), 0, (), 1),
    (("medium-high", True, SOIL), 0, ("aman",), 2),
    (("high", True, None), 0, (), 3),
    (("low", False, None), 0, (), 2),
    (("medium-low", True, SOIL), 12, ("boro",), 2),
]


@pytest.mark.parametrize("farm,free,history,limit", LIMIT_CASES)
def test_limit_matches_brute_force(farm, free, history, limit):
    best, optimal, _ = brute(farm, free, history, limit=limit)
    s = search.solve(*farm, history=list(history), free=free, max_crops_per_year=limit)
    assert s["value"] == pytest.approx(best, abs=1e-5) and s["actions"] == optimal[0]
    for y in (0, 1):
        assert sum(1 for p in s["plan"] if p["crop"] != "fallow" and p["start_slot"] // 24 == y) <= limit


def test_limit_counts_crops_already_planted_this_year():
    farm, free = ("high", True, None), 12
    s = search.solve(*farm, free=free, max_crops_per_year=1, used=1)
    assert all(p["start_slot"] >= 24 for p in s["plan"] if p["crop"] != "fallow")
    best, optimal, _ = brute(farm, free, (), limit=1, used=1)
    assert s["actions"] == optimal[0]


def test_history_counts_toward_the_first_year():
    # aman (slots 1-9) then boro (13-21): the plan starts at 21 in the same crop year, which already has 2 crops
    u = search.used_this_year(["aman", "boro"])
    assert u == (21, 2)
    assert search.used_this_year(["aus"]) == (0, 0)  # aus ends at 24: a new crop year starts
    assert search.used_this_year([]) == (0, 0)


def test_plan_gaps():
    plan = [{"crop": "aman", "start_slot": 1, "end_slot": 9}, {"crop": "fallow", "start_slot": 9, "end_slot": 15},
            {"crop": "aus", "start_slot": 18, "end_slot": 24}, {"crop": "mung", "start_slot": 24, "end_slot": 29}]
    assert search.plan_gaps(plan) == [9, 0]  # fallow counts as gap time


# --- Phase 3b: evaluation and API ---------------------------------------------------------------------

def test_compare_is_fair():
    pytest.importorskip("torch")
    from app.rl import compare, train
    assert compare.EVAL_SEEDS == train.EVAL_SEEDS
    assert not set(compare.SELECT_SEEDS) & set(compare.EVAL_SEEDS)
    res = compare.main(compare.EVAL_SEEDS[:4], compare.SELECT_SEEDS[:4])
    for limit in ("2", "3"):
        r = res["limits"][limit]
        assert {"exact_search", "greedy_fair", "greedy_rain_seeing", "rotation_now", "rotation_now_skip",
                "rotation_aman_boro_skip"} <= r["overall"].keys()
        assert r["best_fixed_rotation"].endswith("_skip")
        assert sum(g["farms"] for g in r["by_land_and_irrigation"].values()) == 4
        assert all(v["farms_worse"] == 0 for v in r["exact_vs_baselines"].values())
        assert "zero_crop_farms" in r and "gaps" in r


def test_propose_limit_is_optional_and_validated(client):
    r = client.post("/rl/propose", json={"land_type": "high"}).json()
    assert r["max_crops_per_year"] == 2
    r3 = client.post("/rl/propose", json={"land_type": "high", "max_crops_per_year": 3}).json()
    assert r3["max_crops_per_year"] == 3 and r3["n_crops"] >= r["n_crops"]
    for bad in (0, 4):
        assert client.post("/rl/propose", json={"land_type": "high", "max_crops_per_year": bad}).status_code == 422
    assert "23 past years" in r["worst_case_label"]


# --- Phase 3b: rain report (report only; the simulator is unchanged) ----------------------------------

def test_slot_months_and_crop_seasons():
    from app.rl import rain_report as rr
    assert rr.month_of_slot(0) == 7 and rr.month_of_slot(1) == 7 and rr.month_of_slot(11) == 12 and rr.month_of_slot(23) == 6
    # aman: planted slots 1-3, 8 slots long, so from the earliest planting (slot 1) to the latest harvest (slot 11)
    assert rr.season_months("aman") == [7, 8, 9, 10, 11, 12]
    assert rr.season_months("boro")[0] == 1  # planted from slot 13 (January)


def test_season_totals_use_the_crop_year():
    from app.rl import rain_report as rr
    monthly = {(2003, m): 10.0 for m in range(7, 13)} | {(2004, m): 1.0 for m in range(1, 7)}
    assert rr.season_total(monthly, 2003, [11, 12, 1]) == 21.0  # Nov-Dec 2003 + Jan 2004
    assert rr.season_total(monthly, 2004, [11]) is None  # year not complete


def test_rain_report_districts(tmp_path):
    from app.rl import rain_report as rr
    rows = [("Sunamganj", y, m, 100.0 if y != 2005 else 40.0) for y in range(2003, 2008) for m in range(1, 13)]
    f = tmp_path / "c.csv"
    f.write_text("district,year,month,rain_mm,cells,source\n" + "".join(f"{d},{y},{m},{r},1,x\n" for d, y, m, r in rows))
    rep = rr.report(f, ["Sunamganj"])["Sunamganj"]
    assert rep["yearly"]["drops"] == {"0": 4, "40": 1} and rep["yearly"]["max_shortfall_pct"] == 60.0
    assert set(rep["seasons"]) == set(data.CROPS)


# --- backtest options: allowed crops and past-only rain -----------------------------------------------

def test_allowed_crops_limit_every_method():
    farm, allowed = ("medium-high", True, SOIL), {"aman", "aus", "boro", "wheat"}
    s = search.solve(*farm, allowed=allowed, max_crops_per_year=2)
    assert {p["crop"] for p in s["plan"]} <= allowed | {"fallow"}
    g = search.greedy_actions(farm, limit=2, allowed=allowed)
    assert {CROP_IDS[a] for a in g if a != FALLOW} <= allowed


def test_new_options_default_to_old_behaviour():
    farm = ("low", True, None)
    assert search.solve(*farm, max_crops_per_year=2) == search.solve(*farm, max_crops_per_year=2, allowed=None,
                                                                      scenarios=None)
    assert search.greedy_actions(farm, limit=2) == search.greedy_actions(farm, limit=2, allowed=None, scenarios=None)


def test_scenarios_replace_the_rain_record():
    farm = ("medium-high", True, SOIL)
    a = search.solve(*farm, scenarios=[40, 40, 40], max_crops_per_year=2)
    b = search.solve(*farm, drop=40, max_crops_per_year=2)
    assert a["actions"] == b["actions"] and a["value"] == pytest.approx(b["value"])
