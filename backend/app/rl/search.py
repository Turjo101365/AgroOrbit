"""Exact rotation search over the farm simulator. It replaces RL as the proposer; RL stays an offline experiment.

One full plan is chosen before rain is known. Objective, unchanged from the simulator: the total of season scores
(0-1) minus the repeat penalty, averaged over the rain scenarios. Each year's drop comes from the CHIRPS record as
FarmEnv draws it, so averaging over all ordered year pairs equals the per-crop average used below. Placement does not
depend on rain, so the plan's value is a sum over its crops and a DP over (free slot, last crop) is exact.
With a fixed drop the plan is optimised for that drop only. Ties go to the lexicographically smallest action list
(crops in CROP_IDS order, fallow last). max_crops_per_year caps the crops planted in each crop year (from 1 July;
a crop belongs to the year it is planted in). It is part of the DP state, the same rule as FarmEnv's mask.
Results are simulated, never field results.
"""
from collections import Counter
from functools import cache

from app import data
from app.rl.env import CROP_IDS, FALLOW, FALLOW_SLOTS, N_ACTIONS, RECORD_DROPS, REPEAT_PENALTY, FarmEnv, crop_year
from app.rules import engine

SCENARIOS = RECORD_DROPS
UNIT = 1_000_000  # step values are summed as integers so equal plans tie exactly
BASELINE_ROTATIONS = data.ROTATIONS + [{"id": "aman_boro", "crops": ["aman", "boro"]}]
WORST_LABEL = "Worst of the 23 past years: each plan year may get any past year's rain (CHIRPS 2003-2025)."


def _dist(drop: int | None, scenarios: list[int] | None = None) -> list[tuple[int, int]]:
    return sorted(Counter([drop] if drop is not None else scenarios or SCENARIOS).items())


def rain_info(drop: int | None) -> dict:
    if drop is None:
        n = Counter(SCENARIOS)
        return {"mode": "scenarios", "drop": None, "source": data.SCENARIO_RAIN["source"],
                "label": "Averaged over rain scenarios from " + ", ".join(f"{k} % drop in {v} of {len(SCENARIOS)} years"
                                                                         for k, v in sorted(n.items()))
                         + " (CHIRPS 2003-2025). Chosen before rain is known."}
    return {"mode": "fixed_drop", "drop": drop, "source": None,
            "label": f"Optimised for a fixed {drop} % rain drop only, as you selected."}


def solve(land_type: str, irrigation: bool, soil: engine.Soil | None, history: list[str] | tuple = (), free: int = 0,
          drop: int | None = None, weights: list[float] | None = None, max_crops_per_year: int | None = None,
          used: int = 0, allowed: set[str] | None = None, scenarios: list[int] | None = None) -> dict:
    """used: crops already planted in the crop year the plan starts in (they count toward the limit).
    allowed: only these crops may be planted. scenarios: rain drops to average over instead of the full record
    (the backtest passes only years before the plan starts)."""
    L = max_crops_per_year
    w = list(weights or data.DEFAULT_WEIGHTS)
    dist = _dist(drop, scenarios)
    n = sum(k for _, k in dist)

    @cache
    def place(a: int, f: int):
        """Same placement and rule check as FarmEnv._try; None when the crop cannot start or is refused."""
        start = engine.next_start(CROP_IDS[a], f, horizon=data.SLOTS)
        if allowed is not None and CROP_IDS[a] not in allowed:
            return None
        r = None if start is None else engine.crop_result(CROP_IDS[a], start, land_type, irrigation, soil)
        return r if r is not None and r.allowed else None

    @cache
    def score(a: int, f: int) -> float:  # season score 0-100, averaged over the drops
        return sum(k * engine.season_score(place(a, f), w, d) for d, k in dist) / n

    def gain(a: int, f: int, last: int | None) -> int:
        return round((score(a, f) / 100 - (REPEAT_PENALTY if last == a else 0)) * UNIT)

    def count(a: int, f: int, y: int, c: int) -> int:  # crops already in the year this crop would be planted in
        return c if crop_year(place(a, f).start) == y else 0

    def fits(a: int, f: int, y: int, c: int) -> bool:
        return place(a, f) is not None and (L is None or count(a, f, y, c) < L)

    def done(f: int, y: int, c: int) -> bool:  # FarmEnv.step's end rule, with the limit in the mask
        return f >= data.SLOTS or (f + FALLOW_SLOTS >= data.SLOTS and not any(fits(a, f, y, c) for a in range(FALLOW)))

    def moves(f: int, last: int | None, y: int, c: int):
        """(action, gain, next state). y, c: the latest crop year with crops and how many it has."""
        for a in range(N_ACTIONS):  # ascending: on ties the smaller action wins
            if a == FALLOW:
                if f < data.SLOTS:
                    yield a, 0, (f + FALLOW_SLOTS, a, y, c)
            elif fits(a, f, y, c):
                r = place(a, f)
                yield a, gain(a, f, last), (r.end, a, crop_year(r.start), count(a, f, y, c) + 1)

    @cache
    def best(f: int, last: int | None, y: int, c: int) -> tuple[int, tuple]:
        out = None
        for a, g, nxt in moves(f, last, y, c):
            v, tail = (g, ()) if done(nxt[0], nxt[2], nxt[3]) else (g + best(*nxt)[0], best(*nxt)[1])
            if out is None or v > out[0]:
                out = (v, (a,) + tail)
        return out or (0, ())

    last = CROP_IDS.index(history[-1]) if history else None
    start = (free, last, crop_year(free), used)
    first = {}
    for a, g, nxt in moves(*start):
        first[a] = (g + (0 if done(nxt[0], nxt[2], nxt[3]) else best(*nxt)[0])) / UNIT
    value, actions = best(*start)
    plan, f, prev = [], free, last
    for a in actions:
        if a == FALLOW:
            plan.append({"crop": "fallow", "start_slot": f, "end_slot": f + FALLOW_SLOTS})
            f += FALLOW_SLOTS
        else:
            r = place(a, f)
            plan.append({"crop": CROP_IDS[a], "start_slot": r.start, "end_slot": r.end,
                         "expected_score": round(score(a, f), 2), "repeat_penalty": prev == a})
            f = r.end
        prev = a
    farm = (land_type, irrigation, soil)
    n_crops = sum(a != FALLOW for a in actions)
    return {"actions": actions, "plan": plan, "value": value / UNIT, "first": first, "n_crops": n_crops,
            "per_crop": value / UNIT / n_crops if n_crops else None,
            "worst_case": worst(actions, farm, free, history, drop, w, L, used), "worst_case_label": WORST_LABEL,
            "max_crops_per_year": L, "gaps": plan_gaps(plan), "rain": rain_info(drop)}


