import numpy as np

from app.agent import graph
from app.rl import agents
from app.rl.env import FALLOW, FarmEnv, greedy_action, run_policy


class FakeLLM:
    """Stands in for Nemotron. First answer invents a number; the second one is correct."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    def invoke(self, _msgs):
        self.calls += 1
        return type("Msg", (), {"content": self.replies.pop(0)})()


def test_verify_loops_back_on_invented_number():
    llm = FakeLLM(["Rotation A scores 99.", "Rotation A ranks first at 82.6."])
    s = graph.ask("Why is Rotation A first?", [25, 20, 25, 20, 10], llm=llm)
    assert llm.calls == 2 and s["verified"] and s["answer"] == "Rotation A ranks first at 82.6."
    assert s["checks"][0]["results"][0]["passed"] is False


def test_gives_up_after_two_retries():
    llm = FakeLLM(["It is 99."] * 3)
    s = graph.ask("Why is Rotation A first?", [25, 20, 25, 20, 10], llm=llm)
    assert llm.calls == 3 and not s["verified"] and s["answer"].startswith("The AI answer could not be checked")


def test_wrong_language_fails():
    llm = FakeLLM(["Rotation A ranks first at 82.6."] * 3)
    s = graph.ask("রোটেশন ক কেন প্রথম?", [25, 20, 25, 20, 10], llm=llm)
    assert not s["verified"] and "যাচাই" in s["answer"]


def test_masked_actions_never_chosen():
    env = FarmEnv(land_type="low", irrigation=False)
    pol = agents.QPolicy(agents.qnet())
    for seed in range(20):
        obs, _ = env.reset(seed=seed)
        done = False
        while not done:
            mask = env.action_masks()
            a = pol.act(env, obs)
            assert mask[a]
            obs, _, done, _, _ = env.step(a)
    assert not FarmEnv(land_type="low").reset(seed=0)[1]["action_mask"][0]  # aman on low land is refused


def test_short_training_runs():
    pol = agents.train_dqn(episodes=40, double=True, log=None)
    total, plan = run_policy(FarmEnv(), pol.act, seed=1)
    assert np.isfinite(total) and plan
    off = agents.train_offline(agents.collect_logged(30), epochs=1, log=None)
    assert np.isfinite(run_policy(FarmEnv(), off.act, seed=2)[0])


def test_greedy_is_allowed():
    env = FarmEnv()
    env.reset(seed=5)
    assert env.action_masks()[greedy_action(env)] or greedy_action(env) == FALLOW


class SpyLLM(FakeLLM):
    def invoke(self, msgs):
        self.msgs = msgs
        return super().invoke(msgs)


def test_bangla_model_sees_only_bangla_rotation_names():
    llm = SpyLLM(["রোটেশন ক প্রথম, স্কোর ৮২.৬।"])
    s = graph.ask("রোটেশন ক কেন প্রথম?", [25, 20, 25, 20, 10], llm=llm)
    assert "Rotation A" not in llm.msgs[1][1] and "রোটেশন ক" in llm.msgs[1][1]
    assert s["verified"]


def test_source_label_follows_language():
    bn = graph.ask("রোটেশন ক কেন প্রথম?", [25, 20, 25, 20, 10], llm=None)
    en = graph.ask("Why is Rotation A first?", [25, 20, 25, 20, 10], llm=None)
    assert all("rule engine" not in x["name"] for x in bn["sources"])
    assert any("rule engine" in x["name"] for x in en["sources"])
