"""The committed leaf model, through the real API: loads, matches its metadata, always carries the warning."""
import io

import pytest
from PIL import Image

from app.ml import leaf_model as lm

pytestmark = pytest.mark.skipif(not lm.MODEL_ONNX.exists(), reason="leaf model not committed")


def test_shipped_model_is_experimental_with_warning(client):
    lm.load.cache_clear()
    buf = io.BytesIO()
    Image.new("RGB", (400, 300), (60, 130, 50)).save(buf, "JPEG")
    r = client.post("/health/leaf", files={"photo": ("leaf.jpg", buf.getvalue(), "image/jpeg")})
    assert r.status_code == 200
    body = r.json()
    _, meta = lm.load()
    assert meta["status"] == "experimental" and len(meta["classes"]) == 8
    assert body["model"] == {"version": "leaf_v1", "status": "experimental"}
    assert body["warning"] and len(body["top3"]) == 3
    assert body["label"] in meta["classes"] + ["not sure"]
