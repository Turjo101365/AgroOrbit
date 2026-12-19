"""Two-year farm simulator. RL proposes the next crop; the rule engine masks any crop it refuses.

Episode : one plot, two crop years (48 half-month slots from 1 July).
State   : time in the plan, land type, last two crops, this year's rain drop, irrigation, soil pH group.
Action  : one of six crops, or leave the land fallow for three months.
Reward  : the rule engine's season score after the rain drop (0-1), minus a penalty for repeating a crop.
Weather : each year's rain drop is drawn from the 2003-2025 CHIRPS v3 record for Sunamganj.
All results are simulated, never field results.
"""
import gymnasium as gym
import numpy as np

from app import data
from app.rules import engine

CROP_IDS = list(data.CROPS)
FALLOW = len(CROP_IDS)
N_ACTIONS = FALLOW + 1
FALLOW_SLOTS = 6
REPEAT_PENALTY = 0.15
RECORD_DROPS = data.rain_drops(data.SCENARIO_RAIN["rain"])  # CHIRPS v3 Sunamganj 2003-2025 (Phase 3)
OBS_SIZE = 1 + 4 + 7 + 7 + 5 + 1 + 3


def crop_year(slot: int) -> int:
    """A crop belongs to the crop year (from 1 July) in which it is planted, as its rain drop does."""
    return slot // 24


def ph_group(soil: engine.Soil | None) -> int:
    if soil is None or soil.ph is None or not soil.confirmed:
        return 0
    return 1 if soil.ph < 6.0 else 2


class FarmEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, land_type: str | None = None, irrigation: bool | None = None, soil: engine.Soil | None = None,
                 weights: list[float] | None = None, drops: list[int] | None = None, max_crops_per_year: int | None = None):
        super().__init__()
        self.fixed = dict(land_type=land_type, irrigation=irrigation, soil=soil, drops=drops, limit=max_crops_per_year)
        self.weights = list(weights or data.DEFAULT_WEIGHTS)
        self.observation_space = gym.spaces.Box(0.0, 1.0, (OBS_SIZE,), np.float32)
        self.action_space = gym.spaces.Discrete(N_ACTIONS)
        self._cache: dict = {}

    # --- setup ---
    def reset(self, *, seed: int | None = None, options: dict | None = None):
        super().reset(seed=seed)
        rng = self.np_random
        f = self.fixed
        o = options or {}
        self.land = o.get("land_type") or f["land_type"] or data.LAND_TYPES[rng.integers(4)]
        self.irrigation = o.get("irrigation", f["irrigation"])
        if self.irrigation is None:
            self.irrigation = bool(rng.random() < 0.6)
        self.soil = o["soil"] if "soil" in o else f["soil"]
        if "soil" not in o and f["soil"] is None and rng.random() < 0.7:  # random farm: 70 % have a confirmed report
            self.soil = engine.Soil(ph=round(float(rng.uniform(4.8, 7.6)), 1), texture=str(rng.choice(["loam", "clay loam", "clay", "sandy loam"])), confirmed=True)
        self.drops = o.get("drops") or f["drops"] or [int(rng.choice(RECORD_DROPS)) for _ in range(2)]
        self.free = int(o.get("free", 0))
        self.limit = o.get("max_crops_per_year", f["limit"])  # None: no limit (the RL experiments)
        self.year_counts = {y: n for y, n in o.get("year_counts", {}).items() if n}
        self.history = [CROP_IDS.index(c) if c in CROP_IDS else FALLOW for c in o.get("history", [])][-2:]
        self.plan: list[dict] = []
        self._cache = {}
        return self._obs(), {"action_mask": self.action_masks()}

    # --- rules ---
    def _try(self, a: int):
        """The crop's placement and rule result, or None if it cannot start before the plan ends."""
        key = (a, self.free)
        if key not in self._cache:
            crop = CROP_IDS[a]
            start = engine.next_start(crop, self.free, horizon=data.SLOTS)
            self._cache[key] = None if start is None else engine.crop_result(crop, start, self.land, self.irrigation, self.soil)
        return self._cache[key]

    def action_masks(self) -> np.ndarray:
        mask = np.zeros(N_ACTIONS, dtype=bool)
        for a in range(FALLOW):
            r = self._try(a)
            mask[a] = r is not None and r.allowed and self._room(r.start)
        mask[FALLOW] = self.free < data.SLOTS
        return mask

    def _room(self, start: int) -> bool:
        return self.limit is None or self.year_counts.get(crop_year(start), 0) < self.limit

    def drop_at(self, slot: int) -> int:
        return self.drops[min(1, slot // 24)]

    def _obs(self) -> np.ndarray:
        v = np.zeros(OBS_SIZE, np.float32)
        v[0] = min(1.0, self.free / data.SLOTS)
        v[1 + data.LAND_TYPES.index(self.land)] = 1
        h = ([FALLOW] * 2 + self.history)[-2:]  # fallow stands for "nothing yet"
        v[5 + h[1]] = 1
        v[12 + h[0]] = 1
        v[19 + data.DROPS.index(self.drop_at(min(self.free, data.SLOTS - 1)))] = 1
        v[24] = float(self.irrigation)
        v[25 + ph_group(self.soil)] = 1
        return v

    # --- step ---
    def step(self, action: int):
        a = int(action)
        mask = self.action_masks()
        if not mask[a]:
            raise ValueError(f"action {a} is refused by the rule engine")
        if a == FALLOW:
            reward = 0.0
            self.free += FALLOW_SLOTS
            self.plan.append({"crop": "fallow", "start": self.free - FALLOW_SLOTS, "end": self.free})
        else:
            r = self._try(a)
            drop = self.drop_at(r.start)
            reward = engine.season_score(r, self.weights, drop) / 100
            if self.history and self.history[-1] == a:
                reward -= REPEAT_PENALTY
            self.free = r.end
            self.year_counts[crop_year(r.start)] = self.year_counts.get(crop_year(r.start), 0) + 1
            self.plan.append({"crop": r.crop, "start": r.start, "end": r.end, "drop": drop, "score": round(reward * 100, 1)})
        self.history = (self.history + [a])[-2:]
        self._cache = {}
        done = self.free >= data.SLOTS or not self.action_masks()[:FALLOW].any() and self.free + FALLOW_SLOTS >= data.SLOTS
        return self._obs(), float(reward), bool(done), False, {"action_mask": self.action_masks()}


def run_fixed(env: FarmEnv, crops: list[str], seed: int) -> float:
    """Plays a fixed rotation, repeating it; fallow when the next crop is refused. The rule baseline."""
    env.reset(seed=seed)
    total, i, done = 0.0, 0, False
    while not done:
        mask = env.action_masks()
        want = CROP_IDS.index(crops[i % len(crops)])
        a = want if mask[want] else FALLOW
        if not mask[a]:
            break
        if a == want:
            i += 1
        _, r, done, _, _ = env.step(a)
        total += r
    return total


def best_fixed(seeds: list[int], **env_kw) -> tuple[str, float]:
    best = ("", -1e9)
    for r in data.ROTATIONS:
        env = FarmEnv(**env_kw)
        mean = float(np.mean([run_fixed(env, r["crops"], s) for s in seeds]))
        if mean > best[1]:
            best = (r["id"], mean)
    return best


def greedy_action(env: FarmEnv) -> int:
    """Rules-only policy: the allowed crop with the best season score now, no repeats if avoidable."""
    mask = env.action_masks()
    best, best_v = FALLOW, 0.0
    for a in np.flatnonzero(mask[:FALLOW]):
        r = env._try(int(a))
        v = engine.season_score(r, env.weights, env.drop_at(r.start)) / 100
        if env.history and env.history[-1] == a:
            v -= REPEAT_PENALTY
        if v > best_v:
            best, best_v = int(a), v
    return best if mask[best] else int(np.flatnonzero(mask)[0])


def run_policy(env: FarmEnv, choose, seed: int, **reset_kw) -> tuple[float, list[dict]]:
    obs, _ = env.reset(seed=seed, **reset_kw)
    total, done = 0.0, False
    while not done:
        a = choose(env, obs)
        obs, r, done, _, _ = env.step(a)
        total += r
    return total, env.plan
