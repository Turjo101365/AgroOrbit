"""DQN, Double DQN and Offline RL (conservative Q-learning) with the rule mask. PPO uses sb3-contrib MaskablePPO.

Every agent only ever picks from actions the rule engine allows.
"""
import random
from collections import deque
from pathlib import Path

import numpy as np
import torch
from torch import nn

from app.rl.env import FALLOW, N_ACTIONS, OBS_SIZE, FarmEnv, greedy_action

NEG = -1e9


def qnet() -> nn.Module:
    return nn.Sequential(nn.Linear(OBS_SIZE, 128), nn.ReLU(), nn.Linear(128, 128), nn.ReLU(), nn.Linear(128, N_ACTIONS))


def masked_argmax(q: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    return torch.where(mask, q, torch.full_like(q, NEG)).argmax(-1)


class QPolicy:
    """Wraps a trained Q-network for acting and ranking."""

    def __init__(self, net: nn.Module):
        self.net = net.eval()

    def values(self, obs: np.ndarray, mask: np.ndarray) -> np.ndarray:
        with torch.no_grad():
            q = self.net(torch.as_tensor(obs, dtype=torch.float32)[None])[0].numpy()
        return np.where(mask, q, -np.inf)

    def act(self, env: FarmEnv, obs: np.ndarray) -> int:
        return int(np.argmax(self.values(obs, env.action_masks())))

    def save(self, path: Path):
        torch.save(self.net.state_dict(), path)

    @classmethod
    def load(cls, path: Path) -> "QPolicy":
        net = qnet()
        net.load_state_dict(torch.load(path, weights_only=True))
        return cls(net)


def _batch(buf, n):
    s, a, r, s2, d, m2 = zip(*random.sample(buf, n))
    t = lambda x, dt=torch.float32: torch.as_tensor(np.array(x), dtype=dt)
    return t(s), t(a, torch.int64), t(r), t(s2), t(d), t(m2, torch.bool)


def _td_target(net, target, r, s2, d, m2, gamma, double):
    with torch.no_grad():
        if double:  # online network picks the action, target network scores it
            a2 = masked_argmax(net(s2), m2)
            q2 = target(s2).gather(1, a2[:, None])[:, 0]
        else:
            tq = target(s2)
            q2 = torch.where(m2, tq, torch.full_like(tq, NEG)).max(1).values
        q2 = torch.where(m2.any(1), q2, torch.zeros_like(q2))
        return r + gamma * (1 - d) * q2


def train_dqn(episodes: int = 3000, double: bool = False, seed: int = 0, gamma: float = 0.97, lr: float = 1e-3,
              batch: int = 128, log=print) -> QPolicy:
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    env = FarmEnv()
    net, target = qnet(), qnet()
    target.load_state_dict(net.state_dict())
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    buf: deque = deque(maxlen=50_000)
    steps = 0
    for ep in range(episodes):
        obs, info = env.reset(seed=seed * 100_000 + ep)
        done = False
        eps = max(0.05, 1 - ep / (0.6 * episodes))
        while not done:
            mask = info["action_mask"]
            if random.random() < eps:
                a = int(np.random.choice(np.flatnonzero(mask)))
            else:
                with torch.no_grad():
                    a = int(masked_argmax(net(torch.as_tensor(obs)[None]), torch.as_tensor(mask)[None])[0])
            obs2, r, done, _, info = env.step(a)
            buf.append((obs, a, r, obs2, float(done), info["action_mask"]))
            obs = obs2
            steps += 1
            if len(buf) >= 1000:
                s, a_, r_, s2, d, m2 = _batch(buf, batch)
                y = _td_target(net, target, r_, s2, d, m2, gamma, double)
                q = net(s).gather(1, a_[:, None])[:, 0]
                loss = nn.functional.smooth_l1_loss(q, y)
                opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 10); opt.step()
            if steps % 500 == 0:
                target.load_state_dict(net.state_dict())
        if log and (ep + 1) % max(1, episodes // 5) == 0:
            log(f"{'double_dqn' if double else 'dqn'} episode {ep + 1}/{episodes}")
    return QPolicy(net)


def collect_logged(episodes: int = 3000, seed: int = 7) -> list:
    """Logged seasons for offline RL. Today these come from a simulated mix of greedy rules and random
    farmers; later they will be real seasons farmers record."""
    rng = np.random.default_rng(seed)
    env = FarmEnv()
    data = []
    for ep in range(episodes):
        obs, info = env.reset(seed=10_000_000 + ep)
        done = False
        while not done:
            mask = info["action_mask"]
            a = greedy_action(env) if rng.random() < 0.5 else int(rng.choice(np.flatnonzero(mask)))
            obs2, r, done, _, info = env.step(a)
            data.append((obs, a, r, obs2, float(done), info["action_mask"], mask))
            obs = obs2
    return data


def train_offline(logged: list, epochs: int = 30, alpha: float = 1.0, gamma: float = 0.97, lr: float = 1e-3,
                  batch: int = 256, seed: int = 0, log=print) -> QPolicy:
    """Conservative Q-learning: TD loss plus a penalty that keeps Q low for actions the log never took."""
    random.seed(seed); torch.manual_seed(seed)
    net, target = qnet(), qnet()
    target.load_state_dict(net.state_dict())
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    n = len(logged)
    for ep in range(epochs):
        idx = np.random.default_rng(seed + ep).permutation(n)
        for i in range(0, n - batch + 1, batch):
            rows = [logged[j] for j in idx[i:i + batch]]
            s, a, r, s2, d, m2, m = zip(*rows)
            t = lambda x, dt=torch.float32: torch.as_tensor(np.array(x), dtype=dt)
            s, a, r, s2, d, m2, m = t(s), t(a, torch.int64), t(r), t(s2), t(d), t(m2, torch.bool), t(m, torch.bool)
            y = _td_target(net, target, r, s2, d, m2, gamma, double=True)
            qs = net(s)
            q = qs.gather(1, a[:, None])[:, 0]
            cql = torch.logsumexp(torch.where(m, qs, torch.full_like(qs, NEG)), 1) - q
            loss = nn.functional.smooth_l1_loss(q, y) + alpha * cql.mean()
            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 10); opt.step()
        target.load_state_dict(net.state_dict())
        if log and (ep + 1) % max(1, epochs // 5) == 0:
            log(f"offline epoch {ep + 1}/{epochs}")
    return QPolicy(net)


class PPOPolicy:
    def __init__(self, model):
        self.model = model

    def values(self, obs: np.ndarray, mask: np.ndarray) -> np.ndarray:
        obs_t, _ = self.model.policy.obs_to_tensor(obs)
        with torch.no_grad():
            dist = self.model.policy.get_distribution(obs_t, action_masks=mask[None])
            p = dist.distribution.probs[0].numpy()
        return np.where(mask, np.log(p + 1e-12), -np.inf)

    def act(self, env: FarmEnv, obs: np.ndarray) -> int:
        a, _ = self.model.predict(obs, action_masks=env.action_masks(), deterministic=True)
        return int(a)

    def save(self, path: Path):
        self.model.save(path)

    @classmethod
    def load(cls, path: Path) -> "PPOPolicy":
        from sb3_contrib import MaskablePPO
        return cls(MaskablePPO.load(path, device="cpu"))


def train_ppo(timesteps: int = 40_000, seed: int = 0, log=print) -> PPOPolicy:
    from sb3_contrib import MaskablePPO
    from sb3_contrib.common.wrappers import ActionMasker
    env = ActionMasker(FarmEnv(), lambda e: e.action_masks())
    model = MaskablePPO("MlpPolicy", env, seed=seed, n_steps=1024, batch_size=128, gamma=0.97, ent_coef=0.01,
                        verbose=0, device="cpu", policy_kwargs={"net_arch": [128, 128]})
    model.learn(total_timesteps=timesteps)
    if log:
        log(f"ppo {timesteps} steps")
    return PPOPolicy(model)


__all__ = ["QPolicy", "PPOPolicy", "train_dqn", "train_offline", "train_ppo", "collect_logged", "FALLOW"]
