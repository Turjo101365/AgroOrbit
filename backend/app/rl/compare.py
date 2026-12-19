"""Phase 3b evaluation: every method under the same crops-per-year limit, on the same 300 seeds as the RL runs.

python -m app.rl.compare  ->  models/rotation_search_v1.json

Each seed is a random farm (land, irrigation, soil) and a drawn pair of yearly rain drops.
- objective: the plan's score averaged over all CHIRPS year pairs (what the search maximises)
- drawn:     the score under this seed's own drops
- worst:     worst of the 23 past years (search.WORST_LABEL)
Rain-blind methods: exact_search, greedy_fair (knows only the scenario average), fixed rotations.
rotation_<id> is env.run_fixed's original rule (waits for the wanted crop); rotation_<id>_skip skips a refused crop.
Claims use the _skip versions. The best fixed rotation is chosen on SELECT_SEEDS, never on the scoring seeds.
greedy_rain_seeing is env.greedy_action: it sees each season's drop, so it is an unfair reference.
"""
import json
import statistics
import sys
import time
from collections import Counter, defaultdict

from app.config import ROOT
from app.rl import search
from app.rl.env import FALLOW, FarmEnv, greedy_action, run_policy

OUT = ROOT / "models" / "rotation_search_v1.json"
EVAL_SEEDS = list(range(900_000, 900_300))  # the same 300 seeds as app.rl.train (not imported: it loads torch)
SELECT_SEEDS = list(range(800_000, 800_300))  # only for choosing the best fixed rotation
LIMITS = (2, 3)
KEYS = ("objective", "drawn", "worst", "n_crops")


def _farm(seed: int):
    e = FarmEnv()
    e.reset(seed=seed)
    return (e.land, e.irrigation, e.soil), tuple(e.drops)


def _rain_seeing(farm, drops, limit) -> tuple[float, int]:
    e = FarmEnv(land_type=farm[0], irrigation=farm[1], soil=farm[2], drops=list(drops), max_crops_per_year=limit)
    total, plan = run_policy(e, lambda env, obs: greedy_action(env), 0, options={"soil": farm[2]})
    return total, sum(p["crop"] != "fallow" for p in plan)


def _row(acts, farm, drops, limit) -> dict:
    return {"objective": search.expected(acts, farm, limit=limit), "drawn": search.play(acts, farm, drops, limit=limit),
            "worst": search.worst(acts, farm, limit=limit), "n_crops": sum(a != FALLOW for a in acts)}


def rotation_plans(farm, limit) -> dict:
    out = {}
    for r in search.BASELINE_ROTATIONS:
        out["rotation_" + r["id"]] = search.fixed_actions(farm, r["crops"], limit=limit)
        out["rotation_" + r["id"] + "_skip"] = search.fixed_actions(farm, r["crops"], skip=True, limit=limit)
    return out


def farm_rows(seed: int, limit: int) -> tuple[dict, dict]:
    farm, drops = _farm(seed)
    t = time.perf_counter()
    s = search.solve(*farm, max_crops_per_year=limit)
    ms = (time.perf_counter() - t) * 1000
    plans = {"exact_search": s["actions"], "greedy_fair": search.greedy_actions(farm, limit=limit)} | rotation_plans(farm, limit)
    rows = {name: _row(acts, farm, drops, limit) for name, acts in plans.items()}
    pairs = search._pairs(None)
    runs = [(_rain_seeing(farm, p, limit), k) for p, k in pairs]
    w = sum(k for _, k in pairs)
    rows["greedy_rain_seeing"] = {"objective": sum(k * v for (v, _), k in runs) / w,
                                  "drawn": _rain_seeing(farm, drops, limit)[0], "worst": min(v for (v, _), _ in runs),
                                  "n_crops": sum(k * c for (_, c), k in runs) / w}
    meta = {"land": farm[0], "irrigation": farm[1], "solve_ms": ms, "gaps": s["gaps"]}
    return meta, rows


def summarise(rows: list[dict]) -> dict:
    """Means per method; per_crop is mean objective / mean crops, the same way for every method."""
    out = {}
    for m in rows[0]:
        o = {k: statistics.mean(r[m][k] for r in rows) for k in KEYS}
        o["per_crop"] = o["objective"] / o["n_crops"] if o["n_crops"] else 0.0
        out[m] = {k: round(v, 4) for k, v in o.items()}
    return out


