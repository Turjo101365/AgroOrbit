"""Proposes next crops with the exact rotation search. Each proposal carries the rule engine's checks.

The trained RL policies (app.rl.agents, app.rl.train) are an offline experiment; this API does not use them.
"""
from app import data
from app.rl import search
from app.rl.env import CROP_IDS, FALLOW, FarmEnv
from app.rules import engine


def propose(land_type: str, irrigation: bool, soil: engine.Soil | None, history: list[str], drop: int | None,
            max_crops_per_year: int = 2, top: int = 3) -> dict:
    """drop None: one plan for all rain scenarios, chosen before rain is known. A drop: optimised for that drop.

    max_crops_per_year: crops planted per crop year (from 1 July), counting the history crops in the first year.
    """
    shown = 0 if drop is None else drop  # rule_score keeps its meaning: the season score at this drop
    free, used = search.used_this_year(history)  # start after the last crop the farmer grew, as before
    env = FarmEnv(land_type=land_type, irrigation=irrigation, soil=soil, drops=[shown, shown],
                  max_crops_per_year=max_crops_per_year)
    env.reset(seed=0, options={"history": history, "soil": soil, "free": free, "year_counts": {0: used}})
    mask = env.action_masks()
    s = search.solve(land_type, irrigation, soil, history, free, drop, env.weights, max_crops_per_year, used)
    order = sorted(s["first"], key=lambda a: (-s["first"][a], a))[:top]
    proposals = []
    for a in order:
        if a == FALLOW:
            proposals.append({"crop": "fallow", "allowed": True, "checks": [], "plan_value": round(s["first"][a], 4)})
            continue
        r = env._try(a)
        proposals.append({"crop": CROP_IDS[a], "name_en": data.CROPS[CROP_IDS[a]]["name_en"], "name_bn": data.CROPS[CROP_IDS[a]]["name_bn"],
                          "start_slot": r.start, "end_slot": r.end, "rule_score": round(engine.season_score(r, env.weights, shown), 1),
                          "allowed": r.allowed, "checks": [c.__dict__ for c in r.checks], "plan_value": round(s["first"][a], 4)})
    refused = [{"crop": CROP_IDS[a], "checks": [c.__dict__ for c in env._try(a).checks if c.passed is False]}
               for a in range(FALLOW) if env._try(a) is not None and not env._try(a).allowed]
    return {"policy": "exact_search", "method": "exact_search", "simulated": True,
            "note": "The search proposes, rules decide. Results are from a simulator, not from fields.",
            "rain": s["rain"], "plan": s["plan"], "plan_value": round(s["value"], 4),
            "worst_case": round(s["worst_case"], 4), "worst_case_label": s["worst_case_label"],
            "max_crops_per_year": max_crops_per_year, "n_crops": s["n_crops"], "gaps": s["gaps"],
            "per_crop": None if s["per_crop"] is None else round(s["per_crop"], 4),
            "policy_mean_reward": None, "baseline_reward": None,
            "proposals": proposals, "refused_by_rules": refused}
