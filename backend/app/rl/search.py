"""Exact rotation search over the farm simulator. It replaces RL as the proposer; RL stays an offline experiment.

One full plan is chosen before rain is known. Objective, unchanged from the simulator: the total of season scores
(0-1) minus the repeat penalty, averaged over the rain scenarios. Each year's drop comes from the CHIRPS record as
FarmEnv draws it, so averaging over all ordered year pairs equals the per-crop average used below. Placement does not
depend on rain, so the plan's value is a sum over its crops and a DP over (free slot, last crop) is exact.
With a fixed drop the plan is optimised for that drop only. Ties go to the lexicographically smallest action list
(crops in CROP_IDS order, fallow last). Results are simulated, never field results.
"""
from collections import Counter
from functools import cache

from app import data
from app.rl.env import CROP_IDS, FALLOW, FALLOW_SLOTS, N_ACTIONS, RECORD_DROPS, REPEAT_PENALTY, FarmEnv
from app.rules import engine

SCENARIOS = RECORD_DROPS
UNIT = 1_000_000  # step values are summed as integers so equal plans tie exactly


def _dist(drop: int | None) -> list[tuple[int, int]]:
    return sorted(Counter([drop] if drop is not None else SCENARIOS).items())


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
          drop: int | None = None, weights: list[float] | None = None) -> dict:
    w = list(weights or data.DEFAULT_WEIGHTS)
    dist = _dist(drop)
    n = sum(k for _, k in dist)

    @cache
    def place(a: int, f: int):
        """Same placement and rule check as FarmEnv._try; None when the crop cannot start or is refused."""
        start = engine.next_start(CROP_IDS[a], f, horizon=data.SLOTS)
        r = None if start is None else engine.crop_result(CROP_IDS[a], start, land_type, irrigation, soil)
        return r if r is not None and r.allowed else None

    @cache
    def score(a: int, f: int) -> float:  # season score 0-100, averaged over the drops
        return sum(k * engine.season_score(place(a, f), w, d) for d, k in dist) / n

    def gain(a: int, f: int, last: int | None) -> int:
        return round((score(a, f) / 100 - (REPEAT_PENALTY if last == a else 0)) * UNIT)

    def done(f: int) -> bool:  # FarmEnv.step's end rule
        return f >= data.SLOTS or (f + FALLOW_SLOTS >= data.SLOTS and not any(place(a, f) for a in range(FALLOW)))

    def moves(f: int, last: int | None):
        for a in range(N_ACTIONS):  # ascending: on ties the smaller action wins
            if a == FALLOW:
                if f < data.SLOTS:
                    yield a, 0, f + FALLOW_SLOTS
            elif place(a, f):
                yield a, gain(a, f, last), place(a, f).end

    @cache
    def best(f: int, last: int | None) -> tuple[int, tuple]:
        out = None
        for a, g, nf in moves(f, last):
            v, tail = (g, ()) if done(nf) else (g + best(nf, a)[0], best(nf, a)[1])
            if out is None or v > out[0]:
                out = (v, (a,) + tail)
        return out or (0, ())

    last = CROP_IDS.index(history[-1]) if history else None
    first = {}
    for a, g, nf in moves(free, last):
        first[a] = (g + (0 if done(nf) else best(nf, a)[0])) / UNIT
    value, actions = best(free, last)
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
            "worst_case": worst(actions, farm, free, history, drop, w), "rain": rain_info(drop)}


# --- replaying plans through the simulator ------------------------------------------------------------

def _env(farm, drops, free=0, history=(), weights=None) -> FarmEnv:
    e = FarmEnv(land_type=farm[0], irrigation=farm[1], soil=farm[2], weights=weights, drops=list(drops))
    e.reset(seed=0, options={"history": list(history), "soil": farm[2], "free": free})
    return e


def play(actions, farm, drops, free=0, history=(), weights=None) -> float:
    e, total = _env(farm, drops, free, history, weights), 0.0
    for a in actions:
        total += e.step(a)[1]
    return total


def _pairs(drop):
    d = _dist(drop)
    return [((a, b), m * k) for a, m in d for b, k in d]


def expected(actions, farm, free=0, history=(), drop=None, weights=None) -> float:
    """A rain-blind plan's objective, measured in the simulator over every scenario pair."""
    ps = _pairs(drop)
    return sum(k * play(actions, farm, p, free, history, weights) for p, k in ps) / sum(k for _, k in ps)


def worst(actions, farm, free=0, history=(), drop=None, weights=None) -> float:
    return min(play(actions, farm, p, free, history, weights) for p, _ in _pairs(drop))


def fixed_actions(farm, crops: list[str]) -> tuple:
    """The actions env.run_fixed takes: repeat the rotation, fallow when the next crop is refused. Rain-blind."""
    e, acts, i, done = _env(farm, (0, 0)), [], 0, False
    while not done:
        mask = e.action_masks()
        want = CROP_IDS.index(crops[i % len(crops)])
        a = want if mask[want] else FALLOW
        if not mask[a]:
            break
        i += a == want
        acts.append(a)
        done = e.step(a)[2]
    return tuple(acts)


def greedy_actions(farm, free=0, history=()) -> tuple:
    """Fair rules-greedy: like env.greedy_action, but it knows only the scenario average, not this season's rain."""
    e, acts, done = _env(farm, (0, 0), free, history), [], False
    dist = _dist(None)
    n = sum(k for _, k in dist)
    while not done:
        mask = e.action_masks()
        best, best_v = FALLOW, 0.0
        for a in range(FALLOW):
            if mask[a]:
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
