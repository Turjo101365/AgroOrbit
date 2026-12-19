"""Every word the leaf endpoint returns comes from a fixed list (no free text, so no doses can appear)."""
import io

import numpy as np
import pytest
from PIL import Image

from app.api import ai
from app.ml import leaf_model as lm

CLASSES = ["Bacterial Leaf Blight", "Brown Spot", "Healthy Rice Leaf", "Leaf Blast"]


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from strings(k)
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


class Sess:
    def __init__(self, z):
        self.z = z

    def get_inputs(self):
        return [type("I", (), {"name": "image"})()]

    def run(self, _o, _f):
        return [self.z[None].astype(np.float32)]


def test_advice_text_is_a_fixed_list_without_doses():
    for text in ai.LEAF_TEXT.values():
        assert not any(ch.isdigit() for ch in text), text  # no amounts of anything


@pytest.mark.parametrize("status", ["ship", "experimental"])
def test_leaf_response_contains_only_fixed_strings(client, monkeypatch, status):
    buf = io.BytesIO()
    Image.new("RGB", (320, 320), (50, 120, 40)).save(buf, "PNG")
    allowed_keys = {"label", "not_sure", "top3", "class", "probability", "scope", "advice", "warning", "model",
                    "version", "status", "confusion", "en", "bn"}
    allowed = set(ai.LEAF_TEXT.values()) | set(CLASSES) | {"not sure", "v-test", status}
    rng = np.random.default_rng(1)
    for _ in range(30):
        z = rng.normal(0, 3, len(CLASSES))
        meta = {"version": "v-test", "classes": CLASSES, "threshold": 0.6, "status": status}
        monkeypatch.setattr(lm, "load", lambda z=z: (Sess(z), meta))
        body = client.post("/health/leaf", files={"photo": ("l.png", buf.getvalue(), "image/png")}).json()
        for s in strings(body):
            assert s in allowed | allowed_keys, s
        assert ("warning" in body) == (status == "experimental")
