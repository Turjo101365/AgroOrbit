"""Phase 3 evaluation: exact search against the baselines on the same 300 seeds as the RL runs.

python -m app.rl.compare  ->  models/rotation_search_v1.json

Each seed is a random farm (land, irrigation, soil) and a drawn pair of yearly rain drops.
- objective: the plan's score averaged over all CHIRPS scenario pairs (what the search maximises)
- drawn:     the score under this seed's own drops
- worst:     the lowest score over the scenario pairs
Rain-blind methods: exact_search, greedy_fair (knows only the scenario average), fixed rotations.
greedy_rain_seeing is the old env.greedy_action: it sees each season's drop, so it is an unfair reference.
"""
import json
import statistics
import sys
import time
from collections import Counter, defaultdict

from app import data
from app.config import ROOT
from app.rl import search
from app.rl.env import FALLOW, FarmEnv, greedy_action, run_policy


OUT = ROOT / "models" / "rotation_search_v1.json"
EVAL_SEEDS = list(range(900_000, 900_300))  # the same 300 seeds as app.rl.train (not imported: it loads torch)


def _rain_seeing(farm, drops) -> tuple[float, int]:
    e = FarmEnv(land_type=farm[0], irrigation=farm[1], soil=farm[2], drops=list(drops))
    total, plan = run_policy(e, lambda env, obs: greedy_action(env), 0, options={"soil": farm[2]})
    return total, sum(p["crop"] != "fallow" for p in plan)


def farm_rows(seed: int) -> tuple[dict, dict]:
    e = FarmEnv()
    e.reset(seed=seed)
    farm, drops = (e.land, e.irrigation, e.soil), tuple(e.drops)
    t = time.perf_counter()
    s = search.solve(*farm)
    ms = (time.perf_counter() - t) * 1000
    plans = {"exact_search": s["actions"], "greedy_fair": search.greedy_actions(farm)}
    plans |= {"rotation_" + r["id"]: search.fixed_actions(farm, r["crops"]) for r in data.ROTATIONS}
    rows = {}
    for name, acts in plans.items():
        n = sum(a != FALLOW for a in acts)
        obj = search.expected(acts, farm)
        rows[name] = {"objective": obj, "drawn": search.play(acts, farm, drops), "worst": search.worst(acts, farm),
                      "n_crops": n, "per_crop": obj / n if n else 0.0}
    pairs = search._pairs(None)
    runs = [(_rain_seeing(farm, p), k) for p, k in pairs]
    w = sum(k for _, k in pairs)
    obj = sum(k * v for (v, _), k in runs) / w
    n = statistics.mean(c for (_, c), _ in runs)
    rows["greedy_rain_seeing"] = {"objective": obj, "drawn": _rain_seeing(farm, drops)[0],
                                  "worst": min(v for (v, _), _ in runs), "n_crops": n, "per_crop": obj / n if n else 0.0}
    meta = {"land": farm[0], "irrigation": farm[1], "soil_confirmed": farm[2] is not None, "drops": drops, "solve_ms": ms}
    return meta, rows


def summarise(rows: list[dict]) -> dict:
    """Means per method; per_crop is mean objective / mean crops, the same way for every method."""
    out = {}
    for m in rows[0]:
        o = {k: statistics.mean(r[m][k] for r in rows) for k in ("objective", "drawn", "worst", "n_crops")}
        o["per_crop"] = o["objective"] / o["n_crops"] if o["n_crops"] else 0.0
        out[m] = {k: round(v, 4) for k, v in o.items()}
    return out


def main(seeds=EVAL_SEEDS) -> dict:
    metas, rows = zip(*(farm_rows(s) for s in seeds))
    overall = summarise(rows)
    fixed = [m for m in overall if m.startswith("rotation_")]
    best_fixed = max(fixed, key=lambda m: overall[m]["objective"])  # picked on these same seeds: favours the baseline
    blind = ["greedy_fair", best_fixed, "rotation_now"]
    # Does the search win only by fitting in more crops?
    wins = {}
    for b in dict.fromkeys(blind):
        better = [r for r in rows if r["exact_search"]["objective"] > r[b]["objective"] + 1e-9]
        wins[b] = {"farms_better": len(better), "farms_equal": sum(abs(r["exact_search"]["objective"] - r[b]["objective"]) <= 1e-9 for r in rows),
                   "farms_worse": sum(r["exact_search"]["objective"] < r[b]["objective"] - 1e-9 for r in rows),
                   "better_with_more_crops": sum(r["exact_search"]["n_crops"] > r[b]["n_crops"] for r in better),
                   "better_with_more_crops_and_lower_per_crop": sum(
                       r["exact_search"]["n_crops"] > r[b]["n_crops"] and r["exact_search"]["per_crop"] < r[b]["per_crop"] for r in better),
                   "better_with_same_or_fewer_crops": sum(r["exact_search"]["n_crops"] <= r[b]["n_crops"] for r in better)}
    groups = defaultdict(list)
    for m, r in zip(metas, rows):
        groups[f"{m['land']} / {'irrigated' if m['irrigation'] else 'rainfed'}"].append(r)
    ms = [m["solve_ms"] for m in metas]
    return {
        "version": "rotation_search_v1", "seeds": f"{seeds[0]}..{seeds[-1]} ({len(seeds)})", "simulated": True,
        "scenarios": {"new_chirps_2003_2025": dict(sorted(Counter(search.SCENARIOS).items())),
                      "old_power_1995_2024": dict(sorted(Counter(data.rain_drops_from_record()).items()))},
        "best_fixed_rotation": best_fixed, "overall": overall, "exact_vs_baselines": wins,
        "by_land_and_irrigation": {g: {"farms": len(v)} | summarise(v) for g, v in sorted(groups.items())},
        "solve_ms": {"mean": round(statistics.mean(ms), 2), "max": round(max(ms), 2), "p95": round(sorted(ms)[int(0.95 * len(ms))], 2)},
        "torch_loaded": "torch" in sys.modules,
    }


if __name__ == "__main__":
    res = main()
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("best_fixed_rotation", "overall", "exact_vs_baselines", "solve_ms", "torch_loaded")}, indent=1))
