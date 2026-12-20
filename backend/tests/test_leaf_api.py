"""POST /health/leaf with a fake ONNX session (the real model is checked in test_leaf_model / the eval report)."""
import io

import numpy as np
import pytest
from PIL import Image

from app.ml import leaf_model as lm

CLASSES = ["Bacterial Leaf Blight", "Brown Spot", "Healthy Rice Leaf"]


class FakeSession:
    def __init__(self, logits):
        self.logits = np.array([logits], np.float32)

    def get_inputs(self):
        return [type("I", (), {"name": "image"})()]

    def run(self, _out, feed):
        assert feed["image"].shape == (1, 3, 224, 224)
        return [self.logits]


def png(size=(300, 260)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (40, 140, 60)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def fake_model(monkeypatch):
    def use(logits, threshold=0.5):
        meta = {"version": "test", "classes": CLASSES, "threshold": threshold, "status": "experimental"}
        monkeypatch.setattr(lm, "load", lambda: (FakeSession(logits), meta))
    return use


def test_leaf_confident(client, fake_model):
    fake_model([5.0, 0.0, 0.0])
    r = client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")})
    assert r.status_code == 200
    body = r.json()
    assert body["label"] == "Bacterial Leaf Blight" and body["not_sure"] is False
    assert [t["class"] for t in body["top3"]] == CLASSES and body["top3"][0]["probability"] > 0.9
    assert "rice leaves only" in body["scope"].lower()
    assert "agriculture officer" in body["advice"].lower()
    assert body["model"] == {"version": "test", "status": "experimental"}


def test_leaf_not_sure_below_threshold(client, fake_model):
    fake_model([0.1, 0.0, 0.0], threshold=0.9)
    body = client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")}).json()
    assert body["label"] == "not sure" and body["not_sure"] is True and len(body["top3"]) == 3


def test_leaf_never_mentions_doses(client, fake_model):
    fake_model([0.0, 5.0, 0.0])
    text = client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")}).text.lower()
    for word in ("dose", "ml/l", "g/l", "per litre", "kg/ha"):
        assert word not in text


def test_leaf_bad_requests(client, fake_model):
    fake_model([1.0, 0.0, 0.0])
    assert client.post("/health/leaf", files={"photo": ("x.gif", b"GIF89a", "image/gif")}).status_code == 415
    big = b"\x89PNG" + b"0" * (10 * 1024 * 1024)
    assert client.post("/health/leaf", files={"photo": ("big.png", big, "image/png")}).status_code == 413
    assert client.post("/health/leaf", files={"photo": ("bad.png", b"\x89PNG fake", "image/png")}).status_code == 422
    assert client.post("/health/leaf").status_code == 422


def test_leaf_photo_is_not_stored(client, fake_model, monkeypatch):
    fake_model([1.0, 0.0, 0.0])
    from app import storage

    def boom():
        raise AssertionError("leaf photos must not be stored")
    monkeypatch.setattr(storage, "get_storage", boom)
    assert client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")}).status_code == 200


def test_leaf_model_missing_is_503(client, monkeypatch):
    def missing():
        raise FileNotFoundError("leaf_v1.onnx")
    monkeypatch.setattr(lm, "load", missing)
    r = client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")})
    assert r.status_code == 503


def test_leaf_checks_real_file_type_not_just_the_header(client, fake_model):
    fake_model([1.0, 0.0, 0.0])
    for fmt in ("GIF", "TIFF", "BMP"):
        buf = io.BytesIO()
        Image.new("RGB", (300, 300)).save(buf, fmt)
        r = client.post("/health/leaf", files={"photo": ("x.png", buf.getvalue(), "image/png")})
        assert r.status_code == 422, fmt


def test_leaf_refuses_huge_png_that_would_not_shrink_on_decode(client, fake_model):
    fake_model([1.0, 0.0, 0.0])
    buf = io.BytesIO()
    Image.new("RGBA", (6000, 6500)).save(buf, "PNG")  # small file, ~160 MB when decoded
    assert client.post("/health/leaf", files={"photo": ("big.png", buf.getvalue(), "image/png")}).status_code == 422


def test_leaf_corrupt_model_file_is_503(client, monkeypatch):
    import json

    def corrupt():
        raise json.JSONDecodeError("bad", "", 0)
    monkeypatch.setattr(lm, "load", corrupt)
    assert client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")}).status_code == 503


def test_leaf_blights_flagged_as_confusable(client, monkeypatch):
    """Added after the v1 test run: field photos of bacterial leaf blight were mostly called sheath blight."""
    from app.api.ai import LEAF_TEXT
    classes = ["Bacterial Leaf Blight", "Brown Spot", "Sheath Blight"]
    for logits, flagged in (([5.0, 0, 0], True), ([0, 0, 5.0], True), ([0, 5.0, 0], False), ([1.0, 0.9, 0.8], True)):
        meta = {"version": "test", "classes": classes, "threshold": 0.9, "status": "experimental"}
        monkeypatch.setattr(lm, "load", lambda m=meta, lg=logits: (FakeSession(lg), m))
        body = client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")}).json()
        if flagged:  # also when "not sure", if a blight is the closest match
            assert body["confusion"] == {"en": LEAF_TEXT["confusion_blight"], "bn": LEAF_TEXT["confusion_blight_bn"]}
        else:
            assert "confusion" not in body


def test_not_a_rice_leaf_gets_its_own_advice_and_no_disease_text(client, monkeypatch):
    from app.api.ai import LEAF_TEXT
    meta = {"version": "test", "classes": ["Brown Spot", "Not a Rice Leaf", "Sheath Blight"], "threshold": 0.5,
            "status": "ship"}
    monkeypatch.setattr(lm, "load", lambda: (FakeSession([0.0, 5.0, 0.0]), meta))
    body = client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")}).json()
    assert body["label"] == "Not a Rice Leaf" and body["advice"] == LEAF_TEXT["advice_not_rice"]
    assert "confusion" not in body and "warning" not in body


def test_blight_message_kept_when_the_model_ships(client, monkeypatch):
    """Sheath blight has no field test photos, so the message stays whatever the score (docs/leaf-model.md)."""
    meta = {"version": "test", "classes": ["Bacterial Leaf Blight", "Brown Spot"], "threshold": 0.5, "status": "ship"}
    monkeypatch.setattr(lm, "load", lambda: (FakeSession([5.0, 0.0]), meta))
    assert "confusion" in client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")}).json()


def test_broken_model_file_gives_503_not_500(client, monkeypatch, tmp_path):
    """onnxruntime raises its own errors (NoSuchFile, InvalidProtobuf) for a missing or corrupt model."""
    meta = tmp_path / "m.json"
    meta.write_text('{"version": "x", "classes": ["a"], "threshold": 0.5, "status": "ship"}', encoding="utf-8")
    bad = tmp_path / "m.onnx"
    bad.write_bytes(b"version https://git-lfs.github.com/spec/v1\n")  # a pointer file, not a model
    for onnx in (bad, tmp_path / "missing.onnx"):
        monkeypatch.setattr(lm, "MODEL_JSON", meta)
        monkeypatch.setattr(lm, "MODEL_ONNX", onnx)
        lm.load.cache_clear()
        r = client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")})
        assert r.status_code == 503
    lm.load.cache_clear()


def test_notice_only_when_metadata_serves_it_as_experimental(client, monkeypatch):
    """serve_as is our choice to be careful; it does not change the rule's status or add the 'missed marks' warning."""
    for extra, want in (({}, None), ({"serve_as": "experimental"}, "experimental")):
        meta = {"version": "t", "classes": ["Brown Spot", "Healthy Rice Leaf"], "threshold": 0.5, "status": "ship", **extra}
        monkeypatch.setattr(lm, "load", lambda meta=meta: (FakeSession([0.0, 5.0]), meta))
        body = client.post("/health/leaf", files={"photo": ("leaf.png", png(), "image/png")}).json()
        assert body["model"]["status"] == "ship" and "warning" not in body
        assert body["model"].get("served_as") == want
        assert ("notice" in body) == (want is not None)
