"""The committed leaf model, through the real API: loads, matches its metadata, always carries the warning."""
import io

import pytest
from PIL import Image

from app.ml import leaf_model as lm

pytestmark = pytest.mark.skipif(not lm.MODEL_ONNX.exists(), reason="leaf model not committed")


def test_shipped_model_is_v2_and_ships_without_warning(client):
    lm.load.cache_clear()
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), (60, 130, 50)).save(buf, "JPEG")
    r = client.post("/health/leaf", files={"photo": ("leaf.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200
    body = r.json()
    _, meta = lm.load()
    assert meta["status"] == "ship" and len(meta["classes"]) == 10
    assert {"Tungro Virus", "Not a Rice Leaf"} <= set(meta["classes"])
    assert body["model"] == {"version": "leaf_v2", "status": "ship"}
    assert "warning" not in body and len(body["top3"]) == 3
    assert body["label"] in meta["classes"] + ["not sure"]
