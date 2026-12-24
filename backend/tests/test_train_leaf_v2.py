"""Leaf v2 trainer: fixed decision rule, 'caught' definition, threshold input, per-epoch resume."""
import numpy as np
import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("torchvision")  # training only: requirements-train.txt
from app.ml import train_leaf_v2 as t2  # noqa: E402

V1 = {"field_macro_f1": 0.548, "blight_recall": 0.04, "internal_macro_f1": 0.851}
SHIP = {"internal_macro_f1": 0.86, "field_macro_f1": 0.75, "blight_recall": 0.72,
        "caught_objects": 0.85, "caught_leaves": 0.81, "memory_mb": 250}


def test_ship_when_every_mark_met():
    assert t2.decide(SHIP, V1) == "ship"


@pytest.mark.parametrize("key,value", [("internal_macro_f1", 0.849), ("field_macro_f1", 0.69),
                                       ("blight_recall", 0.69), ("caught_objects", 0.79), ("caught_leaves", 0.79)])
def test_one_missed_mark_is_not_ship_but_can_replace(key, value):
    assert t2.decide({**SHIP, key: value}, V1) == "replace"


def test_replace_needs_beating_v1_on_field_and_blight():
    m = {**SHIP, "caught_leaves": 0.5}
    assert t2.decide({**m, "field_macro_f1": 0.548}, V1) == "keep"  # not better than v1
    assert t2.decide({**m, "blight_recall": 0.04}, V1) == "keep"


def test_replace_internal_may_fall_at_most_005():
    m = {**SHIP, "caught_leaves": 0.5}
    assert t2.decide({**m, "internal_macro_f1": 0.801}, V1) == "replace"
    assert t2.decide({**m, "internal_macro_f1": 0.80}, V1) == "keep"


def test_memory_over_400_never_ships_or_replaces():
    assert t2.decide({**SHIP, "memory_mb": 401}, V1) == "keep"


def test_caught_is_not_sure_or_not_rice():
    nr = 2
    p = np.array([[0.9, 0.05, 0.05],   # confident rice class: not caught
                  [0.5, 0.3, 0.2],     # below threshold: caught (not sure)
                  [0.1, 0.1, 0.8]])    # predicted not-rice: caught
    assert t2.caught(p, 0.6, nr).tolist() == [False, True, True]


def test_threshold_input_counts_not_rice_answers_as_already_caught():
    p = np.array([[0.9, 0.05, 0.05], [0.1, 0.1, 0.8]])
    assert t2.nonrice_max(p, 2).tolist() == [0.9, 0.0]


def test_training_resumes_after_each_epoch(tmp_path, monkeypatch):
    monkeypatch.setattr(t2, "CKPT", tmp_path)
    monkeypatch.setattr(t2, "EPOCHS", 3)
    monkeypatch.setattr(t2, "build", lambda n, pretrained=True: torch.nn.Sequential(torch.nn.Flatten(),
                                                                                    torch.nn.Linear(12, n)))
    x = torch.randn(16, 3, 2, 2)
    y = torch.arange(16) % 2
    data = (torch.utils.data.TensorDataset(x, y), torch.utils.data.TensorDataset(x, y))
    calls = []
    real = t2.run_epoch

    def crash_in_epoch_2(*a, **k):
        calls.append(1)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return real(*a, **k)

    monkeypatch.setattr(t2, "run_epoch", crash_in_epoch_2)
    with pytest.raises(KeyboardInterrupt):
        t2.train_one(0, 2, *data)
    assert (tmp_path / "seed0_state.pt").exists()
    monkeypatch.setattr(t2, "run_epoch", real)
    out = t2.train_one(0, 2, *data)
    assert [h["epoch"] for h in out["history"]] == [1, 2, 3]  # epoch 1 not redone
    assert t2.train_one(0, 2, *data) == out  # finished seed is not retrained
