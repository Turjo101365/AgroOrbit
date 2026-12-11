"""Trains DQN, Double DQN, PPO and Offline RL, compares each with rules-only baselines on the same
simulated years, saves the policies and records them in rl_policies.

    python -m app.rl.train            # full run, a few minutes on a laptop CPU
    python -m app.rl.train --quick    # short run for tests
"""
import argparse
import time

import numpy as np

from app.config import get_settings
from app.db import models as m
from app.db.seed import init_db
from app.db.session import SessionLocal
from app.rl import agents
from app.rl.env import FarmEnv, best_fixed, greedy_action, run_policy

EVAL_SEEDS = list(range(900_000, 900_300))


def evaluate(choose) -> float:
    env = FarmEnv()
    return float(np.mean([run_policy(env, choose, s)[0] for s in EVAL_SEEDS]))


def main(quick: bool = False) -> list[dict]:
    init_db()
    folder = get_settings().policy_dir
    folder.mkdir(parents=True, exist_ok=True)
    greedy = evaluate(lambda e, o: greedy_action(e))
    fixed_id, fixed = best_fixed(EVAL_SEEDS)
    baseline = max(greedy, fixed)
    print(f"baselines: rules-greedy {greedy:.3f}, best fixed rotation '{fixed_id}' {fixed:.3f}")

    ep = 150 if quick else 3000
    jobs = [
        ("dqn", lambda: agents.train_dqn(ep, double=False), ".pt", ep),
        ("double_dqn", lambda: agents.train_dqn(ep, double=True), ".pt", ep),
        ("ppo", lambda: agents.train_ppo(2_048 if quick else 60_000), ".zip", None),
        ("offline", lambda: agents.train_offline(agents.collect_logged(150 if quick else 3000), epochs=3 if quick else 30), ".pt", 150 if quick else 3000),
    ]
    out = []
    with SessionLocal() as db:
        for name, fn, ext, episodes in jobs:
            t0 = time.time()
            pol = fn()
            path = folder / f"{name}{ext}"
            pol.save(path)
            score = evaluate(pol.act)
            n = episodes if episodes is not None else 0
            row = m.RLPolicy(name=name, episodes=n, mean_reward=round(score, 4), baseline_reward=round(baseline, 4),
                             file_path=path.name,
                             note=f"Simulated results, not field results. Baseline: best of rules-greedy and fixed rotation '{fixed_id}'.")
            db.add(row)
            db.commit()
            print(f"{name}: mean reward {score:.3f} vs baseline {baseline:.3f} ({time.time() - t0:.0f}s)")
            out.append({"name": name, "mean_reward": score, "baseline": baseline})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    main(ap.parse_args().quick)
