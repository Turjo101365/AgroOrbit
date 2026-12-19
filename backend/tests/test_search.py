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

def _env(farm, drops, free, history):
    e = FarmEnv(land_type=farm[0], irrigation=farm[1], soil=farm[2], drops=list(drops))
    e.reset(seed=0, options={"history": list(history), "soil": farm[2], "free": free})
    return e


def _play(seq, farm, drops, free, history):
    e, total = _env(farm, drops, free, history), 0.0
    for a in seq:
        _, r, _, _, _ = e.step(a)
        total += r
    return total


def _sequences(farm, free, history):
    """Every legal action sequence until the simulator says done. Placement does not depend on rain."""
    out = []

    def dfs(prefix):
        e = _env(farm, (0, 0), free, history)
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


def brute(farm, free=0, history=(), drop=None):
    years = Counter([drop] if drop is not None else search.SCENARIOS)
    pairs = [((d1, d2), n1 * n2) for d1, n1 in years.items() for d2, n2 in years.items()]
    w = sum(n for _, n in pairs)
    vals = {s: sum(n * _play(s, farm, p, free, history) for p, n in pairs) / w for s in _sequences(farm, free, history)}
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


def test_compare_uses_the_rl_seeds_and_reports_groups():
    pytest.importorskip("torch")
    from app.rl import compare, train
    assert compare.EVAL_SEEDS == train.EVAL_SEEDS
    res = compare.main(compare.EVAL_SEEDS[:4])
    assert {"exact_search", "greedy_fair", "greedy_rain_seeing", "rotation_now"} <= res["overall"].keys()
    assert sum(g["farms"] for g in res["by_land_and_irrigation"].values()) == 4
    assert all(v["farms_worse"] == 0 for v in res["exact_vs_baselines"].values())