def versus(rows: list[dict], b: str) -> dict:
    e = lambda r: r["exact_search"]["objective"]
    better = [r for r in rows if e(r) > r[b]["objective"] + 1e-9]
    pc = lambda r, m: r[m]["objective"] / r[m]["n_crops"] if r[m]["n_crops"] else 0.0
    return {"farms_better": len(better), "farms_equal": sum(abs(e(r) - r[b]["objective"]) <= 1e-9 for r in rows),
            "farms_worse": sum(e(r) < r[b]["objective"] - 1e-9 for r in rows),
            "mean_gain": round(statistics.mean(e(r) - r[b]["objective"] for r in rows), 4),
            "better_with_more_crops": sum(r["exact_search"]["n_crops"] > r[b]["n_crops"] for r in better),
            "better_with_more_crops_and_lower_per_crop": sum(
                r["exact_search"]["n_crops"] > r[b]["n_crops"] and pc(r, "exact_search") < pc(r, b) for r in better),
            "better_with_same_or_fewer_crops": sum(r["exact_search"]["n_crops"] <= r[b]["n_crops"] for r in better)}


def gap_report(metas) -> dict:
    gaps = [g for m in metas for g in m["gaps"]]
    plans = [m["gaps"] for m in metas if m["gaps"]]
    return {"unit": "half-months between a harvest and the next planting (fallow counts as gap)",
            "transitions": len(gaps), "zero_gap_transitions": sum(g == 0 for g in gaps),
            "mean_gap": round(statistics.mean(gaps), 2) if gaps else None,
            "histogram": dict(sorted(Counter(gaps).items())),
            "plans_with_two_or_more_crops": len(plans),
            "plans_with_a_zero_gap": sum(any(g == 0 for g in p) for p in plans),
            "plans_with_no_zero_gap": sum(all(g > 0 for g in p) for p in plans)}


def pick_best_fixed(select, limit) -> tuple[str, dict]:
    means = defaultdict(list)
    for seed in select:
        farm, _ = _farm(seed)
        for name, acts in rotation_plans(farm, limit).items():
            if name.endswith("_skip"):
                means[name].append(search.expected(acts, farm, limit=limit))
    scores = {n: round(statistics.mean(v), 4) for n, v in means.items()}
    return max(scores, key=scores.get), scores


def run_limit(seeds, select, limit) -> dict:
    metas, rows = zip(*(farm_rows(s, limit) for s in seeds))
    best, sel = pick_best_fixed(select, limit)
    groups = defaultdict(list)
    for m, r in zip(metas, rows):
        groups[f"{m['land']} / {'irrigated' if m['irrigation'] else 'rainfed'}"].append(r)
    ms = sorted(m["solve_ms"] for m in metas)
    claims = dict.fromkeys(["greedy_fair", best, "rotation_now_skip", "rotation_aman_boro_skip"])
    return {
        "best_fixed_rotation": best, "best_fixed_selection_objective": sel, "overall": summarise(rows),
        "exact_vs_baselines": {b: versus(rows, b) for b in claims},
        "vs_rain_seeing_reference": versus(rows, "greedy_rain_seeing"),
        "zero_crop_farms": {m: sum(r[m]["n_crops"] == 0 for r in rows) for m in rows[0]},
        "by_land_and_irrigation": {g: {"farms": len(v)} | summarise(v) | {"exact_vs_best_fixed": versus(v, best),
                                                                          "exact_vs_greedy_fair": versus(v, "greedy_fair")}
                                   for g, v in sorted(groups.items())},
        "gaps": gap_report(metas),
        "solve_ms": {"mean": round(statistics.mean(ms), 2), "p95": round(ms[int(0.95 * len(ms))], 2), "max": round(ms[-1], 2)},
    }


def main(seeds=EVAL_SEEDS, select=SELECT_SEEDS) -> dict:
    return {"version": "rotation_search_v1", "simulated": True, "seeds": f"{seeds[0]}..{seeds[-1]} ({len(seeds)})",
            "select_seeds": f"{select[0]}..{select[-1]} ({len(select)})", "worst_case_label": search.WORST_LABEL,
            "limits": {str(L): run_limit(seeds, select, L) for L in LIMITS}, "torch_loaded": "torch" in sys.modules}


if __name__ == "__main__":
    res = main()
    OUT.write_text(json.dumps(res, indent=1))
    for L, r in res["limits"].items():
        print(L, json.dumps({k: r[k] for k in ("best_fixed_rotation", "overall", "exact_vs_baselines", "zero_crop_farms", "gaps", "solve_ms")}))
