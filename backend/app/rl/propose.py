"""Loads trained policies and proposes next crops. Each proposal carries the rule engine's checks."""
from functools import lru_cache

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import data
from app.config import get_settings
from app.db import models as m
from app.rl.env import CROP_IDS, FALLOW, FarmEnv
from app.rules import engine


@lru_cache(maxsize=8)
def _load(name: str, file: str, mtime: float):
    from app.rl.agents import PPOPolicy, QPolicy  # needs torch; the deployed API may run without it
    path = get_settings().policy_dir / file
    return PPOPolicy.load(path) if file.endswith(".zip") else QPolicy.load(path)


def latest_policies(db: Session) -> dict[str, m.RLPolicy]:
    rows = db.scalars(select(m.RLPolicy).order_by(m.RLPolicy.trained_at)).all()
    out = {}
    for r in rows:
        if (get_settings().policy_dir / r.file_path).exists():
            out[r.name] = r
    return out


def propose(db: Session, land_type: str, irrigation: bool, soil: engine.Soil | None, history: list[str], drop: int,
            policy: str = "best", top: int = 3) -> dict:
    env = FarmEnv(land_type=land_type, irrigation=irrigation, soil=soil, drops=[drop, drop])
    obs, info = env.reset(seed=0, options={"history": history, "soil": soil})
    if history:  # start after the last crop the farmer grew
        placed = engine.place(history)
        env.free = placed[-1].end % 24 if placed else 0  # the next season after the last harvest
        obs = env._obs()
    mask = env.action_masks()
    pols = latest_policies(db)
    used = None
    if pols:
        row = max(pols.values(), key=lambda r: r.mean_reward) if policy == "best" else pols.get(policy)
        if row is not None:
            path = get_settings().policy_dir / row.file_path
            try:
                pol = _load(row.name, row.file_path, path.stat().st_mtime)
                vals = pol.values(obs, mask)
                used = row
            except ImportError:
                used = None
    if used is None:  # no trained policy: rank by the rule engine alone
        vals = np.full(len(mask), -np.inf)
        for a in np.flatnonzero(mask[:FALLOW]):
            r = env._try(int(a))
            vals[a] = engine.season_score(r, env.weights, drop)
        vals[FALLOW] = 0 if mask[FALLOW] else -np.inf
    order = [int(a) for a in np.argsort(-vals) if np.isfinite(vals[a])][:top]
    proposals = []
    for a in order:
        if a == FALLOW:
            proposals.append({"crop": "fallow", "allowed": True, "checks": []})
            continue
        r = env._try(a)
        proposals.append({"crop": CROP_IDS[a], "name_en": data.CROPS[CROP_IDS[a]]["name_en"], "name_bn": data.CROPS[CROP_IDS[a]]["name_bn"],
                          "start_slot": r.start, "end_slot": r.end, "rule_score": round(engine.season_score(r, env.weights, drop), 1),
                          "allowed": r.allowed, "checks": [c.__dict__ for c in r.checks]})
    refused = [{"crop": CROP_IDS[a], "checks": [c.__dict__ for c in env._try(a).checks if c.passed is False]}
               for a in range(FALLOW) if not mask[a] and env._try(a) is not None]
    return {"policy": used.name if used else "rules_only", "simulated": True,
            "note": "RL proposes, rules decide. Results are from a simulator, not from fields.",
            "policy_mean_reward": used.mean_reward if used else None, "baseline_reward": used.baseline_reward if used else None,
            "proposals": proposals, "refused_by_rules": refused}