def used_this_year(history: list[str]) -> tuple[int, int]:
    """Where a plan after these crops starts (as propose places it) and how many of them are in that crop year."""
    placed = engine.place(list(history)) if history else None
    if not placed:
        return 0, 0
    k = crop_year(placed[-1].end)
    return placed[-1].end % 24, sum(crop_year(p.start) == k for p in placed)


def plan_gaps(plan: list[dict]) -> list[int]:
    """Half-months between each harvest and the next planting. Fallow counts as gap time."""
    crops = [p for p in plan if p["crop"] != "fallow"]
    return [b["start_slot"] - a["end_slot"] for a, b in zip(crops, crops[1:])]


# --- replaying plans through the simulator ------------------------------------------------------------

def _env(farm, drops, free=0, history=(), weights=None, limit=None, used=0) -> FarmEnv:
    e = FarmEnv(land_type=farm[0], irrigation=farm[1], soil=farm[2], weights=weights, drops=list(drops),
                max_crops_per_year=limit)
    e.reset(seed=0, options={"history": list(history), "soil": farm[2], "free": free,
                             "year_counts": {crop_year(free): used}})
    return e


def play(actions, farm, drops, free=0, history=(), weights=None, limit=None, used=0) -> float:
    e, total = _env(farm, drops, free, history, weights, limit, used), 0.0
    for a in actions:
        total += e.step(a)[1]
    return total


def _pairs(drop):
    d = _dist(drop)
    return [((a, b), m * k) for a, m in d for b, k in d]


def expected(actions, farm, free=0, history=(), drop=None, weights=None, limit=None, used=0) -> float:
    """A rain-blind plan's objective, measured in the simulator over every scenario pair."""
    ps = _pairs(drop)
    return sum(k * play(actions, farm, p, free, history, weights, limit, used) for p, k in ps) / sum(k for _, k in ps)


def worst(actions, farm, free=0, history=(), drop=None, weights=None, limit=None, used=0) -> float:
    """Worst of the 23 past years (see WORST_LABEL)."""
    return min(play(actions, farm, p, free, history, weights, limit, used) for p, _ in _pairs(drop))


def fixed_actions(farm, crops: list[str], skip: bool = False, limit: int | None = None) -> tuple:
    """A repeating rotation, rain-blind.

    skip False: env.run_fixed's rule; it waits (fallow) until the wanted crop is allowed, so one refused crop blocks
    the plan. skip True: a refused crop is skipped and the next allowed crop in the order is planted.
    """
    e, acts, i, done = _env(farm, (0, 0), limit=limit), [], 0, False
    while not done:
        mask = e.action_masks()
        order = [(i + k) % len(crops) for k in range(len(crops) if skip else 1)]
        pick = next((j for j in order if mask[CROP_IDS.index(crops[j])]), None)
        a = FALLOW if pick is None else CROP_IDS.index(crops[pick])
        if not mask[a]:
            break
        if pick is not None:
            i = pick + 1
        acts.append(a)
        done = e.step(a)[2]
    return tuple(acts)


def greedy_actions(farm, free=0, history=(), limit=None, allowed=None, scenarios=None) -> tuple:
    """Fair rules-greedy: like env.greedy_action, but it knows only the scenario average, not this season's rain."""
    e, acts, done = _env(farm, (0, 0), free, history, limit=limit), [], False
    dist = _dist(None, scenarios)
    n = sum(k for _, k in dist)
    while not done:
        mask = e.action_masks()
        best, best_v = FALLOW, 0.0
        for a in range(FALLOW):
            if mask[a] and (allowed is None or CROP_IDS[a] in allowed):
                r = e._try(a)
                v = sum(k * engine.season_score(r, e.weights, d) for d, k in dist) / n / 100
                v -= REPEAT_PENALTY if e.history and e.history[-1] == a else 0
                if v > best_v:
                    best, best_v = a, v
        if not mask[best]:
            break
        acts.append(best)
        done = e.step(best)[2]
    return tuple(acts)
